"""A data sheet that tabulates several models is read only in the selected model's column or row.
The selected model comes from the submittal text (model number, tag, or the entry marked selected).
Invented model numbers, ratings and layouts only."""

from amber.docs import Document, Page
from amber.schema import Verdict
from amber.submittal import _decide_condition

OUTPUT = {"kind": "numeric", "attribute": "rated_output_kW", "op": ">=", "value": 500, "unit": "kW",
          "_spec_quote": "Rated output shall be at least 500 kW."}


def sheet(text):
    return Document("sheet", "sheet.txt", pages=[Page(1, text, raw=text)])


def offer(value, meets):
    return {"stated": True, "values": [f"{value} kW"], "unit": "kW", "selected": None,
            "quote": f"{value} kW", "page": 1, "meets": meets}


def test_reference_column_passes_but_selected_model_fails():
    doc = sheet("Selected model: KX-450. KX-520 is shown for reference.\n"
                "Rating          KX-450          KX-520 (reference)\n"
                "Rated output    480 kW          520 kW\n"
                "Voltage         480 V           480 V\n")
    d, cite, conf = _decide_condition(OUTPUT, offer(520, "yes"), doc)
    assert d.verdict == Verdict.deviates and conf >= 0.7
    assert "480 kW" in cite.quote and "Rated output" in cite.quote
    assert "KX-450" in d.why and "480 kW" in d.why


def test_selected_model_passes_while_reference_fails():
    # The pass is read from the selected column, but the earlier path did not approve: a person confirms it.
    doc = sheet("Rating          KX-560 (selected)    KX-450 (reference)\n"
                "Rated output    560 kW               450 kW\n")
    d, cite, conf = _decide_condition(OUTPUT, offer(450, "no"), doc)
    assert d.verdict == Verdict.complies and conf < 0.7
    assert "560 kW" in cite.quote and "KX-560" in d.why
    rows = sheet("Model                Rated output    Voltage\n"
                 "KX-450               450 kW          480 V\n"
                 "KX-560 (selected)    560 kW          480 V\n")
    d, cite, conf = _decide_condition(OUTPUT, offer(450, "no"), rows)
    assert d.verdict == Verdict.complies and "KX-560" in cite.quote and conf < 0.7


def test_table_pass_stays_autonomous_only_when_the_earlier_path_also_approves():
    doc = sheet("Rating          KX-560 (selected)    KX-450 (reference)\n"
                "Rated output    560 kW               450 kW\n")
    d, _, conf = _decide_condition(OUTPUT, offer(560, "yes"), doc)
    assert d.verdict == Verdict.complies and conf >= 0.7
    earlier, _, earlier_conf = _decide_condition(OUTPUT, offer(560, "yes"), doc, table=False)
    assert earlier.verdict == Verdict.complies and earlier_conf >= 0.7


def test_selected_model_not_identifiable_goes_to_a_person():
    doc = sheet("Output data\n\n\nRating          KX-450          KX-560\n"
                "Rated output    450 kW          560 kW\n\n\n")
    d, _, conf = _decide_condition(OUTPUT, offer(560, "yes"), doc)
    assert d.verdict == Verdict.unclear and conf < 0.7
    assert "selected model" in d.why


def test_similar_model_numbers_bind_exactly_or_stay_unclear():
    table = ("Rating          KX-450          KX-450A\n"
             "Rated output    450 kW          560 kW\n")
    d, cite, _ = _decide_condition(OUTPUT, offer(560, "yes"), sheet("Offered model: KX-450\n" + table))
    assert d.verdict == Verdict.deviates and "450 kW" in cite.quote and "KX-450 " in d.why + " "
    d, _, conf = _decide_condition(OUTPUT, offer(450, "no"), sheet("Offered model: KX-450A\n" + table))
    assert d.verdict == Verdict.complies and conf < 0.7  # the earlier path read 450 kW and did not approve
    d, _, conf = _decide_condition(OUTPUT, offer(560, "yes"), sheet("Offered model: KX-45\n" + table))
    assert d.verdict == Verdict.unclear and conf < 0.7
    d, _, conf = _decide_condition(OUTPUT, offer(560, "yes"),
                                   sheet("Selected model: KX-450\nSupplied model: KX-450A\n" + table))
    assert d.verdict == Verdict.unclear and conf < 0.7
