# Results

## Independent five-pair compliance check, 4 December 2026

The frozen `949226a287c26adfef597895c79ca6d5b47a55f2` first run on five previously unseen synthetic spec/submittal PDF pairs yielded **13/20 accepted clause outcomes**, **12/12 correct autonomous decisions**, **zero unsupported approvals**, and **1/6 critical deviations directly identified**, according to the independent reviewer. Five critical deviations were sent to human review; four included the decisive facts, and the air-handler airflow finding cited the wrong operating point. The five-pair run was analysed after scoring and is no longer an unseen set for further development. This is a compliance check, not an end-to-end award score. The original source files and responses are retained by the team outside this repository.

### First-run error causes

This table classifies the five critical handoffs and the two other apparent misses against the preserved first responses and source pages. The reviewer’s per-item acceptance worksheet was not available for this audit; **U04 R02 is a reconstructed seventh miss**, not a confirmed change to the reported 13/20 score. Codes: OP = operating point or condition; UNIT = unit or numeric range; TBL = table row or selected column; REV = superseded or revised rating; SCAN = unread image page; MULTI = requirement across clauses; CTX = excerpt lacks needed context; MODEL = model misread of selected versus optional content. No item in this set was attributed to MULTI.

| Finding | Cause | Fixable in code? | First-run evidence and why the outcome was not settled |
|---|---|---|---|
| U01 R01, critical | OP, CTX | Yes, when the operating row is legible | The cited 11,000 cfm is at 1.0 in. w.g.; the requirement is 10,000 cfm at 2.0 in. w.g., where the table says 9,800 cfm. The cited excerpt omitted the pressure row. |
| U01 R03, critical | MODEL | Partly; explicit selected/optional wording can be checked | MERV 8 is furnished; MERV 13 is an excluded option. The first result handed off instead of identifying the selected-filter deviation. |
| U02 R01, critical | OP, REV | Partly; an explicitly superseded rating can be rejected | Revision 01 is superseded. Controlling revision 02 says 192 kW at 35°C, equivalent to the required 95°F, below the 200 kW minimum. |
| U03 R02, critical | TBL | Yes, with an explicit selected-column label | NEMA Type 1 belongs to the selected WF-40N; Type 12 belongs to comparison-only WF-40X. The first result did not settle the selected column. |
| U03 R03, critical | TBL | Yes, with an explicit selected-column label | The selected WF-40N says factory bypass “Not installed”; “Installed” is in the comparison column. |
| U04 R02, reconstructed | SCAN | Not from unread pixels; code can route the page to review | Page 1 refers to a signed electrode-material certificate on image-only page 2. Cache-only OCR left that page unread, so its 316L statement was not checked. |
| U04 R04 | UNIT | Yes, by parsing a numeric range | The cited selected output is 4–20 mA; the first code path read the dash as a negative number and handed it off. |

U05 R04 was an appropriate handoff: its process-side connection drawing was pending and the required 4 in. flange could not be verified. The later fixes and replays below are regression evidence only; this table does not revise the frozen first-run score.

### Historical bid-total discrepancy (development documents)

The saved `examples/BL1.json` bid reading levels B1 to **$4,536,000** versus the development key's **$4,506,000**: it adds the $30,000 S8 startup allowance. B2 is **$4,777,000** versus **$4,899,000**: it omits the $152,000 S2 enclosure allowance and adds the same $30,000 S8 allowance. B3 and B4 match that key. This is a scope-classification difference, not an addition error. The bid form calls for startup by the manufacturer's representative; the cited bids say startup is included, but the key itself marks the staff-qualification reading for human review. B2 says “weather protective enclosure,” while the form asks for sound attenuation too. A reviewer must resolve those scope readings before treating either keyed total as definitive. The key and saved outputs were not changed.

The code now separately rejects a base price when a clearly itemized unit-price table has an extension error or its extensions do not sum to the cited total. That guard prevents an unsupported price entering ranking; it does not convert these historical scope readings into a new accuracy score.

After that first result was preserved, commit `a56caf9c9936481eb3f3936c8073a28d556ba104` addressed six affected findings. The deterministic replay of the same PDFs and saved model readings changed five handoffs to cited deviations and one to a supported compliance decision. The material certificate image and missing connection drawing remain handoffs. The separate regression outputs and methods are retained by the team outside this repository. **Do not add this replay to the first-run score or count it as fresh model performance.** A new independently keyed blind set is needed to measure transfer.

## Earlier results, 3 December 2026

Everything below this section is dated history of earlier versions; those figures are not today's.

**Same saved model readings, decided again by today's code** (`python scripts/eval_handoffs.py`; answer keys written
with AI help, not independently reviewed):

| 256 fixed cases (documents we built against) | 27 Nov version | today |
|---|---|---|
| sent to an engineer | 68 | **76** |
| unresolved (engineer + any supplier question) | 127 | **133** |
| correct decisions made alone | 128 | **121** |
| wrong decisions, critical | 1 | 1 |
| missed mandatory escalations | 0 | **1** (G5 R09: the answer matches the key; the set marks it for an engineer) |
| right action on any route | 226 | **222** |

