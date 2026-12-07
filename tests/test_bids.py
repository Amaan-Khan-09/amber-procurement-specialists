"""Leveling math and award logic, fed the answer key's statuses (no model involved)."""
import json
from pathlib import Path

from amber.bids import award, level, read_bid, read_form


def test_allowance_quote_must_support_amount_scope_and_basis():
    bid = {"base_total": 10000, "items": {"S2": {"status": "excluded"}}}
    allowance = {"scope_id": "S2", "amount": 5000, "basis": "per_unit",
                 "citation": {"doc_id": "form", "page": 1, "quote": "S2 allowance $500 per unit"}}
    form = {"quantity": 2, "quantity_citation": {"doc_id": "form", "page": 1, "quote": "Quantity: 2 units"},
            "allowances": [allowance]}
    row = level(form, {"B": bid})["B"]
    assert row["adjusted"] is None and row["adjustments"] == {}
    allowance["amount"] = 500
    assert level(form, {"B": bid})["B"]["adjusted"] == 11000
    allowance["scope_id"] = "S3"
    assert level(form, {"B": bid})["B"]["adjusted"] is None
    allowance["scope_id"], allowance["basis"] = "S2", "lump_sum"
    assert level(form, {"B": bid})["B"]["adjusted"] is None


def test_per_unit_allowance_requires_verified_quantity():
    bid = {"base_total": 10000, "items": {"S2": {"status": "excluded"}}}
    allowance = {"scope_id": "S2", "amount": 500, "basis": "per_unit",
                 "citation": {"doc_id": "form", "page": 1, "quote": "S2 allowance $500 per unit"}}
    form = {"allowances": [allowance]}
    assert level(form, {"B": bid})["B"]["adjusted"] is None
    form["quantity"] = 2
    assert level(form, {"B": bid})["B"]["adjusted"] is None
    form["quantity_citation"] = {"doc_id": "form", "page": 1, "quote": "Quantity: 2 units"}
    assert level(form, {"B": bid})["B"]["adjusted"] == 11000


def test_conflicting_form_quantities_cannot_price_per_unit_allowance():
    from amber.docs import Document, Page
    source = "Quantity: 2 units\nQuantity: 3 units\nS2 allowance $500 per unit"
    class Reader:
        def json(self, *_args, **_kwargs):
            return {"quantity": 2, "quantity_quote": "Quantity: 2 units", "scope": [],
                    "allowances": [{"scope_id": "S2", "amount": 500, "basis": "per_unit",
                                    "quote": "S2 allowance $500 per unit"}]}
    form = read_form(Reader(), Document("form", "form.txt", [Page(1, source)]))
    bid = {"base_total": 10000, "items": {"S2": {"status": "excluded"}}}
    assert form["quantity_citation"] is None
    assert level(form, {"B": bid})["B"]["adjusted"] is None


def test_prohibited_alternate_cannot_price_excluded_scope():
    from amber.docs import Document, Page
    source = "Quantity: 2 units\nS2 - Startup service\nAlternates are not permitted."
    class Reader:
        def json(self, *_args, **_kwargs):
            return {"quantity": 2, "quantity_quote": "Quantity: 2 units", "scope": [
                {"id": "S2", "item": "Startup service", "quote": "S2 - Startup service"}], "allowances": []}
    form = read_form(Reader(), Document("form", "form.txt", [Page(1, source)]))
    bid = {"base_total": 10000, "items": {"S2": {"status": "alternate", "alt_amount": 500,
           "alt_basis": "total", "alternate_verified": True}}}
    assert form["alternates_policy"] == "prohibited"
    assert level(form, {"B": bid})["B"]["adjusted"] is None


def test_per_unit_alternate_needs_matching_scope_quantity():
    from amber.docs import Document, Page
    source = "Quantity: 2 units\nS2 quantity: 3 units\nS2 - Startup service"
    class Reader:
        def json(self, *_args, **_kwargs):
            return {"quantity": 2, "quantity_quote": "Quantity: 2 units", "scope": [
                {"id": "S2", "item": "Startup service", "quote": "S2 - Startup service"}], "allowances": []}
    form = read_form(Reader(), Document("form", "form.txt", [Page(1, source)]))
    bid = {"base_total": 10000, "items": {"S2": {"status": "alternate", "alt_amount": 500,
           "alt_basis": "per_unit", "alternate_verified": True}}}
    assert level(form, {"B": bid})["B"]["adjusted"] is None


