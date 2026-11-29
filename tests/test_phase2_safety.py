"""Regressions for the exact unsafe decisions observed in the Phase 1 judge drive."""
from amber.bids import award, level, read_bid
from amber.checks import decide
from amber.docs import Document, Page
from amber.followups import draft_follow_ups
from amber.llm import LLMError
from amber.schema import Verdict
from amber.submittal import _decide_condition, _structure_requirements, decide_all


def test_ups_peak_efficiency_cannot_prove_full_load_minimum():
    words = "Efficiency: Up to 96.8% in ECO mode."
    doc = Document("ups", "ups.pdf", pages=[Page(1, words)])
    req = {"cid": "U05a", "kind": "numeric", "attribute": "efficiency_at_full_load",
           "op": ">=", "value": 96, "unit": "%"}
    offer = {"stated": True, "values": [96.8], "unit": "%", "quote": words, "page": 1, "meets": "yes"}
    d, cite, confidence = _decide_condition(req, offer, doc)
    assert cite and d.verdict == Verdict.unclear and confidence < 0.7
    assert "up to" in d.why


def test_ups_overload_upper_bound_cannot_prove_required_minimum():
    words = "Overload capacity: <125% load for ≤10 min."
    doc = Document("ups", "ups.pdf", pages=[Page(1, words)])
    req = {"cid": "U08a", "kind": "numeric", "attribute": "overload_capacity",
           "op": ">=", "value": 125, "unit": "%"}
    offer = {"stated": True, "values": ["<125%"], "unit": "%", "quote": words,
             "page": 1, "meets": "yes"}
    d, cite, confidence = _decide_condition(req, offer, doc)
    assert cite and d.verdict == Verdict.unclear and confidence < 0.7
    assert "upper bound" in d.why


def test_rating_at_wrong_ambient_cannot_prove_specified_condition():
    words = "Continuous rating: 600 kVA at 30 C ambient."
    doc = Document("transformer", "transformer.pdf", pages=[Page(1, words)])
    req = {"req_id": "R01", "requirement": "at least 500 kVA at 40 C ambient",
           "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.1",
                             "quote": "Continuous rating shall be at least 500 kVA at 40 C ambient."},
           "conditions": [{"cid": "R01a", "kind": "numeric", "attribute": "continuous_rating",
                           "op": ">=", "value": 500, "unit": "kVA"}]}
    offer = {"stated": True, "values": [600], "unit": "kVA", "quote": words, "page": 1, "meets": "yes"}
    findings, _ = decide_all([req], {"R01a": offer}, doc)
    assert findings[0].status == Verdict.unclear
    assert "at 40" in findings[0].why


def test_missing_bid_base_is_unpriced_while_quoted_zero_is_zero():
    class Reader:
        def __init__(self, answer): self.answer = answer
        def json(self, *_args, **_kwargs): return self.answer

    form = {"scope": [], "allowances": [], "quantity": 1}
    missing = Document("missing", "missing.txt", pages=[Page(1, "Price on request")])
    zero = Document("zero", "zero.txt", pages=[Page(1, "Base total: $0")])
    no_price = read_bid(Reader({"base_total": 0, "base_quote": "Price on request",
                                "items": [], "terms": []}), missing, form)
    free = read_bid(Reader({"base_total": 0, "base_quote": "Base total: $0",
                            "items": [], "terms": []}), zero, form)
    assert no_price["base_total"] is None and free["base_total"] == 0
    table = level(form, {"missing": no_price, "zero": free})
    decision = award(table, {"missing": no_price, "zero": free})
    assert table["missing"]["adjusted"] is None
    assert table["zero"]["adjusted"] == 0
    assert decision["ranked"] == ["zero"] and "missing" in decision["unpriced"]
    assert decision["auto_award"] is False


