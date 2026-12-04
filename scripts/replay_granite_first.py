"""Recombine Granite Quay's saved first MCP readings with current code; no model calls.

Usage: python scripts/replay_granite_first.py FIRST_JSON DATA_ROOT OUT_DIR
This is a regression, not a second blind evaluation. The first response is read only.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

import anyio

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from amber import package
from amber.report import render
from amber.schema import ToolResult
from amber.workbook import build


def main(first_path: Path, data: Path, out: Path) -> None:
    os.environ["AMBER_DATA_ROOT"] = str(data.resolve())
    from amber import server as mcp_server

    source = first_path.read_bytes()
    first = json.loads(source)
    saved = first["mcp_response"]["structured_content"]
    request = first["request"]
    parts = saved["result"]["parts"]

    def specialist(prefix: str, result: dict) -> ToolResult:
        findings = [dict(f, id=f["id"][len(prefix) + 1:]) for f in saved["findings"]
                    if f["id"].startswith(prefix + "/")]
        if prefix == "level_bids":
            # The saved package finding already carries its old package wrapper.
            # Recreate the underlying specialist's own price-stage reason.
            award = next(f for f in findings if f["id"] == "F-award")
            award.update(claim="award recommendation", why=result["award"]["why"],
                         data=result["award"])
        return ToolResult(tool=prefix, result=result, findings=findings)

    def submittal(_spec, path, *_args, **_kwargs):
        bid = next(b for b, rel in request["submittals"].items()
                   if (data / rel).resolve() == Path(path).resolve())
        return specialist(f"submittal:{bid}", parts["submittals"][bid])

    with patch.object(package, "level_bids", lambda *_a, **_kw: specialist("level_bids", parts["level_bids"])), \
         patch.object(package, "check_submittal", submittal), \
         patch.object(package, "assess_delivery_risk", lambda *_a, **_kw: specialist("delivery", parts["delivery"])):
        result = anyio.run(lambda: mcp_server.run_package_review(**request, provider="ollama"))
    payload = result.model_dump(mode="json")
    comparison = {row["bid"]: row for row in payload["result"]["comparison"]}
    decision = payload["result"]["decision"]
    assert decision["recommend"] == "B" and decision["approval_required"] and not decision["auto_award"]
    assert comparison["A"]["leveled_cost"] == 89500
    assert comparison["B"]["leveled_cost"] == 87800
    assert comparison["C"]["leveled_cost"] == 76500
    assert comparison["C"]["same_product"] == "absent" and comparison["C"]["blockers"]
    assert not comparison["B"]["blockers"]
    original_specialists = {f["id"]: (f["status"], f["confidence"]) for f in saved["findings"]
                            if f["id"].startswith(("submittal:", "delivery/", "level_bids/"))}
    replay_specialists = {f["id"]: (f["status"], f["confidence"]) for f in payload["findings"]
                          if f["id"].startswith(("submittal:", "delivery/", "level_bids/"))}
    assert original_specialists == replay_specialists

    out.mkdir(parents=True, exist_ok=True)
    record = {"mode": "deterministic regression from saved first MCP response; zero model calls",
              "first_response_sha256": hashlib.sha256(source).hexdigest(), "result": payload}
    (out / "regression_result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "regression_workbook.xlsx").write_bytes(build(payload, project=request["project"]))
    (out / "regression_web_report.html").write_text(render(payload), encoding="utf-8")
    print(json.dumps({"decision": decision, "comparison": payload["result"]["comparison"],
                      "same_product_C": next(f for f in payload["findings"] if f["id"] == "F-same-product-C"),
                      "handoffs": payload["needs_human"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*(Path(arg) for arg in sys.argv[1:]))
