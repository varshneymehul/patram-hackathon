import datetime as dt

import pytest

from billreader.checks import check_bill
from billreader.schema import Bill, Row
from billreader.stock import BadValue, Duplicate, Stock

FIXED = dict(name="Good Tab", batch="b1", expiry="01/24", qty="12+2", mrp="82.85", rate="59.18")


def make(number="17", second_amount=999.0):
    row = dict(batch="B1", expiry=(2024, 1), expiry_text="01/24", mrp=82.85, rate=59.18, gst=12.0)
    return check_bill(Bill(supplier="ABC", invoice_no=number, date_text="06/01/2022", rows=[
        Row(name="GOOD TAB", qty=2.0, free=1.0, amount=118.36, **row), Row(name="BAD TAB", qty=3.0, amount=second_amount, **row)]))


@pytest.fixture
def stock(tmp_path):
    return Stock(tmp_path / "s.db")


def names(stock):
    return {r["name"]: r["strips"] for r in stock.on_hand()}


def test_only_rows_that_pass_reach_stock(stock):
    stock.add_bill(make(), b"p1")
    assert names(stock) == {"GOOD TAB": 3}  # billed plus free
    assert [w["as_read"]["name"] for w in stock.waiting()] == ["BAD TAB"]
    assert "does not match" in stock.waiting()[0]["reasons"][0]


def test_confirmed_row_posts_once_with_the_corrected_values(stock):
    bill = stock.add_bill(make(), b"p1")
    line = stock.waiting()[0]["id"]
    stock.confirm(line, FIXED)
    assert names(stock) == {"GOOD TAB": 17} and stock.waiting() == []
    assert [x["posted_by"] for x in stock.bill(bill)["lines"]] == ["checks", "person"]
    assert stock.on_hand()[0]["bills"] == [bill]
    with pytest.raises(KeyError):
        stock.confirm(line, FIXED)
    assert names(stock) == {"GOOD TAB": 17}


@pytest.mark.parametrize("bad", [{"batch": ""}, {"expiry": "13/24"}, {"qty": "0"}, {"qty": "x"}, {"mrp": ""}, {"name": " "}])
def test_incomplete_correction_is_refused_and_row_keeps_waiting(stock, bad):
    stock.add_bill(make(), b"p1")
    with pytest.raises(BadValue):
        stock.confirm(stock.waiting()[0]["id"], {**FIXED, **bad})
    assert len(stock.waiting()) == 1 and names(stock) == {"GOOD TAB": 3}


def test_rejected_row_never_reaches_stock(stock):
    stock.add_bill(make(), b"p1")
    stock.reject(stock.waiting()[0]["id"])
    assert stock.waiting() == [] and names(stock) == {"GOOD TAB": 3}


def test_same_bill_is_not_posted_twice(stock):
    first = stock.add_bill(make(), b"p1")
    for photo in (b"p1", b"another photo of it"):
        with pytest.raises(Duplicate) as e:
            stock.add_bill(make(), photo)
        assert e.value.bill_id == first
    assert names(stock) == {"GOOD TAB": 3}
    stock.add_bill(make(), b"p3", allow_same_number=True)  # two suppliers can share a number and date
    stock.add_bill(make("18"), b"p4")
    assert names(stock) == {"GOOD TAB": 9}


def test_bills_without_a_number_are_not_confused(stock):
    stock.add_bill(make(""), b"p1")
    stock.add_bill(make(""), b"p2")
    assert names(stock) == {"GOOD TAB": 6}


@pytest.mark.parametrize("day,state", [("2023-09-30", "good"), ("2023-10-01", "soon"), ("2024-01-31", "soon"), ("2024-02-01", "expired")])
def test_expiry_state(stock, day, state):
    stock.add_bill(make(), b"p1")
    assert stock.on_hand(dt.date.fromisoformat(day))[0]["expiry_state"] == state


@pytest.mark.parametrize("bad", [{"free": "x"}, {"qty": float("nan")}, {"mrp": float("inf")}])
def test_unreadable_numbers_are_refused(bad):
    from billreader.stock import _clean
    with pytest.raises(BadValue):
        _clean({"name": "A", "batch": "B1", "expiry": "08/27", "qty": 2, "free": None, "mrp": 10, "rate": 5, **bad})


def test_bill_list_counts_rows_and_bill_shows_corrected_values(stock):
    bill_id = stock.add_bill(make(), b"p1")
    assert [(b["id"], b["posted"], b["waiting"]) for b in stock.bills()] == [(bill_id, 1, 1)]
    stock.confirm(stock.waiting()[0]["id"], {**FIXED, "mrp": "90"})
    line = stock.bill(bill_id)["lines"][1]
    assert (line["as_read"]["mrp"], line["mrp"], line["posted_by"]) == (82.85, 90, "person")