def test_model_omitted_manufacturer_clause_stays_visible_for_review():
    class Reader:
        def json(self, *_args, **_kwargs):
            return {"requirements": [{"req_id": "R01", "requirement": "rated 1200 A",
                                       "quote": "Rated current 1200 A",
                                       "conditions": [{"kind": "numeric", "attribute": "rated current",
                                                       "op": ">=", "value": 1200, "unit": "A"}]}]}

    doc = Document("switchgear", "switchgear.pdf", pages=[Page(1,
        "2.1 Rated current 1200 A\n2.2 Manufacturer shall be Acme or equal")])
    reqs = _structure_requirements(Reader(), doc, {}, "")
    assert len(reqs) == 2
    omitted = next(r for r in reqs if "Manufacturer" in r["requirement"])
    assert omitted["error"] and omitted["spec_citation"]
    findings, _ = decide_all(reqs, {}, Document("supplier", "supplier.pdf", pages=[Page(1, "No maker stated")]))
    finding = next(f for f in findings if f.data["req_id"] == omitted["req_id"])
    assert finding.status == Verdict.unclear and finding.confidence == 0
    assert finding.data["next_action"].startswith("Engineer:")


def test_short_retry_recovers_clause_omitted_from_first_requirement_batch():
    class Reader:
        def json(self, *_args, **kwargs):
            if "retry omitted" in kwargs.get("purpose", ""):
                return {"requirements": [{"req_id": "R02", "requirement": "Manufacturer needs review",
                                           "quote": "Manufacturer shall be Acme or equal",
                                           "conditions": [{"kind": "text", "attribute": "manufacturer",
                                                           "terms": ["Acme"], "match": "any"}]}]}
            return {"requirements": [{"req_id": "R01", "requirement": "rated 1200 A",
                                       "quote": "Rated current 1200 A", "conditions": []}]}

    doc = Document("switchgear", "switchgear.pdf", pages=[Page(1,
        "2.1 Rated current 1200 A\n2.2 Manufacturer shall be Acme or equal")])
    reqs = _structure_requirements(Reader(), doc, {}, "")
    assert len(reqs) == 2
    assert reqs[1]["conditions"][0]["attribute"] == "manufacturer"
    assert reqs[1]["spec_citation"]["quote"] == "Manufacturer shall be Acme or equal"


def test_clause_citation_uses_page_local_opening_across_page_break():
    class Reader:
        def json(self, *_args, **_kwargs): return {"requirements": []}
    doc = Document("spec", "spec.pdf", pages=[
        Page(1, "PART 2 - PRODUCTS\n2.1 MANUFACTURERS\nA. Approved makers:\n1. Square D; Schneider Electric."),
        Page(2, "Project footer between clauses\n2. Cutler-Hammer, Inc.; Eaton Corporation.")])
    reqs = _structure_requirements(Reader(), doc, {}, "")
    maker = next(r for r in reqs if "Square D" in r["requirement"])
    cite = maker["spec_citation"]
    assert cite and cite["page"] == 1 and "Square D" in cite["quote"]


def test_conflicting_excitation_descriptions_require_engineer():
    doc = Document("gen", "gen.pdf", pages=[Page(1, "Standard features: PMG AVR for alternator."),
                                                Page(2, "Excitation System Brushless, self-exciting")])
    condition = {"cid": "R04a", "kind": "text", "attribute": "excitation",
                 "terms": ["PMG", "permanent magnet generator"], "match": "any"}
    offer = {"stated": True, "values": ["PMG"], "quote": "PMG AVR for alternator", "page": 1,
             "meets": "yes"}
    decision, citation, confidence = _decide_condition(condition, offer, doc)
    assert decision.verdict == Verdict.unclear and confidence < 0.7
    assert citation and citation.page == 2 and "self-exciting" in citation.quote
    assert "PMG AVR" in decision.why and "page 1" in decision.why


