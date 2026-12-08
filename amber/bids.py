"""level_bids: line up bids that each cover something different, on one common scope.

Pipeline (model reads, code does every number):
  1. bid form   scope items (S1..Sn), quantity, and the owner's leveling allowances, each with a verified quote
  2. each bid   base price, a status for every scope item (included / excluded / qualified / silent /
                alternate), alternates, terms, lead time - each with a verified quote from that bid
  3. silence    'silent' is double-checked in code: if the bid text does mention the item's key words,
                the cell becomes 'unclear' for a person instead of a confident gap
  4. level      adjusted total = base + allowance (or the bidder's own alternate price) for each gap
  5. award      ranked; an award is recommended only when it is safe to; otherwise the options are
                laid out (cheapest, fastest, deltas) and the decision goes to a person
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path

from . import docs
from .llm import LLM, LLMError, unavailable
from .schema import Citation, Finding, RunInfo, ToolResult, Verdict
from .verify import MATCH_TRUST, normalize, verify

GAP = {"excluded", "qualified", "silent"}

FORM_SYSTEM = """You read a construction bid form (invitation to bid) and extract its structure.
Rules: copy quotes word for word from the text (5-25 words). Never invent items or amounts.
Reply with JSON: {"package": "...", "quantity": <number of units being bought>, "quantity_quote": "exact words stating that count or null", "unit_name": "set|unit|...",
 "need_date": "YYYY-MM-DD or null",
 "scope": [{"id": "S1", "item": "...", "quote": "..."}],
 "allowances": [{"scope_id": "S2", "amount": 38000, "basis": "per_unit|lump_sum", "quote": "..."}]}"""

BID_SYSTEM = """You read one supplier's bid and report, for every scope item of the bid form, what the bid says.
Status for each scope item:
- included: the bid clearly includes it as required
- excluded: the bid says it is not included / by others
- qualified: the bid offers it but short of the requirement (smaller, shorter, different type, fewer hours/years)
- alternate: the bid prices it as an option/alternate that is NOT in the base total
- silent: the bid does not mention it at all
How to decide:
- "included" only if the bid's words meet EVERY part of the scope item (type, size, rating, duration, hours,
  years). A different type or a smaller amount is "qualified", e.g. "NEMA 1 enclosure" against "NEMA 3R enclosure",
  "standard 1-year warranty" against "3 years", "6 hours of training" against "8 hours".
- If an item is left out of the base price but priced anywhere in the bid as an option/alternate/add, the status
  is "alternate" (even if the exclusions list also mentions it), with that price.
- "excluded" is for items the bid says are not provided / by others, with no price offered.
Rules:
- "quote": copy 4-40 words EXACTLY from the Bid text (NEVER copy words from Scope items) that support the status (omit only for silent). When one sentence covers multiple scope items (e.g. "The base total includes A, B, and C"), use "..." to join the commitment phrase with that item's exact words in the bid, e.g. "The base total includes ... five-year transformer warranty".
- For alternate: give "alt_amount" and "alt_basis" ("per_unit" or "total") as written in the bid.
- "base_total": the bid's total base price (number) with its quote.
- If no base total is explicitly quoted, return null for base_total and base_quote. Never use zero for a missing price.
- "offered_product": manufacturer and model exactly as written in the bid.
- "lead_time": {"min_weeks", "max_weeks", "basis": "after_order|after_submittal_approval|unknown", "quote"}.
- "terms": short notes on validity, escalation, tariffs, surcharges, budget/non-firm pricing, each with a quote.
Reply with JSON: {"bidder": "...", "offered_product": "...", "product_quote": "...", "base_total": null, "base_quote": null, "currency": "USD|INR|EUR|GBP|...",
 "items": [{"scope_id": "S1", "status": "...", "quote": "...", "alt_amount": null, "alt_basis": null, "note": "..."}],
 "lead_time": {...}, "terms": [{"note": "...", "quote": "...", "risk": "none|unquantified_cost|short_validity|not_firm"}]}"""

CHECK_SYSTEM = """You check claims that a bid includes a scope item. For each pair, look ONLY at the quote.
Answer "no" ONLY if the quote states something that CONTRADICTS the scope item: a different type or kind
(e.g. "open skid" vs "walk-in enclosure"), or a smaller number, size, duration or rating than required.
A quote that is merely shorter or less detailed than the scope item is "yes".
For "no", name the contradicting part in a few words.
Reply with JSON: {"checks": [{"scope_id": "...", "answer": "yes|no", "missing": "..."}]}"""

STOP = {"the", "and", "for", "per", "with", "one", "set", "sets", "each", "by", "of", "to", "a", "in", "on", "at", "or"}


def _num(v) -> float | None:
    if isinstance(v, (int, float)):
        return float(v)
    raw = str(v or "").strip().lower()
    m = re.search(r"[-+]?\d[\d.,\s]*", raw)
    if not m:
        return None
    token = m.group(0).replace(" ", "").rstrip(".,")
    multiplier = 100_000 if re.search(r"\b(?:lakh|lakhs|lac|lacs)\b", raw) else 10_000_000 if re.search(r"\b(?:crore|crores)\b", raw) else 1
    if multiplier == 1 and re.fullmatch(r"[-+]?\d{1,3}\.\d{3}", token):
        return None  # one separator could mean either a decimal or a thousands group
    if "." in token and "," in token:
        token = token.replace(".", "").replace(",", ".") if token.rfind(",") > token.rfind(".") else token.replace(",", "")
    elif "," in token:
        parts = token.split(",")
        token = token.replace(",", "") if len(parts[-1]) == 3 and all(p.isdigit() for p in parts) else token.replace(",", ".")
    elif token.count(".") > 1:
        parts = token.split(".")
        token = "".join(parts) if all(len(p) == 3 for p in parts[1:]) else "".join(parts[:-1]) + "." + parts[-1]
    try:
        return float(token) * multiplier
    except ValueError:
        return None


_CURRENCY_RE = re.compile(r"(?:₹|rs\.?|inr|rupees?)|(?:€|eur)|(?:£|gbp)|(?:\$|usd)|(?:¥|jpy)", re.I)
_CURRENCY_CODES = {"₹": "INR", "rs": "INR", "rs.": "INR", "inr": "INR", "rupee": "INR", "rupees": "INR",
                   "€": "EUR", "eur": "EUR", "£": "GBP", "gbp": "GBP", "$": "USD", "usd": "USD", "¥": "JPY", "jpy": "JPY"}


def _currency(v: str | None) -> str:
    m = _CURRENCY_RE.search(str(v or ""))
    return _CURRENCY_CODES.get(m.group(0).lower().rstrip("."), "USD") if m else "USD"


_PRICE_AMOUNT = re.compile(
    r"(?<![\w.])(?:[$€£₹]|\b(?:USD|EUR|GBP|INR|Rs\.?)\s*)?\s*"
    r"\d[\d.,]*(?:\s*(?:lakh|crore))?(?:\s*(?:USD|EUR|GBP|INR))?", re.I)
_NONBASE_BEFORE = re.compile(r"\b(?:bond|fees?|allowance|freight|add(?:ed|ition|itional|s)?|add-on|"
                             r"option(?:al)?|deduction|discount|surcharge|mobilisation|mobilization)\b"
                             r"(?:\s+(?:of|for))?\s*[:=]?\s*$", re.I)
_NONBASE_AFTER = re.compile(r"^\s*(?:bond|fees?|allowance|freight|add-on|surcharge|"
                            r"mobilisation|mobilization)\b", re.I)
_PRICE_CONTEXT = re.compile(r"\b(?:price|pricing|lump\s+sum|total\s+base\s+bid|base\s+total)\b|"
                            r"\b(?:base\s+bid|total)\s*[:=]", re.I)
_CURRENCY_AMOUNT = re.compile(r"[$€£₹]|\b(?:USD|EUR|GBP|INR|Rs\.?|lakh|crore)\b", re.I)
_TECHNICAL_UNIT = re.compile(r"^\s*(?:kW|kVA|kVAr|V|Hz|hp|psi|psig|gpm|acfm|cfm|weeks?|days?)\b", re.I)
_ALLOWANCE_TABLE_ROW = re.compile(
    r"^\s*(S\d+)\s+(.+?)\s+((?:[$€£₹]|USD|EUR|GBP|INR)?\s*\d[\d,.]*(?:\s*(?:lakh|crore))?)"
    r"\s+(per\s+(?:unit|set)|each|lump\s+sum|total)\s*$", re.I)


def _quoted_model_base(quote: str, base: float | None) -> float | None:
    """Corroborate the model's number without confusing nearby extras for the base bid."""
    if base is None:
        return None
    for amount in _PRICE_AMOUNT.finditer(quote):
        value = _num(amount.group())
        if value is None or abs(value - base) > 0.001:
            continue
        before = quote[:amount.start()]
        # A preceding sentence or semicolon can discuss another sum (a bond, for example).
        before = re.split(r"(?:[.!?]\s+|;)\s*", before)[-1]
        after = quote[amount.end():].split(";", 1)[0]
        after = re.split(r"[.!?]\s+", after, maxsplit=1)[0]
        if _TECHNICAL_UNIT.match(after) or not (_CURRENCY_AMOUNT.search(amount.group()) or _PRICE_CONTEXT.search(before)):
            continue
        if not _CURRENCY_AMOUNT.search(amount.group()) and re.search(r"\bvalid(?:ity)?\b", before, re.I):
            continue
        if _NONBASE_BEFORE.search(before) and not re.search(r"\bprice\b[^.;]*\bincluding\s+freight\s*:\s*$", before, re.I):
            continue
        if _NONBASE_AFTER.match(after) and not amount.group().rstrip().endswith(","):
            continue
        return base
    return None


