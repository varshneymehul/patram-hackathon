import pytest

from billreader.cost import cost_per_1000, pages_per_minute, percentile


def test_cost():
    assert cost_per_1000(30, 1) == pytest.approx(500)  # 60 pages an hour at Rs 30 an hour


def test_speed_and_percentiles():
    values = [float(v) for v in range(1, 21)]
    assert percentile(values, 50) == 10 and percentile(values, 95) == 19
    assert pages_per_minute([30, 30]) == 2
