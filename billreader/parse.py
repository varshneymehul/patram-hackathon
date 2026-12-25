"""Turn Patram's text into rows. Parses and normalises only; never fills in a value Patram did not read."""
from __future__ import annotations

import itertools
import math
import re

from .schema import Bill, Row

_BLANK = {"", "-", "--", "null", "none", "n/a", "na", "nil", "unclear", "unreadable", "i don't know"}
_MONTHS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


def text(v) -> str:
    s = "" if v is None else str(v).strip()
    return "" if s.lower() in _BLANK else s


def parse_number(v) -> float | None:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v) if math.isfinite(v) else None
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


def split_qty(v) -> tuple[float | None, float | None]:
    """Some bills print billed and free quantity together: 12+2."""
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*\+\s*(\d+(?:\.\d+)?)", text(v))
    return (float(m[1]), float(m[2])) if m else (parse_number(v), None)


def parse_gst(cells: list[str]) -> float | None:
    """12, or CGST and SGST halves as two columns or as 6.+6. in one."""
    parts = [parse_number(p) for c in cells for p in text(c).split("+") if p.strip()]
    if not parts or None in parts:
        return None
    return sum(parts) if len(parts) == 2 and parts[0] == parts[1] else parts[0]


_FIELDS = {
    "name": r"(product|item|description|particular|medicine|goods)",
    "batch": r"batch",
    "expiry": r"exp",
    "pack": r"pack",
    "mrp": r"(mrp|m r p)",
    "qty_free": r"^(free|fr|fq|qty ?disc|free ?qty)$",
    "qty": r"^(qty|quantity|billed)",
    "ignore": r"(hsn|^sr|^s ?no|^sl|rack|loc|mfg|mfr|comp|net rate|gst ?a|gst v|gst$(?<=cgst|sgst|igst)|sch|scm|disc?(ount)? ?a|ds a|mrp value)",
    "rate": r"(rate|^ptr|^p t r|price)",
    "gst": r"(gst|^%$|^tax ?%|^vat)",
    "amount": r"(amount|amt|taxable|value|total)",
    "discount": r"(^di|^ds|^cd|dis)",
}


def map_headers(headers: list[str]) -> list[str]:
    out = []
    for h in headers:
        clean = re.sub(r"\s+", " ", re.sub(r"[^a-z%]+", " ", h.lower())).strip()
        plain = clean.replace("%", "").strip() or clean
        kind = next((k for k, rx in _FIELDS.items() if re.search(rx, plain) or (k == "gst" and re.search(rx, clean))), "ignore")
        if kind == "ignore" and "gst" in clean and ("%" in clean or ("sgst" in clean and "cgst" in clean)):
            kind = "gst"
        # A plain "Disc" beside the quantity holds the free quantity on these bills, not a percentage.
        if kind == "discount" and "%" not in clean and out and out[-1] == "qty":
            kind = "qty_free"
        out.append(kind)
    return out


def _fit(kinds: list[str], cells: list[str]) -> float:
    """How well cells suit their columns. Used only to place cells when a column has no printed header."""
    score, qty, rate, less, amounts = 0.0, None, None, 0.0, []
    for kind, cell in zip(kinds, cells):
        if not cell:
            continue
        n = parse_number(cell)
        money = bool(re.fullmatch(r"[\d,]+\.\d{2,4}", cell))
        good = {"name": bool(re.search(r"[A-Za-z]{3}", cell)), "expiry": parse_expiry(cell) is not None,
                "batch": any(c.isdigit() for c in cell) and not money and parse_expiry(cell) is None,
                "pack": parse_pack(cell) is not None or bool(re.search(r"\d", cell)) and not money,
                "mrp": money, "rate": money, "amount": n is not None and "." in cell,
                "qty": split_qty(cell)[0] is not None and not money, "qty_free": n is not None and not money,
                "gst": parse_gst([cell]) is not None and parse_gst([cell]) <= 40,
                "discount": n is not None and n < 100}.get(kind)
        score += 0 if good is None else (1 if good else -1.5)
        if kind == "qty":
            qty = split_qty(cell)[0]
        elif kind == "rate":
            rate = n
        elif kind == "discount" and n is not None:
            less = n
        elif kind == "amount" and n is not None:
            amounts.append(n)
    if qty and rate and any(abs(qty * rate * k - a) <= 0.55 for a in amounts for k in (1, 1 - less / 100)):
        score += 3
    return score


