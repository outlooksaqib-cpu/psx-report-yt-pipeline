"""Financial and technical indicator calculations."""

from __future__ import annotations

import math
from typing import Any

import pandas as pd


def calculate_metrics(
    frame: pd.DataFrame, fundamentals: dict[str, Any] | None = None
) -> dict[str, Any]:
    """Calculate key price, momentum, volatility, and optional fundamental metrics."""
    if frame.empty or "close" not in frame:
        raise ValueError("At least one close price is required")
    closes = pd.to_numeric(frame["close"], errors="coerce").dropna()
    if closes.empty or (closes <= 0).any():
        raise ValueError("Close prices must be positive numeric values")
    returns = closes.pct_change().dropna()
    delta = closes.diff()
    gains = delta.clip(lower=0).rolling(14, min_periods=14).mean()
    losses = -delta.clip(upper=0).rolling(14, min_periods=14).mean()
    relative_strength = gains / losses.replace(0, float("nan"))
    rsi_series = 100 - 100 / (1 + relative_strength)
    rsi = (
        100.0
        if losses.iloc[-1] == 0 and gains.iloc[-1] > 0
        else (50.0 if pd.isna(rsi_series.iloc[-1]) else float(rsi_series.iloc[-1]))
    )
    latest = float(closes.iloc[-1])
    window = closes.tail(252)
    fundamentals = fundamentals or {}
    volatility = (
        float(returns.tail(252).std(ddof=1) * math.sqrt(252) * 100) if len(returns) > 1 else 0.0
    )
    return {
        "latest_close": latest,
        "daily_return_pct": float(returns.iloc[-1] * 100) if not returns.empty else 0.0,
        "weekly_return_pct": float(closes.pct_change(5).iloc[-1] * 100)
        if len(closes) > 5
        else None,
        "rsi_14": round(rsi, 2),
        "dma_20": float(closes.tail(20).mean()),
        "dma_50": float(closes.tail(50).mean()),
        "high_52w": float(window.max()),
        "low_52w": float(window.min()),
        "annualized_volatility_pct": round(volatility, 2),
        "volume_latest": int(frame["volume"].iloc[-1]) if "volume" in frame else None,
        "pe_ratio": fundamentals.get("pe_ratio"),
        "dividend_yield_pct": fundamentals.get("dividend_yield_pct"),
    }
