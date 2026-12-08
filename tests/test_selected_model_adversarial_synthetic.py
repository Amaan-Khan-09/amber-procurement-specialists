"""Adversarial cases for the selected-model table path (tester's table, cases 1-6).
A deviation read from the selected column or row may stay autonomous; a pass from the table path stays with a
person unless the earlier path also passes. Invented model numbers, ratings and layouts only."""

from amber import submittal
from amber.docs import Document, Page
from amber.schema import RunInfo, ToolResult, Verdict

OUTPUT = {"kind": "numeric", "attribute": "rated_output_kW", "op": ">=", "value": 500, "unit": "kW",
          "_spec_quote": "Rated output shall be at least 500 kW."}
PRESSURE = {"kind": "numeric", "attribute": "design_pressure_psi", "op": ">=", "value": 150, "unit": "psi",
            "_spec_quote": "Design pressure shall be at least 150 psi."}


def sheet(text):
    return Document("sheet", "sheet.txt", pages=[Page(1, text, raw=text)])


def offer(quote, value, unit="kW", meets="yes"):
    return {"cid": "C1", "stated": True, "values": [value], "unit": unit, "selected": None,
            "quote": quote, "page": 1, "meets": meets}


def finding(cond, o, doc):
    """Decide through decide_all and finalize, as a real check does, so needs_human is the real hand-off."""
    req = {"req_id": "R01", "requirement": cond["_spec_quote"],
           "spec_citation": {"doc_id": "spec", "page": 1, "quote": cond["_spec_quote"], "match": "exact"},
           "conditions": [{**{k: v for k, v in cond.items() if k != "_spec_quote"}, "cid": "C1"}]}
    findings, _ = submittal.decide_all([req], {"C1": o}, doc)
    return ToolResult(tool="check_submittal", findings=findings, result={},
                      run=RunInfo(models=[], latency_ms=0)).finalize().findings[0]


def sheet_quote(f):
    """The submittal evidence (decide_all lists the spec citation first)."""
    return " | ".join(c.quote for c in f.citations if c.doc_id == "sheet")


# 1. Substring model numbers
def test_case1_selected_tag_binds_exactly_not_to_a_longer_model_number():
    doc = sheet("Selected tag: KX-45\n"
                "Rating          KX-45           KX-450\n"
                "Rated output    450 kW          560 kW\n")
    f = finding(OUTPUT, offer("560 kW", "560 kW"), doc)
    assert f.status == Verdict.deviates and not f.needs_human
    assert "450 kW" in sheet_quote(f) and "560" not in sheet_quote(f)
    assert "KX-45 " in f.why


def test_case1_variant_tag_matching_only_longer_model_numbers_is_unclear():
    doc = sheet("Selected tag: KX-45\n"
                "Rating          KX-450          KX-450A\n"
                "Rated output    450 kW          560 kW\n")
    f = finding(OUTPUT, offer("560 kW", "560 kW"), doc)
    assert f.status == Verdict.unclear and f.needs_human


# 2. Selection mark in the wrong place
def test_case2_mark_in_a_footnote_does_not_bind_the_rating_table():
    doc = sheet("Rating          KX-450          KX-560\n"
                "Rated output    450 kW          560 kW\n"
                "\n"
                "Note 1: KX-560 (selected) applies to the site B accessory kit only.\n")
    f = finding(OUTPUT, offer("560 kW", "560 kW"), doc)
    assert f.status == Verdict.unclear and f.needs_human


def test_case2_mark_in_a_different_table_does_not_bind_the_rating_table():
    doc = sheet("Accessory       AK-10 (selected)     AK-20\n"
                "Kit weight      12 kg                15 kg\n"
                "\n"
                "Rating          KX-450          KX-560\n"
                "Rated output    450 kW          560 kW\n")
    f = finding(OUTPUT, offer("560 kW", "560 kW"), doc)
    assert f.status == Verdict.unclear and f.needs_human


# 3. Unavailable selected cell
def test_case3_unavailable_selected_cell_never_takes_another_column():
    for missing in ("N/A", "optional", "--"):
        doc = sheet("Rating          KX-450 (selected)    KX-560\n"
                    f"Rated output    {missing}                  560 kW\n")
        f = finding(OUTPUT, offer("560 kW", "560 kW"), doc)
        assert f.status == Verdict.unclear and f.needs_human, missing


# 4. Unit mismatch across columns
def test_case4a_kw_and_kva_in_one_row_are_never_mixed():
    doc = sheet("Rating          KX-450 (selected)    KX-560\n"
                "Rated output    520 kW               600 kVA\n")
    f = finding(OUTPUT, offer("600 kVA", "600 kVA", unit="kVA"), doc)
    assert f.status == Verdict.unclear and f.needs_human


def test_case4b_kpa_in_the_selected_column_is_converted_before_comparing():
    low = sheet("Rating           PV-10 (selected)    PV-20\n"
                "Design pressure  1000 kPa            175 psi\n")  # 1000 kPa = 145 psi, below 150 psi
    f = finding(PRESSURE, offer("175 psi", "175 psi", unit="psi"), low)
    assert f.status == Verdict.deviates and not f.needs_human
    assert "1000 kPa" in sheet_quote(f)
    high = sheet("Rating           PV-10 (selected)    PV-20\n"
                 "Design pressure  1100 kPa            140 psi\n")  # 1100 kPa = 159.5 psi
    f = finding(PRESSURE, offer("140 psi", "140 psi", unit="psi", meets="no"), high)
    assert f.status == Verdict.complies and f.needs_human  # a table pass the earlier path does not share


def test_case4b_selected_cell_without_a_unit_is_unclear():
    doc = sheet("Rating           PV-10 (selected)    PV-20\n"
                "Design pressure  1100                175 psi\n")
    f = finding(PRESSURE, offer("175 psi", "175 psi", unit="psi"), doc)
    assert f.status == Verdict.unclear and f.needs_human


# 5. Wrapped cell
def test_case5_row_with_fewer_values_than_columns_is_refused():
    doc = sheet("Rating               KX-450 (selected)    KX-560\n"
                "Rated output at      480 kW\n"
                "full load                                 560 kW\n")
    f = finding(OUTPUT, offer("560 kW", "560 kW"), doc)
    assert f.status == Verdict.unclear and f.needs_human


# 6. Safety net
def test_case6_table_pass_without_the_earlier_path_is_capped_and_handed_to_a_person():
    doc = sheet("Rating          KX-560 (selected)    KX-450 (reference)\n"
                "Rated output    560 kW               450 kW\n")
    f = finding(OUTPUT, offer("450 kW", "450 kW", meets="no"), doc)
    assert f.status == Verdict.complies and f.confidence < 0.7 and f.needs_human
