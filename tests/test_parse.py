from billreader.parse import parse_bill, parse_expiry, parse_pack, parse_number

GOOD = '{"supplier":"Anon Pharma","invoice_no":"17","date":"02-10-2021","items":[' \
       '{"name":"AZI 500","pack":"1*3","batch":"O71","expiry":"6/24","qty":"20","free":"0","mrp":"71.33","rate":"37.20","discount":"0","gst":"12","amount":"744.00"},' \
       '{"name":"GRIS 250","pack":"1*10","batch":"G14","expiry":"1/23","qty":"150","free":"0","mrp":"60","rate":"27.00","discount":"0","gst":"12","amount":"4,050.00"}],"total":"5369.00"}'


def test_plain_and_fenced_json_parse_the_same():
    a, b = parse_bill(GOOD), parse_bill("Here you go:\n```json\n" + GOOD + "\n```")
    assert [r.name for r in a.rows] == [r.name for r in b.rows] == ["AZI 500", "GRIS 250"]
    assert a.rows[1].amount == 4050.0
    assert a.total == 5369.0 and a.invoice_no == "17" and not a.truncated


def test_truncated_json_keeps_complete_rows_and_says_so():
    bill = parse_bill(GOOD[: GOOD.index('"batch":"G14"') + 5])
    assert [r.name for r in bill.rows] == ["AZI 500"]
    assert bill.truncated


def test_bare_array_is_accepted():
    bill = parse_bill('[{"name":"X","qty":2}]')
    assert bill.rows[0].qty == 2 and not bill.truncated


def test_text_without_json_gives_no_rows():
    bill = parse_bill("I don't know.")
    assert bill.rows == [] and bill.truncated


def test_row_spans_point_at_the_row_text():
    bill = parse_bill(GOOD)
    s, e = bill.rows[1].span
    assert GOOD[s:e].startswith('{"name":"GRIS 250"') and GOOD[s:e].endswith("}")


def test_null_words_become_blank():
    row = parse_bill('{"items":[{"name":"X","batch":"N/A","expiry":null,"qty":"-"}]}').rows[0]
    assert row.batch == "" and row.expiry is None and row.qty is None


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
