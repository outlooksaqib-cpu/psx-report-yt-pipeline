"""Natural mixed Devanagari-English narration for Edge-TTS neural voices."""

from __future__ import annotations

import re
from typing import Any, Literal

Mode = Literal["shorts", "long"]
_BRACKETED = re.compile(r"\[[^\]]*\]|\{[^}]*\}")
_ASTERISK_DIRECTIONS = re.compile(
    r"\*(?:music|pause|excited|laugh|sigh|applause|sound effects)\*", re.IGNORECASE
)
_MARKDOWN = re.compile(r"[*_`#>]")
_SPACE = re.compile(r"\s+")


def sanitize_for_tts(text: str) -> str:
    """Normalize unsafe directions, symbols, and common finance abbreviations for speech."""
    text = _BRACKETED.sub(" ", text)
    text = _ASTERISK_DIRECTIONS.sub(" ", text)
    text = _MARKDOWN.sub("", text)
    text = text.replace("Rs.", "rupaye ").replace("Rs ", "rupaye ")
    text = text.replace("₹", "rupaye ")
    text = re.sub(r"(?<=\d)\s*%", " percent", text)
    text = re.sub(r"\bKSE\s*[-–]\s*100\b", "KSE-100", text, flags=re.IGNORECASE)
    text = re.sub(r"\bP\s*/\s*E\b", "P/E", text, flags=re.IGNORECASE)
    text = _SPACE.sub(" ", text)
    return text.strip()


def _number(value: Any, decimals: int = 1) -> str:
    if value is None:
        return "उपलब्ध नहीं"
    return f"{float(value):,.{decimals}f}"


def _sentence(text: str) -> str:
    clean = sanitize_for_tts(text)
    if clean and clean[-1] not in ".?!":
        clean += "."
    return clean


def _shorts(report: dict[str, Any]) -> str:
    ticker = report["ticker"]
    metrics = report["metrics"]
    return " ".join(
        _sentence(line)
        for line in [
            f"PSX पर {ticker} की आज की चाल में एक अहम संकेत है!",
            f"{ticker} का latest close {_number(metrics.get('latest_close'), 2)} rupaye रहा.",
            (
                f"Daily move {_number(metrics.get('daily_return_pct'), 2)} percent, "
                f"और RSI {_number(metrics.get('rsi_14'))} है."
            ),
            (
                f"Price 20 DMA से "
                f"{'ऊपर' if metrics['latest_close'] >= metrics['dma_20'] else 'नीचे'} है."
            ),
            (
                f"Weekly return {_number(metrics.get('weekly_return_pct'), 2)} percent, "
                "एक और ज़रूरी संकेत है."
            ),
            f"Bull case, {ticker} अपने recent high को फिर से test कर सकता है.",
            "Momentum और volume confirmation मिले, तभी यह scenario मज़बूत माना जाएगा.",
            "Bear case में 50 DMA के नीचे close कमजोरी दिखा सकता है.",
            "Company results और market volatility, दोनों पर नज़र बनाए रखें.",
            "Support और resistance levels, entry timing को समझने में मदद करते हैं.",
            "Volume spike दिखे, तो पहले उसकी वजह और confirmation जांचें.",
            "Short-term signals को long-term business quality से अलग समझें.",
            "यह financial advice नहीं है, अपना research ज़रूर करें.",
            "ऐसी PSX updates के लिए follow और subscribe करें!",
        ]
    )


