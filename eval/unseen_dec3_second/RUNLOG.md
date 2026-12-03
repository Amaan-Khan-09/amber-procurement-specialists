# Second unseen set, 3 December 2026

Two checks the tool had not been run on before. Labels (`expected.json`) were written and hashed at 16:52 IST, before the run; the
checking code was hashed at 16:58 and was the same when the run ended at 19:20. It was run once. **The labels were written by an AI
assistant that also worked on the code, and no person has reviewed them.** The fan documents are fictional and written for this test.

| File | What it is |
|---|---|
| `fan_spec.pdf`, `fan_offer.pdf` | fictional roof fan specification and submittal sheet, 15 clauses as the tool reads them |
| Washington State University, section 26 22 00 | real owner design guide, not republished: https://wpcdn.web.wsu.edu/wp-fais/uploads/sites/2870/2025/05/26-22-00-Low-Voltage-Transformers_20250501.pdf (sha256 `af918cc3e63aee82...`) |
| Acme Electric T3075K0013B | real datasheet, not republished: https://hubbellcdn.com/specsheet/ACME-T3075K0013B-SPEC-EN.pdf. **Not new:** also used in `../unseen_dec3/` |

`expected.json` sha256 when frozen: `9e823ef75df6222c3004e60e35cc1cf1f2c0744ded85f0847f7bb9ebb9866a41`. The wording of its "reviewer" note and
the line endings were changed afterwards and no label was; the stored file (LF) is `6a8c5b6a67a12982136ac75193887770f15d6ec7850de89d5f354789b8ed5024`.

**Which code was tested:** commit `29d7ca3`, not the later `998be23`.

Score it yourself: `python scripts/score_unseen_dec3_second.py`. Model: `gpt-oss-120b` on Groq's free tier, nothing else.

## The run (this is the unseen score)

| | fan | transformer | together |
|---|---|---|---|
| clauses | 15 | 16 | 31 |
| not checked: the free allowance ran out (HTTP 429) | 0 | 6 | 6 |
| decided without a person | 8 | 4 | 12 |
| of those, equal to the first label | 7 | 1 | **8 of 12** |
| or equal to a second answer the label's own note allowed | 8 | 2 | **10 of 12** |
| failing products approved | 0 | 0 | **0** |
| real failures in the product | 4 | 0 | 4 |
| shown as a deviation | 3 | | **3 of 4** |
| time and cost | 35 s, $0.004 | 79 s, $0.003 | |

The two that are wrong under any reading are rejections:

* **Transformer 2.02.C and 2.02.D.** Tap rules "for transformers smaller than 3 kVA" and "7.5 to 24 kVA" were applied to a 75 kVA unit.

The two that only the notes allow:

* **Fan 2.2.I, rejected.** 82 °C offered, 180 °F asked: 179.6 °F, short by less than the rounding of "82".
* **Transformer 2.02.E, approved.** "Two 2.5% taps above and below": the quote gave the 2.5 % and not the number of taps.

The real failure not shown as one: **fan 2.2.B**, 16.2 sones against 14.5. The program had no definition of a sone, so it went to a person.

This is a small set. Twelve decisions cannot establish an accuracy rate.

## What was changed

Clauses for another size are set aside: that rule was written between freezing this set and running it, because of a different
specification (`../unseen_dec3/`), and is in `998be23`. The labels here already said "not this size", so its author knew such
clauses existed in this file too; it is not evidence from unseen documents. Because of this run, as general rules: a unit the
program cannot define is compared with itself only; a miss smaller than the rounding of a converted number goes to a person;
"direct drive" answers "belt drives are not permitted"; a tap size does not prove a number of taps; a spent allowance is said in
plain words, with "run this review again" as the next step.

## After the changes: development figures, not an unseen score

The saved reading decided again by the new code, with no model call (`fan_after_fixes.json`, `wsu_after_fixes.json`). Fan: 9 decided
alone, 9 right, 4 of 4 failures shown. Transformer: 2 clauses set aside, 1 decided alone and right, 6 still not checked.
