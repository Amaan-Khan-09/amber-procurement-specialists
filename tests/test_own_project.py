"""Faults found by running the tool on a project it had never seen, each kept as a general rule (not a stored answer)."""
import csv

import pytest

from amber import bids, checks, delivery, docs, spec, submittal, web
from amber.followups import draft_follow_ups
from amber.schema import Finding, ToolResult, Verdict


def text_check(terms, offered, **kw):
    return checks.decide({"kind": "text", "terms": terms, "match": "all", **kw}, {"values": [offered], "selected": True}).verdict


def doc_of(text, name="offer"):
    return docs.Document(name, f"{name}.pdf", pages=[docs.Page(1, text)])


# ------------------------------------------------------------------ class and standard codes

@pytest.mark.parametrize("terms,offered,same", [
    (["Type 1"], "NEMA 250 Type 12", False), (["NEMA", "250", "Type", "1"], "NEMA 250 Type 12", False),
    (["type 3"], "NEMA Type 3R", False), (["UL 89"], "UL 891 listed", False), (["2.5"], "12.5", False),
    (["Type 1"], "NEMA 250 Type 1", True), (["type 3r"], "NEMA-3R", True), (["UL 891"], "UL 891 2000A", True),
    (["480 volts", "3-phase"], "480 VAC, 3 Phase", True), (["tier 4"], "Tier 4F", True),
])
def test_a_code_is_compared_whole(terms, offered, same):
    assert (text_check(terms, offered) == Verdict.complies) is same


def test_counts_ignore_ratings_and_read_number_words():
    need = {"kind": "numeric", "op": ">=", "value": 4}
    assert checks.decide(need, {"values": ["Two 400 A provisions"]}).verdict == Verdict.deviates
    assert checks.decide(need, {"values": ["Six 400 A provisions"]}).verdict == Verdict.complies


def test_temperature_units_written_in_words():
    need = {"kind": "numeric", "op": ">=", "value": 104, "unit": "°F"}
    assert checks.decide(need, {"values": ["40"], "unit": "degrees C"}).verdict == Verdict.complies


# ------------------------------------------------------------------ what the model wrote for a clause is checked against it

def test_system_voltage_is_not_attached_to_an_unrelated_clause():
    stray = {"kind": "text", "attribute": "system", "terms": ["480Y/277", "3 phase", "4 wire"], "match": "all"}
    real = {"kind": "text", "attribute": "output", "terms": ["kyz", "pulse"], "match": "all"}
    kept, dropped = submittal.clean_conditions([stray, real], "C. Provide KYZ pulse output.")
    assert [c["attribute"] for c in kept] == ["output"] and len(dropped) == 1
    kept, dropped = submittal.clean_conditions([stray], "B. Nominal System Voltage: 480Y/277 V, three phase, four wire.")
    assert kept and not dropped


def test_not_permitted_is_not_turned_into_must_have():
    c = {"kind": "text", "attribute": "bus_type", "terms": ["tapered"], "match": "all"}
    kept, _ = submittal.clean_conditions([c], "H. Through Bus: Fully rated. Tapered bus is not permitted.")
    assert kept[0]["prohibited"] is True
    assert text_check(["tapered"], "Tapered in feeder sections", prohibited=True) == Verdict.deviates
    assert text_check(["tapered"], "Full length bus", prohibited=True) == Verdict.unclear


def test_when_a_clause_applies_is_not_a_requirement():
    c = {"kind": "numeric", "attribute": "breaker_rating", "op": ">=", "value": 1200, "unit": "A"}
    s = {"kind": "text", "attribute": "switch", "terms": ["indicator light"], "match": "all"}
    kept, dropped = submittal.clean_conditions([c, s], "O. For circuit breakers rated 1200 A or higher, provide a switch with indicator light.")
    assert [k["attribute"] for k in kept] == ["switch"] and dropped


def test_ambient_capability_is_a_minimum():
    c = {"kind": "numeric", "attribute": "max_ambient_temp_f", "op": "<=", "value": 104, "unit": "°F"}
    kept, _ = submittal.clean_conditions([c], "G. Suitable for operation without derating up to 104 degrees F.")
    assert kept[0]["op"] == ">="


