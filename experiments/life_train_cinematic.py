#!/usr/bin/env python3
"""
EXPERIMENTAL #8 — "The Life Express (Cinematic 1-Point Perspective Edition)"
(1080x1920 @ 30fps, 48 kHz AAC)
Lives strictly in `experiments/` for Google Drive preview before publishing.

Two Major Innovations vs. All Previous Videos:
  1. ZERO BUBBLES / ZERO DOTS:
     - 1-Point architectural perspective looking straight down the center aisle of a
       moving panoramic observation train toward a rushing Dawn -> Noon -> Sunset ->
       Aurora-Starlight windshield!
     - 72 architectural high-back lounge seats (9 rows x 8 seats, 1 Seat = 15 Mins).
     - Occupied seats feature sculpted, rim-lit GEOMETRIC HUMAN SILHOUETTES (head, neck,
       and shoulders — zero cartoon blobs or eyes!), while empty solitude seats glow in
       calm starlight indigo (`ALONE`). Walking silhouettes step into the center aisle
       when boarding or departing at passing stations!
     - Authentic Swiss/Japanese Digital Split-Flap Railway Manifest Board underneath.
  2. EXPERIMENTAL STORYTELLER NARRATION + FELT-PIANO AMBIENT SCORE:
     - Direct second-person narrative ("Imagine your waking day is a train car...")
       with documentary pacing (+1% rate) and warm felt-piano + rail-pulse score.
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import os
import time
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
SEATS_PER_HOUR = 4.0     # 1 Seat = 15 Minutes!
N_ROWS = 9
SEATS_PER_ROW = 8        # 4 left of aisle, 4 right of aisle = 72 seats
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+6%"       # Crisp, gripping storyteller pacing (~39s total)

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
TTS_CACHE = OUT_DIR / "cache_exp8_tts"
OUT_VIDEO = OUT_DIR / "exp_life_train_cinematic.mp4"

# 1-Point Perspective Cabin Geometry
CAB_TOP = 398
CAB_BOT = 1326
VP_X, VP_Y = 540, 558    # Vanishing point dead-center in front windshield

TEXT_WHITE = (246, 248, 255)
TEXT_SOFT = (174, 182, 212)
TEXT_DIM = (112, 120, 154)

# 6 Categories: 0..4 = Companion Silhouettes, 5 = Solitude Starlight Seats
GROUPS = [
    {"name": "FAMILY",  "color": (255, 112, 78),  "tag": "EXITS IN 20s"},
    {"name": "FRIENDS", "color": (0, 238, 208),   "tag": "2 SEATS AFTER 35"},
    {"name": "WORK",    "color": (176, 108, 255), "tag": "ALL OFF @ 65"},
    {"name": "KIDS",    "color": (255, 210, 56),  "tag": "PEAKS IN 30s"},
    {"name": "PARTNER", "color": (255, 68, 152),  "tag": "FRONT ROW"},
    {"name": "ALONE",   "color": (82, 172, 255),  "tag": "QUIET CABIN"},
]

# Verified Our World in Data (Apr 2026) / U.S. BLS ATUS dataset (Ages 15..80, All people, hours/day)
RAW_OWID_ATUS = [
    (15, 4.29, 1.54, 0.16, 0.34, 0.00, 3.68),
    (16, 4.09, 1.43, 0.44, 0.41, 0.00, 3.91),
    (17, 3.70, 1.79, 0.76, 0.42, 0.02, 4.10),
    (18, 3.75, 1.95, 1.31, 0.46, 0.09, 4.54),
    (19, 3.02, 1.80, 2.08, 0.44, 0.31, 5.09),
    (20, 2.94, 1.76, 2.27, 0.72, 0.38, 5.14),
    (21, 2.56, 1.83, 2.48, 0.97, 0.83, 4.98),
    (22, 2.23, 1.43, 2.68, 1.02, 0.83, 5.34),
    (23, 2.05, 1.50, 3.11, 1.37, 1.36, 4.93),
    (24, 1.79, 1.43, 3.26, 1.46, 1.67, 4.82),
    (25, 1.56, 1.08, 3.07, 1.71, 1.91, 5.17),
    (26, 1.44, 1.16, 3.19, 1.80, 2.31, 5.13),
    (27, 1.37, 1.09, 3.25, 2.29, 2.57, 4.80),
    (28, 1.21, 0.92, 3.19, 2.77, 2.79, 4.83),
    (29, 1.31, 0.89, 3.06, 2.95, 2.87, 4.83),
    (30, 1.06, 0.76, 3.29, 3.11, 2.99, 4.72),
    (31, 1.13, 0.79, 2.90, 3.49, 3.38, 4.78),
    (32, 0.98, 0.72, 3.10, 3.62, 3.25, 4.79),
    (33, 1.00, 0.74, 2.79, 4.16, 3.40, 4.57),
    (34, 1.07, 0.58, 2.90, 4.12, 3.36, 4.74),
    (35, 0.90, 0.59, 2.95, 4.20, 3.45, 4.72),
    (36, 1.00, 0.59, 2.76, 4.10, 3.23, 4.95),
    (37, 0.92, 0.63, 2.89, 4.09, 3.39, 4.84),
    (38, 0.91, 0.59, 2.97, 4.17, 3.33, 4.83),
    (39, 0.90, 0.51, 2.72, 4.30, 3.58, 5.01),
    (40, 0.80, 0.50, 2.88, 3.90, 3.29, 5.17),
    (41, 0.89, 0.52, 2.79, 3.99, 3.24, 5.27),
    (42, 0.79, 0.58, 2.96, 3.66, 3.18, 5.32),
    (43, 0.87, 0.59, 2.61, 3.61, 3.18, 5.62),
    (44, 0.84, 0.55, 2.70, 3.54, 3.26, 5.62),
    (45, 0.89, 0.53, 2.89, 3.41, 3.06, 5.47),
    (46, 0.90, 0.54, 2.55, 3.07, 3.20, 5.89),
    (47, 0.89, 0.55, 2.68, 2.82, 3.00, 5.98),
    (48, 0.93, 0.47, 2.71, 2.57, 3.25, 5.85),
    (49, 0.90, 0.56, 2.93, 2.30, 3.11, 6.03),
    (50, 1.04, 0.41, 2.52, 2.24, 2.90, 6.56),
    (51, 1.01, 0.54, 2.72, 2.07, 3.10, 6.33),
    (52, 1.05, 0.47, 2.78, 1.73, 3.17, 6.53),
    (53, 0.93, 0.46, 2.63, 1.73, 3.08, 6.58),
    (54, 0.96, 0.51, 2.80, 1.48, 2.98, 6.52),
    (55, 1.01, 0.50, 2.43, 1.43, 3.11, 6.75),
    (56, 1.09, 0.61, 2.43, 1.29, 3.33, 6.67),
    (57, 0.95, 0.46, 2.50, 1.25, 3.07, 6.93),
    (58, 1.11, 0.54, 2.21, 1.08, 3.06, 7.03),
    (59, 1.04, 0.43, 2.17, 1.13, 3.36, 7.12),
    (60, 1.05, 0.53, 2.04, 1.04, 3.33, 7.20),
    (61, 0.99, 0.47, 2.04, 1.10, 3.52, 7.01),
    (62, 0.98, 0.45, 1.46, 1.01, 3.69, 7.35),
    (63, 1.05, 0.50, 1.39, 0.94, 3.58, 7.48),
    (64, 0.97, 0.50, 1.33, 0.91, 3.75, 7.56),
    (65, 1.08, 0.51, 0.99, 0.92, 3.94, 7.64),
    (66, 1.12, 0.55, 0.81, 0.96, 4.18, 7.39),
    (67, 0.92, 0.55, 0.64, 0.94, 4.32, 7.43),
    (68, 0.90, 0.60, 0.64, 0.86, 4.22, 7.59),
    (69, 0.96, 0.57, 0.43, 1.03, 4.50, 7.54),
    (70, 0.90, 0.63, 0.44, 0.87, 4.20, 7.70),
    (71, 0.92, 0.59, 0.32, 0.94, 4.42, 7.68),
    (72, 0.92, 0.58, 0.30, 0.74, 4.31, 7.98),
    (73, 0.85, 0.49, 0.31, 0.88, 4.35, 7.89),
    (74, 0.90, 0.52, 0.25, 0.80, 4.29, 7.80),
    (75, 0.86, 0.56, 0.27, 0.83, 4.25, 7.79),
    (76, 0.79, 0.54, 0.26, 0.72, 4.54, 7.64),
    (77, 1.04, 0.46, 0.16, 0.80, 4.46, 7.72),
    (78, 0.96, 0.58, 0.06, 0.69, 4.34, 7.83),
    (79, 0.79, 0.63, 0.09, 0.62, 4.17, 8.04),
    (80, 0.96, 0.53, 0.10, 0.69, 3.84, 7.98),
]


def build_smoothed_table() -> tuple[np.ndarray, np.ndarray]:
    ages = np.array([row[0] for row in RAW_OWID_ATUS], dtype=np.float64)
    mat = np.array([row[1:] for row in RAW_OWID_ATUS], dtype=np.float64)
    sm = mat.copy()
    kernel = np.array([0.22, 0.56, 0.22], dtype=np.float64)
    for col in range(6):
        padded = np.pad(mat[:, col], (1, 1), mode="edge")
        sm[:, col] = np.convolve(padded, kernel, mode="valid")
    sm[0] = mat[0]
    sm[-1] = mat[-1]
    return ages, sm


AGES_ARR, HOURS_MAT = build_smoothed_table()

# Tightened 4-Beat Storyteller Script (~39s): 2-second gut-punch hook + zero outro lag!
NARRATION_BEATS = [
    "After age twenty-two, three-quarters of your time with family is already behind you. Picture your waking day as this train cabin — fifteen minutes per seat.",
    "At fifteen, family and friends pack twenty-five seats. Then your twenties arrive: family steps off, half your friends exit right behind them — replaced by coworkers in the back, and a partner up front.",
    "By thirty-eight, kids fill seventeen seats while friends drop to just two. In your fifties, your kids step off — and at Station 65, every coworker exits at once.",
    "Half the cabin goes quiet — eight hours of solitude a day. Yet seniors aren't lonelier at all, as partner time up front hits a lifetime high. Which station are you passing right now?",
]


def _pick_font(candidates: list[str]) -> str:
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[0]


FONT_BOLD = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
])
FONT_REG = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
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


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def blend(c1, c2, a: float):
    a = clamp(a)
    return (
        int(c1[0] + (c2[0] - c1[0]) * a),
        int(c1[1] + (c2[1] - c1[1]) * a),
        int(c1[2] + (c2[2] - c1[2]) * a),
    )


def interp_hours(age: float) -> list[float]:
    if age <= AGES_ARR[0]:
        return list(HOURS_MAT[0])
    if age >= AGES_ARR[-1]:
        return list(HOURS_MAT[-1])
    idx = int(np.searchsorted(AGES_ARR, age) - 1)
    idx = max(0, min(len(AGES_ARR) - 2, idx))
    a0, a1 = AGES_ARR[idx], AGES_ARR[idx + 1]
    u = (age - a0) / max(1e-6, a1 - a0)
    row = HOURS_MAT[idx] * (1.0 - u) + HOURS_MAT[idx + 1] * u
    return [float(v) for v in row]


# ---------------------------------------------------------------------------
# TTS & Documentary Subtitle Clauses
# ---------------------------------------------------------------------------
async def _tts_save(text: str, out_mp3: Path) -> None:
    comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE)
    await comm.save(str(out_mp3))


def decode_audio_48k_stereo(path: Path) -> np.ndarray:
    container = av.open(str(path))
    resampler = av.AudioResampler(format="fltp", layout="stereo", rate=SAMPLE_RATE)
    chunks = []
    for frame in container.decode(audio=0):
        for rframe in resampler.resample(frame):
            arr = rframe.to_ndarray()
            if arr.ndim == 1:
                arr = np.vstack([arr, arr])
            chunks.append(arr.astype(np.float32))
    for rframe in resampler.resample(None):
        arr = rframe.to_ndarray()
        if arr.ndim == 1:
            arr = np.vstack([arr, arr])
        chunks.append(arr.astype(np.float32))
    container.close()
    if not chunks:
        return np.zeros((2, 1), dtype=np.float32)
    out = np.concatenate(chunks, axis=1)
    fade_n = min(int(0.025 * SAMPLE_RATE), out.shape[1] // 4)
    if fade_n > 1:
        ramp = 0.5 * (1.0 - np.cos(np.linspace(0, math.pi, fade_n, dtype=np.float32)))
        out[:, :fade_n] *= ramp
        out[:, -fade_n:] *= ramp[::-1]
    return out


def prepare_narration() -> tuple[list[dict], float, list[tuple[float, float]]]:
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips: list[dict] = []
    cur_t = 0.12

    for idx, text in enumerate(NARRATION_BEATS):
        key = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|{text}".encode()).hexdigest()[:12]
        mp3 = TTS_CACHE / f"beat_{idx}_{key}.mp3"
        if not mp3.exists() or mp3.stat().st_size < 1000:
            for attempt in range(4):
                try:
                    asyncio.run(_tts_save(text, mp3))
                    if mp3.exists() and mp3.stat().st_size > 1000:
                        break
                except Exception as e:
                    print(f"  [tts retry {attempt + 1}] {e}")
                    time.sleep(1.0 + attempt)
        pcm = decode_audio_48k_stereo(mp3)
        dur = pcm.shape[1] / SAMPLE_RATE
        clips.append({
            "idx": idx,
            "text": text,
            "start": cur_t,
            "end": cur_t + dur,
            "dur": dur,
            "pcm": pcm,
        })
        cur_t += dur + 0.26

    # Sharp cut right after final question (eliminates 6s end-of-video swipe drop!)
    total_dur = clips[-1]["end"] + 0.38

    b0, b1, b2, b3 = clips
    timeline_anchors = [
        (0.0, 15.0),
        (0.5, 15.0),                             # Motion starts immediately at 0.5s!
        (b1["start"] + 1.4, 18.5),               # Teens packed -> 20s wave begins
        (b2["start"], 33.0),                     # 20s exits complete -> entering 30s
        (b2["start"] + b2["dur"] * 0.38, 39.5),  # Age 38-39 Kids rush hour right on cue!
        (b2["end"] - 0.4, 66.0),                 # Station 65 coworker exit hits right on "Station 65"!
        (b3["end"] - 1.8, 80.0),                 # Keeps moving continuously until final 1.8s!
        (total_dur, 80.0),
    ]
    return clips, total_dur, timeline_anchors


def build_cinema_subtitles(clips: list[dict]) -> list[tuple[float, float, str]]:
    """Documentary-style clean subtitle clauses (~5-7 words per line, no loud cartoon boxes)."""
    subs: list[tuple[float, float, str]] = []
    for cl in clips:
        words = cl["text"].split()
        phrases: list[str] = []
        buf: list[str] = []
        for w in words:
            cand = " ".join(buf + [w])
            if buf and (len(buf) >= 6 or len(cand) > 38 or buf[-1].endswith((".", ":", "—", ","))):
                phrases.append(" ".join(buf))
                buf = [w]
            else:
                buf.append(w)
        if buf:
            phrases.append(" ".join(buf))

        weights = [max(5, len(p)) for p in phrases]
        tot_w = sum(weights)
        cur = cl["start"]
        for p, wt in zip(phrases, weights):
            seg_d = cl["dur"] * (wt / tot_w)
            subs.append((cur, cur + seg_d, p))
            cur += seg_d
    return subs


def age_for_time(t: float, anchors: list[tuple[float, float]]) -> float:
    if t <= anchors[0][0]:
        return anchors[0][1]
    if t >= anchors[-1][0]:
        return anchors[-1][1]
    for i in range(len(anchors) - 1):
        t0, a0 = anchors[i]
        t1, a1 = anchors[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-6, t1 - t0)
            return a0 + (a1 - a0) * u
    return anchors[-1][1]


# ---------------------------------------------------------------------------
# 72-Seat Perspective Cabin Layout & Priority Seat Map
# ---------------------------------------------------------------------------
def row_perspective(row_idx: int) -> tuple[float, float, float, float]:
    """
    Returns (y_floor, half_cabin_w, half_aisle_w, scale) for row 0 (front windshield) .. 8 (foreground).
    """
    u = row_idx / (N_ROWS - 1)
    # Slight perspective curve so foreground rows expand naturally toward viewer!
    uz = u ** 1.18
    y = 668.0 + uz * 598.0                 # 668 (front) -> 1266 (foreground)
    half_w = 248.0 + uz * 238.0            # 248 -> 486
    half_aisle = 28.0 + uz * 46.0          # 28 -> 74
    scale = 0.56 + uz * 0.52               # 0.56 -> 1.08
    return y, half_w, half_aisle, scale


def seat_screen_pos(row_idx: int, col_idx: int) -> tuple[float, float, float]:
    """
    col_idx 0..3 = Left bank (window -> aisle), 4..7 = Right bank (aisle -> window).
    Returns (cx, cy_base, scale).
    """
    y, half_w, half_aisle, sc = row_perspective(row_idx)
    bank_w = half_w - half_aisle - 16.0
    if col_idx < 4:
        # Left bank: col 0 near window, col 3 near aisle
        frac = (col_idx + 0.5) / 4.0
        x = (VP_X - half_w + 10.0) + frac * bank_w
    else:
        # Right bank: col 4 near aisle, col 7 near window
        frac = ((col_idx - 4) + 0.5) / 4.0
        x = (VP_X + half_aisle + 6.0) + frac * bank_w
    return x, y, sc


def build_group_seat_preferences() -> list[list[int]]:
    """
    Dedicated cabin zones so every relationship sits in a meaningful place in the train!
      - PARTNER (4): Rows 0-1 (front panoramic observation seats!)
      - KIDS    (3): Rows 2-3 (warm front-middle family section)
      - FAMILY  (0): Rows 4-5 Left + Row 3-6
      - FRIENDS (1): Rows 4-5 Right + Row 6
      - WORK    (2): Rows 6-8 (rear commuter section closest to doors!)
    """
    all_seats = list(range(N_ROWS * SEATS_PER_ROW))

    def score_partner(s: int):
        r, c = divmod(s, 8)
        aisle_dist = abs(c - 3.5)
        return (r * 10.0 + aisle_dist)

    def score_kids(s: int):
        r, c = divmod(s, 8)
        return (abs(r - 2.3) * 8.0 + (0 if c < 4 else 3.5) + abs(c - 1.5) * 0.4)

    def score_family(s: int):
        r, c = divmod(s, 8)
        return (abs(r - 4.2) * 7.0 + (0 if c < 4 else 5.0) + abs(c - 1.5) * 0.4)

    def score_friends(s: int):
        r, c = divmod(s, 8)
        return (abs(r - 4.5) * 7.0 + (0 if c >= 4 else 5.0) + abs(c - 5.5) * 0.4)

    def score_work(s: int):
        r, c = divmod(s, 8)
        return (abs(r - 7.5) * 7.0 + abs(c - 3.5) * 0.5)

    scorers = [score_family, score_friends, score_work, score_kids, score_partner]
    return [sorted(all_seats, key=fn) for fn in scorers]


SEAT_PREFS = build_group_seat_preferences()


# ---------------------------------------------------------------------------
# Cabin Seat & Aisle Silhouette Simulation
# ---------------------------------------------------------------------------
def run_simulation(total_dur: float, anchors: list[tuple[float, float]]):
    total_frames = int(math.ceil(total_dur * FPS))
    dt = 1.0 / FPS
    n_total_seats = N_ROWS * SEATS_PER_ROW

    # Seat state: owner (-1 = neutral dark, 0..4 = companion silhouette, 5 = lit solitude seat)
    seat_owner = [-1] * n_total_seats
    seat_fade = np.zeros(n_total_seats, dtype=np.float64)   # Smooth silhouette fade-in/out 0..1
    seat_color_idx = [5] * n_total_seats

    # Walking human silhouettes in the center aisle!
    # {grp, mode: 'board'|'exit', r_cur, r_dst, prog, side}
    walkers: list[dict] = []

    board_sfx: list[tuple[float, int]] = []
    depart_sfx: list[tuple[float, int]] = []
    bell_sfx: list[tuple[float]] = []
    stations_hit = set()

    # Initialize Age 15 seats cleanly
    init_hrs = interp_hours(15.0)
    init_counts = [int(round(init_hrs[g] * SEATS_PER_HOUR)) for g in range(6)]
    for g in (4, 3, 0, 1, 2):
        need = init_counts[g]
        for s in SEAT_PREFS[g]:
            if need <= 0:
                break
            if seat_owner[s] == -1:
                seat_owner[s] = g
                seat_color_idx[s] = g
                seat_fade[s] = 1.0
                need -= 1
    need_alone = init_counts[5]
    for s in range(n_total_seats):
        if need_alone <= 0:
            break
        if seat_owner[s] == -1:
            seat_owner[s] = 5
            seat_color_idx[s] = 5
            seat_fade[s] = 1.0
            need_alone -= 1

    frames_state = []
    pole_phase = 0.0

    for f in range(total_frames):
        t = f * dt
        age = age_for_time(t, anchors)
        hrs = interp_hours(age)
        pole_phase = (pole_phase + dt * (1.85 if age < 79.8 else 0.75)) % 1.0

        for st_age in (22.0, 38.0, 52.0, 65.0):
            if st_age not in stations_hit and age >= st_age:
                stations_hit.add(st_age)
                bell_sfx.append(t)

        # Desired seat counts (1 Seat = 15 mins)
        desired = [max(0, int(round(hrs[g] * SEATS_PER_HOUR))) for g in range(6)]

        # 1. Reconcile companion seats (groups 0..4 in priority order: Partner, Kids, Family, Friends, Work)
        for g in (4, 3, 0, 1, 2):
            cur_seats = [s for s in range(n_total_seats) if seat_owner[s] == g]
            diff = desired[g] - len(cur_seats)

            while diff < 0 and cur_seats:
                # Vacate least-preferred seat of group g -> spawn departing aisle walker!
                pref_rank = {s: idx for idx, s in enumerate(SEAT_PREFS[g])}
                s_out = max(cur_seats, key=lambda x: pref_rank[x])
                cur_seats.remove(s_out)
                seat_owner[s_out] = -1
                r_out, c_out = divmod(s_out, 8)
                walkers.append({
                    "grp": g,
                    "mode": "exit",
                    "r_start": float(r_out),
                    "r_end": 8.6,
                    "prog": 0.0,
                })
                depart_sfx.append((t, g))
                diff += 1

            while diff > 0:
                # Claim best available seat (empty -1 or Solitude 5) -> spawn boarding aisle walker!
                chosen_s = None
                for cand in SEAT_PREFS[g]:
                    if seat_owner[cand] in (-1, 5):
                        chosen_s = cand
                        break
                if chosen_s is None:
                    break
                seat_owner[chosen_s] = g
                seat_color_idx[chosen_s] = g
                seat_fade[chosen_s] = 0.15
                r_in, _ = divmod(chosen_s, 8)
                walkers.append({
                    "grp": g,
                    "mode": "board",
                    "r_start": 8.6,
                    "r_end": float(r_in),
                    "prog": 0.0,
                })
                board_sfx.append((t, g))
                diff -= 1

        # 2. Reconcile Solitude (`ALONE`, group 5) seats across remaining open seats
        cur_alone = [s for s in range(n_total_seats) if seat_owner[s] == 5]
        diff_a = desired[5] - len(cur_alone)
        if diff_a > 0:
            for s in range(n_total_seats):
                if diff_a <= 0:
                    break
                if seat_owner[s] == -1:
                    seat_owner[s] = 5
                    seat_color_idx[s] = 5
                    diff_a -= 1
        elif diff_a < 0:
            for s in reversed(cur_alone):
                if diff_a >= 0:
                    break
                seat_owner[s] = -1
                diff_a += 1

        # Smooth seat brightness transitions
        for s in range(n_total_seats):
            target_f = 1.0 if seat_owner[s] >= 0 else 0.0
            if seat_fade[s] < target_f:
                seat_fade[s] = min(1.0, seat_fade[s] + dt * 2.8)
            else:
                seat_fade[s] = max(0.0, seat_fade[s] - dt * 2.2)

        # Advance aisle walkers
        still_w = []
        for wk in walkers:
            wk["prog"] += dt * 1.85
            if wk["prog"] < 1.0:
                still_w.append(wk)
        walkers = still_w

        frames_state.append({
            "t": t,
            "age": age,
            "hrs": list(hrs),
            "seats": [(seat_owner[s], seat_color_idx[s], float(seat_fade[s])) for s in range(n_total_seats)],
            "walkers": [dict(w) for w in walkers],
            "pole_phase": pole_phase,
        })

    return frames_state, board_sfx, depart_sfx, bell_sfx


# ---------------------------------------------------------------------------
# Architectural Silhouette & Perspective Cabin Renderer (ZERO BUBBLES!)
# ---------------------------------------------------------------------------
def sky_palette_for_age(age: float) -> tuple[tuple[int, int, int], tuple[int, int, int], str]:
    """Smoothly shifts exterior window sky: Dawn (15) -> Daylight (32) -> Sunset (54) -> Starlight Night (80)."""
    stops = [
        (15.0, (24, 52, 98),  (235, 138, 88), "MORNING DEPARTURE"),
        (34.0, (18, 68, 138), (92, 188, 245), "MIDDAY EXPRESS"),
        (54.0, (48, 24, 78),  (238, 96, 112), "GOLDEN HOUR"),
        (72.0, (10, 16, 40),  (38, 88, 152),  "STARLIGHT OBSERVATORY"),
        (80.0, (8, 13, 34),   (32, 78, 138),  "STARLIGHT OBSERVATORY"),
    ]
    for i in range(len(stops) - 1):
        a0, top0, bot0, lbl0 = stops[i]
        a1, top1, bot1, lbl1 = stops[i + 1]
        if age <= a1:
            u = clamp((age - a0) / max(1e-6, a1 - a0))
            return blend(top0, top1, u), blend(bot0, bot1, u), (lbl0 if u < 0.5 else lbl1)
    return stops[-1][1], stops[-1][2], stops[-1][3]


def draw_human_bust_silhouette(draw: ImageDraw.ImageDraw, cx: float, cy_seat: float, scale: float,
                               color: tuple[int, int, int], fade: float, grp: int, sway: float = 0.0):
    """
    Sculpted architectural head-and-shoulders human silhouette (ZERO cartoon bubbles/eyes!).
    Dark charcoal-indigo core with a luminous colored rim-light outline.
    """
    a = int(255 * clamp(fade))
    if a < 12:
        return

    # Kids are slightly smaller in stature!
    h_mul = 0.82 if grp == 3 else 1.0
    sc = scale * h_mul
    hx = cx + sway * 2.2 * sc

    # Broad sculpted shoulders + torso polygon sitting above seat cushion
    sh_w = 22.0 * sc
    sh_top = cy_seat - 26.0 * sc
    sh_bot = cy_seat - 4.0 * sc
    neck_w = 7.0 * sc

    core_fill = (*blend((14, 17, 32), color, 0.42), a)
    rim_col = (*blend(color, (255, 255, 255), 0.36), a)

    torso_pts = [
        (cx - sh_w, sh_bot),
        (cx - sh_w * 0.92, sh_top + 6.0 * sc),
        (hx - neck_w, sh_top),
        (hx + neck_w, sh_top),
        (cx + sh_w * 0.92, sh_top + 6.0 * sc),
        (cx + sh_w, sh_bot),
    ]
    draw.polygon(torso_pts, fill=core_fill, outline=rim_col)

    # Subtle V-collar notch for Coworkers (grp == 2)
    if grp == 2 and sc > 0.62:
        draw.polygon([(hx - 4.5 * sc, sh_top + 1.0), (hx + 4.5 * sc, sh_top + 1.0), (hx, sh_top + 11.0 * sc)],
                     fill=(*rim_col[:3], min(a, 195)))

    # Sculpted human head silhouette (taller portrait proportion, NOT a round ball!)
    head_rx = 9.2 * sc
    head_ry = 11.6 * sc
    head_cy = sh_top - head_ry * 0.88
    draw.ellipse([hx - head_rx, head_cy - head_ry, hx + head_rx, head_cy + head_ry],
                 fill=core_fill, outline=rim_col, width=max(2, int(2.8 * sc)))


def draw_walking_silhouette(draw: ImageDraw.ImageDraw, r_pos: float, color: tuple[int, int, int],
                            prog: float, mode: str):
    """Full standing architectural silhouette walking along the center aisle!"""
    u = clamp(r_pos / (N_ROWS - 1))
    uz = u ** 1.18
    y_feet = 668.0 + uz * 598.0
    sc = 0.56 + uz * 0.52
    fade = math.sin(clamp(prog) * math.pi)
    a = int(245 * fade)
    if a < 15:
        return

    # Slight walking stride bob
    bob = abs(math.sin(prog * math.pi * 6.0)) * 3.5 * sc
    cx = VP_X + ( -10.0 * sc if mode == "board" else 10.0 * sc )
    fill_c = (*blend((16, 20, 38), color, 0.52), a)
    rim_c = (*blend(color, (255, 255, 255), 0.42), a)

    # Floor glow reflection
    draw.ellipse([cx - 14 * sc, y_feet - 3 * sc, cx + 14 * sc, y_feet + 3 * sc], fill=(*color, a // 3))

    # Coat / body silhouette
    top_y = y_feet - 54.0 * sc - bob
    mid_y = y_feet - 22.0 * sc - bob
    pts = [
        (cx - 7 * sc, y_feet),
        (cx - 13 * sc, mid_y),
        (cx - 11 * sc, top_y + 14 * sc),
        (cx + 11 * sc, top_y + 14 * sc),
        (cx + 13 * sc, mid_y),
        (cx + 7 * sc, y_feet),
    ]
    draw.polygon(pts, fill=fill_c, outline=rim_c)
    # Head
    hrx, hry = 7.5 * sc, 9.2 * sc
    draw.ellipse([cx - hrx, top_y - hry, cx + hrx, top_y + hry], fill=fill_c, outline=rim_c, width=2)


def draw_seat_unit(draw: ImageDraw.ImageDraw, cx: float, cy: float, sc: float,
                   owner: int, color_idx: int, fade: float, t: float, seat_id: int):
    """Draws one high-back architectural lounge seat + either a human silhouette or Starlight Solitude glow."""
    w = 42.0 * sc
    h = 34.0 * sc
    top_w = w * 0.84

    # Opening 2.2s subtle spotlight pulse on FAMILY seats to hook the eye on Frame 1!
    hook_boost = 0.28 * (0.5 + 0.5 * math.sin(t * 9.0)) if (t < 2.2 and owner == 0) else 0.0

    if owner == 5:
        # Solitude ("ALONE") Seat: serene glowing starlight-indigo architectural chair!
        c_sol = GROUPS[5]["color"]
        pulse = 0.85 + 0.15 * math.sin(t * 2.2 + seat_id * 0.4)
        fill_s = (*blend((13, 18, 36), c_sol, 0.24 * fade * pulse), 235)
        out_s = (*c_sol, int(175 * fade * pulse))
    elif owner >= 0 or fade > 0.05:
        c_grp = GROUPS[color_idx]["color"]
        fill_s = (*blend((16, 19, 36), c_grp, (0.20 + hook_boost) * fade), 242)
        out_s = (*blend((48, 56, 92), c_grp, min(1.0, (0.72 + hook_boost) * fade)), 225)
    else:
        fill_s = (15, 18, 34, 230)
        out_s = (42, 48, 80, 150)

    # Chamfered high-back seat backrest polygon
    seat_pts = [
        (cx - w * 0.5, cy),
        (cx - top_w * 0.5, cy - h),
        (cx + top_w * 0.5, cy - h),
        (cx + w * 0.5, cy),
    ]
    draw.polygon(seat_pts, fill=fill_s, outline=out_s)
    # Headrest bar
    draw.line([(cx - top_w * 0.36, cy - h + 4 * sc), (cx + top_w * 0.36, cy - h + 4 * sc)],
              fill=out_s, width=max(1, int(2 * sc)))

    # Draw sculpted human silhouette if occupied by a companion (0..4)!
    if (0 <= owner <= 4) or (fade > 0.08 and 0 <= color_idx <= 4 and owner != 5):
        sway = math.sin(t * 2.2 + seat_id * 0.7)
        eff_fade = fade if (0 <= owner <= 4) else fade * 0.6
        draw_human_bust_silhouette(draw, cx, cy, sc, GROUPS[color_idx]["color"], eff_fade, color_idx, sway=sway)


def format_hhmm(hours_val: float) -> str:
    total_m = max(0, int(round(hours_val * 60)))
    hh, mm = divmod(total_m, 60)
    return f"{hh:02d}h {mm:02d}m"


def render_frame(img_bg: Image.Image, st: dict, finale_start: float,
                 subs: list[tuple[float, float, str]]) -> Image.Image:
    t = st["t"]
    age = st["age"]
    hrs = st["hrs"]
    pole_ph = st["pole_phase"]

    img = img_bg.copy()
    draw = ImageDraw.Draw(img, "RGBA")

    # --- 1. SWISS/JAPANESE RAILWAY HEADER HUD (y = 32..326) ---
    draw.text((48, 52), "LIFE EXPRESS  ·  CAR 01", font=get_font(FONT_MONO, 21), fill=(0, 238, 208), anchor="lm")
    draw.text((WIDTH - 48, 52), "1 SEAT = 15 MINS", font=get_font(FONT_MONO, 21), fill=TEXT_SOFT, anchor="rm")
    draw.line([(48, 76), (WIDTH - 48, 76)], fill=(46, 54, 92, 180), width=2)

    draw.text((WIDTH // 2, 122), "WHO SHARES YOUR CABIN?", font=get_font(FONT_BOLD, 56), fill=TEXT_WHITE, anchor="mm")

    sky_top, sky_bot, sky_lbl = sky_palette_for_age(age)

    # Split-Flap Mechanical Age Readout (left) + Solitude Readout (right)
    draw.rounded_rectangle([48, 168, 294, 254], radius=12, fill=(16, 20, 38, 245), outline=(72, 86, 140), width=2)
    draw.line([(48, 211), (294, 211)], fill=(8, 10, 20, 220), width=2)  # Split-flap hinge line!
    draw.text((171, 211), f"AGE {int(round(age)):02d}", font=get_font(FONT_MONO, 56), fill=TEXT_WHITE, anchor="mm")

    draw.rounded_rectangle([312, 190, 568, 232], radius=10, fill=(20, 26, 50, 220), outline=(*sky_bot, 190), width=2)
    draw.text((440, 211), sky_lbl, font=get_font(FONT_MONO, 18), fill=blend(sky_bot, TEXT_WHITE, 0.45), anchor="mm")

    companion_seats = sum(1 for own, _, _ in st["seats"] if 0 <= own <= 4)
    alone_seats = sum(1 for own, _, _ in st["seats"] if own == 5)
    draw.text((WIDTH - 48, 194), f"{companion_seats:02d} COMPANIONS", font=get_font(FONT_MONO, 28), fill=TEXT_WHITE, anchor="rm")
    draw.text((WIDTH - 48, 234), f"{alone_seats:02d} QUIET SEATS ({hrs[5]:.1f}h)", font=get_font(FONT_MONO, 21), fill=GROUPS[5]["color"], anchor="rm")

    # Minimalist Railway Route Map (y = 286)
    rl_x0, rl_x1, rl_y = 64, WIDTH - 64, 286
    draw.line([(rl_x0, rl_y), (rl_x1, rl_y)], fill=(44, 52, 88), width=4)
    prog_x = int(rl_x0 + clamp((age - 15.0) / 65.0) * (rl_x1 - rl_x0))
    draw.line([(rl_x0, rl_y), (prog_x, rl_y)], fill=(0, 238, 208), width=4)
    for st_a in (15, 22, 38, 52, 65, 80):
        sx = int(rl_x0 + ((st_a - 15.0) / 65.0) * (rl_x1 - rl_x0))
        passed = age >= st_a - 0.3
        draw.ellipse([sx - 7, rl_y - 7, sx + 7, rl_y + 7],
                     fill=(0, 238, 208) if passed else (24, 28, 52),
                     outline=(255, 255, 255) if passed else (78, 88, 130), width=2)
        draw.text((sx, rl_y + 20), f"{st_a}", font=get_font(FONT_MONO, 16),
                  fill=TEXT_WHITE if passed else TEXT_DIM, anchor="mm")
    # Glowing current train marker dot
    draw.ellipse([prog_x - 10, rl_y - 10, prog_x + 10, rl_y + 10], fill=(255, 255, 255))

    # --- 2. CINEMATIC DOCUMENTARY SUBTITLE LINE (y = 336..386) ---
    for s_start, s_end, s_txt in subs:
        if s_start <= t <= s_end:
            sl = s_txt.lower()
            sub_col = (
                GROUPS[0]["color"] if ("twenty-two" in sl or "three-quarters" in sl or "family steps" in sl) else
                GROUPS[1]["color"] if ("friends" in sl) else
                GROUPS[2]["color"] if ("station 65" in sl or "coworker" in sl) else
                GROUPS[4]["color"] if ("partner" in sl or "lifetime high" in sl) else
                GROUPS[5]["color"] if ("solitude" in sl or "which station" in sl) else
                (244, 247, 255)
            )
            draw.text((WIDTH // 2, 360), s_txt, font=get_font(FONT_BOLD, 29), fill=sub_col, anchor="mm")
            break

    # --- 3. 1-POINT PERSPECTIVE OBSERVATION TRAIN CABIN (y = 398..1326) ---
    c_l, c_r = 36, WIDTH - 36
    draw.rounded_rectangle([c_l, CAB_TOP, c_r, CAB_BOT], radius=28, fill=(10, 12, 24), outline=(66, 80, 136), width=3)

    # Exterior Panoramic Sky visible through Front Windshield & Tall Side Windows!
    win_top, win_bot = CAB_TOP + 16, 980
    for wy in range(win_top, win_bot, 4):
        u_sky = (wy - win_top) / max(1, win_bot - win_top)
        sc_col = blend(sky_top, sky_bot, u_sky)
        draw.rectangle([c_l + 8, wy, c_r - 8, min(win_bot, wy + 4)], fill=sc_col)

    # Twinkling stars in exterior sky as evening/night arrives (Age >= 48)
    if age > 46.0:
        star_a = int(210 * clamp((age - 46.0) / 22.0))
        for si in range(28):
            sx = 80 + ((si * 173) % 920)
            sy = win_top + 18 + ((si * 97) % 210)
            tw = 0.5 + 0.5 * math.sin(t * 2.7 + si)
            draw.ellipse([sx - 2, sy - 2, sx + 2, sy + 2], fill=(235, 245, 255, int(star_a * tw)))

    # Rushing 3D Exterior Catenary Poles whipping past left & right windows!
    for k in range(4):
        u_p = ((k * 0.25 + pole_ph) % 1.0) ** 1.8
        if u_p > 0.06:
            px_l = VP_X - 180 - u_p * 330
            px_r = VP_X + 180 + u_p * 330
            py_top = VP_Y - 70 - u_p * 110
            py_bot = VP_Y + 60 + u_p * 340
            pw = max(2, int(2 + u_p * 7))
            pa = int(150 * u_p)
            if px_l > c_l + 10:
                draw.line([(px_l, max(CAB_TOP + 12, py_top)), (px_l, min(CAB_BOT - 20, py_bot))], fill=(18, 24, 48, pa), width=pw)
            if px_r < c_r - 10:
                draw.line([(px_r, max(CAB_TOP + 12, py_top)), (px_r, min(CAB_BOT - 20, py_bot))], fill=(18, 24, 48, pa), width=pw)

    # Interior Perspective Cabin Shell: Ceiling, Side Window Mullions, & Floor Deck!
    # Ceiling trapezoid
    ceil_pts = [(c_l + 6, CAB_TOP + 6), (c_r - 6, CAB_TOP + 6), (VP_X + 235, 478), (VP_X - 235, 478)]
    draw.polygon(ceil_pts, fill=(16, 20, 38, 248))
    # Warm architectural linear ceiling light strips converging to front windshield!
    draw.line([(c_l + 190, CAB_TOP + 10), (VP_X - 95, 476)], fill=(180, 220, 255, 165), width=4)
    draw.line([(c_r - 190, CAB_TOP + 10), (VP_X + 95, 476)], fill=(180, 220, 255, 165), width=4)

    # Front Panoramic Windshield Frame (`VP_X - 228 .. VP_X + 228`, `480 .. 624`)
    draw.rounded_rectangle([VP_X - 228, 480, VP_X + 228, 624], radius=18, outline=(92, 114, 182, 230), width=4)
    # Horizon glow line inside front windshield
    draw.line([(VP_X - 222, 580), (VP_X + 222, 580)], fill=(255, 255, 255, 85), width=2)
    # Passing Station Banner visible in the front panoramic window near key stations!
    for st_age, st_title in [(15, "DEPARTING: AGE 15"), (22, "STATION 22 · ADULTHOOD"),
                             (38, "STATION 38 · RUSH HOUR"), (52, "STATION 52 · EMPTY NEST"),
                             (65, "STATION 65 · RETIREMENT"), (80, "TERMINUS · AGE 80")]:
        if abs(age - st_age) < 2.2:
            a_st = int(235 * (1.0 - abs(age - st_age) / 2.2))
            draw.rounded_rectangle([VP_X - 175, 496, VP_X + 175, 536], radius=8,
                                   fill=(10, 14, 28, a_st), outline=(0, 238, 208, a_st), width=2)
            draw.text((VP_X, 516), st_title, font=get_font(FONT_MONO, 19), fill=(0, 238, 208, a_st), anchor="mm")
            break

    # Interior Lower Side-Wall Panels below the diagonal panoramic window sills (seals exterior sky cleanly!)
    draw.polygon([(c_l + 6, 940), (VP_X - 256, 628), (c_l + 6, CAB_BOT - 6)], fill=(15, 19, 36, 255))
    draw.polygon([(c_r - 6, 940), (VP_X + 256, 628), (c_r - 6, CAB_BOT - 6)], fill=(15, 19, 36, 255))

    # Cabin Floor Deck trapezoid (from front bulkhead y=628 down to foreground y=1322)
    floor_pts = [(VP_X - 256, 628), (VP_X + 256, 628), (c_r - 6, CAB_BOT - 6), (c_l + 6, CAB_BOT - 6)]
    draw.polygon(floor_pts, fill=(11, 14, 28, 255))

    # Diagonal Window Sill Trim Rails (Left & Right)
    draw.polygon([(c_l + 6, 948), (VP_X - 256, 634), (VP_X - 256, 622), (c_l + 6, 926)], fill=(28, 36, 68, 255))
    draw.polygon([(c_r - 6, 948), (VP_X + 256, 634), (VP_X + 256, 622), (c_r - 6, 926)], fill=(28, 36, 68, 255))
    draw.line([(c_l + 6, 926), (VP_X - 256, 622)], fill=(92, 114, 182, 200), width=2)
    draw.line([(c_r - 6, 926), (VP_X + 256, 622)], fill=(92, 114, 182, 200), width=2)

    # Perspective Center Aisle Carpet + Glowing Floor Guide Strips
    _, _, ha0, _ = row_perspective(0)
    _, _, ha8, _ = row_perspective(N_ROWS - 1)
    aisle_pts = [(VP_X - ha0, 630), (VP_X + ha0, 630), (VP_X + ha8 + 10, CAB_BOT - 6), (VP_X - ha8 - 10, CAB_BOT - 6)]
    draw.polygon(aisle_pts, fill=(16, 21, 42, 255))
    draw.line([(VP_X - ha0, 630), (VP_X - ha8 - 10, CAB_BOT - 6)], fill=(76, 168, 255, 135), width=2)
    draw.line([(VP_X + ha0, 630), (VP_X + ha8 + 10, CAB_BOT - 6)], fill=(76, 168, 255, 135), width=2)

    # --- 4. PAINTER'S ALGORITHM (BACK-TO-FRONT: Row 0 -> Row 8 Seats + Aisle Walkers!) ---
    seats = st["seats"]
    walkers = st["walkers"]

    for r in range(N_ROWS):
        # Draw all 8 seats in row r (outer windows inward toward aisle)
        for c_idx in (0, 7, 1, 6, 2, 5, 3, 4):
            s_id = r * SEATS_PER_ROW + c_idx
            own, col_idx, fade = seats[s_id]
            sx, sy, sc = seat_screen_pos(r, c_idx)
            draw_seat_unit(draw, sx, sy, sc, own, col_idx, fade, t, s_id)

        # Draw any aisle walkers currently at depth row r!
        for wk in walkers:
            r_cur = wk["r_start"] + (wk["r_end"] - wk["r_start"]) * wk["prog"]
            if int(round(clamp(r_cur, 0, N_ROWS - 1))) == r:
                draw_walking_silhouette(draw, r_cur, GROUPS[wk["grp"]]["color"], wk["prog"], wk["mode"])

    # Subtle front-row indicator tag ("FRONT ROW: PARTNER" when Partner is on board)
    if hrs[4] >= 0.6 and t < finale_start:
        draw.rounded_rectangle([VP_X - 118, 586, VP_X + 118, 614], radius=8,
                               fill=(24, 12, 28, 215), outline=(*GROUPS[4]["color"], 195), width=1)
        draw.text((VP_X, 600), f"FRONT ROW · PARTNER {hrs[4]:.1f}h", font=get_font(FONT_MONO, 14),
                  fill=GROUPS[4]["color"], anchor="mm")

    # Finale Card (Beat 4 — sleek architectural glass plaque over lower rows while front Partner row stays visible!)
    if t >= finale_start:
        fa = clamp((t - finale_start) / 0.55)
        cl, cr, ct, cb = 86, WIDTH - 86, 828, 1272
        draw.rounded_rectangle([cl, ct, cr, cb], radius=20,
                               fill=(9, 12, 24, int(242 * fa)),
                               outline=(0, 238, 208, int(225 * fa)), width=3)
        draw.text((WIDTH // 2, ct + 42), "END OF THE LINE  ·  AGE 15 → 80",
                  font=get_font(FONT_MONO, 25), fill=(255, 255, 255, int(255 * fa)), anchor="mm")
        draw.line([(cl + 32, ct + 72), (cr - 32, ct + 72)], fill=(54, 68, 112, int(200 * fa)), width=2)
        rows = [
            ("FAMILY",  "17 → 04 SEATS", "THREE IN FOUR STEP OFF IN 20s", GROUPS[0]["color"]),
            ("FRIENDS", "08 → 02 SEATS", "30 MINS A DAY AFTER AGE 35",   GROUPS[1]["color"]),
            ("WORK",    "13 → 00 SEATS", "EVERY SEAT EMPTIES AT 65",     GROUPS[2]["color"]),
            ("PARTNER", "00 → 18 SEATS", "LIFETIME HIGH IN YOUR 70s",    GROUPS[4]["color"]),
            ("ALONE",   "15 → 32 SEATS", "SOLITUDE, NOT LONELINESS",     GROUPS[5]["color"]),
        ]
        for i_r, (nm, st_s, desc, rc) in enumerate(rows):
            ry = ct + 112 + i_r * 66
            draw.rectangle([cl + 32, ry - 12, cl + 40, ry + 12], fill=(*rc, int(255 * fa)))
            draw.text((cl + 56, ry), nm, font=get_font(FONT_BOLD, 25), fill=(*TEXT_WHITE, int(255 * fa)), anchor="lm")
            draw.text((cl + 205, ry), st_s, font=get_font(FONT_MONO, 22), fill=(210, 218, 245, int(255 * fa)), anchor="lm")
            draw.text((cr - 32, ry), desc, font=get_font(FONT_MONO, 19), fill=(*rc, int(255 * fa)), anchor="rm")

    # --- 5. DIGITAL SPLIT-FLAP RAILWAY MANIFEST BOARD (y = 1350..1834) ---
    bd_l, bd_r = 36, WIDTH - 36
    draw.rounded_rectangle([bd_l, 1348, bd_r, 1838], radius=20, fill=(11, 14, 27, 248), outline=(52, 64, 108), width=2)
    draw.text((bd_l + 26, 1378), "CABIN MANIFEST", font=get_font(FONT_MONO, 19), fill=(0, 238, 208), anchor="lm")
    draw.text((bd_l + 310, 1378), "OCCUPIED SEATS (15m EACH)", font=get_font(FONT_MONO, 17), fill=TEXT_DIM, anchor="lm")
    draw.text((bd_r - 26, 1378), "DAILY TIME", font=get_font(FONT_MONO, 19), fill=TEXT_DIM, anchor="rm")
    draw.line([(bd_l + 20, 1400), (bd_r - 20, 1400)], fill=(36, 44, 78), width=2)

    # Display order: Partner, Family, Friends, Kids, Work, Alone
    disp_order = [0, 1, 2, 3, 4, 5]
    for row_k, g in enumerate(disp_order):
        ry = 1438 + row_k * 66
        c = GROUPS[g]["color"]
        h_val = hrs[g]
        n_s = max(0, int(round(h_val * SEATS_PER_HOUR)))

        # Left color bar + Zone name
        draw.rectangle([bd_l + 24, ry - 18, bd_l + 32, ry + 18], fill=c)
        draw.text((bd_l + 48, ry), GROUPS[g]["name"], font=get_font(FONT_BOLD, 25), fill=TEXT_WHITE, anchor="lm")

        # 32-Seat Architectural Segmented LED Matrix (each crisp rectangular block = 1 seat = 15 mins!)
        m_x0 = bd_l + 218
        seg_w, seg_gap = 12, 4
        for s_i in range(32):
            bx = m_x0 + s_i * (seg_w + seg_gap)
            lit = s_i < n_s
            fill_b = (*c, 240) if lit else (24, 29, 52, 200)
            draw.rectangle([bx, ry - 13, bx + seg_w, ry + 13], fill=fill_b)

        # Split-Flap HHh MMm Digital Box on Right
        flap_l, flap_r = bd_r - 236, bd_r - 24
        draw.rounded_rectangle([flap_l, ry - 22, flap_r, ry + 22], radius=8,
                               fill=(18, 22, 42), outline=(*c, 135 if n_s > 0 else 55), width=2)
        draw.line([(flap_l, ry), (flap_r, ry)], fill=(8, 10, 20, 210), width=2)
        draw.text(((flap_l + flap_r) // 2, ry), f"{n_s:02d} · {format_hhmm(h_val)}",
                  font=get_font(FONT_MONO, 21), fill=TEXT_WHITE if n_s > 0 else TEXT_DIM, anchor="mm")

    draw.text((WIDTH // 2, 1876), "SOURCE: OUR WORLD IN DATA (2026) · U.S. BUREAU OF LABOR STATISTICS (ATUS)",
              font=get_font(FONT_MONO, 19), fill=TEXT_DIM, anchor="mm")

    return img


# ---------------------------------------------------------------------------
# Cinematic Ambient Felt-Piano + Warm Train-Rail Pulse Score (48 kHz AAC)
# ---------------------------------------------------------------------------
def build_audio(total_dur: float,
                clips: list[dict],
                board_sfx: list[tuple[float, int]],
                depart_sfx: list[tuple[float, int]],
                bell_sfx: list[float]) -> np.ndarray:
    n = int(math.ceil(total_dur * SAMPLE_RATE))
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    voice_l = np.zeros(n, dtype=np.float64)
    voice_r = np.zeros(n, dtype=np.float64)
    duck_mask = np.zeros(n, dtype=np.float64)

    for cl in clips:
        i0 = int(cl["start"] * SAMPLE_RATE)
        pcm = cl["pcm"]
        ln = min(pcm.shape[1], n - i0)
        if ln > 0:
            voice_l[i0:i0 + ln] += pcm[0, :ln] * 0.96
            voice_r[i0:i0 + ln] += pcm[1, :ln] * 0.96
            d0 = max(0, i0 - int(0.14 * SAMPLE_RATE))
            d1 = min(n, i0 + ln + int(0.16 * SAMPLE_RATE))
            duck_mask[d0:d1] = 1.0

    win = int(0.10 * SAMPLE_RATE)
    smooth_duck = np.convolve(duck_mask, np.ones(win, dtype=np.float64) / win, mode="same")
    music_gain = 0.30 - 0.17 * np.clip(smooth_duck, 0.0, 1.0)
    sfx_gain = 0.40 - 0.15 * np.clip(smooth_duck, 0.0, 1.0)

    # Warm Nils Frahm / Olafur Arnalds style Felt-Piano Arpeggio + Gentle Rail Heartbeat (96 BPM)
    bg_l = np.zeros(n, dtype=np.float64)
    bg_r = np.zeros(n, dtype=np.float64)
    bpm = 96.0
    beat_sec = 60.0 / bpm
    eighth_sec = beat_sec / 2.0

    # Emotional 4-bar chord progression arpeggios (Am9 -> Fmaj7 -> Cmaj7 -> G6)
    chords = [
        [220.00, 261.63, 329.63, 493.88, 329.63, 261.63, 392.00, 329.63],  # Am9
        [174.61, 220.00, 261.63, 329.63, 261.63, 220.00, 349.23, 261.63],  # Fmaj7
        [130.81, 196.00, 246.94, 329.63, 261.63, 196.00, 293.66, 246.94],  # Cmaj9
        [196.00, 246.94, 293.66, 392.00, 329.63, 293.66, 246.94, 196.00],  # G6
    ]
    total_eighths = int(total_dur / eighth_sec) + 1
    for e_idx in range(total_eighths):
        ts = e_idx * eighth_sec
        if ts >= total_dur - 0.15:
            break
        i0 = int(ts * SAMPLE_RATE)

        # Soft wooden train-track "lub-dub" heartbeat on beats 0 and 0.35
        if e_idx % 4 == 0:
            for sub_off, amp_k in ((0.0, 0.20), (0.19, 0.14)):
                ik = int((ts + sub_off) * SAMPLE_RATE)
                kl = min(int(0.11 * SAMPLE_RATE), n - ik)
                if kl > 0:
                    kt = np.arange(kl) / SAMPLE_RATE
                    fq = 86.0 * np.exp(-kt * 28.0) + 42.0
                    thump = np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * np.exp(-kt * 22.0) * amp_k
                    bg_l[ik:ik + kl] += thump
                    bg_r[ik:ik + kl] += thump

        # Warm felt-piano note
        bar_idx = (e_idx // 8) % len(chords)
        note_fq = chords[bar_idx][e_idx % 8]
        nl = min(int(1.25 * SAMPLE_RATE), n - i0)
        if nl > 0:
            nt = np.arange(nl) / SAMPLE_RATE
            # Felt piano = fundamental + warm quick-decaying 2nd/3rd harmonics + soft hammer attack
            attack = 1.0 - np.exp(-nt * 140.0)
            tone = (
                np.sin(2 * math.pi * note_fq * nt) * np.exp(-nt * 2.8) * 0.78
                + np.sin(2 * math.pi * note_fq * 2.0 * nt) * np.exp(-nt * 6.5) * 0.18
                + np.sin(2 * math.pi * note_fq * 3.0 * nt) * np.exp(-nt * 12.0) * 0.04
            ) * attack * 0.22
            pan = 0.35 + 0.30 * math.sin(e_idx * 0.9)
            bg_l[i0:i0 + nl] += tone * (1.0 - pan * 0.4)
            bg_r[i0:i0 + nl] += tone * (0.6 + pan * 0.4)

    # Subtle Split-Flap Mechanical Clicks & Soft Station Chimes
    sfx_l = np.zeros(n, dtype=np.float64)
    sfx_r = np.zeros(n, dtype=np.float64)
    rng_cl = np.random.default_rng(303)
    last_ev = -1.0
    for ev_t, g in sorted(board_sfx + depart_sfx, key=lambda x: x[0]):
        if ev_t - last_ev < 0.16:
            continue
        last_ev = ev_t
        i0 = int(ev_t * SAMPLE_RATE)
        if i0 >= n - 100:
            continue
        # Soft mechanical split-flap / seat-latch tick + warm harmonic shimmer
        cl_len = min(int(0.035 * SAMPLE_RATE), n - i0)
        ct = np.arange(cl_len) / SAMPLE_RATE
        flap = rng_cl.standard_normal(cl_len) * np.exp(-ct * 150.0) * 0.05
        sfx_l[i0:i0 + cl_len] += flap
        sfx_r[i0:i0 + cl_len] += flap

    for bt in bell_sfx:
        for k, fq in enumerate((523.25, 659.25)):
            i0 = int((bt + k * 0.14) * SAMPLE_RATE)
            if i0 >= n - 100:
                continue
            bl = min(int(0.75 * SAMPLE_RATE), n - i0)
            ct = np.arange(bl) / SAMPLE_RATE
            bell = np.sin(2 * math.pi * fq * ct) * np.exp(-ct * 4.5) * (1.0 - np.exp(-ct * 180.0)) * 0.16
            sfx_l[i0:i0 + bl] += bell
            sfx_r[i0:i0 + bl] += bell

    fade_in = np.minimum(1.0, t / 0.20)
    fade_out = np.minimum(1.0, np.maximum(0.0, (total_dur - t) / 0.65))
    env_m = fade_in * fade_out

    mix_l = (voice_l + bg_l * music_gain + sfx_l * sfx_gain) * env_m
    mix_r = (voice_r + bg_r * music_gain + sfx_r * sfx_gain) * env_m
    stereo = np.vstack([np.tanh(mix_l * 1.05) * 0.92,
                        np.tanh(mix_r * 1.05) * 0.92]).astype(np.float32)
    return stereo


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("[exp8] Generating Storyteller narration (edge-tts)...")
    clips, total_dur, anchors = prepare_narration()
    for cl in clips:
        print(f"  Beat {cl['idx']}: {cl['start']:5.2f}s -> {cl['end']:5.2f}s ({cl['dur']:.2f}s)")
    print(f"[exp8] Total video length: {total_dur:.2f}s")

    print("[exp8] Simulating 72-seat 1-Point Perspective Observation Car (Age 15 -> 80)...")
    frames_state, board_sfx, depart_sfx, bell_sfx = run_simulation(total_dur, anchors)
    print(f"[exp8] Done: {len(board_sfx)} seat boardings, {len(depart_sfx)} seat departures")

    print("[exp8] Mixing Storyteller voice + Felt-Piano Rail Score + Split-Flap SFX...")
    audio = build_audio(total_dur, clips, board_sfx, depart_sfx, bell_sfx)

    img_bg = Image.new("RGB", (WIDTH, HEIGHT), (7, 9, 18))

    container = av.open(str(OUT_VIDEO), mode="w", options={"movflags": "faststart"})
    vstream = container.add_stream("libx264", rate=FPS)
    vstream.width = WIDTH
    vstream.height = HEIGHT
    vstream.pix_fmt = "yuv420p"
    vstream.options = {"crf": "20", "preset": "medium"}

    astream = container.add_stream("aac", rate=SAMPLE_RATE)
    astream.layout = "stereo"
    astream.bit_rate = 192000

    finale_start = clips[-1]["end"] - 4.2
    subs = build_cinema_subtitles(clips)
    total_frames = len(frames_state)
    qa_frames = {
        int(1.2 * FPS): OUT_DIR / "exp_cine_1_15.png",
        int((clips[1]["start"] + 4.0) * FPS): OUT_DIR / "exp_cine_2_25.png",
        int((clips[2]["start"] + 3.0) * FPS): OUT_DIR / "exp_cine_3_39.png",
        total_frames - 25: OUT_DIR / "exp_cine_4_80.png",
    }

    print(f"[exp8] Rendering {total_frames} frames -> {OUT_VIDEO.name} ...")
    for f, st in enumerate(frames_state):
        img = render_frame(img_bg, st, finale_start, subs)
        if f in qa_frames:
            img.save(qa_frames[f])
        vf = av.VideoFrame.from_image(img)
        for pkt in vstream.encode(vf):
            container.mux(pkt)
        if (f + 1) % 150 == 0:
            print(f"  rendered {f + 1}/{total_frames} frames (age {int(st['age'])})")

    for pkt in vstream.encode():
        container.mux(pkt)

    chunk_sz = 1024
    total_samples = audio.shape[1]
    pts = 0
    for start in range(0, total_samples, chunk_sz):
        chunk = audio[:, start:start + chunk_sz]
        if chunk.shape[1] < chunk_sz:
            pad = np.zeros((2, chunk_sz - chunk.shape[1]), dtype=np.float32)
            chunk = np.hstack([chunk, pad])
        af = av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk), format="fltp", layout="stereo")
        af.sample_rate = SAMPLE_RATE
        af.pts = pts
        pts += chunk_sz
        for pkt in astream.encode(af):
            container.mux(pkt)

    for pkt in astream.encode():
        container.mux(pkt)

    container.close()
    mb = OUT_VIDEO.stat().st_size / (1024 * 1024)
    print(f"[exp8] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
