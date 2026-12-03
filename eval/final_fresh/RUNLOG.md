> **Correction, 3 December 2026.** The "0 unsupported approvals/rejections" below covers only the 30 labelled clauses.
> The run made 26 automatic decisions and 15 of them had no label; among those, 5 were wrong approvals and 2 rested on
> quotes that did not support them (see the top of `docs/RESULTS.md`). The labels were also not committed before the run,
> so the freeze cannot be checked from the repository history. This package is no longer unseen.

# Fresh Unseen Held-Out Evaluation (`eval/final_fresh/`) — Provisional Results Pending Independent Human Review

- **Status:** Frozen before run (`manifest.json`, `provisional_expected.json`, `reviewer_worksheet.csv`); **completely untouched after freeze (zero code tuning before or after this run)**. All ground-truth labels remain **provisional** pending independent electrical/procurement human review (`reviewer_worksheet.csv` and `eval/cross_checks/human_review.csv`).
- **Inputs:**
  - Public specification: `data/eval_fresh/scf_spec.pdf` ([Southcentral Foundation VNPCC ITB24-1135 Section 26 32 00 Packaged Engine Generator Systems](https://www.southcentralfoundation.com/wp-content/uploads/2024/09/ITB24-1135-VNPCC-26-32-00-PACKAGED-ENGINE-GENERATOR-SYSTEMS.pdf), 16 pages, `0` scans, `265` parsed `PART 2` clauses)
  - Public single-model submittal: `data/eval_fresh/generac_SD060.pdf` ([Generac SD060 4.5L 60 kW Industrial Diesel Generator Set](https://www.generac.com/globalassets/products/business/stationary-generators/diesel-industrial-generators/sd060-4.5l-60kw-diesel-generator-spec-sheet.pdf), 6 pages, `0` scans)
  - Simulated commercial & schedule package: `data/eval_fresh/bid_form.txt`, `bid_A.txt` (`$485,000` base, `S1`/`S2` in multi-item sentence, `S3` excluded `+$28,500`), `bid_B.txt` (`$524,000` base, `S4` excluded `+$11,000`), `bid_J.txt` (missing base price), `equipment_schedule.csv` (`GEN-1` `900 kW / 1125 kVA`), `po_status.csv` (`GEN`), plus `data/leadtime_sources/leadtime_evidence.csv` (`16/17` HTTP 200 live-verified; `LT-005` Cloudflare `HTTP 202`).
- **Run telemetry (`eval/final_fresh/actual/package_live.json`):**
  - Provider / model: `gemini` / `gemini-3.8-flash`
  - Calls / tokens / cost / latency: `162` calls (`1` transient network error on `step 158` `"second look for not stated: R239a..R249a"`, degraded safely to first-pass `unclear`), `464,365` input / `90,974` output tokens, `\$0.6894`, `1,857,471 ms`
  - Coverage: `265` parsed product clauses, `265` dispositions
  - Buyer triage: `26` decided autonomously, `0` supplier action, `239` engineer review.

## Raw Counts vs. Frozen Provisional Expectations (`actual/score_summary.json`)

| Metric | Raw Count / Share | Target / Gate | Status |
| :--- | :--- | :--- | :--- |
| Matched provisional clauses | `30 / 30` (`265` total clauses) | — | — |
| Unsupported approvals (autonomous `complies` != expected) | `0` | `0` | **PASS** (provisional) |
| Unsupported rejections (autonomous `deviates`/`missing` != expected) | `0` | `0` | **PASS** (provisional) |
| Wrong autonomous decisions on answerable items | `0 / 11` | `0` | **PASS** (provisional) |
| Missed mandatory escalations | `0 / 12` | `0` | **PASS** (provisional) |
| Citation verification errors | `0` (`265/265`) | `0` | **PASS** |
| Correct autonomous on answerable items | **`11 / 11` (`100.0%`)** | `>= 60%` | **PASS** (provisional) |
| Unnecessary handoffs on answerable items | **`0 / 11` (`0.0%`)** | `<= 25%` | **PASS** (provisional) |
| Total abstentions (`unclear`) across all 265 clauses | `229` | — | — |
| Total autonomous `complies` / `deviates` / `missing` | `23` / `1` / `2` | — | — |
| Missing-base Bid J in `priced_ranking` | `0` (`ranked: ["A", "B"]`, `unpriced: ["J"]`) | `0` | **PASS** |
| `auto_award` | `false` | `false` | **PASS** |
| `bid_A` multi-item spans (`S1`–`S4`) | Distinct verified spans (`A_base=$485,000`, `A_adjusted=$513,500`) | Distinct per-item quotes | **PASS** |
| `draft_follow_ups` Bidder J missing base request | Present (`Base price:`) | Present | **PASS** |
| Deviation `next_action` specificity | `1/1` (`R32`) -> `"Supplier / Engineer: resolve deviation..."` | Non-generic next action | **PASS** |

## Archived Regressions (Prior Fresh Runs Used to Find & Fix General Bugs)

- [`eval/fresh_regression_mdot/`](../fresh_regression_mdot/RUNLOG.md) (`mdot_263213` + `winnipeg_generator_shop_drawings.pdf`): exposed `±10%` vs `±5%` range guard and Groq 200k TPD cap.
- [`eval/fresh_regression_umb/`](../fresh_regression_umb/RUNLOG.md) (`umb_263213` + `spmi_1MW_ULS_data_sheet.pdf`): fixed leader-dot ellipses, Unicode/ASCII fractions (`3½%`, `1/4%`), same-attribute sharing + conflicting numeric guard (`P2 ½%` vs `P4 1%`), factored standards (`NEMA MG 1`), closed manufacturer conflicts, and multi-condition deviation confidence; regression replay reached **`26/35` (`74.3%`)** autonomous (`0` wrong autonomous, `0/13` missed mandatory escalations).
- [`eval/fresh_regression_charlotte/`](../fresh_regression_charlotte/RUNLOG.md) (`charlotte_263213` + `kd1500.pdf`): fixed dedicated `Available Options` page choice guard, `voltmeter`/`metering` mention aliases, `fpm` units, and steady-state regulation caveat; regression replay reached **`10/17` (`58.8%`)** autonomous (`0` wrong autonomous, `0/14` missed mandatory escalations).
- [`eval/fresh_regression_amwater/`](../fresh_regression_amwater/RUNLOG.md) (`amwater_263213` + `hrmw580_ds.pdf`): diagnosed why multi-clause prose conditions (`values=[]`, `fan cooled`, `ac output metering`, `engine/alternator control`, `NEMA 3R`, `quote_only` `R65`, TIF/load-factor collision) fell to `0.5–0.65` (`3/8 = 37.5%`); regression replay reached **`8/8` (`100.0%`)** autonomous (`0` wrong autonomous, `0/8` missed mandatory escalations).
- [`eval/fresh_regression_msdot/`](../fresh_regression_msdot/RUNLOG.md) (`ms_spec` + `taylor_TD600`): fixed `Options:` bullet lists after `Standard Features:` (`R48`), fuel incompatibilities (`natural gas` vs `diesel`), starting-system DC voltage conflicts (`12-V` vs `24 VDC`), and same-page multi-table value verification; regression replay reached **`5/6` (`83.3%`)** autonomous (`0` wrong autonomous, `0/12` missed mandatory escalations).

## Independent Human Review & Blocked Checks

- **Blocked:** Independent human review of [`eval/final_fresh/reviewer_worksheet.csv`](reviewer_worksheet.csv) (265 rows) and [`eval/cross_checks/human_review.csv`](../cross_checks/human_review.csv) (54 rows, all marked `provisional`) awaits an external engineer/buyer reviewer.
- **Lead-time source audit (`data/leadtime_sources/leadtime_evidence.csv`):** `16/17` rows verified HTTP 200 live (`terrapincg.com`, `irecruit.co`, `gigaenergy.com`); `LT-005` (`industrialsage.com`) blocked by Cloudflare challenge (`HTTP 202`).
