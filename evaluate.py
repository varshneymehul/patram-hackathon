"""Run and score the evaluation.

  python evaluate.py                                   score every saved run; needs no model and no GPU
  python evaluate.py --run mlx --split blind           read the bills with Patram first, saving raw answers
"""
from __future__ import annotations

import argparse
import hashlib
import json
from difflib import SequenceMatcher
from pathlib import Path

from billreader.backends.base import Output, make_backend
from billreader.baseline import read_text
from billreader.checks import DEFAULT_MIN_CONFIDENCE, check_bill
from billreader.medicines import medicine_list, split_name
from billreader.reader import PROMPT, bill_from_output, read_bill
from billreader.second_look import FIELDS, compare, parse_table
from billreader.scoring import score_bill, score_gst, summarise, wilson

ROOT = Path(__file__).resolve().parent
PREDICTIONS = ROOT / "eval" / "predictions"
LABELS = ROOT / "eval" / "labels"
PUBLISHED = [("GLM-5.2 (from OCR text)", 81), ("Qwen3.5-397B (from OCR text)", 80), ("DawaSaathi 4B (from OCR text)", 75)]


def jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def run(backend_name: str, split: str, model: str | None, limit: int | None, label: str | None = None) -> None:
    backend = make_backend(backend_name, model)
    backend.name = label or backend.name
    out_path = PREDICTIONS / backend.name / f"{split}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = {r["id"] for r in jsonl(out_path)}
    todo = [r["id"] for r in jsonl(LABELS / f"public_{split}.jsonl") if r["id"] not in done][:limit]
    for n, bill_id in enumerate(todo, 1):
        bill, out = read_bill(ROOT / "data" / "bills" / split / f"{bill_id}.jpg", backend)
        record = {"id": bill_id, "prompt": hashlib.sha256(PROMPT.encode()).hexdigest()[:12], "text": out.text, "seconds": round(out.seconds, 2),
                  "first_token_seconds": out.first_token_seconds and round(out.first_token_seconds, 2),
                  "prompt_tokens": out.prompt_tokens, "output_tokens": out.output_tokens,
                  "token_probs": [[at, round(p, 4)] for at, p in out.token_probs]}
        with out_path.open("a") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        flags = sum(r.status == "CHECK" for r in bill.rows)
        print(f"{n}/{len(todo)} {bill_id}: {len(bill.rows)} rows, {flags} flagged, {out.seconds:.0f}s", flush=True)


def load_bills(folder: str, split: str, min_confidence: float) -> dict:
    if folder == "baseline-ocr-rules":
        source = ROOT / "data" / "bills" / split / "labels.jsonl"
        return {r["id"]: check_bill(read_text(r["ocr_text"])) for r in jsonl(source)}
    return {r["id"]: bill_from_output(Output(r["text"], r["seconds"], token_probs=[tuple(t) for t in r["token_probs"]]),
                                      min_confidence) for r in jsonl(PREDICTIONS / folder / f"{split}.jsonl")}


def pct(k: int, n: int) -> str:
    lo, hi = wilson(k, n)
    return f"{k}/{n} = {100 * k / max(n, 1):.0f}% (95% CI {100 * lo:.0f}-{100 * hi:.0f}%)"


def report(folder: str, split: str, min_confidence: float) -> None:
    public = {r["id"]: r for r in jsonl(LABELS / f"public_{split}.jsonl")}
    extra = {r["id"]: r for r in jsonl(LABELS / f"fields_{split}.jsonl")}
    bills = load_bills(folder, split, min_confidence)
    if not bills:
        return
    ids = [i for i in public if i in bills]
    print(f"\n=== {folder} on {split}: {len(ids)} of {len(public)} bills")
    s = summarise([score_bill(public[i], None, bills[i]) for i in ids])
    print(f"Public rule, medicine lines right: {pct(s['public_ok'], s['lines'])}")
    print(f"Lines missed {s['missed']}, lines invented {s['invented']}")
    rows = [r for i in ids for r in bills[i].rows]
    print(f"Rows held for a person, every product on the bills: {pct(sum(r.status == 'CHECK' for r in rows), len(rows))}")
    print(f"Wrong or invented rows (public rule): {s['wrong_to_stock_no_gate']} read, {s['wrong_to_stock']} got past the gate")
    if split == "blind" and len(ids) == len(public):
        print("  published on the same bills: " + "; ".join(f"{n} {k}/125" for n, k in PUBLISHED))
    ids = [i for i in ids if i in extra]
    if ids:
        s = summarise([score_bill(public[i], extra[i], bills[i]) for i in ids])
        print(f"Every field, {len(ids)} bills with batch, expiry and MRP labels:")
        for f, (k, n) in s["fields"].items():
            print(f"  {f:7} {pct(k, n)}")
        print(f"  whole line right          {pct(s['right'], s['lines'])}")
        print(f"  SILENT ERRORS (wrong, not flagged) {pct(s['silent'], s['lines'])}")
        print(f"  lines flagged for a person         {pct(s['flagged'], s['lines'])}, of which {s['flagged_but_right']} were right")
        print(f"  wrong rows that would reach stock: {s['wrong_to_stock_no_gate']} if every row were posted, "
              f"{s['wrong_to_stock']} when flagged rows wait")


