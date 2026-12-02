# Regression Archive: MDOT-MS + Taylor Power TD600 (`eval/fresh_regression_msdot/`)

- **Status:** Archived as regression after the initial live run exposed two general engineering bugs: (1) `Open Unit\nOptions:\n• Critical Silencer` on `taylor_TD600.pdf` p.4 bypassed `listed_as_choice()` (`R48` missed escalation) because `Standard Features:` appeared earlier on the same page and `Options:` lacked a multi-word prefix in `_CHOICES`; and (2) explicit fuel incompatibilities (`natural gas` vs `diesel`) and starting-system DC voltages (`12-V` vs `24 VDC`) were not flagged in `_explicit_text_conflict()`.
- **Pre-fix Live Telemetry (`actual/package_live.json`, `gemini-3.8-flash`):** `110` clauses, `0` citation errors, `3/6 (50%)` autonomous (`0` wrong autonomous, `1/12` missed escalation `R48`), Bid J unpriced & excluded from ranking, Bid A `S1`/`S2` distinct scope spans.
- **Post-fix Deterministic Replay (`scratch/replay_all_fresh.py`):** **`5/6` (`83.3%`)** autonomous accuracy on provisionally answerable clauses, **`0`** wrong autonomous decisions, **`0/12`** missed mandatory escalations, **`0`** unsupported approvals, **`0`** unsupported rejections.
- **Inputs:**
  - Public specification: [`data/eval_fresh_msdot/ms_spec.pdf`](../../data/eval_fresh_msdot/ms_spec.pdf) (`https://mdot.ms.gov/bidsystem_data/20140325/ADDENDUMS/502587301_1.pdf`, 14 pages, `110` PART 2 clauses)
  - Public submittal: [`data/eval_fresh_msdot/taylor_TD600.pdf`](../../data/eval_fresh_msdot/taylor_TD600.pdf) (`https://www.taylorpowergenerators.com/spec-sheets/TD600.pdf`, 4 pages, 0 scans)