def test_no_key_keeps_parsed_clauses_and_their_source_page():
    class Unavailable:
        def json(self, *_args, **_kwargs):
            raise LLMError("no configured model")

    spec = Document("spec", "spec.pdf", pages=[Page(1, "2.1 The enclosure shall be weatherproof.")])
    requirements = _structure_requirements(Unavailable(), spec, {}, "")
    assert len(requirements) == 1
    assert requirements[0]["error"].startswith("model unavailable")
    assert requirements[0]["spec_citation"]["page"] == 1
    findings, _ = decide_all(requirements, {}, Document("offer", "offer.pdf", pages=[]))
    assert findings[0].status == Verdict.unclear
    assert findings[0].citations[0].page == 1


def test_numeric_requirement_without_target_is_unresolved_instead_of_crashing():
    req = {"kind": "numeric", "attribute": "rated voltage", "op": ">=", "value": None, "unit": "V"}
    offer = {"values": [480], "unit": "V"}
    decision = decide(req, offer)
    assert decision.verdict == Verdict.unclear
    assert "no comparison target" in decision.why


def test_own_project_followup_uses_supplier_document_not_spec_as_recipient():
    result = {"tool": "check_submittal", "result": {"tag": "User project", "spec": "custom-spec",
                                                  "submittal": "custom-offer"},
              "findings": [{"id": "F-R01", "status": "unclear", "claim": "A rating is required",
                            "data": {"req_id": "R01", "locator": "2.1"},
                            "citations": [{"doc_id": "custom-spec", "page": 1, "quote": "A rating is required"},
                                          {"doc_id": "custom-offer", "page": 2, "quote": "Rating at 30 C"}]}]}
    draft = draft_follow_ups(result, project="User project").findings[0].data
    assert draft["to"] == "Supplier of custom-offer"
    assert draft["subject"].startswith("User project -")
    assert "custom-spec p.1" in draft["body"]
    assert "custom-offer p.2" in draft["body"]


def test_unselected_family_catalog_cannot_approve_an_available_option():
    words = ("Power Series catalog. Standard features: pentahead bolt. "
             "Optional features: copper windings. Copper windings available.")
    doc = Document("catalog", "catalog.pdf", pages=[Page(1, words)])
    condition = {"cid": "R30a", "kind": "text", "attribute": "windings", "terms": ["copper"], "match": "all"}
    offer = {"stated": True, "values": ["copper windings"], "quote": "Copper windings available", "page": 1,
             "meets": "yes"}
    decision, citation, confidence = _decide_condition(condition, offer, doc)
    assert citation and decision.verdict == Verdict.unclear and confidence < 0.7
    assert "selected model" in decision.why

    selected = Document("offer", "offer.pdf", pages=[Page(1, words + " Our quotation: selected model X with copper windings.")])
    decision2, _, _ = _decide_condition(condition, offer, selected)
    assert "product family and optional features" not in decision2.why


def test_unmarked_choice_list_cannot_be_approved_as_selected():
    words = "Enclosure choices: NEMA 1 indoor; NEMA 3R outdoor. Selection for this order is not marked."
    doc = Document("offer", "offer.pdf", pages=[Page(1, words)])
    condition = {"cid": "R31a", "kind": "text", "attribute": "enclosure_type",
                 "terms": ["NEMA", "3R"], "match": "all"}
    offer = {"stated": True, "values": ["NEMA 3R"],
             "quote": "Enclosure choices: NEMA 1 indoor; NEMA 3R outdoor.", "page": 1,
             "selected": None, "meets": "unknown"}

    decision, citation, confidence = _decide_condition(condition, offer, doc)

    assert citation and decision.verdict == Verdict.unclear
    assert confidence <= 0.5
    assert "listed as a choice" in decision.why


def test_selected_project_drawing_can_prove_a_material_conflict():
    doc = Document("offer", "offer.pdf", pages=[Page(1, """APPROVED SUBMITTAL
Purchase Order 12345
Drawing Number D-100
12GA THICK MILD STEEL CABINET
""")])
    condition = {"kind": "text", "attribute": "enclosure_material",
                 "terms": ["stainless steel"], "requirement": "stainless-steel cabinet"}
    decision, citation, confidence = _decide_condition(condition, None, doc)
    assert decision.verdict == Verdict.deviates
    assert citation and "MILD STEEL CABINET" in citation.quote
    assert confidence >= 0.9


