"""check_submittal: does a supplier's submittal meet the spec, requirement by requirement?

Pipeline (the model extracts, code decides, every quote is verified):
  1. requirements  spec clause (+ the tag's schedule row) -> requirement with one or more typed
                   conditions; the spec quote is verified against the spec, schedule values are
                   cited to the schedule row
  2. retrieve      for each condition, the few submittal passages most likely to answer it
  3. extract       what the submittal offers for each condition, with a quote that is verified
  4. decide        checks.decide() per condition, in code; a requirement passes only if all its
                   conditions pass; confidence from evidence; under 0.70 goes to a person
"""
from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import time
from pathlib import Path

from . import applies, checks, docs, inspect_evidence, retrieve, spec
from .llm import LLM, LLMError, unavailable
from .schema import Citation, Finding, RunInfo, ToolResult, Verdict
from .verify import MATCH_TRUST, listed_as_choice, match_level, only_if_selected, reads_as_one, verify

BATCH = 6  # conditions per extraction call
PASSAGES_PER_COND = 3
MAX_CONTEXT_CHARS = 9000  # submittal text per extraction call
SECOND_PASS_PASSAGES = 8  # passages per condition on the second look
SECOND_PASS_CHARS = 12000
JUDGEMENT_CAP = 0.65  # a verdict resting on the model's reading of a verified quote is always for a person to confirm
OCR_CAP = 0.65  # max confidence for anything resting on OCR text (always below the 0.70 handoff line)

REQ_SYSTEM = """You turn construction specification clauses into checkable requirements for a product submittal review.
Rules:
- Use only the clause text and the equipment schedule row. Never invent values.
- "quote": copy 6-30 consecutive words EXACTLY from the clause text (same spelling and punctuation). Never put schedule values into the quote.
- Split each requirement into "conditions", each checking ONE attribute:
  - numeric: {"cid","attribute","kind":"numeric","op":">=|<=|==|between","value"|"min"+"max","unit","source":"clause|schedule","schedule_field":"<column if source is schedule>"}
    units like kW, kVA, V, A, Hz, rpm, gph, °F, °C, %, h, hp, ft, W (use "" for dimensionless factors such as power factor, TIF, pH).
  - text: {"cid","attribute","kind":"text","terms":[...],"match":"any|all"} where terms are 1-3 short words a supplier would print (e.g. "brushless", "electronic", "class h"). Use "any" for alternatives (e.g. ["8 cylinder","12 cylinder","16 cylinder"] or ["class f","class h"] for "Class F or better").
- Direction of op: capabilities and ratings the product must reach (kW, kVA, motor-starting kVA, max ambient it can run in, tank hours, short-circuit rating) use ">="; limits it must stay under (fuel consumption, THD, voltage dip, regulation band, rpm, noise) use "<=". Fixed characteristics (voltage, phases, Hz, pole count) use "==" or text terms.
- Where the clause says "as scheduled"/"scheduled on the drawings", take the value from the schedule row and set source "schedule".
- A qualifier or test condition of another attribute ("at 30% voltage dip", "at 0.8 power factor", "at standby rating", "at full load") is NOT its own condition: keep it inside that attribute's name (e.g. "motor_starting_kva_at_30pct_dip").
- When the CLAUSE ITSELF is about the electrical system, keep voltage, phases and wires as ONE text condition (terms like ["277/480","3 phase","4 wire"], match "all"); frequency may be its own numeric condition. Never add the system voltage to a clause about something else (metering, breakers, enclosure). Starting-system voltage and electric/motor type are one text condition.
- "X is not permitted / not acceptable / prohibited": one text condition with "prohibited": true and X as its terms.
- "For equipment rated N or more, provide Y" / "where Z applies, provide Y": N and Z only say when the clause applies. Check Y, not N or Z.
- Keep a class or standard in one term: "type 3r", "ul 891", "class h"; never "type","3r".
- Preserve explicitly named materials, insulating/cooling fluids, winding metals and manufacturers as text terms. Do not replace a named product or material with only its generic properties.
Reply with JSON: {"requirements": [{"req_id","locator","requirement":"plain words","quote","conditions":[...]}]}"""

EXTRACT_SYSTEM = """You read excerpts of a supplier's product submittal and report what it states for each condition.
Rules:
- Report only what the excerpts state. If a condition is not addressed, set "stated": false.
- "quote": copy 3-20 consecutive words EXACTLY from one excerpt (same spelling, numbers and units), containing the value.
- "page": the page number of the excerpt the quote is from.
- "values": every option the submittal offers for that attribute, as printed (e.g. several voltages, radiator ratings, or key matching phrases like "Brushless", "Isochronous", "Class H").
- For a numeric rating, quote the whole row with its operating mode and conditions (such as altitude, ambient, load, pressure or voltage). Never attach a value from one row to another row's conditions; leave an unmatched condition unresolved.
- A DIFFERENT value is still "stated": if the condition asks for stainless steel and the submittal prints galvanized, or it asks for one enclosure type and another is printed, set "stated": true, quote that line and set "meets": "no". Suppliers use other words and abbreviations for the same attribute; read every line of a table.
- "unit": the unit of the values as printed. Each value is ONE number in that unit. If the submittal prints two units side by side (e.g. "L/hr (gph): 528.3 (139.6)"), report the number in the condition's unit (139.6 with unit "gph").
- Checkbox lists (❑, ☐) mark OPTIONAL accessories: an unticked option is not "stated" as supplied; say so in "note".
- "selected": true only if the submittal clearly marks which option is supplied for this project, otherwise null.
- "meets": "yes", "no" or "unknown": does what is stated satisfy the condition?
- Derating: if a condition is about operating altitude or ambient temperature and the excerpts state a derate or reduction that applies at that condition (e.g. "derates 17.6% per 10 C above 40 C"), set "stated": true, quote that derate sentence, leave "values" empty, and set "meets": "no" when full rating is not kept at the required condition.
- For ratings, report STANDBY when the condition is about standby; never substitute prime.
Reply with JSON: {"offers": [{"cid","stated","values":[...],"unit","selected","quote","page","meets","note"}]}"""


def load_schedule(path: str | Path, tag: str) -> dict:
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["tag"] == tag:
                return {k: v for k, v in row.items() if v}
    raise KeyError(f"tag {tag} not in schedule {path}")


def _items(obj, key: str) -> list[dict]:
    """Accept a list of objects or a dict keyed by id; drop anything malformed."""
    if isinstance(obj, dict):
        if key in obj:
            return [obj]
        obj = [dict(v, **{key: k}) for k, v in obj.items() if isinstance(v, dict)]
    return [o for o in obj if isinstance(o, dict)] if isinstance(obj, list) else []


def _schedule_citation(cond: dict, row: dict, schedule_id: str) -> Citation | None:
    """Cite the schedule cell a value came from, only if the cell really holds that value."""
    field = cond.get("schedule_field")
    if not field or field not in row:
        return None
    try:
        if abs(float(row[field]) - float(cond.get("value"))) > 1e-6:
            return None
    except (TypeError, ValueError):
        if str(row[field]).lower() != str(cond.get("value")).lower():
            return None
    return Citation(doc_id=schedule_id, page=1, locator=f"{row['tag']} / {field}", quote=f"{field} = {row[field]}")


REQ_CACHE = Path(os.getenv("AMBER_REQ_CACHE", Path(__file__).resolve().parents[1] / "data" / "requirements"))
REQ_SCHEMA_VERSION = 8  # invalidate shifted clause readings; legacy no-key fixture uses its separate key


def _req_cache_file(spec_doc: docs.Document, row: dict, checklist) -> Path:
    """Structured requirements depend only on the spec, the equipment row and the checklist, so they are
    computed once and reused for every submittal checked against that spec."""
    key = json.dumps([REQ_SCHEMA_VERSION, spec_doc.sha256, row, checklist], sort_keys=True, ensure_ascii=False)
    return REQ_CACHE / (hashlib.sha256(key.encode()).hexdigest()[:16] + ".json")


def _legacy_req_cache_file(spec_doc: docs.Document, row: dict, checklist) -> Path:
    """The bundled case is deliberately model-free and replays its frozen v1 requirements.

    Schema bumps must make live/custom reviews rebuild their requirements, but must not
    make the no-key Project Alpha demo depend on a model call.
    """
    key = json.dumps([spec_doc.sha256, row, checklist], sort_keys=True, ensure_ascii=False)
    return REQ_CACHE / (hashlib.sha256(key.encode()).hexdigest()[:16] + ".json")


def structure_requirements(llm: LLM, spec_doc: docs.Document, row: dict, schedule_id: str,
                           checklist: list[dict] | None = None) -> list[dict]:
    cf = _req_cache_file(spec_doc, row, checklist)
    if cf.exists():
        return json.loads(cf.read_text(encoding="utf-8"))["requirements"]
    if not callable(getattr(llm, "json", None)):
        legacy = _legacy_req_cache_file(spec_doc, row, checklist)
        if legacy.exists():
            return json.loads(legacy.read_text(encoding="utf-8"))["requirements"]
    out = _structure_requirements(llm, spec_doc, row, schedule_id, checklist)
    if out:
        # Cache the package-level structure even when one clause is unresolved.
        # Empty conditions/error are evidence to carry to every bidder, not a
        # reason to regenerate a different requirement list per submittal.
        REQ_CACHE.mkdir(parents=True, exist_ok=True)
        cf.write_text(json.dumps({"spec": spec_doc.doc_id, "tag": row.get("tag"), "model": llm.model,
                                  "requirements": out}, indent=1, ensure_ascii=False), encoding="utf-8")
    return out


def _review_clauses(spec_doc: docs.Document) -> tuple[list[spec.Clause], str]:
    parsed = spec.parse(spec_doc)
    product = spec.products(parsed)
    if product:
        return product, "product section"
    if parsed:
        return parsed, "all parsed clauses (no product section found)"
    return ([spec.Clause(f"page {p.number}", "", p.text[:6000], p.number, 2)
             for p in spec_doc.pages if p.text.strip()], "document pages (no numbered clauses found)")


_ELECTRICAL_TERM = re.compile(r"^\W*(?:\d{2,5}\s*y?\s*/\s*\d{2,5}\s*v?|\d{2,5}\s*v(?:ac|dc|olts?)?|\d\s*[- ]?\s*(?:phase|ph|wire|w|pole)s?|"
                              r"(?:three|single|four)[ -](?:phase|wire))\W*$", re.I)
_ELECTRICAL_CLAUSE = re.compile(r"volt|\d\s*k?v\b|phase|\bwire|schedul|indicated|drawings|electrical (?:system|characteristics)", re.I)
_NOT_PERMITTED = re.compile(r"([^.;:]*?)\s*\b(?:(?:is|are|shall)\s+(?:not\s+(?:be\s+)?(?:permitted|acceptable|allowed|accepted|approved|used)|"
                            r"prohibited|unacceptable))\b", re.I)
# 'Transformers indicated to be K-factor rated shall ...', 'where indicated, provide ...': the project documents decide
# whether the clause applies at all, so the product alone cannot settle it
_IF_INDICATED = re.compile(r"\b(?:indicated|scheduled|specified|noted|shown) (?:to be|as being)\b|\b(?:where|when|if) (?:so )?(?:indicated|scheduled|specified|shown|noted)\b", re.I)
_CAPABILITY_MAX = re.compile(r"\bmax(?:imum|\.)?\s+(?:operating|working|fluid|design|service|rated|allowable working)\s+"
                             r"(?:[a-z]+\s+){0,2}(?:temperature|pressure)\b|\b(?:working|design) pressure\b", re.I)
_CAP_WORDS = re.compile(r"\b(?:not (?:to )?exceed|no more than|limit(?:ed)?|less than|or less|rise)\b", re.I)
# '1 inch with sampling device': the part after 'with' is asked for too, even when the model wrote no condition for it
_ALSO_WITH = re.compile(r"(?<!comply )(?<!complying )(?<!accordance )(?<!compliance )(?<!use )(?<!compatible )(?<!provided )(?<!conform )"
                        r"\b(?:with|including)\s+(?:an?\s+|the\s+|integral\s+)?([a-z][a-z-]+(?:\s+[a-z][a-z-]+){0,2})", re.I)
_HOW_MANY = re.compile(r"\b(one|two|three|four|six|[1-6])\s+(?:\(\d\)\s*)?\d+(?:\.\d+)?\s*(?:%|percent)\s+(?:[a-z]+\s+){0,3}(?:taps?|steps?)\b", re.I)
_PER_EACH = re.compile(r"\b(?:one|two|three|four|\d+)\s*(?:\(\d+\)\s*)?(?:for|per|on|at|in)\s+each\b|\b(?:one|two|\d+)\s+per\s+[a-z]+", re.I)
_LITTLE = {"with", "and", "the", "for", "from", "that", "than", "each", "all", "not", "less", "more", "maximum", "minimum", "requirements", "following", "least"}


def unchecked_parts(clause: str, conds: list[dict]) -> list[str]:
    """Things the clause asks for after 'with' / 'including' that no condition mentions."""
    seen = checks._squash_keep_words(" ".join([str(c.get("attribute", "")).replace("_", " ") + " " + " ".join(map(str, checks.terms_of(c)[0] if c.get("kind") != "numeric" else []))
                                               for c in conds])).lower()
    out = []
    for m in _ALSO_WITH.finditer(clause):
        words = [w for w in re.findall(r"[a-z]{4,}", m.group(1).lower()) if w not in _LITTLE]
        if words and not any(w[:6] in seen for w in words):
            out.append(m.group(1).strip())
    return out


def how_many(clause: str, conds: list[dict]) -> int | None:
    """'Two 2.5% taps above' -> 2 when no condition holds that number: the size of a step does not say how many there are."""
    m = _HOW_MANY.search(clause)
    if not m:
        return None
    n = int(checks._WORD_NUMBERS.get(m.group(1).lower(), m.group(1)))
    return None if any(str(c.get("value")).removesuffix(".0") == str(n) for c in conds) else n


_COMPANY = re.compile(r"(?:,?\s+(?:corporation|corp|incorporated|inc|company|co|llc|ltd|limited)\.?)+\s*$", re.I)
_APPLIES_WHEN = re.compile(r"^\W*(?:[A-Za-z0-9]{1,3}[.)]\s+)?(?:[^.:]{2,90}:\s*)?((?:for|where|when|if)\b[^,]{3,140}),", re.I)


def clean_conditions(conds: list[dict], clause: str) -> tuple[list[dict], list[dict]]:
    """Check the conditions a model wrote for a clause against the clause itself -> (kept, dropped with the reason).

    Seen on unfamiliar specifications: the project's system voltage attached to clauses about metering and breakers;
    'tapered bus is not permitted' turned into 'must be tapered'; 'for breakers rated 1200 A or higher, provide X' turned
    into a minimum rating; 'suitable for operation up to 104 F' turned into a maximum, which would reject a better product.
    """
    kept, dropped = [], []
    text = re.sub(r"\s+", " ", clause)
    low = text.lower()
    applies = _APPLIES_WHEN.match(text)
    banned = " ; ".join(m.group(1).lower() for m in _NOT_PERMITTED.finditer(text))
    allowed = _NOT_PERMITTED.sub(" ", text).lower()
    for c in conds:
        c = dict(c)
        if c.get("source") == "schedule":
            # the clause states the value itself: it is the source, the schedule only repeats it
            stated = [str(t) for t in (c.get("terms") or [])]
            try:
                own = float(str(c.get("value")).replace(",", "")) in checks.numbers_in(text)
            except ValueError:
                own = False
            if own or (stated and checks._text_ok({"terms": stated, "match": "all"}, text.replace("three phase", "3 phase").replace("four wire", "4 wire"))):
                c["source"] = "clause"
        if c.get("kind", "numeric") == "numeric":
            value = c.get("value")
            if applies and c.get("source") != "schedule" and value not in (None, ""):
                head, rest = applies.group(1), text[applies.end():]
                try:
                    v = float(str(value).replace(",", ""))
                    if v in checks.numbers_in(head) and v not in checks.numbers_in(rest):
                        dropped.append({"attribute": c.get("attribute"), "why": "says when the clause applies, not what is required"})
                        continue
                except ValueError:
                    pass
            attr = str(c.get("attribute") or "").lower()
            if (c.get("op") in ("<=", "<") and "ambient" in attr and "rise" not in attr
                    and re.search(r"\boperat|\bsuitable|without derat|\bcapable|\brated (?:for|output)", low)):
                c["op"] = ">="  # the ambient it must be able to run in: more is better
            if (c.get("op") in ("<=", "<") and re.search(r"temp|pressure", attr) and "rise" not in attr
                    and _CAPABILITY_MAX.search(text) and not _CAP_WORDS.search(text)):
                # 'Maximum operating fluid temperature: 225 F' is what the product must withstand, not a cap on a better one
                c["op"], c["read_as_capability"] = ">=", True
        else:
            terms = [str(t) for t in (c.get("terms") or []) if str(t).strip()]
            if "manufacturer" in str(c.get("attribute") or "").lower():  # 'ACME Electric Corporation' is printed as 'Acme Electric'
                c["terms"] = terms = [_COMPANY.sub("", t).strip() or t for t in terms]
            if terms and all(_ELECTRICAL_TERM.match(t) for t in terms) and not _ELECTRICAL_CLAUSE.search(text):
                dropped.append({"attribute": c.get("attribute"), "why": "the clause says nothing about the electrical system"})
                continue
            if terms and not c.get("options"):
                c["terms"] = terms = checks.join_split_codes(terms, text)
            if banned and terms:
                in_ban = [t for t in terms if t.lower() in banned]
                if in_ban and not any(t.lower() in allowed for t in in_ban):
                    c.update(prohibited=True, terms=in_ban, match="any")
                elif c.get("prohibited") and not in_ban:
                    c.pop("prohibited")
            elif c.get("prohibited"):
                c.pop("prohibited")  # only the clause's own words make something prohibited
        kept.append(c)
    return kept, dropped


