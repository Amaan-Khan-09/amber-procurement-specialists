"""Realistic report and clause failures found on a new equipment package."""
import json
import io
from pathlib import Path

from amber import docs, submittal
from amber.report import render
from amber.report import money
from amber.workbook import build, money_format
from openpyxl import load_workbook


def test_report_skips_market_scenario_without_forecast():
    saved = json.loads((Path(__file__).parents[1] / "examples/package_GEN.json").read_text(encoding="utf-8"))
    market = next(f for f in saved["findings"] if f["id"].startswith("delivery/")
                  and f["data"].get("scenario") == "market (not ordered)")
    market["data"].pop("arrival", None)
    market["data"]["no_evidence"] = True
    assert "When will it arrive?" in render(saved)


def test_model_quote_from_another_clause_cannot_receive_this_clause_locator():
    spec = docs.Document("spec", "spec.txt", pages=[docs.Page(1,
        "PART 2 - PRODUCTS\n2.1 COMPRESSOR, TAG AC-1\n"
        "A. Compressor shall be rotary screw.\n"
        "B. Capacity shall be at least 125 acfm.")])

    class Reader:
        def json(self, *_args, **_kwargs):
            return {"requirements": [
                {"req_id": "R01", "requirement": "Compressor shall be rotary screw",
                 "quote": "Capacity shall be at least 125 acfm.", "conditions": []},
                {"req_id": "R02", "requirement": "Capacity shall be at least 125 acfm",
                 "quote": "Capacity shall be at least 125 acfm.", "conditions": []},
            ]}

    rows = submittal._structure_requirements(Reader(), spec, {"tag": "AC-1"}, "")
    assert [r["locator"] for r in rows] == ["2.1.A", "2.1.B"]
    assert "different clause" in rows[0]["error"]
    assert rows[0]["spec_citation"]["locator"] == "2.1.A"
    assert rows[1].get("error") is None


def test_shipped_package_workbook_names_real_blockers():
    saved = json.loads((Path(__file__).parents[1] / "examples/package_GEN.json").read_text(encoding="utf-8"))
    assert saved["result"]["decision"]["award_status"] == "hold"
    assert all(r["blockers"] and r["next_action"] and r["delivery_risk"] == "high"
               for r in saved["result"]["comparison"])
    wb = load_workbook(io.BytesIO(build(saved)))
    ws = wb["Bid tab"]
    row = next(i for i in range(1, ws.max_row + 1) if ws.cell(i, 2).value == "Award blockers")
    assert all("likely to miss" in ws.cell(row, c).value for c in range(3, 7))


def test_report_money_uses_bid_currency():
    assert money(1250000, "INR") == "₹1,250,000"
    assert money(41800.5, "EUR") == "€41,800"
    assert money_format("INR") == '"₹"#,##0'
def test_printable_package_report_names_bid_to_pursue():
    import json
    from pathlib import Path
    from amber.report import render

    path = Path(__file__).resolve().parents[1] / "examples/fictional_pump_2026-12-05_06c113b.json"
    result = json.loads(path.read_text(encoding="utf-8"))
    report = render(result)
    assert result["result"]["decision"]["pursue_reason"] in report
    static = Path(__file__).resolve().parents[1] / "docs/demo/reports/example__fictional_pump_2026-12-05_06c113b.html"
    assert result["result"]["decision"]["pursue_reason"] in static.read_text(encoding="utf-8")


def test_printable_package_report_labels_unpriced_bid_without_none():
    saved = json.loads((Path(__file__).parents[1] / "examples/fictional_pump_2026-12-05_06c113b.json").read_text(encoding="utf-8"))
    page = render(saved)
    assert "<td>Not stated</td>" in page
    assert "<td>None</td>" not in page


def test_printable_scope_cell_shows_its_own_bid_quote():
    path = Path(__file__).resolve().parents[1] / "examples/fictional_pump_2026-12-05_06c113b.json"
    result = json.loads(path.read_text(encoding="utf-8"))
    report = render(result)
    assert 'title="bid-p p.1: Suction diffusers are not included; add $2,350 for two."' in report


def test_report_escapes_bidder_name_in_scope_totals():
    saved = json.loads((Path(__file__).parents[1] / "examples/package_GEN.json").read_text(encoding="utf-8"))
    totals = saved["result"]["parts"]["level_bids"]["leveling"]
    totals["<img src=x onerror=alert(1)>"] = totals.pop(next(iter(totals)))
    page = render(saved)
    assert "<img src=x onerror=alert(1)>" not in page
    assert "&lt;img src=x onerror=alert(1)&gt;" in page
