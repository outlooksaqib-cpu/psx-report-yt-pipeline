"""Async Edge-TTS synthesis, subtitle export, and FFmpeg audio mastering."""

from __future__ import annotations

import asyncio
import logging
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import edge_tts

from src.config import MediaSettings

LOGGER = logging.getLogger(__name__)
ALLOWED_VOICES = {"hi-IN-MadhurNeural", "hi-IN-SwaraNeural"}


@dataclass(frozen=True)
class Cue:
    start: float
    end: float
    text: str


def _timestamp(seconds: float, separator: str = ",") -> str:
    millis = max(0, int(seconds * 1000))
    hours, remainder = divmod(millis, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    whole_seconds, milliseconds = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{whole_seconds:02}{separator}{milliseconds:03}"


def _ass_time(seconds: float) -> str:
    centiseconds = max(0, int(seconds * 100))
    hours, remainder = divmod(centiseconds, 360000)
    minutes, remainder = divmod(remainder, 6000)
    whole_seconds, centiseconds = divmod(remainder, 100)
    return f"{hours}:{minutes:02}:{whole_seconds:02}.{centiseconds:02}"


def _sentence_cues(text: str, duration: float) -> list[Cue]:
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text) if part.strip()]
    if not sentences:
        return []
    weights = [max(1, len(sentence.split())) for sentence in sentences]
    total = sum(weights)
    cursor = 0.0
    cues = []
    for sentence, weight in zip(sentences, weights, strict=True):
        end = cursor + duration * weight / total
        cues.append(Cue(cursor, end, sentence))
        cursor = end
    return cues


def _write_subtitles(cues: list[Cue], output_dir: Path) -> None:
    vtt = ["WEBVTT", ""]
    srt: list[str] = []
    ass = [
        "[Script Info]",
        "ScriptType: v4.00+",
        "PlayResX: 1080",
        "PlayResY: 1920",
        "WrapStyle: 2",
        "",
        "[V4+ Styles]",
        (
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, "
            "BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, "
            "BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"
        ),
        (
            "Style: Default,Arial,52,&H00FFFFFF,&H0000FFFF,&H00101010,&H80000000,"
            "-1,0,0,0,100,100,0,0,1,3,1,2,60,60,160,1"
        ),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for index, cue in enumerate(cues, start=1):
        vtt.extend(
            [
                f"{_timestamp(cue.start, '.')} --> {_timestamp(cue.end, '.')}",
                cue.text,
                "",
            ]
        )
        srt.extend([str(index), f"{_timestamp(cue.start)} --> {_timestamp(cue.end)}", cue.text, ""])
        words = cue.text.split()
        duration_cs = max(1, int((cue.end - cue.start) * 100))
        weights = [max(1, len(word)) for word in words]
        total = sum(weights) or 1
        karaoke = " ".join(
            f"{{\\k{max(1, round(duration_cs * weight / total))}}}{word}"
            for word, weight in zip(words, weights, strict=True)
        )
        ass.append(
            f"Dialogue: 0,{_ass_time(cue.start)},{_ass_time(cue.end)},Default,,0,0,0,,{karaoke}"
        )
    (output_dir / "voiceover.vtt").write_text("\n".join(vtt), encoding="utf-8")
    (output_dir / "voiceover.srt").write_text("\n".join(srt), encoding="utf-8")
    (output_dir / "voiceover.ass").write_text("\n".join(ass) + "\n", encoding="utf-8")


async def generate_voiceover(
    text: str,
    output_dir: Path,
    media: MediaSettings,
    mode: str,
    voice: str | None = None,
) -> Path:
    """Synthesize Edge-TTS speech, export synced captions, and master the MP3."""
    if not text.strip():
        raise ValueError("Voiceover script cannot be empty")
    selected_voice = voice or media.voice
    if selected_voice not in ALLOWED_VOICES:
        raise ValueError(
            f"Unsupported voice {selected_voice!r}; choose one of {sorted(ALLOWED_VOICES)}"
        )
    if mode not in {"shorts", "long"}:
        raise ValueError(f"Unsupported voiceover mode: {mode}")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg is required for voiceover mastering; install FFmpeg and retry")
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_path = output_dir / "voiceover_raw.mp3"
    output_path = output_dir / "voiceover.mp3"
    rate = media.shorts_rate if mode == "shorts" else media.long_rate
    pitch = media.shorts_pitch if mode == "shorts" else media.long_pitch
    communicator = edge_tts.Communicate(text, selected_voice, rate=rate, pitch=pitch)
    chunks: list[bytes] = []
    cues: list[Cue] = []
    async for chunk in communicator.stream():
        if chunk["type"] == "audio":
            chunks.append(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            start = float(chunk["offset"]) / 10_000_000
            end = start + float(chunk["duration"]) / 10_000_000
            cues.append(Cue(start, end, str(chunk["text"])))
    if not chunks:
        raise RuntimeError("Edge-TTS returned no audio data")
    raw_path.write_bytes(b"".join(chunks))
    if not cues:
        cues = _sentence_cues(text, max(1.0, len(text.split()) / 2.2))
    _write_subtitles(cues, output_dir)
    filter_chain = (
        "highpass=f=80,"
        "acompressor=threshold=-18dB:ratio=2.5:attack=10:release=100,"
        "deesser=i=0.5:m=0.5:f=0.5:s=o,"
        f"loudnorm=I={media.audio_lufs}:TP={media.audio_true_peak}:LRA={media.audio_lra},"
        "silenceremove=start_periods=1:start_silence=0.15:start_threshold=-50dB:"
        "stop_periods=1:stop_duration=1.2:stop_threshold=-50dB"
    )
    command = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(raw_path),
        "-af",
        filter_chain,
        "-codec:a",
        "libmp3lame",
        "-b:a",
        "192k",
        str(output_path),
    ]
    try:
        await asyncio.to_thread(
            subprocess.run,
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        LOGGER.error("FFmpeg audio mastering failed", extra={"stderr": exc.stderr[-2000:]})
        raise RuntimeError(f"FFmpeg audio mastering failed: {exc.stderr[-1000:]}") from exc
    finally:
        raw_path.unlink(missing_ok=True)
    return output_path


def run_voiceover(*args: Any, **kwargs: Any) -> Path:
    """Synchronous wrapper for command-line callers."""
    return asyncio.run(generate_voiceover(*args, **kwargs))
