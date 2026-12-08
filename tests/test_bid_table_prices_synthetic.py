"""Synthetic price layouts; no frozen bids or answer-key values."""

from amber.bids import read_bid
from amber.docs import Document, Page


class Reader:
    def __init__(self, amount, quote):
        self.amount, self.quote = amount, quote

    def json(self, *_args, **_kwargs):
        return {"base_total": self.amount, "base_quote": self.quote,
                "items": [], "terms": [], "lead_time": {}}


def _bid(text, amount, quote):
    return read_bid(Reader(amount, quote), Document("bid", "bid.txt", [Page(1, text)]), {"scope": []})


def test_verified_extended_price_row_under_base_offer():
    row = "Compressor package 12,500 3 37,500"
    text = "Base offer\nUnit price Qty Extended\n" + row + "\nTerms"
    assert _bid(text, 37500, row)["base_total"] == 37500
    assert _bid(text, 37501, row)["base_total"] is None
    assert _bid(text.replace("37,500", "37,400"), 37400,
                row.replace("37,500", "37,400"))["base_total"] is None
    assert _bid(text.replace("Unit price Qty Extended\n", ""), 37500, row)["base_total"] is None


def test_verified_total_line_in_pricing_summary_before_options():
    text = ("Pricing summary\nItem USD\n1 Compressor package 88,400\n"
            "Total 88,400\nOptions (not included in total)\nO1 Extra tank 900")
    assert _bid(text, 88400, "Total 88,400")["base_total"] == 88400
    assert _bid(text, 88401, "Total 88,400")["base_total"] is None
    assert _bid(text.replace("Total 88,400\n", ""), 88400, "Total 88,400")["base_total"] is None
    assert _bid(text.replace("Pricing summary\n", ""), 88400, "Total 88,400")["base_total"] is None
    assert _bid(text, None, "Total 88,400")["base_total"] is None


def test_abbreviated_model_quote_recites_unique_verified_base_table_row():
    row = "Compressor package 12,500 3 37,500"
    text = "Base offer\nUnit price Qty Extended\n" + row + "\nTerms"
    found = _bid(text, 37500, "Compressor package ... 37,500")
    assert found["base_total"] == 37500
    assert found["base_citation"]["quote"] == row
    assert _bid(text, 37501, "Compressor package ... 37,501")["base_total"] is None
    assert _bid(text.replace(row, "Compressor package 12,500 3 37,400"),
                37500, "Compressor package ... 37,500")["base_total"] is None
    assert _bid(text.replace("Unit price Qty Extended\n", ""),
                37500, "Compressor package ... 37,500")["base_total"] is None
