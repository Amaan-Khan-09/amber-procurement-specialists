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


def test_wrong_clause_response_is_retried_before_safe_handoff():
    class Reader:
        def __init__(self): self.calls = 0
        def json(self, _system, _user, **kwargs):
            self.calls += 1
            if "retry wrong-clause" in kwargs.get("purpose", ""):
                return {"requirements": [{"req_id": "R01", "requirement": "weatherproof",
                                           "quote": "2.1 The enclosure shall be weatherproof.",
                                           "conditions": [{"kind": "text", "attribute": "enclosure",
                                                           "terms": ["weatherproof"], "match": "all"}]}]}
            return {"requirements": [{"req_id": "R01", "requirement": "weatherproof",
                                       "quote": "2.2 Wrong clause",
                                       "conditions": [{"kind": "text", "attribute": "enclosure",
                                                       "terms": ["weatherproof"], "match": "all"}]}]}

    reader = Reader()
    doc = Document("spec", "spec.pdf", pages=[Page(1, "2.1 The enclosure shall be weatherproof.\n2.2 Wrong clause")])
    reqs = _structure_requirements(reader, doc, {}, "")
    assert reader.calls >= 2
    assert reqs[0]["conditions"][0]["terms"] == ["weatherproof"]
    assert "different clause" not in reqs[0].get("error", "")


def test_duplicate_structured_clause_is_emitted_once():
    class Reader:
        def json(self, _system, _user, **_kwargs):
            return {"requirements": [
                {"req_id": "R06", "requirement": "receiver rated 150 psi",
                 "quote": "2.6 Receiver shall be rated 150 psi.", "conditions": []},
                {"req_id": "R07", "requirement": "receiver rated 150 psi",
                 "quote": "2.6 Receiver shall be rated 150 psi.", "conditions": []}]}

    doc = Document("spec", "spec.pdf", pages=[Page(1, "2.6 Receiver shall be rated 150 psi.")])
    checklist = [{"req_id": "R06", "spec_locator": "2.6", "spec_anchor": "2.6 receiver", "requirement": "receiver rated 150 psi"},
                 {"req_id": "R07", "spec_locator": "2.6", "spec_anchor": "2.6 receiver", "requirement": "receiver rated 150 psi"}]
    reqs = _structure_requirements(Reader(), doc, {}, "", checklist=checklist)
    assert len(reqs) == 1


def test_partial_requirement_structure_is_cached_for_all_bidders(tmp_path, monkeypatch):
    from amber import submittal
    monkeypatch.setattr(submittal, "REQ_CACHE", tmp_path / "requirements")

    class Reader:
        model = "test-model"
        def __init__(self): self.calls = 0
        def json(self, *_args, **_kwargs):
            self.calls += 1
            return {"requirements": [{"req_id": "R01", "requirement": "weatherproof",
                                       "quote": "2.1 The enclosure shall be weatherproof.", "conditions": []}]}

    doc = Document("spec", "spec.pdf", pages=[Page(1, "2.1 The enclosure shall be weatherproof.")])
    first_reader = Reader()
    first = submittal.structure_requirements(first_reader, doc, {"tag": "A"}, "schedule")
    assert first_reader.calls == 1 and first[0]["conditions"] == []

    class NoCall:
        model = "test-model"
        def json(self, *_args, **_kwargs): raise AssertionError("requirements regenerated per bidder")

    second = submittal.structure_requirements(NoCall(), doc, {"tag": "A"}, "schedule")
    assert second == first


def test_requirement_schema_bump_preserves_bundled_legacy_fallback():
    from pathlib import Path
    from amber.submittal import REQ_SCHEMA_VERSION, _legacy_req_cache_file
    from amber import docs
    assert REQ_SCHEMA_VERSION > 7
    spec_path = Path(__file__).resolve().parents[1] / "data" / "specs" / "26_32_13_generator_spec.pdf"
    if spec_path.exists():
        doc = docs.load(str(spec_path))
        assert _legacy_req_cache_file(doc, {}, None).name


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


