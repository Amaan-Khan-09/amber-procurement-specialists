"""Units without a definition, rounding in unit conversion, 'one kind or the other', how many, and a spent allowance."""
import pytest

from amber import checks, docs, submittal
from amber.llm import LLMError, unavailable
from amber.schema import ToolResult, Verdict


def num(op, value, unit):
    return {"kind": "numeric", "op": op, "value": value, "unit": unit}


@pytest.mark.parametrize("req,offer,verdict", [
    (num("<=", 14.5, "sones"), {"values": ["16.2"], "unit": "sones"}, Verdict.deviates),
    (num("<=", 14.5, "sones"), {"values": ["13"], "unit": "sone"}, Verdict.complies),
    (num(">=", 80, "CRI"), {"values": ["70"], "unit": "cri"}, Verdict.deviates),
    (num("<=", 14.5, "sones"), {"values": ["60"], "unit": "dBA"}, Verdict.unclear),      # never across kinds
    (num(">=", 80, "xyzzy"), {"values": ["90"], "unit": "plugh"}, Verdict.unclear)])
def test_a_unit_is_compared_only_with_itself(req, offer, verdict):
    assert checks.decide(req, offer).verdict == verdict


@pytest.mark.parametrize("value,unit,verdict", [
    ("82", "C", Verdict.unclear), ("81", "C", Verdict.deviates), ("82.0", "C", Verdict.deviates), ("83", "C", Verdict.complies),
    ("179.6", "F", Verdict.deviates)])
def test_short_only_by_the_rounding_of_a_converted_number_goes_to_a_person(value, unit, verdict):
    d = checks.decide(num(">=", 180, "°F"), {"values": [value], "unit": unit})
    assert d.verdict == verdict
    if verdict == Verdict.unclear:
        assert "179.6" in d.why


def test_a_percent_sign_is_printed_once():
    assert "2.5% does not" in checks.decide(num("==", 5, "%"), {"values": ["2.5%"], "unit": "%"}).why


def finding(clause, conds, line, **offer):
    doc = docs.Document(doc_id="d", path="d.txt", sha256="0", pages=[docs.Page(1, line)])
    req = {"req_id": "R01", "locator": "2.1", "requirement": clause, "spec_citation": {"doc_id": "s", "page": 1, "quote": clause, "match": "exact"},
           "conditions": conds}
    offers = {c["cid"]: {"cid": c["cid"], "stated": True, "quote": line, "page": 1, "meets": "yes", **offer} for c in conds}
    return ToolResult(tool="t", findings=submittal.decide_all([req], offers, doc)[0]).finalize().findings[0]


DRIVE = [{"cid": "R01a", "attribute": "drive_type", "kind": "text", "terms": ["direct", "drive"], "match": "all"},
         {"cid": "R01b", "attribute": "drive_type", "kind": "text", "terms": ["belt"], "match": "any", "prohibited": True}]


def test_naming_the_other_kind_shows_the_banned_kind_is_not_used():
    clause = "Drive: Direct drive. Belt drives are not permitted."
    f = finding(clause, DRIVE, "Drive arrangement  Direct drive", values=["Direct drive"])
    assert f.status == Verdict.complies and not f.needs_human
    assert finding(clause, DRIVE[1:], "Drive arrangement  Belt drive", values=["Belt drive"], meets="no").status == Verdict.deviates
    both = finding(clause, DRIVE[1:], "Direct drive or belt drive", values=["Direct drive"])
    assert both.status != Verdict.complies
    assert finding(clause, DRIVE[1:], "Motor  Premium efficiency", values=["Premium efficiency"]).needs_human


def test_the_size_of_a_tap_does_not_say_how_many_there_are():
    clause = "Two 2.5% taps above normal full capacity."
    c = [{"cid": "R01a", "attribute": "tap_percent_above", **num("==", 2.5, "%")}]
    f = finding(clause, c, "Taps % Steps  2.5%", values=["2.5%"], unit="%")
    assert f.needs_human and "asks for 2 of them" in f.why
    assert not finding(clause, c, "Taps: two 2.5% above", values=["2.5%"], unit="%").needs_human
    assert submittal.how_many("Two 2.5% taps", [{"value": 2.0}]) is None and submittal.how_many("Taps: 2.5%", []) is None


def test_a_spent_allowance_is_said_in_plain_words():
    e = LLMError('groq HTTP 429: {"error":{"message":"Rate limit reached for model in organization `org_x`"}}')
    assert "allowance ran out" in unavailable(e) and "org_x" not in unavailable(e)
    c = [{"cid": "R01a", "attribute": "insulation", "kind": "text", "terms": ["220"], "match": "all"}]
    doc = docs.Document(doc_id="d", path="d.txt", sha256="0", pages=[docs.Page(1, "x")])
    req = {"req_id": "R01", "locator": "2.1", "requirement": "r", "conditions": c}
    f = submittal.decide_all([req], {"R01a": {"cid": "R01a", "not_checked": unavailable(e)}}, doc)[0][0]
    assert f.confidence == 0 and f.data["next_action"].startswith("Reviewer: run this review again")


def shared(a, b, quote):
    reqs = [{"req_id": "R01", "conditions": [{"cid": "R01a", **a}]}, {"req_id": "R02", "conditions": [{"cid": "R02a", **b}]}]
    offers = {k: {"stated": True, "quote": quote, "values": ["x"]} for k in ("R01a", "R02a")}
    submittal._flag_shared_evidence(reqs, offers)
    return [bool(offers[k].get("shared_with")) for k in ("R01a", "R02a")]


def test_a_labelled_line_answers_every_requirement_about_its_label():
    count = {"attribute": "number_of_taps", **num(">=", 4, None)}
    words = {"attribute": "taps_configuration", "kind": "text", "terms": ["two", "below"]}
    assert shared(words, count, "Taps: 2 @ 2.5% FCAN & 4 @ 2.5% FCBN") == [False, False]
    # no label, or a label only one of them asks about: still sent to a person
    assert shared(words, count, "2 above and 4 below on all taps") == [True, True]
    thd = {"attribute": "output_thd", **num("<=", 1, "%")}
    reg = {"attribute": "voltage_regulation", **num("<=", 1, "%")}
    assert shared(reg, thd, "Regulation: +/-0.25%") == [False, True]
