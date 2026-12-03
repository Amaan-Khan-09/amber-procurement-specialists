# New unseen set, 3 December 2026

Two checks and one bid package the tool had not been run on before. Labels (`expected.json`) were written and hashed at
16:29 IST, before the first run; the code was fixed at that moment too. **The labels were written by an AI assistant that
also worked on the code, and no person has reviewed them.** The pump documents are fictional and written for this test.

| File | What it is |
|---|---|
| `../../examples/judge_own_data/pump_package/` | fictional pump specification, submittal, bid form and three bids |
| University of Maryland, Baltimore, section 26 22 00 | real owner specification, not republished: https://www.umaryland.edu/media/umb/af/dc/documents/division-26/262200-Low-Voltage-Transformers3.pdf (sha256 `77d857ac5982c14a...`). Other sections from this owner were used earlier |
| Acme Electric T3075K0013B | real datasheet, not republished: https://hubbellcdn.com/specsheet/ACME-T3075K0013B-SPEC-EN.pdf |

`expected.json` sha256 when frozen: `ad8a3245e7d823eac971385a8456b3089c597468b3a1710d68fb5dcf05bf3d2f`. The wording of its "reviewer" note was changed
afterwards and no label was; the file here is `89156a66fa88b02a2f601f7b19c55ddbed6c00433a951d013293a3dc244eb84a`.

Score it yourself: `python scripts/score_unseen_dec3.py`. Model: `gpt-oss-120b` on Groq's free tier, nothing else.

## First run (this is the unseen score)

| | pump | transformer | together |
|---|---|---|---|
| clauses | 18 | 51 | 69 |
| decided without a person | 10 | 13 | 23 |
| of those, right | 9 | 11 | **20 of 23** |
| real failures in the product | 5 | 2 | 7 |
| shown as a deviation | 5 | 0 | **5 of 7** |
| time and cost | 38 s, $0.005 | 5 min 45 s, $0.015 | |

Ten of the transformer's eleven right decisions are "not stated in the submittal".

The three wrong ones:

1. **Transformer 2.3.H, approved, should fail.** The specification prints its degree sign as a small raised zero, so "115 C
   rise" was read as 1150 C and a 150 C product passed. The same typing is in three other files in this project, all from this owner.
2. **Transformer 2.3.J, approved, should go to a person.** The clause applies only to units "indicated to be K-factor rated".
3. **Pump 2.1.H, rejected, should pass.** "Maximum operating fluid temperature: 225 F" was read as a limit on the product
   instead of something it must withstand.

Also missed: aluminum windings where copper is required (the reader reported only matching values).

## What was changed because of it, as general rules

Raised zeros before C or F become degree signs; a temperature that cannot be real is never decided; a different value counts
as stated; clauses that depend on "where indicated" go to a person; maximum operating temperatures and pressures are minimum
capabilities unless the clause says "not exceed"; names under "one of the following" are one requirement; flow units.

## After the changes: development figures, not an unseen score

The same documents, now known to us. Pump, all 18 clauses: 10 decided alone, 10 right, 5 of 5 failures shown. Transformer, the
9 clauses concerned: 2 decided alone, 2 right, 2 of 2 failures shown.

## The bid package

Run once through the web page as a new user would (`pump_package_web_run.json`, 86 s, 15 calls, $0.006). Leveled totals right for
both priced bids (44,150 and 46,900); the unpriced bid is not ranked and blocks the award; it is asked for a price and a
delivery time. 8 of 9 scope cells as labelled; the ninth (P, the pumps) was marked "qualified" and sent to a person.

## The older transformer package again (`../final_heldout/`)

Rerun on the original documents after the changes (`actual/package_rerun_2026-12-03.json`). The free allowance ran out on the
way, so `gpt-oss-20b` finished it and 16 clauses were not checked. Fuses (2.1.G) and the pressure relief device (2.1.I.5) go to a
person, the second with the supplier's own line; the seismic clause (2.3.A) was not checked (network error). Two approvals there
rested on part of a clause (a drain valve "with sampling device" approved on its size; "one for each bushing well" approved
without a count). Both kinds now go to a person; that package has not been run again since.
