from billreader.checks import check_bill
from billreader.schema import Bill, Row


def bill(date="02-10-2021", total=None, unsure=(), **over):
    row = dict(name="AZI 500", batch="O71", expiry_text="6/24", expiry=(2024, 6), qty=20.0, mrp=71.33, rate=37.2,
               discount=0.0, gst=12.0, amount=744.0, unsure=list(unsure))
    return check_bill(Bill(date_text=date, total=total, rows=[Row(**{**row, **over})]))


def why(b):
    return " | ".join(b.rows[0].reasons)


def test_ae1_consistent_row_is_ok():
    assert bill().rows[0].status == "OK"


def test_ae2_wrong_quantity_is_caught_and_explained():
    b = bill(qty=26.0)
    assert b.rows[0].status == "CHECK"
    assert all(w in why(b) for w in ("Quantity", "rate", "amount"))


def test_ae3_impossible_expiry_is_caught_and_text_kept():
    b = bill(expiry=None, expiry_text="13/24")
    assert b.rows[0].status == "CHECK" and b.rows[0].expiry_text == "13/24" and "Expiry" in why(b)


def test_discounted_and_gst_inclusive_amounts_reconcile():
    assert bill(discount=9.0, qty=5.0, rate=57.04, amount=259.53, mrp=79.86).rows[0].status == "OK"
    assert bill(discount=9.0, qty=5.0, rate=57.04, amount=290.67, mrp=79.86).rows[0].status == "OK"


def test_expiry_before_bill_date():
    assert "before the bill" in why(bill(expiry=(2021, 6)))


def test_expiry_too_far_away():
    assert bill(expiry=(2039, 6)).rows[0].status == "CHECK"


def test_rate_above_mrp():
    assert "MRP" in why(bill(mrp=30.0))


def test_mrp_that_fits_the_rate_after_one_digit_is_flagged():
    assert "109.00 would" in why(bill(mrp=189.0, rate=77.86, qty=20.0, amount=1557.2))
    assert bill(mrp=109.0, rate=77.86, qty=20.0, amount=1557.2).rows[0].status == "OK"
    assert bill(mrp=150.0, rate=77.86, qty=20.0, amount=1557.2).rows[0].status == "OK"  # simply another margin


def test_missing_fields_are_flagged():
    assert "Batch" in why(bill(batch=""))
    assert "MRP" in why(bill(mrp=None))
    assert "Quantity" in why(bill(qty=None))


def test_unusual_gst_rate():
    assert "GST" in why(bill(gst=13.0))


def test_unsure_cells_are_named():
    assert "batch, MRP" in why(bill(unsure=["batch", "mrp"]))


def test_any_printed_amount_may_match():
    assert bill(amount=833.0, gst=None, amounts=[744.0, 833.0]).rows[0].status == "OK"


def test_bill_total_that_no_reading_explains_is_warned():
    assert bill(total=833.28).warnings == []  # 744 + 12% GST
    assert bill(total=744.0).warnings == []
    assert bill(total=1500.0).warnings


def test_total_after_discount_and_gst():
    assert bill(qty=5.0, rate=123.75, mrp=173.25, discount=5.0, amount=618.75, total=658.0).warnings == []
