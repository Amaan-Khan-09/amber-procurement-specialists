"""Word and Excel files in, an Excel bid tab out."""
import io
import json
import zipfile
from pathlib import Path

import openpyxl
import pytest
from openpyxl.styles import numbers

from amber import docs, office, sources, spec, workbook
from amber.verify import verify

ROOT = Path(__file__).resolve().parents[1]
NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
LEVELS = [("decimal", "PART %1 -", "PRT"), ("decimal", "%1.%2", "ART"), ("upperLetter", "%3.", "PR1"), ("decimal", "%4.", "PR2")]


def docx(path, paras, extra=""):
    """A Word file numbered the way specification templates do it: by style, with no number in the text."""
    num = f'<w:numbering {NS}><w:abstractNum w:abstractNumId="7">' + "".join(
        f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{f}"/><w:pStyle w:val="{s}"/><w:lvlText w:val="{t}"/></w:lvl>' for i, (f, t, s) in enumerate(LEVELS)
    ) + '</w:abstractNum><w:num w:numId="3"><w:abstractNumId w:val="7"/></w:num></w:numbering>'
    sty = f'<w:styles {NS}>' + "".join(
        f'<w:style w:styleId="{s}"><w:pPr><w:numPr>{"" if i == 0 else f"""<w:ilvl w:val="{i}"/>"""}<w:numId w:val="3"/></w:numPr></w:pPr></w:style>' for i, (_, _, s) in enumerate(LEVELS)) + "</w:styles>"
    body = "".join(f'<w:p><w:pPr>{f"""<w:pStyle w:val="{s}"/>""" if s else ""}</w:pPr>{t if t.startswith("<") else f"<w:r><w:t>{t}</w:t></w:r>"}</w:p>' for s, t in paras)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f"<w:document {NS}><w:body>{body}{extra}</w:body></w:document>")
        z.writestr("word/numbering.xml", num)
        z.writestr("word/styles.xml", sty)
    return path


def test_word_numbering_is_rebuilt_so_clauses_can_be_cited(tmp_path):
    f = docx(tmp_path / "s.docx", [("PRT", "GENERAL"), ("ART", "SUMMARY"), ("PR1", "Pumps."), ("PRT", "PRODUCTS"), ("ART", "PUMPS"),
                                   ("PR1", "Casing: Cast iron."), ("PR1", "Seal:"), ("PR2", "Mechanical."), ("ART", "MOTORS"), ("PR1", "Service factor: 1.15.")])
    d = docs.load(f)
    assert [c.locator for c in spec.products(spec.parse(d))] == ["2.1.A", "2.1.B.1", "2.2.A"]
    assert verify(d, "Casing: Cast iron.", 1)


def test_deleted_words_are_left_out_and_tables_stay_in_rows(tmp_path):
    t = ('<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Base price</w:t></w:r></w:p></w:tc><w:tc><w:p><w:r><w:t>$41,800</w:t></w:r></w:p></w:tc></w:tr></w:tbl>')
    f = docx(tmp_path / "b.docx", [("", "<w:r><w:t>Delivery </w:t></w:r><w:del><w:r><w:delText>11</w:delText></w:r></w:del><w:ins><w:r><w:t>14 weeks</w:t></w:r></w:ins>"),
                                   ("", '<w:r><w:br w:type="page"/><w:lastRenderedPageBreak/><w:t>Second page</w:t></w:r>')], t)
    d = docs.load(f)
    assert len(d.pages) == 2 and d.pages[0].text == "Delivery 14 weeks"
    assert d.pages[1].text.splitlines() == ["Second page", "Base price  $41,800"]
    assert sources.show(f, 2, "Base price  $41,800")["found"] == 1


def test_excel_sheets_are_pages_and_an_unsaved_formula_is_not_a_number(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pricing"
    ws.append(["Item", "Price", "Efficiency"])
    ws.append(["Pumps", 41800, 0.72])
    ws["B2"].number_format, ws["C2"].number_format = '"$"#,##0', numbers.FORMAT_PERCENTAGE
    ws.append(["Total", "=SUM(B2:B2)"])
    wb.create_sheet("Terms").append(["Delivery", "14 weeks"])
    wb.save(tmp_path / "bid.xlsx")
    d = docs.load(tmp_path / "bid.xlsx")
    assert d.pages[0].text.splitlines() == ["Sheet: Pricing", "Item  Price  Efficiency", "Pumps  $41,800  72%", f"Total  {office.NO_VALUE}"]
    assert d.pages[1].text == "Sheet: Terms\nDelivery  14 weeks"


@pytest.mark.parametrize("name", ["x.docx", "x.xlsx"])
def test_a_damaged_office_file_is_refused_with_a_reason(tmp_path, name):
    (tmp_path / name).write_bytes(b"not a zip")
    with pytest.raises(ValueError, match="not a readable Office file"):
        docs.load(tmp_path / name)


def test_xml_entities_are_refused(tmp_path):
    with zipfile.ZipFile(tmp_path / "e.docx", "w") as z:
        z.writestr("word/document.xml", '<!DOCTYPE a [<!ENTITY x "y">]><a>&x;</a>')
    with pytest.raises(ValueError, match="not accepted"):
        docs.load(tmp_path / "e.docx")


def test_the_bid_tab_totals_are_live_and_document_text_is_never_a_formula():
    res = json.loads((ROOT / "examples/package_GEN.json").read_text(encoding="utf-8"))
    res["findings"][0]["claim"] = "=HYPERLINK(\"http://x\")"
    f = next(f for f in res["findings"] if f["needs_human"])
    wb = openpyxl.load_workbook(io.BytesIO(workbook.build(res, {f["id"]: {"decision": "agree", "note": "checked"}})))
    assert wb.sheetnames == ["Bid tab", "Open items", "All findings", "Draft messages"]
    ws, lb = wb["Bid tab"], res["result"]["parts"]["level_bids"]
    rows = {ws.cell(r, 2).value: r for r in range(1, ws.max_row + 1)}
    n = len(lb["scope"])
    for i, b in enumerate(lb["matrix"]):
        base = rows["Base price"]
        vals = [ws.cell(r, 3 + i).value for r in range(base, base + n + 1)]
        assert sum(v for v in vals if isinstance(v, (int, float))) == lb["leveling"][b]["adjusted"]
        assert str(ws.cell(rows["Leveled total"], 3 + i).value).startswith("=")
    items = wb["All findings"]
    assert items["B2"].data_type == "s" and items["B2"].value.startswith("=HYPERLINK")
    assert any(r[7].value == "agree" for r in wb["Open items"].iter_rows(min_row=2))
