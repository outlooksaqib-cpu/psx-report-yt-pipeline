"""PSX daily history retrieval with user-data and deterministic offline fallbacks."""

from __future__ import annotations

import json
import logging
import math
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd

from src.config import DataSettings

LOGGER = logging.getLogger(__name__)
REQUIRED_COLUMNS = ("date", "open", "high", "low", "close", "volume")


@dataclass(frozen=True)
class LoadedMarketData:
    ticker: str
    frame: pd.DataFrame
    source: str


def _normalize(frame: pd.DataFrame) -> pd.DataFrame:
    frame = frame.rename(columns={column: str(column).lower() for column in frame.columns})
    if "close" not in frame.columns and "adj close" in frame.columns:
        frame = frame.rename(columns={"adj close": "close"})
    aliases = {"datetime": "date", "timestamp": "date"}
    frame = frame.rename(columns=aliases)
    missing = set(REQUIRED_COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"Market data is missing columns: {', '.join(sorted(missing))}")
    frame = frame.loc[:, REQUIRED_COLUMNS].copy()
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce", utc=True).dt.tz_convert(None)
    for column in ("open", "high", "low", "close", "volume"):
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    frame = frame.dropna(subset=list(REQUIRED_COLUMNS)).sort_values("date")
    frame = frame[(frame["close"] > 0) & (frame["volume"] >= 0)]
    frame = frame.drop_duplicates("date", keep="last").reset_index(drop=True)
    if frame.empty:
        raise ValueError("Market data contains no valid OHLCV rows")
    frame["daily_return"] = frame["close"].pct_change()
    frame["weekly_return"] = frame["close"].pct_change(5)
    frame["volume_sma_20"] = frame["volume"].rolling(20, min_periods=1).mean()
    frame["volume_spike"] = frame["volume"] >= frame["volume_sma_20"] * 1.5
    frame["sma_20"] = frame["close"].rolling(20, min_periods=1).mean()
    frame["sma_50"] = frame["close"].rolling(50, min_periods=1).mean()
    return frame


def _fetch_yahoo(ticker: str, days: int, timeout: float) -> pd.DataFrame:
    period2 = int(time.time())
    period1 = int((datetime.now(UTC) - timedelta(days=days)).timestamp())
    symbol = urllib.parse.quote(f"{ticker.upper()}.KA")
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
        f"?period1={period1}&period2={period2}&interval=1d&events=history"
    )
    request = urllib.request.Request(url, headers={"User-Agent": "psx-report-pipeline/1.0"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    result = payload.get("chart", {}).get("result")
    if not result:
        message = payload.get("chart", {}).get("error") or "Yahoo Finance returned no chart data"
        raise ValueError(str(message))
    chart = result[0]
    quote = chart["indicators"]["quote"][0]
    return pd.DataFrame(
        {
            "date": pd.to_datetime(chart["timestamp"], unit="s", utc=True),
            "open": quote.get("open"),
            "high": quote.get("high"),
            "low": quote.get("low"),
            "close": quote.get("close"),
            "volume": quote.get("volume"),
        }
    )


def _read_fallback(path: Path, format_name: str) -> pd.DataFrame:
    if format_name == "json" or path.suffix.lower() == ".json":
        value = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(value, dict):
            value = value.get("data", value.get("prices", value))
        return pd.DataFrame(value)
    return pd.read_csv(path)


def _synthetic_history(ticker: str, days: int) -> pd.DataFrame:
    """Deterministic sample history used only when no live/local data is available."""
    end = pd.Timestamp.now(tz="UTC").normalize().tz_localize(None)
    dates = pd.bdate_range(end=end, periods=days)
    seed = sum(ord(char) for char in ticker.upper())
    base = 100.0 + seed % 1800
    closes = [
        base * (1 + 0.00025 * index + 0.025 * math.sin(index / 12 + seed))
        for index in range(len(dates))
    ]
    return pd.DataFrame(
        {
            "date": dates,
            "open": [close * 0.995 for close in closes],
            "high": [close * 1.012 for close in closes],
            "low": [close * 0.988 for close in closes],
            "close": closes,
            "volume": [
                100_000 + (index * 7919 + seed * 101) % 500_000 for index in range(len(dates))
            ],
        }
    )


def load_market_data(ticker: str, settings: DataSettings) -> LoadedMarketData:
    """Load Yahoo Finance daily history, falling back to a configured file or sample."""
    clean_ticker = ticker.strip().upper()
    if not clean_ticker or not clean_ticker.replace("-", "").isalnum():
        raise ValueError(f"Invalid ticker symbol: {ticker!r}")
    try:
        raw = _fetch_yahoo(clean_ticker, settings.history_days, settings.request_timeout_seconds)
        return LoadedMarketData(clean_ticker, _normalize(raw), "yahoo_finance")
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        urllib.error.URLError,
        json.JSONDecodeError,
    ) as exc:
        LOGGER.warning(
            "Live market data unavailable; trying offline source",
            extra={"ticker": clean_ticker, "error": str(exc)},
        )

    if settings.fallback_file:
        try:
            raw = _read_fallback(settings.fallback_file, settings.fallback_format)
            return LoadedMarketData(clean_ticker, _normalize(raw), str(settings.fallback_file))
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            json.JSONDecodeError,
            pd.errors.ParserError,
        ) as exc:
            LOGGER.warning(
                "Configured market-data fallback failed; using sample history",
                extra={"ticker": clean_ticker, "error": str(exc)},
            )
    return LoadedMarketData(
        clean_ticker,
        _normalize(_synthetic_history(clean_ticker, settings.history_days)),
        "synthetic_sample",
    )
