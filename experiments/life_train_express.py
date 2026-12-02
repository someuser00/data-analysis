#!/usr/bin/env python3
"""
EXPERIMENTAL #7 — "The Life Express: Who Rides Your Life Train? (Age 15 -> 80)"
(1080x1920 @ 30fps, 48 kHz AAC)
Lives strictly in `experiments/` for Google Drive preview before publishing.

Brand-New Visual Format (Zero Silos / Zero Falling Tubes):
  1. TOP-DOWN NEON BULLET-TRAIN CARRIAGE speeding forward along animated glowing tracks:
     - YOU sit at the front of the cabin inside a starlit "Solitude Sanctuary" whose
       physical radius expands with your ALONE hours (3.7h @ 15 -> 8.0h @ 80).
     - 1 Expressive Passenger = 10 Minutes/Day with FAMILY, FRIENDS, WORK, KIDS, PARTNER.
     - Left Platform = BOARDING: Watch Coworkers, Partner, and Kids step through the
       sliding left doors and take seats around you in your 20s & 30s!
     - Right Platform = DEPARTING: Watch Parents/Family & Childhood Friends step off
       onto the right platform in your 20s (and Kids at 52, Coworkers at 65) and
       physically scroll away into the distance behind your speeding train!
  2. LIVE AUTO-SORTING BAR-CHART RACE underneath (all 6 categories smoothly swapping
     ranks #1-#6 with exact hours & minutes/day).
  3. Synced MovingData editorial narration + dedicated neon pop-caption strip +
     auto-ducked rhythmic "train-pulse" synthwave soundtrack (48 kHz stereo AAC).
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
PAX_PER_HOUR = 6.0   # 1 Passenger = 10 minutes/day (clean, spacious, countable!)
PAX_R = 13.5
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+6%"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
TTS_CACHE = OUT_DIR / "cache_exp7_tts"
OUT_VIDEO = OUT_DIR / "exp_life_train_express.mp4"

# Carriage geometry
CAR_L, CAR_R = 236, 844
CAR_T, CAR_B = 432, 1326
CAR_CX = (CAR_L + CAR_R) // 2
YOU_X, YOU_Y = CAR_CX, 648

BG_TOP = (7, 9, 20)
BG_BOT = (13, 12, 30)
TEXT_WHITE = (250, 250, 255)
TEXT_MUTED = (162, 168, 206)

# 6 Categories: 0..4 are physical passengers in the cabin, 5 (ALONE) is your expanding Starlit Sanctuary + #1 race bar!
GROUPS = [
    {"name": "FAMILY",  "color": (255, 107, 74)},   # 0: Coral Orange
    {"name": "FRIENDS", "color": (0, 245, 212)},    # 1: Electric Cyan
    {"name": "WORK",    "color": (168, 95, 255)},   # 2: Hyper Violet
    {"name": "KIDS",    "color": (255, 214, 32)},   # 3: Sunny Gold
    {"name": "PARTNER", "color": (255, 56, 148)},   # 4: Hot Rose-Magenta
    {"name": "ALONE",   "color": (76, 168, 255)},   # 5: Starlight Sky-Blue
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

# 5 Narration Beats in MovingData editorial style (format-agnostic wording!)
NARRATION_BEATS = [
    "Who do you actually spend your life with from age 15 to 80? Our World in Data analyzed U.S. time-use surveys, and the shift across a human lifetime is brutal.",
    "At 15, family and friends dominate nearly six hours of your day. Then your twenties hit: family time plunges over 70 percent, and friend time gets cut more than in half — traded almost overnight for coworkers and a partner.",
    "Through your thirties and forties, children peak above four hours a day and coworkers take three — while friends shrink to just 30 minutes a day for the rest of your life.",
    "In your fifties, children move out. At 65, coworkers vanish almost completely. And here's the twist: by age 80, you spend eight hours a day alone — yet surveys show seniors don't actually feel lonelier, as partner time hits a lifetime high.",
    "After age 22, most of your in-person hours with parents and childhood friends are already behind you. What age are you right now — and which shift surprised you most? Drop it in the comments!",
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


def life_stage_label(age: float) -> tuple[str, tuple[int, int, int]]:
    if age < 20:
        return "TEEN STATION", (0, 245, 212)
    if age < 30:
        return "20s CROSSING", (255, 107, 74)
    if age < 50:
        return "RUSH HOUR", (255, 214, 32)
    if age < 65:
        return "EMPTY NEST", (255, 56, 148)
    return "STARLIGHT DOME", (76, 168, 255)


def build_base_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    return img


# ---------------------------------------------------------------------------
# TTS Narration & Synced Timeline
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
    cur_t = 0.25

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
        cur_t += dur + 0.36

    total_dur = cur_t + 0.90

    b0, b1, b2, b3, b4 = clips
    timeline_anchors = [
        (0.0, 15.0),
        (1.0, 15.0),
        (b1["start"] + 1.6, 19.0),
        (b2["start"], 31.0),
        (b3["start"], 50.0),
        (b3["start"] + b3["dur"] * 0.36, 65.0),
        (b4["start"] - 0.3, 80.0),
        (total_dur, 80.0),
    ]
    return clips, total_dur, timeline_anchors


def build_caption_chunks(clips: list[dict]) -> list[tuple[float, float, str]]:
    captions: list[tuple[float, float, str]] = []
    for cl in clips:
        words = cl["text"].replace("—", "").split()
        phrases: list[str] = []
        buf: list[str] = []
        for w in words:
            cand = " ".join(buf + [w])
            if buf and (len(buf) >= 3 or len(cand) > 22):
                phrases.append(" ".join(buf))
                buf = [w]
            else:
                buf.append(w)
        if buf:
            phrases.append(" ".join(buf))

        weights = [max(4, len(p)) for p in phrases]
        tot_w = sum(weights)
        cur = cl["start"]
        for p, wt in zip(phrases, weights):
            seg_d = cl["dur"] * (wt / tot_w)
            captions.append((cur, cur + seg_d, p.upper()))
            cur += seg_d
    return captions


def age_for_time(t: float, anchors: list[tuple[float, float]]) -> float:
    if t <= anchors[0][0]:
        return anchors[0][1]
    if t >= anchors[-1][0]:
        return anchors[-1][1]
    for i in range(len(anchors) - 1):
        t0, a0 = anchors[i]
        t1, a1 = anchors[i + 1]
        if t0 <= t <= t1:
            u = (t - t0) / max(1e-6, t1 - a0 if False else t1 - t0)
            return a0 + (a1 - a0) * u
    return anchors[-1][1]


# ---------------------------------------------------------------------------
# Cabin Lounge Seat Targets (for each of the 5 companion groups!)
# ---------------------------------------------------------------------------
def seat_zone_center(grp: int, solo_r: float) -> tuple[float, float]:
    """
    Inside the carriage (CAR_L=236..CAR_R=844, CAR_T=432..CAR_B=1326):
      - YOU + Expanding Solitude Sanctuary sits at (540, 648), radius `solo_r`.
      - PARTNER (4) hugs close around the front/bottom rim of YOUR sanctuary!
      - FAMILY  (0) sits in the upper-left warm lounge
      - FRIENDS (1) sits in the upper-right cyan lounge
      - KIDS    (3) sits in the mid-left sunny lounge
      - WORK    (2) sits in the lower commuter section
    """
    push = max(0.0, solo_r - 90.0) * 0.45
    if grp == 4:   # PARTNER — right beside YOU!
        return (540.0, 520.0)
    if grp == 0:   # FAMILY — left lounge
        return (336.0, 845.0 + push)
    if grp == 1:   # FRIENDS — right lounge
        return (744.0, 845.0 + push)
    if grp == 3:   # KIDS — lower-left family booth
        return (365.0, 1075.0 + push * 0.5)
    return (715.0, 1125.0 + push * 0.4)  # WORK — rear-right commuter section


def door_y_for_group(grp: int) -> float:
    if grp in (0, 1, 4):
        return 845.0
    return 1110.0


# ---------------------------------------------------------------------------
# Life Train Simulation (Passengers Boarding Left, Riding, & Departing Right!)
# ---------------------------------------------------------------------------
def run_simulation(total_dur: float, anchors: list[tuple[float, float]]):
    rng = np.random.default_rng(707)
    total_frames = int(math.ceil(total_dur * FPS))
    dt = 1.0 / FPS

    init_hrs = interp_hours(15.0)
    init_solo_r = 68.0 + (init_hrs[5] / 8.2) * 104.0

    # Active cabin passengers: list of dicts {grp, x, y, vx, vy, blink, enter_flash}
    passengers: list[dict] = []
    for g in range(5):
        n0 = max(0, int(round(init_hrs[g] * PAX_PER_HOUR)))
        zx, zy = seat_zone_center(g, init_solo_r)
        for _ in range(n0):
            passengers.append({
                "grp": g,
                "x": float(clamp(zx + rng.uniform(-65, 65), CAR_L + 30, CAR_R - 30)),
                "y": float(clamp(zy + rng.uniform(-65, 65), CAR_T + 60, CAR_B - 34)),
                "vx": 0.0,
                "vy": 0.0,
                "blink": float(rng.uniform(0, 4.5)),
                "flash": 0.0,
            })

    # Boarding walkers (stepping from left platform through left door!)
    # {grp, x, y, tx, ty, prog}
    boarding: list[dict] = []
    # Departing passengers on the right platform scrolling away behind the speeding train!
    # {grp, x, y, vx, vy, life, wave_ph}
    departing: list[dict] = []

    left_door_flash = [0.0, 0.0]    # [upper_door, lower_door]
    right_door_flash = [0.0, 0.0]

    # Passing station signs on the platforms!
    stations = [
        {"age": 18.0, "label": "AGE 18 · HIGH SCHOOL",   "side": "L", "col": GROUPS[1]["color"]},
        {"age": 22.0, "label": "AGE 22 · ADULTHOOD",     "side": "R", "col": GROUPS[0]["color"]},
        {"age": 30.0, "label": "AGE 30 · CAREER & HOME", "side": "L", "col": GROUPS[2]["color"]},
        {"age": 39.0, "label": "AGE 39 · PEAK FAMILY",   "side": "L", "col": GROUPS[3]["color"]},
        {"age": 52.0, "label": "AGE 52 · EMPTY NEST",    "side": "R", "col": GROUPS[3]["color"]},
        {"age": 65.0, "label": "AGE 65 · RETIREMENT",    "side": "R", "col": GROUPS[2]["color"]},
        {"age": 76.0, "label": "AGE 76 · GOLDEN YEARS",  "side": "L", "col": GROUPS[4]["color"]},
    ]

    # Smooth racing leaderboard rank positions (0..5)
    init_order = sorted(range(6), key=lambda k: init_hrs[k], reverse=True)
    rank_pos = np.zeros(6, dtype=np.float64)
    for slot, idx in enumerate(init_order):
        rank_pos[idx] = float(slot)

    board_sfx: list[tuple[float, int]] = []
    depart_sfx: list[tuple[float, int]] = []
    bell_sfx: list[tuple[float, str]] = []
    triggered_st = set()

    track_scroll = 0.0
    frames_state = []

    # Starfield particles inside Solitude Sanctuary
    stars = [(float(rng.uniform(0, 2 * math.pi)), float(rng.uniform(0.22, 0.92)), float(rng.uniform(0, 6.28)))
             for _ in range(36)]

    for f in range(total_frames):
        t = f * dt
        age = age_for_time(t, anchors)
        hrs = interp_hours(age)
        solo_r = 66.0 + ((hrs[5] - 3.2) / 5.0) * 108.0  # 3.7h -> ~77px, 8.0h -> ~170px!

        # Speed of train scrolling (gentle cruise even at Age 80 so scenery stays alive)
        speed_px = 340.0 if age < 79.8 else 140.0
        track_scroll = (track_scroll + speed_px * dt) % 64.0

        # Station chime triggers
        for st_i, st_def in enumerate(stations):
            if st_i not in triggered_st and age >= st_def["age"]:
                triggered_st.add(st_i)
                bell_sfx.append((t, st_def["side"]))

        # 1. Advance boarding walkers into cabin
        still_boarding = []
        for bd in boarding:
            bd["prog"] += dt * 2.4
            u = clamp(bd["prog"])
            u_s = u * u * (3.0 - 2.0 * u)
            bd["x"] = bd["sx"] + (bd["tx"] - bd["sx"]) * u_s
            bd["y"] = bd["sy"] + (bd["ty"] - bd["sy"]) * u_s
            if bd["prog"] >= 1.0:
                passengers.append({
                    "grp": bd["grp"],
                    "x": bd["tx"],
                    "y": bd["ty"],
                    "vx": float(rng.uniform(-25, 25)),
                    "vy": float(rng.uniform(-25, 25)),
                    "blink": float(rng.uniform(0, 4.5)),
                    "flash": 0.9,
                })
            else:
                still_boarding.append(bd)
        boarding = still_boarding

        # 2. Match passenger counts for groups 0..4 to exact verified ATUS hours!
        for g in range(5):
            target_n = max(0, int(round(hrs[g] * PAX_PER_HOUR)))
            in_cabin = [p for p in passengers if p["grp"] == g]
            in_board = [b for b in boarding if b["grp"] == g]
            cur_n = len(in_cabin) + len(in_board)

            while cur_n < target_n:
                dy = door_y_for_group(g)
                zx, zy = seat_zone_center(g, solo_r)
                boarding.append({
                    "grp": g,
                    "sx": 96.0 + float(rng.uniform(-28, 28)),
                    "sy": dy + float(rng.uniform(-22, 22)),
                    "x": 96.0,
                    "y": dy,
                    "tx": float(clamp(zx + rng.uniform(-55, 55), CAR_L + 34, CAR_R - 34)),
                    "ty": float(clamp(zy + rng.uniform(-55, 55), CAR_T + 68, CAR_B - 36)),
                    "prog": 0.0,
                })
                left_door_flash[0 if dy < 950 else 1] = 1.0
                board_sfx.append((t, g))
                cur_n += 1

            while cur_n > target_n and len(in_cabin) > 0:
                # Pick passenger of group g closest to right door to step off onto the platform!
                dy = door_y_for_group(g)
                best_p = min(in_cabin, key=lambda p: abs(p["y"] - dy) - (p["x"] - CAR_L) * 0.3)
                passengers.remove(best_p)
                in_cabin.remove(best_p)
                departing.append({
                    "grp": g,
                    "x": float(CAR_R + 22.0),
                    "y": float(dy + rng.uniform(-18, 18)),
                    "vx": float(rng.uniform(95, 145)),   # Steps onto right platform...
                    "vy": speed_px * 0.88,               # ...and scrolls away behind the speeding train!
                    "life": 1.0,
                    "wave": 0.0,
                })
                right_door_flash[0 if dy < 950 else 1] = 1.0
                depart_sfx.append((t, g))
                cur_n -= 1

        # 3. Social seating & personal-space physics inside the carriage!
        n_p = len(passengers)
        if n_p > 0:
            xs = np.array([p["x"] for p in passengers], dtype=np.float64)
            ys = np.array([p["y"] for p in passengers], dtype=np.float64)
            vxs = np.array([p["vx"] for p in passengers], dtype=np.float64)
            vys = np.array([p["vy"] for p in passengers], dtype=np.float64)
            grps = np.array([p["grp"] for p in passengers], dtype=np.int32)

            # Pull gently toward each group's lounge zone!
            for g in range(5):
                mask_g = grps == g
                if not np.any(mask_g):
                    continue
                if g == 4:
                    # Partner passengers form a loving warm arc right around YOUR Solitude dome!
                    idxs_p = np.where(mask_g)[0]
                    for k_i, idx_p in enumerate(idxs_p):
                        ang = -math.pi * 0.82 + (k_i / max(1, len(idxs_p) - 1)) * (math.pi * 0.64) if len(idxs_p) > 1 else -math.pi * 0.5
                        ring_r = solo_r + 22.0 + (k_i % 2) * 24.0
                        tx = YOU_X + math.cos(ang) * ring_r
                        ty = YOU_Y + math.sin(ang) * ring_r * 0.82
                        vxs[idx_p] += (tx - xs[idx_p]) * 4.2 * dt
                        vys[idx_p] += (ty - ys[idx_p]) * 4.2 * dt
                else:
                    zx, zy = seat_zone_center(g, solo_r)
                    vxs[mask_g] += (zx - xs[mask_g]) * 2.6 * dt
                    vys[mask_g] += (zy - ys[mask_g]) * 2.6 * dt

            # Soft personal-space repulsion between all passengers
            if n_p > 1:
                dx = xs[:, None] - xs[None, :]
                dy = ys[:, None] - ys[None, :]
                d2 = dx * dx + dy * dy + 1e-4
                min_sep = PAX_R * 2.35
                mask_ov = (d2 < min_sep * min_sep) & (d2 > 1e-3)
                if np.any(mask_ov):
                    d = np.sqrt(d2)
                    push = np.where(mask_ov, (min_sep - d) / min_sep, 0.0)
                    vxs += np.sum((dx / d) * push, axis=1) * 420.0 * dt
                    vys += np.sum((dy / d) * push, axis=1) * 420.0 * dt

            # Respect YOUR Expanding Solitude Sanctuary bubble (except Partner who hugs the rim!)
            dx_u = xs - YOU_X
            dy_u = ys - YOU_Y
            du = np.sqrt(dx_u * dx_u + dy_u * dy_u + 1e-4)
            keep_out = np.where(grps == 4, solo_r + 14.0, solo_r + 26.0)
            inside_u = du < keep_out
            if np.any(inside_u):
                push_u = (keep_out - du) * inside_u
                xs += (dx_u / du) * push_u * 0.65
                ys += (dy_u / du) * push_u * 0.65
                vxs += (dx_u / du) * push_u * 6.0 * dt
                vys += (dy_u / du) * push_u * 6.0 * dt

            # Subtle train-ride sway + damping
            vxs += rng.uniform(-35, 35, size=n_p) * dt
            vys += rng.uniform(-35, 35, size=n_p) * dt
            vxs *= 0.86
            vys *= 0.86
            xs += vxs * dt
            ys += vys * dt

            # Keep cleanly inside carriage walls (including tapered nose at top!)
            xs = np.clip(xs, CAR_L + 26.0, CAR_R - 26.0)
            ys = np.clip(ys, CAR_T + 56.0, CAR_B - 28.0)

            for i_p, p in enumerate(passengers):
                p["x"] = float(xs[i_p])
                p["y"] = float(ys[i_p])
                p["vx"] = float(vxs[i_p])
                p["vy"] = float(vys[i_p])
                p["blink"] = (p["blink"] + dt) % 4.5
                p["flash"] = max(0.0, p["flash"] - dt * 2.5)

        # 4. Update departing passengers scrolling away on right platform
        still_dep = []
        for dp in departing:
            dp["x"] = min(1032.0, dp["x"] + dp["vx"] * dt)
            dp["vx"] *= 0.90
            dp["y"] += speed_px * 0.82 * dt
            dp["life"] -= dt * 0.52
            dp["wave"] += dt * 12.0
            if dp["life"] > 0 and dp["y"] < CAR_B + 40:
                still_dep.append(dp)
        departing = still_dep

        left_door_flash = [max(0.0, v - dt * 3.2) for v in left_door_flash]
        right_door_flash = [max(0.0, v - dt * 3.2) for v in right_door_flash]

        # 5. Update auto-sorting Racing Bar Leaderboard slots
        order = sorted(range(6), key=lambda k: hrs[k], reverse=True)
        for slot, idx in enumerate(order):
            rank_pos[idx] += (slot - rank_pos[idx]) * 0.22

        frames_state.append({
            "t": t,
            "age": age,
            "hrs": list(hrs),
            "solo_r": solo_r,
            "track_scroll": track_scroll,
            "passengers": [(p["grp"], p["x"], p["y"], p["blink"], p["flash"]) for p in passengers],
            "boarding": [(b["grp"], b["x"], b["y"]) for b in boarding],
            "departing": [(d["grp"], d["x"], d["y"], d["life"], d["wave"]) for d in departing],
            "left_door_flash": list(left_door_flash),
            "right_door_flash": list(right_door_flash),
            "rank_pos": rank_pos.copy(),
            "order": list(order),
            "stars": stars,
        })

    return frames_state, stations, board_sfx, depart_sfx, bell_sfx


# ---------------------------------------------------------------------------
# Frame Renderer: Neon Bullet-Train Carriage + Platforms + Bar-Chart Race
# ---------------------------------------------------------------------------
def draw_passenger(draw: ImageDraw.ImageDraw, x: float, y: float, color: tuple[int, int, int],
                   blink_t: float = 0.0, flash: float = 0.0, alpha: int = 255, waving: bool = False, wave_ph: float = 0.0):
    r = PAX_R
    body_c = blend(color, (255, 255, 255), flash * 0.6)
    if flash > 0.1:
        gr = r * (1.5 + 0.4 * flash)
        draw.ellipse([x - gr, y - gr, x + gr, y + gr], fill=(*color, int(90 * flash)))
    draw.ellipse([x - r, y - r, x + r, y + r], fill=(*body_c, alpha), outline=(255, 255, 255, min(alpha, 190)), width=2)
    draw.ellipse([x - r * 0.48, y - r * 0.56, x - r * 0.05, y - r * 0.16], fill=(255, 255, 255, min(alpha, 110)))

    ex = r * 0.32
    ey = y - r * 0.06
    dark = (12, 14, 28, alpha)
    if blink_t > 4.30:
        draw.line([(x - ex - 2.2, ey), (x - ex + 2.2, ey)], fill=dark, width=2)
        draw.line([(x + ex - 2.2, ey), (x + ex + 2.2, ey)], fill=dark, width=2)
    else:
        er = 2.2
        draw.ellipse([x - ex - er, ey - er, x - ex + er, ey + er], fill=dark)
        draw.ellipse([x + ex - er, ey - er, x + ex + er, ey + er], fill=dark)

    # Cute waving hand when departing on the platform!
    if waving:
        wx = x - r - 5.0
        wy = y - 6.0 + math.sin(wave_ph) * 5.0
        draw.ellipse([wx - 4.5, wy - 4.5, wx + 4.5, wy + 4.5], fill=(*body_c, alpha))


def render_frame(base_bg: Image.Image, st: dict, stations: list[dict], finale_start: float,
                 captions: list[tuple[float, float, str]] | None = None) -> Image.Image:
    t = st["t"]
    age = st["age"]
    hrs = st["hrs"]
    solo_r = st["solo_r"]
    scroll = st["track_scroll"]

    img = base_bg.copy()
    draw = ImageDraw.Draw(img, "RGBA")

    # --- 1. TOP HUD ---
    pill_w = 620
    px0 = (WIDTH - pill_w) // 2
    draw.rounded_rectangle([px0, 34, px0 + pill_w, 74], radius=20,
                           fill=(20, 22, 46, 235), outline=(0, 245, 212, 180), width=2)
    draw.text((WIDTH // 2, 54), "OUR WORLD IN DATA · 1 PASSENGER = 10 MINS/DAY", font=get_font(FONT_MONO, 20),
              fill=(0, 245, 212), anchor="mm")

    draw.text((WIDTH // 2, 114), "WHO RIDES YOUR LIFE TRAIN?", font=get_font(FONT_BOLD, 54),
              fill=TEXT_WHITE, anchor="mm")

    draw.text((WIDTH // 2, 160), "← BOARDING LEFT   ·   AGE 15 → 80   ·   DEPARTING RIGHT →",
              font=get_font(FONT_MONO, 19), fill=(194, 202, 235), anchor="mm")

    stage_txt, stage_col = life_stage_label(age)
    draw.text((42, 234), f"AGE {int(round(age))}", font=get_font(FONT_MONO, 78), fill=TEXT_WHITE, anchor="lm")
    draw.rounded_rectangle([354, 214, 576, 254], radius=14,
                           fill=(*stage_col, 38), outline=(*stage_col, 215), width=2)
    draw.text((465, 234), stage_txt, font=get_font(FONT_MONO, 20), fill=stage_col, anchor="mm")

    top_idx = st["order"][0]
    top_col = GROUPS[top_idx]["color"]
    draw.text((1038, 220), f"{hrs[top_idx]:.1f} HRS", font=get_font(FONT_BOLD, 48), fill=top_col, anchor="rm")
    draw.text((1038, 262), f"#1: {GROUPS[top_idx]['name']}", font=get_font(FONT_MONO, 22), fill=TEXT_MUTED, anchor="rm")

    # Age Timeline Bar (y = 298..310)
    bar_l, bar_r = 42, WIDTH - 42
    prog = clamp((age - 15.0) / 65.0)
    draw.rounded_rectangle([bar_l, 298, bar_r, 310], radius=6, fill=(28, 32, 60))
    fill_r = int(bar_l + max(14, prog * (bar_r - bar_l)))
    draw.rounded_rectangle([bar_l, 298, fill_r, 310], radius=6, fill=stage_col)
    for tick_age in (22, 35, 52, 65):
        tx = int(bar_l + ((tick_age - 15.0) / 65.0) * (bar_r - bar_l))
        draw.line([(tx, 292), (tx, 316)], fill=(255, 255, 255, 175), width=2)
        draw.text((tx, 328), f"{tick_age}", font=get_font(FONT_MONO, 16), fill=TEXT_MUTED, anchor="mm")

    # --- 2. DEDICATED NEON POP-CAPTION STRIP (y = 352..406 — ZERO OVERLAP!) ---
    if captions:
        for c_start, c_end, c_txt in captions:
            if c_start <= t <= c_end:
                pop_age = t - c_start
                scale_pop = 1.0 + 0.06 * math.exp(-pop_age * 18.0)
                f_cap = get_font(FONT_BOLD, int(round(33 * scale_pop)))
                cap_col = (
                    GROUPS[0]["color"] if ("FAMILY" in c_txt or "PARENTS" in c_txt or "70" in c_txt) else
                    GROUPS[1]["color"] if ("FRIEND" in c_txt or "30 MINUTES" in c_txt or "TWENTIES" in c_txt) else
                    GROUPS[3]["color"] if ("CHILDREN" in c_txt or "FOUR HOURS" in c_txt) else
                    GROUPS[4]["color"] if ("PARTNER" in c_txt or "TWIST" in c_txt) else
                    GROUPS[2]["color"] if ("COWORKER" in c_txt or "65" in c_txt) else
                    GROUPS[5]["color"] if ("ALONE" in c_txt or "EIGHT HOURS" in c_txt or "80" in c_txt) else
                    TEXT_WHITE
                )
                bbox = draw.textbbox((0, 0), c_txt, font=f_cap)
                tw = bbox[2] - bbox[0]
                draw.rounded_rectangle(
                    [WIDTH // 2 - tw // 2 - 28, 350, WIDTH // 2 + tw // 2 + 28, 404],
                    radius=16,
                    fill=(12, 15, 34, 235),
                    outline=(*cap_col, 205),
                    width=2,
                )
                draw.text((WIDTH // 2, 377), c_txt, font=f_cap, fill=cap_col, anchor="mm")
                break

    # --- 3. ANIMATED NEON TRAIN TRACKS & SCROLLING PLATFORMS (y = 420..1336) ---
    # Scrolling track sleepers under carriage
    for sy_base in range(420, 1345, 64):
        sy = int(sy_base + scroll)
        if 425 <= sy <= 1338:
            draw.line([(CAR_L - 22, sy), (CAR_R + 22, sy)], fill=(38, 46, 86, 150), width=6)
    # Glowing continuous rails
    draw.line([(CAR_L - 8, 420), (CAR_L - 8, 1340)], fill=(76, 168, 255, 110), width=4)
    draw.line([(CAR_R + 8, 420), (CAR_R + 8, 1340)], fill=(76, 168, 255, 110), width=4)

    # Left BOARDING Platform & Right DEPARTING Platform strips
    draw.rounded_rectangle([26, 440, 206, 1320], radius=18, fill=(14, 22, 34, 200), outline=(0, 245, 212, 95), width=2)
    draw.text((116, 468), "BOARDING", font=get_font(FONT_MONO, 19), fill=(0, 245, 212, 210), anchor="mm")
    # Dashed yellow safety line along platform edge
    for py_d in range(495, 1305, 32):
        wy = int(py_d + (scroll * 0.5) % 32)
        if wy < 1305:
            draw.line([(196, wy), (196, min(1305, wy + 16))], fill=(0, 245, 212, 130), width=3)

    draw.rounded_rectangle([874, 440, 1054, 1320], radius=18, fill=(26, 16, 28, 200), outline=(255, 107, 74, 95), width=2)
    draw.text((964, 468), "DEPARTING", font=get_font(FONT_MONO, 19), fill=(255, 107, 74, 210), anchor="mm")
    for py_d in range(495, 1305, 32):
        wy = int(py_d + (scroll * 0.5) % 32)
        if wy < 1305:
            draw.line([(884, wy), (884, min(1305, wy + 16))], fill=(255, 107, 74, 130), width=3)

    # Scrolling Milestone Station Signs along the platforms!
    if t < finale_start:
        for st_def in stations:
            age_diff = age - st_def["age"]
            if -3.5 <= age_diff <= 5.0:
                # Scrolls smoothly down the platform as you pass that age!
                sy_st = int(680 + age_diff * 125.0)
                if 505 <= sy_st <= 1280:
                    sc = st_def["col"]
                    sx0, sx1 = (34, 198) if st_def["side"] == "L" else (882, 1046)
                    draw.rounded_rectangle([sx0, sy_st - 26, sx1, sy_st + 26], radius=10,
                                           fill=(12, 14, 30, 235), outline=(*sc, 230), width=2)
                    parts = st_def["label"].split(" · ")
                    draw.text(((sx0 + sx1) // 2, sy_st - 9), parts[0], font=get_font(FONT_BOLD, 17), fill=sc, anchor="mm")
                    draw.text(((sx0 + sx1) // 2, sy_st + 11), parts[1], font=get_font(FONT_MONO, 13), fill=TEXT_WHITE, anchor="mm")

    # --- 4. LUXURY NEON GLASS TRAIN CARRIAGE ---
    # Twin headlight beams projecting ahead from nose of train
    draw.polygon([(CAR_L + 75, CAR_T + 14), (CAR_L + 25, 412), (CAR_L + 155, 412)], fill=(0, 245, 212, 32))
    draw.polygon([(CAR_R - 75, CAR_T + 14), (CAR_R - 155, 412), (CAR_R - 25, 412)], fill=(0, 245, 212, 32))

    # Outer carriage shell
    draw.rounded_rectangle([CAR_L, CAR_T, CAR_R, CAR_B], radius=58,
                           fill=(14, 17, 36, 242), outline=(110, 140, 235, 215), width=4)
    # Inner glass rim
    draw.rounded_rectangle([CAR_L + 12, CAR_T + 12, CAR_R - 12, CAR_B - 12], radius=48,
                           outline=(60, 80, 150, 90), width=2)

    # Subtle Cabin Zone Labels on floor
    f_zone = get_font(FONT_MONO, 16)
    draw.text((336, 742), "FAMILY LOUNGE", font=f_zone, fill=(*GROUPS[0]["color"], 115), anchor="mm")
    draw.text((744, 742), "FRIENDS LOUNGE", font=f_zone, fill=(*GROUPS[1]["color"], 115), anchor="mm")
    draw.text((365, 1288), "KIDS BOOTH", font=f_zone, fill=(*GROUPS[3]["color"], 95), anchor="mm")
    draw.text((715, 1288), "WORK CABIN", font=f_zone, fill=(*GROUPS[2]["color"], 95), anchor="mm")

    # Sliding Doors (Left = Boarding, Right = Departing)
    for d_idx, dy in enumerate((845, 1110)):
        lf = st["left_door_flash"][d_idx]
        rf = st["right_door_flash"][d_idx]
        lc = blend((50, 90, 140), (0, 245, 212), lf)
        rc = blend((90, 60, 90), (255, 107, 74), rf)
        draw.line([(CAR_L, dy - 42), (CAR_L, dy + 42)], fill=(*lc, 255), width=8 if lf > 0.1 else 5)
        draw.line([(CAR_R, dy - 42), (CAR_R, dy + 42)], fill=(*rc, 255), width=8 if rf > 0.1 else 5)

    # --- 5. YOUR EXPANDING STARLIT SOLITUDE SANCTUARY ("ALONE: 3.7h -> 8.0h") ---
    solo_c = GROUPS[5]["color"]
    # Soft concentric starlit sanctuary rings
    draw.ellipse([YOU_X - solo_r, YOU_Y - solo_r, YOU_X + solo_r, YOU_Y + solo_r],
                 fill=(16, 30, 62, 165), outline=(*solo_c, 210), width=3)
    draw.ellipse([YOU_X - solo_r * 0.72, YOU_Y - solo_r * 0.72, YOU_X + solo_r * 0.72, YOU_Y + solo_r * 0.72],
                 outline=(*solo_c, 75), width=2)

    # Twinkling starlight motes inside YOUR sanctuary (more visible as Solitude grows!)
    for ang_s, rad_f, ph_s in st["stars"]:
        sr = solo_r * rad_f
        if sr > 32:
            sx = YOU_X + math.cos(ang_s + t * 0.18) * sr
            sy = YOU_Y + math.sin(ang_s + t * 0.18) * sr
            twk = int(75 + 95 * (0.5 + 0.5 * math.sin(t * 3.2 + ph_s)))
            draw.ellipse([sx - 2, sy - 2, sx + 2, sy + 2], fill=(185, 225, 255, twk))

    # "YOU" Glowing Golden-White Avatar at the heart of the carriage!
    you_r = 22.0
    draw.ellipse([YOU_X - 34, YOU_Y - 34, YOU_X + 34, YOU_Y + 34], fill=(255, 245, 200, 55))
    draw.ellipse([YOU_X - you_r, YOU_Y - you_r, YOU_X + you_r, YOU_Y + you_r],
                 fill=(255, 250, 235, 255), outline=(0, 245, 212, 255), width=3)
    draw.ellipse([YOU_X - 7 - 2.6, YOU_Y - 2 - 2.6, YOU_X - 7 + 2.6, YOU_Y - 2 + 2.6], fill=(12, 14, 28, 255))
    draw.ellipse([YOU_X + 7 - 2.6, YOU_Y - 2 - 2.6, YOU_X + 7 + 2.6, YOU_Y - 2 + 2.6], fill=(12, 14, 28, 255))
    draw.text((YOU_X, YOU_Y - 34), "YOU", font=get_font(FONT_BOLD, 18), fill=TEXT_WHITE, anchor="mm")
    draw.rounded_rectangle([YOU_X - 78, YOU_Y + 28, YOU_X + 78, YOU_Y + 54], radius=10,
                           fill=(10, 16, 36, 225), outline=(*solo_c, 195), width=2)
    draw.text((YOU_X, YOU_Y + 41), f"ALONE {hrs[5]:.1f}h", font=get_font(FONT_MONO, 17), fill=solo_c, anchor="mm")

    # --- 6. DRAW PASSENGERS (CABIN + BOARDING LEFT + DEPARTING RIGHT!) ---
    for grp, px, py, pblink, pflash in st["passengers"]:
        draw_passenger(draw, px, py, GROUPS[grp]["color"], blink_t=pblink, flash=pflash)

    for grp, bx, by in st["boarding"]:
        c = GROUPS[grp]["color"]
        draw.line([(bx - 22, by), (bx, by)], fill=(*c, 140), width=5)
        draw_passenger(draw, bx, by, c, flash=0.8)

    for grp, dx, dy, dlife, dwave in st["departing"]:
        a = int(255 * clamp(dlife))
        draw_passenger(draw, dx, dy, GROUPS[grp]["color"], alpha=a, waving=True, wave_ph=dwave)

    # Finale Summary Card (Beat 4 — tucked cleanly over lower carriage so YOU + Partner stay visible!)
    if t >= finale_start:
        fa = clamp((t - finale_start) / 0.5)
        cl, cr, ct, cb = 92, 988, 868, 1298
        draw.rounded_rectangle([cl, ct, cr, cb], radius=26,
                               fill=(10, 12, 26, int(246 * fa)),
                               outline=(0, 245, 212, int(235 * fa)), width=3)
        draw.text((WIDTH // 2, ct + 44), "YOUR LIFE TRAIN SUMMARY (AGE 15 → 80)",
                  font=get_font(FONT_MONO, 25), fill=(255, 255, 255, int(255 * fa)), anchor="mm")
        rows = [
            ("FAMILY",  "4.3h → 1.0h", "EXITS IN YOUR 20s",   GROUPS[0]["color"]),
            ("FRIENDS", "2.0h → 0.5h", "30 MINS/DAY AFTER 35", GROUPS[1]["color"]),
            ("WORK",    "3.3h → 0.1h", "EXITS AT STATION 65",  GROUPS[2]["color"]),
            ("PARTNER", "0.0h → 4.5h", "RIDES TO THE END",     GROUPS[4]["color"]),
            ("ALONE",   "3.7h → 8.0h", "SOLITUDE ≠ LONELINESS", GROUPS[5]["color"]),
        ]
        for i_r, (nm, rng_s, tag, rc) in enumerate(rows):
            ry = ct + 106 + i_r * 64
            draw.ellipse([cl + 26, ry - 10, cl + 46, ry + 10], fill=(*rc, int(255 * fa)))
            draw.text((cl + 64, ry), nm, font=get_font(FONT_BOLD, 26), fill=(*TEXT_WHITE, int(255 * fa)), anchor="lm")
            draw.text((cl + 230, ry), rng_s, font=get_font(FONT_MONO, 24), fill=(215, 222, 245, int(255 * fa)), anchor="lm")
            draw.text((cr - 26, ry), tag, font=get_font(FONT_BOLD, 23), fill=(*rc, int(255 * fa)), anchor="rm")

    # --- 7. LIVE AUTO-SORTING BAR-CHART RACE LEADERBOARD (y = 1362..1830) ---
    lb_top = 1366
    row_h = 76
    lb_l, lb_r = 42, WIDTH - 42

    for g in range(6):
        slot = float(st["rank_pos"][g])
        ry = int(lb_top + slot * row_h)
        c = GROUPS[g]["color"]
        h_val = hrs[g]
        mins = int(round(h_val * 60))
        rk = st["order"].index(g) + 1

        draw.rounded_rectangle([lb_l, ry, lb_r, ry + 64], radius=15,
                               fill=(16, 19, 38, 238),
                               outline=(*c, 165 if rk <= 2 else 85), width=2)
        draw.text((lb_l + 34, ry + 32), f"#{rk}", font=get_font(FONT_MONO, 26), fill=c, anchor="mm")
        draw.text((lb_l + 76, ry + 32), GROUPS[g]["name"], font=get_font(FONT_BOLD, 25), fill=TEXT_WHITE, anchor="lm")

        # Racing horizontal bar
        b0 = lb_l + 245
        b_max = 470
        bw = max(8, int((h_val / 8.2) * b_max))
        draw.rounded_rectangle([b0, ry + 19, b0 + b_max, ry + 45], radius=9, fill=(26, 30, 56))
        draw.rounded_rectangle([b0, ry + 19, b0 + bw, ry + 45], radius=9, fill=(*c, 235))

        draw.text((lb_r - 135, ry + 32), f"{h_val:4.1f}h", font=get_font(FONT_MONO, 28), fill=TEXT_WHITE, anchor="rm")
        draw.text((lb_r - 20, ry + 32), f"{mins:3d}m", font=get_font(FONT_MONO, 22), fill=TEXT_MUTED, anchor="rm")

    draw.text((WIDTH // 2, 1874), "SOURCE: OUR WORLD IN DATA (2026) · U.S. BUREAU OF LABOR STATISTICS (ATUS)",
              font=get_font(FONT_MONO, 19), fill=(126, 132, 168), anchor="mm")

    return img


# ---------------------------------------------------------------------------
# Studio Audio Mixer: Voiceover + Auto-Ducked "Train-Pulse" Synth Groove + Bells
# ---------------------------------------------------------------------------
def build_audio(total_dur: float,
                clips: list[dict],
                board_sfx: list[tuple[float, int]],
                depart_sfx: list[tuple[float, int]],
                bell_sfx: list[tuple[float, str]]) -> np.ndarray:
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
            d0 = max(0, i0 - int(0.12 * SAMPLE_RATE))
            d1 = min(n, i0 + ln + int(0.14 * SAMPLE_RATE))
            duck_mask[d0:d1] = 1.0

    win = int(0.09 * SAMPLE_RATE)
    smooth_duck = np.convolve(duck_mask, np.ones(win, dtype=np.float64) / win, mode="same")
    music_gain = 0.28 - 0.16 * np.clip(smooth_duck, 0.0, 1.0)
    sfx_gain = 0.44 - 0.16 * np.clip(smooth_duck, 0.0, 1.0)

    # Propulsive 118 BPM "Midnight Express" chugging synth-arpeggio groove!
    bg_l = np.zeros(n, dtype=np.float64)
    bg_r = np.zeros(n, dtype=np.float64)
    bpm = 118.0
    step_sec = (60.0 / bpm) / 4.0  # 16th-note rail pulse!
    bass_pat = [
        87.31, 87.31, 130.81, 87.31,  98.00, 98.00, 146.83, 98.00,
        110.00, 110.00, 164.81, 110.00, 82.41, 82.41, 123.47, 98.00,
    ]
    rng_sh = np.random.default_rng(88)
    total_steps = int(total_dur / step_sec) + 1
    for s in range(total_steps):
        ts = s * step_sec
        if ts >= total_dur - 0.2:
            break
        i0 = int(ts * SAMPLE_RATE)
        # Soft kick on beats
        if s % 4 == 0:
            kl = min(int(0.12 * SAMPLE_RATE), n - i0)
            if kl > 0:
                kt = np.arange(kl) / SAMPLE_RATE
                fq = 108.0 * np.exp(-kt * 26.0) + 45.0
                kick = np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * np.exp(-kt * 19.0) * 0.24
                bg_l[i0:i0 + kl] += kick
                bg_r[i0:i0 + kl] += kick
        # Subtle brushed train-rail 16th-note shaker
        sl = min(int(0.035 * SAMPLE_RATE), n - i0)
        if sl > 0:
            st_t = np.arange(sl) / SAMPLE_RATE
            ns = np.diff(rng_sh.standard_normal(sl), prepend=0.0)
            acc = 0.032 if (s % 4 == 2) else 0.015
            shk = ns * np.exp(-st_t * 90.0) * acc
            bg_l[i0:i0 + sl] += shk * 0.9
            bg_r[i0:i0 + sl] += shk * 1.1
        # Warm rolling bass pulse
        f0 = bass_pat[s % len(bass_pat)]
        bl = min(int(step_sec * 0.92 * SAMPLE_RATE), n - i0)
        if bl > 0:
            bt = np.arange(bl) / SAMPLE_RATE
            env = np.exp(-bt * 13.0) * (1.0 - np.exp(-bt * 190.0))
            sig = (np.sin(2 * math.pi * f0 * bt) * 0.8 + np.sin(2 * math.pi * 2 * f0 * bt) * 0.16) * env * 0.18
            bg_l[i0:i0 + bl] += sig
            bg_r[i0:i0 + bl] += sig

    # Tactile SFX: Left-panned boarding chimes, Right-panned soft goodbye sighs, & Station bells!
    sfx_l = np.zeros(n, dtype=np.float64)
    sfx_r = np.zeros(n, dtype=np.float64)
    grp_notes = [523.25, 659.25, 587.33, 783.99, 880.00]
    last_b = -1.0
    for bt_s, g in board_sfx:
        if bt_s - last_b < 0.12:
            continue
        last_b = bt_s
        i0 = int(bt_s * SAMPLE_RATE)
        if i0 >= n - 100:
            continue
        pl = min(int(0.14 * SAMPLE_RATE), n - i0)
        pt = np.arange(pl) / SAMPLE_RATE
        fq = grp_notes[g] * (0.85 + 0.18 * (1.0 - np.exp(-pt * 45.0)))
        pop = np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * np.exp(-pt * 22.0) * 0.16
        sfx_l[i0:i0 + pl] += pop * 0.85   # Left platform = boarding!
        sfx_r[i0:i0 + pl] += pop * 0.30

    last_d = -1.0
    for dt_s, g in depart_sfx:
        if dt_s - last_d < 0.14:
            continue
        last_d = dt_s
        i0 = int(dt_s * SAMPLE_RATE)
        if i0 >= n - 100:
            continue
        pl = min(int(0.20 * SAMPLE_RATE), n - i0)
        pt = np.arange(pl) / SAMPLE_RATE
        fq = grp_notes[g] * np.exp(-pt * 1.4)
        sigh = np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * np.exp(-pt * 14.0) * 0.14
        sfx_l[i0:i0 + pl] += sigh * 0.30
        sfx_r[i0:i0 + pl] += sigh * 0.85  # Right platform = departing!

    for st_t, side in bell_sfx:
        notes = [659.25, 987.77] if side == "L" else [783.99, 659.25]
        for k, fq in enumerate(notes):
            i0 = int((st_t + k * 0.08) * SAMPLE_RATE)
            if i0 >= n - 100:
                continue
            cl = min(int(0.45 * SAMPLE_RATE), n - i0)
            ct = np.arange(cl) / SAMPLE_RATE
            ch = np.sin(2 * math.pi * fq * ct) * np.exp(-ct * 6.5) * (1.0 - np.exp(-ct * 240.0)) * 0.18
            sfx_l[i0:i0 + cl] += ch * (0.75 if side == "L" else 0.45)
            sfx_r[i0:i0 + cl] += ch * (0.45 if side == "L" else 0.75)

    fade_in = np.minimum(1.0, t / 0.15)
    fade_out = np.minimum(1.0, np.maximum(0.0, (total_dur - t) / 0.50))
    env_m = fade_in * fade_out

    mix_l = (voice_l + bg_l * music_gain + sfx_l * sfx_gain) * env_m
    mix_r = (voice_r + bg_r * music_gain + sfx_r * sfx_gain) * env_m
    stereo = np.vstack([np.tanh(mix_l * 1.05) * 0.92,
                        np.tanh(mix_r * 1.05) * 0.92]).astype(np.float32)
    return stereo


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("[exp7] Generating synced neural narration (edge-tts)...")
    clips, total_dur, anchors = prepare_narration()
    for cl in clips:
        print(f"  Beat {cl['idx']}: {cl['start']:5.2f}s -> {cl['end']:5.2f}s ({cl['dur']:.2f}s)")
    print(f"[exp7] Total narrated video length: {total_dur:.2f}s")

    print("[exp7] Simulating The Life Express Train + Boarding/Departing Platforms (Age 15 -> 80)...")
    frames_state, stations, board_sfx, depart_sfx, bell_sfx = run_simulation(total_dur, anchors)
    print(f"[exp7] Done: {len(board_sfx)} boardings, {len(depart_sfx)} departures, {len(bell_sfx)} stations")

    print("[exp7] Mixing voiceover + auto-ducked Midnight Express groove + stereo platform SFX...")
    audio = build_audio(total_dur, clips, board_sfx, depart_sfx, bell_sfx)
    base_bg = build_base_bg()

    container = av.open(str(OUT_VIDEO), mode="w", options={"movflags": "faststart"})
    vstream = container.add_stream("libx264", rate=FPS)
    vstream.width = WIDTH
    vstream.height = HEIGHT
    vstream.pix_fmt = "yuv420p"
    vstream.options = {"crf": "20", "preset": "medium"}

    astream = container.add_stream("aac", rate=SAMPLE_RATE)
    astream.layout = "stereo"
    astream.bit_rate = 192000

    finale_start = clips[-1]["start"]
    captions = build_caption_chunks(clips)
    total_frames = len(frames_state)
    qa_frames = {
        int((clips[1]["start"] + 3.2) * FPS): OUT_DIR / "exp_train_1_22.png",
        int((clips[2]["start"] + 3.5) * FPS): OUT_DIR / "exp_train_2_38.png",
        int((clips[3]["start"] + 5.2) * FPS): OUT_DIR / "exp_train_3_65.png",
        total_frames - 45: OUT_DIR / "exp_train_4_80.png",
    }

    print(f"[exp7] Rendering {total_frames} frames -> {OUT_VIDEO.name} ...")
    for f, st in enumerate(frames_state):
        img = render_frame(base_bg, st, stations, finale_start, captions=captions)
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
    print(f"[exp7] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
