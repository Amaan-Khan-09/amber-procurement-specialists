"""assess_delivery_risk: when will each long-lead item really arrive, and which ones will make us late?

No model calls: forecasting is done in code from cited evidence, so every number can be traced.
  1. evidence   published lead-time ranges for the item's class and size (data/leadtime_sources), each a
                weighted uniform range; a vendor's own quote for this order weighs most. A source whose range
                sits far from the others is kept but flagged as dissent and down-weighted.
  2. timeline   order date (or today + procurement time if not ordered) + submittal cycle when the lead
                time counts from approval (+ a resubmittal cycle if the submittal check found deviations)
  3. forecast   P10 / P50 / P90 arrival dates from the weighted mixture; P(late) against the need date
  4. actions    latest order date for 80% on-time, and rule-based suggestions
A group of tags is held to its earliest need date. A lead time with nothing to show for it (no quote read from a
document) still enters the forecast, but as an assumption: it is never cited and the forecast goes to a person.
Honest ranges, not single guesses: the spread of the published evidence is the uncertainty.
"""
from __future__ import annotations

import csv
import re
import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .schema import Citation, Finding, RunInfo, ToolResult, Verdict

PROCURE_WEEKS = 2.0  # award/PO paperwork if not ordered yet
SUBMITTAL_PREP, SUBMITTAL_REVIEW, RESUBMITTAL = 3.0, 2.0, 4.0
GRID = 0.25  # weeks

CLASS_BY_SECTION = {"26 32 13": "diesel_genset", "26 33 53": "static_ups", "26 23 00": "lv_switchgear",
                    "26 12 19": "padmount_transformer"}
# Other sections and free descriptions -> the class of published evidence that covers them. Read from the item's own words
# first, so a '26 32 00' or an unnumbered item still finds its evidence; anything else is said to have none.
CLASS_BY_WORDS = (
    (re.compile(r"\b(?:generators?|genset|engine[- ]generators?)\b", re.I), "diesel_genset"),
    (re.compile(r"\b(?:ups|uninterruptible)\b", re.I), "static_ups"),
    (re.compile(r"\b(?:ats|(?:automatic )?transfer switch(?:es)?)\b", re.I), "ats"),
    (re.compile(r"\bpad[- ]?mount(?:ed)?\b.*\btransformers?\b|\btransformers?\b.*\bpad[- ]?mount(?:ed)?\b", re.I), "padmount_transformer"),
    (re.compile(r"\b(?:medium[- ]voltage|mv|metal[- ]enclosed|5\s*kv|15\s*kv)\b.*\bswitchgear\b", re.I), "mv_switchgear"),
    (re.compile(r"\b(?:switchgear|switchboards?)\b", re.I), "lv_switchgear"),
)
CLASS_BY_PREFIX = (("26 32 13", "diesel_genset"), ("26 33 53", "static_ups"), ("26 36", "ats"), ("26 24 13", "lv_switchgear"),
                   ("26 23", "lv_switchgear"), ("26 13", "mv_switchgear"), ("26 12 19", "padmount_transformer"))


def equipment_class(row: dict) -> str:
    """The class of lead-time evidence for a schedule row: its own 'equipment_class' column, its section, its words."""
    if row.get("equipment_class"):
        return str(row["equipment_class"]).strip()
    digits = re.sub(r"\D", "", row.get("spec_section") or "")
    section = " ".join(digits[i:i + 2] for i in range(0, len(digits), 2))
    if section in CLASS_BY_SECTION:
        return CLASS_BY_SECTION[section]
    item = row.get("item") or ""
    if re.search(r"\b(?:gas|natural gas|spark)\b", item, re.I) and re.search(r"generator", item, re.I):
        return ""  # the published ranges are for diesel sets
    hit = next((cls for rx, cls in CLASS_BY_WORDS if rx.search(item)), "")
    return hit or next((cls for p, cls in CLASS_BY_PREFIX if section.startswith(p)), "")

# How much a source kind is trusted (from the 'basis' column). Vendor quotes for this order: 2.0.
BASIS_WEIGHT = [("contractor", 1.0), ("vendor blog", 0.6), ("trade press", 0.5), ("recruiting", 0.3)]