def test_level_bids_exposes_conflicting_allowance_quote(tmp_path, monkeypatch):
    from amber.bids import level_bids
    from amber.llm import Meter
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    form_file = tmp_path / "form.txt"
    form_file.write_text("Quantity: 2 units\nS2 allowance $500 per unit", encoding="utf-8")
    bid_file = tmp_path / "bid.txt"
    bid_file.write_text("Base price: $10,000.\nS2 excluded.\nDelivery: 10 weeks ARO.", encoding="utf-8")

    class Reader:
        provider, model, switched = "test", "test", []
        def __init__(self):
            self.meter = Meter()
        def json(self, _system, _user, **kwargs):
            if kwargs.get("purpose", "").startswith("read bid form"):
                return {"quantity": 2, "scope": [{"id": "S2", "item": "S2", "quote": "S2 allowance $500 per unit"}],
                        "allowances": [{"scope_id": "S2", "amount": 5000, "basis": "per_unit",
                                        "quote": "S2 allowance $500 per unit"}]}
            return {"base_total": 10000, "base_quote": "Base price: $10,000.",
                    "items": [{"scope_id": "S2", "status": "excluded", "quote": "S2 excluded."}],
                    "lead_time": {"min_weeks": 10, "max_weeks": 10, "basis": "after_order",
                                  "quote": "Delivery: 10 weeks ARO."}, "terms": []}

    result = level_bids(str(form_file), {"B": str(bid_file)}, llm=Reader())
    assert result.result["leveling"]["B"]["adjusted"] is None
    finding = next(f for f in result.findings if f.id == "F-form-S2-allowance")
    assert finding.needs_human and finding.citations[0].quote == "S2 allowance $500 per unit"


def test_level_bids_verified_quantity_and_conflict(tmp_path, monkeypatch):
    from amber.bids import level_bids
    from amber.llm import Meter
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    bid_file = tmp_path / "bid.txt"
    bid_file.write_text("Base price: $10,000.\nS2 excluded.\nDelivery: 10 weeks ARO.", encoding="utf-8")

    class Reader:
        provider, model, switched = "test", "test", []
        def __init__(self):
            self.meter = Meter()
        def json(self, _system, _user, **kwargs):
            if kwargs.get("purpose", "").startswith("read bid form"):
                return {"quantity": 2, "quantity_quote": "Quantity: 2 units", "scope": [
                    {"id": "S2", "item": "S2", "quote": "S2 allowance $500 per unit"}],
                    "allowances": [{"scope_id": "S2", "amount": 500, "basis": "per_unit",
                                    "quote": "S2 allowance $500 per unit"}]}
            return {"base_total": 10000, "base_quote": "Base price: $10,000.",
                    "items": [{"scope_id": "S2", "status": "excluded", "quote": "S2 excluded."}],
                    "lead_time": {"min_weeks": 10, "max_weeks": 10, "basis": "after_order",
                                  "quote": "Delivery: 10 weeks ARO."}, "terms": []}

    form_file = tmp_path / "form.txt"
    form_file.write_text("Quantity: 2 units\nS2 allowance $500 per unit", encoding="utf-8")
    valid = level_bids(str(form_file), {"B": str(bid_file)}, llm=Reader())
    assert valid.result["leveling"]["B"]["adjusted"] == 11000
    assert valid.result["verified_quantity"] == 2
    form_file.write_text("Quantity: 2 units\nQuantity: 3 units\nS2 allowance $500 per unit", encoding="utf-8")
    conflict = level_bids(str(form_file), {"B": str(bid_file)}, llm=Reader())
    assert conflict.result["leveling"]["B"]["adjusted"] is None
    assert conflict.result["verified_quantity"] is None
    quantity_finding = next(f for f in conflict.findings if f.id == "F-form-quantity")
    assert quantity_finding.needs_human and len(quantity_finding.citations) == 2
    form_file.write_text("Quantity: 2 units\nS2 quantity: 3 units\nS2 allowance $500 per unit", encoding="utf-8")
    item_count = level_bids(str(form_file), {"B": str(bid_file)}, llm=Reader())
    assert item_count.result["leveling"]["B"]["adjusted"] is None
    assert next(f for f in item_count.findings if f.id == "F-form-quantity").needs_human
    form_file.write_text("Quantity: 2 units\nS3 quantity: 3 units\nS2 allowance $500 per unit", encoding="utf-8")
    unrelated = level_bids(str(form_file), {"B": str(bid_file)}, llm=Reader())
    assert unrelated.result["leveling"]["B"]["adjusted"] == 11000


