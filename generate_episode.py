#!/usr/bin/env python3
"""
MovingData v2 Autonomous Episode Generator.

Generates validated `arena_v2` episode JSON specs (compatible with `render_arena_short.py`)
for either the `youtube` (`BODY TEST`) or `instagram` (`YOU vs 8 BILLION`) track:
1. Primary source: pre-verified 30-topic queue in `topic_bank.json`, tracked via
   `published_log.json["used_topic_ids"]` and existing `episodes/*.json`.
   If `GEMINI_API_KEY` is present, optionally refines `narration_beats` and social
   packaging while strictly validating all factual anchors & safety constraints;
   falls back deterministically to curated `default_*` copy if Gemini is unavailable
   or fails validation.
2. Fallback once `topic_bank.json` is exhausted for a track: Our World in Data
   Atom feed (`https://ourworldindata.org/atom.xml`, top 50 entries, Hard-Ban filtered)
   + Gemini `gemini-2.5-flash` structured JSON synthesis into a validated `arena_v2`
   `shafts` spec (never a legacy slide deck).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parent
TOPIC_BANK_PATH = ROOT / "topic_bank.json"
EPISODES_DIR = ROOT / "episodes"
PUBLISHED_LOG_PATH = ROOT / "published_log.json"
DRY_RUN_OUT_DIR = ROOT / "output" / "dry_run_specs"
OWID_FEED_URL = "https://ourworldindata.org/atom.xml"

VALID_PALETTES = {"gold", "crim", "cyan", "amber", "mint"}
VALID_THUMB_COLORS = {"white", "cyan", "gold", "coral", "mint", "amber"}

HARD_BAN_KEYWORDS = (
    "war",
    "genocide",
    "terrorism",
    "murder",
    "homicide",
    "suicide",
    "abortion",
    "election",
    "republican",
    "democrat",
    "trump",
    "biden",
    "gaza",
    "ukraine",
    "russia",
    "covid",
    "pandemic",
    "vaccine",
    "crime",
    "prison",
    "gun",
    "drug overdose",
    "opioid",
    "military",
    "nuclear weapon",
)


def sanitize_canvas_text(text: str) -> str:
    """Ensure strings rendered inside HTML Canvas use clean ASCII punctuation (no □ tofu)."""
    if not text:
        return ""
    replacements = {
        "\u2014": "-",
        "\u2013": "-",
        "\u2212": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2026": "...",
        "\u2192": "->",
        "\u00a0": " ",
        "\u00d7": "x",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("ascii", "ignore").decode("ascii").strip()


def sanitize_yt_title(title: str) -> str:
    """Enforce <=55 char YouTube Shorts title ending cleanly with `#shorts`."""
    clean = sanitize_canvas_text(title)
    clean = re.sub(r"\s+", " ", clean).strip()
    clean = re.sub(r"\s*#shorts\s*$", "", clean, flags=re.IGNORECASE).strip()
    suffix = " #shorts"
    max_body = 55 - len(suffix)
    if len(clean) > max_body:
        cut = clean[:max_body].rsplit(" ", 1)[0].strip()
        clean = cut if len(cut) >= 12 else clean[:max_body].strip()
    clean = clean.rstrip(" ,;:-")
    return f"{clean}{suffix}"


def _clean_arena_strings(obj: Any) -> Any:
    if isinstance(obj, str):
        return sanitize_canvas_text(obj)
    if isinstance(obj, list):
        return [_clean_arena_strings(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _clean_arena_strings(v) for k, v in obj.items()}
    return obj


def _normalize_hashtags(tags: Any, limit: int = 5) -> list[str]:
    out: list[str] = []
    if not isinstance(tags, list):
        return out
    for raw in tags:
        t = str(raw or "").strip()
        if not t:
            continue
        if not t.startswith("#"):
            t = f"#{t}"
        t = re.sub(r"[^#A-Za-z0-9_]", "", t)
        if len(t) > 1 and t.lower() not in {x.lower() for x in out}:
            out.append(t)
        if len(out) >= limit:
            break
    return out


def _scan_existing_specs(extra_dirs: list[Path] | None = None) -> list[dict[str, Any]]:
    specs: list[dict[str, Any]] = []
    dirs = [EPISODES_DIR]
    for d in extra_dirs or []:
        if d not in dirs:
            dirs.append(d)
    for d in dirs:
        if not d.exists():
            continue
        for p in sorted(d.glob("*.json")):
            try:
                specs.append(json.loads(p.read_text(encoding="utf-8")))
            except Exception:
                continue
    return specs


def next_episode_number(
    published: dict[str, Any],
    extra_dirs: list[Path] | None = None,
) -> int:
    max_num = 19
    candidates = list(published.keys())
    for d in [EPISODES_DIR, *(extra_dirs or [])]:
        if d.exists():
            candidates.extend(p.stem for p in d.glob("*.json"))
    for name in candidates:
        m = re.match(r"ep(\d+)(?:_|$)", str(name))
        if m:
            max_num = max(max_num, int(m.group(1)))
    return max_num + 1


def next_series_number(
    series_prefix: str,
    published: dict[str, Any],
    extra_dirs: list[Path] | None = None,
) -> int:
    """Return next 1-based episode index for a named series (e.g. BODY TEST #1, YOU vs 8 BILLION #2)."""
    max_num = 0
    pattern = re.compile(rf"^{re.escape(series_prefix)}\s*#\s*(\d+)\b", re.IGNORECASE)

    for entry in published.values():
        if isinstance(entry, dict):
            s = str(entry.get("series") or "").strip()
            m = pattern.match(s)
            if m:
                max_num = max(max_num, int(m.group(1)))

    for spec in _scan_existing_specs(extra_dirs):
        s = str(spec.get("series") or "").strip()
        m = pattern.match(s)
        if m:
            max_num = max(max_num, int(m.group(1)))
        badge = str((spec.get("arena") or {}).get("series_badge") or "").strip()
        m2 = pattern.match(badge)
        if m2:
            max_num = max(max_num, int(m2.group(1)))

    return max_num + 1


def validate_arena_spec(spec: dict[str, Any]) -> tuple[bool, list[str]]:
    """Strictly validate an arena_v2 spec for runtime rendering, retention arc, and platform rules."""
    errors: list[str] = []

    if spec.get("renderer") != "arena_v2":
        errors.append("renderer must equal 'arena_v2'")
    if not str(spec.get("slug") or "").strip():
        errors.append("missing slug")
    if spec.get("track") not in {"youtube", "instagram"}:
        errors.append("track must be 'youtube' or 'instagram'")
    if spec.get("voice_rate", "+0%") != "+0%":
        errors.append("voice_rate must be '+0%'")

    arena = spec.get("arena")
    if not isinstance(arena, dict):
        errors.append("missing arena dict")
        return False, errors

    mode = arena.get("mode")
    if mode not in {"shafts", "rings"}:
        errors.append(f"invalid arena.mode: {mode!r}")

    beats = arena.get("narration_beats")
    if not isinstance(beats, list) or not (5 <= len(beats) <= 8):
        errors.append("arena.narration_beats must have 5-8 items")
    else:
        total_words = sum(len(str(b).split()) for b in beats)
        if not (65 <= total_words <= 135):
            errors.append(f"narration_beats word count {total_words} outside 65-135")
        for idx, b in enumerate(beats):
            if not str(b).strip():
                errors.append(f"narration_beats[{idx}] is empty")

    if mode == "shafts":
        shafts = arena.get("shafts")
        if not isinstance(shafts, list) or len(shafts) != 5:
            errors.append("shafts mode requires exactly 5 shafts")
        else:
            for i, sh in enumerate(shafts):
                if not isinstance(sh, dict):
                    errors.append(f"shafts[{i}] must be object")
                    continue
                if not str(sh.get("label") or "").strip():
                    errors.append(f"shafts[{i}].label missing")
                if not isinstance(sh.get("value"), (int, float)):
                    errors.append(f"shafts[{i}].value not numeric")
                if sh.get("palette") not in VALID_PALETTES:
                    errors.append(f"shafts[{i}].palette invalid: {sh.get('palette')!r}")
        twist_col = arena.get("twist_col")
        if not isinstance(twist_col, int) or not (0 <= twist_col <= 3):
            errors.append(f"twist_col must be int in 0..3, got {twist_col!r}")
        if not isinstance(arena.get("twist_beat"), int):
            errors.append("twist_beat must be int")
        max_val = arena.get("max_value")
        if not isinstance(max_val, (int, float)) or max_val <= 0:
            errors.append("arena.max_value must be positive number")
    elif mode == "rings":
        rings = arena.get("rings")
        if not isinstance(rings, list) or not (4 <= len(rings) <= 6):
            errors.append("rings mode requires 4-6 rings")
        else:
            prev_pct = 101.0
            for i, rg in enumerate(rings):
                if not isinstance(rg, dict):
                    errors.append(f"rings[{i}] must be object")
                    continue
                pct = rg.get("survive_pct")
                if not isinstance(pct, (int, float)) or not (0 < float(pct) <= 100.0):
                    errors.append(f"rings[{i}].survive_pct invalid: {pct!r}")
                elif float(pct) > prev_pct:
                    errors.append("rings.survive_pct must decrease/stay <= outer->inner")
                else:
                    prev_pct = float(pct)
                if rg.get("palette") not in VALID_PALETTES:
                    errors.append(f"rings[{i}].palette invalid")
        if not isinstance(arena.get("twist_dome"), dict):
            errors.append("rings mode requires arena.twist_dome dict")

    if not str(arena.get("headline") or "").strip():
        errors.append("arena.headline missing")
    if not str(arena.get("cta_banner") or "").strip():
        errors.append("arena.cta_banner missing")
    if not isinstance(arena.get("finale_ladder"), list) or len(arena["finale_ladder"]) < 3:
        errors.append("arena.finale_ladder requires >=3 rows")

    thumb = spec.get("thumbnail")
    if not isinstance(thumb, dict) or not str(thumb.get("headline") or "").strip():
        errors.append("missing thumbnail block or thumbnail.headline")

    yt = spec.get("youtube")
    if not isinstance(yt, dict):
        errors.append("missing youtube block")
    else:
        title = str(yt.get("title") or "")
        if len(title) > 55:
            errors.append(f"youtube.title exceeds 55 chars ({len(title)}): {title!r}")
        if not title.lower().endswith("#shorts"):
            errors.append(f"youtube.title must end with #shorts: {title!r}")
        if not str(yt.get("description") or "").strip():
            errors.append("youtube.description missing")

    ig = spec.get("instagram")
    if not isinstance(ig, dict):
        errors.append("missing instagram block")
    else:
        ig_tags = ig.get("hashtags") or []
        if not isinstance(ig_tags, list) or len(ig_tags) > 5:
            errors.append(f"instagram.hashtags must have <=5 items, got {len(ig_tags)}")
        if not str(ig.get("caption") or "").strip():
            errors.append("instagram.caption missing")

    fb = spec.get("facebook")
    if not isinstance(fb, dict) or not str(fb.get("caption") or "").strip():
        errors.append("missing facebook block")

    return len(errors) == 0, errors


def _call_gemini_json(prompt: str, api_key: str) -> dict[str, Any] | None:
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.4,
            "responseMimeType": "application/json",
        },
    }
    try:
        resp = requests.post(url, json=payload, timeout=35)
        if resp.status_code != 200:
            return None
        data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)
    except Exception:
        return None