def _structure_requirements(llm: LLM, spec_doc: docs.Document, row: dict, schedule_id: str,
                            checklist: list[dict] | None = None) -> list[dict]:
    clauses = [c for c in spec.parse(spec_doc) if c.part == 2] if checklist else _review_clauses(spec_doc)[0]
    if not clauses:
        clauses, _ = _review_clauses(spec_doc)
    unmatched = []
    if checklist:
        payload = []
        for item in checklist:
            anchor = (item.get("spec_anchor") or "").lower()
            c = next((c for c in clauses if anchor and c.text.lower().startswith(anchor)), None) \
                or next((c for c in clauses if c.locator == item["spec_locator"].split(" ")[0]), None)
            if c:
                payload.append({"req_id": item["req_id"], "locator": c.cite_label(), "page": c.page,
                                "clause": c.text, "focus": item["requirement"]})
            else:
                unmatched.append({"req_id": item["req_id"], "locator": item.get("spec_locator", ""),
                                  "requirement": item["requirement"], "conditions": [],
                                  "error": "not checked: checklist clause not found in this spec; engineer must review"})
    else:
        payload = [{"req_id": f"R{i + 1:02d}", "locator": c.cite_label(), "page": c.page, "clause": c.text}
                   for i, c in enumerate(applies.split(clauses, row)[0])]

    out: list[dict] = unmatched
    for i in range(0, len(payload), 7):
        part = payload[i:i + 7]
        user = ("Equipment schedule row for this tag:\n" + json.dumps(row) +
                "\n\nClauses. When 'focus' is given, write exactly one requirement for that focus, with that req_id:\n" +
                json.dumps(part, ensure_ascii=False))
        src = {p["req_id"]: p for p in part}
        try:
            reply = llm.json(REQ_SYSTEM, user, max_tokens=3500,
                             purpose="structure spec requirements " + ", ".join(p["req_id"] for p in part))
        except LLMError as e:  # keep going: these requirements are reported as not checked, never as missing
            for p in part:
                cite = None
                for n in (12, 8, 5, 3):
                    cite = verify(spec_doc, " ".join(p["clause"].split()[:n]), p["page"], p["locator"])
                    if cite:
                        cite.match = "clause"
                        break
                out.append({"req_id": p["req_id"], "locator": p["locator"], "requirement": p.get("focus") or p["clause"][:120],
                            "conditions": [], "spec_citation": cite.model_dump() if cite else None,
                            "error": unavailable(e)})
            continue
        returned = {r.get("req_id"): r for r in _items(reply.get("requirements", reply), "req_id")
                    if r.get("req_id") in src}
        def unusable(p: dict) -> bool:
            """Not answered, or every condition written for it turned out not to be about the clause: ask once more."""
            r = returned.get(p["req_id"])
            if r is None:
                return True
            given = [c for c in r.get("conditions") or [] if isinstance(c, dict)]
            return bool(given) and not checklist and not clean_conditions(given, p["clause"])[0]
        omitted = [p for p in part if unusable(p)]
        for j in range(0, len(omitted), 3):
            retry = omitted[j:j + 3]
            try:
                second = llm.json(
                    REQ_SYSTEM,
                    "Return one entry for EVERY req_id below. For each substantive product clause, "
                    "extract its checkable conditions. A heading alone may have conditions: []. "
                    "Do not silently omit an option or a short clause.\n\n" +
                    json.dumps(retry, ensure_ascii=False), max_tokens=2200,
                    purpose="retry omitted spec clauses " + ", ".join(p["req_id"] for p in retry))
                returned.update({r.get("req_id"): r for r in _items(second.get("requirements", second), "req_id")
                                 if r.get("req_id") in {p["req_id"] for p in retry}})
            except LLMError:
                pass  # the visible not-checked disposition below remains the safe outcome
        for p in part:
            r = returned.get(p["req_id"])
            if r is None:
                r = {"req_id": p["req_id"], "requirement": p.get("focus") or p["clause"],
                     "conditions": [], "error": "not checked: the model omitted this spec clause; engineer must review it"}
            s = src[p["req_id"]]
            if not checklist and r.get("quote") and not match_level(r["quote"], s["clause"]):
                # A wrong-clause response is recoverable: ask once with the
                # exact source clause before falling back to a safe handoff.
                try:
                    retry = llm.json(
                        REQ_SYSTEM,
                        "The prior quote was from the wrong clause. Return exactly one entry for this req_id, "
                        "quoting only the source clause below and extracting conditions from that clause.\n\n" +
                        json.dumps({"req_id": p["req_id"], "locator": p["locator"], "page": p["page"],
                                    "clause": p["clause"]}, ensure_ascii=False),
                        max_tokens=1600, purpose="retry wrong-clause requirement " + p["req_id"])
                    candidate = next((x for x in _items(retry.get("requirements", retry), "req_id")
                                      if x.get("req_id") == p["req_id"]), None)
                    if candidate and (not candidate.get("quote") or match_level(candidate["quote"], s["clause"])):
                        r = candidate
                    else:
                        r = {"req_id": p["req_id"], "requirement": s["clause"], "conditions": [],
                             "error": "not checked: the model quoted a different clause after retry; engineer must review it"}
                except LLMError:
                    r = {"req_id": p["req_id"], "requirement": s["clause"], "conditions": [],
                         "error": "not checked: the model quoted a different clause; engineer must review it"}
            cite = verify(spec_doc, r.get("quote", ""), s.get("page"), s.get("locator", r.get("locator", "")))
            if cite is None and s.get("clause"):
                # A parsed clause can run across a page break. Cite its opening words on the
                # starting page, shortening until the quoted text is genuinely present there.
                for n in (12, 8, 5, 3):
                    cite = verify(spec_doc, " ".join(s["clause"].split()[:n]),
                                  s.get("page"), s.get("locator", ""))
                    if cite:
                        cite.match = "clause"
                        break
            r["locator"] = s.get("locator", r.get("locator"))
            r["spec_citation"] = cite.model_dump() if cite else None
            conds = [c for c in r.get("conditions", []) if isinstance(c, dict)]
            if not checklist:
                conds, dropped = clean_conditions(conds, s.get("clause", ""))
                if any(c.get("read_as_capability") for c in conds):
                    r["requirement"] = s.get("clause", "")[:300]  # the model's paraphrase had the direction wrong: use the clause's words
                if dropped:
                    r["dropped_conditions"] = dropped
                    if not conds and not r.get("error"):
                        r["error"] = "not checked: the model's conditions were not about this clause; engineer must review it"
            for j, c in enumerate(conds):
                c["cid"] = f"{r['req_id']}{chr(97 + j)}"
                if c.get("source") == "schedule":
                    sc = _schedule_citation(c, row, schedule_id)
                    c["schedule_citation"] = sc.model_dump() if sc else None
            r["conditions"] = conds
            if not checklist and conds:
                r["also_asks"] = unchecked_parts(s.get("clause", ""), conds)
                r["per_each"] = bool(_PER_EACH.search(s.get("clause", ""))) and not any(c.get("kind", "numeric") == "numeric" for c in conds)
            if not checklist and _IF_INDICATED.search(s.get("clause", "")):
                r["if_indicated"] = True
            out.append(r)
    # Model retries can repeat a clause under a second ID. Keep one canonical
    # requirement per locator/text so a receiver clause cannot appear twice.
    unique, seen = [], set()
    for r in out:
        key = (str(r.get("locator") or "").strip().lower(),
               re.sub(r"\s+", " ", str(r.get("requirement") or "").strip().lower()))
        if key in seen:
            continue
        seen.add(key)
        unique.append(r)
    return unique


_AT_VOLTS = re.compile(r"\bat\s+(\d{3,5}(?:\s*y?\s*/\s*\d{2,5})?)\s*(k?)v(?:ac|dc|olts?)?\b", re.I)


def _volts(m: re.Match) -> float:
    return max(checks.numbers_in(m.group(1).lower().replace("y", "").replace("/", " "))) * (1000 if m.group(2) else 1)


def _at_required_voltage(c: dict, o: dict, quote: str) -> tuple[dict, str | None]:
    """'65 kA at 240 V; 50 kA at 480 V' against 'not less than 65 kA at 480 V': compare the 480 V figure only.
    -> (the offer, narrowed when the quote settles it, or unchanged) and a caveat when the quote is for another voltage."""
    if c.get("kind", "numeric") != "numeric" or not c.get("unit"):
        return o, None
    need = [_volts(m) for m in _AT_VOLTS.finditer(str(c.get("_spec_quote") or ""))]
    if len(set(need)) != 1:
        return o, None
    unit_rx = re.escape(str(c["unit"]).strip())
    pairs = []
    for m in _AT_VOLTS.finditer(quote):
        nums = re.findall(rf"(\d[\d,]*\.?\d*)\s*{unit_rx}\b[^;,\d]*$", quote[:m.start()], re.I)
        if nums:
            pairs.append((_volts(m), nums[-1].replace(",", "")))
    if not pairs:
        return o, None
    at = sorted({v for volts, v in pairs if volts == need[0]})
    if len(at) == 1:
        # with several ratings in one line the model's yes/no may be about another voltage: the labelled number decides
        return dict(o, values=at, unit=c["unit"], selected=True, **({"meets": None} if len(pairs) > 1 else {})), None
    if not at:
        return o, f"the quoted rating is for another voltage, not the required {need[0]:g} V"
    return o, None


def _temperature_in_quote(c: dict, o: dict, quote: str) -> dict:
    """The model quoted '40 degrees C' but reported no value: read the one temperature in the verified quote."""
    if o.get("values") or c.get("kind", "numeric") != "numeric" or str(c.get("unit") or "").strip().lower() not in (
            "°f", "°c", "f", "c", "degf", "degc"):
        return o
    temps = re.findall(r"(-?\d+(?:\.\d+)?)\s*(?:°|deg(?:rees?)?\.?)?\s*([CF])(?:elsius|ahrenheit)?\b", quote)
    if len(temps) != 1 or len(checks.numbers_in(quote)) != 1:
        return o
    return dict(o, values=[temps[0][0]], unit="°" + temps[0][1])


def _operating_contexts(text: str) -> set[tuple[float, str, str]]:
    """Operating conditions stated with a numeric rating in a verified source quote."""
    temperatures = re.findall(
        r"\bat\s+(\d+(?:\.\d+)?)\s*(?:°\s*|deg(?:rees?)?\.?\s*)?([CF])\b(?:\s+(?:outdoor|indoor|site))?(?:\s+(ambient|load))?",
        text, re.I)
    loads = re.findall(r"\bat\s+(\d+(?:\.\d+)?)\s*%(?:\s+(ambient|load))?", text, re.I)
    pressure = re.findall(r"\b(\d+(?:\.\d+)?)\s*in\.?\s*w\.?\s*g\.?(?!\w)", text, re.I)
    pressure_ratings = re.findall(r"\bat\s+(\d+(?:\.\d+)?)\s*(psig|psi|kpa|bar)\b", text, re.I)
    voltage_ratings = re.findall(r"\bat\s+(\d+(?:\.\d+)?)\s*(?:v|volts?)\b", text, re.I)
    altitude_rx = re.compile(r"\b(\d+(?:\.\d+)?)\s*(ft|feet|m|met(?:er|re)s?)\s+"
                             r"(?:(?:of\s+)?altitude|(?:above\s+)?sea[ -]level)\b", re.I)
    altitudes = altitude_rx.findall(text)
    altitude_points = {(round(float(n) * (3.280839895 if unit.lower().startswith("m") else 1), 3), "ft", "altitude")
                       for n, unit in altitudes}
    if re.search(r"\bsea[ -]level\b", altitude_rx.sub("", text), re.I):
        altitude_points.add((0.0, "ft", "altitude"))
    modes = {word.lower() for word in re.findall(r"\b(?:standby|prime)\b", text, re.I)}
    for negated in ("standby", "prime"):
        if re.search(rf"\bnot\s+{negated}\b", text, re.I):
            modes.discard(negated)
    mode_points = {(1.0, "mode", word) for word in modes} if len(modes) == 1 else set()
    # 95 F and 35 C are the same specified ambient; round only the converted
    # context, never the equipment rating being compared.
    return {(round((float(n) - 32) * 5 / 9, 3) if unit.upper() == "F" else float(n),
             "C", noun.lower()) for n, unit, noun in temperatures} | \
           {(float(n), "%", noun.lower()) for n, noun in loads} | \
           {(float(n), "in.w.g.", "") for n in pressure} | \
           {(float(n), unit.lower(), "pressure") for n, unit in pressure_ratings} | \
           {(float(n), "V", "voltage") for n in voltage_ratings} | altitude_points | mode_points


def _mixed_operating_context(c: dict, quote: str, resolved_units: frozenset[str] = frozenset()) -> bool:
    required = _operating_contexts(str(c.get("_spec_quote") or ""))
    offered = _operating_contexts(quote)
    for _, unit, _ in required:
        if unit in resolved_units:
            continue
        if sum(unit == candidate_unit for _, candidate_unit, _ in offered) <= 1:
            continue
        if unit == "V" and _at_required_voltage(c, {}, quote)[0].get("values"):
            # A row labelled with the required voltage is already selected by
            # _at_required_voltage; keep its numeric comparison instead of handing off.
            continue
        return True
    return False


def _missing_operating_context(c: dict, quote: str) -> str | None:
    required = _operating_contexts(str(c.get("_spec_quote") or ""))
    absent = required - _operating_contexts(quote)
    if absent:
        n, unit, noun = sorted(absent)[0]
        return f"{n:g} {'°' if unit in ('C', 'F') else ''}{unit}{' ' + noun if noun else ''}"
    return None


def _table_operating_context(c: dict, o: dict, cite: Citation, doc: docs.Document) -> str:
    """Read a cited value's mode from a nearby verified table heading, never from another row."""
    if not any(unit == "mode" for _, unit, _ in _operating_contexts(str(c.get("_spec_quote") or ""))) or \
            any(unit == "mode" for _, unit, _ in _operating_contexts(cite.quote)):
        return ""
    values = o.get("values") or []
    page = doc.page(cite.page)
    if page is None or len(values) != 1:
        return ""
    try:
        target = float(str(values[0]).replace(",", ""))
    except ValueError:
        return ""
    lines = (page.text or "").splitlines()
    number = re.compile(r"(?<![\d.])\d[\d,]*(?:\.\d+)?(?![\d.])")
    has_target = lambda line: any(abs(float(m.group().replace(",", "")) - target) < 0.001
                                  for m in number.finditer(line))
    quoted = inspect_evidence.norm(cite.quote)
    rows = [i for i, line in enumerate(lines) if quoted in inspect_evidence.norm(line) and has_target(line)]
    if not rows:
        rows = [i for i, line in enumerate(lines) if has_target(line) and inspect_evidence.same_quantity(c, line)]
    if len(rows) != 1:
        return ""
    at = rows[0]
    heading = next((i for i in range(at - 1, max(-1, at - 7), -1)
                    if re.search(r"\b(?:standby|prime)\b", lines[i], re.I)
                    and len(lines[i].strip()) < 160), None)
    if heading is None or verify(doc, lines[heading].strip(), cite.page) is None:
        return ""
    modes = re.findall(r"\b(?:standby|prime)\b", lines[heading], re.I)
    if len(modes) == 1:
        mode, column = modes[0].lower(), 0
    else:
        clusters = re.split(r"\s{2,}", lines[at].strip())
        columns = clusters[1:] if len(clusters) == len(modes) + 1 else clusters
        if len(columns) == len(modes):
            selected = [i for i, cell in enumerate(columns) if has_target(cell)]
        else:
            numbers = list(number.finditer(lines[at]))
            selected = [i for i, match in enumerate(numbers)
                        if abs(float(match.group().replace(",", "")) - target) < 0.001] \
                if len(numbers) == len(modes) else []
        if len(selected) != 1:
            return ""
        column = selected[0]
        mode = modes[column].lower()
    context = mode
    for prior in lines[max(0, heading - 2):heading]:
        loads = re.split(r"\s{2,}", prior.strip())
        if len(loads) == len(modes) and re.search(r"\b(?:full|100\s*%)\b", loads[column], re.I):
            if verify(doc, prior.strip(), cite.page):
                context += " full load"
            break
    return context


