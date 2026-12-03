"""Read Word (.docx) and Excel (.xlsx) files as numbered pages of text, the same shape a PDF gives.

Word: numbering that Word adds by itself ('2.1', 'A.', '1.') is not stored as text, yet a specification cannot be cited
without it, so it is rebuilt from the file's numbering tables. Deleted tracked changes are left out, inserted ones kept.
A page here is what Word last recorded as a page; without that record the document is one page.
Excel: one sheet is one page, one row is one line. A formula whose result was never saved is said to be so, not guessed.
"""
from __future__ import annotations

import re
import zipfile
from datetime import date, datetime
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_UNPACKED = 80_000_000  # bytes; a small file that unpacks to more than this is refused
MAX_ROWS, MAX_COLS = 5000, 60
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
NO_VALUE = "(formula without a saved value)"


def _xml(z: zipfile.ZipFile, name: str):
    if name not in z.namelist():
        return None
    data = z.read(name)
    if b"<!DOCTYPE" in data[:2000] or b"<!ENTITY" in data:
        raise ValueError("the file contains XML declarations that are not accepted")
    return ET.fromstring(data)


def _open(path: str | Path) -> zipfile.ZipFile:
    try:
        z = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise ValueError(f"{Path(path).name} is not a readable Office file (old .doc/.xls files and protected files are not supported)") from None
    if sum(i.file_size for i in z.infolist()) > MAX_UNPACKED:
        z.close()
        raise ValueError(f"{Path(path).name} unpacks to more than {MAX_UNPACKED // 1_000_000} MB")
    return z


# ---------------------------------------------------------------- Word

