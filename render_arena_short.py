#!/usr/bin/env python3
"""
MovingData — Reusable v2 Glass-Arena Renderer (9:16 · 1080x1920 · 30fps · 48 kHz Stereo AAC)

Supports two data-driven physical simulation modes via `"renderer": "arena_v2"` + `"arena": {...}`:
  1. mode="shafts": Unified 5-shaft glass physics arena (discrete falling slabs, holographic EXP ~?
     mystery column shatter, horizontal laser thresholds, sliding Electric-Cyan YOU? marker,
     and saveable finale ladder).
  2. mode="rings": 3D perspective concentric glass stadium elimination (~320 animated silhouettes,
     dynamic 3D camera zoom, domino wedge collapse, holographic myth-dome shatter, and saveable
     finale ladder).

Audio & Retention Architecture (LEARNINGS.md §2-§6):
  - en-US-AndrewNeural at +0% natural cadence with edge-tts WordBoundary streaming + 5x retry
  - Artificial TTS silence tightening (<=0.26s) with sample-exact prefix-sum WordBoundary remapping
  - Bridged burned-in muted-viewer captions starting at Frame 0 (t=0.00s)
  - 48 kHz stereo studio mix with 0.75s anti-pumping ducking, pentatonic impact SFX, shatter FX
  - Strict IG/YT right-rail (x <= 906) and bottom UI (y <= 1620) safe zones
  - Hard seamless loop (LOOP_FADE_S = 0.0) and mandatory 4-keyframe QA snapshots

Usage:
  python3 render_arena_short.py --spec episodes/some_ep.json
  python3 render_arena_short.py --spec episodes/some_ep.json --out output/custom.mp4 --qa auto
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import hashlib
import io
import json
import math
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import av
import edge_tts
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

import render_short

WIDTH, HEIGHT = 1080, 1920
FPS = 30
SAMPLE_RATE = 48000
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+0%"
LOOP_FADE_S = 0.0
LEAD_IN_S = 0.08
TAIL_PAD_S = 0.65

ROOT = Path(__file__).resolve().parent
OUT_DIR = ROOT / "output"

CHROME_PATH = (
    shutil.which("google-chrome")
    or shutil.which("chromium")
    or shutil.which("chromium-browser")
    or ("/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)
)

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "one": ("one", "1"),
    "two": ("two", "2"),
    "three": ("three", "3"),
    "four": ("four", "4"),
    "five": ("five", "5"),
    "six": ("six", "6"),
    "seven": ("seven", "7"),
    "eight": ("eight", "8"),
    "nine": ("nine", "9"),
    "ten": ("ten", "10"),
    "fifteen": ("fifteen", "15"),
    "twenty": ("twenty", "20"),
    "thirty": ("thirty", "30"),
    "forty": ("forty", "40"),
    "fifty": ("fifty", "50"),
    "sixty": ("sixty", "60"),
    "seventy": ("seventy", "70"),
    "eighty": ("eighty", "80"),
    "ninety": ("ninety", "90"),
    "hundred": ("hundred", "100"),
}


def _safe_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return float(val)
    m = re.search(r"[-+]?\d+(?:\.\d+)?", str(val))
    return float(m.group(0)) if m else default


def sanitize_ascii_display(text: str) -> str:
    """Replace glyphs missing in LiberationSans-Bold with clean ASCII/safe punctuation."""
    repl = {
        "\u25b2": "^",
        "\u25bc": "v",
        "\u25b6": ">",
        "\u25c0": "<",
        "\u2192": "->",
        "\u2190": "<-",
        "\u2260": "!=",
        "\u2264": "<=",
        "\u2265": ">=",
        "\u2014": "-",
        "\u2013": "-",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u2022": "*",
        "\u00b7": "|",
    }
    for k, v in repl.items():
        text = text.replace(k, v)
    # Strip any remaining non-ASCII except standard printable ASCII
    return "".join(ch if 32 <= ord(ch) <= 126 else " " for ch in text).strip()


# ---------------------------------------------------------------------------
# Edge-TTS WordBoundary Streaming & Silence Tightening (+0% Natural Cadence)
# ---------------------------------------------------------------------------
async def _tts_save_with_words(text: str, out_mp3: Path, out_json: Path, voice: str, rate: str) -> None:
    tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
    tmp_json = out_json.with_suffix(".tmp.json")
    last_err: Exception | None = None
    for attempt in range(7):
        try:
            tmp_mp3.unlink(missing_ok=True)
            comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
            audio_buf = bytearray()
            words: list[dict[str, Any]] = []
            async for chunk in comm.stream():
                ctype = chunk.get("type")
                if ctype == "audio":
                    audio_buf.extend(chunk["data"])
                elif ctype == "WordBoundary":
                    words.append(
                        {
                            "offset_s": chunk["offset"] / 1e7,
                            "dur_s": chunk["duration"] / 1e7,
                            "text": chunk["text"],
                        }
                    )
            if len(audio_buf) > 500 and words:
                tmp_mp3.write_bytes(bytes(audio_buf))
                tmp_json.write_text(json.dumps(words, indent=2), encoding="utf-8")
                tmp_mp3.replace(out_mp3)
                tmp_json.replace(out_json)
                return
        except Exception as exc:
            last_err = exc
        await asyncio.sleep(1.2 * (attempt + 1))
    raise RuntimeError(f"edge-tts WordBoundary synthesis failed for {out_mp3.name}: {last_err}")


def decode_audio_48k_stereo(
    path: Path, evs: list[dict[str, Any]], max_pause_s: float = 0.26
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    container = av.open(str(path))
    resampler = av.AudioResampler(format="fltp", layout="stereo", rate=SAMPLE_RATE)
    chunks: list[np.ndarray] = []
    for packet in container.demux():
        if packet.stream.type != "audio":
            continue
        for raw in packet.decode():
            for frame in resampler.resample(raw):
                chunks.append(frame.to_ndarray())
    for frame in resampler.resample(None):
        chunks.append(frame.to_ndarray())
    container.close()
    arr = np.concatenate(chunks, axis=1).astype(np.float32)

    mono = np.abs(arr).max(axis=0)
    nz = np.flatnonzero(mono > 0.008)
    s0 = max(0, int(nz[0]) - int(0.02 * SAMPLE_RATE)) if len(nz) else 0
    s1 = min(arr.shape[1], int(nz[-1]) + int(0.05 * SAMPLE_RATE)) if len(nz) else arr.shape[1]
    arr = arr[:, s0:s1]
    mono = mono[s0:s1]

    max_sil = int(max_pause_s * SAMPLE_RATE)
    silent = mono <= 0.006
    keep = np.ones(arr.shape[1], dtype=bool)
    i = 0
    n = len(silent)
    while i < n:
        if silent[i]:
            j = i
            while j < n and silent[j]:
                j += 1
            if i > 0 and j < n and (j - i) > max_sil:
                keep[i + max_sil : j] = False
            i = j
        else:
            i += 1

    idx_map = np.cumsum(keep) - 1
    arr = arr[:, keep]

    def map_t(t_raw: float) -> float:
        orig_idx = int(round(t_raw * SAMPLE_RATE)) - s0
        orig_idx = max(0, min(len(idx_map) - 1, orig_idx))
        return max(0.0, float(idx_map[orig_idx]) / SAMPLE_RATE)

    remapped_evs: list[dict[str, Any]] = []
    for ev in evs:
        ws = map_t(ev["offset_s"])
        we = max(ws + 0.05, map_t(ev["offset_s"] + ev["dur_s"]))
        remapped_evs.append({"offset_s": ws, "dur_s": we - ws, "text": ev["text"]})

    fade = min(int(0.025 * SAMPLE_RATE), arr.shape[1] // 4)
    if fade > 8:
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade, dtype=np.float32))
        arr[:, :fade] *= ramp
        arr[:, -fade:] *= ramp[::-1]
    return arr, remapped_evs


def _tok_matches_ev(clean_tok: str, ev_txt: str) -> bool:
    if not clean_tok:
        return False
    if clean_tok in ev_txt or ev_txt in clean_tok:
        return True
    parts = [p for p in clean_tok.split("-") if p]
    if parts and parts[0] in ev_txt:
        return True
    aliases = NUM_ALIASES.get(clean_tok, ())
    return any(a == ev_txt or a in ev_txt.split() for a in aliases)


def build_voice_and_subtitles(
    slug: str,
    beats: list[str],
    beat_gaps: list[float],
    voice_name: str = VOICE,
    voice_rate: str = VOICE_RATE,
) -> tuple[np.ndarray, list[tuple[float, float]], list[list[dict[str, Any]]], list[dict[str, Any]], float]:
    tts_cache = OUT_DIR / "cache_arena_tts" / slug
    tts_cache.mkdir(parents=True, exist_ok=True)
    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict[str, Any]]] = []

    for idx, txt in enumerate(beats):
        clean_txt = txt.strip()
        h = hashlib.sha1(f"{voice_name}|{voice_rate}|{clean_txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = tts_cache / f"beat_{idx:02d}_{h}.mp3"
        json_path = tts_cache / f"beat_{idx:02d}_{h}.json"
        if not (mp3_path.exists() and mp3_path.stat().st_size > 500 and json_path.exists()):
            asyncio.run(_tts_save_with_words(clean_txt, mp3_path, json_path, voice_name, voice_rate))
        raw_evs = json.loads(json_path.read_text(encoding="utf-8"))
        arr, mapped_evs = decode_audio_48k_stereo(mp3_path, raw_evs)
        clips.append(arr)
        raw_words_per_beat.append(mapped_evs)

    beat_windows: list[tuple[float, float]] = []
    cursor = LEAD_IN_S
    for idx, clip in enumerate(clips):
        dur = clip.shape[1] / SAMPLE_RATE
        beat_windows.append((cursor, cursor + dur))
        gap = beat_gaps[idx] if idx < len(beat_gaps) else (0.26 if idx < len(clips) - 1 else 0.0)
        cursor += dur + gap

    total_dur = beat_windows[-1][1] + TAIL_PAD_S
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))

    voice = np.zeros((2, total_samples), dtype=np.float32)
    beat_words: list[list[dict[str, Any]]] = []
    subtitles: list[tuple[float, float, str, list[dict[str, Any]]]] = []

    for (t0, t1), clip, txt, evs in zip(beat_windows, clips, beats, raw_words_per_beat):
        i0 = int(round(t0 * SAMPLE_RATE))
        i1 = min(total_samples, i0 + clip.shape[1])
        voice[:, i0:i1] += clip[:, : i1 - i0]

        abs_words: list[dict[str, Any]] = []
        for ev in evs:
            ws = max(0.0, t0 + ev["offset_s"])
            we = max(ws + 0.05, t0 + ev["offset_s"] + ev["dur_s"])
            abs_words.append({"t0": ws, "t1": we, "text": ev["text"]})
        beat_words.append(abs_words)

        raw_tokens = [tok for tok in txt.split() if tok not in ("—", "-")]
        mapped: list[tuple[str, float, float]] = []
        ei = 0
        for tok in raw_tokens:
            clean_tok = tok.lower().replace("’", "'").replace(",", "").strip(".,:—?!-$%")
            matched = False
            for j in range(ei, len(abs_words)):
                ev_txt = abs_words[j]["text"].lower().replace("’", "'").replace(",", "").strip("$%")
                if _tok_matches_ev(clean_tok, ev_txt):
                    ws_j = abs_words[j]["t0"]
                    we_j = abs_words[j]["t1"]
                    end_j = j
                    if "-" in clean_tok:
                        sub_parts = [p for p in clean_tok.split("-") if p]
                        while end_j + 1 < len(abs_words):
                            nxt = abs_words[end_j + 1]["text"].lower()
                            if any(sp == nxt or sp in nxt for sp in sub_parts[1:]):
                                end_j += 1
                                we_j = max(we_j, abs_words[end_j]["t1"])
                            else:
                                break
                    elif clean_tok in NUM_ALIASES:
                        al = NUM_ALIASES[clean_tok]
                        while end_j + 1 < len(abs_words):
                            nxt = abs_words[end_j + 1]["text"].lower()
                            if any(a == nxt or a in nxt.split("-") for a in al):
                                end_j += 1
                                we_j = max(we_j, abs_words[end_j]["t1"])
                            else:
                                break
                    mapped.append((tok, ws_j, we_j))
                    last_ev = ev_txt.split()[-1].strip(".,$%")
                    if end_j > j or len(ev_txt.split()) == 1 or _tok_matches_ev(clean_tok, last_ev):
                        ei = end_j + 1
                    matched = True
                    break
            if not matched:
                prev_t = mapped[-1][2] if mapped else t0
                mapped.append((tok, prev_t, min(t1, prev_t + 0.20)))

        chunks: list[list[tuple[str, float, float]]] = []
        cur: list[tuple[str, float, float]] = []
        dangling = {"a", "an", "the", "on", "in", "at", "to", "of", "for", "then", "and", "or", "by", "from", "is", "was", "yet"}
        for item in mapped:
            tok = item[0]
            clean_cur = tok.lower().strip(".,:—?!-")
            if len(cur) >= 4 and clean_cur in dangling:
                chunks.append(cur)
                cur = []
            cur.append(item)
            if len(cur) >= 7 or (len(cur) >= 3 and tok.endswith((",", ".", ":", "?", "—"))):
                chunks.append(cur)
                cur = []
        if cur:
            if chunks and len(cur) <= 2:
                chunks[-1].extend(cur)
            else:
                chunks.append(cur)

        for ch in chunks:
            ch_txt = sanitize_ascii_display(" ".join(x[0] for x in ch))
            ch_t0 = ch[0][1]
            ch_t1 = max(ch_t0 + 0.08, ch[-1][2])
            ch_words = [{"t0": x[1], "t1": x[2], "word": sanitize_ascii_display(x[0])} for x in ch]
            subtitles.append((ch_t0, ch_t1, ch_txt, ch_words))

    bridged: list[dict[str, Any]] = []
    for idx, (s0, _s1, txt, wlist) in enumerate(subtitles):
        st = 0.0 if idx == 0 else s0
        et = subtitles[idx + 1][0] if idx + 1 < len(subtitles) else total_dur
        bridged.append({"t0": round(st, 4), "t1": round(et, 4), "text": txt, "words": wlist})

    return voice, beat_windows, beat_words, bridged, total_dur


# ---------------------------------------------------------------------------
# Schedule Builders (Shafts & Rings) + 48 kHz Stereo Studio Mix
# ---------------------------------------------------------------------------
def build_shafts_sim(
    spec: dict[str, Any],
    arena: dict[str, Any],
    beat_windows: list[tuple[float, float]],
    subtitles: list[dict[str, Any]],
    total_dur: float,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, float]]:
    n_beats = len(beat_windows)

    def beat_start(bi: int) -> float:
        idx = max(0, min(n_beats - 1, bi))
        return beat_windows[idx][0]

    def beat_end(bi: int) -> float:
        idx = max(0, min(n_beats - 1, bi))
        return beat_windows[idx][1]

    shafts_raw = arena["shafts"]
    assert len(shafts_raw) == 5, f"shafts mode requires 5 shafts, got {len(shafts_raw)}"

    twist_col = int(arena.get("twist_col", 2))
    twist_beat = int(arena.get("twist_beat", max(1, n_beats - 2)))
    twist_t = beat_start(twist_beat) + 0.28
    if twist_beat >= n_beats - 1:
        twist_t = max(beat_start(n_beats - 2), beat_start(n_beats - 1) - 1.4)

    you_marker = arena.get("you_marker") or {}
    you_beat = int(you_marker.get("beat", max(1, n_beats - 2)))
    you_t = beat_start(you_beat) + 0.25

    cta_t = max(beat_start(n_beats - 1), total_dur - 3.3)
    # Keep final hold crisp (<= 3.3s before end, >= 1.8s)
    if total_dur - cta_t > 3.4:
        cta_t = total_dur - 3.2

    thresholds = arena.get("thresholds") or []
    max_val = _safe_float(arena.get("max_value"), 0.0)
    twist_exp_num = _safe_float(arena.get("twist_exp_value"), 0.0)
    peak_val = max(
        [_safe_float(s["value"]) for s in shafts_raw]
        + [_safe_float(th["value"]) for th in thresholds]
        + [twist_exp_num]
    )
    if max_val <= peak_val * 1.04:
        max_val = max(1.0, peak_val * 1.16)

    # Pre-schedule 60-100 discrete 3D slabs across the 5 shafts (2-3+/sec!)
    slabs: list[dict[str, Any]] = []
    # Aim ~14-20 slabs per column so total slabs ~ 70-95 across ~38s (~2/sec+)
    vals = [_safe_float(s["value"]) for s in shafts_raw]
    sum_vals = max(1e-6, sum(vals))
    target_total_slabs = 80

    for ci, sh in enumerate(shafts_raw):
        v = _safe_float(sh["value"])
        r_beat = int(sh.get("reveal_beat", min(n_beats - 2, ci)))
        # Keep reveal inside timeline before cta_t
        if ci == twist_col:
            t_start = twist_t + 0.12
            t_end = min(cta_t - 0.30, beat_end(twist_beat) + 0.35)
            if t_end <= t_start + 0.45:
                t_end = min(total_dur - 0.85, t_start + 1.15)
            count = 14
            pre_settled = 0
            pre_mid = []
        else:
            prop_cnt = int(round((v / sum_vals) * target_total_slabs))
            count = max(10, min(24, prop_cnt))
            pre_settled = 2 if ci in (0, 1) else 1
            pre_mid = [0.14] if ci in (0, 1, 3, 4) else []
            t_start = max(0.35, beat_start(r_beat) - 0.15)
            t_end = min(cta_t - 0.45, beat_end(r_beat) + 0.35)
            if r_beat == 0:
                t_start = 0.35
                t_end = max(t_start + 1.4, beat_end(0) + 0.6)
            if t_end <= t_start + 0.6:
                t_end = min(cta_t - 0.35, t_start + 1.6)

        unit_v = v / count
        drop_dur = 0.24 if ci == twist_col else 0.32
        rem_cnt = max(1, count - pre_settled - len(pre_mid))

        for idx in range(count):
            cum_before = idx * unit_v
            cum_after = (idx + 1) * unit_v
            if idx < pre_settled:
                land_t = -0.28 - (pre_settled - 1 - idx) * 0.16
            elif idx - pre_settled < len(pre_mid):
                land_t = pre_mid[idx - pre_settled]
            else:
                rem_idx = idx - pre_settled - len(pre_mid)
                frac = (rem_idx + 1) / rem_cnt
                land_t = t_start + frac * max(0.35, t_end - t_start)
            drop_t = land_t - drop_dur
            slabs.append(
                {
                    "col": ci,
                    "idx": idx,
                    "unit_v": round(unit_v, 5),
                    "cum_before": round(cum_before, 5),
                    "cum_after": round(cum_after, 5),
                    "drop_t": round(drop_t, 4),
                    "land_t": round(land_t, 4),
                }
            )

    # Beat callout cards
    beat_callouts: list[dict[str, Any]] = []
    for bi in range(max(1, n_beats - 1)):
        b_t0 = 0.0 if bi == 0 else beat_start(bi)
        b_t1 = cta_t if bi == n_beats - 2 else beat_start(bi + 1)
        # Pick matching shaft or threshold info for compact contextual badge
        matching = [s for s in shafts_raw if int(s.get("reveal_beat", -1)) == bi]
        if bi == twist_beat:
            title = sanitize_ascii_display(str(arena.get("twist_card_title") or f"{shafts_raw[twist_col]['label']} TWIST"))
            main_line = sanitize_ascii_display(f"{shafts_raw[twist_col]['label']}: {shafts_raw[twist_col]['display']}")
            sub_line = sanitize_ascii_display(str(shafts_raw[twist_col].get("sub") or arena.get("unit_label", "")))
            pal = str(shafts_raw[twist_col].get("palette", "gold"))
        elif matching:
            sh = matching[0]
            title = sanitize_ascii_display(str(sh.get("sub") or arena.get("series_badge", "DATA")).upper())
            main_line = sanitize_ascii_display(f"{sh['label']}: {sh['display']}")
            sub_line = sanitize_ascii_display(str(arena.get("unit_label", "")))
            pal = str(sh.get("palette", "cyan"))
        else:
            sh = shafts_raw[min(bi, 4)]
            title = sanitize_ascii_display(str(arena.get("series_badge", "MOVINGDATA")))
            main_line = sanitize_ascii_display(f"{sh['label']}: {sh['display']}")
            sub_line = sanitize_ascii_display(str(sh.get("sub") or arena.get("unit_label", "")))
            pal = str(sh.get("palette", "amber"))
        beat_callouts.append(
            {
                "t0": round(b_t0, 4),
                "t1": round(b_t1, 4),
                "title": title,
                "main": main_line,
                "sub": sub_line,
                "pal": pal,
            }
        )

    shafts_clean = []
    for s in shafts_raw:
        rb = int(s.get("reveal_beat", 0))
        shafts_clean.append(
            {
                "code": sanitize_ascii_display(str(s.get("code", s.get("label", ""))[:8])),
                "label": sanitize_ascii_display(str(s["label"])),
                "sub": sanitize_ascii_display(str(s.get("sub", ""))),
                "value": _safe_float(s["value"]),
                "display": sanitize_ascii_display(str(s["display"])),
                "palette": str(s.get("palette", "amber")),
                "reveal_beat": rb,
                "revealT": round(beat_start(rb), 4),
            }
        )

    th_clean = [
        {
            "value": _safe_float(th["value"]),
            "label": sanitize_ascii_display(str(th["label"])),
            "color": str(th.get("color", "cyan")),
        }
        for th in thresholds[:2]
    ]

    ladder_clean = [
        {
            "label": sanitize_ascii_display(str(r["label"])),
            "value": sanitize_ascii_display(str(r["value"])),
            "tag": sanitize_ascii_display(str(r.get("tag", ""))),
            "highlight": bool(r.get("highlight", False)),
        }
        for r in (arena.get("finale_ladder") or [])[:6]
    ]

    triggers = {
        "twist_t": round(twist_t, 4),
        "you_t": round(you_t, 4),
        "cta_t": round(cta_t, 4),
        "total_dur": round(total_dur, 4),
    }

    sim = {
        "mode": "shafts",
        "fps": FPS,
        "totalDur": round(total_dur, 4),
        "seriesBadge": sanitize_ascii_display(str(arena.get("series_badge") or spec.get("series") or "MOVINGDATA")),
        "headline": sanitize_ascii_display(str(arena.get("headline", ""))),
        "unitLabel": sanitize_ascii_display(str(arena.get("unit_label", ""))),
        "sourceFooter": sanitize_ascii_display(str(spec.get("source_footer", "Source: Verified Primary Dataset"))),
        "showSilhouette": bool(
            arena.get("show_silhouette")
            or "BODY TEST" in str(arena.get("series_badge", "")).upper()
        ),
        "maxValue": round(max_val, 4),
        "shafts": shafts_clean,
        "twistCol": twist_col,
        "twistExpLabel": sanitize_ascii_display(str(arena.get("twist_exp_label", "EXP ~?"))),
        "twistExpValue": twist_exp_num if twist_exp_num > 0 else round(max_val * 0.72, 4),
        "thresholds": th_clean,
        "youMarker": {
            "label": sanitize_ascii_display(str(you_marker.get("label", "YOU"))),
            "col": int(you_marker.get("col", 2)),
            "value": _safe_float(you_marker.get("value"), shafts_clean[min(4, int(you_marker.get("col", 2)))]["value"]),
            "t": round(you_t, 4),
        },
        "beatCallouts": beat_callouts,
        "finaleLadder": ladder_clean,
        "ctaBanner": sanitize_ascii_display(str(arena.get("cta_banner", "DROP YOUR NUMBER BELOW | SAVE THIS"))),
        "slabs": slabs,
        "subtitles": subtitles,
        "triggers": triggers,
    }
    return sim, slabs, triggers


def build_rings_sim(
    spec: dict[str, Any],
    arena: dict[str, Any],
    beat_windows: list[tuple[float, float]],
    subtitles: list[dict[str, Any]],
    total_dur: float,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, float]]:
    n_beats = len(beat_windows)

    def beat_start(bi: int) -> float:
        idx = max(0, min(n_beats - 1, bi))
        return beat_windows[idx][0]

    rings_raw = arena["rings"]
    n_rings = len(rings_raw)
    assert 4 <= n_rings <= 6, f"rings mode expects 4-6 rings, got {n_rings}"

    palette_map = {
        "crim": ("#ff3b6b", "#ff5c84", "rgba(255,59,107,0.16)"),
        "amber": ("#ff9e32", "#ffae52", "rgba(255,158,50,0.16)"),
        "gold": ("#ffd63e", "#ffe066", "rgba(255,214,62,0.20)"),
        "cyan": ("#38eff0", "#66f4f5", "rgba(56,239,240,0.15)"),
        "mint": ("#22e584", "#4af09c", "rgba(34,229,132,0.16)"),
        "indigo": ("#6c92ff", "#88a7ff", "rgba(108,146,255,0.14)"),
    }

    cta_t = max(beat_start(n_beats - 1), total_dur - 3.3)
    if total_dur - cta_t > 3.4:
        cta_t = total_dur - 3.2

    twist_dome = arena.get("twist_dome") or {}
    twist_beat = int(twist_dome.get("beat", max(1, n_beats - 2)))
    twist_t = min(cta_t - 0.85, beat_start(twist_beat) + 0.35)
    gate_t = max(0.5, beat_start(twist_beat) - 0.15)

    # Geometry: rings ordered outer (idx=0) -> inner core (idx=n_rings-1)
    # Assign radii from 415 down to 54 core
    ring_specs: list[dict[str, Any]] = []
    # Compute cumulative survive percentages to size ring radii gracefully
    outer_edges = np.linspace(415.0, 58.0, n_rings)
    collapse_events: list[dict[str, Any]] = []

    for i, r_item in enumerate(rings_raw):
        r_out = float(outer_edges[i])
        r_in = 0.0 if i == n_rings - 1 else float(outer_edges[i + 1]) + 3.0
        pal_key = str(r_item.get("palette", "cyan" if i < n_rings - 1 else "gold"))
        col_hex, edge_hex, fill_rgba = palette_map.get(pal_key, palette_map["cyan"])
        r_beat = int(r_item.get("beat", i + 1))

        if i == n_rings - 1:
            drop_t = 999.0  # inner core survives!
        else:
            base_t = beat_start(r_beat) + 0.32
            if r_beat == twist_beat:
                base_t = twist_t
            drop_t = min(cta_t - 0.45, base_t)

        # Share of ~320 figures
        surv = _safe_float(r_item.get("survive_pct"), 50.0)
        next_surv = _safe_float(rings_raw[i + 1].get("survive_pct"), 1.0) if i + 1 < n_rings else 0.0
        band_pct = max(1.5, surv - next_surv) if i < n_rings - 1 else max(2.0, surv)
        ring_specs.append(
            {
                "id": i,
                "rIn": round(r_in, 1),
                "rOut": round(r_out, 1),
                "bandPct": band_pct,
                "wedges": max(12, 28 - i * 3),
                "col": col_hex,
                "edge": edge_hex,
                "fill": fill_rgba,
                "label": sanitize_ascii_display(str(r_item["label"])),
                "threshold": sanitize_ascii_display(str(r_item.get("threshold", ""))),
                "note": sanitize_ascii_display(str(r_item.get("note", ""))),
                "survivePct": surv,
                "dropT": round(drop_t, 4),
            }
        )
        if drop_t < 900:
            collapse_events.append(
                {
                    "t": round(drop_t, 4),
                    "r": round((r_in + r_out) * 0.5, 1),
                    "col": col_hex,
                    "txt": sanitize_ascii_display(str(r_item.get("note") or r_item["label"])),
                    "sub": sanitize_ascii_display(f"{r_item.get('threshold', '')} | {r_item['label']}".strip(" |")),
                }
            )

    # Distribute ~320 living figures cleanly across rings
    total_band = sum(rs["bandPct"] for rs in ring_specs)
    counts: list[int] = []
    for i, rs in enumerate(ring_specs):
        if i == n_rings - 1:
            counts.append(max(6, int(round(320 * (rs["bandPct"] / total_band)))))
        else:
            counts.append(max(12, int(round(320 * (rs["bandPct"] / total_band)))))

    rng = np.random.RandomState(20261214)
    wedges: list[dict[str, Any]] = []
    wedge_delay_map: dict[tuple[int, int], float] = {}
    for rs in ring_specs:
        rid = rs["id"]
        nw = rs["wedges"]
        dt_base = rs["dropT"]
        for wi in range(nw):
            a0 = (wi / nw) * math.tau
            a1 = ((wi + 1) / nw) * math.tau
            am = 0.5 * (a0 + a1)
            swirl = ((am + math.pi * 0.35) % math.tau) / math.tau
            delay = swirl * 0.22 + float(rng.rand()) * 0.05
            wedge_delay_map[(rid, wi)] = delay
            wedges.append(
                {
                    "r": rid,
                    "a0": round(a0, 4),
                    "a1": round(a1, 4),
                    "dt": round(dt_base + delay, 3) if dt_base < 900 else 999.0,
                    "wt": round(dt_base - 0.55, 3) if dt_base < 900 else 999.0,
                    "vx": round(float(math.cos(am) * (45 + rng.rand() * 60)), 1),
                    "vy": round(float(math.sin(am) * (45 + rng.rand() * 60)), 1),
                    "tilt": round(float(0.6 + rng.rand() * 1.1), 2),
                }
            )

    golden = math.pi * (3.0 - math.sqrt(5.0))
    figures: list[dict[str, Any]] = []
    for i, (rs, n) in enumerate(zip(ring_specs, counts)):
        rid = rs["id"]
        dt_base = rs["dropT"]
        nw = rs["wedges"]
        if i == n_rings - 1:
            # Central Electric Cyan YOU + golden survivors
            figures.append(
                {
                    "r": rid,
                    "x": 0.0,
                    "y": 0.0,
                    "you": 1,
                    "dt": 999.0,
                    "ph": 0.0,
                    "sp": 4.2,
                    "h": 1.38,
                    "vx": 0.0,
                    "vy": 0.0,
                    "spin": 0.0,
                }
            )
            peers = max(4, n - 1)
            for k in range(peers):
                ang = k * (math.tau / peers) + 0.55
                rad = 24.0 + (k % 2) * 14.0
                figures.append(
                    {
                        "r": rid,
                        "x": round(math.cos(ang) * rad, 1),
                        "y": round(math.sin(ang) * rad, 1),
                        "you": 0,
                        "dt": 999.0,
                        "ph": round(float(k * 1.2), 2),
                        "sp": round(float(3.0 + (k % 4) * 0.35), 2),
                        "h": 1.05,
                        "vx": 0.0,
                        "vy": 0.0,
                        "spin": 0.0,
                    }
                )
        else:
            pad_in = rs["rIn"] + 6.0
            pad_out = max(pad_in + 4.0, rs["rOut"] - 6.0)
            r_in2 = pad_in * pad_in
            r_out2 = pad_out * pad_out
            for k in range(n):
                u = (k + 0.5) / n
                rad = math.sqrt(r_in2 + u * (r_out2 - r_in2))
                ang = (k * golden + rid * 1.17 + (float(rng.rand()) - 0.5) * 0.08) % math.tau
                x = math.cos(ang) * rad
                y = math.sin(ang) * rad
                wi = int((ang / math.tau) * nw) % nw
                delay = wedge_delay_map[(rid, wi)] + (float(rng.rand()) - 0.5) * 0.04
                figures.append(
                    {
                        "r": rid,
                        "x": round(float(x), 1),
                        "y": round(float(y), 1),
                        "you": 0,
                        "dt": round(float(dt_base + max(0.0, delay)), 3) if dt_base < 900 else 999.0,
                        "ph": round(float(rng.rand() * math.tau), 2),
                        "sp": round(float(2.8 + rng.rand() * 2.4), 2),
                        "h": round(float(0.90 + rng.rand() * 0.22), 2),
                        "vx": round(float(math.cos(ang) * (55 + rng.rand() * 85)), 1),
                        "vy": round(float(math.sin(ang) * (55 + rng.rand() * 85)), 1),
                        "spin": round(float((rng.rand() - 0.5) * 5.0), 2),
                    }
                )

    ladder_clean = [
        {
            "label": sanitize_ascii_display(str(r["label"])),
            "value": sanitize_ascii_display(str(r["value"])),
            "tag": sanitize_ascii_display(str(r.get("tag", ""))),
            "highlight": bool(r.get("highlight", False)),
        }
        for r in (arena.get("finale_ladder") or [])[:6]
    ]

    triggers = {
        "gate_t": round(gate_t, 4),
        "twist_t": round(twist_t, 4),
        "cta_t": round(cta_t, 4),
        "total_dur": round(total_dur, 4),
    }

    sim = {
        "mode": "rings",
        "fps": FPS,
        "totalDur": round(total_dur, 4),
        "seriesBadge": sanitize_ascii_display(str(arena.get("series_badge") or spec.get("series") or "MOVINGDATA")),
        "headline": sanitize_ascii_display(str(arena.get("headline", ""))),
        "unitLabel": sanitize_ascii_display(str(arena.get("unit_label", ""))),
        "totalPopLabel": sanitize_ascii_display(str(arena.get("total_pop_label", "8.28B PEOPLE"))),
        "youLabel": sanitize_ascii_display(str(arena.get("you_label", "YOU"))),
        "sourceFooter": sanitize_ascii_display(str(spec.get("source_footer", "Source: Verified Primary Dataset"))),
        "twistDome": {
            "expLabel": sanitize_ascii_display(str(twist_dome.get("exp_label", "MYTH?"))),
            "revealLabel": sanitize_ascii_display(str(twist_dome.get("reveal_label", "REALITY"))),
            "gateT": round(gate_t, 4),
            "twistT": round(twist_t, 4),
        },
        "rings": ring_specs,
        "collapseEvents": collapse_events,
        "wedges": wedges,
        "figures": figures,
        "finaleLadder": ladder_clean,
        "ctaBanner": sanitize_ascii_display(str(arena.get("cta_banner", "SAVE THIS | DROP YOURS BELOW"))),
        "subtitles": subtitles,
        "triggers": triggers,
    }
    return sim, collapse_events, triggers


def synthesize_mix(
    voice: np.ndarray,
    mode: str,
    events: list[dict[str, Any]],
    triggers: dict[str, float],
) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Cinematic pulse progression
    bar = t % 8.0
    root_f = np.select([bar < 2.0, bar < 4.0, bar < 6.0], [65.41, 103.83, 87.31], default=98.00)
    mid_f = np.select([bar < 2.0, bar < 4.0, bar < 6.0], [196.00, 207.65, 174.61], default=196.00)
    hi_f = np.select([bar < 2.0, bar < 4.0, bar < 6.0], [311.13, 261.63, 261.63], default=293.66)

    ph_bass = 2.0 * math.pi * np.cumsum(root_f) / SAMPLE_RATE
    bass = 0.26 * np.sin(ph_bass) + 0.08 * np.sin(2.0 * ph_bass)
    pulse = 0.58 + 0.42 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (114.0 / 60.0) * t))

    ph_mid = 2.0 * math.pi * np.cumsum(mid_f) / SAMPLE_RATE
    ph_hi = 2.0 * math.pi * np.cumsum(hi_f) / SAMPLE_RATE
    pad_l = 0.082 * np.sin(ph_mid + 0.18 * np.sin(2.0 * math.pi * 0.30 * t)) + 0.050 * np.sin(ph_hi)
    pad_r = 0.082 * np.sin(ph_hi - 0.18 * np.sin(2.0 * math.pi * 0.30 * t)) + 0.050 * np.sin(ph_mid)

    twist_t = triggers.get("twist_t", 20.0)
    lift = np.where(t >= twist_t, 1.12, 0.96).astype(np.float32)
    music = np.vstack(
        [
            (bass * pulse * lift + pad_l).astype(np.float32),
            (bass * pulse * lift + pad_r).astype(np.float32),
        ]
    )

    # Wide 0.75s anti-pumping ducking envelope (LEARNINGS.md §3.6)
    v_env = np.abs(voice).max(axis=0)
    win = max(16, int(0.75 * SAMPLE_RATE))
    ker = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, ker, mode="same")
    duck = np.where(smooth_v > 0.012, 0.082, 0.195).astype(np.float32)
    music *= np.convolve(duck, ker, mode="same")

    sfx = np.zeros_like(voice)

    def put(i0: int, w: np.ndarray, pan: float = 0.5) -> None:
        ln = len(w)
        if i0 < 0 or i0 + ln >= n:
            return
        sfx[0, i0 : i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (w * pan).astype(np.float32)

    def tone(ts: float, f: float, amp: float, pan: float = 0.5, dur: float = 0.12, decay: float = 24.0) -> None:
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.28 * amp * np.sin(3.0 * math.pi * f * lt)) * np.exp(-lt * decay)
        put(int(ts * SAMPLE_RATE), w.astype(np.float32), pan)

    def shatter(ts: float, seed: int = 90, amp: float = 1.0, pan: float = 0.5) -> None:
        dur = 0.36
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 115.0 * ((34.0 / 115.0) ** (lt / dur))
        sub = 0.24 * amp * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 10.5)
        nz = np.random.RandomState(seed).normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(nz, prepend=nz[0])
        glass = (
            0.090 * hp
            + 0.060 * np.sin(2.0 * math.pi * 2450.0 * lt)
            + 0.048 * np.sin(2.0 * math.pi * 3340.0 * lt)
            + 0.036 * np.sin(2.0 * math.pi * 4210.0 * lt)
        ) * amp * np.exp(-lt * 13.0)
        put(int(ts * SAMPLE_RATE), (sub + glass).astype(np.float32), pan)

    if mode == "shafts":
        col_pans = [0.22, 0.36, 0.50, 0.66, 0.80]
        penta = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25, 587.33, 659.25]
        for sl in events:
            lt = sl["land_t"]
            if lt <= 0.02 or lt >= triggers["total_dur"] - 0.15:
                continue
            c = int(sl["col"])
            f_note = penta[(int(sl["idx"]) + c) % len(penta)] * (1.25 if c == 2 else 1.0)
            tone(lt, f_note, amp=0.026, pan=col_pans[c % 5], dur=0.085, decay=36.0)
        shatter(twist_t, seed=43, amp=0.98, pan=0.50)
        if "you_t" in triggers:
            tone(triggers["you_t"], 659.25, 0.055, 0.50, dur=0.26, decay=11.0)
            tone(triggers["you_t"] + 0.05, 880.0, 0.050, 0.50, dur=0.28, decay=10.0)
    else:
        for idx, ev in enumerate(events):
            et = float(ev["t"])
            if et <= 0.02 or et >= triggers["total_dur"] - 0.15:
                continue
            tone(et - 0.18, 2200.0 * (1.0 + idx * 0.12), 0.035, 0.35, dur=0.10, decay=32.0)
            shatter(et, seed=100 + idx, amp=0.72, pan=0.50)
            tone(et + 0.04, 523.25 * (1.0 + idx * 0.14), 0.048, 0.55, dur=0.30, decay=9.0)
        shatter(twist_t, seed=99, amp=1.02, pan=0.50)

    tone(triggers["cta_t"], 783.99, 0.048, 0.50, dur=0.28, decay=9.5)
    tone(triggers["cta_t"] + 0.06, 1046.50, 0.044, 0.50, dur=0.30, decay=9.0)

    fo = min(int(0.40 * SAMPLE_RATE), n)
    music[:, -fo:] *= np.linspace(1.0, 0.30, fo, dtype=np.float32)

    mixed = np.nan_to_num(np.tanh((voice * 1.32 + music + sfx) * 1.56)).astype(np.float32)
    return mixed


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D Template (Both Shafts & 3D Rings Modes)
# ---------------------------------------------------------------------------
HTML_TEMPLATE = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @font-face {
    font-family: "LibSans";
    font-weight: 700;
    src: url("file:///usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf");
  }
  @font-face {
    font-family: "LibMono";
    font-weight: 700;
    src: url("file:///usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf");
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { width: 1080px; height: 1920px; overflow: hidden; background: #060914; }
  canvas { display: block; width: 1080px; height: 1920px; }
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
(() => {
  const W = 1080, H = 1920;
  const c = document.getElementById("c");
  const ctx = c.getContext("2d", { alpha: false });

  const FONT_SANS = '"LibSans", "Liberation Sans", sans-serif';
  const FONT_MONO = '"LibMono", "Liberation Mono", monospace';

  const COL = {
    bgTop: "#050814",
    bgBot: "#0c1228",
    white: "#f8faff",
    soft: "#bccae6",
    dim: "#8295bd",
    gold: "#ffd63e",
    goldHi: "#fff4b8",
    goldLo: "#8e5f06",
    crim: "#ff3b5c",
    crimHi: "#ff99ab",
    crimLo: "#7a0e26",
    cyan: "#38eff0",
    cyanHi: "#bdfdff",
    cyanLo: "#0c5e68",
    mint: "#22e584",
    mintHi: "#a6ffd3",
    mintLo: "#0e5c39",
    amber: "#ff9b3d",
    amberHi: "#ffd19e",
    amberLo: "#8c460c",
  };

  // Strict IG/YT right-rail (x <= 906) & bottom UI (y <= 1620) safe spine
  const SPINE = { x: 46, w: 860, r: 906, cx: 476 };

  function clamp(v, a = 0, b = 1) { return v < a ? a : (v > b ? b : v); }
  function lerp(a, b, u) { return a + (b - a) * clamp(u); }
  function easeOutCubic(u) { u = clamp(u); return 1 - Math.pow(1 - u, 3); }
  function easeInCubic(u) { u = clamp(u); return u * u * u; }
  function easeInOutCubic(u) { u = clamp(u); return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; }
  function easeOutBack(u) { const k = clamp(u), c1 = 1.70158, c3 = c1 + 1; return 1 + c3 * Math.pow(k - 1, 3) + c1 * Math.pow(k - 1, 2); }

  function mulberry32(seed) {
    let a = seed >>> 0;
    return () => {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function rrectPath(g, x, y, w, h, r) {
    r = Math.max(1, Math.min(r, w / 2, h / 2));
    g.beginPath();
    g.moveTo(x + r, y);
    g.lineTo(x + w - r, y);
    g.quadraticCurveTo(x + w, y, x + w, y + r);
    g.lineTo(x + w, y + h - r);
    g.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    g.lineTo(x + r, y + h);
    g.quadraticCurveTo(x, y + h, x, y + h - r);
    g.lineTo(x, y + r);
    g.quadraticCurveTo(x, y, x + r, y);
    g.closePath();
  }

  function fillStrokeRRect(g, x, y, w, h, r, fill, stroke, lw = 2) {
    rrectPath(g, x, y, w, h, r);
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (stroke && lw > 0) { g.strokeStyle = stroke; g.lineWidth = lw; g.stroke(); }
  }

  function fitTextSize(g, txt, family, maxW, maxSize, minSize = 14) {
    let sz = maxSize;
    while (sz > minSize) {
      g.font = `700 ${sz}px ${family}`;
      if (g.measureText(txt).width <= maxW) break;
      sz -= 1;
    }
    return sz;
  }

  function wrapLines(g, txt, family, px, maxW, maxLines = 2) {
    g.font = `700 ${px}px ${family}`;
    const words = txt.split(/\s+/).filter(Boolean);
    const lines = [];
    let cur = "";
    for (const w of words) {
      const test = cur ? (cur + " " + w) : w;
      if (g.measureText(test).width <= maxW) cur = test;
      else {
        if (cur) lines.push(cur);
        cur = w;
      }
    }
    if (cur) lines.push(cur);
    return lines.slice(0, maxLines);
  }

  function palCols(name) {
    if (name === "gold") return { main: COL.gold, hi: COL.goldHi, lo: COL.goldLo, bg: "#241b06", glow: "rgba(255,214,62,0.42)" };
    if (name === "crim") return { main: COL.crim, hi: COL.crimHi, lo: COL.crimLo, bg: "#260b16", glow: "rgba(255,59,92,0.42)" };
    if (name === "mint") return { main: COL.mint, hi: COL.mintHi, lo: COL.mintLo, bg: "#082418", glow: "rgba(34,229,132,0.42)" };
    if (name === "amber") return { main: COL.amber, hi: COL.amberHi, lo: COL.amberLo, bg: "#261608", glow: "rgba(255,155,61,0.38)" };
    if (typeof name === "string" && name.startsWith("#")) {
      const up = name.toUpperCase();
      if (up.startsWith("#FF4") || up.startsWith("#FF5") || up.startsWith("#F43")) return palCols("crim");
      if (up.startsWith("#FA") || up.startsWith("#FF")) return palCols("gold");
      if (up.startsWith("#34D") || up.startsWith("#22E")) return palCols("mint");
      return { main: name, hi: name, lo: name, bg: "#07202e", glow: "rgba(56,239,240,0.42)" };
    }
    return { main: COL.cyan, hi: COL.cyanHi, lo: COL.cyanLo, bg: "#07202e", glow: "rgba(56,239,240,0.42)" };
  }

  // Vector Human Silhouette Icon (Zero missing Unicode glyphs!)
  function drawSilhouette(g, cx, cy, scale, col, pose = 0) {
    g.save();
    g.translate(cx, cy);
    g.scale(scale, scale);
    g.fillStyle = col;
    g.strokeStyle = col;
    g.lineCap = "round";
    // Head
    g.beginPath(); g.arc(0, -18, 4.5, 0, Math.PI * 2); g.fill();
    // Torso
    g.beginPath();
    g.moveTo(-4.5, -12); g.lineTo(4.5, -12);
    g.lineTo(3.2, -1); g.lineTo(-3.2, -1);
    g.closePath(); g.fill();
    // Legs
    g.lineWidth = 2.6;
    const legLift = Math.sin(pose * 4.0) * 1.8;
    g.beginPath();
    g.moveTo(-1.8, -1); g.lineTo(-3.2, 8);
    g.moveTo(1.8, -1);  g.lineTo(3.5, 6 - Math.max(0, legLift));
    g.stroke();
    // Arms
    g.lineWidth = 2.2;
    g.beginPath();
    g.moveTo(-4.2, -10.5); g.lineTo(-8.5, -5.5 + legLift * 0.6);
    g.moveTo(4.2, -10.5);  g.lineTo(8.5, -5.5 - legLift * 0.6);
    g.stroke();
    g.restore();
  }

  let SIM = null;

  function makeShards(tStart, x0, x1, y0, y1, count, seedBase, palette) {
    const r2 = mulberry32(seedBase);
    const out = [];
    for (let i = 0; i < count; i++) {
      const cx = lerp(x0, x1, r2());
      const cy = lerp(y0, y1, r2());
      const ang = (i / count) * Math.PI * 2 + (r2() - 0.5) * 0.45;
      const spd = 160 + r2() * 340;
      out.push({
        tStart, cx, cy,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd - 120,
        rot0: r2() * 6.28,
        vrot: (r2() - 0.5) * 15,
        sz: 6 + r2() * 7.5,
        col: palette[i % palette.length],
      });
    }
    return out;
  }

  // -------------------------------------------------------------------------
  // Shared Header, Progress Bar, Subtitle Pill & Source Footer
  // -------------------------------------------------------------------------
  function drawChromeBase(g, t) {
    const bg = g.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, COL.bgTop);
    bg.addColorStop(1, COL.bgBot);
    g.fillStyle = bg;
    g.fillRect(0, 0, W, H);

    // Rising ambient background particles
    for (const st of SIM.stars) {
      const sy = ((st.y - t * st.sp) % H + H) % H;
      const b = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(t * 2.1 + st.ph));
      g.fillStyle = `rgba(170,200,255,${(b * 0.36).toFixed(2)})`;
      g.beginPath(); g.arc(st.x, sy, st.r, 0, Math.PI * 2); g.fill();
    }

    // Top 8px progress bar
    const prog = clamp(t / SIM.totalDur);
    g.fillStyle = "#10172e";
    g.fillRect(0, 0, W, 8);
    const pg = g.createLinearGradient(0, 0, W, 0);
    pg.addColorStop(0, COL.cyan); pg.addColorStop(0.5, COL.gold); pg.addColorStop(1, COL.crim);
    g.fillStyle = pg;
    g.fillRect(0, 0, W * prog, 8);
  }

  function drawSeriesHeader(g, t, statusTxt, statusCol, statusBg, statusBorder) {
    // Top-left series brand badge (>=40px pill height, bold >=22px inside safe spine)
    const badge = SIM.seriesBadge || "MOVINGDATA";
    g.font = `700 22px ${FONT_SANS}`;
    const bw = clamp(g.measureText(badge).width + 44, 210, 440);
    const isBody = badge.toUpperCase().includes("BODY");
    const badgeCol = isBody ? COL.mint : COL.gold;
    const badgeBg = isBody ? "#092117" : "#221a06";
    fillStrokeRRect(g, SPINE.x, 20, bw, 44, 12, badgeBg, badgeCol, 2.4);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = badgeCol;
    g.fillText(badge, SPINE.x + bw / 2, 42);

    // Right brand mark
    g.textAlign = "right"; g.textBaseline = "middle";
    g.fillStyle = COL.soft;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("MOVINGDATA", SPINE.r, 42);

    // Main Headline (y: 78..166)
    let hPx = 42;
    let lines = wrapLines(g, SIM.headline, FONT_SANS, hPx, SPINE.w - 16, 2);
    if (lines.length === 1 && g.measureText(lines[0]).width > SPINE.w - 16) {
      hPx = fitTextSize(g, lines[0], FONT_SANS, SPINE.w - 16, 42, 24);
      lines = [lines[0]];
    }
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.white;
    g.font = `700 ${hPx}px ${FONT_SANS}`;
    if (lines.length === 1) {
      g.fillText(lines[0], SPINE.cx, 122);
    } else {
      g.fillText(lines[0], SPINE.cx, 102);
      g.fillText(lines[1], SPINE.cx, 148);
    }

    // Dynamic Status Pill (y: 192..246)
    fillStrokeRRect(g, SPINE.x, 192, SPINE.w, 54, 16, statusBg, statusBorder, 2.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = statusCol;
    const sPx = fitTextSize(g, statusTxt, FONT_MONO, SPINE.w - 36, 23, 14);
    g.font = `700 ${sPx}px ${FONT_MONO}`;
    g.fillText(statusTxt, SPINE.cx, 219);
  }

  function activeSubtitle(t) {
    const subs = SIM.subtitles;
    for (let i = 0; i < subs.length; i++) if (t >= subs[i].t0 && t < subs[i].t1) return subs[i];
    return subs[subs.length - 1];
  }

  function drawSubtitlePill(g, t, sub) {
    const bx = SPINE.x, by = 1456, bw = SPINE.w, bh = 96;
    fillStrokeRRect(g, bx, by, bw, bh, 20, "rgba(10,17,38,0.95)", "#2d406b", 2.0);
    if (!sub || !sub.text) return;

    const goldKW = new Set(["top", "percent", "gold", "save", "years", "best", "higher", "lower", "drop", "number", "score"]);
    const crimKW = new Set(["nope", "zero", "risk", "danger", "death", "dead", "fail", "failed", "worse", "never", "drop", "trap"]);
    const cyanKW = new Set(["you", "your", "half", "billion", "million", "world", "people", "study", "data", "reality", "twist"]);

    const words = sub.words || [];
    const tokens = words.length ? words : sub.text.split(" ").map(w => ({ word: w, t0: sub.t0, t1: sub.t1 }));
    let px = 34;
    const maxW = bw - 44;
    while (px > 20) {
      g.font = `700 ${px}px ${FONT_SANS}`;
      if (g.measureText(sub.text).width <= maxW) break;
      px -= 2;
    }
    g.font = `700 ${px}px ${FONT_SANS}`;
    const totalW = g.measureText(sub.text).width;
    let x = bx + (bw - totalW) / 2;
    const y = by + bh / 2;
    g.textAlign = "left"; g.textBaseline = "middle";
    const spW = g.measureText(" ").width;

    for (let i = 0; i < tokens.length; i++) {
      const tk = tokens[i];
      const wStr = tk.word;
      const clean = wStr.toLowerCase().replace(/[^a-z0-9-]/g, "");
      const active = t >= tk.t0 - 0.03 && t <= tk.t1 + 0.08;
      let col = COL.white;
      if (crimKW.has(clean)) col = COL.crim;
      else if (goldKW.has(clean)) col = COL.gold;
      else if (cyanKW.has(clean)) col = COL.cyan;
      const ww = g.measureText(wStr).width;
      if (active) {
        g.fillStyle = col === COL.white ? COL.gold : col;
        g.fillRect(x - 1, y + px * 0.54, ww + 2, 4);
      }
      g.fillStyle = col;
      g.fillText(wStr, x, y);
      x += ww + spW;
    }
  }

  function drawSourceFooter(g) {
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.dim;
    const fPx = fitTextSize(g, SIM.sourceFooter, FONT_MONO, SPINE.w - 20, 16, 12);
    g.font = `700 ${fPx}px ${FONT_MONO}`;
    g.fillText(SIM.sourceFooter, SPINE.cx, 1588);
  }

  // -------------------------------------------------------------------------
  // MODE 1: UNIFIED 5-SHAFT GLASS ARENA
  // -------------------------------------------------------------------------
  const ARENA = { x: 46, y: 266, w: 860, h: 1170, r: 906, b: 1436 };
  const FLOOR_Y = 1336;
  const CEIL_Y = 344;
  const SHAFTS_X = [60, 232, 404, 576, 748];
  const SHAFT_W = 144;

  function yForShaftVal(v) {
    const usable = FLOOR_Y - (CEIL_Y + 56);
    const frac = clamp(v / Math.max(1e-6, SIM.maxValue), 0, 1.05);
    return FLOOR_Y - frac * usable;
  }

  function drawShaftsMode(g, t) {
    const tr = SIM.triggers;

    // Determine active beat callout
    let activeCall = SIM.beatCallouts[0];
    for (const bc of SIM.beatCallouts) {
      if (t >= bc.t0 && t < bc.t1) { activeCall = bc; break; }
    }
    const callPal = palCols(activeCall.pal);
    const statusTxt = t >= tr.cta_t
      ? SIM.ctaBanner
      : `${activeCall.title}  |  ${activeCall.main}`;
    drawSeriesHeader(
      g, t, statusTxt,
      t >= tr.cta_t ? COL.gold : callPal.hi,
      t >= tr.cta_t ? "#211906" : callPal.bg,
      t >= tr.cta_t ? COL.gold : callPal.main
    );

    // Damped shake on twist shatter
    let sx = 0, sy = 0;
    const dtSh = t - tr.twist_t;
    if (dtSh >= 0 && dtSh < 0.34) {
      const mag = 9.0 * Math.exp(-dtSh * 11.0);
      sx = Math.round(Math.sin(dtSh * 95) * mag);
      sy = Math.round(Math.cos(dtSh * 120) * mag * 0.7);
    }

    g.save();
    g.translate(sx, sy);

    // Arena frame
    fillStrokeRRect(g, ARENA.x, ARENA.y, ARENA.w, ARENA.h, 24, "#080e1f", "#24355a", 2.2);

    // Arena Top Metric Header Strip (y: 278..330)
    fillStrokeRRect(g, ARENA.x + 14, ARENA.y + 12, ARENA.w - 28, 46, 12, "#060b18", "#1d2d52", 1.5);
    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = COL.cyan;
    g.font = `700 ${fitTextSize(g, SIM.unitLabel, FONT_MONO, 450, 19, 13)}px ${FONT_MONO}`;
    g.fillText(SIM.unitLabel, ARENA.x + 32, ARENA.y + 35);

    g.textAlign = "right";
    const rightHud = t >= tr.you_t ? `YOU -> ${SIM.shafts[clamp(SIM.youMarker.col, 0, 4) | 0].label}` : "WHERE ARE YOU?";
    g.fillStyle = t >= tr.you_t ? COL.cyanHi : COL.gold;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText(rightHud, ARENA.r - 32, ARENA.y + 35);

    // Subtle mid-scale reference guides (25%, 50%, 75%)
    for (const frac of [0.25, 0.5, 0.75]) {
      const yy = yForShaftVal(SIM.maxValue * frac);
      g.strokeStyle = "rgba(100,130,190,0.12)";
      g.lineWidth = 1.2;
      g.beginPath(); g.moveTo(ARENA.x + 14, yy); g.lineTo(ARENA.r - 14, yy); g.stroke();
    }

    // 5 vertical glass shafts
    for (let ci = 0; ci < 5; ci++) {
      const x0 = SHAFTS_X[ci];
      const sh = SIM.shafts[ci];
      const pal = palCols(sh.palette);
      const isTwistDone = ci === SIM.twistCol && t >= tr.twist_t;
      const isYouCol = t >= tr.you_t && ci === SIM.youMarker.col;
      const strokeCol = isTwistDone ? pal.main : (isYouCol ? COL.cyan : "#1e2e52");
      const lw = (isTwistDone || isYouCol) ? 2.8 : 1.5;
      fillStrokeRRect(g, x0, CEIL_Y, SHAFT_W, FLOOR_Y - CEIL_Y, 12, "rgba(11,18,38,0.68)", strokeCol, lw);
      g.fillStyle = "rgba(255,255,255,0.03)";
      g.fillRect(x0 + 8, CEIL_Y + 8, 10, FLOOR_Y - CEIL_Y - 16);
    }

    // Holographic EXP ~? column on twistCol (Frame 0 -> twist_t)
    if (t < tr.twist_t) {
      const tc = clamp(SIM.twistCol, 0, 3) | 0;
      const x0 = SHAFTS_X[tc];
      const cx = x0 + SHAFT_W / 2;
      const yTopH = yForShaftVal(SIM.twistExpValue);
      const pulse = 0.45 + 0.35 * Math.sin(t * 5.2);
      const sweepU = t === 0 ? 0.65 : clamp(0.65 + 0.35 * easeOutCubic(t / 0.40));
      const yCur = lerp(FLOOR_Y, yTopH, sweepU);

      g.save();
      g.fillStyle = `rgba(56,239,240,${(0.09 + 0.05 * pulse).toFixed(2)})`;
      g.fillRect(x0 + 8, yCur, SHAFT_W - 16, FLOOR_Y - yCur);
      g.setLineDash([10, 7]);
      g.strokeStyle = `rgba(56,239,240,${(0.65 + 0.30 * pulse).toFixed(2)})`;
      g.lineWidth = 2.6;
      g.strokeRect(x0 + 8, yCur, SHAFT_W - 16, FLOOR_Y - yCur);
      g.setLineDash([]);

      const boxY = Math.min(yCur + 14, FLOOR_Y - 62);
      fillStrokeRRect(g, cx - 64, boxY, 128, 52, 10, "rgba(8,22,40,0.94)", COL.cyan, 1.8);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyan;
      const ePx = fitTextSize(g, SIM.twistExpLabel, FONT_MONO, 114, 21, 14);
      g.font = `700 ${ePx}px ${FONT_MONO}`;
      g.fillText(SIM.twistExpLabel, cx, boxY + 18);
      g.fillStyle = COL.soft;
      g.font = `700 13px ${FONT_MONO}`;
      g.fillText("EXPECTED?", cx, boxY + 40);
      g.restore();
    }

    // Render all discrete falling/bouncing slabs & track landed top
    const landedTop = [0.0, 0.0, 0.0, 0.0, 0.0];
    for (const sl of SIM.slabs) {
      if (t < sl.drop_t) continue;
      const ci = sl.col;
      const x0 = SHAFTS_X[ci];
      const yFinal = yForShaftVal(sl.cum_after) + 1.4;
      const yBase = yForShaftVal(sl.cum_before);
      const hPx = Math.max(8, (yBase - yFinal) - 2.0);

      let yDraw = yFinal;
      let squashY = 1.0;
      let isLanded = false;
      if (t >= sl.land_t) {
        isLanded = true;
        landedTop[ci] = Math.max(landedTop[ci], sl.cum_after);
        const dt = t - sl.land_t;
        if (dt < 0.13) {
          const bounce = Math.sin((dt / 0.13) * Math.PI) * Math.exp(-dt * 12);
          squashY = 1.0 - 0.12 * bounce;
          yDraw = yFinal + (1.0 - squashY) * hPx;
        }
      } else {
        const u = clamp((t - sl.drop_t) / Math.max(0.05, sl.land_t - sl.drop_t));
        const ySpawn = Math.max(CEIL_Y + 8, yFinal - 230);
        yDraw = lerp(ySpawn, yFinal, easeInCubic(u));
      }

      const pal = palCols(SIM.shafts[ci].palette);
      const bx = x0 + 9;
      const bw = SHAFT_W - 18;
      const bh = Math.max(6, hPx * squashY);

      if (!isLanded) {
        const tg = g.createLinearGradient(0, yDraw - 36, 0, yDraw);
        tg.addColorStop(0, "rgba(255,255,255,0)");
        tg.addColorStop(1, pal.glow);
        g.fillStyle = tg;
        g.fillRect(bx + 6, yDraw - 36, bw - 12, 36);
      }

      const sg = g.createLinearGradient(bx, yDraw, bx, yDraw + bh);
      sg.addColorStop(0, pal.hi);
      sg.addColorStop(0.30, pal.main);
      sg.addColorStop(1, pal.lo);
      fillStrokeRRect(g, bx, yDraw, bw, bh, 4, sg, "rgba(255,255,255,0.22)", 1.0);
    }

    // Horizontal Reference Gate Thresholds (Pills >= 23px Bold strictly ABOVE lines!)
    const threshYs = [];
    for (let ti = 0; ti < SIM.thresholds.length; ti++) {
      const th = SIM.thresholds[ti];
      const yy = yForShaftVal(th.value);
      threshYs.push(yy);
      const pal = palCols(th.color);
      g.save();
      g.setLineDash([12, 8]);
      g.strokeStyle = pal.main;
      g.lineWidth = 3.0;
      g.beginPath(); g.moveTo(ARENA.x + 10, yy); g.lineTo(ARENA.r - 10, yy); g.stroke();
      g.setLineDash([]);

      g.font = `700 23px ${FONT_SANS}`;
      const pw = Math.min(SPINE.w - 40, g.measureText(th.label).width + 36);
      // Alternate left vs right if two thresholds exist
      const px = ti === 0 ? (ARENA.x + 16) : (ARENA.r - pw - 16);
      fillStrokeRRect(g, px, yy - 39, pw, 34, 10, "#070b18", pal.main, 2.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = pal.hi;
      g.fillText(th.label, px + pw / 2, yy - 22);
      g.restore();
    }

    // Floating Value Badges anchored strictly to settled slab tops
    for (let ci = 0; ci < 5; ci++) {
      const sh = SIM.shafts[ci];
      const val = landedTop[ci];
      const isZeroBar = sh.value <= 0.01;
      const settled = isZeroBar ? (t >= (sh.revealT || 0)) : (val >= sh.value * 0.85);
      if (!settled) continue;
      const pal = palCols(sh.palette);
      const cx = SHAFTS_X[ci] + SHAFT_W / 2;
      const yTop = isZeroBar ? FLOOR_Y : yForShaftVal(val);
      let badgeY = yTop - 24;
      if (yTop < CEIL_Y + 48) badgeY = yTop + 26;
      for (const ty of threshYs) {
        if (Math.abs(badgeY - (ty - 22)) < 30) badgeY = yTop + 26;
      }

      const bTxt = sh.display;
      g.font = `700 23px ${FONT_MONO}`;
      const bw = clamp(g.measureText(bTxt).width + 26, 92, 134);
      fillStrokeRRect(g, cx - bw / 2, badgeY - 19, bw, 38, 10, "#081024", pal.main, 2.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      const fPx = fitTextSize(g, bTxt, FONT_MONO, bw - 14, 23, 14);
      g.font = `700 ${fPx}px ${FONT_MONO}`;
      g.fillText(bTxt, cx, badgeY);
    }

    // Shockwave + 240 Hz Shatter Shards on twist
    const dtTw = t - tr.twist_t;
    if (dtTw >= 0 && dtTw < 0.45) {
      const u = dtTw / 0.45;
      const tc = clamp(SIM.twistCol, 0, 3) | 0;
      const sx0 = SHAFTS_X[tc] + SHAFT_W / 2;
      const sy0 = yForShaftVal(SIM.twistExpValue * 0.55);
      g.save();
      g.globalAlpha = 1 - u;
      g.strokeStyle = COL.cyan;
      g.lineWidth = 4 * (1 - u);
      g.beginPath(); g.arc(sx0, sy0, 25 + 210 * easeOutCubic(u), 0, Math.PI * 2); g.stroke();
      g.restore();
    }
    for (const sh of SIM.shards) {
      const dt = t - sh.tStart;
      if (dt < 0 || dt > 1.05) continue;
      const alpha = clamp(1 - dt / 1.05);
      const x = sh.cx + sh.vx * dt;
      const y = sh.cy + sh.vy * dt + 480 * dt * dt;
      g.save();
      g.globalAlpha = alpha;
      g.translate(x, y);
      g.rotate(sh.rot0 + sh.vrot * dt);
      g.fillStyle = sh.col;
      g.beginPath();
      g.moveTo(0, -sh.sz); g.lineTo(sh.sz * 0.85, sh.sz * 0.65); g.lineTo(-sh.sz * 0.7, sh.sz * 0.45);
      g.closePath(); g.fill();
      g.restore();
    }

    // Glowing Electric Cyan "YOU?" Marker (glides from Frame 0, snaps at you_t!)
    if (t < tr.cta_t + 0.15) {
      const ym = SIM.youMarker;
      const targetCol = clamp(ym.col, 0, 4) | 0;
      let yCx = 0, yCy = 0, yLabel = `${ym.label}?`, locked = false;
      if (t < tr.you_t) {
        // Continuous scanning glide across shafts from Frame 0
        const scan = 0.5 - 0.5 * Math.cos(t * 1.45 + 0.4);
        yCx = lerp(SHAFTS_X[0] + SHAFT_W / 2, SHAFTS_X[4] + SHAFT_W / 2, scan);
        yCy = FLOOR_Y - 120 - 35 * Math.sin(t * 3.1);
      } else {
        locked = true;
        const u = easeOutBack((t - tr.you_t) / 0.35);
        yCx = SHAFTS_X[targetCol] + SHAFT_W / 2;
        const tY = clamp(yForShaftVal(ym.value) - 96, CEIL_Y + 34, FLOOR_Y - 120);
        yCy = lerp(tY - 40, tY, u);
        yLabel = ym.label;
      }

      const pulse = 0.5 + 0.5 * Math.sin(t * 7.5);
      const yPx = fitTextSize(g, yLabel, FONT_SANS, 130, 17, 11);
      g.font = `700 ${yPx}px ${FONT_SANS}`;
      const pw = clamp(g.measureText(yLabel).width + (SIM.showSilhouette ? 48 : 26), 108, 168);
      const pillCx = clamp(yCx, ARENA.x + pw / 2 + 10, ARENA.r - pw / 2 - 10);

      g.save();
      if (locked) {
        g.fillStyle = COL.cyan;
        g.beginPath(); g.arc(yCx, yCy + 24, 5 + 3 * pulse, 0, Math.PI * 2); g.fill();
      }
      fillStrokeRRect(g, pillCx - pw / 2, yCy - 18, pw, 36, 18, "#051926", COL.cyan, 2.6);
      if (SIM.showSilhouette) {
        drawSilhouette(g, pillCx - pw / 2 + 20, yCy + 4, 0.92, COL.cyanHi, t);
      }
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      g.font = `700 ${yPx}px ${FONT_SANS}`;
      g.fillText(yLabel, pillCx + (SIM.showSilhouette ? 11 : 0), yCy);
      // Downward pointer triangle anchored at column x
      g.fillStyle = COL.cyan;
      g.beginPath(); g.moveTo(yCx - 7, yCy + 18); g.lineTo(yCx + 7, yCy + 18); g.lineTo(yCx, yCy + 24); g.closePath(); g.fill();
      g.restore();
    }

    // Bottom Column Headers (y = 1344..1424)
    for (let ci = 0; ci < 5; ci++) {
      const sh = SIM.shafts[ci];
      const cx = SHAFTS_X[ci] + SHAFT_W / 2;
      const pal = palCols(sh.palette);
      const active = (ci === SIM.twistCol && t >= tr.twist_t) || (t >= tr.you_t && ci === SIM.youMarker.col);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = active ? pal.hi : COL.white;
      g.font = `700 ${fitTextSize(g, sh.label, FONT_SANS, SHAFT_W - 8, 22, 13)}px ${FONT_SANS}`;
      g.fillText(sh.label, cx, 1368);
      if (sh.sub) {
        g.fillStyle = active ? pal.main : COL.dim;
        g.font = `700 ${fitTextSize(g, sh.sub, FONT_MONO, SHAFT_W - 8, 15, 11)}px ${FONT_MONO}`;
        g.fillText(sh.sub, cx, 1398);
      }
    }

    // Finale Saveable Ladder Overlay inside Arena during Final Beat!
    if (t >= tr.cta_t && SIM.finaleLadder.length > 0) {
      drawShaftFinaleCard(g, t);
    }

    g.restore();
  }

  function drawShaftFinaleCard(g, t) {
    const tr = SIM.triggers;
    const uAll = easeOutCubic((t - tr.cta_t) / 0.40);
    const rows = SIM.finaleLadder;
    const rowH = 84;
    const cardW = ARENA.w - 44;
    const cardH = Math.min(760, 158 + rows.length * (rowH + 8));
    const cardX = ARENA.cx ? ARENA.cx - cardW / 2 : (ARENA.x + 22);
    const cardY = ARENA.y + Math.max(82, (ARENA.h - cardH) * 0.34);

    g.save();
    g.globalAlpha = uAll;
    g.translate(0, (1 - uAll) * 40);
    fillStrokeRRect(g, cardX, cardY, cardW, cardH, 24, "rgba(7,12,28,0.95)", COL.gold, 3.0);

    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.gold;
    g.font = `700 ${fitTextSize(g, SIM.ctaBanner, FONT_SANS, cardW - 48, 28, 18)}px ${FONT_SANS}`;
    g.fillText(SIM.ctaBanner, cardX + cardW / 2, cardY + 38);

    const startY = cardY + 74;
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const ru = easeOutCubic((t - tr.cta_t - i * 0.05) / 0.30);
      const ry = startY + i * (rowH + 8);
      g.save();
      g.globalAlpha = uAll * ru;
      fillStrokeRRect(
        g, cardX + 22, ry, cardW - 44, rowH, 15,
        r.highlight ? "rgba(12,42,56,0.92)" : "rgba(14,23,46,0.88)",
        r.highlight ? COL.cyan : "#2b4070",
        r.highlight ? 2.6 : 1.5
      );
      g.textAlign = "left"; g.textBaseline = "middle";
      g.fillStyle = r.highlight ? COL.cyanHi : COL.white;
      g.font = `700 ${fitTextSize(g, r.label, FONT_SANS, 340, 26, 16)}px ${FONT_SANS}`;
      g.fillText(r.label, cardX + 46, ry + rowH / 2);

      if (r.tag) {
        g.textAlign = "center";
        g.fillStyle = r.highlight ? COL.gold : COL.soft;
        g.font = `700 ${fitTextSize(g, r.tag, FONT_MONO, 210, 19, 13)}px ${FONT_MONO}`;
        g.fillText(r.tag, cardX + cardW * 0.58, ry + rowH / 2);
      }

      g.textAlign = "right";
      g.fillStyle = r.highlight ? COL.gold : COL.cyan;
      g.font = `700 ${fitTextSize(g, r.value, FONT_MONO, 190, 26, 16)}px ${FONT_MONO}`;
      g.fillText(r.value, cardX + cardW - 46, ry + rowH / 2);
      g.restore();
    }

    // Bottom save/DM nudge inside finale card
    const pulse = 0.5 + 0.5 * Math.sin(t * 6.5);
    g.fillStyle = pulse > 0.5 ? COL.cyan : COL.mint;
    g.font = `700 19px ${FONT_MONO}`;
    g.textAlign = "center";
    g.fillText("SAVE THIS CHART  |  SEND TO A FRIEND", cardX + cardW / 2, cardY + cardH - 34);
    g.restore();
  }

  // -------------------------------------------------------------------------
  // MODE 2: 3D CONCENTRIC GLASS ARENA ELIMINATION
  // -------------------------------------------------------------------------
  function ringCameraState(t) {
    const tr = SIM.triggers;
    const drops = SIM.rings.filter(r => r.dropT < 900).map(r => r.dropT);
    const keys = [{ t: 0.0, z: 0.96, cy: 795, sq: 0.56 }];
    let curZ = 1.04;
    for (let i = 0; i < drops.length; i++) {
      const dt = drops[i];
      const prevT = keys[keys.length - 1].t;
      const tBefore = Math.max(prevT + 0.05, dt - 0.10);
      keys.push({ t: tBefore, z: curZ, cy: 790 - i * 4, sq: 0.56 + i * 0.01 });
      curZ = Math.min(2.85, curZ + 0.36);
      const tAfter = Math.min(tr.cta_t - 0.25, Math.max(tBefore + 0.10, dt + 0.85));
      keys.push({ t: tAfter, z: curZ, cy: 782 - i * 4, sq: 0.57 + i * 0.01 });
    }
    const lastT = keys[keys.length - 1].t;
    const tPreCta = Math.max(lastT + 0.05, tr.cta_t - 0.15);
    keys.push({ t: tPreCta, z: curZ, cy: 780, sq: 0.58 });
    keys.push({ t: Math.max(tPreCta + 0.10, tr.cta_t + 0.65), z: 0.56, cy: 485, sq: 0.50 });
    keys.push({ t: Math.max(tr.total_dur, tr.cta_t + 0.80), z: 0.56, cy: 485, sq: 0.50 });

    keys.sort((a, b) => a.t - b.t);
    let z = 1.0, cy = 795, sq = 0.56;
    for (let i = 0; i < keys.length - 1; i++) {
      const a = keys[i], b = keys[i + 1];
      if (t >= a.t && t <= b.t) {
        const u = easeInOutCubic((t - a.t) / Math.max(0.001, b.t - a.t));
        z = lerp(a.z, b.z, u);
        cy = lerp(a.cy, b.cy, u);
        sq = lerp(a.sq, b.sq, u);
        break;
      }
    }
    return { z, cy, sq, yaw: t * 0.11, cx: SPINE.cx };
  }

  function proj3D(wx, wy, wz, cam) {
    const ca = Math.cos(cam.yaw), sa = Math.sin(cam.yaw);
    const rx = wx * ca - wy * sa;
    const ry = wx * sa + wy * ca;
    const depth = clamp(1.0 + (ry * cam.z) / 1750.0 + (wz * cam.z) / 2200.0, 0.35, 1.85);
    return {
      sx: cam.cx + rx * cam.z * depth,
      sy: cam.cy + ry * cam.z * cam.sq * depth - wz * cam.z * depth,
      ry,
      p: depth,
    };
  }

  function ringStageInfo(t) {
    const tr = SIM.triggers;
    if (t >= tr.cta_t) {
      return { txt: SIM.ctaBanner, col: COL.gold, bg: "#221a06", sub: SIM.unitLabel };
    }
    let activeRing = SIM.rings[0];
    for (let i = 0; i < SIM.rings.length - 1; i++) {
      if (t >= SIM.rings[i].dropT) activeRing = SIM.rings[i + 1];
    }
    return {
      txt: `${activeRing.label}  |  ${activeRing.threshold || activeRing.note}`.replace(/\s+\|\s+$/, ""),
      col: activeRing.col,
      bg: "#0b142c",
      sub: activeRing.note || SIM.totalPopLabel,
    };
  }

  function drawRingWedge(g, w, rs, t, cam, isFinale) {
    const dt = isFinale ? -1 : (t - w.dt);
    const isFalling = dt >= 0;
    if (isFalling && dt > 1.70) return;

    const warning = !isFinale && t >= w.wt && t < w.dt;
    let dx = 0, dy = 0, dz = 0, alpha = 1.0;
    let rIn = rs.rIn, rOut = rs.rOut;

    if (warning) {
      const wu = clamp((t - w.wt) / Math.max(0.1, w.dt - w.wt));
      dx = Math.sin(t * 70 + w.a0 * 9) * wu * 3.2;
      dy = Math.cos(t * 63 + w.a0 * 7) * wu * 3.2;
    } else if (isFalling) {
      dx = w.vx * dt;
      dy = w.vy * dt;
      dz = -580 * dt * dt;
      alpha = clamp(1.0 - (dt - 0.55) / 1.10);
      const tScale = Math.max(0.28, Math.abs(Math.cos(dt * w.tilt * 2.4)));
      const rm = 0.5 * (rIn + rOut), rh = 0.5 * (rOut - rIn) * tScale;
      rIn = rm - rh; rOut = rm + rh;
    }

    const segs = 3;
    const topPts = [], botPts = [], inPts = [];
    for (let i = 0; i <= segs; i++) {
      const a = lerp(w.a0, w.a1, i / segs);
      topPts.push(proj3D(Math.cos(a) * rOut + dx, Math.sin(a) * rOut + dy, dz, cam));
      botPts.push(proj3D(Math.cos(a) * rOut + dx, Math.sin(a) * rOut + dy, dz - 10, cam));
    }
    for (let i = segs; i >= 0; i--) {
      const a = lerp(w.a0, w.a1, i / segs);
      inPts.push(proj3D(Math.cos(a) * rIn + dx, Math.sin(a) * rIn + dy, dz, cam));
    }

    g.save();
    g.globalAlpha = alpha;
    if (topPts[1].ry > -40) {
      g.beginPath();
      g.moveTo(topPts[0].sx, topPts[0].sy);
      for (let i = 1; i <= segs; i++) g.lineTo(topPts[i].sx, topPts[i].sy);
      for (let i = segs; i >= 0; i--) g.lineTo(botPts[i].sx, botPts[i].sy);
      g.closePath();
      g.fillStyle = warning ? "rgba(255,59,107,0.45)" : "rgba(18,34,74,0.72)";
      g.fill();
    }

    g.beginPath();
    g.moveTo(topPts[0].sx, topPts[0].sy);
    for (let i = 1; i <= segs; i++) g.lineTo(topPts[i].sx, topPts[i].sy);
    for (let i = 0; i <= segs; i++) g.lineTo(inPts[i].sx, inPts[i].sy);
    g.closePath();

    g.fillStyle = warning ? "rgba(255,59,107,0.28)" : rs.fill;
    g.strokeStyle = warning ? COL.crim : (isFalling ? COL.crimHi : rs.edge + "99");
    g.lineWidth = warning ? 2.2 : 1.3;
    g.fill();
    g.stroke();
    g.restore();
  }

  function drawRingFigure(g, fig, rs, t, cam) {
    const dt = t - fig.dt;
    const isFalling = dt >= 0;
    if (isFalling && dt > 1.70) return;

    let wx = fig.x, wy = fig.y, wz = 0, alpha = 1.0, rot = 0;
    if (isFalling) {
      wx += fig.vx * dt;
      wy += fig.vy * dt;
      wz = -620 * dt * dt + 42 * dt;
      alpha = clamp(1.0 - (dt - 0.55) / 1.05);
      rot = fig.spin * dt;
    } else {
      wz = Math.max(0, Math.sin(t * fig.sp + fig.ph)) * (fig.you ? 3.5 : 2.0);
    }

    const pt = proj3D(wx, wy, wz, cam);
    const sc = cam.z * pt.p * fig.h;
    const bodyH = 12.5 * sc;
    const headR = 3.2 * sc;

    g.save();
    g.globalAlpha = alpha;
    g.translate(pt.sx, pt.sy);
    if (rot !== 0) g.rotate(rot);

    if (fig.you) {
      const pulse = 0.5 + 0.5 * Math.sin(t * 7.5);
      g.strokeStyle = COL.cyan;
      g.lineWidth = Math.max(2, 2.4 * sc);
      g.beginPath(); g.ellipse(0, 0, (13 + 5 * pulse) * sc, (7 + 2.8 * pulse) * sc, 0, 0, Math.PI * 2); g.stroke();
      g.fillStyle = COL.cyanHi;
      g.beginPath();
      g.moveTo(-4.6 * sc, -1.5 * sc); g.lineTo(4.6 * sc, -1.5 * sc);
      g.lineTo(3.4 * sc, -bodyH * 0.85); g.lineTo(-3.4 * sc, -bodyH * 0.85);
      g.closePath(); g.fill();
      g.beginPath(); g.arc(0, -bodyH - headR * 0.7, headR * 1.18, 0, Math.PI * 2); g.fill();

      const tagY = -bodyH - headR * 2.5 - 24;
      const yTxt = SIM.youLabel || "YOU";
      const yPx = fitTextSize(g, yTxt, FONT_SANS, 210, 18, 12);
      g.font = `700 ${yPx}px ${FONT_SANS}`;
      const yPw = clamp(g.measureText(yTxt).width + 28, 84, 240);
      fillStrokeRRect(g, -yPw / 2, tagY - 15, yPw, 30, 15, "#051a2a", COL.cyan, 2.4);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = "#ffffff";
      g.fillText(yTxt, 0, tagY + 1);
      g.fillStyle = COL.cyan;
      g.beginPath(); g.moveTo(-6, tagY + 15); g.lineTo(6, tagY + 15); g.lineTo(0, tagY + 22); g.closePath(); g.fill();
      g.restore();
      return;
    }

    const fCol = isFalling ? COL.crimHi : rs.col;
    g.fillStyle = fCol;
    g.beginPath();
    g.moveTo(-2.8 * sc, 0); g.lineTo(2.8 * sc, 0);
    g.lineTo(2.1 * sc, -bodyH * 0.82); g.lineTo(-2.1 * sc, -bodyH * 0.82);
    g.closePath(); g.fill();
    g.beginPath(); g.arc(0, -bodyH - headR * 0.45, headR, 0, Math.PI * 2); g.fill();
    g.restore();
  }

  function drawRingsMode(g, t) {
    const tr = SIM.triggers;
    const cam = ringCameraState(t);
    const st = ringStageInfo(t);
    const isFinale = t >= tr.cta_t;

    // Damped shake on ring collapse / myth shatter
    let sx = 0, sy = 0;
    for (const ev of SIM.collapseEvents) {
      const dt = t - ev.t;
      if (dt >= 0 && dt < 0.22) {
        const u = 1 - dt / 0.22;
        sx += Math.sin(t * 95) * 6.0 * u;
        sy += Math.cos(t * 78) * 4.5 * u;
      }
    }

    g.save();
    g.translate(sx, sy);

    // Volumetric spotlight onto center YOU
    const spotP = proj3D(0, 0, 0, cam);
    const cg = g.createLinearGradient(spotP.sx, 210, spotP.sx, spotP.sy + 40);
    cg.addColorStop(0, "rgba(56,239,240,0.0)");
    cg.addColorStop(1, "rgba(56,239,240,0.18)");
    g.fillStyle = cg;
    g.beginPath();
    g.moveTo(spotP.sx - 44, 210); g.lineTo(spotP.sx + 44, 210);
    g.lineTo(spotP.sx + 160, spotP.sy + 26); g.lineTo(spotP.sx - 160, spotP.sy + 26);
    g.closePath(); g.fill();

    drawSeriesHeader(g, t, st.txt, st.col, st.bg, st.col);

    // Clip 3D stage strictly above subtitle box (y <= 1438)
    g.save();
    g.beginPath(); g.rect(0, 250, W, 1188); g.clip();

    // Sort & draw 3D wedges
    const wedgeList = SIM.wedges.map(w => {
      const rs = SIM.rings[w.r];
      const am = 0.5 * (w.a0 + w.a1) + cam.yaw;
      return { w, rs, depthKey: Math.sin(am) * (rs.rIn + rs.rOut) };
    }).sort((a, b) => a.depthKey - b.depthKey);

    for (const item of wedgeList) {
      drawRingWedge(g, item.w, item.rs, t, cam, isFinale);
    }

    // Concentric neon rims + Frame-0 radar wave
    for (let rid = 0; rid < SIM.rings.length; rid++) {
      const rs = SIM.rings[rid];
      const intact = isFinale || t < rs.dropT;
      if (!intact) continue;
      const p0 = proj3D(0, 0, 0, cam);
      g.strokeStyle = rs.edge;
      g.lineWidth = rid === SIM.rings.length - 1 ? 3.2 : 2.0;
      g.beginPath();
      g.ellipse(p0.sx, p0.sy, rs.rOut * cam.z * p0.p, rs.rOut * cam.z * cam.sq * p0.p, 0, 0, Math.PI * 2);
      g.stroke();
    }

    if (t < (SIM.rings[0].dropT || 4.0)) {
      const waveU = (t * 0.72 + 0.25) % 1.0;
      const p0 = proj3D(0, 0, 0, cam);
      const wr = 35 + waveU * 400;
      g.save();
      g.globalAlpha = (1 - waveU) * 0.75;
      g.strokeStyle = COL.cyanHi; g.lineWidth = 3.4;
      g.beginPath(); g.ellipse(p0.sx, p0.sy, wr * cam.z * p0.p, wr * cam.z * cam.sq * p0.p, 0, 0, Math.PI * 2); g.stroke();
      g.restore();
    }

    // Figures
    if (!isFinale) {
      const ca = Math.cos(cam.yaw), sa = Math.sin(cam.yaw);
      const sortedFigs = SIM.figures.map(f => ({ f, ry: f.x * sa + f.y * ca })).sort((a, b) => a.ry - b.ry);
      for (const item of sortedFigs) {
        const f = item.f;
        if (t - f.dt > 1.70) continue;
        drawRingFigure(g, f, SIM.rings[f.r], t, cam);
      }
    } else {
      const p0 = proj3D(0, 0, 0, cam);
      const rawLbl = String(SIM.youLabel || "YOU").replace(/\?+$/, "");
      const fTxt = `${rawLbl}?`;
      const yPx = fitTextSize(g, fTxt, FONT_SANS, 220, 19, 12);
      g.font = `700 ${yPx}px ${FONT_SANS}`;
      const fPw = clamp(g.measureText(fTxt).width + 30, 88, 250);
      fillStrokeRRect(g, p0.sx - fPw / 2, p0.sy - 18, fPw, 36, 18, "#051926", COL.cyan, 2.6);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      g.fillText(fTxt, p0.sx, p0.sy);
    }

    // Collapse callout banners
    for (const ev of SIM.collapseEvents) {
      const dt = t - ev.t;
      if (dt >= 0 && dt < 2.1 && !isFinale) {
        const popU = easeOutBack(dt / 0.28);
        const fadeOut = dt > 1.55 ? clamp(1 - (dt - 1.55) / 0.55) : 1.0;
        g.save();
        g.globalAlpha = fadeOut;
        g.translate(SPINE.cx, 1235 - dt * 16);
        g.scale(0.85 + 0.15 * popU, 0.85 + 0.15 * popU);
        fillStrokeRRect(g, -290, -40, 580, 82, 18, "rgba(6,11,26,0.92)", ev.col, 2.8);
        g.textAlign = "center"; g.textBaseline = "middle";
        g.fillStyle = ev.col;
        g.font = `700 ${fitTextSize(g, ev.txt, FONT_SANS, 540, 30, 18)}px ${FONT_SANS}`;
        g.fillText(ev.txt, 0, -10);
        g.fillStyle = COL.white;
        g.font = `700 ${fitTextSize(g, ev.sub, FONT_MONO, 540, 18, 13)}px ${FONT_MONO}`;
        g.fillText(ev.sub, 0, 22);
        g.restore();
      }
    }

    // Holographic Myth Dome before twist_t
    const td = SIM.twistDome;
    if (t >= td.gateT && t < td.twistT) {
      const u = easeOutCubic((t - td.gateT) / 0.28);
      const gy = 486;
      g.save(); g.globalAlpha = u;
      fillStrokeRRect(g, SPINE.cx - 310, gy - 50, 620, 102, 20, "rgba(12,26,48,0.92)", COL.cyan, 3.0);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyanHi; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("WHAT MOST PEOPLE ASSUME:", SPINE.cx, gy - 20);
      g.fillStyle = COL.gold;
      g.font = `700 ${fitTextSize(g, td.expLabel, FONT_SANS, 580, 36, 22)}px ${FONT_SANS}`;
      g.fillText(td.expLabel, SPINE.cx, gy + 18);
      g.restore();
    }

    // Shatter Shards
    for (const sh of SIM.shards) {
      const dt = t - sh.tStart;
      if (dt < 0 || dt > 1.25) continue;
      const alpha = clamp(1 - dt / 1.25);
      const x = sh.cx + sh.vx * dt;
      const y = sh.cy + sh.vy * dt + 520 * dt * dt;
      g.save();
      g.globalAlpha = alpha;
      g.translate(x, y);
      g.rotate(sh.rot0 + sh.vrot * dt);
      g.fillStyle = sh.col;
      g.beginPath();
      g.moveTo(0, -sh.sz); g.lineTo(sh.sz * 0.75, sh.sz * 0.65); g.lineTo(-sh.sz * 0.7, sh.sz * 0.45);
      g.closePath(); g.fill();
      g.restore();
    }

    g.restore(); // end clip

    // Finale saveable ladder
    if (isFinale && SIM.finaleLadder.length > 0) {
      drawRingsFinaleLadder(g, t);
    }

    g.restore();
  }

  function drawRingsFinaleLadder(g, t) {
    const tr = SIM.triggers;
    const uAll = easeOutCubic((t - tr.cta_t) / 0.50);
    const rows = SIM.finaleLadder;
    const cardX = SPINE.x, cardY = 720, cardW = SPINE.w;
    const rowH = Math.min(92, Math.floor(540 / Math.max(1, rows.length)));
    const cardH = 110 + rows.length * (rowH + 6);

    g.save();
    g.globalAlpha = uAll;
    g.translate(0, (1 - uAll) * 50);
    fillStrokeRRect(g, cardX, cardY, cardW, cardH, 24, "rgba(8,14,32,0.94)", "#2a3f70", 2.4);

    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = COL.soft; g.font = `700 16px ${FONT_MONO}`;
    g.fillText("TIER / LEVEL", cardX + 34, cardY + 32);
    g.textAlign = "right";
    g.fillText("GLOBAL SHARE", cardX + cardW - 34, cardY + 32);

    const rowStart = cardY + 56;
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const ru = easeOutCubic((t - tr.cta_t - i * 0.06) / 0.35);
      const ry = rowStart + i * (rowH + 6);
      g.save();
      g.globalAlpha = uAll * ru;
      fillStrokeRRect(
        g, cardX + 20, ry, cardW - 40, rowH - 6, 16,
        r.highlight ? "rgba(48,36,8,0.88)" : "rgba(13,22,46,0.84)",
        r.highlight ? COL.gold : "#38eff066",
        r.highlight ? 2.6 : 1.6
      );
      g.textAlign = "left";
      g.fillStyle = r.highlight ? COL.goldHi : COL.white;
      g.font = `700 ${fitTextSize(g, r.label, FONT_SANS, 340, 27, 16)}px ${FONT_SANS}`;
      g.fillText(r.label, cardX + 42, ry + (rowH - 6) / 2);

      if (r.tag) {
        g.textAlign = "center";
        g.fillStyle = r.highlight ? COL.cyan : COL.soft;
        g.font = `700 ${fitTextSize(g, r.tag, FONT_MONO, 210, 19, 13)}px ${FONT_MONO}`;
        g.fillText(r.tag, cardX + cardW * 0.56, ry + (rowH - 6) / 2);
      }

      g.textAlign = "right";
      g.fillStyle = r.highlight ? COL.gold : COL.cyan;
      g.font = `700 ${fitTextSize(g, r.value, FONT_MONO, 190, 25, 15)}px ${FONT_MONO}`;
      g.fillText(r.value, cardX + cardW - 40, ry + (rowH - 6) / 2);
      g.restore();
    }

    g.textAlign = "center";
    g.fillStyle = COL.mint;
    g.font = `700 19px ${FONT_MONO}`;
    g.fillText("SAVE THIS CHART  |  DROP YOURS BELOW", cardX + cardW / 2, cardY + cardH - 26);
    g.restore();
  }

  // -------------------------------------------------------------------------
  // Entrypoint & Frame Render
  // -------------------------------------------------------------------------
  window.initSim = function (cfg) {
    const rng = mulberry32(20261214);
    const stars = [];
    for (let i = 0; i < 72; i++) {
      stars.push({ x: rng() * W, y: rng() * H, r: 0.9 + rng() * 1.8, ph: rng() * 6.28, sp: 10 + rng() * 16 });
    }
    let shards = [];
    if (cfg.mode === "shafts") {
      const tc = clamp(cfg.twistCol, 0, 3) | 0;
      const x0 = SHAFTS_X[tc] + 8;
      const x1 = SHAFTS_X[tc] + SHAFT_W - 8;
      const yTop = FLOOR_Y - clamp(cfg.twistExpValue / Math.max(1e-6, cfg.maxValue), 0, 1) * (FLOOR_Y - (CEIL_Y + 56));
      shards = makeShards(cfg.triggers.twist_t, x0, x1, yTop, FLOOR_Y - 40, 46, 430, [COL.cyan, COL.gold, COL.white]);
    } else {
      shards = makeShards(cfg.triggers.twist_t, SPINE.cx - 260, SPINE.cx + 260, 440, 540, 50, 990, [COL.gold, COL.cyan, COL.white]);
    }
    SIM = { ...cfg, stars, shards };
  };

  window.renderFrameDataURL = function (fi, mime = "image/jpeg", q = 0.94) {
    const t = fi / SIM.fps;
    drawChromeBase(ctx, t);
    if (SIM.mode === "shafts") {
      drawShaftsMode(ctx, t);
    } else {
      drawRingsMode(ctx, t);
    }
    drawSubtitlePill(ctx, t, activeSubtitle(t));
    drawSourceFooter(ctx);
    return c.toDataURL(mime, q);
  };
})();
</script>
</body>
</html>
"""