def _keywords(item: str) -> list[str]:
    words = [w for w in re.findall(r"[a-z0-9]+", item.lower()) if w not in STOP and len(w) > 3]
    return words[:4]


def read_form(llm: LLM, form: docs.Document) -> dict:
    f = llm.json(FORM_SYSTEM, form.text()[:14000], max_tokens=2500, purpose=f"read bid form {form.doc_id}")
    scope = {s.get("id"): s for s in f.get("scope", []) if isinstance(s, dict) and s.get("id")}
    allowances = {a.get("scope_id"): a for a in f.get("allowances", []) if isinstance(a, dict) and a.get("scope_id")}
    # An explicitly numbered bid-form row is an authoritative scope item. A
    # model may omit rows even when their IDs and allowances are printed plainly.
    for page in form.pages:
        for line in page.text.splitlines():
            m = re.match(r"^\s*(S\d+)\s*[-:.]\s*(.+?)\s*$", line, re.I)
            if not m:
                continue
            sid, wording = m.group(1).upper(), m.group(2).strip()
            item = re.split(r"\s*\(Owner leveling allowance\s*:", wording, maxsplit=1, flags=re.I)[0].strip()
            if not item:
                continue
            scope[sid] = {"id": sid, "item": item, "quote": line.strip()}
            a = re.search(r"Owner leveling allowance\s*:\s*\$\s*([\d,]+(?:\.\d+)?)\s*(per\s+unit|per\s+set|each|lump\s+sum|total)?", wording, re.I)
            if a:
                allowances[sid] = {"scope_id": sid, "amount": _num(a.group(1)),
                                   "basis": _basis(a.group(2), line), "quote": line.strip()}
    # A tabular scope list separates the ID from its wording with spaces only
    # ("S1   Generator sets ...   2.1"). Add the rows a model left out; rows it
    # returned are kept. Reading stops at the allowance table, whose rows reuse the IDs.
    for page in form.pages:
        for line in page.text.splitlines():
            if re.search(r"\b(?:owner'?s?|leveling)\b.*\ballowances?\b", line, re.I):
                break
            m = re.match(r"^\s*(S\d+)\s{2,}(\S.*?)\s*$", line, re.I)
            if not m or m.group(1).upper() in scope:
                continue
            item = re.split(r"\s{3,}", m.group(2))[0].strip()
            if item and verify(form, line.strip(), page.number):
                scope[m.group(1).upper()] = {"id": m.group(1).upper(), "item": item, "quote": line.strip()}
    # In a tabular form the column header, rather than each row, identifies
    # these as owner allowances. Recover the complete row so the scope ID,
    # amount and basis are verified together instead of trusting a clipped
    # model quote such as "38,000 per set".
    for page in form.pages:
        in_allowances = False
        header = None
        for line in page.text.splitlines():
            if re.search(r"\bowner'?s?\s+leveling\s+allowances\b", line, re.I):
                in_allowances = True
            if not in_allowances:
                continue
            if re.match(r"^\s*\d+\.\s+", line) and not re.search(r"leveling\s+allowances", line, re.I):
                in_allowances = False
                header = None
                continue
            if re.search(r"\bAllowance used for leveling\b", line, re.I) and re.search(r"\bAmount\b", line, re.I):
                header = verify(form, line.strip(), page.number)
                continue
            if header is None:
                continue
            row = _ALLOWANCE_TABLE_ROW.match(line)
            if row is None:
                continue
            cite = verify(form, line.strip(), page.number)
            if cite is None:
                continue
            sid, amount, basis = row.group(1).upper(), _num(row.group(3)), row.group(4)
            if amount is not None:
                allowances[sid] = {"scope_id": sid, "amount": amount, "basis": _basis(basis),
                                   "quote": line.strip(), "table_header": header.model_dump()}
    f["scope"] = list(scope.values())
    f["allowances"] = list(allowances.values())
    explicit_counts = set()
    scoped_counts = set()
    f["scope_quantities"] = {}
    per_unit_scope = {str(a.get("scope_id") or "").upper() for a in f["allowances"]
                      if _basis(a.get("basis"), a.get("quote")) == "per_unit"}
    f["quantity_conflict_citations"] = []
    f["alternates_policy"] = "unspecified"
    f["alternates_policy_citation"] = None
    for page in form.pages:
        for line in page.text.splitlines():
            if re.match(r"^\s*(?:package\s+)?(?:quantity|qty)\s*[:=]", line, re.I):
                count = _quantity_in_quote(line)
                if count is not None:
                    explicit_counts.add(count)
                    citation = verify(form, line.strip(), page.number)
                    if citation:
                        f["quantity_conflict_citations"].append(citation.model_dump())
            scoped = re.match(r"^\s*(S\d+)\s*[-:.]?\s*.*?\b(?:quantity|qty)\s*[:=]", line, re.I)
            if scoped:
                count = _quantity_in_quote(line)
                if count is not None:
                    citation = verify(form, line.strip(), page.number)
                    f["scope_quantities"].setdefault(scoped.group(1).upper(), []).append(
                        {"quantity": count, "citation": citation.model_dump() if citation else None})
                    if scoped.group(1).upper() not in per_unit_scope:
                        continue
                    scoped_counts.add(count)
                    if citation:
                        f["quantity_conflict_citations"].append(citation.model_dump())
            if re.search(r"\b(?:alternates? (?:are |is )?not permitted|no alternates? (?:are )?permitted)\b", line, re.I):
                f["alternates_policy"] = "prohibited"
                citation = verify(form, line.strip(), page.number)
                f["alternates_policy_citation"] = citation.model_dump() if citation else None
    qty = _num(f.get("quantity"))
    f["quantity_citation"] = None
    if qty is not None and qty > 0:
        candidate = verify(form, f.get("quantity_quote") or "") if f.get("quantity_quote") else None
        if candidate and _quantity_in_quote(candidate.quote) == qty:
            f["quantity_citation"] = candidate.model_dump()
        else:
            for page in form.pages:
                for line in page.text.splitlines():
                    if _quantity_in_quote(line) == qty:
                        citation = verify(form, line.strip(), page.number)
                        if citation:
                            f["quantity_citation"] = citation.model_dump()
                            break
                if f["quantity_citation"]:
                    break
    f["quantity_conflict"] = (len(explicit_counts) > 1 or len(scoped_counts) > 1 or
                              (qty is not None and any(count != qty for count in scoped_counts)))
    if f["quantity_conflict"]:
        if f["quantity_citation"] and f["quantity_citation"] not in f["quantity_conflict_citations"]:
            f["quantity_conflict_citations"].insert(0, f["quantity_citation"])
        f["quantity_citation"] = None
    for s in f["scope"]:
        c = verify(form, s.get("quote", ""))
        s["citation"] = c.model_dump() if c else None
    for a in f["allowances"]:
        c = verify(form, a.get("quote", ""))
        a["citation"] = c.model_dump() if c else None
        a["amount"] = _num(a.get("amount"))
        a["basis"] = _basis(a.get("basis"), a.get("quote"))
    return f