def test_bom_part_number_does_not_autonomously_reject_unconfirmed_attributes():
    from amber.schema import Finding, RunInfo, ToolResult
    doc = Document("offer", "offer.pdf", pages=[Page(1, "01  PRV  (QUALITROL 201-020-01)  W/ 0.25  NPT\n" * 2)])
    cond = {"cid": "R25a", "kind": "text", "attribute": "pressure_relief_device",
            "terms": ["self-sealing", "indicator"], "match": "all",
            "requirement": "Install a self-sealing pressure relief device with an indicator"}
    offer = {"cid": "R25a", "stated": True, "values": ["QUALITROL 201-020-01"],
             "quote": "01  PRV  (QUALITROL 201-020-01)  W/ 0.25  NPT", "page": 1, "selected": True, "meets": "no"}
    d, cite, conf = _decide_condition(cond, offer, doc)
    assert cite is not None
    assert d.verdict == Verdict.unclear and conf < 0.70
    res = ToolResult(tool="check_submittal", findings=[
        Finding(id="F-R25", claim=cond["requirement"], status=d.verdict, confidence=conf, citations=[cite], why=d.why)
    ], run=RunInfo()).finalize()
    assert res.findings[0].needs_human is True


def test_fuse_and_gauge_aliases_and_drawing_only_guard_prevent_missed_escalations():
    doc = Document("offer", "offer.pdf", pages=[
        Page(1, "APPROVED SUBMITTAL\nPurchase Order 4500681596\nDRAWING NUMBER NP688905.001"),
        Page(2, "39 FLAPPER VALVE BAYONET W/ ISOLATION LINK CP 4000361C99FV\n41 TEMPERATURE GAUGE\n42 LIQUID LEVEL GAUGE"),
    ])
    fuse_cond = {"cid": "R09a", "kind": "numeric", "attribute": "assembly_voltage", "op": "==", "value": 150, "unit": "kV",
                 "requirement": "Primary fuse assembly shall be a 150-kV assembly with current-limiting fuses"}
    gage_cond = {"cid": "R29a", "kind": "text", "attribute": "alarm_contacts", "terms": ["alarm", "contacts", "gages"],
                 "match": "all", "requirement": "Provide alarm contacts for gages and thermometer as listed"}
    seismic_cond = {"cid": "R49a", "kind": "text", "attribute": "force_resistance", "terms": ["seismic", "anchorage"],
                    "match": "all", "requirement": "Design and fabricate transformers and anchorage devices to withstand static and seismic forces"}
    for cond in (fuse_cond, gage_cond, seismic_cond):
        d, _, conf = _decide_condition(cond, {"cid": cond["cid"], "stated": False}, doc)
        assert d.verdict == Verdict.unclear and conf < 0.70, (cond["cid"], d.verdict, conf)


def test_deviates_next_action_and_deduplicated_why():
    doc = Document("offer", "offer.pdf", pages=[Page(1, "Insulation system: 180 C.\nOverload: <125% for <=10 minutes.")])
    reqs = [
        {"req_id": "R01", "locator": "2.4", "requirement": "Insulation >= 220 C",
         "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.4", "quote": "Insulation >= 220 C"},
         "conditions": [{"cid": "R01a", "kind": "numeric", "attribute": "insulation", "op": ">=", "value": 220, "unit": "°C"}]},
        {"req_id": "R02", "locator": "2.3", "requirement": "Overload >= 125% for 10 min",
         "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.3", "quote": "Overload >= 125% for 10 min"},
         "conditions": [
             {"cid": "R02a", "kind": "numeric", "attribute": "overload_pct", "op": ">=", "value": 125, "unit": "%"},
             {"cid": "R02b", "kind": "numeric", "attribute": "overload_min", "op": ">=", "value": 10, "unit": "min"},
         ]},
    ]
    offers = {
        "R01a": {"cid": "R01a", "stated": True, "values": [180], "unit": "°C", "quote": "Insulation system: 180 C.", "page": 1, "meets": "no"},
        "R02a": {"cid": "R02a", "stated": True, "values": ["<125%"], "unit": "%", "quote": "Overload: <125% for <=10 minutes.", "page": 1, "meets": "yes"},
        "R02b": {"cid": "R02b", "stated": True, "values": ["<=10"], "unit": "min", "quote": "Overload: <125% for <=10 minutes.", "page": 1, "meets": "yes"},
    }
    findings, _ = decide_all(reqs, offers, doc)
    assert findings[0].status == Verdict.deviates
    assert "No action needed" not in findings[0].data["next_action"]
    assert "resolve deviation" in findings[0].data["next_action"]
    assert findings[1].why.count("is an upper bound") == 1


