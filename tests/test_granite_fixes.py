"""Granite Quay regressions after the first blind result was preserved."""

from amber.package import package_decision, same_product


def _offers():
    return [
        {"bid": "C", "leveled_cost": 76500, "submittal": "approve", "p_late": .57,
         "blockers": ["short bid validity", "late delivery", "different model"]},
        {"bid": "B", "leveled_cost": 87800, "submittal": "approve", "p_late": 0, "blockers": []},
        {"bid": "A", "leveled_cost": 89500, "submittal": "approve", "p_late": 0, "blockers": []},
    ]


def test_cheapest_bid_price_stage_blockers_do_not_veto_clear_b():
    price_award = {"ranked": ["C", "B", "A"],
                   "blockers": ["C has open commercial risk", "C lead time exceeds A"]}
    decision = package_decision(_offers(), price_award, [])
    assert decision["recommend"] == decision["pursue"] == "B"
    assert decision["price_ranked"] == ["C", "B", "A"]
    assert decision["approval_required"] and not decision["auto_award"]


def test_truly_package_wide_or_all_offer_blockers_still_hold():
    ranked = {"ranked": ["C", "B", "A"]}
    assert package_decision(_offers(), ranked, [], ["unread bid D"])["award_status"] == "hold"
    all_blocked = [dict(row, blockers=["unresolved technical issue"]) for row in _offers()]
    decision = package_decision(all_blocked, ranked, [])
    assert decision["recommend"] is None and decision["award_status"] == "hold"


def test_longer_model_suffix_does_not_prove_bid_model(tmp_path):
    sheet = tmp_path / "C.txt"
    sheet.write_text("Selected configuration\nModel supplied: RES-8048-LX.\n", encoding="utf-8")
    match = same_product("Rill Ember Systems RES-8048-L automatic transfer switch", str(sheet),
                         "Equipment offered: Rill Ember Systems RES-8048-L automatic transfer switch")
    assert match["status"] == "absent"
    assert match["citation"]["quote"] == "Model supplied: RES-8048-LX."


def test_exact_model_and_supported_bid_alias_still_match(tmp_path):
    sheet = tmp_path / "B.txt"
    sheet.write_text("Model supplied: DAP-8048-T.\n", encoding="utf-8")
    exact = same_product("Dune Alder Power DAP-8048-T", str(sheet))
    assert exact["status"] == "match" and exact["token"] == "DAP-8048-T"

    sheet.write_text("Selected configuration: DQKAB.\n", encoding="utf-8")
    alias = same_product("Cummins C2000D6", str(sheet),
                         "Offered: Cummins C2000D6, model DQKAB")
    assert alias["status"] == "match" and alias["token"] == "DQKAB"
