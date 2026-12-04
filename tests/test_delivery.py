from pathlib import Path

import pytest

from amber.delivery import Evidence, _p_late, _quantiles, assess_delivery_risk
from amber.schema import Citation

ROOT = Path(__file__).resolve().parents[1]
C = Citation(doc_id="x", page=1, quote="q")


def ev(lo, hi, w=1.0):
    return Evidence("E", lo, hi, w, "src", C)


def test_quantiles_of_single_uniform():
    p10, p50, p90 = _quantiles([ev(40, 60)])
    assert p10 == pytest.approx(42, abs=0.5) and p50 == pytest.approx(50, abs=0.5) and p90 == pytest.approx(58, abs=0.5)


def test_heavier_source_pulls_the_middle():
    light = _quantiles([ev(40, 50), ev(60, 70)], (0.5,))[0]
    heavy = _quantiles([ev(40, 50), ev(60, 70, w=3.0)], (0.5,))[0]
    assert heavy > light


def test_p_late():
    assert _p_late([ev(40, 60)], 50) == pytest.approx(0.5)
    assert _p_late([ev(40, 60)], 70) == 0.0
    assert _p_late([ev(40, 60)], 30) == 1.0


def test_single_figure_quote_is_widened_not_zero_width():
    from amber.delivery import _span
    lo, hi, note = _span(60, 60, "Lead time approx 60 wks right now")
    assert (lo, hi) == (54, 66) and "±10%" in note
    later = _p_late([ev(50, 66), ev(*_span(60, 60, "approx")[:2], w=2.0)], 50)
    earlier = _p_late([ev(50, 66), ev(*_span(40, 40, "approx")[:2], w=2.0)], 50)
    assert later > earlier  # a slower quote can never lower the chance of being late


@pytest.fixture(scope="module")
def result():
    bids = {"GEN": {"B2": {"min_weeks": 50, "max_weeks": 54, "basis": "after_submittal_approval"},
                    "B3": {"min_weeks": 68, "max_weeks": 74, "basis": "after_order"}}}
    return assess_delivery_risk(str(ROOT / "data/schedules/equipment_schedule.csv"),
                                str(ROOT / "data/schedules/po_status.csv"),
                                str(ROOT / "data/leadtime_sources/leadtime_evidence.csv"), "2026-12-01",
                                bid_lead_times=bids)


def _find(res, group, scenario):
    return next(f for f in res.findings if f.data.get("tag_group") == group and f.data.get("scenario") == scenario)


def test_outlier_source_is_kept_but_flagged(result):
    gen = _find(result, "GEN", "market (not ordered)")
    outlier = next(e for e in gen.data["evidence"] if e["id"] == "LT-006")
    assert outlier["dissent"] and outlier["weight"] < 0.2


def test_every_forecast_cites_its_evidence(result):
    for f in result.findings:
        assumed = 1 if f.data["assumed_lead_time"] else 0
        assert f.citations and len(f.citations) == len(f.data["evidence"]) - assumed


def test_a_lead_time_with_no_document_is_an_assumption_for_a_person(result):
    b2 = _find(result, "GEN", "award to B2")
    assert b2.data["assumed_lead_time"] and b2.needs_human and b2.confidence < 0.7 and b2.status == "unclear"
    assert "no checked source document" in b2.why
    assert all(c.doc_id != "B2" for c in b2.citations)
    assert any(h.finding_id == b2.id for h in result.needs_human)


def _bid(tmp_path, quote, checked, lo=20, hi=22):
    lt = {"min_weeks": lo, "max_weeks": hi, "basis": "after_order",
          "citation": {"doc_id": "bid-b1", "page": 1, "quote": quote}}
    res = assess_delivery_risk(str(ROOT / "data/schedules/equipment_schedule.csv"), str(ROOT / "data/schedules/po_status.csv"),
                               str(ROOT / "data/leadtime_sources/leadtime_evidence.csv"), "2026-12-01",
                               bid_lead_times={"GEN": {"B1": lt}}, citations_checked=checked)
    return _find(res, "GEN", "award to B1")


def test_only_a_checked_quote_that_gives_the_figures_is_cited(tmp_path):
    good = _bid(tmp_path, "Lead time 20-22 weeks from order.", True)
    assert not good.data["assumed_lead_time"] and any(c.doc_id == "bid-b1" for c in good.citations)
    for quote, checked in (("Lead time 20-22 weeks from order.", False),  # typed in by a caller
                           ("Lead time to be advised.", True), ("Warranty 20-22 months.", True)):
        f = _bid(tmp_path, quote, checked)
        assert f.data["assumed_lead_time"] and f.needs_human and all(c.doc_id != "bid-b1" for c in f.citations)


def _two_pumps(tmp_path, order, quote_text="Delivery 20-22 weeks ARO"):
    sched = tmp_path / "schedule.csv"
    sched.write_text("tag,item,qty,spec_section,need_on_site\n"
                     "P-1,Centrifugal pump,1,22 11 23,2027-03-01\nP-2,Centrifugal pump,1,22 11 23,2027-08-02\n",
                     encoding="utf-8")
    po = tmp_path / "po.csv"
    po.write_text("tag_group,tags,status,po_date,vendor,submittal_approved,quoted_min_weeks,quoted_max_weeks,"
                  "quote_basis,quote_source,quote_text\n"
                  f"P,{order},placed,2026-11-01,Vendor,,20,22,after_order,PO-1,{quote_text}\n", encoding="utf-8")
    res = assess_delivery_risk(str(sched), str(po), str(ROOT / "data/leadtime_sources/leadtime_evidence.csv"), "2026-12-01")
    return res.findings[0]


def test_a_group_is_held_to_its_earliest_need_date_whatever_the_tag_order(tmp_path):
    a, b = _two_pumps(tmp_path, "P-1;P-2"), _two_pumps(tmp_path, "P-2;P-1")
    assert a.data["need_on_site"] == b.data["need_on_site"] == "2027-03-01"
    assert a.data["p_late"] == b.data["p_late"] > 0.5
    assert "earliest (2027-03-01, P-1)" in a.why


def test_an_order_row_without_the_vendor_wording_is_not_cited(tmp_path):
    f = _two_pumps(tmp_path, "P-1;P-2", quote_text="")
    assert f.data["assumed_lead_time"] and f.needs_human and not f.citations


def test_faster_bidder_arrives_earlier(result):
    b2, b3 = _find(result, "GEN", "award to B2"), _find(result, "GEN", "award to B3")
    assert b2.data["arrival"]["P50"] < b3.data["arrival"]["P50"]


def test_ranges_are_ordered_and_late_items_flagged(result):
    for f in result.findings:
        a = f.data["arrival"]
        assert a["P10"] <= a["P50"] <= a["P90"]
    assert _find(result, "GEN", "market (not ordered)").data["risk"] == "high"
    assert _find(result, "UPS", "as ordered").data["risk"] == "low"


def test_unordered_item_gets_latest_order_date(result):
    acts = _find(result, "GEN", "market (not ordered)").data["actions"]
    assert any("place the order by" in a for a in acts)
