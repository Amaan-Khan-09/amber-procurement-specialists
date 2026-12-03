"""discover_vendors and prequalify_vendors on a user's own files (no Project Alpha data is involved).

discover(): a vendor list (CSV) and, optionally, the specification. Code only. A vendor is set aside only for a reason in
its own row; the others are ranked on points the buyer can check. Required columns: name, manufacturers, product_classes.
Optional: vendor_id, max_size, sells_new, branch_miles_to_site, on_time_24mo.

prequalify(): the supplier's documents and the buyer's own criteria (CSV: id, text, kind, op, value, ask). Kinds:
numeric (op and value), date (value 'need_date' or YYYY-MM-DD), attached, owner_check. The model reads; code finds the
words on the page, takes the value from those words and decides. Anything it cannot settle is asked, never assumed.
"""
from __future__ import annotations

import csv
import re
from datetime import date
from pathlib import Path

from . import checks, docs, spec, vendors
from .llm import LLM
from .schema import Citation, Finding, RunInfo, ToolResult, Verdict
from .verify import verify

NEAR_MILES = 150
KINDS = ("numeric", "date", "attached", "owner_check")
_MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def _rows(path: str | Path, required: tuple[str, ...]) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        missing = [c for c in required if c not in (rd.fieldnames or [])]
        if missing:
            raise ValueError(f"{Path(path).name} needs the columns {', '.join(required)}; missing: {', '.join(missing)}")
        rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in rd]
    if not rows:
        raise ValueError(f"{Path(path).name} has no rows")
    return rows


def _row_cite(path: str | Path, i: int, r: dict, fields: list[str]) -> Citation:
    return Citation(doc_id=docs.doc_id_for(path), page=i, locator=f"row {i}", match="record",
                    quote="; ".join(f"{f}={r[f]}" for f in fields if r.get(f)))


def _list(s: str) -> list[str]:
    return [x.strip() for x in re.split(r"[;|]", s) if x.strip()]


def _float(s: str) -> float | None:
    try:
        return float(s.replace(",", "").rstrip("%"))
    except ValueError:
        return None


def named_makers(spec_path: str | Path, makers: list[str]) -> tuple[dict[str, Citation], bool]:
    """Which of these manufacturers the specification names in a clause about manufacturers -> (name: quote, has such a clause)."""
    doc = docs.load(spec_path)
    cl = spec.parse(doc)
    heads = [c.locator for c in cl if re.search(r"\bmanufacturers?\b", f"{c.title} {c.text[:80]}", re.I)]
    about = [c for c in cl if any(c.locator == h or c.locator.startswith(h + ".") for h in heads)]
    out = {}
    for m in makers:
        for c in about:
            if re.search(rf"(?<!\w){re.escape(m)}(?!\w)", c.text, re.I):
                line = next((s.strip() for s in re.split(r"(?<=[.;:])\s|\n", c.text) if m.lower() in s.lower()), c.text)
                cite = verify(doc, line[:200], c.page, locator=c.locator)
                if cite:
                    out[m] = cite
                    break
    return out, bool(about)


