"""A quote that states an upper bound ('± 0.4%', '< 3%') for a 'no more than' requirement is computed in code, not
left as model judgement. Only one number in the required unit may be in the quote, and the bound must be within the
limit; anything else keeps its previous handling. Invented quotes and limits only."""

from amber import submittal
from amber.docs import Document, Page
from amber.schema import RunInfo, ToolResult, Verdict

REGULATION = {"kind": "numeric", "attribute": "voltage_regulation_no_load_to_full_load", "op": "<=", "value": 1,
              "unit": "%", "_spec_quote": "Voltage regulation shall not exceed 1% from no load to full load."}
DISTORTION = {"kind": "numeric", "attribute": "voltage_thd_no_load_to_full_linear_load", "op": "<=", "value": 3,
              "unit": "%", "_spec_quote": "Total harmonic distortion shall not exceed 3%."}
OUTPUT = {"kind": "numeric", "attribute": "rated_output_kW", "op": ">=", "value": 400, "unit": "kW",
          "_spec_quote": "Rated output shall be at least 400 kW."}


def finding(cond, quote, meets="yes", unit="%"):
    doc = Document("sheet", "sheet.txt", pages=[Page(1, quote + "\n", raw=quote + "\n")])
    req = {"req_id": "R01", "requirement": cond["_spec_quote"],
           "spec_citation": {"doc_id": "spec", "page": 1, "quote": cond["_spec_quote"], "match": "exact"},
           "conditions": [{**{k: v for k, v in cond.items() if k != "_spec_quote"}, "cid": "C1"}]}
    offer = {"cid": "C1", "stated": True, "values": [], "unit": unit, "selected": None, "quote": quote, "page": 1,
             "meets": meets}
    findings, _ = submittal.decide_all([req], {"C1": offer}, doc)
    return ToolResult(tool="check_submittal", findings=findings, result={},
                      run=RunInfo(models=[], latency_ms=0)).finalize().findings[0]


def test_plus_minus_bound_within_the_limit_is_a_computed_pass():
    f = finding(REGULATION, "Voltage regulation, no load to full load   ± 0.4%")
    assert f.status == Verdict.complies and not f.needs_human
    assert "model judgement" not in f.why


def test_less_than_bound_at_the_limit_is_a_computed_pass():
    f = finding(DISTORTION, "Total harmonic distortion   < 3% no load to full linear load")
    assert f.status == Verdict.complies and not f.needs_human


def test_bound_beyond_the_limit_is_not_approved():
    f = finding(REGULATION, "Voltage regulation, no load to full load   ± 1.5%")
    assert not (f.status == Verdict.complies and not f.needs_human)


def test_two_numbers_in_the_unit_stay_with_a_person():
    f = finding(REGULATION, "Voltage regulation   ± 0.4% steady state, ± 2% transient")
    assert f.needs_human


def test_number_without_a_bound_sign_keeps_the_previous_handling():
    f = finding(REGULATION, "Voltage regulation, no load to full load   0.4%")
    assert f.needs_human


def test_model_reading_against_the_bound_goes_to_a_person():
    f = finding(REGULATION, "Voltage regulation, no load to full load   ± 0.4%", meets="no")
    assert f.status != Verdict.complies and f.needs_human


def test_at_least_requirements_are_not_touched():
    f = finding(OUTPUT, "Rated output   < 450 kW", unit="kW")
    assert not (f.status == Verdict.complies and not f.needs_human)
