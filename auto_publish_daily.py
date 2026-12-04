#!/usr/bin/env python3
"""
MovingData — Zero-Touch Daily Publisher (4:00 PM IST / 10:30 UTC via GitHub Actions)

Tracks YouTube, Instagram, and Facebook Page Reels publish status independently per episode
in `published_log.json` so a failure on one platform NEVER causes a duplicate upload on another.

For Instagram Reels, stages the MP4 + 1080x1920 cover thumbnail as assets on a rolling
`media-staging` GitHub Release (when GH_TOKEN + GITHUB_REPOSITORY are available) to provide
Meta's Graph API with fast, reliable public HTTPS `video_url` and `cover_url` links.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
EPISODES_DIR = ROOT / "episodes"
OUTPUT_DIR = ROOT / "output"
LOG_FILE = ROOT / "published_log.json"


def load_log() -> dict:
    if LOG_FILE.exists():
        return json.loads(LOG_FILE.read_text(encoding="utf-8"))
    return {"published": {}}


def save_log(data: dict):
    LOG_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _needs_publish(entry: dict | None, ig_enabled: bool, fb_enabled: bool) -> bool:
    if not entry:
        return True
    # Backward compat: old entries without explicit youtube/instagram booleans count as fully done
    if "youtube" not in entry and "instagram" not in entry:
        return False
    if not entry.get("youtube", False):
        return True
    if ig_enabled and not entry.get("instagram", False):
        return True
    # Only retry Facebook on entries that explicitly track `"facebook"` so pre-Facebook episodes (ep01-ep05) aren't re-queued
    if fb_enabled and "facebook" in entry and not entry.get("facebook", False):
        return True
    return False


def pick_next_queued_episode(published: dict, ig_enabled: bool, fb_enabled: bool) -> Path | None:
    for spec_path in sorted(EPISODES_DIR.glob("*.json")):
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        slug = spec.get("slug", spec_path.stem)
        if _needs_publish(published.get(slug), ig_enabled, fb_enabled):
            return spec_path
    return None


def auto_generate_from_owid_rss(published: dict) -> Path | None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None

    print("Episode queue empty — fetching Our World in Data Atom feed for a fresh topic...")
    resp = requests.get("https://ourworldindata.org/atom.xml", timeout=30)
    resp.raise_for_status()
    root = ET.fromstring(resp.text)
    ns = {"a": "http://www.w3.org/2005/Atom"}

    chosen = None
    for entry in root.findall("a:entry", ns)[:15]:
        title = (entry.findtext("a:title", default="", namespaces=ns) or "").strip()
        summary = (entry.findtext("a:summary", default="", namespaces=ns) or "").strip()
        link_el = entry.find("a:link", ns)
        url = link_el.attrib.get("href", "") if link_el is not None else ""
        slug_base = re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:36]
        slug = f"auto_{dt.date.today().strftime('%Y%m%d')}_{slug_base}"
        if title and summary and slug not in published:
            chosen = (slug, title, summary, url)
            break

    if not chosen:
        return None

    slug, title, summary, url = chosen
    template_example = (EPISODES_DIR / "ep01_ai_sentiment.json").read_text(encoding="utf-8")
    prompt = (
        "You are the producer of the MovingData YouTube Shorts channel. "
        "Using ONLY the verified facts in the Our World in Data summary below, "
        "return a valid JSON episode spec matching the EXACT schema of the example.\n"
        "Rules:\n"
        "- Return raw JSON only (no markdown fences).\n"
        f"- Set slug to '{slug}'.\n"
        "- Target 45-58 seconds narration total, voice 'en-US-AndrewNeural', voice_rate '+8%'.\n"
        "- Never use '<' or '>' in youtube.title or youtube.description.\n"
        "- Supported scene types: title, stacked_bars, dual_lines, donut_and_cards, recap_cta.\n\n"
        f"OWID TITLE: {title}\nOWID URL: {url}\nOWID SUMMARY:\n{summary}\n\n"
        f"EXAMPLE SCHEMA:\n{template_example}"
    )

    gen_resp = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}",
        json={
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json"},
        },
        timeout=60,
    )
    gen_resp.raise_for_status()
    raw_json = gen_resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    spec_data = json.loads(raw_json)
    spec_data["slug"] = slug

    out_spec = EPISODES_DIR / f"{slug}.json"
    out_spec.write_text(json.dumps(spec_data, indent=2) + "\n", encoding="utf-8")
    print(f"Auto-generated new episode spec: {out_spec}")
    return out_spec


def stage_assets_on_github_release(video_path: Path, thumb_path: Path) -> tuple[str | None, str | None]:
    """Upload MP4 + thumbnail to a rolling `media-staging` GitHub Release to get public HTTPS URLs for Instagram."""
    repo = os.environ.get("GITHUB_REPOSITORY")
    gh_token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not repo or not gh_token:
        return None, None

    tag = "media-staging"
    env = {**os.environ, "GH_TOKEN": gh_token}
    # Ensure release exists
    check = subprocess.run(["gh", "release", "view", tag, "--repo", repo], env=env, capture_output=True)
    if check.returncode != 0:
        subprocess.run(
            ["gh", "release", "create", tag, "--repo", repo, "--title", "Media Staging (Instagram Reels)", "--notes", "Automated public HTTPS staging for MovingData Reels & thumbnails."],
            env=env,
            check=True,
        )

    files = [str(video_path)]
    if thumb_path.exists():
        files.append(str(thumb_path))
    subprocess.run(["gh", "release", "upload", tag, *files, "--repo", repo, "--clobber"], env=env, check=True)

    video_url = f"https://github.com/{repo}/releases/download/{tag}/{video_path.name}"
    cover_url = f"https://github.com/{repo}/releases/download/{tag}/{thumb_path.name}" if thumb_path.exists() else None
    print(f"Staged public HTTPS URLs for Instagram:\n  video_url: {video_url}\n  cover_url: {cover_url}")
    return video_url, cover_url


def run_cmd(cmd: list[str]) -> str:
    print(f"+ {' '.join(cmd)}", flush=True)
    proc = subprocess.Popen(
        cmd,
        cwd=str(ROOT),
        env={**os.environ, "PYTHONUNBUFFERED": "1"},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    captured: list[str] = []
    assert proc.stdout is not None
    for line in proc.stdout:
        print(line, end="", flush=True)
        captured.append(line)
    rc = proc.wait()
    if rc != 0:
        raise subprocess.CalledProcessError(rc, cmd)
    return "".join(captured)


def main():
    parser = argparse.ArgumentParser(description="Daily automated MovingData Short renderer & publisher.")
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    parser.add_argument("--dry-run", action="store_true", help="Render and validate without uploading")
    parser.add_argument("--ignore-pause", action="store_true", help="Bypass pause_until_utc for a manual publish")
    args = parser.parse_args()

    ig_enabled = bool(os.environ.get("INSTAGRAM_ACCESS_TOKEN") and os.environ.get("INSTAGRAM_USER_ID"))
    fb_enabled = bool(os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN") and os.environ.get("FACEBOOK_PAGE_ID"))
    log = load_log()
    pause_until = log.get("pause_until_utc")
    if pause_until and not args.dry_run and not args.ignore_pause:
        now_utc = dt.datetime.now(dt.timezone.utc)
        resume_dt = dt.datetime.fromisoformat(pause_until)
        if now_utc < resume_dt:
            print(f"Publishing paused until {pause_until} (current UTC: {now_utc.isoformat()}). Skipping today's upload.")
            return
    published = log.setdefault("published", {})

    spec_path = pick_next_queued_episode(published, ig_enabled, fb_enabled)
    if spec_path is None:
        spec_path = auto_generate_from_owid_rss(published)

    if spec_path is None:
        print("No unpublished episodes in episodes/ queue (and GEMINI_API_KEY not set). Nothing to publish today.")
        return

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = spec.get("slug", spec_path.stem)
    video_path = OUTPUT_DIR / f"{slug}.mp4"
    thumb_path = OUTPUT_DIR / f"{slug}_thumbnail.jpg"
    entry = published.get(slug, {
        "spec": str(spec_path.relative_to(ROOT)),
        "privacy": args.privacy,
        "youtube": False,
        "instagram": False,
        "facebook": False,
    })
    entry["privacy"] = args.privacy

    print(
        f"=== Daily MovingData Pipeline: {slug} "
        f"(yt_done={entry.get('youtube')}, ig_done={entry.get('instagram')}, fb_done={entry.get('facebook')}) ==="
    )
    if spec.get("custom_script"):
        run_cmd([sys.executable, spec["custom_script"]])
        custom_out = ROOT / spec["custom_output"]
        if custom_out.resolve() != video_path.resolve():
            import shutil
            shutil.copy2(custom_out, video_path)
        import render_short
        render_short.render_thumbnail(spec, video_path)
        render_short.write_metadata_file(spec, video_path)
    else:
        run_cmd([sys.executable, "render_short.py", "--spec", str(spec_path)])

    # 1. YouTube Shorts upload (skipped if already uploaded)
    if not entry.get("youtube", False):
        yt_cmd = [
            sys.executable,
            "upload_to_youtube.py",
            "--spec", str(spec_path),
            "--video", str(video_path),
            "--thumbnail", str(thumb_path),
            "--privacy", args.privacy,
        ]
        if args.dry_run:
            yt_cmd.append("--dry-run")
        yt_out = run_cmd(yt_cmd)
        if not args.dry_run:
            entry["youtube"] = True
            m_yt = re.search(r"Uploaded!\s+Video ID:\s+([A-Za-z0-9_-]+)", yt_out)
            if m_yt:
                entry["youtube_id"] = m_yt.group(1)
            entry["published_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
            published[slug] = entry
            save_log(log)
            print(f"Recorded YouTube publish for {slug} in {LOG_FILE}.")
    else:
        print(f"Skipping YouTube — {slug} already published to YouTube.")

    # 2. Instagram Reels upload (uses public HTTPS GitHub Release URLs + custom cover thumbnail!)
    if not args.dry_run and ig_enabled and not entry.get("instagram", False):
        video_url, cover_url = stage_assets_on_github_release(video_path, thumb_path)
        ig_cmd = [sys.executable, "upload_to_instagram.py", "--spec", str(spec_path)]
        if video_url:
            ig_cmd += ["--video-url", video_url]
            if cover_url:
                ig_cmd += ["--cover-url", cover_url]
        else:
            ig_cmd += ["--video", str(video_path)]
        ig_out = run_cmd(ig_cmd)
        entry["instagram"] = True
        m_ig = re.search(r"Published Instagram Reel!\s+Media ID:\s+(\d+)", ig_out)
        if m_ig:
            entry["instagram_media_id"] = m_ig.group(1)
        entry["published_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        published[slug] = entry
        save_log(log)
        print(f"Recorded Instagram publish for {slug} in {LOG_FILE}.")
    elif entry.get("instagram", False):
        print(f"Skipping Instagram — {slug} already published to Instagram.")

    # 3. Facebook Page Reels upload (direct MP4 upload via rupload.facebook.com + custom cover thumbnail)
    if (args.dry_run or fb_enabled) and not entry.get("facebook", False):
        fb_cmd = [
            sys.executable,
            "upload_to_facebook.py",
            "--spec", str(spec_path),
            "--video", str(video_path),
            "--thumbnail", str(thumb_path),
        ]
        if args.dry_run:
            fb_cmd.append("--dry-run")
        fb_out = run_cmd(fb_cmd)
        if not args.dry_run:
            entry["facebook"] = True
            m_fb_vid = re.search(r"video_id=(\d+)", fb_out)
            if m_fb_vid:
                entry["facebook_video_id"] = m_fb_vid.group(1)
            m_fb_post = re.search(r"'post_id':\s*'(\d+)'", fb_out)
            if m_fb_post:
                entry["facebook_post_id"] = m_fb_post.group(1)
            entry["published_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
            published[slug] = entry
            save_log(log)
            print(f"Recorded Facebook Page Reel publish for {slug} in {LOG_FILE}.")
    elif entry.get("facebook", False):
        print(f"Skipping Facebook — {slug} already published to Facebook.")


if __name__ == "__main__":
    main()
