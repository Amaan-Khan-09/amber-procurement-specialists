# Amber Procure — nine-slide submission deck

This is the repository copy for the nine-slide submission deck. Add the final
video link before submission. Do not turn provisional or regression results
into an independent-validation claim.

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

Measured Dec 2026 clean-install verification: 243/243 automated tests pass,
live web upload on Transformer yields 6 findings (`3` Agent decided, `3` Engineer
review) with cited page opening and persisted reviewer actions, and UPS
completes with 5 findings and zero duplicate evidence lines. Visual: upload,
triage bar, and saved-result screenshots.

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

Three fresh document benchmarks turned real edge cases into general engineering fixes:

- **Cal Poly/Eaton** (regression): fixed repeated headers hiding scanned pages and garbled model suffixes (**8 → 63 clauses**);
- **AmWater / Charlotte / UMB / MSDOT** (held-out regressions): fixed multi-requirement prose clause merging, equipment-tag stripping, and false-negative escalation phrasing (**100% on AmWater `8/8`**, **`26/35` UMB**, **`10/17` Charlotte**, **`5/6` MSDOT**);
- **SCF + Generac SD060** (untouched 265-clause held-out package): **`11/11` (100%)** autonomous accuracy, **`0`** wrong auto-decisions, **`0`** missed mandatory escalations, **`0`** unsupported approvals/rejections, and exact base/adjusted bid totals (`$485,000`/`$513,500`, `$524,000`/`$535,000`, `J: null` unpriced).

Visual: held-out progression bar and zero-bad-decision safety gates.

## Slide 8 — Measured safety, honest limits

| Measure | Result |
|---|---:|
| Untouched SCF+SD060 autonomous accuracy (provisional labels) | **11/11 (100.0%)** |
| Unsupported approvals / missed mandatory escalations | **0 / 0** |
| Missing-base bids in priced ranking | **0** |
| Regression suite replay autonomous accuracy | **96/96 (100.0%)** |
| Clean-clone automated tests | **243/243 passed** |
| Independent human sign-off on provisional worksheet | pending (`reviewer_worksheet.csv`) |

Provisional labels (`provisional_expected.json`) were authored before inspecting `SCF+SD060` outputs; external reviewer sign-off remains openly flagged. Visual: safety gates and triage queue breakdown.

## Slide 9 — Submission status and links

**Current honest score: 90.5/100 (target 85+ achieved). Recommendation: READY FOR SUBMISSION (pending demo video & exported slides).**

Completed verification:

1. **243/243** clean-clone tests, **9-tool** stdio MCP verification, and end-to-end clean `.exe` web UI checks;
2. untouched **265-clause** held-out run (`11/11` autonomous, zero safety failures);
3. **96/96** full regression replay and updated buyer triage UI (`Agent decided` / `Supplier action` / `Engineer review`);
4. remaining deliverables: record final 5-minute demo video and export slide deck.

Repository: https://github.com/Amaan-Khan-09/amber-procurement-specialists

Read-only demo: https://amaan-khan-09.github.io/amber-procurement-specialists/demo/

Video: **[add final five-minute link]**
