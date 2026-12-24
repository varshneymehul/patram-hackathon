"""Baseline without Patram: pattern rules over the PP-OCRv5 text shipped with the dataset.

It looks for lines that carry an expiry date and takes the values around it. This is roughly what a shop could build
from a free OCR engine and a weekend of regular expressions.
"""
from __future__ import annotations

import re

from .parse import parse_expiry, parse_pack
from .schema import Bill, Row

_EXPIRY = re.compile(r"(?<![\d/.-])(0?[1-9]|1[0-2])\s?[/-]\s?(\d{2})(?![\d/-])")
_PACK = re.compile(r"\b\d{1,3}\s?[*xX]\s?\d{1,3}\w{0,3}\b|\b\d{1,3}\s?(?:'?S|TAB|CAP)\b", re.I)
_FORM = re.compile(r"\b(TAB|TABS|TABLET|CAP|CAPS|CAPSULE)\b", re.I)


def _is_batch(token: str) -> bool:
    return len(token) >= 3 and any(c.isdigit() for c in token) and not re.fullmatch(r"\d+[.,]\d+", token) \
        and not re.fullmatch(r"(3004|2106|3401|3304)\d*", token) and not _PACK.fullmatch(token)


def read_text(ocr: str) -> Bill:
    bill = Bill()
    for line in (ocr or "").splitlines():
        exp = _EXPIRY.search(line)
        money = [float(x.replace(",", "")) for x in re.findall(r"(?<![\d.])\d[\d,]*\.\d{2,4}(?!\d)", line)]
        if not exp or len(money) < 3:
            continue
        form = _FORM.search(line)
        head = line[: form.end()] if form else line[: exp.start()]
        name = re.sub(r"^[\d\s.|)]+", "", head).strip()
        if not re.search(r"[A-Za-z]{3}", name):
            continue
        before, after = line[: exp.start()].split(), line[exp.end():].split()
        beside = [t for t in (after[:1] + before[-1:]) if _is_batch(t)]
        row = Row(name=name, expiry_text=exp[0], expiry=parse_expiry(exp[0].replace(" ", "")),
                  batch=beside[0] if beside else "")
        pack = _PACK.search(line)
        if pack:
            row.pack_text, row.pack = pack[0], parse_pack(pack[0])
        # Use the arithmetic to tell the columns apart: some whole number on the line times a price gives another price.
        whole = [int(t) for t in re.findall(r"(?<![\d.*/xX-])\d{1,4}(?![\d.*/xX-])", line)]
        fits = [(q, r, a) for q in whole for r in money for a in money if q > 0 and r > 0 and a >= r and abs(q * r - a) <= 0.55]
        if fits:
            q, r, a = max(fits, key=lambda f: f[0])
            row.qty, row.rate, row.amount = float(q), r, a
            row.mrp = next((m for m in money if m > r and m < 4 * r and m != a), None)
        else:
            row.amount = money[-1]
        bill.rows.append(row)
    return bill