def test_unmapped_dimension_on_selected_drawing_requires_engineer():
    doc = Document("offer", "offer.pdf", pages=[Page(1, """CUSTOMER APPROVAL
PO Number 12345
DWG NO. D-100
DIMENSIONS ARE IN INCHES
66.32 42.00 36.50 29.50
""")])
    condition = {"kind": "numeric", "attribute": "compartment_depth",
                 "op": "between", "min": 18, "max": 24, "unit": "in"}
    decision, citation, confidence = _decide_condition(condition, None, doc)
    assert decision.verdict == Verdict.unclear
    assert "drawing contains dimensions" in decision.why
    assert citation and confidence < 0.7


def test_unlabelled_drawing_number_cannot_autonomously_settle_a_dimension():
    doc = Document("offer", "offer.pdf", pages=[Page(1, """CUSTOMER APPROVAL
PO Number 12345
DWG NO. D-100
DIMENSIONS ARE IN INCHES
24.00 66.32 42.00 36.50
""")])
    condition = {"kind": "numeric", "attribute": "secondary_compartment_width",
                 "op": ">=", "value": 24, "unit": "in"}
    offer = {"stated": True, "values": [24], "unit": "in", "quote": "24.00", "page": 1,
             "selected": True, "meets": "yes"}
    decision, citation, confidence = _decide_condition(condition, offer, doc)
    assert decision.verdict == Verdict.unclear
    assert "not labelled" in decision.why
    assert citation and confidence < 0.7


def test_conditionless_named_fluid_clause_uses_selected_configuration_conflict():
    doc = Document("offer", "offer.pdf", pages=[Page(1, """APPROVED SUBMITTAL
Purchase Order 12345
Drawing Number D-100
FILLED WITH MINERAL OIL
""")])
    reqs = [{"req_id": "R01", "locator": "2.1.B", "requirement": "Use Envirotemp FR3 natural ester fluid",
             "conditions": [], "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.1.B",
                                                    "quote": "Use Envirotemp FR3 natural ester fluid"}}]
    findings, _ = decide_all(reqs, {}, doc)
    assert findings[0].status == Verdict.deviates
    assert findings[0].confidence >= 0.9
    assert any("MINERAL OIL" in c.quote for c in findings[0].citations)


def test_spaced_drawing_code_is_grounded_in_verified_quote():
    doc = Document("offer", "offer.pdf", pages=[Page(1, "MUNSELL 7GY 3.29/1.5")])
    condition = {"cid": "R40a", "kind": "text", "attribute": "paint_color",
                 "terms": ["Munsell No. 7GY3.29/1.5"], "match": "all"}
    offer = {"stated": True, "values": ["Munsell No. 7GY3.29/1.5"],
             "quote": "MUNSELL 7GY 3.29/1.5", "page": 1, "selected": True, "meets": "yes"}

    decision, citation, confidence = _decide_condition(condition, offer, doc)

    assert decision.verdict == Verdict.complies
    assert citation and confidence >= 0.7


def test_fluid_conflict_does_not_replace_missing_numeric_temperature_evidence():
    doc = Document("offer", "offer.pdf", pages=[Page(1, """APPROVED SUBMITTAL
Purchase Order 12345
Drawing Number D-100
FILLED WITH MINERAL OIL
""")])
    condition = {"kind": "numeric", "attribute": "max_winding_temp_at_base_kva",
                 "op": "<=", "value": 55, "unit": "degC",
                 "requirement": "FR3-filled transformer shall not exceed 55 deg C at base kVA"}

    decision, citation, confidence = _decide_condition(condition, None, doc)

    assert decision.verdict != Verdict.deviates
    assert not citation or "MINERAL OIL" not in citation.quote
