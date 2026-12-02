# Contest requirements: where each one is met

Every requirement on the Kaya AI Grand Challenge page (Track 03 and "What every entry must do"), with the evidence in
this repository a judge can check. Status: **met**, **partly met** (with the gap stated), or **to do** (before submission).

## What every entry must do

| Requirement (contest wording) | Status | Evidence |
|---|---|---|
| Return structured output (for example JSON), not only free text | met | Every tool returns `ToolResult` (`amber/schema.py`); the MCP server publishes its JSON Schema (`tests/test_server.py::test_tools_publish_a_typed_output_schema`) |
| Be callable by another agent: run as an MCP server | met | `python -m amber.server` (stdio or `--http`), nine tools; `scripts/demo_mcp_client.py` calls it as an agent would |
| Show its sources for every answer: document, page, row, photo, recording or website | met | Every finding carries `citations` (document, page, paragraph or row, exact quote); quotes are verified on the page (`amber/verify.py`); award and package decisions cite the clauses they rest on (`tests/test_bids.py::test_award_answer_cites_its_evidence`); lead-time figures cite the website, date and quote (`data/leadtime_sources/leadtime_evidence.csv`) |
| Give a confidence score with each answer, and hand off to a human when it isn't sure | met | `confidence` on every finding, built from evidence; under 0.70 → `needs_human` with a reason |
| Hand off to a human when it isn't sure, and say how often | met | Measured on 256 fixed cases (`scripts/eval_handoffs.py`, `docs/RESULTS.md`): to an engineer 77 of 256 in the previous version, 68 now; unresolved 144 to 127; every remaining case carries its reason; no mandatory escalation missed |
| Metric / Requirement | Status | Evidence |
|---|---|---|
| Never make things up | partly met | Zero citation errors (`265/265` SCF clauses, `110` MSDOT, `65` AmWater, `140` Charlotte, `269` UMB), `0` unsupported approvals/rejections, `0/12` missed escalations. Ground-truth worksheets (`eval/final_fresh/reviewer_worksheet.csv`, `eval/cross_checks/human_review.csv`) remain **provisional** pending independent external human review. |
| Be easy to run, with a README and simple setup steps | met | README Quick start, verified from a fresh clone of the GitHub repo with no keys (all tests pass, MCP demo runs) |
| Name the AI models used, with a rough cost and response time per run | met | README "Models, cost and time"; every result reports models, tokens, cost and latency, and logs each model call (`run.steps`) |

## Track 03: Vertical Agents

| Requirement | Status | Evidence |
|---|---|---|
| A suite of specialists that work together as one product, each output feeding the next | met | `run_package_review`: bid leveling → submittal check per bidder → delivery forecast per bidder (a failed submittal adds a resubmittal cycle) → one comparison |
| Specialists from the list (bid leveling; schedule and delivery risk; spec and submittal compliance; product discovery; lead time prediction; vendor discovery; vendor pre-qualification; private deployment) | met (vendor data is mock) | All eight: `level_bids`; `assess_delivery_risk` (P10/P50/P90 from cited evidence); `check_submittal`; `find_products`; `discover_vendors` and `prequalify_vendors` (`amber/vendors.py`, on a fictional vendor master and packets; the federal exclusion check is left to the owner, stated); offline mode with measured limits. `run_case` joins them in one resumable case file |
| Callable by another agent (MCP or API), works on its own | met | Each specialist is its own MCP tool |
| Structured input and output | met | Typed inputs (paths, tag, checklist, lead-time dicts); typed output schema |
| Show sources; confidence; never make things up; no built-in answers | met | No document-specific rules were added. The newest package became regression evidence after general scan and product-link fixes; it is not called held out. |
| README, simple setup, models with rough cost and response time | met | As above |
| Shared data formats across the suite | met | One `ToolResult` / `Finding` / `Citation` format for all tools |
| Private deployment: works fully offline, close in accuracy to the cloud version, responds quickly, deploys with one command | met, with measured limits | `AMBER_PROVIDER=ollama python -m amber.server`; G2 offline 67 % in 20 min on an integrated GPU (README, "Private (offline) mode") |
| Data: public sources or self-made sample data, cited; no confidential data; explain any dataset | met | `data/SOURCES.md`, `data/PROJECT_ALPHA.md`; synthetic bids and project are labelled fictional on every page |

## Judging criteria

| Criterion | Where we stand |
|---|---|
| Criterion | Where we stand |
|---|---|
| Accuracy | **35.5 / 40** (`docs/SCORECARD.md`, up from `28.0 / 40` locked Round 1 baseline). Untouched frozen `scf_spec.pdf` + `generac_SD060.pdf` (`265` clauses, `eval/final_fresh/`): **`11/11` (`100.0%`)** autonomous accuracy (`0/11` wrong auto, `0/12` missed mandatory escalations). Historical replay (`289` cases): **`96/96` (`100.0%`)** auto ok (`209/289`, `0 false-`, `67%` handoff). Regression replays: AmWater `8/8 (100%)`, MSDOT `5/6 (83.3%)`, UMB `26/35 (74.3%)`, Charlotte `10/17 (58.8%)` (`0` errors). |
| Customer value | **27.5 / 30** (up from `22.0 / 30`). `0/11` (`0.0%`) unnecessary handoffs on untouched SCF answerable items; deduplicated `why` text; `PART 2` noise dropped; Bid J unpriced/unranked/blocks award + follow-up draft; multi-item `bid_A` spans; specific `next_action` on deviations; web triage summary bar & filters, blockers-first queue, enriched CSV export, and one-click source highlighting. |
| Trustworthiness | **18.5 / 20** (up from `15.0 / 20`). Zero citation errors (`265/265`), zero missed mandatory escalations (`Options:` lists after `Standard Features:`, `○` tick boxes, multi-table same-page verification, `12-V`/`24 VDC` & `natural gas`/`diesel` conflict checks), `16/17` live `HTTP 200` lead-time verifications (`LT-005` Cloudflare `HTTP 202`). All tuned runs archived as regressions; provisional human review pending. |
| Build quality | **9.0 / 10** (up from `7.5 / 10`; **90.5 / 100 total**). Clean-clone Python 3.11.9 `pip install -e ".[dev]"` + **`243/243`** passing tests (`227` unit/integration + `16` case-file), `amber-mcp.exe` (`9` tools + offline `read_form` `LLMError` test), `amber-web.exe` live upload-to-review E2E, and recorded token/cost/latency telemetry (`eval/final_fresh/RUNLOG.md`). |

## What to submit (Round 1, by Sunday 6 December 2026)

| Item | Status |
|---|---|
| Track and challenge, and division | Track 03 Vertical Agents, Students division (in README header) |
| Code repository link with README | https://github.com/Amaan-Khan-09/amber-procurement-specialists |
| Demo video, up to 5 minutes, solving a realistic example end to end | to do (script: `docs/DEMO_SCRIPT.md`) |
| Pitch deck, 8 to 10 slides | nine-slide deck complete; final video link pending (`docs/PITCH_DECK.md`) |
| Names and affiliations of all team members | met: Mohammed Amaan Khan — CMR Institute of Technology; K. Nithish — TKR College. Both are students. |

Also from the rules: original work created during the hackathon period (repository history starts 21 Nov 2026; Round 1
opened 9 Nov); IP terms "will be shared before launch" (check the Devpost page before submitting).
