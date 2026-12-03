"""Score the runs in eval/unseen_dec3/ against expected.json (labels written and hashed before the first run).

usage: python scripts/score_unseen_dec3.py
C / D: the product meets / fails the clause and the documents settle it. P: a person or the supplier has to act.
'surfaced' counts real failures shown as a deviation, whether decided alone or marked as likely for a person to confirm.
"""
import json
from pathlib import Path

E = Path(__file__).resolve().parents[1] / "eval" / "unseen_dec3"
EXPECTED = json.loads((E / "expected.json").read_text(encoding="utf-8"))


def score(run: str, key: str) -> dict:
    want = EXPECTED[key]
    s = dict(run=run, clauses=0, alone=0, alone_right=0, failures=0, rejected_alone=0, surfaced=0, wrong=[])
    for f in json.loads((E / run).read_text(encoding="utf-8"))["findings"]:
        loc = (f["data"].get("locator") or "").split(" ")[0]
        label = want.get(loc, want.get("default", ["?"]))[0]
        got = {"complies": "C", "deviates": "D"}.get(f["status"], "P")
        s["clauses"] += 1
        if not f["needs_human"]:
            s["alone"] += 1
            s["alone_right"] += got == label
            if got != label:
                s["wrong"].append(f"{loc} said {f['status']}, label {label}")
        if label == "D":
            s["failures"] += 1
            s["surfaced"] += got == "D"
            s["rejected_alone"] += got == "D" and not f["needs_human"]
    return s


if __name__ == "__main__":
    for run, key in (("out_pump_run1.json", "pump"), ("out_umb_run1.json", "umb"),
                     ("pump_after_fixes.json", "pump"), ("umb_after_fixes_9_clauses.json", "umb")):
        r = score(run, key)
        print(f"{r['run']:34} clauses {r['clauses']:3}  decided alone {r['alone']:3}, right {r['alone_right']:3}  "
              f"real failures {r['failures']}: shown {r['surfaced']}, rejected alone {r['rejected_alone']}  {'; '.join(r['wrong'])}")
