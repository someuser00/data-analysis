#!/usr/bin/env python3
"""
EXPERIMENTAL #13 — "Expectation-Shatter Loneliness Paradox" (`WordBoundary`-Synced)
(1080x1920 @ 30fps, 48 kHz stereo AAC)
Lives strictly in `experiments/` for Google Drive preview before promotion.

Architecture built directly from user critique of lonely_night_towers.py:
  1. Zero audio-visual lag: streams exact `WordBoundary` timestamps from `edge-tts` so
     every bar drop, gate lock, glass shatter, and readout change hits on the exact spoken word.
  2. Myth-Breaker copy (zero UI-explainer filler): sets a human assumption (`money` / `big families`)
     and physically shatters a visible `"EXPECTED"` gate on impact.
  3. Zero cyan filler wallpaper: tall Crimson/Cyan loneliness columns rise from 0% against
     dark obsidian space (`21 px / 1%` -> Kuwait 36% is literally 6x taller than Vietnam 6%!).
  4. Dedicated columns for every spoken group (`POOR`, `RICH`, `KUWAIT`, `INDIA`, `PHILIPPINES`, `VIETNAM`).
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
VOICE = "en-GB-RyanNeural"
VOICE_RATE = "+0%"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
TTS_CACHE = OUT_DIR / "cache_lonely_shatter_tts"
OUT_VIDEO = OUT_DIR / "exp_lonely_shatter.mp4"

# 6-Column Shatter Arena Geometry
N_COLS = 6
COL_W = 156
COL_GAP = 10
COL_LEFT0 = (WIDTH - (N_COLS * COL_W + (N_COLS - 1) * COL_GAP)) // 2  # 47

SHAFT_T = 418
ZERO_Y = 1436
VAULT_T = 1466
VAULT_B = 1762
FLOOR_Y = VAULT_B - 8                # 1754

PX_PER_PCT = 21.0                    # 6% = 126px, 36% = 756px (6x visual contrast!)
BLOCK_H = 18                         # 18px block + 3px gap = 21px per 1%
BAR_USD = 5.0                        # 1 Gold Bullion Bar = $5K GDP/person
GOLD_STEP = 15                       # 12px bar + 3px gap (12 bars = 180px max)

# High-Contrast Semantic Night Palette
BG_TOP = (6, 9, 20)
BG_BOT = (11, 16, 34)
TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (176, 190, 218)
TEXT_DIM = (106, 122, 154)

CRIMSON_LO = (188, 24, 54)
CRIMSON_HI = (252, 56, 90)
CRIMSON_CAP = (255, 208, 218)

CYAN_LO = (24, 164, 172)
CYAN_CONN = (52, 242, 222)
CYAN_CAP = (214, 255, 250)

GOLD_LO = (214, 148, 20)
GOLD_HI = (255, 212, 60)
GOLD_CAP = (255, 246, 188)

GLASS_CYAN = (108, 242, 255)
SHIELD_GOLD = (255, 204, 68)

# Verified Gallup World Poll 2023 + World Bank PPP GDP + OWID Living Alone
COLS = [
    {
        "key": "poor",
        "title": "POOR",
        "sub": "<$5K · 25 NAT.",
        "lonely": 30,
        "exp": None,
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
        "exp": 30,
        "gdp_k": 61.0,
        "gold_bars": 12,
        "accent": CYAN_CONN,
        "gate_lbl": None,
        "tag": None,
    },
    {
        "key": "kuwait",
        "title": "KUWAIT",
        "sub": "GULF HUB",
        "lonely": 36,
        "exp": 17,
        "gdp_k": 47.0,
        "gold_bars": 10,
        "accent": CRIMSON_HI,
        "gate_lbl": "EXP 17%",
        "tag": ("2.1x EXP", "MIGRANTS?"),
    },
    {
        "key": "india",
        "title": "INDIA",
        "sub": "92% FAMILY",
        "lonely": 25,
        "exp": 15,
        "gdp_k": 9.0,
        "gold_bars": 2,
        "accent": (255, 158, 64),
        "gate_lbl": "FAMILY 15%",
        "tag": ("1 IN 4", "FULL HOME?"),
    },
    {
        "key": "philippines",
        "title": "PHILIPPINES",
        "sub": "95% FAMILY",
        "lonely": 33,
        "exp": 15,
        "gdp_k": 10.0,
        "gold_bars": 2,
        "accent": CRIMSON_HI,
        "gate_lbl": "FAMILY 15%",
        "tag": ("1 IN 3", "FULL HOME?"),
    },
    {
        "key": "vietnam",
        "title": "VIETNAM",
        "sub": "#1 ON EARTH",
        "lonely": 6,
        "exp": 23,
        "gdp_k": 14.0,
        "gold_bars": 3,
        "accent": CYAN_CONN,
        "gate_lbl": "EXP 23%",
        "tag": ("4x LOWER", "#1 LEAST"),
    },
]

NARRATION_BEATS = [
    "More money means less loneliness, right? At first, yeah. In the poorest countries, nearly one in three people felt lonely yesterday.",
    "In rich countries, that drops to eighteen percent. And in the Nordics? Just eleven, even though almost half live alone.",
    "So super-rich Kuwait should be fine too, right? Nope. It doubles to thirty-six percent. Most people there are migrant workers, miles from home.",
    "Okay, big families must fix it then? Not really. Over ninety percent there live with family. Still, one in four in India, and one in three in the Philippines, feel lonely.",
    "And the least lonely place on Earth? Not even rich. It's Vietnam, down at just six percent.",
    "Living alone doesn't make you lonely. Feeling alone in a full house does. Go on, send this to someone you haven't checked in on lately.",
]

MILESTONES = [
    ("142 COUNTRIES · POOREST PLACES: 30% FELT LONELY", CRIMSON_HI),
    ("RICH COUNTRIES: 18% · NORDICS JUST 11% (44% SOLO)", CYAN_CONN),
    ("KUWAIT ($47K): EXPECTED 17% — DOUBLES TO 36%", CRIMSON_HI),
    ("90%+ LIVE WITH FAMILY — YET INDIA 25%, PHILIPPINES 33%", GOLD_HI),
    ("VIETNAM ($14K): EXPECTED 23% — DROPS TO JUST 6%", CYAN_CONN),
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


def fit_font(draw: ImageDraw.ImageDraw, text: str, path: str, max_w: int, size: int, min_size: int = 12) -> ImageFont.FreeTypeFont:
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


def draw_emblem(draw: ImageDraw.ImageDraw, key: str, x0: int, y0: int, w: int = 52, h: int = 34):
    """Draw crisp PIL vector emblems/flags (zero Unicode glyphs)."""
    x1, y1 = x0 + w, y0 + h
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    if key == "poor":
        draw.rectangle((x0, y0, x1, y1), fill=(36, 20, 32))
        draw.rectangle((x0, y0, x1, y0 + 5), fill=CRIMSON_HI)
        draw.ellipse((cx - 7, cy - 5, cx + 7, cy + 9), fill=GOLD_LO, outline=GOLD_HI, width=2)
        draw.rectangle((x0, y0, x1, y1), outline=CRIMSON_HI, width=2)
        return
    if key == "rich":
        draw.rectangle((x0, y0, x1, y1), fill=(18, 44, 96))
        crown = [
            (cx - 15, cy + 8),
            (cx - 17, cy - 6),
            (cx - 7, cy + 1),
            (cx, cy - 9),
            (cx + 7, cy + 1),
            (cx + 17, cy - 6),
            (cx + 15, cy + 8),
        ]
        draw.polygon(crown, fill=GOLD_HI, outline=GOLD_CAP)
        draw.rectangle((cx - 15, cy + 8, cx + 15, cy + 11), fill=GOLD_LO)
        draw.rectangle((x0, y0, x1, y1), outline=CYAN_CONN, width=2)
        return
    if key == "kuwait":
        sh = h // 3
        draw.rectangle((x0, y0, x1, y0 + sh), fill=(0, 154, 68))
        draw.rectangle((x0, y0 + sh, x1, y0 + 2 * sh), fill=(246, 248, 255))
        draw.rectangle((x0, y0 + 2 * sh, x1, y1), fill=(206, 17, 38))
        draw.polygon([(x0, y0), (x0 + 15, y0 + sh), (x0 + 15, y0 + 2 * sh), (x0, y1)], fill=(18, 20, 26))
    elif key == "india":
        sh = h // 3
        draw.rectangle((x0, y0, x1, y0 + sh), fill=(255, 153, 51))
        draw.rectangle((x0, y0 + sh, x1, y0 + 2 * sh), fill=(245, 248, 255))
        draw.rectangle((x0, y0 + 2 * sh, x1, y1), fill=(19, 136, 8))
        draw.ellipse((cx - 4, cy - 4, cx + 4, cy + 4), outline=(24, 48, 160), width=2)
    elif key == "philippines":
        hh = h // 2
        draw.rectangle((x0, y0, x1, y0 + hh), fill=(0, 56, 168))
        draw.rectangle((x0, y0 + hh, x1, y1), fill=(206, 17, 38))
        draw.polygon([(x0, y0), (x0 + 22, cy), (x0, y1)], fill=(248, 250, 255))
        draw.ellipse((x0 + 5, cy - 4, x0 + 13, cy + 4), fill=(252, 209, 22))
        for sx_d, sy_d in [(x0 + 3, y0 + 4), (x0 + 3, y1 - 5), (x0 + 17, cy)]:
            draw.ellipse((sx_d - 1, sy_d - 1, sx_d + 1, sy_d + 1), fill=(252, 209, 22))
    elif key == "vietnam":
        draw.rectangle((x0, y0, x1, y1), fill=(218, 37, 29))
        r_out, r_in = 10.5, 4.2
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            rr = r_out if k % 2 == 0 else r_in
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        draw.polygon(pts, fill=(255, 224, 32))
    draw.rectangle((x0, y0, x1, y1), outline=(74, 92, 128), width=1)


# ---------------------------------------------------------------------------
# Edge-TTS WordBoundary Streaming + Synced Voiceover & Subtitles
# ---------------------------------------------------------------------------
async def _tts_save_with_words(text: str, out_mp3: Path, out_json: Path) -> None:
    tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
    tmp_json = out_json.with_suffix(".tmp.json")
    for attempt in range(5):
        try:
            tmp_mp3.unlink(missing_ok=True)
            tmp_json.unlink(missing_ok=True)
            comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE, boundary="WordBoundary")
            words: list[dict] = []
            with open(tmp_mp3, "wb") as f_audio:
                async for chunk in comm.stream():
                    ctype = chunk.get("type")
                    if ctype == "audio":
                        f_audio.write(chunk["data"])
                    elif ctype == "WordBoundary":
                        words.append({
                            "offset_s": chunk["offset"] / 1e7,
                            "dur_s": chunk["duration"] / 1e7,
                            "text": chunk["text"],
                        })
            if tmp_mp3.exists() and tmp_mp3.stat().st_size > 500 and len(words) > 0:
                tmp_json.write_text(json.dumps(words), encoding="utf-8")
                tmp_mp3.replace(out_mp3)
                tmp_json.replace(out_json)
                return
            raise RuntimeError(f"Empty TTS or WordBoundary result (words={len(words)})")
        except Exception as exc:
            if attempt == 4:
                raise
            print(f"  [tts retry {attempt + 1}/4] {exc}")
            await asyncio.sleep(1.2 * (attempt + 1))


def decode_audio_48k_stereo(path: Path, evs: list[dict], max_pause_s: float = 0.25) -> tuple[np.ndarray, list[dict]]:
    container = av.open(str(path))
    resampler = av.AudioResampler(format="fltp", layout="stereo", rate=SAMPLE_RATE)
    chunks: list[np.ndarray] = []
    for frame in container.decode(audio=0):
        for rf in resampler.resample(frame):
            chunks.append(rf.to_ndarray())
    for rf in resampler.resample(None):
        chunks.append(rf.to_ndarray())
    container.close()
    if not chunks:
        return np.zeros((2, 0), dtype=np.float32), []
    arr = np.concatenate(chunks, axis=1).astype(np.float32)
    mono = np.abs(arr).max(axis=0)
    nz = np.where(mono > 0.008)[0]
    s0 = max(0, int(nz[0]) - int(0.05 * SAMPLE_RATE)) if len(nz) > 0 else 0
    s1 = min(arr.shape[1], int(nz[-1]) + int(0.08 * SAMPLE_RATE)) if len(nz) > 0 else arr.shape[1]
    arr = arr[:, s0:s1]

    mono = np.abs(arr).max(axis=0)
    is_sil = mono <= 0.006
    max_len = int(max_pause_s * SAMPLE_RATE)
    keep = np.ones(arr.shape[1], dtype=bool)
    i, n = 0, len(is_sil)
    while i < n:
        if is_sil[i]:
            j = i
            while j < n and is_sil[j]:
                j += 1
            if (j - i) > max_len:
                half = max_len // 2
                keep[i + half : j - (max_len - half)] = False
            i = j
        else:
            i += 1

    prefix = np.concatenate([[0], np.cumsum(keep)])

    def map_t(t_raw: float) -> float:
        idx = max(0, min(len(keep), int(round(t_raw * SAMPLE_RATE)) - s0))
        return float(prefix[idx]) / SAMPLE_RATE

    remapped_evs: list[dict] = []
    for ev in evs:
        ws = map_t(ev["offset_s"])
        we = max(ws + 0.05, map_t(ev["offset_s"] + ev["dur_s"]))
        remapped_evs.append({"offset_s": ws, "dur_s": we - ws, "text": ev["text"]})

    arr = arr[:, keep]
    fade_n = min(int(0.025 * SAMPLE_RATE), arr.shape[1] // 4)
    if fade_n > 1:
        fade = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32))
        arr[:, :fade_n] *= fade
        arr[:, -fade_n:] *= fade[::-1]
    return arr, remapped_evs


def build_voice_and_subtitles():
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict]] = []

    for idx, txt in enumerate(NARRATION_BEATS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|wb|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"sbeat_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"sbeat_{idx}_{h}.json"
        if not (mp3_path.exists() and mp3_path.stat().st_size > 500 and json_path.exists()):
            asyncio.run(_tts_save_with_words(txt, mp3_path, json_path))
        raw_evs = json.loads(json_path.read_text(encoding="utf-8"))
        arr, mapped_evs = decode_audio_48k_stereo(mp3_path, raw_evs)
        clips.append(arr)
        raw_words_per_beat.append(mapped_evs)

    lead_in = 0.16
    inter_gap = 0.30
    tail_pad = 0.40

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

    for b_idx, ((t0, t1), clip, txt, evs) in enumerate(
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

        # Build 3-5 word chunks directly anchored to WordBoundary timings
        # First map raw sentence words to timing from abs_words sequentially
        raw_tokens = txt.split()
        mapped: list[tuple[str, float, float]] = []
        ei = 0
        for tok in raw_tokens:
            clean_tok = tok.lower().replace("’", "'").strip(".,:—?!-")
            matched = False
            for j in range(ei, len(abs_words)):
                ev_txt = abs_words[j]["text"].lower().replace("’", "'")
                if clean_tok and (clean_tok in ev_txt or ev_txt in clean_tok):
                    mapped.append((tok, abs_words[j]["t0"], abs_words[j]["t1"]))
                    # Advance event cursor unless this event holds multiple tokens (like "17 percent")
                    if len(ev_txt.split()) == 1 or tok.lower().replace("’", "'").strip(".,") == ev_txt.split()[-1].strip(".,"):
                        ei = j + 1
                    matched = True
                    break
            if not matched:
                prev_t = mapped[-1][2] if mapped else t0
                mapped.append((tok, prev_t, min(t1, prev_t + 0.22)))

        chunks: list[list[tuple[str, float, float]]] = []
        cur: list[tuple[str, float, float]] = []
        for item in mapped:
            tok = item[0]
            cur.append(item)
            if len(cur) >= 5 or (len(cur) >= 3 and tok.endswith((",", ".", ":", "—", "?"))):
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

    # Pin first caption to Frame 0 (t=0.00s) & bridge all gaps cleanly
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
# WordBoundary-Locked Shatter Triggers, Glass Shards & 240 Hz Physics
# ---------------------------------------------------------------------------
def build_triggers(beat_windows: list[tuple[float, float]], beat_words: list[list[dict]]) -> dict:
    bw = beat_windows
    b0, b1, b2, b3, b4, b5 = beat_words
    tr = {
        # Beat 0: Poor ("almost one in three")
        "poor_30": word_time(b0, "three", bw[0][1] - 1.8),
        # Beat 1: Rich + Nordics ("rich countries, it drops to eighteen percent, and just eleven in the Nordics")
        "rich_twenty": word_time(b1, "countries", bw[1][0] + 0.6),
        "rich_drops": word_time(b1, "drops", bw[1][0] + 1.3),
        "rich_18": word_time(b1, "eighteen", bw[1][0] + 1.8),
        "rich_11": word_time(b1, "eleven", bw[1][0] + 3.2),
        # Beat 2: Kuwait ("should be fine too, right? Nope. It doubles to thirty-six ... migrant")
        "kwt_start": bw[2][0] - 0.08,
        "kwt_17": word_time(b2, "fine", bw[2][0] + 1.6),
        "kwt_shatter": word_time(b2, "doubles", bw[2][0] + 3.2),
        "kwt_36": word_time(b2, "thirty-six", bw[2][0] + 3.7),
        "kwt_migrant": word_time(b2, "migrant", bw[2][1] - 2.2),
        # Beat 3: Family Shield ("living with family, one in four in India, and one in three in the Philippines")
        "fam_start": bw[3][0] + 0.12,
        "fam_90": word_time(b3, "family", bw[3][0] + 4.3),
        "ind_smash": word_time(b3, "four", bw[3][0] + 5.5),
        "phl_smash": word_time(b3, "three", bw[3][0] + 7.0),
        "fam_why": word_time(b3, "Philippines", bw[3][0] + 7.5),
        # Beat 4: Vietnam ("isn't rich at all. It's Vietnam, at just six percent")
        "vnm_start": bw[4][0] - 0.06,
        "vnm_23": word_time(b4, "rich", bw[4][0] + 3.2),
        "vnm_drop": word_time(b4, "Vietnam", bw[4][0] + 4.4),
        "vnm_6": word_time(b4, "six", bw[4][0] + 5.6),
        # Beat 5: Organic two-stage ending ("living alone ... Feeling on your own in a full house does")
        "end_alone": word_time(b5, "alone", bw[5][0] + 0.9),
        "end_full": word_time(b5, "Feeling", bw[5][0] + 2.5),
        # Beat windows
        "bw": bw,
    }
    print("[exp13] WordBoundary triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:14s} = {v:.2f}s")
    return tr


def col_pct_and_state(t: float, tr: dict) -> dict[str, dict]:
    """Compute exact continuous percentage height & gate states per column at time t."""
    bw = tr["bw"]
    st: dict[str, dict] = {}
    end_full_flash = 0.35 * clamp(1.0 - abs(t - tr["end_full"]) / 0.40) if t >= tr["end_full"] - 0.1 else 0.0

    # 0. POOR: already surging at 15% on Frame 0 (t=0.00s) -> locks 30% on "30"
    u0 = ease_out_cubic(t / max(0.25, tr["poor_30"]))
    p0 = 15.0 + 15.0 * u0
    st["poor"] = {"visible": True, "pct": p0, "gate": None, "shattered": False, "tag_on": t >= tr["poor_30"], "flash": clamp(1.0 - abs(t - tr["poor_30"]) / 0.35)}

    # 1. RICH: appears when beat 1 opens at 30% poor ref, compresses DOWN to 18% smoothly across "drops to eighteen percent"
    if t < bw[1][0] - 0.15:
        st["rich"] = {"visible": False, "pct": 0.0, "gate": None, "shattered": False, "tag_on": False, "nordic": False, "flash": 0.0}
    else:
        fade_in = ease_out_cubic((t - (bw[1][0] - 0.15)) / 0.45)
        if t < tr["rich_drops"]:
            p1 = 30.0 * fade_in
        else:
            u_d = ease_in_out_cubic((t - tr["rich_drops"]) / max(0.35, (tr["rich_18"] + 0.35) - tr["rich_drops"]))
            p1 = 30.0 - 12.0 * u_d
        st["rich"] = {
            "visible": True,
            "pct": p1,
            "gate": None,
            "shattered": False,
            "tag_on": t >= tr["rich_18"],
            "nordic": t >= tr["rich_11"],
            "nordic_a": ease_out_cubic((t - tr["rich_11"]) / 0.30) if t >= tr["rich_11"] else 0.0,
            "flash": clamp(1.0 - abs(t - tr["rich_18"]) / 0.35),
        }

    # 2. KUWAIT: Gold locks EXP 17% gate; bar rises to 17%, SHATTERS on "doubles" -> 36% by "36"
    if t < tr["kwt_start"]:
        st["kuwait"] = {"visible": False, "pct": 0.0, "gate": None, "shattered": False, "tag_on": False, "flash": 0.0}
    else:
        t0 = tr["kwt_start"]
        if t < tr["kwt_shatter"]:
            u_rise = ease_out_cubic((t - t0) / max(0.30, tr["kwt_17"] - t0))
            p2 = 17.0 * u_rise
        else:
            u_sh = ease_out_cubic((t - tr["kwt_shatter"]) / max(0.22, tr["kwt_36"] + 0.12 - tr["kwt_shatter"]))
            p2 = 17.0 + 19.0 * u_sh
        shat = t >= tr["kwt_shatter"]
        st["kuwait"] = {
            "visible": True,
            "pct": p2,
            "gate": 17.0,
            "gate_on": t >= t0 + 0.15,
            "shattered": shat,
            "shat_age": max(0.0, t - tr["kwt_shatter"]),
            "tag_on": t >= tr["kwt_migrant"],
            "flash": max(clamp(1.0 - abs(t - tr["kwt_36"]) / 0.40) if shat else 0.0, end_full_flash),
        }

    # 3. INDIA: Family Shield locks at 15%; bar pauses at 15%, SMASHES on "four" -> 25%
    if t < tr["fam_start"]:
        st["india"] = {"visible": False, "pct": 0.0, "gate": None, "shattered": False, "tag_on": False, "flash": 0.0}
    else:
        t0 = tr["fam_start"]
        if t < tr["ind_smash"]:
            u_rise = ease_out_cubic((t - t0) / max(0.30, tr["fam_90"] - t0))
            p3 = 15.0 * u_rise
        else:
            u_sm = ease_out_cubic((t - tr["ind_smash"]) / 0.42)
            p3 = 15.0 + 10.0 * u_sm
        shat = t >= tr["ind_smash"]
        st["india"] = {
            "visible": True,
            "pct": p3,
            "gate": 15.0,
            "gate_on": t >= t0 + 0.10,
            "shattered": shat,
            "shat_age": max(0.0, t - tr["ind_smash"]),
            "tag_on": t >= tr["ind_smash"] + 0.25,
            "flash": max(clamp(1.0 - abs(t - (tr["ind_smash"] + 0.2)) / 0.38) if shat else 0.0, end_full_flash),
        }

    # 4. PHILIPPINES: Shares Family Shield at 15%; pauses at 15%, SMASHES on "three" -> 33%
    if t < tr["fam_start"]:
        st["philippines"] = {"visible": False, "pct": 0.0, "gate": None, "shattered": False, "tag_on": False, "flash": 0.0}
    else:
        t0 = tr["fam_start"]
        if t < tr["phl_smash"]:
            u_rise = ease_out_cubic((t - t0) / max(0.30, tr["fam_90"] - t0))
            p4 = 15.0 * u_rise
        else:
            u_sm = ease_out_cubic((t - tr["phl_smash"]) / 0.45)
            p4 = 15.0 + 18.0 * u_sm
        shat = t >= tr["phl_smash"]
        st["philippines"] = {
            "visible": True,
            "pct": p4,
            "gate": 15.0,
            "gate_on": t >= t0 + 0.10,
            "shattered": shat,
            "shat_age": max(0.0, t - tr["phl_smash"]),
            "tag_on": t >= max(tr["phl_smash"] + 0.25, tr["fam_why"]),
            "flash": max(clamp(1.0 - abs(t - (tr["phl_smash"] + 0.2)) / 0.40) if shat else 0.0, end_full_flash),
        }

    # 5. VIETNAM: EXP 23% gate locks; bar climbs to 23% on "23", then PLUNGES on "drops" -> 6% by "6"
    if t < tr["vnm_start"]:
        st["vietnam"] = {"visible": False, "pct": 0.0, "gate": None, "shattered": False, "tag_on": False, "flash": 0.0}
    else:
        t0 = tr["vnm_start"]
        if t < tr["vnm_drop"]:
            u_rise = ease_out_cubic((t - t0) / max(0.30, tr["vnm_23"] - t0))
            p5 = 23.0 * u_rise
        else:
            u_pl = ease_in_out_cubic((t - tr["vnm_drop"]) / max(0.25, tr["vnm_6"] + 0.10 - tr["vnm_drop"]))
            p5 = 23.0 - 17.0 * u_pl
        plunged = t >= tr["vnm_drop"]
        st["vietnam"] = {
            "visible": True,
            "pct": p5,
            "gate": 23.0,
            "gate_on": t >= t0 + 0.12,
            "shattered": False,
            "plunged": plunged,
            "plunge_u": ease_out_cubic((t - tr["vnm_drop"]) / 0.55) if plunged else 0.0,
            "tag_on": t >= tr["vnm_6"] + 0.10,
            "flash": clamp(1.0 - abs(t - tr["vnm_6"]) / 0.45) if plunged else 0.0,
        }

    return st


def simulate_physics(total_frames: int, tr: dict):
    """
    Pre-simulate 240 Hz falling Gold Bullion Bars, shatter glass shards, sparks, and camera impact shake.
    """
    substeps = 8
    dt_sub = 1.0 / (FPS * substeps)
    gravity_gold = 2600.0
    gravity_shard = 1550.0

    bw = tr["bw"]
    bar_spawns = {
        "poor": [-999.0],
        "rich": np.linspace(bw[1][0] - 0.15, max(bw[1][0] + 0.5, tr["rich_twenty"]), COLS[1]["gold_bars"]).tolist(),
        "kuwait": np.linspace(tr["kwt_start"], min(tr["kwt_17"], tr["kwt_start"] + 1.3), COLS[2]["gold_bars"]).tolist(),
        "india": [tr["fam_start"], tr["fam_start"] + 0.25],
        "philippines": [tr["fam_start"] + 0.08, tr["fam_start"] + 0.33],
        "vietnam": [tr["vnm_start"], tr["vnm_start"] + 0.22, tr["vnm_start"] + 0.44],
    }

    bricks = {c["key"]: [] for c in COLS}
    spawned = {c["key"]: 0 for c in COLS}
    shards: list[dict] = []
    sparks: list[dict] = []
    clinks: list[tuple[float, int]] = []

    shatter_events = [
        ("kuwait", 2, tr["kwt_shatter"], 17.0, GLASS_CYAN, 28),
        ("india", 3, tr["ind_smash"], 15.0, SHIELD_GOLD, 22),
        ("philippines", 4, tr["phl_smash"], 15.0, SHIELD_GOLD, 26),
    ]
    shatter_done = {s[0]: False for s in shatter_events}

    # Pre-seed active crimson embers at Frame 0 on Poor's 15% bar top!
    cx0 = 0.5 * sum(col_x(0))
    for _ in range(8):
        sparks.append({
            "x": cx0 + np.random.uniform(-48, 48),
            "y": y_of_pct(15.0) + np.random.uniform(-14, 6),
            "vx": np.random.uniform(-35, 35),
            "vy": np.random.uniform(-130, -55),
            "life": np.random.uniform(0.22, 0.45),
            "max_life": 0.45,
            "kind": "crimson",
        })

    frame_bricks = []
    frame_shards = []
    frame_sparks = []
    frame_shake = []

    for fi in range(total_frames):
        t = fi / FPS
        col_st = col_pct_and_state(t, tr)

        # Spawn scheduled Gold Bullion Bars
        for ci, c in enumerate(COLS):
            k = c["key"]
            sp_ts = bar_spawns[k]
            while spawned[k] < len(sp_ts) and t >= sp_ts[spawned[k]]:
                b_idx = spawned[k]
                rest_y = float(FLOOR_Y - b_idx * GOLD_STEP)
                if k == "poor" and b_idx == 0:
                    bricks[k].append({"y": rest_y, "vy": 0.0, "idx": b_idx, "flash": 0.85, "landed": True})
                else:
                    bricks[k].append({"y": max(float(VAULT_T + 14), rest_y - 210.0), "vy": 120.0, "idx": b_idx, "flash": 0.0, "landed": False})
                spawned[k] += 1

        # Trigger glass/shield shatter explosions right on exact WordBoundary moments!
        for k, ci, t_sh, g_pct, sh_col, count in shatter_events:
            if not shatter_done[k] and t >= t_sh:
                shatter_done[k] = True
                x0, x1 = col_x(ci)
                cx = 0.5 * (x0 + x1)
                gy = y_of_pct(g_pct)
                for q in range(count):
                    px = np.random.uniform(x0 + 18, x1 - 18)
                    ang = np.random.uniform(-2.75, -0.35)
                    spd = np.random.uniform(160, 480)
                    shards.append({
                        "x": px,
                        "y": gy + np.random.uniform(-4, 4),
                        "vx": math.cos(ang) * spd + (px - cx) * 2.2,
                        "vy": math.sin(ang) * spd,
                        "ang": np.random.uniform(0, math.tau),
                        "vang": np.random.uniform(-11.0, 11.0),
                        "sz": np.random.uniform(7.0, 15.0),
                        "col": sh_col if q % 3 != 0 else TEXT_WHITE,
                        "life": np.random.uniform(0.65, 0.95),
                        "max_life": 0.95,
                    })
                for _sp in range(14):
                    ang = np.random.uniform(-2.9, -0.2)
                    spd = np.random.uniform(120, 320)
                    sparks.append({
                        "x": cx + np.random.uniform(-50, 50),
                        "y": gy,
                        "vx": math.cos(ang) * spd,
                        "vy": math.sin(ang) * spd,
                        "life": 0.45,
                        "max_life": 0.45,
                        "kind": "gold" if sh_col == SHIELD_GOLD else "cyan",
                    })

        # Keep subtle rising motion sparks through the outro so screen never freezes
        if t < tr["poor_30"] + 0.1 and fi % 2 == 0:
            sparks.append({
                "x": cx0 + np.random.uniform(-45, 45),
                "y": y_of_pct(col_st["poor"]["pct"]),
                "vx": np.random.uniform(-28, 28),
                "vy": np.random.uniform(-110, -55),
                "life": 0.36,
                "max_life": 0.36,
                "kind": "crimson",
            })
        if t >= tr["vnm_6"] - 0.15 and fi % 3 == 0:
            cx5 = 0.5 * sum(col_x(5))
            sparks.append({
                "x": cx5 + np.random.uniform(-48, 48),
                "y": y_of_pct(col_st["vietnam"]["pct"]) - 4,
                "vx": np.random.uniform(-26, 26),
                "vy": np.random.uniform(-130, -60),
                "life": 0.55,
                "max_life": 0.55,
                "kind": "cyan" if fi % 6 == 0 else "gold",
            })
        if t >= tr["end_full"] and fi % 4 == 0:
            ci_f = 3 if (fi % 8 == 0) else 4
            k_f = "india" if ci_f == 3 else "philippines"
            cx_f = 0.5 * sum(col_x(ci_f))
            sparks.append({
                "x": cx_f + np.random.uniform(-46, 46),
                "y": y_of_pct(col_st[k_f]["pct"]) - 4,
                "vx": np.random.uniform(-24, 24),
                "vy": np.random.uniform(-120, -55),
                "life": 0.50,
                "max_life": 0.50,
                "kind": "gold" if ci_f == 3 else "crimson",
            })

        # Sub-step physics at 240 Hz
        for _ in range(substeps):
            for ci, c in enumerate(COLS):
                k = c["key"]
                x0, x1 = col_x(ci)
                cx = 0.5 * (x0 + x1)
                for b in bricks[k]:
                    rest_y = float(FLOOR_Y - b["idx"] * GOLD_STEP)
                    if b["y"] < rest_y or abs(b["vy"]) > 5.0:
                        b["vy"] += gravity_gold * dt_sub
                        b["y"] += b["vy"] * dt_sub
                        if b["y"] >= rest_y:
                            b["y"] = rest_y
                            if not b["landed"]:
                                b["landed"] = True
                                b["flash"] = 1.0
                                clinks.append((t, ci))
                                for _sp in range(3):
                                    ang = np.random.uniform(-2.7, -0.4)
                                    spd = np.random.uniform(60, 150)
                                    sparks.append({
                                        "x": cx + np.random.uniform(-40, 40),
                                        "y": rest_y - GOLD_STEP + 3,
                                        "vx": math.cos(ang) * spd,
                                        "vy": math.sin(ang) * spd,
                                        "life": 0.30,
                                        "max_life": 0.30,
                                        "kind": "gold",
                                    })
                            if abs(b["vy"]) > 85.0:
                                b["vy"] = -b["vy"] * 0.24
                            else:
                                b["vy"] = 0.0
                    b["flash"] = max(0.0, b["flash"] - dt_sub * 2.8)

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

        # Damped impact shake on shatters
        sx, sy = 0.0, 0.0
        for _k, _ci, t_sh, _gp, _sc, _n in shatter_events:
            age = t - t_sh
            if 0.0 <= age < 0.24:
                amp = (4.5 if _k == "kuwait" else 3.2) * (1.0 - age / 0.24) ** 1.5
                sx += math.sin(t * 78.0) * amp
                sy += math.cos(t * 62.0) * amp
        frame_shake.append((int(round(sx)), int(round(sy))))

        frame_bricks.append({c["key"]: [(b["y"], b["flash"], b["landed"]) for b in bricks[c["key"]]] for c in COLS})
        frame_shards.append([(sh["x"], sh["y"], sh["ang"], sh["sz"], sh["col"], clamp(sh["life"] / sh["max_life"])) for sh in shards])
        frame_sparks.append([(sp["x"], sp["y"], clamp(sp["life"] / sp["max_life"]), sp["kind"]) for sp in sparks])

    return frame_bricks, frame_shards, frame_sparks, frame_shake, clinks


# ---------------------------------------------------------------------------
# Studio 48 kHz Audio Mix (WordBoundary-Locked Shatters + Plunge + Clinks)
# ---------------------------------------------------------------------------
def synthesize_music_and_sfx(voice: np.ndarray, tr: dict, clinks: list[tuple[float, int]]) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    freqs = np.select([(t % 8.0) < 2.0, (t % 8.0) < 4.0, (t % 8.0) < 6.0], [73.42, 58.27, 87.31], default=65.41)
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.34 * np.sin(phase) + 0.12 * np.sin(2.0 * phase)
    pulse_env = 0.58 + 0.42 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (92.0 / 60.0) * t))
    pad_l = 0.11 * np.sin(2.0 * math.pi * 293.66 * t + 0.35 * np.sin(2.0 * math.pi * 0.20 * t))
    pad_r = 0.11 * np.sin(2.0 * math.pi * 440.00 * t - 0.35 * np.sin(2.0 * math.pi * 0.20 * t))
    music = np.vstack([(bass * pulse_env + pad_l).astype(np.float32), (bass * pulse_env + pad_r).astype(np.float32)])

    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, kernel, mode="same")
    duck = np.where(smooth_v > 0.012, 0.075, 0.17).astype(np.float32)
    music *= np.convolve(duck, kernel, mode="same")

    sfx = np.zeros_like(voice)

    def add_tone(ts: float, f: float, amp: float, pan: float, dur: float = 0.11, decay: float = 34.0):
        i0 = int(ts * SAMPLE_RATE)
        ln = int(dur * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.45 * amp * np.sin(2.0 * math.pi * (2.0 * f) * lt)) * np.exp(-lt * decay)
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

    # 1. Gold bullion landing clinks
    last_c = -1.0
    penta = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]
    for ts, ci in clinks:
        if ts - last_c < 0.06:
            continue
        last_c = ts
        add_tone(ts, penta[ci % len(penta)], 0.062, 0.12 + 0.15 * ci, dur=0.11, decay=34.0)

    # 2. Expected Gate / Family Shield lock pings
    for ts_g, pan in [(tr["kwt_start"] + 0.15, 0.42), (tr["fam_start"] + 0.10, 0.65), (tr["vnm_start"] + 0.12, 0.88)]:
        add_tone(ts_g, 660.0, 0.055, pan, dur=0.09, decay=35.0)
        add_tone(ts_g + 0.07, 880.0, 0.060, pan, dur=0.11, decay=30.0)

    # 3. Shatter explosions right on WordBoundary moments ("doubles", "25", "33")
    add_shatter(tr["kwt_shatter"], 0.42)
    add_shatter(tr["ind_smash"], 0.58)
    add_shatter(tr["phl_smash"], 0.72)

    # 4. Vietnam downward glide + major chord resolution
    i0 = int(tr["vnm_drop"] * SAMPLE_RATE)
    dur_p = max(0.25, tr["vnm_6"] - tr["vnm_drop"])
    ln_p = int(dur_p * SAMPLE_RATE)
    if i0 >= 0 and i0 + ln_p < n:
        lt = np.linspace(0.0, dur_p, ln_p, dtype=np.float32)
        f_sw = 780.0 * ((260.0 / 780.0) ** (lt / dur_p))
        gl = (0.09 * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 4.5)).astype(np.float32)
        sfx[0, i0 : i0 + ln_p] += gl * 0.25
        sfx[1, i0 : i0 + ln_p] += gl * 0.75

    for q, f_ch in enumerate([523.25, 659.25, 783.99, 1174.66]):
        add_tone(tr["vnm_6"] + q * 0.045, f_ch, 0.065, 0.85, dur=0.45, decay=7.5)

    fade_out_n = min(int(0.40 * SAMPLE_RATE), n)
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
    for y in range(420, 1760, 48):
        for x in range(32, WIDTH, 48):
            draw.point((x, y), fill=(18, 28, 50))
    draw.rectangle((0, 0, WIDTH // 2, 10), fill=CRIMSON_HI)
    draw.rectangle((WIDTH // 2, 0, WIDTH, 10), fill=GOLD_HI)
    draw.rectangle((0, HEIGHT - 10, WIDTH // 2, HEIGHT), fill=CRIMSON_HI)
    draw.rectangle((WIDTH // 2, HEIGHT - 10, WIDTH, HEIGHT), fill=GOLD_HI)

    draw.text((WIDTH // 2, 22), "MOVINGDATA · GALLUP 142 COUNTRIES · EXPECTATION vs REALITY", font=get_font(FONT_MONO, 20), fill=GOLD_HI, anchor="ma")
    draw.text((WIDTH // 2, 54), "DOES MONEY CURE LONELINESS?", font=get_font(FONT_BOLD, 54), fill=TEXT_WHITE, anchor="ma")

    # 3-swatch vector legend bar (y = 274..310)
    draw_rrect(draw, (44, 274, WIDTH - 44, 310), r=11, fill=(13, 19, 36), outline=(38, 52, 84), width=1)
    f_leg = get_font(FONT_BOLD, 18)
    draw.rectangle((62, 284, 78, 300), fill=CRIMSON_HI, outline=CRIMSON_CAP, width=1)
    draw.text((86, 282), "LONELY % (TALLER = WORSE)", font=f_leg, fill=CRIMSON_HI)

    draw.line((462, 292, 476, 292), fill=GLASS_CYAN, width=3)
    draw.line((482, 292, 496, 292), fill=GLASS_CYAN, width=3)
    draw.text((504, 282), "EXPECTED GATE", font=f_leg, fill=GLASS_CYAN)

    r_lbl = "GOLD = GDP / PERSON"
    rw = draw.textbbox((0, 0), r_lbl, font=f_leg)[2]
    rx_t = WIDTH - 62 - rw
    draw.rectangle((rx_t - 24, 284, rx_t - 8, 300), fill=GOLD_HI, outline=GOLD_CAP, width=1)
    draw.text((rx_t, 282), r_lbl, font=f_leg, fill=GOLD_HI)

    f_foot = get_font(FONT_MONO, 18)
    draw.text((WIDTH // 2, 1788), "SOURCE: GALLUP WORLD POLL (142 COUNTRIES) · WORLD BANK GDP (PPP) · OWID", font=f_foot, fill=TEXT_DIM, anchor="ma")
    return img


STATIC_BG = build_static_bg()


def draw_subtitle_pill(draw: ImageDraw.ImageDraw, t: float, text: str, word_timings: list[dict]):
    box = (44, 196, WIDTH - 44, 262)
    draw_rrect(draw, box, r=18, fill=(15, 22, 42), outline=(54, 74, 118), width=2)
    f_sub = get_font(FONT_BOLD, 29)
    tokens = text.split()
    red_kw = {"lonely", "loneliness", "poorest", "nope", "doubles", "thirty-six", "migrant", "four", "three", "india", "philippines"}
    gold_kw = {"money", "rich", "super-rich", "kuwait", "families", "family", "ninety", "full", "house", "send", "checked"}
    cyan_kw = {"less", "drops", "eighteen", "eleven", "nordics", "least", "vietnam", "six", "alone"}

    word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in tokens]
    space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
    total_w = sum(word_widths) - space_trim
    if total_w > (WIDTH - 124):
        f_sub = get_font(FONT_BOLD, 24)
        word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in tokens]
        space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
        total_w = sum(word_widths) - space_trim

    cx = (WIDTH - total_w) // 2
    cy = 214 if f_sub.size >= 28 else 217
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
        th = 0.0 if idx == 0 else bw[idx][0] - 0.18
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
        return {"india", "philippines"}
    if beat_idx == 4:
        return {"vietnam"}
    if t < tr["end_full"]:
        return {"rich", "vietnam"}
    return {"kuwait", "india", "philippines"}


def draw_dashed_h(draw: ImageDraw.ImageDraw, x0: int, x1: int, y: int, col, width: int = 2, dash: int = 8, gap: int = 6):
    x = x0
    while x < x1:
        draw.line((x, y, min(x1, x + dash), y), fill=col, width=width)
        x += dash + gap


def render_frame(
    t: float,
    tr: dict,
    bricks_now: dict[str, list[tuple[float, float, bool]]],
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
    col_st = col_pct_and_state(t, tr)

    # Dynamic Beat Banner (y = 126..182)
    m_txt, m_col = MILESTONES[b_idx]
    draw_rrect(draw, (44, 126, WIDTH - 44, 182), r=14, fill=(16, 24, 46), outline=m_col, width=2)
    f_mile = fit_font(draw, m_txt, FONT_BOLD, WIDTH - 124, 26, min_size=18)
    draw.text((WIDTH // 2, 154), m_txt, font=f_mile, fill=m_col, anchor="mm")

    # Synced Subtitle Pill (y = 196..262) — never empty
    draw_subtitle_pill(draw, t, active_sub or NARRATION_BEATS[0], sub_words)

    sx_sh, sy_sh = shake_xy

    # Column Headers (y = 320..412, rock solid)
    for ci, c in enumerate(COLS):
        k = c["key"]
        x0, x1 = col_x(ci)
        cx = (x0 + x1) // 2
        is_spot = k in spots
        draw_emblem(draw, k, cx - 26, 322, w=52, h=34)
        f_title = fit_font(draw, c["title"], FONT_BOLD, COL_W - 8, 21, min_size=15)
        draw.text((cx, 364), c["title"], font=f_title, fill=c["accent"] if is_spot else TEXT_WHITE, anchor="ma")
        f_sub = fit_font(draw, c["sub"], FONT_MONO, COL_W - 6, 14, min_size=11)
        draw.text((cx, 390), c["sub"], font=f_sub, fill=TEXT_SOFT if is_spot else TEXT_DIM, anchor="ma")

    # Arena Layer (receives micro impact shake sx_sh, sy_sh on shatters!)
    f_pct = get_font(FONT_BOLD, 34)
    f_grid = get_font(FONT_MONO, 13)
    f_gate = get_font(FONT_BOLD, 14)
    f_tag1 = get_font(FONT_BOLD, 20)
    f_tag2 = get_font(FONT_BOLD, 17)
    f_gdp = get_font(FONT_BOLD, 26)
    f_v_lbl = get_font(FONT_MONO, 12)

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
        shell_fill = (14, 21, 40) if is_spot else (10, 15, 30)
        shell_out = c["accent"] if is_spot else ((48, 66, 102) if cs["visible"] else (30, 44, 72))
        draw_rrect(draw, (x0, yt, x1, yb), r=14, fill=shell_fill, outline=shell_out, width=3 if is_spot else 2)

        # Horizontal % reference grid lines in upper chamber
        for g_pct in (10, 20, 30, 40):
            gy = int(round(zy - g_pct * PX_PER_PCT))
            draw.line((x0 + 8, gy, x1 - 8, gy), fill=(24, 34, 58), width=1)
            if ci == 0:
                draw.text((x0 + 10, gy - 14), f"{g_pct}%", font=f_grid, fill=(64, 82, 118))

        # Divider deck (ZERO_Y .. VAULT_T)
        draw.rectangle((x0 + 4, zy, x1 - 4, vt), fill=(18, 26, 48))
        draw.line((x0 + 6, zy, x1 - 6, zy), fill=(72, 92, 132), width=2)
        draw.text((cx, (zy + vt) // 2), "GDP / PERSON", font=f_v_lbl, fill=TEXT_DIM, anchor="mm")

        # Waiting state "?"
        if not cs["visible"]:
            q_p = 0.4 + 0.4 * math.sin(t * 4.0 + ci)
            draw.text((cx, (yt + zy) // 2), "?", font=get_font(FONT_BOLD, 44), fill=blend(TEXT_DIM, GOLD_HI, q_p * 0.6), anchor="mm")
            draw.text((cx, (vt + yb) // 2), "$?", font=get_font(FONT_BOLD, 30), fill=TEXT_DIM, anchor="mm")
            continue

        # --- Discrete Quantized 1% Loneliness Blocks ---
        pct = cs["pct"]
        full_blocks = int(math.floor(pct))
        rem = pct - full_blocks
        bar_top_y = zy - pct * PX_PER_PCT

        # Color transition: Rich compresses crimson -> cool steel-cyan; Vietnam plunges to electric cyan!
        if k == "vietnam":
            if cs.get("plunged"):
                u_v = cs["plunge_u"]
                lo_c = blend(CRIMSON_LO, CYAN_LO, u_v)
                hi_c = blend(CRIMSON_HI, CYAN_CONN, u_v)
            else:
                lo_c, hi_c = (128, 86, 178), (186, 136, 240)
        elif k == "rich":
            u_r = clamp((30.0 - pct) / 12.0)
            lo_c = blend(CRIMSON_LO, (44, 128, 198), u_r)
            hi_c = blend(CRIMSON_HI, CYAN_CONN, u_r)
        else:
            lo_c, hi_c = CRIMSON_LO, CRIMSON_HI

        flash_boost = cs.get("flash", 0.0)
        for bi in range(full_blocks):
            by1 = int(round(zy - bi * PX_PER_PCT - 2))
            by0 = by1 - BLOCK_H
            u_b = clamp(bi / 36.0)
            fill_c = blend(blend(lo_c, hi_c, 0.35 + 0.65 * u_b), TEXT_WHITE, flash_boost * 0.45)
            rim_c = blend(fill_c, TEXT_WHITE, 0.38)
            draw_rrect(draw, (x0 + 16, by0, x1 - 16, by1), r=4, fill=fill_c, outline=rim_c, width=1)
        if rem > 0.08:
            by1 = int(round(zy - full_blocks * PX_PER_PCT - 2))
            bh = max(4, int(round(rem * BLOCK_H)))
            draw_rrect(draw, (x0 + 16, by1 - bh, x1 - 16, by1), r=3, fill=hi_c, outline=TEXT_WHITE, width=1)

        # Nordics 11% Benchmark overlay inside RICH bar
        if k == "rich" and cs.get("nordic"):
            na = cs["nordic_a"]
            ny = int(round(zy - 11.0 * PX_PER_PCT))
            draw.line((x0 + 12, ny, x1 - 12, ny), fill=CYAN_CAP, width=3)
            draw_rrect(draw, (x0 + 12, ny + 8, x1 - 12, ny + 58), r=9, fill=(8, 32, 46), outline=blend((40, 80, 100), CYAN_CONN, na), width=2)
            draw.text((cx, ny + 22), "NORDICS 11%", font=get_font(FONT_BOLD, 17), fill=CYAN_CONN, anchor="mm")
            draw.text((cx, ny + 43), "44% LIVE ALONE", font=get_font(FONT_MONO, 12), fill=TEXT_WHITE, anchor="mm")

        # --- Expected Gate / Family Shield (Intact vs. Shattered Stubs + Overshoot Arrow) ---
        gate_pct = cs.get("gate")
        if gate_pct is not None and cs.get("gate_on"):
            gy = int(round(zy - gate_pct * PX_PER_PCT))
            gcol = SHIELD_GOLD if k in ("india", "philippines") else GLASS_CYAN
            if not cs.get("shattered"):
                if k == "vietnam" and cs.get("plunged"):
                    # Dashed gate + bold downward cyan plunge arrow to 6%!
                    draw_dashed_h(draw, x0 + 10, x1 - 10, gy, col=gcol, width=3)
                    draw_rrect(draw, (cx - 46, gy - 26, cx + 46, gy - 4), r=6, fill=(10, 26, 44), outline=gcol, width=1)
                    draw.text((cx, gy - 15), c["gate_lbl"], font=f_gate, fill=gcol, anchor="mm")
                    ay0 = gy + 10
                    ay1 = int(bar_top_y) - 46
                    if ay1 - ay0 > 26:
                        draw.line((cx, ay0, cx, ay1 - 14), fill=CYAN_CONN, width=5)
                        draw.polygon([(cx - 12, ay1 - 16), (cx + 12, ay1 - 16), (cx, ay1)], fill=CYAN_CONN)
                else:
                    # Solid glass barrier waiting to be broken!
                    draw_rrect(draw, (x0 + 10, gy - 6, x1 - 10, gy + 6), r=5, fill=blend((18, 32, 54), gcol, 0.72), outline=TEXT_WHITE, width=2)
                    draw_rrect(draw, (cx - 48, gy - 32, cx + 48, gy - 9), r=6, fill=(12, 22, 42), outline=gcol, width=1)
                    draw.text((cx, gy - 21), c["gate_lbl"], font=f_gate, fill=gcol, anchor="mm")
            else:
                # Broken jagged left & right stubs + dashed shattered horizon + overshoot arrow!
                draw_dashed_h(draw, x0 + 36, x1 - 36, gy, col=blend(gcol, TEXT_DIM, 0.5), width=2)
                draw.polygon([(x0 + 10, gy - 6), (x0 + 34, gy - 6), (x0 + 26, gy), (x0 + 36, gy + 6), (x0 + 10, gy + 6)], fill=gcol)
                draw.polygon([(x1 - 10, gy - 6), (x1 - 34, gy - 6), (x1 - 24, gy), (x1 - 36, gy + 6), (x1 - 10, gy + 6)], fill=gcol)
                draw.text((cx, gy + 18), c["gate_lbl"], font=get_font(FONT_MONO, 13), fill=gcol, stroke_width=3, stroke_fill=(12, 16, 30), anchor="mm")

        # --- Live % Readout (never overlaps intact gate!) ---
        pct_i = int(round(pct))
        pct_str = f"{pct_i}%"
        p_col = CYAN_CONN if pct_i <= 18 and k in ("rich", "vietnam") else (GOLD_HI if k == "india" else CRIMSON_HI)
        if pct_i <= 18 and k in ("rich", "vietnam"):
            p_col = CYAN_CONN
        near_intact_gate = (
            gate_pct is not None
            and cs.get("gate_on")
            and not cs.get("shattered")
            and not cs.get("plunged")
            and abs(bar_top_y - (zy - gate_pct * PX_PER_PCT)) < 48
        )
        if near_intact_gate:
            # Tuck cleanly inside top block below intact gate label
            draw.text((cx, int(bar_top_y) + 22), pct_str, font=f_pct, fill=TEXT_WHITE, stroke_width=4, stroke_fill=(12, 18, 34), anchor="mm")
        else:
            ry = max(yt + 96, int(bar_top_y) - 24)
            draw.text((cx, ry), pct_str, font=f_pct, fill=p_col, stroke_width=4, stroke_fill=(8, 12, 24), anchor="mm")

        # --- Top Shatter / Winner Badge (y = 434..502, well above 36% readout!) ---
        if c["tag"] and cs.get("tag_on"):
            t1, t2 = c["tag"]
            bcol = CYAN_CONN if k == "vietnam" else (GOLD_HI if k == "india" else CRIMSON_HI)
            draw_rrect(draw, (x0 + 10, yt + 14, x1 - 10, yt + 78), r=11, fill=(14, 22, 42), outline=bcol, width=2)
            draw.text((cx, yt + 34), t1, font=fit_font(draw, t1, FONT_BOLD, COL_W - 28, 20), fill=bcol, anchor="mm")
            draw.text((cx, yt + 59), t2, font=fit_font(draw, t2, FONT_BOLD, COL_W - 28, 17), fill=TEXT_WHITE, anchor="mm")

        # --- Ground-Floor 24K Gold Wealth Vault ---
        draw_rrect(draw, (x0 + 6, vt + 4, x1 - 6, yb - 4), r=9, fill=(10, 14, 28), outline=(44, 58, 92), width=1)
        b_list = bricks_now[k]
        landed_count = sum(1 for _, _, is_l in b_list if is_l)
        settled_top = fy - landed_count * GOLD_STEP

        for bi, (by_bot_f, flash_a, _is_l) in enumerate(b_list):
            by1 = int(round(by_bot_f)) + sy_sh
            by0 = by1 - (GOLD_STEP - 3)
            u_g = clamp(bi / 12.0)
            bc = blend(blend(GOLD_LO, GOLD_HI, u_g), GOLD_CAP, flash_a * 0.85)
            rc = GOLD_CAP if flash_a > 0.2 else blend(bc, (255, 244, 186), 0.50)
            draw_rrect(draw, (x0 + 14, by0, x1 - 14, by1), r=3, fill=bc, outline=rc, width=1)
            draw.line((x0 + 20, by0 + 2, x1 - 20, by0 + 2), fill=GOLD_CAP, width=1)

        if landed_count > 0:
            gdp_str = f"${int(round(c['gdp_k']))}K"
            gsw = draw.textbbox((0, 0), gdp_str, font=f_gdp)[2]
            py1 = min(fy - 10, settled_top + sy_sh - 7)
            py0 = max(vt + 12, py1 - 36)
            py1 = py0 + 36
            draw_rrect(draw, (cx - gsw // 2 - 12, py0, cx + gsw // 2 + 12, py1), r=8, fill=(42, 28, 8), outline=GOLD_HI, width=2)
            draw.text((cx, (py0 + py1) // 2), gdp_str, font=f_gdp, fill=GOLD_HI, anchor="mm")

    # Draw Wealth Rule diagonal guide line linking POOR 30% -> RICH 18% (clear of % text)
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

    print("[exp13] Synthesizing +0% voiceover with exact edge-tts WordBoundary timestamps...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp13] Duration {total_dur:.2f}s ({total_frames} frames); beats: " + ", ".join(f"{a:.1f}-{b:.1f}" for a, b in beat_windows))

    tr = build_triggers(beat_windows, beat_words)

    print("[exp13] Simulating 240 Hz falling Gold Bars, gate shatter shards & sparks...")
    frame_bricks, frame_shards, frame_sparks, frame_shake, clinks = simulate_physics(total_frames, tr)
    print(f"[exp13] Simulated {len(clinks)} gold bullion landings")

    def sub_at(t: float) -> tuple[str, list[dict]]:
        for s0, s1, txt, wlist in subtitles:
            if s0 <= t <= s1:
                return txt, wlist
        return subtitles[0][2], subtitles[0][3]

    if args.qa:
        if args.qa.strip().lower() == "auto":
            targets = [
                ("1_t0", 0.0),
                ("2_rich", beat_windows[1][1] - 0.15),
                ("3_kwt_gate", tr["kwt_shatter"] - 0.10),
                ("4_kwt_shatter", tr["kwt_shatter"] + 0.22),
                ("5_fam_smash", beat_windows[3][1] - 0.10),
                ("6_finale", total_dur - 0.40),
            ]
        else:
            targets = [(f"t{float(x):05.2f}", float(x)) for x in args.qa.split(",") if x.strip()]
        for lbl, tt in targets:
            fi = min(total_frames - 1, max(0, int(round(tt * FPS))))
            ft = fi / FPS
            sub_txt, sub_w = sub_at(ft)
            rgb = render_frame(ft, tr, frame_bricks[fi], frame_shards[fi], frame_sparks[fi], frame_shake[fi], sub_txt, sub_w)
            out_png = OUT_DIR / f"exp_shatter_qa_{lbl}.png"
            Image.fromarray(rgb).save(out_png)
            print(f"  saved QA -> {out_png} (t={ft:.2f}s)")
        return

    print("[exp13] Mixing 48kHz studio stereo audio synced to WordBoundary events...")
    master_audio = synthesize_music_and_sfx(voice, tr, clinks)

    print(f"[exp13] Encoding 1080x1920 H.264 + 48kHz AAC -> {OUT_VIDEO} ...")
    container = av.open(str(OUT_VIDEO), mode="w")
    v_stream = container.add_stream("libx264", rate=FPS)
    v_stream.width = WIDTH
    v_stream.height = HEIGHT
    v_stream.pix_fmt = "yuv420p"
    v_stream.options = {"crf": "18", "preset": "medium", "profile": "high"}

    a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    a_stream.bit_rate = 192000

    qa_frames = {
        0: "exp_shatter_qa_1_t0.png",
        min(total_frames - 1, int(round((beat_windows[1][1] - 0.15) * FPS))): "exp_shatter_qa_2_rich.png",
        min(total_frames - 1, int(round((tr["kwt_shatter"] + 0.22) * FPS))): "exp_shatter_qa_4_kwt_shatter.png",
        max(0, total_frames - 12): "exp_shatter_qa_6_finale.png",
    }

    for fi in range(total_frames):
        t = fi / FPS
        sub_txt, sub_w = sub_at(t)
        rgb = render_frame(t, tr, frame_bricks[fi], frame_shards[fi], frame_sparks[fi], frame_shake[fi], sub_txt, sub_w)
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
    print(f"[exp13] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