def test_leader_dots_same_attr_sharing_and_conflicting_doc_numeric_escalation():
    from amber.verify import match_level, reads_as_one
    row = "Exciter ..................................................... Brushless, PMG excited"
    doc = Document("offer", "offer.pdf", pages=[
        Page(1, f"{row}\nEngine Speed .......... 1800 rpm\nVoltage Regulation .......... ½%, No load to full load\n",
             raw=f"{row}\nEngine Speed .......... 1800 rpm\nVoltage Regulation .......... ½%, No load to full load\n"),
        Page(2, "CONTROL PANEL\n1% Voltage regulation\nFrequency Regulation ........ ± 1/4%",
             raw="CONTROL PANEL\n1% Voltage regulation\nFrequency Regulation ........ ± 1/4%"),
    ])
    assert match_level(row, doc.page(1).text) == "exact"
    from amber.verify import verify
    c = verify(doc, row, 1)
    assert c and reads_as_one(doc, c) is True
    # Verbatim omitted "..." not on page must remain segments & not read as one
    stitched = verify(doc, "Exciter ... PMG excited", 1)
    assert stitched and stitched.match == "segments" and reads_as_one(doc, stitched) is False

    # Same-attribute requirements share cleanly; conflicting P2 0.5% vs P2/P4 1% escalates <=0.5%
    reqs = [
        {"req_id": "R22", "locator": "2.2.C.7", "requirement": "Speed <= 1800 rpm",
         "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.2.C.7", "quote": "Speed <= 1800 rpm"},
         "conditions": [{"cid": "R22a", "kind": "numeric", "attribute": "engine_speed", "op": "<=", "value": 1800, "unit": "rpm"}]},
        {"req_id": "R56", "locator": "2.3.B", "requirement": "Rated speed <= 1800 rpm",
         "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.3.B", "quote": "Rated speed <= 1800 rpm"},
         "conditions": [{"cid": "R56a", "kind": "numeric", "attribute": "rated_engine_speed", "op": "<=", "value": 1800, "unit": "rpm"}]},
        {"req_id": "R30", "locator": "2.2.D.1", "requirement": "Voltage bandwidth <= 3%",
         "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.2.D.1", "quote": "Voltage bandwidth <= 3%"},
         "conditions": [{"cid": "R30a", "kind": "numeric", "attribute": "steady_state_voltage_operational_bandwidth", "op": "<=", "value": 3, "unit": "%"}]},
        {"req_id": "R222", "locator": "2.7.N", "requirement": "Voltage regulation <= 0.5%",
         "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.7.N", "quote": "Voltage regulation <= 0.5%"},
         "conditions": [{"cid": "R222a", "kind": "numeric", "attribute": "steady_state_voltage_regulation", "op": "<=", "value": 0.5, "unit": "%"}]},
    ]
    offers = {
        "R22a": {"cid": "R22a", "stated": True, "values": [1800], "unit": "rpm", "quote": "Engine Speed .......... 1800 rpm", "page": 1, "meets": "yes"},
        "R56a": {"cid": "R56a", "stated": True, "values": [1800], "unit": "rpm", "quote": "Engine Speed .......... 1800 rpm", "page": 1, "meets": "yes"},
        "R30a": {"cid": "R30a", "stated": True, "values": [0.5], "unit": "%", "quote": "Voltage Regulation .......... ½%, No load to full load", "page": 1, "meets": "yes"},
        "R222a": {"cid": "R222a", "stated": True, "values": [0.5], "unit": "%", "quote": "Voltage Regulation .......... ½%, No load to full load", "page": 1, "meets": "yes"},
    }
    from amber.submittal import _flag_shared_evidence
    _flag_shared_evidence(reqs, offers)
    findings, _ = decide_all(reqs, offers, doc)
    by_id = {f.id: f for f in findings}
    assert by_id["F-R22"].status == Verdict.complies and by_id["F-R22"].confidence >= 0.70
    assert by_id["F-R56"].status == Verdict.complies and by_id["F-R56"].confidence >= 0.70
    assert by_id["F-R30"].status == Verdict.complies and by_id["F-R30"].confidence >= 0.70
    assert by_id["F-R222"].status == Verdict.unclear and by_id["F-R222"].confidence < 0.70


