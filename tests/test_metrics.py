import pandas as pd
import pytest

from src.analysis.metrics import calculate_metrics


def test_metrics_calculate_price_range_and_moving_averages() -> None:
    frame = pd.DataFrame(
        {"close": [float(value) for value in range(100, 160)], "volume": [1000] * 60}
    )
    metrics = calculate_metrics(frame, {"pe_ratio": 12.5, "dividend_yield_pct": 4.0})
    assert metrics["latest_close"] == 159
    assert metrics["dma_20"] == pytest.approx(sum(range(140, 160)) / 20)
    assert metrics["high_52w"] == 159
    assert metrics["low_52w"] == 100
    assert metrics["rsi_14"] == 100
    assert metrics["pe_ratio"] == 12.5


def test_metrics_reject_invalid_prices() -> None:
    with pytest.raises(ValueError, match="positive"):
        calculate_metrics(pd.DataFrame({"close": [0]}))