# ------------------------------------------------------------------ decisions on the supplier's words

def decide(c, offer, line, spec_quote=""):
    c = {"cid": "R01a", "_spec_quote": spec_quote, **c}
    o = {"cid": "R01a", "stated": True, "quote": line, "page": 1, "selected": True, **offer}
    return submittal._decide_condition(c, o, doc_of(line))


def test_a_rating_listed_for_several_voltages_uses_the_one_the_clause_names():
    line = "Short circuit current rating: 65 kA at 240 V; 50 kA at 480 V"
    c = {"attribute": "short_circuit_rating_ka", "kind": "numeric", "op": ">=", "value": 65, "unit": "kA"}
    o = {"values": ["65 kA at 240 V", "50 kA at 480 V"], "unit": "kA", "meets": "yes"}
    assert decide(c, o, line, "not less than 65 kA at 480 V")[0].verdict == Verdict.deviates
    assert decide(c, o, line, "not less than 65 kA at 240 V")[0].verdict == Verdict.complies
    assert decide(c, o, line, "not less than 65 kA at 600 V")[0].verdict == Verdict.unclear


def test_exclusive_materials_conflict_but_a_less_specific_statement_does_not():
    plated = {"attribute": "bus_contact_surface", "kind": "text", "terms": ["silver-plated"], "match": "all"}
    d, _, conf = decide(plated, {"values": ["Tin-plated"], "meets": "no"}, "Bus contact surfaces: Tin-plated", "Silver-plated")
    assert d.verdict == Verdict.deviates and conf >= 0.7
    d, _, _ = decide(plated, {"values": ["Silver- or tin-plated"], "meets": "no"}, "Contact surfaces: silver plated or tin plated", "Silver-plated")
    assert d.verdict != Verdict.deviates or submittal.LIKELY in d.why
    copper = {"attribute": "bus_material", "kind": "text", "terms": ["hard-drawn copper"], "match": "all"}
    d, _, _ = decide(copper, {"values": ["Copper"], "meets": "no"}, "Bus material: Copper", "Hard-drawn copper")
    assert d.verdict == Verdict.unclear


def test_a_larger_rating_than_the_stated_one_is_not_rejected():
    c = {"attribute": "main_bus_amperage", "kind": "numeric", "op": "==", "value": 2000, "unit": "A"}
    assert decide(c, {"values": ["2500"], "unit": "A", "meets": "no"}, "Main bus: 2500 A")[0].verdict == Verdict.unclear
    assert decide(c, {"values": ["1600"], "unit": "A", "meets": "no"}, "Main bus: 1600 A")[0].verdict == Verdict.deviates


def test_a_likely_deviation_is_named_and_always_goes_to_a_person():
    req = {"req_id": "R01", "locator": "2.1", "requirement": "Shaft shall be stainless steel",
           "spec_citation": {"doc_id": "s", "page": 1, "quote": "Shaft: Stainless steel", "match": "exact"},
           "conditions": [{"cid": "R01a", "attribute": "shaft_material", "kind": "text", "terms": ["stainless"], "match": "all"}]}
    line = "Shaft: Carbon alloy"
    offers = {"R01a": {"cid": "R01a", "stated": True, "values": ["Carbon alloy"], "quote": line, "page": 1, "meets": "no"}}
    findings, _ = submittal.decide_all([req], offers, doc_of(line))
    res = ToolResult(tool="check_submittal", findings=findings).finalize()
    f = res.findings[0]
    assert f.status == Verdict.deviates and f.needs_human and f.confidence < 0.7 and f.data["likely_deviation"]


def test_an_open_answer_never_shows_high_confidence():
    f = Finding(id="F", claim="x", status=Verdict.unclear, confidence=0.95)
    assert ToolResult(tool="t", findings=[f]).finalize().findings[0].confidence <= 0.65


# ------------------------------------------------------------------ headings

