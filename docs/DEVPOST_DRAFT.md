# Devpost write-up (draft)

Paste into the Devpost project form, section by section.
The team members' names and colleges go in the Devpost team section, not here.

**Track:** Track 03, Vertical Agents · **Division:** Students

**Team:** Mohammed Amaan Khan — CMR Institute of Technology; G. Bhanu Teja — CSE, CMR Institute of Technology. Both are students. The official rules require 2–4 members and do not require student team
members to attend the same college.

---

## Project name
Amber procurement specialists

## Tagline (one line)
Nine procurement specialists that connect specifications, bids and delivery evidence, cite source pages, calculate in code and flag uncertain items for the buyer.

## Inspiration
A data center cannot switch on until its generators, UPS, switchgear and transformers arrive and match the spec.
Buying them is slow and manual. Engineers check a 60-page datasheet against the spec line by line, compare bids that
each leave out something different, and find out about a late delivery when it is too late. Kaya's challenge asks for
specialists a procurement team would actually pay for, and that Amber can call. We built for the questions a
buyer asks every week: is this what we specified, which bid is really cheapest, who can supply it safely, and what will make us late?

## What it does
In the saved fictional Harbor Clinic pump purchase, Amber makes the buyer's next decision clear: **pursue Q for clarification; hold award**. It levels P's $41,800 base plus its cited $2,350 diffuser add to $44,150, compares Q at $46,900, and keeps R outside the priced ranking because no verified base price was offered. P's submitted pump and arrival forecast explain why its lower price does not clear the package. Q's selected-product submittal is the supplier's next action. A judge can open the source words, Excel bid tab and printable report in the no-key demo. This is a saved fictional regression replay.

Nine MCP tools (`amber-mcp`) sharing one typed `ToolResult` / `Finding` / `Citation` format. Eight run on your own files; the case file (`run_case`) runs one fictional worked example, Project Alpha:

* **Check a submittal (`check_submittal`)**: checks every spec requirement against the supplier's datasheet (`complies`, `deviates`, `missing`, `unclear`), quoting the spec paragraph and datasheet page word for word, and treating items behind option marks (`○`), under `Options:` or `(If Selected)` headings as not yet supplied.
* **Level bids (`level_bids`)**: compares what each bid includes, excludes, or qualifies (including multi-item sentences on their own verified spans), prices alternates fairly, flags unpriced missing-base bids so they cannot be ranked or auto-awarded, and catches risky commercial terms.
* **Delivery risk (`assess_delivery_risk`)**: P10 / P50 / P90 arrival dates, chance of missing the need date, and latest safe order date calculated deterministically in code from cited lead-time sources (`data/leadtime_sources/leadtime_evidence.csv`, no LLM).
* **Package review (`run_package_review`)**: runs bid leveling, per-bidder submittal check, and delivery forecast end to end—adding a resubmittal delay when a submittal fails and withholding award unless verified safe.
* **Find products (`find_products`)**: screens datasheets held on key ratings to suggest replacements without ever inventing a product from model memory.
* **Follow-ups (`draft_follow_ups`)**: drafts vendor clarification requests (including missing-base bid requests) and specific next actions for every deviation, built purely from verified quotes and never sent automatically.
* **Vendor discovery and pre-qualification (`discover_vendors`, `prequalify_vendors`)**: ranks the vendors in your own list on points you can check, and reads suppliers' documents against your own criteria. Anything it cannot settle from the words on the page is asked.
* **Worked example only: the resumable case file (`run_case`)**: reconciles bids, vendor packets and replies, and keeps its state between steps.

It reads PDF, Word, Excel and text files, and every result downloads as an Excel workbook with a live bid tab, the open items and the sources.

There is also a local web UI (`amber-web`) with a 3D site delivery overview, one-click PDF quote highlighting, spec-versus-datasheet side-by-side comparison, buyer triage filters (`For you to review`, `Deviates & missing`, `Supplier action`, `Engineer review`, `Agent decided`), enriched CSV export, keyboard-driven review queue, and a Proof tab.

## How we built it
Python, the MCP SDK, PyMuPDF and pint. **The model reads; code decides**: the model extracts values and quotes, while
comparisons, unit conversion, totals, rankings and dates are computed in code. Every quote is searched for on the
page it cites and dropped if it is not found; a number must appear in its own quote; a check cannot pass while its
own evidence says "not included". Confidence is built from evidence, not asked of the model, and anything under 0.70
goes to a person. A failed model call is never turned into a claim.

The saved pump example used `gpt-oss-120b` on Groq's free tier. A user may select a configured compatible model provider; Gemini 3.8 Flash can also read scanned pages when OCR is enabled. The same checks run fully offline on a laptop with a local model.

## How we tested it
* **Buyer workflow:** the fictional pump package was traced from bid and specification pages through specialist findings to the pursue-Q/hold decision, web result, printable report and Excel bid tab. The saved replay is labelled as such.
* **Reproducible checks:** 452 tests passed and 6 optional-source checks skipped on an isolated copy. The suite covers bid math and quote evidence, technical handoffs, delivery inputs, MCP schemas, web source viewing, reports and workbooks.
* **Evaluation provenance:** first unseen runs, saved-reading regressions and automated tests are separated in the [evaluation record](https://github.com/Amaan-Khan-09/amber-procurement-specialists/blob/main/docs/RESULTS.md), with the original recorded outcomes retained. We do not present replay results as new blind accuracy.
* **Cost and timing:** a documented `gpt-oss-120b` 21-requirement check cost about $0.008 and took a few minutes on the free tier; the saved 265-clause Gemini 3.8 Flash run cost about $0.69 and took about 31 minutes. Deterministic delivery, report and workbook steps make no model calls.
* **Review context:** a second AI model cross-checked selected technical findings, and team member G. Bhanu Teja reviewed the project results at project level. Individual findings are not marked as personally reviewed.

## Buyer handoff
For a clause that needs a decision, Amber gives the buyer or engineer the governing clause, the supplier's words, both
source pages, the reason it remains open and a draft question. A second model can cross-check selected findings so
contested answers can be reviewed first.

## Challenges
Construction documents are messy: two-column pages, units in a header row and exclusions inside otherwise positive
sentences. We turned observed reading errors into quote checks and regression tests. The comparison code verifies that
the offered number, unit and scope basis match the cited line before they affect a decision. When a table row or clause
cannot be reconciled, the source remains visible for the engineer.

## What we are proud of
Traceability. A buyer can click a finding, inspect the highlighted words on the source page, see the leveled arithmetic
and carry the same decision into an Excel bid tab or printable report.

## What we learned
In procurement, a useful answer includes its source and the next owner action. We learned to put evidence verification,
deterministic calculations and explicit human handoffs between document reading and an award decision.

## What is next
Expand the same source-linked package workflow to more equipment classes and project records, and validate it against
additional independently reviewed cases.

## Built with
Python · MCP (Model Context Protocol) · Groq · gpt-oss-120b · Gemini · PyMuPDF · pint · Starlette · Ollama (offline mode)

## Try it
Code and README: https://github.com/Amaan-Khan-09/amber-procurement-specialists

Live demo, nothing to install (read-only): https://amaan-khan-09.github.io/amber-procurement-specialists/demo/

No API key is needed to explore: `pip install -e .`, then `python -m amber.web` opens the page with the saved results.

## Data statement
Project Alpha and the bidders are fictional and labelled as such. Specifications are public guide specs (edited the way a
specifier would); datasheets are public manufacturer documents; lead times come from published industry reports, each
cited (`data/SOURCES.md`).
