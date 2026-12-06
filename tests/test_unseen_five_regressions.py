"""General evidence guards from the five preserved first unseen responses."""
from amber import checks, submittal
from amber.docs import Document, Page
from amber.schema import Verdict
from amber.submittal import _decide_condition


def sheet(*pages):
    return Document("sheet", "sheet.txt", pages=[Page(i, text, raw=text) for i, text in enumerate(pages, 1)])


def test_airflow_uses_required_static_pressure_row():
    c = {"kind": "numeric", "attribute": "airflow_cfm", "op": ">=", "value": 10000, "unit": "cfm",
         "_spec_quote": "At least 10000 cfm at 2.0 in. w.g. external static pressure."}
    bad = sheet("Fan operating point External static pressure Supply airflow\n"
                "Point 1  1.0 in. w.g.  11000 cfm\nPoint 2  2.0 in. w.g.  9800 cfm")
    offer = {"stated": True, "values": ["11000", "9800"], "unit": "cfm", "selected": None,
             "quote": "11000 cfm", "page": 1, "meets": "yes"}
    decision, cite, _ = _decide_condition(c, offer, bad)
    assert decision.verdict == Verdict.deviates and "Point 2" in cite.quote
    decision, cite, _ = _decide_condition(c, dict(offer, values=["11000"]), bad)
    assert decision.verdict == Verdict.deviates and "9800 cfm" in cite.quote
    good = sheet("Point 1  1.0 in. w.g.  9800 cfm\nPoint 2  2.0 in. w.g.  11000 cfm")
    decision, cite, _ = _decide_condition(c, dict(offer, values=["11000", "9800"],
                                             quote="9800 cfm"), good)
    assert decision.verdict == Verdict.complies and "Point 2" in cite.quote


def test_equivalent_ambient_and_controlling_revision_settle_chiller_capacity():
    c = {"kind": "numeric", "attribute": "cooling_capacity_kW", "op": ">=", "value": 200, "unit": "kW",
         "_spec_quote": "At least 200 kW at 95 degrees F outdoor ambient."}
    doc = sheet("Revision 01 | superseded\nPreliminary cooling capacity: 205 kW at 35 degrees C outdoor ambient.",
                "Revision 02 | controlling\nCooling capacity delivered: 192 kW at 35 degrees C outdoor ambient.")
    offer = {"stated": True, "values": ["192 kW", "205 kW"], "unit": "kW", "selected": True,
             "quote": "Cooling capacity delivered: 192 kW at 35 degrees C outdoor ambient.",
             "page": 2, "meets": "no"}
    decision, cite, _ = _decide_condition(c, offer, doc)
    assert decision.verdict == Verdict.deviates and cite.page == 2
    good = sheet("Revision 02 | controlling\nCooling capacity delivered: 205 kW at 35 degrees C outdoor ambient.")
    decision, _, _ = _decide_condition(c, dict(offer, values=["205 kW"],
                                          quote="Cooling capacity delivered: 205 kW at 35 degrees C outdoor ambient.",
                                          page=1, meets="yes"), good)
    assert decision.verdict == Verdict.complies
    wrong_ambient = sheet("Revision 02 | controlling\nCooling capacity delivered: 205 kW at 34 degrees C outdoor ambient.")
    decision, _, _ = _decide_condition(c, dict(offer, values=["205 kW"],
                                          quote="Cooling capacity delivered: 205 kW at 34 degrees C outdoor ambient.",
                                          page=1, meets="yes"), wrong_ambient)
    assert decision.verdict == Verdict.unclear


