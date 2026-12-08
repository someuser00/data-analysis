# MovingData — Automated YouTube Shorts & Instagram Reels Pipeline

Data-driven 9:16 (1080×1920) animated video + thumbnail engine built for **MovingData** (YouTube Shorts & Instagram Reels), powered by verified datasets (e.g., [Our World in Data](https://ourworldindata.org/)).

## Quick Start

```bash
pip install -r requirements.txt

# Render video + 1080x1920 thumbnail + YouTube/Instagram metadata
python3 render_short.py --spec episodes/ep01_ai_sentiment.json
```

Outputs generated in `output/`:
- `<slug>.mp4` — 1080×1920 @ 30fps H.264 video + 192 kbps stereo AAC (neural voiceover, auto-ducked ambient music, silky transition SFX)
- `<slug>_thumbnail.jpg` — High-CTR 1080×1920 cover thumbnail (center-safe for Instagram's 1:1 profile grid and YouTube Shorts shelves)
- `<slug>_metadata.txt` — Copy-paste YouTube title/description and Instagram Reels caption/hashtags
- `<slug>_scene*.png` — Mid-scene preview frames for visual QA

---

## Saving OAuth Credentials Once (YouTube + Instagram)

All secrets live in `credentials/` (gitignored so they are never committed). Both scripts also support headless CI/CD via GitHub Actions Secrets.

### 1. YouTube Shorts (`upload_to_youtube.py`)
1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable **YouTube Data API v3**.
2. Under **APIs & Services → OAuth consent screen**, configure the app and **set Publishing Status to Production** (important: in "Testing" mode, Google expires refresh tokens after 7 days; in Production, your saved refresh token stays valid indefinitely).
3. Under **Credentials**, create an **OAuth Client ID (Desktop app)** and save the JSON as `credentials/client_secrets.json`.
4. Run once — a browser opens to authorize your **movingdata** channel and saves a reusable token to `credentials/youtube_token.json`:

```bash
python3 upload_to_youtube.py \
  --spec episodes/ep01_ai_sentiment.json \
  --video output/ep01_ai_sentiment.mp4 \
  --privacy private
```
- Automatically attaches `output/<slug>_thumbnail.jpg` (requires a phone-verified YouTube channel).
- Add `--publish-at 2026-12-01T16:00:00Z` to schedule publishing.
- **Headless / GitHub Actions:** Set env vars `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, and `YOUTUBE_REFRESH_TOKEN`.

### 2. Instagram Reels (`upload_to_instagram.py`)
Requires an **Instagram Business or Creator account** linked to a Facebook Page (Meta's official API requirement).

1. In [Meta for Developers](https://developers.facebook.com/), create an App → add **Instagram Graph API** with `instagram_basic` and `instagram_content_publish` permissions.
2. Generate a short-lived User Access Token in the Graph API Explorer and note your `IG_USER_ID`.
3. Run the one-time exchange command to save a **60-day long-lived OAuth token** in `credentials/instagram_token.json`:

```bash
python3 upload_to_instagram.py \
  --exchange-token <SHORT_LIVED_TOKEN> \
  --app-id <META_APP_ID> \
  --app-secret <META_APP_SECRET> \
  --ig-user-id <IG_USER_ID>
```
`upload_to_instagram.py` automatically refreshes the token for another 60 days whenever it is within 10 days of expiry.

4. Publish a Reel directly from your local MP4 (uses Meta's official Resumable Upload API):

```bash
python3 upload_to_instagram.py \
  --spec episodes/ep01_ai_sentiment.json \
  --video output/ep01_ai_sentiment.mp4 \
  --cover-url https://your-public-host/ep01_ai_sentiment_thumbnail.jpg
```
- Note: Meta's API accepts local MP4 uploads via Resumable Upload, while custom `cover_url` requires a publicly reachable HTTPS JPEG URL (e.g., S3, Cloudflare R2, or a GitHub Release asset). If `--cover-url` is omitted, `--thumb-offset 1500` selects a frame from the video.
- **Headless / GitHub Actions:** Set env vars `INSTAGRAM_ACCESS_TOKEN` and `INSTAGRAM_USER_ID`.

### 3. Facebook Page Reels (`upload_to_facebook.py`)
Publishes directly to your Facebook Page via Meta's 3-phase `/{page_id}/video_reels` Graph API (`pages_show_list`, `pages_read_engagement`, `pages_manage_posts`).

```bash
python3 upload_to_facebook.py \
  --spec episodes/ep05_humanity_migration.json \
  --video output/ep05_humanity_migration.mp4 \
  --thumbnail output/ep05_humanity_migration_thumbnail.jpg
```
- Automatically derives a Page Access Token if `FACEBOOK_PAGE_ACCESS_TOKEN` is a System User / User token.
- Optional `--schedule-unix <UNIX_TIMESTAMP>` schedules a Facebook Reel 10 minutes to 29 days ahead (`video_state=SCHEDULED`).
- **Headless / GitHub Actions:** Set env vars `FACEBOOK_PAGE_ACCESS_TOKEN` and `FACEBOOK_PAGE_ID`.

### 4. Parallel Daily Publisher & Winner Cross-Promotion (`auto_publish_daily.py`)
Runs **1 video/day/platform** across two independent R&D tracks (`youtube` and `instagram`), with **Facebook Page Reels alternating daily** between the YouTube episode and the Instagram (Meta) episode (`last_fb_source_track` in `published_log.json`):

- Tag episodes in `episodes/<slug>.json` with `"track": "youtube"` or `"track": "instagram"` (while keeping `youtube`, `instagram`, and `facebook` metadata blocks populated in every spec).
- Run a daily parallel publish (or preview with `--dry-run`):
  ```bash
  python3 auto_publish_daily.py --privacy public --ignore-pause
  # Optional explicit overrides:
  #   --yt-spec episodes/ep11_yt.json --ig-spec episodes/ep12_ig.json --fb-source auto
  #   --mode sync   # legacy 1-episode-across-all-3-platforms mode
  ```
- Cross-promote an outlier winner to the other platform(s) without re-uploading where it already ran:
  ```bash
  python3 auto_publish_daily.py --promote <slug> --to instagram,facebook --privacy public --ignore-pause
  ```
- Run `python3 check_performance.py --limit 5` to inspect per-track metrics and the **Cross-Promotion Radar** for ready-to-run promotion commands.
