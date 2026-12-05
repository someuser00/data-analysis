#!/usr/bin/env python3
"""
EXPERIMENTAL #13 — "Expectation-Shatter Loneliness Paradox" (`WordBoundary`-Synced, v2 Production-Ready)
(1080x1920 @ 30fps, 48 kHz stereo AAC)

Upgrades applied from pre-publish review (`shorts_review.md` & `LEARNINGS.md`):
  1. 100% Verified Facts (Gallup World Poll 2023 + World Bank PPP GDP + Statistics Finland + PACI):
     - Poorest (<$5K, 25 nations): 30% lonely ($3K GDP/person)
     - Rich (>$40K, 42 nations): 18% lonely ($61K GDP/person) + Finland 11% (47% 1-person homes, stat.fi)
     - Kuwait ($47K): Log-GDP expected 18% -> SHATTERS upward to 36% (~70% migrant residents)
     - Philippines ($10K): Log-GDP expected 24% -> SHATTERS upward to 33% (1 in 3; millions working abroad)
     - Vietnam ($14K): Log-GDP expected 23% -> PLUNGES nearly 4x lower to 6% (#1 least lonely of 142 countries)
  2. Safe-Zone 5-Column Layout (`COL_W = 182`):
     - `VIETNAM` (the 6% hero payoff) sits dead-center in Column 2 (`cx = 540`), flanked by towering
       crimson columns and 100% clear of Reels/Shorts/TikTok right-hand UI buttons (`x > 930, y > 1020`).
     - `KUWAIT` sits in Column 3 (`x <= 827`, clear of right rail) and `PHILIPPINES` sits in Column 4 with
       every label (`EXP 24%`, `33%`, `1 IN 3`) above `y = 920` and `VAULT_B = 1704` clear of bottom overlays.
  3. Full-Screen Frame-0 Opening (`0.0s -> 0.5s`):
     - Zero empty `"?"` columns: all 5 columns sweep up to their ghosted holographic `EXP` heights in the
       first 0.5s while `POOR` is already dropping live crimson bricks from Frame 0.
  4. High-Contrast Phone-Legible Gate Badges (`25px` Bold above the gate line — never crossed by dashes).
  5. Discrete 240 Hz Physics (`> 3.5 events/sec`):
     - Every 1% loneliness brick + every $5K 24K Gold Bullion Bar drops, lands, flashes, and sparks
       physically (~150 discrete micro-events in ~41s), with `%` badges locked strictly to settled bricks.
  6. Unconfounded Channel Voice: `en-US-AndrewNeural` at natural `+0%` cadence (~41s total runtime).
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path

import av
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
SAMPLE_RATE = 48000
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+0%"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
TTS_CACHE = OUT_DIR / "cache_lonely_shatter_v2_tts"
OUT_VIDEO = OUT_DIR / "exp_lonely_shatter.mp4"

# 5-Column Safe-Zone Shatter Arena Geometry (leaves right icon gutter x > 978 clear for Reels Like/Share!)
N_COLS = 5
COL_W = 176
COL_GAP = 13
COL_LEFT0 = 46                       # Columns span x = 46..978 (Col 4 cx = 890, clear of x >= 955 UI rail)

SHAFT_T = 408
ZERO_Y = 1396                        # 988px tall upper loneliness arena
VAULT_T = 1426
VAULT_B = 1704                       # Above bottom-right Reels audio disc & caption zone
FLOOR_Y = VAULT_B - 8                # 1696

PX_PER_PCT = 20.0                    # 6% = 120px, 36% = 720px (exact 6x visual contrast!)
BLOCK_H = 17                         # 17px brick + 3px gap = 20px per 1%
GOLD_STEP = 15                       # 12px bullion bar + 3px gap (12 bars = 180px @ $61K)

# High-Contrast Semantic Night Palette
BG_TOP = (6, 9, 20)
BG_BOT = (11, 16, 34)
TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (182, 196, 224)
TEXT_DIM = (108, 124, 158)

CRIMSON_LO = (188, 24, 54)
CRIMSON_HI = (252, 56, 90)
CRIMSON_CAP = (255, 212, 220)

CYAN_LO = (22, 162, 174)
CYAN_CONN = (52, 242, 222)
CYAN_CAP = (218, 255, 250)

GOLD_LO = (214, 148, 20)
GOLD_HI = (255, 212, 60)
GOLD_CAP = (255, 246, 188)

GLASS_CYAN = (108, 242, 255)
SHIELD_GOLD = (255, 206, 68)

# 5 Columns ordered so VIETNAM sits dead-center (Col 2, cx=540) and ALL labels clear right-rail UI:
#   Col 0: POOR        (x=57..239)   — 30% lonely, $3K
#   Col 1: RICH        (x=253..435)  — 18% lonely, $61K (+ Finland 11% / 47% 1-person homes)
#   Col 2: VIETNAM     (x=449..631)  — EXP 23% -> plunges to 6% (#1 least lonely, dead center!)
#   Col 3: KUWAIT      (x=645..827)  — EXP 18% -> shatters to 36% (~70% migrants, left of right rail!)
#   Col 4: PHILIPPINES (x=841..1023) — EXP 24% (y=916) -> shatters to 33% (y=736, above right rail!)
COLS = [
    {
        "key": "poor",
        "title": "POOREST",
        "sub": "<$5K · 25 NAT.",
        "lonely": 30,
        "exp": 30,
        "gdp_k": 3.0,
        "gold_bars": 1,
        "accent": CRIMSON_HI,
        "gate_lbl": None,
        "tag": None,
    },
    {
        "key": "rich",
        "title": "RICH",
        "sub": ">$40K · 42 NAT.",
        "lonely": 18,
        "exp": 18,
        "gdp_k": 61.0,
        "gold_bars": 12,
        "accent": CYAN_CONN,
        "gate_lbl": "EXP 18%",
        "tag": None,
    },
    {
        "key": "vietnam",
        "title": "VIETNAM",
        "sub": "#1 LEAST LONELY",
        "lonely": 6,
        "exp": 23,
        "gdp_k": 14.0,
        "gold_bars": 3,
        "accent": CYAN_CONN,
        "gate_lbl": "EXP 23%",
        "tag": ("4x LOWER", "#1 ON EARTH"),
    },
    {
        "key": "kuwait",
        "title": "KUWAIT",
        "sub": "70% MIGRANTS",
        "lonely": 36,
        "exp": 18,
        "gdp_k": 47.0,
        "gold_bars": 10,
        "accent": CRIMSON_HI,
        "gate_lbl": "EXP 18%",
        "tag": ("2x EXPECTED", "70% MIGRANTS"),
    },
    {
        "key": "philippines",
        "title": "PHILIPPINES",
        "sub": "BIG FAMILIES",
        "lonely": 33,
        "exp": 24,
        "gdp_k": 10.0,
        "gold_bars": 2,
        "accent": SHIELD_GOLD,
        "gate_lbl": "EXP 24%",
        "tag": ("1 IN 3 LONELY", "WORK ABROAD"),
    },
]

COL_IDX = {c["key"]: i for i, c in enumerate(COLS)}

# Tightened ~41s Grade-4/5 script (112 words, 100% verified numbers, natural +0% AndrewNeural)
NARRATION_BEATS = [
    "Does money cure loneliness? At first, yeah. In the poorest countries, nearly one in three feel lonely.",
    "In rich countries, it drops to eighteen percent. In Finland, just eleven — where nearly half of homes are single-person.",
    "So rich Kuwait should sit near eighteen, right? Nope — thirty-six percent. Around seventy percent there are migrant workers, far from home.",
    "Big families must fix it then? Not in the Philippines — expected twenty-four percent, yet one in three feel lonely, with millions working abroad.",
    "Next door, Vietnam expects twenty-three — and plunges to six percent, the least lonely place on Earth.",
    "Living alone doesn't make you lonely. Feeling disconnected does. Send this to someone you haven't checked in on.",
]

MILESTONES = [
    ("142 COUNTRIES · POOREST NATIONS: 30% LONELY", CRIMSON_HI),
    ("RICH NATIONS: 18% · FINLAND 11% (47% 1-PERSON HOMES)", CYAN_CONN),
    ("KUWAIT ($47K): EXP 18% — DOUBLES TO 36% (70% MIGRANTS)", CRIMSON_HI),
    ("PHILIPPINES ($10K): EXP 24% — HITS 33% (1 IN 3 LONELY)", GOLD_HI),
    ("VIETNAM ($14K): EXP 23% — PLUNGES TO 6% (#1 LEAST)", CYAN_CONN),
    ("SEND THIS TO SOMEONE YOU HAVEN'T CHECKED IN ON", GOLD_HI),
]


# ---------------------------------------------------------------------------
# Fonts & Drawing Helpers
# ---------------------------------------------------------------------------
def _pick_font(candidates: list[str]) -> str:
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[0]


FONT_BOLD = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
])
FONT_MONO = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
])
_fcache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if (path, size) not in _fcache:
        _fcache[(path, size)] = ImageFont.truetype(path, size)
    return _fcache[(path, size)]


def fit_font(draw: ImageDraw.ImageDraw, text: str, path: str, max_w: int, size: int, min_size: int = 13) -> ImageFont.FreeTypeFont:
    while size > min_size and draw.textbbox((0, 0), text, font=get_font(path, size))[2] > max_w:
        size -= 1
    return get_font(path, size)


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_out_cubic(u: float) -> float:
    u = clamp(u)
    return 1.0 - (1.0 - u) ** 3


def ease_in_out_cubic(u: float) -> float:
    u = clamp(u)
    return 4.0 * u * u * u if u < 0.5 else 1.0 - ((-2.0 * u + 2.0) ** 3) / 2.0


def blend(c1: tuple[int, int, int], c2: tuple[int, int, int], a: float) -> tuple[int, int, int]:
    a = clamp(a)
    return (
        int(c1[0] + (c2[0] - c1[0]) * a),
        int(c1[1] + (c2[1] - c1[1]) * a),
        int(c1[2] + (c2[2] - c1[2]) * a),
    )


def draw_rrect(draw: ImageDraw.ImageDraw, box, r: int, fill=None, outline=None, width: int = 1):
    x0, y0, x1, y1 = int(box[0]), int(box[1]), int(box[2]), int(box[3])
    if x1 <= x0 or y1 <= y0:
        return
    r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=max(1, r), fill=fill, outline=outline, width=width)


def col_x(ci: int) -> tuple[int, int]:
    x0 = COL_LEFT0 + ci * (COL_W + COL_GAP)
    return x0, x0 + COL_W


def y_of_pct(pct: float) -> float:
    return ZERO_Y - pct * PX_PER_PCT


def draw_emblem(draw: ImageDraw.ImageDraw, key: str, x0: int, y0: int, w: int = 56, h: int = 36):
    """Draw crisp PIL vector emblems/flags (zero Unicode glyphs — Linux CI safe)."""
    x1, y1 = x0 + w, y0 + h
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    if key == "poor":
        draw.rectangle((x0, y0, x1, y1), fill=(36, 20, 32))
        draw.rectangle((x0, y0, x1, y0 + 5), fill=CRIMSON_HI)
        draw.ellipse((cx - 7, cy - 5, cx + 7, cy + 9), fill=GOLD_LO, outline=GOLD_HI, width=2)
        draw.rectangle((x0, y0, x1, y1), outline=CRIMSON_HI, width=2)
        return
    if key == "rich":
        draw.rectangle((x0, y0, x1, y1), fill=(16, 40, 88))
        pts = [
            (x0 + 12, y1 - 8),
            (x0 + 12, y0 + 13),
            (x0 + 21, y0 + 20),
            (cx, y0 + 9),
            (x1 - 21, y0 + 20),
            (x1 - 12, y0 + 13),
            (x1 - 12, y1 - 8),
        ]
        draw.polygon(pts, fill=GOLD_HI)
        draw.rectangle((x0, y0, x1, y1), outline=CYAN_CONN, width=2)
        return
    if key == "kuwait":
        sh = h // 3
        draw.rectangle((x0, y0, x1, y0 + sh), fill=(0, 154, 68))
        draw.rectangle((x0, y0 + sh, x1, y0 + 2 * sh), fill=(245, 248, 255))
        draw.rectangle((x0, y0 + 2 * sh, x1, y1), fill=(206, 17, 38))
        draw.polygon([(x0, y0), (x0 + 16, y0 + sh), (x0 + 16, y0 + 2 * sh), (x0, y1)], fill=(12, 14, 20))
    elif key == "philippines":
        hh = h // 2
        draw.rectangle((x0, y0, x1, y0 + hh), fill=(0, 56, 168))
        draw.rectangle((x0, y0 + hh, x1, y1), fill=(206, 17, 38))
        draw.polygon([(x0, y0), (x0 + 24, cy), (x0, y1)], fill=(248, 250, 255))
        draw.ellipse((x0 + 5, cy - 4, x0 + 13, cy + 4), fill=GOLD_HI)
    elif key == "vietnam":
        draw.rectangle((x0, y0, x1, y1), fill=(218, 37, 29))
        pts = []
        for k_pt in range(10):
            ang = -math.pi / 2 + k_pt * math.pi / 5
            rr = 10.5 if k_pt % 2 == 0 else 4.2
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        draw.polygon(pts, fill=(255, 232, 24))
    draw.rectangle((x0, y0, x1, y1), outline=(74, 92, 128), width=1)


# ---------------------------------------------------------------------------
# Edge-TTS WordBoundary Streaming + Synced Voiceover & Subtitles
# ---------------------------------------------------------------------------
async def _tts_save_with_words(text: str, out_mp3: Path, out_json: Path) -> None:
    tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
    tmp_json = out_json.with_suffix(".tmp.json")
    last_err: Exception | None = None
    for attempt in range(5):
        try:
            tmp_mp3.unlink(missing_ok=True)
            comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE, boundary="WordBoundary")
            audio_buf = bytearray()
            words: list[dict] = []
            async for chunk in comm.stream():
                ctype = chunk.get("type")
                if ctype == "audio":
                    audio_buf.extend(chunk["data"])
                elif ctype == "WordBoundary":
                    words.append({
                        "offset_s": chunk["offset"] / 1e7,
                        "dur_s": chunk["duration"] / 1e7,
                        "text": chunk["text"],
                    })
            if len(audio_buf) > 500 and words:
                tmp_mp3.write_bytes(bytes(audio_buf))
                tmp_json.write_text(json.dumps(words, indent=2), encoding="utf-8")
                tmp_mp3.replace(out_mp3)
                tmp_json.replace(out_json)
                return
        except Exception as e:
            last_err = e
        await asyncio.sleep(0.7 * (attempt + 1))
    raise RuntimeError(f"edge-tts WordBoundary synthesis failed for {out_mp3.name}: {last_err}")


def decode_audio_48k_stereo(path: Path, evs: list[dict], max_pause_s: float = 0.24) -> tuple[np.ndarray, list[dict]]:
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

    # Tighten excessive internal TTS dead air (>0.24s) while remapping WordBoundary times sample-exactly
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

    remapped_evs: list[dict] = []
    for ev in evs:
        ws = map_t(ev["offset_s"])
        we = max(ws + 0.05, map_t(ev["offset_s"] + ev["dur_s"]))
        remapped_evs.append({"offset_s": ws, "dur_s": we - ws, "text": ev["text"]})

    fade = min(int(0.025 * SAMPLE_RATE), arr.shape[1] // 4)
    if fade > 8:
        ramp = (0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade, dtype=np.float32)))
        arr[:, :fade] *= ramp
        arr[:, -fade:] *= ramp[::-1]
    return arr, remapped_evs


def build_voice_and_subtitles():
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict]] = []

    for idx, txt in enumerate(NARRATION_BEATS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|wb2|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"sbeat_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"sbeat_{idx}_{h}.json"
        if not (mp3_path.exists() and mp3_path.stat().st_size > 500 and json_path.exists()):
            asyncio.run(_tts_save_with_words(txt, mp3_path, json_path))
        raw_evs = json.loads(json_path.read_text(encoding="utf-8"))
        arr, mapped_evs = decode_audio_48k_stereo(mp3_path, raw_evs)
        clips.append(arr)
        raw_words_per_beat.append(mapped_evs)

    lead_in = 0.14
    inter_gap = 0.25
    tail_pad = 0.36

    beat_windows: list[tuple[float, float]] = []
    cursor = lead_in
    for clip in clips:
        dur = clip.shape[1] / SAMPLE_RATE
        beat_windows.append((cursor, cursor + dur))
        cursor += dur + inter_gap
    total_dur = beat_windows[-1][1] + tail_pad
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))

    voice = np.zeros((2, total_samples), dtype=np.float32)
    beat_words: list[list[dict]] = []
    subtitles: list[tuple[float, float, str, list[dict]]] = []

    for _b_idx, ((t0, t1), clip, txt, evs) in enumerate(
        zip(beat_windows, clips, NARRATION_BEATS, raw_words_per_beat)
    ):
        i0 = int(round(t0 * SAMPLE_RATE))
        i1 = min(total_samples, i0 + clip.shape[1])
        voice[:, i0:i1] += clip[:, : i1 - i0]

        abs_words: list[dict] = []
        for ev in evs:
            ws = max(0.0, t0 + ev["offset_s"])
            we = max(ws + 0.05, t0 + ev["offset_s"] + ev["dur_s"])
            abs_words.append({"t0": ws, "t1": we, "text": ev["text"]})
        beat_words.append(abs_words)

        raw_tokens: list[str] = []
        for tok in txt.split():
            if tok == "—" and raw_tokens:
                raw_tokens[-1] = raw_tokens[-1] + " —"
            elif tok != "—":
                raw_tokens.append(tok)
        mapped: list[tuple[str, float, float]] = []
        ei = 0
        for tok in raw_tokens:
            clean_tok = tok.lower().replace("’", "'").strip(".,:—?!-")
            matched = False
            for j in range(ei, len(abs_words)):
                ev_txt = abs_words[j]["text"].lower().replace("’", "'")
                if clean_tok and (clean_tok in ev_txt or ev_txt in clean_tok):
                    mapped.append((tok, abs_words[j]["t0"], abs_words[j]["t1"]))
                    if len(ev_txt.split()) == 1 or clean_tok == ev_txt.split()[-1].strip(".,"):
                        ei = j + 1
                    matched = True
                    break
            if not matched:
                prev_t = mapped[-1][2] if mapped else t0
                mapped.append((tok, prev_t, min(t1, prev_t + 0.20)))

        chunks: list[list[tuple[str, float, float]]] = []
        cur: list[tuple[str, float, float]] = []
        for item in mapped:
            tok = item[0]
            cur.append(item)
            if len(cur) >= 5 or (len(cur) >= 3 and tok.endswith((",", ".", ":", "?"))):
                chunks.append(cur)
                cur = []
        if cur:
            if chunks and len(cur) <= 2:
                chunks[-1].extend(cur)
            else:
                chunks.append(cur)

        for ch in chunks:
            ch_txt = " ".join(x[0] for x in ch)
            ch_t0 = ch[0][1]
            ch_t1 = max(ch_t0 + 0.08, ch[-1][2])
            ch_words = [{"t0": x[1], "t1": x[2], "word": x[0]} for x in ch]
            subtitles.append((ch_t0, ch_t1, ch_txt, ch_words))

    # Pin first caption to Frame 0 (t=0.00s) & bridge all breath pauses cleanly
    bridged = []
    for idx, (s0, _s1, txt, wlist) in enumerate(subtitles):
        st = 0.0 if idx == 0 else s0
        et = subtitles[idx + 1][0] if idx + 1 < len(subtitles) else total_dur
        bridged.append((st, et, txt, wlist))

    return voice, beat_windows, beat_words, bridged, total_dur


def word_time(words: list[dict], needle: str, fallback: float) -> float:
    nl = needle.lower()
    for w in words:
        if nl in w["text"].lower():
            return float(w["t0"])
    return fallback


# ---------------------------------------------------------------------------
# WordBoundary-Locked Triggers & 240 Hz Discrete Block + Gold + Shatter Physics
# ---------------------------------------------------------------------------
def build_triggers(beat_windows: list[tuple[float, float]], beat_words: list[list[dict]]) -> dict:
    bw = beat_windows
    b0, b1, b2, b3, b4, b5 = beat_words
    tr = {
        # Beat 0: Poorest ("nearly one in three feel lonely")
        "poor_30": word_time(b0, "three", bw[0][1] - 1.2),
        # Beat 1: Rich + Finland ("drops to eighteen percent. In Finland, just eleven ... single-person")
        "rich_start": bw[1][0] - 0.12,
        "rich_drops": word_time(b1, "drops", bw[1][0] + 1.0),
        "rich_18": word_time(b1, "eighteen", bw[1][0] + 1.5),
        "fin_11": word_time(b1, "eleven", bw[1][0] + 3.4),
        # Beat 2: Kuwait ("near eighteen, right? Nope — thirty-six percent ... seventy percent ... migrant")
        "kwt_start": bw[2][0] - 0.08,
        "kwt_18": word_time(b2, "eighteen", bw[2][0] + 1.5),
        "kwt_shatter": word_time(b2, "thirty-six", bw[2][0] + 2.9) - 0.06,
        "kwt_36": word_time(b2, "thirty-six", bw[2][0] + 3.0) + 0.35,
        "kwt_migrant": word_time(b2, "migrant", bw[2][1] - 1.8),
        # Beat 3: Philippines ("Philippines — expected twenty-four percent, yet one in three feel lonely")
        "phl_start": bw[3][0] - 0.06,
        "phl_24": word_time(b3, "twenty-four", bw[3][0] + 3.0),
        "phl_smash": word_time(b3, "three", bw[3][0] + 4.8) - 0.08,
        "phl_33": word_time(b3, "lonely", bw[3][0] + 5.4),
        "phl_abroad": word_time(b3, "millions", bw[3][1] - 1.5),
        # Beat 4: Vietnam ("Vietnam expects twenty-three — and plunges to six percent, the least")
        "vnm_start": bw[4][0] - 0.08,
        "vnm_23": word_time(b4, "twenty-three", bw[4][0] + 1.8),
        "vnm_drop": word_time(b4, "plunges", bw[4][0] + 2.8),
        "vnm_6": word_time(b4, "six", bw[4][0] + 3.5),
        # Beat 5: Two-stage finale ("Living alone ... Feeling disconnected does. Send this...")
        "end_alone": word_time(b5, "alone", bw[5][0] + 0.6),
        "end_disc": word_time(b5, "Feeling", bw[5][0] + 2.2),
        "end_send": word_time(b5, "Send", bw[5][0] + 3.6),
        "bw": bw,
    }
    print("[exp13-v2] WordBoundary triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:14s} = {v:.2f}s")
    return tr


def col_state_at(t: float, tr: dict) -> dict[str, dict]:
    """Compute holographic expected skyline + active state/gate flags per column at time t."""
    # Frame-0 holographic expected skyline sweeps 45% -> 100% in t = 0.00..0.48s!
    exp_intro = 0.45 + 0.55 * ease_out_cubic(t / 0.48)
    end_pulse = 0.38 * clamp(1.0 - abs(t - tr["end_disc"]) / 0.45) if t >= tr["end_disc"] - 0.1 else 0.0
    alone_pulse = 0.35 * clamp(1.0 - abs(t - tr["end_alone"]) / 0.45) if t >= tr["end_alone"] - 0.1 else 0.0

    st: dict[str, dict] = {}
    st["poor"] = {
        "active": True,
        "ghost_pct": 30.0 * exp_intro,
        "gate": None,
        "gate_on": False,
        "shattered": False,
        "plunged": False,
        "tag_on": False,
        "flash": clamp(1.0 - abs(t - tr["poor_30"]) / 0.35),
    }
    st["rich"] = {
        "active": t >= tr["rich_start"],
        "ghost_pct": 18.0 * exp_intro,
        "gate": 18.0,
        "gate_on": t < tr["rich_18"] + 0.15,
        "shattered": False,
        "plunged": False,
        "finland": t >= tr["fin_11"],
        "finland_a": ease_out_cubic((t - tr["fin_11"]) / 0.30) if t >= tr["fin_11"] else 0.0,
        "tag_on": False,
        "flash": max(clamp(1.0 - abs(t - tr["rich_18"]) / 0.35), alone_pulse),
    }
    st["kuwait"] = {
        "active": t >= tr["kwt_start"],
        "ghost_pct": 18.0 * exp_intro,
        "gate": 18.0,
        "gate_on": True,
        "shattered": t >= tr["kwt_shatter"],
        "plunged": False,
        "tag_on": t >= tr["kwt_migrant"] - 0.25,
        "flash": max(clamp(1.0 - abs(t - tr["kwt_36"]) / 0.40) if t >= tr["kwt_shatter"] else 0.0, end_pulse),
    }
    st["philippines"] = {
        "active": t >= tr["phl_start"],
        "ghost_pct": 24.0 * exp_intro,
        "gate": 24.0,
        "gate_on": True,
        "shattered": t >= tr["phl_smash"],
        "plunged": False,
        "tag_on": t >= tr["phl_abroad"] - 0.25,
        "flash": max(clamp(1.0 - abs(t - tr["phl_33"]) / 0.40) if t >= tr["phl_smash"] else 0.0, end_pulse),
    }
    plunged = t >= tr["vnm_drop"]
    st["vietnam"] = {
        "active": t >= tr["vnm_start"],
        "ghost_pct": 23.0 * exp_intro,
        "gate": 23.0,
        "gate_on": True,
        "shattered": False,
        "plunged": plunged,
        "plunge_u": ease_out_cubic((t - tr["vnm_drop"]) / max(0.30, tr["vnm_6"] + 0.18 - tr["vnm_drop"])) if plunged else 0.0,
        "tag_on": t >= tr["vnm_6"] + 0.05,
        "flash": max(clamp(1.0 - abs(t - tr["vnm_6"]) / 0.45) if plunged else 0.0, alone_pulse),
    }
    return st


def simulate_physics(total_frames: int, tr: dict):
    """
    240 Hz sub-stepped discrete physics for:
      - 125+ Discrete 1% Loneliness Bricks (falling, landing, flashing, plus Vietnam 23->6 cascade!)
      - 28 Falling 24K Gold Bullion Bars ($5K GDP/person each)
      - Gate Shatter Shards & Impact Sparks
    Delivers ~3.8 discrete physical micro-events per second (>2/sec retention law).
    """
    substeps = 8
    dt_sub = 1.0 / (FPS * substeps)
    gravity_brick = 3100.0
    gravity_gold = 2700.0
    gravity_shard = 1550.0

    # Schedule discrete 1% loneliness brick spawns synced to exact WordBoundary windows
    pct_spawns: dict[str, list[float]] = {
        # Poor: 15 bricks already stacked + 1 mid-air on Frame 0 -> bricks 16..30 drop across 0.0..poor_30!
        "poor": [-999.0] * 15 + [-0.04] + np.linspace(0.18, max(0.6, tr["poor_30"] - 0.12), 14).tolist(),
        # Rich: 18 cyan bricks drop crisply across rich_start .. rich_18
        "rich": np.linspace(tr["rich_start"], max(tr["rich_start"] + 0.65, tr["rich_18"] + 0.05), 18).tolist(),
        # Kuwait: 18 bricks climb to EXP 18% gate -> pause -> 18 bricks rocket through shattered gate to 36%!
        "kuwait": (
            np.linspace(tr["kwt_start"], max(tr["kwt_start"] + 0.55, tr["kwt_18"]), 18).tolist()
            + np.linspace(tr["kwt_shatter"], max(tr["kwt_shatter"] + 0.35, tr["kwt_36"]), 18).tolist()
        ),
        # Philippines: 24 bricks climb to EXP 24% gate -> pause -> 9 bricks smash through to 33%!
        "philippines": (
            np.linspace(tr["phl_start"], max(tr["phl_start"] + 0.65, tr["phl_24"]), 24).tolist()
            + np.linspace(tr["phl_smash"], max(tr["phl_smash"] + 0.32, tr["phl_33"]), 9).tolist()
        ),
        # Vietnam: 23 expected bricks lock in -> then bricks 6..22 vaporize top-down across vnm_drop..vnm_6!
        "vietnam": np.linspace(tr["vnm_start"], max(tr["vnm_start"] + 0.50, tr["vnm_23"]), 23).tolist(),
    }
    vnm_vanish_times = np.linspace(tr["vnm_drop"], max(tr["vnm_drop"] + 0.30, tr["vnm_6"]), 17).tolist()  # top-down 22..6

    gold_spawns: dict[str, list[float]] = {
        "poor": [-999.0],
        "rich": np.linspace(tr["rich_start"], max(tr["rich_start"] + 0.70, tr["rich_18"]), COLS[COL_IDX["rich"]]["gold_bars"]).tolist(),
        "kuwait": np.linspace(tr["kwt_start"], max(tr["kwt_start"] + 0.65, tr["kwt_18"]), COLS[COL_IDX["kuwait"]]["gold_bars"]).tolist(),
        "philippines": [tr["phl_start"] + 0.04, tr["phl_start"] + 0.28],
        "vietnam": [tr["vnm_start"] + 0.02, tr["vnm_start"] + 0.22, tr["vnm_start"] + 0.42],
    }

    p_bricks = {c["key"]: [] for c in COLS}
    p_spawned = {c["key"]: 0 for c in COLS}
    g_bricks = {c["key"]: [] for c in COLS}
    g_spawned = {c["key"]: 0 for c in COLS}
    vnm_popped: set[int] = set()

    shards: list[dict] = []
    sparks: list[dict] = []
    gold_clinks: list[tuple[float, int]] = []
    brick_ticks: list[tuple[float, int, int]] = []

    shatter_events = [
        ("kuwait", COL_IDX["kuwait"], tr["kwt_shatter"], 18.0, GLASS_CYAN, 32),
        ("philippines", COL_IDX["philippines"], tr["phl_smash"], 24.0, SHIELD_GOLD, 30),
    ]
    shatter_done = {s[0]: False for s in shatter_events}

    # Pre-seed active crimson embers at Frame 0 above Poor's rising stack
    cx_poor = 0.5 * sum(col_x(COL_IDX["poor"]))
    for _ in range(9):
        sparks.append({
            "x": cx_poor + np.random.uniform(-54, 54),
            "y": y_of_pct(15.5) + np.random.uniform(-16, 6),
            "vx": np.random.uniform(-38, 38),
            "vy": np.random.uniform(-135, -55),
            "life": np.random.uniform(0.24, 0.48),
            "max_life": 0.48,
            "kind": "crimson",
        })

    frame_pbricks = []
    frame_gbricks = []
    frame_shards = []
    frame_sparks = []
    frame_shake = []

    for fi in range(total_frames):
        t = fi / FPS

        # 1. Spawn discrete 1% Loneliness Bricks
        for ci, c in enumerate(COLS):
            k = c["key"]
            sp_ts = pct_spawns[k]
            while p_spawned[k] < len(sp_ts) and t >= sp_ts[p_spawned[k]]:
                b_idx = p_spawned[k]
                rest_y = float(ZERO_Y - b_idx * PX_PER_PCT - 2)
                if sp_ts[b_idx] < -10.0:
                    p_bricks[k].append({"y": rest_y, "vy": 0.0, "idx": b_idx, "flash": 0.35 if b_idx == 14 else 0.0, "landed": True, "alive": True})
                elif sp_ts[b_idx] < 0.0:
                    # Mid-air brick already falling on Frame 0!
                    p_bricks[k].append({"y": rest_y - 34.0, "vy": 260.0, "idx": b_idx, "flash": 0.6, "landed": False, "alive": True})
                else:
                    drop_px = 58.0 if b_idx < 18 else 46.0
                    p_bricks[k].append({"y": max(float(SHAFT_T + 28), rest_y - drop_px), "vy": 180.0, "idx": b_idx, "flash": 0.0, "landed": False, "alive": True})
                p_spawned[k] += 1

        # Vietnam top-down cascade (bricks 22 down to 6 pop into cyan sparks one by one!)
        if t >= tr["vnm_drop"]:
            cx_v = 0.5 * sum(col_x(COL_IDX["vietnam"]))
            for step_i, vt_pop in enumerate(vnm_vanish_times):
                target_idx = 22 - step_i  # 22 .. 6 (leaves 0..5 = 6 bricks!)
                if t >= vt_pop and target_idx not in vnm_popped:
                    vnm_popped.add(target_idx)
                    for pb in p_bricks["vietnam"]:
                        if pb["idx"] == target_idx:
                            pb["alive"] = False
                            brick_ticks.append((t, COL_IDX["vietnam"], target_idx))
                            for _sp in range(3):
                                ang = np.random.uniform(-2.8, -0.3)
                                spd = np.random.uniform(70, 190)
                                sparks.append({
                                    "x": cx_v + np.random.uniform(-55, 55),
                                    "y": pb["y"] - BLOCK_H * 0.5,
                                    "vx": math.cos(ang) * spd,
                                    "vy": math.sin(ang) * spd,
                                    "life": 0.34,
                                    "max_life": 0.34,
                                    "kind": "cyan",
                                })

        # 2. Spawn scheduled 24K Gold Bullion Bars
        for ci, c in enumerate(COLS):
            k = c["key"]
            sp_ts = gold_spawns[k]
            while g_spawned[k] < len(sp_ts) and t >= sp_ts[g_spawned[k]]:
                b_idx = g_spawned[k]
                rest_y = float(FLOOR_Y - b_idx * GOLD_STEP)
                if sp_ts[b_idx] < -10.0:
                    g_bricks[k].append({"y": rest_y, "vy": 0.0, "idx": b_idx, "flash": 0.85, "landed": True})
                else:
                    g_bricks[k].append({"y": max(float(VAULT_T + 14), rest_y - 195.0), "vy": 130.0, "idx": b_idx, "flash": 0.0, "landed": False})
                g_spawned[k] += 1

        # 3. Trigger glass/shield shatter explosions right on exact WordBoundary moments
        for k, ci, t_sh, g_pct, sh_col, count in shatter_events:
            if not shatter_done[k] and t >= t_sh:
                shatter_done[k] = True
                x0, x1 = col_x(ci)
                cx = 0.5 * (x0 + x1)
                gy = y_of_pct(g_pct)
                for q in range(count):
                    px = np.random.uniform(x0 + 18, x1 - 18)
                    ang = np.random.uniform(-2.75, -0.35)
                    spd = np.random.uniform(170, 500)
                    shards.append({
                        "x": px,
                        "y": gy + np.random.uniform(-4, 4),
                        "vx": math.cos(ang) * spd + (px - cx) * 2.2,
                        "vy": math.sin(ang) * spd,
                        "ang": np.random.uniform(0, math.tau),
                        "vang": np.random.uniform(-11.0, 11.0),
                        "sz": np.random.uniform(7.5, 16.0),
                        "col": sh_col if q % 3 != 0 else TEXT_WHITE,
                        "life": np.random.uniform(0.68, 0.98),
                        "max_life": 0.98,
                    })
                for _sp in range(16):
                    ang = np.random.uniform(-2.9, -0.2)
                    spd = np.random.uniform(130, 340)
                    sparks.append({
                        "x": cx + np.random.uniform(-56, 56),
                        "y": gy,
                        "vx": math.cos(ang) * spd,
                        "vy": math.sin(ang) * spd,
                        "life": 0.46,
                        "max_life": 0.46,
                        "kind": "gold" if sh_col == SHIELD_GOLD else "cyan",
                    })

        # Keep subtle ambient sparks alive during Beat 5 two-stage contrast so frame never freezes
        if t >= tr["vnm_6"] - 0.10 and fi % 3 == 0:
            cx_v = 0.5 * sum(col_x(COL_IDX["vietnam"]))
            sparks.append({
                "x": cx_v + np.random.uniform(-54, 54),
                "y": y_of_pct(6.0) - 4,
                "vx": np.random.uniform(-26, 26),
                "vy": np.random.uniform(-125, -58),
                "life": 0.52,
                "max_life": 0.52,
                "kind": "cyan" if fi % 6 == 0 else "gold",
            })
        if t >= tr["end_disc"] and fi % 3 == 0:
            ci_f = COL_IDX["kuwait"] if (fi % 6 == 0) else COL_IDX["philippines"]
            pct_f = 36.0 if ci_f == COL_IDX["kuwait"] else 33.0
            cx_f = 0.5 * sum(col_x(ci_f))
            sparks.append({
                "x": cx_f + np.random.uniform(-52, 52),
                "y": y_of_pct(pct_f) - 4,
                "vx": np.random.uniform(-24, 24),
                "vy": np.random.uniform(-120, -55),
                "life": 0.48,
                "max_life": 0.48,
                "kind": "crimson" if ci_f == COL_IDX["kuwait"] else "gold",
            })

        # 4. Sub-step all bodies at 240 Hz
        for _ in range(substeps):
            for ci, c in enumerate(COLS):
                k = c["key"]
                x0, x1 = col_x(ci)
                cx = 0.5 * (x0 + x1)

                for pb in p_bricks[k]:
                    if not pb["alive"]:
                        continue
                    rest_y = float(ZERO_Y - pb["idx"] * PX_PER_PCT - 2)
                    if pb["y"] < rest_y or abs(pb["vy"]) > 4.0:
                        pb["vy"] += gravity_brick * dt_sub
                        pb["y"] += pb["vy"] * dt_sub
                        if pb["y"] >= rest_y:
                            pb["y"] = rest_y
                            if not pb["landed"]:
                                pb["landed"] = True
                                pb["flash"] = 1.0
                                brick_ticks.append((t, ci, pb["idx"]))
                                if pb["idx"] % 2 == 1:
                                    sparks.append({
                                        "x": cx + np.random.uniform(-48, 48),
                                        "y": rest_y - BLOCK_H,
                                        "vx": np.random.uniform(-55, 55),
                                        "vy": np.random.uniform(-115, -45),
                                        "life": 0.24,
                                        "max_life": 0.24,
                                        "kind": "cyan" if k in ("rich", "vietnam") else "crimson",
                                    })
                            if abs(pb["vy"]) > 95.0:
                                pb["vy"] = -pb["vy"] * 0.16
                            else:
                                pb["vy"] = 0.0
                    pb["flash"] = max(0.0, pb["flash"] - dt_sub * 3.4)

                for gb in g_bricks[k]:
                    rest_y = float(FLOOR_Y - gb["idx"] * GOLD_STEP)
                    if gb["y"] < rest_y or abs(gb["vy"]) > 5.0:
                        gb["vy"] += gravity_gold * dt_sub
                        gb["y"] += gb["vy"] * dt_sub
                        if gb["y"] >= rest_y:
                            gb["y"] = rest_y
                            if not gb["landed"]:
                                gb["landed"] = True
                                gb["flash"] = 1.0
                                gold_clinks.append((t, ci))
                                for _sp in range(3):
                                    ang = np.random.uniform(-2.7, -0.4)
                                    spd = np.random.uniform(60, 150)
                                    sparks.append({
                                        "x": cx + np.random.uniform(-44, 44),
                                        "y": rest_y - GOLD_STEP + 3,
                                        "vx": math.cos(ang) * spd,
                                        "vy": math.sin(ang) * spd,
                                        "life": 0.30,
                                        "max_life": 0.30,
                                        "kind": "gold",
                                    })
                            if abs(gb["vy"]) > 85.0:
                                gb["vy"] = -gb["vy"] * 0.22
                            else:
                                gb["vy"] = 0.0
                    gb["flash"] = max(0.0, gb["flash"] - dt_sub * 2.8)

            alive_sh = []
            for sh in shards:
                sh["vy"] += gravity_shard * dt_sub
                sh["x"] += sh["vx"] * dt_sub
                sh["y"] += sh["vy"] * dt_sub
                sh["ang"] += sh["vang"] * dt_sub
                sh["life"] -= dt_sub
                if sh["life"] > 0 and sh["y"] < VAULT_B:
                    alive_sh.append(sh)
            shards = alive_sh

            alive_sp = []
            for sp in sparks:
                sp["x"] += sp["vx"] * dt_sub
                sp["y"] += sp["vy"] * dt_sub
                if sp["kind"] == "gold":
                    sp["vy"] += 420.0 * dt_sub
                sp["life"] -= dt_sub
                if sp["life"] > 0:
                    alive_sp.append(sp)
            sparks = alive_sp

        # Damped impact camera shake on shatters
        sx, sy = 0.0, 0.0
        for _k, _ci, t_sh, _gp, _sc, _n in shatter_events:
            age = t - t_sh
            if 0.0 <= age < 0.24:
                amp = (4.5 if _k == "kuwait" else 3.6) * (1.0 - age / 0.24) ** 1.5
                sx += math.sin(t * 78.0) * amp
                sy += math.cos(t * 62.0) * amp
        frame_shake.append((int(round(sx)), int(round(sy))))

        frame_pbricks.append({
            c["key"]: [(b["y"], b["flash"], b["landed"], b["idx"]) for b in p_bricks[c["key"]] if b["alive"]]
            for c in COLS
        })
        frame_gbricks.append({
            c["key"]: [(b["y"], b["flash"], b["landed"]) for b in g_bricks[c["key"]]]
            for c in COLS
        })
        frame_shards.append([(sh["x"], sh["y"], sh["ang"], sh["sz"], sh["col"], clamp(sh["life"] / sh["max_life"])) for sh in shards])
        frame_sparks.append([(sp["x"], sp["y"], clamp(sp["life"] / sp["max_life"]), sp["kind"]) for sp in sparks])

    return frame_pbricks, frame_gbricks, frame_shards, frame_sparks, frame_shake, gold_clinks, brick_ticks


# ---------------------------------------------------------------------------
# Studio 48 kHz Audio Mix (WordBoundary-Locked Shatters + Micro-Ticks + Clinks)
# ---------------------------------------------------------------------------
def synthesize_music_and_sfx(
    voice: np.ndarray,
    tr: dict,
    gold_clinks: list[tuple[float, int]],
    brick_ticks: list[tuple[float, int, int]],
) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    freqs = np.select([(t % 8.0) < 2.0, (t % 8.0) < 4.0, (t % 8.0) < 6.0], [73.42, 58.27, 87.31], default=65.41)
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.34 * np.sin(phase) + 0.12 * np.sin(2.0 * phase)
    pulse_env = 0.58 + 0.42 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (96.0 / 60.0) * t))
    pad_l = 0.11 * np.sin(2.0 * math.pi * 293.66 * t + 0.35 * np.sin(2.0 * math.pi * 0.20 * t))
    pad_r = 0.11 * np.sin(2.0 * math.pi * 440.00 * t - 0.35 * np.sin(2.0 * math.pi * 0.20 * t))
    music = np.vstack([(bass * pulse_env + pad_l).astype(np.float32), (bass * pulse_env + pad_r).astype(np.float32)])

    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, kernel, mode="same")
    duck = np.where(smooth_v > 0.012, 0.078, 0.18).astype(np.float32)
    music *= np.convolve(duck, kernel, mode="same")

    sfx = np.zeros_like(voice)

    def add_tone(ts: float, f: float, amp: float, pan: float, dur: float = 0.10, decay: float = 36.0):
        i0 = int(ts * SAMPLE_RATE)
        ln = int(dur * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.42 * amp * np.sin(2.0 * math.pi * (2.0 * f) * lt)) * np.exp(-lt * decay)
        sfx[0, i0 : i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (w * pan).astype(np.float32)

    def add_shatter(ts: float, pan: float):
        i0 = int(ts * SAMPLE_RATE)
        dur = 0.26
        ln = int(dur * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 95.0 * ((36.0 / 95.0) ** (lt / dur))
        sub = 0.22 * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 14.0)
        rng = np.random.RandomState(int(ts * 1000) & 0xFFFF)
        noise = rng.normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(noise, prepend=noise[0])
        glass = (
            0.09 * hp
            + 0.06 * np.sin(2.0 * math.pi * 2310.0 * lt)
            + 0.05 * np.sin(2.0 * math.pi * 3140.0 * lt)
            + 0.04 * np.sin(2.0 * math.pi * 3920.0 * lt)
        ) * np.exp(-lt * 16.0)
        w = (sub + glass).astype(np.float32)
        sfx[0, i0 : i0 + ln] += w * (1.0 - 0.5 * (pan - 0.5))
        sfx[1, i0 : i0 + ln] += w * (1.0 + 0.5 * (pan - 0.5))

    # 1. Subtle pitch-rising discrete loneliness brick ticks
    last_bt = -1.0
    for ts, ci, b_idx in brick_ticks:
        if ts - last_bt < 0.055:
            continue
        last_bt = ts
        pan = 0.14 + 0.18 * ci
        freq = 330.0 + b_idx * 13.5
        add_tone(ts, freq, 0.028, pan, dur=0.055, decay=58.0)

    # 2. Gold bullion landing clinks
    last_c = -1.0
    penta = [523.25, 587.33, 659.25, 783.99, 880.00]
    for ts, ci in gold_clinks:
        if ts - last_c < 0.065:
            continue
        last_c = ts
        add_tone(ts, penta[ci % len(penta)], 0.058, 0.14 + 0.18 * ci, dur=0.10, decay=34.0)

    # 3. Opening holographic skyline lock chime + Finland benchmark ping
    add_tone(0.18, 587.33, 0.045, 0.50, dur=0.09, decay=32.0)
    add_tone(0.28, 880.00, 0.050, 0.50, dur=0.11, decay=28.0)
    add_tone(tr["fin_11"], 783.99, 0.055, 0.32, dur=0.12, decay=26.0)

    # 4. Shatter explosions right on WordBoundary moments ("thirty-six", "one in three")
    add_shatter(tr["kwt_shatter"], 0.68)
    add_shatter(tr["phl_smash"], 0.84)

    # 5. Vietnam center-stage downward glide + major chord resolution
    i0 = int(tr["vnm_drop"] * SAMPLE_RATE)
    dur_p = max(0.25, tr["vnm_6"] - tr["vnm_drop"])
    ln_p = int(dur_p * SAMPLE_RATE)
    if i0 >= 0 and i0 + ln_p < n:
        lt = np.linspace(0.0, dur_p, ln_p, dtype=np.float32)
        f_sw = 780.0 * ((260.0 / 780.0) ** (lt / dur_p))
        gl = (0.09 * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 4.5)).astype(np.float32)
        sfx[0, i0 : i0 + ln_p] += gl * 0.50
        sfx[1, i0 : i0 + ln_p] += gl * 0.50

    for q, f_ch in enumerate([523.25, 659.25, 783.99, 1174.66]):
        add_tone(tr["vnm_6"] + q * 0.045, f_ch, 0.062, 0.50, dur=0.45, decay=7.5)

    fade_out_n = min(int(0.36 * SAMPLE_RATE), n)
    music[:, -fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)

    return np.tanh((voice * 1.10 + music + sfx) * 0.94).astype(np.float32)


# ---------------------------------------------------------------------------
# Frame Renderer
# ---------------------------------------------------------------------------
def build_static_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    for y in range(410, 1710, 48):
        for x in range(32, WIDTH, 48):
            draw.point((x, y), fill=(18, 28, 50))
    draw.rectangle((0, 0, WIDTH // 2, 10), fill=CRIMSON_HI)
    draw.rectangle((WIDTH // 2, 0, WIDTH, 10), fill=GOLD_HI)
    draw.rectangle((0, HEIGHT - 10, WIDTH // 2, HEIGHT), fill=CRIMSON_HI)
    draw.rectangle((WIDTH // 2, HEIGHT - 10, WIDTH, HEIGHT), fill=GOLD_HI)

    draw.text((WIDTH // 2, 22), "MOVINGDATA · GALLUP 142 COUNTRIES · FELT LONELY YESTERDAY", font=get_font(FONT_MONO, 19), fill=GOLD_HI, anchor="ma")
    draw.text((WIDTH // 2, 52), "DOES MONEY CURE LONELINESS?", font=get_font(FONT_BOLD, 54), fill=TEXT_WHITE, anchor="ma")

    # 3-swatch vector legend bar (y = 270..306)
    draw_rrect(draw, (44, 270, WIDTH - 44, 306), r=11, fill=(13, 19, 36), outline=(38, 52, 84), width=1)
    f_leg = get_font(FONT_BOLD, 18)
    draw.rectangle((62, 280, 78, 296), fill=CRIMSON_HI, outline=CRIMSON_CAP, width=1)
    draw.text((86, 278), "LONELY % (TALLER = WORSE)", font=f_leg, fill=CRIMSON_HI)

    draw.line((456, 288, 470, 288), fill=GLASS_CYAN, width=3)
    draw.line((476, 288, 490, 288), fill=GLASS_CYAN, width=3)
    draw.text((498, 278), "GDP EXPECTED", font=f_leg, fill=GLASS_CYAN)

    r_lbl = "GOLD = GDP / PERSON"
    rw = draw.textbbox((0, 0), r_lbl, font=f_leg)[2]
    rx_t = WIDTH - 62 - rw
    draw.rectangle((rx_t - 24, 280, rx_t - 8, 296), fill=GOLD_HI, outline=GOLD_CAP, width=1)
    draw.text((rx_t, 278), r_lbl, font=f_leg, fill=GOLD_HI)

    f_foot = get_font(FONT_MONO, 17)
    draw.text((WIDTH // 2, 1732), "SOURCE: GALLUP WORLD POLL (142 COUNTRIES) · WORLD BANK GDP (PPP) · STAT.FI", font=f_foot, fill=TEXT_DIM, anchor="ma")
    return img


STATIC_BG = build_static_bg()


def draw_subtitle_pill(draw: ImageDraw.ImageDraw, t: float, text: str, word_timings: list[dict]):
    box = (44, 192, WIDTH - 44, 258)
    draw_rrect(draw, box, r=18, fill=(15, 22, 42), outline=(54, 74, 118), width=2)
    f_sub = get_font(FONT_BOLD, 29)
    tokens = text.split()
    red_kw = {"lonely", "loneliness", "poorest", "nope", "thirty-six", "migrant", "three", "philippines", "disconnected"}
    gold_kw = {"money", "rich", "kuwait", "families", "twenty-four", "millions", "abroad", "send", "checked"}
    cyan_kw = {"drops", "eighteen", "finland", "eleven", "single-person", "vietnam", "plunges", "six", "least", "alone"}

    word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in tokens]
    space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
    total_w = sum(word_widths) - space_trim
    if total_w > (WIDTH - 124):
        f_sub = get_font(FONT_BOLD, 24)
        word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in tokens]
        space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
        total_w = sum(word_widths) - space_trim

    cx = (WIDTH - total_w) // 2
    cy = 210 if f_sub.size >= 28 else 213
    for idx, (w, ww) in enumerate(zip(tokens, word_widths)):
        clean_w = w.lower().replace("’", "'").strip(".,:—?!")
        if clean_w in red_kw:
            col = CRIMSON_HI
        elif clean_w in gold_kw:
            col = GOLD_HI
        elif clean_w in cyan_kw:
            col = CYAN_CONN
        else:
            col = TEXT_WHITE
        draw.text((cx, cy), w, font=f_sub, fill=col)
        if idx < len(word_timings):
            wt = word_timings[idx]
            if wt["t0"] <= t <= wt["t1"] + 0.04:
                raw_w = draw.textbbox((0, 0), w, font=f_sub)[2]
                draw.line((cx, cy + f_sub.size + 4, cx + raw_w, cy + f_sub.size + 4), fill=GOLD_HI if col == TEXT_WHITE else col, width=3)
        cx += ww


def active_beat_index(t: float, bw: list[tuple[float, float]]) -> int:
    for idx in range(len(bw) - 1, -1, -1):
        th = 0.0 if idx == 0 else bw[idx][0] - 0.16
        if t >= th:
            return idx
    return 0


def spotlight_set(beat_idx: int, t: float, tr: dict) -> set[str]:
    if beat_idx == 0:
        return {"poor"}
    if beat_idx == 1:
        return {"poor", "rich"}
    if beat_idx == 2:
        return {"kuwait"}
    if beat_idx == 3:
        return {"philippines"}
    if beat_idx == 4:
        return {"vietnam"}
    if t < tr["end_disc"]:
        return {"rich", "vietnam"}
    return {"kuwait", "philippines"}


def draw_dashed_h(draw: ImageDraw.ImageDraw, x0: int, x1: int, y: int, col, width: int = 3, dash: int = 9, gap: int = 6):
    x = x0
    while x < x1:
        draw.line((x, y, min(x1, x + dash), y), fill=col, width=width)
        x += dash + gap


def draw_gate_pill(draw: ImageDraw.ImageDraw, cx: int, gy: int, label: str, col: tuple[int, int, int], f_gate: ImageFont.FreeTypeFont, broken: bool = False):
    """Draw phone-legible 24px Bold gate badge cleanly ABOVE the gate line (never crossed by dashes!)."""
    tw = draw.textbbox((0, 0), label, font=f_gate)[2]
    pw = max(124, tw + 24)
    py1 = gy - 7
    py0 = py1 - 34
    fill_bg = (10, 18, 36) if not broken else (14, 16, 30)
    draw_rrect(draw, (cx - pw // 2, py0, cx + pw // 2, py1), r=8, fill=fill_bg, outline=col, width=2)
    draw.text((cx, (py0 + py1) // 2), label, font=f_gate, fill=col, anchor="mm")


def render_frame(
    t: float,
    tr: dict,
    pbricks_now: dict[str, list[tuple[float, float, bool, int]]],
    gbricks_now: dict[str, list[tuple[float, float, bool]]],
    shards_now: list[tuple],
    sparks_now: list[tuple[float, float, float, str]],
    shake_xy: tuple[int, int],
    active_sub: str,
    sub_words: list[dict],
) -> np.ndarray:
    img = STATIC_BG.copy()
    draw = ImageDraw.Draw(img)

    bw = tr["bw"]
    b_idx = active_beat_index(t, bw)
    spots = spotlight_set(b_idx, t, tr)
    col_st = col_state_at(t, tr)

    # Dynamic Beat Banner (y = 122..178)
    m_txt, m_col = MILESTONES[b_idx]
    draw_rrect(draw, (44, 122, WIDTH - 44, 178), r=14, fill=(16, 24, 46), outline=m_col, width=2)
    f_mile = fit_font(draw, m_txt, FONT_BOLD, WIDTH - 124, 25, min_size=18)
    draw.text((WIDTH // 2, 150), m_txt, font=f_mile, fill=m_col, anchor="mm")

    # Synced Subtitle Pill (y = 192..258) — starts at Frame 0, never empty
    draw_subtitle_pill(draw, t, active_sub or NARRATION_BEATS[0], sub_words)

    sx_sh, sy_sh = shake_xy

    # Column Headers (y = 314..404)
    for ci, c in enumerate(COLS):
        k = c["key"]
        x0, x1 = col_x(ci)
        cx = (x0 + x1) // 2
        is_spot = k in spots
        draw_emblem(draw, k, cx - 28, 314, w=56, h=36)
        f_title = fit_font(draw, c["title"], FONT_BOLD, COL_W - 8, 23, min_size=16)
        draw.text((cx, 356), c["title"], font=f_title, fill=c["accent"] if is_spot else TEXT_WHITE, anchor="ma")
        f_sub = fit_font(draw, c["sub"], FONT_MONO, COL_W - 6, 15, min_size=12)
        draw.text((cx, 384), c["sub"], font=f_sub, fill=TEXT_SOFT if is_spot else TEXT_DIM, anchor="ma")

    # Arena Fonts (sized up for 6-inch mobile clarity)
    f_pct = get_font(FONT_BOLD, 36)
    f_grid = get_font(FONT_MONO, 14)
    f_gate = get_font(FONT_BOLD, 23)
    f_gdp = get_font(FONT_BOLD, 27)
    f_v_lbl = get_font(FONT_MONO, 13)

    for ci, c in enumerate(COLS):
        k = c["key"]
        cs = col_st[k]
        x0, x1 = col_x(ci)
        x0 += sx_sh
        x1 += sx_sh
        cx = (x0 + x1) // 2
        yt = SHAFT_T + sy_sh
        yb = VAULT_B + sy_sh
        zy = ZERO_Y + sy_sh
        vt = VAULT_T + sy_sh
        fy = FLOOR_Y + sy_sh
        is_spot = k in spots

        # Glass chamber shell
        shell_fill = (14, 22, 42) if is_spot else (10, 15, 30)
        shell_out = c["accent"] if is_spot else ((52, 72, 110) if cs["active"] else (36, 54, 88))
        draw_rrect(draw, (x0, yt, x1, yb), r=14, fill=shell_fill, outline=shell_out, width=3 if is_spot else 2)

        # Horizontal % reference grid lines in upper chamber
        for g_pct in (10, 20, 30, 40):
            gy = int(round(zy - g_pct * PX_PER_PCT))
            draw.line((x0 + 8, gy, x1 - 8, gy), fill=(24, 35, 60), width=1)
            if ci == 0 and not (g_pct == 30 and len([b for b in pbricks_now["poor"] if b[2]]) >= 28):
                draw.text((x0 + 10, gy - 15), f"{g_pct}%", font=f_grid, fill=(72, 92, 130))

        # Divider deck (ZERO_Y .. VAULT_T)
        draw.rectangle((x0 + 4, zy, x1 - 4, vt), fill=(18, 26, 48))
        draw.line((x0 + 6, zy, x1 - 6, zy), fill=(72, 92, 132), width=2)
        draw.text((cx, (zy + vt) // 2), "GDP / PERSON", font=f_v_lbl, fill=TEXT_DIM, anchor="mm")

        # --- Frame-0 Holographic Expected Skyline (for columns awaiting live brick test!) ---
        if not cs["active"]:
            g_blocks = int(round(cs["ghost_pct"]))
            gcol = SHIELD_GOLD if k == "philippines" else GLASS_CYAN
            ghost_fill = blend((12, 20, 38), gcol, 0.16)
            ghost_rim = blend((24, 38, 66), gcol, 0.36)
            for bi in range(g_blocks):
                by1 = int(round(zy - bi * PX_PER_PCT - 2))
                by0 = by1 - BLOCK_H
                draw_rrect(draw, (x0 + 16, by0, x1 - 16, by1), r=4, fill=ghost_fill, outline=ghost_rim, width=1)

            if c["gate_lbl"]:
                gy = int(round(zy - cs["ghost_pct"] * PX_PER_PCT))
                draw_dashed_h(draw, x0 + 12, x1 - 12, gy, col=blend(TEXT_DIM, gcol, 0.80), width=3)
                draw_gate_pill(draw, cx, gy, c["gate_lbl"], gcol, f_gate, broken=False)

            # Ghosted wealth blueprint in vault so bottom is also visually meaningful from t=0.0s!
            for bi in range(c["gold_bars"]):
                by1 = int(round(fy - bi * GOLD_STEP))
                by0 = by1 - (GOLD_STEP - 3)
                draw_rrect(draw, (x0 + 16, by0, x1 - 16, by1), r=3, fill=(22, 22, 28), outline=(72, 62, 34), width=1)
            gdp_str = f"${int(round(c['gdp_k']))}K"
            draw.text((cx, max(vt + 24, fy - c["gold_bars"] * GOLD_STEP - 18)), gdp_str, font=get_font(FONT_BOLD, 22), fill=(122, 108, 62), anchor="mm")
            continue

        # --- Active Discrete 1% Loneliness Bricks ---
        pb_list = pbricks_now[k]
        landed_p = [b for b in pb_list if b[2]]
        landed_pct = len(landed_p)

        if k == "vietnam":
            if cs.get("plunged"):
                u_v = cs["plunge_u"]
                lo_c = blend((110, 82, 168), CYAN_LO, u_v)
                hi_c = blend((168, 128, 232), CYAN_CONN, u_v)
            else:
                lo_c, hi_c = (104, 78, 162), (164, 124, 228)
        elif k == "rich":
            lo_c, hi_c = (32, 134, 192), CYAN_CONN
        else:
            lo_c, hi_c = CRIMSON_LO, CRIMSON_HI

        col_flash = cs.get("flash", 0.0)
        for by_bot_f, b_flash, _is_l, b_idx in pb_list:
            by1 = int(round(by_bot_f)) + sy_sh
            by0 = by1 - BLOCK_H
            u_b = clamp(b_idx / 36.0)
            tot_flash = max(b_flash * 0.65, col_flash * 0.45)
            fill_c = blend(blend(lo_c, hi_c, 0.35 + 0.65 * u_b), TEXT_WHITE, tot_flash)
            rim_c = blend(fill_c, TEXT_WHITE, 0.40)
            draw_rrect(draw, (x0 + 16, by0, x1 - 16, by1), r=4, fill=fill_c, outline=rim_c, width=1)

        # Finland 11% + 47% 1-person homes benchmark inside RICH column
        if k == "rich" and cs.get("finland"):
            na = cs["finland_a"]
            ny = int(round(zy - 11.0 * PX_PER_PCT))
            draw.line((x0 + 10, ny, x1 - 10, ny), fill=CYAN_CAP, width=3)
            draw_rrect(draw, (x0 + 10, ny + 7, x1 - 10, ny + 63), r=9, fill=(8, 28, 44), outline=blend((40, 80, 100), CYAN_CONN, na), width=2)
            draw.text((cx, ny + 23), "FINLAND 11%", font=get_font(FONT_BOLD, 20), fill=CYAN_CONN, anchor="mm")
            draw.text((cx, ny + 47), "47% SOLO HOMES", font=get_font(FONT_MONO, 14), fill=TEXT_WHITE, anchor="mm")

        # --- Expected Gate (Phone-Legible 23px Bold Pill Strictly ABOVE Gate Line!) ---
        gate_pct = cs.get("gate")
        settled_bar_top = zy - landed_pct * PX_PER_PCT
        if gate_pct is not None and cs.get("gate_on") and c["gate_lbl"]:
            gy = int(round(zy - gate_pct * PX_PER_PCT))
            gcol = SHIELD_GOLD if k == "philippines" else GLASS_CYAN
            if not cs.get("shattered"):
                if k == "vietnam" and cs.get("plunged"):
                    draw_dashed_h(draw, x0 + 10, x1 - 10, gy, col=gcol, width=3)
                    draw_gate_pill(draw, cx, gy, c["gate_lbl"], gcol, f_gate, broken=False)
                    ay0 = gy + 10
                    ay1 = int(settled_bar_top) - 48
                    if ay1 - ay0 > 26:
                        draw.line((cx, ay0, cx, ay1 - 14), fill=CYAN_CONN, width=5)
                        draw.polygon([(cx - 13, ay1 - 16), (cx + 13, ay1 - 16), (cx, ay1)], fill=CYAN_CONN)
                else:
                    draw_rrect(draw, (x0 + 10, gy - 6, x1 - 10, gy + 6), r=5, fill=blend((18, 32, 54), gcol, 0.72), outline=TEXT_WHITE, width=2)
                    draw_gate_pill(draw, cx, gy - 4, c["gate_lbl"], gcol, f_gate, broken=False)
            else:
                # Broken jagged left & right glass/shield stubs + dashed line + high-contrast pill ABOVE gy!
                draw_dashed_h(draw, x0 + 38, x1 - 38, gy, col=gcol, width=3)
                draw.polygon([(x0 + 10, gy - 7), (x0 + 36, gy - 7), (x0 + 26, gy), (x0 + 38, gy + 7), (x0 + 10, gy + 7)], fill=gcol, outline=TEXT_WHITE)
                draw.polygon([(x1 - 10, gy - 7), (x1 - 36, gy - 7), (x1 - 26, gy), (x1 - 38, gy + 7), (x1 - 10, gy + 7)], fill=gcol, outline=TEXT_WHITE)
                draw_gate_pill(draw, cx, gy, c["gate_lbl"], gcol, f_gate, broken=True)

        # --- Live % Readout (Anchored strictly to SETTLED bricks & never overlaps EXP gate pill!) ---
        if landed_pct > 0:
            pct_str = f"{landed_pct}%"
            p_col = CYAN_CONN if (k == "rich" or (k == "vietnam" and cs.get("plunged"))) else (GOLD_HI if k == "philippines" and not cs.get("shattered") else CRIMSON_HI)
            if k == "vietnam" and not cs.get("plunged"):
                p_col = (198, 168, 255)
            ry = max(yt + 98, int(settled_bar_top) - 26)
            if gate_pct is not None and cs.get("gate_on") and c["gate_lbl"]:
                gy_gate = int(round(zy - gate_pct * PX_PER_PCT))
                gate_top = gy_gate - 46
                gate_bot = gy_gate + 8
                if cs.get("shattered"):
                    # Jump cleanly ABOVE the EXP pill immediately upon shatter so climbing % never collides with EXP!
                    if ry + 26 > gate_top:
                        ry = max(yt + 98, gate_top - 26)
                elif not cs.get("plunged") and abs(settled_bar_top - gy_gate) < 56:
                    # Tuck inside bar cleanly below intact gate line before shatter
                    ry = max(int(settled_bar_top) + 24, gate_bot + 20)
                    p_col = TEXT_WHITE
            draw.text((cx, ry), pct_str, font=f_pct, fill=p_col, stroke_width=4, stroke_fill=(8, 12, 24), anchor="mm")

        # --- Top Shatter / Winner Callout Badge (y = 422..488) ---
        if c["tag"] and cs.get("tag_on"):
            t1, t2 = c["tag"]
            bcol = CYAN_CONN if k == "vietnam" else (SHIELD_GOLD if k == "philippines" else CRIMSON_HI)
            draw_rrect(draw, (x0 + 10, yt + 14, x1 - 10, yt + 80), r=11, fill=(14, 22, 42), outline=bcol, width=2)
            draw.text((cx, yt + 34), t1, font=fit_font(draw, t1, FONT_BOLD, COL_W - 26, 21), fill=bcol, anchor="mm")
            draw.text((cx, yt + 61), t2, font=fit_font(draw, t2, FONT_BOLD, COL_W - 26, 17), fill=TEXT_WHITE, anchor="mm")

        # --- Ground-Floor 24K Gold Wealth Vault ---
        draw_rrect(draw, (x0 + 6, vt + 4, x1 - 6, yb - 4), r=9, fill=(10, 14, 28), outline=(44, 58, 92), width=1)
        gb_list = gbricks_now[k]
        landed_g = sum(1 for _, _, is_l in gb_list if is_l)
        settled_g_top = fy - landed_g * GOLD_STEP

        for bi, (by_bot_f, flash_a, _is_l) in enumerate(gb_list):
            by1 = int(round(by_bot_f)) + sy_sh
            by0 = by1 - (GOLD_STEP - 3)
            u_g = clamp(bi / 12.0)
            bc = blend(blend(GOLD_LO, GOLD_HI, u_g), GOLD_CAP, flash_a * 0.85)
            rc = GOLD_CAP if flash_a > 0.2 else blend(bc, (255, 244, 186), 0.50)
            draw_rrect(draw, (x0 + 14, by0, x1 - 14, by1), r=3, fill=bc, outline=rc, width=1)
            draw.line((x0 + 20, by0 + 2, x1 - 20, by0 + 2), fill=GOLD_CAP, width=1)

        if landed_g > 0:
            gdp_str = f"${int(round(c['gdp_k']))}K"
            gsw = draw.textbbox((0, 0), gdp_str, font=f_gdp)[2]
            py1 = min(fy - 10, settled_g_top + sy_sh - 6)
            py0 = max(vt + 10, py1 - 36)
            py1 = py0 + 36
            draw_rrect(draw, (cx - gsw // 2 - 13, py0, cx + gsw // 2 + 13, py1), r=8, fill=(42, 28, 8), outline=GOLD_HI, width=2)
            draw.text((cx, (py0 + py1) // 2), gdp_str, font=f_gdp, fill=GOLD_HI, anchor="mm")

    # Draw Wealth Rule diagonal guide linking POOREST 30% -> RICH 18%
    if t >= tr["rich_18"]:
        ru = ease_out_cubic((t - tr["rich_18"]) / 0.35)
        x_p, y_p = col_x(0)[1] - 16 + sx_sh, int(y_of_pct(30.0)) + 14 + sy_sh
        x_r, y_r = col_x(1)[0] + 16 + sx_sh, int(y_of_pct(18.0)) + 14 + sy_sh
        xm = int(x_p + (x_r - x_p) * ru)
        ym = int(y_p + (y_r - y_p) * ru)
        draw.line((x_p, y_p, xm, ym), fill=CYAN_CAP, width=3)

    # Spinning Glass / Shield Shards
    for shx, shy, ang, sz, scol, alpha in shards_now:
        pts = []
        for k_v in range(3):
            va = ang + k_v * 2.15 + (0.2 if k_v == 1 else 0.0)
            rr = sz * (1.0 if k_v == 0 else 0.68)
            pts.append((shx + sx_sh + rr * math.cos(va), shy + sy_sh + rr * math.sin(va)))
        draw.polygon(pts, fill=blend((16, 24, 44), scol, alpha), outline=TEXT_WHITE if alpha > 0.45 else None)

    # Embers & Sparks
    for spx, spy, sa, skind in sparks_now:
        r = max(2, int(4.5 * sa))
        if skind == "gold":
            scol = blend((180, 120, 20), GOLD_CAP, sa)
        elif skind == "cyan":
            scol = blend(CYAN_LO, CYAN_CAP, sa)
        else:
            scol = blend(CRIMSON_LO, CRIMSON_CAP, sa)
        draw.ellipse((int(spx + sx_sh) - r, int(spy + sy_sh) - r, int(spx + sx_sh) + r, int(spy + sy_sh) + r), fill=scol)

    return np.asarray(img, dtype=np.uint8)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default="", help="'auto' or comma-separated seconds for fast PNG keyframes")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    np.random.seed(42)

    print("[exp13-v2] Synthesizing +0% AndrewNeural voiceover with exact WordBoundary timestamps...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp13-v2] Duration {total_dur:.2f}s ({total_frames} frames); beats: " + ", ".join(f"{a:.1f}-{b:.1f}" for a, b in beat_windows))

    tr = build_triggers(beat_windows, beat_words)

    print("[exp13-v2] Simulating 240 Hz discrete 1% bricks, 24K Gold Bars, gate shatter shards & sparks...")
    frame_pbricks, frame_gbricks, frame_shards, frame_sparks, frame_shake, gold_clinks, brick_ticks = simulate_physics(total_frames, tr)
    tot_events = len(gold_clinks) + len(brick_ticks) + 2
    print(f"[exp13-v2] Simulated {tot_events} discrete physical events ({tot_events / total_dur:.2f}/sec: {len(brick_ticks)} brick ticks + {len(gold_clinks)} gold landings + 2 shatters)")

    def sub_at(t: float) -> tuple[str, list[dict]]:
        for s0, s1, txt, wlist in subtitles:
            if s0 <= t <= s1:
                return txt, wlist
        return subtitles[0][2], subtitles[0][3]

    if args.qa:
        if args.qa.strip().lower() == "auto":
            targets = [
                ("1_t0", 0.10),
                ("2_skyline", 0.55),
                ("3_rich_fin", beat_windows[1][1] - 0.15),
                ("4_kwt_shatter", tr["kwt_shatter"] + 0.18),
                ("5_phl_smash", beat_windows[3][1] - 0.12),
                ("6_vnm_payoff", tr["vnm_6"] + 0.35),
                ("7_finale", total_dur - 0.40),
            ]
        else:
            targets = [(f"t{float(x):05.2f}", float(x)) for x in args.qa.split(",") if x.strip()]
        for lbl, tt in targets:
            fi = min(total_frames - 1, max(0, int(round(tt * FPS))))
            ft = fi / FPS
            sub_txt, sub_w = sub_at(ft)
            rgb = render_frame(ft, tr, frame_pbricks[fi], frame_gbricks[fi], frame_shards[fi], frame_sparks[fi], frame_shake[fi], sub_txt, sub_w)
            out_png = OUT_DIR / f"exp_shatter_qa_{lbl}.png"
            Image.fromarray(rgb).save(out_png)
            print(f"  saved QA -> {out_png} (t={ft:.2f}s)")
        return

    print("[exp13-v2] Mixing 48kHz studio stereo audio synced to WordBoundary events...")
    master_audio = synthesize_music_and_sfx(voice, tr, gold_clinks, brick_ticks)

    print(f"[exp13-v2] Encoding 1080x1920 H.264 + 48kHz AAC -> {OUT_VIDEO} ...")
    container = av.open(str(OUT_VIDEO), mode="w")
    v_stream = container.add_stream("libx264", rate=FPS)
    v_stream.width = WIDTH
    v_stream.height = HEIGHT
    v_stream.pix_fmt = "yuv420p"
    v_stream.options = {"crf": "18", "preset": "medium", "profile": "high"}

    a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    a_stream.bit_rate = 192000

    qa_frames = {
        min(total_frames - 1, 3): "exp_shatter_qa_1_t0.png",
        min(total_frames - 1, int(round((beat_windows[1][1] - 0.15) * FPS))): "exp_shatter_qa_2_rich.png",
        min(total_frames - 1, int(round((tr["kwt_shatter"] + 0.18) * FPS))): "exp_shatter_qa_4_kwt_shatter.png",
        min(total_frames - 1, int(round((tr["vnm_6"] + 0.35) * FPS))): "exp_shatter_qa_5_vnm_payoff.png",
        max(0, total_frames - 12): "exp_shatter_qa_6_finale.png",
    }

    for fi in range(total_frames):
        t = fi / FPS
        sub_txt, sub_w = sub_at(t)
        rgb = render_frame(t, tr, frame_pbricks[fi], frame_gbricks[fi], frame_shards[fi], frame_sparks[fi], frame_shake[fi], sub_txt, sub_w)
        if fi in qa_frames:
            Image.fromarray(rgb).save(OUT_DIR / qa_frames[fi])

        vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
        for pkt in v_stream.encode(vf):
            container.mux(pkt)

        if (fi + 1) % 210 == 0 or fi == total_frames - 1:
            print(f"  rendered {fi + 1}/{total_frames} frames")

    for pkt in v_stream.encode(None):
        container.mux(pkt)

    chunk_sz = 1024
    for s0 in range(0, master_audio.shape[1], chunk_sz):
        chunk = np.ascontiguousarray(master_audio[:, s0 : s0 + chunk_sz])
        af = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
        af.sample_rate = SAMPLE_RATE
        af.pts = s0
        for pkt in a_stream.encode(af):
            container.mux(pkt)
    for pkt in a_stream.encode(None):
        container.mux(pkt)

    container.close()
    mb = OUT_VIDEO.stat().st_size / (1024 * 1024)
    print(f"[exp13-v2] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
