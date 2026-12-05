"""The Excel workbook a buyer works in: the bid tab, the open items and the sources, from any saved result. Code only.

Totals on the bid tab are live formulas, so changing an adjustment changes the leveled total. Text from documents is always
written as text, never as a formula. The reviewer's own decisions are included beside the agent's.
"""
from __future__ import annotations

import io

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L

HEAD = PatternFill("solid", fgColor="1F3A5F")
FILL = {k: PatternFill("solid", fgColor=c) for k, c in (("included", "DFF3E4"), ("complies", "DFF3E4"), ("excluded", "F8D7DA"), ("deviates", "F8D7DA"),
                                                        ("qualified", "FFF0CC"), ("alternate", "FFF0CC"), ("silent", "E7E9ED"), ("missing", "E7E9ED"),
                                                        ("unclear", "FFF0CC"))}
MONEY = '"$"#,##0'


def money_format(currency: str | None) -> str:
    return {"INR": '"₹"#,##0', "EUR": '"€"#,##0', "GBP": '"£"#,##0', "JPY": '"¥"#,##0'}.get(str(currency or "USD").upper(), MONEY)


def _put(ws, row: int, col: int, v, fmt: str = "", formula: bool = False):
    c = ws.cell(row=row, column=col)
    if isinstance(v, str) and not formula:
        c.value, c.data_type = "".join(ch for ch in v if ch in "\n\t" or ord(ch) >= 32)[:32000], "s"
    else:
        c.value = v
    if fmt:
        c.number_format = fmt
    c.alignment = Alignment(vertical="top", wrap_text=True)
    return c


def _header(ws, row: int, names: list[str], widths: list[int]):
    for i, (n, w) in enumerate(zip(names, widths), 1):
        c = _put(ws, row, i, n)
        c.font, c.fill = Font(bold=True, color="FFFFFF"), HEAD
        ws.column_dimensions[L(i)].width = w


def _bid_tab(wb: Workbook, res: dict, lb: dict, comparison: list[dict]) -> None:
    ws = wb.create_sheet("Bid tab")
    bids, scope = list(lb["matrix"]), lb["scope"]
    decision = (res["result"].get("decision") if res["tool"] == "run_package_review" else lb["award"]) or {}
    _put(ws, 1, 1, f"Bid tab: {lb.get('package') or ''}").font = Font(bold=True, size=14)
    _put(ws, 2, 1, str(decision.get("why") or ""))
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=2 + len(bids))
    ws.row_dimensions[2].height = 48
    _header(ws, 4, ["Item", "Scope"] + bids, [9, 46] + [20] * len(bids))
    r = 5

    def line(label: str, values: list, fmt: str | list[str] = "", bold: bool = False, formula: bool = False):
        nonlocal r
        _put(ws, r, 2, label).font = Font(bold=True)
        for i, v in enumerate(values):
            cell_fmt = fmt[i] if isinstance(fmt, list) else fmt
            c = _put(ws, r, 3 + i, v, cell_fmt, formula and isinstance(v, str))
            c.font = Font(bold=bold)
        r += 1
        return r - 1
    line("Offered product", [(lb.get("products") or {}).get(b) or "" for b in bids])
    currencies = [lb["leveling"][b].get("currency") or "USD" for b in bids]
    line("Currency", currencies)
    base = line("Base price", [lb["leveling"][b].get("base") if lb["leveling"][b].get("base") is not None else "not given" for b in bids], [money_format(c) for c in currencies])
    first = r
    for s in scope:
        _put(ws, r, 1, s["id"])
        _put(ws, r, 2, s["item"])
        for i, b in enumerate(bids):
            st = lb["matrix"][b].get(s["id"], "")
            add = (lb["leveling"][b].get("adjustments") or {}).get(s["id"])
            # included items add nothing; an open item without an amount stays text so nobody reads it as zero
            c = _put(ws, r, 3 + i, add if add is not None else st, money_format(currencies[i]) if add is not None else "")
            if st in FILL:
                c.fill = FILL[st]
        r += 1
    last = r - 1
    line("Leveled total", [f"={L(3 + i)}{base}+SUM({L(3 + i)}{first}:{L(3 + i)}{last})" if lb["leveling"][b].get("base") is not None and not lb["leveling"][b].get("unpriced_scope") else "not ranked: no comparable price"
                           for i, b in enumerate(bids)], [money_format(c) for c in currencies], bold=True, formula=True)
    ranked = lb["award"].get("ranked") or []
    line("Price rank", [ranked.index(b) + 1 if b in ranked else "-" for b in bids])
    lt = lb.get("lead_time") or {}
    weeks = lambda x: "not given" if not x or x.get("min_weeks") is None else (
        f"{x['min_weeks']:g} to {x['max_weeks']:g} weeks" if x.get("max_weeks") not in (None, x["min_weeks"]) else f"{x['min_weeks']:g} weeks")
    line("Delivery time offered", [weeks(lt.get(b)) for b in bids])
    line("Commercial terms to note", ["\n".join(t.get("note") or t.get("quote") or "" for t in (lb.get("terms") or {}).get(b) or [] if t.get("risk")) for b in bids])
    by = {c["bid"]: c for c in comparison}
    if by:
        line("Product against the spec", [by.get(b, {}).get("submittal") or "" for b in bids])
        line("Typical arrival (P50)", [by.get(b, {}).get("arrival_P50") or "-" for b in bids])
        line("Chance late", [by[b]["p_late"] if by.get(b, {}).get("p_late") is not None else "-" for b in bids], "0%")
        line("Delivery risk", [by.get(b, {}).get("delivery_risk") or "unknown" for b in bids])
        line("Award blockers", ["\n".join(by.get(b, {}).get("blockers") or []) or "none" for b in bids])
        line("Who acts next", [by.get(b, {}).get("next_action") or "" for b in bids])
        if decision.get("pursue"):
            _put(ws, r + 1, 2, "Advance for human approval" if decision.get("recommend") else "Pursue for clarification")
            _put(ws, r + 1, 3, str(decision.get("pursue_reason") or ""))
    ws.freeze_panes = "C5"


