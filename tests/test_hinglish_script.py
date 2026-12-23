from src.media.hinglish_script import generate_script, sanitize_for_tts


def test_sanitizer_removes_directions_and_expands_financial_symbols() -> None:
    result = sanitize_for_tts("[pause] Rs. 1,250 at 12.5% and *music*")
    assert "[" not in result and "]" not in result
    assert "*" not in result
    assert "music" not in result
    assert "rupaye" in result
    assert "12.5 percent" in result


def test_script_uses_hybrid_hinglish_without_bracketed_directions() -> None:
    report = {
        "ticker": "LUCK",
        "metrics": {
            "latest_close": 1250,
            "daily_return_pct": 1.25,
            "rsi_14": 56,
            "dma_20": 1200,
            "dma_50": 1150,
            "weekly_return_pct": 2.1,
        },
        "bull_scenario": "Momentum may continue.",
        "bear_scenario": "Support may fail.",
        "risk_factors": ["Volatility can rise."],
        "disclaimer": "For education only.",
    }
    script = generate_script(report, "shorts")
    assert "PSX" in script and "ऊपर" in script
    assert "[" not in script and "]" not in script
