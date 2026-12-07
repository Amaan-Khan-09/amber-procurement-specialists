"""Synthetic bid-form table evidence; independent of frozen bid documents."""

from amber.bids import level, read_form
from amber.docs import Document, Page


def test_allowance_table_row_recovers_full_verified_citation():
    source = ("Quantity: 2 sets\n"
              "2. Owner's leveling allowances\n"
              "Where a bid excludes an item, add the allowance for comparison.\n"
              "Item  Allowance used for leveling  Amount (USD)\n"
              "S2  Sound enclosure  38,000 per set\n"
              "3. Commercial terms")

    class Reader:
        def json(self, *_args, **_kwargs):
            return {"quantity": 2, "quantity_quote": "Quantity: 2 sets", "scope": [],
                    "allowances": [{"scope_id": "S2", "amount": 38000,
                                    "basis": "per_unit", "quote": "38,000 per set"}]}

    form = read_form(Reader(), Document("form", "form.txt", [Page(1, source)]))
    allowance = next(a for a in form["allowances"] if a["scope_id"] == "S2")
    assert allowance["citation"]["quote"].startswith("S2 Sound enclosure")
    bid = {"base_total": 100000, "items": {"S2": {"status": "excluded"}}}
    assert level(form, {"A": bid})["A"]["adjusted"] == 176000

    allowance["amount"] = 39000
    assert level(form, {"A": bid})["A"]["adjusted"] is None
    allowance["amount"], allowance["basis"] = 38000, "lump_sum"
    assert level(form, {"A": bid})["A"]["adjusted"] is None
    allowance["basis"], allowance["scope_id"] = "per_unit", "S3"
    assert level(form, {"A": bid})["A"]["adjusted"] is None