def _recover_operating_line(c: dict, o: dict, doc: docs.Document) -> tuple[dict, Citation] | None:
    """Use a different line only when it states this attribute, value, unit and required operating point."""
    unit = str(c.get("unit") or "").strip()
    if not unit or not _operating_contexts(str(c.get("_spec_quote") or "")):
        return None
    candidates = {}
    for page in doc.pages:
        for raw in (page.text or "").splitlines():
            line = raw.strip()
            if not line or _missing_operating_context(c, line) or not inspect_evidence.same_quantity(c, line):
                continue
            cite = verify(doc, line[:160], page.number)
            if not cite or listed_as_choice(doc, cite) or not reads_as_one(doc, cite):
                continue
            measured = re.findall(rf"(?<![\d.])(\d[\d,]*(?:\.\d+)?)\s*{re.escape(unit)}(?=\W|$)",
                                  cite.quote, re.I)
            if len(measured) == 1:
                value = measured[0].replace(",", "")
                candidates[(cite.page, cite.quote, value)] = (dict(o, values=[value], quote=cite.quote,
                                                                  page=cite.page, meets="unknown"), cite)
    return next(iter(candidates.values())) if len(candidates) == 1 else None


def _comparison_model_quote(c: dict, cite: Citation, doc: docs.Document) -> Citation | None:
    """Flag a quoted value that belongs to a comparison column, not the selected model."""
    page = doc.page(cite.page)
    if not page:
        return None
    lines = (page.text or "").splitlines()
    headers = [re.split(r"\s{2,}", line.strip()) for line in lines]
    selected = next((i for cells in headers for i, cell in enumerate(cells[1:], 1)
                     if re.search(r"\((?:selected|supplied|offered)\)", cell, re.I)
                     and any(re.search(r"\((?:comparison|reference)\)", other, re.I)
                             for other in cells[i + 1:])), None)
    if selected is None:
        return None
    words = inspect_evidence._attr_words(c)
    quoted = checks._squash(cite.quote)
    for raw in lines:
        cells = re.split(r"\s{2,}", raw.strip())
        if len(cells) <= selected + 1 or not any(w[:6] in cells[0].lower() for w in words):
            continue
        chosen = checks._squash(cells[selected])
        other = [checks._squash(cell) for cell in cells[selected + 1:]]
        if any(v and quoted.endswith(v) and not quoted.endswith(chosen) for v in other):
            return verify(doc, raw.strip()[:160], page.number)
    return None


_MODEL_MARK = re.compile(r"\(\s*(selected|supplied|offered|proposed|reference|comparison|alternate)\s*\)", re.I)
_PICKED = {"selected", "supplied", "offered", "proposed"}
_MODEL_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9./-]{0,19}")
_SELECTED_STATEMENT = re.compile(
    r"\b(?:selected|offered|supplied|proposed|submitted)\s+(?:model|unit|tag)(?:\s+(?:no\.?|number))?\s*(?:is\s+)?[:#=-]?\s*"
    r"([A-Za-z0-9][A-Za-z0-9./-]*[A-Za-z0-9])"
    r"|\b(?:model|tag)(?:\s+(?:no\.?|number))?\s+(?:selected|offered|supplied|proposed)\s*[:#=-]?\s*([A-Za-z0-9][A-Za-z0-9./-]*[A-Za-z0-9])",
    re.I)


def _table_cells(line: str) -> list[str]:
    cells = [x for x in re.split(r"\s*\|\s*|\s{2,}", line.strip()) if x]
    out = []
    for cell in cells:  # "KX-560  (selected)": a mark in its own cell belongs to the cell before it
        if out and _MODEL_MARK.fullmatch(cell):
            out[-1] += " " + cell
        else:
            out.append(cell)
    return out


def _model_cell(cell: str) -> tuple[str, str | None] | None:
    """'KX-450 (selected)' -> ('KX-450', 'selected'). A model name has letters and digits and nothing else."""
    mark = _MODEL_MARK.search(cell)
    name = _MODEL_MARK.sub("", cell).strip()
    if not _MODEL_NAME.fullmatch(name) or not re.search(r"\d", name) or not re.search(r"[A-Za-z]", name):
        return None
    return name, (mark.group(1).lower() if mark else None)


def _selected_index(models: list[tuple[str, str | None]], text: str) -> tuple[int | None, str]:
    """Which column or row is the selected model: marked as selected, or named by the submittal as the selected,
    offered or supplied model (or tag). -> (index, '') or (None, reason)."""
    named = {(a or b).upper().rstrip(".") for a, b in _SELECTED_STATEMENT.findall(text)
             if re.search(r"\d", a or b)}
    marked = {i for i, (_, mark) in enumerate(models) if mark in _PICKED}
    exact = {i for i, (name, _) in enumerate(models) if name.upper() in named}
    picked = marked | exact
    if len(picked) == 1:
        return picked.pop(), ""
    if len(picked) > 1:
        return None, "the submittal names more than one of the tabulated models as selected (" + \
            ", ".join(models[i][0] for i in sorted(picked)) + ")"
    similar = [name for name, _ in models if any(name.upper().startswith(n) or n.startswith(name.upper()) for n in named)]
    if similar:
        return None, f"the submittal's model {', '.join(sorted(named))} matches more than one tabulated model " \
                     f"({', '.join(similar)})"
    return None, "the table lists several models (" + ", ".join(n for n, _ in models) + \
        ") and the submittal does not identify the selected model"


def _model_table_rating(c: dict, o: dict, cite: Citation, doc: docs.Document):
    """When the cited rating sits in a table of several models, read it only from the selected model's
    column or row. -> (Decision, Citation, confidence), or None when the quote is not in such a table."""
    page = doc.page(cite.page)
    unit = str(c.get("unit") or "").strip()
    if c.get("kind", "numeric") != "numeric" or not page or not unit or cite.ocr:
        return None
    lines = (page.text or "").splitlines()
    words = inspect_evidence._attr_words(c)
    about = lambda cell: any(w[:6] in cell.lower() for w in words)
    quoted = checks._squash(cite.quote)
    in_row = lambda cells: quoted in checks._squash(" ".join(cells)) or (
        quoted.startswith(checks._squash(cells[0])) and any(quoted.endswith(checks._squash(x)) for x in cells[1:]))
    found, wrapped = [], False
    for at, line in enumerate(lines):
        header = _table_cells(line)
        if len(header) < 2:
            continue
        models = [_model_cell(x) for x in header[1:]]
        if len(header) >= 3 and all(models):  # models across the top: one column per model
            rows = []
            for k, row_line in enumerate(lines[at + 1:], at + 1):
                cells = _table_cells(row_line)
                if len(cells) != len(header):
                    # A wrapped or missing cell: the values no longer line up under their models.
                    if cells and (about(cells[0]) or quoted in checks._squash(row_line)) and \
                            quoted in checks._squash(" ".join(lines[at:k + 2])):
                        wrapped = True
                    break
                if about(cells[0]):
                    rows.append((row_line, cells))
            if len(rows) == 1 and in_row(rows[0][1]):
                found.append((models, rows[0][1][1:], [rows[0][0]] * len(models), rows[0][1][0]))
        block = []
        for row_line in lines[at + 1:]:  # models down the side: one row per model
            cells = _table_cells(row_line)
            if len(cells) != len(header) or not _model_cell(cells[0]):
                break
            block.append((row_line, cells))
        columns = [i for i, x in enumerate(header) if i and about(x)]
        if len(header) >= 2 and len(block) >= 2 and len(columns) == 1 and any(in_row(cells) for _, cells in block):
            found.append(([_model_cell(cells[0]) for _, cells in block],
                          [cells[columns[0]] for _, cells in block], [row_line for row_line, _ in block], None))
    refuse = lambda why: (checks.Decision(Verdict.unclear, why, False), cite, 0.5)
    if wrapped:
        return refuse("the table row with this rating has fewer values than the table has model columns (a wrapped or "
                      "missing cell), so the selected model's value cannot be placed; a person must read the table")
    if len(found) != 1:
        return None
    models, values, row_lines, label = found[0]
    index, reason = _selected_index(models, "\n".join(p.text or "" for p in doc.pages))
    if index is None:
        return refuse(f"{reason}; the rating must be read in the selected model's column or row, so a person must "
                      "identify the selected model")
    name, cell, row_line = models[index][0], values[index], row_lines[index]
    if _missing_operating_context(c, row_line) or _mixed_operating_context(c, row_line):
        return None
    reading = re.compile(r"\s*(-?\d[\d,]*(?:\.\d+)?)\s*([A-Za-z%°][\w%°/.]*)?\s*")
    stated = reading.fullmatch(cell)
    if not stated or re.search(r"\b(?:option(?:al)?|n/?a|none|tbd|not\s+(?:included|available|offered))\b", cell, re.I):
        return refuse(f"the selected model {name} gives no value here ({cell!r}); another model's value cannot stand in for it")
    if not stated.group(2):
        return refuse(f"the selected model {name} states {cell} with no unit; a person must confirm the unit")
    units = [m.group(2) for v in values if (m := reading.fullmatch(v)) and m.group(2)]
    if len({checks._family(u) for u in units + [unit]} - {None}) > 1:
        return refuse("this row mixes real power (kW) and apparent power (kVA) across the models; they are never compared")
    d = checks.decide(c, {"values": [stated.group(1)], "unit": stated.group(2)}, row_line)
    if d.verdict not in (Verdict.complies, Verdict.deviates):
        return refuse(f"selected model {name} states {cell}: {d.why}")
    evidence = None
    if label is not None:  # cite the selected cell, never a neighbouring model's value
        if index == 0:
            evidence = verify(doc, f"{label} {cell}", cite.page)
        if evidence is None and len(re.findall(rf"(?<![\w.]){re.escape(cell)}(?![\w.])", page.text or "")) == 1:
            evidence = verify(doc, cell, cite.page)
    evidence = evidence or verify(doc, row_line.strip()[:160], cite.page)
    if evidence is None:
        return None
    return (checks.Decision(d.verdict, f"selected model {name} states {cell}: {d.why}", True), evidence, 0.9)


def _numeric_evidence_caveat(c: dict, o: dict, quote: str) -> str | None:
    """A bound or operating context is not an exact measured value. Never turn a ceiling into
    proof of a minimum, or a family-level peak into a full-load guarantee."""
    if c.get("kind", "numeric") != "numeric":
        return None
    op = c.get("op", ">=")
    values = [str(v).strip().lower() for v in o.get("values") or []]
    if op in (">=", ">", "==") and any(re.match(r"^(?:<|≤|<=)\s*\d", v) for v in values):
        return "the offered value is an upper bound, not proof of the required minimum"
    if op in (">=", ">", "==") and re.search(r"(?:<|≤|<=)\s*\d", quote):
        return "the quoted value is an upper bound, not proof of the required minimum"
    if op in ("<=", "<", "==") and any(re.match(r"^(?:>|≥|>=)\s*\d", v) for v in values):
        return "the offered value is a lower bound, not proof of the required maximum"
    if op in ("<=", "<", "==") and re.search(r"(?:>|≥|>=)\s*\d", quote):
        return "the quoted value is a lower bound, not proof of the required maximum"
    attr = str(c.get("attribute") or "").lower()
    missing_context = _missing_operating_context(c, quote)
    if missing_context:
        return f"the quote does not establish the required operating condition at {missing_context}"
    if op in (">=", ">", "==") and re.search(r"\bup to\s*\d", quote, re.I) and re.search(
            r"efficien|power.factor|runtime|duration|autonomy|backup|short[._ -]?circuit", attr):
        return "'up to' states a best case, not a guaranteed minimum at the required operating condition"
    if re.search(r"(?:at_(?:100|full)pct(?:_load)?|(?:at_)?full_load)", attr):
        full_pat = r"100\s*%|full[ -]load|no[ -]load\s+to\s+full[ -]load|steady[- ]state" if re.search(r"regulat|bandwidth", attr) else r"100\s*%|full[ -]load"
        if not re.search(full_pat, quote, re.I):
            return "the quoted value does not identify the required full-load operating condition"
    return None


CONFIG_CHARS = 3000
_CONFIG_RX = re.compile(r"bill of materials?|\bbom\b|scope of supply|equipment list|feature code", re.I)
_CONFIG_SIGNALS = (
    re.compile(r"\b(?:purchase order|p\.?o\.?\s*(?:number|no\.?|#))\b", re.I),
    re.compile(r"\b(?:approved submittal|customer approval|for approval)\b", re.I),
    re.compile(r"\b(?:drawing number|dwg\.?\s*no\.?)\b", re.I),
    re.compile(r"\b(?:standard features|included features)\b", re.I),
)


def _config_pages(doc: docs.Document, max_pages: int = 2) -> list[int]:
    """Pages that identify the supplied configuration, not merely a product family.

    Project drawings commonly carry a purchase order, approval block and
    drawing number. Requiring two independent signals avoids treating an
    ordinary brochure's standard-features page as the selected configuration.
    """
    found = []
    for p in doc.pages:
        if not p.text or len(p.text) >= 20000:
            continue
        signals = sum(bool(rx.search(p.text)) for rx in _CONFIG_SIGNALS)
        if _CONFIG_RX.search(p.text) or signals >= 2:
            found.append(p.number)
    return found[:max_pages]


_CONFIG_CONFLICTS = (
    (("stainless steel",), ("mild steel", "carbon steel")),
    (("fr3", "envirotemp", "natural ester"), ("mineral oil", "silicone oil")),
    (("copper winding", "copper windings"), ("aluminum winding", "aluminium winding")),
)


def _selected_configuration_fallback(c: dict, doc: docs.Document):
    """Use only decisive facts from a clearly selected project configuration.

    General keyword presence never becomes compliance here. An explicit
    conflicting material/fluid can support a deviation; an unmapped dimension
    on a dimensioned project drawing goes to an engineer.
    """
    pages = _config_pages(doc)
    if not pages:
        return None
    wanted = " ".join(str(x) for x in (c.get("terms") or [])) + " " + \
        str(c.get("requirement") or "") + " " + str(c.get("_spec_quote") or "")
    wanted = re.sub(r"\s+", " ", re.sub(r"[-‐‑–—]+", " ", wanted.lower()))
    if c.get("kind", "numeric") != "numeric":
        for required, alternatives in _CONFIG_CONFLICTS:
            if not any(term in wanted for term in required):
                continue
            for number in pages:
                page = doc.page(number)
                for line in page.text.splitlines():
                    normalized = re.sub(r"\s+", " ", re.sub(r"[-‐‑–—]+", " ", line.lower()))
                    alt = next((term for term in alternatives if term in normalized), None)
                    if not alt:
                        continue
                    cite = verify(doc, line.strip(), number)
                    if cite:
                        return (checks.Decision(
                            Verdict.deviates,
                            f"selected project configuration states {alt}, which conflicts with the specified material or fluid",
                            True,
                        ), cite, 0.95)
    dimension_words = str(c.get("attribute") or "").replace("_", " ") + " " + str(c.get("requirement") or "")
    if re.search(r"\b(?:dimension|height|depth|width|length|clearance)\b", dimension_words, re.I):
        for number in pages:
            page = doc.page(number)
            line = next((line.strip() for line in page.text.splitlines()
                         if re.search(r"dimensions?\s+(?:are\s+)?in\s+(?:inches|millimeters|mm)\b", line, re.I)), None)
            if line and len(re.findall(r"\d+(?:\.\d+)?", page.text)) >= 4:
                cite = verify(doc, line, number)
                if cite:
                    return (checks.Decision(
                        Verdict.unclear,
                        "the selected project drawing contains dimensions, but the required callout was not mapped; engineer must identify the applicable dimension",
                        False,
                    ), cite, 0.5)
    return None


