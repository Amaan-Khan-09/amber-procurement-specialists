"""Checks learned from how procurement teams work: scope that no bid includes, and substitutions (the submittal is
not for the product that was bid). Both are decided in code, with citations."""
from amber.bids import uncovered_scope
from amber.followups import draft_follow_ups
from amber.package import model_tokens, same_product, priced_alternates_requiring_acceptance

FORM = {"quantity": 4, "quantity_citation": {"doc_id": "form", "page": 1, "quote": "Quantity: 4 units"}, "scope": [{"id": "S1", "item": "Generator sets"}, {"id": "S7", "item": "Offloading and rigging"}],
        "allowances": [{"scope_id": "S7", "amount": 9500, "basis": "per_unit",
                        "citation": {"doc_id": "form", "page": 1, "quote": "S7 allowance $9,500 per unit"}}]}
BIDS = {"B1": {"items": {"S1": {"status": "included"}, "S7": {"status": "excluded"}}},
        "B2": {"items": {"S1": {"status": "included"}, "S7": {"status": "silent"}}}}


def test_scope_that_no_bid_includes_is_found_and_priced_with_the_allowance():
    u = uncovered_scope(FORM, BIDS)
    assert [x["id"] for x in u] == ["S7"]
    assert u[0]["statuses"] == {"B1": "excluded", "B2": "silent"} and u[0]["allowance"] == 38000


def test_scope_included_by_any_bid_is_not_flagged():
    bids = {**BIDS, "B3": {"items": {"S1": {"status": "included"}, "S7": {"status": "included"}}}}
    assert uncovered_scope(FORM, bids) == []


def test_verified_priced_alternate_is_not_package_wide_uncovered_scope():
    bids = {"B1": {"items": {"S7": {"status": "alternate", "alt_amount": 9000,
                                    "alt_basis": "total", "alternate_verified": True}}},
            "B2": {"items": {"S7": {"status": "excluded"}}}}
    assert uncovered_scope({"quantity": 4, "scope": [FORM["scope"][1]], "allowances": []}, bids) == []


def test_priced_alternate_still_needs_buyer_acceptance_for_that_bid():
    leveling = {"B1": {"adjustments": {"S7": 9000}}, "B2": {"adjustments": {}}}
    matrix = {"B1": {"S7": "alternate"}, "B2": {"S7": "excluded"}}
    assert priced_alternates_requiring_acceptance(leveling, matrix, "B1") == ["S7"]
    assert priced_alternates_requiring_acceptance(leveling, matrix, "B2") == []


def test_model_designations_not_ratings():
    assert model_tokens("Cummins C2000D6 (model DQKAB) diesel generator set") == ["C2000D6", "DQKAB"]
    assert model_tokens("Caterpillar 3516C") == ["3516C"]
    assert model_tokens("4 x 2000 ekW 480V gensets") == []


def test_substitution_is_caught_and_a_match_is_cited(tmp_path):
    sub = tmp_path / "submittal.txt"
    sub.write_text("Product data\nIndustrial Diesel Generator Set - KD2000\nRatings 2000 kW", encoding="utf-8")
    m = same_product("Kohler KD2000 2000 kW standby", str(sub))
    assert m["status"] == "match" and m["citation"]["quote"] == "Industrial Diesel Generator Set - KD2000"
    assert same_product("Caterpillar 3516C", str(sub))["status"] == "absent"
    assert same_product("a generator", str(sub))["status"] == "unknown"


def test_selected_drawing_number_recovers_match_when_pdf_model_text_is_garbled(tmp_path):
    sub = tmp_path / "submittal.txt"
    sub.write_text("Drawing number NP688905.001\n0,7-PAD-101", encoding="utf-8")
    result = same_product(
        "Maddox MIT-PAD-101",
        str(sub),
        "Offered product Maddox MIT-PAD-101, drawing NP688905.001",
    )
    assert result["status"] == "match"
    assert result["token"] == "NP688905"
    assert result["citation"]["quote"] == "Drawing number NP688905.001"


def test_follow_up_tells_every_bidder_when_no_bid_includes_an_item():
    cite = {"doc_id": "b1", "page": 1, "locator": "", "quote": "Rigging by others.", "match": "exact", "ocr": False}
    res = {"tool": "level_bids",
           "result": {"package": "P", "scope": FORM["scope"], "uncovered_scope": [{"id": "S7"}]},
           "findings": [{"id": "F-B1-S7", "claim": "B1 S7: excluded", "status": "deviates", "confidence": 0.9,
                         "citations": [cite], "data": {"bid": "B1", "scope_id": "S7", "scope_status": "excluded"}}]}
    body = draft_follow_ups(res).findings[0].data["body"]
    assert "No bid we received includes this item" in body