def test_level_bids_prohibited_and_permitted_alternate(tmp_path, monkeypatch):
    from amber.bids import level_bids
    from amber.llm import Meter
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    form_file = tmp_path / "form.txt"
    bid_file = tmp_path / "bid.txt"
    bid_file.write_text("Base price: $10,000.\nS2 startup offered as alternate, add $500.\n"
                        "Delivery: 10 weeks ARO.", encoding="utf-8")

    class Reader:
        provider, model, switched = "test", "test", []
        def __init__(self):
            self.meter = Meter()
        def json(self, _system, _user, **kwargs):
            if kwargs.get("purpose", "").startswith("read bid form"):
                return {"quantity": 2, "quantity_quote": "Quantity: 2 units", "scope": [
                    {"id": "S2", "item": "Startup service", "quote": "S2 - Startup service"}], "allowances": []}
            return {"base_total": 10000, "base_quote": "Base price: $10,000.",
                    "items": [{"scope_id": "S2", "status": "alternate", "alt_amount": 500,
                               "alt_basis": "total", "quote": "S2 startup offered as alternate, add $500."}],
                    "lead_time": {"min_weeks": 10, "max_weeks": 10, "basis": "after_order",
                                  "quote": "Delivery: 10 weeks ARO."}, "terms": []}

    form_file.write_text("Quantity: 2 units\nS2 - Startup service\nAlternates are not permitted.", encoding="utf-8")
    prohibited = level_bids(str(form_file), {"B": str(bid_file)}, llm=Reader())
    assert prohibited.result["leveling"]["B"]["adjusted"] is None
    assert prohibited.result["uncovered_scope"][0]["id"] == "S2"
    policy_finding = next(f for f in prohibited.findings if f.id == "F-form-alternates")
    assert policy_finding.needs_human and policy_finding.citations[0].quote == "Alternates are not permitted."

    form_file.write_text("Quantity: 2 units\nS2 - Startup service\nAlternates are permitted.", encoding="utf-8")
    permitted = level_bids(str(form_file), {"B": str(bid_file)}, llm=Reader())
    assert permitted.result["leveling"]["B"]["adjusted"] == 10500
    assert permitted.result["uncovered_scope"] == []
    bid_file.write_text("Base price: $10,000.\nS2 startup offered as alternate, add $500 per unit.\n"
                        "Delivery: 10 weeks ARO.", encoding="utf-8")
    class WrongBasisReader(Reader):
        def json(self, system, user, **kwargs):
            data = super().json(system, user, **kwargs)
            if kwargs.get("purpose", "").startswith("read bid ") and not kwargs["purpose"].startswith("read bid form"):
                data["items"][0]["quote"] = "S2 startup offered as alternate, add $500 per unit."
            return data
    wrong_basis = level_bids(str(form_file), {"B": str(bid_file)}, llm=WrongBasisReader())
    assert wrong_basis.result["leveling"]["B"]["adjusted"] is None
    class PerUnitReader(Reader):
        def json(self, system, user, **kwargs):
            data = super().json(system, user, **kwargs)
            if kwargs.get("purpose", "").startswith("read bid ") and not kwargs["purpose"].startswith("read bid form"):
                data["items"][0].update(alt_basis="per_unit", quote="S2 startup offered as alternate, add $500 per unit.")
            return data
    valid_per_unit = level_bids(str(form_file), {"B": str(bid_file)}, llm=PerUnitReader())
    assert valid_per_unit.result["leveling"]["B"]["adjusted"] == 11000
    form_file.write_text("Quantity: 2 units\nS2 quantity: 3 units\nS2 - Startup service\n"
                         "Alternates are permitted.", encoding="utf-8")
    different_count = level_bids(str(form_file), {"B": str(bid_file)}, llm=PerUnitReader())
    assert different_count.result["leveling"]["B"]["adjusted"] is None
    count_finding = next(f for f in different_count.findings if f.id == "F-form-S2-quantity")
    assert count_finding.needs_human and any("S2 quantity: 3" in c.quote for c in count_finding.citations)


def test_pump_form_two_unit_count_has_source_citation():
    from amber.docs import load
    class Reader:
        def json(self, *_args, **_kwargs):
            return {"quantity": 2, "scope": [], "allowances": []}
    form = read_form(Reader(), load(str(Path(__file__).resolve().parents[1] /
                                       "examples/judge_own_data/pump_package/bid_form_pumps.txt")))
    assert form["quantity_citation"]["quote"].startswith("S1: Two close-coupled")


KEY = json.loads((Path(__file__).resolve().parents[1] / "eval/answer_keys/bids_genset.json").read_text(encoding="utf-8"))

FORM = {"quantity": 4, "quantity_citation": {"doc_id": "form", "page": 1, "quote": "Quantity: 4 units"}, "allowances": [
    {"scope_id": "S2", "amount": 38000, "basis": "per_unit", "citation": {"doc_id": "form", "page": 1, "quote": "S2 allowance $38,000 per unit"}}, {"scope_id": "S3", "amount": 55000, "basis": "per_unit", "citation": {"doc_id": "form", "page": 1, "quote": "S3 allowance $55,000 per unit"}},
    {"scope_id": "S4", "amount": 3200, "basis": "per_unit", "citation": {"doc_id": "form", "page": 1, "quote": "S4 allowance $3,200 per unit"}}, {"scope_id": "S5", "amount": 6000, "basis": "per_unit", "citation": {"doc_id": "form", "page": 1, "quote": "S5 allowance $6,000 per unit"}},
    {"scope_id": "S6", "amount": 18500, "basis": "per_unit", "citation": {"doc_id": "form", "page": 1, "quote": "S6 allowance $18,500 per unit"}}, {"scope_id": "S7", "amount": 9500, "basis": "per_unit", "citation": {"doc_id": "form", "page": 1, "quote": "S7 allowance $9,500 per unit"}},
    {"scope_id": "S8", "amount": 7500, "basis": "per_unit", "citation": {"doc_id": "form", "page": 1, "quote": "S8 allowance $7,500 per unit"}}, {"scope_id": "S9", "amount": 14000, "basis": "per_unit", "citation": {"doc_id": "form", "page": 1, "quote": "S9 allowance $14,000 per unit"}},
    {"scope_id": "S10", "amount": 3000, "basis": "lump_sum", "citation": {"doc_id": "form", "page": 1, "quote": "S10 allowance $3,000 lump sum"}}, {"scope_id": "S11", "amount": 24000, "basis": "per_unit", "citation": {"doc_id": "form", "page": 1, "quote": "S11 allowance $24,000 per unit"}}]}

