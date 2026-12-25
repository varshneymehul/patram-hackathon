import pytest

from billreader.schema import Bill, Row
from billreader.scoring import score_bill, score_gst, summarise, wilson

PUBLIC = {"id": "b", "required": [{"brand": "Azicip 500", "qty": 20, "pack": 3, "amounts": [744.0, 833.28]}], "optional": ["Megaheal cream"]}
EXTRA = {"lines": [{"batch": ["O71"], "expiry": "06/24", "mrp": 71.33}]}


def score(status="OK", rows=None, warnings=(), **over):
    row = dict(name="AZICIP 500 TAB", qty=20.0, amount=744.0, batch="o-71", expiry=(2024, 6), mrp=71.33, status=status)
    bill = Bill(rows=[Row(**{**row, **over})] if rows is None else rows, warnings=list(warnings))
    return summarise([score_bill(PUBLIC, EXTRA, bill)])


def test_perfect_reading():
    s = score()
    assert s["right"] == s["public_ok"] == 1 and s["silent"] == s["invented"] == 0
    assert all(k == n for k, n in s["fields"].values())


def test_wrong_batch_is_silent_only_when_not_flagged():
    assert score(batch="O77")["silent"] == 1
    assert score(batch="O77", status="CHECK")["silent"] == 0
    held, posted = score(batch="O77", status="CHECK"), score(batch="O77")
    assert (held["wrong_to_stock_no_gate"], held["wrong_to_stock"], posted["wrong_to_stock"]) == (1, 0, 1)
    assert score(batch="O77")["public_ok"] == 1  # the public rule does not look at batch


def test_missed_line_is_wrong_everywhere():
    s = score(rows=[])
    assert s["missed"] == 1 and all(k == 0 for k, _ in s["fields"].values()) and s["silent"] == 1
    assert score(rows=[], warnings=["cut off"])["silent"] == 0


def test_invented_lines_exclude_optional_products():
    extra = [Row(name="AZICIP 500", qty=20.0, amount=744.0), Row(name="MEGAHEAL 15 GM CRM"), Row(name="ZZTOP")]
    assert score(rows=extra)["invented"] == 1


@pytest.mark.parametrize("value,ok", [(744.4, 1), (833.0, 1), (745.0, 0), (None, 0)])
def test_any_printed_amount_within_half_a_rupee(value, ok):
    assert score(amount=value)["fields"]["amount"] == (ok, 1)


def test_unlabelled_field_is_not_scored():
    extra = {"lines": [{"batch": None, "expiry": None, "mrp": 71.33}]}
    s = summarise([score_bill(PUBLIC, extra, Bill(rows=[Row(name="AZICIP 500", qty=20.0, amount=744.0, mrp=71.33)]))])
    assert s["right"] == 1 and "batch" not in s["fields"]


def test_wilson():
    lo, hi = wilson(81, 125)
    assert lo == pytest.approx(0.561, abs=0.002) and hi == pytest.approx(0.726, abs=0.002)


def test_gst_invoice():
    gold = {"id": "g", "invoice_no": "INV/39", "items": [{"name": "Ball Pen (Box of 50)", "qty": 4.0, "rate": 346.0, "gst": 18.0, "amounts": [1384.0]}]}
    good = Row(name="Ball Pen (Box of 50)", qty=4.0, rate=346.0, gst=18.0, amount=1384.0)
    s = score_gst(gold, Bill(invoice_no="INV/39", rows=[good, Row(name="Zebra crossing")]))
    assert s["invoice_no"] and all(s["lines"][0].values()) and s["invented"] == 1
    assert not any(score_gst(gold, Bill())["lines"][0].values())


def test_misread_name_counts_towards_wrong_rows_reaching_stock():
    held = score(rows=[Row(name="GERRY ZZTOP", status="CHECK")])
    posted = score(rows=[Row(name="GERRY ZZTOP", status="OK")])
    assert (held["wrong_to_stock_no_gate"], held["wrong_to_stock"]) == (1, 0)
    assert posted["wrong_to_stock"] == 1
