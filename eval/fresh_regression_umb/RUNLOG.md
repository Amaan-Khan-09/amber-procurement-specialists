# Fresh Held-Out Run (`eval/final_fresh/`) — Provisional Results Pending Independent Human Review

- **Status:** Frozen before run (`2026-12-01` manifest); **all labels are provisional** (`reviewer_worksheet.csv` and `eval/cross_checks/human_review.csv` await independent electrical/procurement human review).
- **Inputs:**
  - Public specification: `data/eval_fresh/umb_263213_engine_generators.pdf` (UMB Section 26 32 13 Engine Generators, 2025-01-22)
  - Public single-model submittal: `data/submittals/spmi_1MW_ULS_data_sheet.pdf` (Gillette Generators `SPMI-1M` 1000 kW / 1250 kVA; `SPMI-1M-3-4` 277/480V Level 2 selected in simulated `bid_A.txt`)
  - Simulated commercial & schedule package: `data/eval_fresh/bid_form.txt`, `bid_A.txt`, `bid_B.txt`, `bid_J.txt` (unpriced missing base), `equipment_schedule.csv` (`GEN-1`), `po_status.csv` (`GEN-F`), `delivery_evidence.txt`, plus `data/leadtime_sources/leadtime_evidence.csv` (`LT-001` 32-48 wks for 500-1000 kW diesel gensets, HTTP 200 live-verified).
- **Run telemetry (`eval/final_fresh/actual/package_live.json`):**
  - Provider / model: `gemini` / `gemini-3.8-flash`
  - Calls / tokens / cost / latency: `135` calls (`0` failed steps), `333,687` input / `71,874` output tokens, `\$0.5198`, `708,044 ms`
  - Coverage: `269` parsed product clauses, `269` dispositions (`11` marked `not_checkable`), `0` citation errors.

## Raw Counts vs. Frozen Provisional Expectations (`actual/score_summary.json`)

| Metric | Raw Count / Share | Pre-Run Gate / Target | Status |
| :--- | :--- | :--- | :--- |
| Matched provisional clauses | `55 / 55` | — | — |
| Unsupported approvals (autonomous `complies` != expected) | `0` | `0` | PASS (provisional) |
| Unsupported rejections (autonomous `deviates`/`missing` != expected) | `0` | `0` | PASS (provisional) |
| Wrong autonomous decisions on answerable items | `0 / 35` | `0` | PASS (provisional) |
| Missed mandatory escalations | `0 / 13` | `0` | PASS (provisional) |
| Citation verification errors | `0` | `0` | PASS |
| Correct autonomous on answerable items | `4 / 35` (`11.43%`) | `>= 60%` | **BELOW TARGET** (conservative `0.629–0.65` handoff cap on text/soft conditions & `½%`/`3½%` fractions) |
| Unnecessary handoffs on answerable items | `31 / 35` (`88.57%`) | `<= 25%` | **ABOVE CEILING** (`14` of `31` had `complies` verdict capped at `0.629–0.65`) |
| Total abstentions (`unclear`) across all 269 items | `211` | — | — |
| Total autonomous `complies` / `deviates` / `missing` | `15` / `0` / `9` | — | — |
| Missing-base Bid J in `priced_ranking` | `0` (`ranked: ["A", "B"]`, `unpriced: ["J"]`) | `0` | PASS |
| `auto_award` | `false` | `false` | PASS |
| `bid_A` multi-item spans (`S1`, `S2`, `S3`) | Distinct verified spans (`A_base=$348,000`, `A_adjusted=$397,000`) | Distinct per-item quotes | PASS |
| `draft_follow_ups` Bidder J missing base request | Present (`1. Base price: No verified base price was offered.`) | Present | PASS |
| Deviation `next_action` specificity | `2/2` (`R180`, `R237`) -> `"Supplier / Engineer: resolve deviation..."` | Non-generic next action | PASS |

## Independent Human Review & Blocked Checks

- **Blocked:** Independent human review of `eval/final_fresh/reviewer_worksheet.csv` (235 rows) and `eval/cross_checks/human_review.csv` (54 rows, all marked `provisional`) has not been completed because no independent electrical/procurement reviewer is available in this session.
- **Lead-time source audit (`data/leadtime_sources/leadtime_evidence.csv`):** `16/17` rows verified HTTP 200 live (`terrapincg.com`, `irecruit.co`, `gigaenergy.com`); `LT-005` (`industrialsage.com`) blocked by Cloudflare challenge (`HTTP 202`).


## Regression Reclassification & Decision Replay (post-fix)
- Because `amber/verify.py`, `amber/checks.py`, `amber/inspect_evidence.py`, and `amber/submittal.py` were improved after inspecting this package's output, this run is archived as regression in `eval/fresh_regression_umb/`.
- Replaying the saved `package_live.json` extractions (`scratch/check_umb_replay.py`, deterministic code only) verified **24/35 (68.6%)** autonomous decisions on provisionally answerable items, **0** wrong autonomous decisions, **0/13** missed mandatory escalations, **0** unsupported approvals, and **0** unsupported rejections. A brand-new unseen fresh package is frozen in `eval/final_fresh/`.