def discover(directory: str | Path, equipment_class: str, size: float | None = None, spec_path: str | Path | None = None) -> ToolResult:
    rows = _rows(directory, ("name", "manufacturers", "product_classes"))
    want = equipment_class.strip().lower()
    if not want:
        raise ValueError("equipment_class is required, written as in the vendor list's product_classes column")
    named, has_list = named_makers(spec_path, sorted({m for r in rows for m in _list(r["manufacturers"])})) if spec_path else ({}, False)
    keep, findings = [], []
    for i, r in enumerate(rows, start=2):
        vid = r.get("vendor_id") or f"row{i}"
        classes, makers = [c.lower() for c in _list(r["product_classes"])], _list(r["manufacturers"])
        biggest = _float(r.get("max_size", ""))
        why = None
        if want not in classes:
            why = f"the list does not say it supplies {equipment_class} (product classes: {r['product_classes'] or 'none'})"
        elif r.get("sells_new", "").lower() in ("no", "n", "false"):
            why = "does not sell new equipment"
        elif size is not None and biggest is not None and biggest < size:
            why = f"largest size supplied is {biggest:g}; {size:g} is required"
        cite = _row_cite(directory, i, r, ["name", "manufacturers", "product_classes", "max_size", "sells_new",
                                           "branch_miles_to_site", "on_time_24mo"])
        if why:
            findings.append(Finding(id=f"F-vendor-{vid}", claim=f"set aside: {r['name']}", status=Verdict.deviates, confidence=0.9,
                                    citations=[cite], why=why, data={"vendor_id": vid, "excluded": True}))
            continue
        pts, reasons, cites = 0.0, [], [cite]
        hit = next((m for m in makers if m in named), None)
        if hit:
            pts += 2
            reasons.append(f"+2 {hit} is named by the specification ({named[hit].locator})")
            cites.append(named[hit])
        elif has_list:
            reasons.append("+0 none of its manufacturers is named in the specification's manufacturer clause: an engineer decides")
        else:
            reasons.append("+0 no manufacturer clause was read" + ("" if spec_path else " (no specification given)"))
        miles, ontime = _float(r.get("branch_miles_to_site", "")), _float(r.get("on_time_24mo", ""))
        if miles is not None and miles <= NEAR_MILES:
            pts += 1
            reasons.append(f"+1 service branch {miles:g} miles from site")
        elif miles is None:
            reasons.append("+0 no service distance on record")
        if ontime is not None:
            ontime = ontime / 100 if ontime > 1 else ontime
            pts += round(2 * ontime - 1, 2)
            reasons.append(f"{2 * ontime - 1:+.2f} on-time deliveries {ontime:.0%}")
        else:
            reasons.append("+0 no delivery history on record")
        if size is not None and biggest is None:
            reasons.append("+0 largest size not on record: ask")
        person = has_list and not hit
        keep.append((pts, vid, r["name"], makers, reasons, cites, person or (size is not None and biggest is None)))
    keep.sort(key=lambda k: (-k[0], k[2]))
    ranked = []
    for n, (pts, vid, name, makers, reasons, cites, person) in enumerate(keep, 1):
        ranked.append({"rank": n, "vendor_id": vid, "name": name, "points": round(pts, 2), "reasons": reasons, "needs_engineer": person})
        findings.insert(n - 1, Finding(id=f"F-vendor-{vid}", claim=f"#{n} {name} ({', '.join(makers)}): {pts:.2f} points",
                                       status=Verdict.unclear if person else Verdict.complies, confidence=0.6 if person else 0.8,
                                       needs_human=person, citations=cites, why="; ".join(reasons),
                                       data={"vendor_id": vid, "rank": n, "points": round(pts, 2)}))
    return ToolResult(tool="discover_vendors", findings=findings, run=RunInfo(),
                      result={"equipment_class": equipment_class, "size": size, "ranked": ranked, "vendors_read": len(rows),
                              "note": "Only vendors in the list you gave are considered. A place on this list is not an approval."}).finalize()


# ---------------------------------------------------------------- pre-qualification

def _amounts(text: str) -> list[float]:
    """Numbers as written, with 'million' and 'thousand' applied ('$2 million' is 2,000,000)."""
    out = []
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(million|thousand|mn?\b|k\b)?", text, re.I):
        unit = (m.group(2) or "").lower()
        out.append(float(m.group(1).replace(",", "")) * (1e6 if unit.startswith("m") else 1e3 if unit else 1))
    return out


def _dates(text: str) -> list[date] | None:
    """Every date in the text; None when one could be read two ways (03/04/2027)."""
    out = []
    if re.search(r"\b\d{1,2}[/.]\d{1,2}[/.](?:20)?\d\d\b", text):
        return None
    for y, m, d in re.findall(r"\b(20\d\d)-(\d\d)-(\d\d)\b", text):
        out.append((int(y), int(m), int(d)))
    for d, m, y in re.findall(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]{3,9})\.?,?\s+(20\d\d)\b", text):
        out.append((int(y), _MONTHS.get(m[:3].lower(), 0), int(d)))
    for m, d, y in re.findall(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d\d)\b", text):
        out.append((int(y), _MONTHS.get(m[:3].lower(), 0), int(d)))
    try:
        return [date(*t) for t in out]
    except ValueError:
        return None


