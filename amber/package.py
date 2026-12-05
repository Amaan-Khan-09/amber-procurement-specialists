"""run_package_review: the three specialists as one product, each one's output feeding the next.

  level_bids            -> leveled cost, scope gaps, each bidder's quoted lead time (with its quote)
  check_submittal       -> for each bidder whose product submittal is supplied: does it meet the spec?
                           A rejected submittal means the bid is not like-for-like and adds a resubmittal cycle
  assess_delivery_risk  -> per bidder: arrival range and P(late), using the bid's lead time + resubmittal
  combine               -> one table: cost, compliance, schedule per bidder; a recommendation only when safe
"""
from __future__ import annotations

import re
import time
from datetime import date

from . import docs
from .bids import level_bids
from .delivery import assess_delivery_risk
from .followups import commercial_term_action
from .llm import LLM
from .schema import Citation, Finding, RunInfo, ToolResult, Verdict
from .submittal import check_submittal
from .verify import verify

_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{2,}")


def model_tokens(product: str | None) -> list[str]:
    """The model designations in a product name ("Cummins C2000D6 (model DQKAB)" -> C2000D6, DQKAB): mixed letters and
    digits, or a code in capitals. Ratings such as 2000 kW are not model names."""
    out = []
    for t in _TOKEN.findall(product or ""):
        t = t.strip("-")
        if re.fullmatch(r"\d+(?:e?kw|kva|v|hz|rpm|a)?", t, re.I):
            continue
        if (re.search(r"\d", t) and re.search(r"[A-Za-z]", t)) or re.fullmatch(r"[A-Z]{4,}", t):
            out.append(t)
    return out


def same_product(product: str | None, submittal_path: str, bid_evidence: str | None = None) -> dict:
    """Is the submittal for the product the bidder offered? Checked in code: a model designation from the bid must
    appear in the submittal's text. The line it appears on is cited. A substitution is the classic way a cheap bid
    becomes an expensive problem, so an absent model goes to a person."""
    # A PDF's custom font can garble the printed model while leaving its drawing
    # or configuration number readable. Keep the bid's verified product quote as
    # a second identifier source rather than relying on the model-name field alone.
    tokens = list(dict.fromkeys(model_tokens(product) + model_tokens(bid_evidence)))
    if not tokens:
        return {"status": "unknown", "why": "the bid names no model designation to look for"}
    doc = docs.load(submittal_path)
    def designation_pattern(token: str) -> re.Pattern:
        # Allow harmless spacing/hyphen differences, but never accept a longer
        # model as proof of the exact one bid (RES-8048-L != RES-8048-LX).
        parts = [re.escape(part) for part in token.split("-")]
        return re.compile(r"(?<![A-Za-z0-9])" + r"[\s-]*".join(parts) + r"(?![A-Za-z0-9])", re.I)

    patterns = [(token, designation_pattern(token)) for token in tokens]
    for pg in doc.pages:
        for line in (ln.strip() for ln in pg.text.splitlines()):
            for t, pattern in patterns:
                if not pattern.search(line):
                    continue
                c = verify(doc, line[:160], page=pg.number) if line else None
                return {"status": "match", "token": t, "citation": c.model_dump() if c else None}
    if doc.scanned_pages:
        return {"status": "unknown", "tokens": tokens,
                "why": f"{', '.join(tokens)} not on the text pages; {len(doc.scanned_pages)} scanned pages were not read"}
    observed = next(((line.strip(), pg.number) for pg in doc.pages for line in pg.text.splitlines()
                     if re.search(r"\b(?:model supplied|selected model|model number|model no\.?)\b", line, re.I)), None)
    citation = verify(doc, observed[0][:160], page=observed[1]) if observed else None
    return {"status": "absent", "tokens": tokens,
            "observed_model": observed[0] if observed else None,
            "citation": citation.model_dump() if citation else None}


def base_price_citation(bid_path: str, base: float | None) -> Citation | None:
    if base is None:
        return None
    document = docs.load(bid_path)
    amounts = (f"{base:,.0f}", f"{base:.0f}")
    for page in document.pages:
        for line in page.text.splitlines():
            if re.search(r"\b(?:base|total)\b", line, re.I) and any(amount in line for amount in amounts):
                citation = verify(document, line.strip()[:160], page.number)
                if citation:
                    return citation
    return None