def _unselected_family_catalog(doc: docs.Document) -> bool:
    """A family brochure describes choices, not the configuration ordered for a project.

    This guard is intentionally about document form, not a named manufacturer or
    equipment type. A bill of materials or stated offered model overrides it.
    """
    if getattr(doc, "commitment", False) or _config_pages(doc):
        return False
    words = "\n".join(p.text for p in doc.pages).lower()
    return ("standard features" in words and "optional features" in words
            and re.search(r"\b(?:series|product family|catalog(?:ue)?|brochure)\b", words) is not None
            and re.search(r"\b(?:offered model|supplied model|selected model|purchase order|our quotation)\b", words) is None)


def _context(doc: docs.Document, conds: list[dict], k: int = PASSAGES_PER_COND, limit: int = MAX_CONTEXT_CHARS) -> str:
    chosen: list[tuple[int, str]] = []
    for c in conds:
        q = " ".join([str(c.get("attribute", "")).replace("_", " "), str(c.get("unit") or ""),
                      " ".join(c.get("terms") or []), str(c.get("value") or ""), str(c.get("requirement") or "")])
        for p in retrieve.rank_passages(doc, q, k=k):
            if p not in chosen:
                chosen.append(p)
    blocks, used = [], 0
    for n in _config_pages(doc):  # a bill of material states what is actually supplied: always show it
        blocks.append(f"[page {n}]\n{doc.page(n).text.strip()[:CONFIG_CHARS]}")
    for page, text in chosen:
        if used + len(text) > limit:
            break
        blocks.append(f"[page {page}]\n{text.strip()}")
        used += len(text)
    return "\n\n---\n\n".join(blocks)


LAYOUT_CHARS = 13000  # whole pages per call: fits one free-tier request with its reply
LAYOUT_NOTE = "Tables are written one row per line with cells separated by |.\n"


def _page_context(doc: docs.Document, conds: list[dict], skip: frozenset = frozenset(),
                  limit: int = LAYOUT_CHARS) -> tuple[str, frozenset]:
    """Whole pages of the layout reading, most relevant first, taking turns between the conditions so none is starved.
    Pages in `skip` (already read) come last. Returns the context and the page numbers it holds."""
    view = docs.Document(doc.doc_id, doc.path, sha256=doc.sha256,
                         pages=[docs.Page(p.number, p.layout or p.text) for p in doc.pages])
    ranked = []
    for c in conds:
        q = " ".join([str(c.get("attribute", "")).replace("_", " "), str(c.get("unit") or ""),
                      " ".join(c.get("terms") or []), str(c.get("value") or ""), str(c.get("requirement") or "")])
        ranked.append(retrieve.rank_pages(view, q, k=len(view.pages)))
    order = [r[i] for i in range(len(view.pages)) for r in ranked if i < len(r)]
    order = list(dict.fromkeys(_config_pages(view) + order + [p.number for p in view.pages if p.text.strip()]))
    order.sort(key=lambda n: n in skip)  # stable: unread pages first, in the same relevance order
    chosen, used = {}, 0
    for n in order:
        text = view.page(n).text.strip()
        if used + len(text) > limit:
            if chosen:
                continue  # a shorter page further down may still fit
            text = text[:limit]
        chosen[n] = text
        used += len(text)
    return LAYOUT_NOTE + "\n\n---\n\n".join(f"[page {n}]\n{chosen[n]}" for n in sorted(chosen)), frozenset(chosen)


OFFER_SCHEMA = {"type": "object", "required": ["offers"], "properties": {"offers": {"type": "array", "items": {
    "type": "object", "required": ["cid", "stated", "values", "unit", "quote", "page", "meets"],
    "properties": {"cid": {"type": "string"}, "stated": {"type": "boolean"},
                   "values": {"type": "array", "items": {"type": "string"}}, "unit": {"type": "string"},
                   "selected": {"type": "boolean"}, "quote": {"type": "string"}, "page": {"type": "integer"},
                   "meets": {"type": "string", "enum": ["yes", "no", "unknown"]}, "note": {"type": "string"}}}}}}


def _limits(llm: LLM) -> dict:
    """Cloud models read big batches; a small local model on a CPU gets small, focused questions instead
    (fewer conditions per call, fewer and shorter excerpts), which is both faster and easier for it."""
    if llm.local:
        return {"batch": 3, "k": 2, "chars": 3500, "k2": 4, "chars2": 5000, "batch2": 3, "batch3": 2}
    return {"batch": BATCH, "k": PASSAGES_PER_COND, "chars": MAX_CONTEXT_CHARS, "k2": SECOND_PASS_PASSAGES,
            "chars2": SECOND_PASS_CHARS, "batch2": 8, "batch3": 3}


def extract_offers(llm: LLM, sub_doc: docs.Document, reqs: list[dict]) -> dict[str, dict]:
    conds = [dict(c, requirement=r.get("requirement")) for r in reqs for c in r["conditions"]]
    offers: dict[str, dict] = {}
    lim = _limits(llm)
    whole_pages = not llm.local and any(p.layout for p in sub_doc.pages)
    read: dict[str, frozenset] = {}  # condition -> pages it was shown
    for i in range(0, len(conds), lim["batch"]):
        batch = conds[i:i + lim["batch"]]
        if whole_pages:
            ctx, shown = _page_context(sub_doc, batch)
            read.update({c["cid"]: shown for c in batch})
        else:
            ctx = _context(sub_doc, batch, k=lim["k"], limit=lim["chars"])
        if not ctx:
            continue
        ask = [{k: c.get(k) for k in ("cid", "attribute", "requirement", "kind", "op", "value", "min", "max", "unit", "terms")
                if c.get(k) not in (None, [], "")} for c in batch]
        try:
            reply = llm.json(EXTRACT_SYSTEM, "Conditions:\n" + json.dumps(ask, ensure_ascii=False) +
                             "\n\nSubmittal excerpts:\n" + ctx, max_tokens=2000 if not llm.local else 700,
                             schema=OFFER_SCHEMA, purpose="read submittal: " + ", ".join(c["cid"] for c in batch))
        except LLMError as e:
            for c in batch:
                offers[c["cid"]] = {"cid": c["cid"], "not_checked": unavailable(e)}
            continue
        for o in _items(reply.get("offers", reply), "cid"):
            offers[o.get("cid")] = o

    # Second chance for "not stated": a false 'missing' is a risky claim, so look again with a wider net
    # (more passages per condition) before accepting it. Only conditions the first pass gave up on cost anything.
    again = [c for c in conds if not (offers.get(c["cid"]) or {}).get("stated")
             and not (offers.get(c["cid"]) or {}).get("not_checked")]
    for i in range(0, len(again), lim["batch2"]):
        batch = again[i:i + lim["batch2"]]
        if whole_pages:  # the second look starts with the pages these conditions have not been shown
            seen = frozenset.intersection(*[read.get(c["cid"], frozenset()) for c in batch])
            ctx = _page_context(sub_doc, batch, skip=seen)[0]
        else:
            ctx = _context(sub_doc, batch, k=lim["k2"], limit=lim["chars2"])
        if not ctx:
            continue
        ask = [{k: c.get(k) for k in ("cid", "attribute", "requirement", "kind", "op", "value", "min", "max", "unit", "terms")
                if c.get(k) not in (None, [], "")} for c in batch]
        try:
            reply = llm.json(EXTRACT_SYSTEM, "A first read found nothing for these conditions. Read the excerpts again "
                             "carefully, including tables and lists, and report anything that addresses them.\n"
                             "Conditions:\n" + json.dumps(ask, ensure_ascii=False) + "\n\nSubmittal excerpts:\n" + ctx,
                             max_tokens=2000 if not llm.local else 700, schema=OFFER_SCHEMA,
                             purpose="second look for not stated: " + ", ".join(c["cid"] for c in batch))
        except LLMError:
            continue  # keep the first-pass answer
        for o in _items(reply.get("offers", reply), "cid"):
            if o.get("stated"):
                o["second_pass"] = True
                offers[o.get("cid")] = o
    # Experimental, off by default: on two development datasheets (G1, G2) it was shown the best passages for 3-4 conditions
    # each and found nothing the earlier passes had missed, for about 12 % more tokens. AMBER_TARGETED_READ=on to try it.
    if os.getenv("AMBER_TARGETED_READ", "off").lower() == "on":
        offers = _targeted_reread(llm, sub_doc, conds, offers, lim)
    return offers


_NEGATION = re.compile(r"\bnot\s+(?:included|provided|supplied|available|furnished|offered)\b|\bexcluded\b|\bexclusions?\b"
                       r"|\bnot\s+installed\b|\bby others\b|\bfurnished by others\b|\boptional\b|\bn/?a\b|\bnone\b", re.I)
_NEGATED_NEARBY = re.compile(r"\b(?:no|not|non|without|never|free of)\b", re.I)
_DUAL = re.compile(r"(-?\d[\d,]*\.?\d*)\s*\(\s*(-?\d[\d,]*\.?\d*)\s*\)")
_DUAL_HEADER = re.compile(r"([A-Za-z][A-Za-z./°³ ]{0,12}?)\s*\(\s*([A-Za-z][A-Za-z./°³ ]{0,12}?)\s*\)")


def _pick_dual_unit(o: dict, c: dict, cite: Citation, doc: docs.Document) -> dict | None:
    """Datasheets often print 'metric (imperial)': '528.3 (139.6)' under a header 'L/hr (gal./hr)'.
    If the quote is such a pair and the page has a header whose bracketed (or leading) unit is the condition's
    unit, keep the matching number. Otherwise return None and the pair stays ambiguous (unclear)."""
    m = _DUAL.search(cite.quote)
    unit = c.get("unit")
    if not m or not unit or len(o.get("values") or []) < 2:
        return None
    page = doc.page(cite.page)
    for h in _DUAL_HEADER.finditer(page.text if page else ""):
        first, second = h.group(1).strip(), h.group(2).strip()
        if checks.unit_in_text(unit, f" {second} ") and not checks.unit_in_text(unit, f" {first} ") and checks.UNIT_WORDS.get(unit.strip().lower()):
            return dict(o, values=[m.group(2)], unit=unit, dual_unit=f"picked {m.group(2)} by header '{h.group(0).strip()}'")
        if checks.unit_in_text(unit, f" {first} ") and not checks.unit_in_text(unit, f" {second} ") and checks.UNIT_WORDS.get(unit.strip().lower()):
            return dict(o, values=[m.group(1)], unit=unit, dual_unit=f"picked {m.group(1)} by header '{h.group(0).strip()}'")
    return None


def _grounded(values: list, quote: str) -> bool:
    """Every word and number of each reported value occurs in the verified quote (any order, so
    'Electronic governor' is grounded in '...digital electronic isochronous governor'). Drawing
    codes may insert spaces and the label ``No.`` without changing the identifier."""
    qt = set(re.findall(r"[a-z0-9]+", checks._squash_keep_words(quote)))
    compact = lambda s: re.sub(r"\bno\.?\b|[^a-z0-9]", "", str(s).lower())

    def present(value) -> bool:
        words = set(re.findall(r"[a-z0-9]+", checks._squash_keep_words(str(value))))
        if words <= qt:
            return True
        code = compact(value)
        return bool(re.search(r"\d", code)) and len(code) >= 5 and code in compact(quote)

    return bool(values) and all(present(v) for v in values)


_GENERIC = {"the", "and", "for", "with", "load", "full", "rated", "rating", "voltage", "type", "value", "set", "sets",
             "generator", "engine", "system", "standby", "max", "min", "maximum", "minimum", "shall", "must", "per", "from",
             "steady", "state", "operational", "nominal", "limit", "band", "total", "line", "neutral", "output"}


def _attr_words(c: dict) -> set[str]:
    words = set(re.findall(r"[a-z]{3,}", str(c.get("attribute", "")).lower().replace("_", " "))) - _GENERIC
    if "bandwidth" in words:
        words.add("regulation")
    return words


def _flag_shared_evidence(reqs: list[dict], offers: dict[str, dict]) -> None:
    """One line of a datasheet cannot be the evidence for two different requirements with the same value
    (seen: 'Voltage regulation ... +/-0.25%' offered both as voltage regulation and as THD). When that happens, the
    condition(s) whose own attribute words appear in the quote keep it; unrelated attributes go to a person."""
    owner = {c["cid"]: (r["req_id"], c) for r in reqs for c in r["conditions"]}
    groups: dict[tuple, list[str]] = {}
    for cid, o in offers.items():
        if cid not in owner or not o.get("stated") or not o.get("quote") or not o.get("values"):
            continue
        key = (re.sub(r"\W+", "", str(o["quote"]).lower()), tuple(sorted(str(v) for v in o["values"])))
        groups.setdefault(key, []).append(cid)
    for cids in groups.values():
        if len({owner[c][0] for c in cids}) < 2:
            continue  # several conditions of one requirement may share a quote naturally
        quote = str(offers[cids[0]]["quote"]).lower()
        score = {c: sum(w in quote for w in _attr_words(owner[c][1])) for c in cids}
        best = max(score.values())
        winners = [c for c in cids if score[c] == best] if best > 0 else []
        keep_set: set[str] = set()
        if len(winners) == 1:
            keep_set = {winners[0]}
        elif len(winners) > 1:
            # Two spec clauses asking for the same physical attribute/unit (e.g. engine_speed in rpm)
            # legitimately share the same datasheet spec line.
            first_c = owner[winners[0]][1]
            first_kind = first_c.get("kind", "numeric")
            first_unit = (first_c.get("unit") or "").strip().lower()
            first_words = _attr_words(first_c)
            if all(owner[c][1].get("kind", "numeric") == first_kind
                   and (owner[c][1].get("unit") or "").strip().lower() == first_unit
                   and bool(_attr_words(owner[c][1]) & first_words)
                   for c in winners):
                keep_set = set(winners)
            # 'Taps: 2 above and 4 below' answers every requirement about taps, whether it asks for a count or a wording:
            # the line is labelled with the attribute they all ask about
            label = re.match(r"\W*([a-z]{4,})\s*:", quote)
            if label and all(label.group(1) in _attr_words(owner[c][1]) for c in winners):
                keep_set = set(winners)
        for c in cids:
            if c not in keep_set:
                others = ", ".join(owner[x][0] for x in cids if x != c)
                offers[c] = dict(offers[c], shared_with=others)


def _mentioned(doc: docs.Document, c: dict) -> dict | None:
    """Pages where the condition's distinctive words or domain aliases occur. Used to double-check a
    'not stated' answer against the whole document instead of the few passages the model read."""
    words = _condition_words(c)
    if not words:
        return None
    hits: dict[str, list[int]] = {}
    for p in doc.pages:
        low = p.text.lower()
        for w in words:
            pat = rf"\b{re.escape(w)}\b" if len(w) <= 3 else rf"\b{re.escape(w)}"
            if re.search(pat, low):
                hits.setdefault(w, []).append(p.number)
    if not hits:
        return None
    pages = sorted({n for ns in hits.values() for n in ns})
    per_page = {n: sum(1 for ns in hits.values() if n in ns) for n in pages}
    return {"words": sorted(hits, key=lambda w: -len(hits[w])), "pages": pages,
            "ranked": sorted(pages, key=lambda n: (-per_page[n], n))}


def _partial_terms(c: dict, evidence: str) -> tuple[list[str], list[str]] | None:
    """For a requirement that needs ALL of several terms: (terms found, terms not found) when some but not all are in the
    evidence. None when there is nothing partial to say (all found, none found, or the terms are alternatives)."""
    terms, how = checks.terms_of(c)
    if how != "all" or len(terms) < 2:
        return None
    sq = checks._squash(evidence)
    got = [t for t in terms if checks._squash(t) in sq]
    return (got, [t for t in terms if t not in got]) if 0 < len(got) < len(terms) else None


