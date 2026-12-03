"""Does the confidence score mean anything? Today's code over the saved readings, grouped by confidence.

usage: python scripts/calibration.py          (no model calls)
The documents are ones the project has already seen and the labels were written with AI help, so this shows whether the
score separates answers to rely on from answers to check. It is not an accuracy figure for new documents.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import replay_decisions as R  # noqa: E402

BANDS = [(0.0, 0.5, "below 0.50"), (0.5, 0.7, "0.50 to 0.69 (a person decides)"), (0.7, 0.9, "0.70 to 0.89"), (0.9, 1.01, "0.90 and above")]


def main() -> None:
    rows = []
    for cid in R.cases():
        case, _, res = R.replay(cid)
        labels = {x["req_id"]: x["expected"] for x in case["labels"]}
        rows += [(f.confidence, f.status.value, labels[f.data["req_id"]]) for f in res.findings if f.data["req_id"] in labels]
    print(f"{'confidence':34}{'answers':>8}{'match the label':>17}")
    for lo, hi, name in BANDS:
        g = [r for r in rows if lo <= r[0] < hi]
        ok = sum(r[1] == r[2] for r in g)
        print(f"{name:34}{len(g):>8}{f'{ok} ({ok / len(g):.0%})' if g else '-':>17}")
    firm = [r for r in rows if r[0] < 0.7 and r[1] in ("complies", "deviates")]
    print(f"of the answers below 0.70 that name a verdict (complies or deviates): {sum(r[1] == r[2] for r in firm)} of {len(firm)} match")


if __name__ == "__main__":
    main()
