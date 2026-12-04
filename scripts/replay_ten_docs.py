"""Re-decide six saved readings from the first five-pair run with current code.

No model calls. Original first responses remain read-only. These five files are
development/regression material now and must never be presented as a new blind score.
"""
from __future__ import annotations

import copy
import hashlib
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from amber import docs
from amber.submittal import _decide_condition


CONDITIONS = {
    "U01": {
        "R01": {"kind": "numeric", "attribute": "airflow_cfm", "op": ">=", "value": 10000, "unit": "cfm"},
        "R03": {"kind": "text", "attribute": "filter_rating", "terms": ["MERV 13"]},
    },
    "U02": {
        "R01": {"kind": "numeric", "attribute": "cooling_capacity_kW", "op": ">=", "value": 200, "unit": "kW"},
    },
    "U03": {
        "R02": {"kind": "text", "attribute": "enclosure", "terms": ["NEMA", "Type 12"]},
        "R03": {"kind": "text", "attribute": "bypass_assembly", "terms": ["factory-installed", "bypass"]},
    },
    "U04": {
        "R04": {"kind": "numeric", "attribute": "signal_output_current", "op": "between", "min": 4, "max": 20, "unit": "mA"},
    },
}


def main(first_dir: Path, data_dir: Path, out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, 6):
        case = f"U{i:02d}"
        source = (first_dir / f"{case}.json").read_bytes()
        first = json.loads(source)
        payload = copy.deepcopy(first["mcp_response"]["structured_content"])
        changes = {}
        document = docs.load(data_dir / f"{i:02d}_submittal.pdf") if case in CONDITIONS else None
        for req_id, base in CONDITIONS.get(case, {}).items():
            finding = next(f for f in payload["findings"] if f["id"] == f"F-{req_id}")
            detail = finding["data"]["conditions"][0]
            condition = {**base, "cid": detail["cid"], "_spec_quote": finding["citations"][0]["quote"]}
            offer = {**detail["offered"], "stated": True}
            decision, citation, confidence = _decide_condition(condition, offer, document)
            if citation is None:
                raise RuntimeError(f"{case}/{req_id}: no verified basis")
            changes[req_id] = {"before": [finding["status"], finding["confidence"]],
                               "after": [decision.verdict.value, round(confidence, 3)],
                               "verified_quote": citation.quote}
            finding.update(status=decision.verdict.value, confidence=round(confidence, 3),
                           needs_human=confidence < .7, why=decision.why,
                           citations=[finding["citations"][0], citation.model_dump(mode="json")])
            detail.update(verdict=decision.verdict.value, why=decision.why,
                          verified_basis=citation.model_dump(mode="json"))
            for row in payload["result"]["rows"]:
                if row["req_id"] == req_id:
                    row.update(verdict=decision.verdict.value, confidence=round(confidence, 3))
        statuses = [f["status"] for f in payload["findings"]]
        payload["result"]["summary"] = {s: statuses.count(s) for s in ("complies", "deviates", "missing", "unclear")}
        payload["result"]["overall"] = ("reject" if "deviates" in statuses else
                                         "review" if any(s in statuses for s in ("missing", "unclear")) else "approve")
        payload["result"]["triage"] = {
            "agent_decided": sum(f["status"] in ("complies", "deviates") and not f["needs_human"]
                                 for f in payload["findings"]),
            "supplier_action": sum(f["status"] == "missing" and not f["needs_human"] for f in payload["findings"]),
            "engineer_review": sum(bool(f["needs_human"]) for f in payload["findings"]),
        }
        payload["needs_human"] = [{"finding_id": f["id"], "reason": f["why"]}
                                  for f in payload["findings"] if f["needs_human"]]
        payload["run"] = {"models": [], "latency_ms": 0, "steps": []}
        record = {"mode": "deterministic regression of saved first MCP readings; zero model calls",
                  "first_response_sha256": hashlib.sha256(source).hexdigest(),
                  "technical_changes": changes, "result": payload}
        (out_dir / f"{case}_regression.json").write_text(json.dumps(record, ensure_ascii=False, indent=2),
                                                            encoding="utf-8")
        print(case, changes)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*(Path(arg) for arg in sys.argv[1:]))