_MENTION_STOP = _GENERIC | {
    "shall", "must", "will", "should", "provide", "furnish", "install", "comply", "complying", "meet", "exceed",
    "within", "above", "below", "each", "both", "more", "less", "than", "with", "into", "onto", "that", "this",
    "these", "those", "have", "been", "such", "only", "when", "where", "other", "others", "applicable", "required",
    "requirement", "requirements", "minimum", "maximum", "operating", "operation", "normal", "standard", "standards",
    "manufacturer", "transformer", "transformers", "equipment", "device", "devices", "assembly", "design", "fabricate",
    "withstand", "direction", "static", "listed", "including", "included", "include", "using", "used", "arranged",
    "following", "follows", "equal", "approved", "complete", "continuous", "rated", "type", "class",
}
_MENTION_ALIASES = {
    "fuse": ("fuse", "fuses", "bayonet", "isolation"),
    "fuses": ("fuse", "fuses", "bayonet", "isolation"),
    "gage": ("gage", "gages", "gauge", "gauges"),
    "gages": ("gage", "gages", "gauge", "gauges"),
    "gauge": ("gage", "gages", "gauge", "gauges"),
    "gauges": ("gage", "gages", "gauge", "gauges"),
    "thermometer": ("thermometer", "temperature"),
    "prv": ("prv", "relief"),
    "relief": ("relief", "prv"),
    "anchorage": ("anchorage", "anchor", "anchors", "mounting"),
    "voltmeter": ("voltmeter", "metering", "meter", "controller", "display"),
    "ammeter": ("ammeter", "metering", "meter", "controller", "display"),
    "meter": ("meter", "metering", "controller", "display"),
    "tachometer": ("tachometer", "metering", "controller", "display"),
}
_STANDARD_CODES = {"IEEE", "ANSI", "NEMA", "NFPA", "ASTM", "ASCE", "OSHA", "ISO", "CSA", "IBC", "EPA", "UL", "CULUS", "MUNSELL"}
_PART_CODE_TOKEN = re.compile(r"\b(?:[A-Z]{1,10}#\S+|[A-Z0-9]{2,}-\d{2,}(?:-[A-Z0-9]+)*|[A-Z]{1,4}\d[A-Z0-9]{3,}\d[A-Z0-9]*|\d{3,}-\d{2,}(?:-\d+)?)\b")
_ENGINEERING_REQ = re.compile(
    r"\b(?:seismic|anchorage|structural|factory\s+tests?|routine\s+tests?|design\s+tests?|field\s+tests?|"
    r"certified\s+tests?|test\s+reports?|calculations?|witness(?:ed)?|warranty|commissioning|"
    r"coordination\s+study|short[- ]circuit\s+study|fault\s+study)\b", re.I
)
_EXPLICIT_NEG_WORD = re.compile(r"\b(?:none|not\s+(?:included|provided|supplied|available|furnished|offered|installed)|excluded|without)\b", re.I)


# A requirement that the equipment DISPLAYS, MONITORS or RECORDS something is not met by words that merely name the thing
# ('Maximum Operating Ambient Temperature' is a rating, not a display; 'Usable Run Time' is a fuel tank table).
_FUNCTION_REQ = re.compile(r"\b(?:display(?:s|ed)?|indicat(?:e|es|ed|ion)|monitor(?:s|ed|ing)?|track(?:s|ed)?|"
                           r"record(?:s|ed)?|log(?:s|ged)?)\b", re.I)
_FUNCTION_SHOWN = re.compile(r"display|indicat|monitor|meter|gauge|gage|read[ -]?out|alarm|warning|shutdown|status|track|"
                             r"record|logg|\blog\b|history|counter|\blamps?\b|\blights?\b|\bleds?\b|screen|annunciat", re.I)
# how something WILL BE installed is not something a product datasheet can show
_INSTALLATION = re.compile(r"\b(?:installed\s+in\s+accordance|field[- ]installed|installation\s+shall)\b", re.I)
# 'transfers since last maintenance' is not met by a total count of transfers
_SINCE = re.compile(r"\bsince\s+(?:the\s+)?(?:last\s+|previous\s+)?([a-z]{4,})", re.I)


def _unshown(c: dict, quote: str) -> str | None:
    """What the requirement asks beyond naming a thing, and the quote does not show. None when nothing is lacking."""
    asked = " ".join(str(c.get(k) or "") for k in ("_requirement", "requirement", "_spec_quote"))
    if _INSTALLATION.search(asked) and not re.search(r"install", quote, re.I):
        return "the requirement is about how it is installed, which the quoted product data does not show"
    since = _SINCE.search(asked)
    if since and since.group(1).lower()[:6] not in quote.lower():
        return f"the requirement counts {since.group(0).lower()!r} and the quote says nothing about that"
    verb = _FUNCTION_REQ.search(asked)
    if verb and c.get("kind", "numeric") != "numeric" and not _FUNCTION_SHOWN.search(quote):
        return (f"the requirement is about the equipment showing or recording this ({verb.group(0).lower()!r}), and the "
                "quote only names it")
    return None


def _impossible_temperature(c: dict) -> bool:
    """'1150 C rise' is 115 °C with its raised degree sign read as a zero (scans and text files, where raising is lost)."""
    u = re.sub(r"[^cf]", "", str(c.get("unit") or "").lower().replace("celsius", "c").replace("fahrenheit", "f").replace("degrees", "").replace("deg", ""))
    if u not in ("c", "f") or str(c.get("unit") or "").strip().lower() in ("cfm", "cf") or "exhaust" in str(c.get("attribute") or "").lower():
        return False
    try:
        v = float(str(c.get("value")).replace(",", ""))
    except ValueError:
        return False
    return v % 10 == 0 and v >= (400 if u == "c" else 1000)


def _exceeds_rating(c: dict, o: dict) -> bool:
    """'2000 A' in a specification usually means at least that: an offer of 2500 A is not a failure by itself."""
    if c.get("kind", "numeric") != "numeric" or c.get("op") != "==" or str(c.get("unit") or "").strip().lower() not in (
            "a", "ka", "kw", "kva", "mva", "amp", "amps", "h", "hour", "hours"):
        return False
    try:
        need = checks.qty(c.get("value"), c.get("unit"))
        return all(checks.qty(v, o.get("unit") or c.get("unit")).to(need.units).magnitude > need.magnitude for v in o.get("values") or [])
    except Exception:  # units that cannot be compared are handled by the comparison itself
        return False


LIKELY = "likely deviation, a person must confirm: "


def _states_other_value(c: dict, o: dict, quote: str) -> bool:
    """Does the quote give a value for THIS attribute (so a different value means something), rather than merely lack the
    expected words? The label or the attribute's own words must be in the quote, next to a value."""
    words = {w for w in _attr_words(c) if len(w) >= 4}
    low = quote.lower()
    # 'Copper' against 'hard-drawn copper' is less specific, not different
    plain = lambda s: set(re.findall(r"[a-z0-9]+", checks._squash_keep_words(str(s))))
    asked = set().union(*[plain(t) for t in checks.terms_of(c)[0]] or [set()])
    said = set().union(*[plain(v) for v in o.get("values") or []] or [set()])
    if said and asked and said & asked - words:
        return False
    return bool(o.get("values")) and not o.get("quote_only") and any(w[:6] in low for w in words) and bool(
        re.search(r":\s*\S", quote) or len(quote.split()) <= 8)


def _has_part_code(quote: str) -> bool:
    """True when the quote identifies a component by catalog/part number (e.g. 'QUALITROL 201-020-01', 'CMC#70343660')."""
    for m in _PART_CODE_TOKEN.finditer(quote or ""):
        tok = m.group(0).strip(".,;:)(")
        head = re.split(r"[-#0-9]", tok, 1)[0].upper()
        if head in _STANDARD_CODES:
            continue
        if re.fullmatch(r"\d+(?:v|kv|kva|kw|hz|a|amp|amps|rpm|npt)", tok, re.I):
            continue
        return True
    return False


def _is_drawing_only(doc: docs.Document) -> bool:
    """True for short project drawings/BOMs that cannot prove absence of structural, test, or subcomponent specs."""
    return bool(_config_pages(doc)) and len(doc.pages) <= 4


def _requires_engineering_submittal(c: dict) -> bool:
    text = " ".join(str(c.get(k) or "") for k in ("attribute", "requirement", "_spec_quote")).replace("_", " ")
    return bool(_ENGINEERING_REQ.search(text))


# Alternatives of which a product is exactly one. A conflict is asserted only when the requirement names exactly one of a
# family and the quote names exactly one other: 'silver- or tin-plated' on either side settles nothing.
_EXCLUSIVE = (
    {"silver": r"\bsilver\s+plat", "tin": r"\btin(?:ned)?\s+plat", "nickel": r"\bnickel\s+plat"},
    {"100": r"\b100\s*(?:%|percent)\s+(?:rated|of\s+(?:the\s+)?(?:continuous|frame|rated))", "80": r"\b80\s*(?:%|percent)\s+rated"},
    {"copper": r"\bcopper\s+(?:bus|winding|conductor|coil)|\b(?:bus(?:\s*bars?)?|windings?|conductors?|coils?)(?:\s+material)?\s*:?\s+(?:is\s+|are\s+)?copper",
     "aluminum": r"\balumini?um\s+(?:bus|winding|conductor|coil)|\b(?:bus(?:\s*bars?)?|windings?|conductors?|coils?)(?:\s+material)?\s*:?\s+(?:is\s+|are\s+)?alumini?um"},
    {"dry": r"\bdry\s+type\b", "liquid": r"\b(?:liquid|oil)\s+(?:filled|immersed)\b"},
    {"fixed": r"\bfixed\s+mount|\bfixed,", "drawout": r"\bdraw\s*out\b"},
    {"direct": r"\bdirect\s+driv", "belt": r"\bbelt\s+driv"},
)


def _other_kind_shown(c: dict, quote: str) -> str | None:
    """'Belt drives are not permitted' and the product says 'Direct drive': naming the one other kind shows the banned kind
    is not used. Only for alternatives of which a product is exactly one, and only when the quote names no other."""
    norm = lambda s: re.sub(r"\s+", " ", re.sub(r"[-‐‑–—_]+", " ", str(s).lower()))
    q = norm(quote)
    if _NEGATION.search(quote):
        return None
    attr = norm(c.get("attribute") or "").replace(" type", "")
    for family in _EXCLUSIVE:
        banned = {k for t in checks.terms_of(c)[0] for k, rx in family.items() if re.search(rx, norm(t)) or re.search(rx, f"{norm(t)} {attr}")}
        have = {k for k, rx in family.items() if re.search(rx, q)}
        if len(banned) == 1 and len(have) == 1 and banned != have:
            return next(iter(have))
    return None


def _exclusive_alternative(wanted: str, quote: str) -> bool:
    for family in _EXCLUSIVE:
        need = {k for k, rx in family.items() if re.search(rx, wanted)}
        have = {k for k, rx in family.items() if re.search(rx, quote)}
        if len(need) == 1 and len(have) == 1 and need != have:
            return True
    return False


def _explicit_text_conflict(c: dict, quote: str) -> bool:
    """True only when code can verify that the quote states a conflicting alternative or explicit negation."""
    q = re.sub(r"\s+", " ", re.sub(r"[-‐‑–—]+", " ", (quote or "").lower()))
    wanted = " ".join(str(x) for x in (c.get("terms") or [])) + " " + str(c.get("attribute") or "").replace("_", " ") + " " + str(c.get("requirement") or "") + " " + str(c.get("_spec_quote") or "")
    wanted = re.sub(r"\s+", " ", re.sub(r"[-‐‑–—]+", " ", wanted.lower()))
    if _EXPLICIT_NEG_WORD.search(quote or ""):
        return True
    for required, alternatives in _CONFIG_CONFLICTS:
        if any(t in wanted for t in required) and any(alt in q for alt in alternatives):
            return True
    # Conflicting standard number (e.g. spec requires UL 2085, quote states UL 142 or UL 2200)
    for fam in ("ul", "tier", "nema", "ansi", "ieee", "nfpa", "merv"):
        middle = r"(?:type\s*)?" if fam == "nema" else ""
        req_nums = set(re.findall(rf"\b{fam}\s*{middle}([0-9]+[a-z0-9.-]*)\b", wanted))
        q_nums = set(re.findall(rf"\b{fam}\s*{middle}([0-9]+[a-z0-9.-]*)\b", q))
        if req_nums and q_nums and not (req_nums & q_nums):
            return True
    # Conflicting cylinder / phase / wire / pole counts or incompatible enclosure/tank/exciter types
    for unit in ("cylinder", "phase", "wire", "pole"):
        req_n = set(re.findall(rf"\b(\d+)\s*{unit}s?\b", wanted))
        q_n = set(re.findall(rf"\b(\d+)\s*{unit}s?\b", q))
        if req_n and q_n and not (req_n & q_n):
            return True
    req_v = set(re.findall(r"\b(\d{3,5}(?:/\d{3,5})?)\s*v(?:ac|dc|olts?)?\b", wanted))
    q_v = set(re.findall(r"\b(\d{3,5}(?:/\d{3,5})?)\s*v(?:ac|dc|olts?)?\b", q))
    if req_v and q_v and not (req_v & q_v):
        # allow 480 vs 480Y/277 or 277/480
        norm_v = lambda vs: {checks._squash(v) for v in vs} | {x for v in vs for x in v.split("/")}
        if not (norm_v(req_v) & norm_v(q_v)):
            return True
    if re.search(r"\b(?:start\w*|crank\w*|batter\w*|dc)\b", wanted) and re.search(
            r"\b(?:start\w*|crank\w*|batter\w*|electric\w*|dc|volts?)\b", q):
        lv_rx = r"(?:\b(12|24|36|48)\s*v(?:dc|olts?)?(?![a-z0-9])|\bvolts?\s*[:=]?\s*(?:dc\s*)?(12|24|36|48)\b)"
        req_lv = {a or b for a, b in re.findall(lv_rx, wanted)}
        q_lv = {a or b for a, b in re.findall(lv_rx, q)}
        if req_lv and q_lv and not (req_lv & q_lv):
            return True
    pairs = (
        (("double wall", "ul 2085"), ("single wall",)),
        (("brushless",), ("brush type", "brushed")),
        (("electronic",), ("hydraulic", "mechanical governor")),
        (("outdoor", "weatherproof"), ("indoor only", "open skid")),
        (("natural gas", "lp gas", "lpg", "propane"), ("diesel", "no. 2 diesel", "fuel oil", "ulsd")),
        (("diesel", "no. 2 diesel", "fuel oil"), ("natural gas", "lp gas", "propane", "gaseous")),
    )
    for req_t, bad_t in pairs:
        if any(t in wanted for t in req_t) and any(b in q for b in bad_t):
            return True
    if _exclusive_alternative(wanted, q):
        return True
    # Closed approved-manufacturer or named-model lists (no "or equal" / "equivalent"):
    # an explicit Manufacturer / Governor line naming an unlisted brand is a concrete conflict.
    attr_low = str(c.get("attribute") or "").lower()
    spec_low = str(c.get("_spec_quote") or "").lower()
    terms, how = checks.terms_of(c)
    if (how == "any" and len(terms) >= 2 and not _has_part_code(quote)
            and "or equal" not in spec_low and "equivalent" not in spec_low
            and not checks._text_ok(c, quote)):
        if ("manufacturer" in attr_low or "approved manufacturer" in spec_low or "acceptable manufacturer" in spec_low) \
                and re.search(r"\bmanufacturer\b", q):
            return True
        if "governor" in attr_low and re.search(r"\bgovernor\b", q) and re.search(
                r"\b(?:bosch|woodward|cummins|cat(?:erpillar)?|kohler|mtu|delphi|denso|stanadyne)\b", q):
            return True
    return False


def _upper_bound_within(c: dict, quote: str) -> checks.Decision | None:
    """'± 0.4%' or '< 3%' is the most the value can be. For a 'no more than' requirement, a bound inside the limit is
    a pass computed in code. Only when the quote holds exactly one number in the required unit, written after a
    bound sign; a bound outside the limit or a bare number keeps the existing handling."""
    if c.get("kind", "numeric") != "numeric" or c.get("op") not in ("<=", "<"):
        return None
    unit = str(c.get("unit") or "").strip()
    u = inspect_evidence.UNITS.get(unit.lower().replace(" ", ""))
    if not u:
        return None
    hits = list(re.finditer(rf"(?<![\w.])(\d+(?:\.\d+)?)\s*(?:{u})(?![a-z])", quote, re.I))
    if len(hits) != 1:
        return None
    sign = re.search(r"(±|\+\s*/\s*-|≤|<=|<)\s*$", quote[:hits[0].start()])
    if not sign:
        return None
    try:
        if not checks._num_ok(c, checks.qty(float(hits[0].group(1)), unit)):
            return None
    except Exception:
        return None
    return checks.Decision(Verdict.complies, f"the quote states at most {sign.group(1)}{hits[0].group(1)} {unit}, "
                                             f"within {c['op']} {c.get('value')} {unit}", True)