def test_closed_approved_manufacturer_conflict_and_multi_cond_deviation():
    doc = Document("offer", "offer.pdf", pages=[
        Page(1, "Manufacturer ........ MITSUBISHI\nTotal Harmonic Distortion ........ Max 3½% (MIL-STD705B)\nTIF ........ Max 50"),
    ])
    reqs = [
        {"req_id": "R02", "locator": "2.1.A", "requirement": "Approved manufacturers: Caterpillar, Kohler, Cummins, MTU",
         "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.1.A",
                           "quote": "Approved manufacturers: Caterpillar, Kohler, Cummins, or MTU"},
         "conditions": [{"cid": "R02a", "kind": "text", "attribute": "approved_manufacturers",
                         "terms": ["Caterpillar", "Kohler", "Cummins", "MTU"], "match": "any"}]},
        {"req_id": "R45", "locator": "2.2.E.6", "requirement": "THD <= 2% and TIF <= 50%",
         "spec_citation": {"doc_id": "spec", "page": 1, "locator": "2.2.E.6", "quote": "THD <= 2% and TIF <= 50%"},
         "conditions": [
             {"cid": "R45a", "kind": "numeric", "attribute": "line_to_neutral_thd", "op": "<=", "value": 2.0, "unit": "%"},
             {"cid": "R45b", "kind": "numeric", "attribute": "tif", "op": "<=", "value": 50.0, "unit": "%"},
         ]},
    ]
    offers = {
        "R02a": {"cid": "R02a", "stated": True, "values": [], "quote": "Manufacturer ........ MITSUBISHI", "page": 1, "meets": "no"},
        "R45a": {"cid": "R45a", "stated": True, "values": [3.5], "unit": "%", "quote": "Total Harmonic Distortion ........ Max 3½% (MIL-STD705B)", "page": 1, "meets": "no"},
        "R45b": {"cid": "R45b", "stated": True, "values": [50.0], "unit": "%", "quote": "TIF ........ Max 50", "page": 1, "meets": "yes"},
    }
    findings, _ = decide_all(reqs, offers, doc)
    assert findings[0].status == Verdict.deviates and findings[0].confidence >= 0.70
    assert findings[1].status == Verdict.deviates and findings[1].confidence >= 0.70