The 42 cases of the two sheets that were new on 27 November (no longer unseen): to an engineer 15, unresolved 26,
correct decisions 15, critical 1 (G13 R10, a label we believe is wrong), missed escalations 1.

The movement from 27 November comes from changes made before 3 December. The 3 December fix changed no outcome in this
set: running it with and without the fix gives the same result case by case.

**What the 3 December fix changed.** On a public 265-clause generator specification checked against a public datasheet
of a much smaller set (`eval/final_fresh/`), the saved run had 26 automatic decisions. Only 11 had labels. Reading the
other 15 against the datasheet:

| Clause | Approved on | Why it was wrong |
|---|---|---|
| oil temperature | an item behind an empty option circle | not marked as supplied |
| fuel level monitoring | a list under "FUEL TANKS (If Selected)" | only with an optional tank |
| ambient temperature display | "Maximum Operating Ambient Temperature" | a rating, not a display |
| exhaust temperature display | the engine data table | not a display |
| run hours since maintenance | "Usable Run Time" of fuel tanks | a different quantity |
| installation to code | a list of code articles | a datasheet cannot show installation (unsupported) |
| customizable interface | an unrelated line | quote does not support it |

With the new rules applied to the saved decisions and quotes (not a new model run), automatic decisions fall to 18. One
labelled correct approval (coolant level) is now also sent to a person. On the 289 saved requirement checks
(`scripts/replay_decisions.py`) the same 209 stay correct and 96 of 96 automatic decisions match.

A made-up transfer switch, with expected answers fixed before the first run, showed one wrong automatic approval
("transfers since last maintenance" approved on a total count) and one clear failure (42 kA where 65 kA is required)
sent to a person instead of marked as a deviation. After the fix the first goes to a person; the second is unchanged.

**A new unseen set after that fix** ([`eval/unseen_dec3/RUNLOG.md`](../eval/unseen_dec3/RUNLOG.md); labels written by an AI before
the run, not reviewed by a person): 69 clauses, 23 decided alone, 20 right, 5 of 7 real failures shown. The three wrong
decisions and their causes are listed there. After general fixes the same documents, now development material, give no wrong
automatic decision on the clauses run again. On the 289 saved checks the figures are unchanged (209, and 96 of 96).

**A second unseen set, run once on commit `29d7ca3`** ([`eval/unseen_dec3_second/RUNLOG.md`](../eval/unseen_dec3_second/RUNLOG.md); labels by
an AI before the run, not reviewed by a person; one of its two datasheets had been used before): 31 clauses, 6 not checked
(allowance spent), 12 decided alone. 8 equal the first label, 10 counting second answers the labels allowed beforehand. No
failing product approved; 3 of 4 real failures shown. Both wrong decisions applied tap rules for other sizes. After the fixes the
saved reading gives 10 decided alone, 10 right, 4 of 4 failures shown: development figures. The 289 saved checks are unchanged.

**A third set, 4 December** ([`eval/unseen_dec4/RUNLOG.md`](../eval/unseen_dec4/RUNLOG.md)): a University of Houston specification
against a Jefferson Electric catalog section, 63 clauses. 18 not checked (allowance spent), 4 decided alone, all "not stated"
and equal to the label. It found one fault (two tap clauses held back because they quoted one line), fixed and tested.

**Confidence against the labels** (same 289 checks, `python scripts/calibration.py`): 0.90 and above 77 of 77; 0.70 to 0.89 19 of 19;
0.50 to 0.69 105 of 174; below 0.50 8 of 19. Seen documents, so this is about the score's order, not accuracy on new ones.

Also fixed the same day, from a hands-on audit with a made-up switchboard package: NEMA Type 12 was approved where Type 1 is
required (codes are now compared whole); the buyer's schedule could be quoted to a supplier as "your submittal"; switchboards
had no market forecast; article titles and name lists became findings; an open answer could show 0.95 confidence; "price TBD"
counted as included, and a missing delivery time was not asked for. Likely failures that code cannot prove are now marked
"likely deviation" and always go to a person.

## Phase 2 candidate, 29 November 2026

The latest candidate adds general selected-configuration handling without
turning family-catalogue availability into an approval. A project drawing may
prove an explicit material/fluid contradiction; unlabeled drawing dimensions
go to an engineer; drawing identifiers tolerate harmless spacing and `No.`
differences. A numeric temperature condition cannot inherit an unrelated fluid
deviation. Groq HTTP 429 now tries the smaller free Groq model with the same key
before failing safely. The focused suite passed 60/60 and the complete suite
passed **229/229 in 255.52 seconds**.

The v3 live diagnostic completed 63/63 dispositions and corrected the three
previous dimension routes, but inspection found the numeric/material
cross-contamination described above. It is superseded and not scored. The
corrected v4 attempt exhausted both free Groq model limits after five successful
calls; it withheld award and ranked no missing-base bid, but left 61 clauses
unclear and is not accuracy evidence. This preserves the Groq allowance as a
first-ten-minutes risk rather than hiding it.

