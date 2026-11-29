"""Run the frozen final held-out purchase through the normal package-review entry point.

The public technical PDFs must be downloaded from the official event and match
``eval/final_heldout/manifest.json``. Provisional labels are deliberately never
loaded here.
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from amber.llm import LLM  # noqa: E402
from amber.package import run_package_review  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", default="groq")
    parser.add_argument("--ocr", choices=("cached", "gemini", "groq", "ollama", "off"), default="cached")
    parser.add_argument("--out", default="eval/final_heldout/actual/package_live.json")
    args = parser.parse_args()
    data = ROOT / "data" / "eval_final"
    os.environ["AMBER_RESULT_CACHE"] = "off"
    os.environ["AMBER_OCR"] = args.ocr
    result = run_package_review(
        bid_form=str(data / "bid_form.txt"),
        bids={"A": str(data / "bid_A.txt"), "B": str(data / "bid_B.txt"), "J": str(data / "bid_J.txt")},
        spec=str(data / "cdcr_transformer_specification.pdf"),
        submittals={"A": str(data / "cdcr_maddox_approved_submittal.pdf")},
        tag="TX-H1",
        tag_group="TX-H",
        schedule=str(data / "equipment_schedule.csv"),
        po_status=str(data / "po_status.csv"),
        evidence=str(ROOT / "data" / "leadtime_sources" / "leadtime_evidence.csv"),
        as_of="2026-11-29",
        checklist=None,
        llm=LLM(provider=args.provider),
    )
    output = ROOT / args.out
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    award = result.result["parts"]["level_bids"]["award"]
    print(json.dumps({
        "out": args.out,
        "comparison": result.result["comparison"],
        "decision": result.result["decision"],
        "priced_ranking": award.get("ranked", []),
        "unpriced": award.get("unpriced", []),
        "coverage": result.result["parts"]["submittals"]["A"]["coverage"],
        "models": [model.model_dump() for model in result.run.models],
        "cost_usd": result.run.cost_usd,
        "latency_ms": result.run.latency_ms,
    }, indent=2))


if __name__ == "__main__":
    main()
