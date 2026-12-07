"""Numeric ratings must be compared at the stated operating condition."""
from amber.docs import Document, Page
from amber.schema import ToolResult, Verdict
from amber.submittal import _decide_condition, decide_all


def _read(spec_quote, offer_quote):
    req = {"kind": "numeric", "attribute": "power_rating", "op": ">=", "value": 200,
           "unit": "kW", "_spec_quote": spec_quote}
    doc = Document("offer", "offer.txt", [Page(1, offer_quote)])
    offer = {"stated": True, "values": ["220"], "unit": "kW", "quote": offer_quote,
             "page": 1, "meets": "yes"}
    return _decide_condition(req, offer, doc)[0]


def test_prime_rating_cannot_prove_required_standby_rating():
    spec = "At least 200 kW standby at 5000 ft altitude."
    assert _read(spec, "220 kW prime at 5000 ft altitude.").verdict == Verdict.unclear
    assert _read(spec, "220 kW at 5000 ft altitude.").verdict == Verdict.unclear
    assert _read(spec, "220 kW standby at 5000 ft altitude.").verdict == Verdict.complies
    assert _read(spec, "220 kW standby at 5000 ft above sea level.").verdict == Verdict.complies
    assert _read(spec, "220 kW standby at 1524 m altitude.").verdict == Verdict.complies


def test_sea_level_rating_cannot_prove_required_altitude_rating():
    spec = "At least 200 kW standby at 5000 ft altitude."
    assert _read(spec, "220 kW standby at sea level.").verdict == Verdict.unclear
    assert _read(spec, "220 kW prime at sea level; 190 kW standby at 5000 ft altitude.").verdict == Verdict.unclear
    assert _read("At least 200 kW standby, not prime, at 5000 ft altitude.",
                 "220 kW prime at 5000 ft altitude.").verdict == Verdict.unclear
    assert _read("At least 200 kW prime at 5000 ft altitude.",
                 "220 kW, not prime, at 5000 ft altitude.").verdict == Verdict.unclear


def test_missing_operating_condition_routes_to_human():
    spec = "At least 200 kW standby at 5000 ft altitude."
    quote = "220 kW prime at sea level."
    doc = Document("offer", "offer.txt", [Page(1, quote)])
    req = {"req_id": "R01", "locator": "2.1.A", "requirement": spec,
           "spec_citation": {"doc_id": "spec", "page": 1, "quote": spec, "match": "exact"},
           "conditions": [{"cid": "R01a", "kind": "numeric", "attribute": "power_rating",
                           "op": ">=", "value": 200, "unit": "kW"}]}
    offer = {"R01a": {"stated": True, "values": ["220"], "unit": "kW", "quote": quote,
                       "page": 1, "meets": "yes"}}
    finding = ToolResult(tool="check_submittal", findings=decide_all([req], offer, doc)[0]).finalize().findings[0]
    assert finding.status == Verdict.unclear and finding.needs_human


def test_numeric_capacity_uses_stated_pressure_and_voltage():
    pressure_req = {"kind": "numeric", "attribute": "airflow_capacity", "op": ">=", "value": 125,
                    "unit": "acfm", "_spec_quote": "At least 125 acfm at 125 psig."}
    voltage_req = {"kind": "numeric", "attribute": "motor_power", "op": ">=", "value": 200,
                   "unit": "kW", "_spec_quote": "At least 200 kW at 480 V."}

    def verdict(req, quote, value):
        doc = Document("offer", "offer.txt", [Page(1, quote)])
        return _decide_condition(req, {"stated": True, "values": [str(value)], "unit": req["unit"],
                                       "quote": quote, "page": 1, "meets": "yes"}, doc)[0].verdict

    assert verdict(pressure_req, "140 acfm at 100 psig.", 140) == Verdict.unclear
    assert verdict(pressure_req, "140 acfm at 125 psig.", 140) == Verdict.complies
    assert verdict(voltage_req, "220 kW at 400 V.", 220) == Verdict.unclear
    assert verdict(voltage_req, "220 kW at 480 V.", 220) == Verdict.complies
