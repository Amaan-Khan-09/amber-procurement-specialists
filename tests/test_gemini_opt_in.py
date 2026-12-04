"""Gemini is only used when asked for: an outage of the default provider never switches to it by itself."""
from amber.llm import LLM


def test_no_automatic_gemini_fallback_by_default(monkeypatch):
    monkeypatch.delenv("AMBER_FALLBACK", raising=False)
    monkeypatch.setenv("GROQ_API_KEY", "x")
    monkeypatch.setenv("GEMINI_API_KEY", "y")
    assert "gemini" not in LLM(provider="groq").fallbacks


def test_a_model_that_refuses_the_thinking_setting_is_asked_again_without_it(monkeypatch):
    llm, sent = LLM(provider="gemini"), []

    class Reply:
        headers, text = {}, "INVALID_ARGUMENT"

        def __init__(self, code):
            self.status_code = code

        def json(self):
            return {"ok": True}

    monkeypatch.setattr(llm.client, "post", lambda url, headers, json: sent.append(json) or Reply(400 if "thinkingConfig" in json["generationConfig"] else 200))
    body = {"generationConfig": {"temperature": 0, "thinkingConfig": {"thinkingBudget": 0}}}
    assert llm._post("https://example.invalid", {}, body) == {"ok": True}
    assert len(sent) == 2 and sent[1]["generationConfig"] == {"temperature": 0}
