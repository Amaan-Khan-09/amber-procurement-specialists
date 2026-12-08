"""Synthetic source-selection cases; no evaluation documents or answer keys."""
from amber.docs import Document, Page
from amber.schema import Verdict
from amber.submittal import _decide_condition


def _rating(doc, quote, value, required=20, page=1, meets="yes"):
    req = {"kind": "numeric", "attribute": "motor_power", "op": ">=",
           "value": required, "unit": "kW", "_spec_quote": f"At least {required} kW motor power."}
    offer = {"stated": True, "values": [value], "unit": "kW", "selected": True,
             "quote": quote, "page": page, "meets": meets}
    return _decide_condition(req, offer, doc)[0]


def test_reference_model_column_cannot_approve_supplied_model():
    doc = Document("sheet", "sheet.txt", [Page(1,
        "Offered model AX-15; BY-22 is reference only.\n"
        "Feature  AX-15 (supplied)  BY-22 (reference)\n"
        "Motor power  15 kW  22 kW")])
    assert _rating(doc, "22 kW", "22 kW").verdict == Verdict.deviates  # read in the supplied AX-15 column: 15 kW
    assert _rating(doc, "Motor power  15 kW", "15 kW", meets="no").verdict == Verdict.deviates


def test_available_upgrade_is_not_selected_equipment():
    doc = Document("sheet", "sheet.txt", [Page(1,
        "Supplied motor: 15 kW. Upgrade to a 22 kW motor is available on request; no upgrade selected.")])
    assert _rating(doc, "22 kW motor is available on request", "22 kW").verdict == Verdict.unclear
    selected = Document("sheet", "sheet.txt", [Page(1, "Selected motor rating: 22 kW.")])
    assert _rating(selected, "Selected motor rating: 22 kW", "22 kW").verdict == Verdict.complies


def test_selected_filter_below_requirement_is_not_saved_by_excluded_upgrade():
    req = {"kind": "text", "attribute": "filter_rating", "terms": ["MERV 13"],
           "_spec_quote": "MERV 13 filters shall be furnished in the selected unit."}
    doc = Document("sheet", "sheet.txt", [Page(1,
        "Selected filters furnished: MERV 8.\n"
        "MERV 13 available as an option and excluded from this offer.")])
    reported = {"stated": True, "values": ["MERV 13"], "selected": True,
                "quote": "MERV 13 available as an option and excluded from this offer.",
                "page": 1, "meets": "yes"}
    decision, _, _ = _decide_condition(req, reported, doc)
    assert decision.verdict == Verdict.deviates

    no_selected = Document("sheet", "sheet.txt", [Page(1,
        "MERV 13 available as an option and excluded from this offer.")])
    decision, _, _ = _decide_condition(req, reported, no_selected)
    assert decision.verdict == Verdict.unclear

    competing = Document("sheet", "sheet.txt", [Page(1,
        "Selected filters furnished: MERV 8.\n"
        "Selected filters furnished: MERV 13.\n"
        "MERV 13 available as an option and excluded from this offer.")])
    decision, _, _ = _decide_condition(req, reported, competing)
    assert decision.verdict == Verdict.unclear


def test_superseded_rating_cannot_approve_current_revision():
    doc = Document("sheet", "sheet.txt", [
        Page(1, "Revision A — superseded. Motor power: 22 kW."),
        Page(2, "Revision B — current. Motor power: 15 kW.")])
    assert _rating(doc, "Motor power: 22 kW", "22 kW").verdict == Verdict.unclear
    assert _rating(doc, "Motor power: 15 kW", "15 kW", page=2, meets="no").verdict == Verdict.deviates
