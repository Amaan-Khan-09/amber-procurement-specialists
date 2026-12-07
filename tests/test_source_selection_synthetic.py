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
    assert _rating(doc, "22 kW", "22 kW").verdict == Verdict.unclear
    assert _rating(doc, "Motor power  15 kW", "15 kW", meets="no").verdict == Verdict.deviates


def test_available_upgrade_is_not_selected_equipment():
    doc = Document("sheet", "sheet.txt", [Page(1,
        "Supplied motor: 15 kW. Upgrade to a 22 kW motor is available on request; no upgrade selected.")])
    assert _rating(doc, "22 kW motor is available on request", "22 kW").verdict == Verdict.unclear
    selected = Document("sheet", "sheet.txt", [Page(1, "Selected motor rating: 22 kW.")])
    assert _rating(selected, "Selected motor rating: 22 kW", "22 kW").verdict == Verdict.complies


def test_superseded_rating_cannot_approve_current_revision():
    doc = Document("sheet", "sheet.txt", [
        Page(1, "Revision A — superseded. Motor power: 22 kW."),
        Page(2, "Revision B — current. Motor power: 15 kW.")])
    assert _rating(doc, "Motor power: 22 kW", "22 kW").verdict == Verdict.unclear
    assert _rating(doc, "Motor power: 15 kW", "15 kW", page=2, meets="no").verdict == Verdict.deviates
