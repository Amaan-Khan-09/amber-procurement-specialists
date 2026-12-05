from pathlib import Path

import pytest

from amber import docs, spec

ROOT = Path(__file__).resolve().parents[1]
ALPHA = ROOT / "data/specs/project_alpha/26_32_13_engine_generators_ALPHA.pdf"
UH_RAW = ROOT / "data/specs/UH_263213_engine_generators.pdf"  # third-party, may be absent


@pytest.fixture(scope="module")
def alpha():
    return spec.parse(docs.load(ALPHA))


def by_loc(clauses, loc):
    return [c for c in clauses if c.locator == loc]


def test_finds_parts_and_products(alpha):
    assert {c.part for c in alpha} >= {1, 2, 3}
    assert len(spec.products(alpha)) > 60


def test_locators_and_titles(alpha):
    cap = by_loc(alpha, "2.1.C")
    assert cap and cap[0].title == "System Capacity"
    assert "480Y/277 volt" in cap[0].text
    gov = [c for c in alpha if c.title == "Governor"]
    assert gov and gov[0].locator == "2.1.D.3"


def test_inline_numbers_are_not_mistaken_for_markers(alpha):
    # "Division 22." and "0.8 PF" must stay inside their sentences
    assert not by_loc(alpha, "0.8")
    assert not any(c.text.startswith("22. ") for c in alpha)


def test_page_headers_are_removed(alpha):
    assert not any("PROJECT ALPHA - PHASE 1" in c.text for c in alpha)


def test_page_numbers_point_at_real_pages(alpha):
    d = docs.load(ALPHA)
    for c in spec.products(alpha)[:40]:
        first_words = " ".join(c.text.split()[:6])
        assert first_words.split()[1] in d.page(c.page).text


@pytest.mark.skipif(not UH_RAW.exists(), reason="third-party PDF not downloaded")
def test_works_on_an_unedited_third_party_spec():
    clauses = spec.parse(docs.load(UH_RAW))
    titles = {c.title for c in spec.products(clauses)}
    assert {"System Capacity", "Governor"} <= titles


def test_products_skips_bare_part2_heading_while_keeping_clauses_beneath_it():
    doc = docs.Document("spec", "spec.pdf", pages=[docs.Page(1, "PART 2 - PRODUCTS\n2.1 Continuous rating >= 500 kVA\n2.2 Voltage 480 V")])
    prods = spec.products(spec.parse(doc))
    assert [c.locator for c in prods] == ["2.1", "2.2"]
    inline = docs.Document("spec2", "spec2.pdf", pages=[docs.Page(1, "PART 2 - PRODUCTS Transformer shall be 500 kVA")])
    assert len(spec.products(spec.parse(inline))) == 1


def test_equipment_tag_in_article_heading_does_not_replace_first_requirement():
    doc = docs.Document("compressor", "compressor.txt", pages=[docs.Page(1,
        "PART 2 - PRODUCTS\n2.1 AIR COMPRESSOR, TAG AC-1\n"
        "A. Compressor shall be an oil-injected rotary screw type.\n"
        "B. Delivered capacity shall be at least 125 acfm.")])
    assert [c.locator for c in spec.products(spec.parse(doc))] == ["2.1.A", "2.1.B"]


def test_flat_dotted_clauses_keep_each_clause_number():
    doc = docs.Document("ats", "ats.txt", pages=[docs.Page(1,
        "PART 2 - PRODUCTS\n2.2 PERFORMANCE AND FEATURES\n"
        "2.2.A Short-circuit rating: Minimum 65 kA.\n"
        "2.2.B Ambient rating: Full rating at 40 C.\n"
        "2.2.C Bypass isolation: Provide closed-transition bypass.\n"
        "2.2.D Seismic: Required for 800 A and larger.")])
    assert [c.locator for c in spec.parse(doc) if c.locator.startswith("2.2.")] == [
        "2.2.A", "2.2.B", "2.2.C", "2.2.D"]
def test_addendum_is_flagged_when_application_is_unverified():
    from amber.docs import Document, Page
    from amber.spec import unapplied_addenda
    doc = Document("spec", "spec.txt", [Page(1, "Section 23 21 23\nAddendum 2: revise pump motor to 15 hp.")])
    assert unapplied_addenda(doc) == [(1, "Addendum 2: revise pump motor to 15 hp.")]