ALTS = {("B1", "S11"): (96000, "total"), ("B3", "S3"): (62000, "per_unit")}
LEADS = {"B1": 62, "B2": 54, "B3": 74, "B4": 60}
TERMS = {"B3": [{"note": "tariff adjustment clause", "risk": "unquantified_cost"}],
         "B4": [{"note": "budget number", "risk": "not_firm"}]}


def bids_from_key():
    out = {}
    for b in KEY["base_bid"]:
        items = {}
        for sid, row in KEY["matrix"].items():
            i = {"status": row[b]}
            if (b, sid) in ALTS:
                i["alt_amount"], i["alt_basis"] = ALTS[(b, sid)]
            items[sid] = i
        out[b] = {"base_total": KEY["base_bid"][b], "items": items, "lead_time": {"max_weeks": LEADS[b]},
                  "terms": TERMS.get(b, [])}
    return out


def test_numbered_form_rows_restore_omitted_scope_and_allowances():
    from amber.docs import Document, Page

    source = ("S1 - Furnish two automatic transfer switches\n"
              "S2 - Factory witness testing (Owner leveling allowance: $4,000 per unit)\n"
              "S3 - Field startup and commissioning service (Owner leveling allowance: $3,500 lump sum)\n"
              "S4 - Extended 5-year parts and labor warranty (Owner leveling allowance: $5,000 lump sum)")
    form = Document("ats-form", "ats.txt", [Page(1, source)])

    class OmittedRows:
        def json(self, *_args, **_kwargs):
            return {"quantity": 2, "scope": [{"id": "S1", "item": "two switches", "quote": "S1 - Furnish two automatic transfer switches"}],
                    "allowances": []}

    parsed = read_form(OmittedRows(), form)
    assert [row["id"] for row in parsed["scope"]] == ["S1", "S2", "S3", "S4"]
    assert {a["scope_id"]: (a["amount"], a["basis"]) for a in parsed["allowances"]} == {
        "S2": (4000, "per_unit"), "S3": (3500, "lump_sum"), "S4": (5000, "lump_sum")}
    assert all(row["citation"] for row in parsed["scope"] + parsed["allowances"])
    assert parsed["quantity_citation"]["quote"] == "S1 - Furnish two automatic transfer switches"

    x = {"base_total": 52000, "items": {"S1": {"status": "included"}, "S2": {"status": "excluded"},
         "S3": {"status": "excluded"}, "S4": {"status": "alternate", "alt_amount": 3000, "alt_basis": "total"}}}
    y = {"base_total": 63000, "items": {"S1": {"status": "included"}, "S2": {"status": "included"},
         "S3": {"status": "alternate", "alt_amount": 4000, "alt_basis": "total"}, "S4": {"status": "included"}}}
    rows = level(parsed, {"X": x, "Y": y})
    assert rows["X"]["adjusted"] == 66500
    assert rows["Y"]["adjusted"] == 67000


def test_leveling_reproduces_answer_key_totals():
    table = level(FORM, bids_from_key())
    for b, total in KEY["adjusted_total"].items():
        assert table[b]["adjusted"] == total, (b, table[b])
        assert table[b]["adjustments"] == KEY["adjustments"][b]


def test_itemized_unit_price_must_reconcile_with_cited_base_total():
    from amber.bids import read_bid
    from amber.docs import Document, Page

    class Reader:
        def json(self, *_args, **_kwargs):
            return {"base_total": 10000, "base_quote": "Total base bid: $10,000.",
                    "items": [], "terms": [], "lead_time": {}}

    def read(unit_price, extended):
        source = ("Item  Unit price  Qty  Extended\n"
                  f"Equipment  ${unit_price:,}  2  ${extended:,}\n"
                  "Total base bid: $10,000.\n")
        return read_bid(Reader(), Document("bid", "bid.txt", [Page(1, source)]), {"scope": []})

    mismatched = read(4500, 9000)
    assert mismatched["base_total"] is None
    assert "itemized" in mismatched["base_price_issue"]
    wrong_extension = read(4500, 10000)
    assert wrong_extension["base_total"] is None
    assert "unit price" in wrong_extension["base_price_issue"]
    matching = read(5000, 10000)
    assert matching["base_total"] == 10000
    assert not matching.get("base_price_issue")
    two_lines = ("Item  Unit price  Qty  Extended\n"
                 "Equipment  $4,000  2  $8,000\n"
                 "Controls  $1,000  2  $2,000\n"
                 "Total base bid: $10,000.\n")
    bid = Document("bid", "bid.txt", [Page(1, two_lines)])
    assert read_bid(Reader(), bid, {"scope": []})["base_total"] == 10000


