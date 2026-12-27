"""Suggest similar names from a public medicine list. A person picks; nothing is corrected automatically.

A close name can be a different medicine, and many real ones are not on the list, so the score is only spelling similarity.
"""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

LIST = Path(__file__).resolve().parent.parent / "data" / "medicines" / "indian_medicine_data.csv"
MIN_SIMILARITY = 0.7
_FORMS = {w: group for group, ws in {
    "tablet": "TAB TABS TABLET TABLETS", "capsule": "CAP CAPS CAPSULE CAPSULES SOFTGEL", "liquid": "SYP SYRUP SUSPENSION",
    "injection": "INJ INJECTION", "cream": "CREAM", "gel": "GEL", "ointment": "OINT OINTMENT", "lotion": "LOTION", "drops": "DROP DROPS", "shampoo": "SHAMPOO"}.items() for w in ws.split()}


def split_name(name: str, reading: bool = False) -> tuple[list[str], str]:
    """The parts that tell medicines apart, and the form (tablet, injection...). A reading stops at its form, because pack
    sizes and handwritten notes follow it."""
    parts, form = [], ""
    for w in re.findall(r"[A-Z]+|\d+(?:\.\d+)?", re.sub(r"\[.*?\]|\(.*?\)", " ", name.upper())):
        if w in _FORMS:
            form = form or _FORMS[w]
            if reading and parts:
                break
        elif w != "MG":
            parts.append(w)
    return parts, form


def _grams(joined: str) -> set[str]:
    padded = f"  {joined} "
    return {padded[i:i + 3] for i in range(len(padded) - 2)}


class MedicineList:
    def __init__(self, names):
        seen, self.items, self.index = set(), [], defaultdict(list)
        for name in names:
            parts, form = split_name(name)
            key = "".join(parts), form
            if key[0] and key not in seen:
                seen.add(key)
                for g in _grams(key[0]):
                    self.index[g].append(len(self.items))
                self.items.append((*key, {w for w in parts if w[0].isdigit()}, name))

    def suggest(self, *readings: str, limit: int = 3) -> list[dict]:
        best: dict[str, float] = {}
        for reading in {r for r in readings if r}:
            parts, form = split_name(reading, reading=True)
            joined, strength = "".join(parts), {w for w in parts if w[0].isdigit()}
            shared = Counter(i for g in _grams(joined) for i in self.index.get(g, ()))
            for i, _ in shared.most_common(300):
                key, its_form, its_strength, name = self.items[i]
                if (form and its_form and form != its_form) or (strength and its_strength and not its_strength <= strength):
                    continue  # another form or strength is another product
                best[name] = max(best.get(name, 0), SequenceMatcher(None, joined, key).ratio())
        top = sorted(best.items(), key=lambda x: (-x[1], x[0]))[:limit]
        return [{"name": n, "similarity": round(s, 2)} for n, s in top if s >= MIN_SIMILARITY]


@lru_cache(maxsize=1)
def medicine_list() -> MedicineList | None:
    if not LIST.exists():
        return None
    with LIST.open(encoding="utf-8-sig", newline="") as f:
        return MedicineList(r["name"] for r in csv.DictReader(f))
