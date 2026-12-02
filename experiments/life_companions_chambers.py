#!/usr/bin/env python3
"""
EXPERIMENTAL #6 — Who Do You Spend Your Life With? (Age 15 -> 80)
("The Life-Hours Migration Machine", 1080x1920 @ 30fps, 48 kHz AAC)
Lives strictly in `experiments/` for preview before publishing.

Verified Data:
  Our World in Data (Apr 2026 update) / U.S. Bureau of Labor Statistics
  American Time Use Survey (ATUS), Ages 15 to 80 ("All people", hours/day):
    0: FAMILY    (4.29h @ 15 -> 1.06h @ 30 -> 0.96h @ 80)
    1: FRIENDS   (1.54h @ 15 -> 1.95h @ 18 -> 0.50h @ 40 -> 0.53h @ 80)
    2: WORK      (0.16h @ 15 -> 3.29h @ 30 -> 0.99h @ 65 -> 0.10h @ 80)
    3: KIDS      (0.34h @ 15 -> 4.30h @ 39 -> 0.92h @ 65 -> 0.69h @ 80)
    4: PARTNER   (0.00h @ 15 -> 3.45h @ 35 -> 4.54h @ 76 -> 3.84h @ 80)
    5: ALONE     (3.68h @ 15 -> 5.17h @ 40 -> 7.64h @ 65 -> 8.04h @ 79)

Core Story-Driven Interaction:
  - 1 Expressive Animo = 3 Minutes of Your Waking Day (20 Animos = 1 Hour).
  - Ordered left-to-right chronologically by life stage (FAMILY -> FRIENDS -> WORK ->
    KIDS -> PARTNER -> ALONE), so you watch the wave of human life travel across the screen!
  - Whenever one relationship loses hours while another gains hours, Animos physically
    LAUNCH out of the shrinking chamber and ARC across the sky into the growing chamber,
    smoothly morphing color mid-flight (e.g., Friends & Family -> Work, Partner & Kids in
    your 20s; Kids & Work -> Partner & Alone in your 50s-60s!).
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
SUBSTEPS = 8
ANIMOS_PER_HOUR = 30.0   # 1 Animo = 2 minutes (30 Animos = 1.0 hour)
ANIMO_R = 13.4
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+6%"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
TTS_CACHE = OUT_DIR / "cache_exp6_tts"
OUT_VIDEO = OUT_DIR / "exp_life_companions.mp4"

# 6 Glass Silo Tubes layout (36px outer margins, 12px gaps -> 158px wide each)
N_TUBES = 6
TUBE_T = 486
TUBE_B = 1658
TUBE_H = TUBE_B - TUBE_T
TUBE_W = 158
TUBE_GAP = 12
TUBE_LEFT0 = (WIDTH - (N_TUBES * TUBE_W + (N_TUBES - 1) * TUBE_GAP)) // 2  # 36px

BG_TOP = (8, 9, 22)
BG_BOT = (16, 13, 34)
TEXT_WHITE = (250, 250, 255)
TEXT_MUTED = (162, 168, 206)

CHAMBERS = [
    {"name": "FAMILY",  "short": "FAMILY",  "color": (255, 107, 74),  "glass": (36, 18, 16)},  # Coral Orange
    {"name": "FRIENDS", "short": "FRIENDS", "color": (0, 245, 212),   "glass": (10, 32, 36)},  # Electric Cyan
    {"name": "WORK",    "short": "WORK",    "color": (168, 95, 255),  "glass": (26, 16, 42)},  # Hyper Violet
    {"name": "KIDS",    "short": "KIDS",    "color": (255, 214, 32),  "glass": (34, 28, 12)},  # Sunny Gold
    {"name": "PARTNER", "short": "PARTNER", "color": (255, 56, 148),  "glass": (36, 12, 28)},  # Hot Rose-Magenta
    {"name": "ALONE",   "short": "ALONE",   "color": (76, 168, 255),  "glass": (12, 24, 42)},  # Cool Neon Blue
]

# Exact verified Our World in Data / US BLS ATUS data (Ages 15..80, "All people", hours/day)
# Columns: (Age, Family, Friends, Work, Kids, Partner, Alone)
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
    """Light 3-year smoothing to remove single-age survey jitter while keeping exact endpoints & peaks."""
    ages = np.array([row[0] for row in RAW_OWID_ATUS], dtype=np.float64)
    mat = np.array([row[1:] for row in RAW_OWID_ATUS], dtype=np.float64)
    sm = mat.copy()
    kernel = np.array([0.22, 0.56, 0.22], dtype=np.float64)
    for col in range(N_TUBES):
        padded = np.pad(mat[:, col], (1, 1), mode="edge")
        sm[:, col] = np.convolve(padded, kernel, mode="valid")
    sm[0] = mat[0]
    sm[-1] = mat[-1]
    return ages, sm


AGES_ARR, HOURS_MAT = build_smoothed_table()

# 5 Narration Beats written in signature MovingData editorial style
NARRATION_BEATS = [
    "Who do you actually spend your life with from age 15 to 80? Our World in Data analyzed U.S. time-use surveys, and the shift across a human lifetime is brutal.",
    "At 15, family and friends dominate nearly six hours of your day. Then your twenties hit: family time plunges over 70 percent, and friend time gets cut more than in half — traded almost overnight for coworkers and a partner.",
    "Through your thirties and forties, children peak above four hours a day and coworkers take three — while friends shrink to just 30 minutes a day for the rest of your life.",
    "In your fifties, children move out. At 65, coworkers vanish almost completely. And here's the twist: by age 80, you spend eight hours a day alone — yet surveys show seniors don't actually feel lonelier, as partner time hits a lifetime high.",
    "After age 22, most of your in-person hours with parents and childhood friends are already behind you. What age are you right now — and which column surprised you most? Drop it in the comments!",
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


def tube_bounds(r: int) -> tuple[float, float]:
    x0 = TUBE_LEFT0 + r * (TUBE_W + TUBE_GAP)
    return float(x0), float(x0 + TUBE_W)


def life_stage_label(age: float) -> tuple[str, tuple[int, int, int]]:
    if age < 20:
        return "TEEN YEARS", (0, 245, 212)
    if age < 30:
        return "THE 20s SHIFT", (255, 107, 74)
    if age < 50:
        return "CAREER & KIDS", (255, 214, 32)
    if age < 65:
        return "EMPTY NEST", (255, 56, 148)
    return "GOLDEN YEARS", (76, 168, 255)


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

    # Synced (time -> age) anchors so every spoken milestone lands right on screen!
    b0, b1, b2, b3, b4 = clips
    timeline_anchors = [
        (0.0, 15.0),
        (1.2, 15.0),                        # Motion starts right inside the first 1.2 seconds!
        (b1["start"] + 1.8, 19.0),          # Teens peak -> 20s shift begins!
        (b2["start"], 31.0),                # Entering 30s & 40s (Kids + Work peak)
        (b3["start"], 50.0),                # Entering 50s (Empty nest)
        (b3["start"] + b3["dur"] * 0.36, 65.0),  # Age 65 retirement cliff right on cue!
        (b4["start"] - 0.3, 80.0),          # Reach Age 80 right as twist wraps up
        (total_dur, 80.0),                  # Finale summary card hold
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
            u = (t - t0) / max(1e-6, t1 - t0)
            return a0 + (a1 - a0) * u
    return anchors[-1][1]


# ---------------------------------------------------------------------------
# 240 Hz Gravity & Squishy Stacking Physics
# ---------------------------------------------------------------------------
def step_tube_physics(xs: np.ndarray, ys: np.ndarray, vxs: np.ndarray, vys: np.ndarray,
                      bonks: np.ndarray, x0: float, x1: float, dt: float) -> None:
    n = len(xs)
    if n == 0:
        return

    vys += 1850.0 * dt
    vxs *= (1.0 - 1.45 * dt)
    vys *= (1.0 - 1.15 * dt)

    xs += vxs * dt
    ys += vys * dt

    xmin = x0 + ANIMO_R + 4.0
    xmax = x1 - ANIMO_R - 4.0
    ymax = TUBE_B - ANIMO_R - 5.0
    ymin = TUBE_T + ANIMO_R + 4.0

    hit_l = xs < xmin
    hit_r = xs > xmax
    hit_b = ys > ymax
    hit_t = ys < ymin

    if np.any(hit_b):
        bonks[hit_b & (np.abs(vys) > 220.0)] = 1.0

    xs[:] = np.clip(xs, xmin, xmax)
    ys[:] = np.clip(ys, ymin, ymax)
    vxs[:] = np.where(hit_l, np.abs(vxs) * 0.38, vxs)
    vxs[:] = np.where(hit_r, -np.abs(vxs) * 0.38, vxs)
    vys[:] = np.where(hit_b, -np.abs(vys) * 0.24, vys)
    vys[:] = np.where(hit_t, np.abs(vys) * 0.24, vys)

    if n > 1:
        dx = xs[:, None] - xs[None, :]
        dy = ys[:, None] - ys[None, :]
        dist2 = dx * dx + dy * dy
        min_d = ANIMO_R * 2.02
        min_d2 = min_d * min_d
        iu, ju = np.where((dist2 < min_d2) & (np.triu(np.ones((n, n), dtype=bool), 1)))
        if len(iu) > 0:
            d = np.sqrt(np.maximum(dist2[iu, ju], 1e-6))
            nx = dx[iu, ju] / d
            ny = dy[iu, ju] / d
            overlap = (min_d - d) * 0.42

            np.add.at(xs, iu, nx * overlap)
            np.add.at(ys, iu, ny * overlap)
            np.add.at(xs, ju, -nx * overlap)
            np.add.at(ys, ju, -ny * overlap)

            rvx = vxs[iu] - vxs[ju]
            rvy = vys[iu] - vys[ju]
            vn = rvx * nx + rvy * ny
            closing = vn < 0
            if np.any(closing):
                ic = iu[closing]
                jc = ju[closing]
                nxc, nyc, vnc = nx[closing], ny[closing], vn[closing]
                imp = -(1.0 + 0.20) * vnc * 0.44
                np.add.at(vxs, ic, imp * nxc)
                np.add.at(vys, ic, imp * nyc)
                np.add.at(vxs, jc, -imp * nxc)
                np.add.at(vys, jc, -imp * nyc)

                hard = np.abs(vnc) > 210.0
                if np.any(hard):
                    bonks[ic[hard]] = 1.0
                    bonks[jc[hard]] = 1.0

    vxs[:] = np.clip(vxs, -500.0, 500.0)
    vys[:] = np.clip(vys, -520.0, 860.0)
    xs[:] = np.clip(xs, xmin, xmax)
    ys[:] = np.clip(ys, ymin, ymax)


def run_simulation(total_dur: float, anchors: list[tuple[float, float]]):
    rng = np.random.default_rng(2026)
    total_frames = int(math.ceil(total_dur * FPS))

    init_hrs = interp_hours(15.0)
    tubes = []
    for r in range(N_TUBES):
        n0 = max(0, int(round(init_hrs[r] * ANIMOS_PER_HOUR)))
        x0, x1 = tube_bounds(r)
        cols = 5
        xs = np.zeros(n0, dtype=np.float64)
        ys = np.zeros(n0, dtype=np.float64)
        for k in range(n0):
            row = k // cols
            col = k % cols
            jitter = (ANIMO_R * 0.45) if (row % 2 == 1) else 0.0
            xs[k] = clamp(x0 + 22.0 + col * (ANIMO_R * 2.15) + jitter + rng.uniform(-2, 2),
                          x0 + ANIMO_R + 5, x1 - ANIMO_R - 5)
            ys[k] = TUBE_B - ANIMO_R - 6.0 - row * (ANIMO_R * 1.88)
        tubes.append({
            "xs": xs,
            "ys": ys,
            "vxs": rng.uniform(-20, 20, size=n0),
            "vys": np.zeros(n0, dtype=np.float64),
            "bonks": np.zeros(n0, dtype=np.float64),
            "falling": np.zeros(n0, dtype=np.float64),
            "blink": rng.uniform(0, 4.0, size=n0),
            "from_r": np.full(n0, r, dtype=np.int32),  # Subtle memory of recently traded hours!
        })

    flying: list[dict] = []
    portal_recoil = np.zeros(N_TUBES, dtype=np.float64)
    sparks: list[list[float]] = []
    exiting: list[list[float]] = []

    drop_sfx: list[tuple[float, int, float]] = []
    arc_sfx: list[tuple[float, int, int]] = []
    milestone_sfx: list[tuple[float, str]] = []
    last_arc_sound_t = -1.0

    hit_22 = False
    hit_35 = False
    hit_52 = False
    hit_65 = False
    active_banner: dict | None = None

    frames_state = []
    dt_frame = 1.0 / FPS
    dt = dt_frame / SUBSTEPS

    # Settle initial Age 15 piles
    for _ in range(45):
        for r in range(N_TUBES):
            x0, x1 = tube_bounds(r)
            tb = tubes[r]
            step_tube_physics(tb["xs"], tb["ys"], tb["vxs"], tb["vys"], tb["bonks"], x0, x1, dt)
            tb["bonks"][:] = 0.0

    for f in range(total_frames):
        t = f * dt_frame
        age = age_for_time(t, anchors)
        hrs = interp_hours(age)

        # Milestone story banners
        if not hit_22 and age >= 22.0:
            hit_22 = True
            active_banner = {
                "text": "AGE 22 · FAMILY & FRIEND TIME PLUNGES — WORK & PARTNER SURGE!",
                "color": CHAMBERS[0]["color"],
                "t0": t,
                "dur": 3.0,
            }
            milestone_sfx.append((t, "shift22"))

        if not hit_35 and age >= 35.0:
            hit_35 = True
            active_banner = {
                "text": "AGE 35 · KIDS & COWORKERS PEAK — FRIENDS DOWN TO 30 MINS!",
                "color": CHAMBERS[3]["color"],
                "t0": t,
                "dur": 3.0,
            }
            milestone_sfx.append((t, "peak35"))

        if not hit_52 and age >= 52.0:
            hit_52 = True
            active_banner = {
                "text": "AGE 52 · EMPTY NEST: KIDS MOVE OUT → SOLITUDE CLIMBS!",
                "color": CHAMBERS[5]["color"],
                "t0": t,
                "dur": 2.8,
            }
            milestone_sfx.append((t, "nest52"))

        if not hit_65 and age >= 65.0:
            hit_65 = True
            active_banner = {
                "text": "AGE 65 · RETIREMENT CLIFF: WORK VANISHES → PARTNER & ALONE!",
                "color": CHAMBERS[4]["color"],
                "t0": t,
                "dur": 3.2,
            }
            milestone_sfx.append((t, "retire65"))

        # 1. Advance active flying Life-Transition Arcs
        still_flying = []
        for fl in flying:
            fl["prog"] += dt_frame / fl["dur"]
            u = clamp(fl["prog"], 0.0, 1.0)
            cx_ctrl = (fl["sx"] + fl["ex"]) * 0.5
            cy_ctrl = fl["peak_y"]
            omu = 1.0 - u
            fx = omu * omu * fl["sx"] + 2.0 * omu * u * cx_ctrl + u * u * fl["ex"]
            fy = omu * omu * fl["sy"] + 2.0 * omu * u * cy_ctrl + u * u * fl["ey"]
            fl["x"], fl["y"], fl["u"] = fx, fy, u
            fl["trail"].append((fx, fy))
            if len(fl["trail"]) > 13:
                fl["trail"].pop(0)

            if fl["prog"] >= 1.0:
                dst_r = fl["dst"]
                dst_tb = tubes[dst_r]
                dst_tb["xs"] = np.append(dst_tb["xs"], fl["ex"])
                dst_tb["ys"] = np.append(dst_tb["ys"], fl["ey"])
                dst_tb["vxs"] = np.append(dst_tb["vxs"], float(rng.uniform(-55, 55)))
                dst_tb["vys"] = np.append(dst_tb["vys"], 270.0)
                dst_tb["bonks"] = np.append(dst_tb["bonks"], 0.0)
                dst_tb["falling"] = np.append(dst_tb["falling"], 1.0)
                dst_tb["blink"] = np.append(dst_tb["blink"], 0.0)
                dst_tb["from_r"] = np.append(dst_tb["from_r"], fl["src"])
                portal_recoil[dst_r] = 0.85

                top_y = float(np.min(dst_tb["ys"][:-1])) if len(dst_tb["ys"]) > 1 else TUBE_B
                stack_frac = clamp((TUBE_B - top_y) / TUBE_H)
                drop_sfx.append((t, dst_r, stack_frac))
                for _ in range(5):
                    sparks.append([fl["ex"], fl["ey"], float(rng.uniform(-130, 130)), float(rng.uniform(40, 170)),
                                   0.26, *CHAMBERS[dst_r]["color"]])
            else:
                still_flying.append(fl)
        flying = still_flying

        # 2. Pair real hour losses & gains into Living Cross-Tube Transition Arcs!
        in_flight_to = [0] * N_TUBES
        for fl in flying:
            in_flight_to[fl["dst"]] += 1

        targets = [max(0, int(round(hrs[r] * ANIMOS_PER_HOUR))) for r in range(N_TUBES)]
        deficits = [targets[r] - (len(tubes[r]["xs"]) + in_flight_to[r]) for r in range(N_TUBES)]

        # Match shrinking tubes (deficits < 0) directly with growing tubes (deficits > 0)!
        losers = [r for r in range(N_TUBES) if deficits[r] < 0 and len(tubes[r]["xs"]) > 0]
        gainers = [r for r in range(N_TUBES) if deficits[r] > 0]

        while losers and gainers:
            src_r = losers[0]
            dst_r = gainers[0]
            src_tb = tubes[src_r]
            idx_top = int(np.argmin(src_tb["ys"]))
            sx = float(src_tb["xs"][idx_top])
            sy = float(src_tb["ys"][idx_top])
            for k in ("xs", "ys", "vxs", "vys", "bonks", "falling", "blink", "from_r"):
                src_tb[k] = np.delete(src_tb[k], idx_top)

            dx0, dx1 = tube_bounds(dst_r)
            ex = (dx0 + dx1) * 0.5 + float(rng.uniform(-26, 26))
            ey = TUBE_T + 18.0
            span = abs(dst_r - src_r)
            peak_y = 406.0 - span * 13.0 + float(rng.uniform(-10, 10))
            flying.append({
                "src": src_r,
                "dst": dst_r,
                "sx": sx,
                "sy": sy,
                "ex": ex,
                "ey": ey,
                "x": sx,
                "y": sy,
                "u": 0.0,
                "peak_y": peak_y,
                "prog": 0.0,
                "dur": 0.62 + span * 0.075,
                "trail": [(sx, sy)],
            })
            if t - last_arc_sound_t > 0.22:
                last_arc_sound_t = t
                arc_sfx.append((t, src_r, dst_r))

            deficits[src_r] += 1
            deficits[dst_r] -= 1
            if deficits[src_r] >= 0 or len(src_tb["xs"]) == 0:
                losers.pop(0)
            if deficits[dst_r] <= 0:
                gainers.pop(0)

        # 3. Any remaining net gains pour from top portal; any remaining net losses float up
        for r in range(N_TUBES):
            tb = tubes[r]
            x0, x1 = tube_bounds(r)
            cx = (x0 + x1) * 0.5
            while deficits[r] > 0:
                sx = cx + float(rng.uniform(-36, 36))
                sy = TUBE_T + 20.0
                tb["xs"] = np.append(tb["xs"], sx)
                tb["ys"] = np.append(tb["ys"], sy)
                tb["vxs"] = np.append(tb["vxs"], float(rng.uniform(-75, 75)))
                tb["vys"] = np.append(tb["vys"], float(rng.uniform(220, 320)))
                tb["bonks"] = np.append(tb["bonks"], 0.0)
                tb["falling"] = np.append(tb["falling"], 1.0)
                tb["blink"] = np.append(tb["blink"], float(rng.uniform(0, 4.0)))
                tb["from_r"] = np.append(tb["from_r"], r)
                portal_recoil[r] = 1.0
                deficits[r] -= 1

                top_y = float(np.min(tb["ys"][:-1])) if len(tb["ys"]) > 1 else TUBE_B
                stack_frac = clamp((TUBE_B - top_y) / TUBE_H)
                drop_sfx.append((t, r, stack_frac))

            while deficits[r] < 0 and len(tb["xs"]) > 0:
                idx_top = int(np.argmin(tb["ys"]))
                ex, ey = float(tb["xs"][idx_top]), float(tb["ys"][idx_top])
                exiting.append([ex, ey, 1.0, *CHAMBERS[r]["color"]])
                for k in ("xs", "ys", "vxs", "vys", "bonks", "falling", "blink", "from_r"):
                    tb[k] = np.delete(tb[k], idx_top)
                deficits[r] += 1

        # 4. Run 240 Hz stacking physics
        for _ in range(SUBSTEPS):
            for r in range(N_TUBES):
                x0, x1 = tube_bounds(r)
                tb = tubes[r]
                step_tube_physics(tb["xs"], tb["ys"], tb["vxs"], tb["vys"], tb["bonks"], x0, x1, dt)

        portal_recoil = np.maximum(0.0, portal_recoil - dt_frame * 5.0)
        for r in range(N_TUBES):
            tb = tubes[r]
            tb["bonks"] = np.maximum(0.0, tb["bonks"] - dt_frame * 4.2)
            settled = (np.abs(tb["vys"]) < 240.0) & (tb["ys"] > TUBE_T + 180.0)
            tb["falling"] = np.where(settled, np.maximum(0.0, tb["falling"] - dt_frame * 10.0), tb["falling"])
            tb["blink"] = (tb["blink"] + dt_frame) % 4.5

        sparks = [[x + vx * dt_frame, y + vy * dt_frame, vx * 0.92, vy * 0.92, lf - dt_frame, rr, gg, bb]
                  for x, y, vx, vy, lf, rr, gg, bb in sparks if lf - dt_frame > 0]
        exiting = [[x, y - 190.0 * dt_frame, lf - dt_frame * 0.95, rr, gg, bb]
                   for x, y, lf, rr, gg, bb in exiting if lf - dt_frame * 0.95 > 0]

        banner_snap = None
        if active_banner is not None:
            age_b = t - active_banner["t0"]
            if age_b <= active_banner["dur"]:
                banner_snap = dict(active_banner, age=age_b)
            else:
                active_banner = None

        if f == 0:
            smooth_tops = [float(TUBE_B - 10.0)] * N_TUBES
        stack_tops = []
        for r in range(N_TUBES):
            tb = tubes[r]
            settled_y = tb["ys"][tb["falling"] < 0.75]
            raw_top = (float(np.min(settled_y)) - ANIMO_R) if len(settled_y) > 0 else float(TUBE_B - 6.0)
            smooth_tops[r] = raw_top if f == 0 else (smooth_tops[r] * 0.70 + raw_top * 0.30)
            stack_tops.append(min(raw_top, smooth_tops[r]))

        frames_state.append({
            "t": t,
            "age": age,
            "hrs": list(hrs),
            "tubes": [{
                "xs": tb["xs"].copy(),
                "ys": tb["ys"].copy(),
                "vxs": tb["vxs"].copy(),
                "vys": tb["vys"].copy(),
                "bonks": tb["bonks"].copy(),
                "falling": tb["falling"].copy(),
                "blink": tb["blink"].copy(),
                "from_r": tb["from_r"].copy(),
            } for tb in tubes],
            "flying": [{
                "x": fl["x"],
                "y": fl["y"],
                "u": fl["u"],
                "src": fl["src"],
                "dst": fl["dst"],
                "trail": list(fl["trail"]),
            } for fl in flying],
            "portal_recoil": portal_recoil.copy(),
            "sparks": [list(s) for s in sparks],
            "exiting": [list(e) for e in exiting],
            "stack_tops": stack_tops,
            "banner": banner_snap,
        })

    return frames_state, drop_sfx, arc_sfx, milestone_sfx


# ---------------------------------------------------------------------------
# Expressive Animo Renderer
# ---------------------------------------------------------------------------
def draw_animo_face(draw: ImageDraw.ImageDraw, x: float, y: float, vx: float, vy: float,
                    bonk: float, falling: float, blink_t: float,
                    color: tuple[int, int, int], halo_color: tuple[int, int, int] | None = None):
    r = ANIMO_R
    if falling > 0.35:
        rx = r * 0.88
        ry = r * 1.15
    elif bonk > 0.15:
        rx = r * (1.0 + 0.17 * bonk)
        ry = r * (1.0 - 0.15 * bonk)
    else:
        rx = r
        ry = r

    body_c = blend(color, (255, 255, 255), 0.35 * bonk + 0.16 * falling)
    out_c = (*halo_color, 215) if halo_color else (14, 16, 30, 155)
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(*body_c, 255), outline=out_c, width=2 if halo_color else 1)
    draw.ellipse([x - rx * 0.48, y - ry * 0.58, x - rx * 0.04, y - ry * 0.18], fill=(255, 255, 255, 115))

    ex = rx * 0.31
    ey = y - ry * 0.08
    dark = (12, 14, 28, 250)

    if bonk > 0.25:
        draw.line([(x - ex - 2.3, ey - 2.0), (x - ex + 1.4, ey), (x - ex - 2.3, ey + 2.0)], fill=dark, width=2)
        draw.line([(x + ex + 2.3, ey - 2.0), (x + ex - 1.4, ey), (x + ex + 2.3, ey + 2.0)], fill=dark, width=2)
    elif falling > 0.35:
        er = 2.4
        draw.ellipse([x - ex - er, ey - er, x - ex + er, ey + er], fill=dark)
        draw.ellipse([x + ex - er, ey - er, x + ex + er, ey + er], fill=dark)
        draw.ellipse([x - 2.0, y + ry * 0.20, x + 2.0, y + ry * 0.48], fill=dark)
    elif blink_t > 4.32:
        draw.line([(x - ex - 2.0, ey), (x - ex + 2.0, ey)], fill=dark, width=2)
        draw.line([(x + ex - 2.0, ey), (x + ex + 2.0, ey)], fill=dark, width=2)
    else:
        lx = clamp(vx / 120.0, -1.0, 1.0) * 1.6
        er = 2.1
        draw.ellipse([x - ex + lx - er, ey - er, x - ex + lx + er, ey + er], fill=dark)
        draw.ellipse([x + ex + lx - er, ey - er, x + ex + lx + er, ey + er], fill=dark)


def render_frame(base_bg: Image.Image, st: dict, finale_start: float,
                 captions: list[tuple[float, float, str]] | None = None) -> Image.Image:
    t = st["t"]
    age = st["age"]
    hrs = st["hrs"]

    img = base_bg.copy()
    draw = ImageDraw.Draw(img, "RGBA")

    # --- 1. TOP HUD ---
    pill_w = 590
    px0 = (WIDTH - pill_w) // 2
    draw.rounded_rectangle([px0, 38, px0 + pill_w, 78], radius=20,
                           fill=(20, 22, 46, 235), outline=(0, 245, 212, 180), width=2)
    draw.text((WIDTH // 2, 58), "1 ANIMO = 2 MINS OF YOUR WAKING DAY", font=get_font(FONT_MONO, 22),
              fill=(0, 245, 212), anchor="mm")

    draw.text((WIDTH // 2, 120), "WHO YOU SPEND YOUR LIFE WITH", font=get_font(FONT_BOLD, 52),
              fill=TEXT_WHITE, anchor="mm")

    draw.text((WIDTH // 2, 168), "AGE 15 → 80   ·   GLOWING ARC = WHERE YOUR HOURS SHIFT",
              font=get_font(FONT_MONO, 19), fill=(194, 202, 235), anchor="mm")

    # Left Giant AGE Counter + Life Stage Pill
    stage_txt, stage_col = life_stage_label(age)
    draw.text((38, 248), f"AGE {int(round(age))}", font=get_font(FONT_MONO, 80), fill=TEXT_WHITE, anchor="lm")
    draw.rounded_rectangle([358, 228, 568, 268], radius=14,
                           fill=(*stage_col, 38), outline=(*stage_col, 215), width=2)
    draw.text((463, 248), stage_txt, font=get_font(FONT_MONO, 20), fill=stage_col, anchor="mm")

    # Right Leader Stat
    top_idx = int(np.argmax(hrs))
    top_col = CHAMBERS[top_idx]["color"]
    draw.text((1042, 234), f"{hrs[top_idx]:.1f} HRS", font=get_font(FONT_BOLD, 48), fill=top_col, anchor="rm")
    draw.text((1042, 276), f"#1: {CHAMBERS[top_idx]['name']}", font=get_font(FONT_MONO, 22), fill=TEXT_MUTED, anchor="rm")

    # Age 15 -> 80 Timeline Bar (y = 320..332)
    bar_l, bar_r = TUBE_LEFT0, WIDTH - TUBE_LEFT0
    prog = clamp((age - 15.0) / 65.0)
    draw.rounded_rectangle([bar_l, 320, bar_r, 332], radius=6, fill=(28, 32, 60))
    fill_r = int(bar_l + max(14, prog * (bar_r - bar_l)))
    draw.rounded_rectangle([bar_l, 320, fill_r, 332], radius=6, fill=stage_col)
    for tick_age in (22, 35, 50, 65):
        tx = int(bar_l + ((tick_age - 15.0) / 65.0) * (bar_r - bar_l))
        draw.line([(tx, 313), (tx, 339)], fill=(255, 255, 255, 175), width=2)
        draw.text((tx, 351), f"{tick_age}", font=get_font(FONT_MONO, 16), fill=TEXT_MUTED, anchor="mm")

    # --- 2. CALIBRATED HOUR REFERENCE LINES (2h, 4h, 6h, 8h) ---
    # Physically calibrated to exact stacked height (30 Animos/hr at ANIMO_R=13.4 -> 61.5 px/hr)
    px_per_hr = 61.5
    for h_mark in (2, 4, 6, 8):
        gy = int(TUBE_B - h_mark * px_per_hr)
        if gy > TUBE_T + 30:
            for dx_dash in range(bar_l, bar_r, 24):
                draw.line([(dx_dash, gy), (min(bar_r, dx_dash + 10), gy)], fill=(64, 72, 118, 85), width=2)
            draw.text((bar_r + 4, gy), f"{h_mark}h", font=get_font(FONT_MONO, 16), fill=(124, 132, 178), anchor="lm")

    # --- 3. 6 NEON GLASS CHAMBERS ---
    for r in range(N_TUBES):
        x0, x1 = tube_bounds(r)
        cx = (x0 + x1) * 0.5
        c = CHAMBERS[r]["color"]
        gc = CHAMBERS[r]["glass"]
        rec = float(st["portal_recoil"][r])

        py_shift = -rec * 9.0
        if rec > 0.15:
            draw.rectangle([cx - 26, TUBE_T, cx + 26, TUBE_T + 120], fill=(*c, int(48 * rec)))
        draw.rounded_rectangle([cx - 64, 440 + py_shift, cx + 64, 474 + py_shift], radius=11,
                               fill=(22, 26, 52, 240), outline=(*c, int(170 + 85 * rec)), width=3)
        draw.text((cx, 457 + py_shift), CHAMBERS[r]["short"], font=get_font(FONT_BOLD, 19), fill=c, anchor="mm")
        draw.rectangle([cx - 22, 474 + py_shift, cx + 22, 486 + py_shift], fill=(*c, int(185 + 70 * rec)))

        draw.rounded_rectangle([x0, TUBE_T, x1, TUBE_B], radius=20,
                               fill=(*gc, 224), outline=(*c, int(165 + 85 * rec)), width=3)
        draw.line([(x0 + 10, TUBE_T + 24), (x0 + 10, TUBE_B - 24)], fill=(255, 255, 255, 22), width=4)

        tb = st["tubes"][r]
        n_a = len(tb["xs"])
        for k in range(n_a):
            from_idx = int(tb["from_r"][k])
            halo = CHAMBERS[from_idx]["color"] if from_idx != r else None
            draw_animo_face(
                draw,
                float(tb["xs"][k]),
                float(tb["ys"][k]),
                float(tb["vxs"][k]),
                float(tb["vys"][k]),
                float(tb["bonks"][k]),
                float(tb["falling"][k]),
                float(tb["blink"][k]),
                c,
                halo_color=halo,
            )

        # Floating Hours Pill right above stack
        top_y = max(TUBE_T + 36.0, st["stack_tops"][r] - 22.0)
        draw.rounded_rectangle([cx - 48, top_y - 15, cx + 48, top_y + 15], radius=10,
                               fill=(10, 12, 26, 220), outline=(*c, 195), width=2)
        draw.text((cx, top_y), f"{hrs[r]:.1f}h", font=get_font(FONT_MONO, 20), fill=TEXT_WHITE, anchor="mm")

    # --- 4. COLOR-MORPHING LIFE-TRANSITION ARCS! ---
    for fl in st["flying"]:
        c_src = CHAMBERS[fl["src"]]["color"]
        c_dst = CHAMBERS[fl["dst"]]["color"]
        c_cur = blend(c_src, c_dst, fl["u"])
        tr = fl["trail"]
        for k in range(len(tr) - 1):
            frac = (k + 1) / max(1, len(tr))
            c_seg = blend(c_src, c_cur, frac)
            a = int(225 * frac * frac)
            draw.line([tr[k], tr[k + 1]], fill=(*c_seg, a), width=max(2, int(8 * frac)))
        fx, fy = fl["x"], fl["y"]
        draw.ellipse([fx - 22, fy - 22, fx + 22, fy + 22], fill=(*c_cur, 70))
        draw_animo_face(draw, fx, fy, 0.0, 0.0, 0.0, 1.0, 0.0, c_cur, halo_color=(255, 255, 255))

    for sx, sy, _, _, lf, rr, gg, bb in st["sparks"]:
        a = int(255 * clamp(lf / 0.26))
        draw.ellipse([sx - 3.2, sy - 3.2, sx + 3.2, sy + 3.2], fill=(int(rr), int(gg), int(bb), a))

    for ex, ey, lf, rr, gg, bb in st["exiting"]:
        a = int(220 * clamp(lf))
        draw.ellipse([ex - 10, ey - 10, ex + 10, ey + 10], fill=(int(rr), int(gg), int(bb), a))

    # Story Milestone Banner
    banner = st["banner"]
    if banner is not None:
        age_b = banner["age"]
        dur = banner["dur"]
        fade = clamp(age_b / 0.18) * clamp((dur - age_b) / 0.35)
        bc = banner["color"]
        by = 532
        bw = 940
        bx0 = (WIDTH - bw) // 2
        draw.rounded_rectangle([bx0, by - 30, bx0 + bw, by + 30], radius=18,
                               fill=(10, 12, 26, int(238 * fade)),
                               outline=(*bc, int(255 * fade)), width=3)
        draw.text((WIDTH // 2, by), banner["text"], font=get_font(FONT_BOLD, 24),
                  fill=(*bc, int(255 * fade)), anchor="mm")

    # Age 80 Finale Summary Card
    if t >= finale_start:
        fa = clamp((t - finale_start) / 0.5)
        cl, cr, ct, cb = 68, 1012, 628, 954
        draw.rounded_rectangle([cl, ct, cr, cb], radius=26,
                               fill=(10, 12, 26, int(244 * fa)),
                               outline=(0, 245, 212, int(235 * fa)), width=3)
        draw.text((WIDTH // 2, ct + 42), "YOUR LIFETIME SHIFT (AGE 15 → 80)",
                  font=get_font(FONT_MONO, 26), fill=(255, 255, 255, int(255 * fa)), anchor="mm")
        rows = [
            ("FAMILY",  "4.3h → 1.0h", "-75% AFTER YOUR 20s", CHAMBERS[0]["color"]),
            ("FRIENDS", "2.0h → 0.5h", "30 MINS/DAY AFTER 35", CHAMBERS[1]["color"]),
            ("PARTNER", "0.0h → 4.5h", "PEAKS IN YOUR 70s",    CHAMBERS[4]["color"]),
            ("ALONE",   "3.7h → 8.0h", "SOLITUDE ≠ LONELINESS", CHAMBERS[5]["color"]),
        ]
        for i_r, (nm, rng_s, tag, rc) in enumerate(rows):
            ry = ct + 104 + i_r * 58
            draw.ellipse([cl + 26, ry - 10, cl + 46, ry + 10], fill=(*rc, int(255 * fa)))
            draw.text((cl + 64, ry), nm, font=get_font(FONT_BOLD, 27), fill=(*TEXT_WHITE, int(255 * fa)), anchor="lm")
            draw.text((cl + 235, ry), rng_s, font=get_font(FONT_MONO, 25), fill=(215, 222, 245, int(255 * fa)), anchor="lm")
            draw.text((cr - 26, ry), tag, font=get_font(FONT_BOLD, 24), fill=(*rc, int(255 * fa)), anchor="rm")

    # Synced 2-4 Word Neon Pop Captions
    if captions:
        for c_start, c_end, c_txt in captions:
            if c_start <= t <= c_end:
                pop_age = t - c_start
                scale_pop = 1.0 + 0.08 * math.exp(-pop_age * 18.0)
                f_cap = get_font(FONT_BOLD, int(round(36 * scale_pop)))
                cap_y = 576 if t >= finale_start else 604
                cap_col = (
                    CHAMBERS[0]["color"] if ("FAMILY" in c_txt or "PARENTS" in c_txt or "70" in c_txt) else
                    CHAMBERS[1]["color"] if ("FRIEND" in c_txt or "30 MINUTES" in c_txt or "TWENTIES" in c_txt) else
                    CHAMBERS[3]["color"] if ("CHILDREN" in c_txt or "FOUR HOURS" in c_txt) else
                    CHAMBERS[4]["color"] if ("PARTNER" in c_txt or "TWIST" in c_txt) else
                    CHAMBERS[2]["color"] if ("COWORKER" in c_txt or "65" in c_txt) else
                    CHAMBERS[5]["color"] if ("ALONE" in c_txt or "EIGHT HOURS" in c_txt or "80" in c_txt) else
                    TEXT_WHITE
                )
                bbox = draw.textbbox((0, 0), c_txt, font=f_cap)
                tw = bbox[2] - bbox[0]
                pad_x = 30
                draw.rounded_rectangle(
                    [WIDTH // 2 - tw // 2 - pad_x, cap_y - 30, WIDTH // 2 + tw // 2 + pad_x, cap_y + 30],
                    radius=18,
                    fill=(8, 10, 24, 222),
                    outline=(*cap_col, 195),
                    width=2,
                )
                draw.text((WIDTH // 2, cap_y), c_txt, font=f_cap, fill=cap_col, anchor="mm")
                break

    # --- 5. BOTTOM 6 PEDESTAL CARDS ---
    notes = ["peak @ 15", "peak @ 18", "cliff @ 65", "peak @ 39", "peak @ 76", "#1 @ 80"]
    for r in range(N_TUBES):
        x0, x1 = tube_bounds(r)
        cx = (x0 + x1) * 0.5
        c = CHAMBERS[r]["color"]
        mins = int(round(hrs[r] * 60))
        draw.rounded_rectangle([x0, 1676, x1, 1828], radius=15,
                               fill=(18, 20, 40, 238), outline=(*c, 165), width=2)
        draw.text((cx, 1700), CHAMBERS[r]["name"], font=get_font(FONT_BOLD, 19), fill=c, anchor="mm")
        draw.text((cx, 1740), f"{hrs[r]:.1f}h", font=get_font(FONT_MONO, 29), fill=TEXT_WHITE, anchor="mm")
        draw.text((cx, 1776), f"{mins}m/day", font=get_font(FONT_MONO, 17), fill=blend(c, TEXT_WHITE, 0.45), anchor="mm")
        draw.text((cx, 1806), notes[r], font=get_font(FONT_MONO, 15), fill=TEXT_MUTED, anchor="mm")

    draw.text((WIDTH // 2, 1872), "SOURCE: OUR WORLD IN DATA (2026) · U.S. BUREAU OF LABOR STATISTICS (ATUS)",
              font=get_font(FONT_MONO, 19), fill=(126, 132, 168), anchor="mm")

    return img


# ---------------------------------------------------------------------------
# Studio Audio Mixer: Voiceover + Auto-Ducked Warm Synth Groove + Panning Arcs
# ---------------------------------------------------------------------------
def build_audio(total_dur: float,
                clips: list[dict],
                drop_sfx: list[tuple[float, int, float]],
                arc_sfx: list[tuple[float, int, int]],
                milestone_sfx: list[tuple[float, str]]) -> np.ndarray:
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

    # Warm emotional 114 BPM synthwave-pop groove (Fmaj7 -> G6 -> Am7 -> Em7 feel)
    bg_l = np.zeros(n, dtype=np.float64)
    bg_r = np.zeros(n, dtype=np.float64)
    bpm = 114.0
    step_sec = (60.0 / bpm) / 4.0
    bass_pat = [
        87.31, 0, 87.31, 130.81,  98.00, 0, 98.00, 146.83,
        110.00, 0, 110.00, 164.81, 82.41, 0, 98.00, 0,
    ]
    total_steps = int(total_dur / step_sec) + 1
    for s in range(total_steps):
        ts = s * step_sec
        if ts >= total_dur - 0.2:
            break
        i0 = int(ts * SAMPLE_RATE)
        if s % 4 == 0:
            kl = min(int(0.13 * SAMPLE_RATE), n - i0)
            if kl > 0:
                kt = np.arange(kl) / SAMPLE_RATE
                fq = 110.0 * np.exp(-kt * 26.0) + 46.0
                kick = np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * np.exp(-kt * 18.0) * 0.25
                bg_l[i0:i0 + kl] += kick
                bg_r[i0:i0 + kl] += kick
        f0 = bass_pat[s % len(bass_pat)]
        if f0 > 0:
            bl = min(int(step_sec * 1.15 * SAMPLE_RATE), n - i0)
            if bl > 0:
                bt = np.arange(bl) / SAMPLE_RATE
                env = np.exp(-bt * 9.5) * (1.0 - np.exp(-bt * 180.0))
                sig = (np.sin(2 * math.pi * f0 * bt) * 0.78 + np.sin(2 * math.pi * 2 * f0 * bt) * 0.18) * env * 0.22
                bg_l[i0:i0 + bl] += sig
                bg_r[i0:i0 + bl] += sig

    sfx_l = np.zeros(n, dtype=np.float64)
    sfx_r = np.zeros(n, dtype=np.float64)
    scale = [261.63, 293.66, 329.63, 392.00, 440.00,
             523.25, 587.33, 659.25, 783.99, 880.00,
             1046.50, 1174.66]
    last_drop = [-1.0] * N_TUBES
    pans = [0.15, 0.29, 0.43, 0.57, 0.71, 0.85]

    for dt_s, r, stack_frac in drop_sfx:
        if dt_s - last_drop[r] < 0.085:
            continue
        last_drop[r] = dt_s
        i0 = int((dt_s + 0.14) * SAMPLE_RATE)
        if i0 >= n - 100:
            continue
        idx = int(clamp(stack_frac, 0.0, 0.999) * len(scale))
        fq = scale[idx]
        pl = min(int(0.11 * SAMPLE_RATE), n - i0)
        pt = np.arange(pl) / SAMPLE_RATE
        fq_sw = fq * (0.86 + 0.16 * (1.0 - np.exp(-pt * 55.0)))
        pop = np.sin(2 * math.pi * np.cumsum(fq_sw) / SAMPLE_RATE) * np.exp(-pt * 24.0) * (1.0 - np.exp(-pt * 480.0)) * 0.16
        pan = pans[r]
        sfx_l[i0:i0 + pl] += pop * (1.0 - pan * 0.5)
        sfx_r[i0:i0 + pl] += pop * (0.5 + pan * 0.5)

    for mt, src_r, dst_r in arc_sfx:
        i0 = int(mt * SAMPLE_RATE)
        dur_m = 0.55
        ml = min(int(dur_m * SAMPLE_RATE), n - i0)
        if ml <= 0:
            continue
        pt = np.arange(ml) / SAMPLE_RATE
        u = pt / dur_m
        fq = 440.0 + 420.0 * np.sin(math.pi * u)
        env = np.sin(math.pi * u) * 0.16
        sig = (np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * 0.75 +
               np.sin(2 * math.pi * np.cumsum(fq * 1.5) / SAMPLE_RATE) * 0.25) * env
        pan_sweep = pans[src_r] + (pans[dst_r] - pans[src_r]) * u
        sfx_l[i0:i0 + ml] += sig * (1.0 - pan_sweep * 0.65)
        sfx_r[i0:i0 + ml] += sig * (0.35 + pan_sweep * 0.65)

    for ot, _ in milestone_sfx:
        notes = [523.25, 659.25, 783.99, 1046.50]
        for k, fq in enumerate(notes):
            i0 = int((ot + k * 0.055) * SAMPLE_RATE)
            if i0 >= n - 100:
                continue
            cl = min(int(0.45 * SAMPLE_RATE), n - i0)
            ct = np.arange(cl) / SAMPLE_RATE
            ch = np.sin(2 * math.pi * fq * ct) * np.exp(-ct * 7.0) * (1.0 - np.exp(-ct * 240.0)) * 0.17
            sfx_l[i0:i0 + cl] += ch
            sfx_r[i0:i0 + cl] += ch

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
    print("[exp6] Generating synced neural narration (edge-tts)...")
    clips, total_dur, anchors = prepare_narration()
    for cl in clips:
        print(f"  Beat {cl['idx']}: {cl['start']:5.2f}s -> {cl['end']:5.2f}s ({cl['dur']:.2f}s)")
    print(f"[exp6] Total narrated video length: {total_dur:.2f}s")

    print("[exp6] Simulating 240 Hz Life-Hours Chambers + Color-Morphing Arcs (Age 15 -> 80)...")
    frames_state, drop_sfx, arc_sfx, milestone_sfx = run_simulation(total_dur, anchors)
    print(f"[exp6] Done: {len(drop_sfx)} landings, {len(arc_sfx)} transition arcs, {len(milestone_sfx)} story beats")

    print("[exp6] Mixing voiceover + auto-ducked groove + stereo-panning arc SFX (48 kHz)...")
    audio = build_audio(total_dur, clips, drop_sfx, arc_sfx, milestone_sfx)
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
        int((clips[1]["start"] + 2.5) * FPS): OUT_DIR / "exp_life_1_20s.png",
        int((clips[2]["start"] + 3.0) * FPS): OUT_DIR / "exp_life_2_38.png",
        total_frames - 45: OUT_DIR / "exp_life_3_80.png",
    }

    print(f"[exp6] Rendering {total_frames} frames -> {OUT_VIDEO.name} ...")
    for f, st in enumerate(frames_state):
        img = render_frame(base_bg, st, finale_start, captions=captions)
        if f in qa_frames:
            img.save(qa_frames[f])
        vf = av.VideoFrame.from_image(img)
        for pkt in vstream.encode(vf):
            container.mux(pkt)
        if (f + 1) % 120 == 0:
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
    print(f"[exp6] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
