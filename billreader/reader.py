"""Bill photo in, flagged rows out."""
from __future__ import annotations

from .backends.base import Output
from .checks import DEFAULT_MIN_CONFIDENCE, NAME_MIN_CONFIDENCE, check_bill, proven_cells
from .images import prepare
from .parse import parse_bill
from .schema import Bill

PROMPT = """Read this purchase bill. First write four lines:
Supplier: (the company that issued the bill, not the medical store that bought)
Invoice no:
Date:
Total: (final amount to pay)
Then copy the product table as a Markdown table. Keep every column in printed order with its printed header, and copy every cell exactly as printed. Leave a cell empty if nothing is printed in it. Do not write anything else."""


def cell_confidence(output: Output, span: tuple[int, int]) -> float | None:
    """Lowest probability among the tokens that wrote this cell."""
    start, end = span
    lowest, before = None, 0
    for at, p in output.token_probs:
        if at > start and before < end:
            lowest = p if lowest is None else min(lowest, p)
        before = at
    return lowest


def bill_from_output(output: Output, min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> Bill:
    bill = parse_bill(output.text)
    for row in bill.rows:
        cells = {k: c for k, span in row.spans.items() if (c := cell_confidence(output, span)) is not None}
        row.confidence = min(cells.values(), default=None)
        proven = proven_cells(row)
        row.unsure = [k for k, c in cells.items()
                      if k not in proven and c < (min(NAME_MIN_CONFIDENCE, min_confidence) if k == "name" else min_confidence)]
    check_bill(bill)
    if not output.token_probs:
        # Without confidence the batch and expiry have no check at all, so a person must look.
        for row in bill.rows:
            row.reasons.insert(0, "The reader gave no confidence for this answer.")
            row.status = "CHECK"
    return bill


def read_bill(source, backend, min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> tuple[Bill, Output]:
    output = backend.generate(prepare(source), PROMPT)
    return bill_from_output(output, min_confidence), output
