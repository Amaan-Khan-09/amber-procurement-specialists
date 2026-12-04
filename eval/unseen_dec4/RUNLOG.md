# Third unseen set, 4 December 2026

One check the tool had not been run on before. Labels (`expected.json`, sha256 `f5c4c966e9939a4c0d0f561bf5fc6ddb6f811a9e3278c96d548c821dffaee268`)
were written and hashed at 06:33 IST, before the run, with the code at commit `40147e8`. It was run once. **The labels were written by
an AI assistant that also worked on the code, and no person has reviewed them.**

| Document (real, not republished) | Link | sha256 |
|---|---|---|
| University of Houston, master specification 26 22 00 (2014) | https://www.uh.edu/facilities-services/departments/fpc/master-specs/26-22-00-low-voltage-transformers.pdf | `afe27ad9eda167a3...` |
| Jefferson Electric, three-phase ventilated catalog section | https://res.cloudinary.com/wholesale-plumbing/image/upload/Documents2/BEMAG_423_2199_000_Specification_Sheet.pdf | `0038ac3893eda3f3...` |

Item: T-7A, 75 kVA, 480 V delta to 208Y/120 (`schedule_tx.csv`). Model: `gpt-oss-120b` on Groq's free tier. 63 clauses, 9 minutes,
$0.021 at list price.

## Result

| | |
|---|---|
| clauses | 63 |
| not checked: the free daily allowance ran out (HTTP 429) | **18** |
| decided without a person | **4** |
| of those, equal to the label | 4 |
| failing products approved | 0 |

All four decisions are "not stated in the submittal", the easiest kind. **This run says very little about accuracy.** It shows
how little a general catalog section settles against a long specification that mostly covers another kind of transformer.

## What it showed wrong

The tap clauses (2.2.C and 2.3.D) were both sent to a person although the catalog line answers them. Two requirements quoted the
same line, "Taps: ...", and the guard against one line proving two different things fired. Since fixed: a labelled line answers
every requirement about its label. The fix has a test; it was not re-run on these documents.
