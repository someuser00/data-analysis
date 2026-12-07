#!/usr/bin/env python3
"""
EXPERIMENTAL #15 v4 — "You vs. 2-Hour Marathon Pace (5-Tier Continuity Ladder + Acoustic Score)"
(1080x1920 @ 30fps, 48 kHz stereo AAC)

Upgrades from v3 acoustic approval:
  1. Single Unbroken 5-Tier Survival Ladder Against the 2:00:00 Line:
     - Tier 1 YOU (1 lap) -> Tier 2 Average Runner (9.2 km/h) -> Tier 3 Gym Treadmill (20 km/h cap)
       -> Tier 4 Former World Record Kelvin Kiptum (2:00:35, even old WR fell short)
       -> Tier 5 Only Human Sabastian Sawe (1:59:30, shattering 2:00:00) -> Full-circle callback.
  2. Word-Synced Progressive Spotlighting & Inactive-Deck Dimming:
     - Active tier gets bright accent border + left indicator strip; inactive tiers dim softly
       while all 5 belts keep animating live.
  3. All v3 48 kHz Acoustic Upgrades Preserved:
     - 3-Layer Treadmill Footfalls + STFT 4-Formant Gasp & Double-Pant + 4-Act 136 BPM Score.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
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
# Config & Paths
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
SAMPLE_RATE = 48000
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+0%"

ROOT = Path(__file__).resolve().parent.parent
DATA_CSV = ROOT / "experiments" / "data" / "marathon_pace_gauntlet_2026.csv"
OUT_DIR = ROOT / "output"
TTS_CACHE = OUT_DIR / "cache_marathon_gauntlet_v2_tts"
OUT_VIDEO = OUT_DIR / "exp_marathon_pace_gauntlet_v4.mp4"
SCRATCH_DIR = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox"
    "/c206c86e-7307-4cbd-bc61-2d1e2445acf5/scratch"
)

# Safe-Zone 5-Deck Horizontal Layout (x = 46..976 clears x > 978 right-rail UI)
DECK_X0 = 46
DECK_X1 = 976
DECK_W = DECK_X1 - DECK_X0
DECK_T0 = 334
DECK_H = 250
DECK_GAP = 14
DECK_STEP = DECK_H + DECK_GAP  # ends at 334 + 4*264 + 250 = 1640

# Reference vertical 2:00:00 Pace Laser (21.10 km/h)
X_LASER = 696
PX_PER_SEC = 2.95
PACE_2HR_SEC_PER_KM = 7200.0 / 42.195  # 170.6363 s/km

# High-Contrast Stadium Night Palette
BG_TOP = (6, 9, 20)
BG_BOT = (11, 17, 36)
TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (188, 204, 232)
TEXT_DIM = (116, 132, 168)

CRIMSON_LO = (178, 24, 52)
CRIMSON_HI = (255, 62, 94)
CRIMSON_CAP = (255, 214, 224)

SKY_LO = (34, 108, 174)
SKY_HI = (88, 196, 255)
SKY_CAP = (210, 242, 255)

AMBER_LO = (188, 104, 18)
AMBER_HI = (255, 168, 46)
AMBER_CAP = (255, 234, 184)

GOLD_LO = (206, 142, 18)
GOLD_HI = (255, 214, 62)
GOLD_CAP = (255, 248, 200)

CYAN_LO = (18, 144, 174)
CYAN_CONN = (52, 242, 222)
CYAN_CAP = (218, 255, 250)

DECK_DEFS = [
    {
        "id": "sawe_2026_wr",
        "title": "SABASTIAN SAWE '26",
        "sub": "TIER 5 · 1:59:30 RECORD",
        "accent": GOLD_HI,
        "lo": GOLD_LO,
        "cap": GOLD_CAP,
    },
    {
        "id": "kiptum_2023_wr",
        "title": "KELVIN KIPTUM '23",
        "sub": "TIER 4 · 2:00:35 OLD RECORD",
        "accent": CYAN_CONN,
        "lo": CYAN_LO,
        "cap": CYAN_CAP,
    },
    {
        "id": "gym_treadmill_max",
        "title": "GYM TREADMILL",
        "sub": "TIER 3 · 20.0 KM/H TOP BELT",
        "accent": AMBER_HI,
        "lo": AMBER_LO,
        "cap": AMBER_CAP,
    },
    {
        "id": "avg_marathoner",
        "title": "AVERAGE RUNNER",
        "sub": "TIER 2 · 4h 36m MARATHON",
        "accent": SKY_HI,
        "lo": SKY_LO,
        "cap": SKY_CAP,
    },
    {
        "id": "you_sprint_400m",
        "title": "YOU (ALL-OUT SPRINT)",
        "sub": "TIER 1 · 1-LAP TEST AT 2-HR",
        "accent": CRIMSON_HI,
        "lo": CRIMSON_LO,
        "cap": CRIMSON_CAP,
    },
]
DECK_IDX = {c["id"]: i for i, c in enumerate(DECK_DEFS)}

SPLIT_KMS = [0.0, 0.4, 5.0, 10.0, 15.0, 20.0, 21.1, 25.0, 30.0, 35.0, 40.0, 42.195]
SPLIT_COLS = [
    "km_0_0", "km_0_4", "km_5_0", "km_10_0", "km_15_0", "km_20_0",
    "km_21_1", "km_25_0", "km_30_0", "km_35_0", "km_40_0", "km_42_195",
]

# Flesch-Kincaid Grade 3.91, Reading Ease 84.1, zero multi-digit spoken numbers
NARRATION_BEATS = [
    "Could you survive two-hour marathon pace for just one minute? Step on the belt — let's test it.",
    "To match it, you must sprint every track lap in roughly a minute. Most fit adults gas out after a single lap. Average runners move at less than half that speed.",
    "Even a gym treadmill maxes out too slow. So who can hold this line? Not even former record holder Kelvin Kiptum — he stayed just behind it.",
    "Late in the race, where normal legs hit the wall, only one human sped up enough. Sabastian Sawe kicked harder — shattering the two-hour barrier.",
    "You quit at lap one. Average runners aren't even halfway. Yet Sawe ran over a hundred sprint laps — getting faster at the end. Send this to a gym friend who thinks they could last a minute.",
]

# Acoustic spotlight segments preserving identical text with dedicated gaps for running & gasp SFX:
# (text, post_gap_s, chapter_idx)
SPEECH_SEGMENTS = [
    ("Could you survive two-hour marathon pace for just one minute? Step on the belt — let's test it.", 0.48, 0),
    ("To match it, you must sprint every track lap in roughly a minute. Most fit adults gas out after a single lap.", 0.64, 1),
    ("Average runners move at less than half that speed.", 0.26, 1),
    ("Even a gym treadmill maxes out too slow. So who can hold this line? Not even former record holder Kelvin Kiptum — he stayed just behind it.", 0.26, 2),
    ("Late in the race, where normal legs hit the wall, only one human sped up enough. Sabastian Sawe kicked harder — shattering the two-hour barrier.", 0.26, 3),
    ("You quit at lap one. Average runners aren't even halfway. Yet Sawe ran over a hundred sprint laps — getting faster at the end. Send this to a gym friend who thinks they could last a minute.", 0.35, 4),
]


def milestone_at(t: float, tr: dict) -> tuple[str, tuple[int, int, int]]:
    if t < tr["t_b0_end"]:
        return ("THE 2-HOUR PACE TEST: HOW LONG CAN YOU LAST?", GOLD_HI)
    if t < tr["t_avg"]:
        return ("1/5 · YOU: GASSED AFTER 1 LAP (0.4 KM / 68s)", CRIMSON_HI)
    if t < tr["t_b1_end"]:
        return ("2/5 · AVERAGE RUNNER: UNDER HALF SPEED (9.2 KM/H)", SKY_HI)
    if t < tr["t_kiptum"]:
        return ("3/5 · GYM TREADMILL: BELT MAXES OUT AT 20 KM/H", AMBER_HI)
    if t < tr["t_b2_end"]:
        return ("4/5 · OLD WORLD RECORD: EVEN KIPTUM TRAILED 2:00", CYAN_CONN)
    if t < tr["t_sub2"]:
        return ("5/5 · ONLY SAWE SPEEDS UP PAST THE 30 KM WALL", GOLD_HI)
    if t < tr["t_sawe_finish"]:
        return ("5/5 · SAWE SHATTERS 2:00:00 BARRIER (1:59:30!)", GOLD_HI)
    if t < tr["t_end_shift"]:
        return ("YOU: 0.4 KM · AVERAGE: 18.4 KM · SAWE: 42.2 KM!", GOLD_HI)
    return ("105 SPRINT LAPS AT 21+ KM/H — SEND TO A GYM FRIEND", CYAN_CONN)


# ---------------------------------------------------------------------------
# Data Loading & Kinematics Mapping
# ---------------------------------------------------------------------------
def load_marathon_data() -> dict[str, dict]:
    out: dict[str, dict] = {}
    with open(DATA_CSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cid = row["competitor_id"]
            kms: list[float] = []
            ts: list[float] = []
            for d_km, col in zip(SPLIT_KMS, SPLIT_COLS):
                raw = (row.get(col) or "").strip()
                if raw:
                    kms.append(d_km)
                    ts.append(float(raw))
            out[cid] = {
                "avg_speed_kmh": float(row["avg_speed_kmh"]),
                "kms": np.array(kms, dtype=np.float64),
                "ts": np.array(ts, dtype=np.float64),
            }
    return out


RACE_DATA = load_marathon_data()


def state_at_race_time(cid: str, t_race: float) -> tuple[float, float, bool]:
    """Return (dist_km, speed_kmh, finished_or_dnf) at race clock t_race (seconds)."""
    d = RACE_DATA[cid]
    ts = d["ts"]
    kms = d["kms"]
    if t_race <= 0.0:
        return 0.0, float(d["avg_speed_kmh"]), False
    if t_race >= ts[-1]:
        return float(kms[-1]), 0.0, True
    if cid == "you_sprint_400m":
        return float(np.interp(t_race, ts, kms)), 21.19, False
    idx = int(np.searchsorted(ts, t_race, side="right")) - 1
    idx = max(0, min(len(ts) - 2, idx))
    dt = max(1e-6, ts[idx + 1] - ts[idx])
    dk = kms[idx + 1] - kms[idx]
    u = (t_race - ts[idx]) / dt
    return float(kms[idx] + dk * u), float(dk / (dt / 3600.0)), False


def delta_sec_vs_2hr(dist_km: float, t_elapsed: float) -> float:
    """Positive = ahead of 2:00:00 pace; negative = behind 2:00:00 pace."""
    return dist_km * PACE_2HR_SEC_PER_KM - t_elapsed


def runner_x_from_delta(delta_s: float) -> float:
    """
    Pace-camera horizontal X position on belt:
      - delta_s == 0 -> right at X_LASER (696)
      - [-58s, +40s] -> crisp linear 2.95 px/s around laser (-48s Kiptum = 554, -29s Sawe = 610, +30s Sawe win = 785)
      - < -58s -> smooth compression keeping far-back athletes cleanly inside left deck (>= 132)
    """
    if delta_s >= -58.0:
        return clamp(X_LASER + delta_s * PX_PER_SEC, 132.0, DECK_X1 - 66.0)
    excess = (-58.0 - delta_s)
    x_comp = (X_LASER - 58.0 * PX_PER_SEC) - 388.0 * math.tanh(excess / 520.0)
    return clamp(x_comp, 132.0, X_LASER - 58.0 * PX_PER_SEC)


def delta_at_finish_or_clock(cid: str, dist_k: float, t_race: float, done_k: bool) -> float:
    if done_k:
        t_fin = float(RACE_DATA[cid]["ts"][-1])
        return delta_sec_vs_2hr(dist_k, t_fin)
    return delta_sec_vs_2hr(dist_k, t_race)


# ---------------------------------------------------------------------------
# Font & Graphics Utilities (Linux CI Safe)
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


def fmt_hms(sec: float) -> str:
    s = max(0, int(round(sec)))
    h = s // 3600
    m = (s % 3600) // 60
    rem = s % 60
    return f"{h}:{m:02d}:{rem:02d}"


def draw_treadmill_console(draw: ImageDraw.ImageDraw, belt_x1: int, belt_y: int, col: tuple[int, int, int], overloaded: bool):
    """Draw commercial gym treadmill upright post, handrail & flashing speed cap screen."""
    px = belt_x1 - 24
    # Upright mast
    draw.line((px + 10, belt_y + 2, px + 2, belt_y - 98), fill=(76, 86, 112), width=6)
    draw.line((px + 10, belt_y + 2, px + 2, belt_y - 98), fill=col, width=2)
    # Handlebar
    draw.line((px + 2, belt_y - 70, px - 38, belt_y - 68), fill=(116, 128, 158), width=5)
    # Slanted LED speed cap head
    draw.polygon([
        (px - 28, belt_y - 96), (px + 14, belt_y - 106),
        (px + 18, belt_y - 84), (px - 22, belt_y - 78),
    ], fill=(26, 20, 14), outline=CRIMSON_HI if overloaded else col, width=2)


def draw_side_runner(
    draw: ImageDraw.ImageDraw,
    rx: float,
    belt_y: float,
    phase: float,
    speed_kmh: float,
    accent: tuple[int, int, int],
    lo: tuple[int, int, int],
    cap: tuple[int, int, int],
    exhausted: bool = False,
    afterburner: float = 0.0,
    heave: float = 0.0,
):
    """
    Articulated side-view athlete facing RIGHT (+X) on belt top surface `belt_y`.
    Scales forward torso lean, knee lift, stride amplitude, and horizontal speed trails with speed_kmh.
    """
    if exhausted:
        # Exhausted kneeling athlete on stopped belt with lung/chest heave synced to gasp/pants
        hip_x, hip_y = rx - 14.0, belt_y - 26.0
        sh_x, sh_y = rx + 12.0 + heave * 2.5, belt_y - 44.0 - heave * 5.0
        # Back knee down on belt
        draw.line((hip_x, hip_y, rx - 22.0, belt_y - 4.0), fill=blend(accent, BG_TOP, 0.35), width=9)
        draw.line((rx - 22.0, belt_y - 4.0, rx - 34.0, belt_y - 4.0), fill=lo, width=8)
        # Front knee bent up with foot planted
        draw.line((hip_x, hip_y, rx + 8.0, belt_y - 22.0), fill=accent, width=9)
        draw.line((rx + 8.0, belt_y - 22.0, rx + 8.0, belt_y - 4.0), fill=accent, width=8)
        draw_rrect(draw, (rx + 4.0, belt_y - 9.0, rx + 22.0, belt_y - 1.0), r=3, fill=cap)
        # Torso & resting arm
        draw.line((hip_x, hip_y, sh_x, sh_y), fill=accent, width=12)
        draw.line((sh_x, sh_y, rx + 9.0, belt_y - 22.0), fill=cap, width=6)
        # Exhausted head tilting slightly upward during chest gasp
        draw.ellipse((sh_x + 4.0, sh_y - 12.0 - heave * 2.0, sh_x + 24.0, sh_y + 8.0 - heave * 2.0), fill=cap, outline=TEXT_WHITE, width=2)
        return

    norm_spd = clamp((speed_kmh - 8.0) / 14.5, 0.15, 1.10)
    lean = 6.0 + 10.5 * norm_spd
    stride_a = 0.48 + 0.44 * norm_spd
    bounce = -7.5 * norm_spd * abs(math.sin(phase))

    # Horizontal aerodynamic speed streaks & afterburner flames behind torso
    if speed_kmh >= 18.0:
        n_lines = 4 if afterburner > 0.1 else 3
        for li in range(n_lines):
            ly = belt_y - 32.0 - li * 16.0
            llen = (28.0 + 36.0 * norm_spd) * (1.0 + 0.55 * afterburner) - li * 7.0
            sx0 = rx - 24.0 - ((li * 11.0 + phase * 8.0) % 14.0)
            sc = GOLD_CAP if (afterburner > 0.2 and li % 2 == 0) else blend(accent, TEXT_WHITE, 0.35)
            draw.line((sx0 - llen, ly, sx0, ly), fill=sc, width=3 if afterburner > 0.2 else 2)

    hip_x = rx
    hip_y = belt_y - 47.0 + bounce
    sh_x = hip_x + lean
    sh_y = hip_y - 38.0

    thigh_l = 24.0
    shin_l = 24.0
    upper_a = 17.0
    fore_a = 17.0

    def draw_leg(th_phase: float, leg_col, shoe_col):
        # Forward swing (thigh angle from straight down, + tilts forward-right)
        th_ang = stride_a * math.sin(th_phase) + 0.16 * norm_spd
        knee_x = hip_x + thigh_l * math.sin(th_ang)
        knee_y = hip_y + thigh_l * math.cos(th_ang)
        # Trailing push bends shin back sharply during recovery
        bend = 0.55 + 0.55 * norm_spd * max(0.0, -math.cos(th_phase))
        sh_ang = th_ang - bend
        foot_x = knee_x + shin_l * math.sin(sh_ang)
        foot_y = min(belt_y - 4.0, knee_y + shin_l * math.cos(sh_ang))
        draw.line((hip_x, hip_y, knee_x, knee_y), fill=leg_col, width=9)
        draw.line((knee_x, knee_y, foot_x, foot_y), fill=leg_col, width=7)
        # Bright neon carbon racing shoe
        draw_rrect(draw, (foot_x - 4.0, foot_y - 4.0, foot_x + 15.0, foot_y + 4.0), r=3, fill=shoe_col, outline=TEXT_WHITE, width=1)

    def draw_arm(arm_phase: float, arm_col):
        sh_ang = -0.62 * stride_a * math.sin(arm_phase) + 0.12
        elb_x = sh_x + upper_a * math.sin(sh_ang)
        elb_y = sh_y + upper_a * math.cos(sh_ang)
        fa_ang = sh_ang + 1.38  # crisp bent running elbow facing forward
        hand_x = elb_x + fore_a * math.sin(fa_ang)
        hand_y = elb_y + fore_a * math.cos(fa_ang)
        draw.line((sh_x, sh_y, elb_x, elb_y), fill=arm_col, width=6)
        draw.line((elb_x, elb_y, hand_x, hand_y), fill=arm_col, width=5)

    back_col = blend(lo, BG_TOP, 0.18)
    back_shoe = blend(accent, BG_TOP, 0.30)

    # Layer back-to-front cleanly: Back Arm -> Back Leg -> Torso + Head -> Front Leg -> Front Arm
    draw_arm(phase + math.pi, back_col)
    draw_leg(phase + math.pi, back_col, back_shoe)

    # Torso singlet
    draw.polygon([
        (sh_x - 8, sh_y - 2), (sh_x + 8, sh_y + 2),
        (hip_x + 6, hip_y + 2), (hip_x - 7, hip_y),
    ], fill=accent, outline=TEXT_WHITE)

    # Athlete head facing RIGHT (+X) + tiny flying headband ribbon
    hx, hy = sh_x + 4.0, sh_y - 13.0
    draw.ellipse((hx - 10, hy - 10, hx + 10, hy + 10), fill=cap, outline=TEXT_WHITE, width=2)
    if speed_kmh >= 18.0:
        draw.line((hx - 9, hy - 3, hx - 22 - 4 * norm_spd, hy - 5 + math.sin(phase) * 3.0), fill=accent, width=3)

    draw_leg(phase, accent, cap)
    draw_arm(phase, cap)


# ---------------------------------------------------------------------------
# Edge-TTS WordBoundary Streaming + Sample-Exact Silence Tightening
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
        except Exception as exc:
            last_err = exc
        await asyncio.sleep(0.8 * (attempt + 1))
    raise RuntimeError(f"edge-tts WordBoundary synthesis failed for {out_mp3.name}: {last_err}")


def decode_audio_48k_stereo(
    path: Path,
    evs: list[dict],
    max_pause_s: float = 0.24,
    extra_gap_before: tuple[str, float] | None = None,
) -> tuple[np.ndarray, list[dict]]:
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

    remapped_evs: list[dict] = []
    for ev in evs:
        ws = map_t(ev["offset_s"])
        we = max(ws + 0.05, map_t(ev["offset_s"] + ev["dur_s"]))
        remapped_evs.append({"offset_s": ws, "dur_s": we - ws, "text": ev["text"]})

    # Optional clean silence insertion right before a climax word (e.g. "shattering" for pre-shatter gasp)
    if extra_gap_before is not None:
        needle, add_sec = extra_gap_before
        nl = needle.lower()
        target_ev = next((e for e in remapped_evs if nl in e["text"].lower()), None)
        if target_ev is not None and add_sec > 0.01:
            split_t = max(0.02, target_ev["offset_s"] - 0.04)
            split_i = min(arr.shape[1], max(0, int(round(split_t * SAMPLE_RATE))))
            pad_n = int(round(add_sec * SAMPLE_RATE))
            arr = np.concatenate(
                [arr[:, :split_i], np.zeros((2, pad_n), dtype=np.float32), arr[:, split_i:]],
                axis=1,
            )
            for e in remapped_evs:
                if e["offset_s"] >= split_t:
                    e["offset_s"] += pad_n / SAMPLE_RATE

    fade = min(int(0.025 * SAMPLE_RATE), arr.shape[1] // 4)
    if fade > 8:
        ramp = (0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade, dtype=np.float32)))
        arr[:, :fade] *= ramp
        arr[:, -fade:] *= ramp[::-1]
    return arr, remapped_evs


def build_voice_and_subtitles():
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips: list[np.ndarray] = []
    raw_words_per_seg: list[list[dict]] = []

    for idx, (txt, _post_gap, _chap) in enumerate(SPEECH_SEGMENTS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|mar_v4|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"mv4seg_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"mv4seg_{idx}_{h}.json"
        if not (mp3_path.exists() and mp3_path.stat().st_size > 500 and json_path.exists()):
            asyncio.run(_tts_save_with_words(txt, mp3_path, json_path))
        raw_evs = json.loads(json_path.read_text(encoding="utf-8"))
        extra_gap = ("shattering", 0.22) if "shattering" in txt.lower() else None
        arr, mapped_evs = decode_audio_48k_stereo(mp3_path, raw_evs, extra_gap_before=extra_gap)
        clips.append(arr)
        raw_words_per_seg.append(mapped_evs)

    lead_in = 0.12
    seg_windows: list[tuple[float, float]] = []
    cursor = lead_in
    for clip, (_txt, post_gap, _chap) in zip(clips, SPEECH_SEGMENTS):
        dur = clip.shape[1] / SAMPLE_RATE
        seg_windows.append((cursor, cursor + dur))
        cursor += dur + post_gap
    total_dur = cursor
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))

    voice = np.zeros((2, total_samples), dtype=np.float32)
    chap_starts = [1e9] * 5
    chap_ends = [-1e9] * 5
    chap_words: list[list[dict]] = [[] for _ in range(5)]
    subtitles: list[tuple[float, float, str, list[dict]]] = []

    for (_seg_idx, ((t0, t1), clip, (txt, _gap, chap), evs)) in enumerate(
        zip(seg_windows, clips, SPEECH_SEGMENTS, raw_words_per_seg)
    ):
        i0 = int(round(t0 * SAMPLE_RATE))
        i1 = min(total_samples, i0 + clip.shape[1])
        voice[:, i0:i1] += clip[:, : i1 - i0]

        chap_starts[chap] = min(chap_starts[chap], t0)
        chap_ends[chap] = max(chap_ends[chap], t1)

        abs_words: list[dict] = []
        for ev in evs:
            ws = max(0.0, t0 + ev["offset_s"])
            we = max(ws + 0.05, t0 + ev["offset_s"] + ev["dur_s"])
            abs_words.append({"t0": ws, "t1": we, "text": ev["text"]})
        chap_words[chap].extend(abs_words)

        raw_tokens: list[str] = []
        for tok in txt.split():
            if tok == "—" and raw_tokens:
                raw_tokens[-1] = raw_tokens[-1] + " —"
            elif tok != "—":
                raw_tokens.append(tok)

        mapped: list[tuple[str, float, float]] = []
        ei = 0
        for tok in raw_tokens:
            clean_tok = tok.lower().replace("’", "'").replace(",", "").strip(".,:—?!-$")
            matched = False
            for j in range(ei, len(abs_words)):
                ev_txt = abs_words[j]["text"].lower().replace("’", "'").replace(",", "").strip("$")
                if clean_tok and (clean_tok in ev_txt or ev_txt in clean_tok):
                    mapped.append((tok, abs_words[j]["t0"], abs_words[j]["t1"]))
                    last_ev = ev_txt.split()[-1].strip(".,$")
                    if len(ev_txt.split()) == 1 or clean_tok == last_ev:
                        ei = j + 1
                    matched = True
                    break
            if not matched:
                prev_t = mapped[-1][2] if mapped else t0
                mapped.append((tok, prev_t, min(t1, prev_t + 0.20)))

        chunks: list[list[tuple[str, float, float]]] = []
        cur: list[tuple[str, float, float]] = []
        dangling = {"a", "an", "the", "on", "in", "at", "to", "of", "for", "per", "who"}
        for item in mapped:
            tok = item[0]
            clean_cur = tok.lower().strip(".,:—?!-")
            if len(cur) == 4 and clean_cur in dangling:
                chunks.append(cur)
                cur = []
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

    beat_windows = [(s, e) for s, e in zip(chap_starts, chap_ends)]

    bridged = []
    for idx, (s0, _s1, txt, wlist) in enumerate(subtitles):
        st = 0.0 if idx == 0 else s0
        et = subtitles[idx + 1][0] if idx + 1 < len(subtitles) else total_dur
        bridged.append((st, et, txt, wlist))

    return voice, beat_windows, chap_words, seg_windows, bridged, total_dur


def word_time(words: list[dict], needle: str, fallback: float) -> float:
    nl = needle.lower()
    for w in words:
        if nl in w["text"].lower():
            return float(w["t0"])
    return fallback


# ---------------------------------------------------------------------------
# Timeline & 240 Hz Physical Events
# ---------------------------------------------------------------------------
def build_triggers(
    beat_windows: list[tuple[float, float]],
    beat_words: list[list[dict]],
    seg_windows: list[tuple[float, float]],
    total_dur: float,
) -> dict:
    bw = beat_windows
    _b0, b1, b2, b3, b4 = beat_words
    t_sub2 = word_time(b3, "shattering", bw[3][1] - 1.1)
    t_sawe_finish = min(bw[4][0] + 0.15, t_sub2 + 1.35)
    t_recap_avg = word_time(b4, "average", bw[4][0] + 1.4)
    t_race_end = max(t_sawe_finish + 0.85, min(t_recap_avg + 0.20, total_dur - 3.00))
    t_kiptum = word_time(b2, "former", bw[2][0] + 4.4)
    t_wall = word_time(b3, "sped", bw[3][0] + 3.0)
    tr = {
        "t_b0_end": bw[0][1],
        "t_step_pocket": seg_windows[0][1] + 0.02,
        "t_blowout": word_time(b1, "gas", bw[1][0] + 3.8),
        "t_gasp_pocket": seg_windows[1][1] + 0.02,
        "t_avg": seg_windows[2][0],
        "t_b1_end": bw[1][1],
        "t_gym_max": word_time(b2, "maxes", bw[2][0] + 1.2),
        "t_bridge": word_time(b2, "who", bw[2][0] + 2.8),
        "t_kiptum": t_kiptum,
        "t_halfway": t_kiptum,
        "t_b2_end": bw[2][1],
        "t_wall": t_wall,
        "t_kiptum_surge": t_wall + 0.40,
        "t_sawe_kick": word_time(b3, "kicked", bw[3][0] + 4.8),
        "t_sub2": t_sub2,
        "t_sawe_finish": t_sawe_finish,
        "t_recap_avg": t_recap_avg,
        "t_recap_sawe": word_time(b4, "sawe", bw[4][0] + 3.2),
        "t_end_shift": word_time(b4, "send", bw[4][0] + 6.2),
        "t_race_end": t_race_end,
        "bw": bw,
        "seg_w": seg_windows,
        "total_dur": total_dur,
    }
    ordered_keys = [
        "t_b0_end", "t_step_pocket", "t_blowout", "t_gasp_pocket", "t_avg", "t_b1_end",
        "t_gym_max", "t_kiptum", "t_b2_end", "t_wall", "t_sawe_kick", "t_sub2",
        "t_sawe_finish", "t_race_end",
    ]
    for k0, k1 in zip(ordered_keys[:-1], ordered_keys[1:]):
        assert tr[k0] < tr[k1], f"Out-of-order triggers: {k0}={tr[k0]:.3f} >= {k1}={tr[k1]:.3f}"
    assert tr["t_race_end"] < total_dur, f"t_race_end={tr['t_race_end']:.3f} >= total_dur={total_dur:.3f}"
    print("[exp15-v4] WordBoundary triggers:")
    for k, v in tr.items():
        if k not in ("bw", "seg_w"):
            print(f"  {k:16s} = {v:.2f}s")
    return tr


def race_time_at(t: float, tr: dict) -> float:
    """Exact beat-matched marathon race time mapping so Sawe crosses 2:00 laser right on t_sub2."""
    if t <= 0.0:
        return 14.0
    if t >= tr["t_race_end"]:
        return 7235.0
    anchors = [
        (0.0, 14.0),
        (tr["t_b0_end"], 56.0),
        (tr["t_blowout"], 68.5),
        (tr["t_b1_end"], 420.0),
        (tr["t_gym_max"], 1800.0),
        (tr["t_kiptum"], 3648.0),      # Exact Kiptum Halfway! Sawe at -29s, Kiptum at -48s
        (tr["t_b2_end"], 4450.0),
        (tr["t_wall"], 5175.0),        # Exact 30 KM Wall smash on Sawe deck!
        (tr["t_sawe_kick"], 6420.0),   # Sawe accelerates into final kick
        (tr["t_sub2"], 6655.0),        # Sawe crosses 2:00:00 pace laser (delta_s = 0 at ~39.0 km!)
        (tr["t_sawe_finish"], 7170.0), # Sawe finishes 1:59:30 (+30s right of laser!)
        (tr["t_race_end"], 7235.0),    # Kiptum finishes 2:00:35 (-35s left of laser!)
    ]
    for (t0, r0), (t1, r1) in zip(anchors[:-1], anchors[1:]):
        if t <= t1:
            u = clamp((t - t0) / max(0.05, t1 - t0))
            return r0 + (r1 - r0) * u
    return 7235.0


def runner_x_at(cid: str, t: float, tr: dict, t_race: float, dist_k: float, done_k: bool) -> float:
    """Pace-camera X position including physical belt sweep-back when YOU gasses out."""
    if cid == "you_sprint_400m" and t >= tr["t_blowout"]:
        u_sw = ease_out_cubic((t - tr["t_blowout"]) / 0.65)
        return X_LASER - (X_LASER - 142.0) * u_sw
    d_sec = delta_at_finish_or_clock(cid, dist_k, t_race, done_k)
    return runner_x_from_delta(d_sec)


def simulate_physics(total_frames: int, tr: dict):
    """240 Hz sub-stepped running biomechanics, belt-blowout sparks, gasp vapor puffs & barrier shatters."""
    substeps = 8
    dt_sub = 1.0 / (FPS * substeps)
    gravity_shard = 1350.0

    stride_phase = {c["id"]: 0.55 * i for i, c in enumerate(DECK_DEFS)}
    last_step_half = {c["id"]: 0 for c in DECK_DEFS}

    shards: list[dict] = []
    sparks: list[dict] = []
    footstep_sfx: list[tuple[float, int, float]] = []

    blowout_done = False
    wall_done = False
    sub2_done = False
    pant_puffs_done = [False, False]

    frame_shards = []
    frame_sparks = []
    frame_shake = []
    frame_phases = []

    pre_frames = int(round(0.35 * FPS))
    t_gp = tr["t_gasp_pocket"]

    for fi in range(-pre_frames, total_frames):
        t = fi / FPS
        t_race = race_time_at(t, tr)
        states = {c["id"]: state_at_race_time(c["id"], t_race) for c in DECK_DEFS}

        # 1. YOU 400m Blowout burst at X_LASER sweeping backward
        if not blowout_done and t >= tr["t_blowout"]:
            blowout_done = True
            belt_you = DECK_T0 + DECK_IDX["you_sprint_400m"] * DECK_STEP + 194
            for q in range(30):
                ang = np.random.uniform(2.3, 4.1)
                spd = np.random.uniform(160, 520)
                sparks.append({
                    "x": float(X_LASER),
                    "y": float(belt_you - np.random.uniform(12, 55)),
                    "vx": math.cos(ang) * spd,
                    "vy": math.sin(ang) * spd - 40.0,
                    "life": 0.62,
                    "max_life": 0.62,
                    "col": CRIMSON_CAP if q % 2 == 0 else CRIMSON_HI,
                })

        # 1b. Exhausted breath vapor puffs from YOU's mouth synced to double-pant exhalations
        for pi_idx, puff_dt in enumerate([0.30, 0.50]):
            if not pant_puffs_done[pi_idx] and t >= t_gp + puff_dt:
                pant_puffs_done[pi_idx] = True
                belt_you = DECK_T0 + DECK_IDX["you_sprint_400m"] * DECK_STEP + 194
                rx_you = runner_x_at("you_sprint_400m", t, tr, t_race, 0.40, True)
                for q in range(10):
                    sparks.append({
                        "x": rx_you + 32.0 + np.random.uniform(0, 6),
                        "y": float(belt_you - 42.0 + np.random.uniform(-4, 5)),
                        "vx": np.random.uniform(75.0, 145.0),
                        "vy": np.random.uniform(-55.0, 8.0),
                        "life": 0.34,
                        "max_life": 0.34,
                        "col": TEXT_WHITE if q % 2 == 0 else CRIMSON_CAP,
                    })

        # 2. 30 KM Wall crimson shards focused on Sawe's deck ("only one human sped up enough")
        if not wall_done and t >= tr["t_wall"]:
            wall_done = True
            for cid_w in ("sawe_2026_wr",):
                di = DECK_IDX[cid_w]
                dy0 = DECK_T0 + di * DECK_STEP
                dk, _, done_k = states[cid_w]
                rx_w = runner_x_at(cid_w, t, tr, t_race, dk, done_k) + 22.0
                for q in range(19):
                    ang = np.random.uniform(-1.3, 1.3)
                    spd = np.random.uniform(190, 540)
                    shards.append({
                        "x": rx_w + np.random.uniform(-6, 6),
                        "y": float(dy0 + np.random.uniform(62, 188)),
                        "vx": math.cos(ang) * spd,
                        "vy": math.sin(ang) * spd - 140.0,
                        "ang": np.random.uniform(0, math.tau),
                        "vang": np.random.uniform(-12.0, 12.0),
                        "sz": np.random.uniform(9.0, 16.0),
                        "col": CRIMSON_HI if q % 2 == 0 else GOLD_HI,
                        "life": np.random.uniform(0.75, 1.15),
                        "max_life": 1.15,
                    })

        # 3. Sub-2:00 Barrier 24K Gold Shatter right as Sawe blasts through X_LASER = 696!
        if not sub2_done and t >= tr["t_sub2"]:
            sub2_done = True
            dy0 = DECK_T0 + DECK_IDX["sawe_2026_wr"] * DECK_STEP
            for q in range(48):
                ang = np.random.uniform(-1.4, 1.4)
                spd = np.random.uniform(220, 680)
                shards.append({
                    "x": float(X_LASER) + np.random.uniform(-8, 8),
                    "y": float(dy0 + np.random.uniform(54, 198)),
                    "vx": math.cos(ang) * spd + 120.0,
                    "vy": math.sin(ang) * spd - 160.0,
                    "ang": np.random.uniform(0, math.tau),
                    "vang": np.random.uniform(-13.0, 13.0),
                    "sz": np.random.uniform(9.0, 17.0),
                    "col": GOLD_HI if q % 3 != 0 else GOLD_CAP,
                    "life": np.random.uniform(0.85, 1.30),
                    "max_life": 1.30,
                })

        # Belt-limit sparks at Gym Treadmill front roller (Beat 2 -> end)
        if t >= tr["t_gym_max"] and t <= tr["t_race_end"] and fi >= 0 and fi % 3 == 0:
            gy_belt = DECK_T0 + DECK_IDX["gym_treadmill_max"] * DECK_STEP + 194
            sparks.append({
                "x": float(DECK_X1 - 36 + np.random.uniform(-14, 6)),
                "y": float(gy_belt - np.random.uniform(76, 98)),
                "vx": np.random.uniform(-90, 40),
                "vy": np.random.uniform(-95, -20),
                "life": 0.34,
                "max_life": 0.34,
                "col": AMBER_HI,
            })

        # Golden celebration embers on Sawe finale hold
        if t >= tr["t_sub2"] and fi % 3 == 0:
            dy0_s = DECK_T0 + DECK_IDX["sawe_2026_wr"] * DECK_STEP
            dk_s, _, done_s = states["sawe_2026_wr"]
            rx_s = runner_x_at("sawe_2026_wr", t, tr, t_race, dk_s, done_s)
            sparks.append({
                "x": rx_s + np.random.uniform(-34, 34),
                "y": float(dy0_s + np.random.uniform(80, 170)),
                "vx": np.random.uniform(-45, 45),
                "vy": np.random.uniform(-140, -50),
                "life": 0.55,
                "max_life": 0.55,
                "col": GOLD_CAP,
            })

        # Sub-stepping biomechanics & footstep sparks
        for _ in range(substeps):
            for di, c in enumerate(DECK_DEFS):
                cid = c["id"]
                dk, spdk, done_k = states[cid]
                if not done_k and spdk > 0.5:
                    freq_rad = 4.6 + spdk * 0.28
                    stride_phase[cid] += freq_rad * dt_sub
                    half_idx = int(math.floor(stride_phase[cid] / math.pi))
                    if half_idx > last_step_half[cid]:
                        last_step_half[cid] = half_idx
                        rx_c = runner_x_at(cid, t, tr, t_race, dk, done_k)
                        belt_y = DECK_T0 + di * DECK_STEP + 194
                        for _sp in range(2):
                            sparks.append({
                                "x": rx_c - 6.0,
                                "y": float(belt_y - 2.0),
                                "vx": -np.random.uniform(70, 165) if spdk > 16 else -np.random.uniform(35, 80),
                                "vy": -np.random.uniform(30, 85),
                                "life": 0.22,
                                "max_life": 0.22,
                                "col": c["cap"],
                            })
                        if fi >= 0:
                            footstep_sfx.append((t, di, spdk))

            alive_sh = []
            for sh in shards:
                sh["vy"] += gravity_shard * dt_sub
                sh["x"] += sh["vx"] * dt_sub
                sh["y"] += sh["vy"] * dt_sub
                sh["ang"] += sh["vang"] * dt_sub
                sh["life"] -= dt_sub
                if sh["life"] > 0 and 290 < sh["y"] < 1660:
                    alive_sh.append(sh)
            shards = alive_sh

            alive_sp = []
            for sp in sparks:
                sp["x"] += sp["vx"] * dt_sub
                sp["y"] += sp["vy"] * dt_sub
                sp["vy"] += 280.0 * dt_sub
                sp["life"] -= dt_sub
                if sp["life"] > 0:
                    alive_sp.append(sp)
            sparks = alive_sp

        if fi >= 0:
            sx, sy = 0.0, 0.0
            for t_imp, amp_0 in [(tr["t_blowout"], 4.0), (tr["t_wall"], 5.0), (tr["t_sub2"], 6.6)]:
                age = t - t_imp
                if 0.0 <= age < 0.28:
                    amp = amp_0 * (1.0 - age / 0.28) ** 1.5
                    sx += math.sin(t * 78.0) * amp
                    sy += math.cos(t * 62.0) * amp
            frame_shake.append((int(round(sx)), int(round(sy))))
            frame_phases.append(dict(stride_phase))
            frame_shards.append([(sh["x"], sh["y"], sh["ang"], sh["sz"], sh["col"], clamp(sh["life"] / sh["max_life"])) for sh in shards])
            frame_sparks.append([(sp["x"], sp["y"], clamp(sp["life"] / sp["max_life"]), sp["col"]) for sp in sparks])

    return frame_phases, frame_shards, frame_sparks, frame_shake, footstep_sfx


# ---------------------------------------------------------------------------
# Studio 48 kHz Acoustic Audio Engine (Formant Gasp + Treadmill Steps + 4-Act Score)
# ---------------------------------------------------------------------------
def _stft_formant_filter(
    exc: np.ndarray,
    f_trajs: np.ndarray,
    bw_trajs: np.ndarray,
    gains: np.ndarray,
    air_gain: float = 0.24,
) -> np.ndarray:
    """Overlap-add 4-formant vocal-tract STFT filter in pure NumPy (zero scipy needed)."""
    n_len = len(exc)
    n_fft = 1024
    hop = 240
    pad = n_fft // 2
    exc_p = np.pad(exc.astype(np.float32), (pad, pad + hop))
    win = np.hanning(n_fft).astype(np.float32)

    n_frames = 1 + (len(exc_p) - n_fft) // hop
    frames = np.lib.stride_tricks.sliding_window_view(exc_p, n_fft)[::hop][:n_frames] * win[None, :]
    spec = np.fft.rfft(frames, axis=1)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / SAMPLE_RATE).astype(np.float32)

    # Interpolate formant tracks from trajectory knots to STFT frame centers
    u_src = np.linspace(0.0, 1.0, f_trajs.shape[1])
    u_dst = np.linspace(0.0, 1.0, n_frames)
    f_fr = np.vstack([np.interp(u_dst, u_src, f_trajs[k]) for k in range(f_trajs.shape[0])]).astype(np.float32)
    b_fr = np.vstack([np.interp(u_dst, u_src, bw_trajs[k]) for k in range(bw_trajs.shape[0])]).astype(np.float32)

    H = np.full(spec.shape, 0.04, dtype=np.float32)
    for k in range(f_trajs.shape[0]):
        fk = f_fr[k][:, None]
        bk = 0.5 * np.maximum(45.0, b_fr[k][:, None])
        H += gains[k] / np.sqrt(1.0 + ((freqs[None, :] - fk) / bk) ** 2)

    if air_gain > 0.0:
        H += air_gain * np.exp(-0.5 * ((freqs[None, :] - 4200.0) / 1150.0) ** 2)

    y_frames = np.fft.irfft(spec * H, n=n_fft, axis=1).astype(np.float32) * win[None, :]
    out = np.zeros(len(exc_p), dtype=np.float32)
    w_sum = np.zeros(len(exc_p), dtype=np.float32)
    win2 = win * win
    for m in range(n_frames):
        s = m * hop
        out[s : s + n_fft] += y_frames[m]
        w_sum[s : s + n_fft] += win2
    out /= np.maximum(1e-4, w_sum)
    return out[pad : pad + n_len]


def _synthesize_gasp_clip(kind: str, dur: float, seed: int) -> np.ndarray:
    """Synthesize physical human gasp / exhausted pant / pre-shatter intake via formant vocal tract."""
    rng = np.random.RandomState(seed)
    n_len = int(round(dur * SAMPLE_RATE))
    t = np.linspace(0.0, dur, n_len, dtype=np.float32)
    u = np.linspace(0.0, 1.0, n_len, dtype=np.float32)
    noise = rng.normal(0.0, 1.0, n_len).astype(np.float32)
    # Pinkish turbulent airflow noise
    pink = np.convolve(noise, np.array([0.55, 0.35, 0.20, 0.10], dtype=np.float32), mode="same")

    if kind == "inhale_gasp":
        # Chest intake ("HAAAH!") — strained glottal tremble + wide pharyngeal air rush
        f0 = 158.0 + 78.0 * np.sin(math.pi * np.minimum(1.0, u * 1.15)) + 9.0 * np.sin(2.0 * math.pi * 24.0 * t)
        ph = (np.cumsum(f0) / SAMPLE_RATE) % 1.0
        glottal = np.where(ph < 0.62, np.maximum(0.0, np.sin(math.pi * ph / 0.62)) ** 1.7, -0.18 * np.exp(-(ph - 0.62) * 14.0)).astype(np.float32)
        env = np.minimum(1.0, t / 0.032) * np.exp(-np.maximum(0.0, t - 0.065) * 7.8) * (1.0 - np.exp(-np.maximum(0.0, dur - t) * 45.0))
        exc = (0.82 * pink + 0.24 * glottal) * env
        f_tr = np.array([[520, 790, 680], [1480, 1340, 1240], [2580, 2490, 2440], [3680, 3620, 3580]], dtype=np.float32)
        b_tr = np.array([[110, 140, 120], [160, 180, 160], [220, 230, 220], [300, 300, 300]], dtype=np.float32)
        y = _stft_formant_filter(exc, f_tr, b_tr, np.array([1.0, 0.72, 0.36, 0.18], dtype=np.float32), air_gain=0.30)
    elif kind == "suspense_inhale":
        # Crisp upward-swept shock intake ("Hhh-AAH!") right before shattering Sub-2 barrier
        f0 = 175.0 + 115.0 * (u ** 1.3)
        ph = (np.cumsum(f0) / SAMPLE_RATE) % 1.0
        glottal = np.where(ph < 0.60, np.maximum(0.0, np.sin(math.pi * ph / 0.60)) ** 1.6, 0.0).astype(np.float32)
        env = np.minimum(1.0, t / 0.035) * ((0.35 + 0.65 * u) * np.exp(-np.maximum(0.0, t - dur * 0.72) * 28.0))
        exc = (0.85 * pink + 0.22 * glottal) * env
        f_tr = np.array([[580, 860], [1440, 1310], [2540, 2460], [3650, 3600]], dtype=np.float32)
        b_tr = np.array([[105, 135], [155, 175], [220, 220], [300, 300]], dtype=np.float32)
        y = _stft_formant_filter(exc, f_tr, b_tr, np.array([1.0, 0.75, 0.38, 0.20], dtype=np.float32), air_gain=0.36)
    else:  # exhale_pant
        # Diaphragm heave ("huh!") — breathy exhausted voiced sigh fading cleanly
        f0 = 172.0 - 62.0 * np.minimum(1.0, t / 0.11)
        ph = (np.cumsum(f0) / SAMPLE_RATE) % 1.0
        glottal = np.where(ph < 0.64, np.maximum(0.0, np.sin(math.pi * ph / 0.64)) ** 1.9, 0.0).astype(np.float32)
        v_env = np.exp(-t * 14.5)
        env = np.minimum(1.0, t / 0.018) * np.exp(-np.maximum(0.0, t - 0.028) * 11.5)
        exc = (0.72 * pink + 0.34 * glottal * v_env) * env
        f_tr = np.array([[690, 540], [1260, 1130], [2480, 2400], [3580, 3500]], dtype=np.float32)
        b_tr = np.array([[130, 120], [170, 160], [230, 220], [310, 300]], dtype=np.float32)
        y = _stft_formant_filter(exc, f_tr, b_tr, np.array([1.0, 0.68, 0.32, 0.16], dtype=np.float32), air_gain=0.22)

    pk = float(np.max(np.abs(y)))
    if pk > 1e-6:
        y = y / pk
    return y.astype(np.float32)


def _synthesize_running_bed(total_samples: int, tr: dict, voice_env: np.ndarray) -> np.ndarray:
    """
    Physical 3-layer acoustic treadmill & sneaker footfall bed:
      1) Suspended elastomer deck thud (135 -> 56 Hz)
      2) Midsole carbon-plate snap (520 -> 390 Hz)
      3) Heel-to-toe 1.5-4.4 kHz rubber scuff alternating L/R stereo pan at race stride cadence
      + Subtle roller belt texture + rubber skid screech when YOU stumbles off the belt!
    """
    bed = np.zeros((2, total_samples), dtype=np.float32)
    rng = np.random.RandomState(2026)

    def make_foot_kernel(seed_off: int, brighten: float = 1.0) -> np.ndarray:
        dur = 0.052
        ln = int(round(dur * SAMPLE_RATE))
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        # Layer 1: Elastomer/wood treadmill deck impact thud
        f_thud = 56.0 + (79.0 * brighten) * np.exp(-lt * 88.0)
        thud = 0.72 * np.sin(2.0 * math.pi * np.cumsum(f_thud) / SAMPLE_RATE) * np.exp(-lt * 46.0)
        # Layer 2: Shoe midsole snap
        f_mid = 390.0 + 170.0 * brighten * np.exp(-lt * 135.0)
        mid = 0.24 * np.sin(2.0 * math.pi * np.cumsum(f_mid) / SAMPLE_RATE) * np.exp(-lt * 115.0)
        # Layer 3: Bandpassed 1.5-4.4 kHz rubber-on-belt scuff (2-stage heel + toe snap!)
        r_loc = np.random.RandomState(seed_off)
        nz = r_loc.normal(0.0, 1.0, ln).astype(np.float32)
        freqs_k = np.fft.rfftfreq(ln, d=1.0 / SAMPLE_RATE)
        bp = np.exp(-0.5 * ((freqs_k - 2550.0) / 950.0) ** 2).astype(np.float32)
        scuff_raw = np.fft.irfft(np.fft.rfft(nz) * bp, n=ln).astype(np.float32)
        scuff_env = (np.exp(-lt * 120.0) + 0.55 * np.exp(-((lt - 0.014) / 0.006) ** 2)).astype(np.float32)
        scuff = 0.58 * (scuff_raw / max(1e-4, float(np.std(scuff_raw)))) * 0.26 * scuff_env
        k = (thud + mid + scuff) * np.minimum(1.0, lt / 0.002)
        k[-48:] *= np.linspace(1.0, 0.0, 48, dtype=np.float32)
        return k.astype(np.float32)

    k_left = make_foot_kernel(101, 1.00)
    k_right = make_foot_kernel(202, 1.04)
    k_len = len(k_left)

    # Walk primary runner cadence synced to race intensity (0s -> t_sawe_finish + 0.4s)
    ts = 0.03
    step_idx = 0
    t_steps_end = min(total_samples / SAMPLE_RATE - 0.35, tr["t_sawe_finish"] + 0.85)
    while ts < t_steps_end:
        # Real marathon WR cadence (~3.15 steps/s = 189 spm) boosting to 3.45 steps/s in final kick!
        if ts < tr["t_blowout"]:
            cad = 3.20
            gain = 0.36  # Two athletes locked step side-by-side (YOU + elites!)
        elif ts < tr["t_wall"]:
            cad = 3.12
            gain = 0.28
        elif ts < tr["t_sawe_kick"]:
            cad = 3.24
            gain = 0.31
        elif ts <= tr["t_sawe_finish"]:
            cad = 3.44
            gain = 0.35
        else:
            cad = 2.95
            gain = 0.20 * max(0.0, 1.0 - (ts - tr["t_sawe_finish"]) / 0.9)

        # Clear space for the human gasp pocket
        if tr["t_gasp_pocket"] - 0.02 <= ts <= tr["t_gasp_pocket"] + 0.60:
            gain *= 0.20

        jitter = rng.uniform(-0.007, 0.007)
        i0 = int(round((ts + jitter) * SAMPLE_RATE))
        if 0 <= i0 and i0 + k_len < total_samples:
            kern = (k_left if step_idx % 2 == 0 else k_right) * (gain * rng.uniform(0.92, 1.08))
            pan = 0.38 if step_idx % 2 == 0 else 0.62
            bed[0, i0 : i0 + k_len] += kern * (1.0 - pan + 0.24)
            bed[1, i0 : i0 + k_len] += kern * (pan + 0.24)

        # Secondary subtle offset runner step during intense multi-runner packs (Beat 0-1 & Wall surge)
        if (ts < tr["t_blowout"] or tr["t_wall"] <= ts <= tr["t_sawe_finish"]) and not (tr["t_gasp_pocket"] - 0.02 <= ts <= tr["t_gasp_pocket"] + 0.60):
            i_off = int(round((ts + 0.145 + rng.uniform(-0.01, 0.01)) * SAMPLE_RATE))
            if 0 <= i_off and i_off + k_len < total_samples:
                k2 = k_right * (gain * 0.48)
                bed[0, i_off : i_off + k_len] += k2 * 0.62
                bed[1, i_off : i_off + k_len] += k2 * 0.74

        ts += 1.0 / cad
        step_idx += 1

    # Subtle continuous mechanical treadmill belt whir (360-950 Hz) fading slightly after YOU stops
    wn = rng.normal(0.0, 1.0, total_samples).astype(np.float32)
    f_w = np.fft.rfftfreq(total_samples, d=1.0 / SAMPLE_RATE)
    belt_bp = np.exp(-0.5 * ((f_w - 640.0) / 220.0) ** 2).astype(np.float32)
    whir = np.fft.irfft(np.fft.rfft(wn) * belt_bp, n=total_samples).astype(np.float32)
    whir /= max(1e-4, float(np.std(whir)))
    t_arr = np.arange(total_samples, dtype=np.float32) / SAMPLE_RATE
    roller_mod = 0.75 + 0.25 * np.sin(2.0 * math.pi * 6.4 * t_arr)
    whir_gain = np.where(t_arr < tr["t_race_end"], 0.020, 0.007).astype(np.float32) * roller_mod
    bed[0] += whir * whir_gain
    bed[1] += whir * whir_gain

    # Rubber shoe skid screech + belt slip thud when YOU loses footing at t_blowout
    sk_dur = 0.28
    sk_n = int(round(sk_dur * SAMPLE_RATE))
    i_sk = int(round(tr["t_blowout"] * SAMPLE_RATE))
    if 0 <= i_sk and i_sk + sk_n < total_samples:
        lt_s = np.linspace(0.0, sk_dur, sk_n, dtype=np.float32)
        f_sk = 1850.0 * ((460.0 / 1850.0) ** (lt_s / sk_dur))
        nz_s = rng.normal(0.0, 1.0, sk_n).astype(np.float32)
        skid = (0.55 * np.sin(2.0 * math.pi * np.cumsum(f_sk) / SAMPLE_RATE) + 0.45 * np.sin(2.0 * math.pi * 1.48 * np.cumsum(f_sk) / SAMPLE_RATE) * nz_s)
        sk_env = np.minimum(1.0, lt_s / 0.012) * np.exp(-lt_s * 11.0)
        bed[0, i_sk : i_sk + sk_n] += (skid * sk_env * 0.22).astype(np.float32)
        bed[1, i_sk : i_sk + sk_n] += (skid * sk_env * 0.14).astype(np.float32)

    # Smart duck: boost footsteps cleanly into the Beat 0->1 step spotlight, tuck under Andrew's voice
    win_r = int(0.14 * SAMPLE_RATE)
    ker_r = np.ones(win_r, dtype=np.float32) / win_r
    sv_r = np.convolve(voice_env, ker_r, mode="same")
    duck_r = np.where(sv_r > 0.012, 0.44, 1.58).astype(np.float32)
    bed *= np.convolve(duck_r, ker_r, mode="same")
    return bed.astype(np.float32)


def _synthesize_evolving_score(total_samples: int, tr: dict, voice_env: np.ndarray) -> np.ndarray:
    """
    4-Act 136 BPM Stadium Runner's Score:
      - Act I (0 -> t_b1_end): Tight stadium pulse kick + warm off-beat low-pass sawtooth bass + 16th shaker
      - Act II (t_b1_end -> t_wall): Heartbeat double-kick tension + stereo ping-pong arp + Wall sweep riser
      - Act III (t_wall -> t_sub2 - 0.28): Four-on-floor overdrive + ascending synth arp + pre-shatter riser
      - Climax Drop [t_sub2 - 0.28, t_sub2 + 0.01]: TOTAL MUSIC CUT for gasp + glass smash contrast!
      - Act IV (t_sub2 -> end): Euphoric 5-voice stereo detuned D-Major victory supersaw + driving anthem beat
    """
    n = total_samples
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    rng = np.random.RandomState(136)

    bpm = 136.0
    beat_dur = 60.0 / bpm            # 0.44118s
    bar_dur = beat_dur * 4.0         # 1.7647s
    sixteenth = beat_dur / 4.0

    # 1. Musical Chord Progression (Act I-III: Dm-Bb-C-A | Act IV: D-A-Bm-G Major Anthem!)
    is_act4 = t >= tr["t_sub2"]
    bar_idx = np.floor(t / bar_dur).astype(int) % 4
    bass_minor = np.select([bar_idx == 0, bar_idx == 1, bar_idx == 2], [73.42, 58.27, 65.41], default=55.00)
    bass_major = np.select([bar_idx == 0, bar_idx == 1, bar_idx == 2], [73.42, 55.00, 61.74], default=49.00)
    bass_f = np.where(is_act4, bass_major, bass_minor)

    # Warm low-pass harmonic bassline pulsing cleanly on 8th-note offbeats
    ph_b = 2.0 * math.pi * np.cumsum(bass_f) / SAMPLE_RATE
    bright_act = np.select([t < tr["t_b1_end"], t < tr["t_wall"], t < tr["t_sub2"]], [0.24, 0.38, 0.58], default=0.68)
    bass_wave = 0.58 * np.sin(ph_b) + 0.30 * bright_act * np.sin(2.0 * ph_b) + 0.14 * bright_act * np.sin(3.0 * ph_b)
    eighth_t = t % (0.5 * beat_dur)
    bass_env = np.where((t % beat_dur) < 0.08, 0.35, 1.0) * np.exp(-eighth_t * 6.5)
    bass_sig = (bass_wave * bass_env * 0.32).astype(np.float32)

    # 2. Vectorized Kick Engine (Quarter-note Acts I/III/IV + Lub-Dub Heartbeat in Act II!)
    kick = np.zeros(n, dtype=np.float32)

    def trigger_kicks(kick_times: list[float], punch: float = 0.42):
        k_dur = 0.19
        k_n = int(round(k_dur * SAMPLE_RATE))
        lt = np.linspace(0.0, k_dur, k_n, dtype=np.float32)
        fk = 46.0 + 96.0 * np.exp(-lt * 46.0)
        kw = (np.sin(2.0 * math.pi * np.cumsum(fk) / SAMPLE_RATE) * np.exp(-lt * 16.5) + 0.20 * np.sin(2.0 * math.pi * 1900.0 * lt) * np.exp(-lt * 260.0)) * punch
        kw[:48] *= np.linspace(0.0, 1.0, 48, dtype=np.float32)
        for kt in kick_times:
            i0 = int(round(kt * SAMPLE_RATE))
            if 0 <= i0 and i0 + k_n < n:
                kick[i0 : i0 + k_n] += kw

    k_times = []
    cur_t = 0.04
    total_dur_s = n / SAMPLE_RATE
    b_idx = 0
    while cur_t < total_dur_s - 0.45:
        if tr["t_b1_end"] <= cur_t < tr["t_wall"]:
            # Heartbeat lub-dub every 2 beats for halfway tension!
            if b_idx % 2 == 0:
                k_times.append(cur_t)
                k_times.append(cur_t + 0.17)
        elif not (tr["t_sub2"] - 0.32 <= cur_t <= tr["t_sub2"] + 0.02):
            k_times.append(cur_t)
        cur_t += beat_dur
        b_idx += 1
    trigger_kicks(k_times, punch=0.42)

    # 3. 16th-Note Track Shaker / Hi-Hat Groove
    hats = np.zeros(n, dtype=np.float32)
    h_dur = 0.036
    h_n = int(round(h_dur * SAMPLE_RATE))
    ht = np.linspace(0.0, h_dur, h_n, dtype=np.float32)
    hnz = rng.normal(0.0, 1.0, h_n).astype(np.float32)
    hnz = np.diff(hnz, prepend=hnz[0])
    hnz = np.diff(hnz, prepend=hnz[0])  # crisp high-pass air sparkle
    hnz /= max(1e-4, float(np.std(hnz)))
    h_kern = hnz * np.exp(-ht * 95.0)
    st = 0.04
    si = 0
    while st < total_dur_s - 0.45:
        if not (tr["t_sub2"] - 0.32 <= st <= tr["t_sub2"] + 0.02):
            amp_h = 0.026 if (si % 4 == 2) else 0.014
            if st >= tr["t_wall"]:
                amp_h *= 1.45
            i0 = int(round(st * SAMPLE_RATE))
            if 0 <= i0 and i0 + h_n < n:
                hats[i0 : i0 + h_n] += h_kern * amp_h
        st += sixteenth
        si += 1

    # 4. Stereo Ping-Pong Pluck Arpeggio (Act II & Act III)
    arp_l = np.zeros(n, dtype=np.float32)
    arp_r = np.zeros(n, dtype=np.float32)
    arp_notes_m = [293.66, 349.23, 440.00, 587.33]  # D4 F4 A4 D5
    arp_dur = 0.14
    arp_n = int(round(arp_dur * SAMPLE_RATE))
    at = np.linspace(0.0, arp_dur, arp_n, dtype=np.float32)
    ta = max(0.04, tr["t_b1_end"])
    ai = 0
    while ta < tr["t_sub2"] - 0.30:
        f_a = arp_notes_m[ai % 4] * (1.0 if ta < tr["t_wall"] else (1.0 if ai % 8 < 4 else 1.1892))
        aw = (0.65 * np.sin(2.0 * math.pi * f_a * at) + 0.25 * np.sin(2.0 * math.pi * 2.0 * f_a * at)) * np.exp(-at * 22.0) * 0.11
        aw[:24] *= np.linspace(0.0, 1.0, 24, dtype=np.float32)
        pan = 0.24 if ai % 2 == 0 else 0.76
        i0 = int(round(ta * SAMPLE_RATE))
        if 0 <= i0 and i0 + arp_n < n:
            arp_l[i0 : i0 + arp_n] += aw * (1.0 - pan + 0.15)
            arp_r[i0 : i0 + arp_n] += aw * (pan + 0.15)
        ta += 0.5 * beat_dur
        ai += 1

    # 5. Act IV 5-Voice Stereo Detuned D-Major Victory Supersaw Pad (t_sub2 -> end)
    sup_l = np.zeros(n, dtype=np.float32)
    sup_r = np.zeros(n, dtype=np.float32)
    i_s2 = max(0, int(round(tr["t_sub2"] * SAMPLE_RATE)))
    if i_s2 < n - 100:
        t_v = np.arange(n - i_s2, dtype=np.float64) / SAMPLE_RATE
        bar_v = np.floor((t[i_s2:]) / bar_dur).astype(int) % 4
        # Lush open stadium D Major / A / Bm / G triads
        c1 = np.select([bar_v == 0, bar_v == 1, bar_v == 2], [293.66, 220.00, 246.94], default=196.00)
        c2 = np.select([bar_v == 0, bar_v == 1, bar_v == 2], [369.99, 277.18, 293.66], default=246.94)
        c3 = np.select([bar_v == 0, bar_v == 1, bar_v == 2], [440.00, 329.63, 369.99], default=293.66)
        detunes = [0.994, 0.9975, 1.0, 1.0025, 1.006]
        for fc in (c1, c2, c3):
            for di_idx, dt_r in enumerate(detunes):
                ph_s = 2.0 * math.pi * np.cumsum(fc * dt_r) / SAMPLE_RATE
                tone_s = (0.65 * np.sin(ph_s) + 0.22 * np.sin(2.0 * ph_s) + 0.08 * np.sin(3.0 * ph_s)).astype(np.float32)
                w_l = 0.020 if di_idx % 2 == 0 else 0.012
                w_r = 0.020 if di_idx % 2 == 1 else 0.012
                sup_l[i_s2:] += tone_s * w_l
                sup_r[i_s2:] += tone_s * w_r
        # Clean swell entry on the Sub-2 barrier drop
        swell = np.minimum(1.0, t_v / 0.14).astype(np.float32)
        sup_l[i_s2:] *= swell
        sup_r[i_s2:] *= swell

    # 6. Pre-Wall & Pre-Sub2 Upward Risers + Dramatic 0.30s Pre-Shatter Silence Cut!
    riser = np.zeros(n, dtype=np.float32)
    for t_end_r, r_len, r_gain in [(tr["t_wall"], 1.35, 0.070), (tr["t_sub2"] - 0.28, 1.45, 0.095)]:
        i_r1 = int(round(t_end_r * SAMPLE_RATE))
        i_r0 = max(0, i_r1 - int(round(r_len * SAMPLE_RATE)))
        if i_r1 > i_r0 + 100 and i_r1 < n:
            u_r = np.linspace(0.0, 1.0, i_r1 - i_r0, dtype=np.float32)
            f_r = 260.0 * ((1480.0 / 260.0) ** (u_r ** 1.4))
            nz_r = rng.normal(0.0, 1.0, i_r1 - i_r0).astype(np.float32)
            rw = (0.45 * np.sin(2.0 * math.pi * np.cumsum(f_r) / SAMPLE_RATE) + 0.35 * nz_r * (u_r ** 1.5)) * (u_r ** 1.6) * r_gain
            riser[i_r0:i_r1] += rw.astype(np.float32)

    music = np.vstack([
        (bass_sig + kick + hats + arp_l + sup_l + riser).astype(np.float32),
        (bass_sig + kick + hats + arp_r + sup_r + riser).astype(np.float32),
    ])

    # Pre-Shatter Music Mute Pocket [t_sub2 - 0.30, t_sub2 + 0.01] for huge cinematic contrast!
    m0 = max(0, int(round((tr["t_sub2"] - 0.30) * SAMPLE_RATE)))
    m1 = min(n, int(round((tr["t_sub2"] + 0.01) * SAMPLE_RATE)))
    if m1 > m0 + 400:
        fade_m = min(720, (m1 - m0) // 4)
        music[:, m0:m1] = 0.0
        m_f0 = max(0, m0 - fade_m)
        music[:, m_f0:m0] *= np.linspace(1.0, 0.0, m0 - m_f0, dtype=np.float32)

    # Smooth Anti-Pumping Envelope Follower Ducking + Extra Gasp Pocket Clearance
    win_m = int(0.75 * SAMPLE_RATE)
    ker_m = np.ones(win_m, dtype=np.float32) / win_m
    smooth_v = np.convolve(voice_env, ker_m, mode="same")
    duck = np.where(smooth_v > 0.012, 0.20, 0.48).astype(np.float32)
    # Duck music deeper in gasp pocket [t_gasp_pocket - 0.08 .. +0.62] so human gasp/pant shines!
    g0 = max(0, int(round((tr["t_gasp_pocket"] - 0.08) * SAMPLE_RATE)))
    g1 = min(n, int(round((tr["t_gasp_pocket"] + 0.62) * SAMPLE_RATE)))
    duck[g0:g1] = np.minimum(duck[g0:g1], 0.14)
    music *= np.convolve(duck, np.ones(int(0.18 * SAMPLE_RATE), dtype=np.float32) / int(0.18 * SAMPLE_RATE), mode="same")

    fade_out_n = min(int(0.35 * SAMPLE_RATE), n)
    music[:, -fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)
    return music.astype(np.float32)


def synthesize_music_and_sfx(
    voice: np.ndarray,
    tr: dict,
    _footstep_sfx: list[tuple[float, int, float]],
) -> np.ndarray:
    n = voice.shape[1]
    v_env = np.abs(voice).max(axis=0)

    music = _synthesize_evolving_score(n, tr, v_env)
    running_bed = _synthesize_running_bed(n, tr, v_env)
    sfx = np.zeros_like(voice)

    def place_clip(clip: np.ndarray, ts: float, gain: float, pan: float = 0.5):
        i0 = int(round(ts * SAMPLE_RATE))
        ln = len(clip)
        if i0 < 0 or i0 + ln >= n:
            return
        sfx[0, i0 : i0 + ln] += clip * (gain * (1.15 - 0.5 * pan))
        sfx[1, i0 : i0 + ln] += clip * (gain * (0.65 + 0.5 * pan))

    def add_tone(ts: float, f: float, amp: float, pan: float, dur: float = 0.08, decay: float = 44.0):
        i0 = int(round(ts * SAMPLE_RATE))
        ln = int(round(dur * SAMPLE_RATE))
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.35 * amp * np.sin(2.0 * math.pi * (2.0 * f) * lt)) * np.exp(-lt * decay)
        sfx[0, i0 : i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (w * pan).astype(np.float32)

    def add_shatter(ts: float, pan: float, gain: float = 1.0):
        i0 = int(round(ts * SAMPLE_RATE))
        dur = 0.34
        ln = int(round(dur * SAMPLE_RATE))
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 112.0 * ((36.0 / 112.0) ** (lt / dur))
        sub = 0.28 * gain * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 11.5)
        rng = np.random.RandomState(int(ts * 1000) & 0xFFFF)
        noise = rng.normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(noise, prepend=noise[0])
        glass = (0.11 * hp + 0.07 * np.sin(2.0 * math.pi * 2420.0 * lt) + 0.055 * np.sin(2.0 * math.pi * 3480.0 * lt)) * gain * np.exp(-lt * 13.0)
        w = (sub + glass).astype(np.float32)
        sfx[0, i0 : i0 + ln] += w * (1.0 - 0.5 * (pan - 0.5))
        sfx[1, i0 : i0 + ln] += w * (1.0 + 0.5 * (pan - 0.5))

    # --- Vocal-Tract Human Gasps & Exhausted Double Panting ---
    gasp_main = _synthesize_gasp_clip("inhale_gasp", 0.33, 701)
    pant_1 = _synthesize_gasp_clip("exhale_pant", 0.19, 702)
    pant_2 = _synthesize_gasp_clip("exhale_pant", 0.17, 703)
    gasp_shock = _synthesize_gasp_clip("suspense_inhale", 0.28, 704)

    # 1) Subtle initial intake gasp right on YOU blowout ("gas")
    place_clip(gasp_main[: int(0.18 * SAMPLE_RATE)], tr["t_blowout"] + 0.02, gain=0.28, pan=0.35)
    # 2) Clear open spotlight: Gasp ("HAAAH!") + Double Pant ("huh!... huh!") after "single lap."
    gp = tr["t_gasp_pocket"]
    place_clip(gasp_main, gp, gain=0.62, pan=0.36)
    place_clip(pant_1, gp + 0.29, gain=0.52, pan=0.38)
    place_clip(pant_2, gp + 0.48, gain=0.44, pan=0.40)
    # 3) Suspense intake gasp inside 0.30s music cut right before "shattering"!
    place_clip(gasp_shock, tr["t_sub2"] - 0.29, gain=0.56, pan=0.58)

    # Impact shatters + triumphant major-chord bell chime on Sub-2 break
    add_shatter(tr["t_wall"], 0.65, gain=1.02)
    add_shatter(tr["t_sub2"], 0.70, gain=1.28)
    for q, f_ch in enumerate([587.33, 739.99, 880.00, 1174.66]):  # D5 F#5 A5 D6 bright triumph chime!
        add_tone(tr["t_sub2"] + 0.05 + q * 0.045, f_ch, 0.080, 0.72, dur=0.52, decay=7.5)

    mix = np.tanh((voice * 1.15 + music + running_bed + sfx) * 0.94).astype(np.float32)
    return mix


# ---------------------------------------------------------------------------
# Frame Renderer (5-Deck Side-View Live Treadmill + Vertical 2:00:00 Laser)
# ---------------------------------------------------------------------------
def build_static_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))

    draw.rectangle((0, 0, WIDTH // 2, 10), fill=GOLD_HI)
    draw.rectangle((WIDTH // 2, 0, WIDTH, 10), fill=CYAN_CONN)
    draw.rectangle((0, HEIGHT - 10, WIDTH // 2, HEIGHT), fill=GOLD_HI)
    draw.rectangle((WIDTH // 2, HEIGHT - 10, WIDTH, HEIGHT), fill=CYAN_CONN)

    draw.text((WIDTH // 2, 20), "MOVINGDATA · WORLD ATHLETICS MARATHON DATA", font=get_font(FONT_MONO, 18), fill=GOLD_HI, anchor="ma")
    f_h1 = fit_font(draw, "YOU VS. 2-HOUR MARATHON PACE", FONT_BOLD, WIDTH - 64, 48, min_size=34)
    draw.text((WIDTH // 2, 48), "YOU VS. 2-HOUR MARATHON PACE", font=f_h1, fill=TEXT_WHITE, anchor="ma")

    f_foot = get_font(FONT_MONO, 15)
    draw.text((DECK_X0 + DECK_W // 2, 1690), "SOURCE: WORLD ATHLETICS CHICAGO '23 & LONDON '26 · 42.195 KM SPLITS", font=f_foot, fill=TEXT_DIM, anchor="ma")
    return img


STATIC_BG = build_static_bg()


def draw_subtitle_pill(draw: ImageDraw.ImageDraw, t: float, text: str, word_timings: list[dict]):
    box = (46, 172, 976, 234)
    draw_rrect(draw, box, r=16, fill=(14, 21, 40), outline=(54, 76, 122), width=2)
    f_sub = get_font(FONT_BOLD, 27)
    tokens = text.split()

    red_kw = {"gas", "out", "single", "lap", "wall", "hit", "behind", "slower", "max", "quit", "short", "slow", "maxes"}
    gold_kw = {"world", "record", "sawe", "sabastian", "two-hour", "shattering", "barrier", "hundred", "sprint", "laps", "faster", "send", "friend", "last"}
    cyan_kw = {"survive", "minute", "kiptum", "kelvin", "surged", "kicked", "halfway", "pace", "belt", "former", "line"}

    word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in tokens]
    space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
    total_w = sum(word_widths) - space_trim
    if total_w > (930 - 36):
        f_sub = get_font(FONT_BOLD, 22)
        word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in tokens]
        space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
        total_w = sum(word_widths) - space_trim

    cx = 46 + (930 - total_w) // 2
    cy = 188 if f_sub.size >= 26 else 191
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


def spotlight_set(t: float, tr: dict) -> set[str]:
    if t < tr["t_b0_end"]:
        return {"you_sprint_400m", "sawe_2026_wr"}
    if t < tr["t_avg"]:
        return {"you_sprint_400m"}
    if t < tr["t_b1_end"]:
        return {"avg_marathoner"}
    if t < tr["t_kiptum"]:
        return {"gym_treadmill_max"}
    if t < tr["t_b2_end"]:
        return {"kiptum_2023_wr"}
    if t < tr["t_sawe_finish"]:
        return {"sawe_2026_wr"}
    if t < tr["t_recap_avg"]:
        return {"you_sprint_400m", "sawe_2026_wr"}
    if t < tr["t_recap_sawe"]:
        return {"you_sprint_400m", "avg_marathoner", "sawe_2026_wr"}
    if t < tr["t_end_shift"]:
        return {"you_sprint_400m", "avg_marathoner", "sawe_2026_wr"}
    return {c["id"] for c in DECK_DEFS}


def draw_dashed_v(draw: ImageDraw.ImageDraw, x: int, y0: int, y1: int, col, width: int = 3, dash: int = 10, gap: int = 7):
    y = y0
    while y < y1:
        draw.line((x, y, x, min(y1, y + dash)), fill=col, width=width)
        y += dash + gap


def render_frame(
    t: float,
    tr: dict,
    phases_now: dict[str, float],
    shards_now: list[tuple],
    sparks_now: list[tuple],
    shake_xy: tuple[int, int],
    active_sub: str,
    sub_words: list[dict],
) -> np.ndarray:
    img = STATIC_BG.copy()
    draw = ImageDraw.Draw(img)

    spots = spotlight_set(t, tr)
    t_race = race_time_at(t, tr)

    states = {c["id"]: state_at_race_time(c["id"], t_race) for c in DECK_DEFS}
    sawe_dist, sawe_spd, sawe_done = states["sawe_2026_wr"]
    wall_shattered = t >= tr["t_wall"]
    sub2_shattered = t >= tr["t_sub2"]

    # 1. Dynamic Milestone Banner + Live Marathon Race Clock (x = 46..976)
    m_txt, m_col = milestone_at(t, tr)
    draw_rrect(draw, (46, 108, 724, 162), r=14, fill=(15, 23, 44), outline=m_col, width=2)
    f_mile = fit_font(draw, m_txt, FONT_BOLD, 650, 21, min_size=15)
    draw.text((385, 135), m_txt, font=f_mile, fill=m_col, anchor="mm")

    draw_rrect(draw, (736, 108, 976, 162), r=14, fill=(28, 22, 10), outline=GOLD_HI, width=2)
    draw.text((856, 135), fmt_hms(t_race), font=get_font(FONT_MONO, 32), fill=GOLD_HI, anchor="mm")

    # 2. Burned-In Muted Captions (Frame 0 populated)
    draw_subtitle_pill(draw, t, active_sub or NARRATION_BEATS[0], sub_words)

    # 3. Linear Course & Lap Progress Strip (y = 244..286, x = 46..976)
    draw_rrect(draw, (46, 244, 976, 286), r=12, fill=(12, 19, 36), outline=(44, 62, 102), width=1)
    bar_x0, bar_x1 = 62, 594
    draw_rrect(draw, (bar_x0, 257, bar_x1, 273), r=7, fill=(20, 30, 54), outline=(48, 68, 108), width=1)
    prog_u = clamp(sawe_dist / 42.195)
    fill_x1 = max(bar_x0 + 8, int(round(bar_x0 + (bar_x1 - bar_x0) * prog_u)))
    draw_rrect(draw, (bar_x0, 257, fill_x1, 273), r=7, fill=GOLD_HI if sub2_shattered else CYAN_CONN)
    for km_m, mc in [(21.1, CYAN_CAP), (30.0, CRIMSON_HI)]:
        mx = int(round(bar_x0 + (bar_x1 - bar_x0) * (km_m / 42.195)))
        draw.line((mx, 254, mx, 276), fill=mc, width=2)

    laps_done = max(1, min(105, int(round(sawe_dist / 0.40))))
    draw.text((612, 265), f"{sawe_dist:4.1f}/42.2 KM", font=get_font(FONT_MONO, 19), fill=CYAN_CAP, anchor="lm")
    draw.text((960, 265), f"LAP {laps_done}/105", font=get_font(FONT_BOLD, 20), fill=GOLD_HI if sub2_shattered else TEXT_WHITE, anchor="rm")

    # 4. Vertical 2:00:00 Pace Laser Header Pill (y = 294..326)
    draw_rrect(draw, (X_LASER - 134, 294, X_LASER + 134, 326), r=9, fill=(32, 24, 10), outline=GOLD_HI, width=2)
    draw.text((X_LASER, 310), "2:00:00 PACE · 21.1 KM/H", font=get_font(FONT_BOLD, 17), fill=GOLD_CAP, anchor="mm")

    sx_sh, sy_sh = shake_xy

    # 5. Render 5 Full-Width Horizontal Live Treadmill / Track Decks
    for di, c in enumerate(DECK_DEFS):
        cid = c["id"]
        dy0 = DECK_T0 + di * DECK_STEP + sy_sh
        dy1 = dy0 + DECK_H
        dx0 = DECK_X0 + sx_sh
        dx1 = DECK_X1 + sx_sh
        belt_x0 = dx0 + 18
        belt_x1 = dx1 - 18
        belt_y = dy0 + 194

        dist_k, spd_k, done_k = states[cid]
        is_spot = cid in spots
        is_exh = (cid == "you_sprint_400m") and (t >= tr["t_blowout"])

        # Deck outer shell + bright left indicator strip on active ladder rung
        shell_fill = (14, 22, 42) if is_spot else (9, 13, 25)
        shell_out = c["accent"] if is_spot else (30, 42, 68)
        draw_rrect(draw, (dx0, dy0, dx1, dy1), r=16, fill=shell_fill, outline=shell_out, width=3 if is_spot else 1)
        if is_spot:
            draw_rrect(draw, (dx0 + 3, dy0 + 14, dx0 + 10, dy1 - 14), r=3, fill=c["accent"])

        # Sub-2 zone golden subtle shading right of X_LASER on Sawe & Kiptum decks
        if cid in ("sawe_2026_wr", "kiptum_2023_wr"):
            draw.rectangle((X_LASER + sx_sh, dy0 + 54, belt_x1, belt_y - 2), fill=(18, 22, 34))

        # Belt track bed + mechanical rollers + leftward-scrolling slats (frozen when YOU is stopped!)
        draw_rrect(draw, (belt_x0, belt_y, belt_x1, belt_y + 22), r=11, fill=(22, 30, 50), outline=c["lo"] if is_spot else blend(c["lo"], BG_TOP, 0.45), width=2)
        belt_scroll_spd = 0.0 if is_exh else (110.0 if (done_k and cid == "sawe_2026_wr") else max(28.0, spd_k * 12.5))
        slat_offset = (t * belt_scroll_spd + di * 19.0) % 52.0
        slat_col = blend(c["accent"], (32, 44, 72), 0.35 if is_spot else 0.65)
        for sl_x in range(int(belt_x1 - 18 - slat_offset), int(belt_x0 + 18), -52):
            draw.polygon([
                (sl_x + 8, belt_y + 4), (sl_x - 4, belt_y + 11),
                (sl_x + 8, belt_y + 18), (sl_x + 15, belt_y + 18),
                (sl_x + 3, belt_y + 11), (sl_x + 15, belt_y + 4),
            ], fill=slat_col)
        # Mechanical rollers at left & right belt ends
        draw.ellipse((belt_x0 + 2, belt_y + 2, belt_x0 + 20, belt_y + 20), fill=(52, 66, 96), outline=c["accent"] if is_spot else blend(c["accent"], BG_TOP, 0.45), width=2)
        draw.ellipse((belt_x1 - 20, belt_y + 2, belt_x1 - 2, belt_y + 20), fill=(52, 66, 96), outline=c["accent"] if is_spot else blend(c["accent"], BG_TOP, 0.45), width=2)

        # Commercial gym treadmill upright & handrail on Deck 2
        if cid == "gym_treadmill_max":
            draw_treadmill_console(draw, belt_x1, belt_y, c["accent"], overloaded=(t >= tr["t_gym_max"]))

        # Linear true 0 -> 42.2 KM distance bar along bottom edge of each deck (shows exact marathon share!)
        pb_x0, pb_x1 = belt_x0, belt_x1 - 175
        pb_y0, pb_y1 = dy1 - 22, dy1 - 10
        draw_rrect(draw, (pb_x0, pb_y0, pb_x1, pb_y1), r=5, fill=(16, 24, 42), outline=(42, 58, 92), width=1)
        f_u = clamp(dist_k / 42.195)
        fx1 = max(pb_x0 + 6, int(round(pb_x0 + (pb_x1 - pb_x0) * f_u)))
        draw_rrect(draw, (pb_x0, pb_y0, fx1, pb_y1), r=5, fill=c["accent"] if is_spot else blend(c["accent"], BG_TOP, 0.42))
        draw.text((belt_x1 - 4, pb_y0 + 6), f"{dist_k:4.1f} / 42.2 KM", font=get_font(FONT_MONO, 15), fill=c["cap"] if is_spot else blend(TEXT_SOFT, BG_TOP, 0.35), anchor="rm")

        # Deck Top Strip: Athlete Title (Left) + Tier Label (Middle) + Live Speed Readout (Right)
        draw.text((belt_x0 + 2, dy0 + 14), c["title"], font=get_font(FONT_BOLD, 24), fill=c["accent"] if is_spot else blend(TEXT_WHITE, BG_TOP, 0.44), anchor="la")
        draw.text((belt_x0 + 318, dy0 + 18), c["sub"], font=get_font(FONT_MONO, 15), fill=TEXT_SOFT if is_spot else blend(TEXT_DIM, BG_TOP, 0.25), anchor="la")

        if is_exh:
            spd_txt = "STOPPED · 0 KM/H"
            spd_bg, spd_bd, spd_tc = (40, 12, 20), CRIMSON_HI, CRIMSON_CAP
        elif cid == "sawe_2026_wr" and sawe_done:
            spd_txt = "FINISHED · 1:59:30"
            spd_bg, spd_bd, spd_tc = (38, 28, 8), GOLD_HI, GOLD_CAP
        elif cid == "kiptum_2023_wr" and done_k:
            spd_txt = "FINISHED · 2:00:35"
            spd_bg, spd_bd, spd_tc = (10, 32, 42), CYAN_CONN, CYAN_CAP
        elif cid == "gym_treadmill_max" and t >= tr["t_gym_max"]:
            spd_txt = "MAXED · 20.0 KM/H"
            spd_bg, spd_bd, spd_tc = (38, 24, 10), AMBER_HI, AMBER_CAP
        else:
            spd_txt = f"{spd_k:4.1f} KM/H"
            spd_bg, spd_bd, spd_tc = (12, 20, 38), c["accent"], c["cap"]

        f_sp = get_font(FONT_BOLD, 19)
        sp_w = min(228, max(136, draw.textbbox((0, 0), spd_txt, font=f_sp)[2] + 22))
        draw_rrect(draw, (belt_x1 - sp_w, dy0 + 10, belt_x1, dy0 + 46), r=9, fill=spd_bg, outline=spd_bd if is_spot else blend(spd_bd, BG_TOP, 0.54), width=2 if is_spot else 1)
        draw.text((belt_x1 - sp_w // 2, dy0 + 28), spd_txt, font=f_sp, fill=spd_tc if is_spot else blend(spd_tc, BG_TOP, 0.32), anchor="mm")

        # Vertical 2:00:00 Pace Laser inside deck (dashed in Deck 0 once Sawe shatters it!)
        xl = X_LASER + sx_sh
        if cid == "sawe_2026_wr" and sub2_shattered:
            draw_dashed_v(draw, xl, dy0 + 52, belt_y - 2, col=GOLD_HI, width=2, dash=7, gap=7)
        else:
            draw.line((xl, dy0 + 52, xl, belt_y - 2), fill=blend(GOLD_HI, BG_TOP, 0.25 if cid in ("sawe_2026_wr", "kiptum_2023_wr") else 0.55), width=3)

        # Sweeping 30 KM Wall line approaching Sawe alone prior to t_wall!
        if cid == "sawe_2026_wr" and (t_race >= 4400.0) and not wall_shattered:
            u_w = clamp((t - (tr["t_wall"] - 1.2)) / 1.2)
            dk_w, _, _ = states[cid]
            wx = int(round(runner_x_from_delta(delta_sec_vs_2hr(dk_w, t_race)) + 26 + (1.0 - u_w) * 190.0))
            if belt_x0 + 40 < wx < belt_x1 - 20:
                draw.line((wx, dy0 + 58, wx, belt_y - 4), fill=CRIMSON_HI, width=5)
                draw_rrect(draw, (wx - 54, dy0 + 58, wx + 54, dy0 + 84), r=6, fill=(44, 12, 22), outline=CRIMSON_HI, width=2)
                draw.text((wx, dy0 + 71), "30 KM WALL", font=get_font(FONT_BOLD, 14), fill=CRIMSON_CAP, anchor="mm")

        # Side-View Runner Position & Articulated Sprite
        rx = runner_x_at(cid, t, tr, t_race, dist_k, done_k) + sx_sh
        aft = 0.0
        if cid == "sawe_2026_wr" and t >= tr["t_sawe_kick"]:
            aft = 1.0
        elif cid == "kiptum_2023_wr" and t >= tr["t_kiptum_surge"]:
            aft = 0.7

        heave_val = 0.0
        if is_exh and tr["t_gasp_pocket"] <= t <= tr["t_gasp_pocket"] + 0.72:
            heave_val = 0.5 + 0.5 * math.sin((t - tr["t_gasp_pocket"]) * math.tau * 3.1)

        draw_side_runner(draw, rx, float(belt_y), phases_now[cid], spd_k, c["accent"], c["lo"], c["cap"], exhausted=is_exh, afterburner=aft, heave=heave_val)

        # Exhausted red pulsing rings above kneeling YOU
        if is_exh:
            for r_i in range(2):
                rp = ((t - tr["t_blowout"]) * 1.4 + r_i * 0.5) % 1.0
                rad = int(14 + 26 * rp)
                draw.ellipse((int(rx) - rad, belt_y - 54 - rad // 2, int(rx) + rad, belt_y - 54 + rad // 2), outline=blend(CRIMSON_CAP, (14, 22, 42), rp), width=2)

        # Gap arrow + status callout pill strictly avoiding runner body [rx-42, rx+42] & X_LASER
        d_sec = delta_at_finish_or_clock(cid, dist_k, t_race, done_k)

        if cid == "you_sprint_400m":
            if not is_exh:
                st_l1, st_l2 = "HOLDING PACE", f"STAMINA {int(clamp(1.0 - t_race / 68.0) * 100)}%"
            else:
                st_l1, st_l2 = "GASSED IN 1 LAP!", "STOPPED AT 0.4 KM (68s)"
        elif cid == "avg_marathoner":
            if done_k or sawe_done:
                st_l1, st_l2 = "NOT EVEN HALFWAY!", f"{dist_k:4.1f} / 42.2 KM AT 2:00"
            elif t >= tr["t_blowout"]:
                st_l1, st_l2 = "UNDER HALF SPEED", "9.2 KM/H STEADY JOG"
            else:
                st_l1, st_l2 = "STEADY MARATHON JOG", "9.2 KM/H PACE"
        elif cid == "gym_treadmill_max":
            if t >= tr["t_gym_max"]:
                gap_km = max(0.1, sawe_dist - dist_k)
                st_l1 = "BELT MAXED AT 20 KM/H"
                st_l2 = f"-{gap_km:.1f} KM BEHIND LEAD"
            else:
                st_l1, st_l2 = "FULL GYM SPEED", "20.0 KM/H CEILING"
        elif cid == "sawe_2026_wr":
            if sub2_shattered and sawe_done:
                st_l1, st_l2 = "1:59:30 WORLD RECORD!", "+30s PAST 2-HOUR BARRIER"
            elif sub2_shattered:
                st_l1, st_l2 = "SHATTERING 2:00:00!", "22.5 KM/H FINAL KICK"
            elif t >= tr["t_sawe_kick"]:
                st_l1, st_l2 = "KICKS PAST 22 KM/H!", "CLOSES ON 2:00 LASER"
            elif wall_shattered:
                st_l1, st_l2 = "SMASHES 30 KM WALL!", "SPEEDS UP PAST 21.5 KM/H"
            elif t >= tr["t_b2_end"]:
                st_l1, st_l2 = "APPROACHING 30 KM WALL", "NORMAL LEGS QUIT HERE"
            else:
                st_l1, st_l2 = "CHALLENGING 2:00:00", "~21 KM/H CRUISING"
        else:  # kiptum_2023_wr
            if done_k:
                st_l1, st_l2 = "FELL 35s SHORT (2:00:35)", "EVEN OLD WR MISSED 2:00"
            elif t >= tr["t_wall"]:
                st_l1, st_l2 = "STILL BEHIND 2-HR LINE", "SURGES, STILL SHORT"
            elif t >= tr["t_kiptum"] - 0.3 and abs(d_sec) > 4:
                st_l1, st_l2 = f"{int(abs(d_sec))}s BEHIND 2-HR LINE", "EVEN OLD WR TRAILS"
            else:
                st_l1, st_l2 = "FORMER WORLD RECORD", "2:00:35 PACE"

        f_s1 = get_font(FONT_BOLD, 18)
        f_s2 = get_font(FONT_MONO, 14)
        pw = max(210, min(338, max(draw.textbbox((0, 0), st_l1, font=f_s1)[2], draw.textbbox((0, 0), st_l2, font=f_s2)[2]) + 28))

        if rx >= 430:
            # Dock cleanly LEFT of runner AND left of X_LASER!
            px1 = int(min(rx - 50, xl - 16))
            px0 = max(belt_x0 + 4, px1 - pw)
        else:
            # Runner is far left: dock cleanly RIGHT of runner AND strictly left of X_LASER!
            px0 = int(rx + 50)
            px1 = min(xl - 16, px0 + pw)

        if px1 - px0 >= 140:
            py0, py1 = dy0 + 82, dy0 + 136
            pill_out = c["accent"] if is_spot else blend(c["accent"], BG_TOP, 0.56)
            pill_c1 = c["accent"] if is_spot else blend(c["accent"], BG_TOP, 0.38)
            pill_c2 = TEXT_WHITE if is_spot else blend(TEXT_WHITE, BG_TOP, 0.42)
            draw_rrect(draw, (px0, py0, px1, py1), r=10, fill=(11, 18, 36), outline=pill_out, width=2 if is_spot else 1)
            pcx = (px0 + px1) // 2
            draw.text((pcx, py0 + 17), st_l1, font=fit_font(draw, st_l1, FONT_BOLD, px1 - px0 - 16, 18, min_size=13), fill=pill_c1, anchor="mm")
            draw.text((pcx, py0 + 38), st_l2, font=fit_font(draw, st_l2, FONT_MONO, px1 - px0 - 16, 14, min_size=11), fill=pill_c2, anchor="mm")

        # Glowing gap bracket between runner & 2:00:00 laser
        show_gap_arrow = (
            (cid == "kiptum_2023_wr" and t >= tr["t_kiptum"] - 0.3 and -65 <= d_sec <= -10)
            or (cid == "sawe_2026_wr" and tr["t_b2_end"] <= t and not sub2_shattered and -65 <= d_sec <= -10)
        )
        if show_gap_arrow:
            gx0 = int(rx + 30)
            gx1 = int(xl - 4)
            gy_ar = belt_y - 36
            if gx1 - gx0 > 24:
                draw.line((gx0, gy_ar, gx1, gy_ar), fill=CRIMSON_HI, width=3)
                draw.polygon([(gx0, gy_ar), (gx0 + 10, gy_ar - 6), (gx0 + 10, gy_ar + 6)], fill=CRIMSON_HI)

    # 6. Sub-2 Shockwave Expanding Ring across Sawe Deck
    age_sub2 = t - tr["t_sub2"]
    if 0.0 <= age_sub2 <= 0.65:
        u_sw = age_sub2 / 0.65
        rad = int(16 + 240 * ease_out_cubic(u_sw))
        yc_s = DECK_T0 + DECK_IDX["sawe_2026_wr"] * DECK_STEP + 135 + sy_sh
        draw.ellipse((X_LASER + sx_sh - rad, yc_s - rad // 2, X_LASER + sx_sh + rad, yc_s + rad // 2), outline=blend(GOLD_CAP, BG_TOP, u_sw * 0.85), width=max(1, int(4 * (1.0 - u_sw))))

    # 7. Flying Barrier Shards & Sparks
    for shx, shy, ang, sz, scol, alpha in shards_now:
        pts = []
        for kv in range(3):
            va = ang + kv * 2.15 + (0.2 if kv == 1 else 0.0)
            rr = sz * (1.0 if kv == 0 else 0.68)
            pts.append((shx + sx_sh + rr * math.cos(va), shy + sy_sh + rr * math.sin(va)))
        draw.polygon(pts, fill=blend((16, 24, 44), scol, alpha), outline=TEXT_WHITE if alpha > 0.45 else None)

    for spx, spy, sa, scol in sparks_now:
        r = max(2, int(4.2 * sa))
        fc = blend((20, 28, 48), scol, sa)
        draw.ellipse((int(spx + sx_sh) - r, int(spy + sy_sh) - r, int(spx + sx_sh) + r, int(spy + sy_sh) + r), fill=fc)

    return np.asarray(img, dtype=np.uint8)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default="", help="'auto' or comma-separated seconds for fast PNG keyframes")
    ap.add_argument("--dump-keyframes", action="store_true", help="Also write 5 QA keyframes into scratch/")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if args.qa or args.dump_keyframes:
        SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    np.random.seed(42)

    print("[exp15-v4] Synthesizing Grade 3.91 natural +0% voiceover + spotlight gaps...")
    voice, beat_windows, beat_words, seg_windows, subtitles, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp15-v4] Duration {total_dur:.2f}s ({total_frames} frames); beats: " + ", ".join(f"{a:.1f}-{b:.1f}" for a, b in beat_windows))

    tr = build_triggers(beat_windows, beat_words, seg_windows, total_dur)

    print("[exp15-v4] Simulating 240 Hz articulated treadmill runners, breath puffs & shatters...")
    frame_phases, frame_shards, frame_sparks, frame_shake, footstep_sfx = simulate_physics(total_frames, tr)
    print(f"[exp15-v4] Simulated {len(footstep_sfx)} visual stride ticks | final hold = {total_dur - tr['t_race_end']:.2f}s")

    def sub_at(t: float) -> tuple[str, list[dict]]:
        for s0, s1, txt, wlist in subtitles:
            if s0 <= t <= s1:
                return txt, wlist
        return subtitles[0][2], subtitles[0][3]

    qa_targets = [
        ("v4_kf0_frame0.png", 0.07),
        ("v4_kf1_gasp_blowout.png", tr["t_gasp_pocket"] + 0.34),
        ("v4_kf2_kiptum_bridge.png", tr["t_kiptum"] + 0.65),
        ("v4_kf3_wall_sawe.png", tr["t_wall"] + 0.30),
        ("v4_kf4_sub2_finale.png", total_dur - 0.45),
    ]

    if args.qa:
        if args.qa.strip().lower() != "auto":
            qa_targets = [(f"v4_kf_t{float(x):05.2f}.png", float(x)) for x in args.qa.split(",") if x.strip()]
        for fname, tt in qa_targets:
            fi = min(total_frames - 1, max(0, int(round(tt * FPS))))
            ft = fi / FPS
            sub_txt, sub_w = sub_at(ft)
            rgb = render_frame(ft, tr, frame_phases[fi], frame_shards[fi], frame_sparks[fi], frame_shake[fi], sub_txt, sub_w)
            out_png = SCRATCH_DIR / fname
            Image.fromarray(rgb).save(out_png)
            print(f"  saved QA -> {out_png} (t={ft:.2f}s)")
        return

    print("[exp15-v4] Mixing 48 kHz stereo studio score + physical treadmill steps + formant gasp...")
    master_audio = synthesize_music_and_sfx(voice, tr, footstep_sfx)

    print(f"[exp15-v4] Encoding 1080x1920 H.264 + 48 kHz AAC -> {OUT_VIDEO} ...")
    container = av.open(str(OUT_VIDEO), mode="w")
    v_stream = container.add_stream("libx264", rate=FPS)
    v_stream.width = WIDTH
    v_stream.height = HEIGHT
    v_stream.pix_fmt = "yuv420p"
    v_stream.options = {"crf": "18", "preset": "medium", "profile": "high"}

    a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    a_stream.bit_rate = 192000

    kf_map = {}
    if args.dump_keyframes:
        for fname, tt in qa_targets:
            fi = min(total_frames - 1, max(0, int(round(tt * FPS))))
            kf_map[fi] = SCRATCH_DIR / fname

    for fi in range(total_frames):
        t = fi / FPS
        sub_txt, sub_w = sub_at(t)
        rgb = render_frame(t, tr, frame_phases[fi], frame_shards[fi], frame_sparks[fi], frame_shake[fi], sub_txt, sub_w)
        if fi in kf_map:
            Image.fromarray(rgb).save(kf_map[fi])
            print(f"  dumped keyframe -> {kf_map[fi]} (t={t:.2f}s)")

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
    print(f"[exp15-v4] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
