"""Score only the source-reviewed provisional subset; never alter its frozen labels.

This is not independent validation until a human reviews frozen_labels.json.
"""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LABELS = ROOT / "eval" / "phase2_real" / "frozen_labels.json"


def score(run_path: Path) -> dict:
    labels = json.loads(LABELS.read_text(encoding="utf-8"))["labels"]
    run = json.loads(run_path.read_text(encoding="utf-8"))
    found = {int(f["data"]["req_id"][1:]): f for f in run["findings"] if f.get("data", {}).get("req_id", "").startswith("R")}
    counts = Counter()
    mistakes = []
    for label in labels:
        clause = label["clause"]
        finding = found.get(clause)
        if not finding:
            counts["missing_disposition"] += 1
            mistakes.append({"clause": clause, "problem": "no disposition"})
            continue
        status = finding["status"]
        handoff = finding["needs_human"]
        counts["labeled"] += 1
        counts["autonomous"] += not handoff
        counts["reviewed_by_agent"] += handoff
        if label["expected"] == "review":
            if not handoff:
                counts["missed_mandatory_escalation"] += 1
                counts["critical_unsupported_approval"] += status == "complies"
                mistakes.append({"clause": clause, "problem": "mandatory review missed", "status": status})
        elif status == "complies" and not handoff:
            counts["correct_autonomous"] += 1
        elif not handoff and status != "complies":
            counts["wrong_autonomous"] += 1
            mistakes.append({"clause": clause, "problem": "wrong autonomous decision", "status": status})
        else:
            counts["unnecessary_handoff"] += 1
        counts["finding_without_spec_citation"] += not any(
            c.get("doc_id", "").startswith("calpoly") for c in finding["citations"])
    return {"run": str(run_path.relative_to(ROOT)), "mode": "replayed" if run["result"].get("replay_note") else "live",
            "label_status": "provisional, no independent human review",
            "coverage": run["result"]["coverage"], "all_verdicts": run["result"]["summary"],
            "labeled_subset": dict(counts), "mistakes": mistakes,
            "model_calls": sum(m.get("calls", 0) for m in run["run"]["models"]),
            "latency_ms": run["run"]["latency_ms"]}


if __name__ == "__main__":
    print(json.dumps(score(ROOT / sys.argv[1]), indent=2))