def data_url_to_bytes(du: str) -> bytes:
    return base64.b64decode(du.split(",", 1)[1])


def data_url_to_rgb(du: str) -> np.ndarray:
    img = Image.open(io.BytesIO(data_url_to_bytes(du))).convert("RGB")
    return np.asarray(img)


def render_arena_episode(spec_path: Path, out_video: Path | None = None, qa_arg: str = "") -> Path:
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = str(spec.get("slug") or spec_path.stem)
    arena = spec.get("arena")
    if not isinstance(arena, dict):
        raise ValueError(f"Spec {spec_path} is missing 'arena' config block.")

    mode = str(arena.get("mode", "shafts")).strip().lower()
    if mode not in ("shafts", "rings"):
        raise ValueError(f"Unsupported arena mode {mode!r} in {spec_path} (expected 'shafts' or 'rings').")

    beats = [str(b).strip() for b in arena.get("narration_beats", []) if str(b).strip()]
    if len(beats) < 3:
        raise ValueError(f"Spec {spec_path} needs >= 3 narration_beats in 'arena'.")

    raw_gaps = arena.get("beat_gaps")
    if isinstance(raw_gaps, list) and raw_gaps:
        beat_gaps = [float(g) for g in raw_gaps]
    else:
        beat_gaps = [0.26] * (len(beats) - 1)

    voice_name = str(spec.get("voice", VOICE))
    voice_rate = str(spec.get("voice_rate", VOICE_RATE))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_video.resolve() if out_video else (OUT_DIR / f"{slug}.mp4")
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    qa_dir = OUT_DIR / f"qa_{slug}"
    qa_dir.mkdir(parents=True, exist_ok=True)

    print(f"[arena_v2] Synthesizing {voice_rate} {voice_name} voiceover + WordBoundary cues ({len(beats)} beats)...")
    voice, beat_windows, _beat_words, subtitles, total_dur = build_voice_and_subtitles(
        slug=slug,
        beats=beats,
        beat_gaps=beat_gaps,
        voice_name=voice_name,
        voice_rate=voice_rate,
    )
    if not (32.0 <= total_dur <= 48.0):
        print(f"[arena_v2] Warning: duration {total_dur:.2f}s outside target 32.0-48.0s window (proceeding cleanly).")

    if mode == "shafts":
        sim_cfg, events, triggers = build_shafts_sim(spec, arena, beat_windows, subtitles, total_dur)
    else:
        sim_cfg, events, triggers = build_rings_sim(spec, arena, beat_windows, subtitles, total_dur)

    total_frames = int(round(total_dur * FPS))
    print(f"[arena_v2] Mode={mode} | Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    qa_targets = {
        min(total_frames - 1, max(0, int(round(0.10 * FPS)))): "qa_01_frame0.png",
        min(total_frames - 1, max(0, int(round(min(4.2, total_dur * 0.14) * FPS)))): "qa_02_early.png",
        min(total_frames - 1, max(0, int(round((triggers["twist_t"] + 0.16) * FPS)))): "qa_03_shatter.png",
        min(total_frames - 1, max(0, int(round((triggers["cta_t"] + 0.45) * FPS)))): "qa_04_finale_cta.png",
    }

    launch_kw: dict[str, Any] = {"headless": True, "args": ["--no-sandbox", "--disable-gpu"]}
    if CHROME_PATH:
        launch_kw["executable_path"] = CHROME_PATH

    print(f"[arena_v2] Launching headless Chromium ({CHROME_PATH or 'playwright'})...")
    with sync_playwright() as p:
        browser = p.chromium.launch(**launch_kw)
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        page.set_content(HTML_TEMPLATE)
        page.evaluate("async () => { await document.fonts.ready; }")
        page.evaluate("cfg => window.initSim(cfg)", sim_cfg)

        if qa_arg:
            if qa_arg.strip().lower() == "auto":
                pts = sorted(qa_targets.items())
            else:
                pts = [
                    (min(total_frames - 1, max(0, int(round(float(x) * FPS)))), f"t{float(x):05.2f}.png")
                    for x in qa_arg.split(",")
                    if x.strip()
                ]
            for fi, fname in pts:
                du = page.evaluate("fi => window.renderFrameDataURL(fi, 'image/png', 1.0)", fi)
                out_png = qa_dir / fname
                out_png.write_bytes(data_url_to_bytes(du))
                print(f"  saved QA -> {out_png} (t={fi / FPS:.2f}s)")
            browser.close()
            # Still generate thumbnail & metadata on QA runs for convenience
            thumb_spec = _prepare_thumbnail_spec(spec)
            render_short.render_thumbnail(thumb_spec, out_mp4)
            render_short.write_metadata_file(spec, out_mp4)
            return out_mp4

        print("[arena_v2] Mixing 48 kHz stereo audio...")
        master_audio = synthesize_mix(voice, mode, events, triggers)
        pad = (-master_audio.shape[1]) % 1024
        if pad:
            master_audio = np.pad(master_audio, ((0, 0), (0, pad)))
        master_audio = np.nan_to_num(master_audio).astype(np.float32)

        print(f"[arena_v2] Encoding {WIDTH}x{HEIGHT} H.264 + 48 kHz stereo AAC -> {out_mp4} ...")
        cont = av.open(str(out_mp4), mode="w", options={"movflags": "faststart"})
        vs = cont.add_stream("libx264", rate=FPS)
        vs.width, vs.height, vs.pix_fmt = WIDTH, HEIGHT, "yuv420p"
        vs.options = {"crf": "18", "preset": "medium", "profile": "high"}
        as_ = cont.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
        as_.bit_rate = 192000

        for fi in range(total_frames):
            du = page.evaluate("fi => window.renderFrameDataURL(fi, 'image/jpeg', 0.94)", fi)
            rgb = data_url_to_rgb(du)
            if fi in qa_targets:
                Image.fromarray(rgb).save(qa_dir / qa_targets[fi])
            vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
            for pkt in vs.encode(vf):
                cont.mux(pkt)
            if (fi + 1) % 180 == 0 or fi == total_frames - 1:
                print(f"  rendered {fi + 1}/{total_frames} frames")

        for pkt in vs.encode(None):
            cont.mux(pkt)

        for s0 in range(0, master_audio.shape[1], 1024):
            chunk = np.ascontiguousarray(master_audio[:, s0 : s0 + 1024])
            af = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
            af.sample_rate = SAMPLE_RATE
            af.pts = s0
            for pkt in as_.encode(af):
                cont.mux(pkt)
        for pkt in as_.encode(None):
            cont.mux(pkt)

        cont.close()
        browser.close()

    thumb_spec = _prepare_thumbnail_spec(spec)
    thumb_path = render_short.render_thumbnail(thumb_spec, out_mp4)
    meta_path = render_short.write_metadata_file(spec, out_mp4)
    mb = out_mp4.stat().st_size / (1024 * 1024)
    print(f"[arena_v2] DONE -> {out_mp4} ({mb:.2f} MB, {total_dur:.2f}s)")
    print(f"[arena_v2] Thumbnail: {thumb_path}")
    print(f"[arena_v2] Metadata:  {meta_path}")
    return out_mp4


