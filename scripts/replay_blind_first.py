"""Recombine the preserved first blind reading with current deterministic code; no model calls.

Usage: python scripts/replay_blind_first.py FIRST_JSON DATA_DIR OUT_DIR
The frozen first response is read only. This is a regression, never an unseen score.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from amber import docs, package
from amber.report import render
from amber.schema import ToolResult
from amber.submittal import _decide_condition
from amber.workbook import build


def main(first_path: Path, data: Path, out: Path) -> None:
    first_bytes = first_path.read_bytes()
    saved_record = json.loads(first_bytes)
    original = saved_record["mcp_response"]["structured_content"]
    request = saved_record["request"]
    original_findings = original["findings"]
    parts = json.loads(json.dumps(original["result"]["parts"]))

    # Re-decide the one failed reading from its saved model values and the original supplier PDF.
    old = next(f for f in original_findings if f["id"] == "submittal:A/F-R01")
    detail = old["data"]["conditions"][0]
    match = re.fullmatch(r"\s*(>=|<=|==|>|<)\s*(\d+(?:\.\d+)?)\s*(\S+)\s*", detail["condition"])
    if not match:
        raise ValueError(f"cannot reconstruct saved numeric condition: {detail['condition']!r}")
    condition = {"cid": detail["cid"], "kind": "numeric", "attribute": detail["attribute"],
                 "op": match.group(1), "value": float(match.group(2)), "unit": match.group(3),
                 "_spec_quote": old["citations"][0]["quote"]}
    sub_path = data / request["submittals"]["A"]
    saved_offer = {**detail["offered"], "stated": True}
    decision, citation, confidence = _decide_condition(condition, saved_offer, docs.load(sub_path))
    if citation is None or decision.verdict.value != "deviates":
        raise RuntimeError("A's rating was not resolved from verified evidence")

    updated = json.loads(json.dumps(old))
    updated["status"] = decision.verdict.value
    updated["confidence"] = round(confidence, 3)
    updated["needs_human"] = confidence < 0.7
    updated["why"] = decision.why
    updated["citations"] = [old["citations"][0], citation.model_dump(mode="json")]
    updated["data"]["conditions"][0]["verdict"] = decision.verdict.value
    updated["data"]["conditions"][0]["why"] = decision.why
    updated["data"]["conditions"][0]["offered"] = {
        **detail["offered"], "values": [float(re.search(r"\b(\d+(?:\.\d+)?)\s+A\b", citation.quote).group(1))],
        "quote": citation.quote, "page": citation.page, "meets": "unknown"}
    updated["data"]["next_action"] = "Supplier / Engineer: resolve the rated-current deviation before approval"
    parts["submittals"]["A"]["summary"] = {"complies": 4, "deviates": 1, "missing": 0, "unclear": 0}
    parts["submittals"]["A"]["likely_deviations"] = 1
    parts["submittals"]["A"]["overall"] = "reject"
    parts["submittals"]["A"]["triage"] = {"agent_decided": 5, "supplier_action": 0, "engineer_review": 0}
    for row in parts["submittals"]["A"]["rows"]:
        if row["req_id"] == "R01":
            row["verdict"], row["confidence"] = "deviates", round(confidence, 3)

    def part(name: str, result: dict) -> ToolResult:
        prefix = name + "/"
        findings = [dict(f, id=f["id"][len(prefix):]) for f in original_findings if f["id"].startswith(prefix)]
        if name == "submittal:A":
            findings = [dict(updated, id="F-R01") if f["id"] == "F-R01" else f for f in findings]
        return ToolResult(tool=name, result=result, findings=findings)

    def check(_spec, submittal, *_args, **_kwargs):
        label = next(b for b, rel in request["submittals"].items() if (data / rel).resolve() == Path(submittal).resolve())
        return part(f"submittal:{label}", parts["submittals"][label])

    meter = SimpleNamespace(models=lambda: [], steps=[])
    with patch.object(package, "level_bids", lambda *_a, **_kw: part("level_bids", parts["level_bids"])), \
         patch.object(package, "check_submittal", check), \
         patch.object(package, "assess_delivery_risk", lambda *_a, **_kw: part("delivery", parts["delivery"])):
        result = package.run_package_review(
            str(data / request["bid_form_path"]), {b: str(data / rel) for b, rel in request["bids"].items()},
            str(data / request["spec_path"]), request["tag"], request["tag_group"],
            str(data / request["schedule_path"]), str(data / request["po_status_path"]),
            str(data / request["evidence_path"]), request["as_of"],
            {b: str(data / rel) for b, rel in request["submittals"].items()},
            llm=SimpleNamespace(meter=meter), project=request["project"])
    payload = result.model_dump(mode="json")
    before = {f["id"]: (f["status"], f["confidence"]) for f in original_findings if f["id"].startswith("submittal:")}
    after = {f["id"]: (f["status"], f["confidence"]) for f in payload["findings"] if f["id"].startswith("submittal:")}
    changed = {key: {"before": before[key], "after": after[key]} for key in before if before[key] != after[key]}
    if set(changed) != {"submittal:A/F-R01"}:
        raise RuntimeError(f"unexpected technical disposition changes: {changed}")

    out.mkdir(parents=True, exist_ok=True)
    record = {"mode": "deterministic regression from saved first MCP response; zero model calls",
              "first_response_sha256": hashlib.sha256(first_bytes).hexdigest(),
              "technical_changes": changed, "result": payload}
    (out / "regression_result.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "regression_workbook.xlsx").write_bytes(build(payload, project=request["project"]))
    (out / "regression_web_report.html").write_text(render(payload), encoding="utf-8")
    print(json.dumps({"technical_changes": changed, "decision": payload["result"]["decision"],
                      "comparison": payload["result"]["comparison"],
                      "draft_recipients": [x["to"] for x in payload["result"]["follow_ups"]]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*(Path(arg) for arg in sys.argv[1:]))
