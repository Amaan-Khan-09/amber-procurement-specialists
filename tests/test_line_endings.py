"""A saved reading must be found on any checkout, whichever line endings git gave the text file."""
from pathlib import Path

from amber import docs, vendors

ROOT = Path(__file__).resolve().parents[1]


def test_both_line_endings_find_the_same_saved_supplier_reading(tmp_path):
    for reply in (ROOT / "data/replies").glob("*.txt"):
        body = reply.read_bytes().replace(b"\\r\\n", b"\\n")
        names = set()
        for kind, raw in (("lf", body), ("crlf", body.replace(b"\\n", b"\\r\\n"))):
            (tmp_path / kind).mkdir(exist_ok=True)
            f = tmp_path / kind / reply.name
            f.write_bytes(raw)
            names.add(vendors._reading_file(docs.load(f)))
        assert len(names) == 1 and names.pop().exists()
