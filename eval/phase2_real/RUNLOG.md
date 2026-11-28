# Phase 2 run log, 29 November 2026

All paths below are relative to the repository root. Expected labels were committed in
`70eb0ed` before the first Amber call. The 26 labels are provisional source readings
by Codex; no independent person has reviewed them. The public PDFs are downloaded
with `python scripts/fetch_real_eval.py` and checked by SHA-256. The Cal Poly input
is the **complete Section 26 12 19**, original Division 26 PDF pages 210–214,
copied without editing. The Eaton input is its complete 12-page product-family
catalog. They are public documents from different organizations, not an actual
matched purchase order. The missing drawings and selected Eaton configuration
must be reviewed.

## Commands and modes

| Mode | Command or entry point | Result | Model, estimated cost, latency |
|---|---|---|---|
| Live | `AMBER_FALLBACK='' python scripts/phase2_review.py data/eval_real/calpoly_261219_complete.pdf data/eval_real/eaton_padmount_catalog.pdf --provider groq --out eval/phase2_real/actual_transformer_live.json` | 95/95 dispositions; 44 not checkable; 19 complies, 1 deviates, 75 unclear; 3 calls failed at daily limit | Groq `openai/gpt-oss-120b`; 40 completed calls; $0.019435; 435.3 s |
| Replayed, after family-catalog guard | `python scripts/replay_catalog_guard.py eval/phase2_real/actual_transformer_live.json data/eval_real/eaton_padmount_catalog.pdf eval/phase2_real/replayed_guard.json` | The same saved readings: 20 definitive findings moved to review. This is a safety calculation, **not a live rerun**. | No new model call or cost |
| Live retry, failed at model limit | Same `phase2_review.py` command with `--out eval/phase2_real/actual_transformer_guarded.json` | 95/95 visible unresolved dispositions. 1 successful call, then HTTP 429; cannot measure the guard live from this run. | Groq `openai/gpt-oss-120b`; 1 call; $0.000365; 4.1 s |
| Live post-guard rerun | Same command with `--out eval/phase2_real/actual_transformer_guarded_live.json` | 95/95 dispositions; all 95 routed to review; 55 not checkable; no failed calls | Groq `openai/gpt-oss-120b`; 47 calls; $0.021389 estimated; 513.7 s |
| No-key/network failure | Same command with `--out eval/phase2_real/actual_transformer.json` in the restricted sandbox | DNS failure; all 95 clauses unresolved. No claims made. | 0 calls; 171.6 s |

`python scripts/score_phase2_real.py eval/phase2_real/actual_transformer_live.json`
scores only the frozen provisional subset. Before the guard, 7/26 labeled
clauses received unsupported autonomous approval; 7/26 mandatory reviews were
missed. The other 19/26 reached review, including 9 clauses provisionally
labeled as potentially decidable from the catalog. The replay reduces the 7
unsupported approvals and 7 missed reviews to 0/26, while autonomous correct
decisions fall to 0/26. It is a **safety tradeoff**, not an accuracy victory.
The live post-guard rerun confirms 0/26 unsupported approvals and 0/26 missed
mandatory reviews on the frozen provisional subset, with 0/26 autonomous
decisions and 9/26 unnecessary handoffs. This closes the live safety rerun;
published accuracy claims still require independent label review and a fresh
project-specific offer.

## Known-failure reruns through normal entry points

| Failure | Current observation | Artifact |
|---|---|---|
| Missing-price bid `J` | Live `level_bids`: base and adjusted price `null`; `J` in `unpriced`, outside priced ranking; award blocked with request for complete base price. An explicitly quoted zero remains zero in regression test. | `eval/judge_drive/final/JBID.json`; `tests/test_phase2_safety.py` |
| UPS peak efficiency and overload | Live `check_submittal`: both previously false `complies` findings are now `unclear`, confidence 0.5, sent to human with source citations. This checklist run has 16 dispositions; the PDF parser separately sees 19 product clauses. | `eval/judge_drive/final/JUPS.json` |
| Switchgear manufacturer and omitted clauses | Live `check_submittal`: 26/26 parsed product clauses have dispositions. Manufacturer restriction reaches human review with a spec citation. 11/26 clauses lack checkable conditions. | `eval/judge_drive/final/JSWGR_EXCERPT.json` |
| G12 excitation conflict | Saved model reading replay: the PMG feature quote conflicts with “self-exciting” on supplier page 3. Current decision is `unclear`, confidence 0.5, routed for engineer review. | `examples/G12.json`; `tests/test_phase2_safety.py` |
| G13 governor route | A supplier question is raised for missing isochronous evidence. Whether the key's engineer route is mandatory remains disputed and needs an independent reviewer. The separate G13/R10 critical label remains unchanged. | `eval/handoff_set/fresh_unseen.json`; `eval/answer_keys/G13.json` |

