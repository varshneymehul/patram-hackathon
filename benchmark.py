"""Speed and cost from saved runs. One page at a time, end to end: image preparation, reading and decoding.

  python benchmark.py --time mlx --pages 10 --machine "Apple M1, 16 GB" --price-per-hour 5    read dev bills afresh
  python benchmark.py --machine "Apple M1, 16 GB" --price-per-hour 5                          report saved timings
"""
from __future__ import annotations

import argparse
import json
import os
import statistics

from billreader.cost import cost_per_1000, pages_per_minute, percentile
from billreader.backends.base import make_backend
from billreader.reader import read_bill
from evaluate import LABELS, PREDICTIONS, ROOT, jsonl

TIMING = ROOT / "eval" / "timing"


def time_pages(backend_name: str, model: str | None, pages: int, label: str | None = None) -> str:
    """Accuracy runs share the machine with other work, so speed is measured separately."""
    backend = make_backend(backend_name, model)
    backend.name = label or backend.name
    out_path = TIMING / backend.name / "dev.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    saved = {r["id"]: r["text"] for r in jsonl(PREDICTIONS / backend.name / "dev.jsonl")}
    ids = [r["id"] for r in jsonl(LABELS / "public_dev.jsonl")]
    records = []
    for bill_id in ids[:: max(1, len(ids) // pages)][:pages]:
        out = read_bill(ROOT / "data" / "bills" / "dev" / f"{bill_id}.jpg", backend)[1]
        load = os.getloadavg()[0]
        records.append({"id": bill_id, "seconds": round(out.seconds, 2), "first_token_seconds": out.first_token_seconds
                        and round(out.first_token_seconds, 2), "output_tokens": out.output_tokens, "load": round(load, 1),
                        "same_text_as_accuracy_run": saved[bill_id] == out.text if bill_id in saved else None})
        print(records[-1], flush=True)
    out_path.write_text("".join(json.dumps(r) + "\n" for r in records))
    return backend.name


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--machine", required=True, help="the machine the saved runs were made on")
    ap.add_argument("--price-per-hour", type=float, required=True, help="rupees per hour for that machine")
    ap.add_argument("--run", help="only folders in eval/timing that start with this")
    ap.add_argument("--time", metavar="BACKEND", help="time this backend first: mlx, hf, hf-4bit, hf-8bit or api")
    ap.add_argument("--model")
    ap.add_argument("--label", help="save under this name, to keep machines apart")
    ap.add_argument("--pages", type=int, default=10)
    args = ap.parse_args()
    if args.time:
        args.run = time_pages(args.time, args.model, args.pages, args.label)
    print(f"Machine: {args.machine}. Price assumed: Rs {args.price_per_hour:g} an hour. One page at a time.")
    for folder in sorted(p for p in TIMING.iterdir() if p.is_dir() and p.name.startswith(args.run or "")):
        runs = [r for f in sorted(folder.glob("*.jsonl")) for r in jsonl(f)]
        secs = [r["seconds"] for r in runs]
        if not secs:
            continue
        ppm = pages_per_minute(secs)
        first = [r["first_token_seconds"] for r in runs if r["first_token_seconds"]]
        print(f"{folder.name}: {len(runs)} pages, median {statistics.median(secs):.1f}s, 95th percentile {percentile(secs, 95):.1f}s, "
              f"{ppm:.2f} pages/minute, Rs {cost_per_1000(args.price_per_hour, ppm):.0f} per 1,000 pages"
              + (f", first token {statistics.median(first):.1f}s" if first else "")
              + f", median {statistics.median(r['output_tokens'] for r in runs):.0f} output tokens")


if __name__ == "__main__":
    main()