def test_award_is_not_automatic_when_cheapest_is_slow_and_has_tariff_clause():
    bids = bids_from_key()
    d = award(level(FORM, bids), bids)
    assert d["auto_award"] is False and d["recommend"] is None
    assert d["ranked"] == KEY["rank_by_adjusted"]
    assert [o["bid"] for o in d["options"]] == ["B3", "B2"]
    assert d["options"][1]["premium_vs_cheapest"] == 497200
    assert "B4" in d["clarify_before_award"]
    assert any("tariff" in b for b in d["blockers"]) and any("lead time" in b for b in d["blockers"])


def test_clean_cheapest_bid_is_awarded():
    bids = bids_from_key()
    for b in bids.values():
        b["terms"] = []
        b["lead_time"] = {"max_weeks": 50}
        b["items"] = {k: {"status": "included"} for k in b["items"]}
    d = award(level(FORM, bids), bids)
    assert d["auto_award"] is True and d["recommend"] == "B3"


def test_award_answer_cites_its_evidence():
    from amber.bids import _award_citations
    cite = {"doc_id": "b3", "page": 1, "locator": "", "quote": "Prices are subject to adjustment for tariffs", "match": "exact", "ocr": False}
    base = {"doc_id": "b3", "page": 1, "locator": "", "quote": "Total 3,980,000", "match": "exact", "ocr": False}
    bids = bids_from_key()
    bids["B3"]["terms"] = [{"note": "tariff clause", "risk": "unquantified_cost", "citation": cite}]
    bids["B3"]["base_citation"] = base
    d = award(level(FORM, bids), bids)
    quotes = [c.quote for c in _award_citations(d, bids)]
    assert "Prices are subject to adjustment for tariffs" in quotes and "Total 3,980,000" in quotes


def test_a_qualified_call_that_decides_the_price_order_is_named_for_a_person():
    bids = bids_from_key()
    bids["B3"]["items"]["S9"] = {"status": "qualified"}  # the reading doubts the load bank test the key accepts
    bids["B3"]["items"]["S8"] = {"status": "qualified"}
    table = level(FORM, bids)
    assert table["B4"]["adjusted"] < table["B3"]["adjusted"]  # on this reading B4 looks cheapest
    assert table["B3"]["adjusted_if_confirmed"] < table["B4"]["adjusted"]
    d = award(table, bids)
    assert d["auto_award"] is False
    assert any("price order is not settled" in b and "B3" in b and "S9" in b for b in d["blockers"])


def test_read_bid_resolves_multi_item_sentence_to_each_scope_item_quote():
    from amber.docs import Document, Page
    bid_text = (
        "Offered product: Maddox MIT-PAD-101.\nBase total: $96,500.\n"
        "The base total includes one configured transformer, freight to Represa, factory routine test reports, "
        "field installation, termination, commissioning, and a five-year transformer warranty."
    )
    form = {"scope": [
        {"id": "S1", "item": "One 225 kVA configured transformer MIT-PAD-101."},
        {"id": "S2", "item": "Freight to Represa, California, included in the base price."},
        {"id": "S3", "item": "Factory routine test reports included."},
        {"id": "S4", "item": "Field installation, termination, and commissioning included."},
        {"id": "S5", "item": "Five-year transformer warranty included."},
    ]}

    class Reader:
        def json(self, *_args, **kwargs):
            if "second check" in kwargs.get("purpose", ""):
                return {"checks": [{"scope_id": f"S{k}", "answer": "yes"} for k in range(1, 6)]}
            return {
                "bidder": "Bid A", "offered_product": "Maddox MIT-PAD-101", "base_total": 96500, "base_quote": "Base total: $96,500.",
                "items": [
                    {"scope_id": "S1", "status": "included", "quote": "one configured transformer"},
                    {"scope_id": "S2", "status": "included", "quote": "freight to Represa, California, included in the base price"},
                    {"scope_id": "S3", "status": "included", "quote": "factory routine test reports included"},
                    {"scope_id": "S4", "status": "included", "quote": "field installation, termination, commissioning, included"},
                    {"scope_id": "S5", "status": "included", "quote": "five-year transformer warranty included"},
                ],
                "lead_time": {}, "terms": [],
            }

    b = read_bid(Reader(), Document("bid-a", "bid_A.txt", pages=[Page(1, bid_text)]), form)
    for sid, expected_part in [("S1", "one configured transformer"), ("S2", "freight to Represa"),
                               ("S3", "factory routine test reports"), ("S4", "commissioning"),
                               ("S5", "five-year transformer warranty")]:
        assert b["items"][sid]["status"] == "included"
        assert expected_part in b["items"][sid]["citation"]["quote"]


def test_explicit_base_inclusion_overrides_weak_equipment_line():
    from amber.docs import Document, Page
    text = ("Equipment offered: Air compressor package AC-1.\n"
            "Base bid includes the compressor package and startup service.\n")
    form = {"scope": [{"id": "S1", "item": "one compressor package"}], "allowances": []}

    class Reader:
        def json(self, _system, _user, **kwargs):
            if "second check" in kwargs.get("purpose", ""):
                return {"checks": [{"scope_id": "S1", "answer": "no", "missing": "full package detail"}]}
            return {"base_total": 1000, "base_quote": "Base bid total: $1,000",
                    "items": [{"scope_id": "S1", "status": "included", "quote": "Equipment offered: Air compressor package AC-1"}],
                    "terms": [], "lead_time": {}}

    bid = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, text)]), form)
    assert bid["items"]["S1"]["status"] == "included"
    assert "Base bid includes" in bid["items"]["S1"]["citation"]["quote"]


