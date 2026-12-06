# Kaya Track 03 submission checklist

Amber Procure enters **Track 03: Vertical Agents**, **Students division**. The repository presents one procurement workflow from specification and bids through technical and delivery checks to a buyer action. The [README](../README.md) is the judge entry point; [the saved demo](https://amaan-khan-09.github.io/amber-procurement-specialists/demo/) opens without a key.

## Working entry

| Requirement | Where to verify it |
|---|---|
| A suite of specialists whose outputs combine | `amber/package.py`: bid leveling, per-bidder submittal review and delivery forecast produce one comparison. `amber/followups.py` drafts the resulting questions. |
| Another agent can call the specialists | `amber/server.py` publishes nine MCP tools with typed inputs and `ToolResult` output schemas; `scripts/demo_mcp_client.py` calls the server over stdio without a model key. |
| Sources, confidence and human handoff | `amber/schema.py` and `amber/verify.py`; findings show the cited page, exact quote, confidence, reason and next action. The buyer approves any award. |
| More than a model call | `amber/bids.py` checks price, basis and quantity evidence; `amber/checks.py` compares typed requirements; `amber/delivery.py` computes arrival ranges; `amber/package.py` coordinates the decision. |
| Setup, models, cost and timing | README Quick start and Models, cost and time; run metadata logs provider, model, tokens, cost and latency. |
| Data and evaluation provenance | Fictional project documents are labelled; public sources are listed in [`data/SOURCES.md`](../data/SOURCES.md). [Results](RESULTS.md) keeps first unseen runs separate from regressions and automated tests. |

The no-key demo and printable outputs use saved fictional readings. A new document reading needs a configured provider. `run_case` is a worked generator example; the other document-taking specialists accept new project files. Source verification and human handoff are safeguards, and the [evaluation record](RESULTS.md) gives their measured limits.

## Round 1 deliverables

| Item | Status |
|---|---|
| Code repository and README | Ready locally; push the final commit before submission. |
| Track and division | Track 03 Vertical Agents, Students division. |
| Nine-slide deck | Prepared separately as an editable PowerPoint; [`PITCH_DECK.md`](PITCH_DECK.md) is its text outline, not the deck download. |
| Team | Mohammed Amaan Khan — CMR Institute of Technology; G. Bhanu Teja — CSE, CMR Institute of Technology. Both are students. |
| Demo video, up to five minutes | **Pending recording and upload.** Use the [pump walkthrough](DEMO_SCRIPT.md). |
