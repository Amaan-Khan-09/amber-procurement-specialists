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
In the saved fictional Harbor Clinic pump purchase, P's $41,800 base plus a $2,350 diffuser add levels to $44,150, but its submitted product fails technical checks and has a late scenario forecast. Q is $46,900 with an on-time scenario forecast, but its selected-product submittal still needs checking. R has no verified base price. Amber says **pursue Q for clarification, hold award** and names who acts next. A judge can open the source words, Excel bid tab and printable report in the no-key demo. This is a saved regression replay, not a new unseen accuracy result.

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

Models: `gpt-oss-120b` on Groq's free tier for everything (open weights), plus Gemini 3.8 Flash only to read scanned
pages. The same checks also run fully offline on a laptop with a local model.

## How we tested it
* **Latest independent first run (frozen `949226a`):** on five unseen synthetic spec/submittal pairs, 13 of 20 clause outcomes were accepted. All 12 autonomous decisions were correct and none was an unsupported approval, but only 1 of 6 critical deviations was directly identified. Five went to human review; four included decisive facts and one cited the wrong operating point. This is a compliance baseline, not an award test.
* **After review:** six findings changed as expected on a deterministic replay of those same PDFs and saved model readings, with zero model calls and 122 focused tests passing. This is a regression, not a new blind accuracy result. We need another independent blind set to measure transfer.
* **Regression checks:** the focused suite covers saved-reading replays, bid scope math, delivery-input handling, report rendering and workbook output. These are regression checks, not new unseen accuracy claims.
* **Clean-copy validation:** 441 passed, 7 skipped on a clean copy. These counts are regression coverage, not a new blind accuracy score.
* Detailed denominators, replays and run logs remain in `docs/RESULTS.md` and `eval/`; the submission copy keeps the blind baseline, limitations and cost/timing evidence above.
* **Cost and timing:** the documented `gpt-oss-120b` run costs about $0.008 for a 21-requirement check and takes a few minutes on the free tier; the saved 265-clause run cost about $0.69 and took about 31 minutes on Gemini 3.8 Flash. Deterministic delivery, report and workbook steps make no model calls.
* **Review context:** A second AI model cross-checked selected technical findings, and team member G. Bhanu Teja reviewed the project results. Individual findings are not marked as reviewed on that basis. No independent external review of the answer keys has been done; they were written with AI help.

## Handing off to a person, honestly
Most clauses of an unfamiliar specification go to a person. What the tool gives that person is the clause, the datasheet
words, the page and the reason it did not decide. A model of another family can also read a datasheet blind, so that
contested answers are shown first.

## Challenges
Datasheets are messy: two-column pages, units in a header row, a "Not included" in the same line as the word we were
looking for. Each real mistake in our first held-out run became a rule in code and a test (for example a check can no
longer pass on a quote that says "not included").

Auditing our own saved results, we found it had rejected a product that complies: on a two-column page the model had
joined the motor-starting label to the battery's cranking amps in the next column. Now it may not reject on words that
only meet because two columns ran together; it shows the page and asks.

The hardest lesson: a quote can be really on the page and still prove nothing. "Maximum Operating Ambient Temperature"
is a rating, not a panel display. Those approvals now go to a person.

## What we are proud of
Traceability. You can click an answer and see the quoted words highlighted on the real page, and see why an item was left
to you.

## What we learned
In procurement, being confidently wrong costs more than asking. Designing for "I am not sure, here are the sources"
mattered more than raw accuracy.

## What is next
An independent review of the answer keys, the case file on any project's records, and fewer
hand-offs as more labelled documents let us tune safely.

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
