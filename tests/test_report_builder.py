from src.analysis.report_builder import ResearchReport, build_report, render_markdown


def test_report_schema_and_markdown_output() -> None:
    metrics = {
        "latest_close": 100.0,
        "daily_return_pct": 1.25,
        "weekly_return_pct": 2.5,
        "rsi_14": 55.0,
        "dma_20": 99.0,
        "dma_50": 97.0,
        "high_52w": 120.0,
        "low_52w": 80.0,
        "annualized_volatility_pct": 24.0,
    }
    report = build_report("LUCK", metrics, "fixture")
    validated = ResearchReport.model_validate(report.model_dump())
    markdown = render_markdown(validated)
    assert validated.ticker == "LUCK"
    assert "Executive summary" in markdown
    assert "Disclaimer" in markdown