def test_article_titles_are_not_requirements_but_nothing_else_is_lost():
    d = doc_of("PART 2 - PRODUCTS\n2.01 MANUFACTURERS\nA. Eaton or Siemens.\n2.02 Distribution Switchboards\nA. Bus: copper.\n"
               "2.03 SOURCE QUALITY CONTROL\n2.04 Enclosure shall be Type 1\nA. Color: gray.", "spec")
    got = [c.locator for c in spec.products(spec.parse(d))]
    assert got == ["2.01.A", "2.02.A", "2.03", "2.04", "2.04.A"]  # a title with nothing under it stays visible


# ------------------------------------------------------------------ follow-ups and bids

def test_the_buyers_schedule_is_never_called_the_suppliers_submittal():
    f = {"id": "F-R01", "status": "unclear", "claim": "65 kA at 480 V", "data": {"req_id": "R01", "locator": "2.1", "conditions": [{"why": "only some meet"}]},
         "citations": [{"doc_id": "my-spec", "page": 1, "quote": "65 kA"},
                       {"doc_id": "plant-list", "page": 1, "locator": "MSB-1 / short_circuit_ka", "quote": "short_circuit_ka = 65"},
                       {"doc_id": "my-offer", "page": 1, "quote": "50 kA at 480 V"}]}
    heading = {"id": "F-R02", "status": "unclear", "claim": "MANUFACTURERS", "data": {"req_id": "R02", "conditions": []},
               "citations": [{"doc_id": "my-spec", "page": 1, "quote": "2.01 MANUFACTURERS"}]}
    out = draft_follow_ups({"tool": "check_submittal", "result": {"spec": "my-spec", "submittal": "my-offer", "tag": "MSB-1"},
                            "findings": [f, heading]}, project="Clinic").findings
    assert [x.data["to"] for x in out] == ["Supplier of my-offer"]
    assert "50 kA at 480 V" in out[0].data["body"] and "plant-list" not in out[0].data["body"] and "MANUFACTURERS" not in out[0].data["body"]


@pytest.mark.parametrize("quote,open_", [
    ("S1: Offered per specs (price TBD).", True), ("S3: Included when base price is finalized.", True),
    ("S2 included once the diffuser size is confirmed.", True), ("S1: Included in base price.", False),
    ("Factory test included, confirmed in our base price.", False)])
def test_conditional_inclusion_is_not_a_firm_yes(quote, open_):
    assert bool(bids._CONDITIONAL.search(quote)) is open_


def test_a_bid_without_a_delivery_time_is_asked_for_one():
    lb = {"package": "P", "scope": [{"id": "S1", "item": "Pump"}], "products": {}, "terms": {}}
    fs = [{"id": "F-J-lead", "claim": "J gives no delivery time", "status": "unclear", "data": {"bid": "J", "no_lead_time": True},
           "citations": [{"doc_id": "bid-j", "page": 1, "quote": "Lead time: To be advised"}]},
          {"id": "F-J-S1", "claim": "J S1: alternate", "status": "deviates", "citations": [],
           "data": {"bid": "J", "scope_id": "S1", "scope_status": "alternate", "adjustment": None}}]
    body = draft_follow_ups({"tool": "level_bids", "result": lb, "findings": fs}).findings[0].data["body"]
    assert "delivery time in weeks" in body and "To be advised" in body and "without a price" in body


# ------------------------------------------------------------------ delivery

@pytest.mark.parametrize("section,item,cls", [
    ("26 32 13", "Generator", "diesel_genset"), ("26 32 00", "Packaged engine-generator", "diesel_genset"),
    ("262413", "Main switchboard", "lv_switchgear"), ("26 36 00", "", "ats"), ("", "Automatic transfer switch", "ats"),
    ("26 12 19", "Pad-mounted transformer", "padmount_transformer"), ("26 22 00", "Dry-type transformer", ""),
    ("23 21 23", "Chilled water pump", ""), ("26 32 13", "x", "diesel_genset")])
def test_lead_time_evidence_class(section, item, cls):
    assert delivery.equipment_class({"spec_section": section, "item": item}) == cls


# ------------------------------------------------------------------ a user's own project in the web page

OWN = {"name": "Harbor Clinic", "tag": "MSB-1", "item": "2000 A switchboard", "spec_section": "26 24 13",
       "need_on_site": "2027-11-15", "ratings": "bus_amps=2000; voltage=480Y/277"}