def package_decision(table: list[dict], price_award: dict, notes: list[str],
                     package_blockers: list[str] | None = None) -> dict:
    """Select only after cost, technical evidence, scope and delivery have been joined."""
    ranked = price_award.get("ranked") or []
    by_bid = {row["bid"]: row for row in table}
    ordered = [by_bid[b] for b in ranked if b in by_bid] + [r for r in table if r["bid"] not in ranked]
    # The bid-level specialist's blockers describe its cheapest price-stage
    # option. They cannot veto a different offer that clears the joined checks.
    global_blockers = package_blockers or []
    eligible = [r for r in ordered if r.get("leveled_cost") is not None and not r.get("blockers")]
    recommended = eligible[0]["bid"] if eligible and not global_blockers else None
    if recommended:
        why = (f"Advance {recommended} for human award approval: lowest leveled price among offers with "
               "verified scope, an acceptable technical check and no delivery blocker")
        pursue = recommended
        pursue_reason = why
        status = "approval_required"
    else:
        pursue_row = next((r for r in ordered if r.get("leveled_cost") is not None
                            and r.get("submittal") != "reject" and r.get("p_late") is not None
                            and r["p_late"] < 0.5 and not any("not priced" in b for b in r.get("blockers") or [])), None)
        if pursue_row is None and not ranked:
            candidates = [r for r in ordered if r.get("base") is not None and r.get("submittal") != "reject"]
            pursue_row = min(candidates, key=lambda r: r["base"]) if candidates else None
        pursue = pursue_row["bid"] if pursue_row else None
        why = ("Hold award: " + ("; ".join(global_blockers) if global_blockers else
                              "every priced offer has an unresolved scope, technical or delivery blocker"))
        known_base = f" at known base {pursue_row['base']:,.0f}" if pursue_row and pursue_row.get("base") is not None else ""
        pursue_reason = (f"Pursue {pursue} for clarification{known_base}; resolve "
                          + "; ".join(pursue_row.get("blockers") or []) + " before award" if pursue else
                          "No offer is ready to advance; resolve the listed blockers")
        status = "hold"
    return {"recommend": recommended, "auto_award": False, "approval_required": bool(recommended),
            "award_status": status, "why": why, "pursue": pursue, "pursue_reason": pursue_reason,
            "price_ranked": ranked, "options": price_award.get("options"), "notes": notes,
            "price_only_reason": price_award.get("why")}


def priced_alternates_requiring_acceptance(leveling: dict, matrix: dict, bid: str) -> list[str]:
    """A priced alternate covers the scope commercially, subject to buyer acceptance."""
    adjustments = (leveling.get(bid) or {}).get("adjustments") or {}
    return [sid for sid, status in (matrix.get(bid) or {}).items()
            if status == "alternate" and sid in adjustments]


