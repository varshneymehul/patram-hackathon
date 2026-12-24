"""Speed and cost arithmetic."""
from __future__ import annotations

import math


def percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q / 100 * len(ordered)) - 1)]


def pages_per_minute(seconds: list[float]) -> float:
    return 60 * len(seconds) / sum(seconds)


def cost_per_1000(price_per_hour: float, ppm: float) -> float:
    return price_per_hour / (ppm * 60) * 1000
