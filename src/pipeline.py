"""Command-line entrypoint for reports, Hinglish scripts, audio, and video."""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

from src.analysis.metrics import calculate_metrics
from src.analysis.report_builder import build_report, write_report
from src.config import configure_logging, load_settings
from src.data.psx_loader import load_market_data
from src.media.hinglish_script import generate_script
from src.media.video_renderer import render_video
from src.media.voiceover_engine import run_voiceover

LOGGER = logging.getLogger(__name__)


def _arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate PSX research and YouTube media assets.")
    parser.add_argument("--ticker", help="PSX ticker symbol (defaults to config)")
    parser.add_argument("--mode", choices=("shorts", "long"), default="shorts")
    parser.add_argument("--voice", help="Edge-TTS Hindi voice")
    parser.add_argument(
        "--script-only", action="store_true", help="Generate report and script only"
    )
    parser.add_argument(
        "--audio-only", action="store_true", help="Generate report, script, and audio only"
    )
    parser.add_argument("--config", type=Path, help="Optional settings YAML path")
    args = parser.parse_args(argv)
    if args.script_only and args.audio_only:
        parser.error("--script-only and --audio-only cannot be combined")
    return args


def main(argv: list[str] | None = None) -> int:
    args = _arguments(argv)
    settings = load_settings(args.config)
    configure_logging(settings.app.log_level)
    ticker = (args.ticker or settings.app.default_ticker).strip().upper()
    output_dir = settings.app.output_dir / ticker.lower()
    try:
        market_data = load_market_data(ticker, settings.data)
        metrics = calculate_metrics(market_data.frame)
        report = build_report(ticker, metrics, market_data.source)
        write_report(report, output_dir)
        report_data = report.model_dump(mode="json")
        script = generate_script(report_data, args.mode)
        script_path = output_dir / f"{ticker.lower()}_{args.mode}_script.txt"
        script_path.write_text(script + "\n", encoding="utf-8")
        (output_dir / f"{ticker.lower()}_{args.mode}_script.json").write_text(
            json.dumps({"ticker": ticker, "mode": args.mode, "script": script}, indent=2),
            encoding="utf-8",
        )
        LOGGER.info(
            "Research report and script generated",
            extra={
                "ticker": ticker,
                "data_source": market_data.source,
                "output_dir": str(output_dir),
            },
        )
        if args.script_only:
            return 0
        run_voiceover(script, output_dir, settings.media, args.mode, args.voice)
        if args.audio_only:
            return 0
        videos = render_video(
            ticker,
            report_data,
            market_data.frame,
            script,
            output_dir,
            args.mode,
            settings.media,
        )
        LOGGER.info("Video production completed", extra={"videos": [str(path) for path in videos]})
        return 0
    except (OSError, ValueError, RuntimeError) as exc:
        LOGGER.error("Pipeline failed", extra={"ticker": ticker, "error": str(exc)})
        return 1


if __name__ == "__main__":
    sys.exit(main())