def report_gst(folder: str, split: str, min_confidence: float) -> None:
    gold = {r["id"]: r for r in jsonl(LABELS / "public_gst.jsonl")}
    if folder == "baseline-ocr-rules":
        return  # this dataset ships no OCR text for the rules to read
    bills = load_bills(folder, split, min_confidence)
    scored = [score_gst(gold[i], bills[i]) for i in gold if i in bills]
    if not scored:
        return
    lines = [ln for s in scored for ln in s["lines"]]
    print(f"\n=== {folder} on synthetic GST invoices: {len(scored)} of {len(gold)}")
    print(f"  invoice number {pct(sum(s['invoice_no'] for s in scored), len(scored))}")
    for f in ("name", "qty", "rate", "gst", "amount"):
        print(f"  {f:7} {pct(sum(ln[f] for ln in lines), len(lines))}")
    print(f"  lines invented {sum(s['invented'] for s in scored)}")


def report_second_look() -> None:
    """Practice rows held only for doubt: what would a second reading have settled? The app only shows it to a person."""
    saved = {r["id"]: r for r in jsonl(ROOT / "eval" / "second-look" / "dev.jsonl")}
    wrong = {tuple(r) for r in json.loads((ROOT / "eval" / "second-look" / "wrong_first_readings.json").read_text())}
    counts = {(agree, bad): 0 for agree in (True, False, None) for bad in (True, False)}
    for bill_id, bill in load_bills("mlx-4bit", "dev", DEFAULT_MIN_CONFIDENCE).items():
        first = [{**{f: getattr(r, f, "") for f in FIELDS}, "expiry": r.expiry_text} for r in bill.rows]
        second = compare(first, parse_table(saved[bill_id]["text"])) if bill_id in saved else [None] * len(first)
        for n, (row, look) in enumerate(zip(bill.rows, second), 1):
            if row.status == "CHECK" and len(row.reasons) == 1 and row.unsure:
                counts[None if look is None else not look["differs"], (bill_id, n) in wrong] += 1
    print(f"\n=== Second look on dev: {sum(counts.values())} rows held only because Patram was unsure")
    for agree, words in ((True, "Readings agree"), (False, "Readings differ"), (None, "Not read again")):
        print(f"  {words:<16} {counts[agree, False] + counts[agree, True]:>3} rows, first reading wrong in {counts[agree, True]}")


def report_suggestions(split: str) -> None:
    """Rows whose name Patram doubted: is the labelled medicine among the names the app would suggest?"""
    medicines = medicine_list()
    if medicines is None:
        return
    def spelt(name):
        return "".join(split_name(name, reading=True)[0])
    labels = {r["id"]: [b["brand"] for b in r["required"]] + r.get("optional", []) for r in jsonl(LABELS / f"public_{split}.jsonl")}
    n = {True: [0, 0, 0], False: [0, 0, 0]}  # by whether the reading was right: rows, right name offered, only others offered
    for bill_id, bill in load_bills("mlx-4bit", split, DEFAULT_MIN_CONFIDENCE).items():
        for row in bill.rows:
            if row.status == "CHECK" and "name" in row.unsure:
                offered = {spelt(s["name"]) for s in medicines.suggest(row.name)}
                label = max(map(spelt, labels[bill_id]), key=lambda b: SequenceMatcher(None, b, spelt(row.name)).ratio())
                count = n[spelt(row.name) == label]
                count[0] += 1
                count[1] += label in offered
                count[2] += bool(offered) and label not in offered
    print(f"\n=== Name suggestions on {split}: rows whose name Patram doubted")
    for right, words in ((False, "Name not as labelled"), (True, "Name as labelled")):
        print(f"  {words:<21} {n[right][0]:>3} rows, labelled name offered in {n[right][1]}, only other names in {n[right][2]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--run", metavar="BACKEND", help="mlx, hf, hf-4bit, hf-8bit or api")
    ap.add_argument("--model")
    ap.add_argument("--split", choices=["dev", "holdout", "blind", "gst"])
    ap.add_argument("--limit", type=int)
    ap.add_argument("--label", help="save under this name, to keep runs from different machines apart")
    ap.add_argument("--min-confidence", type=float, default=DEFAULT_MIN_CONFIDENCE)
    args = ap.parse_args()
    if args.run:
        run(args.run, args.split or "dev", args.model, args.limit, args.label)
    folders = ["baseline-ocr-rules"] + sorted(p.name for p in PREDICTIONS.iterdir() if p.is_dir())
    for split in [args.split] if args.split else ["blind", "holdout", "dev", "gst"]:
        for folder in folders:
            (report_gst if split == "gst" else report)(folder, split, args.min_confidence)
    for split in [args.split] if args.split else ["blind", "holdout", "dev"]:
        if split != "gst":
            report_suggestions(split)
    if args.split in (None, "dev"):
        report_second_look()


if __name__ == "__main__":
    main()
