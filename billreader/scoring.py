"""Accuracy, silent errors and flagged share.

The public "medicine line right" rule (name matching, quantity, any printed amount within 0.5) follows
dawasaathi/bills_eval.py by rajdeepsingh67, Apache 2.0, so our number sits on the same scale as their leaderboard.
"""
from __future__ import annotations

import difflib
import math
import re

from .parse import parse_expiry
from .schema import Bill, Row

FIELDS = ("name", "qty", "amount", "batch", "expiry", "mrp")
_LOOKALIKE = str.maketrans({"0": "o", "1": "l", "i": "l", "5": "s", "8": "b"})


def fold(s: str) -> str:
    s = re.sub(r"\b(tab(let)?s?|cap(sule)?s?)\b\.?", " ", s.lower())
    return re.sub(r"[^a-z0-9]", "", s).replace("rn", "m").translate(_LOOKALIKE)


def same_medicine(gold: str, read: str) -> bool:
    a, b = fold(gold), fold(read)
    if not a or not b:
        return False
    if len(min(a, b, key=len)) >= 4 and (a in b or b in a):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


def match_rows(required: list[dict], names: list[str]) -> list[int | None]:
    used, out = set(), []
    for gold in required:
        hit = next((i for i, n in enumerate(names) if i not in used and same_medicine(gold["brand"], n)), None)
        if hit is not None:
            used.add(hit)
        out.append(hit)
    return out


def amount_ok(gold, value) -> bool:
    return gold is None or (value is not None and any(abs(value - a) <= 0.5 for a in gold))


def _plain(s: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", s.upper())


def field_results(public: dict, extra: dict | None, row: Row | None) -> dict[str, bool]:
    """Right or wrong for each labelled field of one medicine line. Unlabelled fields are left out."""
    out = {"name": row is not None, "qty": row is not None and row.qty == public["qty"]}
    if public["amounts"] is not None:
        out["amount"] = row is not None and amount_ok(public["amounts"], row.amount)
    if extra:
        if extra["batch"] is not None:
            out["batch"] = row is not None and _plain(row.batch) in {_plain(b) for b in extra["batch"]}
        if extra["expiry"] is not None:
            out["expiry"] = row is not None and row.expiry == parse_expiry(extra["expiry"])
        if extra["mrp"] is not None:
            out["mrp"] = row is not None and row.mrp is not None and abs(row.mrp - extra["mrp"]) < 0.005
    return out


def is_optional(name: str, read: str) -> bool:
    words = re.sub(r"\b(cream|crm|injection|inj|syrup|syp|solution|lotion|gel|tube|powder|pow|sachet|liquid|spray|"
                   r"drops?|suppository|shampoo|soap|ointment|oint|water|gripe|nasal)\b", " ", name, flags=re.I).split()
    head = fold(" ".join(words[:2]))
    return same_medicine(name, read) or (len(head) >= 4 and fold(read).startswith(head))


def score_bill(public: dict, extra: dict | None, bill: Bill) -> dict:
    hits = match_rows(public["required"], [r.name for r in bill.rows])
    lines = []
    for i, (gold, hit) in enumerate(zip(public["required"], hits)):
        row = None if hit is None else bill.rows[hit]
        fields = field_results(gold, extra["lines"][i] if extra else None, row)
        # A line that was missed altogether counts as noticed only if the bill itself carries a warning.
        flagged = bool(bill.warnings) if row is None else row.status == "CHECK"
        lines.append({"fields": fields, "public_ok": all(fields.get(f, True) for f in ("name", "qty", "amount")),
                      "right": all(fields.values()), "flagged": flagged, "found": row is not None})
    extra_rows = [r for i, r in enumerate(bill.rows) if i not in hits
                  and not any(is_optional(o, r.name) for o in public["optional"])]
    return {"id": public["id"], "lines": lines, "invented": [r.name for r in extra_rows],
            "invented_passed": sum(r.status != "CHECK" for r in extra_rows)}


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p, d = k / n, 1 + z * z / n
    mid, half = (p + z * z / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, mid - half), min(1.0, mid + half))


def summarise(scored: list[dict]) -> dict:
    lines = [ln for b in scored for ln in b["lines"]]
    fields = {f: (sum(ln["fields"][f] for ln in lines if f in ln["fields"]), sum(f in ln["fields"] for ln in lines))
              for f in FIELDS}
    return {"bills": len(scored), "lines": len(lines), "public_ok": sum(ln["public_ok"] for ln in lines),
            "fields": {f: v for f, v in fields.items() if v[1]}, "right": sum(ln["right"] for ln in lines),
            "silent": sum(not ln["right"] and not ln["flagged"] for ln in lines),
            "flagged": sum(ln["flagged"] for ln in lines),
            # Invented rows, including a real medicine under a misread name, would reach stock too.
            "wrong_to_stock_no_gate": sum(ln["found"] and not ln["right"] for ln in lines)
            + sum(len(b["invented"]) for b in scored),
            "wrong_to_stock": sum(ln["found"] and not ln["right"] and not ln["flagged"] for ln in lines)
            + sum(b["invented_passed"] for b in scored),
            "flagged_but_right": sum(ln["right"] and ln["flagged"] for ln in lines),
            "missed": sum(not ln["found"] for ln in lines), "invented": sum(len(b["invented"]) for b in scored)}


def score_gst(gold: dict, bill: Bill) -> dict:
    """Synthetic GST invoices: ordinary goods and services, so there is no batch, expiry or MRP."""
    hits = match_rows([{"brand": i["name"]} for i in gold["items"]], [r.name for r in bill.rows])
    lines = []
    for item, hit in zip(gold["items"], hits):
        row = None if hit is None else bill.rows[hit]
        lines.append({"name": row is not None, "qty": row is not None and row.qty == item["qty"],
                      "rate": row is not None and row.rate is not None and abs(row.rate - item["rate"]) < 0.006,
                      "gst": row is not None and row.gst is not None and row.gst in (item["gst"], item["gst"] / 2),
                      "amount": row is not None and amount_ok(item["amounts"], row.amount)})
    return {"invoice_no": _plain(bill.invoice_no) == _plain(gold["invoice_no"]), "lines": lines,
            "invented": len(bill.rows) - sum(h is not None for h in hits)}
