"""AMBER_SCOPE_READINGS sets how many times each bid is read (default 3, minimum 1). With one reading the
result is the single pre-vote reading. Invented form, bid and numbers only."""

from amber import bids
from amber.docs import Document, Page
from test_scope_reading_majority_synthetic import BID_TEXT, Scripted, _level

FORM = {"scope": [{"id": "S1", "item": "Duplex pump skid"}, {"id": "S2", "item": "Startup service"}]}


def _doc():
    return Document("bid", "bid.txt", [Page(1, BID_TEXT)])


def test_one_reading_returns_the_pre_vote_reading_unchanged(monkeypatch):
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    monkeypatch.setenv("AMBER_SCOPE_READINGS", "1")
    llm = Scripted(["included", "qualified", "excluded"])
    voted = bids.read_bid(llm, _doc(), FORM)
    single = bids._read_bid_once(Scripted(["included"]), _doc(), FORM)
    assert llm.bid_reads == 1
    assert voted == single
    assert "readings" not in voted["items"]["S2"] and "base_readings" not in voted


def test_one_reading_levels_like_the_pre_vote_path(tmp_path, monkeypatch):
    monkeypatch.setenv("AMBER_SCOPE_READINGS", "1")
    result, finding, llm = _level(tmp_path, monkeypatch, ["included", "qualified", "excluded"])
    assert llm.bid_reads == 1
    assert result["matrix"]["B1"]["S2"] == "included"
    assert "tag" not in finding.data and "readings" not in finding.data
    assert result["leveling"]["B1"]["adjusted"] == 20000


def test_reading_count_setting_has_a_floor_of_one_and_a_default_of_three(monkeypatch):
    monkeypatch.setenv("AMBER_RESULT_CACHE", "off")
    for value, reads in (("0", 1), ("-2", 1), ("2", 2), ("5", 5), ("abc", 3), ("", 3)):
        monkeypatch.setenv("AMBER_SCOPE_READINGS", value)
        llm = Scripted(["included"])
        bids.read_bid(llm, _doc(), FORM)
        assert llm.bid_reads == reads, value
    monkeypatch.delenv("AMBER_SCOPE_READINGS")
    llm = Scripted(["included"])
    bids.read_bid(llm, _doc(), FORM)
    assert llm.bid_reads == 3
