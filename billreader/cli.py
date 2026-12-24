"""billreader photo.jpg [--backend mlx] [--csv out.csv]"""
from __future__ import annotations

import argparse
import sys

from .backends.base import make_backend
from .export import to_csv
from .images import BadImage
from .reader import read_bill


def main() -> int:
    ap = argparse.ArgumentParser(description="Read a chemist purchase bill with Patram 1.5")
    ap.add_argument("image")
    ap.add_argument("--backend", default="mlx", help="mlx, hf, hf-4bit, hf-8bit or api")
    ap.add_argument("--model", help="model folder, Hub id or served name")
    ap.add_argument("--csv", help="also write the rows here")
    args = ap.parse_args()
    try:
        bill, out = read_bill(args.image, make_backend(args.backend, args.model))
    except (BadImage, FileNotFoundError) as e:
        print(e, file=sys.stderr)
        return 1
    print(f"{bill.supplier}  invoice {bill.invoice_no}  {bill.date_text}  total {bill.total}")
    for r in bill.rows:
        d = r.as_dict()
        print(f"[{r.status:5}] {r.name:28} pack {r.pack_text:7} batch {r.batch:12} exp {d['expiry'] or r.expiry_text:8} "
              f"qty {r.qty} mrp {r.mrp} rate {r.rate} amount {r.amount}")
        for reason in r.reasons:
            print(f"        - {reason}")
    for w in bill.warnings:
        print("!", w)
    print(f"{out.seconds:.1f}s, {out.prompt_tokens} tokens in, {out.output_tokens} out")
    if args.csv:
        with open(args.csv, "w", newline="") as f:
            f.write(to_csv([r.as_dict() for r in bill.rows]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
