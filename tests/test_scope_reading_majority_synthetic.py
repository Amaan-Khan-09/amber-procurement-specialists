"""Each bid's scope cells are read three times and the majority per cell is kept. When no two readings
agree, the cell is marked qualified, tagged reading_disagreement and sent to the buyer.
Invented form, bid and numbers only."""

from amber import bids
from amber.docs import Document, Page
from amber.llm import LLM

FORM_TEXT = ("Bid form: duplex pump package\nQuantity: 1 unit\nS1 - Duplex pump skid\n"
             "S2 - Startup service, 2 days on site (Owner leveling allowance: $900 lump sum)\n")
BID_TEXT = ("Harbor Pumps quotation\nBase total: $20,000\nDuplex pump skid with controls.\n"
            "Startup service: one day on site.\nLead time: 10-12 weeks after order.\n")
FORM_REPLY = {"package": "Duplex pump package", "quantity": 1, "quantity_quote": "Quantity: 1 unit",
              "scope": [], "allowances": []}


class Scripted(LLM):
    """Answers the bid form and the second check the same way every time; the bid reading for S2
    follows the given list, one entry per reading."""

    def __init__(self, s2_statuses):
        super().__init__(provider="ollama")
        self.s2, self.bid_reads = list(s2_statuses), 0

    def json(self, system, _user, **_kwargs):
        if system == bids.FORM_SYSTEM:
            return dict(FORM_REPLY)
        if system == bids.CHECK_SYSTEM:
            return {"checks": []}
        status = self.s2[self.bid_reads % len(self.s2)]
        self.bid_reads += 1
        return {"bidder": "Harbor Pumps", "offered_product": "HP-2", "base_total": 20000,
                "base_quote": "Base total: $20,000", "currency": "USD",
                "items": [{"scope_id": "S1", "status": "included", "quote": "Duplex pump skid with controls."},
                          {"scope_id": "S2", "status": status, "quote": "Startup service: one day on site."}],
                "lead_time": {"min_weeks": 10, "max_weeks": 12, "basis": "after_order",
                              "quote": "Lead time: 10-12 weeks after order."}, "terms": []}


def _level(tmp_path, monkeypatch, s2_statuses):
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    form, bid = tmp_path / "form.txt", tmp_path / "bid.txt"
    form.write_text(FORM_TEXT, encoding="utf-8")
    bid.write_text(BID_TEXT, encoding="utf-8")
    llm = Scripted(s2_statuses)
    res = bids.level_bids(str(form), {"B1": str(bid)}, llm=llm)
    finding = next(f for f in res.findings if f.id == "F-B1-S2")
    return res.result, finding, llm


def test_three_agreeing_readings_keep_the_cell(tmp_path, monkeypatch):
    result, finding, llm = _level(tmp_path, monkeypatch, ["included", "included", "included"])
    assert llm.bid_reads == 3
    assert result["matrix"]["B1"]["S2"] == "included"
    assert finding.data.get("tag") != "reading_disagreement"
    assert result["leveling"]["B1"]["adjusted"] == 20000


def test_two_of_three_readings_decide_the_cell(tmp_path, monkeypatch):
    result, finding, llm = _level(tmp_path, monkeypatch, ["qualified", "included", "included"])
    assert llm.bid_reads == 3
    assert result["matrix"]["B1"]["S2"] == "included"
    assert finding.data.get("tag") != "reading_disagreement"
    assert result["leveling"]["B1"]["adjusted"] == 20000


def test_three_different_readings_go_to_the_buyer_as_qualified(tmp_path, monkeypatch):
    result, finding, llm = _level(tmp_path, monkeypatch, ["included", "qualified", "excluded"])
    assert llm.bid_reads == 3
    assert result["matrix"]["B1"]["S2"] == "qualified"
    assert finding.data.get("tag") == "reading_disagreement"
    assert finding.needs_human is True
    assert finding.data.get("readings") == ["included", "qualified", "excluded"]
    row = result["leveling"]["B1"]
    assert row["adjusted"] == 20900 and row["to_confirm"] == {"S2": 900.0}


def test_the_three_readings_are_cached_per_document_hash(tmp_path, monkeypatch):
    monkeypatch.setattr(bids, "RESULT_CACHE", tmp_path / "cache")
    monkeypatch.delenv("AMBER_RESULT_CACHE", raising=False)
    form = {"scope": [{"id": "S1", "item": "Duplex pump skid"}, {"id": "S2", "item": "Startup service"}]}
    llm = Scripted(["qualified", "included", "included"])
    doc = Document("bid", "bid.txt", [Page(1, BID_TEXT)])
    first = bids.read_bid(llm, doc, form)
    again = bids.read_bid(llm, Document("bid", "bid.txt", [Page(1, BID_TEXT)]), form)
    assert llm.bid_reads == 3
    assert first["items"]["S2"]["status"] == again["items"]["S2"]["status"] == "included"
    bids.read_bid(llm, Document("bid", "bid.txt", [Page(1, BID_TEXT + "Validity: 30 days.\n")]), form)
    assert llm.bid_reads == 6
