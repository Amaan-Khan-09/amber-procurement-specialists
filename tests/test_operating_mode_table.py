"""Synthetic table-heading controls for a required standby rating."""

import pytest

from amber.docs import Document, Page
from amber.schema import Verdict
from amber.submittal import _decide_condition


@pytest.mark.parametrize("attribute,spec,unit,minimum,value,quote,page_text", [
    ("standby_apparent_power_rating_kva", "Continuous standby capacity: 2125 kVA.", "kVA", 2125,
     "2125", "Ratings 1700 (2125)",
     "Standby                       Prime\nkW (kVA)                      kW (kVA)\n"
     "Ratings 1700 (2125)           1500 (1875)"),
    ("average_fuel_consumption_full_standby_load", "Full standby load consumption <= 115 gph.", "gph", 115,
     "110", "Fuel Consumption (gph) 110",
     "Full                Full\nPERFORMANCE DATA   Standby    Prime\nFuel Consumption (gph) 110 100"),
    ("standby_apparent_power_rating_kva", "Continuous standby capacity: 2125 kVA.", "kVA", 2125,
     "2125", "kVA 2125",
     "Standby: kW 1700\nkVA 2125\nPrime: kW 1500\nkVA 1875"),
    ("average_fuel_consumption_full_standby_load", "Full standby load consumption <= 115 gph.", "gph", 115,
     "110.0", "100% 416.4 (110.0)",
     "Engine specifications    Fuel Consumption\n"
     "Manufacturer ExampleCo   Diesel, Lph (gph) at % load   Standby Rating\n"
     "Engine model EX-4         100% 416.4 (110.0)"),
])
def test_verified_standby_table_row_remains_autonomous(attribute, spec, unit, minimum, value, quote, page_text):
    op = ">=" if "power" in attribute else "<="
    req = {"kind": "numeric", "attribute": attribute, "op": op, "value": minimum,
           "unit": unit, "_spec_quote": spec}
    offer = {"stated": True, "values": [value], "unit": unit, "quote": quote,
             "page": 1, "meets": "yes"}
    decision, citation, confidence = _decide_condition(req, offer,
        Document("sheet", "sheet.txt", [Page(1, page_text, raw=page_text)]))
    assert decision.verdict == Verdict.complies
    assert citation is not None and confidence >= 0.70


def test_prime_column_does_not_clear_standby_requirement():
    req = {"kind": "numeric", "attribute": "standby_power_rating_kw", "op": ">=", "value": 200,
           "unit": "kW", "_spec_quote": "At least 200 kW standby."}
    text = "Standby         Prime\nRatings 180 kW  220 kW"
    offer = {"stated": True, "values": ["220"], "unit": "kW", "quote": "220 kW", "page": 1,
             "meets": "yes"}
    decision, _, _ = _decide_condition(req, offer, Document("sheet", "sheet.txt", [Page(1, text)]))
    assert decision.verdict == Verdict.unclear
