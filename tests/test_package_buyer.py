"""Buyer handoff is derived consistently from the saved pump readings."""
import json
from pathlib import Path
from types import SimpleNamespace

from amber import package
from amber.schema import ToolResult
from amber.workbook import build
from openpyxl import load_workbook
import io


def test_pump_buyer_handoff_from_saved_readings(monkeypatch):
    saved = json.loads((Path(__file__).parents[1] / "eval/unseen_dec3/pump_package_web_run.json").read_text(encoding="utf-8"))

    def part(name, result):
        prefix = name + "/"
        findings = [dict(f, id=f["id"][len(prefix):]) for f in saved["findings"] if f["id"].startswith(prefix)]
        return ToolResult(tool=name, result=result, findings=findings)

    monkeypatch.setattr(package, "level_bids", lambda *a, **kw: part("level_bids", saved["result"]["parts"]["level_bids"]))
    monkeypatch.setattr(package, "check_submittal", lambda *a, **kw: part("submittal:P", saved["result"]["parts"]["submittals"]["P"]))
    monkeypatch.setattr(package, "assess_delivery_risk", lambda *a, **kw: part("delivery", saved["result"]["parts"]["delivery"]))
    monkeypatch.setattr(package, "same_product", lambda *a, **kw: {"status": "match", "token": "TPW-4E-320"})
    meter = SimpleNamespace(models=lambda: [], steps=[])
    result = package.run_package_review("form", {"P": "p", "Q": "q", "R": "r"}, "spec", "CHWP-1", "CHWP-1",
                                        "schedule", "po", "evidence", "2026-12-03", {"P": "offer"},
                                        llm=SimpleNamespace(meter=meter), project="Harbor Clinic")
    rows = {r["bid"]: r for r in result.result["comparison"]}
    assert [(r["bid"], r["leveled_cost"]) for r in result.result["comparison"]] == [("P", 44150), ("Q", 46900), ("R", None)]
    assert rows["P"]["submittal"] == "reject" and rows["P"]["p_late"] == 1
    assert any("technical" in a.lower() for a in rows["P"]["next_actions"])
    assert rows["Q"]["p_late"] == 0 and "submittal" in rows["Q"]["next_action"]
    assert "base price" in rows["R"]["next_action"] and rows["R"]["leveled_cost"] is None
    assert result.result["decision"]["pursue"] == "Q" and not result.result["decision"]["auto_award"]

    wb = load_workbook(io.BytesIO(build(result.model_dump(mode="json"))), data_only=False)
    ws = wb["Bid tab"]
    lines = {ws.cell(row=i, column=2).value: i for i in range(1, ws.max_row + 1)}
    for label in ("Delivery risk", "Award blockers", "Who acts next"):
        assert label in lines
    assert "base price" in ws.cell(lines["Who acts next"], 5).value
    assert "submittal" in ws.cell(lines["Who acts next"], 4).value
