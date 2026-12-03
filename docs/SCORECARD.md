# Criteria map

This page maps each judging criterion to a demo step, a test and a file. It gives no score: that is for the judges.

**Current state (3 December 2026):** figures for today's code are at the top of [`RESULTS.md`](RESULTS.md). The table
below is the 27 November record. Open gaps: answer keys not reviewed by anyone independent of the project; 3 wrong of 23
automatic decisions on one unseen set (`eval/unseen_dec3/`) and 2 to 4 of 12 on a second, smaller one (`eval/unseen_dec3_second/`), causes fixed; `run_case` runs one fictional worked example only; no photo, speech or video input; demo video not yet recorded.

## 27 November record (not today's code)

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
| **Customer value**: "would a procurement manager or superintendent use it tomorrow, as a product?" | 1 to 4 | `tests/test_case.py` | `python -m amber.case run`, the case page | The case file covers one project; package review and delivery risk take your own |
| **Trustworthiness**: "sources cited, sensible confidence scores, nothing made up" | 1, 2, 3 | `tests/test_evidence.py`, `tests/test_registries.py`, `tests/test_verify.py` | Evidence record; quotes verified on the page | Exclusion check not verified (no SAM.gov key); one critical error on the fixed set (bid cell B2 S2) |
| **Build quality**: "easy to run, cost and speed per run, code quality" | 4 | the whole suite | README quick start; tokens and cost on every saved run | Free model allowance limits live runs |

## Track 03 "what we're looking for"

| Ask | Demo step | Test | Gap |
|---|---|---|---|
| Rely on specialists "without a person checking every answer" | 5 | `tests/test_inspect.py` | 76 of 256 go to an engineer on today's code |
| Right on unseen problems, findings traced to source | 5 | `eval/handoff_set/results.json` | Two fresh sheets only |
| Broad suite without trading depth | 1 to 4 | `tests/test_server.py` | Vendor pre-qualification of real companies covers identity, award history and screening only |
| Clean hand-offs between specialists | 2, 3 | `tests/test_evidence.py` | 22 package cases we worked on: 22 right with 7 to an engineer; datasheet alone, same routing, 17 right with 6 |
| Never make things up | 1 | `tests/test_registries.py` | No invented vendor, model or source found. Wrong approvals resting on unrelated words were found on 3 Dec and their causes fixed |

## Why a judge might rank another entry higher

Half the cases are still open, the answer keys are the project's own, unfamiliar specifications mostly go to a person,
and wrong approvals were found on the latest unfamiliar package. The
honest reply is the comparison on identical inputs, every remaining case with its reason, and each error shown with its
cause. The review of the keys by a person is the gap that only the team can close.