@dataclass
class Evidence:
    id: str
    low: float
    high: float
    weight: float
    label: str
    citation: Citation | None  # None: an assumed figure, with no document behind it
    dissent: bool = False
    notes: list[str] = field(default_factory=list)


def _f(v) -> float | None:
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def size_of(row: dict, cls: str) -> tuple[float | None, str]:
    if cls == "diesel_genset":
        return _f(row.get("standby_kw")), "kW"
    if cls == "static_ups":
        return _f(row.get("ups_kva")), "kVA"
    if cls == "padmount_transformer":
        kva = _f(row.get("transformer_kva"))
        return (kva / 1000 if kva else None), "MVA"
    if cls == "lv_switchgear":
        return _f(row.get("bus_amps")), "A"
    return None, ""


def load_evidence(path: str | Path, cls: str, size: float | None) -> list[Evidence]:
    out = []
    doc_id = Path(path).stem.replace("_", "-")
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["equipment_class"] != cls:
                continue
            lo_b, hi_b = _f(r["band_min"]), _f(r["band_max"])
            banded = lo_b is not None or hi_b is not None
            if banded and size is not None and not ((lo_b or 0) <= size <= (hi_b or float("inf"))):
                continue
            low, high, kind = _f(r["low_weeks"]), _f(r["high_weeks"]), r["kind"]
            if low is None:
                continue
            if kind == "floor" or high is None:
                high = low * 1.25
            elif kind == "average":
                low, high = low * 0.9, low * 1.1
            elif kind == "range_open_high":
                high = high * 1.1
            w = next((wt for key, wt in BASIS_WEIGHT if key in r["basis"].lower()), 0.5)
            if not banded:
                w *= 0.6  # not specific to this size
            notes = [] if banded else ["source does not give a size band"]
            if "citing" in r["source_org"].lower() and "terrapin" in r["source_org"].lower():
                w *= 0.4  # secondary report of a source already counted
                notes.append("repeats Terrapin data; down-weighted to avoid double counting")
            out.append(Evidence(r["id"], low, high, w, f"{r['source_org']} ({r['published']})",
                                Citation(doc_id=doc_id, page=1, locator=f"{r['id']} ({r['band']})", quote=r["quote"]),
                                notes=notes))
    _flag_dissent(out)
    return out


def _flag_dissent(ev: list[Evidence]) -> None:
    """A source whose range doesn't overlap the weighted middle of the others is dissent: kept, shown, down-weighted."""
    if len(ev) < 3:
        return
    for e in ev:
        others = [o for o in ev if o is not e]
        q = _quantiles(others, (0.25, 0.75))
        if e.high < q[0] * 0.8 or e.low > q[1] * 1.25:
            e.dissent, e.weight = True, e.weight * 0.2
            e.notes.append(f"far from the other sources ({q[0]:.0f}-{q[1]:.0f} wk); kept as dissent, down-weighted")


def _quantiles(ev: list[Evidence], qs=(0.1, 0.5, 0.9)) -> list[float]:
    """Quantiles of a weighted mixture of uniform ranges (weeks), by integrating on a grid."""
    total = sum(e.weight for e in ev)
    lo, hi = min(e.low for e in ev), max(e.high for e in ev)
    out, cdf, x, qi = [], 0.0, lo, 0
    qs = list(qs)
    while x <= hi + GRID and qi < len(qs):
        dens = sum(e.weight / max(e.high - e.low, GRID) for e in ev if e.low <= x < e.high) / total
        cdf += dens * GRID
        while qi < len(qs) and cdf >= qs[qi] - 1e-9:
            out.append(x + GRID)
            qi += 1
        x += GRID
    out += [hi] * (len(qs) - len(out))
    return out


def _p_late(ev: list[Evidence], weeks_available: float) -> float:
    total = sum(e.weight for e in ev)
    late = 0.0
    for e in ev:
        span = max(e.high - e.low, GRID)
        frac = min(1.0, max(0.0, (e.high - max(weeks_available, e.low)) / span))
        late += e.weight * frac
    return late / total


