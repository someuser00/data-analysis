#!/usr/bin/env python3
"""
EXPERIMENTAL #12 — "The 5 Night Skyscrapers: 100 Windows = 100 Adults" (Loneliness vs. Wealth)
(1080x1920 @ 30fps, 48 kHz stereo AAC)
Lives strictly in `experiments/` for Google Drive preview before promotion.

Visual Architecture (Single Unchanging Full-Screen Night Skyline Arena — Zero Mode Switches):
  - 5 tall glass-and-steel skyscrapers side-by-side (y = 432..1768, 1,336px tall):
      POOR <$5K · RICH >$40K · KUWAIT · INDIA · VIETNAM
  - Apartment Facade (25 floors x 4 windows = 100 illuminated apartment windows):
      - Crimson window = 1 adult who felt lonely a lot yesterday (solo silhouette)
      - Electric Cyan window = 1 connected adult (companion silhouettes + living night shimmer)
  - Ground-Floor 24K Gold Vault (y = 1406..1760):
      - Discrete falling & bouncing Gold Bullion Bars (1 bar = $4K GDP/person PPP)
  - Built on MovingData empirical rules (LEARNINGS.md): Frame-0 motion, t = 0.00s captions,
    VOICE_RATE = "+0%" natural cadence, <=5th-grade script, zero late freeze, DM-share close.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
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
TTS_CACHE = OUT_DIR / "cache_lonely_towers_tts"
OUT_VIDEO = OUT_DIR / "exp_lonely_towers.mp4"

# 5 Full-Screen Skyscrapers Geometry
COL_W = 186
COL_GAP = 14
COL_LEFT0 = (WIDTH - (5 * COL_W + 4 * COL_GAP)) // 2  # 47

TOWER_T = 432
TOWER_B = 1768
SIGN_T, SIGN_B = 440, 494
WIN_TOP = 504
WIN_COLS = 4
WIN_ROWS = 25
WIN_W = 31
WIN_H = 25
WIN_GX = 7
WIN_PITCH_Y = 34                     # r=24 -> y=1320..1345
MEZZ_T, MEZZ_B = 1354, 1398
VAULT_T, VAULT_B = 1406, 1760        # 354px lobby vault
FLOOR_Y = VAULT_B - 8                # 1752

BAR_USD = 4.0                        # 1 Gold Bullion Bar = $4K GDP/person
BRICK_STEP = 17                      # 14px bar + 3px gap (15 bars = 255px)

# 3-Color Semantic Night-Sky Palette
BG_TOP = (6, 9, 20)
BG_BOT = (11, 16, 34)
TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (176, 190, 218)
TEXT_DIM = (106, 122, 154)

CRIMSON_LO = (192, 28, 58)
CRIMSON_HI = (252, 62, 94)
CRIMSON_CAP = (255, 206, 216)

CYAN_LO = (22, 168, 162)
CYAN_CONN = (52, 242, 222)
CYAN_CAP = (212, 255, 250)

GOLD_LO = (214, 148, 20)
GOLD_HI = (255, 212, 60)
GOLD_CAP = (255, 246, 188)

TOWERS = [
    {
        "key": "poor",
        "title": "POOR <$5K",
        "sub": "25 NATIONS",
        "lonely": 30,
        "gdp_k": 3.0,
        "gold_bars": 1,
        "badge": ("7% LIVE SOLO", TEXT_SOFT),
        "accent": (248, 88, 108),
    },
    {
        "key": "rich",
        "title": "RICH >$40K",
        "sub": "42 NATIONS",
        "lonely": 18,
        "gdp_k": 61.0,
        "gold_bars": 15,
        "badge": ("NORDICS: 11%", CYAN_CONN),
        "accent": CYAN_CONN,
    },
    {
        "key": "kuwait",
        "title": "KUWAIT",
        "sub": "GULF HUB",
        "lonely": 36,
        "gdp_k": 47.0,
        "gold_bars": 12,
        "badge": ("MIGRANT HUB?", CRIMSON_HI),
        "accent": (255, 112, 136),
    },
    {
        "key": "india",
        "title": "INDIA",
        "sub": "FAMILY FIRST",
        "lonely": 25,
        "gdp_k": 9.4,
        "gold_bars": 2,
        "badge": ("92% FAMILY", GOLD_HI),
        "accent": (255, 162, 64),
    },
    {
        "key": "vietnam",
        "title": "VIETNAM",
        "sub": "#1 CONNECTED",
        "lonely": 6,
        "gdp_k": 14.4,
        "gold_bars": 4,
        "badge": ("#1 ON EARTH!", CYAN_CONN),
        "accent": CYAN_CONN,
    },
]

NARRATION_BEATS = [
    "Does money cure loneliness? Across 142 countries, each tower shows 100 adults yesterday. In poor nations, 30 feel lonely.",
    "Now look at rich countries. Wealth jumps twenty times, and loneliness drops to 18. In Nordic nations it hits 11, though nearly half live alone.",
    "So why does rich Kuwait break the rule? 36 in 100 feel lonely. Could it be migrant workers living far from home?",
    "And what about India? 92 percent live with family, yet 25 in 100 feel lonely, and 33 in the Philippines. Why?",
    "Then there is Vietnam. Middle income, yet only 6 in 100 feel lonely — the least lonely country on Earth.",
    "Send this to someone far from home — what really keeps us connected?",
]

MILESTONES = [
    ("142 COUNTRIES · POOR NATIONS (<$5K): 30 IN 100 LONELY", CRIMSON_HI),
    ("RICH NATIONS (>$40K): DROPS TO 18 · NORDICS JUST 11!", CYAN_CONN),
    ("TWIST 1 · RICH KUWAIT HITS 36/100 — MIGRANT WORKERS?", CRIMSON_HI),
    ("TWIST 2 · INDIA 92% FAMILY HOMES, YET 25/100 LONELY?", GOLD_HI),
    ("TWIST 3 · VIETNAM: ONLY 6 IN 100 — #1 LEAST LONELY!", CYAN_CONN),
    ("SEND THIS TO SOMEONE FAR FROM HOME · WHO DO YOU MISS?", GOLD_HI),
]


# ---------------------------------------------------------------------------
# Fonts & Drawing Utilities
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


def fit_font(draw: ImageDraw.ImageDraw, text: str, path: str, max_w: int, size: int, min_size: int = 16) -> ImageFont.FreeTypeFont:
    while size > min_size and draw.textbbox((0, 0), text, font=get_font(path, size))[2] > max_w:
        size -= 1
    return get_font(path, size)


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_out_cubic(u: float) -> float:
    u = clamp(u)
    return 1.0 - (1.0 - u) ** 3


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


def draw_emblem(draw: ImageDraw.ImageDraw, key: str, x0: int, y0: int, w: int = 58, h: int = 36):
    """Crisp PIL vector emblems/flags (zero Unicode symbols that can render as boxes)."""
    x1, y1 = x0 + w, y0 + h
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    if key == "poor":
        draw.rectangle((x0, y0, x1, y1), fill=(36, 20, 32))
        draw.rectangle((x0, y0, x1, y0 + 5), fill=CRIMSON_HI)
        draw.ellipse((cx - 8, cy - 6, cx + 8, cy + 10), fill=GOLD_LO, outline=GOLD_HI, width=2)
        draw.ellipse((cx - 3, cy - 1, cx + 3, cy + 5), fill=GOLD_CAP)
        draw.rectangle((x0, y0, x1, y1), outline=CRIMSON_HI, width=2)
        return
    if key == "rich":
        draw.rectangle((x0, y0, x1, y1), fill=(18, 44, 96))
        crown = [
            (cx - 17, cy + 9),
            (cx - 19, cy - 6),
            (cx - 8, cy + 1),
            (cx, cy - 10),
            (cx + 8, cy + 1),
            (cx + 19, cy - 6),
            (cx + 17, cy + 9),
        ]
        draw.polygon(crown, fill=GOLD_HI, outline=GOLD_CAP)
        draw.rectangle((cx - 17, cy + 9, cx + 17, cy + 12), fill=GOLD_LO)
        draw.rectangle((x0, y0, x1, y1), outline=CYAN_CONN, width=2)
        return
    if key == "kuwait":
        sh = h // 3
        draw.rectangle((x0, y0, x1, y0 + sh), fill=(0, 154, 68))
        draw.rectangle((x0, y0 + sh, x1, y0 + 2 * sh), fill=(246, 248, 255))
        draw.rectangle((x0, y0 + 2 * sh, x1, y1), fill=(206, 17, 38))
        draw.polygon([(x0, y0), (x0 + 16, y0 + sh), (x0 + 16, y0 + 2 * sh), (x0, y1)], fill=(18, 20, 26))
    elif key == "india":
        sh = h // 3
        draw.rectangle((x0, y0, x1, y0 + sh), fill=(255, 153, 51))
        draw.rectangle((x0, y0 + sh, x1, y0 + 2 * sh), fill=(245, 248, 255))
        draw.rectangle((x0, y0 + 2 * sh, x1, y1), fill=(19, 136, 8))
        draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), outline=(24, 48, 160), width=2)
    elif key == "vietnam":
        draw.rectangle((x0, y0, x1, y1), fill=(218, 37, 29))
        r_out, r_in = 11.5, 4.6
        pts = []
        for k in range(10):
            ang = -math.pi / 2 + k * math.pi / 5
            rr = r_out if k % 2 == 0 else r_in
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        draw.polygon(pts, fill=(255, 224, 32))
    draw.rectangle((x0, y0, x1, y1), outline=(74, 92, 128), width=1)


# ---------------------------------------------------------------------------
# TTS + Voice Track (Natural +0% Voice + 0.55s Breath Pauses + Bridged Subtitles)
# ---------------------------------------------------------------------------
async def _tts_save(text: str, out_mp3: Path) -> None:
    tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
    for attempt in range(5):
        try:
            tmp_mp3.unlink(missing_ok=True)
            comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE)
            await comm.save(str(tmp_mp3))
            if tmp_mp3.exists() and tmp_mp3.stat().st_size > 500:
                tmp_mp3.replace(out_mp3)
                return
        except Exception as exc:
            if attempt == 4:
                raise
            print(f"  [tts retry {attempt + 1}/4] {exc}")
            await asyncio.sleep(1.2 * (attempt + 1))


def decode_audio_48k_stereo(path: Path) -> np.ndarray:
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
        return np.zeros((2, 0), dtype=np.float32)
    arr = np.concatenate(chunks, axis=1).astype(np.float32)
    mono = np.abs(arr).max(axis=0)
    nz = np.where(mono > 0.008)[0]
    if len(nz) > 0:
        s0 = max(0, int(nz[0]) - int(0.08 * SAMPLE_RATE))
        s1 = min(arr.shape[1], int(nz[-1]) + int(0.12 * SAMPLE_RATE))
        arr = arr[:, s0:s1]
    fade_n = min(int(0.025 * SAMPLE_RATE), arr.shape[1] // 4)
    if fade_n > 1:
        fade = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32))
        arr[:, :fade_n] *= fade
        arr[:, -fade_n:] *= fade[::-1]
    return arr


def build_voice_and_subtitles() -> tuple[np.ndarray, list[tuple[float, float]], list[tuple[float, float, str]], float]:
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips: list[np.ndarray] = []
    for idx, txt in enumerate(NARRATION_BEATS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"tbeat_{idx}_{h}.mp3"
        if not mp3_path.exists() or mp3_path.stat().st_size < 500:
            asyncio.run(_tts_save(txt, mp3_path))
        clips.append(decode_audio_48k_stereo(mp3_path))

    lead_in = 0.22
    inter_gap = 0.55
    tail_pad = 0.45

    beat_windows: list[tuple[float, float]] = []
    cursor = lead_in
    for clip in clips:
        dur = clip.shape[1] / SAMPLE_RATE
        beat_windows.append((cursor, cursor + dur))
        cursor += dur + inter_gap
    total_dur = beat_windows[-1][1] + tail_pad
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))

    voice = np.zeros((2, total_samples), dtype=np.float32)
    subtitles: list[tuple[float, float, str]] = []

    for (t0, t1), clip, txt in zip(beat_windows, clips, NARRATION_BEATS):
        i0 = int(round(t0 * SAMPLE_RATE))
        i1 = min(total_samples, i0 + clip.shape[1])
        voice[:, i0:i1] += clip[:, : i1 - i0]

        words = txt.split()
        chunks: list[str] = []
        cur_w: list[str] = []
        for w in words:
            cur_w.append(w)
            if len(cur_w) >= 5 or (len(cur_w) >= 3 and w.endswith((",", ".", ":", "—", "?"))):
                chunks.append(" ".join(cur_w))
                cur_w = []
        if cur_w:
            if chunks and len(cur_w) <= 2:
                chunks[-1] = chunks[-1] + " " + " ".join(cur_w)
            else:
                chunks.append(" ".join(cur_w))

        total_chars = max(1, sum(len(c) for c in chunks))
        sc = t0
        for ch in chunks:
            cdur = (t1 - t0) * (len(ch) / total_chars)
            subtitles.append((sc, sc + cdur, ch))
            sc += cdur

    if subtitles:
        bridged: list[tuple[float, float, str]] = []
        for idx, (s0, _s1, txt) in enumerate(subtitles):
            start_t = 0.0 if idx == 0 else s0
            end_t = subtitles[idx + 1][0] if idx + 1 < len(subtitles) else total_dur
            bridged.append((start_t, end_t, txt))
        subtitles = bridged

    return voice, beat_windows, subtitles, total_dur


# ---------------------------------------------------------------------------
# Timeline & 240 Hz Skyscraper Physics Simulation
# ---------------------------------------------------------------------------
def build_schedules(beat_windows: list[tuple[float, float]]) -> dict:
    """
    Build per-tower reveal intervals, 100-window ignition timestamps, and gold bar drop schedules.
    Tower 0 starts pre-ignited with active flashes at t=0.00s (Frame-0 motion!).
    """
    bw = beat_windows
    rev_windows = [
        (-0.90, bw[0][1] - 0.30),                  # Poor <$5K: ~18 windows lit at t=0, fills across Beat 0
        (bw[1][0] - 0.20, bw[1][1] - 0.30),        # Rich >$40K: builds across all of Beat 1 (~8.5s)
        (bw[2][0] - 0.15, bw[2][1] - 0.30),        # Kuwait: Beat 2
        (bw[3][0] - 0.15, bw[3][1] - 0.30),        # India: Beat 3
        (bw[4][0] - 0.15, bw[4][1] + 0.15),        # Vietnam: fills right to Beat 5 start (~3.5s hold)
    ]

    # For each tower, windows 0..(lonely-1) are CRIMSON (top down) and lonely..99 are CYAN (bottom up).
    # Both sections ignite in parallel across the reveal interval so Frame 0 already shows both colors.
    win_ign: list[np.ndarray] = []
    bar_spawns: list[list[float]] = []

    for ci, tw in enumerate(TOWERS):
        t0, t1 = rev_windows[ci]
        span = max(0.5, t1 - t0)
        lonely_n = tw["lonely"]
        conn_n = 100 - lonely_n
        ign = np.zeros(100, dtype=np.float64)

        if ci == 0:
            # Frame 0 guarantees ~18 windows lit (6 red top, 12 cyan bottom) with 3 mid-flash in [-0.22, -0.02]
            red_ts = np.concatenate([
                np.array([-0.75, -0.62, -0.48, -0.36, -0.21, -0.09]),
                np.linspace(0.05, t1, max(1, lonely_n - 6)),
            ])[:lonely_n]
            cyan_ts = np.concatenate([
                np.array([-0.82, -0.74, -0.66, -0.58, -0.50, -0.42, -0.35, -0.29, -0.24, -0.17, -0.05, -0.02]),
                np.linspace(0.03, t1, max(1, conn_n - 12)),
            ])[:conn_n]
            for r in range(lonely_n):
                ign[r] = float(red_ts[r])
            for c_i in range(conn_n):
                w_idx = 99 - c_i
                ign[w_idx] = float(cyan_ts[c_i])
        else:
            for r in range(lonely_n):
                u = (r + 0.35) / max(1, lonely_n)
                ign[r] = t0 + u * span
            for c_i in range(conn_n):
                w_idx = 99 - c_i
                u = (c_i + 0.25) / max(1, conn_n)
                ign[w_idx] = t0 + u * span
        win_ign.append(ign)

        n_bars = tw["gold_bars"]
        if ci == 0:
            # Bar 0 already settled on vault floor at Frame 0!
            bar_spawns.append([-999.0])
        else:
            drop_span = min(span * 0.72, max(0.8, 0.36 * max(1, n_bars - 1)))
            sp_ts = np.linspace(t0 + 0.04, t0 + 0.04 + drop_span, n_bars).tolist()
            bar_spawns.append(sp_ts)

    return {
        "rev_windows": rev_windows,
        "win_ign": win_ign,
        "bar_spawns": bar_spawns,
        "beat_windows": bw,
    }


def active_beat_index(t: float, beat_windows: list[tuple[float, float]]) -> int:
    for idx in range(len(beat_windows) - 1, -1, -1):
        threshold = 0.0 if idx == 0 else beat_windows[idx][0] - 0.18
        if t >= threshold:
            return idx
    return 0


def simulate_skyline(total_frames: int, sched: dict):
    """
    Pre-simulate 240 Hz falling & bouncing $4K Gold Bullion Bars + spark particles.
    Captures clinks (gold landings) & window switch ticks for crisp 48kHz stereo SFX.
    """
    substeps = 8
    dt_sub = 1.0 / (FPS * substeps)
    gravity = 2600.0

    bw = sched["beat_windows"]
    win_ign = sched["win_ign"]
    bar_spawns = sched["bar_spawns"]

    bricks: dict[str, list[dict]] = {tw["key"]: [] for tw in TOWERS}
    spawned: dict[str, int] = {tw["key"]: 0 for tw in TOWERS}
    prev_lit_red = [0] * len(TOWERS)
    kuwait_burst_done = False

    sparks: list[dict] = []
    clinks: list[tuple[float, int]] = []
    win_ticks: list[tuple[float, int, bool]] = []

    frame_bricks: list[dict[str, list[tuple[float, float, bool]]]] = []
    frame_sparks: list[list[tuple[float, float, float, str]]] = []

    # Pre-seed 1 gentle gold sparkle on Tower 0's settled bar + subtle top flash sparks on Frame 0
    cx0 = 0.5 * sum(col_x(0))
    for _ in range(3):
        sparks.append({
            "x": cx0 + np.random.uniform(-45, 45),
            "y": float(FLOOR_Y - BRICK_STEP - 6),
            "vx": np.random.uniform(-28, 28),
            "vy": np.random.uniform(-110, -55),
            "life": 0.42,
            "max_life": 0.42,
            "kind": "gold",
        })

    for fi in range(total_frames):
        t = fi / FPS

        # Track window ignitions for SFX and Kuwait >30% crimson-gold burst
        for ci, tw in enumerate(TOWERS):
            ign = win_ign[ci]
            lit_red = int(np.sum(ign[: tw["lonely"]] <= t))
            lit_tot = int(np.sum(ign <= t))
            if fi > 0 and lit_tot > prev_lit_red[ci]:
                is_red_now = lit_red > (prev_lit_red[ci] if ci == -1 else 0)
                win_ticks.append((t, ci, lit_red > 0 and lit_tot <= tw["lonely"] + 4))
            prev_lit_red[ci] = lit_tot

            if ci == 2 and not kuwait_burst_done and lit_red >= 30:
                kuwait_burst_done = True
                x0, x1 = col_x(ci)
                cx = 0.5 * (x0 + x1)
                row_y = WIN_TOP + (30 // WIN_COLS) * WIN_PITCH_Y
                for _sp in range(18):
                    ang = np.random.uniform(0, math.tau)
                    spd = np.random.uniform(80, 240)
                    sparks.append({
                        "x": cx + np.random.uniform(-55, 55),
                        "y": float(row_y),
                        "vx": math.cos(ang) * spd,
                        "vy": math.sin(ang) * spd - 40.0,
                        "life": 0.52,
                        "max_life": 0.52,
                        "kind": "crimson" if _sp % 2 == 0 else "gold",
                    })

        # Keep celebration cyan/gold sparks rising off Vietnam once revealed through the final frame!
        if t >= bw[4][1] - 0.6 and (fi % 3 == 0):
            x0, x1 = col_x(4)
            cx = 0.5 * (x0 + x1)
            sparks.append({
                "x": cx + np.random.uniform(-62, 62),
                "y": float(WIN_TOP + np.random.uniform(60, 420)),
                "vx": np.random.uniform(-24, 24),
                "vy": np.random.uniform(-125, -55),
                "life": 0.58,
                "max_life": 0.58,
                "kind": "cyan" if fi % 6 == 0 else "gold",
            })

        # Spawn scheduled gold bullion bars
        for ci, tw in enumerate(TOWERS):
            k = tw["key"]
            sp_ts = bar_spawns[ci]
            while spawned[k] < len(sp_ts) and t >= sp_ts[spawned[k]]:
                b_idx = spawned[k]
                rest_y = float(FLOOR_Y - b_idx * BRICK_STEP)
                if ci == 0 and b_idx == 0:
                    bricks[k].append({
                        "y": rest_y,
                        "vy": 0.0,
                        "idx": b_idx,
                        "flash": 0.85,
                        "landed": True,
                    })
                else:
                    spawn_y = max(float(VAULT_T + 22), rest_y - 235.0)
                    bricks[k].append({
                        "y": spawn_y,
                        "vy": 120.0,
                        "idx": b_idx,
                        "flash": 0.0,
                        "landed": False,
                    })
                spawned[k] += 1

        # 240 Hz sub-stepping
        for _ in range(substeps):
            for ci, tw in enumerate(TOWERS):
                k = tw["key"]
                x0, x1 = col_x(ci)
                cx = 0.5 * (x0 + x1)
                for b in bricks[k]:
                    rest_y = float(FLOOR_Y - b["idx"] * BRICK_STEP)
                    if b["y"] < rest_y or abs(b["vy"]) > 5.0:
                        b["vy"] += gravity * dt_sub
                        b["y"] += b["vy"] * dt_sub
                        if b["y"] >= rest_y:
                            b["y"] = rest_y
                            if not b["landed"]:
                                b["landed"] = True
                                b["flash"] = 1.0
                                clinks.append((t, ci))
                                for _sp in range(4):
                                    ang = np.random.uniform(-2.7, -0.4)
                                    spd = np.random.uniform(70, 175)
                                    sparks.append({
                                        "x": cx + np.random.uniform(-48, 48),
                                        "y": rest_y - BRICK_STEP + 4,
                                        "vx": math.cos(ang) * spd,
                                        "vy": math.sin(ang) * spd,
                                        "life": 0.34,
                                        "max_life": 0.34,
                                        "kind": "gold",
                                    })
                            if abs(b["vy"]) > 90.0:
                                b["vy"] = -b["vy"] * 0.24
                            else:
                                b["vy"] = 0.0
                    b["flash"] = max(0.0, b["flash"] - dt_sub * 2.8)

            alive = []
            for sp in sparks:
                sp["x"] += sp["vx"] * dt_sub
                sp["y"] += sp["vy"] * dt_sub
                if sp["kind"] == "gold":
                    sp["vy"] += 460.0 * dt_sub
                sp["life"] -= dt_sub
                if sp["life"] > 0:
                    alive.append(sp)
            sparks = alive

        frame_bricks.append({
            tw["key"]: [(b["y"], b["flash"], b["landed"]) for b in bricks[tw["key"]]]
            for tw in TOWERS
        })
        frame_sparks.append([
            (sp["x"], sp["y"], clamp(sp["life"] / sp["max_life"]), sp["kind"])
            for sp in sparks
        ])

    return frame_bricks, frame_sparks, clinks, win_ticks


# ---------------------------------------------------------------------------
# Studio Audio Mix (48 kHz Stereo: +0% Voice + 112 BPM Groove + Clinks & Ticks)
# ---------------------------------------------------------------------------
def synthesize_music_and_sfx(
    voice: np.ndarray,
    clinks: list[tuple[float, int]],
    win_ticks: list[tuple[float, int, bool]],
    vietnam_done_t: float,
) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    freqs = np.select(
        [(t % 8.0) < 2.0, (t % 8.0) < 4.0, (t % 8.0) < 6.0],
        [73.42, 58.27, 87.31],
        default=65.41,
    )
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.46 * np.sin(phase) + 0.19 * np.sin(2.0 * phase)
    pulse_env = 0.36 + 0.64 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (112.0 / 60.0) * t)) ** 2
    pad_l = 0.12 * np.sin(2.0 * math.pi * 293.66 * t + 0.35 * np.sin(2.0 * math.pi * 0.25 * t))
    pad_r = 0.12 * np.sin(2.0 * math.pi * 440.00 * t - 0.35 * np.sin(2.0 * math.pi * 0.25 * t))
    music = np.vstack([
        (bass * pulse_env + pad_l).astype(np.float32),
        (bass * pulse_env + pad_r).astype(np.float32),
    ])

    v_env = np.abs(voice).max(axis=0)
    win = int(0.18 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, kernel, mode="same")
    duck = np.where(smooth_v > 0.015, 0.10, 0.25).astype(np.float32)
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

    # Opening switch-on swell at t=0.04s
    add_tone(0.04, 523.25, 0.09, 0.20, dur=0.22, decay=18.0)

    # Crystalline pentatonic clinks on gold bullion landings
    last_clink_t = -1.0
    pentatonic = [587.33, 659.25, 783.99, 880.00, 1046.50]
    for ts, ci in clinks:
        if ts - last_clink_t < 0.065:
            continue
        last_clink_t = ts
        pan = 0.16 + 0.17 * ci
        add_tone(ts, pentatonic[ci % len(pentatonic)], 0.068, pan, dur=0.12, decay=32.0)

    # Soft high-glass apartment light switch ticks (rate-limited >= 0.075s)
    last_tick_t = -1.0
    for ts, ci, _is_red in win_ticks:
        if ts - last_tick_t < 0.075:
            continue
        last_tick_t = ts
        pan = 0.16 + 0.17 * ci
        f_tick = 1174.66 + 110.0 * (ci % 3)
        add_tone(ts, f_tick, 0.024, pan, dur=0.045, decay=70.0)

    # Warm triad chime when Vietnam locks #1 connected
    for q, f_tri in enumerate([783.99, 987.77, 1174.66, 1567.98]):
        add_tone(vietnam_done_t + q * 0.075, f_tri, 0.065, 0.80, dur=0.42, decay=8.5)

    fade_out_n = min(int(0.40 * SAMPLE_RATE), n)
    music[:, -fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)

    return np.tanh((voice * 1.06 + music + sfx) * 0.95).astype(np.float32)


# ---------------------------------------------------------------------------
# Static Night-Sky Canvas & Frame Renderer
# ---------------------------------------------------------------------------
def build_static_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    # Subtle distant star grid in night sky
    rng = np.random.RandomState(19)
    for _ in range(95):
        sx = int(rng.randint(18, WIDTH - 18))
        sy = int(rng.randint(20, 420))
        b = int(rng.randint(36, 95))
        draw.point((sx, sy), fill=(b, b + 12, b + 36))
    for y in range(440, 1760, 48):
        for x in range(32, WIDTH, 48):
            draw.point((x, y), fill=(18, 28, 50))
    # Top & bottom 10px 3-color brand rule
    draw.rectangle((0, 0, WIDTH // 2, 10), fill=CRIMSON_HI)
    draw.rectangle((WIDTH // 2, 0, WIDTH, 10), fill=GOLD_HI)
    draw.rectangle((0, HEIGHT - 10, WIDTH // 2, HEIGHT), fill=CRIMSON_HI)
    draw.rectangle((WIDTH // 2, HEIGHT - 10, WIDTH, HEIGHT), fill=GOLD_HI)

    # Kicker + Title
    f_kick = get_font(FONT_MONO, 21)
    kicker = "MOVINGDATA · 142 COUNTRIES · 100 WINDOWS = 100 ADULTS"
    draw.text((WIDTH // 2, 24), kicker, font=f_kick, fill=GOLD_HI, anchor="ma")

    f_title = get_font(FONT_BOLD, 54)
    draw.text((WIDTH // 2, 56), "DOES MONEY CURE LONELINESS?", font=f_title, fill=TEXT_WHITE, anchor="ma")

    # Slim 3-swatch legend bar (y = 278..314) using vector rectangles (NO emojis/Unicode triangles!)
    draw_rrect(draw, (44, 278, WIDTH - 44, 314), r=11, fill=(13, 19, 36), outline=(38, 52, 84), width=1)
    f_leg = get_font(FONT_BOLD, 20)
    # Left: Red = Lonely
    draw.rectangle((66, 287, 84, 305), fill=CRIMSON_HI, outline=CRIMSON_CAP, width=1)
    draw.text((94, 285), "RED = LONELY", font=f_leg, fill=CRIMSON_HI)
    # Center: Cyan = Connected
    c_lbl = "CYAN = CONNECTED"
    cw = draw.textbbox((0, 0), c_lbl, font=f_leg)[2]
    cx_start = WIDTH // 2 - (cw + 28) // 2
    draw.rectangle((cx_start, 287, cx_start + 18, 305), fill=CYAN_CONN, outline=CYAN_CAP, width=1)
    draw.text((cx_start + 28, 285), c_lbl, font=f_leg, fill=CYAN_CONN)
    # Right: Gold = GDP / Person
    r_lbl = "GOLD = GDP / PERSON"
    rw = draw.textbbox((0, 0), r_lbl, font=f_leg)[2]
    rx_text = WIDTH - 66 - rw
    draw.rectangle((rx_text - 28, 287, rx_text - 10, 305), fill=GOLD_HI, outline=GOLD_CAP, width=1)
    draw.text((rx_text, 285), r_lbl, font=f_leg, fill=GOLD_HI)

    # Clean Source Footer (y = 1788 < 1840 safe margin)
    f_foot = get_font(FONT_MONO, 20)
    foot = "SOURCE: GALLUP WORLD POLL (142 COUNTRIES) · WORLD BANK GDP (PPP) · OWID"
    draw.text((WIDTH // 2, 1788), foot, font=f_foot, fill=TEXT_DIM, anchor="ma")
    return img


STATIC_BG = build_static_bg()


def draw_subtitle_pill(draw: ImageDraw.ImageDraw, text: str):
    box = (44, 198, WIDTH - 44, 264)
    draw_rrect(draw, box, r=18, fill=(15, 22, 42), outline=(54, 74, 118), width=2)
    f_sub = get_font(FONT_BOLD, 29)
    words = text.split()
    red_kw = {"lonely", "poor", "break", "migrant", "30", "36", "25", "33"}
    gold_kw = {"money", "wealth", "twenty", "92", "family", "why", "home", "send", "really", "142", "100"}
    cyan_kw = {"rich", "nordic", "18", "11", "6", "vietnam", "least", "connected"}

    word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in words]
    space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
    total_w = sum(word_widths) - space_trim
    if total_w > (WIDTH - 124):
        f_sub = get_font(FONT_BOLD, 24)
        word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in words]
        space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
        total_w = sum(word_widths) - space_trim

    cx = (WIDTH - total_w) // 2
    cy = 216 if f_sub.size >= 28 else 219
    for w, ww in zip(words, word_widths):
        clean_w = w.lower().strip(".,:—?!")
        if clean_w in red_kw:
            col = CRIMSON_HI
        elif clean_w in gold_kw:
            col = GOLD_HI
        elif clean_w in cyan_kw:
            col = CYAN_CONN
        else:
            col = TEXT_WHITE
        draw.text((cx, cy), w, font=f_sub, fill=col)
        cx += ww


def spotlight_set(beat_idx: int) -> set[str]:
    if beat_idx == 0:
        return {"poor"}
    if beat_idx == 1:
        return {"poor", "rich"}
    if beat_idx == 2:
        return {"kuwait"}
    if beat_idx == 3:
        return {"india"}
    if beat_idx == 4:
        return {"vietnam"}
    return {"kuwait", "india", "vietnam"}


def render_frame(
    t: float,
    sched: dict,
    bricks_now: dict[str, list[tuple[float, float, bool]]],
    sparks_now: list[tuple[float, float, float, str]],
    active_sub: str,
) -> np.ndarray:
    img = STATIC_BG.copy()
    draw = ImageDraw.Draw(img)

    bw = sched["beat_windows"]
    rev_windows = sched["rev_windows"]
    win_ign = sched["win_ign"]
    b_idx = active_beat_index(t, bw)
    spots = spotlight_set(b_idx)

    # Dynamic Milestone / Question Banner (y = 128..184)
    m_txt, m_col = MILESTONES[b_idx]
    draw_rrect(draw, (44, 128, WIDTH - 44, 184), r=14, fill=(16, 24, 46), outline=m_col, width=2)
    f_mile = fit_font(draw, m_txt, FONT_BOLD, WIDTH - 124, 27, min_size=20)
    draw.text((WIDTH // 2, 156), m_txt, font=f_mile, fill=m_col, anchor="mm")

    # Subtitle Pill (y = 198..264) — never empty
    draw_subtitle_pill(draw, active_sub or NARRATION_BEATS[0])

    # Render the 5 Skyscrapers
    f_sub_hdr = get_font(FONT_BOLD, 17)
    f_score = get_font(FONT_BOLD, 34)
    f_score_lbl = get_font(FONT_MONO, 13)
    f_q = get_font(FONT_BOLD, 42)
    f_v_lbl = get_font(FONT_MONO, 13)
    f_gdp = get_font(FONT_BOLD, 28)

    for ci, tw in enumerate(TOWERS):
        k = tw["key"]
        x0, x1 = col_x(ci)
        cx = (x0 + x1) // 2
        is_spot = k in spots
        t_rev0, t_rev1 = rev_windows[ci]
        revealed = t >= t_rev0

        # Header emblem/flag + title + sub
        draw_emblem(draw, k, cx - 29, 330, w=58, h=36)
        f_title_c = fit_font(draw, tw["title"], FONT_BOLD, COL_W - 8, 25, min_size=18)
        draw.text((cx, 374), tw["title"], font=f_title_c, fill=tw["accent"] if is_spot else TEXT_WHITE, anchor="ma")
        draw.text((cx, 402), tw["sub"], font=f_sub_hdr, fill=TEXT_SOFT if is_spot else TEXT_DIM, anchor="ma")

        # Steel rooftop spire antenna (y = 423..432, safely below 419 sub-label)
        draw.line((cx, 424, cx, TOWER_T), fill=tw["accent"] if is_spot else (72, 92, 130), width=3)
        beacon_a = 0.5 + 0.5 * math.sin(t * 5.0 + ci * 1.1)
        b_col = blend((40, 52, 82), tw["accent"] if revealed else GOLD_HI, beacon_a)
        draw.ellipse((cx - 3, 421, cx + 3, 427), fill=b_col)

        # Skyscraper outer shell
        shell_fill = (16, 24, 46) if is_spot else (11, 17, 34)
        shell_out = tw["accent"] if is_spot else ((54, 72, 112) if revealed else (34, 48, 78))
        draw_rrect(draw, (x0, TOWER_T, x1, TOWER_B), r=14, fill=shell_fill, outline=shell_out, width=3 if is_spot else 2)

        # 1) Rooftop Digital Score Sign (y = 440..494)
        draw_rrect(draw, (x0 + 10, SIGN_T, x1 - 10, SIGN_B), r=9, fill=(9, 13, 26), outline=(42, 58, 94), width=1)
        ign = win_ign[ci]
        lonely_n = tw["lonely"]
        lit_red = int(np.sum(ign[:lonely_n] <= t))
        if not revealed:
            q_pulse = 0.45 + 0.35 * math.sin(t * 4.2 + ci)
            draw.text((cx, (SIGN_T + SIGN_B) // 2 + 1), "?", font=f_q, fill=blend(TEXT_DIM, GOLD_HI, q_pulse * 0.6), anchor="mm")
        else:
            score_col = CRIMSON_HI if lonely_n >= 25 else CYAN_CONN
            draw.text((cx, SIGN_T + 19), f"{lit_red}%", font=f_score, fill=score_col, anchor="mm")
            draw.text((cx, SIGN_T + 44), "LONELY", font=f_score_lbl, fill=TEXT_SOFT, anchor="mm")

        # 2) 100-Window Glass Apartment Facade (25 floors x 4 windows, WIN_TOP = 504 -> r=24 ends y=1345)
        wx_start = x0 + 21
        for w_idx in range(100):
            r = w_idx // WIN_COLS
            c = w_idx % WIN_COLS
            wx0 = wx_start + c * (WIN_W + WIN_GX)
            wy0 = WIN_TOP + r * WIN_PITCH_Y
            wx1 = wx0 + WIN_W
            wy1 = wy0 + WIN_H

            it = float(ign[w_idx])
            if t < it:
                # Unlit architectural glass pane
                draw.rectangle((wx0, wy0, wx1, wy1), fill=(18, 26, 46), outline=(38, 54, 88), width=1)
            else:
                age = t - it
                flash = clamp(1.0 - age / 0.36) ** 1.5
                shimmer = 0.86 + 0.14 * math.sin(t * 2.6 + ci * 1.9 + w_idx * 0.73)
                is_lonely_win = w_idx < lonely_n
                if is_lonely_win:
                    base_c = blend(CRIMSON_LO, CRIMSON_HI, 0.55 + 0.45 * shimmer)
                    pane_c = blend(base_c, CRIMSON_CAP, flash * 0.82)
                    rim_c = blend((255, 130, 154), (255, 245, 248), flash)
                    draw.rectangle((wx0, wy0, wx1, wy1), fill=pane_c)
                    # Solo 1-person silhouette in corner of crimson window
                    sx_p = wx0 + 8
                    draw.ellipse((sx_p - 3, wy0 + 7, sx_p + 3, wy0 + 13), fill=(52, 8, 18))
                    draw.pieslice((sx_p - 6, wy0 + 13, sx_p + 6, wy1 + 3), 180, 360, fill=(52, 8, 18))
                    draw.rectangle((wx0, wy0, wx1, wy1), outline=rim_c, width=1)
                else:
                    base_c = blend(CYAN_LO, CYAN_CONN, 0.52 + 0.48 * shimmer)
                    pane_c = blend(base_c, CYAN_CAP, flash * 0.78)
                    rim_c = blend((120, 250, 238), TEXT_WHITE, flash)
                    draw.rectangle((wx0, wy0, wx1, wy1), fill=pane_c)
                    # Two companion silhouettes side-by-side in cyan connected window
                    for dx_p in (-5, 5):
                        px_c = wx0 + WIN_W // 2 + dx_p
                        draw.ellipse((px_c - 3, wy0 + 8, px_c + 3, wy0 + 14), fill=(8, 46, 52))
                        draw.pieslice((px_c - 5, wy0 + 14, px_c + 5, wy1 + 3), 180, 360, fill=(8, 46, 52))
                    draw.rectangle((wx0, wy0, wx1, wy1), outline=rim_c, width=1)

        # Mystery tower center glass beacon before reveal
        if not revealed:
            m_pulse = 0.5 + 0.5 * math.sin(t * 3.8 + ci)
            bc_box = (cx - 28, 886, cx + 28, 942)
            draw_rrect(draw, bc_box, r=14, fill=(14, 22, 42), outline=blend((54, 72, 112), GOLD_HI, m_pulse * 0.7), width=2)
            draw.text((cx, 915), "?", font=get_font(FONT_BOLD, 34), fill=blend(TEXT_DIM, GOLD_HI, m_pulse * 0.75), anchor="mm")

        # Crimson / Cyan horizon rule snaps into place once red & cyan windows meet
        if revealed and int(np.sum(ign <= t)) >= 100:
            boundary_row = lonely_n / WIN_COLS
            hy = int(round(WIN_TOP + boundary_row * WIN_PITCH_Y - 4))
            hy = max(WIN_TOP + 2, min(MEZZ_T - 4, hy))
            draw.line((x0 + 14, hy, x1 - 14, hy), fill=TEXT_WHITE, width=2)

        # 3) Structural Mezzanine Beam & Compact Callout Pill (y = 1354..1398 — zero collision!)
        draw.rectangle((x0 + 4, MEZZ_T, x1 - 4, MEZZ_B), fill=(20, 29, 54))
        draw.line((x0 + 6, MEZZ_T, x1 - 6, MEZZ_T), fill=(50, 68, 108), width=1)
        draw.line((x0 + 6, MEZZ_B, x1 - 6, MEZZ_B), fill=(50, 68, 108), width=1)

        if revealed:
            b_txt, b_col = tw["badge"]
            draw_rrect(draw, (x0 + 10, MEZZ_T + 4, x1 - 10, MEZZ_B - 4), r=9, fill=(11, 16, 32), outline=b_col, width=2)
            f_bdg = fit_font(draw, b_txt, FONT_BOLD, COL_W - 28, 18, min_size=13)
            draw.text((cx, (MEZZ_T + MEZZ_B) // 2), b_txt, font=f_bdg, fill=b_col, anchor="mm")
        else:
            draw.text((cx, (MEZZ_T + MEZZ_B) // 2), "COMING UP...", font=get_font(FONT_MONO, 15), fill=TEXT_DIM, anchor="mm")

        # 4) Ground-Floor 24K Gold Wealth Vault (y = 1406..1760)
        draw_rrect(draw, (x0 + 8, VAULT_T, x1 - 8, VAULT_B), r=10, fill=(10, 14, 28), outline=(44, 58, 92), width=1)
        draw.text((cx, VAULT_T + 14), "GDP / PERSON", font=f_v_lbl, fill=TEXT_DIM, anchor="ma")

        b_list = bricks_now[k]
        landed_count = sum(1 for _, _, is_l in b_list if is_l)
        settled_top = FLOOR_Y - landed_count * BRICK_STEP

        for b_idx_i, (by_bot_f, flash_a, _is_l) in enumerate(b_list):
            by1 = int(round(by_bot_f))
            by0 = by1 - (BRICK_STEP - 3)
            u_stack = clamp(b_idx_i / 15.0)
            base_c = blend(GOLD_LO, GOLD_HI, u_stack)
            brick_c = blend(base_c, GOLD_CAP, flash_a * 0.85)
            rim_c = GOLD_CAP if flash_a > 0.2 else blend(base_c, (255, 244, 186), 0.50)
            draw_rrect(draw, (x0 + 16, by0, x1 - 16, by1), r=4, fill=brick_c, outline=rim_c, width=1)
            draw.line((x0 + 22, by0 + 3, x1 - 22, by0 + 3), fill=GOLD_CAP, width=1)

        # Floating Wealth Pill strictly anchored to settled (landed) bullion bars!
        if revealed and landed_count > 0:
            gdp_str = f"${int(round(tw['gdp_k']))}K"
            gsw = draw.textbbox((0, 0), gdp_str, font=f_gdp)[2]
            py1 = min(FLOOR_Y - 12, settled_top - 8)
            py0 = max(VAULT_T + 34, py1 - 40)
            py1 = py0 + 40
            draw_rrect(draw, (cx - gsw // 2 - 14, py0, cx + gsw // 2 + 14, py1), r=9, fill=(42, 28, 8), outline=GOLD_HI, width=2)
            draw.text((cx, (py0 + py1) // 2), gdp_str, font=f_gdp, fill=GOLD_HI, anchor="mm")
        elif not revealed:
            draw.text((cx, VAULT_T + 185), "$?", font=get_font(FONT_BOLD, 34), fill=TEXT_DIM, anchor="mm")

    # 5) Landing Gold Sparks & Burst Particles
    for sx, sy, sa, skind in sparks_now:
        r = max(2, int(4.5 * sa))
        if skind == "gold":
            col = blend((180, 120, 20), GOLD_CAP, sa)
        elif skind == "cyan":
            col = blend(CYAN_LO, CYAN_CAP, sa)
        else:
            col = blend(CRIMSON_LO, CRIMSON_CAP, sa)
        draw.ellipse((int(sx) - r, int(sy) - r, int(sx) + r, int(sy) + r), fill=col)

    return np.asarray(img, dtype=np.uint8)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default="", help="comma-separated seconds: save PNG keyframes only (skip full MP4 encode)")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    np.random.seed(42)

    print("[exp12] Building natural +0% voiceover & bridged subtitle pills...")
    voice, beat_windows, subtitles, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    sched = build_schedules(beat_windows)
    print(f"[exp12] Duration {total_dur:.2f}s ({total_frames} frames); beats: " + ", ".join(f"{a:.1f}-{b:.1f}" for a, b in beat_windows))

    print("[exp12] Simulating 240 Hz falling $4K Gold Bullion Bars & skyline sparks...")
    frame_bricks, frame_sparks, clinks, win_ticks = simulate_skyline(total_frames, sched)
    print(f"[exp12] Simulated {len(clinks)} gold bullion landings across 5 towers")

    def sub_at(t: float) -> str:
        for s0, s1, txt in subtitles:
            if s0 <= t <= s1:
                return txt
        return ""

    if args.qa:
        for tt in [float(x) for x in args.qa.split(",") if x.strip()]:
            fi = min(total_frames - 1, max(0, int(round(tt * FPS))))
            rgb = render_frame(fi / FPS, sched, frame_bricks[fi], frame_sparks[fi], sub_at(fi / FPS))
            out_png = OUT_DIR / f"exp_towers_qa_t{tt:05.2f}.png"
            Image.fromarray(rgb).save(out_png)
            print(f"  saved QA keyframe -> {out_png}")
        return

    print("[exp12] Mixing 48kHz studio stereo audio...")
    master_audio = synthesize_music_and_sfx(voice, clinks, win_ticks, vietnam_done_t=beat_windows[4][1])

    print(f"[exp12] Encoding 1080x1920 H.264 + 48kHz AAC -> {OUT_VIDEO} ...")
    container = av.open(str(OUT_VIDEO), mode="w")
    v_stream = container.add_stream("libx264", rate=FPS)
    v_stream.width = WIDTH
    v_stream.height = HEIGHT
    v_stream.pix_fmt = "yuv420p"
    v_stream.options = {"crf": "18", "preset": "medium", "profile": "high"}

    a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    a_stream.bit_rate = 192000

    qa_targets = {
        0: "exp_towers_qa_1_t0.png",
        min(total_frames - 1, int(round((beat_windows[1][1] - 0.1) * FPS))): "exp_towers_qa_2_rich.png",
        min(total_frames - 1, int(round((beat_windows[2][1] - 0.1) * FPS))): "exp_towers_qa_3_kuwait.png",
        max(0, total_frames - 12): "exp_towers_qa_4_finale.png",
    }

    sub_idx = 0
    for fi in range(total_frames):
        t = fi / FPS
        while sub_idx < len(subtitles) and subtitles[sub_idx][1] < t:
            sub_idx += 1
        active_sub = ""
        if sub_idx < len(subtitles) and subtitles[sub_idx][0] <= t <= subtitles[sub_idx][1]:
            active_sub = subtitles[sub_idx][2]

        rgb = render_frame(t, sched, frame_bricks[fi], frame_sparks[fi], active_sub)
        if fi in qa_targets:
            Image.fromarray(rgb).save(OUT_DIR / qa_targets[fi])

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
    print(f"[exp12] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