def _conflicting_doc_numeric(doc: docs.Document, c: dict, verdict: Verdict) -> tuple[Citation, str] | None:
    """Escalate when another verified non-optional line on the datasheet gives a conflicting numeric
    value for the same attribute whose pass/fail disagrees (e.g. P2 0.5% vs P4 1% voltage regulation)."""
    if c.get("kind", "numeric") != "numeric" or verdict not in (Verdict.complies, Verdict.deviates):
        return None
    unit = str(c.get("unit") or "").strip()
    attr_low = str(c.get("attribute") or "").lower()
    if any(k in attr_low for k in ("tif", "telephone_influence")) and unit in ("%", "percent"):
        return None
    if unit.lower() not in ("%", "percent", "hz", "rpm") and not any(
            k in attr_low for k in ("regulation", "distortion", "thd", "efficiency", "ambient")):
        return None
    words = inspect_evidence._attr_words(c)
    if "bandwidth" in attr_low:
        words.add("regulation")
    if not words:
        return None
    expected_ok = verdict == Verdict.complies
    for p in doc.pages:
        for raw_ln in (p.text or "").splitlines():
            ln = raw_ln.strip()
            if not ln or ln[:1] in inspect_evidence.EMPTY + inspect_evidence.FULL:
                continue
            if re.search(r"\b(optional|options?|available|voltage\s+dip)\b", ln, re.I):
                continue
            if not any(re.search(rf"\b{re.escape(w)}s?\b" if len(w) <= 6 else rf"\b{re.escape(w[:6])}", ln, re.I) for w in words):
                continue
            if "bandwidth" in attr_low and not re.search(r"regulat", ln, re.I):
                continue
            if "frequency" in attr_low and "frequency" not in ln.lower():
                continue
            if "voltage" in attr_low and "voltage" not in ln.lower():
                continue
            if not inspect_evidence.same_quantity(c, ln):
                continue
            expanded = checks._expand_fractions(ln)
            vals = inspect_evidence.values_in(expanded, unit)
            for v2, _ in vals:
                try:
                    ok2 = checks._num_ok(c, checks.qty(v2, unit))
                except Exception:
                    continue
                if ok2 != expected_ok:
                    other_cite = verify(doc, ln[:120], p.number)
                    if other_cite and not listed_as_choice(doc, other_cite):
                        return other_cite, (f"conflicting values across document: page {other_cite.page} states "
                                            f"{other_cite.quote[:80]!r}, disagreeing with {verdict.value}; engineer must confirm")
    return None


def _condition_words(c: dict) -> set[str]:
    words = set(_attr_words(c))
    for t in c.get("terms") or []:
        words |= {w for w in re.findall(r"[a-z]{4,}", str(t).lower()) if w not in _MENTION_STOP}
    req_text = f"{c.get('requirement') or ''} {c.get('_spec_quote') or ''}".lower()
    words |= {w for w in re.findall(r"[a-z]{4,}", req_text) if w not in _MENTION_STOP}
    expanded = set(words)
    for w in words:
        if w in _MENTION_ALIASES:
            expanded.update(_MENTION_ALIASES[w])
    return {w for w in expanded if len(w) >= 3}