def _basis(basis, quote="") -> str:
    """'per set', 'per unit', 'each', 'per_unit' -> per_unit; 'lump sum', 'LS', 'total' -> lump_sum."""
    s = f"{basis or ''} {quote or ''}".lower()
    if re.search(r"lump|\bls\b|total|per (job|project|package)", s):
        return "lump_sum"
    if re.search(r"per[ _]?(unit|set|each|generator|machine|piece)|\beach\b|/ ?(set|unit|ea)\b|\bea\b", s):
        return "per_unit"
    return "lump_sum"


_COUNT_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10}


def _quantity_in_quote(quote: str) -> float | None:
    text = re.sub(r"^\s*S\d+\s*[-:.]\s*", "", quote.strip(), flags=re.I)
    match = re.search(r"\b(?:quantity|qty)\s*[:=]\s*(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b|"
                      r"\b(?:furnish|provide|supply)\s+(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\b|"
                      r"^(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+", text, re.I)
    if not match:
        return None
    count = next(group for group in match.groups() if group)
    return float(_COUNT_WORDS.get(count.lower(), count))


def _verified_quantity(form: dict) -> float | None:
    qty = _num(form.get("quantity"))
    quote = (form.get("quantity_citation") or {}).get("quote", "")
    return qty if qty is not None and qty > 0 and _quantity_in_quote(quote) == qty else None


def _verified_allowance(a: dict | None) -> bool:
    """Match the scope, amount and basis to the verified bid-form quote."""
    if not a or not isinstance(a.get("citation"), dict):
        return False
    quote = a["citation"].get("quote", "")
    scope_id = str(a.get("scope_id") or "").upper()
    ids = {sid.upper() for sid in re.findall(r"\bS\d+\b", quote, re.I)}
    amount = _num(a.get("amount"))
    header = a.get("table_header")
    table_row = (isinstance(header, dict) and header.get("doc_id") == a["citation"].get("doc_id")
                 and header.get("page") == a["citation"].get("page")
                 and re.search(r"\bAllowance used for leveling\b", header.get("quote", ""), re.I)
                 and re.search(r"\bAmount\b", header.get("quote", ""), re.I))
    if not quote or ids != {scope_id} or amount is None or not (re.search(r"\ballowance\b", quote, re.I) or table_row):
        return False
    amounts = [_num(m.group()) for m in _PRICE_AMOUNT.finditer(quote) if _CURRENCY_AMOUNT.search(m.group())]
    if not amounts and table_row:
        row = _ALLOWANCE_TABLE_ROW.match(quote)
        amounts = [_num(row.group(3))] if row else []
    if len(amounts) != 1 or amounts[0] is None or abs(amounts[0] - amount) > 0.001:
        return False
    quote_basis = ("per_unit" if re.search(r"\b(?:per\s+(?:unit|set)|each)\b", quote, re.I) else
                   "lump_sum" if re.search(r"\b(?:lump\s+sum|total)\b", quote, re.I) else None)
    return quote_basis is not None and a.get("basis") == quote_basis


_STATUS_NOISE = STOP | {"included", "include", "includes", "excluded", "exclude", "excludes", "base", "price", "total", "others"}
_INC_VERB = re.compile(r"\b(?:base\s+(?:total|price|bid)\s+includes?|includes?|included|furnish(?:es|ed)?|provid(?:es?|ed)|covered)\b", re.I)
_EXC_VERB = re.compile(r"\b(?:exclud(?:e|es|ed)|not\s+included|by\s+others|does\s+not\s+include)\b", re.I)


def _excludes_scope(quote: str, scope_item: str, scope_id: str | None = None) -> bool:
    """Tie exclusion wording to this row, not an unrelated item in the same quote."""
    normalize = lambda s: re.sub(r"(?<=\w)-(?=\w)", "", s.lower())
    wanted = set(_keywords(normalize(scope_item)))
    for clause in re.split(r"[.;,]\s*", quote):
        words = re.findall(r"[a-z0-9]+", normalize(clause))
        if _EXC_VERB.search(clause) and (wanted.intersection(words) or
                                         (scope_id and scope_id.lower() in words)):
            return True
    return False
_MIXED_RISK = re.compile(r"\b(?:optional|alternate|add(?:itional)?\s+price)\b", re.I)


def _resolve_multi_item_quote(bid: docs.Document, scope_item: str, raw_quote: str | None, status: str) -> dict | None:
    """When one bid sentence lists several scope items ('The base total includes A, B, and C'), match each
    item to its own exact span and verify '<commitment prefix> ... <item span>' on the page."""
    if status not in ("included", "excluded"):
        return None
    want_tokens = {w for w in re.findall(r"[a-z0-9]+", f"{scope_item} {raw_quote or ''}".lower())
                   if w not in _STATUS_NOISE and len(w) >= 3}
    scope_tokens = {w for w in re.findall(r"[a-z0-9]+", scope_item.lower())
                    if w not in _STATUS_NOISE and len(w) >= 3}
    if not scope_tokens:
        return None
    for pg in bid.pages:
        for sent in re.split(r"(?<=[.!?])\s+|\n+", pg.text):
            s = sent.strip()
            if len(s) < 12 or _MIXED_RISK.search(s):
                continue
            has_inc, has_exc = bool(_INC_VERB.search(s)), bool(_EXC_VERB.search(s))
            if has_inc and has_exc:
                continue  # mixed-polarity sentence: never guess which clause governs
            m_verb = _INC_VERB.search(s) if status == "included" and has_inc else (_EXC_VERB.search(s) if status == "excluded" and has_exc else None)
            if not m_verb:
                continue
            prefix = s[:m_verb.end()].strip()
            rest = s[m_verb.end():].strip(" .:")
            clauses = [c.strip(" .;") for c in re.split(r"\s*,\s*(?:and\s+)?|\s+\band\b\s+", rest) if c.strip(" .;")]
            if not clauses:
                continue
            # Also allow adjacent merged phrases like "field installation, termination, commissioning"
            scored = []
            for idx, cl in enumerate(clauses):
                cl_toks = {w for w in re.findall(r"[a-z0-9]+", cl.lower()) if w not in _STATUS_NOISE and len(w) >= 3}
                hits = len(scope_tokens & cl_toks)
                if hits:
                    scored.append((hits, idx, cl))
            if not scored:
                continue
            scored.sort(key=lambda x: (-x[0], x[1]))
            best_hits, best_idx, best_span = scored[0]
            # Merge contiguous clauses that all belong to the same multi-part scope item (e.g. "field installation, termination, commissioning")
            lo = hi = best_idx
            while hi + 1 < len(clauses):
                nxt_toks = {w for w in re.findall(r"[a-z0-9]+", clauses[hi + 1].lower()) if w not in _STATUS_NOISE and len(w) >= 3}
                if len(scope_tokens & nxt_toks) >= 1 and len(want_tokens & nxt_toks) >= 1:
                    hi += 1
                else:
                    break
            if hi > lo:
                start_pos = rest.find(clauses[lo])
                end_pos = rest.find(clauses[hi], start_pos) + len(clauses[hi])
                best_span = rest[start_pos:end_pos].strip(" .,;")
                merged_toks = {w for w in re.findall(r"[a-z0-9]+", best_span.lower()) if w not in _STATUS_NOISE and len(w) >= 3}
                best_hits = len(scope_tokens & merged_toks)
            min_need = 2 if len(scope_tokens) >= 2 else 1
            if best_hits < min_need:
                continue
            cand = f"{prefix} {best_span}" if lo == 0 and s[m_verb.end():].lstrip().startswith(best_span) else f"{prefix} ... {best_span}"
            cite = verify(bid, cand, pg.number)
            if cite:
                return cite.model_dump()
    return None


def _explicit_base_inclusion(bid: docs.Document, scope_item: str) -> dict | None:
    """Prefer a bidder's explicit base-inclusion sentence over an equipment-name line."""
    want = {w for w in re.findall(r"[a-z0-9]+", scope_item.lower()) if w not in STOP and len(w) > 3}
    if not want:
        return None
    for pg in bid.pages:
        for sentence in re.split(r"(?<=[.!?])\s+|\n+", pg.text):
            if not re.search(r"\bbase\s+(?:bid|price|total)\b[^.]{0,100}\binclud", sentence, re.I):
                continue
            hits = want & {w for w in re.findall(r"[a-z0-9]+", sentence.lower()) if w not in STOP and len(w) > 3}
            if len(hits) < min(2, len(want)):
                continue
            cite = verify(bid, sentence.strip(), pg.number)
            if cite:
                return cite.model_dump()
    return None


