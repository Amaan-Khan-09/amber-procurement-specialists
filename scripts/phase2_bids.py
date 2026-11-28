"""Run the production bid-leveling entry point and save its complete, metered result.

Example: python scripts/phase2_bids.py data/bids/form.pdf J=data/bids/quote.txt B1=data/bids/b1.pdf --out runs/bids.json
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from amber.bids import level_bids  # noqa: E402
from amber.llm import LLM  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("form")
    ap.add_argument("bids", nargs="+", help="BID=path")
    ap.add_argument("--provider", default="groq")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    bids = dict(item.split("=", 1) for item in args.bids)
    os.environ["AMBER_RESULT_CACHE"] = "off"
    result = level_bids(str(ROOT / args.form), {k: str(ROOT / v) for k, v in bids.items()},
                        llm=LLM(provider=args.provider))
    out = ROOT / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(result.model_dump_json(indent=2), encoding="utf-8")
    print(json.dumps({"out": args.out,
                      "base_and_adjusted": {k: {"base": v["base"], "adjusted": v["adjusted"]}
                                            for k, v in result.result["leveling"].items()},
                      "ranked": result.result["award"]["ranked"],
                      "unpriced": result.result["award"].get("unpriced", []),
                      "auto_award": result.result["award"]["auto_award"],
                      "models": [m.model_dump() for m in result.run.models],
                      "latency_ms": result.run.latency_ms}, indent=2))


if __name__ == "__main__":
    main()
