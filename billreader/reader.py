"""Bill photo in, flagged rows out."""
from __future__ import annotations

from .backends.base import Output
from .checks import DEFAULT_MIN_CONFIDENCE, check_bill
from .images import prepare
from .parse import parse_bill
from .schema import Bill

PROMPT = """Extract this medicine purchase bill as JSON. Use exactly this shape:
{"supplier":"","invoice_no":"","date":"","items":[{"name":"","pack":"","batch":"","expiry":"","qty":"","free":"","mrp":"","rate":"","discount":"","gst":"","amount":""}],"total":""}
One object in "items" for each product line, in printed order. Copy every value exactly as printed. discount and gst are percentages. Use null for anything not printed or not readable. Reply with the JSON only."""


def row_confidence(output: Output, span: tuple[int, int]) -> float | None:
    start, end = span
    inside = [p for at, p in output.token_probs if start < at <= end]
    return min(inside) if inside else None


def bill_from_output(output: Output, min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> Bill:
    bill = parse_bill(output.text)
    for row in bill.rows:
        row.confidence = row_confidence(output, row.span)
    return check_bill(bill, min_confidence)


def read_bill(source, backend, min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> tuple[Bill, Output]:
    output = backend.generate(prepare(source), PROMPT)
    return bill_from_output(output, min_confidence), output
