"""Synthetic layouts found in live readings: a tabular scope list the model shortened,
and an alternate whose price sits at the end of the quoted row. No frozen bids or key values."""

from amber.bids import read_bid, read_form
from amber.docs import Document, Page

FORM = """Bid package X-1: Chilled water pumps

1. Scope of supply

 Item Scope item                                         Spec reference
S1   Pump sets, 2 x 40 hp, per Section 23 21 23               2.1
S2   Suction diffusers, one per pump                          2.3
S3  Start-up by manufacturer's representative                 3.2

2. Owner's leveling allowances

 Item Allowance used for leveling                             Amount (USD)
S2   Suction diffusers                                        1,100 per set
S3   Start-up                                                 2,400 lump sum
"""


class FormReader:
    """A model reply that kept only the first scope row."""

    def json(self, *_args, **_kwargs):
        return {"scope": [{"id": "S1", "item": "Pump sets, 2 x 40 hp"}], "allowances": []}


def _form(text=FORM):
    return read_form(FormReader(), Document("form", "form.txt", [Page(1, text)]))


def test_tabular_scope_rows_the_model_left_out_are_recovered():
    scope = {s["id"]: s for s in _form()["scope"]}
    assert sorted(scope) == ["S1", "S2", "S3"]
    assert scope["S2"]["item"] == "Suction diffusers, one per pump"
    assert scope["S3"]["item"] == "Start-up by manufacturer's representative"
    # the model's own row is kept as it returned it
    assert scope["S1"]["item"] == "Pump sets, 2 x 40 hp"


def test_allowance_rows_are_not_mistaken_for_scope_rows():
    scope = {s["id"]: s for s in _form()["scope"]}
    assert "Amount" not in scope["S2"]["item"] and "1,100" not in scope["S2"]["quote"]
    only_allowances = FORM.split("2. Owner's")[0].replace("S3  Start-up by manufacturer's representative                 3.2\n", "")
    assert "S3" not in {s["id"] for s in _form(only_allowances + "2. Owner's" + FORM.split("2. Owner's")[1])["scope"]}


BID = """Offer for package X-1

Base bid price: $50,000

Alternates
 A1  Extend standard 1-year warranty to 3 years, both pumps                 4,200
 A2  Spare mechanical seal kit                                               see note
"""


class BidReader:
    def __init__(self, quote, amount):
        self.quote, self.amount = quote, amount

    def json(self, *_args, purpose="", **_kwargs):
        if "second" in purpose:
            return {"checks": []}
        return {"base_total": 50000, "base_quote": "Base bid price: $50,000", "terms": [], "lead_time": {},
                "items": [{"scope_id": "S1", "status": "alternate", "quote": self.quote,
                           "alt_amount": self.amount, "alt_basis": "total"}]}


def _alt(quote, amount, text=BID):
    form = {"scope": [{"id": "S1", "item": "Warranty: 3 years parts and labor"}]}
    return read_bid(BidReader(quote, amount), Document("bid", "bid.txt", [Page(1, text)]), form)["items"]["S1"]


def test_alternate_price_at_end_of_the_quoted_row_is_verified():
    item = _alt("Extend standard 1-year warranty to 3 years, both pumps", 4200)
    assert item["alternate_verified"] is True
    assert item["citation"]["quote"].endswith("4,200")
    # a model often types a non-breaking hyphen where the page has an ordinary one
    typed = _alt("Extend standard 1‑year warranty to 3 years, both pumps", 4200)
    assert typed["alternate_verified"] is True


def test_alternate_amount_must_match_the_row_exactly():
    assert _alt("Extend standard 1-year warranty to 3 years, both pumps", 4300)["alternate_verified"] is False
    # a row with no price at its end proves nothing
    assert _alt("Spare mechanical seal kit", 4200)["alternate_verified"] is False
    # text after the amount is not a bare price column
    changed = BID.replace("both pumps                 4,200", "both pumps                 4,200 if ordered now")
    assert _alt("Extend standard 1-year warranty to 3 years, both pumps", 4200, changed)["alternate_verified"] is False
