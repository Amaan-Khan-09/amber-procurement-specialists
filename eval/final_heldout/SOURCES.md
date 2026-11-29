# Final held-out package provenance

Frozen before Amber processing on 29 November 2026. Candidate baseline: `3f03869eefb04410897ac6134e20a91399f780db`.

| Input | Provenance | SHA-256 | Status |
|---|---|---|---|
| `data/eval_final/cdcr_transformer_specification.pdf` | California Department of Corrections and Rehabilitation, Cal eProcure event 5225/0000033334, Exhibit A-2, downloaded from the official public event package | `8bdaf64ea81964424d02eca159a8a93719f493cf73e7553af20a237dfb093ce5` | Public original, complete 8-page Section 26 12 16 |
| `data/eval_final/cdcr_maddox_approved_submittal.pdf` | Same official event, Exhibit A-4, PO 4500681596, drawing NP688905.001 | `bc341248c3888f928bd080e0a8f23bd7ec38dbfaa51568a12f289c2484ec221a` | Public original, complete 2-page approved submittal |
| `data/eval_final/bid_form.txt`, `bid_A.txt`, `bid_B.txt`, `bid_J.txt` | Created for this evaluation | hashes recorded in `manifest.json` | Simulated commercial layer; no real vendors or prices |
| schedule, PO status, delivery evidence | Created for this evaluation | hashes recorded in `manifest.json` | Simulated project dates and commercial evidence |

Official event: https://caleprocure.ca.gov/event/5225/0000033334

The two agency PDFs are not committed. A reviewer downloads them from the official event and verifies the hashes. The simulated inputs are committed so the commercial safety checks are reproducible without representing invented facts as public evidence.