def _roman(n: int) -> str:
    out = ""
    for v, s in ((1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"), (90, "xc"), (50, "l"), (40, "xl"), (10, "x"),
                 (9, "ix"), (5, "v"), (4, "iv"), (1, "i")):
        while n >= v:
            out, n = out + s, n - v
    return out


def _fmt(n: int, kind: str) -> str:
    if kind in ("upperLetter", "lowerLetter"):
        s = chr(ord("A") + (n - 1) % 26) * ((n - 1) // 26 + 1)
        return s if kind == "upperLetter" else s.lower()
    if kind in ("upperRoman", "lowerRoman"):
        return _roman(n).upper() if kind == "upperRoman" else _roman(n)
    return f"{n:02d}" if kind == "decimalZero" else str(n)


class _Numbering:
    def __init__(self, num, styles):
        self.levels: dict[str, dict[int, dict]] = {}
        self.styles: dict[str, tuple] = {}
        self.counts: dict[str, dict[int, int]] = {}
        val = lambda e, tag: (e.find(W + tag).get(W + "val") if e is not None and e.find(W + tag) is not None else None)
        abstract: dict[str, dict[int, dict]] = {}
        self.owner: dict[str, str] = {}
        if num is not None:
            for a in num.findall(W + "abstractNum"):
                abstract[a.get(W + "abstractNumId")] = {
                    int(lv.get(W + "ilvl")): {"start": int(val(lv, "start") or 1), "fmt": val(lv, "numFmt") or "decimal",
                                              "text": val(lv, "lvlText") or "", "style": val(lv, "pStyle")}
                    for lv in a.findall(W + "lvl")}
            for n in num.findall(W + "num"):
                nid, aid = n.get(W + "numId"), val(n, "abstractNumId")
                levels = {k: dict(v) for k, v in abstract.get(aid, {}).items()}
                restart = False
                for o in n.findall(W + "lvlOverride"):
                    s = val(o, "startOverride")
                    if s is not None and int(o.get(W + "ilvl")) in levels:
                        levels[int(o.get(W + "ilvl"))]["start"], restart = int(s), True
                self.levels[nid] = levels
                self.owner[nid] = f"num{nid}" if restart else f"abs{aid}"  # lists of one definition keep counting together
        if styles is not None:
            for s in styles.findall(W + "style"):
                np = s.find(f"{W}pPr/{W}numPr")
                self.styles[s.get(W + "styleId")] = (val(np, "numId"), val(np, "ilvl"), val(s, "basedOn"))

    def _from_style(self, sid: str | None) -> tuple[str | None, int]:
        lvl, seen = None, set()
        first = sid
        while sid and sid in self.styles and sid not in seen:
            seen.add(sid)
            n, i, base = self.styles[sid]
            lvl = lvl if lvl is not None else i
            if n:
                if lvl is None:  # the level names the style that uses it
                    lvl = next((k for k, v in self.levels.get(n, {}).items() if v.get("style") == first), 0)
                return n, int(lvl)
            sid = base
        return None, 0

    def label(self, ppr) -> str:
        nid, lvl = None, 0
        if ppr is not None:
            np, st = ppr.find(W + "numPr"), ppr.find(W + "pStyle")
            if st is not None:
                nid, lvl = self._from_style(st.get(W + "val"))
            if np is not None:
                n, i = np.find(W + "numId"), np.find(W + "ilvl")
                nid = n.get(W + "val") if n is not None else nid
                lvl = int(i.get(W + "val")) if i is not None else (lvl if n is None else 0)
        levels = self.levels.get(nid or "")
        if not levels or nid == "0" or lvl not in levels:
            return ""
        c = self.counts.setdefault(self.owner[nid], {})
        c[lvl] = c.get(lvl, levels[lvl]["start"] - 1) + 1
        for k in [k for k in c if k > lvl]:
            del c[k]
        if levels[lvl]["fmt"] == "bullet":
            return "•"
        if levels[lvl]["fmt"] == "none":
            return ""
        return re.sub(r"%(\d)", lambda m: _fmt(c.get(int(m.group(1)) - 1, levels.get(int(m.group(1)) - 1, {"start": 1})["start"]),
                                               levels.get(int(m.group(1)) - 1, {"fmt": "decimal"})["fmt"]), levels[lvl]["text"]).strip()


_BREAK = "\f"


def _para(p, num: _Numbering) -> str:
    out = []

    def walk(e):
        for x in e:
            t = x.tag
            if t in (W + "del", W + "moveFrom", W + "pPr", W + "rPr", W + "instrText") or t.endswith("}Fallback"):
                continue
            if t == W + "t":
                out.append(x.text or "")
            elif t == W + "tab":
                out.append("  ")
            elif t == W + "noBreakHyphen":
                out.append("-")
            elif t == W + "lastRenderedPageBreak" or (t == W + "br" and x.get(W + "type") == "page"):
                out.append(_BREAK)
            elif t in (W + "br", W + "cr"):
                out.append("\n")
            else:
                walk(x)
    walk(p)
    text = "".join(out)
    if not text.replace(_BREAK, "").strip():
        return text if _BREAK in text else ""
    lab = num.label(p.find(W + "pPr"))
    lead = _BREAK if text.startswith(_BREAK) else ""
    return lead + (f"{lab} " if lab else "") + text.lstrip(_BREAK)


def read_docx(path: str | Path) -> list[str]:
    with _open(path) as z:
        doc = _xml(z, "word/document.xml")
        if doc is None:
            raise ValueError(f"{Path(path).name} has no Word document inside")
        num = _Numbering(_xml(z, "word/numbering.xml"), _xml(z, "word/styles.xml"))
    lines: list[str] = []

    def blocks(parent):
        for e in parent:
            if e.tag == W + "p":
                lines.append(_para(e, num))
            elif e.tag == W + "tbl":
                for tr in e.iter(W + "tr"):
                    cells = [" ".join(_para(p, num).replace(_BREAK, "").strip() for p in tc.iter(W + "p")).strip() for tc in tr.findall(W + "tc")]
                    lines.append("  ".join(c for c in cells if c))
            elif e.tag in (W + "sdt", W + "sdtContent", W + "ins", W + "moveTo"):
                blocks(e)
    blocks(doc.find(W + "body"))
    pages = [p.strip("\n") for p in "\n".join(ln for ln in lines if ln).split(_BREAK)]
    # a hard break is followed by Word's own record of the same break: no empty pages in between
    return [p for p in pages if p.strip()] or [""]


# ---------------------------------------------------------------- Excel

def _cell(v, fmt: str) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, datetime):
        return v.date().isoformat() if v.time() == datetime.min.time() else v.isoformat(sep=" ", timespec="minutes")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, (int, float)):
        if "%" in fmt:
            return f"{round(v * 100, 6):g}%"
        n = f"{v:,.2f}".removesuffix(".00") if "$" in fmt or "#,##" in fmt else (f"{v:.10g}" if isinstance(v, float) else str(v))
        return f"${n}" if "$" in fmt else n
    return re.sub(r"\s+", " ", str(v)).strip()


def read_xlsx(path: str | Path) -> list[str]:
    import openpyxl
    _open(path).close()
    try:
        values = openpyxl.load_workbook(path, data_only=True, read_only=True)
        formulas = openpyxl.load_workbook(path, data_only=False, read_only=True)
    except Exception as e:  # openpyxl raises many kinds for damaged files
        raise ValueError(f"{Path(path).name} could not be read as an Excel file ({str(e)[:80]})") from None
    pages = []
    try:
        for ws in values.worksheets:
            lines = [f"Sheet: {ws.title}" + ("" if ws.sheet_state == "visible" else " (hidden sheet)")]
            for row, raw in zip(ws.iter_rows(max_row=MAX_ROWS, max_col=MAX_COLS), formulas[ws.title].iter_rows(max_row=MAX_ROWS, max_col=MAX_COLS)):
                cells = []
                for c, f in zip(row, raw):
                    t = _cell(c.value, str(getattr(c, "number_format", "") or ""))
                    if not t and isinstance(f.value, str) and f.value.startswith("="):
                        t = NO_VALUE
                    if t:
                        cells.append(t)
                if cells:
                    lines.append("  ".join(cells))
            if (ws.max_row or 0) > MAX_ROWS:
                lines.append(f"(only the first {MAX_ROWS} rows were read)")
            pages.append("\n".join(lines))
    finally:
        values.close()
        formulas.close()
    return pages or [""]


READERS = {".docx": read_docx, ".xlsx": read_xlsx}