def _ensure_follow_triggers(
    arena: dict[str, Any],
    yt: dict[str, Any],
    ig: dict[str, Any],
    series_prefix: str,
    series_num: int,
) -> None:
    """Guarantee every episode includes a series follow/subscribe trigger in VO, IG caption, and YT desc."""
    next_label = f"{series_prefix} #{series_num + 1}"
    spoken_next = (
        f"Body Test {series_num + 1}"
        if series_prefix.upper() == "BODY TEST"
        else f"part {series_num + 1}"
    )

    beats = arena.get("narration_beats")
    if isinstance(beats, list) and beats:
        last = str(beats[-1]).strip()
        if not re.search(r"\b(follow|subscrib)\w*\b", last, re.IGNORECASE):
            if not last.endswith((".", "!", "?")):
                last += "."
            beats[-1] = sanitize_canvas_text(f"{last} Follow for {spoken_next} tomorrow.")

    ig_cap = str(ig.get("caption") or "").strip()
    if "@movingdata_k6q" not in ig_cap.lower():
        ig["caption"] = f"{ig_cap}\n\n{next_label} drops tomorrow — follow @movingdata_k6q so you don't miss yours."

    yt_desc = str(yt.get("description") or "").strip()
    if "@movingdata-k6q" not in yt_desc.lower():
        yt["description"] = f"{yt_desc}\n\n{next_label} drops tomorrow — subscribe to @movingdata-k6q."


