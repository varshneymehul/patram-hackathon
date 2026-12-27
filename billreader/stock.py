"""A small stock ledger. Rows that pass every check are posted; the rest wait for a person.

Stock is never edited in place: it is the sum of movements, and each movement points at the bill line it came from.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from .parse import parse_expiry, parse_number, split_qty, text
from .schema import Bill

SCHEMA = """
CREATE TABLE IF NOT EXISTS bills(id INTEGER PRIMARY KEY, supplier TEXT, invoice_no TEXT, date TEXT, total REAL,
  warnings TEXT, photo_sha TEXT, dup_key TEXT, added_at TEXT);
CREATE TABLE IF NOT EXISTS lines(id INTEGER PRIMARY KEY, bill_id INTEGER REFERENCES bills(id), position INTEGER,
  as_read TEXT, reasons TEXT, state TEXT CHECK(state IN ('WAITING','POSTED','REJECTED')));
CREATE TABLE IF NOT EXISTS movements(id INTEGER PRIMARY KEY, line_id INTEGER UNIQUE REFERENCES lines(id), name TEXT,
  batch TEXT, expiry TEXT, mrp REAL, rate REAL, strips REAL, posted_by TEXT CHECK(posted_by IN ('checks','person')), at TEXT);
"""


class Duplicate(ValueError):
    def __init__(self, bill_id: int, same_photo: bool):
        self.bill_id = bill_id
        super().__init__(f"This {'photo' if same_photo else 'bill number and date'} was already added as bill {bill_id}. "
                         "Nothing was posted.")


class BadValue(ValueError):
    pass


def _now() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def _clean(d: dict) -> dict:
    """Values from the review form, or from Patram, in the shape a movement needs."""
    qty, free = split_qty(d.get("qty"))
    free = free if free is not None else parse_number(d.get("free"))
    expiry = parse_expiry(d.get("expiry"))
    name, batch, mrp = text(d.get("name")), text(d.get("batch")), parse_number(d.get("mrp"))
    problems = [m for bad, m in ((not name, "a medicine name"), (not batch, "a batch number"),
                                 (expiry is None, "an expiry such as 08/24"), (not qty or qty <= 0, "a quantity above zero"),
                                 (mrp is None or mrp <= 0, "an MRP"), ((free is None and text(d.get("free"))) or (free or 0) < 0, "a free quantity of zero or more")) if bad]
    if problems:
        raise BadValue("This row still needs " + ", ".join(problems) + ".")
    return {"name": re.sub(r"\s+", " ", name).upper(), "batch": batch.upper(), "expiry": f"{expiry[0]}-{expiry[1]:02d}",
            "mrp": mrp, "rate": parse_number(d.get("rate")), "strips": qty + (free or 0)}


class Stock:
    def __init__(self, path: str | Path):
        self._lock = threading.Lock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA foreign_keys=ON")
        self._db.executescript(SCHEMA)

    @contextmanager
    def _transaction(self):
        with self._lock, self._db:
            yield self._db

    def _all(self, sql: str, *args) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._db.execute(sql, args)]

    def find_photo(self, photo: bytes) -> int | None:
        rows = self._all("SELECT id FROM bills WHERE photo_sha=?", hashlib.sha256(photo).hexdigest())
        return rows[0]["id"] if rows else None

    def add_bill(self, bill: Bill, photo: bytes, allow_same_number: bool = False) -> int:
        """Post the rows that passed and queue the rest, all or nothing."""
        sha = hashlib.sha256(photo).hexdigest()
        number, date = (re.sub(r"[^a-z0-9]", "", s.lower()) for s in (bill.invoice_no, bill.date_text))
        key = f"{number}|{date}" if number and date else None
        with self._transaction() as db:
            same = db.execute("SELECT id FROM bills WHERE photo_sha=?", (sha,)).fetchone()
            if same:
                raise Duplicate(same["id"], True)
            same = key and db.execute("SELECT id FROM bills WHERE dup_key=?", (key,)).fetchone()
            if same and not allow_same_number:
                raise Duplicate(same["id"], False)
            bill_id = db.execute("INSERT INTO bills(supplier,invoice_no,date,total,warnings,photo_sha,dup_key,added_at) VALUES(?,?,?,?,?,?,?,?)",
                                 (bill.supplier, bill.invoice_no, bill.date_text, bill.total, json.dumps(bill.warnings), sha, key, _now())).lastrowid
            for position, row in enumerate(bill.rows, 1):
                as_read, reasons = row.as_dict(), list(row.reasons)
                as_read["expiry"] = as_read["expiry"] or row.expiry_text
                values = None
                if row.status == "OK":
                    try:
                        values = _clean(as_read)
                    except BadValue as e:
                        reasons = [str(e)]
                line_id = db.execute("INSERT INTO lines(bill_id,position,as_read,reasons,state) VALUES(?,?,?,?,?)",
                                     (bill_id, position, json.dumps(as_read), json.dumps(reasons), "POSTED" if values else "WAITING")).lastrowid
                if values:
                    self._move(db, line_id, values, "checks")
        return bill_id

    @staticmethod
    def _move(db, line_id: int, v: dict, by: str) -> None:
        db.execute("INSERT INTO movements(line_id,name,batch,expiry,mrp,rate,strips,posted_by,at) VALUES(?,?,?,?,?,?,?,?,?)",
                   (line_id, v["name"], v["batch"], v["expiry"], v["mrp"], v["rate"], v["strips"], by, _now()))

    def confirm(self, line_id: int, values: dict) -> None:
        clean = _clean(values)
        with self._transaction() as db:
            if db.execute("UPDATE lines SET state='POSTED' WHERE id=? AND state='WAITING'", (line_id,)).rowcount != 1:
                raise KeyError(line_id)
            self._move(db, line_id, clean, "person")

    def add_second_look(self, bill_id: int, read) -> None:
        """Keep a second reading beside each waiting row, for a person to compare. `read` maps rows to readings."""
        with self._transaction() as db:
            rows = db.execute("SELECT id,as_read,state FROM lines WHERE bill_id=? ORDER BY position", (bill_id,)).fetchall()
            for row, second in zip(rows, read([json.loads(r["as_read"]) for r in rows])):
                if second and row["state"] == "WAITING":
                    db.execute("UPDATE lines SET as_read=? WHERE id=?", (json.dumps({**json.loads(row["as_read"]), "second": second}), row["id"]))

    def reject(self, line_id: int) -> None:
        with self._transaction() as db:
            if db.execute("UPDATE lines SET state='REJECTED' WHERE id=? AND state='WAITING'", (line_id,)).rowcount != 1:
                raise KeyError(line_id)

    def bill(self, bill_id: int) -> dict:
        found = self._all("SELECT id,supplier,invoice_no,date,total,warnings,added_at FROM bills WHERE id=?", bill_id)
        if not found:
            raise KeyError(bill_id)
        lines = self._all("SELECT l.id,l.position,l.as_read,l.reasons,l.state,m.posted_by,m.name,m.batch,m.expiry,m.mrp,m.strips FROM lines l LEFT JOIN movements m "
                          "ON m.line_id=l.id WHERE l.bill_id=? ORDER BY l.position", bill_id)
        return {**found[0], "warnings": json.loads(found[0]["warnings"]), "lines": [self._line(x) for x in lines]}

    def bills(self) -> list[dict]:
        """Every bill, newest first, with how many of its rows are in stock, waiting or left out."""
        return self._all("SELECT b.id,b.supplier,b.invoice_no,b.date,b.total,b.added_at,SUM(l.state='POSTED') AS posted,"
                         "SUM(l.state='WAITING') AS waiting,SUM(l.state='REJECTED') AS rejected FROM bills b "
                         "JOIN lines l ON l.bill_id=b.id GROUP BY b.id ORDER BY b.id DESC")

    def waiting(self) -> list[dict]:
        rows = self._all("SELECT l.id,l.position,l.as_read,l.reasons,l.state,b.id AS bill_id,b.supplier,b.invoice_no,b.date FROM lines l "
                         "JOIN bills b ON b.id=l.bill_id WHERE l.state='WAITING' ORDER BY b.id,l.position")
        return [self._line(x) for x in rows]

    @staticmethod
    def _line(x: dict) -> dict:
        return {**x, "as_read": json.loads(x["as_read"]), "reasons": json.loads(x["reasons"])}

    def on_hand(self, as_of: dt.date | None = None, soon_months: int = 3) -> list[dict]:
        today = as_of or dt.date.today()
        rows = self._all("SELECT m.name,m.batch,m.expiry,m.mrp,SUM(m.strips) AS strips,GROUP_CONCAT(DISTINCT l.bill_id) AS bills,"
                         "SUM(m.posted_by='person') AS by_person FROM movements m JOIN lines l ON l.id=m.line_id "
                         "GROUP BY m.name,m.batch,m.expiry,m.mrp ORDER BY m.expiry,m.name")
        for r in rows:
            year, month = map(int, r["expiry"].split("-"))
            left = (year - today.year) * 12 + month - today.month  # stock is good to the end of the printed month
            r["expiry_state"] = "expired" if left < 0 else "soon" if left <= soon_months else "good"
            r["bills"] = [int(b) for b in r["bills"].split(",")]
        return rows