def _included_list_citation(bid: docs.Document, scope_item: str) -> dict | None:
    wanted = set(_keywords(scope_item))
    for page in bid.pages:
        lines = page.text.splitlines()
        for n, line in enumerate(lines):
            if n == 0 or not re.search(r"^\s*included\s*:\s*$", lines[n - 1], re.I):
                continue
            if wanted and wanted <= set(_keywords(line)):
                cite = verify(bid, line.strip(), page.number)
                if cite:
                    return cite.model_dump()
    return None


_CONDITIONAL = re.compile(r"\bt\.?b\.?[dac]\b\.?|\bto be (?:determined|advised|confirmed|finali[sz]ed|agreed)\b|\bprice pending\b|"
                          r"\b(?:when|once|after|until|pending)\b[^.]{0,60}\b(?:finali[sz]ed|confirmed|review(?:ed)?|approved|agreed)\b|"
                          r"\bsubject to (?:price|pricing|review|confirmation|factory)", re.I)


def _itemized_base_issue(bid: docs.Document, base: float) -> str | None:
    """Reconcile an explicit unit-price/quantity/extension table when every row is readable."""
    row_rx = re.compile(r"(?:[$€₹]\s*)?(\d[\d,]*(?:\.\d+)?)\s+(\d+)\s+"
                        r"(?:[$€₹]\s*)?(\d[\d,]*(?:\.\d+)?)\s*$")
    for page in bid.pages:
        lines = (page.text or "").splitlines()
        for start, header in enumerate(lines):
            if not (re.search(r"\bunit\s+price\b", header, re.I)
                    and re.search(r"\b(?:qty|quantity)\b", header, re.I)
                    and re.search(r"\bextended\b", header, re.I)):
                continue
            extensions = []
            complete = True
            for line in lines[start + 1:]:
                clean = line.strip()
                if not clean:
                    if extensions:
                        break
                    continue
                if re.match(r"(?:total|terms|alternates?|options?|delivery)\b", clean, re.I):
                    break
                match = row_rx.search(clean)
                if match:
                    unit, quantity, extended = (_num(v) for v in match.groups())
                    if None in (unit, quantity, extended) or abs(unit * quantity - extended) > 0.01:
                        return "itemized unit price × quantity does not match its extended price"
                    extensions.append(extended)
                elif not re.search(r"\b(?:included|incl\.?|no\s+charge)\s*$", clean, re.I):
                    complete = False
                    break
            if complete and extensions and abs(sum(extensions) - base) > 0.01:
                return "itemized extended prices do not sum to the cited base total"
    return None


def _verified_table_base(bid: docs.Document, citation: dict | None, base: float | None) -> float | None:
    """Accept a model-read total only when its cited table reconciles in the base/pricing section."""
    if citation is None or base is None:
        return None
    page = bid.page(citation["page"])
    if page is None:
        return None
    lines = (page.text or "").splitlines()
    normalized = [normalize(line) for line in lines]
    cited = normalize(citation.get("quote", ""))
    matches = [i for i, line in enumerate(normalized) if line == cited]
    if not matches:
        # A model sometimes inserts a column header into the row it quotes
        # ("... 1,250 Qty 4 5,000"). Drop only header words; every other word and number must match.
        header_words = r"\b(?:qty|quantity|unit\s+price|unit|price|extended|ext\.?|amount)\b"
        bare = " ".join(re.sub(header_words, " ", cited).split())
        matches = [i for i, line in enumerate(normalized) if bare and line == bare]
    if len(matches) != 1:
        return None
    at = matches[0]
    section = next((i for i in range(at, -1, -1)
                    if re.match(r"^(?:\d+\.\s*)?(?:base offer|pricing summary)\b", normalized[i])), None)
    if section is None or any(re.match(r"^(?:options?|alternates?)\b", line)
                              for line in normalized[section + 1:at]):
        return None
    amount = r"\d[\d,]*(?:\.\d+)?"
    if re.search(r"\bbase offer\b", normalized[section]):
        header = next((i for i in range(section + 1, at)
                       if all(word in normalized[i] for word in ("unit price", "qty", "extended"))), None)
        if header is None:
            return None
        row = re.search(rf"(?<!\d)({amount})\s+(\d+)\s+({amount})\s*$", lines[at])
        if row is None:
            return None
        unit, quantity, extended = (_num(value) for value in row.groups())
        if None in (unit, quantity, extended) or abs(unit * quantity - extended) > 0.01:
            return None
        priced_rows = [line for line in lines[header + 1:at + 1]
                       if re.search(rf"(?<!\d){amount}\s+\d+\s+{amount}\s*$", line)]
        return base if len(priced_rows) == 1 and abs(extended - base) <= 0.01 else None
    if not re.fullmatch(rf"total\s+({amount})", normalized[at]):
        return None
    if not any(re.search(r"\bitem\b", line) and re.search(r"\b(?:usd|eur|gbp|inr)\b", line)
               for line in normalized[section + 1:at]):
        return None
    values = [_num(m.group(1)) for line in lines[section + 1:at]
              if (m := re.match(rf"^\s*\d+\s+.+\s+({amount})\s*$", line))]
    total = _num(normalized[at].split()[-1])
    return base if values and None not in values and total is not None and \
        abs(sum(values) - total) <= 0.01 and abs(total - base) <= 0.01 else None


def _currency_names(text: str) -> set[str]:
    """Currencies a text names by symbol or code ('$', 'EUR', 'Rs.')."""
    marks = re.findall(r"[$€£₹]|\b(?:USD|EUR|GBP|INR|Rs\.?)(?![a-z])", text or "", re.I)
    return {_CURRENCY_CODES.get(m.lower().rstrip("."), "USD") for m in marks}


def _recite_table_base(bid: docs.Document, quote: str | None, base: float | None) -> dict | None:
    """Replace an abbreviated model quote only with a unique, verified base-table row."""
    if base is None or not quote or "..." not in quote:
        return None
    amounts = [_num(m.group()) for m in _PRICE_AMOUNT.finditer(quote)]
    if not any(v is not None and abs(v - base) <= 0.01 for v in amounts):
        return None
    # A total, not a unit price; and the words before "..." must start the recovered row.
    if re.search(r"\b(?:per\s+(?:unit|set|each)|each)\b|/\s*(?:unit|set|ea)\b", quote, re.I):
        return None
    prefix = normalize(quote.split("...", 1)[0]).replace("‐", "-").strip(" :-")
    if not re.search(r"[a-z]", prefix):
        return None
    wanted = _currency_names(quote)
    candidates = []
    for page in bid.pages:
        for line in (page.text or "").splitlines():
            numbers = [_num(m.group()) for m in _PRICE_AMOUNT.finditer(line)]
            if not numbers or numbers[-1] is None or abs(numbers[-1] - base) > 0.01:
                continue
            if not normalize(line).replace("‐", "-").startswith(prefix):
                continue
            stated = _currency_names(line) or _currency_names(page.text or "")
            if wanted and stated and not wanted & stated:
                continue
            citation = _cite(bid, line.strip())
            if citation and _verified_table_base(bid, citation, base) is not None:
                candidates.append(citation)
    return candidates[0] if len(candidates) == 1 else None


READINGS = 3  # temperature 0 does not give identical output on every provider, so scope cells are read three times


def scope_readings() -> int:
    """How many times each bid is read: AMBER_SCOPE_READINGS, default READINGS, never below 1."""
    raw = os.getenv("AMBER_SCOPE_READINGS", "").strip()
    try:
        return max(1, int(raw)) if raw else READINGS
    except ValueError:
        return READINGS


def _cell_value(i: dict) -> tuple:
    """What a reading says about one scope cell: its status, and for a verified alternate the price it adds."""
    if i.get("status") == "alternate" and i.get("alternate_verified"):
        return ("alternate", _num(i.get("alt_amount")), _basis(i.get("alt_basis"), i.get("quote")))
    return (i.get("status"),)


