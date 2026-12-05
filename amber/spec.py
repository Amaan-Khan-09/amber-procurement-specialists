"""Split a CSI-format specification (PART 1/2/3, 2.1, A., 1., a., 1)) into numbered clauses.

Works on any spec PDF, not just ours: repeated page headers/footers are found statistically and
removed, and outline markers are recognised whether they sit on their own line or inline.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from .docs import Document


def unapplied_addenda(doc: Document) -> list[tuple[int, str]]:
    """Flag amendment text: the clause parser does not reconcile it with the base spec."""
    return [(page.number, line.strip()) for page in doc.pages for line in page.text.splitlines()
            if re.search(r"\baddend(?:um|a)\b", line, re.I)]

# outline levels, outermost first
LEVELS = [
    ("part", re.compile(r"^PART\s+(\d)\b")),
    ("article", re.compile(r"^(\d\.\d{1,2})\s+(?=[A-Z])")),
    ("upper", re.compile(r"^([A-Z])\.\s")),
    ("num", re.compile(r"^(\d{1,2})\.\s")),
    ("lower", re.compile(r"^([a-z])\.\s")),
    ("paren", re.compile(r"^(\d{1,2})\)\s")),
]


@dataclass
class Clause:
    locator: str  # e.g. "2.1.C.1"
    title: str  # e.g. "System Capacity" (text before the first colon, if short)
    text: str
    page: int
    part: int | None

    def cite_label(self) -> str:
        return f"{self.locator} ({self.title})" if self.title else self.locator


def _boilerplate(doc: Document) -> set[str]:
    """Lines that repeat on at least half the pages (headers, footers), with digits masked."""
    if len(doc.pages) < 3:
        return set()
    seen = Counter()
    for p in doc.pages:
        for line in {re.sub(r"\d+", "#", l.strip()) for l in p.text.splitlines() if l.strip()}:
            seen[line] += 1
    return {l for l, n in seen.items() if n >= max(3, len(doc.pages) // 2)}


def _lines(doc: Document):
    skip = _boilerplate(doc)
    for p in doc.pages:
        pending = ""
        for raw in p.text.splitlines():
            line = raw.strip()
            if not line or re.sub(r"\d+", "#", line) in skip:
                continue
            # a marker alone on its line ("A.") belongs to the next line
            if re.fullmatch(r"(?:PART\s+\d|\d\.\d{1,2}|[A-Z]\.|\d{1,2}\.|[a-z]\.|\d{1,2}\))", line):
                pending = line + " "
                continue
            yield p.number, pending + line
            pending = ""


def _marker(line: str):
    for depth, (name, rx) in enumerate(LEVELS):
        m = rx.match(line)
        if m:
            return depth, m.group(1)
    return None


def _ordinal(key: str) -> int:
    return int(key) if key.isdigit() else ord(key.lower()) - ord("a") + 1


def _plausible(depth: int, key: str, path: dict[int, str]) -> bool:
    """A list marker must start a list (1, A, a) or continue it (next item, or one skipped where an
    option was deleted). Stops "Division\\n22. Engine..." from becoming a clause numbered 22."""
    if depth < 2:
        return True
    n = _ordinal(key)
    if n == 1:
        return True
    prev = path.get(depth)
    return prev is not None and 1 <= n - _ordinal(prev) <= 2


def parse(doc: Document) -> list[Clause]:
    clauses: list[Clause] = []
    path: dict[int, str] = {}
    part: int | None = None
    cur: dict | None = None

    def close():
        if cur and cur["text"].strip():
            text = re.sub(r"\s+", " ", cur["text"]).strip()
            m = re.match(r"^\S+\s+([^:.]{2,60}):", text)
            clauses.append(Clause(cur["loc"], m.group(1).strip() if m else "", text, cur["page"], cur["part"]))

    for page, line in _lines(doc):
        source_line = line
        # Some short specifications print the full locator on each row
        # ("2.2.A Minimum ...") without a separate 2.2 article heading.
        flat = re.match(r"^(\d\.\d{1,2})\.([A-Z])\.?(?:\s+|$)", line)
        if flat:
            if path.get(1) != flat.group(1):
                path[1] = flat.group(1)
                for d in list(path):
                    if d > 1:
                        del path[d]
            line = flat.group(2) + ". " + line[flat.end():]
        mk = _marker(line)
        if mk and not _plausible(mk[0], mk[1], path):
            mk = None
        if mk:
            depth, key = mk
            if depth == 0:
                part = int(key)
            # a deeper marker can't appear before its parent level exists, except articles
            path[depth] = key
            for d in list(path):
                if d > depth:
                    del path[d]
            close()
            loc = ".".join(path[d] for d in sorted(path) if d >= 1) or f"PART {part}"
            cur = {"loc": loc, "text": source_line, "page": page, "part": part}
        elif cur is not None:
            cur["text"] += " " + line
    close()
    return clauses


_HEADING_ONLY = re.compile(r"^\s*PART\s+\d+\s*(?:[-–—:.]+\s*)?(?:GENERAL|PRODUCTS?|EXECUTION)?\s*$", re.I)


_REQUIRES = re.compile(r"\b(?:shall|must|provide|furnish|include|comply|not|minimum|maximum|or\s+equal)\b|\d|[:;]", re.I)


def is_title(c: Clause, nxt: Clause | None) -> bool:
    """'2.01 MANUFACTURERS' is a title: a few words, nothing required, and its own clauses follow right under it.
    A title with no clause beneath it is kept, so no requirement can disappear this way."""
    body = re.sub(r"^\S+\s+", "", c.text).strip()
    words = re.findall(r"[A-Za-z][A-Za-z&/,'-]*", body)
    article = re.fullmatch(r"\d\.\d{1,2}", c.locator) is not None
    # Equipment tags in an article heading (for example "TAG AC-1") contain
    # digits, but do not turn that heading into a product requirement.
    if (article and nxt is not None and nxt.locator.startswith(c.locator + ".")
            and body.isupper() and not re.search(r"\b(?:shall|must|provide|furnish|include|comply)\b", body, re.I)):
        return True
    if nxt is None or not nxt.locator.startswith(c.locator + ".") or not 1 <= len(words) <= 8 or _REQUIRES.search(body):
        return False
    return body.isupper() or (article and not body.endswith("."))


_ONE_OF = re.compile(r"\b(?:one\s+(?:\(\d\)\s+)?of\s+the\s+following|any\s+(?:one\s+)?of\s+the\s+following|the\s+following\s+manufacturers?|"
                     r"following\s+(?:acceptable\s+|approved\s+)?manufacturers?)\b[^.]*[:.]?\s*$", re.I)
_LEAD_IN = re.compile(r"^\S+\s+[^:.;]{2,90}:\s*$")


def _children(c: Clause, all_: list[Clause]) -> list[Clause]:
    return [x for x in all_ if x.locator.startswith(c.locator + ".")]


def fold_lists(clauses: list[Clause]) -> list[Clause]:
    """'Provide products by one of the following:' and the names under it are ONE requirement, not six: the names are joined
    to it. A lead-in that ends in a colon and states nothing itself ('Energy Efficiency for Units 15 kVA and Larger:') is
    left out, because every clause beneath it is checked. Each clause beneath keeps the lead-in as its context."""
    out, skip = [], set()
    for c in clauses:
        if id(c) in skip:
            continue
        kids = [k for k in _children(c, clauses) if id(k) not in skip]
        if kids and _ONE_OF.search(c.text) and len(kids) <= 20 and all(len(k.text) <= 160 for k in kids):
            skip.update(id(k) for k in kids)
            out.append(Clause(c.locator, c.title, " ".join([c.text] + [k.text for k in kids]), c.page, c.part))
        elif kids and _LEAD_IN.match(c.text) and not re.search(r"\b(?:shall|must|provide|furnish|comply)\b", c.text, re.I):
            continue
        else:
            out.append(c)
    return out


def products(clauses: list[Clause]) -> list[Clause]:
    """PART 2 clauses: the ones a submittal is checked against (skipping the PART 2 line and bare article titles)."""
    part2 = [c for c in clauses if c.part == 2 and not (c.locator == "PART 2" and _HEADING_ONLY.match(c.text))]
    return fold_lists([c for c, nxt in zip(part2, part2[1:] + [None]) if not is_title(c, nxt)])