def _prepare_thumbnail_spec(spec: dict[str, Any]) -> dict[str, Any]:
    import copy

    sp = copy.deepcopy(spec)
    th = sp.get("thumbnail")
    if isinstance(th, dict) and "hero_segments" in th:
        segs = th.get("hero_segments")
        if isinstance(segs, list):
            norm: list[list[str]] = []
            for seg in segs:
                if isinstance(seg, dict):
                    norm.append([str(seg.get("text", "")), str(seg.get("color", "white"))])
                elif isinstance(seg, (list, tuple)) and len(seg) >= 2:
                    norm.append([str(seg[0]), str(seg[1])])
            tot = sum(len(s[0]) for s in norm)
            if not norm or tot > 11:
                th.pop("hero_segments", None)
            else:
                th["hero_segments"] = norm
        else:
            th.pop("hero_segments", None)
    return sp


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a MovingData v2 Glass-Arena Short/Reel.")
    parser.add_argument("--spec", required=True, help="Path to episode JSON spec with arena config")
    parser.add_argument("--out", default=None, help="Optional output MP4 path (defaults to output/<slug>.mp4)")
    parser.add_argument("--qa", default="", help="'auto' for 4 keyframe PNGs or comma timestamps")
    args = parser.parse_args()

    out_path = Path(args.out) if args.out else None
    render_arena_episode(Path(args.spec).resolve(), out_video=out_path, qa_arg=args.qa)


if __name__ == "__main__":
    main()
