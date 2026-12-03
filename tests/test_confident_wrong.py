"""Confident wrong approvals found on 3 Dec 2026: words on a datasheet taken as proof that a requirement is met.

Each test is a general form of one of them. When the evidence only names the thing, the answer goes to a person.
"""
import pytest

from amber.docs import Document, Page
from amber.schema import Verdict
from amber.submittal import _decide_condition


def _doc(text: str) -> Document:
    return Document("sheet", "sheet.pdf", pages=[Page(1, text, raw=text)])


def _text(requirement: str, *terms: str) -> dict:
    return {"cid": "R1a", "kind": "text", "attribute": "feature", "terms": list(terms), "match": "all",
            "_requirement": requirement}


def _offer(quote: str) -> dict:
    return {"stated": True, "values": [quote], "quote": quote, "page": 1, "meets": "yes"}


def _decide(requirement: str, terms: tuple, quote: str, sheet: str):
    return _decide_condition(_text(requirement, *terms), _offer(quote), _doc(sheet))


@pytest.mark.parametrize("mark", ["○", "◯", "☐"])
def test_an_item_behind_an_empty_option_mark_is_not_approved(mark):
    sheet = f"CONFIGURABLE OPTIONS\n{mark}Bypass-isolation switch"
    d, _, conf = _decide("Provide a bypass-isolation switch.", ("bypass-isolation switch",), "Bypass-isolation switch", sheet)
    assert d.verdict == Verdict.unclear and conf < 0.7


def test_the_same_item_stated_as_standard_still_passes():
    sheet = "STANDARD FEATURES\n- Bypass-isolation switch"
    d, _, conf = _decide("Provide a bypass-isolation switch.", ("bypass-isolation switch",), "Bypass-isolation switch", sheet)
    assert d.verdict == Verdict.complies and conf >= 0.7


def test_words_found_by_code_where_the_model_found_nothing_go_to_a_person():
    sheet = "Maximum Operating Ambient Temperature 122 F"
    cond = dict(_text("Control panel monitoring must display ambient temperature.", "ambient temperature"),
                attribute="ambient_temperature")
    d, cite, conf = _decide_condition(cond, {"stated": False}, _doc(sheet))
    assert d.verdict == Verdict.unclear and conf < 0.7 and cite is not None


def test_a_rating_does_not_show_that_the_panel_displays_it():
    words = "Maximum Operating Ambient Temperature 122 F"
    d, _, conf = _decide("Control panel monitoring must display ambient temperature.", ("ambient temperature",), words, words)
    assert d.verdict == Verdict.unclear and conf < 0.7 and "showing or recording" in d.why


def test_a_stated_display_still_passes():
    words = "Controller display: ambient temperature"
    d, _, _ = _decide("Control panel monitoring must display ambient temperature.", ("ambient temperature",), words, words)
    assert d.verdict == Verdict.complies


def test_a_total_count_is_not_a_count_since_last_maintenance():
    words = "Controller display: total number of transfers"
    d, _, conf = _decide("Controller shall display total number of transfers since last maintenance.",
                         ("total", "transfers"), words, words)
    assert d.verdict == Verdict.unclear and conf < 0.7 and "since last maintenance" in d.why


def test_a_list_of_codes_does_not_show_how_equipment_will_be_installed():
    words = "NEC 700, 701, 702, 708"
    d, _, conf = _decide("Electrical components shall be installed in accordance with the NEC.", ("NEC",), words, words)
    assert d.verdict == Verdict.unclear and conf < 0.7


def test_an_item_listed_only_under_if_selected_is_not_approved():
    sheet = "FUEL TANKS (If Selected)\n- Rupture Basin Alarm\n- Fuel Level"
    d, _, conf = _decide("Monitoring must include fuel level.", ("fuel level",), "Fuel Level", sheet)
    assert d.verdict == Verdict.unclear and conf < 0.7


def test_a_later_section_heading_ends_the_if_selected_section():
    sheet = "FUEL TANKS (If Selected)\n- Double Wall\nCONTROL SYSTEM\n- Isochronous Governor Control"
    d, _, _ = _decide("Governor shall be isochronous.", ("isochronous",), "Isochronous Governor Control", sheet)
    assert d.verdict == Verdict.complies
