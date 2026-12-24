"""The rows a bill turns into."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Row:
    name: str = ""
    pack_text: str = ""
    pack: int | None = None
    batch: str = ""
    expiry_text: str = ""
    expiry: tuple[int, int] | None = None  # (year, month)
    qty: float | None = None
    free: float | None = None
    mrp: float | None = None
    rate: float | None = None
    discount: float | None = None
    gst: float | None = None
    amount: float | None = None
    amounts: list[float] = field(default_factory=list)  # every amount printed on the line: gross, taxable, net
    confidence: float | None = None  # lowest token probability over the cells below
    unsure: list[str] = field(default_factory=list)  # cells whose probability is under the cut-off
    status: str = "OK"
    reasons: list[str] = field(default_factory=list)
    spans: dict[str, tuple[int, int]] = field(default_factory=dict)  # cell -> place in the raw answer

    def as_dict(self) -> dict:
        d = asdict(self)
        d.pop("spans")
        d["expiry"] = "" if self.expiry is None else f"{self.expiry[1]:02d}/{self.expiry[0]}"
        return d


@dataclass
class Bill:
    supplier: str = ""
    invoice_no: str = ""
    date_text: str = ""
    total: float | None = None
    rows: list[Row] = field(default_factory=list)
    truncated: bool = False
    warnings: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"supplier": self.supplier, "invoice_no": self.invoice_no, "date": self.date_text,
                "total": self.total, "warnings": self.warnings, "rows": [r.as_dict() for r in self.rows]}