def combine_readings(readings: list[dict], form: dict) -> dict:
    """Keep each scope cell that at least two readings agree on. A cell with no such agreement is marked
    qualified, tagged reading_disagreement and sent to the buyer. The verified base price is voted the same way
    (no price counts as a vote); with no two readings agreeing the bid is left unpriced for the buyer.
    Everything else comes from the first reading. A single reading is returned unchanged."""
    if len(readings) == 1:
        return readings[0]
    b = dict(readings[0])
    bases = [_num(r.get("base_total")) for r in readings]
    best_base = max(bases, key=bases.count)
    if bases.count(best_base) >= 2:
        chosen = readings[bases.index(best_base)]
        for k in ("base_total", "base_quote", "base_citation", "currency", "base_price_issue"):
            if k in chosen:
                b[k] = chosen[k]
            else:
                b.pop(k, None)
    else:
        b["base_total"] = None
        b["base_price_issue"] = (f"the {len(readings)} readings give different base prices (" +
                                 ", ".join("none" if v is None else f"{v:,.0f}" for v in bases) +
                                 "); confirm the base price with the bidder")
    b["base_readings"] = bases
    items = {}
    for s in form.get("scope", []):
        cells = [r["items"].get(s["id"]) or {"scope_id": s["id"], "status": "silent"} for r in readings]
        values = [_cell_value(c) for c in cells]
        statuses = [c.get("status") for c in cells]
        best = max(values, key=values.count)
        if values.count(best) >= 2:
            cell = dict(cells[values.index(best)])
        else:
            cell = dict(next((c for c in cells if c.get("citation")), cells[0]))
            cell["status_reported"], cell["status"] = statuses, "qualified"
            cell["tag"], cell["needs_human"] = "reading_disagreement", True
            cell["why"] = (f"the {len(readings)} readings of this cell disagree (" + " / ".join(map(str, statuses)) +
                           "); the buyer decides")
        cell["readings"] = statuses
        items[s["id"]] = cell
    b["items"] = items
    return b


def _readings_cache_file(llm: LLM, bid: docs.Document, form: dict, n: int) -> Path | None:
    provider, model = getattr(llm, "provider", None), getattr(llm, "model", None)
    if os.getenv("AMBER_RESULT_CACHE", "on").lower() == "off" or not isinstance(provider, str) or not isinstance(model, str):
        return None
    doc_hash = bid.sha256 or hashlib.sha256(bid.text().encode("utf-8")).hexdigest()
    scope = [{"id": s["id"], "item": s["item"]} for s in form.get("scope", [])]
    key = json.dumps([doc_hash, scope, provider, model, n, code_fingerprint()], sort_keys=True)
    return RESULT_CACHE / "readings" / (hashlib.sha256(key.encode()).hexdigest()[:24] + ".json")


def read_bid(llm: LLM, bid: docs.Document, form: dict) -> dict:
    """Read the bid scope_readings() times and keep the majority per scope cell. The readings are saved per
    document hash, so the same bid, scope, model and code are not paid for twice. One reading is the single
    pre-vote read, with no readings cache."""
    n = scope_readings()
    if n == 1:
        return _read_bid_once(llm, bid, form)
    cache_file = _readings_cache_file(llm, bid, form, n)
    if cache_file is not None and cache_file.exists():
        try:
            return combine_readings(json.loads(cache_file.read_text(encoding="utf-8")), form)
        except (ValueError, KeyError, OSError):
            pass
    steps = getattr(getattr(llm, "meter", None), "steps", None)
    before = len(steps) if isinstance(steps, list) else 0
    readings = [_read_bid_once(llm, bid, form, f" (reading {k} of {n})") for k in range(1, n + 1)]
    clean = not isinstance(steps, list) or all(st.get("ok", True) for st in steps[before:])
    if cache_file is not None and clean and not getattr(llm, "switched", None):
        try:
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(readings, default=str), encoding="utf-8")
        except OSError:
            pass
    return combine_readings(readings, form)


def _read_bid_once(llm: LLM, bid: docs.Document, form: dict, reading: str = "") -> dict:
    scope = [{"id": s["id"], "item": s["item"]} for s in form.get("scope", [])]
    b = llm.json(BID_SYSTEM, "Scope items:\n" + json.dumps(scope) + "\n\nBid text:\n" + bid.text()[:12000], max_tokens=3000,
                 purpose=f"read bid {bid.doc_id}{reading}")
    b["base_citation"] = _cite(bid, b.get("base_quote"))
    base = _num(b.get("base_total"))
    if b["base_citation"] is None or ("..." in str(b.get("base_quote")) and
                                       b["base_citation"].get("match") != "exact"):
        b["base_citation"] = _recite_table_base(bid, b.get("base_quote"), base)
    b["currency"] = _currency((b["base_citation"] or {}).get("quote") or b.get("base_quote"))
    # A model can return 0 when a bid says no price was offered. A real zero is valid only
    # when the verified quote itself contains that number; otherwise the bid is unpriced.
    quote_text = (b["base_citation"] or {}).get("quote", "")
    quoted = _quoted_model_base(quote_text, base) if b["base_citation"] else None
    b["base_total"] = quoted if quoted is not None else _verified_table_base(bid, b["base_citation"], base)
    if b["base_total"] is not None and (issue := _itemized_base_issue(bid, b["base_total"])):
        b["base_total"] = None
        b["base_price_issue"] = issue + "; confirm the complete base price with the bidder"
    b["product_citation"] = _cite(bid, b.get("product_quote") or b.get("offered_product"))
    lt = b.get("lead_time") or {}
    lt["citation"] = _cite(bid, lt.get("quote"))
    if lt["citation"]:
        stated_weeks = [float(n) for pair in re.findall(
            r"\b(\d+(?:\.\d+)?)\s*(?:[-–]\s*(\d+(?:\.\d+)?)\s*)?weeks?\b",
            lt["citation"]["quote"], re.I) for n in pair if n]
        if stated_weeks and any(
            _num(lt.get(k)) is not None and not any(abs(_num(lt[k]) - n) <= 0.001 for n in stated_weeks)
            for k in ("min_weeks", "max_weeks")
        ):
            lt["min_weeks"] = lt["max_weeks"] = None
            lt["needs_human"] = True
            lt["why"] = "reported lead-time weeks do not match the cited bid text; confirm with supplier"
    b["lead_time"] = lt
    for t in b.get("terms", []) or []:
        t["citation"] = _cite(bid, t.get("quote"))
        if (t["citation"] and t.get("risk") in (None, "none")
                and re.search(r"\b(?:surcharge|tariff|escalat(?:ion|e|ed|ing))\b", t["citation"]["quote"], re.I)):
            t["risk"] = "unquantified_cost"
    items = {i.get("scope_id"): i for i in b.get("items", []) if isinstance(i, dict)}
    text = bid.text().lower()
    for s in form.get("scope", []):
        i = items.setdefault(s["id"], {"scope_id": s["id"], "status": "silent"})
        i["status"] = str(i.get("status", "silent")).lower()
        i["citation"] = _cite(bid, i.get("quote")) if i["status"] != "silent" else None
        if i["status"] != "silent" and i["citation"] is None:
            i["citation"] = _resolve_multi_item_quote(bid, s["item"], i.get("quote"), i["status"])
        if i["status"] == "included" and i["citation"] is None:
            i["citation"] = _included_list_citation(bid, s["item"])
        if i["status"] != "silent" and i["citation"] is None:
            i["status_reported"], i["status"] = i["status"], "unclear"
            i["why"] = "the quote given for this status is not in the bid"
        if i["status"] == "included" and i.get("citation") and _excludes_scope(i["citation"]["quote"], s["item"], s["id"]):
            i["status_reported"], i["status"] = "included", "unclear"
            i["why"] = "the cited bid text contradicts the reported inclusion; confirm scope with supplier"
        if i["status"] == "included" and i.get("citation") and _CONDITIONAL.search(i["citation"]["quote"]):
            # 'Included when base price is finalized', 'per specs (price TBD)': a promise with an open condition
            i["status_reported"], i["status"] = "included", "unclear"
            i["why"] = "the bid offers this only subject to something still open; not a firm inclusion"
        if i["status"] == "silent":
            hits = [k for k in _keywords(s["item"]) if k in text]
            if len(hits) >= 2:
                i["status"], i["why"] = "unclear", f"reported as not mentioned, but the bid mentions {hits}"
        if i["status"] == "alternate":
            amount = _num(i.get("alt_amount"))
            if i.get("citation"):
                i["citation"] = _alternate_row_citation(bid, i["citation"], amount) or i["citation"]
            quote = (i.get("citation") or {}).get("quote", "")
            numbers = [_num(m.group()) for m in re.finditer(r"-?\d[\d,]*\.?\d*", quote)]
            quote_unit = bool(re.search(r"\b(?:per\s+(?:unit|set)|each)\b|/\s*(?:unit|set|ea)\b", quote, re.I))
            quote_total = bool(re.search(r"\b(?:lump\s+sum|total)\b", quote, re.I))
            basis_matches = not (quote_unit and quote_total) and (
                (not quote_unit or _basis(i.get("alt_basis")) == "per_unit") and
                (not quote_total or _basis(i.get("alt_basis")) == "lump_sum"))
            i["alternate_verified"] = bool(i.get("citation") and amount is not None and
                                             any(n is not None and abs(n - amount) <= 0.001 for n in numbers) and
                                             basis_matches)
            if not i["alternate_verified"]:
                i["why"] = ("alternate per-unit or total basis conflicts with the cited quote" if not basis_matches else
                            "alternate value is not supported by a verified quote; it cannot affect the leveled price")
    b["items"] = items
    _second_check(llm, b, form)
    for s in form.get("scope", []):
        i = b["items"].get(s["id"])
        if i and i.get("status") in ("qualified", "included"):
            cite = _explicit_base_inclusion(bid, s["item"])
            if cite:
                i["status"], i["citation"], i["why"] = "included", cite, "the bid explicitly includes this scope in its base price"
    return b


