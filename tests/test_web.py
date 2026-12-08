"""The manager web page: local only, never shows a key, reads only the data folder, keeps held-out documents sealed,
reuses saved results instead of spending tokens, and records a person's decisions beside the result."""
import json

import pytest
from starlette.testclient import TestClient

from amber import web


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(web, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(web, "WEB", tmp_path / "runs" / "web")
    monkeypatch.setattr(web, "UPLOADS", tmp_path / "uploads")
    (tmp_path / "runs").mkdir()
    web._jobs.clear()
    return TestClient(web.app)


def test_page_and_state_never_expose_a_key(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_secret_value_123")
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret_456")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    page = client.get("/")
    assert page.status_code == 200 and "Amber procurement specialists" in page.text
    s = client.get("/api/state")
    assert s.status_code == 200
    text = s.text
    assert "secret" not in text and "gsk_" not in text and "sk-or" not in text
    providers = {p["id"]: p["available"] for p in s.json()["providers"]}
    assert providers["groq"] and providers["openrouter"]
    assert not providers["gemini"]  # an explicit key is required for the paid model


def test_custom_provider_appears_only_when_configured_and_never_exposes_its_key(client, monkeypatch):
    monkeypatch.setenv("AMBER_CUSTOM_BASE_URL", "https://models.example.test/v1")
    monkeypatch.setenv("AMBER_CUSTOM_API_KEY", "private-example-key")
    monkeypatch.setenv("AMBER_CUSTOM_MODEL", "my-json-model")
    monkeypatch.setenv("AMBER_CUSTOM_INPUT_USD_PER_M", "2")
    monkeypatch.setenv("AMBER_CUSTOM_OUTPUT_USD_PER_M", "8")
    response = client.get("/api/state")
    providers = {p["id"]: p["available"] for p in response.json()["providers"]}
    assert providers["custom"]
    assert "private-example-key" not in response.text
    monkeypatch.delenv("AMBER_CUSTOM_OUTPUT_USD_PER_M")
    providers = {p["id"]: p["available"] for p in client.get("/api/state").json()["providers"]}
    assert not providers["custom"]


def test_gemini_key_makes_explicit_web_selection_available(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "private-gemini-key")
    response = client.get("/api/state")
    providers = {p["id"]: p["available"] for p in response.json()["providers"]}
    assert providers["gemini"]
    assert "private-gemini-key" not in response.text


def test_refuses_files_outside_the_data_folder(client):
    r = client.post("/api/run", json={"tool": "level_bids", "args": {"bid_form": "../.env", "bids": {}}})
    assert r.status_code == 400 and "data folder" in r.json()["error"]


def test_own_project_review_uses_uploaded_documents_without_alpha_schedule(client, tmp_path, monkeypatch):
    data = tmp_path / "data"
    (data / "uploads" / "specs").mkdir(parents=True)
    (data / "uploads" / "submittals").mkdir(parents=True)
    spec = data / "uploads" / "specs" / "mine.pdf"
    sub = data / "uploads" / "submittals" / "offer.pdf"
    spec.write_bytes(b"%PDF-1.4\n")
    sub.write_bytes(b"%PDF-1.4\n")
    monkeypatch.setattr(web, "DATA", data)
    monkeypatch.setattr(web, "_sealed", lambda: set())
    kw, files = web._prepare("check_submittal", {"spec": "uploads/specs/mine.pdf",
                                               "submittal": "uploads/submittals/offer.pdf",
                                               "own_project": True})
    assert kw["schedule_path"] is None and kw["checklist"] is None
    assert files == [spec, sub]


def test_refuses_an_unknown_provider():
    with pytest.raises(web.BadRequest, match="provider not offered"):
        web._llm("unknown-service")


def test_held_out_documents_stay_sealed_until_their_final_run(client, tmp_path, monkeypatch):
    monkeypatch.setattr(web, "EXAMPLES", tmp_path / "no-examples")  # as before any final run existed
    sealed = web._sealed()
    assert sealed, "held-out set 2 has no run yet, so it must be sealed"
    doc = sorted(sealed)[0]
    r = client.post("/api/run", json={"tool": "check_submittal", "args": {"spec": web.PRESET["spec"], "submittal": doc, "tag": "GEN-A"}})
    assert r.status_code == 400 and "held-out" in r.json()["error"]
    assert doc not in client.get("/api/state").json()["files"]["submittals"]


def test_delivery_runs_instantly_then_reopens_from_the_saved_result(client):
    args = {"as_of": "2026-12-01"}
    first = client.post("/api/run", json={"tool": "assess_delivery_risk", "args": args}).json()
    assert first["cached"] is False and first["result_id"].startswith("web:")
    again = client.post("/api/run", json={"tool": "assess_delivery_risk", "args": args}).json()
    assert again == {"result_id": first["result_id"], "cached": True}
    res = client.get(f"/api/results/{first['result_id']}").json()
    assert res["result"]["tool"] == "assess_delivery_risk" and res["result"]["findings"]
    saved = client.get("/api/state").json()["saved"]
    assert any(m["id"] == first["result_id"] for m in saved)


def test_review_decisions_are_saved_beside_the_result(client):
    rid = client.post("/api/run", json={"tool": "assess_delivery_risk", "args": {"as_of": "2026-12-01"}}).json()["result_id"]
    fid = client.get(f"/api/results/{rid}").json()["result"]["findings"][0]["id"]
    r = client.post(f"/api/results/{rid}/review", json={"finding": fid, "decision": "agree", "note": "checked the PO"})
    assert r.status_code == 200 and r.json()["reviews"][fid]["decision"] == "agree"
    assert client.get(f"/api/results/{rid}").json()["reviews"][fid]["note"] == "checked the PO"
    assert client.post(f"/api/results/{rid}/review", json={"finding": fid, "decision": "approve it all"}).status_code == 400
    assert client.post(f"/api/results/{rid}/review", json={"finding": "nope", "decision": "agree"}).status_code == 400
    assert client.post(f"/api/results/{rid}/review", json={"finding": fid, "decision": "clear"}).json()["reviews"] == {}


def test_committed_examples_open_without_any_run(client):
    saved = {m["id"]: m for m in client.get("/api/state").json()["saved"]}
    assert "example:package_GEN" in saved and saved["example:package_GEN"]["source"] == "example in the repo"
    res = client.get("/api/results/example:package_GEN").json()["result"]
    assert res["tool"] == "run_package_review" and res["result"]["follow_ups"]
    assert client.get("/api/results/example:package_GEN/report").status_code == 200


def test_result_ids_cannot_escape_the_runs_folder(client):
    for rid in ("runs:../../.env", "web:..%2F..%2Fx", "other:G2", "web:index"):
        assert client.get(f"/api/results/{rid}").status_code == 404


def test_upload_accepts_pdf_and_txt_only(client):
    bad = client.post("/api/upload", data={"kind": "bids"}, files={"file": ("x.exe", b"MZ...", "application/octet-stream")})
    assert bad.status_code == 400
    fake = client.post("/api/upload", data={"kind": "submittals"}, files={"file": ("x.pdf", b"not a pdf", "application/pdf")})
    assert fake.status_code == 400
    ok = client.post("/api/upload", data={"kind": "bids"}, files={"file": ("../../B5 email.txt", b"Bid: $1", "text/plain")})
    assert ok.status_code == 200 and ok.json()["path"] == "uploads/bids/B5_email.txt"
    assert (web.UPLOADS / "bids" / "B5_email.txt").read_bytes() == b"Bid: $1"


def test_upload_rejects_unreadable_pdf_before_a_review_starts(client):
    bad = client.post("/api/upload", data={"kind": "specs"},
                      files={"file": ("broken.pdf", b"%PDF-1.7\nnot a document", "application/pdf")})
    assert bad.status_code == 400
    assert "PDF" in bad.json()["error"]
    assert not (web.UPLOADS / "specs" / "broken.pdf").exists()

    import pymupdf

    with pymupdf.open() as pdf:
        pdf.new_page()  # a valid scanned/blank page is still a readable PDF
        valid = pdf.tobytes()
    ok = client.post("/api/upload", data={"kind": "specs"},
                     files={"file": ("scanned.pdf", valid, "application/pdf")})
    assert ok.status_code == 200


def test_upload_missing_field_and_empty_file_have_clear_errors(client):
    empty = client.post("/api/upload", data={"kind": "bids"},
                        files={"file": ("empty.txt", b"", "text/plain")})
    assert empty.status_code == 400 and "empty" in empty.json()["error"]
    missing = client.post("/api/upload", files={"file": ("bid.txt", b"Bid text", "text/plain")})
    assert missing.status_code == 400 and "what it is" in missing.json()["error"]


def test_failed_model_call_is_visible_without_a_partial_saved_result(client, monkeypatch):
    from amber.llm import LLMError, Meter

    def rate_limited(*_args):
        raise LLMError("groq HTTP 429: rate limit reached")

    monkeypatch.setattr(web, "_call", rate_limited)
    job = {"state": "running", "tool": "level_bids", "label": "two bids", "t0": 0,
           "meter": Meter(), "provider": "groq"}
    web._jobs["rate-limited"] = job
    web._worker(job, "level_bids", {}, None, "partial", {"args": {}})

    shown = client.get("/api/jobs/rate-limited")
    assert shown.status_code == 200
    assert shown.json()["state"] == "error"
    assert "HTTP 429" in shown.json()["error"]
    assert shown.json()["result_id"] is None
    assert not (web.WEB / "partial.json").exists()


def test_follow_up_drafts_from_a_saved_command_line_run(client):
    run = {"tool": "level_bids", "result": {"package": "P", "scope": [{"id": "S7", "item": "Rigging"}]},
           "findings": [{"id": "F-B1-S7", "claim": "B1 S7: excluded", "status": "deviates", "confidence": 0.9, "needs_human": False,
                         "why": "excluded", "citations": [{"doc_id": "b1", "page": 1, "locator": "", "quote": "Rigging by others.",
                                                          "match": "exact", "ocr": False}],
                         "data": {"bid": "B1", "scope_id": "S7", "scope_status": "excluded"}}],
           "needs_human": [], "run": {"models": [], "latency_ms": 0}}
    (web.RUNS / "BLX.json").write_text(json.dumps(run), encoding="utf-8")
    d = client.post("/api/results/runs:BLX/drafts", json={}).json()["drafts"]
    assert len(d) == 1 and "Rigging by others." in d[0]["body"]


def test_source_viewer_highlights_the_quote_on_the_cited_page(client):
    r = client.get("/api/source", params={"doc": "26-32-13-engine-generators-alpha", "page": 3,
                                          "q": "shall be rated for the continuous standby capacity (kW and kVA at 0.8 PF)"})
    assert r.status_code == 200
    out = r.json()
    assert out["kind"] == "pdf" and out["page"] == 3 and out["found"] >= 1 and out["image"].startswith("data:image/png;base64,")


def test_source_viewer_marks_the_cited_row_and_links_the_website(client):
    out = client.get("/api/source", params={"doc": "leadtime-evidence", "q": "", "loc": "LT-002 (1500-2000 kW)"}).json()
    assert out["kind"] == "table" and len(out["hl"]) == 1
    assert out["rows"][out["hl"][0]][0] == "LT-002"
    assert all(u.startswith("https://") for u in out["links"].values())


def test_source_viewer_and_originals_refuse_unknown_or_sealed_documents(client):
    for doc in ("../.env", "nope", "C:/Windows/win.ini"):
        assert client.get("/api/source", params={"doc": doc}).status_code == 404
        assert client.get(f"/api/file/{doc}").status_code == 404
    for rel in web._sealed():  # held-out documents stay unseen until their final run
        from amber.docs import doc_id_for
        assert client.get("/api/source", params={"doc": doc_id_for(rel)}).status_code == 404
    orig = client.get("/api/file/26-32-13-engine-generators-alpha")
    assert orig.status_code == 200 and orig.headers["content-type"] == "application/pdf"


def test_overview_needs_no_model(client, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    o = client.get("/api/overview").json()
    assert o["rows"] and all(r["arrival"]["P50"] and r["citations"] for r in o["rows"])


def test_a_held_out_document_is_sealed_exactly_until_its_final_run_is_committed(client):
    from pathlib import Path
    sealed = web._sealed()
    seen_sealed = 0
    for k in web.KEYS.glob("[GU][0-9]*.json"):
        case = json.loads(k.read_text(encoding="utf-8"))
        rel = Path(case["submittal"]).relative_to("data").as_posix()
        has_run = (web.EXAMPLES / k.name).exists() or (web.RUNS / k.name).exists()
        if case["split"] == "heldout":
            assert (rel in sealed) == (not has_run), k.name
            seen_sealed += rel in sealed
        else:
            assert rel not in sealed
    assert seen_sealed == len(sealed)  # nothing else is hidden


def test_proof_tab_reproduces_the_readme_numbers_from_the_saved_runs(client):
    web._proof_cache.clear()
    P = client.get("/api/proof").json()
    assert (P["sets"]["1"]["n"], P["sets"]["1"]["correct"]) == (58, 34)  # held-out set 1, before the fixes
    assert (P["sets"]["2"]["n"], P["sets"]["2"]["correct"]) == (42, 28)  # held-out set 2
    assert P["sets"]["2"]["auto_correct"] == P["sets"]["2"]["auto_total"] == 11
    assert (P["sets"]["3"]["n"], P["sets"]["3"]["correct"]) == (42, 32)  # held-out set 3: fresh documents, run once
    assert (P["sets"]["3"]["auto_correct"], P["sets"]["3"]["auto_total"]) == (14, 15)
    assert P["fabrications"] in (0, None)  # None only when the datasheets are not downloaded
    assert P["bids"]["cells"] == 44 and P["bids"]["award_withheld"] and P["bids"]["rank_ok"]
    assert P["bids"]["second_run"]["cells"] == 44 and P["bids"]["second_run"]["award_withheld"]  # a second reading of the same bids
    assert all(c["result_id"].startswith(("runs:", "example:")) for c in P["cases"])


def test_results_carry_the_independent_readers_verdicts_without_changing_any_verdict(client):
    r = client.get("/api/results/example:G7").json()
    cr = r["cross_read"]
    assert len(cr) == 21 and all(set(x) >= {"verdict", "agrees", "model"} for x in cr.values())
    by_id = {f["id"]: f for f in r["result"]["findings"]}
    assert all(x["agrees"] == (x["verdict"] == by_id[i]["status"]) for i, x in cr.items())
    pkg = client.get("/api/results/example:package_GEN").json()["cross_read"]
    assert {i.split("/")[0] for i in pkg} == {"submittal:B1", "submittal:B2", "submittal:B3", "submittal:B4"}
    # B2's 66-page package was read on selected pages only: it shows what that reading quoted, never "not found"
    assert all(x["verdict"] in ("complies", "deviates") for i, x in pkg.items() if i.startswith("submittal:B2"))


def test_the_proof_tab_reports_what_the_independent_reader_tells_us(client):
    web._proof_cache.clear()
    C = client.get("/api/proof").json()["cross"]
    assert C["n"] == 247 and len(C["documents"]) == 12  # held-out sets 4 and 5 added 26 Nov
    assert (C["handed_agrees"]["n"], C["handed_agrees"]["right"]) == (93, 78)  # agreement sorts what a person must look at
    assert (C["handed_disagrees"]["n"], C["handed_disagrees"]["right"]) == (87, 41)
    # agreement is not proof: G9 R09 was decided alone, the reader agreed, and both were wrong (a rating that needs an unmarked option)
    assert (C["auto_agrees"]["n"], C["auto_agrees"]["right"]) == (54, 53)
    assert (C["unclear_with_concrete_reader"]["n"], C["unclear_with_concrete_reader"]["right"]) == (40, 15)  # it never overrules
    assert (C["unclear_with_reader_missing"]["n"], C["unclear_with_reader_missing"]["right"]) == (25, 18)
def test_fictional_source_bundle_is_publishable_in_static_demo():
    from amber import demo
    assert demo.is_own(demo.DATA / "fictional" / "source.pdf")


def test_static_demo_prefers_committed_fictional_source_over_local_upload(tmp_path, monkeypatch):
    from amber import demo
    from amber.docs import doc_id_for
    root = tmp_path / "data"
    original = root / "fictional" / "source.txt"
    uploaded = root / "uploads" / "bids" / "source.txt"
    original.parent.mkdir(parents=True)
    uploaded.parent.mkdir(parents=True)
    original.write_text("committed source", encoding="utf-8")
    uploaded.write_text("local upload", encoding="utf-8")
    monkeypatch.setattr(demo, "DATA", root)
    assert demo._source_index()[doc_id_for(original)] == original


def test_static_demo_has_downloadable_package_workbook(tmp_path):
    from amber import demo
    demo.build(tmp_path)
    assert (tmp_path / "workbooks" / "example__fictional_pump_2026-12-05_06c113b.xlsx").is_file()
def test_web_bid_prices_use_bid_currency():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "amber/web_index.html").read_text(encoding="utf-8")
    assert 'const money = (x, currency = "USD")' in source
    assert "money(v.base, v.currency)" in source
    assert "money(v.adjusted, v.currency)" in source
    assert "money(r.leveled_cost, r.currency)" in source


def test_saved_review_counts_are_named_as_in_app_decisions():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    for path in (root / "amber/web_index.html", root / "docs/demo/index.html"):
        source = path.read_text(encoding="utf-8")
        assert "Your saved decisions" in source
        assert "A second AI model checked selected findings; the team reviewed project results." in source
        assert '"<th>Your saved decisions</th>"' not in source
        assert "Open a result to record Your saved decisions" in source


def test_public_copy_credits_team_review_without_claiming_external_key_review():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    assert "G. Bhanu Teja reviewed the project results" in (root / "README.md").read_text(encoding="utf-8")
    for relative in ("amber/web_index.html", "docs/demo/index.html"):
        assert "Individual findings are not human-verified." in (root / relative).read_text(encoding="utf-8")
    assert "G. Bhanu Teja" in (root / "README.md").read_text(encoding="utf-8")
    assert "no independent external review of the answer keys" in (root / "README.md").read_text(encoding="utf-8").lower()
    for relative in ("amber/web_index.html", "docs/demo/index.html"):
        source = (root / relative).read_text(encoding="utf-8")
        assert '<span class="b ok">Cross-checked</span>' in source
        assert '<span class="b ok">Reviewed</span>' not in source
        assert "Flagged for buyer</th>" not in source


def test_saved_result_lists_show_project_review_without_item_review_counts():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "amber/web_index.html").read_text(encoding="utf-8")
    assert "For a person</th>" not in source
    assert "Flagged for buyer</th>" not in source
    assert '<th class="n">Findings</th>' in source
    assert '<th>Your saved decisions</th>' not in source


def test_delivery_hero_names_late_groups_and_click_shows_forecast_evidence():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "amber/web_index.html").read_text(encoding="utf-8")
    assert "Delivery alert:" in source
    assert "high.length} of ${rows.length}" in source
    assert "openDeliverySource(r)" in source
    assert "Forecast range" in source and "Need on site" in source
    assert "modeled estimate" in source


def test_saved_manufacturer_citation_opens_excerpt_without_downloaded_pdf(monkeypatch):
    from starlette.testclient import TestClient
    from amber import web

    monkeypatch.setattr(web, "_source_path", lambda _doc: None)
    response = TestClient(web.app).get("/api/source", params={
        "doc": "cummins-dqkab-submittal-csdg", "page": 13,
        "q": "KW rating: 2000 standby", "loc": "",
    })
    assert response.status_code == 200
    assert response.json()["kind"] == "quote"
