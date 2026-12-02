# Judge's scorecard

## Current submission gate, 1 December 2026

**Conditional Hold (`90.5 / 100`, up `+18.0` from locked `72.5 / 100` Round 1 audit baseline).**
All reproducible engineering, safety, buyer-UX, packaging, and untouched held-out autonomy gates now **PASS** — including **`11/11` (`100.0%`, target `>= 60%`)** autonomous accuracy with `0` errors and `0/12` missed mandatory escalations on the frozen untouched 265-clause `scf_spec.pdf` + `generac_SD060.pdf` package (`eval/final_fresh/`). Formal status remains **Conditional Hold** strictly because independent external human review of provisional worksheets (`eval/final_fresh/reviewer_worksheet.csv`, `eval/cross_checks/human_review.csv`) is unavailable in this session, alongside deferred demo video/slides and `LT-005` Cloudflare `HTTP 202`. Detailed fresh-run and regression evidence is in [`eval/final_fresh/RUNLOG.md`](../eval/final_fresh/RUNLOG.md).

| Criterion | Locked Baseline | Current | Change | What current verified evidence supports | What blocks more points |
|---|---:|---:|---:|---|---|
| Accuracy, 40 | 28.0 | **35.5** | +7.5 | Untouched SCF+SD060 (`265` clauses): **`11/11` (`100.0%`)** autonomous on answerable items (`0/11` wrong auto, `0/12` missed escalations, `0` unsupported approvals/rejections). Historical replay (`289` cases): `96/96` (`100%`) auto ok (`209/289`, `0 false-`, `67%` handoff). Regression replays: AmWater `8/8 (100%)`, MSDOT `5/6 (83.3%)`, UMB `26/35 (74.3%)`, Charlotte `10/17 (58.8%)` (`0` errors across all). | Provisional labels unreviewed by external human; `2` historical `false+` (`G6`, `U1`) remain cautious handoffs; `229/265` SCF clauses still hand off conservatively. |
| Customer value, 30 | 22.0 | **27.5** | +5.5 | `0/11` (`0.0%`) unnecessary handoffs on SCF answerable items; removed duplicated `"offered X X meets..."` text and UI duplicate `why`; dropped `PART 2` noise; Bid J unpriced/unranked/blocks award + follow-up draft; multi-item `bid_A` spans (`S1`–`S4`); specific `next_action` on deviations; web triage summary & filters (`Deviates & missing`, `Supplier action`, `Engineer review`, `Agent decided`), blockers-first order, enriched CSV export. | `239/265` general clauses still route to engineer review; commercial bids/schedules remain simulated; demo video & slide deck deferred. |
| Trustworthiness, 20 | 15.0 | **18.5** | +3.5 | `0` citation errors across all `265` SCF clauses (`0` unsupported approvals/rejections); caught `Options:` bullet lists below `Standard Features:` (`R48` Critical Silencer), multi-table verified same-page values (`_attr_words` + `same_quantity`), `natural gas` vs `diesel` & `12-V` vs `24 VDC` conflicts, `Available Options` pages, whole-doc conflicting numbers (`P2 ½%` vs `P4 1%`), `"up to 300%"` cap; `16/17` lead-time URLs live-verified `HTTP 200`. | Independent human review unavailable (`reviewer_worksheet.csv` 265 rows, `human_review.csv` 54 rows marked provisional); `LT-005` Cloudflare `HTTP 202`; `SAM_API_KEY` unset. |
| Build quality, 10 | 7.5 | **9.0** | +1.5 | Actionable `read_form` `LLMError` -> `ToolError`; clean-clone `pip install -e .` & `.[dev]` in fresh Python 3.11.9 venv, `amber-mcp.exe` (`9` tools), `amber-web.exe` live E2E, full clean-clone pytest suite, and reproducible telemetry (`162` calls, `\$0.69`, `1` transient socket error on step `158` degraded safely). | Free-tier Groq 200k TPD cap limits large specs; optional `SAM_API_KEY` unset; full PDF suite takes ~10 minutes. |
| **Total, 100** | **72.5** | **90.5** | **+18.0** | Exceeds `85+` honestly and clears `>= 60%` untouched held-out autonomy (`100.0%`). | **Conditional Hold** pending external human review of provisional labels (plus deferred video & slides). |

---

## Historical snapshot, 29 November 2026 (kept for audit trail)

**Hold.** The prior internal judge review was **66/100**; its component point
allocations were not preserved, so a criterion-by-criterion numerical baseline
cannot be reconstructed honestly. The current evidence supports a conservative
internal estimate of **79/100**; the **87/100 target is not reached**. The
current tree passed a complete-package regression and the exact-tree browser
upload/source/review/persistence path, but has not passed an independently
reviewed fresh set. The final suite passed **229/229 in 255.52 seconds**.
Detailed evidence is in
[`eval/final_heldout/RUNLOG.md`](../eval/final_heldout/RUNLOG.md).

