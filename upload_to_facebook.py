#!/usr/bin/env python3
"""
MovingData — Facebook Page Reels Uploader (Official Meta Graph API v21.0)

Publishes a vertical 1080x1920 MP4 directly to a Facebook Page as a Reel via Meta's
3-phase `/video_reels` flow:
  1. Initialize upload session (`POST /{page_id}/video_reels` with `upload_phase=start`)
  2. Upload MP4 to `rupload.facebook.com` (`Authorization: OAuth <PAGE_TOKEN>`, local bytes or `file_url`)
  3. Finish & publish (`POST /{page_id}/video_reels` with `upload_phase=finish`, `video_state=PUBLISHED`)
  4. Optional best-effort custom 9:16 thumbnail (`POST /{video_id}/thumbnails`)

Authentication:
  - Headless CI/CD (GitHub Actions): env vars `FACEBOOK_PAGE_ACCESS_TOKEN` and `FACEBOOK_PAGE_ID`
  - Local config fallback: `credentials/facebook_config.json` or `credentials/facebook_token.json`
  - Automatically derives a Page Access Token via `GET /{page_id}?fields=access_token` if the provided
    token is a User or System User token with `pages_manage_posts` permission.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import requests

GRAPH_API = "https://graph.facebook.com/v21.0"
RUPLOAD_API = "https://rupload.facebook.com/video-upload/v21.0"
DEFAULT_TOKEN_FILE = Path(__file__).resolve().parent / "credentials" / "facebook_config.json"


def resolve_page_access_token(page_id: str, token: str) -> str:
    """Ensure we hold a Page Access Token (derives it automatically if given a User/System token)."""
    try:
        resp = requests.get(
            f"{GRAPH_API}/{page_id}",
            params={"fields": "access_token,name", "access_token": token},
            timeout=30,
        )
        if resp.ok:
            data = resp.json()
            page_name = data.get("name")
            if page_name:
                print(f"Authenticated Facebook Page: {page_name} ({page_id})")
            if data.get("access_token"):
                return data["access_token"]
    except requests.RequestException:
        pass
    return token


def load_facebook_credentials(token_file: Path | None) -> tuple[str, str]:
    """Load Facebook Page Access Token and Page ID from env vars or credentials JSON."""
    env_tok = os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN")
    env_pid = os.environ.get("FACEBOOK_PAGE_ID")
    if env_tok and env_pid:
        return resolve_page_access_token(env_pid.strip(), env_tok.strip()), env_pid.strip()

    creds_dir = DEFAULT_TOKEN_FILE.parent
    candidates = [token_file] if token_file else [
        creds_dir / "facebook_config.json",
        creds_dir / "facebook_token.json",
        Path(__file__).resolve().parent / "facebook_config.json",
    ]
    chosen = next((p for p in candidates if p and p.exists()), None)
    if not chosen:
        sys.exit(
            "Missing Facebook Page credentials.\n"
            "Set FACEBOOK_PAGE_ACCESS_TOKEN and FACEBOOK_PAGE_ID env vars, or create credentials/facebook_config.json."
        )

    data = json.loads(chosen.read_text(encoding="utf-8"))
    raw_token = (
        data.get("page_access_token")
        or data.get("access_token")
        or data.get("system_user_token")
        or data.get("token")
    )
    page_id = str(data.get("page_id") or data.get("facebook_page_id") or "").strip()
    if not raw_token or not page_id:
        sys.exit(f"Found {chosen}, but expected page_access_token/access_token and page_id fields.")

    return resolve_page_access_token(page_id, raw_token.strip()), page_id


def start_reel_session(page_id: str, page_token: str) -> tuple[str, str]:
    """Step 1: Initialize a Facebook Reel upload session."""
    resp = requests.post(
        f"{GRAPH_API}/{page_id}/video_reels",
        data={"upload_phase": "start", "access_token": page_token},
        timeout=60,
    )
    if not resp.ok:
        print(f"Facebook Reel init error ({resp.status_code}): {resp.text}")
        resp.raise_for_status()
    data = resp.json()
    video_id = data["video_id"]
    upload_url = data.get("upload_url") or f"{RUPLOAD_API}/{video_id}"
    print(f"Initialized Facebook Reel session: video_id={video_id}")
    return video_id, upload_url


def upload_reel_media(
    upload_url: str,
    page_token: str,
    video_path: Path | None,
    video_url: str | None,
):
    """Step 2: Upload MP4 to rupload.facebook.com (requires `Authorization: OAuth <token>`)."""
    if video_path is not None:
        file_size = video_path.stat().st_size
        print(f"Uploading {video_path.name} ({file_size / (1024 * 1024):.2f} MB) to Facebook rupload...")
        up_resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {page_token}",
                "offset": "0",
                "file_size": str(file_size),
                "Content-Type": "application/octet-stream",
            },
            data=video_path.read_bytes(),
            timeout=300,
        )
    else:
        assert video_url is not None
        print(f"Uploading hosted MP4 URL to Facebook rupload: {video_url}")
        up_resp = requests.post(
            upload_url,
            headers={
                "Authorization": f"OAuth {page_token}",
                "file_url": video_url,
            },
            timeout=180,
        )

    if not up_resp.ok:
        print(f"Facebook rupload error ({up_resp.status_code}): {up_resp.text}")
        up_resp.raise_for_status()
    print(f"Facebook rupload complete: {up_resp.text}")


def wait_for_upload_complete(video_id: str, page_token: str, timeout_s: int = 120):
    """Verify `uploading_phase` finished before calling `upload_phase=finish`."""
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        r = requests.get(
            f"{GRAPH_API}/{video_id}",
            params={"fields": "status", "access_token": page_token},
            timeout=30,
        )
        if not r.ok:
            return
        status_obj = r.json().get("status", {})
        up_phase = status_obj.get("uploading_phase", {})
        up_status = up_phase.get("status")
        proc_error = status_obj.get("processing_phase", {}).get("error")
        if proc_error:
            raise RuntimeError(f"Facebook Reel processing error: {proc_error}")
        if up_status in ("complete", None):
            return
        if up_status == "error":
            raise RuntimeError(f"Facebook Reel upload phase failed: {status_obj}")
        print(f"  Facebook uploading_phase status: {up_status}...")
        time.sleep(4)


def finish_and_publish_reel(
    page_id: str,
    video_id: str,
    page_token: str,
    title: str,
    description: str,
    video_state: str = "PUBLISHED",
    schedule_unix: int | None = None,
) -> dict:
    """Step 3: Finalize and publish (or schedule) the Facebook Page Reel."""
    params: dict[str, str] = {
        "upload_phase": "finish",
        "video_id": video_id,
        "video_state": "SCHEDULED" if schedule_unix else video_state,
        "description": description[:2200],
        "access_token": page_token,
    }
    if title:
        params["title"] = title[:255]
    if schedule_unix:
        params["scheduled_publish_time"] = str(schedule_unix)

    resp = requests.post(f"{GRAPH_API}/{page_id}/video_reels", data=params, timeout=60)
    if not resp.ok:
        print(f"Facebook Reel finish error ({resp.status_code}): {resp.text}")
        resp.raise_for_status()
    result = resp.json()
    print(f"Published Facebook Page Reel! video_id={video_id} response={result}")
    return result


def upload_custom_thumbnail(video_id: str, page_token: str, thumbnail_path: Path):
    """Best-effort custom 1080x1920 thumbnail attach via `/{video_id}/thumbnails`."""
    for attempt in range(3):
        try:
            with thumbnail_path.open("rb") as fh:
                resp = requests.post(
                    f"{GRAPH_API}/{video_id}/thumbnails",
                    data={"access_token": page_token, "is_preferred": "true"},
                    files={"source": (thumbnail_path.name, fh, "image/jpeg")},
                    timeout=60,
                )
            if resp.ok:
                print(f"Attached custom Facebook Reel thumbnail: {thumbnail_path.name}")
                return
            if resp.status_code == 503 and attempt < 2:
                time.sleep(5)
                continue
            print(f"Warning: Facebook custom thumbnail skipped ({resp.status_code}): {resp.text}")
            return
        except requests.RequestException as exc:
            print(f"Warning: Facebook custom thumbnail request failed (Reel still published): {exc}")
            return


def build_facebook_metadata(spec: dict) -> tuple[str, str]:
    """Extract clean Reel title and caption+hashtags from an episode JSON spec."""
    fb = spec.get("facebook", {})
    ig = spec.get("instagram", {})
    yt = spec.get("youtube", {})

    raw_title = fb.get("title") or yt.get("title", "")
    clean_title = re.sub(r"\s*#shorts\b", "", raw_title, flags=re.IGNORECASE).strip()

    caption_body = (
        fb.get("caption")
        or fb.get("description")
        or ig.get("caption")
        or yt.get("description", "")
    ).strip()

    default_tags = ig.get("hashtags") or ["#Reels", "#DataVisualization", "#MovingData"]
    hashtags_list = fb.get("hashtags", default_tags)
    cleaned_tags = [
        ("#Reels" if t.lower() == "#shorts" else t)
        for t in hashtags_list
    ]
    hashtags = " ".join(dict.fromkeys(cleaned_tags))
    description = f"{caption_body}\n\n{hashtags}".strip() if hashtags else caption_body
    return clean_title, description


def main():
    parser = argparse.ArgumentParser(description="Publish a MovingData Reel to a Facebook Page via Graph API.")
    parser.add_argument("--token-file", default=None, help="Optional path to facebook_config.json")
    parser.add_argument("--spec", required=True, help="Episode JSON spec with caption & hashtags")
    parser.add_argument("--video", default=None, help="Local MP4 file path (recommended)")
    parser.add_argument("--video-url", default=None, help="Public HTTPS URL to MP4 (alternative to --video)")
    parser.add_argument("--thumbnail", default=None, help="Optional local 1080x1920 JPEG cover thumbnail")
    parser.add_argument(
        "--video-state",
        choices=["PUBLISHED", "DRAFT", "SCHEDULED"],
        default="PUBLISHED",
        help="Facebook Reel publish state (default: PUBLISHED)",
    )
    parser.add_argument(
        "--schedule-unix",
        type=int,
        default=None,
        help="Optional Unix timestamp (10 min to 29 days in the future) to schedule the Reel",
    )
    parser.add_argument("--dry-run", action="store_true", help="Validate metadata and file without uploading")
    args = parser.parse_args()

    if not (args.video or args.video_url):
        sys.exit("Provide either --video <local.mp4> or --video-url <https://...>")

    spec_path = Path(args.spec).resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    title, description = build_facebook_metadata(spec)

    video_path = Path(args.video).resolve() if args.video else None
    if video_path and not video_path.exists():
        sys.exit(f"Video file not found: {video_path}")

    thumb_path = Path(args.thumbnail).resolve() if args.thumbnail else None

    if args.dry_run:
        print("=== Facebook Page Reel Dry Run ===")
        print(f"  Spec:      {spec_path.name}")
        print(f"  Video:     {video_path or args.video_url}")
        print(f"  Thumbnail: {thumb_path if (thumb_path and thumb_path.exists()) else 'None'}")
        print(f"  Title:     {title}")
        print(f"  State:     {'SCHEDULED' if args.schedule_unix else args.video_state}")
        print(f"  Caption ({len(description)} chars):\n{description[:300]}...")
        return

    token_file = Path(args.token_file) if args.token_file else None
    page_token, page_id = load_facebook_credentials(token_file)

    video_id, upload_url = start_reel_session(page_id, page_token)
    upload_reel_media(upload_url, page_token, video_path=video_path, video_url=args.video_url)
    wait_for_upload_complete(video_id, page_token)
    finish_and_publish_reel(
        page_id=page_id,
        video_id=video_id,
        page_token=page_token,
        title=title,
        description=description,
        video_state=args.video_state,
        schedule_unix=args.schedule_unix,
    )
    if thumb_path and thumb_path.exists():
        upload_custom_thumbnail(video_id, page_token, thumb_path)


if __name__ == "__main__":
    main()
