# PSX Research and YouTube Pipeline

An open-source Python 3.11+ workflow that turns Pakistan Stock Exchange (PSX)
price history into a structured research brief, mixed Devanagari-English
Hinglish narration, mastered Edge-TTS audio, captions, and CPU-rendered video.
Gemini, OpenRouter, and YouTube API credentials are optional and are not needed
for the core pipeline.

## Architecture

```text
Yahoo Finance ──┐
Local CSV/JSON ─┼─> PSX loader ─> Metrics ─> Markdown + JSON report
Offline sample ─┘                                  │
                                                   v
                                       Hinglish script engine
                                                   │
                                    Edge-TTS + FFmpeg mastering
                                      │          │
                                  VTT/SRT/ASS    MP3
                                      └────┬─────┘
                                           v
                              Matplotlib slides + FFmpeg
                                  Shorts + 16:9 video
```

Core modules are separated under `src/data`, `src/analysis`, and `src/media`.
Pydantic validates `config/settings.yaml`; structured logs go to stderr.
GitHub Actions runs lint/tests on pushes and pull requests, and a weekday
schedule or manual dispatch can produce downloadable artifacts.

## Setup

Install Python 3.11+, FFmpeg, and the Python package:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
ffmpeg -version
```

On Ubuntu, install FFmpeg with `sudo apt-get install ffmpeg`. Copy
`config/.env.example` to `.env` only if you later add optional integrations.
The current report, narration, audio, and video flow requires no API keys.

## Run

```bash
# Full report, Hinglish script, mastered audio/captions, Shorts and landscape MP4
python -m src.pipeline --ticker LUCK --mode shorts --voice hi-IN-MadhurNeural

# Three-to-five-minute long-form narration and both video layouts
python -m src.pipeline --ticker ENGRO --mode long --voice hi-IN-SwaraNeural

# Report and script only; useful offline and in CI
python -m src.pipeline --ticker LUCK --mode shorts --script-only

# Report, script, voiceover and captions, without video
python -m src.pipeline --ticker LUCK --mode shorts --audio-only
```

Generated files appear under `outputs/<ticker>/`: JSON and Markdown reports,
script text/JSON, mastered `voiceover.mp3`, synchronized VTT/SRT/ASS subtitles,
and `<ticker>_shorts.mp4` / `<ticker>_long.mp4`.

## Data sources and settings

The loader first requests daily history from Yahoo Finance's public chart
endpoint using the PSX `.KA` suffix. If the request fails, it reads the
configured CSV or JSON file, then uses deterministic synthetic sample history
so report and script-only runs remain available offline. The report labels the
source. Sample data is not market data and must never be treated as a current
quote. For local fallback data, provide `date,open,high,low,close,volume`
columns and set `data.fallback_file` / `data.fallback_format` in the YAML.

`config/settings.yaml` controls tickers, request timeout, output directory,
voice, Shorts/long-form prosody, audio loudness target, dimensions, and frame
rate. `PSX_OUTPUT_DIR` and `PSX_LOG_LEVEL` can override output and log level.
Fundamental P/E and dividend yield stay `null` unless supplied to the metrics
API; no fundamentals provider is implied.

## Hinglish and TTS tuning

The script engine keeps Hindi/Urdu connectors in Devanagari and familiar
finance terms in Latin script for Edge-TTS voices `hi-IN-MadhurNeural` and
`hi-IN-SwaraNeural`. It removes bracketed directions, expands currency and
percent symbols, and uses short sentences rather than spoken stage directions.
Default Shorts prosody is `+6%` rate and `+2Hz` pitch; long-form defaults to
`+2%` and `+0Hz`. Adjust those settings in YAML to tune delivery.

Audio mastering uses FFmpeg high-pass filtering, compression, de-essing,
YouTube-style `-14 LUFS` loudness normalization, and silence trimming. Video
generation uses Matplotlib and CPU-only FFmpeg; no GPU is required. Rendering
at 1080x1920 can be CPU-intensive on small machines.

## Development

```bash
ruff check .
pytest
```

The report is educational and is not investment advice. Verify market data,
company disclosures, fundamentals, and trading conditions independently.
