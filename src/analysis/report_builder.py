"""Validated JSON and Markdown equity research reports."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ResearchReport(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ticker: str
    generated_at: datetime
    data_source: str
    metrics: dict[str, Any]
    executive_summary: str
    key_drivers: list[str]
    bull_scenario: str
    bear_scenario: str
    risk_factors: list[str]
    disclaimer: str = Field(min_length=10)


def build_report(ticker: str, metrics: dict[str, Any], data_source: str) -> ResearchReport:
    price = metrics["latest_close"]
    daily = metrics.get("daily_return_pct", 0.0)
    rsi = metrics.get("rsi_14")
    trend = "above" if price >= metrics["dma_20"] else "below"
    summary = (
        f"{ticker} closed at Rs. {price:,.2f}, "
        f"{daily:+.2f}% on the latest session. The price is {trend} its 20-day average."
    )
    return ResearchReport(
        ticker=ticker,
        generated_at=datetime.now(UTC),
        data_source=data_source,
        metrics=metrics,
        executive_summary=summary,
        key_drivers=[
            f"Price trend is {trend} the 20-day moving average.",
            f"Latest 14-day RSI is {rsi:.1f}." if rsi is not None else "RSI is unavailable.",
            "Monitor reported results, sector news, and PSX disclosures for catalysts.",
        ],
        bull_scenario=(
            "Sustained buying above the 20-day average could support a retest of recent highs."
        ),
        bear_scenario=(
            "A close below the 50-day average may weaken momentum and expose recent support."
        ),
        risk_factors=[
            "Market and sector volatility can cause rapid price changes.",
            (
                "Liquidity, policy decisions, currency moves, and company disclosures "
                "may alter the outlook."
            ),
            "Data coverage and fundamentals may be incomplete; verify figures before acting.",
        ],
        disclaimer=(
            "For education and information only, not investment advice or an offer to trade. "
            "Verify data independently and consult a qualified adviser."
        ),
    )


def render_markdown(report: ResearchReport) -> str:
    metrics = report.metrics
    weekly_return = metrics["weekly_return_pct"]
    weekly_return_display = f"{weekly_return:+.2f}%" if weekly_return is not None else "N/A"
    return "\n".join(
        [
            f"# {report.ticker} | PSX Equity Research",
            f"\n_Generated {report.generated_at.isoformat()} · Data: {report.data_source}_\n",
            "## Executive summary",
            report.executive_summary,
            "\n## Key metrics",
            "| Metric | Value |",
            "|---|---:|",
            f"| Latest close | Rs. {metrics['latest_close']:,.2f} |",
            f"| Daily return | {metrics['daily_return_pct']:+.2f}% |",
            f"| Weekly return | {weekly_return_display} |",
            f"| RSI (14) | {metrics['rsi_14']:.2f} |",
            f"| 20 DMA | Rs. {metrics['dma_20']:,.2f} |",
            f"| 50 DMA | Rs. {metrics['dma_50']:,.2f} |",
            f"| 52-week range | Rs. {metrics['low_52w']:,.2f} – Rs. {metrics['high_52w']:,.2f} |",
            f"| Annualized volatility | {metrics['annualized_volatility_pct']:.2f}% |",
            "\n## Key drivers",
            *[f"- {driver}" for driver in report.key_drivers],
            "\n## Scenarios",
            f"**Bull:** {report.bull_scenario}",
            f"\n**Bear:** {report.bear_scenario}",
            "\n## Risk factors",
            *[f"- {risk}" for risk in report.risk_factors],
            "\n## Disclaimer",
            report.disclaimer,
            "",
        ]
    )


def write_report(report: ResearchReport, output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / f"{report.ticker.lower()}_report.json"
    markdown_path = output_dir / f"{report.ticker.lower()}_report.md"
    json_path.write_text(json.dumps(report.model_dump(mode="json"), indent=2), encoding="utf-8")
    markdown_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, markdown_path
