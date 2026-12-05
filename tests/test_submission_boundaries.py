"""Focused submission gates: unresolved inputs must not look like clean offers."""
import csv
from pathlib import Path

from amber.bids import _num, award, level
from amber.delivery import _states, assess_delivery_risk
from amber.package import package_decision
from amber.followups import commercial_term_action
from amber import checks
from datetime import date


def _fixtures(tmp_path: Path, tags: str = "G-1;G-2", need2: str = ""):
    schedule = tmp_path / "schedule.csv"
    with schedule.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["tag", "item", "qty", "spec_section", "need_on_site", "standby_kw"])
        w.writeheader()
        w.writerow({"tag": "G-1", "item": "Diesel generator", "qty": 1, "spec_section": "26 32 13",
                    "need_on_site": "2027-03-01", "standby_kw": 2000})
        w.writerow({"tag": "G-2", "item": "Diesel generator", "qty": 1, "spec_section": "26 32 13",
                    "need_on_site": need2, "standby_kw": 2000})
    po = tmp_path / "po.csv"
    with po.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["tag_group", "tags", "status", "po_date", "vendor", "submittal_approved",
                                          "quoted_min_weeks", "quoted_max_weeks", "quote_basis", "quote_source", "quote_text"])
        w.writeheader()
        w.writerow({"tag_group": "G", "tags": tags, "status": "not_placed"})
    evidence = tmp_path / "evidence.csv"
    with evidence.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["id", "equipment_class", "band", "band_min", "band_max", "low_weeks", "high_weeks",
                                          "kind", "basis", "source_org", "published", "source_url", "quote"])
        w.writeheader()
        w.writerow({"id": "TEST-1", "equipment_class": "diesel_genset", "band": "1-3 MW", "band_min": 1000, "band_max": 3000,
                    "low_weeks": 10, "high_weeks": 12, "kind": "range", "basis": "contractor",
                    "source_org": "Independent source", "published": 2024, "source_url": "https://example.test",
                    "quote": "Lead time 10-12 weeks"})
    return schedule, po, evidence


def _forecast(tmp_path, basis="after_order", need2=""):
    s, p, e = _fixtures(tmp_path, need2=need2)
    return assess_delivery_risk(str(s), str(p), str(e), "2026-12-01",
                                bid_lead_times={"G": {"B": {"min_weeks": 10, "max_weeks": 12, "basis": basis,
                                                             "quote": "Delivery 10 to 12 weeks after approval of drawings" if basis == "after_approval_of_drawings" else ""}}})


def test_unresolved_group_need_date_is_a_forecast_blocker(tmp_path):
    result = _forecast(tmp_path)
    finding = next(f for f in result.findings if f.data.get("scenario") == "award to B")
    assert finding.needs_human and finding.status.value == "unclear"
    assert any("no need date" in x for x in finding.data["unresolved_inputs"])
    decision = package_decision([{"bid": "B", "leveled_cost": 1000, "blockers": [
        "delivery forecast has unresolved inputs: some tags in the group have no need date"]}], {"ranked": ["B"]}, [])
    assert decision["recommend"] is None and decision["award_status"] == "hold"


def test_unknown_lead_time_basis_is_not_rewritten_to_after_order(tmp_path):
    result = _forecast(tmp_path, basis="mystery_basis", need2="2027-03-01")
    finding = next(f for f in result.findings if f.data.get("scenario") == "award to B")
    assert finding.needs_human and finding.status.value == "unclear"
    assert any("mystery_basis" in x for x in finding.data["unresolved_inputs"])


def test_drawings_approval_basis_is_submittal_approval(tmp_path):
    result = _forecast(tmp_path, basis="after_approval_of_drawings", need2="2027-03-01")
    finding = next(f for f in result.findings if f.data.get("scenario") == "award to B")
    assert not any("basis is unresolved" in x for x in finding.data.get("unresolved_inputs", []))
    assert finding.data["submittal_weeks"] >= 5


def test_unverified_allowance_cannot_enter_total_but_verified_one_can():
    form = {"quantity": 1, "allowances": [{"scope_id": "S1", "amount": 100, "basis": "lump_sum"}]}
    bid = {"base_total": 1000, "items": {"S1": {"status": "excluded"}}}
    unverified = level(form, {"B": bid})["B"]
    assert unverified["adjusted"] is None and unverified["adjustments"] == {}
    form["allowances"][0]["citation"] = {"doc_id": "form", "page": 1, "quote": "S1 allowance $100 lump sum"}
    verified = level(form, {"B": bid})["B"]
    assert verified["adjusted"] == 1100 and verified["adjustments"] == {"S1": 100}


def test_unverified_alternate_cannot_change_price_ranking():
    form = {"quantity": 1, "allowances": []}
    bids = {"A": {"base_total": 1000, "items": {"S1": {"status": "alternate", "alt_amount": 10,
                                                            "alternate_verified": False}}},
            "B": {"base_total": 1100, "items": {"S1": {"status": "included"}}}}
    table = level(form, bids)
    assert table["A"]["adjusted"] is None
    decision = award(table, bids)
    assert decision["ranked"] == ["B"] and "A" in decision["unpriced"]


