# Track 03 judging criteria: what to inspect

Amber turns one equipment purchase into a source-linked buyer decision. Start with the [fictional pump package](DEMO_SCRIPT.md) in the no-key demo, then use this map to inspect the code and recorded evidence. This page makes no mock jury score.

| Criterion | What the judge can inspect | Reproducible evidence |
|---|---|---|
| **Accuracy** | P's $41,800 base and cited $2,350 diffuser add produce a $44,150 comparable price; Q is $46,900; R remains unpriced. The 72% efficiency clause and P's 69% offer appear on their cited pages. | `tests/test_bids.py`, `tests/test_package_buyer.py`, `tests/test_submission_boundaries.py`; [first-run and regression record](RESULTS.md) |
| **Customer value** | One comparison names the offer to pursue, blockers, next actor, delivery range and draft supplier questions. The web result, Excel bid tab and printable report carry the same decision. | `amber/package.py`, `amber/workbook.py`, `amber/report.py`; saved fictional pump result in `docs/demo/` |
| **Trustworthiness** | Findings carry a status, confidence, source page and exact quote. The code verifies quotes and keeps unresolved money, quantity, technical and delivery evidence visible for a person. Award stays with the buyer. | `amber/schema.py`, `amber/verify.py`, `amber/bids.py`, `amber/checks.py`; `tests/test_verify.py`, `tests/test_web.py` |
| **Build quality** | Nine typed MCP tools, a no-key MCP demo, a no-key saved web demo and per-run model, token, cost and latency records. | `scripts/demo_mcp_client.py`, `tests/test_server.py`, README Quick start; **441 passed, 7 skipped** on a clean copy |

The [evaluation record](RESULTS.md) distinguishes first unseen runs from saved-reading replays and lists the full denominators. The [contest checklist](REQUIREMENTS_CHECKLIST.md) tracks submission deliverables; the demo video remains to be recorded.
