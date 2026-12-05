"""Regressions from the preserved North Quay first run; no reviewer key is used."""
from amber.docs import Document, Page
from amber.followups import draft_follow_ups
from amber.package import package_decision
from amber.schema import Verdict
from amber.submittal import _decide_condition


def test_package_selects_clear_offer_after_all_specialists_and_keeps_price_rank():
    rows = [
        {"bid": "A", "leveled_cost": 66650, "submittal": "reject", "p_late": 0,
         "blockers": ["product submittal deviates from the specification"]},
        {"bid": "B", "leveled_cost": 68400, "submittal": "approve", "p_late": .57,
         "blockers": ["likely to miss the need-on-site date"]},
        {"bid": "C", "leveled_cost": 72600, "submittal": "approve", "p_late": 0, "blockers": []},
    ]
    decision = package_decision(rows, {"ranked": ["A", "B", "C"], "why": "A cheapest"}, [])
    assert decision["price_ranked"] == ["A", "B", "C"]
    assert decision["recommend"] == decision["pursue"] == "C"
    assert decision["award_status"] == "approval_required" and not decision["auto_award"]
    assert "human award approval" in decision["why"]


def test_all_blocked_package_explicitly_holds():
    rows = [{"bid": b, "leveled_cost": i, "submittal": "reject", "p_late": 1,
             "blockers": ["technical", "delivery"]} for i, b in enumerate("ABC", 1)]
    decision = package_decision(rows, {"ranked": ["A", "B", "C"]}, [])
    assert decision["recommend"] is None and decision["pursue"] is None
    assert decision["award_status"] == "hold" and decision["why"].startswith("Hold award:")


CONDITION = {"cid": "R01a", "kind": "numeric", "attribute": "bus_amps", "op": ">=", "value": 1600,
             "unit": "A", "_spec_quote": "Continuous main bus rating: 1600 A minimum at 45 degrees C ambient."}
OFFER = {"stated": True, "values": [1800, 1450], "unit": "A",
         "quote": "Continuous main bus rating: 1800 A at 25 degrees C ambient.",
         "page": 1, "meets": "yes"}


def _doc(text):
    return Document("sheet", "sheet.txt", pages=[Page(1, text, raw=text)])


def test_verified_rating_at_required_ambient_replaces_mismatched_model_quote():
    text = OFFER["quote"] + "\nContinuous main bus rating: 1450 A at 45 degrees C ambient."
    finding, cite, confidence = _decide_condition(CONDITION, OFFER, _doc(text))
    assert finding.verdict == Verdict.deviates and confidence >= .7
    assert cite.quote == "Continuous main bus rating: 1450 A at 45 degrees C ambient."


def test_wrong_ambient_without_verified_matching_line_stays_with_human():
    finding, cite, confidence = _decide_condition(CONDITION, OFFER, _doc(OFFER["quote"]))
    assert finding.verdict == Verdict.unclear and confidence < .7
    assert "45 °C ambient" in finding.why and cite.quote == OFFER["quote"]


def test_valid_rating_at_required_ambient_still_passes():
    line = "Continuous main bus rating: 1700 A at 45 degrees C ambient."
    offer = dict(OFFER, values=[1700], quote=line, meets="yes")
    finding, cite, confidence = _decide_condition(CONDITION, offer, _doc(line))
    assert finding.verdict == Verdict.complies and confidence >= .7 and cite.quote == line


def _validity_result(expiry):
    quote = f"Firm through {expiry}."
    return {"tool": "level_bids", "result": {"package": "Switchboard", "as_of": "2026-12-04",
            "scope": [], "products": {"C": "Model C"},
            "buyer_policy": {"min_price_validity_days": 60},
            "terms": {"C": [{"risk": "short_validity", "note": quote,
                             "citation": {"doc_id": "bid-c", "page": 1, "quote": quote}}]}}, "findings": []}


def test_117_days_remaining_does_not_request_extension():
    assert draft_follow_ups(_validity_result("2027-03-31")).findings == []


def test_truly_short_validity_still_requests_extension():
    drafts = draft_follow_ups(_validity_result("2027-01-01")).findings
    assert len(drafts) == 1
    assert "extend the firm price validity through at least 2027-02-02" in drafts[0].data["body"]
