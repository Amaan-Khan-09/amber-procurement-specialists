# Amber Procure: implementation design

Amber is a construction procurement workflow for a buyer or estimator. It reads specifications, bids, product submittals and schedule evidence, then produces a cited comparison with a proposed next action. The buyer decides whether to award.

## Specialist flow

```text
Bid form + supplier bids ── level_bids ─────────────┐
Specification + product submittals ─ check_submittal ├─ run_package_review ─ buyer decision
Schedule + PO status + lead-time sources ─ delivery ┘                       ├─ web report
                                                                            ├─ Excel bid tab
                                                                            └─ draft follow-ups
```

`run_package_review` passes quoted lead times and technical resubmittal status into the delivery forecast before comparing bidders. A bidder-specific blocker stays with that bidder; unresolved package-wide evidence holds the award. Product discovery, vendor discovery and pre-qualification add specialist views over the same source-linked data. `run_case` is a resumable worked generator example.

All nine MCP tools return the shared `ToolResult` format: typed findings with status, confidence, reason, citations and a `needs_human` flag, plus a structured result and run metadata. See `amber/server.py` and `amber/schema.py`.

## Evidence and calculations

The model extracts candidate readings and quotes. `amber/verify.py` checks quoted words against the cited page. Code checks units, price and quantity evidence, alternate basis, scope coverage, model identity and dates before a reading can affect a recommendation. An unreadable or conflicting input remains an explicit buyer or engineer question.

The web app (`amber/web.py`, `amber/web_index.html`) opens the result and its sources, including PDF page highlights. `amber/report.py` renders a printable report; `amber/workbook.py` builds the Excel bid tab with formulas, blockers and next actions. The static no-key demo in `docs/demo/` uses saved fictional results.

## Models, records and validation

The default cloud reader is `gpt-oss-120b` through Groq; an optional configured OCR reader handles new scanned pages. Ollama provides an offline mode. Every run records model calls, tokens, cost and latency. Deterministic delivery calculations and output rendering use no model calls. The README lists measured cost and timing.

Project bids and schedules are fictional. Public manufacturer and industry sources are listed in [`data/SOURCES.md`](../data/SOURCES.md). The [evaluation record](RESULTS.md) separates first unseen runs, saved-reading regressions and automated tests. Optional-source checks are skipped when their public manufacturer PDFs are absent.
