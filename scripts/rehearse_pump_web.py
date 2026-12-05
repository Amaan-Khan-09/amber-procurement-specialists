"""Run the fictional pump package through the web upload and run endpoints once."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from starlette.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from amber import web  # noqa: E402


SOURCE = ROOT / "examples" / "judge_own_data" / "pump_package"


def main() -> None:
    with TestClient(web.app) as client:
        uploaded = {}
        for name, kind in (("bid_form_pumps.txt", "bids"), ("bid_P.txt", "bids"),
                           ("bid_Q.txt", "bids"), ("bid_R.txt", "bids"),
                           ("pump_spec.pdf", "specs"), ("pump_offer.pdf", "submittals")):
            source = SOURCE / name
            with source.open("rb") as f:
                response = client.post("/api/upload", data={"kind": kind}, files={"file": (name, f)})
            response.raise_for_status()
            uploaded[name] = response.json()["path"]
        args = {"bid_form": uploaded["bid_form_pumps.txt"],
                "bids": {key: uploaded[f"bid_{key}.txt"] for key in "PQR"},
                "spec": uploaded["pump_spec.pdf"], "submittals": {"P": uploaded["pump_offer.pdf"]},
                "as_of": "2026-12-05",
                "own_project": {"name": "Harbor Clinic (fictional)", "tag": "CHWP-1",
                                "item": "Chilled water pumps", "qty": "2", "spec_section": "23 21 23",
                                "need_on_site": "2027-05-03"}}
        response = client.post("/api/run", json={"tool": "run_package_review", "args": args, "force": True})
        response.raise_for_status()
        job = response.json()["job"]
        for _ in range(180):
            state = client.get(f"/api/jobs/{job}").json()
            if state["state"] != "running":
                print(json.dumps(state, indent=2))
                return
            time.sleep(5)
        print(json.dumps({"state": "timeout", "job": job}))


if __name__ == "__main__":
    main()