def test_package_and_delivery_run_on_the_users_own_item(tmp_path, monkeypatch):
    up = tmp_path / "uploads"
    for kind, name in (("bids", "form.txt"), ("bids", "a.txt"), ("bids", "b.txt"), ("specs", "spec.pdf"), ("submittals", "offer.pdf")):
        (up / kind).mkdir(parents=True, exist_ok=True)
        (up / kind / name).write_bytes(b"x")
    for f in (web.SCHEDULE, web.PO_STATUS, web.EVIDENCE):
        (tmp_path / f).parent.mkdir(exist_ok=True)
        (tmp_path / f).write_bytes((web.DATA / f).read_bytes())
    monkeypatch.setattr(web, "DATA", tmp_path)
    monkeypatch.setattr(web, "UPLOADS", up)
    monkeypatch.setattr(web, "_sealed", set)
    kw, files = web._prepare("run_package_review", {
        "bid_form": "uploads/bids/form.txt", "bids": {"A": "uploads/bids/a.txt", "B": "uploads/bids/b.txt"},
        "submittals": {"A": "uploads/submittals/offer.pdf"}, "spec": "uploads/specs/spec.pdf", "as_of": "2026-12-03", "own_project": OWN})
    assert kw["tag"] == kw["tag_group"] == "MSB-1" and kw["project"] == "Harbor Clinic" and kw["checklist"] is None
    with open(kw["schedule"], newline="", encoding="utf-8") as fh:
        assert next(csv.DictReader(fh))["bus_amps"] == "2000"
    assert all(str(tmp_path) in str(f) for f in files)
    kw, _ = web._prepare("assess_delivery_risk", {"as_of": "2026-12-03", "own_project": OWN})
    res = web._call("assess_delivery_risk", kw, None)
    assert res.findings[0].data["tag_group"] == "MSB-1" and res.findings[0].citations
    for bad in ({"tag": "../x"}, {"item": ""}, {"need_on_site": "soon"}, {"ratings": "colour=red"}):
        with pytest.raises(web.BadRequest):
            web._prepare("assess_delivery_risk", {"as_of": "2026-12-03", "own_project": {**OWN, **bad}})


# ------------------------------------------------------------------ second unseen set (a real owner's transformer section and a pump section)

def test_a_raised_zero_is_a_degree_sign(tmp_path):
    import pymupdf
    d = pymupdf.open()
    p = d.new_page()
    x = 72
    for text, size, y in (("a maximum of 115", 12, 100), ("0", 8, 96.8), ("C rise; order code 1150 C", 12, 100)):
        p.insert_text((x, y), text, fontsize=size)
        x += pymupdf.get_text_length(text, fontsize=size)
    d.save(tmp_path / "s.pdf")
    assert "115°C rise" in docs.load(tmp_path / "s.pdf").pages[0].text
    assert "order code 1150 C" in docs.load(tmp_path / "s.pdf").pages[0].text


def test_an_impossible_temperature_is_never_decided():
    c = {"attribute": "max_temp_rise", "kind": "numeric", "op": "<=", "value": 1150, "unit": "C"}
    o = {"values": ["150"], "unit": "C", "meets": "yes"}
    d, _, conf = decide(c, o, "Max Temperature Rise 150 C")
    assert d.verdict == Verdict.unclear and conf < 0.7
    assert decide({**c, "value": 115}, {**o, "meets": "no"}, "Max Temperature Rise 150 C")[0].verdict == Verdict.deviates


def test_a_list_of_names_is_one_requirement_and_a_lead_in_is_none():
    d = doc_of("PART 2 - PRODUCTS\n2.1 MANUFACTURERS\nA. Provide products by one (1) of the following:\n1. Acme Electric Corporation.\n2. Square D.\n"
               "2.2 UNITS\nA. Energy Efficiency for Units 15 kVA and Larger:\n1. Comply with TP-1.\n2. Tested to TP-2.\nB. Finish shall be:\n1. Gray.", "spec")
    got = {c.locator: c.text for c in spec.products(spec.parse(d))}
    assert list(got) == ["2.1.A", "2.2.A.1", "2.2.A.2", "2.2.B", "2.2.B.1"] and "Square D" in got["2.1.A"]


