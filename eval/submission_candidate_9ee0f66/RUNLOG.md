# Submission candidate checkpoint — 4 December 2026

Candidate code and presentation commit: `9ee0f6663b4aada1b41e696922b23d075dd04af4`.
This record was written after the candidate run; it does not alter the candidate.

## First recorded candidate result

The team chose an existing frozen package. We used the saved fictional pump-package model readings from
`eval/unseen_dec3/pump_package_web_run.json` and ran the candidate's package combination and workbook export on them.
This is a **deterministic regression**, not a fresh model run or an independent blind score. The original reading was
15 Groq `gpt-oss-120b` calls, 86.039 seconds, and $0.005832 estimated. The candidate replay and workbook took
0.402 seconds and zero model calls ($0 new model cost).

| Bid | Leveled cost | Technical | Delivery | Candidate action |
|---|---:|---|---|---|
| P | $44,150 ($41,800 base + $2,350 diffuser add) | reject | P(late) 100%; P50 3 Jun 2027 | supplier and engineer resolve deviations; hold |
| Q | $46,900 | no submittal supplied | P(late) 0%; P50 5 Mar 2027 | pursue for technical confirmation; request selected product submittal |
| R | null; outside priced ranking | no submittal supplied | no quoted lead time or forecast | request complete firm base price, delivery commitment and submittal |

No automatic award. The candidate's `pursue=Q` is a **clarification priority**, not a technical approval or award.
The workbook Bid tab contains the same delivery risk, blockers and next action for each bid. The web comparison renders
those structured fields. The focused package test checks the MCP-shaped `run_package_review` result and exported workbook.

## Accuracy and safety evidence

The original December 3 first unseen set made 20/23 correct autonomous decisions, showed 5/7 real failures and made
three wrong decisions. After the fixes, the saved pump readings yield 10/10 correct autonomous decisions and 5/5
failures surfaced; the nine transformer clauses replayed yield 2/2 correct autonomous decisions and 2/2 failures
surfaced. The second December 3 first run was 8/12 correct against primary labels (10/12 including alternatives
allowed by the frozen notes), 0 failing products approved, 3/4 failures surfaced, and 6/31 clauses unchecked after
the model allowance ran out. The post-fix saved fan and transformer readings are development regressions, not fresh
accuracy measurements. These labels were AI assisted and have no independent reviewer.

The partial-clause guards, size applicability checks, and operating-condition caveats passed the focused local tests
(`67 passed`). The original three jury concerns passed the local/clean checks: earliest PO need date is invariant to
tag order; an unchecked vendor lead time is an assumption with a human handoff; supplier replies can be found with
LF or CRLF. The buyer, delivery and replay subset passed `15/15` locally. A Git archive of the candidate, extracted
into `runs/candidate_9ee0f66_clean/`, passed `33` tests with `1` skipped (public datasheet not downloaded in that
archive). Its normal MCP demo listed all nine tools and called `assess_delivery_risk` successfully.

No critical unsupported approval was observed in these focused regression checks. They do not establish a zero-error
rate on new documents. The current candidate has no new live model run, so new-run cost, model latency, unchecked
clause count, and autonomous accuracy are **not measured**. The old pump model run had 18/18 clause dispositions and
zero unchecked clauses; that coverage belongs to the saved reading.

## Open submission gate

This existing package was inspected before this candidate and does not include a technically proven Q submittal.
It therefore cannot serve as Nithish's independent blind three-offer package with an evidenced recommendable offer.
Keep any new Nithish labels separate until a first live run is recorded, and retain that first output if later tuning
changes the result. No push or Devpost submission was made.
