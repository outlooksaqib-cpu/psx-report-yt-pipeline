import pandas as pd

from src.config import DataSettings
from src.data import psx_loader


def test_loader_uses_csv_fallback_and_adds_indicators(tmp_path, monkeypatch) -> None:
    fallback = tmp_path / "history.csv"
    pd.DataFrame(
        {
            "date": pd.date_range("2025-01-01", periods=30, freq="D"),
            "open": range(100, 130),
            "high": range(101, 131),
            "low": range(99, 129),
            "close": range(100, 130),
            "volume": [1000] * 29 + [5000],
        }
    ).to_csv(fallback, index=False)

    def offline(*_args, **_kwargs):
        raise OSError("offline")

    monkeypatch.setattr(psx_loader, "_fetch_yahoo", offline)

    loaded = psx_loader.load_market_data(
        "TEST",
        DataSettings(fallback_file=fallback, fallback_format="csv"),
    )

    assert loaded.source == str(fallback)
    assert loaded.frame["volume_spike"].iloc[-1]
    assert loaded.frame["weekly_return"].iloc[-1] > 0
    assert loaded.frame["sma_20"].notna().all()


def test_normalization_prefers_unadjusted_close() -> None:
    normalized = psx_loader._normalize(
        pd.DataFrame(
            {
                "Date": ["2025-01-01"],
                "Open": [10],
                "High": [12],
                "Low": [9],
                "Close": [11],
                "Adj Close": [10],
                "Volume": [100],
            }
        )
    )

    assert normalized["close"].iloc[0] == 11