def _align(kinds: list[str], cells: list[tuple[str, int, int]]) -> list[tuple[str, int, int] | None]:
    """Keep the row as printed unless dropping or inserting cells makes it fit its headers clearly better."""
    n, extra = len(kinds), len(cells) - len(kinds)

    def fit(option):
        return _fit(kinds, [c[0] if c else "" for c in option])

    def edits(drops: int, gaps: int):
        for drop in itertools.combinations(range(len(cells)), drops):
            kept = [c for i, c in enumerate(cells) if i not in drop]
            for gap in itertools.combinations(range(n), gaps):
                left = iter(kept)
                yield [None if i in gap else next(left) for i in range(n)]
    plain = (cells + [None] * n)[:n]
    if abs(extra) > 2:
        return plain
    if extra == 0:
        # One column without a header plus one blank left out: the count matches but the cells have moved.
        best = max(edits(1, 1), key=fit)
        return best if fit(best) >= fit(plain) + 3 else plain
    return max(edits(max(extra, 0), max(-extra, 0)), key=fit)


def _cells(line: str, start: int) -> list[tuple[str, int, int]]:
    """Cell text with its place in the whole answer."""
    out, at = [], 1
    for part in line[1:].rstrip().removesuffix("|").split("|"):
        lead = len(part) - len(part.lstrip())
        value = part.strip()
        out.append((value, start + at + lead, start + at + lead + len(value)))
        at += len(part) + 1
    return out


def _row(kinds: list[str], cells: list[tuple[str, int, int] | None]) -> Row:
    found: dict[str, list[tuple[str, int, int]]] = {}
    for kind, cell in zip(kinds, cells):
        if cell and text(cell[0]):
            found.setdefault(kind, []).append(cell)

    def first(kind: str) -> str:
        return found[kind][0][0] if kind in found else ""
    qty, free = split_qty(first("qty"))
    amounts = [n for c in found.get("amount", []) if (n := parse_number(c[0])) is not None]
    row = Row(name=text(first("name")), pack_text=text(first("pack")), pack=parse_pack(first("pack")),
              batch=text(first("batch")), expiry_text=text(first("expiry")), expiry=parse_expiry(first("expiry")),
              qty=qty, free=free if free is not None else parse_number(first("qty_free")), mrp=parse_number(first("mrp")),
              rate=parse_number(first("rate")), discount=parse_number(first("discount")),
              gst=parse_gst([c[0] for c in found.get("gst", [])[:2]]),
              amount=amounts[-1] if amounts else None, amounts=amounts)
    row.spans = {k: (v[-1] if k == "amount" else v[0])[1:] for k, v in found.items()
                 if k in ("name", "batch", "expiry", "qty", "mrp", "amount")}
    return row


def parse_bill(raw: str) -> Bill:
    """Four 'Label: value' lines, then a Markdown table in the bill's own columns."""
    bill, kinds, at = Bill(), None, 0
    for line in raw.splitlines(keepends=True):
        start, at = at, at + len(line)
        start += len(line) - len(line.lstrip())
        line = line.strip()
        if not line.startswith("|"):
            m = re.match(r"\W*(supplier|invoice no|date|total)\W*:\W*(.*)", line, re.I)
            if m and kinds is None:
                value = text(m[2].strip("* "))
                match m[1].lower():
                    case "supplier": bill.supplier = value
                    case "invoice no": bill.invoice_no = value
                    case "date": bill.date_text = value
                    case "total": bill.total = parse_number(value)
            continue
        if re.fullmatch(r"[|\s:\-]+", line) and "-" in line:
            continue
        if kinds is None:
            kinds = map_headers([c[0] for c in _cells(line, start)])
            continue
        cells = _cells(line, start)
        if not line.endswith("|") or len(cells) < len(kinds) - 2:
            bill.truncated = True  # stopped in the middle of a row; a half-read row is worse than none
            continue
        row = _row(kinds, _align(kinds, cells))
        if re.match(r"(sub ?|grand ?)?total\b", row.name, re.I) or not (row.name or row.batch):
            continue
        bill.rows.append(row)
    if kinds is None:
        bill.truncated = True
    return bill