The newest reproducible package evidence is
[`eval/final_heldout/RUNLOG.md`](../eval/final_heldout/RUNLOG.md). A complete
public California transformer specification and approved supplier submittal
were frozen with simulated bids and delivery evidence. The first read exposed
general PDF-scan and product-linking failures; after fixing them the regression
run produced 63/63 clause dispositions (3 complies, 0 deviates, 8 missing,
52 unclear), linked the exact offered product, kept the missing-price bid out
of the ranking, and withheld award. The run cost an estimated $0.042799 and
took 499.276 seconds. Because the code was tuned after this case, it is no
longer a fresh held-out evaluation.

Against the frozen provisional labels, the post-fix regression had zero
critical unsupported approvals and zero missing-base bids ranked, but only
1/7 correct autonomous decisions among provisionally answerable labels and
5/7 unnecessary handoffs. Three provisional engineer-review labels remained
unresolved but were routed as supplier missing-evidence actions, so the
mandatory-escalation gate is not certified. Independent review is pending.

The exact-tree browser check completed upload, opened a highlighted cited page,
saved a review action and reopened it. Groq returned HTTP 429 after one call;
Amber completed safely with 7/7 visible unclear dispositions. This is evidence
of graceful failure and persistence, not autonomous accuracy.

The reproducible run log is [`eval/phase2_real/RUNLOG.md`](../eval/phase2_real/RUNLOG.md).
Known-failure live reruns: the missing-price bid is unpriced and blocks award;
the two UPS comparator errors are now human review; and all 26 parsed
switchgear excerpt clauses have dispositions, including the cited manufacturer
restriction. The switchgear run still left 11 clauses without checkable
conditions. The custom-project browser upload produced 7/7 dispositions and
persisted a review action after reopening.

The first **complete public transformer-section** run found 95 clauses and
showed 95 dispositions. Forty-four had no checkable condition. On the 26
provisionally labeled clauses, 7 unsupported autonomous approvals and 7 missed
reviews were found. A deterministic replay of the new family-catalog guard
reduced those to 0/26, while correct autonomous decisions were 0/26: safety
improved at a clear usefulness cost. The same-model live post-fix rerun then
showed 95/95 dispositions and routed all 95 to review. On the frozen 26-label
subset it had zero unsupported approvals and zero missed mandatory reviews,
but also zero autonomous decisions and nine unnecessary handoffs. Fifty-five
of 95 clauses were not checkable. These labels have not been independently
reviewed, and the pair uses a family catalog without a selected project offer.
This case has become a regression case. The final fresh set is still pending.

The no-key browser path uploaded a fictional unfamiliar transformer pair and
completed on local `qwen3:8b` at $0 in 464.5 seconds. That run found an
unmarked enclosure choice being falsely approved. After a general choice-list
guard, the normal-entry rerun took 437.3 seconds and produced 7/7 dispositions:
two complies, one deviation, and four review handoffs. All six substantive
provisional labels matched; the extra product-section heading was visibly not
checkable. This is reproducible workflow evidence on fictional documents, not
an independently reviewed public-document accuracy result.


Every number comes from `python scripts/eval_handoffs.py`. All versions read the same saved model output; earlier versions' answers are the ones their own code produced (`eval/handoff_set/frozen/`), re-scored against today's keys.

* **v1**: commit 48b321c: anything under 0.70 to one queue
* **v2 original**: commit 9cd1b4e (original baseline): decided / supplier / engineer
* **v3 previous**: commit 1d14f3e: second look at the clause
* **v4 candidate**: candidate: second look on the whole evidence record, second reading of large documents

**Unresolved** is every case sent to an engineer or put to a supplier. No fixed-set case has a supplier follow-up, so no question is counted as resolved. A **wrong decision** is critical when it approves what fails or is not shown, or rejects what complies. A **missed escalation** is any case the key gives to an engineer that was decided or merely asked (tightened this round; earlier versions have none under either definition). Answer keys were written by an AI before the code they score. **No person has reviewed them yet.**

## Fresh datasheets (held-out set 6): candidate frozen first, read once

### Both fresh sheets (n = 42)