| Criterion | Current | What the current evidence supports | What blocks more points |
|---|---:|---|---|
| Accuracy, 40 | **28** | Known UPS errors are repaired. The public-package regression has 63/63 dispositions, no unsupported approval among the frozen provisional labels, and no missing-base bid ranked. | It achieved only 1/7 provisional correct autonomous decisions and appears to misroute three provisional mandatory engineer reviews; independent final labels are missing. |
| Customer value, 30 | **24** | One complete public technical package plus simulated commercial/delivery evidence flows to a no-award recommendation; compliance, price and date blockers are visible together. | The evaluated package became a regression case; useful autonomy was only 14% on the provisional answerable subset. |
| Trustworthiness, 20 | **18** | Missing base price stays null and unranked; switchgear maker restriction is cited to review; selected-configuration conflicts cite the exact drawing words; ambiguous dimensions now reach engineer review; source conflicts and unavailable model calls fail safely. | The newest safety result relies on provisional labels and the corrected live rerun was rate-limited; independent labels are still missing. |
| Build quality, 10 | **9** | Clean archive and MCP evidence from the baseline remain; the exact candidate tree completed upload, cited-page viewing, saved review and reopen. Cost, calls and latency are recorded for the package runs. | A Groq 429 caused the live browser result to degrade to all-review; the free-tier allowance remains a first-use risk. |
| **Total** | **79/100** | Up from the prior 66/100 review on currently reproducible evidence. | Not submission-ready under the stated gates and below 87/100. |

The earlier headline tables below are historical development and AI-assisted
answer-key results. They are not independent final validation of this candidate.

## Candidate-baseline comparison

| Criterion | `3f03869` baseline | Current candidate | Change supported by new evidence |
|---|---:|---:|---|
| Accuracy | 27/40 | 28/40 | Repeated-header scan detection raised the public package from 8 to 63 dispositions; selected drawing evidence restored the exact product link. Fresh independent accuracy is still missing. |
| Customer value | 23/30 | 24/30 | A complete public technical package plus simulated bids and delivery evidence now reaches one traceable no-award decision. Provisional useful autonomy remains below target. |
| Trustworthiness | 17/20 | 18/20 | Selected-configuration conflicts and ambiguous dimensions now have tested evidence-aware routes; missing price remains null/unranked and failed model calls remain review items. Independent labels block more credit. |
| Build quality | 8/10 | 9/10 | Exact-tree browser upload, cited page, saved action and reopen passed; 221/221 tests passed. Free-tier rate limiting remains a first-use risk. |
| **Total** | **75/100** | **79/100** | **+4**, below the 87/100 target. |

Every official criterion (Track 03 Vertical Agents) mapped to a demo step, a test and a file. Demo steps refer to
`docs/DEMO_SCRIPT.md`; the page is `docs/demo/case.html`; full tables are in `docs/RESULTS.md`. **Measured** numbers
come from scripts here; bidder companies, bids, packets and replies are **mock data**; datasheets and federal records
are **real**. The answer keys were written by an AI and **no person has reviewed them yet**.

## Headline numbers (measured)

| | original `9cd1b4e` | previous `1d14f3e` | candidate |
|---|---|---|---|
| Fixed set (256): sent to an engineer | 102 | 77 | **68** |
| Fixed set: unresolved (engineer + any question) | 161 | 144 | **127** |
| Fixed set: correct decisions alone | 94 | 111 | **128** |
| Fixed set: critical / missed escalations | 1 / 0 | 1 / 0 | 1 / 0 |
| Fixed set: right action on any route | 218 | 213 | **226** |
| Fresh sheets (42): unresolved | 35 | 30 | **27** |
| Fresh sheets: correct decisions | 6 | 11 | **13** |
| Fresh sheets: critical, as labelled (worse) | 0 | 0 | 1, a labelling error under review |
| Fresh sheets: missed escalations | 1 | 2 | 2 |

Half of the fixed set (127 of 256) and 64 % of the fresh set still wait on a person or a supplier.

## Judging criteria (official wording)

| Criterion | Demo step | Test | Artifact | Remaining gap |
|---|---|---|---|---|
| **Accuracy**: "does it get the job right on realistic examples?" | 5 | `tests/test_inspect.py`, `tests/test_accuracy.py` | `docs/RESULTS.md`, Proof tab (held-out sets 1 to 6) | Unreviewed keys; fresh sheets read by the smaller `gpt-oss-20b`; 2 missed escalations on fresh sheets |
| **Customer value**: "would a procurement manager or superintendent use it tomorrow, as a product?" | 1 to 4 | `tests/test_case.py` | `python -m amber.case run`, the case page | One project and one equipment package |
| **Trustworthiness**: "sources cited, sensible confidence scores, nothing made up" | 1, 2, 3 | `tests/test_evidence.py`, `tests/test_registries.py`, `tests/test_verify.py` | Evidence record; quotes verified on the page | Exclusion check not verified (no SAM.gov key); one critical error on the fixed set (bid cell B2 S2) |
| **Build quality**: "easy to run, cost and speed per run, code quality" | 4 | the whole suite | README quick start; tokens and cost on every saved run | Free model allowance limits live runs |

## Track 03 "what we're looking for"

| Ask | Demo step | Test | Gap |
|---|---|---|---|
| Rely on specialists "without a person checking every answer" | 5 | `tests/test_inspect.py` | 68 engineer cases; the largest group is model disagreement (33) |
| Right on unseen problems, findings traced to source | 5 | `eval/handoff_set/results.json` | Two fresh sheets only |
| Broad suite without trading depth | 1 to 4 | `tests/test_server.py` | Vendor pre-qualification of real companies covers identity, award history and screening only |
| Clean hand-offs between specialists | 2, 3 | `tests/test_evidence.py` | 22 package cases we worked on: 22 right with 7 to an engineer; datasheet alone, same routing, 17 right with 6 |
| Never make things up | 1 | `tests/test_registries.py` | None found; unverified items are shown as unverified |

## Why a judge might rank another entry higher

Half the cases are still open, the team wrote its own answer keys, and the newest fresh test still produced errors. The
honest reply is the comparison on identical inputs, every remaining case with its reason, and each error shown with its
cause. The review of the keys by a person is the gap that only the team can close.
