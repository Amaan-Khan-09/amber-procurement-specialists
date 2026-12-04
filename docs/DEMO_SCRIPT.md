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
| 0:30–1:20 | Result summary, triage bar, and coverage | “Every parsed clause has a visible disposition and one owner bucket—Agent decided, Supplier action, or Engineer review—with one-click filters. Ambiguous or rate-limited items fail safely to `unclear` with clear next actions.” |
| 1:20–2:05 | Ambient-rating finding, **Compare side by side** | “The spec asks for 500 kVA at 40 °C. The offer says 600 kVA at 30 °C. A bigger number at the wrong condition is not enough. Both pages are highlighted; the next action is a rating at 40 °C.” |
| 2:05–2:35 | Add reviewer note, agree with handoff, reopen Saved results | “The reviewer’s action is saved with the finding. The reopened case shows the note and the outstanding queue.” |
| 2:35–3:35 | Project Alpha case: bid, submittal and delivery chain | “For this fictional purchase, bid scope and price, product fit and arrival risk feed one award view. The apparent low price is not a safe award if the base is missing. A supplier reply can update the evidence, and the case resumes.” |
| 3:35–4:15 | Missing-price result and switchgear/UPS known-failure evidence | “A missing bid base stays unpriced and blocks award. The UPS peak-efficiency and overload quotes now go to review. The switchgear maker restriction is visible with a source, rather than disappearing from the checklist.” |
| 4:15–5:00 | Results and honest limits | “On requirements from documents the project already knows, every decision it made alone matches our labels, and about two in three go to a person. On an unfamiliar 265-clause specification more than nine in ten do. We found approvals there that rested only on matching words, and now those go to a person too. No independent engineer has reviewed our answer keys yet.” |

**Before submitting the video:** show the web app live on a worked upload and the Project Alpha case. Say on screen
that Project Alpha, its bids and its vendors are fictional.
# Buyer handoff to show (4 December regression)

Open the saved fictional pump package or run it with the files in `examples/judge_own_data/pump_package/`.
Read the comparison across each bid: leveled cost, technical verdict, late chance, blockers and who acts next. Point out
that P's $41,800 base becomes $44,150 after the diffuser add, yet its submittal is rejected and its delivery forecast is
late. Q is $46,900 and forecast on time; ask for its selected product submittal. R has no base price, stays outside the
priced ranking and needs a firm price and delivery commitment. The decision says to pursue Q for confirmation, not to
award it. Download the workbook and show the same blocker and next-action rows on the Bid tab. This scripted result uses
saved December 3 model readings; call it a regression demonstration.
