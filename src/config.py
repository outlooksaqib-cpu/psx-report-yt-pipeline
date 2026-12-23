"""Validated application configuration."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT_DIR = Path(__file__).resolve().parents[1]


class AppSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    output_dir: Path = Path("outputs")
    log_level: str = "INFO"
    tickers: list[str] = Field(default_factory=lambda: ["LUCK", "ENGRO", "HBL", "OGDC"])
    default_ticker: str = "LUCK"


class DataSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    history_days: int = Field(default=365, ge=30, le=3650)
    request_timeout_seconds: float = Field(default=12, gt=0, le=60)
    fallback_file: Path | None = None
    fallback_format: Literal["csv", "json"] = "csv"


class MediaSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    voice: str = "hi-IN-MadhurNeural"
    shorts_rate: str = "+6%"
    shorts_pitch: str = "+2Hz"
    long_rate: str = "+2%"
    long_pitch: str = "+0Hz"
    audio_lufs: float = -14
    audio_true_peak: float = -1.5
    audio_lra: float = 11
    shorts_resolution: tuple[int, int] = (1080, 1920)
    long_resolution: tuple[int, int] = (1920, 1080)
    fps: int = Field(default=25, ge=1, le=60)
    transition_seconds: float = Field(default=0.35, ge=0, le=2)

    @model_validator(mode="after")
    def validate_resolutions(self) -> MediaSettings:
        if any(value <= 0 for value in (*self.shorts_resolution, *self.long_resolution)):
            raise ValueError("Video dimensions must be positive")
        return self


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    app: AppSettings = Field(default_factory=AppSettings)
    data: DataSettings = Field(default_factory=DataSettings)
    media: MediaSettings = Field(default_factory=MediaSettings)


def load_settings(path: Path | None = None) -> Settings:
    """Load YAML settings, allowing environment overrides for output and log level."""
    settings_path = path or ROOT_DIR / "config" / "settings.yaml"
    try:
        raw = yaml.safe_load(settings_path.read_text(encoding="utf-8")) or {}
    except FileNotFoundError as exc:
        raise FileNotFoundError(f"Configuration file not found: {settings_path}") from exc
    app_values = raw.setdefault("app", {})
    if output_dir := os.getenv("PSX_OUTPUT_DIR"):
        app_values["output_dir"] = output_dir
    if log_level := os.getenv("PSX_LOG_LEVEL"):
        app_values["log_level"] = log_level
    data_values = raw.setdefault("data", {})
    if data_values.get("fallback_file") == "":
        data_values["fallback_file"] = None
    settings = Settings.model_validate(raw)
    settings.app.output_dir = (
        settings.app.output_dir
        if settings.app.output_dir.is_absolute()
        else ROOT_DIR / settings.app.output_dir
    )
    if settings.data.fallback_file and not settings.data.fallback_file.is_absolute():
        settings.data.fallback_file = ROOT_DIR / settings.data.fallback_file
    return settings


class _StructuredFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        fields = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        fields.update(
            {
                key: value
                for key, value in record.__dict__.items()
                if key not in logging.LogRecord("", 0, "", 0, "", (), None).__dict__
                and not key.startswith("_")
            }
        )
        return json.dumps(fields, ensure_ascii=False, default=str)


def configure_logging(level: str) -> None:
    """Configure concise structured logs for CLI and workflow runs."""
    handler = logging.StreamHandler()
    handler.setFormatter(_StructuredFormatter())
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        handlers=[handler],
        force=True,
    )
