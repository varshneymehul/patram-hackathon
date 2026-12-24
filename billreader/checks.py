"""Decide which rows a person must look at, and say why in plain words."""
from __future__ import annotations

import re

from .schema import Bill, Row

GST_RATES = {0, 2.5, 5, 6, 9, 12, 14, 18, 28, 40}  # whole rates, and CGST/SGST halves as some bills print them
MAX_SHELF_YEARS = 6
_LABELS = {"name": "medicine", "batch": "batch", "expiry": "expiry", "qty": "quantity", "mrp": "MRP", "amount": "amount"}
# Cut-offs chosen on the dev bills only; see docs/writeup.md. A misspelt name is easy for a person to recognise later,
# a wrong batch or expiry is not, so those cells need more confidence.
DEFAULT_MIN_CONFIDENCE = 0.9
NAME_MIN_CONFIDENCE = 0.6


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.55, 0.002 * abs(b))


def _possible_amounts(row: Row) -> list[float]:
    """Bills print the line amount before or after discount and before or after GST."""
    gross = row.qty * row.rate
    less = row.discount or 0  # a percentage on most bills, rupees on some
    gst = row.gst or 0
    return [v * k for v in (gross, gross * (1 - less / 100), gross - less) for k in (1, 1 + gst / 100, 1 + 2 * gst / 100)]


def _year_month(date_text: str) -> tuple[int, int] | None:
    m = re.search(r"\d{1,2}[\-/.](\d{1,2}|[A-Za-z]{3})[A-Za-z]*[\-/.](\d{4}|\d{2})", date_text)
    if not m:
        return None
    from .parse import parse_expiry
    return parse_expiry(f"{m[1]}/{m[2]}")


def _row_reasons(row: Row, bill_month) -> list[str]:
    out = []
    if not row.name:
        out.append("Medicine name is missing.")
    if not row.batch:
        out.append("Batch number is missing.")
    if row.expiry is None:
        out.append(f"Expiry '{row.expiry_text}' is not a valid month and year." if row.expiry_text else "Expiry is missing.")
    elif bill_month:
        if row.expiry < bill_month:
            out.append("Expiry is before the bill date.")
        elif row.expiry[0] - bill_month[0] > MAX_SHELF_YEARS:
            out.append("Expiry is unusually far away.")
    for value, label in ((row.qty, "Quantity"), (row.mrp, "MRP"), (row.rate, "Rate"), (row.amount, "Amount")):
        if value is None:
            out.append(f"{label} is missing or not a number.")
    if _adds_up(row) is False:
        out.append(f"Quantity {row.qty:g} x rate {row.rate:g} does not match amount {row.amount:g}.")
    if row.mrp is not None and row.rate is not None and row.rate > row.mrp:
        out.append("Rate is higher than MRP.")
    likely = _mrp_one_digit_off(row)
    if likely is not None:
        out.append(f"MRP {row.mrp:.2f} does not fit the rate, but {likely:.2f} would.")
    if row.gst is not None and row.gst not in GST_RATES:
        out.append(f"GST {row.gst:g}% is not a usual rate.")
    if row.unsure:
        out.append("Patram was unsure about: " + ", ".join(_LABELS[k] for k in row.unsure) + ".")
    return out


def _usual_mrp(row: Row) -> float | None:
    """Most medicines are sold to chemists at MRP / (1 + GST) x 0.8."""
    return None if row.rate is None or row.gst not in (5, 12, 18) else row.rate * (1 + row.gst / 100) / 0.8


def _mrp_one_digit_off(row: Row) -> float | None:
    """When the MRP does not fit the usual margin but would after changing a single digit, that digit was probably
    misread. MRPs that are further away simply have another margin and are left alone."""
    expected = _usual_mrp(row)
    if row.mrp is None or expected is None or abs(row.mrp - expected) <= 0.02:
        return None
    digits = f"{row.mrp:.2f}"
    for i, old in enumerate(digits):
        for new in "0123456789" if old != "." else "":
            if new != old and abs(float(digits[:i] + new + digits[i + 1:]) - expected) <= 0.012:
                return float(digits[:i] + new + digits[i + 1:])
    return None


def proven_cells(row: Row) -> set[str]:
    """Cells confirmed by other numbers on the bill. Doubt about a character there does not matter."""
    out = set()
    if _adds_up(row):
        out |= {"qty", "amount"}
    expected = _usual_mrp(row)
    if row.mrp is not None and expected is not None and abs(row.mrp - expected) <= 0.02:
        out.add("mrp")
    return out


def _adds_up(row: Row) -> bool | None:
    if None in (row.qty, row.rate, row.amount):
        return None
    return any(_close(a, v) for a in (row.amounts or [row.amount]) for v in _possible_amounts(row))


def _total_explained(bill: Bill) -> bool:
    if bill.total is None or not bill.rows or any(r.amount is None for r in bill.rows):
        return True  # nothing to compare; the rows themselves are flagged
    for pick in (0, -1):  # first and last amount column
        for less in (0, 1):  # before or after the line discount
            for tax in (0, 1, 2):  # without GST, with it, or when each half is printed
                v = sum((r.amounts or [r.amount])[pick] * (1 - less * (r.discount or 0) / 100)
                        * (1 + tax * (r.gst or 0) / 100) for r in bill.rows)
                if abs(bill.total - v) <= max(1.5, 0.003 * v):
                    return True
    return False


def check_bill(bill: Bill) -> Bill:
    month = _year_month(bill.date_text)
    for row in bill.rows:
        row.reasons = _row_reasons(row, month)
        row.status = "CHECK" if row.reasons else "OK"
    bill.warnings = []
    if bill.truncated:
        bill.warnings.append("Patram's answer was cut off or unreadable. Some lines may be missing.")
    if not _total_explained(bill):
        bill.warnings.append("The lines do not add up to the bill total. A line may be missing, or a discount applies.")
    return bill
