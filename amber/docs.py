"""Load documents into numbered pages of text, so every claim can cite a page."""
from __future__ import annotations

import hashlib
import json
import re
import copy
from collections import Counter, OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

import pymupdf

from . import layout as layout_reading
from . import office

MIN_TEXT_CHARS = 40  # below this a page is treated as scanned (image only)
CACHE = Path(__file__).resolve().parents[1] / ".cache" / "ocr"
_PDF_PAGES: OrderedDict[tuple[str, bool], list[Page]] = OrderedDict()
_PDF_PAGES_LIMIT = 32


@dataclass
class Page:
    number: int  # 1-based
    text: str
    ocr: bool = False
    raw: str = ""  # the same text in the PDF's own order, which keeps columns apart (empty for scans and text files)
    layout: str = ""  # layout-aware reading (columns apart, table rows together); only when that reading is on
    partial_scan: bool = False  # repeated digital header with an image-only body


@dataclass
class Document:
    doc_id: str
    path: str
    pages: list[Page] = field(default_factory=list)
    commitment: bool = False  # a supplier's own bid or reply (read for what it commits to), not a datasheet
    sha256: str = ""

    @property
    def scanned_pages(self) -> list[int]:
        return [p.number for p in self.pages
                if not p.ocr and (len(p.text.strip()) < MIN_TEXT_CHARS or p.partial_scan)]

    def page(self, number: int) -> Page | None:
        return self.pages[number - 1] if 1 <= number <= len(self.pages) else None

    def text(self) -> str:
        return "\n".join(f"[page {p.number}]\n{p.text}" for p in self.pages)


def doc_id_for(path: str | Path) -> str:
    stem = Path(path).stem.lower()
    return re.sub(r"[^a-z0-9]+", "-", stem).strip("-")[:48]


TEXT_SUFFIXES = {".txt", ".md", ".eml", ".csv"}


def _sha(path: Path) -> str:
    """Saved readings are looked up by this hash. A text file is the same document whichever line endings a checkout
    gave it, so those are hashed with plain newlines."""
    if path.suffix.lower() in TEXT_SUFFIXES:
        return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


_MAYBE_RAISED = re.compile(r"\d\s?0\s?[CF]\b")


def _raised_degrees(pg: "pymupdf.Page") -> list[tuple[str, str]]:
    """Degree signs typed as a raised '0' ('115' + small raised '0' + 'C'). Plain text turns them into 1150C, ten times
    the temperature. Returns (number, C or F) for each one the page's own layout shows is raised."""
    out = []
    for b in pg.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            sp = ln["spans"]
            for a, z, c in zip(sp, sp[1:], sp[2:]):
                num, unit = re.search(r"(\d[\d.,]*)\s*$", a["text"]), re.match(r"\s*([CF])\b", c["text"])
                raised = z["flags"] & 1 or (z["size"] < 0.85 * a["size"] and z["origin"][1] < a["origin"][1] - 1)
                if z["text"].strip() == "0" and raised and num and unit:
                    out.append((num.group(1), unit.group(1)))
    return out


def _fix_degrees(text: str, raised: list[tuple[str, str]]) -> str:
    for (num, u), n in Counter(raised).items():  # only as many as were seen raised: a true '1150 C' elsewhere stays
        text = re.sub(rf"(?<![\d.,]){re.escape(num)}\s?0\s?{u}\b", f"{num}°{u}", text, count=n)
    return text


def load(path: str | Path, doc_id: str | None = None, ocr=None) -> Document:
    """Load a PDF, a Word (.docx) or Excel (.xlsx) file, or a .txt/.md/.eml as one page.

    `ocr` is an optional callable(page_png_bytes) -> str used for scanned pages. Results are cached
    on disk by file hash and page number, so a document is only OCR'd once.
    """
    path = Path(path)
    doc = Document(doc_id=doc_id or doc_id_for(path), path=str(path), sha256=_sha(path))
    if path.suffix.lower() in {".txt", ".md", ".eml"}:
        doc.pages = [Page(1, path.read_text(encoding="utf-8", errors="replace"))]
        return doc
    if path.suffix.lower() in office.READERS:
        doc.pages = [Page(i, t) for i, t in enumerate(office.READERS[path.suffix.lower()](path), 1)]
        return doc
    # Case resume reopens the same large datasheets in several steps. Reuse only
    # completed digital readings; OCR callbacks have their own page cache below.
    layout_on = layout_reading.enabled()
    cache_key = (doc.sha256, layout_on)
    if ocr is None and cache_key in _PDF_PAGES:
        _PDF_PAGES.move_to_end(cache_key)
        doc.pages = copy.deepcopy(_PDF_PAGES[cache_key])
        return doc
    pdf = pymupdf.open(path)
    pages = []
    for i, pg in enumerate(pdf, 1):
        text = pg.get_text("text", sort=True)
        raw = pg.get_text("text")
        if _MAYBE_RAISED.search(text) or _MAYBE_RAISED.search(raw):
            raised = _raised_degrees(pg)
            text, raw = _fix_degrees(text, raised), _fix_degrees(raw, raised)
        pages.append(Page(i, text, raw=raw))

    # Some scan workflows add a real text header to every page and place the
    # specification body in a non-extractable page form. A simple character
    # threshold calls that page readable. Repeated, short header-only text is a
    # stronger general signal: mask page numbers and compare across the document.
    signatures = [re.sub(r"\d+", "#", re.sub(r"\s+", " ", p.text)).strip() for p in pages]
    repeated = Counter(s for s in signatures if s and len(s) < 500)
    threshold = max(3, len(pages) // 2)
    for page, sig in zip(pages, signatures):
        page.partial_scan = repeated.get(sig, 0) >= threshold

    for page, pg in zip(pages, pdf):
        if (len(page.text.strip()) < MIN_TEXT_CHARS or page.partial_scan) and ocr is not None:
            try:
                page.text, page.ocr = _ocr_cached(doc.sha256, page.number, pg, ocr), True
            except Exception:  # OCR unavailable: the page stays unread and is reported as such
                pass
    doc.pages = pages
    if layout_on:
        texts = layout_reading.pages(path, doc.sha256, len(doc.pages))
        for page, text in zip(doc.pages, texts or []):
            if not page.ocr and len(page.text.strip()) >= MIN_TEXT_CHARS:
                page.layout = text
    if ocr is None:
        _PDF_PAGES[cache_key] = copy.deepcopy(doc.pages)
        _PDF_PAGES.move_to_end(cache_key)
        if len(_PDF_PAGES) > _PDF_PAGES_LIMIT:
            _PDF_PAGES.popitem(last=False)
    return doc


def _ocr_cached(sha: str, number: int, pg: "pymupdf.Page", ocr) -> str:
    CACHE.mkdir(parents=True, exist_ok=True)
    tag = getattr(ocr, "cache_tag", "ocr")  # which engine read it, so engines never mix silently
    f = CACHE / f"{sha[:16]}-p{number}-{tag}.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))["text"]
    prefer = getattr(ocr, "prefer_cached", None)  # cache-only reader: any engine's earlier reading, never a new call
    if prefer is not None:
        for t in prefer:
            g = CACHE / f"{sha[:16]}-p{number}-{t}.json"
            if g.exists():
                return json.loads(g.read_text(encoding="utf-8"))["text"]
    png = pg.get_pixmap(dpi=200).tobytes("png")
    text = ocr(png) or ""
    f.write_text(json.dumps({"text": text}), encoding="utf-8")
    return text