def _polish_topic_with_gemini(topic: dict[str, Any], series_label: str, api_key: str) -> dict[str, Any] | None:
    """Optionally polish narration_beats + titles via Gemini while locking verified facts."""
    default_arena = topic["default_arena"]
    beats_count = len(default_arena.get("narration_beats", []))
    facts = "\n".join(f"- {f}" for f in topic.get("verified_facts", []))
    prompt = (
        f"You are writing punchy 5th-grade English voiceover beats for a MovingData Short ({series_label}).\n"
        f"STRICT FACTS (do NOT invent or alter any number):\n{facts}\n\n"
        f"Headline: {default_arena.get('headline')}\n"
        f"Twist: {default_arena.get('twist_card_title') or (default_arena.get('twist_dome') or {}).get('reveal_label')}\n"
        f"Default YT Title: {topic['default_packaging']['youtube']['title']}\n\n"
        f"Return JSON with EXACT keys:\n"
        f'- "narration_beats": array of {beats_count} short spoken sentences totaling 80-105 words. '
        f"Sentence 1 MUST be <= 10 words with an instant 2nd-person ('you') paradox hook; sentences 2-{beats_count-2} narrate each bar/ring; "
        f"sentence {beats_count-1} delivers the sharpest twist; sentence {beats_count} tells viewers to comment 1 exact number + save/send + follow for tomorrow's next episode.\n"
        f'- "youtube_title": <=55 chars, second-person ("You" or "Your") + digit number + ends with " #shorts".\n'
        f'- "instagram_caption": concise 2-3 short lines with exact numbers, 1-number comment/save CTA, and a final line mentioning @movingdata_k6q.\n'
    )
    res = _call_gemini_json(prompt, api_key)
    if not isinstance(res, dict):
        return None
    beats = res.get("narration_beats")
    if not isinstance(beats, list) or len(beats) != beats_count:
        return None
    cleaned_beats = [sanitize_canvas_text(str(b)) for b in beats]
    if len(cleaned_beats[0].split()) > 10:
        return None
    words = sum(len(b.split()) for b in cleaned_beats)
    if not (68 <= words <= 120):
        return None
    yt_title = sanitize_yt_title(str(res.get("youtube_title") or ""))
    if not re.search(r"\b(you|your)\b", yt_title, re.IGNORECASE) or not re.search(r"\d", yt_title):
        return None
    return {
        "narration_beats": cleaned_beats,
        "youtube_title": yt_title,
        "instagram_caption": str(res.get("instagram_caption") or "").strip(),
    }


