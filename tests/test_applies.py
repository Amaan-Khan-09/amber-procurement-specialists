"""Clauses for another size are set aside openly; open items come with the nearest line and the right next step."""
import pytest

from amber import applies, docs, submittal
from amber.spec import Clause

ROW = {"tag": "T-7A", "item": "75 kVA dry-type distribution transformer", "transformer_kva": "75"}


def left(text, row=ROW):
    return not applies.split([Clause("2.1", "", text, 1, 2)], row)[0]


@pytest.mark.parametrize("text,aside", [
    ("1. 9 kVA and Less: 37 dBA.", True), ("2. 30 to 50 kVA: 42 dBA.", True), ("3. 51 to 150 kVA: 47 dBA.", False), ("4. 151 to 300 kVA: 52 dBA.", True),
    ("F. Taps for Transformers 3 to 24 kVA: One 5 percent tap above.", True), ("G. Taps for Transformers 25 kVA and Larger: Two taps.", False),
    ("C. Taps for transformers smaller than 3 kVA: One tap.", True), ("A. Transformers 75 kVA and smaller: wall brackets.", False),
    ("A. For transformers smaller than 75 kVA, provide brackets.", True),
    ("A. For motors 100 kW and larger, provide a heater.", False),          # a size of something else
    ("A. Motors rated 100 kVA and larger: soft start.", False), ("A. Rating: 500 kVA.", False), ("A. Provide 500 kVA or larger.", False),
    ("A. Test units: comply with 500 kVA and larger practice.", False)])
def test_only_clauses_that_open_with_another_size_are_set_aside(text, aside):
    assert left(text) is aside


def test_without_a_scheduled_size_every_clause_is_checked():
    assert not left("1. 9 kVA and Less: 37 dBA.", {"tag": "X"}) and not left("1. 9 kVA and Less: 37 dBA.", {**ROW, "transformer_kva": ""})


def test_clauses_under_a_set_aside_clause_go_with_it_and_keep_the_reason():
    cl = [Clause("2.1.A", "", "A. Units 300 kVA and larger:", 1, 2), Clause("2.1.A.1", "", "1. Provide lifting eyes.", 1, 2), Clause("2.1.B", "", "B. Gray.", 1, 2)]
    keep, out = applies.split(cl, ROW)
    assert [c.locator for c in keep] == ["2.1.B"] and [o["locator"] for o in out] == ["2.1.A", "2.1.A.1"] and "75" in out[1]["why"]


def test_an_open_item_shows_the_nearest_line_and_goes_to_the_supplier():
    doc = docs.Document("offer", "offer.pdf", pages=[docs.Page(1, "Weight 500 lb\nSound levels below NEMA standards\nUL 1561")])
    req = {"req_id": "R01", "locator": "2.3.M", "requirement": "Sound level at least 3 dBA below NEMA ST 20",
           "spec_citation": {"doc_id": "s", "page": 1, "quote": "Sound level: 3 dBA below", "match": "exact"},
           "conditions": [{"cid": "R01a", "attribute": "sound_level_reduction", "kind": "numeric", "op": ">=", "value": 3, "unit": "dBA"}]}
    f = submittal.decide_all([req], {"R01a": {"cid": "R01a", "stated": False}}, doc)[0][0]
    assert f.citations[1].quote == "Sound levels below NEMA standards" and f.citations[1].locator == "nearest line"
    assert f.status.value == "unclear" and f.data["next_action"].startswith("Supplier") and "not an answer" in f.why
