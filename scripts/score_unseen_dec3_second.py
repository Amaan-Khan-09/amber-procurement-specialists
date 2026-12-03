"""Score the runs in eval/unseen_dec3_second/ against expected.json (labels written and hashed before the first run).

usage: python scripts/score_unseen_dec3_second.py
C / D: the product meets / fails the clause and the documents settle it. P: a person or the supplier has to act.
'right' uses the first label only. 'right, or accepted' also counts the second answer a label's own note allowed when it was
written. Clauses the model could not be asked about (allowance spent) are counted as not checked, never as right.
"""
import json
import re
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "eval" / "unseen_dec3_second"
EXPECTED = json.loads((E / "expected.json").read_text(encoding="utf-8"))


def score(run: str, key: str) -> dict:
    want = EXPECTED[key]
    s = dict(run=run, clauses=0, not_checked=0, alone=0, right=0, accepted=0, failures=0, surfaced=0, approved_failures=0, wrong=[])
    for f in json.loads((E / run).read_text(encoding="utf-8"))["findings"]:
        loc = (f["data"].get("locator") or "").split(" ")[0]
        label, note = want.get(loc, want.get("default", ["?", ""]))
        also = {x for m in re.finditer(r"\b([CDP])(?: or ([CDP]))? (?:also right|accepted)", note) for x in m.groups() if x}
        got = {"complies": "C", "deviates": "D"}.get(f["status"], "P")
        s["clauses"] += 1
        s["not_checked"] += f["why"].startswith("not checked")
        if not f["needs_human"]:
            s["alone"] += 1
            s["right"] += got == label
            s["accepted"] += got == label or got in also
            if got != label:
                s["wrong"].append(f"{loc} said {f['status']}, label {label}" + (" (allowed by the label's note)" if got in also else ""))
        if label == "D":
            s["failures"] += 1
            s["surfaced"] += got == "D"
            s["approved_failures"] += got == "C"
    return s


if __name__ == "__main__":
    for run, key in (("out_fan_run1.json", "fan"), ("out_wsu_run1.json", "wsu"), ("fan_after_fixes.json", "fan"), ("wsu_after_fixes.json", "wsu")):
        r = score(run, key)
        print(f"{r['run']:22} clauses {r['clauses']:2} (not checked {r['not_checked']})  decided alone {r['alone']:2}: right {r['right']}, or accepted "
              f"{r['accepted']}  real failures {r['failures']}: shown {r['surfaced']}, approved {r['approved_failures']}  {'; '.join(r['wrong'])}")