def run_package_review(bid_form: str, bids: dict[str, str], spec: str, tag: str, tag_group: str,
                       schedule: str, po_status: str, evidence: str, as_of: str,
                       submittals: dict[str, str] | None = None, checklist: list[dict] | None = None,
                       llm: LLM | None = None, project: str = "Project Alpha") -> ToolResult:
    t0 = time.time()
    llm = llm or LLM()
    submittals = submittals or {}

    lb = level_bids(bid_form, bids, llm=llm)
    sub_res = {b: check_submittal(spec, p, tag, schedule, checklist=checklist, llm=llm) for b, p in submittals.items()}

    product_citations = lb.result.get("product_citations") or {}
    same = {
        b: same_product(
            lb.result["products"].get(b),
            p,
            (product_citations.get(b) or {}).get("quote"),
        )
        for b, p in submittals.items()
    }

    lead = {}
    for b, lt in (lb.result.get("lead_time") or {}).items():
        if not lt or lt.get("min_weeks") is None:
            continue
        basis = lt.get("basis") if lt.get("basis") in ("after_order", "after_submittal_approval") else "unknown"
        if lt.get("basis") == "after_approval_of_drawings" and re.search(r"approval of (?:shop )?drawings", str((lt.get("citation") or {}).get("quote") or ""), re.I):
            basis = "after_submittal_approval"
        lead[b] = {"min_weeks": lt.get("min_weeks"), "max_weeks": lt.get("max_weeks") or lt.get("min_weeks"),
                   "basis": basis, "citation": lt.get("citation"),
                   "resubmittal": b in sub_res and sub_res[b].result["overall"] == "reject"}
    dr = assess_delivery_risk(schedule, po_status, evidence, as_of, bid_lead_times={tag_group: lead},
                              citations_checked=True)  # level_bids found each quote in its bid

    table = []
    for b in bids:
        lv = lb.result["leveling"].get(b, {})
        gaps = [s for s, st in lb.result["matrix"].get(b, {}).items() if st not in ("included",)]
        sr = sub_res.get(b)
        fc = next((f for f in dr.findings if f.data.get("tag_group") == tag_group
                   and f.data.get("scenario") == f"award to {b}"), None)
        blockers = []
        next_actions = []
        if lv.get("base") is None:
            blockers.append("no verified base price; outside the priced ranking")
            next_actions.append("Supplier: provide a complete firm base price")
        for note in lv.get("notes") or []:
            if "not priced" in note:
                blockers.append(note)
                next_actions.append("Supplier: price or confirm the open scope")
        if lv.get("to_confirm"):
            items = ", ".join(sorted(lv["to_confirm"]))
            blockers.append(f"scope and leveled price need confirmation for {items}")
            next_actions.append(f"Buyer and supplier: confirm whether {items} is included before award")
        alternates = priced_alternates_requiring_acceptance(lb.result["leveling"], lb.result["matrix"], b)
        if alternates:
            items = ", ".join(sorted(alternates))
            blockers.append(f"buyer acceptance of priced alternate needed for {items}")
            next_actions.append(f"Buyer: confirm the bid form permits and accept the priced alternate for {items}")
        for term in (lb.result.get("terms") or {}).get(b) or []:
            risk = term.get("risk")
            if risk not in ("short_validity", "unquantified_cost", "not_firm"):
                continue
            action = commercial_term_action(term, date.fromisoformat(as_of),
                                            (lb.result.get("buyer_policy") or {}).get("min_price_validity_days")) if term.get("citation") else None
            if action:
                blockers.append(f"commercial term needs resolution: {term.get('note') or risk}")
                next_actions.append(f"Supplier: {action}")
            elif not term.get("citation"):
                blockers.append(f"commercial term has no verified source: {term.get('note') or risk}")
                next_actions.append("Supplier: confirm the commercial term in writing")
        if sr and sr.result["overall"] == "reject":
            blockers.append("product submittal deviates from the specification")
            next_actions.insert(0, "Supplier and engineer: resolve technical deviations before award")
        elif sr and sr.result["overall"] == "review":
            blockers.append("product submittal needs technical review")
            next_actions.append("Engineer: resolve open technical clauses")
        elif not sr:
            blockers.append("product submittal not checked")
            next_actions.append("Supplier: provide the selected product submittal")
        if same.get(b, {}).get("status") == "absent":
            blockers.append("offered product is not confirmed in the submittal")
            next_actions.append("Supplier: confirm the offered model and selected configuration")
        elif same.get(b, {}).get("status") == "unknown":
            blockers.append("offered product could not be matched to the submittal")
            next_actions.append("Supplier: identify the exact offered model in the submittal")
        if fc is None:
            blockers.append("delivery date cannot be forecast from a quoted lead time")
            next_actions.append("Supplier: provide a dated delivery commitment in weeks")
        elif fc.data.get("assumed_lead_time"):
            blockers.append("delivery lead time is an unverified assumption")
            next_actions.append("Supplier: confirm the lead time in writing")
        if fc and fc.data.get("unresolved_inputs"):
            blockers.append("delivery forecast has unresolved inputs: " + "; ".join(fc.data["unresolved_inputs"]))
            next_actions.append("Buyer: resolve the delivery input before relying on the forecast")
        elif fc and fc.data.get("p_late", 0) >= 0.5:
            blockers.append("likely to miss the need-on-site date")
            next_actions.append("Buyer: seek an earlier delivery commitment or schedule mitigation")
        table.append({
            "bid": b, "product": lb.result["products"].get(b),
            "base": lv.get("base"), "currency": lv.get("currency") or "USD", "leveled_cost": lv.get("adjusted"), "scope_gaps": gaps,
            "submittal": (sr.result["overall"] if sr else "not supplied"),
            "submittal_summary": (sr.result["summary"] if sr else None),
            "likely_deviations": (sr.result.get("likely_deviations") if sr else None),
            "same_product": (same[b]["status"] if b in same else None),
            "arrival_P50": fc.data["arrival"]["P50"] if fc else None,
            "arrival_P90": fc.data["arrival"]["P90"] if fc else None,
            "p_late": fc.data["p_late"] if fc else None,
            "delivery_risk": fc.data.get("risk") if fc else "unknown",
            "forecast_unresolved": (fc.data.get("unresolved_inputs") or []) if fc else [],
            "blockers": blockers,
            "next_action": next_actions[0] if next_actions else "Buyer: confirm award terms",
            "next_actions": list(dict.fromkeys(next_actions)),
        })
    table.sort(key=lambda r: r["leveled_cost"] if r["leveled_cost"] is not None else float("inf"))

    award = lb.result["award"]
    notes = []
    for u in lb.result.get("uncovered_scope") or []:
        notes.append(f"no bid includes {u['id']} ({u['item']}): ask every bidder to price it, or buy it separately")
    for f in dr.findings:
        if f.data.get("tag_group") == tag_group and f.data.get("assumed_lead_time"):
            who = str(f.data.get("scenario", "")).removeprefix("award to ")
            notes.append(f"{who}: the delivery time is not backed by a quote found in the bid, so its arrival forecast "
                         "is an assumption; get it in writing before award")
    if any(r["p_late"] is not None for r in table) and all(
            r["p_late"] >= 0.5 for r in table if r["p_late"] is not None):
        notes.append("every option is likely to miss the need date: escalate schedule mitigation now "
                     "(production slot reservation, phased energisation, temporary power)")
    for r in table:
        if r["blockers"]:
            notes.append(f"{r['bid']}: " + "; ".join(r["blockers"]))
    package_blockers = []
    if lb.result.get("unread_bids"):
        package_blockers.append("some bids could not be read: " + ", ".join(lb.result["unread_bids"]))
    for item in lb.result.get("uncovered_scope") or []:
        package_blockers.append(f"no offer includes scope item {item['id']}: {item['item']}")
    decision = package_decision(table, award, notes, package_blockers)
    for rank, bid in enumerate(decision["price_ranked"], 1):
        next((r for r in table if r["bid"] == bid), {})["price_rank"] = rank
    if decision["recommend"]:
        ready = next(r for r in table if r["bid"] == decision["recommend"])
        ready["next_action"] = "Buyer: review cited evidence and approve award"
        ready["next_actions"] = [ready["next_action"]]

    award_f = next((f for f in lb.findings if f.id == "F-award"), None)
    if award_f:
        award_f.claim = "commercial price-stage result before technical and delivery checks"
        award_f.why = f"Price-stage view: {award_f.why}; package decision: {decision['why']}"
        award_f.data = {**award_f.data, "price_only": True}
    chosen = decision["recommend"]
    package_cites = []
    if chosen:
        base_cite = base_price_citation(bids[chosen], lb.result["leveling"][chosen].get("base"))
        if base_cite:
            package_cites.append(base_cite)
        package_cites.extend(c for f in lb.findings if f.id.startswith(f"F-{chosen}-") for c in f.citations[:1])
        package_cites.extend(c for f in (sub_res[chosen].findings[:1] if chosen in sub_res else []) for c in f.citations[:2])
        package_cites.extend(c for f in dr.findings if f.data.get("scenario") == f"award to {chosen}"
                             for c in f.citations[:3])
    elif award_f:
        package_cites = list(award_f.citations)
    findings = [Finding(id="F-package", claim=f"package review: {len(bids)} bids, {len(submittals)} submittal{'' if len(submittals) == 1 else 's'} checked",
                        status=Verdict.unclear, confidence=0.6, needs_human=True,
                        citations=package_cites[:12],
                        why=decision["why"], data=decision)]
    bid_cites = lb.result.get("product_citations") or {}
    for b, m in same.items():
        cites = [Citation(**c) for c in (bid_cites.get(b), m.get("citation")) if c]
        prod = lb.result["products"].get(b)
        if m["status"] == "match":
            f = Finding(id=f"F-same-product-{b}", claim=f"{b}: the submittal is for the product bid ({m['token']})",
                        status=Verdict.complies, confidence=0.9, citations=cites,
                        why=f"the model {m['token']} from the bid appears in the submittal", data={"bid": b, **m})
        elif m["status"] == "absent":
            f = Finding(id=f"F-same-product-{b}", claim=f"{b}: possible substitution: the submittal does not name {prod}",
                        status=Verdict.deviates, confidence=0.6, needs_human=True, citations=cites,
                        why=(f"none of {', '.join(m['tokens'])} appears in the submittal; "
                             f"it names {m['observed_model']}" if m.get("observed_model") else
                             f"none of {', '.join(m['tokens'])} appears in the submittal text"),
                        data={"bid": b, **m})
        else:
            f = Finding(id=f"F-same-product-{b}", claim=f"{b}: could not confirm the submittal is for {prod}",
                        status=Verdict.unclear, confidence=0.5, needs_human=True, citations=cites,
                        why=m.get("why", "not checked"), data={"bid": b, **m})
        findings.append(f)
    for name, r in [("level_bids", lb), ("delivery", dr)] + [(f"submittal:{b}", s) for b, s in sub_res.items()]:
        for f in r.findings:
            f.id = f"{name}/{f.id}"
            findings.append(f)
    res = ToolResult(tool="run_package_review", findings=findings,
                     result={"package": lb.result.get("package"), "as_of": as_of, "comparison": table, "decision": decision,
                             "parts": {"level_bids": lb.result, "delivery": dr.result,
                                       "submittals": {b: s.result for b, s in sub_res.items()}}},
                     run=RunInfo(models=llm.meter.models(), latency_ms=int((time.time() - t0) * 1000),
                                 steps=list(llm.meter.steps)))
    res = res.finalize()
    # the next action: ready-to-send follow-ups for every gap found, built only from verified findings
    from .followups import draft_follow_ups
    res.result["follow_ups"] = [f.data for f in draft_follow_ups(res.model_dump(mode="json"), project=project).findings]
    return res
