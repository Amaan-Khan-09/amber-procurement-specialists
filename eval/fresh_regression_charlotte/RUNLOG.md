# Fresh Run 3 — Reclassified as Regression (`charlotte_263213.pdf` + `kd1500.pdf`)

- **Frozen before run:** `eval/fresh_regression_charlotte/manifest.json`, `provisional_expected.json` (`37` provisional clauses: `17` answerable, `14` mandatory escalations), `reviewer_worksheet.csv` (`140` blind rows awaiting independent human review).
- **Provider / Model:** `gemini` / `gemini-3.8-flash` (`81` calls, `0` failed steps).

## Why this run moved to regression (`eval/fresh_regression_charlotte/`)

On initial untouched run (`actual/package_live.json`, `actual/score_summary.json`):
- Commercial/workflow/citations all passed (`0` citation errors, `bid_A` multi-item spans `S1..S4` exact, `bid_J` missing base `null`/unpriced/blocks award/`Base price:` in draft follow-ups, `2/2` deviations with specific `next_action`).
- However, the run exposed **4 general safety/engineering gaps** on unseen PDFs:
  1. `R46` (`2.3.I` Exhaust Silencer, Critical): approved (`0.95`) from page 5 even though page 5 starts with `Available Options` (caused `1` unsupported approval & `1/14` missed mandatory escalation because `under_optional_heading` only ran on supplier commitments, not dedicated datasheet options pages).
  2. `R76` (`2.5.C.1` AC voltmeter): marked `missing` (`0.80`, `1` unsupported rejection) because `_MENTION_ALIASES` lacked `"voltmeter"` / `"metering"` / `"controller"` / `"display"`, even though page 4 explicitly states controller output metering (`Refer to G6-152`).
  3. `R28` (`2.3.C` Piston Speed `1854 ft./min.` <= `2250 fpm`): failed `pint` conversion because `UNIT_ALIASES` lacked `"fpm"`, `"ft./min."`, `"m/min"`, `"m/s"`.
  4. `R17` (`2.2.D.3` Frequency regulation `±0.25%`): blocked by `_numeric_evidence_caveat` requiring literal `"full load"` even when the datasheet states `"steady state"`.

## Post-fix verification (deterministic replay on saved extraction)
- Fixed in `amber/verify.py`, `amber/checks.py`, and `amber/submittal.py`, with new unit/regression coverage in `tests/test_checks.py` and `tests/test_phase2_safety.py`.
- Replaying the saved `package_live.json` extractions (`scratch/check_charlotte_replay.py`) after the fixes gives: **`9/17` (`52.9%`) autonomous on answerable items**, **`0` wrong autonomous**, **`0/14` missed mandatory escalations**, **`0` unsupported approvals**, **`0` unsupported rejections**, **`0` citation errors**.

A brand-new unseen public package is frozen in `eval/final_fresh/`.