def _mention_passages(doc: docs.Document, c: dict, pages: list[int], window: int = 280, limit: int = 3200,
                      top: int = 6) -> list[tuple[int, str]]:
    """The passages most likely to state the condition. Every occurrence of one of its words gives a local window; a window
    scores by how many DISTINCT words of the condition it holds (one with 'fuel', 'tank' and 'listing' beats one with only
    'fuel') plus a bonus for each required number in it. The best few that do not overlap are returned in page order."""
    words = _condition_words(c)
    cues = {t for t in re.findall(r"\d[\d.,]*\d|\d", " ".join(map(str, c.get("terms") or [])) + " " + str(c.get("value") or ""))
            if len(t) >= 2}
    cands: list[tuple[float, int, int, int]] = []  # score, page, start, end
    for n in pages:
        pg = doc.page(n)
        if not pg:
            continue
        text, low = pg.text, pg.text.lower()
        seen_starts: set[int] = set()
        for w in words:
            for m in re.finditer(rf"\b{re.escape(w)}", low):
                x, y = max(0, m.start() - window), min(len(text), m.end() + window)
                if x // 120 in seen_starts:
                    continue
                seen_starts.add(x // 120)
                seg, seg_low = text[x:y], low[x:y]
                score = sum(1 for w2 in words if re.search(rf"\b{re.escape(w2)}", seg_low)) \
                    + 2 * min(2, sum(1 for t in cues if t in seg))
                cands.append((score, n, x, y))
    cands.sort(key=lambda t: (-t[0], t[1], t[2]))
    chosen: list[tuple[int, int, int]] = []
    used = 0
    for score, n, x, y in cands:
        if len(chosen) >= top or used + (y - x) > limit:
            break
        if any(n == n2 and x < y2 and x2 < y for n2, x2, y2 in chosen):
            continue  # overlaps one already chosen
        chosen.append((n, x, y))
        used += y - x
    return [(n, doc.page(n).text[x:y].strip()) for n, x, y in sorted(chosen)]


MENTIONED = "no value found, but the submittal mentions"


def _nearest_line(doc: docs.Document, c: dict) -> Citation | None:
    """The line that shares the most words with the condition, for a person to look at first."""
    words = _condition_words(c)
    own = _attr_words(c) | {w for t in c.get("terms") or [] for w in re.findall(r"[a-z]{4,}", str(t).lower()) if w not in _MENTION_STOP}
    best: tuple[float, int, str] | None = None
    for p in doc.pages:
        for ln in p.text.splitlines():
            s = re.sub(r"\s+", " ", ln).strip()
            if not 8 <= len(s) <= 220:
                continue
            low = s.lower()
            score = sum((2 if w in own else 1) for w in words if re.search(rf"\b{re.escape(w)}", low))
            if score and (best is None or score > best[0]):
                best = (score, p.number, ln.strip())
    cite = verify(doc, best[2], best[1]) if best else None
    if cite:
        cite.locator = "nearest line"
    return cite


TARGETED_ASK = ("A first and a second read found no value for these conditions, but a scan shows the submittal mentions "
                "them. For each condition, read ONLY the passages listed under it. Decide whether the submittal STATES the "
                "required value or feature there. If it does, report it and quote the exact words (verbatim from the "
                "passage). If a passage only mentions it as an option, an extra-cost accessory, a different feature or in "
                "another context, report stated=false and say why in note. Do not guess.")


def _targeted_reread(llm: LLM, doc: docs.Document, conds: list[dict], offers: dict[str, dict], lim: dict) -> dict[str, dict]:
    """Conditions the model gave up on, although the document mentions them, get one more look: exactly the passages that
    mention them. A statement found this way goes through the same quote verification and guards as any other, and is
    never automatic (a person confirms it), so this can only turn a blind 'unclear' into an evidenced answer."""
    todo = []
    for c in conds:
        o = offers.get(c["cid"]) or {}
        if o.get("stated") or o.get("not_checked"):
            continue
        seen = _mentioned(doc, c)
        passages = _mention_passages(doc, c, (seen or {}).get("pages", [])) if seen else []
        if passages:
            todo.append((c, passages))
    for i in range(0, len(todo), lim["batch3"]):
        batch = todo[i:i + lim["batch3"]]
        ask = [{k: c.get(k) for k in ("cid", "attribute", "requirement", "kind", "op", "value", "min", "max", "unit", "terms")
                if c.get(k) not in (None, [], "")} for c, _ in batch]
        text = "\n\n".join(f"Passages for condition {c['cid']}:\n" + "\n---\n".join(f"[page {n}]\n{t}" for n, t in ps)
                            for c, ps in batch)
        try:
            reply = llm.json(EXTRACT_SYSTEM, TARGETED_ASK + "\nConditions:\n" + json.dumps(ask, ensure_ascii=False) + "\n\n" + text,
                             max_tokens=1600 if not llm.local else 600, schema=OFFER_SCHEMA,
                             purpose="targeted re-read: " + ", ".join(c["cid"] for c, _ in batch))
        except LLMError:
            continue  # keep the earlier answer
        wanted = {c["cid"] for c, _ in batch}
        for o in _items(reply.get("offers", reply), "cid"):
            if o.get("cid") in wanted and o.get("stated"):
                o["third_look"] = True
                offers[o["cid"]] = o
    return offers


def _decide_condition(c: dict, o: dict | None, sub_doc: docs.Document, table: bool = True):
    """-> (Decision, submittal Citation | None, confidence). table=False skips the selected-model table reading,
    giving the decision the earlier path would make."""
    called_with = (c, o)
    if o and o.get("shared_with"):
        return (checks.Decision(Verdict.unclear, f"the same quote and value ({str(o.get('quote'))[:60]!r}) are also the "
                                                 f"evidence for {o['shared_with']}: probably a different attribute", False),
                None, 0.4)
    if o and o.get("not_checked"):
        return checks.Decision(Verdict.unclear, f"not checked ({o['not_checked']})", False), None, 0.0
    if not o or not o.get("stated"):
        selected = _selected_configuration_fallback(c, sub_doc)
        if selected:
            return selected
        if c.get("kind") == "text" and not sub_doc.scanned_pages and not _unselected_family_catalog(sub_doc):
            terms, how = checks.terms_of(c)
            norm_terms = [inspect_evidence.norm(t) for t in terms if str(t).strip()]
            attr_words = inspect_evidence._attr_words(c)
            hits = None
            if norm_terms:
                cand = inspect_evidence.find_terms(sub_doc, c, norm_terms) if how == "all" else None
                if cand is None and how == "any":
                    for nt in norm_terms:
                        if inspect_evidence._distinctive(nt) or re.search(r"\d", nt):
                            found = inspect_evidence.find_terms(sub_doc, c, [nt])
                            if found:
                                cand = found
                                break
                if cand and all(
                    not _NEGATION.search(h["line"])
                    and not _explicit_text_conflict(c, h["line"])
                    and (not attr_words or any(w[:5] in h["line"].lower() for w in attr_words))
                    for h in cand
                ):
                    hits = cand
            if hits:
                cite0 = Citation(**hits[0]["citation"])
                if not listed_as_choice(sub_doc, cite0):
                    # The reading found no statement and code only found the words: a disagreement, like any other
                    # one between them, so neither is asserted. The lines are shown to the person who decides.
                    why = "the model found no statement of this, but the words appear: " + "; ".join(
                        f"{h['term']} on p.{h['page']} ({h['line'][:60]!r})" for h in hits
                    ) + "; matching words alone do not show the requirement is met, a person must read the line"
                    return checks.Decision(Verdict.unclear, why, False), cite0, 0.5
        # "Not stated" is a claim about the whole document, made after reading a few passages: verify it. If the
        # condition's distinctive words appear anywhere, it is mentioned (partly, as an option...) -> a person reads it.
        seen = _mentioned(sub_doc, c)
        if seen:
            return (checks.Decision(Verdict.unclear, f"{MENTIONED} "
                                                     f"{', '.join(seen['words'][:3])} on page(s) {seen['pages'][:6]}", False),
                    None, 0.5)
        if _is_drawing_only(sub_doc) or _requires_engineering_submittal(c):
            return (checks.Decision(Verdict.unclear,
                                    "not shown in this drawing/submittal; engineer or supplier must confirm or provide supporting design/test evidence",
                                    False),
                    None, 0.5)
        d = checks.decide(c, None)
        return d, None, (0.8 if not sub_doc.scanned_pages else 0.55)
    cite = verify(sub_doc, o.get("quote", ""), o.get("page"))
    if cite is None:
        return (checks.Decision(Verdict.unclear, f"reported quote not found in the submittal ({o.get('quote', '')[:60]!r}); "
                                                 "value discarded", False), None, 0.4)
    # An optional rating quoted by the model cannot override an explicitly
    # furnished filter rating on the same page. Only a lower selected MERV
    # value supports a decisive failure; other configurations still need review.
    if (c.get("kind") == "text" and re.search(r"\b(?:option(?:al)?|excluded|not included)\b", cite.quote, re.I)):
        wanted = " ".join(str(x) for x in (c.get("terms") or [])) + " " + str(c.get("_spec_quote") or "")
        required = re.search(r"\bMERV\s*(\d+)\b", wanted, re.I)
        page = sub_doc.page(cite.page)
        if required and page:
            selected_lines = []
            for line in page.text.splitlines():
                if not (re.search(r"\bfilter(?:s)?\b", line, re.I)
                        and re.search(r"\b(?:selected|supplied|furnished)\b", line, re.I)
                        and not re.search(r"\b(?:option(?:al)?|excluded|not included)\b", line, re.I)):
                    continue
                selected = re.search(r"\bMERV\s*(\d+)\b", line, re.I)
                if selected:
                    selected_lines.append((int(selected.group(1)), line))
            ratings = {rating for rating, _ in selected_lines}
            if len(ratings) > 1:
                return (checks.Decision(Verdict.unclear,
                                        "the page states conflicting selected filter ratings; confirm the offered configuration",
                                        False), cite, 0.5)
            if ratings and next(iter(ratings)) < int(required.group(1)):
                rating, line = selected_lines[0]
                selected_cite = verify(sub_doc, line.strip(), cite.page)
                if selected_cite:
                    return (checks.Decision(Verdict.deviates,
                                            f"selected filter rating MERV {rating} is below required MERV {required.group(1)}",
                                            True), selected_cite, 0.9)
    cited_page = sub_doc.page(cite.page)
    if (c.get("kind", "numeric") == "numeric" and cited_page
            and re.search(r"\brev(?:ision|\.)?\b[^\n]{0,50}\bsuperseded\b", cited_page.text or "", re.I)):
        return (checks.Decision(Verdict.unclear,
                                "the cited rating is on a superseded revision; verify the current rating", False),
                cite, 0.5)
    if c.get("kind", "numeric") == "numeric" and not c.get("unit") and c.get("value") is not None:
        clause_words = str(c.get("_spec_quote") or c.get("_requirement") or "")
        target = re.escape(str(c["value"]).removesuffix(".0"))
        units = re.findall(rf"(?<!\d){target}\s*(years?|months?|days?|hours?|gallons?|liters?|acfm|cfm|psig|psi|kvar|kva|kw)\b", clause_words, re.I)
        if len(set(u.lower() for u in units)) == 1:
            c = dict(c, unit=units[0])
    pressure_row_resolved = False
    if c.get("kind", "numeric") == "numeric" and len(o.get("values") or []) > 1 and not cite.ocr:
        pressure = re.search(r"\bat\s+(\d+(?:\.\d+)?)\s*psig\b", str(c.get("_spec_quote") or ""), re.I)
        if pressure:
            rows = re.findall(r"(?:capacity\s+)?at\s+(\d+(?:\.\d+)?)\s*psig\s*[:=]\s*(\d+(?:\.\d+)?)\s*acfm\b", cite.quote, re.I)
            selected = [float(value) for at, value in rows if float(at) == float(pressure.group(1))]
            if len(selected) == 1 and selected[0] in [float(v) for v in o["values"]]:
                o = dict(o, values=selected, selected=True, meets=None)
                pressure_row_resolved = True
    in_model_table = _model_table_rating(c, o, cite, sub_doc) if table else None
    if in_model_table:
        d_table, cite_table, conf_table = in_model_table
        if d_table.verdict != Verdict.complies:
            return in_model_table
        # A pass read from the table is a new kind of approval: it stands on its own only when the earlier
        # path also approves without a person. Otherwise a person confirms it.
        earlier, _, earlier_conf = _decide_condition(*called_with, sub_doc, table=False)
        if earlier.verdict == Verdict.complies and earlier_conf >= 0.7:
            return d_table, cite_table, min(conf_table, earlier_conf)
        return (checks.Decision(Verdict.complies, d_table.why + f"; the earlier check reached {earlier.verdict.value}"
                                f" ({earlier.why[:120]}), so a person confirms this pass", False),
                cite_table, min(conf_table, JUDGEMENT_CAP))
    other_model = _comparison_model_quote(c, cite, sub_doc)
    if other_model:
        return (checks.Decision(Verdict.unclear,
                                "the quoted value is in a comparison-model column, not the selected model; "
                                "read the selected configuration before deciding", False), other_model, 0.5)
    # A catalogue may mention a feature while its product description says the
    # opposite. Neither statement can establish the supplied configuration.
    wanted = " ".join(str(x) for x in (c.get("terms") or [])) + " " + str(c.get("requirement") or "")
    if re.search(r"\b(?:PMG|permanent[ -]magnet)\b", wanted, re.I) and \
            re.search(r"\b(?:PMG|permanent[ -]magnet)\b", cite.quote, re.I):
        for page in sub_doc.pages:
            conflict = re.search(r"(?:excitation\s+system|exciter\s+type)[^\n]{0,100}?self[ -]excit\w*",
                                 page.text, re.I)
            if conflict:
                opposed = verify(sub_doc, conflict.group(0), page.number)
                if opposed:
                    return (checks.Decision(Verdict.unclear,
                                            f"conflicting excitation descriptions: {cite.quote!r} on page {cite.page} "
                                            f"and {opposed.quote!r} on page {opposed.page}; engineer must establish "
                                            "the supplied configuration", False), opposed, 0.5)
    if not cite.ocr:
        o = _temperature_in_quote(c, o, cite.quote)
        o, other_voltage = _at_required_voltage(c, o, cite.quote)
        if other_voltage:
            return checks.Decision(Verdict.unclear, other_voltage + "; ask for the rating at that voltage", False), cite, 0.5
    if c.get("kind", "numeric") == "numeric":
        table_context = _table_operating_context(c, o, cite, sub_doc) if not cite.ocr else ""
        if _mixed_operating_context(c, cite.quote,
                                    frozenset({"psig"}) if pressure_row_resolved else frozenset()) and not cite.ocr:
            recovered = _recover_operating_line(c, o, sub_doc)
            if recovered:
                o, cite = recovered
            else:
                return (checks.Decision(Verdict.unclear,
                                        "the quote contains multiple operating points; identify the row at the "
                                        "specified condition before deciding", False), cite, 0.5)
        missing_context = _missing_operating_context(c, cite.quote + " " + table_context)
        if missing_context and not cite.ocr:
            recovered = _recover_operating_line(c, o, sub_doc)
            if recovered:
                o, cite = recovered
            else:
                return (checks.Decision(Verdict.unclear,
                                        f"the quote is for another operating condition; provide a verified rating at "
                                        f"{missing_context} for this equipment", False), cite, 0.5)
        unsupported = checks.values_in_quote([v for v in (o.get("values") or []) if v not in (None, "")], cite.quote)
        if unsupported and o.get("selected") is True and not cite.ocr and reads_as_one(sub_doc, cite) \
                and inspect_evidence.same_quantity(c, cite.quote):
            page = sub_doc.page(cite.page)
            unit = str(c.get("unit") or "").strip()
            stated_here = [v for v in o.get("values") or [] if v not in (None, "")
                           and not checks.values_in_quote([v], cite.quote)]
            # A controlling/selected sheet can contain an older or comparison
            # value elsewhere. Use only its one cited rating, with the model's
            # pass/fail discarded. Multiple ratings on the line stay unresolved.
            if (page and re.search(r"\b(?:selected|controlling|supplied|offered)\b", page.text, re.I)
                    and unit and len(stated_here) == 1
                    and len(re.findall(rf"\b\d[\d,]*(?:\.\d+)?\s*{re.escape(unit)}\b", cite.quote, re.I)) == 1):
                o = dict(o, values=stated_here, meets=None)
                unsupported = []
        if unsupported and not cite.ocr:
            pg = sub_doc.page(cite.page)
            if pg:
                aw = inspect_evidence._attr_words(c)
                extra_lines = []
                for uv in unsupported:
                    u_nums = checks.numbers_in(str(uv))
                    if not u_nums:
                        continue
                    for ln in (pg.text or "").splitlines():
                        s_ln = ln.strip()
                        if not s_ln or not inspect_evidence.same_quantity(c, s_ln):
                            continue
                        if aw and not any(w[:6] in s_ln.lower() for w in aw):
                            continue
                        if any(abs(u_nums[0] - h) <= 1e-9 + abs(h) * 1e-6 for h in checks.numbers_in(s_ln)):
                            lc = verify(sub_doc, s_ln[:120], cite.page)
                            if lc and not listed_as_choice(sub_doc, lc):
                                extra_lines.append(lc.quote)
                                break
                if len(extra_lines) == len(unsupported):
                    unsupported = []
        if unsupported:  # the quote is real but does not contain what was claimed: no source, no claim
            return (checks.Decision(Verdict.unclear, f"reported value(s) {unsupported} do not appear in the quote "
                                                     f"{cite.quote!r}; discarded", False), cite, 0.4)
        picked = _pick_dual_unit(o, c, cite, sub_doc)
        if picked:
            o = picked
    else:
        # Text conditions are judged on the verified quote, plus only those reported values that are themselves
        # grounded in it: a reported 'UL 2085' next to a quote saying 'UL 2200' must not count as UL 2085.
        raw = " | ".join(str(v) for v in (o.get("values") or []))
        vals = [v for v in (o.get("values") or []) if v not in (None, "") and _grounded([v], cite.quote)]
        o = dict(o, values=vals or [cite.quote], quote_only=not vals and bool(o.get("values")),
                 negated=bool(_NEGATION.search(raw + " | " + cite.quote)))
    caveat = _numeric_evidence_caveat(c, o, cite.quote + " " + (table_context if c.get("kind", "numeric") == "numeric" else ""))
    if caveat:
        return checks.Decision(Verdict.unclear, caveat + "; ask for a rating at the specified condition", False), cite, 0.5
    if _impossible_temperature(c):
        return (checks.Decision(Verdict.unclear, f"the required temperature reads as {c.get('value')} {c.get('unit')}, which is not "
                                                 "plausible: the degree sign may have been read as a 0; check the specification", False), cite, 0.4)
    d = checks.decide(c, o, evidence=cite.quote)
    if c.get("prohibited") and d.verdict == Verdict.unclear:
        other = _other_kind_shown(c, cite.quote)
        if other:
            d = checks.Decision(Verdict.complies, f"the quote says {cite.quote[:60]!r}: it is the {other} kind, so {', '.join(checks.terms_of(c)[0])} is not used", True)
    if d.verdict == Verdict.deviates and _exceeds_rating(c, o):
        return (checks.Decision(Verdict.unclear, f"{d.why}; the offer is larger than the stated rating, which may be "
                                                 "acceptable: a person decides", False), cite, 0.6)
    attr_words = str(c.get("attribute") or "").lower().replace("_", " ")
    dimension = next((w for w in ("height", "depth", "width", "length", "clearance") if w in attr_words), None)
    if dimension and cite.page in _config_pages(sub_doc) and d.verdict in (Verdict.complies, Verdict.deviates):
        identity = [dimension] + [w for w in ("primary", "secondary") if w in attr_words]
        if any(re.search(rf"\b{re.escape(w)}\b", cite.quote, re.I) is None for w in identity):
            return (checks.Decision(
                Verdict.unclear,
                f"the drawing value is not labelled as the required {' '.join(identity)} dimension; engineer must map the callout",
                False,
            ), cite, 0.5)
    if o.get("negated") and d.verdict == Verdict.complies:
        # the required words are there, but so is a negation or a limit ('Included 300-500 kW', 'Not included
        # 600-1200 kW', 'by others'): finding the words is not the same as the requirement being met
        return (checks.Decision(Verdict.unclear, f"the evidence also says something is not included, optional or by "
                                                 f"others ({(raw or cite.quote)[:90]!r}); a person must read it", False),
                cite, 0.5)
    if o.get("quote_only"):
        # none of the reported values is in the quote, so the quote may be about something else: judge it,
        # but never confidently (it goes to a person)
        d = checks.Decision(d.verdict, d.why + "; the reported value is not in the quote, judged on the quote text only", False)
    if d.exact and not cite.ocr and not c.get("prohibited") and str(o.get("meets", "")).lower() == "no" and listed_as_choice(sub_doc, cite):
        return (checks.Decision(Verdict.unclear, f"{cite.quote[:90]!r} is listed as a choice (an option or a tick box), not "
                                                 "marked as supplied", False), cite, 0.5)
    if c.get("prohibited") and d.verdict == Verdict.deviates and not cite.ocr:
        if _NEGATED_NEARBY.search(cite.quote) or str(o.get("meets", "")).lower() != "no" or listed_as_choice(sub_doc, cite):
            return (checks.Decision(Verdict.unclear, f"{d.why}; the wording needs a person to read it", False), cite, 0.5)
        return d, cite, round(0.95 * MATCH_TRUST.get(cite.match, 0.8), 3)
    partial_hit = False
    if (c.get("kind") == "text" and d.verdict == Verdict.deviates and not cite.ocr
            and not listed_as_choice(sub_doc, cite) and not o.get("negated")
            and not _explicit_text_conflict(c, cite.quote)):
        got_comp = inspect_evidence.compute_text(c, cite.quote)
        if got_comp and got_comp.get("verdict") == "complies":
            d = checks.Decision(Verdict.complies, got_comp["why"], True)
        elif got_comp and got_comp.get("verdict") == "partial" and got_comp.get("missing"):
            found = inspect_evidence.find_terms(sub_doc, c, got_comp["missing"])
            if found is not None:
                extra = "; ".join(f"{x['term']} on p.{x['page']} ({x['line'][:60]!r})" for x in found)
                d = checks.Decision(Verdict.complies, f"{got_comp['why']}; stated elsewhere: {extra}", True)
    if c.get("kind") == "text" and d.verdict == Verdict.deviates and str(o.get("meets", "")).lower() != "yes" and not _explicit_text_conflict(c, cite.quote):
        part = _partial_terms(c, " | ".join(str(v) for v in (o.get("values") or [])) + " | " + cite.quote)
        if part:  # some required words are there, others are not written: that is not the same as contradicting them
            norm_miss = [inspect_evidence.norm(t) for t in part[1]]
            found = inspect_evidence.find_terms(sub_doc, c, norm_miss) if not cite.ocr and not listed_as_choice(sub_doc, cite) and not o.get("negated") else None
            if found is not None:
                extra = "; ".join(f"{x['term']} on p.{x['page']} ({x['line'][:60]!r})" for x in found)
                d = checks.Decision(Verdict.complies, f"evidence states {', '.join(part[0])} and document confirms {extra}", True)
            else:
                d = checks.Decision(Verdict.unclear, f"the evidence shows {', '.join(part[0])} but does not mention "
                                                     f"{', '.join(part[1])}; nothing contradicts it, a person decides", False)
                partial_hit = True
    exact = d.exact
    unit_shown = c.get("kind", "numeric") != "numeric" or checks.unit_in_text(o.get("unit") or c.get("unit"), cite.quote)
    meets = str(o.get("meets", "")).lower()
    values = [v for v in (o.get("values") or []) if v not in (None, "")]
    judged = bool(o.get("quote_only")) or partial_hit or bool(o.get("third_look"))  # capped below the handoff line
    model_judged = False
    need_model_fallback = d.verdict == Verdict.missing or not d.exact or (
        c.get("kind") == "text" and d.verdict == Verdict.deviates and not _explicit_text_conflict(c, cite.quote)
    )
    bound = _upper_bound_within(c, cite.quote) if not values and need_model_fallback and not judged and not cite.ocr else None
    if bound:
        d, exact, need_model_fallback = bound, True, False
    if not values and need_model_fallback and meets in ("yes", "no") and cite.match in ("exact", "normalized", "compact"):
        # Nothing to compare in code (e.g. a derate sentence), but the model read a quote that is really on the
        # page. Its verdict is used, flagged as judgement and capped so a person always confirms it.
        v = Verdict.complies if meets == "yes" else Verdict.deviates
        d, exact, judged, model_judged = checks.Decision(v, f"model judgement on verified quote: {cite.quote!r}", False), False, True, True
    elif c.get("kind") == "text" and d.verdict == Verdict.deviates and meets == "yes" and _grounded(values, cite.quote):
        # the wording differs from the expected terms but the verified quote may still satisfy it
        d = checks.Decision(Verdict.complies, f"model judgement on verified quote: {cite.quote!r}", False)
        exact, judged, model_judged = False, True, True
    if not judged and meets in ("yes", "no") and d.verdict in (Verdict.complies, Verdict.deviates):
        model_says = Verdict.complies if meets == "yes" else Verdict.deviates
        if model_says != d.verdict:  # two independent readings disagree: neither is asserted
            d = checks.Decision(Verdict.unclear, f"model reading ({model_says.value}) and code check ({d.verdict.value}) "
                                                 f"disagree: {d.why}", False)
            exact, judged, model_judged = False, True, True
    if not model_judged and not partial_hit and c.get("kind") == "text" and d.verdict == Verdict.deviates:
        if _has_part_code(cite.quote) and not _explicit_text_conflict(c, cite.quote):
            d = checks.Decision(
                Verdict.unclear,
                d.why + "; submittal identifies a component/part number without confirming all required attributes; engineer or supplier must confirm",
                False,
            )
            exact, judged = False, True
        elif not _explicit_text_conflict(c, cite.quote) and meets == "no" and _states_other_value(c, o, cite.quote):
            # code and model both read 'does not meet' on words that are really on the page: say so, and let a person
            # confirm, because different words are not yet a proven contradiction
            d = checks.Decision(Verdict.deviates, LIKELY + d.why, False)
            exact, judged = False, True
        elif not _explicit_text_conflict(c, cite.quote):
            # a quote that lacks the expected words is not the same as a quote that states something different
            d = checks.Decision(
                Verdict.unclear,
                d.why + ("; the quote omits expected words and the model flagged a possible mismatch, but no explicit contradiction was verified; engineer must confirm"
                         if meets == "no" else "; the expected words are missing from the quote but nothing contradicts the requirement"),
                False,
            )
            exact, judged = False, True
    conf = (0.95 if exact else 0.74) * MATCH_TRUST.get(cite.match, 0.8)
    if o.get("third_look"):
        d = checks.Decision(d.verdict, d.why + "; found on a targeted re-read of the pages that mention it, confirm", d.exact)
    if judged:
        conf = min(conf, JUDGEMENT_CAP)
    if not unit_shown and d.verdict in (Verdict.complies, Verdict.deviates):
        unit_confirmed = None
        if not cite.ocr and not listed_as_choice(sub_doc, cite):
            hd = inspect_evidence.unit_from_heading(sub_doc, c, cite.quote, cite.page)
            if hd:
                unit_confirmed = f"unit {o.get('unit') or c.get('unit')} shown in table heading {hd['line'][:60]!r}"
            elif d.verdict == Verdict.complies and len(values) == 1:
                try:
                    st = inspect_evidence.unit_stated_elsewhere(sub_doc, c, float(values[0]))
                except (TypeError, ValueError):
                    st = None
                if st:
                    unit_confirmed = f"unit {o.get('unit') or c.get('unit')} confirmed elsewhere as {st['line'][:60]!r}"
        if unit_confirmed:
            conf = min(conf, 0.82)
            d = checks.Decision(d.verdict, f"{d.why}; {unit_confirmed}", d.exact)
        else:
            # a number whose unit is not written in its own quote may belong to a different row or column
            conf = min(conf, JUDGEMENT_CAP)
            d = checks.Decision(d.verdict, d.why + f"; unit {o.get('unit') or c.get('unit')} is not shown in the quote, confirm", d.exact)
    if d.verdict in (Verdict.complies, Verdict.deviates) and not reads_as_one(sub_doc, cite):
        if d.verdict == Verdict.deviates:
            # seen: a motor-starting label picked up the battery's cranking amps from the next column, and a product
            # that complies was rejected. Evidence like that is not strong enough to reject on.
            d = checks.Decision(Verdict.unclear, f"{d.why}; but the quoted words and numbers may come from different "
                                                 f"columns of page {cite.page}, so this is not enough to reject", False)
            conf = min(conf, 0.5)
        elif cite.match == "segments":  # a stitched quote never passes on its own
            conf = min(conf, JUDGEMENT_CAP)
            d = checks.Decision(d.verdict, d.why + "; the quote was shortened, confirm on the page", d.exact)
    if d.verdict == Verdict.missing:
        # seen: 'temperatures up to 50 C' quoted with no value to compare, reported as "not stated". A passage that is
        # on the page and was offered as the evidence cannot support a claim that the document says nothing.
        d = checks.Decision(Verdict.unclear, f"the submittal has a passage about it ({cite.quote[:90]!r}) but no value "
                                             f"that can be compared", False)
        conf = min(conf, 0.5)
    if d.verdict == Verdict.complies and listed_as_choice(sub_doc, cite):
        d = checks.Decision(Verdict.unclear, f"{d.why}; but this is listed as a choice (a tick box or a list of what is "
                                             f"available), not marked as supplied", False)
        conf = min(conf, 0.5)
    if d.verdict == Verdict.complies and not cite.ocr and c.get("kind", "numeric") == "numeric":
        opt = inspect_evidence.option_state(
            sub_doc, c, inspect_evidence._tokens_for(c, {"cite": cite.model_dump(mode="json"), "why": d.why})
        )
        if opt and opt["state"] in ("unselected", "listed", "ambiguous"):
            msg = {"unselected": "not marked", "listed": "available, with no mark of what is supplied",
                   "ambiguous": "marked twice with different values"}[opt["state"]]
            d = checks.Decision(Verdict.unclear, f"{d.why}; but the document offers it as an option that is {msg} "
                                                 f"(p{opt['page']}: {opt['line']!r})", False)
            conf = min(conf, 0.5)
    if not cite.ocr and c.get("kind", "numeric") == "numeric" and d.verdict in (Verdict.complies, Verdict.deviates):
        conflict = _conflicting_doc_numeric(sub_doc, c, d.verdict)
        if conflict:
            _, conflict_why = conflict
            d = checks.Decision(Verdict.unclear, conflict_why, False)
            conf = min(conf, 0.5)
    if d.verdict == Verdict.complies and c.get("kind") == "text":
        optional = next((t for t in checks.terms_of(c)[0] if only_if_selected(sub_doc, str(t))), None)
        if optional:
            d = checks.Decision(Verdict.unclear, f"{d.why}; but the document lists {str(optional)!r} only under a heading "
                                                 "marked '(If Selected)'; confirm that it is selected", False)
            conf = min(conf, 0.5)
    if d.verdict == Verdict.complies:
        gap = _unshown(c, cite.quote)
        if gap:
            d = checks.Decision(Verdict.unclear, f"{d.why}; but {gap}; a person must confirm", False)
            conf = min(conf, 0.5)
    if cite.ocr:
        # vision OCR can misread digits and model numbers (seen: KD1000 read as KD2000), so evidence from
        # a scanned page is a candidate for a person to confirm, never an automatic pass or fail
        conf = min(conf, OCR_CAP)
        d = checks.Decision(d.verdict, d.why + f"; read from scanned page {cite.page} by OCR, confirm against the scan",
                            d.exact)
    if d.verdict in (Verdict.complies, Verdict.deviates) and _unselected_family_catalog(sub_doc):
        d = checks.Decision(Verdict.unclear, d.why + "; this document describes a product family and optional features "
                            "without a selected model; obtain the project's configured offer", False)
        conf = min(conf, 0.5)
    return d, cite, conf


def _combine(parts: list[tuple]) -> tuple[Verdict, str, float]:
    verdicts = [d.verdict for d, _, _ in parts]
    conf = min(c for _, _, c in parts)
    why = "; ".join(dict.fromkeys(f"{d.why}" for d, _, _ in parts if d.why))
    if Verdict.deviates in verdicts:
        dev_conf = max(c for (d, _, c) in parts if d.verdict == Verdict.deviates)
        return Verdict.deviates, why, dev_conf
    if Verdict.unclear in verdicts:
        return Verdict.unclear, why, conf
    if all(v == Verdict.missing for v in verdicts):
        return Verdict.missing, why, conf
    if Verdict.missing in verdicts:
        return Verdict.unclear, "only partly stated: " + why, min(conf, 0.6)
    return Verdict.complies, why, conf



RESULT_CACHE = Path(__file__).resolve().parents[1] / ".cache" / "check_results"
_CODE_FILES = ("submittal.py", "checks.py", "verify.py", "retrieve.py", "spec.py", "applies.py", "docs.py", "office.py", "layout.py", "ocr.py",
               "schema.py")


def code_fingerprint() -> str:
    """A hash of the code that decides a check, so a saved check is never reused after that code has changed.
    Line endings are ignored (a Windows download converts them)."""
    h = hashlib.sha256()
    for name in _CODE_FILES:
        h.update(name.encode() + (Path(__file__).with_name(name)).read_bytes().replace(bytes([13, 10]), bytes([10])))
    return h.hexdigest()[:16]


def _result_file(spec_doc: docs.Document, sub_doc: docs.Document, row: dict, checklist, only, llm: LLM) -> Path:
    key = json.dumps([spec_doc.sha256, sub_doc.sha256, row, checklist, sorted(only or []), llm.provider, llm.model,
                      os.getenv("AMBER_TARGETED_READ", "off"), os.getenv("AMBER_OCR", "cached"), os.getenv("AMBER_READING", "plain"), code_fingerprint()],
                     sort_keys=True, ensure_ascii=False, default=str)
    return RESULT_CACHE / (hashlib.sha256(key.encode()).hexdigest()[:24] + ".json")


def decide_all(reqs: list[dict], offers: dict[str, dict], sub_doc: docs.Document) -> tuple[list[Finding], list[dict]]:
    """Turn what the model read (offers) into one finding per requirement. All decisions are made here, in code, so
    a saved run can be replayed through it without a model (scripts/replay_decisions.py)."""
    findings, rows = [], []
    for r in reqs:
        rid = r["req_id"]
        spec_cite = Citation(**r["spec_citation"]) if r.get("spec_citation") else None
        parts = [_decide_condition({**c, "_spec_quote": spec_cite.quote if spec_cite else "",
                                    "_requirement": r.get("requirement", "")},
                                   offers.get(c["cid"]), sub_doc) for c in r["conditions"]]
        if not parts:
            fallback = _selected_configuration_fallback(
                {"kind": "text", "requirement": r.get("requirement", ""),
                 "_spec_quote": spec_cite.quote if spec_cite else ""}, sub_doc)
            if fallback:
                parts = [fallback]
                verdict, why, conf = _combine(parts)
            else:
                verdict, why, conf = Verdict.unclear, r.get("error") or "requirement could not be turned into a checkable condition", \
                    0.0 if r.get("error") else 0.3
        else:
            verdict, why, conf = _combine(parts)
        if verdict == Verdict.deviates and spec_cite and "or equal" in spec_cite.quote.lower() and any(
                c.get("kind") == "text" for c in r["conditions"]):
            conf = min(conf, JUDGEMENT_CAP)
            why += "; the specification permits an equal: engineer must assess equivalence"
        if verdict == Verdict.complies:
            shown = " ".join(cite.quote for _, cite, _ in parts if cite).lower()
            extra = [p for p in r.get("also_asks") or [] if not any(w[:6] in shown for w in re.findall(r"[a-z]{4,}", p.lower()) if w not in _LITTLE)]
            if extra:
                conf = min(conf, JUDGEMENT_CAP)
                why += f"; the clause also asks for {', '.join(repr(x) for x in extra[:3])}, which the quoted words do not show"
            n = how_many(spec_cite.quote if spec_cite else "", r["conditions"])
            if n and not re.search(rf"(?<![\d.]){n}(?![\d.%])|\b{next(w for w, k in checks._WORD_NUMBERS.items() if k == n)}\b", shown):
                conf = min(conf, JUDGEMENT_CAP)
                why += f"; the clause asks for {n} of them, which the quoted words do not show"
            if r.get("per_each"):
                conf = min(conf, JUDGEMENT_CAP)
                why += "; the clause asks for a number of them, which the quoted words do not show"
        if r.get("if_indicated") and verdict in (Verdict.complies, Verdict.deviates):
            conf = min(conf, JUDGEMENT_CAP)
            why += "; the clause applies only where the project documents say so: a person confirms that it applies here"
        if r.get("dropped_conditions"):
            why += "; left out: " + ", ".join(f"{x['attribute']} ({x['why']})" for x in r["dropped_conditions"])
        if spec_cite is None:
            conf, why = min(conf, 0.5), why + "; spec quote not verified"
        if any(c.get("source") == "schedule" and not c.get("schedule_citation") for c in r["conditions"]):
            verdict, conf = Verdict.unclear, min(conf, 0.4)
            why += "; scheduled requirement has no verified schedule value"
        cites = [spec_cite] if spec_cite else []
        cites += [Citation(**c["schedule_citation"]) for c in r["conditions"] if c.get("schedule_citation")]
        cites += [cite for _, cite, _ in parts if cite]
        if not cites[1:] and verdict == Verdict.unclear:
            # an open item with nothing to look at is half a hand-off: show the line that comes nearest
            near = next((n for c, (d, cite, _) in zip(r["conditions"], parts) if cite is None and d.why.startswith(MENTIONED)
                         for n in [_nearest_line(sub_doc, {**c, "requirement": r.get("requirement"), "_spec_quote": spec_cite.quote if spec_cite else ""})] if n), None)
            if near:
                cites.append(near)
                why += "; the nearest line is shown, it is not an answer"
        detail = [{"cid": c["cid"], "attribute": c.get("attribute"), "condition": checks._describe(c),
                   "verdict": d.verdict.value, "why": d.why,
                   "offered": {k: (offers.get(c["cid"]) or {}).get(k) for k in ("values", "unit", "selected", "quote", "page", "meets")}}
                  for c, (d, _, _) in zip(r["conditions"], parts)]
        likely = verdict == Verdict.deviates and conf < 0.70
        if not likely:
            why = why.replace(LIKELY, "")
        unread_reference = next((n for n in sub_doc.scanned_pages
                                 if any(re.search(rf"\b(?:page|p\.)\s*{n}\b", cite.quote, re.I)
                                        for cite in cites[1:])), None)
        if "product family and optional features" in why:
            action = "Supplier: provide the selected model, option schedule, and project submittal before approval"
        elif (parts and any("not checked (model unavailable" in d.why for d, _, _ in parts)) or (not parts and "model unavailable" in str(r.get("error") or "")):
            action = "Reviewer: run this review again when the model is available; nothing was decided here"
        elif not parts:
            action = "Engineer: turn this cited clause into a checkable requirement and review the supplier document"
        elif verdict == Verdict.unclear and unread_reference is not None and not any(cite for _, cite, _ in parts):
            action = f"Reviewer: inspect unread scanned page {unread_reference} before asking the supplier for evidence"
        elif "selected option is not marked" in why or "listed as a choice" in why:
            action = "Supplier: identify the exact option supplied for this project"
        elif verdict == Verdict.unclear and parts and all(d.verdict == Verdict.complies or d.why.startswith((MENTIONED, "not stated in the submittal"))
                                                          for d, _, _ in parts):
            action = "Supplier: state this value or feature (the question is in the draft message); glance at the nearest line first"
        elif verdict == Verdict.missing:
            action = "Supplier: provide the missing specification evidence or confirm the omission"
        elif "no verified schedule value" in why:
            action = "Reviewer: provide the equipment schedule value and rerun this requirement"
        elif verdict == Verdict.deviates and conf < 0.70 and LIKELY in why:
            action = "Engineer: confirm the likely deviation, then ask the supplier for a compliant alternative"
        elif verdict == Verdict.deviates:
            if "permits an equal" in why or "equivalence" in why:
                action = "Engineer: assess equivalence of the proposed alternative or reject for non-compliance"
            else:
                action = "Supplier / Engineer: resolve deviation by providing a compliant alternative or formal deviation request before approval"
        elif verdict == Verdict.unclear or conf < 0.70:
            action = "Engineer: compare the cited words and resolve this requirement before approval"
        else:
            action = "No action needed for this requirement"
        findings.append(Finding(id=f"F-{rid}", claim=r.get("requirement", ""), status=verdict, confidence=round(conf, 3),
                                citations=cites, why=why, data={"req_id": rid, "locator": r.get("locator"),
                                                              "conditions": detail, "next_action": action,
                                                              **({"likely_deviation": True} if likely else {})}))
        rows.append({"req_id": rid, "locator": r.get("locator"), "requirement": r.get("requirement"),
                     "verdict": verdict.value, "confidence": round(conf, 3)})
    return findings, rows


def check_submittal(spec_path: str, submittal_path: str, tag: str, schedule_path: str | None,
                    checklist: list[dict] | None = None, llm: LLM | None = None, ocr: bool = True,
                    only: list[str] | None = None, commitment: bool = False,
                    project_row: dict | None = None) -> ToolResult:
    """only: check just these requirement ids (product discovery screens a few key ratings this way).
    commitment: the document is the supplier's own bid or reply, read for what it commits to; a row under an
    'Options', 'Alternates' or 'Exclusions' heading is then not counted as supplied."""
    t0 = time.time()
    llm = llm or LLM()
    reader = None
    if ocr:  # default: cached scan text only, no model calls; AMBER_OCR=gemini|groq|ollama to read new scans; off: none
        from .ocr import reader_from_env
        reader = reader_from_env(meter=llm.meter)
    spec_doc, sub_doc = docs.load(spec_path, ocr=reader), docs.load(submittal_path, ocr=reader)
    sub_doc.commitment = commitment
    schedule_id = docs.doc_id_for(schedule_path) if schedule_path else ""
    row = load_schedule(schedule_path, tag) if schedule_path else {"tag": tag, **(project_row or {})}

    use_cache = os.getenv("AMBER_RESULT_CACHE", "on").lower() != "off"
    cache_file = _result_file(spec_doc, sub_doc, row, checklist, (only or []) + (["<commitment>"] if commitment else []), llm) if use_cache else None
    if cache_file is not None and cache_file.exists():
        try:  # nothing this check depends on has changed since it was made: reuse it, and say so
            saved = json.loads(cache_file.read_text(encoding="utf-8"))
            res = ToolResult.model_validate(saved["result"])
            res.result["reused_saved_check"] = saved["saved"]
            return res
        except (ValueError, KeyError, OSError):
            pass  # an unreadable cache file is simply ignored
    steps_before = len(llm.meter.steps)

    reqs = structure_requirements(llm, spec_doc, row, schedule_id, checklist)
    if only:
        reqs = [r for r in reqs if r["req_id"] in set(only)]
    offers = extract_offers(llm, sub_doc, reqs)
    _flag_shared_evidence(reqs, offers)

    findings, rows = decide_all(reqs, offers, sub_doc)
    clauses, scope = _review_clauses(spec_doc)
    other_size = []
    if not checklist:
        for x in applies.split(clauses, row)[1]:
            cite = verify(spec_doc, " ".join(x["clause"].split()[:14]), x["page"], x["locator"])
            sc = _schedule_citation({"schedule_field": x["field"], "value": x["value"]}, row, schedule_id) if schedule_id else None
            other_size.append({"locator": x["locator"], "clause": x["clause"], "why": x["why"],
                               "citations": [c.model_dump(mode="json") for c in (cite, sc) if c]})
    if not reqs:
        opening = " ".join(spec_doc.pages[0].text.split()[:12]) if spec_doc.pages else ""
        cite = verify(spec_doc, opening, 1) if opening else None
        findings.append(Finding(id="F-coverage", claim="No checkable requirements were found in the spec",
                                status=Verdict.unclear, confidence=0.0,
                                citations=[cite] if cite else [],
                                why="Engineer: inspect the uploaded spec and identify the product requirements",
                                data={"next_action": "Engineer: identify the requirements before using this review"}))

    counts = {v.value: sum(1 for f in findings if f.status == v) for v in Verdict}
    incomplete = [r["req_id"] for r in reqs if not r.get("conditions") or r.get("error")]
    res = ToolResult(tool="check_submittal", findings=findings,
                     result={"tag": tag, "spec": spec_doc.doc_id, "submittal": sub_doc.doc_id, "summary": counts,
                             "likely_deviations": sum(1 for f in findings if f.data.get("likely_deviation")),
                             "overall": "reject" if any(f.status == Verdict.deviates and not f.data.get("likely_deviation") for f in findings) else
                                        ("review" if counts["deviates"] or counts["unclear"] or counts["missing"] or incomplete or not reqs
                                         else "approve"),
                             "coverage": {"parsed_product_clauses": len(clauses),
                                          "dispositions": len(reqs), "not_checkable": incomplete,
                                          "for_another_size": other_size,
                                          "scope": "checklist" if checklist else scope},
                             "rows": rows, "unread_scanned_pages": sub_doc.scanned_pages,
                             "provider_switches": list(llm.switched)},
                     run=RunInfo(models=llm.meter.models(), latency_ms=int((time.time() - t0) * 1000),
                                 steps=list(llm.meter.steps)))
    res = res.finalize()
    res.result["triage"] = {
        "agent_decided": sum(1 for f in res.findings if not f.needs_human),
        "supplier_action": sum(
            1 for f in res.findings
            if f.needs_human and str((f.data or {}).get("next_action") or "").startswith("Supplier")
        ),
        "engineer_review": sum(
            1 for f in res.findings
            if f.needs_human and not str((f.data or {}).get("next_action") or "").startswith("Supplier")
        ),
    }
    # keep a clean check (no failed model call, no switch of provider) so the same check is not paid for twice
    if cache_file is not None and not llm.switched and all(st.get("ok", True) for st in llm.meter.steps[steps_before:]):
        try:
            RESULT_CACHE.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps({"saved": time.strftime("%Y-%m-%d %H:%M"), "result": res.model_dump(mode="json")}),
                                  encoding="utf-8")
        except OSError:
            pass
    return res
