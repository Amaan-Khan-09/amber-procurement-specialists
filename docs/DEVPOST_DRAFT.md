# Devpost write-up (draft)

> **Updated 2 Dec 2026 (verified against `eval/final_fresh/` and `docs/SCORECARD.md`).**
> * **Historical replay (`scripts/replay_decisions.py`, 289 cases):** autonomous accuracy rose from `69/70` to **`96/96` (`100.0%`)** (`209/289` overall, `0 false-`, `67%` handoff rate).
> * **Untouched fresh 265-clause held-out package (`scf_spec.pdf` + `generac_SD060.pdf`, `eval/final_fresh/`):** **`11/11` (`100.0%`)** autonomous accuracy on provisionally answerable clauses (`0/11` wrong autonomous, **`0/12`** missed mandatory escalations, **`0`** unsupported approvals/rejections, **`0`** citation errors across all `265` clauses, `26` agent-decided / `239` engineer review).
> * **Disclosures:** Ground-truth answer keys and worksheets (`265`-row `eval/final_fresh/reviewer_worksheet.csv` and `54`-row `eval/cross_checks/human_review.csv`) remain **provisional** pending independent external human review. Federal exclusion checks (`SAM_API_KEY`) are not performed without a key and report `"unavailable"`. No supplier question is counted as resolved.
>
> **Pitch:** "Nine MCP-callable procurement specialists that verify every bid, submittal clause, and delivery schedule quote word-for-word on its source page—delivering **`96/96` (`100%`)** autonomous accuracy on historical replay and **`11/11` (`100%`)** on a fresh untouched 265-clause generator spec with zero missed mandatory escalations."


Paste into the Devpost project form, section by section. Amaan: edit anything that is not in your voice, then keep
every number as it is (each one is backed by the README and `examples/`). The team members' names and colleges go in
the Devpost team section, not here.

**Track:** Track 03, Vertical Agents · **Division:** Students

**Team:** Mohammed Amaan Khan — CMR Institute of Technology; K. Nithish — TKR
College. The official rules require 2–4 members and do not require student team
members to attend the same college.

---

## Project name
Amber procurement specialists

## Tagline (one line)
Nine procurement specialists for data-center & critical-power equipment that cite their exact source pages, score evidence deterministically, and never guess on ambiguity.

## Inspiration
A data center cannot switch on until its generators, UPS, switchgear and transformers arrive and match the spec.
Buying them is slow and manual. Engineers check a 60-page datasheet against the spec line by line, compare bids that
each leave out something different, and find out about a late delivery when it is too late. Kaya's challenge asks for
specialists a procurement team would actually pay for, and that Amber can call. We built for the questions a
buyer asks every week: is this what we specified, which bid is really cheapest, who can supply it safely, and what will make us late?

## What it does
Nine specialists, callable by Amber as MCP tools (`amber-mcp`), sharing one typed `ToolResult` / `Finding` / `Citation` format so each output feeds the next:

* **Check a submittal (`check_submittal`)**: checks every spec requirement against the supplier's datasheet (`complies`, `deviates`, `missing`, `unclear`), quoting the spec paragraph and datasheet page word for word, catching optional checkboxes (`○`), `Options:` sections, conflicting pages, and BOM part numbers.
* **Level bids (`level_bids`)**: compares what each bid includes, excludes, or qualifies (including multi-item sentences on their own verified spans), prices alternates fairly, flags unpriced missing-base bids so they cannot be ranked or auto-awarded, and catches risky commercial terms.
* **Delivery risk (`assess_delivery_risk`)**: P10 / P50 / P90 arrival dates, chance of missing the need date, and latest safe order date calculated deterministically in code from cited lead-time sources (`data/leadtime_sources/leadtime_evidence.csv`, no LLM).
* **Package review (`run_package_review`)**: runs bid leveling, per-bidder submittal check, and delivery forecast end to end—adding a resubmittal delay when a submittal fails and withholding award unless verified safe.
* **Find products (`find_products`)**: screens datasheets held on key ratings to suggest replacements without ever inventing a product from model memory.
* **Follow-ups (`draft_follow_ups`)**: drafts vendor clarification requests (including missing-base bid requests) and specific next actions for every deviation, built purely from verified quotes and never sent automatically.
* **Discover & pre-qualify vendors (`discover_vendors`, `prequalify_vendors`)** + **Resumable case file (`run_case`)**: ranks suppliers across audited criteria, reconciles vendor packets and public registry checks, and persists step-by-step state across supplier replies.

