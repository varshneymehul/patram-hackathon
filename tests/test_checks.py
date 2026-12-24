from billreader.checks import check_bill
from billreader.parse import parse_bill
import json


def bill(date="02-10-2021", total=None, confidences=None, min_confidence=0.0, **over):
    item = dict(name="AZI 500", pack="1*3", batch="O71", expiry="6/24", qty="20", free="0", mrp="71.33",
                rate="37.20", discount="0", gst="12", amount="744.00")
    item.update(over)
    b = parse_bill(json.dumps({"date": date, "total": total, "items": [item]}))
    if confidences:
        b.rows[0].confidence = confidences
    return check_bill(b, min_confidence=min_confidence)


def why(b):
    return " | ".join(b.rows[0].reasons)


def test_ae1_consistent_row_is_ok():
    assert bill().rows[0].status == "OK"


def test_ae2_wrong_quantity_is_caught_and_explained():
    b = bill(qty="26")
    assert b.rows[0].status == "CHECK"
    assert all(w in why(b) for w in ("Quantity", "rate", "amount"))


def test_ae3_impossible_expiry_is_caught_and_text_kept():
    b = bill(expiry="13/24")
    assert b.rows[0].status == "CHECK" and b.rows[0].expiry_text == "13/24" and "Expiry" in why(b)


def test_discounted_and_gst_inclusive_amounts_reconcile():
    assert bill(discount="9", qty="5", rate="57.04", amount="259.53", mrp="79.86").rows[0].status == "OK"
    assert bill(discount="9", qty="5", rate="57.04", amount="290.67", mrp="79.86").rows[0].status == "OK"


def test_expiry_before_bill_date():
    assert "before the bill" in why(bill(expiry="6/21"))


def test_expiry_too_far_away():
    assert bill(expiry="6/39").rows[0].status == "CHECK"


def test_rate_above_mrp():
    assert "MRP" in why(bill(mrp="30"))


def test_missing_fields_are_flagged():
    assert "Batch" in why(bill(batch=""))
    assert "MRP" in why(bill(mrp=None))
    assert "Quantity" in why(bill(qty=None))


def test_unusual_gst_rate():
    assert "GST" in why(bill(gst="13"))


def test_low_confidence_row_is_flagged():
    assert bill(confidences=0.4, min_confidence=0.5).rows[0].status == "CHECK"
    assert bill(confidences=0.6, min_confidence=0.5).rows[0].status == "OK"
    assert bill(min_confidence=0.5).rows[0].status == "OK"  # backend gives no confidence


def test_bill_total_that_no_reading_explains_is_warned():
    assert bill(total="833.28").warnings == []  # 744 + 12% GST
    assert bill(total="744").warnings == []
    assert bill(total="1500").warnings