def test_lakh_base_survives_level_bids(tmp_path, monkeypatch):
    from amber import bids
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    form = tmp_path / "form.txt"
    form.write_text("Package: Compressor\nQuantity: 1\nS1 - Compressor package", encoding="utf-8")
    bid = tmp_path / "bid.txt"
    bid.write_text("Base bid total is Rs. 11.9 lakh for the package.\nIncluded: Compressor package.", encoding="utf-8")

    class Reader:
        provider, model, switched = "test", "test", []
        def __init__(self):
            from amber.llm import Meter
            self.meter = Meter()
        def json(self, _system, _user, **kwargs):
            purpose = kwargs.get("purpose", "")
            if purpose.startswith("read bid form"):
                return {"package": "Compressor", "quantity": 1, "scope": [{"id": "S1", "item": "Compressor package", "quote": "S1 - Compressor package"}], "allowances": []}
            if purpose.startswith("second check"):
                return {"checks": [{"scope_id": "S1", "answer": "yes"}]}
            return {"base_total": 1190000, "base_quote": "Base bid total is Rs. 11.9 lakh for the package.",
                    "items": [{"scope_id": "S1", "status": "included", "quote": "Included: Compressor package."}],
                    "lead_time": {}, "terms": []}

    result = bids.level_bids(str(form), {"B": str(bid)}, llm=Reader())
    assert result.result["leveling"]["B"]["base"] == 1190000
    assert result.result["leveling"]["B"]["currency"] == "INR"


def test_second_check_does_not_demote_offer_without_contradiction():
    from amber.bids import _second_check
    class Reader:
        def json(self, *_args, **_kwargs):
            return {"checks": [{"scope_id": "S1", "answer": "no", "missing": "rating not restated"}]}
    bid = {"items": {"S1": {"status": "included", "citation": {"quote": "We offer our Yamuna YC-300D detuned panel."}}}}
    _second_check(Reader(), bid, {"scope": [{"id": "S1", "item": "Detuned panel, rated 300 kVAr"}]})
    assert bid["items"]["S1"]["status"] == "included"


def test_included_list_recovers_manuals_citation():
    from amber.docs import Document, Page
    text = "Included:\n- O&M manuals\n- Startup service"
    class Reader:
        def json(self, _system, _user, **kwargs):
            if "second check" in kwargs.get("purpose", ""):
                return {"checks": [{"scope_id": "S1", "answer": "yes"}]}
            return {"base_total": None, "items": [{"scope_id": "S1", "status": "included", "quote": "Included: O&M manuals"}], "terms": [], "lead_time": {}}
    b = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, text)]),
                 {"scope": [{"id": "S1", "item": "O&M manuals"}]})
    assert b["items"]["S1"]["status"] == "included" and b["items"]["S1"]["citation"]


def test_panel_inclusion_lines_survive_level_bids_second_check(tmp_path, monkeypatch):
    from amber import bids
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    form = tmp_path / "form.txt"
    form.write_text("Package: APFC panel\nQuantity: 1\nS1 - Detuned APFC panel rated 300 kVAr", encoding="utf-8")
    lines = {"A": "Price includes the APFC panel", "B": "We offer our Yamuna YC-300D detuned panel. The price includes the panel"}
    paths = {}
    for name, line in lines.items():
        path = tmp_path / f"{name}.txt"
        path.write_text(f"Base bid total: Rs. 11.9 lakh.\n{line}.\n", encoding="utf-8")
        paths[name] = str(path)

    class Reader:
        provider, model, switched = "test", "test", []
        def __init__(self):
            from amber.llm import Meter
            self.meter = Meter()
        def json(self, _system, user, **kwargs):
            purpose = kwargs.get("purpose", "")
            if purpose.startswith("read bid form"):
                return {"package": "APFC", "quantity": 1, "scope": [{"id": "S1", "item": "Detuned APFC panel rated 300 kVAr", "quote": "S1 - Detuned APFC panel rated 300 kVAr"}], "allowances": []}
            if purpose.startswith("second check"):
                return {"checks": [{"scope_id": "S1", "answer": "no", "missing": "rating not restated"}]}
            name = "A" if "Price includes the APFC panel" in user else "B"
            return {"base_total": 1190000, "base_quote": "Base bid total: Rs. 11.9 lakh.",
                    "items": [{"scope_id": "S1", "status": "included", "quote": lines[name]}], "terms": [], "lead_time": {}}

    result = bids.level_bids(str(form), paths, llm=Reader()).result
    assert all(result["matrix"][name]["S1"] == "included" for name in lines)
    assert all(result["leveling"][name]["adjusted"] == 1190000 for name in lines)


