# Amber Procure: procurement specialists for complex equipment purchases

Kaya AI Grand Challenge, India Edition 2 · **Track 03: Vertical Agents** · Students division

**Team**
- **Mohammed Amaan Khan**, B.Tech CSE, CMR Institute of Technology
- **G. Bhanu Teja**, B.Tech CSE, CMR Institute of Technology
- **M. Nithish Kumar**, B.Tech CSE, Teegala Krishna Reddy Engineering College

All three members enter in the Students division.

**Which offer should I pursue, what blocks an award, and what do I need next?** Amber helps a buyer answer that question from a specification, supplier bids, product submittals and delivery evidence. It checks scope and quoted prices, compares the offered product with the spec, forecasts arrival and names the next person to act. The buyer makes the award decision. Nine typed MCP tools expose the specialists to another agent; the web result, Excel bid tab and printable report show the same purchase.

**What sets it apart**

- **Every claim has a source.** A finding is kept only if its quote is found on the cited page; one click opens the cited page (or, for a manufacturer's copyrighted datasheet, the verified excerpt) with the words highlighted.
- **The model reads; code decides.** Comparisons, unit conversion, totals, rankings and dates are computed in Python, so each verdict can be traced.
- **It knows when to stop.** Anything below 0.70 confidence goes to a person with its source and next action, instead of a guess.
- **Fast and cheap.** The saved pump package review took 8 seconds and about $0.002 (7 model calls); the delivery forecast runs in code with no model calls.
- **From finding to action.** Leveled bid table, product-versus-spec verdicts, arrival forecasts, drafted supplier follow-ups, an Excel bid tab and a printable report from one run.

## For judges

- **No key, no install:** open the [saved pump purchase](https://amaan-khan-09.github.io/amber-procurement-specialists/demo/#result=example%3Afictional_pump_2026-12-05_06c113b) on GitHub Pages. It shows the decision (pursue Q for clarification; hold award), P's **$44,150** leveled total and the **72% required, 69% offered** efficiency finding with both cited pages. The Excel bid tab downloads from the same result.
- **On your laptop:** [Quick start](#quick-start) installs Amber. On a fresh clone (Windows, Python 3.11) the test suite reported 519 passed and 6 skipped; the skipped checks need optional manufacturer PDFs that are not committed. `scripts\demo_mcp_client.py` lists the nine MCP tools without a key.
- **What we measured:** in both measurements below, every decision Amber made on its own was correct. On the frozen first run of five previously unseen spec/submittal pairs: 12 of 12 decisions made alone correct, with zero unsupported approvals. In a replay of labelled development cases G1 and G2 with no model calls: 20 of 20 decisions made alone correct, with 0 false approvals. Everything it could not prove went to a person with its source. Full denominators, including the items handed to a person, are in [Scope and evaluation](#scope-and-evaluation) and [docs/RESULTS.md](docs/RESULTS.md).

## Open a complete purchase

**Try it without a key:** [open the saved pump purchase](https://amaan-khan-09.github.io/amber-procurement-specialists/demo/#result=example%3Afictional_pump_2026-12-05_06c113b). The banner says **pursue Q for clarification; hold award**. In the bid table, P's original $41,800 quote plus its cited $2,350 diffuser add produces a **$44,150** comparable total. Open P's S2 scope cell to read the add-on in the bid, then open the efficiency finding's spec page and offer page, each with the quoted line highlighted: **72% required, 69% offered**. (The generator results, such as G1, also offer **Compare side by side**.) P also has a late scenario forecast. Q is **$46,900** and forecast on time, but the supplier must provide its selected-product submittal before award. R has no verified base price and stays outside the priced ranking. Download the matching Excel bid tab or printable report from the result. The inputs are fictional; this saved result is a regression replay, not a new unseen run. The [original first response](eval/pump_rehearsal_2026_12_05/first_output.json) shows its provenance.

**GitHub Pages is a read-only showcase.** Its tabs open completed saved examples, citations and downloads without installation or a key. It cannot run a new upload or call a model. To test your own documents, install Amber on your laptop using [Quick start](#quick-start) and configure a model provider.

| Where | What you can do | What you cannot do there |
|---|---|---|
| [GitHub Pages demo](https://amaan-khan-09.github.io/amber-procurement-specialists/demo/) | Open saved fictional results, inspect the available source evidence, download prepared exports | Upload documents, run a new check, call MCP tools, use an API key, or save your own review decisions |
| Local app on your laptop | Do all of the saved walkthrough; with a configured provider, upload documents and run the specialists; save local results and review decisions | Share its `127.0.0.1` address with another laptop as a hosted service |

For a local no-key walkthrough, follow [Quick start](#quick-start), open `http://127.0.0.1:8000`, then choose **Saved results → P-23 HYDRONIC PUMPS**. For an agent, run `.\.venv\Scripts\python.exe scripts\demo_mcp_client.py` after installation; it lists the nine MCP tools and calls the deterministic delivery specialist.

A second AI model cross-checked selected technical findings, and team member G. Bhanu Teja reviewed the project results. Individual findings are not marked as reviewed on that basis. Unresolved evidence is flagged for the buyer with its source and next action.

## Nine specialists

| Tool | Question it answers | Output |
|---|---|---|
| `check_submittal` | Does the supplier's product submittal meet the spec? | one finding per spec requirement: `complies` / `deviates` / `missing` / `unclear`, citing the spec paragraph **and** the submittal page with exact quotes |
| `level_bids` | Which bid is really cheapest, and what does each one leave out? | scope matrix (included / excluded / qualified / silent / alternate), leveled totals, commercial risks, lead times and reasons to pursue or hold; the buyer approves any award |
| `assess_delivery_risk` | Which items will make us late? | P10 / P50 / P90 arrival dates, chance of missing the need date, latest order date, actions, each group held to its earliest need date; a lead time with no checked source is an assumption for a person; **no model calls** |
| `run_package_review` | All of the above for one package | one comparison table per bidder: leveled cost, scope gaps, submittal verdict, arrival range |
| `find_products` | Which products could meet this spec (for example, to replace one that fails)? | candidates from the datasheets we hold, ranked likely fits / needs a closer look / does not fit, each key rating quoted from the datasheet; never a product from model memory, never an approval |
| `draft_follow_ups` | What do we send the vendors now? | submittal review comments, bid clarification requests and expediting requests, built only from verified quotes; **no model calls**, never sent automatically |
| `run_case` (worked example) | Buy this equipment: where does the purchase stand, and who has to act? | a resumable case file: vendors found and pre-qualified, records linked, each supplier's bid and replies reconciled with its datasheet, cost and arrival ranges, every item routed (decided / ask the supplier / engineer), draft questions, award options with their blockers |
| `discover_vendors` | Who could supply it? | vendors from the vendor master ranked on audited points (product fit with datasheet quotes, manufacturer named by the spec, bid and lead time, service distance, on-time history); those that cannot supply it set aside with the record that says why |
| `prequalify_vendors` | May we buy from them? | meets / fails / needs verification for every criterion of the spec and the owner's policy, each with its quote; conflicting records and self-certifications flagged, never accepted |

**Files in and out.** Documents can be PDF, Word (`.docx`, with its automatic clause numbers rebuilt), Excel (`.xlsx`, one sheet is
one page) or text. Any result in the web page downloads as an Excel workbook: the bid tab with live totals, the open items with
your decisions, every quote with its page, and the draft messages.

**What takes your own documents.** `check_submittal`, `level_bids`, `assess_delivery_risk`, `run_package_review`,
`find_products` and `draft_follow_ups` run on files you supply (under the server's data folder). `discover_vendors` takes your
vendor list (CSV) and `prequalify_vendors` takes your own criteria (CSV) and the suppliers' documents; without them they show the
worked example. In the web page, **Package review** and **Delivery risk** have a *my own project* tick box.
**`run_case`** runs one worked example, the fictional Project Alpha generator purchase (`case="GEN"`).
To try a purchase the tool was not built around: [`examples/judge_own_data/pump_package/`](examples/judge_own_data/pump_package/README.md).

## How it stays trustworthy

The checks below are enforced in code and covered by regression tests (`pytest`).

1. **The model reads; code decides.** The model extracts values and quotes. Comparisons, unit conversion (pint),
   totals, rankings and dates are computed in Python, so each verdict can be traced.
2. **No source, no claim.** A citation is kept only if its quote is found on the cited page of the source
   (exact, normalised, table-row or fuzzy; numbers must match exactly). A quote that is not found is dropped.
   The reported number must also appear *in its own quote*, and a number whose unit is not in the quote cannot be
   a confident claim (both rules came from real errors, see `tests/test_checks.py`).
3. **Confidence is built from evidence**, not asked of the model. Anything under 0.70 is handed to a person
   (`needs_human`), including anything read from a scanned page, any model judgement, and any case where the
   model's reading and the code's arithmetic disagree.
4. **kW and kVA are never mixed**; a datasheet that offers many options (voltages, heaters) passes only if the
   selected option is marked.
5. **Silence is double-checked.** "The bid does not mention X" is re-checked in code against the bid's own text.
6. **A failed model call is never a claim.** It degrades to "not checked" with zero confidence, never to "missing".
7. **Nothing is invented.** Products, vendors and published lead times come from documents under `data/`, each cited. A
   lead time a caller types in, or one with no vendor wording that gives the figure, is labelled an assumption, is never
   cited, and sends that forecast to a person (`tests/test_delivery.py`).
   The check, bid and delivery tools hold no answers for particular documents. They do use a hand-written list of equivalent wordings (`amber/checks.py`), some added after test documents showed them.

## One purchase, end to end

The package-review tool joins bid leveling, a submittal check for each offered product and delivery forecasting into one buyer comparison. The case-file tool is a separate resumable worked example for the fictional Project Alpha generator purchase (case GEN): it links vendor records, bids, replies and datasheets before showing award blockers and follow-ups. The [case page](docs/demo/case.html) shows this route. Detailed evaluation history is in [Results](docs/RESULTS.md).

## Quick start

These steps run the **local app on a Windows laptop**. Install [Git](https://git-scm.com/download/win) and [Python 3.11](https://www.python.org/downloads/windows/) first. In PowerShell, confirm both are available:

```powershell
git --version
py -3.11 --version
```

1. Clone the project and enter its folder:

```powershell
git clone https://github.com/Amaan-Khan-09/amber-procurement-specialists.git
cd amber-procurement-specialists
```

2. Create a virtual environment and install Amber. Run these commands **inside the cloned folder**:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

Verify the PDF reader before starting the app:

```powershell
.\.venv\Scripts\python.exe -c "import pymupdf; print(pymupdf.VersionBind)"
```

If this reports `DLL load failed while importing _extra`, install Microsoft's [latest Visual C++ Redistributable (x64)](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist/) and run the check again. The PDF reader needs this standard Windows runtime, which some fresh Windows installs do not include.

3. Start the local app:

```powershell
.\.venv\Scripts\python.exe -m amber.web --port 8000 --no-browser
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) on **that same laptop**. No key is needed to open **Saved results → P-23 HYDRONIC PUMPS**, inspect its source citations, or download the Excel workbook and printable report. The delivery example and no-key MCP demo also work without a key. Keep the PowerShell window open while using the app; press Ctrl+C to stop it. To start it again later, open PowerShell in the cloned folder and repeat step 3. If port 8000 is occupied, use `--port 8001` and open `http://127.0.0.1:8001`.

4. To read **new** documents, set up a model on your own laptop. Stop the server with Ctrl+C, then create your private configuration file:

```powershell
Copy-Item .env.example .env
notepad .env
```

Put a key after **one** of these names in `.env`, save the file, and restart the app with step 3. Choose that provider in the app's **Model** menu. Do not put a key in GitHub Pages or commit `.env`.

| Provider in the Model menu | Key name in `.env` |
|---|---|
| Groq (default) | `GROQ_API_KEY` |
| OpenRouter | `OPENROUTER_API_KEY` |
| Cerebras | `CEREBRAS_API_KEY` |
| NVIDIA | `NVIDIA_API_KEY` |
| Hugging Face | `HF_TOKEN` |
| Google Gemini | `GEMINI_API_KEY` |

The corresponding provider sites are linked in [.env.example](.env.example). For a different service that offers an **OpenAI-compatible Chat Completions API**, fill in **all five** `AMBER_CUSTOM_*` entries in `.env`: its API base URL, key, model ID, and published USD prices per million input and output tokens. Restart Amber and choose **Custom OpenAI-compatible API**. The base URL must use HTTPS, except for localhost; the service must return prompt and completion token usage. A service with a different API format needs an adapter. Amber sends uploaded document content to the selected cloud provider; the custom provider does not silently switch hosts. Billed providers may charge for each run, so set a spending limit with them.

5. Try a live reading with the configured provider: open **Check a submittal**, upload the committed `examples/judge_own_data/transformer_spec.pdf` as the specification and `examples/judge_own_data/transformer_offer.pdf` as the product submittal, then check **Review my project** and select **Check submittal**. Open a finding's **Compare side by side** to see the cited source pages. A new reading makes model calls and may take several minutes on a free tier. If a provider is unavailable or rate-limited, the affected requirements remain unchecked for review.

6. Optional: run the regression suite and the no-key MCP demo from the cloned folder:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\demo_mcp_client.py
```

Some tests need optional public manufacturer PDFs that are not committed; a fresh clone reports those checks as skipped. MCP file arguments must point under `data/`. For an MCP client, use `amber.server` with this virtual environment's Python; set `AMBER_PROVIDER=custom` in `.env` if that client should use the custom provider.

An unselected family catalog is a screening input: provide the selected model and option schedule before using its claims to approve a purchase. A missing project drawing, price or supplier selection remains a review item.

For a live MCP custom pair,
call `check_submittal` with paths under `data/` and `schedule_path: null`; no Project Alpha tag or checklist is
required. The web upload copies files into `data/uploads/`. Public evaluation PDFs are optional:
`.\.venv\Scripts\python.exe tools\data_prep\fetch_data.py`. Some source sites block automated downloads;
the script gives the URL and destination, while the quick start above remains usable.

Notes for a fresh clone:

* **Live demo, nothing to install (read-only):** https://amaan-khan-09.github.io/amber-procurement-specialists/demo/
  It is a static copy of the web page (`docs/demo/`) that runs on the saved results: overview, the 3D view, every
  source, flagged items and the Proof tab. Our own documents open as page
  images with the quoted words highlighted. Manufacturers' datasheets are copyrighted, so the demo never republishes
  them: it shows the short excerpt the agent cited and links to the manufacturer's page. Rebuild it with
  `python scripts/build_static_demo.py` (publish: GitHub Pages, branch `main`, folder `/docs`).
* **No API key needed to see the results.** `examples/` holds the saved results behind every number in this README
  (the package review, product discovery, every scored case). The local app lists them under Saved results,
  and the Overview, delivery forecast and source viewer work with no key at all.

* One public file (the Kohler KD1000 submittal, case G3) is on a site that refuses automated downloads; the fetch
  script prints its link and the exact path to save it under after downloading it in a browser.
* Scanned pages are read from a local cache that is not in the repository (it is derived from copyrighted documents).
  On a fresh clone they are reported as unread and sent to a person, unless you set `AMBER_OCR=gemini` (about $0.41 to
  read all 87 scanned test pages once).
* The structured requirements for the three Project Alpha specs are committed (`data/requirements/`), so no model is
  needed to re-derive them.

### The web page

The step 3 command starts a local page at http://127.0.0.1:8000 for a project manager who does not use an MCP client:

* **Package review, Check a submittal, Find products, Level bids, Delivery risk:** choose documents from `data/` or upload a PDF
  (or a bid e-mail as .txt), choose the model, run. Progress shows the model calls as they happen.
* **Overview:** the project at a glance: a 3D view of the site's power equipment (transformers, switchgear, UPS,
  generators) coloured by each group's chance of arriving late, with the dates and sources one hover or click away,
  and the hand-off chain between the specialists. The 3D view turns a full 360° by itself (drag to turn it by hand,
  hover a block to pause it). No model calls.
* **Cited findings show their sources, one click away:** "View on the page" opens the original PDF page with the quoted
  words highlighted, a bid e-mail with the quote
  marked, or a lead-time record with its publisher, date and a link to the website. Any cited page has a shareable
  link.
* **Review mode:** "Review N items one by one" walks through everything the agent handed to a person, one item at a
  time, with the spec and datasheet quotes in front of you. Keys: `A` agrees, `1`-`4` set the verdict, arrows move
  between items. This is what makes a cautious agent quick to work with.
* **Proof tab:** the public demo walks through the saved pump decision and links the complete evaluation record.
  The local app scores saved runs against the answer keys with the command-line scorer
  (`scripts/build_proof.py` refreshes the stored score; the local page recomputes it when a run or key changes).
* **Side by side:** any requirement can open the spec page and the supplier's page next to each other, both quotes
  highlighted.
* **Checks learned from how procurement teams work:** scope that no bid includes is flagged (and every bidder is
  asked to price it), and the package review checks in code that each submittal is for the product that was bid,
  so a substitution cannot slip through.
* **"For you to review"** lists only what the agent flagged for a buyer. For each item you can agree, or change the
  verdict, and add a note. Decisions are saved beside the result (`runs/web/reviews/`).
* **Vendor follow-ups** are drafted from the gaps: copy or download them, then send them yourself.
* **Saved results:** every run (from the page or the command line) opens again without spending tokens. Running the
  same documents twice opens the saved result unless you choose "Run again".

It binds to 127.0.0.1 only. API keys stay in `.env`: the page is told only whether a provider is set up, never a
key. The Model menu offers only configured providers, including billed ones. Held-out test documents whose one scored run has not happened yet are
hidden from the page, so the accuracy figures below stay honest.

MCP client config (any MCP client):

```json
{"mcpServers": {"amber": {"command": "python", "args": ["-m", "amber.server"], "cwd": "/path/to/amber-procure"}}}
```

File arguments are paths under `data/`; paths outside it are refused.

## Models, cost and time

| Use | Model | Provider |
|---|---|---|
| Reading specs, submittals and bids (default) | `openai/gpt-oss-120b` (reasoning effort low) | Groq |
| Lighter runs and development | `openai/gpt-oss-20b` | Groq |
| Same model when Groq is out of capacity (optional, free tiers, only if a key is set) | `gpt-oss-120b` on each host | OpenRouter, then Cerebras, then NVIDIA (build.nvidia.com), then Hugging Face Inference Providers |
| Optional paid document reading and **scanned** page OCR (`AMBER_OCR=gemini`); OCR is cached per page | `gemini-3.8-flash` | Google Gemini |
| Another Chat Completions host (user configured, with its published token prices) | model ID chosen by the user | Custom OpenAI-compatible API |
| Structuring a spec into requirements (once per spec, cached) | `openai/gpt-oss-120b` | Groq |
| Private / offline mode | `qwen3:8b` served by Ollama on a laptop's integrated GPU (measured below) | local |
| Delivery forecast | none (pure code) | local |

Measured on Project Alpha (cost is estimated at list prices from token counts; every run reports its own models, tokens,
cost and latency in the `run` field of the result):

| Run | Tokens (in / out) | Cost | Time |
|---|---|---|---|
| `check_submittal`, 21 requirements, 120b | 24k / 8k | about $0.008 | 3.5 min on Groq's free tier (rate-limit waits dominate) |
| `check_submittal`, same, 20b | 30k / 7k | about $0.005 | 4 min on the free tier |
| `level_bids`, 4 bids, 3 readings (default), 25 calls | 23k / 18k | about $0.014 | 224 to 256 s |
| `level_bids`, 4 bids, 1 reading (`AMBER_SCOPE_READINGS=1`), 9 calls | 8k / 7k | $0.0053 | 81 s |
| `assess_delivery_risk` | none | $0 | under 1 s |
| OCR of 87 scanned pages (one time, then cached) | | $0.41 | 17 min |

Times above were measured on free API tiers; rate-limit waits contribute to the elapsed time.

`AMBER_SCOPE_READINGS` in `.env` sets how many times `level_bids` reads each bid (default 3, minimum 1). Each scope cell and the base price keep the value that at least two readings agree on; a cell the readings disagree on goes to the buyer. Set it to 1 for a faster, cheaper single reading.
### Local offline mode: what we measured

`AMBER_PROVIDER=ollama python -m amber.server` runs everything locally: no document, prompt or answer
leaves the machine, and a scanned page is never sent to a vision model. Structuring a spec into typed requirements is
done once per spec and cached (`data/requirements/`, built with `scripts/build_requirements.py`), so the local model
only has to read each submittal.

Measured on our own laptop: Intel Core i5-1334U, 16 GB RAM, **integrated Intel Iris Xe graphics only**, Ollama with
the Vulkan backend (`OLLAMA_VULKAN=1`, `OLLAMA_IGPU_ENABLE=1`).

The default local `qwen3:8b` checked 21 requirements in development case G2 in about **20 minutes at $0**. It made
67% correct clause calls and sent 43% to a person; one false approval remained in this development case.

A 4k context window, short excerpts, JSON-schema-constrained decoding and the integrated GPU make this mode usable
on the laptop. The full evaluation context is in [Results](docs/RESULTS.md).

For the small own-project transformer walkthrough (seven parsed dispositions), the same local `qwen3:8b` completed in
437 seconds with seven calls and $0 cost. Local speed depends heavily on the machine; the web page therefore does not
promise the cloud tier's 2-4 minute timing for Ollama.

There is no spending cap in the code: set one with the provider if your key is billed. A Groq outage
never silently switches to Gemini (`AMBER_FALLBACK=gemini` opts in).

**Scanned pages.** By default OCR is *cache-only*: scan text read earlier is reused, and a new scanned page is never
sent anywhere; it is reported as unread and goes to a person. Set `AMBER_OCR=gemini` (or `groq` / `ollama`) to read new
scans, or `AMBER_OCR=off` to ignore scans entirely. Gemini read all 87 scanned test pages once, for $0.41, and read the
two drawings we checked by eye exactly (`python scripts/bench_ocr.py --provider gemini --cached-only`).

## Scope and evaluation

Run the regression suite with the pytest command in Quick start. Some checks need optional public manufacturer PDFs that are not committed and will be skipped on a fresh clone. The no-key [static demo](https://amaan-khan-09.github.io/amber-procurement-specialists/demo/) opens saved results and sources; a new document reading needs a configured model. The local app keeps **Your saved decisions** separately from AI findings.

On the frozen five-pair run, 13 of 20 clause outcomes were accepted, all 12 decisions made alone were correct, and 1 of 6 critical deviations was identified directly; the other five went to a person. A later deterministic replay of the same PDFs and saved model readings turned five handoffs into cited deviations and one into a supported compliance decision; that replay is regression evidence and does not change the first-run score. That set was analysed after it was scored, so it is now development data and not an unseen measurement. Full denominators are in [docs/RESULTS.md](docs/RESULTS.md).

On 8 December one rule moved from model judgement to code: a quote that states an upper bound such as "± 0.5%" or "< 5%", for a "no more than" requirement and inside its limit, is now computed instead of sent to a person. It was written from the G1 and G2 handoffs. Replaying all 452 saved findings with no model calls changed 6 of them, all from "complies, for a person" to "complies, decided alone", and all 6 agree with the answer key; 4 of the 6 are in sets the rule was not written from (G5, G8, G11). No other finding changed. This is development evidence, not an unseen score.

On four development bids, three live runs priced every bid and ranked B3 cheapest each time. At the default of three readings, repeated live runs returned identical results, but only 6 of 12 totals match the key. B2 and B4 differ because their qualified cells go to the buyer. Every qualified cell goes to the buyer for confirmation, and no award is automatic. This is development performance on bids the code was built against, not an unseen result.

The frozen first run on five previously unseen compliance pairs, later saved replays, and automated regressions are documented separately in [Results](docs/RESULTS.md). The five-pair run was analysed after scoring and is no longer an unseen set for further development. That record includes accepted outcomes, autonomous decisions, missed deviations, and handoffs with their denominators. These clause checks are not a package-award score or a general accuracy estimate. The original five-pair source files and first outputs are preserved separately from the repository's regression fixtures.

There has been **no independent external review of the answer keys**. The keys were prepared with AI assistance; selected findings received a second-model cross-check and project results were reviewed by team member G. Bhanu Teja. This team review is not an independent key audit. The tool can still misread a real quote or miss a cross-clause conflict, so a buyer checks flagged findings and the cited page before award. Unknown prices, unverified lead-time triggers and unresolved technical requirements block an unsupported decision.

The case-file tool covers one worked generator example. Product discovery currently screens generator and UPS datasheets; the complete submittal check remains necessary before procurement. The project bids and schedules are fictional, while cited manufacturer and trade sources are public; see [data sources](data/SOURCES.md). The static demo links to manufacturers' copyrighted PDFs rather than republishing their pages. Offline reading with qwen3:8b is slower and less accurate on the measured development case than the default Groq run; scanned pages without a configured OCR reader remain open for human review. The local web app binds to 127.0.0.1 and is single-user. The selected-model table check (reading a rating only from the offered model's column or row in a multi-model table) did not engage on any real datasheet in our data. Exported Excel totals are formulas; they show their values when the file is opened in Excel or Google Sheets. Evidence can cite a whole table row when the selected cell's text repeats elsewhere on the page.

The [evaluation record](docs/RESULTS.md) and [source list](data/SOURCES.md) give the detailed cases, limitations and source provenance. Measured cost and timing are listed above.
