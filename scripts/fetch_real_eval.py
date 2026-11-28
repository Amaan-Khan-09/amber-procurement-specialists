"""Fetch the public, unmodified PDFs used in the separate Phase 2 real-document run.

The downloaded PDFs are ignored by Git. Hashes stop a changed upstream file
from silently changing the evaluation. Section 26 12 19 is copied in full from
the larger Cal Poly Division 26 volume (original PDF pages 210-214).
"""
from hashlib import sha256
from pathlib import Path
from urllib.request import Request, urlopen

import pymupdf

ROOT = Path(__file__).resolve().parents[1] / "data" / "eval_real"
SOURCES = {
    "calpoly_division26.pdf": (
        "https://afd.calpoly.edu/facilities/planning-capital-projects/construction-standard/docs/standard-specifications/division-26-electrical/division-26_electrical.pdf",
        "67e8e4ffd1707e17cc101ecdb29f2308f9ef4d2da4d06d4ed41abdc541d8e206"),
    "eaton_padmount_catalog.pdf": (
        "https://www.eaton.com/content/dam/eaton/products/medium-voltage-power-distribution-control-systems/cooper-power-series-transformers/three-phase-pad-mounted-compartmental-type-transformer-ca202003en.pdf",
        "917d488efb7f78a9057ac74bf405bbdc68e3752b1ef7117b6debb08e06c466cd"),
}
SECTION_SHA = "905c0da5a08fd75ca516f1dbddd2d71064109a6358beb240784819e81b22496c"


def main() -> None:
    ROOT.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in SOURCES.items():
        dest = ROOT / name
        if not dest.exists():
            with urlopen(Request(url, headers={"User-Agent": "AmberProcureEvaluation/1.0"}), timeout=45) as response:
                dest.write_bytes(response.read())
        actual = sha256(dest.read_bytes()).hexdigest()
        if actual != expected:
            raise ValueError(f"{name}: source changed; expected {expected}, received {actual}")
        print(f"{name} sha256={actual}")
    target = ROOT / "calpoly_261219_complete.pdf"
    if not target.exists():
        source = pymupdf.open(ROOT / "calpoly_division26.pdf")
        section = pymupdf.open()
        section.insert_pdf(source, from_page=209, to_page=213)
        section.save(target)
    actual = sha256(target.read_bytes()).hexdigest()
    if actual != SECTION_SHA:
        raise ValueError(f"section extraction changed; expected {SECTION_SHA}, received {actual}")
    print(f"{target.name} sha256={actual} (original PDF pages 210-214)")


if __name__ == "__main__":
    main()