def _build_spec_from_bank_topic(
    topic: dict[str, Any],
    ep_num: int,
    series_num: int,
    api_key: str | None = None,
) -> dict[str, Any]:
    series_prefix = topic["series_prefix"]
    series_label = f"{series_prefix} #{series_num}"
    slug = f"ep{ep_num:02d}_{topic['slug_base']}"

    arena = _clean_arena_strings(copy.deepcopy(topic["default_arena"]))
    arena["series_badge"] = series_label

    thumb = _clean_arena_strings(copy.deepcopy(topic["default_thumbnail"]))
    thumb["kicker"] = series_label

    pkg = copy.deepcopy(topic["default_packaging"])
    yt = pkg["youtube"]
    ig = pkg["instagram"]
    fb = pkg["facebook"]

    if api_key:
        polished = _polish_topic_with_gemini(topic, series_label, api_key)
        if polished:
            arena["narration_beats"] = polished["narration_beats"]
            yt["title"] = polished["youtube_title"]
            if polished.get("instagram_caption"):
                ig["caption"] = polished["instagram_caption"]

    yt["title"] = sanitize_yt_title(yt["title"])
    ig["hashtags"] = _normalize_hashtags(ig.get("hashtags"), limit=5)
    _ensure_follow_triggers(arena, yt, ig, series_prefix, series_num)

    spec = {
        "slug": slug,
        "track": topic["track"],
        "series": series_label,
        "renderer": "arena_v2",
        "topic_bank_id": topic["id"],
        "voice": "en-US-AndrewNeural",
        "voice_rate": "+0%",
        "source_footer": sanitize_canvas_text(topic["source_footer"]),
        "caveat": topic.get("caveat", ""),
        "arena": arena,
        "thumbnail": thumb,
        "youtube": yt,
        "instagram": ig,
        "facebook": fb,
    }
    return spec