The prior development comparison (256 labeled requirements) was 111 to 128
correct autonomous decisions and 144 to 127 unresolved, with 1 critical error
unchanged. The earlier fresh set (42 requirements) was 11 to 13 correct
autonomous decisions and 30 to 27 unresolved, while critical errors worsened
from 0 to 1 as labeled and missed escalations stayed 2. These older answer
keys were AI-assisted and remain without independent human validation.

The current decision-stage replay over the saved historical cases reports
212/289 correct labeled dispositions, 78/79 correct autonomous decisions,
2 false approvals, and 73% handoff. Repeating the identical replay with only
the new family-catalog guard disabled produced the same totals and every
per-case count. Thus the guard caused no measured regression on these saved
readings; these are historical, AI-assisted labels and not a fresh live run.
Command: `python scripts/replay_decisions.py --quiet` (then the same command
with `_unselected_family_catalog` temporarily overridden to return `False`
in memory).

## Clean-start and browser evidence

`git clone . runs/clean_checkout` failed in this sandbox because Git's MSYS
helper could not create a Windows named object. A Git archive of committed
`70eb0ed` was expanded to `runs/clean_checkout`; `py -3.11 -m venv .venv`
and `.venv\\Scripts\\python.exe -m pip install -e ".[dev]"` succeeded with
network access. The README's `scripts/demo_mcp_client.py` listed all nine MCP
tools and called `assess_delivery_risk`, returning cited findings. The clean
web app was started at `127.0.0.1:8011`.

In a real browser, the fictional `examples/judge_own_data/transformer_spec.pdf`
and `transformer_offer.pdf` were uploaded as **Review my project**. The live
Groq result had 7/7 dispositions, 3 complies, 1 deviates, 3 unclear, 2 model
calls, approximately $0.001 and 4 s displayed. The reviewer opened the
side-by-side source pages for the ambient-rating issue, saw both highlighted
quotes, agreed with the human-review disposition, and saved a note requesting
a rating at 40 °C. After reloading and opening Saved results, the 1-of-3
review count and note persisted. Result ID: `web:5dd50511da9a59fe4cbd` in
the ignored clean-checkout runtime. The clean archive predates the later
catalog and follow-up fixes, so this browser run alone does not certify the
final working tree.

`python scripts/build_static_demo.py` rebuilt `docs/demo/` with 19 saved
results and 431 citations. Its test confirmed that no manufacturer PDF page
or local key/path is shipped. This is a read-only saved-results demo, not a
replacement for a judge uploading their own PDF to the local app.

With cloud keys explicitly blank, a second browser run showed Groq and the
other cloud providers disabled and Saved results available. A local Ollama
option was present on this machine; a judge without it needs a model for
new document analysis. The clean install initially failed because sandbox DNS
blocked PyPI; the same README command succeeded with network access.

On committed candidate `6e288a8`, another no-key browser run at
`127.0.0.1:8013` reopened a saved G12 submittal, displayed the two cited
pages side by side, recorded an agreement with a review disposition, then
reloaded and reopened the case. Saved results showed 1/16 reviewed. This
checks saved-result persistence on the candidate, not a fresh live upload on
that exact commit. The earlier clean-archive browser run supplies the upload
evidence.

The browser then uploaded the fictional one-page transformer spec and offer on
`6e288a8`, automatically selected the own-project path, and completed with
local Ollama `qwen3:8b`: 7/7 dispositions, 3 complies, 1 deviates, 3 unclear,
7 calls, $0, 464.5 s. It exposed one false approval: a NEMA 3R item was merely
one of two unmarked enclosure choices. A general choice-list guard and
regression test were added. A post-fix normal-entry rerun produced 7/7
dispositions, 2 complies, 1 deviates, 4 unclear, 7 calls, $0, 437.3 s. All six
substantive provisional labels matched; the seventh disposition is the product
section heading and is explicitly not checkable. These fictional labels are
not independently reviewed and are workflow evidence, not public-document
accuracy evidence.

## Submission gates still open

1. Freeze a **new**, complete public spec and project-specific supplier offer,
   obtain independent human labels, and perform one final live run. The Cal
   Poly/Eaton pair is now a development regression case.
2. Repeat the browser **upload** on the final committed tree. Upload and local
   analysis worked on `6e288a8`; the choice-list fix was rerun through the
   normal command entry point. Source viewing and saved-result persistence also
   worked on `6e288a8`. The final-tree app loaded in the in-app browser, but the
   browser controller timed out before its upload controls could be exercised.
   The candidate suite passed 219/219 tests in 524.50 s on 29 November.
3. A real project-specific bid, delivery evidence and linked recommendation
   have not been validated outside the fictional Project Alpha case.