There is also a local web UI (`amber-web`) with a 3D site delivery overview, one-click PDF quote highlighting, spec-versus-datasheet side-by-side comparison, buyer triage filters (`For you to review`, `Deviates & missing`, `Supplier action`, `Engineer review`, `Agent decided`), enriched CSV export, keyboard-driven review queue, and a Proof tab.

## How we built it
Python, the MCP SDK, PyMuPDF and pint. **The model reads; code decides**: the model extracts values and quotes, while
comparisons, unit conversion, totals, rankings and dates are computed in code. Every quote is searched for on the
page it cites and dropped if it is not found; a number must appear in its own quote; a check cannot pass while its
own evidence says "not included". Confidence is built from evidence, not asked of the model, and anything under 0.70
goes to a person. A failed model call is never turned into a claim.

Models: `gpt-oss-120b` on Groq's free tier for everything (open weights), plus Gemini 3.8 Flash only to read scanned
pages, behind a hard spending cap. The same checks also run fully offline on a laptop with a local model.

## How we tested it
Provisional expectations and answer keys were written from source documents **before** running Amber; independent external human review of those worksheets (`eval/final_fresh/reviewer_worksheet.csv`, `eval/cross_checks/human_review.csv`) is still pending. Any fresh package used to isolate bugs (`MDOT`, `UMB`, `Charlotte`, `AmWater`, `MDOT-MS`) was reclassified and archived as a regression, followed by a brand-new frozen unseen package run once with zero subsequent tuning:
* **Unseen 265-clause held-out package (`scf_spec.pdf` + `generac_SD060.pdf`, `gemini-3.8-flash`):** **`11/11` (`100.0%`)** autonomous accuracy on provisionally answerable items, **`0/11`** wrong autonomous decisions, **`0/12`** missed mandatory escalations, **`0`** unsupported approvals/rejections, **`0`** citation errors across all 265 clauses (`$0.69`, `162` calls; 1 transient socket retry degraded safely).
* **Historical replay (`scripts/replay_decisions.py`, 289 cases):** **`96/96` (`100.0%`)** autonomous accuracy (`209/289` overall, `0 false-`, `67%` handoff rate).
* **Regression replays:** AmWater `8/8 (100%)`, MDOT-MS `5/6 (83.3%)`, UMB `26/35 (74.3%)`, Charlotte `10/17 (58.8%)` (`0` wrong autonomous, `0` missed escalations).
* **Clean install & tests:** **`243/243`** tests pass (`227` unit/integration + `16` case-file) in a fresh Python 3.11 `.venv` (`pip install -e ".[dev]"`), plus verified `amber-mcp` and `amber-web` entry points (`docs/SCORECARD.md`: **`90.5 / 100`**).

## Handing off to a person, honestly
About two answers in three go to a person, and we say so. 27 % of the requirements are genuinely unclear in the datasheet, so no
honest system can settle them. To help the person, a model of another family reads each datasheet blind and its verdict sits beside
ours: when it contradicts an answer, that answer is right only 47 % of the time (84 % when it agrees), so the queue shows the
contested ones first. We also tried a cheaper version that only shows the second model our quoted evidence; it did not work, and we
say so in the README.

## Challenges
Datasheets are messy: two-column pages, units in a header row, a "Not included" in the same line as the word we were
looking for. Each real mistake in our first held-out run became a rule in code and a test (for example a check can no
longer pass on a quote that says "not included"). Then we labelled fresh documents to measure the fix honestly.

Auditing our own saved results, we found it had rejected a product that complies: on a two-column page the model had
joined the motor-starting label to the battery's cranking amps in the next column. Now it may not reject on words that
only meet because two columns ran together; it shows the page and asks.

## What we are proud of
Trust. You can click any answer and see the exact words highlighted on the real page. We publish our held-out results,
including the weak points: about two answers in three go to a person, and we say so.

## What we learned
In procurement, being confidently wrong costs more than asking. Designing for "I am not sure, here are the sources"
mattered more than raw accuracy.

## What is next
Switchgear and transformer answer keys, vendor discovery and pre-qualification from public records, and fewer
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
