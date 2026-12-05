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
| Hand off to a human when it isn't sure, and say how often | met | 256 fixed cases on documents already seen: 76 to an engineer, 133 unresolved in total (`docs/RESULTS.md`, top). On an unfamiliar 265-clause specification more than 9 in 10 clauses go to a person |
| Never make things up | partly met | No invented vendor, model, product or source found. Quotes are verified on the page, but wrong approvals resting on words that did not support them were found on 3 Dec (causes fixed). A new unseen set then had 3 wrong of 23 automatic decisions, causes also fixed (`eval/unseen_dec3/RUNLOG.md`); a second set had no wrong approval of a failing product (`eval/unseen_dec3_second/RUNLOG.md`) |
| Be easy to run, with a README and simple setup steps | met | README Quick start; a fresh clone installs and runs the MCP demo without keys |
| Name the AI models used, with a rough cost and response time per run | met | README "Models, cost and time"; every result reports models, tokens, cost and latency, and logs each model call (`run.steps`) |

## Track 03: Vertical Agents

| Requirement | Status | Evidence |
|---|---|---|
| A suite of specialists that work together as one product, each output feeding the next | met | `run_package_review`: bid leveling → submittal check per bidder → delivery forecast per bidder (a failed submittal adds a resubmittal cycle) → one comparison |
| Specialists from the list (bid leveling; schedule and delivery risk; spec and submittal compliance; product discovery; lead time prediction; vendor discovery; vendor pre-qualification; private deployment) | met | All eight; `discover_vendors` and `prequalify_vendors` take your own vendor list, criteria and documents (`amber/own_vendors.py`) or show the fictional example: `level_bids`; `assess_delivery_risk` (P10/P50/P90 from cited evidence); `check_submittal`; `find_products`; `discover_vendors` and `prequalify_vendors` (`amber/vendors.py`, on a fictional vendor master and packets; the federal exclusion check is left to the owner, stated); offline mode with measured limits. `run_case` joins them in one resumable case file |
| Callable by another agent (MCP or API), works on its own | partly met | Each specialist is its own MCP tool. `run_case` accepts only the worked example; input files must be in the server's data folder |
| Structured input and output | met | Typed inputs (paths, tag, checklist, lead-time dicts); typed output schema |
| Show sources; confidence; never make things up; no built-in answers | partly met | No answers are stored for particular documents in the check, bid or delivery tools. A hand-written list of equivalent wordings (`amber/checks.py`) includes some added after test documents showed them. See "Never make things up" above |
| README, simple setup, models with rough cost and response time | met | As above |
| Shared data formats across the suite | met | One `ToolResult` / `Finding` / `Citation` format for all tools |
| Private deployment: works fully offline, close in accuracy to the cloud version, responds quickly, deploys with one command | met, with measured limits | `AMBER_PROVIDER=ollama python -m amber.server`; G2 offline 67 % in 20 min on an integrated GPU (README, "Private (offline) mode") |
| Data: public sources or self-made sample data, cited; no confidential data; explain any dataset | met | `data/SOURCES.md`, `data/PROJECT_ALPHA.md`; synthetic bids and project are labelled fictional on every page |

## What to submit (Round 1, by Sunday 6 December 2026)

| Item | Status |
|---|---|
| Track and challenge, and division | Track 03 Vertical Agents, Students division (in README header) |
| Code repository link with README | https://github.com/Amaan-Khan-09/amber-procurement-specialists |
| Demo video, up to 5 minutes, solving a realistic example end to end | to do (script: `docs/DEMO_SCRIPT.md`) |
| Pitch deck, 8 to 10 slides | Nine-slide deck prepared; attach the editable PowerPoint separately. `docs/PITCH_DECK.md` is an outline, not a download link. |
| Names and affiliations of all team members | met: Mohammed Amaan Khan — CMR Institute of Technology; G. Bhanu Teja — CSE, CMR Institute of Technology. Both are students. |

Also from the rules: original work created during the hackathon period (repository history starts 21 Nov 2026; Round 1
opened 9 Nov); IP terms "will be shared before launch" (check the Devpost page before submitting).