def _span(lo: float, hi: float | None, quote: str = "") -> tuple[float, float, str | None]:
    """A quoted single figure ('approx 60 wks') is not a zero-width certainty: widen it honestly."""
    if hi is not None and hi > lo:
        return lo, hi, None
    pct = 0.10 if "approx" in quote.lower() or "about" in quote.lower() or "~" in quote else 0.05
    return lo * (1 - pct), lo * (1 + pct), f"single figure quoted ({lo:g} wk); treated as ±{pct:.0%}"


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


def _states(quote: str, lo: float, hi: float | None) -> bool:
    """Does the quoted text itself give these figures, in weeks?"""
    if re.search(r"\bmonths?\b", quote, re.I):
        vals = [float(n) * 4.345 for n in re.findall(r"\d+(?:\.\d+)?", quote)]
        return any(abs(lo - v) <= 1.5 or (hi is not None and abs(hi - v) <= 1.5) for v in vals)
    if not re.search(r"\b(?:weeks?|wks?)\b|\d\s*w(?:ee)?ks?\b", quote, re.I):
        return False
    said = {float(n) for n in re.findall(r"\d+(?:\.\d+)?", quote)}
    return lo in said and (hi is None or hi in said)


def assess_delivery_risk(schedule_path: str, po_path: str, evidence_path: str, as_of: str,
                         submittal_results: dict[str, str] | None = None,
                         bid_lead_times: dict[str, dict] | None = None,
                         citations_checked: bool = False) -> ToolResult:
    """submittal_results: {tag_group: 'approve'|'review'|'reject'} from check_submittal.
    bid_lead_times: {tag_group: {bidder: {min_weeks, max_weeks, basis, citation?}}} from level_bids, used to
    compare bidders for items not yet ordered. citations_checked: the citations in bid_lead_times were found in the
    bid documents by this program (the package review). A citation typed in by a caller cannot be checked here."""
    t0 = time.time()
    today = date.fromisoformat(as_of)
    with open(schedule_path, newline="", encoding="utf-8") as f:
        sched = {r["tag"]: r for r in csv.DictReader(f)}
    with open(po_path, newline="", encoding="utf-8") as f:
        pos = list(csv.DictReader(f))
    submittal_results = submittal_results or {}
    bid_lead_times = bid_lead_times or {}

    findings, rows = [], []
    for po in pos:
        tags = [t.strip() for t in po["tags"].split(";") if t.strip()]
        dated = sorted((_d(sched[t]["need_on_site"]), t) for t in tags if sched[t].get("need_on_site"))
        if not dated:
            findings.append(Finding(id=f"F-{po['tag_group']}-no_need_date", claim=f"{po['tag_group']}: no need date",
                                    status=Verdict.missing, confidence=0.3,
                                    why=f"the schedule gives no need-on-site date for {', '.join(tags)}",
                                    data={"tag_group": po["tag_group"], "tags": tags, "scenario": "no need date",
                                          "no_evidence": True}))
            continue
        need, first_needed = dated[0]  # one order serves the whole group, so the earliest date governs
        row = sched[first_needed]
        cls = equipment_class(row)
        size, unit = size_of(row, cls)
        group_notes, open_points = [], []
        if len({d for d, _ in dated}) > 1:
            group_notes.append(f"need dates differ within the group; the earliest ({need}, {first_needed}) is used")
        if len(dated) < len(tags):
            open_points.append("some tags in the group have no need date")
        if len({(equipment_class(sched[t]), size_of(sched[t], equipment_class(sched[t]))[0]) for t in tags}) > 1:
            open_points.append(f"the group mixes equipment classes or sizes; the forecast is for {first_needed} only")
        market = load_evidence(evidence_path, cls, size)

        scenarios = {}  # name -> (evidence list, start date, submittal weeks, notes, vendor citation)
        basis_issues = []
        bidder_input_issues: dict[str, list[str]] = {}
        quoted = _f(po.get("quoted_min_weeks"))
        if po["status"] == "placed":
            start = _d(po["po_date"])
            approved = _d(po.get("submittal_approved"))
            ev = list(market)
            sub_weeks, notes = 0.0, [f"ordered {po['po_date']} from {po['vendor']}"]
            if quoted is not None:
                text = (po.get("quote_text") or "").strip()
                vc = Citation(doc_id=Path(po_path).stem.replace("_", "-"), page=1, locator=f"{po['tag_group']} / {po['quote_source']}",
                              quote=text) if _states(text, quoted, _f(po["quoted_max_weeks"])) else None
                lo, hi, note = _span(quoted, _f(po["quoted_max_weeks"]), text)
                ev.append(Evidence("VENDOR", lo, hi, 2.0, f"vendor quote ({po['quote_source']})", vc,
                                   notes=[note] if note else []))
                if po["quote_basis"] == "after_submittal_approval":
                    if approved:
                        start, notes = approved, notes + [f"lead time counts from submittal approval {approved}"]
                    else:
                        sub_weeks = SUBMITTAL_PREP + SUBMITTAL_REVIEW
            scenarios["as ordered"] = (ev, start, sub_weeks, notes)
        else:
            start = today + timedelta(weeks=PROCURE_WEEKS)
            base_sub = SUBMITTAL_PREP + SUBMITTAL_REVIEW
            if submittal_results.get(po["tag_group"]) == "reject":
                base_sub += RESUBMITTAL
            scenarios["market (not ordered)"] = (list(market), start, 0.0,
                                                 [f"not ordered; assumes PO by {start} (today + {PROCURE_WEEKS:.0f} wk)"])
            for bidder, q in (bid_lead_times.get(po["tag_group"]) or {}).items():
                mn, mx = _f(q.get("min_weeks")), _f(q.get("max_weeks"))
                if mn is None:
                    continue
                basis = q.get("basis")
                if basis == "after_approval_of_drawings" and re.search(r"approval of (?:shop )?drawings", str((q.get("citation") or {}).get("quote") or q.get("quote") or ""), re.I):
                    basis = "after_submittal_approval"
                if basis not in ("after_order", "after_submittal_approval"):
                    issue = f"{bidder} lead-time basis is unresolved ({basis or 'missing'}; expected after_order or after_submittal_approval)"
                    basis_issues.append(issue)
                    bidder_input_issues.setdefault(bidder, []).append(issue)
                cit = Citation(**q["citation"]) if citations_checked and q.get("citation") else None
                if cit and not _states(cit.quote, mn, mx):
                    cit = None
                qtext = (cit.quote if cit else "") or str(q.get("quote") or "")
                if cit and re.search(r"\bmonths?\b", qtext, re.I):
                    bidder_input_issues.setdefault(bidder, []).append(
                        f"{bidder} lead time is quoted in months, not weeks; confirm the converted duration")
                lo, hi, note = _span(mn, mx, qtext)
                ev = [e for e in market] + [Evidence("VENDOR", lo, hi, 2.0, f"{bidder} bid lead time",
                                                     cit, notes=[note] if note else [])]
                resub = q.get("resubmittal", submittal_results.get(po["tag_group"]) == "reject")
                sw = (SUBMITTAL_PREP + SUBMITTAL_REVIEW + (RESUBMITTAL if resub else 0.0)) \
                    if basis == "after_submittal_approval" else (RESUBMITTAL if resub else 0.0)
                n = [f"if awarded to {bidder} and ordered by {start}"]
                if resub:
                    n.append("submittal check found deviations: one resubmittal cycle added")
                scenarios[f"award to {bidder}"] = (ev, start, sw, n)

        for name, (ev, start, sub_weeks, notes) in scenarios.items():
            if not ev:
                findings.append(Finding(id=f"F-{po['tag_group']}-{name}", claim=f"{po['tag_group']}: no lead-time evidence",
                                        status=Verdict.missing, confidence=0.3,
                                        why=f"the evidence file has no published lead time for {row.get('item') or po['tag_group']} "
                                            f"(section {row.get('spec_section') or 'not given'}); use the bidders' quoted times "
                                            "or add a cited row for this equipment",
                                        data={"tag_group": po["tag_group"], "tags": tags, "scenario": name, "no_evidence": True}))
                continue
            p10, p50, p80, p90 = _quantiles(ev, (0.1, 0.5, 0.8, 0.9))
            arrive = {k: start + timedelta(weeks=sub_weeks + w) for k, w in (("P10", p10), ("P50", p50), ("P90", p90))}
            available = (need - start).days / 7 - sub_weeks
            p_late = round(_p_late(ev, available), 2)
            float_p50 = (need - arrive["P50"]).days // 7
            latest_order = need - timedelta(weeks=sub_weeks + p80)
            level = "high" if p_late >= 0.5 else "medium" if p_late >= 0.2 else "low"
            actions = []
            if po["status"] != "placed":
                actions.append(f"place the order by {latest_order} for an 80% chance of arriving by {need}"
                               + (" - that date has already passed" if latest_order < today else ""))
            if level != "low":
                actions.append("ask the vendor for a confirmed production slot and a dated shipping commitment")
                actions.append(f"plan for arrival around {arrive['P50']} (P50) and protect the install sequence; "
                               "consider temporary/rental equipment for commissioning if P90 is past energisation")
            if any(e.dissent for e in ev):
                actions.append("sources disagree: see dissenting evidence before relying on the low end")
            verdict = Verdict.deviates if level == "high" else Verdict.unclear if level == "medium" else Verdict.complies
            cites = [e.citation for e in ev if e.citation]
            conf = 0.85 if len(cites) >= 3 else 0.7 if len(cites) == 2 else 0.55
            assumed = [e for e in ev if not e.citation]
            review = list(open_points)
            if name.startswith("award to "):
                bidder = name.removeprefix("award to ")
                review.extend(bidder_input_issues.get(bidder, []))
            for e in assumed:
                review.insert(0, f"assumption: the {e.label} of {e.low:g}-{e.high:g} weeks has no checked source document; "
                                 "confirm it with a dated vendor quote")
                e.notes.append("assumed: no checked source document")
            if review:
                verdict, conf = Verdict.unclear, min(conf, 0.6)
                if assumed:
                    actions.insert(0, "get the lead time in writing from the vendor before relying on this forecast")
            findings.append(Finding(
                id=f"F-{po['tag_group']}-{name.replace(' ', '_')}",
                claim=f"{po['tag_group']} ({len(tags)} x {row['item']}), {name}: P50 arrival {arrive['P50']}, "
                      f"need {need}, P(late) {p_late:.0%}",
                status=verdict, confidence=conf, citations=cites,
                why="; ".join(review + group_notes + notes + [f"{len(cites)} cited sources"]),
                data={"tag_group": po["tag_group"], "tags": tags, "scenario": name, "need_on_site": str(need),
                      "arrival": {k: str(v) for k, v in arrive.items()},
                      "lead_weeks": {"P10": p10, "P50": p50, "P90": p90}, "submittal_weeks": sub_weeks,
                      "p_late": p_late, "risk": level, "float_weeks_at_P50": float_p50, "assumed_lead_time": bool(assumed),
                      "unresolved_inputs": list(review),
                      "latest_order_date_80pct": str(latest_order), "actions": actions,
                      "evidence": [{"id": e.id, "range_weeks": [e.low, e.high], "weight": round(e.weight, 2),
                                    "source": e.label, "dissent": e.dissent, "notes": e.notes} for e in ev]}))
            rows.append({"tag_group": po["tag_group"], "scenario": name, "need": str(need), "P10": str(arrive["P10"]),
                         "P50": str(arrive["P50"]), "P90": str(arrive["P90"]), "p_late": p_late, "risk": level})

    ranked = sorted(rows, key=lambda r: (-r["p_late"], r["P50"]))
    res = ToolResult(tool="assess_delivery_risk", findings=findings,
                     result={"as_of": as_of, "ranked": ranked,
                             "method": "weighted mixture of cited published lead-time ranges (+ vendor quote, weight 2), "
                                       "plus procurement and submittal cycles; no model calls"},
                     run=RunInfo(models=[], latency_ms=int((time.time() - t0) * 1000)))
    return res.finalize()