def test_dedicated_available_options_page_and_metering_alias_and_up_to_short_circuit():
    doc = Document("offer", "offer.pdf", pages=[
        Page(1, "Controllers\nAPM802 Controller: output metering and display\nSustained short-circuit current of up to 300% for up to 10 seconds.",
             raw="Controllers\nAPM802 Controller: output metering and display\nSustained short-circuit current of up to 300% for up to 10 seconds."),
        Page(2, "Available Options\nExhaust Silencer, Critical (kits: PA-361625 qty. 2)\nBattery Charger",
             raw="Available Options\nExhaust Silencer, Critical (kits: PA-361625 qty. 2)\nBattery Charger"),
    ])
    sil_cond = {"cid": "R46a", "kind": "text", "attribute": "exhaust_silencer", "terms": ["critical", "silencer"], "match": "all"}
    sil_off = {"cid": "R46a", "stated": True, "values": ["Exhaust Silencer, Critical"],
               "quote": "Exhaust Silencer, Critical (kits: PA-361625 qty. 2)", "page": 2, "meets": "yes"}
    d1, _, conf1 = _decide_condition(sil_cond, sil_off, doc)
    assert d1.verdict == Verdict.unclear and conf1 < 0.70 and "choice" in d1.why

    sc_cond = {"cid": "R22a", "kind": "numeric", "attribute": "sustained_short_circuit_current", "op": ">=", "value": 300, "unit": "%"}
    sc_off = {"cid": "R22a", "stated": True, "values": [300], "unit": "%",
              "quote": "Sustained short-circuit current of up to 300% for up to 10 seconds.", "page": 1, "meets": "yes"}
    d2, _, conf2 = _decide_condition(sc_cond, sc_off, doc)
    assert d2.verdict == Verdict.unclear and conf2 < 0.70 and "up to" in d2.why

    vm_cond = {"cid": "R76a", "kind": "text", "attribute": "ac_voltmeter", "terms": ["ac voltmeter"], "match": "all"}
    d3, _, conf3 = _decide_condition(vm_cond, {"cid": "R76a", "stated": False}, doc)
    assert d3.verdict == Verdict.unclear and conf3 < 0.70 and "page(s) [1]" in d3.why


def test_prose_rescue_preserves_exact_determinism_and_guards_object_and_tif():
    doc = Document("offer", "offer.pdf", pages=[
        Page(1, "Prime rating (Max. load factor = 80%) A 10% overload capacity is available.\n"
                "Alternator with engine electronic governor and alternator AVR.",
             raw="Prime rating (Max. load factor = 80%) A 10% overload capacity is available.\n"
                 "Alternator with engine electronic governor and alternator AVR."),
        Page(2, "TIF < 50\nCovered panel NEMA 3R/IP67rated weather proof assembly\n"
                "Main line ABB UL listed circuit breaker for overload protection",
             raw="TIF < 50\nCovered panel NEMA 3R/IP67rated weather proof assembly\n"
                 "Main line ABB UL listed circuit breaker for overload protection"),
    ])
    # Empty values=[] on deterministic prose must keep exact 0.95 confidence (not overwrite with 0.65)
    eng_cond = {"cid": "R60a", "kind": "text", "attribute": "engine_control_functions", "terms": ["engine control"], "match": "all"}
    d_eng, _, conf_eng = _decide_condition(eng_cond, {"cid": "R60a", "stated": True, "values": [], "meets": "yes",
                                                       "quote": "Alternator with engine electronic governor and alternator AVR.", "page": 1}, doc)
    assert d_eng.verdict == Verdict.complies and conf_eng >= 0.70

    # Words found by code where the model found nothing are shown to a person, never approved (changed 3 Dec 2026: this
    # path approved four wrong items on an unseen datasheet). It still does not cross-approve fuel tank UL listed.
    nema_cond = {"cid": "R54a", "kind": "text", "attribute": "outdoor_control_panel_enclosure_rating",
                 "terms": ["NEMA 3R", "Type 3R"], "match": "any"}
    d_nema, cite_nema, conf_nema = _decide_condition(nema_cond, {"cid": "R54a", "stated": False}, doc)
    assert d_nema.verdict == Verdict.unclear and conf_nema < 0.70 and cite_nema.page == 2

    tank_cond = {"cid": "R41a", "kind": "text", "attribute": "fuel_tank_listing", "terms": ["UL listed"], "match": "all"}
    d_tank, _, _ = _decide_condition(tank_cond, {"cid": "R41a", "stated": False}, doc)
    assert d_tank.verdict == Verdict.missing

    # quote_only extraneous number on text attribute without contradiction escalates as unclear (not false deviates)
    mnt_cond = {"cid": "R65b", "kind": "text", "attribute": "circuit_breaker_mounting", "terms": ["mounted"], "match": "all"}
    d_mnt, _, conf_mnt = _decide_condition(mnt_cond, {"cid": "R65b", "stated": True, "values": [800], "unit": "A", "meets": "unknown",
                                                      "quote": "Main line ABB UL listed circuit breaker for overload protection", "page": 2}, doc)
    assert d_mnt.verdict == Verdict.unclear and conf_mnt < 0.70

    # TIF factor does not collide with 'load factor = 80% / 10% overload'
    tif_cond = {"cid": "R12c", "kind": "numeric", "attribute": "telephone_influence_factor", "op": "<=", "value": 40, "unit": "%"}
    d_tif, _, _ = _decide_condition(tif_cond, {"cid": "R12c", "stated": True, "values": [50], "quote": "TIF < 50", "page": 2, "meets": "no"}, doc)
    assert d_tif.verdict == Verdict.deviates and "overload" not in d_tif.why.lower()


