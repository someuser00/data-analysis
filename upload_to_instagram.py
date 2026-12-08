#!/usr/bin/env python3
"""
MovingData — Instagram Reels Uploader (Official Meta Instagram Graph API v21.0)

Features:
  1. Persistent OAuth Token Storage (`credentials/instagram_token.json`):
     - Exchange a 1-hour short-lived token once for a 60-day long-lived token:
         python3 upload_to_instagram.py --exchange-token <SHORT_TOKEN> \
             --app-id <APP_ID> --app-secret <APP_SECRET> --ig-user-id <IG_USER_ID>
     - Automatically refreshes the 60-day token whenever it is within 10 days of expiry
       (so you never have to re-login as long as you run at least once every 60 days).
     - Also supports headless CI/CD via env vars: INSTAGRAM_ACCESS_TOKEN, INSTAGRAM_USER_ID.

  2. Upload Local MP4 Directly (Meta Resumable Upload) OR via Public HTTPS URL:
     - Local MP4 (no external hosting required for video):
         python3 upload_to_instagram.py --spec episodes/ep01_ai_sentiment.json --video output/ep01_ai_sentiment.mp4
     - Optional custom cover thumbnail via public HTTPS URL (`--cover-url`) or frame offset (`--thumb-offset 500`).
       (Note: Instagram Graph API requires `cover_url` to be a publicly reachable HTTPS JPEG URL.)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

GRAPH_API = "https://graph.facebook.com/v21.0"
DEFAULT_TOKEN_FILE = Path(__file__).resolve().parent / "credentials" / "instagram_token.json"


def exchange_and_save_token(
    short_token: str, app_id: str, app_secret: str, ig_user_id: str, token_file: Path
) -> dict:
    """Exchange a short-lived Meta User token for a 60-day long-lived token and save it."""
    resp = requests.get(
        f"{GRAPH_API}/oauth/access_token",
        params={
            "grant_type": "fb_exchange_token",
            "client_id": app_id,
            "client_secret": app_secret,
            "fb_exchange_token": short_token,
        },
        timeout=30,
    )
    resp.raise_for_status()
    data = resp.json()
    expires_in = int(data.get("expires_in", 60 * 24 * 3600))
    payload = {
        "access_token": data["access_token"],
        "ig_user_id": ig_user_id,
        "app_id": app_id,
        "app_secret": app_secret,
        "expires_at": int(time.time()) + expires_in,
    }
    token_file.parent.mkdir(parents=True, exist_ok=True)
    token_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"Saved 60-day Instagram OAuth token to {token_file} (valid ~{expires_in // 86400} days)")
    return payload


def load_or_refresh_token(token_file: Path | None) -> tuple[str, str]:
    """Load Instagram access_token & ig_user_id from env vars or saved JSON (supports never-expiring System User tokens)."""
    env_tok = os.environ.get("INSTAGRAM_ACCESS_TOKEN")
    env_uid = os.environ.get("INSTAGRAM_USER_ID")
    if env_tok and env_uid:
        return env_tok, env_uid

    creds_dir = DEFAULT_TOKEN_FILE.parent
    candidates = [token_file] if token_file else [
        creds_dir / "instagram_config.json",
        creds_dir / "instagram_token.json",
        Path(__file__).resolve().parent / "instagram_config.json",
    ]
    chosen = next((p for p in candidates if p and p.exists()), None)
    if not chosen:
        sys.exit(
            f"Missing Instagram credentials ({creds_dir / 'instagram_config.json'} or {DEFAULT_TOKEN_FILE}).\n"
            "Save your Meta System User token into credentials/instagram_config.json or run --exchange-token."
        )

    data = json.loads(chosen.read_text(encoding="utf-8"))
    access_token = data.get("access_token") or data.get("system_user_token") or data.get("token")
    ig_user_id = str(data.get("ig_user_id") or data.get("instagram_account_id") or data.get("instagram_user_id") or "")
    if not access_token or not ig_user_id:
        sys.exit(f"Found {chosen}, but expected access_token and ig_user_id/instagram_account_id fields.")

    # Auto-refresh only for 60-day user tokens that carry expires_at (System User tokens do not expire)
    expires_at = int(data.get("expires_at", 0) or 0)
    if expires_at > 0 and expires_at - int(time.time()) < 10 * 86400 and data.get("app_id") and data.get("app_secret"):
        print("Instagram token is within 10 days of expiry — refreshing for another 60 days...")
        data = exchange_and_save_token(
            short_token=access_token,
            app_id=data["app_id"],
            app_secret=data["app_secret"],
            ig_user_id=ig_user_id,
            token_file=chosen,
        )
        access_token = data["access_token"]

    return access_token, ig_user_id


def create_reel_container(
    ig_user_id: str,
    access_token: str,
    caption: str,
    video_path: Path | None,
    video_url: str | None,
    cover_url: str | None,
    thumb_offset_ms: int | None,
    share_to_feed: bool = True,
) -> str:
    params: dict = {
        "media_type": "REELS",
        "caption": caption[:2200],
        "share_to_feed": "true" if share_to_feed else "false",
        "access_token": access_token,
    }
    if cover_url:
        params["cover_url"] = cover_url
    elif thumb_offset_ms is not None:
        params["thumb_offset"] = str(thumb_offset_ms)

    if video_url:
        params["video_url"] = video_url
        resp = requests.post(f"{GRAPH_API}/{ig_user_id}/media", data=params, timeout=60)
        if not resp.ok:
            print(f"Meta container error ({resp.status_code}): {resp.text}")
            resp.raise_for_status()
        return resp.json()["id"]

    # Local MP4 via Meta's official Resumable Upload API
    assert video_path is not None
    params["upload_type"] = "resumable"
    init_resp = requests.post(f"{GRAPH_API}/{ig_user_id}/media", data=params, timeout=60)
    if not init_resp.ok:
        print(f"Meta init error ({init_resp.status_code}): {init_resp.text}")
        init_resp.raise_for_status()
    init_data = init_resp.json()
    container_id = init_data["id"]
    upload_uri = init_data["uri"]

    file_size = video_path.stat().st_size
    print(f"Uploading {video_path.name} ({file_size / (1024 * 1024):.2f} MB) via Meta Resumable Upload...")
    video_bytes = video_path.read_bytes()
    up_resp = requests.post(
        upload_uri,
        headers={
            "Authorization": f"OAuth {access_token}",
            "offset": "0",
            "file_size": str(file_size),
            "Content-Type": "application/octet-stream",
        },
        data=video_bytes,
        timeout=300,
    )
    if not up_resp.ok:
        print(f"Meta rupload error ({up_resp.status_code}): {up_resp.text}")
        up_resp.raise_for_status()
    print(f"Uploaded video bytes to container {container_id}: {up_resp.text}")
    return container_id


def wait_for_processing(container_id: str, access_token: str, timeout_s: int = 300):
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        r = requests.get(
            f"{GRAPH_API}/{container_id}",
            params={"fields": "status_code,status", "access_token": access_token},
            timeout=30,
        )
        r.raise_for_status()
        info = r.json()
        code = info.get("status_code")
        print(f"  Instagram processing status: {code}")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram container failed: {info}")
        time.sleep(5)
    raise TimeoutError(f"Timed out waiting for Instagram container {container_id}")


def publish_container(ig_user_id: str, container_id: str, access_token: str) -> str:
    resp = requests.post(
        f"{GRAPH_API}/{ig_user_id}/media_publish",
        data={"creation_id": container_id, "access_token": access_token},
        timeout=60,
    )
    resp.raise_for_status()
    media_id = resp.json()["id"]
    print(f"Published Instagram Reel! Media ID: {media_id}")
    return media_id


def main():
    parser = argparse.ArgumentParser(description="Publish a MovingData Reel to Instagram via Graph API.")
    parser.add_argument("--token-file", default=None, help="Optional path to instagram_config.json or instagram_token.json")

    # One-time OAuth token exchange flags
    parser.add_argument("--exchange-token", default=None, help="Short-lived Meta token to exchange for a 60-day token")
    parser.add_argument("--app-id", default=None, help="Meta App ID (for --exchange-token)")
    parser.add_argument("--app-secret", default=None, help="Meta App Secret (for --exchange-token)")
    parser.add_argument("--ig-user-id", default=None, help="Instagram Business/Creator Account ID")

    # Upload flags
    parser.add_argument("--spec", default=None, help="Episode JSON spec with instagram caption & hashtags")
    parser.add_argument("--video", default=None, help="Local MP4 file path (uses Meta Resumable Upload)")
    parser.add_argument("--video-url", default=None, help="Public HTTPS URL to MP4 (alternative to --video)")
    parser.add_argument("--cover-url", default=None, help="Public HTTPS URL to 1080x1920 JPEG cover thumbnail")
    parser.add_argument("--thumb-offset", type=int, default=1500, help="Fallback frame offset in ms if --cover-url omitted (default: 1500)")
    parser.add_argument("--dry-run", action="store_true", help="Validate metadata and file/URL without uploading")
    args = parser.parse_args()

    token_file = Path(args.token_file) if args.token_file else None

    if args.exchange_token:
        if not (args.app_id and args.app_secret and args.ig_user_id):
            sys.exit("--exchange-token requires --app-id, --app-secret, and --ig-user-id")
        exchange_and_save_token(args.exchange_token, args.app_id, args.app_secret, args.ig_user_id, token_file or DEFAULT_TOKEN_FILE)
        return

    if not args.spec or not (args.video or args.video_url):
        sys.exit("Provide --spec and either --video <local.mp4> or --video-url <https://...>")

    spec_path = Path(args.spec).resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    ig = spec.get("instagram", {})
    yt = spec.get("youtube", {})
    caption_body = ig.get("caption", yt.get("description", "")).strip()
    hashtags = " ".join(ig.get("hashtags", ["#Reels", "#DataVisualization", "#MovingData"]))
    caption = f"{caption_body}\n\n{hashtags}".strip()

    video_path = Path(args.video).resolve() if args.video else None
    if video_path and not video_path.exists():
        sys.exit(f"Video file not found: {video_path}")

    if args.dry_run:
        cover_info = args.cover_url if args.cover_url else f"thumb_offset={args.thumb_offset}ms"
        print("=== Instagram Reel Dry Run ===")
        print(f"  Spec:    {spec_path.name}")
        print(f"  Video:   {video_path or args.video_url}")
        print(f"  Cover:   {cover_info}")
        print(f"  Caption ({len(caption)} chars):\n{caption[:300]}...")
        return

    access_token, ig_user_id = load_or_refresh_token(token_file)

    container_id = create_reel_container(
        ig_user_id=ig_user_id,
        access_token=access_token,
        caption=caption,
        video_path=video_path,
        video_url=args.video_url,
        cover_url=args.cover_url,
        thumb_offset_ms=None if args.cover_url else args.thumb_offset,
    )
    wait_for_processing(container_id, access_token)
    publish_container(ig_user_id, container_id, access_token)


if __name__ == "__main__":
    main()