def test_selected_enclosure_and_explicit_absent_bypass_are_conflicts():
    doc = sheet("Selected model: WF-40N. WF-40X is comparison only.\n"
                "Selected feature  WF-40N (selected)  WF-40X (comparison)\n"
                "Enclosure  NEMA Type 1  NEMA Type 12\n"
                "Factory bypass  Not installed  Installed")
    enclosure = {"kind": "text", "attribute": "enclosure", "terms": ["NEMA", "Type 12"],
                 "_spec_quote": "Enclosure: NEMA Type 12."}
    d, _, _ = _decide_condition(enclosure, {"stated": True, "values": ["NEMA Type 1", "NEMA Type 12"],
                                          "selected": True, "quote": "Enclosure  NEMA Type 1", "page": 1,
                                          "meets": "no"}, doc)
    assert d.verdict == Verdict.deviates
    d, cite, _ = _decide_condition(enclosure, {"stated": True, "values": ["NEMA Type 12"],
                                               "selected": True, "quote": "NEMA Type 12", "page": 1,
                                               "meets": "yes"}, doc)
    assert d.verdict == Verdict.unclear and "comparison-model" in d.why
    assert "NEMA Type 1" in cite.quote
    selected_good = sheet("Selected model: WF-40N.\n"
                          "Selected feature  WF-40N (selected)  WF-40X (comparison)\n"
                          "Enclosure  NEMA Type 12  NEMA Type 1")
    d, _, _ = _decide_condition(enclosure, {"stated": True, "values": ["NEMA Type 12"],
                                         "selected": True, "quote": "Enclosure  NEMA Type 12", "page": 1,
                                         "meets": "yes"}, selected_good)
    assert d.verdict == Verdict.complies
    bypass = {"kind": "text", "attribute": "bypass_assembly", "terms": ["factory-installed", "bypass"],
              "_spec_quote": "Factory-installed bypass shall be included."}
    d, _, _ = _decide_condition(bypass, {"stated": True, "values": ["Not installed", "Installed"],
                                       "selected": True, "quote": "Factory bypass  Not installed", "page": 1,
                                       "meets": "no"}, doc)
    assert d.verdict == Verdict.deviates


def test_selected_filter_rating_conflict_but_valid_filter_passes():
    c = {"kind": "text", "attribute": "filter_rating", "terms": ["MERV 13"],
         "_spec_quote": "MERV 13 filters shall be furnished in the selected unit."}
    bad = sheet("Selected filters furnished: MERV 8.\nMERV 13 available as an option and excluded.")
    d, _, _ = _decide_condition(c, {"stated": True, "values": ["MERV 8"],
                                 "quote": "Selected filters furnished: MERV 8.", "page": 1, "meets": "no"}, bad)
    assert d.verdict == Verdict.deviates
    good = sheet("Selected filters furnished: MERV 13.")
    d, _, _ = _decide_condition(c, {"stated": True, "values": ["MERV 13"],
                                 "quote": "Selected filters furnished: MERV 13.", "page": 1, "meets": "yes"}, good)
    assert d.verdict == Verdict.complies


def test_current_loop_range_is_not_negative_twenty():
    c = {"kind": "numeric", "attribute": "signal_output_current", "op": "between",
         "min": 4, "max": 20, "unit": "mA"}
    good = checks.decide(c, {"values": ["4-20 mA"], "unit": "mA"})
    assert good.verdict == Verdict.complies
    different = checks.decide(c, {"values": ["0-10 mA"], "unit": "mA"})
    assert different.verdict == Verdict.unclear


def test_unread_certificate_page_is_reviewed_before_asking_supplier():
    doc = sheet("See the signed material certificate on page 2 for the wetted electrodes.", "")
    req = {"req_id": "R02", "locator": "2.1.B", "requirement": "Wetted electrode material shall be Type 316L stainless steel.",
           "spec_citation": {"doc_id": "spec", "page": 1, "quote": "Wetted electrode material: Type 316L stainless steel.",
                             "match": "exact"},
           "conditions": [{"cid": "R02a", "kind": "text", "attribute": "wetted_electrode_material",
                          "terms": ["316L", "stainless", "steel"]}]}
    finding = submittal.decide_all([req], {"R02a": {"cid": "R02a", "stated": False}}, doc)[0][0]
    assert finding.status == Verdict.unclear
    assert "page 2" in finding.data["next_action"]
    assert finding.data["next_action"].startswith("Reviewer:")


def test_pending_drawing_without_scanned_page_still_goes_to_supplier():
    doc = sheet("Process-side connection drawing is pending approval.")
    req = {"req_id": "R04", "locator": "2.1.D", "requirement": "Process-side connection shall be 4 in. flanged.",
           "spec_citation": {"doc_id": "spec", "page": 1, "quote": "Process-side connection shall be 4 in. flanged.",
                             "match": "exact"},
           "conditions": [{"cid": "R04a", "kind": "text", "attribute": "connection",
                          "terms": ["4 in", "flanged", "process-side"]}]}
    finding = submittal.decide_all([req], {"R04a": {"cid": "R04a", "stated": False}}, doc)[0][0]
    assert finding.status == Verdict.unclear
    assert finding.data["next_action"].startswith("Supplier:")
