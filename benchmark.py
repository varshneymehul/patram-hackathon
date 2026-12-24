"""Speed and cost from saved runs. One page at a time, end to end: image preparation, reading and decoding.

  python benchmark.py --machine "Apple M1, 16 GB" --price-per-hour 5
"""
from __future__ import annotations

import argparse
import statistics

from billreader.cost import cost_per_1000, pages_per_minute, percentile
from evaluate import PREDICTIONS, jsonl


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--machine", required=True, help="the machine the saved runs were made on")
    ap.add_argument("--price-per-hour", type=float, required=True, help="rupees per hour for that machine")
    ap.add_argument("--run", help="only folders in eval/predictions that start with this")
    args = ap.parse_args()
    print(f"Machine: {args.machine}. Price assumed: Rs {args.price_per_hour:g} an hour. One page at a time.")
    for folder in sorted(p for p in PREDICTIONS.iterdir() if p.is_dir() and p.name.startswith(args.run or "")):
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
