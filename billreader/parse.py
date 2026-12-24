"""Turn Patram's text into rows. Parses and normalises only; never fills in a value Patram did not read."""
from __future__ import annotations

import json
import re

from .schema import Bill, Row

_BLANK = {"", "-", "--", "null", "none", "n/a", "na", "nil", "unclear", "unreadable", "i don't know"}
_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
_DECODER = json.JSONDecoder()


def text(v) -> str:
    s = "" if v is None else str(v).strip()
    return "" if s.lower() in _BLANK else s


def parse_number(v) -> float | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    s = re.sub(r"(?i)^(rs\.?|inr|₹)\s*", "", text(v)).replace(",", "").rstrip("% ").strip()
    return float(s) if re.fullmatch(r"-?(\d+\.?\d*|\.\d+)", s) else None


def parse_pack(v) -> int | None:
    """Units in one strip: 1*10 -> 10, 10X15 -> 15, 15'S -> 15. Weights and volumes have no unit count."""
    s = text(v).upper()
    if re.search(r"\d\s*(GM|G|ML|MG|KG|LTR|L)\b", s):
        return None
    numbers = re.findall(r"\d+", s)
    return int(numbers[-1]) if numbers else None


def parse_expiry(v) -> tuple[int, int] | None:
    s = text(v).lower()
    m = re.fullmatch(r"([a-z]{3})[a-z]*[\s\-/.']*(\d{2}|\d{4})", s)
    if m and m[1] in _MONTHS:
        month, year = _MONTHS[m[1]], int(m[2])
    else:
        parts = re.fullmatch(r"(?:\d{1,2}[\-/.\s])?(\d{1,2})[\-/.\s]+(\d{4}|\d{2})", s)
        if not parts:
            return None
        month, year = int(parts[1]), int(parts[2])
    year += 2000 if year < 100 else 0
    return (year, month) if 1 <= month <= 12 and 2000 <= year <= 2099 else None


def _row(d: dict, span: tuple[int, int]) -> Row:
    return Row(
        name=text(d.get("name")), pack_text=text(d.get("pack")), pack=parse_pack(d.get("pack")),
        batch=text(d.get("batch")), expiry_text=text(d.get("expiry")), expiry=parse_expiry(d.get("expiry")),
        qty=parse_number(d.get("qty")), free=parse_number(d.get("free")), mrp=parse_number(d.get("mrp")),
        rate=parse_number(d.get("rate")), discount=parse_number(d.get("discount")), gst=parse_number(d.get("gst")),
        amount=parse_number(d.get("amount")), span=span)


def _header(raw: str, key: str):
    m = re.search(rf'"{key}"\s*:\s*("(?:[^"\\]|\\.)*"|-?[\d.]+|null)', raw)
    return json.loads(m[1]) if m else None


def parse_bill(raw: str) -> Bill:
    """Reads row objects one at a time, so an answer cut off part-way keeps every complete row."""
    bill = Bill()
    m = re.search(r'"items"\s*:\s*\[', raw)
    pos = m.end() if m else raw.find("[") + 1
    if pos == 0:
        bill.truncated = True
        return bill
    outside = raw[: m.start()] if m else ""
    while True:
        while pos < len(raw) and raw[pos] in " \t\r\n,":
            pos += 1
        if pos >= len(raw) or raw[pos] != "{":
            bill.truncated = pos >= len(raw) or raw[pos] != "]"
            break
        try:
            item, end = _DECODER.raw_decode(raw, pos)
        except json.JSONDecodeError:
            bill.truncated = True
            break
        row = _row(item, (pos, end))
        if row.name or row.amount is not None:
            bill.rows.append(row)
        pos = end
    outside += raw[pos:]
    bill.supplier = text(_header(outside, "supplier"))
    bill.invoice_no = text(_header(outside, "invoice_no"))
    bill.date_text = text(_header(outside, "date"))
    bill.total = parse_number(_header(outside, "total"))
    return bill