def _second_check(llm: LLM, b: dict, form: dict) -> None:
    """Re-check every 'included' cell against its own quote only; a quote that doesn't prove the whole
    scope item turns the cell into 'qualified', naming what is missing."""
    scope = {s["id"]: s["item"] for s in form.get("scope", [])}
    pairs = [{"scope_id": sid, "scope_item": scope.get(sid), "quote": i["citation"]["quote"]}
             for sid, i in b["items"].items() if i["status"] == "included" and i.get("citation")]
    if not pairs:
        return
    reply = llm.json(CHECK_SYSTEM, json.dumps(pairs, ensure_ascii=False), max_tokens=1500,
                     purpose="second check of included cells")
    for c in reply.get("checks", []) if isinstance(reply.get("checks"), list) else []:
        i = b["items"].get(c.get("scope_id"))
        quote = str((i or {}).get("citation", {}).get("quote") or "")
        scope_text = scope.get(c.get("scope_id"), "")
        # A price or a model suffix is not a contradictory rating. Compare
        # numbers only where both texts state the same rating unit.
        units = r"kvar|kva|kw|years?|months?|hours?|gallons?|acfm|cfm|psi|psig|amps?|volts?"
        scope_ratings = [(float(n), u.lower()) for n, u in re.findall(rf"\b(\d+(?:\.\d+)?)\s*({units})\b", scope_text, re.I)]
        quote_ratings = [(float(n), u.lower()) for n, u in re.findall(rf"\b(\d+(?:\.\d+)?)\s*({units})\b", quote, re.I)]
        contradiction = any(qn < sn and qu.rstrip("s") == su.rstrip("s")
                            for sn, su in scope_ratings for qn, qu in quote_ratings)
        if i and _excludes_scope(quote, scope_text, c.get("scope_id")):
            i["status"], i["why"] = "unclear", "second check: cited bid text excludes this scope; confirm with supplier"
            continue
        if i and str(c.get("answer", "")).lower() == "no" and contradiction:
            i["status"], i["why"] = "qualified", f"second check: {c.get('missing') or 'quote does not show the full scope'}"


def _alternate_row_citation(bid: docs.Document, citation: dict, amount: float | None) -> dict | None:
    """A model often quotes an alternate's description and stops before the price printed at the end
    of the same row. Extend the citation to that row only when the row ends in exactly this amount."""
    # "2‑year" typed by a model matches "2-year" on the page (NFKC leaves U+2010, which normalize keeps)
    _flat = lambda t: normalize(t).replace("‐", "-")
    quote = _flat(str(citation.get("quote") or ""))
    if amount is None or not quote or any(
            n is not None and abs(n - amount) <= 0.001
            for n in (_num(m.group()) for m in re.finditer(r"-?\d[\d,]*\.?\d*", quote))):
        return None
    rows = []
    for page in bid.pages:
        for line in (page.text or "").splitlines():
            flat = _flat(line)
            if quote not in flat:
                continue
            tail = flat[flat.index(quote) + len(quote):]
            m = re.fullmatch(r"\s*(?:[$€£₹]\s*)?(\d[\d,]*(?:\.\d+)?)"
                             r"(?:\s*(?:per\s+(?:unit|set)|each|lump\s+sum|total))?\s*", tail, re.I)
            if m and _num(m.group(1)) is not None and abs(_num(m.group(1)) - amount) <= 0.001:
                cite = _cite(bid, line.strip())
                if cite:
                    rows.append(cite)
    return rows[0] if len(rows) == 1 else None


def _cite(doc: docs.Document, quote) -> dict | None:
    c = verify(doc, quote or "") if quote else None
    return c.model_dump() if c else None


def _lead_line(doc: docs.Document) -> dict | None:
    """The bid's own line about delivery ('Lead time: To be advised'), if it has one."""
    for p in doc.pages:
        for ln in p.text.splitlines():
            if re.search(r"\b(?:lead\s*time|delivery|ship(?:ment|ping)?)\b", ln, re.I) and len(ln.strip()) <= 160:
                return _cite(doc, ln.strip())
    return None


QUALIFIED_CAP = 0.65  # always below the hand-off line
QUALIFIED_NOTE = "; whether this falls short of the scope is a judgement, confirm"


def level(form: dict, bids: dict[str, dict]) -> dict:
    qty = _verified_quantity(form)
    allow = {a["scope_id"]: a for a in form.get("allowances", []) if _verified_allowance(a)}
    table = {}
    for bid_id, b in bids.items():
        adds, notes, unpriced_scope = {}, [], []
        for sid, i in b["items"].items():
            st = i["status"]
            if st == "alternate" and form.get("alternates_policy") == "prohibited":
                unpriced_scope.append(sid)
                notes.append(f"{sid}: bid form prohibits alternates - not priced")
            elif st == "alternate" and i.get("alternate_verified") is False:
                unpriced_scope.append(sid)
                notes.append(f"{sid}: bidder's alternate value has no verified evidence - not priced")
            elif st == "alternate" and _num(i.get("alt_amount")) is not None and (i.get("alternate_verified") is not False):
                per_unit = _basis(i.get("alt_basis"), i.get("quote")) == "per_unit"
                if per_unit and qty is None:
                    unpriced_scope.append(sid)
                    notes.append(f"{sid}: per-unit alternate needs a verified package quantity - not priced")
                elif per_unit and any(row["quantity"] != qty for row in form.get("scope_quantities", {}).get(sid, [])):
                    unpriced_scope.append(sid)
                    notes.append(f"{sid}: per-unit alternate quantity conflicts with the bid form - not priced")
                else:
                    amt = _num(i["alt_amount"]) * (qty if per_unit else 1)
                    adds[sid] = amt
                    notes.append(f"{sid}: bidder's alternate price {amt:,.0f}")
            elif st in GAP or st == "alternate":
                a = allow.get(sid)
                if a and (a.get("basis") != "per_unit" or qty is not None):
                    amt = a["amount"] * (qty if a.get("basis") == "per_unit" else 1)
                    adds[sid] = amt
                    notes.append(f"{sid}: {st}, owner's allowance {amt:,.0f}")
                else:
                    unpriced_scope.append(sid)
                    reason = "per-unit allowance needs a verified package quantity" if a else "no verified allowance in the bid form"
                    notes.append(f"{sid}: {st}, {reason} - not priced")
        base = b.get("base_total")
        if base is None:
            notes.insert(0, "No verified base price: ask the bidder for a complete price before ranking")
        table[bid_id] = {"base": base, "currency": b.get("currency") or form.get("currency") or "USD", "adjustments": adds,
                         "adjusted": base + sum(adds.values()) if base is not None and not unpriced_scope else None,
                         "notes": notes, "unpriced_scope": unpriced_scope}
        table[bid_id].update(to_confirm(table[bid_id], {sid: i["status"] for sid, i in b["items"].items()}))
    return table


