"""Decide which rows a person must look at, and say why in plain words."""
from __future__ import annotations

import re

from .schema import Bill, Row

GST_RATES = {0, 2.5, 5, 6, 9, 12, 14, 18, 28, 40}  # whole rates, and CGST/SGST halves as some bills print them
MAX_SHELF_YEARS = 6
_LABELS = {"name": "medicine", "batch": "batch", "expiry": "expiry", "qty": "quantity", "mrp": "MRP", "amount": "amount"}
# Chosen on the dev bills only; see docs/writeup.md.
DEFAULT_MIN_CONFIDENCE = 0.5


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(0.55, 0.002 * abs(b))


def _possible_amounts(row: Row) -> list[float]:
    """Bills print the line amount before or after discount and before or after GST."""
    gross = row.qty * row.rate
    net = gross * (1 - (row.discount or 0) / 100)
    gst = row.gst or 0
    return [v * k for v in (gross, net) for k in (1, 1 + gst / 100, 1 + 2 * gst / 100)]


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
    printed = row.amounts or [row.amount]
    if None not in (row.qty, row.rate, row.amount) and not any(_close(a, v) for a in printed for v in _possible_amounts(row)):
        out.append(f"Quantity {row.qty:g} x rate {row.rate:g} does not match amount {row.amount:g}.")
    if row.mrp is not None and row.rate is not None and row.rate > row.mrp:
        out.append("Rate is higher than MRP.")
    if row.gst is not None and row.gst not in GST_RATES:
        out.append(f"GST {row.gst:g}% is not a usual rate.")
    if row.unsure:
        out.append("Patram was unsure about: " + ", ".join(_LABELS[k] for k in row.unsure) + ".")
    return out


def _total_explained(bill: Bill) -> bool:
    if bill.total is None or not bill.rows or any(r.amount is None for r in bill.rows):
        return True  # nothing to compare; the rows themselves are flagged
    plain = sum(r.amount for r in bill.rows)
    taxed = sum(r.amount * (1 + (r.gst or 0) / 100) for r in bill.rows)
    taxed_twice = sum(r.amount * (1 + 2 * (r.gst or 0) / 100) for r in bill.rows)
    return any(abs(bill.total - v) <= max(1.5, 0.01 * v) for v in (plain, taxed, taxed_twice))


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
