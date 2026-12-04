# Amber Procure — nine-slide submission deck

This is the repository copy for the nine-slide submission deck. Add the final
video link before submission.

## Slide 1 — Amber Procure

**Evidence-backed procurement review for critical power equipment**

Kaya AI Grand Challenge · Track 03 Vertical Agents · Students

Team: **Mohammed Amaan Khan · K. Nithish**

Affiliations: **CMR Institute of Technology · TKR College**

Visual: product screen showing a finding, both cited pages and the next action.

## Slide 2 — One purchase, four ways to get it wrong

- A specification can hide a mandatory operating condition.
- A supplier PDF can describe a family, not the selected configuration.
- The apparently lowest bid may omit its base price or required scope.
- The technically acceptable option may arrive after the required date.

Amber joins compliance, commercial and delivery evidence before recommending
an award. Visual: four inputs converging on one decision card.

## Slide 3 — A judge starts with their own PDFs

1. Upload a spec and supplier PDF—no Project Alpha tag required.
2. Receive one visible disposition for every parsed clause.
3. Open the cited page with the exact words highlighted.
4. Save a reviewer action and reopen the case.

Examples to use are committed in `examples/judge_own_data/`. A live reading needs a free model key.

Visual: upload, triage bar and saved-result screenshots.

## Slide 4 — The standout moment: evidence changes the action

Example: the requirement asks for a rating at **40 °C** while the supplier
states a larger number at **30 °C**. Amber does not compare the numbers without
their operating condition. It shows both page quotes and asks for the missing
40 °C evidence.

Visual: side-by-side page viewer, highlighted phrases, one next-action banner.

## Slide 5 — Specialists share one evidence record

Bid leveling → product/submittal check → delivery forecast → award blockers →
supplier and engineer follow-ups.

Project Alpha is the fictional worked case. Every handoff carries document,
page, quote, confidence and unresolved owner. Visual: the handoff chain with a
small evidence card passed between steps.

Buyer view: the comparison names the offer to pursue for clarification, the award blockers and who acts next. On the saved
pump package, pursue Q for its on-time forecast, request its product submittal, and withhold award. P is cheapest after
its missing diffuser is priced, but fails technical review and is forecast late. R has no base price and is not ranked.
These are regression results on saved readings, not a new blind model run.
The candidate's clean archive passed 33 tests with one skip, and the saved-reading buyer handoff plus workbook
took 0.402 seconds with no model calls. The original live pump reading took 86 seconds and about $0.006.

## Slide 6 — Missing price never becomes zero

In one of our test packages (fictional bids), bid J has `null` base and adjusted prices.
It stays outside the priced ranking even though its delivery forecast is the
only one before the required date. Amber withholds award and asks for complete
pricing. An explicitly quoted zero is preserved as a real value.

Visual: A/B priced ranking; J in an “unpriced—action required” lane.

## Slide 7 — A quote on the page is not yet proof

Testing on a datasheet the tool had not seen, we found approvals that rested on matching words:

- an item behind an empty option circle, and one under "Fuel tanks (if selected)";
- "Maximum Operating Ambient Temperature" read as a panel that displays temperature;
- a fuel tank's run-time table read as run hours since maintenance.

Each now goes to a person, with the reason shown. Visual: one wrong approval, before and after.

## Slide 8 — What is measured, and what is not

**Lead with the latest independent first run:** frozen `949226a`, five unseen synthetic compliance pairs: **13/20** accepted clause outcomes; **12/12** autonomous decisions correct; **0** unsupported approvals; only **1/6** critical deviations directly surfaced. Five were handed off, four with decisive facts cited. One airflow quote used the wrong operating point. This shows both a safety strength and a customer-value gap.

After review, six findings were corrected on the **same saved readings** (five deviations surfaced, one valid signal span accepted). That is a regression with zero model calls, not another blind score. A new independently keyed run must measure whether the changes transfer.

| Measure | Result |
|---|---:|
| Earlier automated test suite | 359 pass |
| Latest five-pair first run: accepted clause outcomes | 13 of 20 |
| Latest five-pair first run: correct autonomous decisions / unsupported approvals | 12 of 12 / 0 |
| Latest five-pair first run: critical deviations directly surfaced | 1 of 6 |
| Focused regression gate after six fixes | 122 pass; same documents, zero model calls |
| 289 requirements on documents already seen: decisions made alone that match the label | 96 of 96 |
| Same set: sent to a person | about 2 in 3 |
| 265-clause unfamiliar specification: left to a person | more than 9 in 10 |
| New unseen set (3 Dec, 69 clauses): decisions made alone that were right | 20 of 23 |
| Same set: real product failures shown | 5 of 7 (causes of the misses since fixed) |
| Second unseen set (3 Dec, 31 clauses, 6 not checked): decisions made alone that were right | 8 of 12; 10 of 12 with the second answers labels allowed beforehand |
| Second set: failing products approved / real failures shown | 0 / 3 of 4 |
| Third set (4 Dec, 63 clauses, 18 not checked): decided alone / right | 4 / 4, all "not stated" |
| Five-pair result reviewed independently | yes; earlier sets' keys were not independently reviewed |

Cost and time: about $0.008 for a 21-requirement check on `gpt-oss-120b` (free tier, a few minutes); $0.69 and about
31 minutes for the 265-clause run on `gemini-3.8-flash`.

## Slide 9 — Next steps and links

- Independent review of the answer keys by a procurement or electrical engineer.
- The case file on any project's files (today: one worked example).

Repository: https://github.com/Amaan-Khan-09/amber-procurement-specialists

Read-only demo: https://amaan-khan-09.github.io/amber-procurement-specialists/demo/

Video: **[add final five-minute link]**
