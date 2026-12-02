# Regression Archive: AmWater + HRMW (`eval/fresh_regression_amwater/`)

- **Status:** Archived as regression after diagnosing `3/8` (`37.5%`) prose/multi-clause handoffs and fixing deterministic text/prose rules in `amber/checks.py`, `amber/inspect_evidence.py`, and `amber/submittal.py`. All ground-truth labels remain **provisional** pending independent electrical/procurement human review (`reviewer_worksheet.csv` and `eval/cross_checks/human_review.csv`).
- **Post-fix decision replay (`scratch/replay_all_fresh.py`):** **`8/8` (`100.0%`)** autonomous accuracy on provisionally answerable clauses (`0` wrong autonomous, `0/8` missed mandatory escalations, `0` unsupported approvals/rejections). A brand-new unseen fresh package is frozen in `eval/final_fresh/`.
- **Inputs:**
  - Public specification: `data/eval_fresh_amwater/amwater_263213.pdf` ([American Water Section 26 32 13.13 Emergency Generator](https://amwater.com/corp/resource-files/pdf/military-services/26-32-13.13-emergency-generator.pdf), 9 pages, 0 scans, 65 parsed `PART 2` clauses)
  - Public single-model submittal: `data/eval_fresh_amwater/hrmw580_ds.pdf` ([HIPOWER Model HRMW 580 T6](https://www.wpowerproducts.com/wp-content/uploads/2018/06/DS-HRMW-580-T6-HIPOWER-Spec-Sheet.pdf), 4 pages, 0 scans; MTU 10V1600G20S / Mecc Alte ECO40-2L/4 / Deep Sea DSE 8610)
  - Simulated commercial & schedule package: `data/eval_fresh/bid_form.txt`, `bid_A.txt` (`\$188,000` base, `S1`/`S2` in multi-item sentence, `S3` excluded `+$14,500`), `bid_B.txt` (`\$209,000` base, `S4` excluded `+$6,500`), `bid_J.txt` (missing base price), `equipment_schedule.csv` (`GEN-1` `500 kW / 625 kVA`), `po_status.csv` (`GEN-F`), plus `data/leadtime_sources/leadtime_evidence.csv` (`16/17` HTTP 200 live-verified; `LT-005` Cloudflare `HTTP 202`).
- **Run telemetry (`eval/final_fresh/actual/package_live.json`):**
  - Provider / model: `gemini` / `gemini-3.8-flash`
  - Calls / tokens / cost / latency: `48` calls (`0` failed steps), `101,545` input / `22,395` output tokens, `\$0.1601`, `280,785 ms` (`4m 41s`)
  - Coverage: `65` parsed product clauses, `65` dispositions (`13` marked `not_checkable`)
  - Buyer triage: `7` decided autonomously, `2` supplier action, `56` engineer review.

## Raw Counts vs. Frozen Provisional Expectations (`actual/score_summary.json`)

| Metric | Raw Count / Share | Target / Gate | Status |
| :--- | :--- | :--- | :--- |
| Matched provisional clauses | `28 / 28` (`65` total clauses) | — | — |
| Unsupported approvals (autonomous `complies` != expected) | `0` | `0` | PASS (provisional) |
| Unsupported rejections (autonomous `deviates`/`missing` != expected) | `0` | `0` | PASS (provisional) |
| Wrong autonomous decisions on answerable items | `0 / 8` | `0` | PASS (provisional) |
| Missed mandatory escalations | `0 / 8` | `0` | PASS (provisional) |
| Citation verification errors | `0` | `0` | PASS |
| Correct autonomous on answerable items | `3 / 8` (`37.5%`) | `>= 60%` | **BELOW TARGET** on AmWater multi-requirement prose (`5/8` conservative `0.5–0.65` handoffs) |
| Unnecessary handoffs on answerable items | `5 / 8` (`62.5%`) | `<= 25%` | **ABOVE CEILING** (`4` got `complies` capped at `0.65` for wording review) |
| Total abstentions (`unclear`) across all 65 clauses | `51` | — | — |
| Total autonomous `complies` / `deviates` / `missing` | `6` / `1` / `0` | — | — |
| Missing-base Bid J in `priced_ranking` | `0` (`ranked: ["A", "B"]`, `unpriced: ["J"]`) | `0` | PASS |
| `auto_award` | `false` | `false` | PASS |
| `bid_A` multi-item spans (`S1`–`S4`) | Distinct verified spans (`A_base=$188,000`, `A_adjusted=$202,500`) | Distinct per-item quotes | PASS |
| `draft_follow_ups` Bidder J missing base request | Present (`Base price: No verified base price was offered.`) | Present | PASS |
| Deviation `next_action` specificity | `2/2` (`R08`, `R65`) -> `"Supplier / Engineer: resolve deviation..."` | Non-generic next action | PASS |

## Archived Regressions (Prior Fresh Runs Used to Find & Fix General Bugs)

- [`eval/fresh_regression_mdot/`](../fresh_regression_mdot/RUNLOG.md) (`mdot_263213` + `winnipeg_generator_shop_drawings.pdf`): exposed `±10%` vs `±5%` range guard and Groq 200k TPD cap.
- [`eval/fresh_regression_umb/`](../fresh_regression_umb/RUNLOG.md) (`umb_263213` + `spmi_1MW_ULS_data_sheet.pdf`): fixed leader-dot ellipses, Unicode/ASCII fractions (`3½%`, `1/4%`), same-attribute sharing + conflicting numeric guard (`P2 ½%` vs `P4 1%`), factored standards (`NEMA MG 1`), closed manufacturer conflicts, and multi-condition deviation confidence; regression replay reached **`24/35` (`68.6%`)** autonomous (`0` wrong autonomous, `0/13` missed mandatory escalations).
- [`eval/fresh_regression_charlotte/`](../fresh_regression_charlotte/RUNLOG.md) (`charlotte_263213` + `kd1500.pdf`): fixed dedicated `Available Options` page choice guard, `voltmeter`/`metering` mention aliases, `fpm` units, and steady-state regulation caveat; regression replay reached **`9/17` (`52.9%`)** autonomous (`0` wrong autonomous, `0/14` missed mandatory escalations, `0` unsupported approvals/rejections).

## Independent Human Review & Blocked Checks

- **Blocked:** Independent human review of [`eval/final_fresh/reviewer_worksheet.csv`](reviewer_worksheet.csv) (65 rows) and [`eval/cross_checks/human_review.csv`](../cross_checks/human_review.csv) (54 rows, all marked `provisional`) awaits an external engineer/buyer reviewer.
- **Lead-time source audit (`data/leadtime_sources/leadtime_evidence.csv`):** `16/17` rows verified HTTP 200 live (`terrapincg.com`, `irecruit.co`, `gigaenergy.com`); `LT-005` (`industrialsage.com`) blocked by Cloudflare challenge (`HTTP 202`).
