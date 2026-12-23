"""CPU-only slide rendering and FFmpeg composition for vertical and landscape video."""

from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.config import MediaSettings

LOGGER = logging.getLogger(__name__)


def _make_slide(
    output: Path,
    ticker: str,
    title: str,
    detail: str,
    frame: pd.DataFrame,
    metrics: dict[str, Any],
    size: tuple[int, int],
) -> None:
    width, height = size
    figure = plt.figure(figsize=(width / 120, height / 120), dpi=120, facecolor="#0b1020")
    axis = figure.add_axes((0.08, 0.32, 0.84, 0.35))
    axis.set_facecolor("#111a2e")
    sample = frame.tail(100)
    axis.plot(sample["date"], sample["close"], color="#42d4a3", linewidth=2.2)
    axis.fill_between(
        sample["date"],
        sample["close"],
        min(sample["close"]),
        color="#42d4a3",
        alpha=0.12,
    )
    axis.tick_params(colors="#b9c5d8", labelsize=8)
    axis.grid(color="#28344d", alpha=0.7)
    for spine in axis.spines.values():
        spine.set_color("#28344d")
    figure.text(0.08, 0.91, "PSX  /  EQUITY BRIEFING", color="#90a5c7", fontsize=11, weight="bold")
    figure.text(0.08, 0.85, ticker, color="white", fontsize=32, weight="bold")
    figure.text(0.08, 0.77, title, color="#42d4a3", fontsize=17, weight="bold")
    figure.text(0.08, 0.70, detail[:100], color="#dce5f4", fontsize=11, wrap=True)
    price = metrics["latest_close"]
    figure.text(0.08, 0.20, f"Rs. {price:,.2f}", color="white", fontsize=20, weight="bold")
    figure.text(
        0.08,
        0.15,
        f"RSI {metrics['rsi_14']:.1f}  |  20 DMA {metrics['dma_20']:,.2f}",
        color="#90a5c7",
        fontsize=10,
    )
    figure.text(
        0.08,
        0.07,
        "RESEARCH • NOT INVESTMENT ADVICE",
        color="#ffbd69",
        fontsize=9,
        weight="bold",
    )
    figure.savefig(output, dpi=120, facecolor=figure.get_facecolor())
    plt.close(figure)


def _run(command: list[str]) -> None:
    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as exc:
        LOGGER.error("FFmpeg video rendering failed", extra={"stderr": exc.stderr[-2000:]})
        raise RuntimeError(f"FFmpeg video rendering failed: {exc.stderr[-1000:]}") from exc


def render_video(
    ticker: str,
    report: dict[str, Any],
    frame: pd.DataFrame,
    script: str,
    output_dir: Path,
    mode: str,
    media: MediaSettings,
) -> list[Path]:
    """Render the same narrated slide deck to Shorts and landscape MP4 variants."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required for video rendering; install FFmpeg and retry")
    output_dir.mkdir(parents=True, exist_ok=True)
    subtitles_path = output_dir / "voiceover.ass"
    audio_path = output_dir / "voiceover.mp3"
    if not subtitles_path.is_file() or not audio_path.is_file():
        raise FileNotFoundError("Generate the mastered voiceover and voiceover.ass captions first")

    slides = [
        ("MARKET SNAPSHOT", report["executive_summary"]),
        ("PRICE & MOMENTUM", f"Daily return {report['metrics']['daily_return_pct']:+.2f} percent."),
        ("BULL CASE", report["bull_scenario"]),
        ("BEAR CASE", report["bear_scenario"]),
        ("RISK CHECK", report["risk_factors"][0]),
    ]
    # More slides than beats are not useful; the closing slide carries the disclaimer.
    slides.append(("DISCLAIMER", report["disclaimer"]))
    narration_duration = max(15.0, len(script.split()) / (2.35 if mode == "shorts" else 2.2))
    per_slide = narration_duration / len(slides)
    results: list[Path] = []
    for variant, dimensions in (
        ("shorts", media.shorts_resolution),
        ("long", media.long_resolution),
    ):
        width, height = dimensions
        image_paths: list[Path] = []
        inputs: list[str] = []
        filters: list[str] = []
        for index, (title, detail) in enumerate(slides):
            image = output_dir / f".slide_{variant}_{index}.png"
            _make_slide(image, ticker, title, detail, frame, report["metrics"], dimensions)
            image_paths.append(image)
            inputs.extend(
                [
                    "-loop",
                    "1",
                    "-framerate",
                    str(media.fps),
                    "-t",
                    f"{per_slide:.3f}",
                    "-i",
                    str(image),
                ]
            )
            filters.append(
                f"[{index}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                f"crop={width}:{height},zoompan=z='min(zoom+0.0004,1.08)':"
                f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={width}x{height},"
                f"fps={media.fps},setsar=1,format=yuv420p[v{index}]"
            )
            filters.append(
                f"[v{index}]trim=duration={per_slide:.3f},setpts=PTS-STARTPTS[seg{index}]"
            )
        current = "seg0"
        transition = media.transition_seconds
        for index in range(1, len(slides)):
            out_label = f"xf{index}"
            offset = max(0.0, index * per_slide - index * transition)
            filters.append(
                f"[{current}][seg{index}]xfade=transition=fade:duration={transition}:"
                f"offset={offset:.3f}[{out_label}]"
            )
            current = out_label
        subtitle_filter = str(subtitles_path.resolve()).replace("\\", "\\\\").replace(":", "\\:")
        filters.append(
            f"[{current}]subtitles='{subtitle_filter}':force_style="
            "'FontName=Arial,FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00101010,"
            "BorderStyle=1,Outline=2,Bold=1,Alignment=2,MarginV=100'[video]"
        )
        result = output_dir / f"{ticker.lower()}_{variant}.mp4"
        command = [
            ffmpeg,
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            *inputs,
            "-i",
            str(audio_path),
            "-filter_complex",
            ";".join(filters),
            "-map",
            "[video]",
            "-map",
            str(len(slides)) + ":a",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-shortest",
            str(result),
        ]
        _run(command)
        results.append(result)
        for path in image_paths:
            path.unlink(missing_ok=True)
    return results