| Outcome | v1 | v2 original | v3 previous | v4 candidate |
|---|---|---|---|---|
| Sent to an engineer | 35 (83%) | 26 (62%) | 19 (45%) | 16 (38%) |
| Question to the supplier | 0 (0%) | 9 (21%) | 9 (21%) | 9 (21%) |
| Focused clarification | 0 (0%) | 0 (0%) | 1 (2%) | 1 (2%) |
| **Unresolved (engineer + any question)** | 35 (83%) | 35 (83%) | 30 (71%) | 27 (64%) |
| Correct decision made alone | 6 (14%) | 6 (14%) | 11 (26%) | 13 (31%) |
| Wrong decision, critical | 0 (0%) | 0 (0%) | 0 (0%) | 1 (2%) |
| Wrong decision, minor | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Missed mandatory escalation | 1 (2%) | 1 (2%) | 2 (5%) | 2 (5%) |
| Questions the key agrees are needed | 0 (0%) | 9 (21%) | 9 (21%) | 9 (21%) |
| Questions not needed | 0 (0%) | 0 (0%) | 1 (2%) | 1 (2%) |
| Unnecessary hand-off | 24 (57%) | 15 (36%) | 10 (24%) | 8 (19%) |
| Right action on any route | 32 (76%) | 32 (76%) | 33 (79%) | 33 (79%) |

Every case that differs between the previous version and the candidate:

| Case | Key | v3 | v4 | Why (v4) |
|---|---|---|---|---|
| G12/R07 | complies, decide | complies, engineer (unnecessary hand-off) | complies, decide (correct decision) | computed from the quote: it states 24 volt, electric starter ('Starting motor voltage 24 V') |
| G13/R07 | complies, decide | complies, engineer (unnecessary hand-off) | complies, decide (correct decision) | two independent readings agree, and the second one's quote computes: computed from the quote: it states 24 volt, electric starter ('Eng. Alternator/St |
| G13/R10 | unclear, ask_supplier | complies, engineer (justified hand-off) | complies, decide (incorrect decision) | two independent readings agree, and the second one's quote computes: computed from the quote: it states tier ('All emergency stationary diesel engines |

Every wrong decision or missed escalation by any version on these sheets:

| Case | Key | v2 | v4 | Why (v4) |
|---|---|---|---|---|
| G12/R04 | unclear, engineer | complies, decide (missed escalation) | complies, decide (missed escalation) | offered PMG PMG AVR for Stamford Alternator meets one of: permanent magnet generator, PMG |
| G13/R06 | unclear, engineer | complies, engineer (justified hand-off) | unclear, ask_supplier (missed escalation) | the quote states electronic but not isochronous; not stated anywhere else in the document |
| G13/R10 | unclear, ask_supplier | complies, engineer (justified hand-off) | complies, decide (incorrect decision) | two independent readings agree, and the second one's quote computes: computed from the quote: it states tier ('All emergency stationary diesel engines |

