"""Rebuild the shipped GEN package handoff from its saved specialist readings.

This makes no model calls and preserves the original source readings and run
metering. Use after package decision logic changes: python scripts/refresh_package_example.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from amber import package  # noqa: E402
from amber.schema import ToolResult  # noqa: E402


SAVED = ROOT / "examples" / "package_GEN.json"


def main() -> None:
    saved = json.loads(SAVED.read_text(encoding="utf-8"))
    original = saved["result"]
    parts = original["parts"]
    bids = list(parts["level_bids"]["matrix"])
    submittals = list(parts["submittals"])
    old_rows = {r["bid"]: r for r in original["comparison"]}

    def part(name: str, result: dict) -> ToolResult:
        prefix = name + "/"
        findings = [dict(f, id=f["id"][len(prefix):]) for f in saved["findings"]
                    if f["id"].startswith(prefix)]
        return ToolResult(tool=name, result=result, findings=findings)

    def submittal(_spec, _path, _tag, _schedule, **_kw):
        bidder = _path
        return part(f"submittal:{bidder}", parts["submittals"][bidder])

    def same_product(_product, path, _bid_evidence=None):
        row = old_rows[path]
        match = next((f for f in saved["findings"] if f["id"] == f"F-same-product-{path}"), None)
        return {"status": row.get("same_product") or "unknown",
                "token": ((match or {}).get("data") or {}).get("token", "saved-model"),
                "citation": ((match or {}).get("data") or {}).get("citation")}

    meter = SimpleNamespace(models=lambda: [], steps=[])
    with patch.object(package, "level_bids", return_value=part("level_bids", parts["level_bids"])), \
         patch.object(package, "check_submittal", side_effect=submittal), \
         patch.object(package, "assess_delivery_risk", return_value=part("delivery", parts["delivery"])), \
         patch.object(package, "same_product", side_effect=same_product):
        result = package.run_package_review("saved-form", {b: b for b in bids}, "saved-spec",
                                            "GEN-A", "GEN", "saved-schedule", "saved-po", "saved-evidence",
                                            original.get("as_of") or "2026-12-03", {b: b for b in submittals},
                                            llm=SimpleNamespace(meter=meter), project="Project Alpha")

    refreshed = result.model_dump(mode="json")
    refreshed["run"] = saved.get("run")  # original live metering; this was a saved-reading replay
    refreshed["result"]["saved_readings_recombined"] = True
    SAVED.write_text(json.dumps(refreshed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("refreshed", SAVED, "from saved specialist readings; no model calls")


if __name__ == "__main__":
    main()
