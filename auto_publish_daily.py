#!/usr/bin/env python3
"""
MovingData — Daily R&D Parallel Publisher (6:30 PM IST / 13:00 UTC)

Runs independent daily experimentation tracks (`1 video/day/platform`) while
keeping outlier cross-promotion effortless:
  - YouTube Shorts (`1/day`): publishes a YouTube-track episode
  - Instagram Reels (`1/day`): publishes a *different* Meta/IG-track episode
  - Facebook Page Reels (`1/day`): alternates each daily run between the
    YouTube video and the Instagram (Meta) video (`last_fb_source_track`)
  - Winner Cross-Promotion (`--promote <slug> --to <platforms>`): pushes a
    breakout episode from either track to the remaining platform(s) without
    re-uploading to platforms where it already ran

Tracks each platform independently in `published_log.json` (`assigned_platforms`,
`youtube`, `instagram`, `facebook`) so partial failures retry cleanly and never
leak an IG-only episode onto YouTube (or vice versa) on subsequent days.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parent
EPISODES_DIR = ROOT / "episodes"
OUTPUT_DIR = ROOT / "output"
LOG_FILE = ROOT / "published_log.json"
CREDS_DIR = ROOT / "credentials"

PLATFORMS = ("youtube", "instagram", "facebook")
PLATFORM_ALIASES = {
    "yt": "youtube",
    "youtube": "youtube",
    "ig": "instagram",
    "insta": "instagram",
    "instagram": "instagram",
    "meta": "instagram",
    "fb": "facebook",
    "facebook": "facebook",
}


def load_log() -> dict[str, Any]:
    if LOG_FILE.exists():
        return json.loads(LOG_FILE.read_text(encoding="utf-8"))
    return {"published": {}}


def save_log(data: dict[str, Any]):
    LOG_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def _normalize_platform(name: str) -> str:
    key = name.strip().lower()
    if key not in PLATFORM_ALIASES:
        raise ValueError(f"Unsupported platform/track: {name!r} (expected youtube, instagram/meta, or facebook)")
    return PLATFORM_ALIASES[key]


def _dedupe_platforms(items: list[str]) -> list[str]:
    out: list[str] = []
    for item in items:
        norm = _normalize_platform(item)
        if norm not in out:
            out.append(norm)
    return out


def _is_ig_enabled() -> bool:
    if os.environ.get("INSTAGRAM_ACCESS_TOKEN") and os.environ.get("INSTAGRAM_USER_ID"):
        return True
    return any(
        p.exists()
        for p in (
            CREDS_DIR / "instagram_config.json",
            CREDS_DIR / "instagram_token.json",
            ROOT / "instagram_config.json",
        )
    )


def _is_fb_enabled() -> bool:
    if os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN") and os.environ.get("FACEBOOK_PAGE_ID"):
        return True
    return any(
        p.exists()
        for p in (
            CREDS_DIR / "facebook_config.json",
            CREDS_DIR / "facebook_token.json",
            ROOT / "facebook_config.json",
        )
    )


def _platform_active(platform: str, ig_enabled: bool, fb_enabled: bool) -> bool:
    if platform == "youtube":
        return True
    if platform == "instagram":
        return ig_enabled
    if platform == "facebook":
        return fb_enabled
    return False


def _declared_platforms(spec: dict[str, Any]) -> list[str] | None:
    target_platforms = spec.get("target_platforms")
    if isinstance(target_platforms, list) and target_platforms:
        return _dedupe_platforms([str(x) for x in target_platforms])
    track = spec.get("track")
    if track:
        return [_normalize_platform(str(track))]
    return None


def _pending_platforms(
    spec: dict[str, Any],
    entry: dict[str, Any] | None,
    ig_enabled: bool,
    fb_enabled: bool,
) -> list[str]:
    if entry is None:
        return []

    if "assigned_platforms" not in entry:
        # Backward compat: legacy entries (`ep01`-`ep10`) without explicit `assigned_platforms`
        if "youtube" not in entry and "instagram" not in entry:
            pending: list[str] = []
        else:
            pending = []
            if not entry.get("youtube", False):
                pending.append("youtube")
            if ig_enabled and not entry.get("instagram", False):
                pending.append("instagram")
            if fb_enabled and "facebook" in entry and not entry.get("facebook", False):
                pending.append("facebook")

        # Declarative promotion on a legacy spec via `target_platforms`
        target_platforms = spec.get("target_platforms")
        if isinstance(target_platforms, list) and target_platforms:
            for p in _dedupe_platforms([str(x) for x in target_platforms]):
                if not entry.get(p, False) and _platform_active(p, ig_enabled, fb_enabled) and p not in pending:
                    pending.append(p)
        return pending

    assigned = _dedupe_platforms([str(x) for x in entry.get("assigned_platforms", [])])
    target_platforms = spec.get("target_platforms")
    if isinstance(target_platforms, list) and target_platforms:
        for p in _dedupe_platforms([str(x) for x in target_platforms]):
            if p not in assigned:
                assigned.append(p)

    return [
        p
        for p in assigned
        if not entry.get(p, False) and _platform_active(p, ig_enabled, fb_enabled)
    ]


def _needs_publish(
    entry: dict[str, Any] | None,
    ig_enabled: bool,
    fb_enabled: bool,
    spec: dict[str, Any] | None = None,
) -> bool:
    if not entry:
        return True
    return bool(_pending_platforms(spec or {}, entry, ig_enabled, fb_enabled))


def pick_next_queued_episode(published: dict[str, Any], ig_enabled: bool, fb_enabled: bool) -> Path | None:
    for spec_path in sorted(EPISODES_DIR.glob("*.json")):
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        slug = spec.get("slug", spec_path.stem)
        if _needs_publish(published.get(slug), ig_enabled, fb_enabled, spec=spec):
            return spec_path
    return None


def _resolve_spec_path(ref: str) -> Path:
    candidates = [
        Path(ref),
        ROOT / ref,
        EPISODES_DIR / ref,
        EPISODES_DIR / f"{ref}.json",
    ]
    for cand in candidates:
        if cand.is_file():
            return cand.resolve()

    if EPISODES_DIR.exists():
        for spec_path in sorted(EPISODES_DIR.glob("*.json")):
            try:
                data = json.loads(spec_path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if data.get("slug") == ref:
                return spec_path.resolve()

    sys.exit(f"Episode spec not found for {ref!r} (checked path and {EPISODES_DIR}).")


def auto_generate_from_owid_rss(
    published: dict[str, Any],
    exclude_slugs: set[str] | None = None,
    track: str | None = None,
) -> Path | None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None

    exclude_slugs = exclude_slugs or set()
    normalized_track = _normalize_platform(track) if track else None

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
        out_spec = EPISODES_DIR / f"{slug}.json"
        if title and summary and slug not in published and slug not in exclude_slugs and not out_spec.exists():
            chosen = (slug, title, summary, url)
            break

    if not chosen:
        return None

    slug, title, summary, url = chosen
    template_example = (EPISODES_DIR / "ep01_ai_sentiment.json").read_text(encoding="utf-8")
    prompt = (
        "You are the producer of the MovingData YouTube Shorts & Instagram Reels channel. "
        "Using ONLY the verified facts in the Our World in Data summary below, "
        "return a valid JSON episode spec matching the EXACT schema of the example.\n"
        "Rules:\n"
        "- Return raw JSON only (no markdown fences).\n"
        f"- Set slug to '{slug}'.\n"
        "- Target 35-48 seconds narration total, voice 'en-US-AndrewNeural', voice_rate '+0%'.\n"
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
    if normalized_track:
        spec_data["track"] = normalized_track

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
    check = subprocess.run(["gh", "release", "view", tag, "--repo", repo], env=env, capture_output=True)
    if check.returncode != 0:
        subprocess.run(
            [
                "gh",
                "release",
                "create",
                tag,
                "--repo",
                repo,
                "--title",
                "Media Staging (Instagram Reels)",
                "--notes",
                "Automated public HTTPS staging for MovingData Reels & thumbnails.",
            ],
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


def _build_candidate(
    spec_path: Path,
    published: dict[str, Any],
    ig_enabled: bool,
    fb_enabled: bool,
) -> dict[str, Any]:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = spec.get("slug", spec_path.stem)
    entry = published.get(slug)
    pending = _pending_platforms(spec, entry, ig_enabled, fb_enabled)
    return {
        "spec_path": spec_path,
        "slug": slug,
        "spec": spec,
        "entry": entry,
        "pending": pending,
    }


def _scan_candidates(
    published: dict[str, Any],
    ig_enabled: bool,
    fb_enabled: bool,
) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    if not EPISODES_DIR.exists():
        return candidates
    for spec_path in sorted(EPISODES_DIR.glob("*.json")):
        try:
            candidates.append(_build_candidate(spec_path, published, ig_enabled, fb_enabled))
        except Exception:
            continue
    return candidates


def select_parallel_plan(
    published: dict[str, Any],
    ig_enabled: bool,
    fb_enabled: bool,
    log: dict[str, Any],
    yt_spec_arg: str | None = None,
    ig_spec_arg: str | None = None,
    fb_source_arg: str = "auto",
) -> dict[str, Any]:
    """
    Pick today's parallel R&D assignments:
      - `youtube`: YouTube-track episode
      - `instagram`: distinct Instagram/Meta-track episode
      - `facebook`: alternates daily between `youtube` and `instagram` tracks
    """
    candidates = _scan_candidates(published, ig_enabled, fb_enabled)

    explicit_ig: dict[str, Any] | None = None
    if ig_spec_arg:
        explicit_ig = _build_candidate(_resolve_spec_path(ig_spec_arg), published, ig_enabled, fb_enabled)

    # 1. YouTube slot
    yt_choice: dict[str, Any] | None = None
    if yt_spec_arg:
        yt_choice = _build_candidate(_resolve_spec_path(yt_spec_arg), published, ig_enabled, fb_enabled)
    else:
        excl_for_yt = {explicit_ig["slug"]} if explicit_ig else set()
        yt_choice = next(
            (c for c in candidates if c["slug"] not in excl_for_yt and "youtube" in c["pending"]),
            None,
        )
        if yt_choice is None:
            yt_choice = next(
                (
                    c
                    for c in candidates
                    if c["slug"] not in excl_for_yt
                    and c["entry"] is None
                    and (dp := _declared_platforms(c["spec"])) is not None
                    and "youtube" in dp
                ),
                None,
            )
        if yt_choice is None:
            yt_choice = next(
                (
                    c
                    for c in candidates
                    if c["slug"] not in excl_for_yt
                    and c["entry"] is None
                    and _declared_platforms(c["spec"]) is None
                ),
                None,
            )
        if yt_choice is None:
            gen_path = auto_generate_from_owid_rss(published, exclude_slugs=excl_for_yt, track="youtube")
            if gen_path is not None:
                yt_choice = _build_candidate(gen_path, published, ig_enabled, fb_enabled)

    yt_slug = yt_choice["slug"] if yt_choice else None

    # 2. Instagram / Meta slot (must be distinct from YouTube slot)
    ig_choice: dict[str, Any] | None = None
    if ig_enabled:
        if explicit_ig is not None:
            if yt_slug and explicit_ig["slug"] == yt_slug:
                sys.exit(
                    f"--ig-spec ({explicit_ig['slug']}) cannot match --yt-spec in parallel mode. "
                    "Use --promote or --mode sync instead."
                )
            ig_choice = explicit_ig
        else:
            excl_for_ig = {yt_slug} if yt_slug else set()
            ig_choice = next(
                (c for c in candidates if c["slug"] not in excl_for_ig and "instagram" in c["pending"]),
                None,
            )
            if ig_choice is None:
                ig_choice = next(
                    (
                        c
                        for c in candidates
                        if c["slug"] not in excl_for_ig
                        and c["entry"] is None
                        and (dp := _declared_platforms(c["spec"])) is not None
                        and "instagram" in dp
                    ),
                    None,
                )
            if ig_choice is None:
                ig_choice = next(
                    (
                        c
                        for c in candidates
                        if c["slug"] not in excl_for_ig
                        and c["entry"] is None
                        and _declared_platforms(c["spec"]) is None
                    ),
                    None,
                )
            if ig_choice is None:
                gen_path = auto_generate_from_owid_rss(published, exclude_slugs=excl_for_ig, track="instagram")
                if gen_path is not None:
                    ig_choice = _build_candidate(gen_path, published, ig_enabled, fb_enabled)

    # 3. Facebook alternating slot
    fb_choice: dict[str, Any] | None = None
    fb_source_track: str | None = None
    if fb_enabled and fb_source_arg != "none":
        # Step A: crash recovery if any episode already has `facebook` pending
        ordered_for_recovery: list[dict[str, Any]] = []
        seen_slugs: set[str] = set()
        for c in [yt_choice, ig_choice, *candidates]:
            if c is not None and c["slug"] not in seen_slugs:
                seen_slugs.add(c["slug"])
                ordered_for_recovery.append(c)

        pending_fb = next((c for c in ordered_for_recovery if "facebook" in c["pending"]), None)
        if pending_fb is not None:
            fb_choice = pending_fb
            entry = pending_fb["entry"] or {}
            raw_src = entry.get("fb_source_track") or entry.get("track")
            if raw_src:
                fb_source_track = _normalize_platform(str(raw_src))
            elif yt_choice and pending_fb["slug"] == yt_choice["slug"]:
                fb_source_track = "youtube"
            elif ig_choice and pending_fb["slug"] == ig_choice["slug"]:
                fb_source_track = "instagram"
        else:
            # Step B: normal daily alternation (`youtube` <-> `instagram`)
            if fb_source_arg in ("youtube", "instagram", "meta"):
                preferred = _normalize_platform(fb_source_arg)
            else:
                last_fb = log.get("last_fb_source_track")
                if last_fb:
                    try:
                        last_fb = _normalize_platform(str(last_fb))
                    except ValueError:
                        last_fb = None
                preferred = "instagram" if last_fb == "youtube" else "youtube"

            other = "instagram" if preferred == "youtube" else "youtube"
            ordered = [
                (preferred, yt_choice if preferred == "youtube" else ig_choice),
                (other, ig_choice if preferred == "youtube" else yt_choice),
            ]
            for src_track, cand in ordered:
                if cand is not None and not (cand["entry"] or {}).get("facebook", False):
                    fb_choice = cand
                    fb_source_track = src_track
                    break

    return {
        "youtube": yt_choice,
        "instagram": ig_choice,
        "facebook": fb_choice,
        "fb_source_track": fb_source_track,
    }


def ensure_rendered(
    spec_path: Path,
    spec: dict[str, Any],
    slug: str,
    rendered_cache: dict[str, tuple[Path, Path]],
    reuse_existing: bool = False,
    force_render: bool = False,
) -> tuple[Path, Path]:
    if slug in rendered_cache:
        return rendered_cache[slug]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    video_path = OUTPUT_DIR / f"{slug}.mp4"
    thumb_path = OUTPUT_DIR / f"{slug}_thumbnail.jpg"

    if reuse_existing and not force_render and video_path.exists() and thumb_path.exists():
        print(f"Reusing existing rendered assets for {slug}: {video_path}")
        rendered_cache[slug] = (video_path, thumb_path)
        return video_path, thumb_path

    if spec.get("custom_script"):
        run_cmd([sys.executable, spec["custom_script"]])
        custom_out = ROOT / spec["custom_output"]
        if custom_out.resolve() != video_path.resolve():
            shutil.copy2(custom_out, video_path)
        import render_short

        render_short.render_thumbnail(spec, video_path)
        render_short.write_metadata_file(spec, video_path)
    else:
        run_cmd([sys.executable, "render_short.py", "--spec", str(spec_path)])

    rendered_cache[slug] = (video_path, thumb_path)
    return video_path, thumb_path


def _init_or_update_entry(
    published: dict[str, Any],
    spec_path: Path,
    spec: dict[str, Any],
    slug: str,
    privacy: str,
    planned_platforms: list[str],
    fb_source_track: str | None = None,
) -> dict[str, Any]:
    entry = published.get(
        slug,
        {
            "spec": str(spec_path.relative_to(ROOT)),
            "privacy": privacy,
            "youtube": False,
            "instagram": False,
            "facebook": False,
        },
    )
    entry["spec"] = str(spec_path.relative_to(ROOT))
    entry["privacy"] = privacy

    if "assigned_platforms" in entry:
        assigned = _dedupe_platforms([str(x) for x in entry.get("assigned_platforms", [])])
    else:
        assigned = [p for p in PLATFORMS if entry.get(p, False)]
    for p in planned_platforms:
        if p not in assigned:
            assigned.append(p)
    entry["assigned_platforms"] = assigned

    if spec.get("track"):
        entry["track"] = _normalize_platform(str(spec["track"]))
    elif "track" not in entry and planned_platforms:
        for p in planned_platforms:
            if p in ("youtube", "instagram"):
                entry["track"] = p
                break

    if fb_source_track:
        entry["fb_source_track"] = fb_source_track

    published[slug] = entry
    return entry


def publish_to_platform(
    platform: str,
    spec_path: Path,
    slug: str,
    video_path: Path,
    thumb_path: Path,
    privacy: str,
    dry_run: bool,
    log: dict[str, Any],
    entry: dict[str, Any] | None,
    fb_source_track: str | None = None,
    record_fb_alternation: bool = True,
):
    if entry and entry.get(platform, False):
        print(f"Skipping {platform} — {slug} already published to {platform}.")
        return

    now_iso = dt.datetime.now(dt.timezone.utc).isoformat()

    if platform == "youtube":
        yt_cmd = [
            sys.executable,
            "upload_to_youtube.py",
            "--spec",
            str(spec_path),
            "--video",
            str(video_path),
            "--thumbnail",
            str(thumb_path),
            "--privacy",
            privacy,
        ]
        if dry_run:
            yt_cmd.append("--dry-run")
        yt_out = run_cmd(yt_cmd)
        if not dry_run and entry is not None:
            entry["youtube"] = True
            m_yt = re.search(r"Uploaded!\s+Video ID:\s+([A-Za-z0-9_-]+)", yt_out)
            if m_yt:
                entry["youtube_id"] = m_yt.group(1)
            entry["youtube_published_at_utc"] = now_iso
            entry["published_at_utc"] = now_iso
            save_log(log)
            print(f"Recorded YouTube publish for {slug} in {LOG_FILE}.")
        return

    if platform == "instagram":
        ig_cmd = [sys.executable, "upload_to_instagram.py", "--spec", str(spec_path)]
        if dry_run:
            ig_cmd += ["--video", str(video_path), "--dry-run"]
        else:
            video_url, cover_url = stage_assets_on_github_release(video_path, thumb_path)
            if video_url:
                ig_cmd += ["--video-url", video_url]
                if cover_url:
                    ig_cmd += ["--cover-url", cover_url]
            else:
                ig_cmd += ["--video", str(video_path)]
        ig_out = run_cmd(ig_cmd)
        if not dry_run and entry is not None:
            entry["instagram"] = True
            m_ig = re.search(r"Published Instagram Reel!\s+Media ID:\s+(\d+)", ig_out)
            if m_ig:
                entry["instagram_media_id"] = m_ig.group(1)
            entry["instagram_published_at_utc"] = now_iso
            entry["published_at_utc"] = now_iso
            save_log(log)
            print(f"Recorded Instagram publish for {slug} in {LOG_FILE}.")
        return

    if platform == "facebook":
        fb_cmd = [
            sys.executable,
            "upload_to_facebook.py",
            "--spec",
            str(spec_path),
            "--video",
            str(video_path),
            "--thumbnail",
            str(thumb_path),
        ]
        if dry_run:
            fb_cmd.append("--dry-run")
        fb_out = run_cmd(fb_cmd)
        if not dry_run and entry is not None:
            entry["facebook"] = True
            m_fb_vid = re.search(r"video_id=(\d+)", fb_out)
            if m_fb_vid:
                entry["facebook_video_id"] = m_fb_vid.group(1)
            m_fb_post = re.search(r"'post_id':\s*'(\d+)'", fb_out)
            if m_fb_post:
                entry["facebook_post_id"] = m_fb_post.group(1)
            entry["facebook_published_at_utc"] = now_iso
            entry["published_at_utc"] = now_iso
            if record_fb_alternation and fb_source_track in ("youtube", "instagram"):
                log["last_fb_source_track"] = fb_source_track
            save_log(log)
            print(f"Recorded Facebook Page Reel publish for {slug} in {LOG_FILE}.")
        return


def run_promote(
    args: argparse.Namespace,
    log: dict[str, Any],
    published: dict[str, Any],
    ig_configured: bool,
    fb_configured: bool,
):
    spec_path = _resolve_spec_path(args.promote)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = spec.get("slug", spec_path.stem)
    entry = published.get(slug)

    if args.to.strip().lower() == "all":
        requested = list(PLATFORMS)
    else:
        raw_parts = [p.strip() for p in args.to.split(",") if p.strip()]
        if not raw_parts:
            sys.exit("--to must specify at least one platform (youtube, instagram, facebook, or all).")
        requested = _dedupe_platforms(raw_parts)

    existing_entry = entry or {}
    targets = [p for p in requested if not existing_entry.get(p, False)]
    if not targets:
        print(f"Nothing to promote — {slug} is already published on: {', '.join(requested)}")
        return

    if not args.dry_run:
        if "instagram" in targets and not ig_configured:
            sys.exit("Cannot promote to instagram: Instagram credentials are not configured.")
        if "facebook" in targets and not fb_configured:
            sys.exit("Cannot promote to facebook: Facebook Page credentials are not configured.")

    print(f"=== MovingData Winner Cross-Promotion: {slug} -> {', '.join(targets)} ===")

    if not args.dry_run:
        entry = _init_or_update_entry(
            published=published,
            spec_path=spec_path,
            spec=spec,
            slug=slug,
            privacy=args.privacy,
            planned_platforms=targets,
        )
        promoted_to = _dedupe_platforms([str(x) for x in entry.get("promoted_to", [])] + targets)
        entry["promoted_to"] = promoted_to
        entry["promoted_at_utc"] = dt.datetime.now(dt.timezone.utc).isoformat()
        save_log(log)

    rendered_cache: dict[str, tuple[Path, Path]] = {}
    video_path, thumb_path = ensure_rendered(
        spec_path=spec_path,
        spec=spec,
        slug=slug,
        rendered_cache=rendered_cache,
        reuse_existing=True,
        force_render=args.force_render,
    )

    for platform in targets:
        publish_to_platform(
            platform=platform,
            spec_path=spec_path,
            slug=slug,
            video_path=video_path,
            thumb_path=thumb_path,
            privacy=args.privacy,
            dry_run=args.dry_run,
            log=log,
            entry=entry,
            record_fb_alternation=False,
        )


def run_sync_mode(
    args: argparse.Namespace,
    log: dict[str, Any],
    published: dict[str, Any],
    ig_enabled: bool,
    fb_enabled: bool,
):
    spec_path = (
        _resolve_spec_path(args.yt_spec)
        if args.yt_spec
        else pick_next_queued_episode(published, ig_enabled, fb_enabled)
    )
    if spec_path is None:
        spec_path = auto_generate_from_owid_rss(published)

    if spec_path is None:
        print("No unpublished episodes in episodes/ queue (and GEMINI_API_KEY not set). Nothing to publish today.")
        return

    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = spec.get("slug", spec_path.stem)
    planned = ["youtube"]
    if ig_enabled:
        planned.append("instagram")
    if fb_enabled:
        planned.append("facebook")

    entry = published.get(slug)
    if not args.dry_run:
        entry = _init_or_update_entry(
            published=published,
            spec_path=spec_path,
            spec=spec,
            slug=slug,
            privacy=args.privacy,
            planned_platforms=planned,
        )
        save_log(log)

    print(
        f"=== Sync MovingData Pipeline: {slug} "
        f"(yt_done={(entry or {}).get('youtube')}, ig_done={(entry or {}).get('instagram')}, fb_done={(entry or {}).get('facebook')}) ==="
    )

    rendered_cache: dict[str, tuple[Path, Path]] = {}
    video_path, thumb_path = ensure_rendered(
        spec_path=spec_path,
        spec=spec,
        slug=slug,
        rendered_cache=rendered_cache,
        reuse_existing=False,
        force_render=args.force_render,
    )

    for platform in planned:
        publish_to_platform(
            platform=platform,
            spec_path=spec_path,
            slug=slug,
            video_path=video_path,
            thumb_path=thumb_path,
            privacy=args.privacy,
            dry_run=args.dry_run,
            log=log,
            entry=entry,
            record_fb_alternation=False,
        )


def run_parallel_mode(
    args: argparse.Namespace,
    log: dict[str, Any],
    published: dict[str, Any],
    ig_enabled: bool,
    fb_enabled: bool,
):
    plan = select_parallel_plan(
        published=published,
        ig_enabled=ig_enabled,
        fb_enabled=fb_enabled,
        log=log,
        yt_spec_arg=args.yt_spec,
        ig_spec_arg=args.ig_spec,
        fb_source_arg=args.fb_source,
    )

    yt_c = plan["youtube"]
    ig_c = plan["instagram"]
    fb_c = plan["facebook"]
    fb_src = plan["fb_source_track"]

    if not any((yt_c, ig_c, fb_c)):
        print("No unpublished episodes in episodes/ queue for YouTube, Instagram, or Facebook. Nothing to publish today.")
        return

    print("=== Daily MovingData Parallel R&D Plan ===")
    print(f"  YouTube:   {yt_c['slug'] if yt_c else 'None'}")
    print(f"  Instagram: {ig_c['slug'] if ig_c else ('None' if ig_enabled else 'Disabled (no creds)')}")
    if fb_enabled:
        src_note = f" (source track: {fb_src})" if fb_c and fb_src else ""
        print(f"  Facebook:  {fb_c['slug'] if fb_c else 'None'}{src_note}")
    else:
        print("  Facebook:  Disabled (no creds)")

    # Group planned platforms per unique episode slug (preserving YT -> IG -> FB order)
    by_slug_order: list[str] = []
    by_slug_cand: dict[str, dict[str, Any]] = {}
    by_slug_platforms: dict[str, list[str]] = {}
    for platform, cand in (("youtube", yt_c), ("instagram", ig_c), ("facebook", fb_c)):
        if cand is None:
            continue
        s = cand["slug"]
        if s not in by_slug_cand:
            by_slug_order.append(s)
            by_slug_cand[s] = cand
            by_slug_platforms[s] = []
        by_slug_platforms[s].append(platform)

    rendered_cache: dict[str, tuple[Path, Path]] = {}
    for slug in by_slug_order:
        cand = by_slug_cand[slug]
        spec_path = cand["spec_path"]
        spec = cand["spec"]
        planned_platforms = by_slug_platforms[slug]
        entry = cand["entry"]

        if not args.dry_run:
            entry = _init_or_update_entry(
                published=published,
                spec_path=spec_path,
                spec=spec,
                slug=slug,
                privacy=args.privacy,
                planned_platforms=planned_platforms,
                fb_source_track=fb_src if "facebook" in planned_platforms else None,
            )
            save_log(log)

        video_path, thumb_path = ensure_rendered(
            spec_path=spec_path,
            spec=spec,
            slug=slug,
            rendered_cache=rendered_cache,
            reuse_existing=False,
            force_render=args.force_render,
        )

        for platform in planned_platforms:
            publish_to_platform(
                platform=platform,
                spec_path=spec_path,
                slug=slug,
                video_path=video_path,
                thumb_path=thumb_path,
                privacy=args.privacy,
                dry_run=args.dry_run,
                log=log,
                entry=entry,
                fb_source_track=fb_src if platform == "facebook" else None,
                record_fb_alternation=(platform == "facebook"),
            )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Daily automated MovingData Short/Reel parallel R&D renderer & publisher."
    )
    parser.add_argument("--privacy", choices=["private", "unlisted", "public"], default="private")
    parser.add_argument("--dry-run", action="store_true", help="Render and validate without uploading")
    parser.add_argument("--ignore-pause", action="store_true", help="Bypass pause_until_utc for a manual publish")
    parser.add_argument(
        "--mode",
        choices=["parallel", "sync"],
        default="parallel",
        help="Publishing mode: parallel (1/day YT + different 1/day IG + alternating FB) or sync (1 episode across all)",
    )
    parser.add_argument("--yt-spec", default=None, help="Explicit episode spec path/slug for today's YouTube slot")
    parser.add_argument(
        "--ig-spec",
        "--meta-spec",
        dest="ig_spec",
        default=None,
        help="Explicit episode spec path/slug for today's Instagram (Meta) slot",
    )
    parser.add_argument(
        "--fb-source",
        choices=["auto", "youtube", "instagram", "meta", "none"],
        default="auto",
        help="Source track for today's Facebook Page Reel (default: auto alternates youtube <-> instagram)",
    )
    parser.add_argument(
        "--promote",
        default=None,
        help="Winner episode slug or spec path to cross-promote to other platform(s)",
    )
    parser.add_argument(
        "--to",
        default="all",
        help="Comma-separated target platforms for --promote (youtube, instagram/meta, facebook, or all)",
    )
    parser.add_argument(
        "--force-render",
        action="store_true",
        help="Re-render MP4 and thumbnail even if outputs already exist",
    )
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    ig_configured = _is_ig_enabled()
    fb_configured = _is_fb_enabled()
    ig_enabled = ig_configured or args.dry_run or bool(args.ig_spec)
    fb_enabled = fb_configured or args.dry_run

    log = load_log()
    pause_until = log.get("pause_until_utc")
    if pause_until and not args.dry_run and not args.ignore_pause:
        now_utc = dt.datetime.now(dt.timezone.utc)
        resume_dt = dt.datetime.fromisoformat(pause_until)
        if now_utc < resume_dt:
            print(f"Publishing paused until {pause_until} (current UTC: {now_utc.isoformat()}). Skipping today's upload.")
            return

    published = log.setdefault("published", {})

    if args.promote:
        run_promote(args, log, published, ig_configured=ig_configured, fb_configured=fb_configured)
    elif args.mode == "sync":
        run_sync_mode(args, log, published, ig_enabled=ig_enabled, fb_enabled=fb_enabled)
    else:
        run_parallel_mode(args, log, published, ig_enabled=ig_enabled, fb_enabled=fb_enabled)


if __name__ == "__main__":
    main()