def to_confirm(row: dict, statuses: dict[str, str]) -> dict:
    """The part of a leveled total that rests on 'qualified' calls: whether an offer falls short of the scope is a
    reading of the bidder's wording, so the total is also shown as it would be if a person finds the item included."""
    open_items = {s: a for s, a in row["adjustments"].items() if statuses.get(s) == "qualified"}
    adjusted = row["adjusted"]
    return {"to_confirm": open_items,
            "adjusted_if_confirmed": adjusted - sum(open_items.values()) if adjusted is not None else None}


def _lead_max(b: dict) -> float | None:
    return _num((b.get("lead_time") or {}).get("max_weeks"))


def _award_citations(decision: dict, bids: dict) -> list[Citation]:
    """The award answer cites what it rests on: each option's base price, quoted lead time and risky terms."""
    out = []
    names = [decision.get("recommend")] + [o["bid"] for o in decision.get("options") or []]
    for b in [n for n in names if n and n in bids]:
        bid = bids[b]
        for c in [bid.get("base_citation"), (bid.get("lead_time") or {}).get("citation")] + \
                 [t.get("citation") for t in bid.get("terms") or [] if t.get("risk") not in (None, "none")]:
            if c and Citation(**c) not in out:
                out.append(Citation(**c))
    return out


def award(table: dict, bids: dict) -> dict:
    currencies = {str(table[k].get("currency") or bids.get(k, {}).get("currency") or "USD").upper() for k in table}
    if len(currencies) > 1:
        why = "Mixed currencies cannot be ranked without an approved conversion rate: " + ", ".join(sorted(currencies))
        return {"recommend": None, "auto_award": False, "ranked": [], "unpriced": list(table),
                "options": [], "clarify_before_award": list(table), "blockers": [why], "why": why,
                "currency_mismatch": sorted(currencies)}
    unpriced = [k for k, row in table.items() if row["adjusted"] is None]
    ranked = sorted((k for k in table if k not in unpriced), key=lambda k: table[k]["adjusted"])
    if not ranked:
        why = "No priced bid can be ranked; ask for a verified base price from " + ", ".join(unpriced)
        return {"recommend": None, "auto_award": False, "ranked": [], "unpriced": unpriced,
                "options": [], "clarify_before_award": unpriced, "blockers": [why], "why": why}
    cheapest = ranked[0]
    leads = {k: _lead_max(bids[k]) for k in bids}
    known = {k: v for k, v in leads.items() if k in ranked and v is not None}
    fastest = min(known, key=known.get) if known else None
    blockers = []
    if unpriced:
        blockers.append("unpriced bids cannot be compared or excluded from consideration: ask "
                        + ", ".join(unpriced) + " for a complete base price")
    risky = [t["note"] for t in bids[cheapest].get("terms", []) or [] if t.get("risk") not in (None, "none")]
    if risky:
        blockers.append(f"{cheapest} has open commercial risk: " + "; ".join(risky))
    unclear = [s for s, i in bids[cheapest]["items"].items() if i["status"] in ("unclear", "silent")]
    if unclear:
        blockers.append(f"{cheapest} needs clarification on {', '.join(sorted(unclear))}")
    if fastest and fastest != cheapest and known.get(cheapest, 0) - known[fastest] >= 8:
        blockers.append(f"{cheapest} lead time is {known[cheapest]:.0f} weeks vs {known[fastest]:.0f} for {fastest}")
    for k in ranked[1:]:
        low = table[k].get("adjusted_if_confirmed", table[k]["adjusted"])
        if low < table[cheapest]["adjusted"]:
            gap, doubt = table[k]["adjusted"] - table[cheapest]["adjusted"], table[k]["adjusted"] - low
            items = ", ".join(sorted(table[k]["to_confirm"], key=lambda s: (len(s), s)))
            blockers.append(f"the price order is not settled: {k} is {gap:,.0f} above {cheapest}, and {doubt:,.0f} of "
                            f"its total rests on 'qualified' readings ({items}) that a person has to confirm")
    if not blockers:
        return {"recommend": cheapest, "auto_award": True, "ranked": ranked,
                "why": f"{cheapest} has the lowest leveled cost with no open risks"}
    opts = [{"bid": cheapest, "reason": "lowest leveled cost", "adjusted": table[cheapest]["adjusted"],
             "lead_max_weeks": known.get(cheapest)}]
    if fastest and fastest != cheapest:
        opts.append({"bid": fastest, "reason": "shortest lead time", "adjusted": table[fastest]["adjusted"],
                     "lead_max_weeks": known[fastest],
                     "premium_vs_cheapest": table[fastest]["adjusted"] - table[cheapest]["adjusted"]})
    clarify = [k for k in bids if k in unpriced or sum(i["status"] in ("silent", "unclear") for i in bids[k]["items"].values()) >= 3
               or any(t.get("risk") == "not_firm" for t in bids[k].get("terms", []) or [])]
    return {"recommend": None, "auto_award": False, "ranked": ranked, "options": opts,
            "unpriced": unpriced, "clarify_before_award": clarify, "blockers": blockers,
            "why": "A person should decide: " + " | ".join(blockers)}


def uncovered_scope(form: dict, bids: dict[str, dict]) -> list[dict]:
    """Scope with neither base inclusion nor a verified priced alternate in any bid."""
    qty = _verified_quantity(form)
    allow = {a["scope_id"]: a for a in form.get("allowances", []) if _verified_allowance(a)}
    out = []
    for s in form.get("scope", []):
        sts = {k: (b["items"].get(s["id"]) or {}).get("status", "silent") for k, b in bids.items()}
        priced_alternate = form.get("alternates_policy") != "prohibited" and any((b["items"].get(s["id"]) or {}).get("status") == "alternate" and
                               (b["items"].get(s["id"]) or {}).get("alternate_verified") is True and
                               (_basis((b["items"].get(s["id"]) or {}).get("alt_basis"),
                                       (b["items"].get(s["id"]) or {}).get("quote")) != "per_unit" or
                                (qty is not None and all(row["quantity"] == qty for row in
                                                     form.get("scope_quantities", {}).get(s["id"], []))))
                               for b in bids.values())
        if sts and not any(v == "included" for v in sts.values()) and not priced_alternate:
            a = allow.get(s["id"])
            out.append({"id": s["id"], "item": s["item"], "statuses": sts,
                        "allowance": a["amount"] * (qty if a.get("basis") == "per_unit" else 1)
                        if a and (a.get("basis") != "per_unit" or qty is not None) else None})
    return out


RESULT_CACHE = Path(__file__).resolve().parents[1] / ".cache" / "bid_results"
_CODE_FILES = ("bids.py", "verify.py", "docs.py", "office.py", "schema.py", "checks.py")


def code_fingerprint() -> str:
    """A hash of the code that decides a bid comparison, so a saved result is never reused after it has changed.
    Line endings are ignored (a Windows download converts them)."""
    h = hashlib.sha256()
    for name in _CODE_FILES:
        h.update(name.encode() + Path(__file__).with_name(name).read_bytes().replace(bytes([13, 10]), bytes([10])))
    return h.hexdigest()[:16]