def _long(report: dict[str, Any]) -> str:
    ticker = report["ticker"]
    metrics = report["metrics"]
    price = _number(metrics.get("latest_close"), 2)
    daily = _number(metrics.get("daily_return_pct"), 2)
    weekly = _number(metrics.get("weekly_return_pct"), 2)
    rsi = _number(metrics.get("rsi_14"))
    dma20 = _number(metrics.get("dma_20"), 2)
    dma50 = _number(metrics.get("dma_50"), 2)
    high = _number(metrics.get("high_52w"), 2)
    low = _number(metrics.get("low_52w"), 2)
    lines = [
        f"नमस्कार, आज हम Pakistan Stock Exchange पर {ticker} का पूरा breakdown करेंगे.",
        "यह एक educational market update है, personal investment recommendation नहीं.",
        f"पहले price action देखें, latest close {price} rupaye पर दर्ज हुआ.",
        f"आज का move {daily} percent रहा, जबकि weekly return {weekly} percent है.",
        "इन returns को अपने portfolio और wider market context के साथ समझें.",
        f"Technical picture में 20 DMA करीब {dma20} rupaye है.",
        f"50 DMA करीब {dma50} rupaye पर खड़ा है.",
        f"Current price 20 DMA से {'ऊपर' if metrics['latest_close'] >= metrics['dma_20'] else 'नीचे'} है.",
        "यह एक short-term trend signal है, अकेले buy या sell signal नहीं.",
        f"14-day RSI {rsi} है, जो recent momentum की एक झलक देता है.",
        "RSI को price structure और volume के साथ पढ़ना ज़्यादा उपयोगी रहता है.",
        f"पिछले 52 weeks का high {high} rupaye, और low {low} rupaye रहा.",
        "इस range से पता चलता है कि share ने किस दायरे में trade किया.",
        "अब bull scenario देखते हैं, और उसके लिए confirmation ज़रूरी है.",
        "Recent highs की तरफ move तभी टिकेगा, जब buyers बने रहें.",
        "Volume के साथ close मजबूत हो, तो trend में भरोसा बढ़ता है.",
        "इस स्थिति में भी volume और broader market confirmation का इंतज़ार करें.",
        "Bear scenario में support टूटना, momentum को कमज़ोर कर सकता है.",
        "50 DMA के नीचे close आए, तो risk दोबारा assess करें.",
        "एक session का move निर्णायक नहीं, multiple closes को track करें.",
        "कमज़ोर close आने पर support levels और risk tolerance दोबारा जांचें.",
        "Company results, sector developments, और PSX disclosures को भी track करें.",
        "Earnings growth की quality, valuation से ज़्यादा बड़ा सवाल हो सकती है.",
        "Debt, margins और cash flow, business health की बेहतर तस्वीर देते हैं.",
        "P/E Ratio तभी उपयोगी है, जब peers और earnings से तुलना हो.",
        "Dividend history, future payout की guarantee नहीं देती.",
        "Policy changes, rupee movement, liquidity और market volatility अहम risks हैं.",
        "Interest rates बढ़ें, तो equity valuation पर दबाव आ सकता है.",
        "Currency depreciation, import costs और foreign flows दोनों बदल सकता है.",
        "Sector news को company-specific announcements से अलग जांचें.",
        "Fundamentals न मिलें, तो अनुमान लगाने के बजाय उन्हें unavailable मानें.",
        "P/E Ratio और Dividend की जानकारी उपलब्ध हो तो उसे अलग से verify करें.",
        "यह report अधूरी fundamentals पर आधारित हो सकती है, इसलिए सावधानी रखें.",
        "एक ticker की चाल पूरे market का प्रतिनिधित्व नहीं करती.",
        "Position sizing और capital protection, हर investment plan में महत्वपूर्ण हैं.",
        "Stop-loss और time horizon, अपने जोखिम के अनुसार पहले तय करें.",
        "Past performance आगे के returns का भरोसेमंद वादा नहीं है.",
        "हर investor की liquidity needs और risk capacity अलग होती है.",
        "इस वीडियो को financial advice न समझें, अपना research ज़रूर करें.",
        "PSX की ऐसी explainers पसंद आएं तो channel subscribe कीजिए.",
        "Comments में बताइए, अगला कौन सा ticker analyse करें?",
    ]
    return " ".join(_sentence(line) for line in lines)


def generate_script(report: dict[str, Any], mode: Mode) -> str:
    """Create concise Shorts narration or a longer structured equity breakdown."""
    if mode == "shorts":
        return _shorts(report)
    if mode == "long":
        return _long(report)
    raise ValueError(f"Unsupported video mode: {mode}")