def decide(c: dict, item: dict | None, doc: docs.Document, need: date | None, as_of: date) -> dict:
    """One criterion against what the model reported. 'meets' and 'fails' only from words found on the page."""
    if c["kind"] in ("attached", "owner_check"):
        return vendors._decide({**c, "text": c["text"]}, item, doc, need or as_of, as_of, None)
    out = {"criterion": c["id"], "text": c["text"], "status": "needs_verification", "citations": [], "why": ""}
    q = str((item or {}).get("quote") or "")
    cite = verify(doc, q, (item or {}).get("page")) if q else None
    if not cite:
        out["why"] = f"reported words not found on the page ({q[:60]!r})" if q else "not stated in the documents received"
        return out
    out["citations"] = [cite.model_dump(mode="json")]
    if c["kind"] == "date":
        limit = need if c["value"] == "need_date" else date.fromisoformat(c["value"])
        found = _dates(cite.quote)
        if found and len(found) == 2 and re.search(r"\b(?:from|valid|between)\b.*\b(?:to|until|through|and)\b", cite.quote, re.I):
            found = [max(found)]  # 'valid from A to B': B is the day it ends
        if limit is None:
            out["why"] = "give need_on_site to check this date"
        elif not found or len(set(found)) > 1:
            out["why"] = f"one clear date is needed; the document says {cite.quote[:90]!r}"
        elif found[0] >= limit:
            out.update(status="meets", why=f"{found[0]} is on or after {limit}")
        else:
            out["why"] = f"{found[0]} is before {limit}: a renewal is needed"
        return out
    need_v = float(str(c["value"]).replace(",", ""))
    said = _amounts(str((item or {}).get("value") or ""))
    there = _amounts(cite.quote)
    if len(said) != 1 or said[0] not in there:
        out["why"] = f"the value {(item or {}).get('value')!r} is not in its own quote {cite.quote[:90]!r}"
        return out
    ok = lambda v: v >= need_v if c["op"] == ">=" else v <= need_v if c["op"] == "<=" else v == need_v
    # two amounts in one line ('$1,000,000 per occurrence / $3,000,000 aggregate'): which one counts is a reading, not a fact
    if any(ok(v) != ok(said[0]) for v in there) and len(set(there)) > 1:
        out["why"] = f"several numbers in one line and they do not agree on the answer: {cite.quote[:110]!r}"
        return out
    out.update(status="meets" if ok(said[0]) else "fails",
               why=f"{said[0]:,g} {'meets' if ok(said[0]) else 'does not meet'} {c['op']} {need_v:,g}")
    return out


def load_criteria(path: str | Path) -> list[dict]:
    out = _rows(path, ("id", "text", "kind"))
    for i, c in enumerate(out, start=2):
        c["kind"], c["_row"] = c["kind"].lower(), i
        c["ask"] = c.get("ask") or c["text"]
        if c["kind"] not in KINDS:
            raise ValueError(f"criteria row {i}: kind must be one of {', '.join(KINDS)}")
        if c["kind"] == "numeric" and (c.get("op") not in (">=", "<=", "==") or _float(c.get("value", "")) is None):
            raise ValueError(f"criteria row {i}: a numeric criterion needs op (>=, <= or ==) and a number in value")
        if c["kind"] == "date" and c.get("value") != "need_date":
            try:
                date.fromisoformat(c.get("value", ""))
            except ValueError:
                raise ValueError(f"criteria row {i}: a date criterion needs value need_date or YYYY-MM-DD") from None
    if len({c["id"] for c in out}) != len(out):
        raise ValueError("criteria ids must be unique")
    return out


def prequalify(packets: dict[str, str], criteria_path: str | Path, as_of: str, need_on_site: str | None = None,
               llm: LLM | None = None) -> ToolResult:
    criteria = load_criteria(criteria_path)
    today, need = date.fromisoformat(as_of), date.fromisoformat(need_on_site) if need_on_site else None
    llm = llm or LLM()
    asks = "\n".join(f"{c['id']}: {c['ask']}" for c in criteria)
    findings, summary = [], {}
    for name, path in packets.items():
        doc = docs.load(path)
        text = "\n\n".join(f"[page {p.number}]\n{p.text}" for p in doc.pages)
        reading = llm.json(vendors.PREQUAL_SYSTEM, f"Criteria:\n{asks}\n\nDocuments:\n{text[:14000]}", max_tokens=2500,
                           purpose=f"read pre-qualification documents of {name}")
        got = {}
        for c in criteria:
            item = reading.get(c["id"])
            r = decide(c, item if isinstance(item, dict) else None, doc, need, today)
            if r["status"] == "needs_verification" and not r["citations"] and len(text) > 14000:
                r["why"] += " (only the first part of a long document was read)"
            got[c["id"]] = r["status"]
            owner = r.get("route") == "engineer"
            done = r["status"] != "needs_verification"
            rule = _row_cite(criteria_path, c["_row"], c, ["id", "text", "op", "value"])
            findings.append(Finding(id=f"F-prequal-{name}-{c['id']}", claim=f"{name} {c['id']}: {c['text']}",
                                    status={"meets": Verdict.complies, "fails": Verdict.deviates}.get(r["status"], Verdict.unclear),
                                    confidence=0.85 if done else 0.5, needs_human=not done,
                                    citations=[rule] + [Citation(**x) for x in r["citations"]], why=r["why"],
                                    data={"vendor": name, "criterion": c["id"], "status": r["status"],
                                          "route": "engineer" if owner else "decide" if done else "ask_supplier"}))
        st = list(got.values())
        summary[name] = {"criteria": got, "overall": "fails" if "fails" in st else "needs verification" if "needs_verification" in st
                         else "meets every criterion checked"}
    return ToolResult(tool="prequalify_vendors", findings=findings,
                      result={"vendors": summary, "note": "The criteria are the buyer's own. Nothing here approves a vendor: a person decides."},
                      run=RunInfo(models=llm.meter.models(), steps=llm.meter.steps)).finalize()