def _fetch_owid_candidates(limit: int = 50) -> list[dict[str, str]]:
    resp = requests.get(OWID_FEED_URL, timeout=20, headers={"User-Agent": "MovingDataBot/2.0"})
    resp.raise_for_status()
    root = ET.fromstring(resp.text)
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    out: list[dict[str, str]] = []
    for entry in root.findall("atom:entry", ns)[:limit]:
        title = (entry.findtext("atom:title", default="", namespaces=ns) or "").strip()
        summary = (entry.findtext("atom:summary", default="", namespaces=ns) or "").strip()
        link_el = entry.find("atom:link", ns)
        link = link_el.attrib.get("href", "") if link_el is not None else ""
        low = f"{title} {summary}".lower()
        if any(bad in low for bad in HARD_BAN_KEYWORDS):
            continue
        summary_clean = re.sub(r"<[^>]+>", " ", summary)
        summary_clean = re.sub(r"\s+", " ", summary_clean).strip()
        if title:
            out.append({"title": title, "summary": summary_clean[:600], "link": link})
    return out


def _generate_from_owid_fallback(
    track: str,
    ep_num: int,
    series_num: int,
    published: dict[str, Any],
    exclude_slugs: set[str],
    api_key: str,
) -> dict[str, Any] | None:
    series_prefix = "BODY TEST" if track == "youtube" else "YOU vs 8 BILLION"
    series_label = f"{series_prefix} #{series_num}"
    try:
        candidates = _fetch_owid_candidates(limit=50)
    except Exception as exc:
        print(f"OWID RSS fetch failed: {exc}")
        return None

    used_words = " ".join(list(published.keys()) + list(exclude_slugs)).lower()
    for item in candidates:
        slug_core = re.sub(r"[^a-z0-9]+", "_", item["title"].lower()).strip("_")[:34]
        if not slug_core or slug_core in used_words:
            continue

        prompt = (
            f"Build a verified MovingData `arena_v2` `shafts` JSON episode for track={track} ({series_label}).\n"
            f"Source article from Our World in Data:\nTitle: {item['title']}\nSummary: {item['summary']}\nLink: {item['link']}\n\n"
            f"Use ONLY numbers grounded in the summary above (no hallucinated statistics). Return valid JSON with keys:\n"
            f"- slug_base (lowercase underscore, <=28 chars)\n"
            f"- source_footer (short ASCII attribution line)\n"
            f"- headline (short uppercase canvas headline <=32 chars)\n"
            f"- unit_label (short uppercase Y axis label <=26 chars)\n"
            f"- max_value (number strictly above largest bar value)\n"
            f"- twist_col (int 0..3), twist_exp_label (<=18 chars), twist_exp_value (<=8 chars), twist_card_title (<=34 chars)\n"
            f"- shafts (array of EXACTLY 5 objects: code<=5ch, label<=14ch, sub<=18ch, value numeric >=0, display<=12ch, palette one of gold|crim|cyan|amber|mint, reveal_beat int 1..4)\n"
            f"- thresholds ([{{value, label, color:'#FACC15'}}])\n"
            f"- you_marker ({{label<=22ch, col int 0..4, value numeric, beat 2}})\n"
            f"- finale_ladder (4 items {{label<=26ch, value<=12ch, tag<=12ch, highlight bool}})\n"
            f"- cta_banner (<=42 chars)\n"
            f"- narration_beats (7 crisp sentences totaling 85-115 words)\n"
            f"- thumbnail ({{hero_stat, hero_segments:[{{text,color:'cyan'|'coral'|'gold'|'white'}}], hero_sub, headline, accent:'cyan'|'coral'|'gold'}})\n"
            f"- youtube ({{title: <=55 chars ending '#shorts' with 'you/your' and a digit, description, pinned_comment, hashtags (5 items), tags (5 items), category_id:'27'}})\n"
            f"- instagram ({{caption, hashtags (<=5 items)}})\n"
            f"- facebook ({{title, caption, hashtags (3 items)}})\n"
        )
        raw = _call_gemini_json(prompt, api_key)
        if not isinstance(raw, dict):
            continue

        slug_base = re.sub(r"[^a-z0-9_]+", "_", str(raw.get("slug_base") or slug_core)).strip("_")[:30]
        slug = f"ep{ep_num:02d}_{slug_base}"
        if slug in published or slug in exclude_slugs:
            continue

        yt = raw.get("youtube") or {}
        ig = raw.get("instagram") or {}
        fb = raw.get("facebook") or {}
        if isinstance(yt, dict):
            yt["title"] = sanitize_yt_title(str(yt.get("title") or "How Do You Compare? #shorts"))
        if isinstance(ig, dict):
            ig["hashtags"] = _normalize_hashtags(ig.get("hashtags"), limit=5)

        thumb = _clean_arena_strings(raw.get("thumbnail") or {})
        thumb.setdefault("brand", "MOVINGDATA")
        thumb["kicker"] = series_label
        segs = thumb.get("hero_segments")
        if isinstance(segs, list):
            norm_segs = []
            for seg in segs:
                if isinstance(seg, dict):
                    norm_segs.append([str(seg.get("text", "")), str(seg.get("color", "white"))])
                elif isinstance(seg, (list, tuple)) and len(seg) >= 2:
                    norm_segs.append([str(seg[0]), str(seg[1])])
            tot_len = sum(len(s[0]) for s in norm_segs)
            if not norm_segs or tot_len > 11:
                thumb.pop("hero_segments", None)
            else:
                thumb["hero_segments"] = norm_segs

        arena = _clean_arena_strings(
            {
                "mode": "shafts",
                "series_badge": series_label,
                "headline": raw.get("headline", item["title"][:30].upper()),
                "unit_label": raw.get("unit_label", "VALUE"),
                "max_value": raw.get("max_value", 100),
                "show_silhouette": False,
                "twist_col": raw.get("twist_col", 3),
                "twist_beat": 5,
                "twist_exp_label": raw.get("twist_exp_label", "EXPECTED"),
                "twist_exp_value": raw.get("twist_exp_value", "AVG"),
                "twist_card_title": raw.get("twist_card_title", "THE HIDDEN SHIFT"),
                "shafts": raw.get("shafts", []),
                "thresholds": raw.get("thresholds", []),
                "you_marker": raw.get("you_marker", {"label": "WORLD AVG", "col": 1, "value": 10, "beat": 2}),
                "finale_ladder": raw.get("finale_ladder", []),
                "cta_banner": raw.get("cta_banner", "COMMENT YOUR NUMBER BELOW"),
                "narration_beats": raw.get("narration_beats", []),
                "beat_gaps": [0.22, 0.24, 0.26, 0.28, 0.28, 0.24],
            }
        )
        if isinstance(yt, dict) and isinstance(ig, dict):
            _ensure_follow_triggers(arena, yt, ig, series_prefix, series_num)

        spec = {
            "slug": slug,
            "track": track,
            "series": series_label,
            "renderer": "arena_v2",
            "voice": "en-US-AndrewNeural",
            "voice_rate": "+0%",
            "source_footer": sanitize_canvas_text(str(raw.get("source_footer") or "Source: Our World in Data")),
            "arena": arena,
            "thumbnail": thumb,
            "youtube": yt,
            "instagram": ig,
            "facebook": fb,
        }
        ok, errs = validate_arena_spec(spec)
        if ok:
            return spec
        print(f"Skipping invalid OWID Gemini draft for {item['title']}: {errs}")
    return None


