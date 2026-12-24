from billreader.parse import map_headers, parse_bill, parse_expiry, parse_gst, parse_number, parse_pack, split_qty

GOOD = """Supplier: Anon Pharma
Invoice no: 17
Date: 02-10-2021
Total: 5369.00

| Qty. | Disc | Product | HSN | Pack | Exp. | BatchNo. | MRP | Rate | Amount | Taxable | GST% | GST Amt. | Net Amt. |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 20 | 4 | AZI 500 | 3004 | 1*3 | 6/24 | O71 | 71.33 | 37.2000 | 744.00 | 744.00 | 12 | 89.28 | 833.28 |
| 150 | | GRIS 250 | 3004 | 1*10 | 1/23 | G14 | 60.00 | 27.0000 | 4,050.00 | 4050.00 | 12 | 486.00 | 4536.00 |
"""


def test_header_lines_and_columns():
    b = parse_bill(GOOD)
    assert (b.supplier, b.invoice_no, b.date_text, b.total, b.truncated) == ("Anon Pharma", "17", "02-10-2021", 5369.0, False)
    r = b.rows[0]
    assert (r.name, r.batch, r.expiry, r.qty, r.free, r.pack, r.mrp, r.rate, r.gst) == ("AZI 500", "O71", (2024, 6), 20, 4, 3, 71.33, 37.2, 12)
    assert r.amounts == [744.0, 744.0, 833.28] and r.amount == 833.28
    assert b.rows[1].free is None and b.rows[1].amounts[0] == 4050.0


def test_cut_off_answer_keeps_complete_rows_and_says_so():
    b = parse_bill(GOOD[: GOOD.index("G14")])
    assert [r.name for r in b.rows] == ["AZI 500"] and b.truncated


def test_no_table_gives_no_rows():
    b = parse_bill("I don't know.")
    assert b.rows == [] and b.truncated


def test_spans_point_at_the_cell_text():
    s, e = parse_bill(GOOD).rows[1].spans["batch"]
    assert GOOD[s:e] == "G14"


def test_column_without_a_header_is_skipped():
    shifted = GOOD.replace("| AZI 500 | 3004 |", "| AZI 500 | G41 | 3004 |").replace("| GRIS 250 | 3004 |", "| GRIS 250 | M01 | 3004 |")
    assert [(r.batch, r.expiry, r.mrp, r.qty, r.amount) for r in parse_bill(shifted).rows] == \
        [(r.batch, r.expiry, r.mrp, r.qty, r.amount) for r in parse_bill(GOOD).rows]


def test_same_cell_count_but_shifted():
    """Seen on a dev bill: the rack number has no header and the blank free-quantity cell was left out."""
    b = parse_bill("| Sr | Comp | Product Description | Qty | FR | Batch No. | Exp | Pack | HSN | MRP | P.T.R. | Taxable Amt. | GST% | Amount |\n"
                   "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|\n"
                   "| 1 | 0722 | SUN- | DULANE 20 TAB | 3 | SIC2193A | 04-23 | 1X10 TAB | 3004 | 105.00 | 75.00 | 225.00 | 12 | 252.00 |\n")
    r = b.rows[0]
    assert (r.name, r.qty, r.batch, r.expiry, r.mrp, r.rate, r.amount) == ("DULANE 20 TAB", 3, "SIC2193A", (2023, 4), 105, 75, 252)


def test_total_row_and_blank_words():
    b = parse_bill("| Product | Batch | Exp | Qty |\n|---|---|---|---|\n| X TAB | N/A | - | null |\n| Total | | | 5 |\n")
    assert len(b.rows) == 1 and b.rows[0].batch == "" and b.rows[0].expiry is None and b.rows[0].qty is None


def test_headers():
    assert map_headers(["Sr.", "HSN Code", "Description of Goods", "Batch", "Exp", "MRP", "Qty/Fr", "Rate", "Dis.%", "Taxable", "(%)", "SGST", "(%)", "CGST", "Amount"]) == \
        ["ignore", "ignore", "name", "batch", "expiry", "mrp", "qty", "rate", "discount", "amount", "gst", "ignore", "gst", "ignore", "amount"]
    assert map_headers(["P.T.R.", "Net Rate", "SGST +CGST", "GSTAmt.", "Disc", "FR", "Free", "Mfg.", "Rack"]) == \
        ["rate", "ignore", "gst", "ignore", "discount", "qty_free", "qty_free", "ignore", "ignore"]


def test_quantity_with_free_and_split_gst():
    assert split_qty("12+2") == (12.0, 2.0) and split_qty("5") == (5.0, None)
    assert parse_gst(["6.00", "6.00"]) == parse_gst(["6.+6."]) == parse_gst(["12"]) == 12.0
    assert parse_gst(["smudge"]) is None


def test_pack_forms():
    assert [parse_pack(p) for p in ("1*10", "10X15", "15'S", "10 TAB", "1x10x10", "70 GM", "")] == [10, 15, 15, 10, 10, None, None]


def test_expiry_forms_agree():
    assert {parse_expiry(e) for e in ("6/24", "06-2024", "JUN-24", "06/24", "Jun 2024", "30/06/2024")} == {(2024, 6)}
    assert parse_expiry("13/24") is None and parse_expiry("smudge") is None


def test_numbers():
    assert parse_number("4,050.00") == 4050.0
    assert parse_number("Rs. 12.50") == 12.5
    assert parse_number("12%") == 12.0
    assert parse_number("1O.5") is None
    assert parse_number(None) is None
