"""Repeated reads of an unchanged local PDF during case resume."""

import pymupdf

from amber import docs


def test_second_pdf_load_reuses_page_extraction_by_document_hash(tmp_path, monkeypatch):
    path = tmp_path / "invented.pdf"
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Invented standby rating 500 kW at 40 C")
    pdf.save(path)
    pdf.close()

    opened = 0
    original = docs.pymupdf.open

    def counted(*args, **kwargs):
        nonlocal opened
        opened += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(docs.pymupdf, "open", counted)
    first = docs.load(path, doc_id="first")
    second = docs.load(path, doc_id="second")
    assert first.pages[0].text == second.pages[0].text
    assert second.doc_id == "second"
    assert opened == 1
    first.pages[0].text = "mutated"
    assert second.pages[0].text != "mutated"
