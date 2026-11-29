# Five-minute judge demo script (candidate, not recorded)

**Use the working local web app, not the static Pages copy.** The judge-first
path is a new project upload; the Project Alpha case then shows how separate
specialists affect one purchase. Results and claims below come from
[`eval/phase2_real/RUNLOG.md`](../eval/phase2_real/RUNLOG.md). Bids, supplier
replies and Project Alpha vendors are fictional. Do not present the public
Cal Poly/Eaton run as a completed purchase or as independent validation.

## Prepare

1. From the README clean-start commands, run `.venv\Scripts\python.exe -m amber.web`.
2. Put a working free Groq key in `.env`; never show it on screen. Check the
   remaining daily allowance before recording.
3. Have `examples/judge_own_data/transformer_spec.pdf` and
   `transformer_offer.pdf` ready. These are fictional first-use examples.
4. Open the saved Project Alpha case page for the end-to-end segment.

| Time | Screen | Narration |
|---|---|---|
| 0:00–0:30 | Check a submittal, upload both transformer PDFs, select **Review my project** | “A judge can bring a specification and supplier PDF without our equipment tag or checklist. These small PDFs make the first run quick.” |
| 0:30–1:20 | Result summary and coverage | “Every parsed clause has a visible disposition. If the free model is available, show the saved measured result. If it is rate-limited, Amber completes with `unclear` findings and engineer actions rather than pretending the documents are missing.” |
| 1:20–2:05 | Ambient-rating finding, **Compare side by side** | “The spec asks for 500 kVA at 40 °C. The offer says 600 kVA at 30 °C. A bigger number at the wrong condition is not enough. Both pages are highlighted; the next action is a rating at 40 °C.” |
| 2:05–2:35 | Add reviewer note, agree with handoff, reopen Saved results | “The reviewer’s action is saved with the finding. The reopened case shows the note and the outstanding queue.” |
| 2:35–3:35 | Project Alpha case: bid, submittal and delivery chain | “For this fictional purchase, bid scope and price, product fit and arrival risk feed one award view. The apparent low price is not a safe award if the base is missing. A supplier reply can update the evidence, and the case resumes.” |
| 3:35–4:15 | Missing-price result and switchgear/UPS known-failure evidence | “A missing bid base stays unpriced and blocks award. The UPS peak-efficiency and overload quotes now go to review. The switchgear maker restriction is visible with a source, rather than disappearing from the checklist.” |
| 4:15–5:00 | Results and limits slide | “On a complete public package, the first run exposed hidden scanned pages and a lost model identifier. The general fixes raised coverage from 8 to 63 clauses, restored the product link, and kept a missing-price bid out of the ranking. But this is now regression evidence, usefulness was below target on provisional labels, and independent review is pending. We are holding.” |

The 29 November browser rehearsal completed upload, source viewing, one saved
review and reopen on the candidate. Groq then rate-limited the run after one
call, so rehearse once more with allowance available before recording.

**Before recording a submission video:** replace the final row with a live,
independently reviewed fresh-set result and only the score it supports. If the
hold gates remain open, do not record a readiness claim.