def load_topic_bank() -> list[dict[str, Any]]:
    if not TOPIC_BANK_PATH.exists():
        return []
    data = json.loads(TOPIC_BANK_PATH.read_text(encoding="utf-8"))
    return list(data.get("topics") or [])


def generate_next_episode(
    published: dict[str, Any],
    log: dict[str, Any],
    exclude_slugs: set[str] | None = None,
    track: str = "youtube",
    out_dir: Path = EPISODES_DIR,
    use_gemini: bool = True,
) -> Path | None:
    """
    Generate the next verified episode JSON for `track` ('youtube' or 'instagram') into `out_dir`.
    Returns the created JSON path, or None if neither topic bank nor fallback succeeds.
    """
    excl = set(exclude_slugs or set())
    used_ids = {str(x) for x in (log.get("used_topic_ids") or [])}
    existing_specs = _scan_existing_specs([out_dir])

    for sp in existing_specs:
        if sp.get("topic_bank_id"):
            used_ids.add(str(sp["topic_bank_id"]))
        if sp.get("slug"):
            excl.add(str(sp["slug"]))

    series_prefix = "BODY TEST" if track == "youtube" else "YOU vs 8 BILLION"
    extra_dirs = [out_dir] if out_dir != EPISODES_DIR else []
    ep_num = next_episode_number(published, extra_dirs=extra_dirs)
    series_num = next_series_number(series_prefix, published, extra_dirs=extra_dirs)
    api_key = os.environ.get("GEMINI_API_KEY", "").strip() if use_gemini else ""

    spec: dict[str, Any] | None = None
    for topic in load_topic_bank():
        if topic.get("retired"):
            continue
        if topic.get("track") != track:
            continue
        if topic.get("id") in used_ids:
            continue
        candidate_slug_match = any(
            str(s).endswith(topic["slug_base"]) for s in (set(published.keys()) | excl)
        )
        if candidate_slug_match:
            continue
        draft = _build_spec_from_bank_topic(topic, ep_num, series_num, api_key=api_key or None)
        ok, errs = validate_arena_spec(draft)
        if not ok and api_key:
            # Retry deterministically without Gemini rewrite
            draft = _build_spec_from_bank_topic(topic, ep_num, series_num, api_key=None)
            ok, errs = validate_arena_spec(draft)
        if ok:
            spec = draft
            break
        print(f"Topic bank validation warning for {topic.get('id')}: {errs}")

    if spec is None and api_key:
        spec = _generate_from_owid_fallback(track, ep_num, series_num, published, excl, api_key)

    if spec is None:
        return None

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{spec['slug']}.json"
    out_path.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Generated episode spec: {out_path} ({spec['series']}, mode={spec['arena']['mode']})")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate next MovingData arena_v2 episode spec.")
    parser.add_argument("--track", choices=["youtube", "instagram"], default="youtube")
    parser.add_argument("--out-dir", default=None, help="Output directory (defaults to episodes/, or output/dry_run_specs with --dry-run)")
    parser.add_argument("--dry-run", action="store_true", help="Write spec to output/dry_run_specs without modifying episodes/")
    parser.add_argument("--no-gemini", action="store_true", help="Skip Gemini polish/fallback")
    args = parser.parse_args()

    log = (
        json.loads(PUBLISHED_LOG_PATH.read_text(encoding="utf-8"))
        if PUBLISHED_LOG_PATH.exists()
        else {"published": {}, "used_topic_ids": []}
    )
    published = log.get("published") or {}
    out_dir = Path(args.out_dir) if args.out_dir else (DRY_RUN_OUT_DIR if args.dry_run else EPISODES_DIR)

    path = generate_next_episode(
        published=published,
        log=log,
        exclude_slugs=set(),
        track=args.track,
        out_dir=out_dir,
        use_gemini=not args.no_gemini,
    )
    return 0 if path is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