HIPOWER HTW 2000 (G12) and a Gillette SPMI 1 MW sheet (G13). Candidate frozen at `4226fc1`, keys committed at `d4443bb` before any model read them, each read once by `openai/gpt-oss-20b` (the larger model's daily free allowance was used up) with the second reader Qwen 3.8 27B. All versions score the same readings.

What went wrong on them, checked against the pages:

* **G13 R10, the candidate's one new critical error as labelled, is a labelling error.** Page 2 says "All emergency stationary diesel engines are Tier II compliant." The key (written by the AI) says unclear. The key is NOT edited: it is on the blind review sheet. As labelled: 0 critical (previous) to 1 (candidate).
* G12 R04 (missed escalation, every version): the sheet lists a PMG AVR but also calls the alternator self-excited; the agent decided "complies".
* G13 R06 (missed escalation, previous and candidate): asked the supplier about "isochronous" where the key wants an engineer.

### Fresh cross-document cases (fictional bid on the HIPOWER sheet, identical routing)

| Case | Expected | Datasheet only (frozen) | + bid, previous | + bid, candidate frozen | + bid, after the fix |
|---|---|---|---|---|---|
| R19 bid resolves: UL 2085 tank | complies, decide | unclear, ask_supplier (supplier question: not needed) | complies, decide (correct decision) | complies, decide (correct decision) | complies, decide (correct decision) |
| R15 bid resolves: heater | complies, decide | unclear, ask_supplier (supplier question: not needed) | complies, decide (correct decision) | complies, decide (correct decision) | complies, decide (correct decision) |
| R08 real conflict: 159.4 vs 142 gph | unclear, ask_supplier | deviates, engineer (justified hand-off) | complies, decide (incorrect decision) | complies, decide (incorrect decision) | unclear, ask_supplier (supplier question: well-founded) |

**The frozen candidate (and the previous version) approved the conflicting figure.** It is a critical error. The cause was a datasheet reading below the confidence line being overridden by the bid. Fixed afterwards with a regression test; the fixed result is not an unseen result.

## Fixed development set (documents seen while building: a repair record, not an unseen score)

### All like-for-like cases (n = 256)

| Outcome | v1 | v2 original | v3 previous | v4 candidate |
|---|---|---|---|---|
| Sent to an engineer | 148 (58%) | 102 (40%) | 77 (30%) | 68 (27%) |
| Question to the supplier | 18 (7%) | 59 (23%) | 57 (22%) | 56 (22%) |
| Focused clarification | 0 (0%) | 0 (0%) | 10 (4%) | 3 (1%) |
| **Unresolved (engineer + any question)** | 148 (58%) | 161 (63%) | 144 (56%) | 127 (50%) |
| Correct decision made alone | 88 (34%) | 94 (37%) | 111 (43%) | 128 (50%) |
| Wrong decision, critical | 2 (1%) | 1 (0%) | 1 (0%) | 1 (0%) |
| Wrong decision, minor | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Missed mandatory escalation | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Questions the key agrees are needed | 17 (7%) | 56 (22%) | 56 (22%) | 56 (22%) |
| Questions not needed | 1 (0%) | 3 (1%) | 11 (4%) | 3 (1%) |
| Unnecessary hand-off | 97 (38%) | 58 (23%) | 36 (14%) | 31 (12%) |
| Right action on any route | 210 (82%) | 218 (85%) | 213 (83%) | 226 (88%) |

### Datasheet requirements (n = 184)

| Outcome | v1 | v2 original | v3 previous | v4 candidate |
|---|---|---|---|---|
| Sent to an engineer | 128 (70%) | 94 (51%) | 68 (37%) | 59 (32%) |
| Question to the supplier | 10 (5%) | 44 (24%) | 43 (23%) | 42 (23%) |
| Focused clarification | 0 (0%) | 0 (0%) | 10 (5%) | 3 (2%) |
| **Unresolved (engineer + any question)** | 128 (70%) | 138 (75%) | 121 (66%) | 104 (57%) |
| Correct decision made alone | 46 (25%) | 46 (25%) | 63 (34%) | 80 (43%) |
| Wrong decision, critical | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Wrong decision, minor | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Missed mandatory escalation | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Questions the key agrees are needed | 10 (5%) | 43 (23%) | 44 (24%) | 44 (24%) |
| Questions not needed | 0 (0%) | 1 (1%) | 9 (5%) | 1 (1%) |
| Unnecessary hand-off | 87 (47%) | 54 (29%) | 30 (16%) | 25 (14%) |
| Right action on any route | 149 (81%) | 150 (82%) | 144 (78%) | 157 (85%) |

### Bid and datasheet together (n = 22)

| Outcome | v1 | v2 original | v3 previous | v4 candidate |
|---|---|---|---|---|
| Sent to an engineer | 13 (59%) | 6 (27%) | 7 (32%) | 7 (32%) |
| Question to the supplier | 2 (9%) | 3 (14%) | 2 (9%) | 2 (9%) |
| Focused clarification | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| **Unresolved (engineer + any question)** | 13 (59%) | 9 (41%) | 9 (41%) | 9 (41%) |
| Correct decision made alone | 7 (32%) | 13 (59%) | 13 (59%) | 13 (59%) |
| Wrong decision, critical | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Wrong decision, minor | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Missed mandatory escalation | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Questions the key agrees are needed | 1 (5%) | 3 (14%) | 2 (9%) | 2 (9%) |
| Questions not needed | 1 (5%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Unnecessary hand-off | 7 (32%) | 4 (18%) | 6 (27%) | 6 (27%) |
| Right action on any route | 15 (68%) | 21 (95%) | 22 (100%) | 22 (100%) |

### Product links (n = 4)

| Outcome | v1 | v2 original | v3 previous | v4 candidate |
|---|---|---|---|---|
| Sent to an engineer | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Question to the supplier | 0 (0%) | 1 (25%) | 1 (25%) | 1 (25%) |
| Focused clarification | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| **Unresolved (engineer + any question)** | 0 (0%) | 1 (25%) | 1 (25%) | 1 (25%) |
| Correct decision made alone | 3 (75%) | 3 (75%) | 3 (75%) | 3 (75%) |
| Wrong decision, critical | 1 (25%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Wrong decision, minor | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Missed mandatory escalation | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Questions the key agrees are needed | 0 (0%) | 1 (25%) | 1 (25%) | 1 (25%) |
| Questions not needed | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Unnecessary hand-off | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Right action on any route | 3 (75%) | 4 (100%) | 4 (100%) | 4 (100%) |

### Bid scope cells (n = 44)

| Outcome | v1 | v2 original | v3 previous | v4 candidate |
|---|---|---|---|---|
| Sent to an engineer | 5 (11%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Question to the supplier | 6 (14%) | 11 (25%) | 11 (25%) | 11 (25%) |
| Focused clarification | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| **Unresolved (engineer + any question)** | 5 (11%) | 11 (25%) | 11 (25%) | 11 (25%) |
| Correct decision made alone | 32 (73%) | 32 (73%) | 32 (73%) | 32 (73%) |
| Wrong decision, critical | 1 (2%) | 1 (2%) | 1 (2%) | 1 (2%) |
| Wrong decision, minor | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Missed mandatory escalation | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Questions the key agrees are needed | 6 (14%) | 9 (20%) | 9 (20%) | 9 (20%) |
| Questions not needed | 0 (0%) | 2 (5%) | 2 (5%) | 2 (5%) |
| Unnecessary hand-off | 3 (7%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Right action on any route | 41 (93%) | 41 (93%) | 41 (93%) | 41 (93%) |

## The same 22 package cases with identical routing (`python scripts/compare_package.py`)

Performance **on cases we worked on**.

| Variant | n | right action | to an engineer | correct decisions | questions | wrong decisions | missed escalations |
|---|---|---|---|---|---|---|---|
| datasheet only | 22 | 16 | 8 | 7 | 7 | 0 | 0 |
| datasheet only + look | 22 | 17 | 6 | 9 | 7 | 0 | 0 |
| combined (baseline) | 22 | 21 | 6 | 13 | 3 | 0 | 0 |
| improved (now) | 22 | 22 | 7 | 13 | 2 | 0 | 0 |

## Inspected sheets, now regression material

### G9 Generac (n = 21)

| Outcome | v1 | v2 original | v3 previous | v4 candidate |
|---|---|---|---|---|
| Sent to an engineer | 14 (67%) | 9 (43%) | 7 (33%) | 7 (33%) |
| Question to the supplier | 0 (0%) | 5 (24%) | 5 (24%) | 5 (24%) |
| Focused clarification | 0 (0%) | 0 (0%) | 2 (10%) | 2 (10%) |
| **Unresolved (engineer + any question)** | 14 (67%) | 14 (67%) | 14 (67%) | 14 (67%) |
| Correct decision made alone | 6 (29%) | 6 (29%) | 7 (33%) | 7 (33%) |
| Wrong decision, critical | 1 (5%) | 1 (5%) | 0 (0%) | 0 (0%) |
| Wrong decision, minor | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Missed mandatory escalation | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Questions the key agrees are needed | 0 (0%) | 5 (24%) | 7 (33%) | 7 (33%) |
| Questions not needed | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Unnecessary hand-off | 11 (52%) | 6 (29%) | 5 (24%) | 5 (24%) |
| Right action on any route | 18 (86%) | 18 (86%) | 20 (95%) | 20 (95%) |

### G10 Multiquip and G11 Kohler (fresh last round; an error was found and fixed there) (n = 42)

| Outcome | v1 | v2 original | v3 previous | v4 candidate |
|---|---|---|---|---|
| Sent to an engineer | 31 (74%) | 23 (55%) | 16 (38%) | 13 (31%) |
| Question to the supplier | 2 (5%) | 10 (24%) | 10 (24%) | 10 (24%) |
| Focused clarification | 0 (0%) | 0 (0%) | 2 (5%) | 1 (2%) |
| **Unresolved (engineer + any question)** | 31 (74%) | 33 (79%) | 28 (67%) | 24 (57%) |
| Correct decision made alone | 9 (21%) | 9 (21%) | 14 (33%) | 18 (43%) |
| Wrong decision, critical | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Wrong decision, minor | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Missed mandatory escalation | 0 (0%) | 0 (0%) | 0 (0%) | 0 (0%) |
| Questions the key agrees are needed | 2 (5%) | 10 (24%) | 11 (26%) | 11 (26%) |
| Questions not needed | 0 (0%) | 0 (0%) | 1 (2%) | 0 (0%) |
| Unnecessary hand-off | 25 (60%) | 17 (40%) | 11 (26%) | 8 (19%) |
| Right action on any route | 36 (86%) | 36 (86%) | 36 (86%) | 37 (88%) |

## Development set: previous version to candidate

### Improved (18)

| Case | Key | v3 | v4 | Why (v4) |
|---|---|---|---|---|
| G1/R01 | complies, decide | complies, engineer (unnecessary hand-off) | complies, decide (correct decision) | offered 2000 kW meets >= 2000 kW; offered 2500 kVA meets >= 2500 kVA; unit kVA is not shown in the quote; the unit is in the table heading 'kW (kVA)'  |
| G1/R02 | complies, decide | complies, engineer (unnecessary hand-off) | complies, decide (correct decision) | offered 277/480, 3 Phase, Wye, 4 Wire Voltage - 277/480, 3 Phase, Wye, 4 Wire meets all of: 480Y/277, 3 phase, 4 wire; offered 60 Hz meets == 60 Hz; u |
| G1/R07 | complies, decide | unclear, ask_supplier (clarification: not needed) | complies, decide (correct decision) | computed from the quote: it states 24 volt, electric starter ('Engine Starter - 24 Volt DC Motor') |
| G2/R04 | complies, decide | complies, engineer (unnecessary hand-off) | complies, decide (correct decision) | two independent readings agree, and the second one's quote computes: computed from the quote: it states pmg ('Brushless, Permanent-Magnet Pilot Excite |
| G2/R06 | complies, decide | unclear, ask_supplier (clarification: not needed) | complies, decide (correct decision) | the quote states electronic but not isochronous; the document states isochronous on page 2 ('Frequency regulation, no-load to full-load        Isochro |
| G2/R13 | complies, decide | unclear, ask_supplier (clarification: not needed) | complies, decide (correct decision) | the quote states brushless but not 4 pole, 2/3 pitch; the document states 4 pole on page 3 ('Exhaust flow at rated kW,                                 |
| G2/R14 | complies, decide | complies, engineer (unnecessary hand-off) | complies, decide (correct decision) | two independent readings agree, and the second one's quote computes: computed from the quote: it states class h ('Class H, Synthetic') |
| G3/R06 | complies, decide | unclear, ask_supplier (clarification: not needed) | complies, decide (correct decision) | the quote states electronic but not isochronous; the document states isochronous on page 6 ('Frequency regulation, no-load to-full load                |
| G3/R13 | complies, decide | unclear, ask_supplier (clarification: not needed) | complies, decide (correct decision) | offered 4 meets == 4; the quote states brushless but not 2/3 pitch; the document states 2/3 pitch on page 1 ('installed per NFPA standards.            |
| G4/R01 | complies, decide | complies, engineer (unnecessary hand-off) | complies, decide (correct decision) | offered 1000 kW meets >= 1000 kW; unit kW is not shown in the quote; the unit is in the table heading 'kWe (kVA)' (page 1); offered 1250 kVA meets >=  |
| G4/R07 | complies, decide | unclear, engineer (justified hand-off) | complies, decide (correct decision) | computed from the quote: it states 24 volt, electric starter ('Starting voltage 24 V, negative ground') |
| G5/R09 | complies, engineer | unclear, engineer (justified hand-off) | complies, engineer (justified hand-off) | offered unit mounted Radiator - unit mounted meets all of: unit mounted radiator; the line is about this requirement more than the other that cited it |
| G5/R13 | complies, decide | unclear, ask_supplier (clarification: not needed) | complies, decide (correct decision) | the quote states brushless but not 4 pole, 2/3 pitch; the document states 4 pole on page 2 ('— Oil pump                                     — 4 pole,  |
| G6/R01 | complies, decide | unclear, engineer (justified hand-off) | complies, decide (correct decision) | every 480 V row of the ratings table gives 2000 kW >= 2000 (2 row(s), e.g. '277/480    3   60  2000/2500    3007     2000/2500    3007     1820/22');  |
| G6/R07 | complies, decide | complies, engineer (unnecessary hand-off) | complies, decide (correct decision) | computed from the quote: it states 24 volt, electric starter ('Starter motor rated voltage (DC) Dual, 24') |
| G6/R13 | complies, decide | unclear, ask_supplier (clarification: not needed) | complies, decide (correct decision) | the quote states 4 pole but not brushless, 2/3 pitch; the document states brushless on page 1 ('The brushless, rotating-field generator has broadrange |
| G8/R07 | complies, decide | unclear, engineer (justified hand-off) | complies, decide (correct decision) | computed from the quote: it states 24 volt, electric starter ('Starting voltage 24 volts, negative ground') |
| U1/U10 | deviates, decide | unclear, ask_supplier (supplier question: not needed) | deviates, decide (correct decision) | the document says 'Not included 600-1200 kW' and this project's rating is 1200: not included |

### Got worse (1)

| Case | Key | v3 | v4 | Why (v4) |
|---|---|---|---|---|
| G2/R20 | unclear, ask_supplier | deviates, engineer (justified hand-off) | unclear, engineer (unnecessary hand-off) | no value found, but the submittal mentions water, heater, jacket on page(s) [2, 3, 4, 5]; no value found, but the submittal mentions water, heater, ja |

### Changed, neither (0)

None.

## Why 68 development cases still reach an engineer

| Reason | Cases | Key agrees (an engineer, or a different answer, is needed) | Case ids |
|---|---|---|---|
| the two models disagree and the disputed clause does not settle it | 33 | 17 | G1/R09, G1/R16, G1/R20, G2/R03, G2/R07, G2/R11, G2/R15, G2/R19, G2/R20, G2/R21, G3/R02, G3/R07, G3/R11, G3/R15, G3/R16, G3/R19, G3/R20, G4/R11, G4/R20, G5/R02, G5/R07, G5/R09, G6/R02, G6/R10, G7/R09, G7/R11, G8/R09, G8/R20, U1/U01, U1/U02, U1/U09, PKG/B3/R19, PKG/B3/R21 |
| engineering judgement (partial or conditional statements, discarded values) | 20 | 9 | G1/R11, G1/R15, G3/R21, G4/R15, G5/R05, G5/R11, G6/R03, G6/R11, G7/R04, G7/R05, G7/R06, G8/R02, G8/R11, U1/U05, U1/U11, U1/U15, U1/U16, PKG/B2/R21, PKG/B4/R02, PKG/B4/R21 |
| judged, not computable: a term or unit the code cannot confirm | 6 | 3 | G2/R08, G3/R01, G4/R02, G4/R09, G6/R09, PKG/B3/R02 |
| large document: absence not confirmed by a whole second reading | 5 | 4 | G1/R12, G1/R19, G1/R21, G3/R03, G3/R09 |
| a derating footnote applies when a fitted option is fitted | 2 | 2 | G2/R09, PKG/B3/R09 |
| an award or schedule decision | 2 | 2 | D-award, D-schedule |

## The 14 large-document cases after the targeted second reading

The second reader read only the pages that mention each open item (`scripts/targeted_read.py`). What it quotes is used; "not found" on selected pages is **not** treated as confirmation (that rule was added after it sent one must-escalate item to the supplier).

| Case | Key | v3 | v4 | Why (v4) |
|---|---|---|---|---|
| G1/R12 | complies, decide | unclear, engineer (justified hand-off) | unclear, engineer (justified hand-off) | no value found, but the submittal mentions speed on page(s) [10, 13, 17, 18, 19, 20] |
| G1/R16 | deviates, decide | unclear, engineer (justified hand-off) | unclear, engineer (justified hand-off) | no value found, but the submittal mentions output, state, circuit on page(s) [1, 3, 5, 7, 8, 9] |
| G1/R19 | missing, ask_supplier | unclear, engineer (unnecessary hand-off) | unclear, engineer (unnecessary hand-off) | no value found, but the submittal mentions fuel, listing on page(s) [5, 8, 10, 13, 14, 15]; no value found, but the submittal mentions fuel, capacity  |
| G1/R20 | unclear, ask_supplier | unclear, engineer (unnecessary hand-off) | unclear, engineer (unnecessary hand-off) | no value found, but the submittal mentions heater, water, count on page(s) [3, 5, 8, 9, 14, 19]; no value found, but the submittal mentions heater, wa |
| G1/R21 | missing, engineer | unclear, engineer (justified hand-off) | unclear, engineer (justified hand-off) | no value found, but the submittal mentions proof, enclosure on page(s) [8, 40]; no value found, but the submittal mentions location, silencer, inside  |
| G3/R02 | complies, decide | unclear, engineer (justified hand-off) | unclear, engineer (justified hand-off) | no value found, but the submittal mentions electrical, phase, wire on page(s) [2, 5, 12, 14, 15, 16]; offered 60 Hz meets == 60 Hz |
| G3/R03 | complies, decide | unclear, engineer (justified hand-off) | unclear, engineer (justified hand-off) | no value found, but the submittal mentions motor, starting on page(s) [1, 2, 5, 6, 12, 18] |
| G3/R07 | complies, engineer | unclear, engineer (justified hand-off) | unclear, engineer (justified hand-off) | no value found, but the submittal mentions volt, electric, starter on page(s) [1, 2, 5, 6, 10, 11] |
| G3/R09 | deviates, decide | unclear, engineer (justified hand-off) | unclear, engineer (justified hand-off) | no value found, but the submittal mentions unit, radiator, mounted on page(s) [1, 2, 5, 7, 8, 9]; offered 122 °F meets >= 122 °F |
| G3/R11 | unclear, engineer | unclear, engineer (justified hand-off) | unclear, engineer (justified hand-off) | options 0 m, 1000 m offered, only some meet >= 300 ft; the selected option is not marked; no value found, but the submittal mentions temperature, rang |
| G3/R15 | unclear, ask_supplier | unclear, engineer (unnecessary hand-off) | unclear, engineer (unnecessary hand-off) | no value found, but the submittal mentions electrical, single, phase on page(s) [2, 5, 11, 12, 13, 14] |
| G3/R16 | unclear, ask_supplier | unclear, engineer (unnecessary hand-off) | unclear, engineer (unnecessary hand-off) | no value found, but the submittal mentions circuit, breaker on page(s) [1, 5, 6, 12, 15, 16]; no value found, but the submittal mentions unit, trip, s |
| G3/R19 | deviates, decide | unclear, engineer (justified hand-off) | unclear, engineer (justified hand-off) | no value found, but the submittal mentions tank, listing on page(s) [1, 2, 5, 25, 26, 27]; offered 24 h meets >= 24 h |
| G3/R20 | unclear, ask_supplier | unclear, engineer (unnecessary hand-off) | unclear, engineer (unnecessary hand-off) | no value found, but the submittal mentions heater, water, quantity on page(s) [2, 3, 6, 7, 8, 27]; no value found, but the submittal mentions power, h |

## Every wrong decision or missed escalation the candidate makes

| Case | Key | v3 | v4 | Why (v4) |
|---|---|---|---|---|
| G12/R04 | unclear, engineer | complies, decide (missed escalation) | complies, decide (missed escalation) | offered PMG PMG AVR for Stamford Alternator meets one of: permanent magnet generator, PMG |
| G13/R06 | unclear, engineer | unclear, ask_supplier (missed escalation) | unclear, ask_supplier (missed escalation) | the quote states electronic but not isochronous; not stated anywhere else in the document |
| G13/R10 | unclear, ask_supplier | complies, engineer (justified hand-off) | complies, decide (incorrect decision) | two independent readings agree, and the second one's quote computes: computed from the quote: it states tier ('All emergency stationary diesel engines |
| BID/B2/S2 | qualified, ask_supplier | included, decide (incorrect decision) | included, decide (incorrect decision) |  |

