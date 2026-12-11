#!/usr/bin/env python3
"""
MovingData — YouTube Data API v3 Uploader for Shorts

Uploads a rendered MP4 directly to your YouTube channel using the official
YouTube Data API v3 (`youtube.upload` scope).

Authentication modes:
  1. Local OAuth (first run opens a browser to authorize your `movingdata` channel):
     Place `client_secrets.json` (downloaded from Google Cloud Console) in `./credentials/`
     and run:
       python3 upload_to_youtube.py --spec episodes/ep01_ai_sentiment.json --video output/ep01_ai_sentiment.mp4
     A reusable refresh token is saved to `./credentials/youtube_token.json`.

  2. Headless / CI (GitHub Actions):
     Set env vars YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, YOUTUBE_REFRESH_TOKEN.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
DEFAULT_CREDS_DIR = Path(__file__).resolve().parent / "credentials"


def sanitize_youtube_text(text: str) -> str:
    """YouTube Data API v3 rejects '<' and '>' in video titles and descriptions."""
    return text.replace(">", "over ").replace("<", "under ")


def resolve_cred_path(explicit: str | None, candidates: list[Path]) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    for p in candidates:
        if p.exists():
            return p
    return candidates[0]


def get_credentials(client_secrets: Path, token_file: Path) -> Credentials:
    # 1. Headless / CI mode via environment variables
    env_cid = os.environ.get("YOUTUBE_CLIENT_ID")
    env_csec = os.environ.get("YOUTUBE_CLIENT_SECRET")
    env_rtok = os.environ.get("YOUTUBE_REFRESH_TOKEN")
    if env_cid and env_csec and env_rtok:
        creds = Credentials(
            token=None,
            refresh_token=env_rtok,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=env_cid,
            client_secret=env_csec,
            scopes=SCOPES,
        )
        creds.refresh(Request())
        return creds

    # 2. Local cached OAuth token
    creds = None
    if token_file.exists():
        creds = Credentials.from_authorized_user_file(str(token_file), SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not client_secrets.exists():
                sys.exit(
                    f"Missing {client_secrets}.\n"
                    "Place youtube_client_secret.json (or token.json) in ./credentials/ and re-run."
                )
            flow = InstalledAppFlow.from_client_secrets_file(str(client_secrets), SCOPES)
            creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

        token_file.parent.mkdir(parents=True, exist_ok=True)
        token_file.write_text(creds.to_json(), encoding="utf-8")
        print(f"Saved reusable YouTube OAuth token to {token_file}")

    return creds


def upload_short(
    video_path: Path,
    thumbnail_path: Path | None,
    title: str,
    description: str,
    tags: list[str],
    category_id: str,
    privacy: str,
    publish_at: str | None,
    creds: Credentials,
) -> str:
    youtube = build("youtube", "v3", credentials=creds)

    status_body: dict = {
        "privacyStatus": "private" if publish_at else privacy,
        "selfDeclaredMadeForKids": False,
    }
    if publish_at:
        status_body["publishAt"] = publish_at  # ISO 8601 UTC, e.g. 2026-12-01T15:00:00Z

    body = {
        "snippet": {
            "title": sanitize_youtube_text(title)[:100],
            "description": sanitize_youtube_text(description)[:5000],
            "tags": tags,
            "categoryId": category_id,
            "defaultLanguage": "en",
            "defaultAudioLanguage": "en",
        },
        "status": status_body,
    }

    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=4 * 1024 * 1024, resumable=True)
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    print(f"Uploading {video_path.name} ({video_path.stat().st_size / (1024 * 1024):.2f} MB)...")
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"  Upload progress: {int(status.progress() * 100)}%")

    video_id = response["id"]
    print(f"Uploaded! Video ID: {video_id}")

    if thumbnail_path and thumbnail_path.exists():
        try:
            mime = "image/jpeg" if thumbnail_path.suffix.lower() in (".jpg", ".jpeg") else "image/png"
            youtube.thumbnails().set(
                videoId=video_id,
                media_body=MediaFileUpload(str(thumbnail_path), mimetype=mime),
            ).execute()
            print(f"Uploaded custom thumbnail: {thumbnail_path.name}")
        except Exception as exc:
            print(f"Warning: could not set custom thumbnail (verify channel phone in YouTube Studio): {exc}")

    print(f"YouTube Shorts URL: https://youtube.com/shorts/{video_id}")
    print(f"Studio Edit URL:    https://studio.youtube.com/video/{video_id}/edit")
    return video_id


def main():
    parser = argparse.ArgumentParser(description="Upload a rendered MovingData Short to YouTube.")
    parser.add_argument("--spec", required=True, help="Episode JSON spec with youtube metadata")
    parser.add_argument("--video", required=True, help="Path to rendered MP4 file")
    parser.add_argument("--thumbnail", default=None, help="Optional JPEG/PNG thumbnail (defaults to <video_stem>_thumbnail.jpg)")
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private", help="Video privacy (default: private)")
    parser.add_argument("--publish-at", default=None, help="Optional ISO-8601 UTC scheduled publish time (forces private until scheduled)")
    parser.add_argument("--client-secrets", default=None, help="Path to youtube_client_secret.json")
    parser.add_argument("--token-file", default=None, help="Path to saved OAuth token.json")
    parser.add_argument("--dry-run", action="store_true", help="Validate spec, files, and sanitized payload without uploading")
    args = parser.parse_args()

    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))
    video_path = Path(args.video).resolve()
    if not video_path.exists():
        sys.exit(f"Video file not found: {video_path}")

    if args.thumbnail:
        thumb_path = Path(args.thumbnail).resolve()
    else:
        auto_thumb = video_path.with_name(f"{video_path.stem}_thumbnail.jpg")
        thumb_path = auto_thumb if auto_thumb.exists() else None

    yt = spec.get("youtube", {})
    hashtags = " ".join(yt.get("hashtags", ["#Shorts", "#MovingData"]))
    title = sanitize_youtube_text(yt.get("title", f"{spec.get('slug', 'MovingData')} #shorts"))[:100]
    description = sanitize_youtube_text(f"{yt.get('description', '').strip()}\n\n{hashtags}".strip())[:5000]

    upload_dir = Path("/home/antigravity/upload")
    client_secrets = resolve_cred_path(
        args.client_secrets,
        [
            DEFAULT_CREDS_DIR / "youtube_client_secret.json",
            DEFAULT_CREDS_DIR / "client_secrets.json",
            upload_dir / "youtube_client_secret.json",
        ],
    )
    token_file = resolve_cred_path(
        args.token_file,
        [
            DEFAULT_CREDS_DIR / "token.json",
            DEFAULT_CREDS_DIR / "youtube_token.json",
            upload_dir / "token.json",
        ],
    )

    if args.dry_run:
        print("=== DRY RUN OK ===")
        print(f"Video:          {video_path} ({video_path.stat().st_size / (1024 * 1024):.2f} MB)")
        print(f"Thumbnail:      {thumb_path if thumb_path else 'None'}")
        print(f"Title ({len(title)}ch):   {title}")
        print("Language:       en (audio: en)")
        print(f"Privacy:        {'private (scheduled ' + args.publish_at + ')' if args.publish_at else args.privacy}")
        print(f"Client secrets: {client_secrets} (exists={client_secrets.exists()})")
        print(f"Token file:     {token_file} (exists={token_file.exists()})")
        return

    creds = get_credentials(client_secrets, token_file)
    upload_short(
        video_path=video_path,
        thumbnail_path=thumb_path,
        title=title,
        description=description,
        tags=yt.get("tags", ["MovingData", "DataVisualization", "Shorts"]),
        category_id=str(yt.get("category_id", "27")),
        privacy=args.privacy,
        publish_at=args.publish_at,
        creds=creds,
    )


if __name__ == "__main__":
    main()