def test_explicit_base_inclusion_recovers_long_scope_description():
    from amber.docs import Document, Page
    text = ("Equipment: Tideline TPW-4E-320 pumps, two units.\n"
            "Total base bid: $41,800.\n"
            "Base bid includes both pumps with motors and the certified factory performance test.\n")
    form = {"scope": [{"id": "S1", "item": "Two close-coupled end suction chilled water pumps with motors, CHWP-1 and CHWP-2"}]}
    class Reader:
        def json(self, _system, _user, **kwargs):
            if "second check" in kwargs.get("purpose", ""):
                return {"checks": []}
            return {"base_total": 41800, "base_quote": "Total base bid: $41,800.",
                    "items": [{"scope_id": "S1", "status": "qualified", "quote": "Equipment: Tideline TPW-4E-320 pumps, two units."}],
                    "terms": [], "lead_time": {}}
    b = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, text)]), form)
    assert b["items"]["S1"]["status"] == "included"


def test_verified_base_line_recovers_model_omitted_price():
    from amber.docs import Document, Page
    class Reader:
        def json(self, *_args, **_kwargs):
            return {"base_total": None, "base_quote": "Total base bid: $46,900, all items S1, S2 and S3 included.",
                    "items": [], "terms": [], "lead_time": {}}
    b = read_bid(Reader(), Document("bid", "bid.txt", [Page(1,
        "Total base bid: $46,900, all items S1, S2 and S3 included.")]), {"scope": []})
    assert b["base_total"] is None


def test_base_price_must_be_the_stated_base_amount():
    from amber.docs import Document, Page
    cases = [
        ("Performance bond $50,000 is required. Base bid price: $200,000.", 200000, 200000),
        ("Base lump sum price: $485,000 USD.", 485000, 485000),
        ("Base bid: $41,800.", 41800, 41800),
        ("Total: $4,240,000", 4240000, 4240000),
        ("Total basic price: Rs. 11.9 lakh.", 1190000, 1190000),
        ("Lump sum price: $46,900.", 46900, 46900),
        ("Our price is $46,900.", 46900, 46900),
        ("Base bid price on application. Suction diffusers add $2,350.", None, None),
        ("Base bid price on application. Diffusers add $2,350.", 2350, None),
        ("Our base bid excludes suction diffusers, add $2,350 for two.", None, None),
        ("Total price to follow; budget allowance for freight $1,200.", None, None),
        ("Total price to follow; freight $1,200.", 1200, None),
        ("The base bid price is subject to a $5,000 mobilisation fee, pricing to follow.", None, None),
        ("Performance bond $50,000 is required.", 50000, None),
        ("The base bid includes a 1000 kW generator.", 1000, None),
        ("Generator rating 277/480 V, 60 Hz.", 480, None),
        ("Price valid through 15 December 2026.", 2026, None),
        ("Base bid price: $41,800.", None, None),
        ("Total base bid: $46,900, all items included.", 46900, 46900),
    ]
    for quote, model_price, expected in cases:
        class Reader:
            def json(self, *_args, **_kwargs):
                return {"base_total": model_price, "base_quote": quote, "items": [], "terms": [], "lead_time": {}}
        bid = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, quote)]), {"scope": []})
        assert bid["base_total"] == expected, quote


def test_base_price_is_not_rejected_for_other_commercial_terms():
    from amber.docs import Document, Page

    quotes = (
        "Total price: $46,900, freight included.",
        "Total price $46,900 including all fees.",
        "Total price: $46,900, valid for 30 days.",
        "Price including freight: $46,900.",
        "Total bid price excluding optional items: $46,900.",
        "Total price for the pumps as option A: $46,900",
        "After discount, our total price is $46,900.",
        "Total price: $46,900, fee $500 applies.",
    )
    for quote in quotes:
        class Reader:
            def json(self, *_args, **_kwargs):
                return {"base_total": 46900, "base_quote": quote, "items": [], "terms": [], "lead_time": {}}
        bid = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, quote)]), {"scope": []})
        assert bid["base_total"] == 46900, quote


def test_price_candidates_tied_to_nonbase_terms_are_unpriced():
    from amber.docs import Document, Page
    for term in ("option", "deduction", "allowance", "freight", "fee", "bond", "add-on"):
        quote = f"{term.title()} $1,200 applies."
        class Reader:
            def json(self, *_args, **_kwargs):
                return {"base_total": 1200, "base_quote": quote, "items": [], "terms": [], "lead_time": {}}
        bid = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, quote)]), {"scope": []})
        assert bid["base_total"] is None, term


def test_included_scope_with_exclusion_quote_is_unclear():
    from amber.docs import Document, Page
    for quote in ("S1 suction diffusers excluded from base bid.", "S1 suction diffusers not included."):
        class Reader:
            def json(self, *_args, **kwargs):
                if "second check" in kwargs.get("purpose", ""):
                    return {"checks": [{"scope_id": "S1", "answer": "yes"}]}
                return {"base_total": 1000, "base_quote": "Base bid price: $1,000.",
                        "items": [{"scope_id": "S1", "status": "included", "quote": quote}], "terms": [], "lead_time": {}}
        text = "Base bid price: $1,000.\n" + quote
        bid = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, text)]),
                       {"scope": [{"id": "S1", "item": "suction diffusers"}]})
        assert bid["items"]["S1"]["status"] == "unclear"


