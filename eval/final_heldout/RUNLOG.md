# Final-package preparation and regression run log

## Status

This package was frozen against candidate baseline `3f03869` in commit
`0679c2b`. Its inputs and provisional labels were recorded before Amber ran.
The labels have **not** been independently reviewed.

The first run exposed two general failures: repeated short PDF headers hid the
scanned specification body, and a garbled model number prevented the verified
drawing number from linking the offer to the bid. Those failures were fixed
after seeing this package. It is therefore a **development regression package**,
not a fresh held-out evaluation. A different package is required for a final
unseen score.

## Provenance

- Public specification and approved submittal: California eProcure event
  `5225/0000033334`; originals and hashes are in `manifest.json` and
  `SOURCES.md`.
- Commercial bids, bid form, schedule and delivery evidence: simulated and
  labelled as such in `SOURCES.md`.
- Required date: 3 May 2027 in the simulated equipment schedule.
- Independent label reviewer: pending. Use `reviewer_worksheet.csv` without
  showing Amber's output to the reviewer.

## Commands and runs

| Run | Command | Mode | Result |
|---|---|---|---|
| Frozen first read | `.venv\\Scripts\\python.exe scripts\\run_final_heldout.py --provider groq --out eval\\final_heldout\\actual\\package_live.json` | live; Groq `openai/gpt-oss-120b` | 12 calls; 31.126 s; $0.00332 estimated. Only 8 product-section dispositions because the PDF body was not detected as scanned. Bid J had null base and adjusted prices, was absent from the priced ranking, and blocked award. |
| Post-fix regression | `.venv\\Scripts\\python.exe scripts\\run_final_heldout.py --provider groq --ocr gemini --out eval\\final_heldout\\actual\\package_ocr_regression.json` | live; Groq + Gemini OCR | 44 recorded Groq calls and 8 Gemini calls; 499.276 s; $0.042799 estimated. Four later Groq steps were rate-limited and failed safely. 63/63 parsed clauses had dispositions: 3 complies, 0 deviates, 8 missing, 52 unclear; 30 were marked not checkable. The bid/offer product link matched. |

The post-fix commercial and delivery result remained conservative:

- Bid J: base and adjusted price `null`; never placed in the priced ranking.
- Priced order: A then B. No automatic award.
- A and B: projected late against 3 May 2027. J: projected before the date but
  still ineligible for ranking because price was missing.
- The final decision names incomplete price, scope and submittal evidence as
  blockers instead of converting a fast delivery date into an award.

## Provisional safety and usefulness reading

These counts compare the regression output with the frozen **provisional**
labels. They must not be presented as independent validation.

| Measure | Result | Target | Gate |
|---|---:|---:|---|
| Critical unsupported approvals | 0 | 0 | provisional pass |
| Missing-base bids in priced ranking | 0 | 0 | pass |
| Mandatory escalation routing | three provisional dimension labels were unresolved but routed as supplier missing-evidence actions rather than engineer review | 0 missed | not certified |
| Correct autonomous decisions among 7 provisionally answerable labels | 1/7 (14%) | at least 60% | fail |
| Unnecessary handoffs among those 7 | 5/7 (71%) | at most 25% | fail |
| Material citation errors | none observed in the inspected output | 0 | provisional only |

The result is safe but not useful enough for the stated final gate. Do not edit
the frozen labels. If tuning continues, keep this package in regression and use
a fresh package for the next evaluation.

## Browser check on the candidate working tree

On 29 November 2026 the local app at port 8014 completed:

1. upload the committed fictional transformer spec and supplier PDF;
2. select the own-project path;
3. run with Groq;
4. open the cited page and verify the highlighted quote;
5. agree with one review action;
6. reload, open Saved results, and observe `1 of 7` persisted.

The model was rate-limited after one call. The run completed safely in 4 s at
an estimated $0.001 with 7/7 visible `unclear` dispositions and specific
engineer actions. This proves graceful failure and persistence, not autonomous
accuracy.

## Candidate suite

```powershell
.venv\Scripts\python.exe -m pytest -q
```

Result: **221 passed in 658.28 seconds (10:58)** on 29 November 2026.

## Submission-link and team checks

- Public GitHub repository: reachable on 29 November 2026.
- GitHub Pages demo and case page: HTTP 200 on 29 November 2026.
- Devpost challenge page: reachable and states that teams require 2–4 members.
- Team gate: **not confirmed**. The repository records only one Git author and
  the submission checklist has no team names or affiliations. Git authorship is
  not a team roster; the entrant must provide at least two actual team members
  and their affiliations before this gate can pass.
