"""The base price is voted across the three readings of a bid, like the scope cells.
Invented bid text and numbers only."""

from amber import bids
from amber.docs import Document, Page
from amber.llm import LLM

BID_TEXT = ("Harbor Pumps quotation\nBase total: $20,000\nAlternate base total, painted finish: $19,000\n"
            "Alternate base total, galvanized finish: $21,000\nDuplex pump skid with controls.\n")
QUOTES = {20000: "Base total: $20,000", 19000: "Alternate base total, painted finish: $19,000",
          21000: "Alternate base total, galvanized finish: $21,000", None: None}
FORM = {"scope": [{"id": "S1", "item": "Duplex pump skid"}]}


class Scripted(LLM):
    def __init__(self, bases):
        super().__init__(provider="ollama")
        self.bases, self.bid_reads = list(bases), 0

    def json(self, system, _user, **_kwargs):
        if system == bids.CHECK_SYSTEM:
            return {"checks": []}
        base = self.bases[self.bid_reads % len(self.bases)]
        self.bid_reads += 1
        return {"bidder": "Harbor Pumps", "base_total": base, "base_quote": QUOTES[base], "currency": "USD",
                "items": [{"scope_id": "S1", "status": "included", "quote": "Duplex pump skid with controls."}],
                "lead_time": {}, "terms": []}


def _read(monkeypatch, bases):
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    return bids.read_bid(Scripted(bases), Document("bid", "bid.txt", [Page(1, BID_TEXT)]), FORM)


def test_a_missing_first_base_is_outvoted_by_two_agreeing_readings(monkeypatch):
    b = _read(monkeypatch, [None, 20000, 20000])
    assert b["base_total"] == 20000
    assert b["base_citation"]["quote"] == "Base total: $20,000"


def test_two_agreeing_base_prices_outvote_a_different_first_reading(monkeypatch):
    b = _read(monkeypatch, [19000, 20000, 20000])
    assert b["base_total"] == 20000 and "20,000" in b["base_citation"]["quote"]


def test_three_different_base_prices_leave_the_bid_unpriced_for_the_buyer(monkeypatch):
    b = _read(monkeypatch, [19000, 20000, 21000])
    assert b["base_total"] is None
    assert "readings" in b["base_price_issue"]


def test_two_readings_without_a_price_keep_the_bid_unpriced(monkeypatch):
    b = _read(monkeypatch, [None, None, 20000])
    assert b["base_total"] is None
