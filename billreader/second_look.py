"""Patram reads name, batch and expiry again from an enlarged table, so that a person can compare the two readings.

This never posts a row. On practice bills the two readings sometimes shared a mistake (see docs/tuning.md).
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from PIL import Image

from .images import prepare
from .parse import parse_expiry, text

FIELDS = ("name", "batch", "expiry")
PROMPT = """This is part of a purchase bill. For every product row in the table, copy exactly three things: the product name, the batch number and the expiry, as a Markdown table with the headers Product, Batch, Expiry. Look at each character closely. If any character of a cell cannot be read with certainty, write unclear in that cell. Do not write anything else."""


def table_area(im: Image.Image) -> Image.Image:
    """The part of the page where these bills print their table, at twice the size."""
    top, bottom = (.05, .42) if im.height > im.width else (.15, .62)
    part = im.crop((0, int(im.height * top), im.width, int(im.height * bottom)))
    return part.resize((part.width * 2, part.height * 2), Image.LANCZOS)


def wanted(as_read: dict) -> bool:
    return any(k in FIELDS for k in as_read.get("unsure") or [])


def _key(field: str, value) -> object:
    if field == "expiry" and parse_expiry(value):
        return parse_expiry(value)
    return re.sub(r"[^A-Z0-9]", "", text(value).upper())


def parse_table(answer: str) -> list[dict]:
    rows = [[c.strip() for c in ln.strip().strip("|").split("|")] for ln in answer.splitlines() if ln.strip().startswith("|")]
    return [dict(zip(FIELDS, r)) for r in rows[2:] if len(r) == 3]


def compare(first: list[dict], second: list[dict]) -> list[dict | None]:
    """For each first reading, the second reading of the same row and the fields that differ. None if it was not found."""
    def alike(a, b):
        name, batch = (SequenceMatcher(None, _key(f, a.get(f)), _key(f, b.get(f))).ratio() for f in ("name", "batch"))
        return name + batch if name >= .6 else 0
    pairs = sorted(((alike(a, b), i, j) for i, a in enumerate(first) for j, b in enumerate(second)), key=lambda p: -p[0])
    found, used = [None] * len(first), set()
    for score, i, j in pairs:
        if score and found[i] is None and j not in used:
            used.add(j)
            read = {f: text(second[j][f]) for f in FIELDS}  # "unclear" becomes empty, which never agrees
            found[i] = {**read, "differs": [f for f in FIELDS if not read[f] or _key(f, read[f]) != _key(f, first[i].get(f))]}
    return found


def look_again(source, backend) -> list[dict]:
    return parse_table(backend.generate(table_area(prepare(source)), PROMPT).text)