def test_options_colon_list_after_standard_features_and_fuel_and_12v_conflicts():
    doc = Document("offer", "offer.pdf", pages=[
        Page(1, "Standard Features:\nHeavy Duty Steel Base\n\nOpen Unit\nOptions:\n• Radiator Duct Flange\n• Critical Silencer",
             raw="Standard Features:\nHeavy Duty Steel Base\n\nOpen Unit\nOptions:\n• Radiator Duct Flange\n• Critical Silencer"),
        Page(2, "Engine Data\nRecommended Fuel  Low Sulfur Diesel\nElectric Volts: DC  24\n"
                "Alternator Data\nVoltage Regulation  1.0%  0.50%\nVoltage Regulation  0.25%  0.25%",
             raw="Engine Data\nRecommended Fuel  Low Sulfur Diesel\nElectric Volts: DC  24\n"
                 "Alternator Data\nVoltage Regulation  1.0%  0.50%\nVoltage Regulation  0.25%  0.25%"),
    ])
    sil_cond = {"cid": "R48a", "kind": "text", "attribute": "muffler_type", "terms": ["critical silencer"], "match": "all"}
    d_sil, _, conf_sil = _decide_condition(sil_cond, {"cid": "R48a", "stated": True, "values": ["Critical Silencer"],
                                                      "quote": "• Critical Silencer", "page": 1, "meets": "yes"}, doc)
    assert d_sil.verdict == Verdict.unclear and conf_sil < 0.70

    fuel_cond = {"cid": "R25a", "kind": "text", "attribute": "fuel_type", "terms": ["natural gas"], "match": "all"}
    d_fuel, _, conf_fuel = _decide_condition(fuel_cond, {"cid": "R25a", "stated": True, "values": ["Low Sulfur Diesel"],
                                                         "quote": "Recommended Fuel Low Sulfur Diesel", "page": 2, "meets": "no"}, doc)
    assert d_fuel.verdict == Verdict.deviates and conf_fuel >= 0.70

    st_cond = {"cid": "R52a", "kind": "text", "attribute": "starting_system", "terms": ["12-V", "electric", "negative ground"], "match": "all"}
    d_st, _, conf_st = _decide_condition(st_cond, {"cid": "R52a", "stated": True, "values": ["24", "DC"],
                                                     "quote": "Electric Volts: DC 24", "page": 2, "meets": "no"}, doc)
    assert d_st.verdict == Verdict.deviates and conf_st >= 0.70

    vr_cond = {"cid": "R16a", "kind": "numeric", "attribute": "steady_state_voltage_regulation", "op": "<=", "value": 3, "unit": "%"}
    d_vr, _, conf_vr = _decide_condition(vr_cond, {"cid": "R16a", "stated": True, "values": [0.25, 0.5, 1.0], "unit": "%",
                                                     "quote": "Voltage Regulation 0.25% 0.25%", "page": 2, "meets": "yes"}, doc)
    assert d_vr.verdict == Verdict.complies and conf_vr >= 0.70
