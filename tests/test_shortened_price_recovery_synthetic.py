"""A model sometimes shortens a priced table row with "...". The row is recovered only when it is
unique, ends in exactly the quoted amount, starts with the quoted words and agrees on currency.
Invented layouts and numbers only."""

from amber.bids import read_bid
from amber.docs import Document, Page

ROW = "Compressor package 12,500 3 37,500"
TABLE = "Base offer\nUnit price Qty Extended\n" + ROW + "\nTerms"


class Reader:
    def __init__(self, amount, quote):
        self.amount, self.quote = amount, quote

    def json(self, *_args, **_kwargs):
        return {"base_total": self.amount, "base_quote": self.quote, "items": [], "terms": [], "lead_time": {}}


def _base(text, amount, quote):
    return read_bid(Reader(amount, quote), Document("bid", "bid.txt", [Page(1, text)]), {"scope": []})["base_total"]


def test_positive_control_recovers_the_unique_matching_row():
    assert _base(TABLE, 37500, "Compressor package ... 37,500") == 37500


def test_row_ending_in_a_different_figure_is_rejected():
    assert _base(TABLE.replace("12,500 3 37,500", "12,500 3 37,400"), 37500, "Compressor package ... 37,500") is None


def test_matching_figure_only_on_a_neighbouring_line_is_rejected():
    split = TABLE.replace(ROW, "Compressor package 12,500 3\n37,500")
    assert _base(split, 37500, "Compressor package ... 37,500") is None


def test_two_candidate_rows_with_the_figure_stay_unresolved():
    two = TABLE.replace(ROW, ROW + "\nCompressor package spare 12,500 3 37,500")
    assert _base(two, 37500, "Compressor package ... 37,500") is None


def test_quote_prefix_not_on_the_page_is_dropped():
    assert _base(TABLE, 37500, "Chiller package ... 37,500") is None
    assert _base(TABLE, 37500, "... 37,500") is None


def test_different_currency_or_a_unit_basis_is_rejected():
    usd = TABLE.replace("Unit price Qty Extended", "Unit price (USD) Qty Extended (USD)")
    assert _base(usd, 37500, "Compressor package ... 37,500") == 37500  # control: same table, no currency named
    assert _base(usd, 37500, "Compressor package ... EUR 37,500") is None
    assert _base(usd, 37500, "Compressor package ... €37,500") is None
    assert _base(TABLE, 37500, "Compressor package ... 37,500 per set") is None


def test_quote_that_adds_a_column_header_word_still_matches_its_row():
    assert _base(TABLE, 37500, "Compressor package 12,500 Qty 3 37,500") == 37500
    assert _base(TABLE, 37500, "Compressor package 12,500 Qty 3 Extended 37,500") == 37500
    # any other change to the row still fails
    assert _base(TABLE, 37400, "Compressor package 12,500 Qty 3 37,400") is None
    assert _base(TABLE, 37500, "Compressor package spare 12,500 Qty 3 37,500") is None
    assert _base(TABLE, 37500, "Compressor package 12,500 Qty 4 37,500") is None
