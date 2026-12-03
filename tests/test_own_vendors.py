"""Vendor discovery and pre-qualification on a user's own files."""
from datetime import date

import pytest

from amber import docs, own_vendors as ov
from amber.llm import Meter

LIST = """name,manufacturers,product_classes,max_size,sells_new,branch_miles_to_site,on_time_24mo
Harbor Electric,Eaton;Cutler,switchboard;panelboard,4000,yes,40,0.9
Inland Gear,Nordswitch,switchboard,3000,yes,400,
Small Panels,Eaton,switchboard,800,yes,10,0.99
Rental Co,Eaton,switchboard,4000,no,5,0.9
Pump House,Tideline,pump,,yes,5,0.9
"""
SPEC = "PART 2 - PRODUCTS\n2.1 MANUFACTURERS\nA. Provide products by one of the following: Eaton, Siemens.\n2.2 SWITCHBOARDS\nA. Bus: copper."


@pytest.fixture
def files(tmp_path):
    (tmp_path / "v.csv").write_text(LIST, encoding="utf-8")
    (tmp_path / "s.txt").write_text(SPEC, encoding="utf-8")
    return tmp_path


def test_vendors_come_only_from_the_users_list_with_a_reason_each(files):
    r = ov.discover(files / "v.csv", "Switchboard", 2000, files / "s.txt")
    assert [x["name"] for x in r.result["ranked"]] == ["Harbor Electric", "Inland Gear"]
    top, second = r.findings[0], r.findings[1]
    assert any("Eaton" in c.quote and c.locator.startswith("2.1") for c in top.citations) and not top.needs_human
    assert second.needs_human and "engineer" in second.why
    assert {f.why.split(" ")[0] for f in r.findings if f.data.get("excluded")} == {"largest", "does", "the"}


def test_a_vendor_list_without_the_needed_columns_is_refused(files):
    (files / "bad.csv").write_text("name,phone\nA,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing: manufacturers"):
        ov.discover(files / "bad.csv", "x")


def one(kind, quote, value, op=">=", need="2000000", line=None):
    c = {"id": "Q", "text": "t", "kind": kind, "op": op, "value": need}
    doc = docs.Document("p", "p.pdf", pages=[docs.Page(1, line or quote)])
    return ov.decide(c, {"quote": quote, "value": value, "page": 1}, doc, date(2027, 11, 15), date(2026, 12, 3))["status"]


@pytest.mark.parametrize("quote,value,want", [
    ("General liability: $2 million per occurrence", "$2 million", "meets"),
    ("General liability: $2,000,000 per occurrence", "2,000,000", "meets"),
    ("General liability: $1,000,000 per occurrence", "$1,000,000", "fails"),
    ("Liability $1,000,000 per occurrence, $3,000,000 aggregate", "$3,000,000", "needs_verification"),
    ("General liability: $1,000,000 per occurrence", "$2,000,000", "needs_verification")])
def test_amounts_come_from_the_words_on_the_page(quote, value, want):
    assert one("numeric", quote, value) == want


def test_words_that_are_not_in_the_document_decide_nothing():
    assert one("numeric", "Liability $5,000,000", "$5,000,000", line="We are insured.") == "needs_verification"


@pytest.mark.parametrize("quote,want", [
    ("Certificate expires 31 December 2027", "meets"), ("Expires March 3, 2027", "needs_verification"),
    ("Expires 2028-01-01", "meets"), ("Expires 03/04/2028", "needs_verification"),
    ("Valid from 2027-01-01 to 2028-01-01", "meets"), ("Issued 2027-01-01, renewed 2028-01-01", "needs_verification")])
def test_only_one_clear_date_counts(quote, want):
    assert one("date", quote, "", need="need_date") == want


class FakeLLM:
    def __init__(self, reply):
        self.reply, self.meter = reply, Meter()

    def json(self, *a, **k):
        return self.reply


def test_prequalification_uses_the_buyers_criteria_and_asks_for_what_is_missing(files):
    (files / "c.csv").write_text("id,text,kind,op,value\nC1,EMR at most 1.0,numeric,<=,1.0\nC2,Authorization letter,attached,,\n", encoding="utf-8")
    (files / "p.txt").write_text("EMR three-year average: 0.84\nAuthorization letter: to follow\n", encoding="utf-8")
    r = ov.prequalify({"Harbor": str(files / "p.txt")}, files / "c.csv", "2026-12-03", None, FakeLLM({
        "C1": {"value": "0.84", "quote": "EMR three-year average: 0.84", "page": 1},
        "C2": {"value": "yes", "quote": "Authorization letter: to follow", "page": 1}}))
    assert r.result["vendors"]["Harbor"]["criteria"] == {"C1": "meets", "C2": "needs_verification"}
    assert r.findings[0].citations[0].locator == "row 2" and r.findings[1].needs_human
    (files / "c.csv").write_text("id,text,kind,op,value\nC1,EMR,numeric,under,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="row 2"):
        ov.load_criteria(files / "c.csv")