def level_bids(form_path: str, bid_paths: dict[str, str], llm: LLM | None = None) -> ToolResult:
    t0 = time.time()
    llm = llm or LLM()
    form_doc = docs.load(form_path)
    bid_docs = {k: docs.load(p) for k, p in bid_paths.items()}
    cache_file = None
    if os.getenv("AMBER_RESULT_CACHE", "on").lower() != "off":
        key = json.dumps([form_doc.sha256, {k: d.sha256 for k, d in sorted(bid_docs.items())}, llm.provider, llm.model,
                          code_fingerprint()], sort_keys=True)
        cache_file = RESULT_CACHE / (hashlib.sha256(key.encode()).hexdigest()[:24] + ".json")
        if cache_file.exists():
            try:  # the same documents, model and code as an earlier clean comparison: reuse it, and say so
                saved = json.loads(cache_file.read_text(encoding="utf-8"))
                res = ToolResult.model_validate(saved["result"])
                res.result["reused_saved_check"] = saved["saved"]
                return res
            except (ValueError, KeyError, OSError):
                pass
    steps_before = len(llm.meter.steps)
    try:
        form = read_form(llm, form_doc)
    except LLMError as e:
        raise LLMError(
            f"Could not read bid form {form_doc.doc_id}: {e}. "
            "Check your API key, network access, or provider quota and retry."
        ) from e
    bids, unread = {}, {}
    for k, d in bid_docs.items():
        try:
            bids[k] = read_bid(llm, d, form)
        except LLMError as e:  # one unreadable bid must not stop the comparison; it is reported, not ranked
            unread[k] = unavailable(e)
    if not bids:
        raise LLMError("no bid could be read: " + "; ".join(unread.values()))
    table = level(form, bids)
    decision = award(table, bids)
    if unread:  # an award can't be safe while some bids were never read
        decision["auto_award"], decision["recommend"] = False, None
        decision["why"] = f"bids not read: {', '.join(unread)} | " + decision["why"]

    findings = []
    if form.get("alternates_policy") == "prohibited" and any(
        i.get("status") == "alternate" for bid in bids.values() for i in bid["items"].values()
    ):
        policy_citation = form.get("alternates_policy_citation")
        findings.append(Finding(
            id="F-form-alternates", claim="Bid form prohibits alternates offered by a bidder",
            status=Verdict.deviates, confidence=0.95, needs_human=True,
            citations=[Citation(**policy_citation)] if policy_citation else [],
            why="Ask the bidder for a compliant base-scope offer before ranking this alternate"))
    if form.get("quantity_conflict"):
        findings.append(Finding(
            id="F-form-quantity", claim="Bid form has conflicting package quantities",
            status=Verdict.unclear, confidence=0.4, needs_human=True,
            citations=[Citation(**c) for c in form["quantity_conflict_citations"][:4]],
            why="Confirm the package quantity before applying per-unit prices or ranking affected bids"))
    verified_qty = _verified_quantity(form)
    for sid, rows in form.get("scope_quantities", {}).items():
        if verified_qty is None or not any(row["quantity"] != verified_qty for row in rows):
            continue
        if not any((item := bid["items"].get(sid)) and item.get("status") == "alternate" and
                   _basis(item.get("alt_basis"), item.get("quote")) == "per_unit" for bid in bids.values()):
            continue
        citations = ([Citation(**form["quantity_citation"])] if form.get("quantity_citation") else [])
        citations += [Citation(**row["citation"]) for row in rows if row.get("citation")]
        findings.append(Finding(
            id=f"F-form-{sid}-quantity", claim=f"{sid} per-unit alternate has a conflicting bid-form quantity",
            status=Verdict.unclear, confidence=0.4, needs_human=True, citations=citations[:4],
            why="Confirm the quantity for this scope item before applying the alternate price"))
    for a in form.get("allowances", []):
        if _verified_allowance(a):
            continue
        cite = Citation(**a["citation"]) if a.get("citation") else None
        findings.append(Finding(
            id=f"F-form-{a.get('scope_id')}-allowance",
            claim=f"{a.get('scope_id')}: owner allowance cannot be verified for leveling",
            status=Verdict.unclear, confidence=0.4, needs_human=True,
            citations=[cite] if cite else [],
            why="The cited bid-form row does not support this scope ID, amount and basis together; confirm the allowance before comparing prices",
            data={"scope_id": a.get("scope_id"), "amount": a.get("amount"), "basis": a.get("basis")}))
    for bid_id, b in bids.items():
        for sid, i in b["items"].items():
            st = i["status"]
            cite = Citation(**i["citation"]) if i.get("citation") else None
            if st == "silent":
                conf, verdict = 0.8, Verdict.missing
            elif st == "unclear":
                conf, verdict = 0.5, Verdict.unclear
            else:
                conf = 0.92 * (MATCH_TRUST.get(cite.match, 0.8) if cite else 0.5)
                verdict = Verdict.complies if st == "included" else Verdict.deviates
            why = i.get("why") or i.get("note") or st
            if st == "qualified":
                conf, why = min(conf, QUALIFIED_CAP), why + QUALIFIED_NOTE
            data = {"bid": bid_id, "scope_id": sid, "scope_status": st,
                    "adjustment": table[bid_id]["adjustments"].get(sid)}
            if i.get("readings"):
                data["readings"] = i["readings"]
            if i.get("tag"):
                data["tag"] = i["tag"]
            findings.append(Finding(id=f"F-{bid_id}-{sid}", claim=f"{bid_id} {sid}: {st}", status=verdict,
                                    confidence=round(conf, 3), citations=[cite] if cite else [],
                                    why=why, needs_human=bool(i.get("needs_human")), data=data))
        if b.get("base_total") is None:
            findings.append(Finding(id=f"F-{bid_id}-base", claim=f"{bid_id} has no verified base price",
                                    status=Verdict.unclear, confidence=0.3,
                                    why=b.get("base_price_issue") or "Ask the bidder for a complete base price; this bid cannot be ranked",
                                    citations=[Citation(**b["base_citation"])] if b.get("base_citation") else [],
                                    data={"bid": bid_id}))
    for bid_id, b in bids.items():
        lt = b.get("lead_time") or {}
        if _num(lt.get("min_weeks")) is None:
            # without a delivery time the bid cannot be put on the schedule: ask, and cite what the bid says about it
            findings.append(Finding(id=f"F-{bid_id}-lead", claim=f"{bid_id} gives no delivery time", status=Verdict.unclear,
                                    confidence=0.3, needs_human=True,
                                    citations=[Citation(**lt["citation"])] if lt.get("citation") else
                                              [Citation(**c) for c in [_lead_line(bid_docs[bid_id])] if c],
                                    why="Ask the bidder for a delivery time in weeks and what it counts from",
                                    data={"bid": bid_id, "no_lead_time": True}))
    uncovered = uncovered_scope(form, bids)
    for u in uncovered:
        cites = [Citation(**b["items"][u["id"]]["citation"]) for b in bids.values()
                 if (b["items"].get(u["id"]) or {}).get("citation")]
        who = ", ".join(f"{k} {st}" for k, st in u["statuses"].items())
        findings.append(Finding(
            id=f"F-uncovered-{u['id']}", claim=f"No bid includes {u['id']} {u['item']} in its base price",
            status=Verdict.missing, confidence=0.85, needs_human=True, citations=cites[:4],
            why=f"{who}: ask every bidder to price it, or plan to buy it separately"
                + (f" (owner's allowance {u['allowance']:,.0f})" if u["allowance"] else ""),
            data={"scope_id": u["id"], "uncovered": True, "statuses": u["statuses"]}))
    findings.append(Finding(id="F-award", claim="award recommendation", confidence=0.9 if decision["auto_award"] else 0.6,
                            status=Verdict.complies if decision["auto_award"] else Verdict.unclear,
                            citations=_award_citations(decision, bids), why=decision["why"],
                            needs_human=not decision["auto_award"], data=decision))

    result = {"package": form.get("package"), "quantity": form.get("quantity"),
              "verified_quantity": _verified_quantity(form),
              "scope_quantities": form.get("scope_quantities"),
              "alternates_policy": form.get("alternates_policy"),
              "alternates_policy_citation": form.get("alternates_policy_citation"),
              "scope": [{"id": s["id"], "item": s["item"]} for s in form.get("scope", [])],
              "matrix": {k: {sid: i["status"] for sid, i in b["items"].items()} for k, b in bids.items()},
              "products": {k: b.get("offered_product") for k, b in bids.items()},
              "product_citations": {k: b.get("product_citation") for k, b in bids.items()},
              "uncovered_scope": uncovered,
              "leveling": table, "lead_time": {k: b.get("lead_time") for k, b in bids.items()},
              "terms": {k: b.get("terms") for k, b in bids.items()}, "award": decision,
              "unread_bids": unread, "provider_switches": list(llm.switched)}
    for k, why in unread.items():
        findings.append(Finding(id=f"F-{k}-unread", claim=f"{k} could not be read", status=Verdict.unclear,
                                confidence=0.0, why=why, data={"bid": k}))
    res = ToolResult(tool="level_bids", findings=findings, result=result,
                     run=RunInfo(models=llm.meter.models(), latency_ms=int((time.time() - t0) * 1000),
                                 steps=list(llm.meter.steps)))
    res = res.finalize()
    # keep a clean comparison (every bid read, no failed model call, no provider switch) so it is not paid for twice
    if cache_file is not None and not unread and not llm.switched and all(st.get("ok", True) for st in llm.meter.steps[steps_before:]):
        try:
            RESULT_CACHE.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps({"saved": time.strftime("%Y-%m-%d %H:%M"), "result": res.model_dump(mode="json")}),
                                  encoding="utf-8")
        except OSError:
            pass
    return res