def test_a_manufacturer_is_recognised_without_its_company_suffix():
    c = {"kind": "text", "attribute": "manufacturer", "terms": ["ACME Electric Corporation", "Square D Co."], "match": "any"}
    assert submittal.clean_conditions([c], "A. Products by one of: ACME Electric Corporation, Square D Co.")[0][0]["terms"] == ["ACME Electric", "Square D"]


def test_a_maximum_the_product_must_withstand_is_not_a_cap():
    c = {"kind": "numeric", "attribute": "max_fluid_temperature", "op": "<=", "value": 225, "unit": "°F"}
    assert submittal.clean_conditions([c], "H. Maximum operating fluid temperature: 225 degrees F.")[0][0]["op"] == ">="
    assert submittal.clean_conditions([c], "H. Maximum operating fluid temperature shall not exceed 225 degrees F.")[0][0]["op"] == "<="


def test_a_clause_that_depends_on_the_drawings_is_never_decided_alone():
    line = "UL Standard UL 1561"
    req = {"req_id": "R01", "locator": "2.3.J", "requirement": "K-factor units comply with UL 1561", "if_indicated": True,
           "spec_citation": {"doc_id": "s", "page": 1, "quote": "Transformers indicated to be K-factor rated shall comply with UL 1561", "match": "exact"},
           "conditions": [{"cid": "R01a", "attribute": "standard", "kind": "text", "terms": ["UL 1561"], "match": "all"}]}
    offers = {"R01a": {"cid": "R01a", "stated": True, "values": ["UL 1561"], "quote": line, "page": 1, "meets": "yes"}}
    f = ToolResult(tool="t", findings=submittal.decide_all([req], offers, doc_of(line))[0]).finalize().findings[0]
    assert f.needs_human and submittal._IF_INDICATED.search("Transformers indicated to be K-factor rated shall comply")


def test_flow_units_are_compared():
    need = {"kind": "numeric", "op": ">=", "value": 320, "unit": "gpm"}
    assert checks.decide(need, {"values": ["320"], "unit": "gpm"}).verdict == Verdict.complies
    assert checks.decide(need, {"values": ["19"], "unit": "L/s"}).verdict == Verdict.deviates


def decided(clause, conds, offers, line):
    req = {"req_id": "R01", "locator": "2.1", "requirement": clause, "spec_citation": {"doc_id": "s", "page": 1, "quote": clause, "match": "exact"},
           "conditions": conds, "also_asks": submittal.unchecked_parts(clause, conds), "per_each": bool(submittal._PER_EACH.search(clause))}
    return ToolResult(tool="t", findings=submittal.decide_all([req], offers, doc_of(line))[0]).finalize().findings[0]


def test_the_part_after_with_must_be_shown_too():
    c = [{"cid": "R01a", "attribute": "drain_valve_diameter", "kind": "numeric", "op": "==", "value": 1, "unit": "in"}]
    line = '1" NPT DRAIN VALVE'
    o = {"R01a": {"cid": "R01a", "stated": True, "values": ["1"], "unit": "in", "quote": line, "page": 1, "meets": "yes"}}
    f = decided("Drain valve: 1 inch with sampling device.", c, o, line)
    assert f.needs_human and "sampling device" in f.why
    line += " with sampling device"
    o["R01a"]["quote"] = line
    assert "also asks" not in decided("Drain valve: 1 inch with sampling device.", c, o, line).why
    assert not submittal.unchecked_parts("Transformers shall comply with applicable standards.", c)


def test_one_for_each_needs_a_number():
    c = [{"cid": "R01a", "attribute": "parking_stand", "kind": "text", "terms": ["parking", "stand"], "match": "all"}]
    line = "PARKING STAND W/STANDOFF"
    o = {"R01a": {"cid": "R01a", "stated": True, "values": ["PARKING STAND"], "quote": line, "page": 1, "meets": "yes"}}
    assert decided("Parking stands: one for each high-voltage bushing well.", c, o, line).needs_human
    assert not decided("Parking stands.", c, o, line).needs_human
