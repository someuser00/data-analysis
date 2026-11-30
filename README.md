# MovingData — Automated YouTube Shorts Pipeline

Data-driven 9:16 (1080×1920) animated video engine built for the **movingdata** YouTube channel, powered by verified datasets (e.g., [Our World in Data](https://ourworldindata.org/)).

## Quick Start

```bash
pip install -r requirements.txt

# Render a YouTube Short from a JSON episode spec
python3 render_short.py --spec episodes/ep01_ai_sentiment.json
```

This generates:
- `output/<slug>.mp4` — 1080×1920 @ 30fps H.264 video + 192 kbps stereo AAC audio (neural voiceover, auto-ducked ambient underscore, silky transition whoosh/chime SFX)
- `output/<slug>_metadata.txt` — ready-to-paste YouTube title, description, and hashtags
- `output/<slug>_scene*.png` — mid-scene keyframe previews for visual QA

## Supported Scene Types (`episodes/*.json`)

| `type` | Purpose |
| --- | --- |
| `title` | Stacked editorial headline, 2×2 source pills, bottom verdict box |
| `stacked_bars` | Up to 4 animated 100%-stacked horizontal bars with rolling counters |
| `dual_lines` | Two stacked multi-year dual-series line charts with optional crossover ring |
| `donut_and_cards` | Animated radial donut gauge + 2 highlight stat cards |
| `recap_cta` | 3 animated key-stat recap cards + comments call-to-action |

## Automating YouTube Uploads (One-Time Setup)

`upload_to_youtube.py` uses the official **YouTube Data API v3** (`youtube.upload` scope) and defaults to uploading as **Private** so you can review in YouTube Studio before publishing.

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable **YouTube Data API v3**.
2. Under **APIs & Services → OAuth consent screen**, add your Google account as a Test User.
3. Under **APIs & Services → Credentials**, create an **OAuth Client ID (Desktop app)** and download the JSON to `credentials/client_secrets.json`.
4. Run your first upload (opens a browser once to authorize your **movingdata** channel and caches `credentials/youtube_token.json`):

```bash
python3 upload_to_youtube.py \
  --spec episodes/ep01_ai_sentiment.json \
  --video output/ep01_ai_sentiment.mp4 \
  --privacy private
```

For scheduled publishing:
```bash
python3 upload_to_youtube.py \
  --spec episodes/ep01_ai_sentiment.json \
  --video output/ep01_ai_sentiment.mp4 \
  --publish-at 2026-12-01T16:00:00Z
```

For headless CI/CD (e.g., GitHub Actions), set the environment variables `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN` (copied from `credentials/youtube_token.json`).