def test_unresolved_technical_offer_is_not_eligible_but_valid_offer_is():
    rows = [{"bid": "A", "leveled_cost": 1000, "submittal": "review",
             "blockers": ["product submittal needs technical review"]},
            {"bid": "B", "leveled_cost": 1100, "submittal": "approve", "blockers": []}]
    decision = package_decision(rows, {"ranked": ["A", "B"]}, [])
    assert decision["recommend"] == "B" and decision["pursue"] == "B"


def test_bid_money_parser_handles_indian_and_european_notation():
    assert _num("Rs 12.5 lakh") == 1_250_000
    assert _num("Rs 1.2 crore") == 12_000_000
    assert _num("EUR 41.800,50") == 41_800.50


def test_mixed_currency_bids_are_not_ranked():
    form = {"quantity": 1, "allowances": []}
    bids = {"USD": {"currency": "USD", "base_total": 1000, "items": {}},
            "INR": {"currency": "INR", "base_total": 90000, "items": {}}}
    table = level(form, bids)
    decision = award(table, bids)
    assert decision["ranked"] == [] and decision["recommend"] is None
    assert "Mixed currencies" in decision["why"]


def test_all_open_bids_can_name_clarification_target_without_award():
    rows = [{"bid": "A", "base": 52000, "leveled_cost": None, "blockers": ["S1 unpriced"], "submittal": "review", "p_late": .2},
            {"bid": "B", "base": 63000, "leveled_cost": None, "blockers": ["S2 confirmation"], "submittal": "review", "p_late": .1}]
    d = package_decision(rows, {"ranked": [], "options": []}, [])
    assert d["recommend"] is None and d["award_status"] == "hold" and d["pursue"] == "A"
    assert "S1" in d["pursue_reason"]


def test_price_validity_without_buyer_policy_asks_for_expiry_only():
    term = {"risk": "short_validity", "citation": {"quote": "Price firm for 60 days"}}
    action = commercial_term_action(term, date(2026, 12, 5))
    assert action is None
    assert "90 days" in commercial_term_action(term, date(2026, 12, 5), min_validity_days=90)


def test_ninety_day_validity_is_not_an_unstated_short_validity_blocker():
    term = {"risk": "short_validity", "citation": {"quote": "Offer valid for 90 days"}}
    assert commercial_term_action(term, date(2026, 12, 5)) is None


def test_duration_requirement_infers_offer_year_unit():
    result = checks.decide({"kind": "numeric", "op": ">=", "value": 5, "unit": "years"},
                           {"values": [5], "unit": "years"})
    assert result.verdict.value == "complies"


def test_unitless_duration_does_not_borrow_offer_unit():
    for unit, value in (("months", 6), ("days", 90), ("months", 24)):
        decision = checks.decide({"kind": "numeric", "op": ">=", "value": 2},
                                 {"values": [value], "unit": unit})
        assert decision.verdict.value == "unclear"


def test_missing_structured_unit_uses_only_clause_words():
    from amber.docs import Document, Page
    from amber.submittal import _decide_condition
    doc = Document("offer", "offer.txt", [Page(1, "Warranty: 5 years.")])
    clause = {"cid": "R01a", "kind": "numeric", "attribute": "warranty", "op": ">=", "value": 5,
              "_spec_quote": "Warranty shall be not less than 5 years."}
    decision, _, _ = _decide_condition(clause, {"stated": True, "values": [5], "unit": "years",
                                          "quote": "Warranty: 5 years.", "page": 1}, doc)
    assert decision.verdict.value == "complies"
    assert "years years" not in decision.why


def test_reason_does_not_repeat_equivalent_unit_words():
    for value, unit in (("5 years", "years"), ("120 gallon", "gallons")):
        d = checks.decide({"kind": "numeric", "op": ">=", "value": 5, "unit": unit},
                          {"values": [value], "unit": unit})
        assert f"{value} {unit}" not in d.why


def test_grouped_prices_parse_without_losing_base():
    for text, expected in (("1,250,000", 1250000), ("$1,250,000", 1250000),
                           ("13,75,000", 1375000), ("INR 13,75,000", 1375000)):
        assert _num(text) == expected


def test_repeated_dot_grouping_is_not_a_decimal():
    assert _num("1.250.000") == 1250000
    assert _num("EUR 1.250.000") == 1250000


def test_compressor_units_are_registered():
    for name in ("acfm", "lpm", "m3/hr", "kg/cm2", "lakh"):
        assert checks.unit(name)


def test_months_lead_time_is_recognized_but_kept_as_an_input_warning():
    assert _states("approximately 5 months", 21.725, 21.725)


def test_capacity_at_required_pressure_selects_matching_operating_row():
    from amber.docs import Document, Page
    from amber.submittal import _decide_condition
    doc = Document("sheet", "sheet.txt", [Page(1, "Capacity at 100 psig: 130 acfm. Capacity at 125 psig: 118 acfm.")])
    req = {"cid": "R01a", "kind": "numeric", "attribute": "capacity", "op": ">=", "value": 125,
           "unit": "acfm", "_spec_quote": "Capacity shall be at least 125 acfm at 125 psig."}
    offer = {"stated": True, "values": [130, 118], "unit": "acfm",
             "quote": "Capacity at 100 psig: 130 acfm. Capacity at 125 psig: 118 acfm.", "page": 1, "meets": "yes"}
    decision, _, _ = _decide_condition(req, offer, doc)
    assert decision.verdict.value == "deviates"