def test_exclusion_by_scope_id_or_equivalent_item_wording_is_unclear():
    from amber.docs import Document, Page

    cases = (("S1: Excluded.", "suction diffusers"),
             ("Excluded: S1.", "suction diffusers"),
             ("Startup is not included.", "Start-up and commissioning"))
    for quote, item in cases:
        class Reader:
            def json(self, *_args, **kwargs):
                if "second check" in kwargs.get("purpose", ""):
                    return {"checks": [{"scope_id": "S1", "answer": "no"}]}
                return {"base_total": None, "items": [{"scope_id": "S1", "status": "included", "quote": quote}],
                        "terms": [], "lead_time": {}}
        bid = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, quote)]),
                       {"scope": [{"id": "S1", "item": item}]})
        assert bid["items"]["S1"]["status"] == "unclear", quote


def test_second_scope_check_uses_same_exclusion_rule():
    from amber.bids import _second_check

    class Reader:
        def json(self, *_args, **_kwargs):
            return {"checks": [{"scope_id": "S1", "answer": "no"}]}

    for quote in ("S1: Excluded.", "Excluded: S1.", "Startup is not included."):
        bid = {"items": {"S1": {"status": "included", "citation": {"quote": quote}}}}
        _second_check(Reader(), bid, {"scope": [{"id": "S1", "item": "Start-up and commissioning"}]})
        assert bid["items"]["S1"]["status"] == "unclear", quote


def test_exclusion_of_another_item_does_not_demote_included_scope():
    from amber.docs import Document, Page
    quote = "Suction diffusers included. Freight excluded."

    class Reader:
        def json(self, *_args, **kwargs):
            if "second check" in kwargs.get("purpose", ""):
                return {"checks": [{"scope_id": "S1", "answer": "yes"}]}
            return {"base_total": None, "items": [{"scope_id": "S1", "status": "included", "quote": quote}],
                    "terms": [], "lead_time": {}}

    bid = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, quote)]),
                   {"scope": [{"id": "S1", "item": "Suction diffusers"}]})
    assert bid["items"]["S1"]["status"] == "included"

    other_id = "S2: Excluded. S1: Included."

    class OtherReader:
        def json(self, *_args, **kwargs):
            if "second check" in kwargs.get("purpose", ""):
                return {"checks": [{"scope_id": "S1", "answer": "no"}]}
            return {"base_total": None, "items": [{"scope_id": "S1", "status": "included", "quote": other_id}],
                    "terms": [], "lead_time": {}}

    bid = read_bid(OtherReader(), Document("bid", "bid.txt", [Page(1, other_id)]),
                   {"scope": [{"id": "S1", "item": "Suction diffusers"}]})
    assert bid["items"]["S1"]["status"] == "included"


def test_lead_weeks_must_match_cited_bid():
    from amber.docs import Document, Page
    for weeks, expected in [(1, None), (30, 30)]:
        class Reader:
            def json(self, *_args, **_kwargs):
                return {"base_total": None, "items": [], "terms": [],
                        "lead_time": {"min_weeks": weeks, "max_weeks": weeks,
                                      "basis": "after_order", "quote": "30 weeks ARO"}}
        bid = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, "30 weeks ARO")]), {"scope": []})
        assert bid["lead_time"]["max_weeks"] == expected

    class RangeReader:
        def json(self, *_args, **_kwargs):
            return {"base_total": None, "items": [], "terms": [],
                    "lead_time": {"min_weeks": 30, "max_weeks": 35,
                                  "basis": "after_order", "quote": "30-35 weeks ARO"}}
    bid = read_bid(RangeReader(), Document("range", "range.txt", [Page(1, "30-35 weeks ARO")]), {"scope": []})
    assert bid["lead_time"]["min_weeks"] == 30
    assert bid["lead_time"]["max_weeks"] == 35


def test_ambiguous_single_dot_price_is_unpriced():
    from amber import bids
    from amber.docs import Document, Page
    assert bids._num("USD 45.000") is None

    class Reader:
        def json(self, *_args, **_kwargs):
            return {"base_total": 45, "base_quote": "Base bid price: USD 45.000.",
                    "items": [], "terms": [], "lead_time": {}}
    bid = read_bid(Reader(), Document("bid", "bid.txt", [Page(1, "Base bid price: USD 45.000.")]), {"scope": []})
    assert bid["base_total"] is None


def test_read_form_llm_error_raises_clear_actionable_error(tmp_path, monkeypatch):
    import pytest
    from amber import bids
    from amber.llm import LLMError
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    form = tmp_path / "form.txt"
    form.write_text("Package: Test\nS1 Item", encoding="utf-8")
    b1 = tmp_path / "b1.txt"
    b1.write_text("Base total: $100", encoding="utf-8")

    class BrokenLLM:
        provider, model, switched = "groq", "m", []
        def __init__(self):
            from amber.llm import Meter
            self.meter = Meter()
        def json(self, *_a, **_k):
            raise LLMError("groq HTTP 429: limit reached")

    with pytest.raises(LLMError, match="Could not read bid form.*Check your API key"):
        bids.level_bids(str(form), {"A": str(b1)}, llm=BrokenLLM())
