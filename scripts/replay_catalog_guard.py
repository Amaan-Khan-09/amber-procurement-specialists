"""Apply the deterministic unselected-family guard to a saved model run.

This measures the safety impact on identical model readings after Groq's daily
limit prevents another live run. It is a replay, not a new live evaluation.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from amber import docs, submittal  # noqa: E402


def main() -> None:
    prior = ROOT / sys.argv[1]
    supplier = ROOT / sys.argv[2]
    destination = ROOT / sys.argv[3]
    if not submittal._unselected_family_catalog(docs.load(str(supplier))):
        raise ValueError("supplier is not an unselected family catalog")
    run = json.loads(prior.read_text(encoding="utf-8"))
    changed = 0
    for f in run["findings"]:
        if f["status"] in ("complies", "deviates"):
            f["status"] = "unclear"
            f["confidence"] = min(f["confidence"], 0.5)
            f["needs_human"] = True
            f["why"] += "; product family and optional features have no selected model for this project"
            f["data"]["next_action"] = "Supplier: provide the selected model, option schedule, and project submittal before approval"
            changed += 1
    for row in run["result"]["rows"]:
        if row["verdict"] in ("complies", "deviates"):
            row["verdict"] = "unclear"
            row["confidence"] = min(row["confidence"], 0.5)
    run["result"]["summary"] = {k: sum(f["status"] == k for f in run["findings"])
                                  for k in ("complies", "deviates", "missing", "unclear")}
    run["result"]["overall"] = "review"
    run["result"]["replay_note"] = f"deterministic catalog guard applied to saved model readings from {prior.name}"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(run, indent=2), encoding="utf-8")
    print(f"replayed {changed} findings into review; source={prior.name}; output={destination.name}")


if __name__ == "__main__":
    main()
