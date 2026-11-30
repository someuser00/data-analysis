#!/usr/bin/env python3
"""
MovingData — Zero-Touch Daily Publisher (runs at 4:00 PM IST / 10:30 UTC via GitHub Actions)

Workflow:
  1. Reads `published_log.json` to see which episode slugs have already been uploaded.
  2. Picks the next unpublished spec in `episodes/*.json` (sorted alphabetically).
     - Optional: if the queue is empty and GEMINI_API_KEY is set, fetches the latest
       unpublished Our World in Data insight from https://ourworldindata.org/atom.xml
       and generates a new episode spec automatically.
  3. Renders the 1080x1920 MP4 + thumbnail + metadata via `render_short.py`.
  4. Uploads to YouTube via `upload_to_youtube.py` (using YOUTUBE_* secrets).
  5. Optionally uploads to Instagram Reels if INSTAGRAM_ACCESS_TOKEN & INSTAGRAM_USER_ID are set.
  6. Records the published episode in `published_log.json` so it is never duplicated.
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


def pick_next_queued_episode(published: dict) -> Path | None:
    for spec_path in sorted(EPISODES_DIR.glob("*.json")):
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        slug = spec.get("slug", spec_path.stem)
        if slug not in published:
            return spec_path
    return None


def auto_generate_from_owid_rss(published: dict) -> Path | None:
    """If queue is empty and GEMINI_API_KEY is set, generate a new episode from OWID's latest RSS feed."""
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


def run_cmd(cmd: list[str]):
    print(f"+ {' '.join(cmd)}")
    subprocess.run(cmd, cwd=str(ROOT), check=True)


def main():
    parser = argparse.ArgumentParser(description="Daily automated MovingData Short renderer & publisher.")
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    parser.add_argument("--dry-run", action="store_true", help="Render and validate without uploading")
    args = parser.parse_args()

    log = load_log()
    published = log.setdefault("published", {})

    spec_path = pick_next_queued_episode(published)
    if spec_path is None:
        spec_path = auto_generate_from_owid_rss(published)

    if spec_path is None:
        print("No unpublished episodes in episodes/ queue (and GEMINI_API_KEY not set). Nothing to publish today.")
        return

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = spec.get("slug", spec_path.stem)
    video_path = OUTPUT_DIR / f"{slug}.mp4"
    thumb_path = OUTPUT_DIR / f"{slug}_thumbnail.jpg"

    print(f"=== Daily MovingData Pipeline: {slug} ===")
    run_cmd([sys.executable, "render_short.py", "--spec", str(spec_path)])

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
    run_cmd(yt_cmd)

    # Optional Instagram Reels publish if credentials are configured
    if not args.dry_run and os.environ.get("INSTAGRAM_ACCESS_TOKEN") and os.environ.get("INSTAGRAM_USER_ID"):
        ig_cmd = [
            sys.executable,
            "upload_to_instagram.py",
            "--spec", str(spec_path),
            "--video", str(video_path),
        ]
        run_cmd(ig_cmd)

    if not args.dry_run:
        published[slug] = {
            "spec": str(spec_path.relative_to(ROOT)),
            "privacy": args.privacy,
            "published_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        }
        save_log(log)
        print(f"Updated {LOG_FILE} with {slug}.")


if __name__ == "__main__":
    main()