def build(res: dict, reviews: dict | None = None, project: str = "") -> bytes:
    """A ToolResult as a dict (as saved) -> .xlsx bytes."""
    reviews = reviews or {}
    wb = Workbook()
    wb.remove(wb.active)
    R = res.get("result") or {}
    lb = R if res["tool"] == "level_bids" else ((R.get("parts") or {}).get("level_bids"))
    if lb and lb.get("matrix"):
        _bid_tab(wb, res, lb, R.get("comparison") or [])

    ws = wb.create_sheet("Open items")
    _header(ws, 1, ["Finding", "Question or item", "Agent says", "Confidence", "Why", "Who acts next", "Source quotes", "Your decision", "Your note"],
            [18, 44, 12, 11, 52, 38, 60, 15, 30])
    everything = wb.create_sheet("All findings")
    _header(everything, 1, ["Finding", "Item", "Agent says", "Confidence", "Needs a person", "Why", "Document", "Page", "Place", "Exact quote"],
            [18, 44, 12, 11, 14, 52, 26, 7, 20, 70])
    a = b = 2
    for f in res.get("findings") or []:
        cites = f.get("citations") or []
        rv = reviews.get(f["id"]) or {}
        if f.get("needs_human"):
            quotes = "\n".join(f"{c['doc_id']} p.{c['page']}: \"{c['quote']}\"" for c in cites)
            for i, v in enumerate([f["id"], f["claim"], f["status"], f["confidence"], f.get("why", ""), (f.get("data") or {}).get("next_action") or "", quotes,
                                   rv.get("decision") or "", rv.get("note") or ""], 1):
                c = _put(ws, a, i, v, "0%" if i == 4 else "")
                if i == 3 and v in FILL:
                    c.fill = FILL[v]
            a += 1
        for c0 in cites or [{}]:
            for i, v in enumerate([f["id"], f["claim"], f["status"], f["confidence"], "yes" if f.get("needs_human") else "no", f.get("why", ""),
                                   c0.get("doc_id", "no source"), c0.get("page", ""), c0.get("locator", ""), c0.get("quote", "")], 1):
                _put(everything, b, i, v, "0%" if i == 4 else "")
            b += 1
    for w in (ws, everything):
        w.freeze_panes = "B2"
        w.auto_filter.ref = w.dimensions
    drafts = R.get("follow_ups") or []
    if drafts:
        wd = wb.create_sheet("Draft messages")
        _header(wd, 1, ["To", "Subject", "Message (check it, then send it yourself)"], [28, 48, 110])
        for i, d in enumerate(drafts, 2):
            for j, k in enumerate(("to", "subject", "body"), 1):
                _put(wd, i, j, str(d.get(k) or ""))
    wb.properties.creator, wb.properties.title = "Amber procurement specialists", project or str(R.get("package") or res["tool"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
