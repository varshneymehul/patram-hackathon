"""Choose the blind bills that get extra batch/expiry/MRP labels: a fixed random sample, drawn once."""
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
rows = [json.loads(x) for x in (ROOT / "data/bills/blind/labels.jsonl").read_text().splitlines()]
ids = sorted(r["id"] for r in rows)
random.Random(20261225).shuffle(ids)
print("\n".join(sorted(ids[:34])))
