# Five-minute judge demo script (fictional pump package)

Open **Saved results** in the local web app or the public read-only demo, then select `fictional_pump_2026-12-05_06c113b`. This is a regression replay of the first web upload, run on 5 December 2026 against code revision `06c113b`; the original first response is preserved in `eval/pump_rehearsal_2026_12_05/first_output.json`. All bids, specifications and submittals are fictional. The saved result was copied without editing its findings.

| Time | Screen | Say |
|---|---|---|
| 0:00–0:35 | Saved results → fictional Harbor Clinic CHWP-1 package | “Three specialists read the same purchase: bid scope and price, product compliance, and delivery risk.” |
| 0:35–1:35 | Bid comparison | “P quotes $41,800. Its $2,350 diffuser add makes the leveled total $44,150. Q is $46,900 with all three scope rows included. R has no base price and stays out of the price ranking.” |
| 1:35–2:25 | P technical findings and side-by-side source view | “P's submittal is rejected: efficiency 69% against 72%, carbon-steel rather than stainless shaft, ODP rather than TEFC motor, and one rather than two spare seals. The working-pressure row remains for human review. Click a clause to see the specification and offer pages.” |
| 2:25–3:15 | Delivery and final decision | “P has a 100% modeled late chance and Q 0% in this scenario. The package holds award and says pursue Q for its selected product submittal; the supplier acts next. These are scenario forecasts, not vendor commitments.” |
| 3:15–4:10 | Printable report and Excel | “The same P $44,150, Q $46,900, R unpriced and pursue-Q decision carry into the report and workbook. The workbook shows each bid's blockers and next action.” |
| 4:10–5:00 | Limitations and setup | “The no-key demo opens this saved result. A new upload uses a configured model. Q's technical submittal has not been checked, so this is a clarification target, not an award approval.” |

The original first web response incorrectly marked P's S1 qualified and lost Q's base price. General fixes were added with failing regression tests before the saved replay. Do not call the replay an independent unseen accuracy result.
