# Amber Procure — nine-slide submission deck

This is the finished slide copy and visual brief. Replace bracketed roster and
video fields before export. Do not turn provisional or regression results into
an independent-validation claim.

## Slide 1 — Amber Procure

**Evidence-backed procurement review for critical power equipment**

Kaya AI Grand Challenge · Track 03 Vertical Agents · Students

Team: **Amaan-Khan-09 · K. Nithish**

Affiliations: **[add both colleges/affiliations before export]**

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

Measured 29 November browser rehearsal: 7/7 dispositions, cited page opened,
review persisted. Groq was rate-limited after one call; Amber failed safely to
`unclear` with engineer actions. Visual: upload and saved-result screenshots.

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

## Slide 6 — Missing price never becomes zero

In the complete-package regression, bid J has `null` base and adjusted prices.
It remains outside the priced ranking even though its delivery forecast is the
only one before the required date. Amber withholds award and asks for complete
pricing. An explicitly quoted zero is preserved as a real value.

Visual: A/B priced ranking; J in an “unpriced—action required” lane.

## Slide 7 — Unfamiliar documents improved the product

The frozen public package exposed two general failures:

- repeated digital headers hid scanned body pages;
- a garbled model number discarded a verified drawing identifier.

After the fixes: **8 → 63 dispositions**, exact product link restored, no
missing-base bid ranked, no automatic award. This package is now regression
evidence—not a fresh held-out score. Visual: before/after coverage bar and the
two regression tests.

## Slide 8 — Measured safety, honest limits

| Measure | Result |
|---|---:|
| Critical unsupported approvals, provisional regression labels | 0 |
| Missing-base bids in priced ranking | 0 |
| Correct autonomous decisions, last valid provisional baseline | 1/7 |
| Unnecessary handoffs, last valid provisional baseline | 5/7 |
| Corrected live attempt | rate-limited; not scored |
| Complete-package diagnostic v3 cost / latency | $0.010056 / 511.848 s |

Independent review is pending. The three prior dimension routes now reach an
engineer in the regression package, but are not independently certified.
Visual: safety gates in green, usefulness gates in amber/red.

## Slide 9 — Submission decision and links

**Current internal score: 79/100. Target: 87/100. Recommendation: HOLD.**

Release gates:

1. independent reviewer completes the frozen worksheet;
2. a fresh package passes zero unsupported approvals, zero missed mandatory
   escalations and zero missing-base bids ranked;
3. useful autonomous decisions meet the predeclared target;
4. both team affiliations, video and final links are confirmed.

Repository: https://github.com/Amaan-Khan-09/amber-procurement-specialists

Read-only demo: https://amaan-khan-09.github.io/amber-procurement-specialists/demo/

Video: **[add final five-minute link]**
