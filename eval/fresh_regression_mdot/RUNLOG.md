# Fresh Run 1 — Reclassified as Regression (`mdot_263213_engine_generators.pdf` + `winnipeg_generator_shop_drawings.pdf`)

- **Frozen before run:** `2026-11-30T00:38:00Z` (`manifest.json`, `provisional_expected.json`, `reviewer_worksheet.csv`)
- **Provider / Model:** Groq (`openai/gpt-oss-120b` -> switched at step 3 on HTTP 429 to `openai/gpt-oss-20b`)
- **Raw artifacts:** `actual/package_live.json`, `actual/followups.json`, `actual/score_summary.json`

## Why this run failed the fresh-package release gate and moved to regression

1. **Mid-run API quota exhaustion:** `openai/gpt-oss-20b` exhausted its 200,000 tokens-per-day (TPD) Groq limit at LLM step 61 of 73 (`steps 61-73` failed with `HTTP 429`), aborting the last 12 requirements (`R99..R110`) and **all 10 second-look passes** (`steps 64-73`).
2. **Code defect exposed (`±10%` vs `±5%` range comparison):** On `F-R97` (`2.06.G.1` voltage adjustment `plus or minus 5 percent`), Amber parsed `±5%` as `-5..5 %` and rejected the submittal's `Voltage adjustment, ±10%` (`deviates 0.95`). Fixed in `amber/checks.py` (symmetrical `±` spans exceeding a negative-to-positive `between` bound now escalate cleanly instead of auto-rejecting) with regression coverage in `tests/test_checks.py`.
3. **Abstention / unnecessary handoff rate:** With `openai/gpt-oss-20b` and the second-look pass aborted at step 64, only `5/32` (`15.62%`) provisionally answerable clauses resolved autonomously (`27/32` = `84.38%` handed off; `0` unsupported approvals, `0` unsupported rejections among matched provisional clauses, `0/17` missed mandatory escalations, `0` citation errors).

## Verified behaviors on this run (provisional technical, deterministic commercial/follow-ups)

- **Commercial leveling:** `A` base `$38,500`, leveled `$42,750`; `B` base `$43,800`, leveled `$43,800`; `J` `base=None` excluded from `priced_ranking: ["A", "B"]`, kept in `unpriced: ["J"]`, `auto_award: false`.
- **Multi-item sentence resolution:** On Bidder A, `S1`, `S2`, and `S3` each matched distinct verified spans (`Scope items S1 ... are included in our base lump sum`, `Scope items S2 ... are included in our base lump sum`, `S3 ... is included in base`).
- **Missing-base follow-up:** `draft_follow_ups` emitted a Bidder J clarification draft starting with `1. Base price: No verified base price was offered.`.
- **Deviation next actions:** All 3 technical `deviates` findings (`F-R07`, `F-R50`, `F-R97`) emitted `Supplier / Engineer: resolve deviation by providing a compliant alternative or formal deviation request before approval`.

Because `amber/checks.py` was updated after inspecting this output, this package is retained strictly as regression evidence. A new unseen fresh package is frozen in `eval/final_fresh/`.
