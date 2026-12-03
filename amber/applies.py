"""Clauses written for another size of the same equipment ('9 kVA and Less: 37 dBA' when the item is 75 kVA).

Decided in code from the clause's own opening words and the size in the equipment schedule, before any model call. Such a
clause is set aside and listed with both sources, never counted as met. When anything is in doubt the clause stays.
"""
from __future__ import annotations

import re

from .spec import Clause

FIELDS = {"kva": ("transformer_kva", "ups_kva", "standby_kva"), "kw": ("standby_kw",)}
_N = r"(\d[\d,]*(?:\.\d+)?)"
_U = r"\s*[- ]?\s*(kva|kw)\b"
_RANGE = re.compile(rf"{_N}\s*(?:{_U})?\s*(?:to|through|-|–|and)\s*{_N}{_U}(?!\s*(?:and|or)\s)", re.I)
_MAX = re.compile(rf"{_N}{_U}\s*(?:and|or)\s*(?:less|smaller|below|under)\b", re.I)
_UNDER = re.compile(rf"(?:smaller|less|lower)\s+than\s+{_N}{_U}|\b(?:below|under)\s+{_N}{_U}", re.I)
_MIN = re.compile(rf"{_N}{_U}\s*(?:and|or)\s*(?:larger|greater|higher|above|more|up)\b", re.I)
_OVER = re.compile(rf"(?:larger|greater|more|higher)\s+than\s+{_N}{_U}|\b(?:above|over)\s+{_N}{_U}", re.I)
_FILLER = {"rated", "from", "sized", "with", "ratings", "rating", "capacity", "capacities", "between", "smaller", "larger", "than", "less",
           "greater", "taps", "level", "levels", "sound", "maximum", "minimum", "the", "for", "and", "not", "exceeding", "efficiency"}
_ANY_ITEM = {"unit", "set", "equipment", "item", "size", "transformer", "generator", "engine-generator", "ups"}


def _v(s: str) -> float:
    return float(s.replace(",", ""))


def _head(text: str) -> str:
    """The opening words that can say which sizes a clause is for: up to a colon, or 'For ... ,'."""
    body = re.sub(r"^(?:\d{1,2}[.)]|[A-Za-z][.)]|\d\.\d{1,2}(?:\.\w+)*)\s+", "", text.strip())
    m = re.match(r"([^:]{3,120}):", body) or re.match(r"((?:for|where)\b[^,:]{3,120}),", body, re.I)
    return m.group(1) if m else ""


def size_limits(text: str) -> tuple[str, float | None, float | None, bool, bool, str] | None:
    """(unit, low, high, low included, high included, words) when a clause opens by naming the sizes it is for."""
    head = _head(text)
    for rx, kind in ((_RANGE, "range"), (_MAX, "max"), (_MIN, "min"), (_UNDER, "under"), (_OVER, "over")):
        m = rx.search(head)
        if not m:
            continue
        nums = [_v(g) for g in m.groups() if g and g[0].isdigit()]
        unit = next(g.lower() for g in m.groups() if g and g.lower() in FIELDS)
        # what the size belongs to: 'transformers 25 kVA and larger' is about the item, 'motors 5 kW and larger' is not
        nouns = [w for w in re.findall(r"[a-z-]{3,}", head[:m.start()].lower()) if w not in _FILLER]
        return {"range": (unit, nums[0], nums[-1], True, True), "max": (unit, None, nums[0], True, True), "min": (unit, nums[0], None, True, True),
                "under": (unit, None, nums[0], True, False), "over": (unit, nums[0], None, False, True)}[kind] + (nouns[-1] if nouns else "",)
    return None


def split(clauses: list[Clause], row: dict) -> tuple[list[Clause], list[dict]]:
    """(clauses to check, clauses for another size). A clause under one that is for another size goes with it."""
    keep, out = [], []
    item = {w.rstrip("s") for w in re.findall(r"[a-z-]{3,}", str(row.get("item") or "").lower())} | _ANY_ITEM
    for c in clauses:
        parent = next((o for o in out if c.locator.startswith(o["locator"] + ".")), None)
        if parent:
            out.append({**parent, "locator": c.locator, "clause": c.text[:300], "page": c.page})
            continue
        lim = size_limits(c.text)
        if lim:
            unit, lo, hi, lo_in, hi_in, noun = lim
            field, size = None, None
            for f in FIELDS[unit]:
                try:
                    field, size = f, _v(str(row.get(f) or ""))
                    break
                except ValueError:
                    continue
            if size is not None and (not noun or noun.rstrip("s") in item):
                below = lo is not None and (size < lo or (size == lo and not lo_in))
                above = hi is not None and (size > hi or (size == hi and not hi_in))
                if below or above:
                    out.append({"locator": c.locator, "clause": c.text[:300], "page": c.page, "field": field, "value": str(row[field]),
                                "why": f"written for {'sizes from ' + format(lo, 'g') if below else 'sizes up to ' + format(hi, 'g')} {unit.upper().replace('KVA', 'kVA').replace('KW', 'kW')}; "
                                       f"the schedule says this item is {size:g}"})
                    continue
        keep.append(c)
    return keep, out
