"""A saved bid extraction is reused for identical document bytes and code."""
from amber import bids
from amber.llm import LLM


def test_three_identical_bid_runs_reuse_one_extraction(tmp_path, monkeypatch):
    monkeypatch.setattr(bids, "RESULT_CACHE", tmp_path / "cache")
    monkeypatch.delenv("AMBER_RESULT_CACHE", raising=False)
    form = tmp_path / "form.txt"
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    form.write_text("One equipment package", encoding="utf-8")
    a.write_text("A base total: $100", encoding="utf-8")
    b.write_text("B base total: $120", encoding="utf-8")
    calls = []

    def read_form(_llm, _doc):
        calls.append("form")
        return {"package": "P", "quantity": 1, "scope": [], "allowances": []}

    def read_bid(_llm, doc, _form):
        calls.append(doc.doc_id)
        return {"base_total": 100 if doc.doc_id == "a" else 120,
                "currency": "USD", "items": {}, "terms": [], "lead_time": {},
                "base_citation": None, "product_citation": None}

    monkeypatch.setattr(bids, "read_form", read_form)
    monkeypatch.setattr(bids, "read_bid", read_bid)
    runs = [bids.level_bids(str(form), {"A": str(a), "B": str(b)}, llm=LLM(provider="ollama"))
            for _ in range(3)]
    assert calls == ["form", "a", "b"]
    assert [(r.result["leveling"]["A"]["adjusted"], r.result["leveling"]["B"]["adjusted"],
             r.result["award"]["ranked"]) for r in runs] == [(100, 120, ["A", "B"])] * 3
    assert "reused_saved_check" not in runs[0].result
    assert all(r.result.get("reused_saved_check") for r in runs[1:])
