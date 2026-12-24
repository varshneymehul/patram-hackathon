"""Rows to CSV."""
from __future__ import annotations

import csv
import io

COLUMNS = ["name", "pack_text", "batch", "expiry", "qty", "free", "mrp", "rate", "discount", "gst", "amount", "status"]


def _safe(v) -> str:
    s = "" if v is None else str(v)
    # Spreadsheets run cells that start like a formula; a leading quote makes them plain text.
    return "'" + s if s[:1] in "=+@\t\r" or (s[:1] == "-" and not s[1:].replace(".", "", 1).isdigit()) else s


def table_csv(columns: list[str], rows: list[dict], titles: list[str] | None = None) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(titles or columns)
    for r in rows:
        w.writerow([_safe(r.get(c)) for c in columns])
    return buf.getvalue()


def to_csv(rows: list[dict]) -> str:
    return table_csv(COLUMNS, rows, ["medicine", "pack", *COLUMNS[2:]])
