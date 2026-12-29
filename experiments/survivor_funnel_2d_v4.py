#!/usr/bin/env python3
"""
EXPERIMENT 2D v4 #2 — "How Rare Are You Among 8.3 Billion Humans?" [8B SURVIVOR #1]
1080x1920 @ 30fps | 48 kHz Stereo AAC | Warm Editorial Paper & Ink 2D Physics Elimination Funnel

Format Breakthroughs Integrated (LEARNINGS.md §7 — 2D v4):
  1. Hypnotic 2D Physics Survivor Funnel: 1,000 crisp dots (1 dot = 8.28M humans) pour from
     Frame 0 through 5 narrowing real-data filter gates while eliminated vermilion dots avalanche
     out the side chute and the Cobalt "YOU" dot survives down to the top 4% -> 1% twist.
  2. Cohesive Warm Editorial Paper & Ink Aesthetic (#F5F1E8 archival paper + carbon ink + vermilion
     + emerald + cobalt + highlighter yellow) matching Brain Test #1 for unmistakable grid identity.
  3. Recurring Minimalist 2D Mascot ("Stick-YOU") descending alongside the funnel and celebrating
     or reacting with shock at the 1% = 50% flight CO2 twist.
  4. Verified Primary-Source Data (experiments/data/survivor_funnel_8b_2026.csv):
     UN WPP 2024 / World Bank PIP 2026 (8.28B), ITU Facts & Figures (Nov 2026, 74% online),
     WHO/UNICEF JMP & World Bank SDG7 (57% all 4 basic utilities), Gossling & Humpe 2020
     (Global Environmental Change: 11% fly/yr, 4% international/yr, 1% cause 50% of flight CO2).
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import math
import time
from pathlib import Path

import av
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1080, 1920
FPS = 30
SAMPLE_RATE = 48000
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+0%"

ROOT = Path(__file__).resolve().parent.parent
DATA_CSV = ROOT / "experiments" / "data" / "survivor_funnel_8b_2026.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_survivor_funnel_2d_v4"
TTS_CACHE = ROOT / "experiments" / "tts_cache" / "survivor_funnel_v4"
OUT_VIDEO = OUT_DIR / "exp_survivor_funnel_2d_v4.mp4"
OUT_THUMB = OUT_DIR / "exp_survivor_funnel_2d_v4_thumbnail.jpg"

FONT_SERIF_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
FONT_SANS_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_SANS_REG = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
FONT_MONO_BOLD = "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"

# Cohesive Warm Editorial Paper & Ink Palette (shared with Brain Test #1)
C_PAPER = (245, 241, 232)
C_PAPER_CARD = (255, 253, 248)
C_GRID = (231, 224, 211)
C_INK = (20, 22, 25)
C_MUTED = (99, 94, 86)
C_RED = (220, 38, 38)
C_RED_SOFT = (254, 226, 226)
C_RED_DARK = (153, 27, 27)
C_GREEN = (22, 163, 74)
C_GREEN_DARK = (21, 128, 61)
C_COBALT = (29, 78, 216)
C_COBALT_LIGHT = (219, 234, 254)
C_YELLOW = (253, 224, 71)
C_AMBER = (217, 119, 6)
C_WHITE = (255, 255, 255)
C_DOT_ALIVE = (38, 43, 52)

# 7 tight beats (91 words total, ~30-32s runtime, Beat 0 = 9 words!)
NARRATION_BEATS = [
    "How many of these five gates do you survive?",
    "Each dot is eight million people. Just being online beats two billion still offline.",
    "Safe tap water, power, and clean cooking? Over three billion people drop right here.",
    "Now watch the cliff. Flew on a plane this year? Nearly nine in ten vanish.",
    "Flew internationally this year? Only four percent of Earth fits through this gap.",
    "Here's the wild twist. Just one percent of humanity causes half of all flight emissions.",
    "Drop your score out of five, and follow for Survivor Two.",
]

BEAT_GAPS_S = [0.22, 0.28, 0.28, 0.30, 0.30, 0.30, 0.0]


def load_verified_data() -> dict[int, dict[str, float | str]]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[int, dict[str, float | str]] = {}
    with DATA_CSV.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            g = int(r["gate"])
            rows[g] = {
                "label": r["label"],
                "sub_label": r["sub_label"],
                "survive_pct": float(r["survive_pct"]),
                "eliminated_billions": float(r["eliminated_billions"]),
                "survivors_billions": float(r["survivors_billions"]),
                "source": r["source"],
            }
    assert rows[0]["survive_pct"] == 100.0 and rows[0]["survivors_billions"] == 8.28
    assert rows[2]["survive_pct"] == 74.0
    assert rows[3]["survive_pct"] == 57.0
    assert rows[4]["survive_pct"] == 11.0
    assert rows[5]["survive_pct"] == 4.0
    assert rows[6]["survive_pct"] == 1.0
    return rows


_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(path, size)
    return _FONT_CACHE[key]


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return lo if v < lo else (hi if v > hi else v)


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float) -> float:
    t = clamp(t)
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((t - 1.0) ** 3) + c1 * ((t - 1.0) ** 2)


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    fnt: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int],
) -> tuple[int, int, int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    w = box[2] - box[0]
    h = box[3] - box[1]
    x = int(round(cx - w / 2 - box[0]))
    y = int(round(cy - h / 2 - box[1]))
    draw.text((x, y), text, font=fnt, fill=fill)
    return (x + box[0], y + box[1], x + box[2], y + box[3])


def draw_editorial_box(
    draw: ImageDraw.ImageDraw,
    rect: tuple[int, int, int, int],
    fill: tuple[int, int, int],
    outline: tuple[int, int, int] = C_INK,
    width: int = 4,
    radius: int = 24,
    shadow_offset: int = 10,
) -> None:
    x0, y0, x1, y1 = rect
    if shadow_offset > 0:
        draw.rounded_rectangle(
            (x0 + shadow_offset, y0 + shadow_offset, x1 + shadow_offset, y1 + shadow_offset),
            radius=radius,
            fill=C_INK,
        )
    draw.rounded_rectangle(rect, radius=radius, fill=fill, outline=outline, width=width)


# ---------------------------------------------------------------------------
# TTS Synthesis (5-attempt atomic retry + silence tightening + WordBoundary)
# ---------------------------------------------------------------------------
def decode_mp3_to_mono_48k(mp3_path: Path) -> np.ndarray:
    chunks: list[np.ndarray] = []
    with av.open(str(mp3_path)) as container:
        stream = container.streams.audio[0]
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=SAMPLE_RATE)
        for frame in container.decode(stream):
            for rf in resampler.resample(frame):
                chunks.append(rf.to_ndarray()[0].astype(np.float32))
    return np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)


def tighten_silences(
    mono: np.ndarray,
    words: list[dict[str, float | str]],
    max_sil_s: float = 0.24,
) -> tuple[np.ndarray, list[dict[str, float | str]]]:
    if len(mono) == 0:
        return mono, words
    keep = np.ones(len(mono), dtype=bool)
    max_run = int(max_sil_s * SAMPLE_RATE)
    quiet = np.abs(mono) <= 0.006
    n = len(mono)
    i = 0
    while i < n:
        if not quiet[i]:
            i += 1
            continue
        j = i
        while j < n and quiet[j]:
            j += 1
        run_len = j - i
        if i == 0:
            keep_lead = min(run_len, int(0.015 * SAMPLE_RATE))
            if run_len > keep_lead:
                keep[i : j - keep_lead] = False
        elif j == n:
            keep_tail = min(run_len, int(0.045 * SAMPLE_RATE))
            if run_len > keep_tail:
                keep[i + keep_tail : j] = False
        elif run_len > max_run:
            keep[i + max_run : j] = False
        i = j

    prefix = np.cumsum(keep, dtype=np.int64)
    new_mono = mono[keep]

    def remap(t_s: float) -> float:
        idx = int(clamp(t_s * SAMPLE_RATE, 0, n - 1))
        return float(prefix[idx]) / SAMPLE_RATE

    remapped = [
        {"text": str(w["text"]), "start": remap(float(w["start"])), "end": max(remap(float(w["start"])) + 0.04, remap(float(w["end"])))}
        for w in words
    ]
    return new_mono, remapped


async def synthesize_beat_async(text: str, out_mp3: Path, out_json: Path) -> None:
    tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
    last_err: Exception | None = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE, boundary="WordBoundary")
            words: list[dict[str, float | str]] = []
            with tmp_mp3.open("wb") as f:
                async for chunk in comm.stream():
                    if chunk["type"] == "audio":
                        f.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        st = chunk["offset"] / 10_000_000.0
                        du = chunk["duration"] / 10_000_000.0
                        words.append({"text": chunk["text"], "start": st, "end": st + du})
            if tmp_mp3.exists() and tmp_mp3.stat().st_size > 500:
                tmp_mp3.replace(out_mp3)
                out_json.write_text(json.dumps(words, indent=2), encoding="utf-8")
                return
            raise RuntimeError("Empty TTS file")
        except Exception as exc:
            last_err = exc
            if tmp_mp3.exists():
                tmp_mp3.unlink()
            await asyncio.sleep(0.8 * (2**attempt))
    raise RuntimeError(f"edge-tts failed after 5 attempts: {last_err}")


def build_voice_track() -> tuple[np.ndarray, list[dict[str, float | str]], list[tuple[float, float]]]:
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    beat_arrays: list[np.ndarray] = []
    all_words: list[dict[str, float | str]] = []
    beat_spans: list[tuple[float, float]] = []

    cursor = 0.0
    for idx, text in enumerate(NARRATION_BEATS):
        h = hashlib.sha256(f"{VOICE}|{VOICE_RATE}|{text}".encode("utf-8")).hexdigest()[:12]
        mp3_p = TTS_CACHE / f"beat_{idx}_{h}.mp3"
        js_p = TTS_CACHE / f"beat_{idx}_{h}.json"
        if not (mp3_p.exists() and mp3_p.stat().st_size > 500 and js_p.exists()):
            asyncio.run(synthesize_beat_async(text, mp3_p, js_p))
        raw_mono = decode_mp3_to_mono_48k(mp3_p)
        raw_words = json.loads(js_p.read_text(encoding="utf-8"))
        clean_mono, clean_words = tighten_silences(raw_mono, raw_words, max_sil_s=0.23)

        fade_n = min(int(0.015 * SAMPLE_RATE), len(clean_mono) // 4)
        if fade_n > 0:
            ramp = 0.5 * (1.0 - np.cos(np.pi * np.linspace(0, 1, fade_n, dtype=np.float32)))
            clean_mono[:fade_n] *= ramp
            clean_mono[-fade_n:] *= ramp[::-1]

        b_start = cursor
        b_dur = len(clean_mono) / SAMPLE_RATE
        b_end = b_start + b_dur
        beat_spans.append((b_start, b_end))
        for w in clean_words:
            all_words.append({"text": w["text"], "start": b_start + float(w["start"]), "end": b_start + float(w["end"]), "beat": idx})
        beat_arrays.append(clean_mono)
        cursor = b_end

        gap_s = BEAT_GAPS_S[idx]
        if gap_s > 0:
            gap_n = int(round(gap_s * SAMPLE_RATE))
            beat_arrays.append(np.zeros(gap_n, dtype=np.float32))
            cursor += gap_n / SAMPLE_RATE

    # Crisp 0.55s loop tail so final checklist lands cleanly with <= 3.5s total finale hold
    beat_arrays.append(np.zeros(int(round(0.55 * SAMPLE_RATE)), dtype=np.float32))
    voice_mono = np.concatenate(beat_arrays)
    peak = float(np.max(np.abs(voice_mono))) if len(voice_mono) else 1.0
    if peak > 1e-6:
        voice_mono = voice_mono * (0.82 / peak)
    return voice_mono, all_words, beat_spans


# ---------------------------------------------------------------------------
# Studio Stereo Audio Mix (Gate Slams, Marble Cascade Clicks, Twist Impact)
# ---------------------------------------------------------------------------
def add_sfx_stereo(buf: np.ndarray, t_s: float, mono_sfx: np.ndarray, gain: float = 0.5, pan: float = 0.0) -> None:
    idx = int(round(t_s * SAMPLE_RATE))
    if idx >= buf.shape[1] or idx + len(mono_sfx) <= 0:
        return
    s0 = max(0, idx)
    e0 = min(buf.shape[1], idx + len(mono_sfx))
    k0 = s0 - idx
    k1 = k0 + (e0 - s0)
    lg = gain * math.sqrt(0.5 * (1.0 - clamp(pan, -1.0, 1.0)))
    rg = gain * math.sqrt(0.5 * (1.0 + clamp(pan, -1.0, 1.0)))
    buf[0, s0:e0] += mono_sfx[k0:k1] * lg
    buf[1, s0:e0] += mono_sfx[k0:k1] * rg


def synth_gate_slam(heavy: bool = False) -> np.ndarray:
    dur = 0.24 if heavy else 0.16
    t = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    rng = np.random.default_rng(101 if heavy else 17)
    thump_f = (95.0 if heavy else 135.0) * np.exp(-t * 16.0) + 38.0
    thump = np.sin(2 * np.pi * thump_f * t) * np.exp(-t * (14.0 if heavy else 22.0))
    clack = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t * 50.0) * 0.35
    return thump + clack


def synth_marble_tick(freq: float) -> np.ndarray:
    t = np.arange(int(0.032 * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    return np.sin(2 * np.pi * freq * t) * np.exp(-t * 115.0)


def synth_survive_chime(freq: float) -> np.ndarray:
    t = np.arange(int(0.28 * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    return (
        0.65 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 11.0)
        + 0.35 * np.sin(2 * np.pi * freq * 1.5 * t) * np.exp(-t * 15.0)
    )


def build_stereo_mix(voice_mono: np.ndarray, gate_times: list[float], twist_t: float, cta_t: float) -> np.ndarray:
    n = len(voice_mono)
    mix = np.zeros((2, n), dtype=np.float32)
    mix[0] = voice_mono
    mix[1] = voice_mono

    # Subtle rhythmic editorial marimba pulse
    chords = [
        (130.81, 196.00, 261.63),
        (164.81, 246.94, 329.63),
        (146.83, 220.00, 293.66),
        (110.00, 164.81, 220.00),
    ]
    bed_l = np.zeros(n, dtype=np.float32)
    bed_r = np.zeros(n, dtype=np.float32)
    step_n = int(0.42 * SAMPLE_RATE)
    for si in range(int(n / step_n) + 1):
        s0 = si * step_n
        s1 = min(n, s0 + step_n)
        if s1 <= s0:
            break
        lt = np.arange(s1 - s0, dtype=np.float32) / SAMPLE_RATE
        f1, f2, f3 = chords[(si // 4) % len(chords)]
        env = np.exp(-lt * 6.0) * (1.0 - np.exp(-lt * 110.0))
        bed_l[s0:s1] = (0.45 * np.sin(2 * np.pi * f1 * lt) + 0.35 * np.sin(2 * np.pi * f2 * lt) + 0.2 * np.sin(2 * np.pi * f3 * lt)) * env
        bed_r[s0:s1] = (0.45 * np.sin(2 * np.pi * f1 * lt + 0.2) + 0.35 * np.sin(2 * np.pi * f2 * lt - 0.15) + 0.2 * np.sin(2 * np.pi * f3 * lt)) * env

    win = int(0.75 * SAMPLE_RATE)
    smooth_v = np.convolve(np.abs(voice_mono), np.ones(win, dtype=np.float32) / win, mode="same")
    duck = np.clip(0.16 - 0.105 * np.clip(smooth_v * 14.0, 0.0, 1.0), 0.055, 0.16)
    mix[0] += bed_l * duck
    mix[1] += bed_r * duck

    # Tactile marble cascade + gate slam SFX synced to each gate drop!
    pentatonic = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]
    rng = np.random.default_rng(77)
    # Initial Frame-0 pouring marble ticks
    for k in range(18):
        add_sfx_stereo(mix, 0.05 + k * 0.09, synth_marble_tick(float(rng.choice(pentatonic)) * 1.5), gain=0.10, pan=float(rng.uniform(-0.4, 0.4)))

    for gi, gt in enumerate(gate_times):
        is_cliff = gi == 2  # Gate 3 (11% cliff!) gets heavy slam + big cascade
        add_sfx_stereo(mix, gt, synth_gate_slam(heavy=is_cliff), gain=0.45 if is_cliff else 0.32)
        add_sfx_stereo(mix, gt + 0.18, synth_survive_chime(pentatonic[min(gi + 1, 5)]), gain=0.20, pan=0.2)
        n_ticks = 22 if is_cliff else 12
        for k in range(n_ticks):
            add_sfx_stereo(
                mix,
                gt + 0.08 + k * 0.065,
                synth_marble_tick(float(rng.choice(pentatonic)) * (1.2 if is_cliff else 1.6)),
                gain=0.11 if is_cliff else 0.08,
                pan=float(rng.uniform(-0.65, -0.15)),  # eliminated chute pans left!
            )

    add_sfx_stereo(mix, twist_t, synth_gate_slam(heavy=True), gain=0.48)
    add_sfx_stereo(mix, twist_t + 0.65, synth_survive_chime(1046.5), gain=0.25)
    add_sfx_stereo(mix, cta_t, synth_gate_slam(heavy=False), gain=0.30)

    return np.tanh(mix * 1.05).astype(np.float32)


# ---------------------------------------------------------------------------
# Pre-baked Warm Paper Background + Stick-YOU Mascot
# ---------------------------------------------------------------------------
def build_paper_background() -> Image.Image:
    rng = np.random.default_rng(2026)
    base = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
    base[:, :, 0] = C_PAPER[0]
    base[:, :, 1] = C_PAPER[1]
    base[:, :, 2] = C_PAPER[2]
    noise = rng.normal(0.0, 2.8, size=(HEIGHT, WIDTH, 1)).astype(np.float32)
    yy = np.linspace(-1.0, 1.0, HEIGHT, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, WIDTH, dtype=np.float32)[None, :]
    vig = (xx * xx * 0.45 + yy * yy * 0.55)[:, :, None] * 14.0
    bg = Image.fromarray(np.clip(base + noise - vig, 0, 255).astype(np.uint8), mode="RGB")
    d = ImageDraw.Draw(bg)
    for x in range(48, WIDTH, 48):
        d.line([(x, 0), (x, HEIGHT)], fill=C_GRID, width=1)
    for y in range(48, HEIGHT, 48):
        d.line([(0, y), (WIDTH, y)], fill=C_GRID, width=1)
    return bg


def draw_stick_you(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    scale: float = 1.0,
    pose: str = "cheer",
    phase_t: float = 0.0,
) -> None:
    s = scale
    ink_w = max(3, int(round(7 * s)))
    head_r = int(round(25 * s))
    bob = math.sin(phase_t * 10.0) * 3.0 * s
    hx, hy = cx, cy - 64 * s + bob

    draw.ellipse((hx - head_r, hy - head_r, hx + head_r, hy + head_r), fill=C_PAPER_CARD, outline=C_INK, width=ink_w)
    hb_y = hy - int(8 * s)
    draw.line([(hx - head_r + 3, hb_y), (hx + head_r - 3, hb_y)], fill=C_COBALT, width=max(4, int(9 * s)))

    ey = hy + int(3 * s)
    ex_off = int(8 * s)
    er = max(2, int(4 * s))
    draw.ellipse((hx - ex_off - er, ey - er, hx - ex_off + er, ey + er), fill=C_INK)
    draw.ellipse((hx + ex_off - er, ey - er, hx + ex_off + er, ey + er), fill=C_INK)

    if pose == "shock":
        draw.ellipse((hx - 6 * s, ey + 8 * s, hx + 6 * s, ey + 19 * s), fill=C_RED)
    else:
        draw.arc((hx - 8 * s, ey + 4 * s, hx + 8 * s, ey + 15 * s), start=15, end=165, fill=C_INK, width=max(2, int(3 * s)))

    neck_y = hy + head_r
    hip_y = cy + 2 * s + bob * 0.4
    sh_y = neck_y + 11 * s
    draw.line([(hx, neck_y), (hx, hip_y)], fill=C_INK, width=ink_w)

    if pose == "cheer":
        draw.line([(hx, sh_y), (hx - 24 * s, sh_y - 18 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + 24 * s, sh_y - 18 * s)], fill=C_INK, width=ink_w)
    elif pose == "shock":
        draw.line([(hx, sh_y), (hx - 24 * s, hy + 6 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + 24 * s, hy + 6 * s)], fill=C_INK, width=ink_w)
    else:
        draw.line([(hx, sh_y), (hx - 22 * s, sh_y + 20 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + 28 * s, sh_y - 6 * s)], fill=C_INK, width=ink_w)

    draw.line([(hx, hip_y), (hx - 16 * s, cy + 40 * s)], fill=C_INK, width=ink_w)
    draw.line([(hx, hip_y), (hx + 16 * s, cy + 40 * s)], fill=C_INK, width=ink_w)


# ---------------------------------------------------------------------------
# 2D Physics Particle Engine (1,000 Dots Representing 8.28 Billion Humans!)
# ---------------------------------------------------------------------------
class FunnelSimulation:
    """
    1,000 crisp 2D dots (each = 8.28M people) + 1 Hero Cobalt "YOU" dot falling
    through 5 stacked narrowing editorial sieve chambers at 120 Hz sub-stepped physics.
    """

    def __init__(self, gate_times: list[float], total_frames: int) -> None:
        self.n = 1000
        self.gate_times = gate_times  # [t_g1(74%), t_g2(57%), t_g3(11%), t_g4(4%), t_g5(1%)]
        self.rng = np.random.default_rng(202612)

        # Clean 3-column layout inside main card (x=70..1010, y=388..1410):
        #   Left  (x=100..236): Vermilion OUT chute that visibly fills to 85% height!
        #   Mid   (x=256..724, cx=490): 5-tier narrowing survival funnel
        #   Right (x=738..982): Dedicated 244px editorial gate badge column (ZERO dot overlap!)
        self.chute_x0 = 106.0
        self.chute_x1 = 232.0
        self.sieve_cx = 490.0
        self.top_y = 505.0
        self.bot_y = 1368.0

        # 6 vertical floor levels: Hopper -> G1 -> G2 -> G3 -> G4 -> G5
        self.level_y = [615.0, 755.0, 900.0, 1055.0, 1210.0, 1360.0]
        # Half-width of each chamber (visually narrows dramatically at G3=11%, G4=4%, G5=1%!)
        self.level_hw = [214.0, 182.0, 150.0, 96.0, 62.0, 38.0]

        # Exact survival tier per dot matching verified CSV (74%, 57%, 11%, 4%, 1%)
        tiers = np.array([0] * 260 + [1] * 170 + [2] * 460 + [3] * 70 + [4] * 30 + [5] * 10, dtype=np.int32)
        self.rng.shuffle(tiers)
        tiers[0] = 5  # Hero "YOU" dot
        self.tiers = tiers

        # Per-dot horizontal preference (-1..1) so survivors spread cleanly edge-to-edge (no tight blob!)
        self.dot_u = self.rng.uniform(-0.88, 0.88, self.n).astype(np.float32)
        self.chute_tx = self.rng.uniform(self.chute_x0 + 8.0, self.chute_x1 - 8.0, self.n).astype(np.float32)
        # Assign sequential packing order in vermilion chute as dots drop out (rising bottom -> top!)
        self.elim_order = np.full(self.n, -1, dtype=np.int32)
        self.elim_count = 0

        # Pre-seed dots ALREADY POURING at t=0.00s (Zero Opening Freeze!)
        self.x = self.sieve_cx + self.dot_u * (self.level_hw[0] - 14.0)
        self.y = self.rng.uniform(492.0, 605.0, self.n).astype(np.float32)
        self.vx = self.rng.uniform(-35.0, 35.0, self.n).astype(np.float32)
        self.vy = self.rng.uniform(40.0, 210.0, self.n).astype(np.float32)
        self.x[0] = self.sieve_cx
        self.y[0] = 555.0
        self.vx[0] = 0.0
        self.vy[0] = 60.0

        self.state = np.zeros(self.n, dtype=np.int8)
        self.chamber = np.zeros(self.n, dtype=np.int8)
        self.triggered_gates = [False] * 5

        self.frames_x = np.zeros((total_frames, self.n), dtype=np.float32)
        self.frames_y = np.zeros((total_frames, self.n), dtype=np.float32)
        self.frames_state = np.zeros((total_frames, self.n), dtype=np.int8)

        substeps = 4
        dt = (1.0 / FPS) / substeps
        g_accel = 1750.0
        chute_usable_h = (self.bot_y - 84.0) - (self.top_y + 56.0)  # ~725px tall rising column!

        for fi in range(total_frames):
            t_s = fi / FPS
            for gi, gt in enumerate(self.gate_times):
                if t_s >= gt and not self.triggered_gates[gi]:
                    self.triggered_gates[gi] = True
                    elim_idx = np.where((self.state == 0) & (self.tiers == gi))[0]
                    if len(elim_idx) > 0:
                        self.state[elim_idx] = 1
                        order_vals = np.arange(self.elim_count, self.elim_count + len(elim_idx), dtype=np.int32)
                        self.rng.shuffle(order_vals)
                        self.elim_order[elim_idx] = order_vals
                        self.elim_count += len(elim_idx)
                        self.vx[elim_idx] = self.rng.uniform(-560.0, -240.0, len(elim_idx)).astype(np.float32)
                        self.vy[elim_idx] = self.rng.uniform(-180.0, 40.0, len(elim_idx)).astype(np.float32)

                    surv_mask = (self.state == 0) & (self.tiers > gi)
                    self.chamber[surv_mask] = gi + 1
                    n_sv = int(np.sum(surv_mask))
                    if n_sv > 0:
                        self.vy[surv_mask] += self.rng.uniform(40.0, 150.0, n_sv).astype(np.float32)

            for _ in range(substeps):
                self.vy += g_accel * dt
                alive = self.state == 0
                hw_target = np.take(self.level_hw, self.chamber)
                floor_target = np.take(self.level_y, self.chamber)

                # Gently guide each alive dot toward its own evenly distributed slot in its chamber
                desired_x = self.sieve_cx + self.dot_u * (hw_target - 12.0)
                self.vx[alive] += (desired_x[alive] - self.x[alive]) * 7.5 * dt
                self.vx[alive] *= 0.92

                self.x += self.vx * dt
                self.y += self.vy * dt

                if np.any(alive):
                    lo_x = self.sieve_cx - hw_target + 8.0
                    hi_x = self.sieve_cx + hw_target - 8.0
                    self.x[alive] = np.clip(self.x[alive], lo_x[alive], hi_x[alive])

                    # Layered vertical packing proportional to how full the chamber is
                    pile_layers = np.where(self.chamber <= 2, 16.0, np.where(self.chamber == 3, 10.0, 5.0))
                    dot_pile_off = (np.arange(self.n, dtype=np.float32) % pile_layers) * 4.2
                    eff_floor = floor_target - 9.0 - dot_pile_off
                    hit_f = alive & (self.y > eff_floor)
                    self.y[hit_f] = eff_floor[hit_f]
                    self.vy[hit_f] = -np.abs(self.vy[hit_f]) * 0.22

                # Eliminated dots cascade into left vermilion chute & stack full-width from bottom to top!
                elim = self.state == 1
                if np.any(elim):
                    # Steer smoothly into each dot's target X inside the chute
                    dx_ch = self.chute_tx[elim] - self.x[elim]
                    self.vx[elim] += dx_ch * 14.0 * dt
                    self.vx[elim] *= 0.88
                    in_ch = elim & (self.x <= self.chute_x1 + 14.0)
                    self.x[in_ch] = np.clip(self.x[in_ch], self.chute_x0 + 6.0, self.chute_x1 - 6.0)

                    # Vertical stacking height rises linearly with elim_order (0..990 -> 0..725px!)
                    ch_floor = (self.bot_y - 84.0) - (self.elim_order.astype(np.float32) / 990.0) * chute_usable_h
                    hit_cf = in_ch & (self.y > ch_floor)
                    self.y[hit_cf] = ch_floor[hit_cf]
                    self.vy[hit_cf] = -np.abs(self.vy[hit_cf]) * 0.14

                # Keep Hero "YOU" dot prominent near top-center of its current chamber
                self.x[0] = self.sieve_cx + math.sin(t_s * 3.5) * min(26.0, self.level_hw[self.chamber[0]] * 0.35)
                self.y[0] = min(self.y[0], self.level_y[self.chamber[0]] - 34.0)

            self.frames_x[fi] = self.x
            self.frames_y[fi] = self.y
            self.frames_state[fi] = self.state


# ---------------------------------------------------------------------------
# Subtitles & Masthead
# ---------------------------------------------------------------------------
def build_caption_chunks(words: list[dict[str, float | str]]) -> list[dict]:
    chunks: list[dict] = []
    cur: list[dict] = []
    for w in words:
        if cur and (len(cur) >= 5 or w["beat"] != cur[-1]["beat"] or sum(len(str(x["text"])) for x in cur) + len(str(w["text"])) > 26):
            chunks.append({"words": cur, "start": float(cur[0]["start"]), "end": float(cur[-1]["end"])})
            cur = []
        cur.append(w)
    if cur:
        chunks.append({"words": cur, "start": float(cur[0]["start"]), "end": float(cur[-1]["end"])})
    merged: list[dict] = []
    for ch in chunks:
        if merged and len(ch["words"]) == 1 and ch["words"][0]["beat"] == merged[-1]["words"][-1]["beat"]:
            merged[-1]["words"].extend(ch["words"])
            merged[-1]["end"] = ch["end"]
        else:
            merged.append(ch)
    return merged


def draw_subtitles(draw: ImageDraw.ImageDraw, t: float, chunks: list[dict]) -> None:
    active = chunks[0]
    for idx, ch in enumerate(chunks):
        next_start = chunks[idx + 1]["start"] if idx + 1 < len(chunks) else 999.0
        if ch["start"] <= t < next_start:
            active = ch
            break
    if t < chunks[0]["start"]:
        active = chunks[0]

    f_sub = font(FONT_SANS_BOLD, 40)
    words = active["words"]
    space_w = text_size(draw, " ", f_sub)[0]
    w_widths = [text_size(draw, str(w["text"]), f_sub)[0] for w in words]
    total_w = sum(w_widths) + space_w * max(0, len(words) - 1)
    pill_w = min(900, total_w + 68)
    cx = 540
    x0 = int(cx - pill_w / 2)
    y0, y1 = 1456, 1546
    draw_editorial_box(draw, (x0, y0, x0 + pill_w, y1), fill=C_INK, outline=C_INK, width=3, radius=18, shadow_offset=6)

    cur_x = cx - total_w / 2
    cy = (y0 + y1) / 2
    for w, ww in zip(words, w_widths):
        is_spoken = float(w["start"]) - 0.04 <= t <= float(w["end"]) + 0.14
        draw_centered_text(draw, cur_x + ww / 2, cy, str(w["text"]), f_sub, C_YELLOW if is_spoken else C_PAPER)
        cur_x += ww + space_w


def draw_masthead(draw: ImageDraw.ImageDraw, headline: str, highlight_sub: str | None, hl_prog: float, live_surv_str: str, live_pct_str: str) -> None:
    # Left series badge: 8B SURVIVOR #1 (matching Brain Test #1 grid!)
    draw_editorial_box(draw, (70, 148, 398, 212), fill=C_INK, outline=C_INK, width=3, radius=12, shadow_offset=5)
    draw_centered_text(draw, 234, 180, "8B SURVIVOR #1", font(FONT_SANS_BOLD, 30), C_YELLOW)

    # Right live survivor readout pill
    draw_editorial_box(draw, (648, 148, 1010, 212), fill=C_PAPER_CARD, outline=C_INK, width=3, radius=12, shadow_offset=5)
    draw_centered_text(draw, 829, 180, f"LEFT: {live_surv_str} ({live_pct_str})", font(FONT_MONO_BOLD, 24), C_COBALT)

    # Upper editorial serif headline
    f_head = font(FONT_SERIF_BOLD, 60)
    hw, hh = text_size(draw, headline, f_head)
    if hw > 920:
        f_head = font(FONT_SERIF_BOLD, 50)
        hw, hh = text_size(draw, headline, f_head)
    cx, cy = 540, 302
    x_start = cx - hw / 2

    if highlight_sub and highlight_sub in headline and hl_prog > 0.01:
        idx = headline.index(highlight_sub)
        pre_w = text_size(draw, headline[:idx], f_head)[0] if idx > 0 else 0
        sub_w = text_size(draw, highlight_sub, f_head)[0]
        hx0 = int(x_start + pre_w - 8)
        hx1 = int(hx0 + (sub_w + 16) * ease_out_cubic(hl_prog))
        draw.rounded_rectangle((hx0, int(cy - 10), hx1, int(cy + hh / 2 + 12)), radius=6, fill=C_YELLOW)

    draw_centered_text(draw, cx, cy, headline, f_head, C_INK)


# ---------------------------------------------------------------------------
# Main Arena Renderer (Funnel -> Twist Overlay -> Finale Checklist)
# ---------------------------------------------------------------------------
def draw_funnel_arena(
    draw: ImageDraw.ImageDraw,
    t: float,
    fi: int,
    sim: FunnelSimulation,
    timeline: dict[str, float],
    card_rect: tuple[int, int, int, int],
) -> None:
    x0, y0, x1, y1 = card_rect
    draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

    # Top strip inside card
    draw.rounded_rectangle((x0 + 30, y0 + 24, x1 - 30, y0 + 78), radius=12, fill=C_INK)
    draw_centered_text(draw, 540, y0 + 51, "1 DOT = 8.28 MILLION HUMANS  ·  5 GLOBAL GATES", font(FONT_MONO_BOLD, 23), C_PAPER)

    # Left vertical ELIMINATED vermilion chute
    ch_rect = (int(sim.chute_x0 - 8), y0 + 96, int(sim.chute_x1 + 8), y1 - 28)
    draw.rounded_rectangle(ch_rect, radius=16, fill=C_RED_SOFT, outline=C_RED, width=3)
    draw.rounded_rectangle((ch_rect[0] + 6, ch_rect[1] + 6, ch_rect[2] - 6, ch_rect[1] + 50), radius=10, fill=C_RED)
    draw_centered_text(draw, (ch_rect[0] + ch_rect[2]) / 2, ch_rect[1] + 28, "OUT", font(FONT_SANS_BOLD, 25), C_WHITE)

    gate_labels = [
        ("G1: ONLINE TODAY", "74%", C_COBALT, timeline["g1"]),
        ("G2: SAFE UTILITIES", "57%", C_COBALT, timeline["g2"]),
        ("G3: FLEW THIS YR", "11%", C_AMBER, timeline["g3"]),
        ("G4: INT'L FLIGHT", "4%", C_GREEN_DARK, timeline["g4"]),
        ("G5: FREQ. FLYERS", "1%", C_RED, timeline["g5"]),
    ]

    cx = sim.sieve_cx
    # 1. Draw tapered funnel chambers & ink side walls
    for i in range(5):
        y_top = sim.level_y[i] - 115 if i == 0 else sim.level_y[i - 1]
        y_bot = sim.level_y[i]
        hw_t = sim.level_hw[i]
        hw_b = sim.level_hw[i + 1]
        is_active = t >= gate_labels[i][3]
        poly = [(cx - hw_t, y_top), (cx + hw_t, y_top), (cx + hw_b, y_bot), (cx - hw_b, y_bot)]
        fill_c = C_COBALT_LIGHT if (is_active and i == 3) else (C_PAPER if i % 2 == 0 else (250, 247, 240))
        draw.polygon(poly, fill=fill_c)
        draw.line([(cx - hw_t, y_top), (cx - hw_b, y_bot)], fill=C_INK, width=4)
        draw.line([(cx + hw_t, y_top), (cx + hw_b, y_bot)], fill=C_INK, width=4)

        col_g = gate_labels[i][2] if is_active else C_MUTED
        draw.line([(cx - hw_t + 2, y_bot), (cx - hw_b, y_bot)], fill=col_g, width=6)
        draw.line([(cx + hw_b, y_bot), (cx + hw_t - 2, y_bot)], fill=col_g, width=6)

    # 2. Draw all 1,000 physical dots!
    fx = sim.frames_x[fi]
    fy = sim.frames_y[fi]
    fst = sim.frames_state[fi]
    r_dot = 4
    for idx in range(1, sim.n):
        px = int(fx[idx])
        py = int(fy[idx])
        if py < y0 + 95 or py > y1 - 36 or px < x0 + 24 or px > x1 - 24:
            continue
        col = C_RED if fst[idx] == 1 else C_DOT_ALIVE
        draw.ellipse((px - r_dot, py - r_dot, px + r_dot, py + r_dot), fill=col)

    # 3. Draw Hero Cobalt "YOU" dot with pulsing yellow halo!
    ux, uy = int(fx[0]), int(fy[0])
    pulse = 1.0 + 0.22 * math.sin(t * 10.0)
    hr = int(17 * pulse)
    draw.ellipse((ux - hr, uy - hr, ux + hr, uy + hr), fill=C_YELLOW, outline=C_INK, width=3)
    draw.ellipse((ux - 10, uy - 10, ux + 10, uy + 10), fill=C_COBALT, outline=C_WHITE, width=2)
    draw.rounded_rectangle((ux - 34, uy - 44, ux + 34, uy - 18), radius=6, fill=C_COBALT, outline=C_INK, width=2)
    draw_centered_text(draw, ux, uy - 31, "YOU", font(FONT_SANS_BOLD, 17), C_WHITE)

    # 4. Draw ALL 5 Gate Callout Cards cleanly in dedicated right column (x=730..982) ON TOP with connector ticks!
    for i, (lbl_txt, pct_txt, badge_col, gt) in enumerate(gate_labels):
        is_active = t >= gt
        y_bot = sim.level_y[i]
        hw_b = sim.level_hw[i + 1]
        bx0, bx1 = 730, x1 - 28
        by0 = int(y_bot - 94)
        by1 = int(y_bot - 6)
        # Subtle dashed connector from right wall of funnel to the gate card
        wall_x = int(cx + hw_b + 6)
        mid_y = (by0 + by1) // 2
        if bx0 - wall_x > 16:
            draw.line([(wall_x, mid_y), (bx0 - 4, mid_y)], fill=badge_col if is_active else C_GRID, width=3)

        if is_active:
            draw_editorial_box(draw, (bx0, by0, bx1, by1), fill=badge_col, outline=C_INK, width=3, radius=14, shadow_offset=4)
            draw_centered_text(draw, (bx0 + bx1) / 2, by0 + 25, lbl_txt, font(FONT_SANS_BOLD, 18), C_WHITE)
            draw_centered_text(draw, (bx0 + bx1) / 2, by0 + 60, pct_txt, font(FONT_MONO_BOLD, 34), C_YELLOW)
        else:
            draw.rounded_rectangle((bx0, by0, bx1, by1), radius=14, fill=(238, 234, 226), outline=C_MUTED, width=2)
            draw_centered_text(draw, (bx0 + bx1) / 2, by0 + 25, lbl_txt, font(FONT_SANS_BOLD, 18), C_MUTED)
            draw_centered_text(draw, (bx0 + bx1) / 2, by0 + 60, pct_txt, font(FONT_MONO_BOLD, 32), C_MUTED)

    # 5. Eliminated count badge pinned cleanly at bottom of vermilion chute (ON TOP of red dots)
    n_out = int(np.sum(fst == 1))
    out_b = (n_out / 1000.0) * 8.28
    draw.rounded_rectangle((ch_rect[0] + 6, ch_rect[3] - 74, ch_rect[2] - 6, ch_rect[3] - 8), radius=10, fill=C_INK)
    draw_centered_text(draw, (ch_rect[0] + ch_rect[2]) / 2, ch_rect[3] - 54, f"-{out_b:.1f}B", font(FONT_MONO_BOLD, 27), C_YELLOW)
    draw_centered_text(draw, (ch_rect[0] + ch_rect[2]) / 2, ch_rect[3] - 24, "DROPPED", font(FONT_SANS_BOLD, 16), C_PAPER)

    # 6. Twist Pop-Up Card (sits cleanly at y0+98..y0+398, well ABOVE Gate 3 at y=960!)
    if t >= timeline["g5"] + 0.35:
        tp = ease_out_back((t - (timeline["g5"] + 0.35)) / 0.40)
        if tp > 0.15:
            tw_rect = (x0 + 36, y0 + 96, x1 - 36, y0 + 398)
            draw_editorial_box(draw, tw_rect, fill=C_YELLOW, outline=C_INK, width=5, radius=22, shadow_offset=9)
            draw.rounded_rectangle((tw_rect[0] + 22, tw_rect[1] + 18, tw_rect[2] - 22, tw_rect[1] + 66), radius=12, fill=C_RED)
            draw_centered_text(draw, 540, tw_rect[1] + 42, "THE SHOCKING 1% TWIST  (GOSSLING & HUMPE)", font(FONT_MONO_BOLD, 22), C_WHITE)

            draw_stick_you(draw, tw_rect[0] + 102, tw_rect[1] + 196, scale=1.02, pose="shock", phase_t=t)
            draw.text((tw_rect[0] + 186, tw_rect[1] + 88), "1% OF HUMANS", font=font(FONT_SERIF_BOLD, 60), fill=C_INK)
            draw.text((tw_rect[0] + 186, tw_rect[1] + 162), "= 50% OF ALL FLIGHT CO2", font=font(FONT_SANS_BOLD, 40), fill=C_RED_DARK)
            draw.text((tw_rect[0] + 186, tw_rect[1] + 222), "Just 83M frequent flyers out of 8.28B people", font=font(FONT_SANS_BOLD, 25), fill=C_INK)


def draw_finale_checklist(draw: ImageDraw.ImageDraw, t: float, cta_t: float, card_rect: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = card_rect
    dt_c = t - cta_t
    draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

    draw.rounded_rectangle((x0 + 36, y0 + 26, x1 - 36, y0 + 88), radius=14, fill=C_INK)
    draw_centered_text(draw, 540, y0 + 57, "COUNT YOUR SCORE  (1 POINT PER GATE)", font(FONT_MONO_BOLD, 26), C_YELLOW)

    gates = [
        ("1", "Online right now", "74% of Earth", C_COBALT),
        ("2", "Power + safe water + sanitation", "57% of Earth", C_COBALT),
        ("3", "Flew on a plane this year", "11% of Earth", C_AMBER),
        ("4", "Flew internationally this year", "4% of Earth", C_GREEN_DARK),
        ("5", "Frequent flyer (top tier)", "1% = 50% CO2", C_RED),
    ]

    ry = y0 + 114
    for idx, (num, title, stat, col) in enumerate(gates):
        pop = ease_out_cubic((dt_c - idx * 0.06) / 0.25)
        ox = int((1.0 - pop) * 35)
        r = (x0 + 44 + ox, ry, x1 - 44 + ox, ry + 124)
        draw_editorial_box(draw, r, fill=C_PAPER, outline=C_INK, width=4, radius=16, shadow_offset=5)

        draw.rounded_rectangle((r[0] + 16, r[1] + 18, r[0] + 92, r[3] - 18), radius=12, fill=col, outline=C_INK, width=3)
        draw_centered_text(draw, r[0] + 54, (r[1] + r[3]) / 2, f"G{num}", font(FONT_MONO_BOLD, 34), C_WHITE)

        draw.text((r[0] + 114, r[1] + 22), title, font=font(FONT_SANS_BOLD, 30), fill=C_INK)
        draw.text((r[0] + 114, r[1] + 68), stat, font=font(FONT_MONO_BOLD, 26), fill=col)
        ry += 140

    cta_y0 = y1 - 178
    draw_editorial_box(draw, (x0 + 44, cta_y0, x1 - 44, y1 - 30), fill=C_YELLOW, outline=C_INK, width=4, radius=18, shadow_offset=6)
    draw_stick_you(draw, x0 + 124, cta_y0 + 96, scale=0.68, pose="cheer", phase_t=t)
    draw.text((x0 + 206, cta_y0 + 26), "COMMENT YOUR SCORE (1 - 5)!", font=font(FONT_SANS_BOLD, 36), fill=C_INK)
    draw.text((x0 + 206, cta_y0 + 80), "Save this · Follow for Survivor #2", font=font(FONT_SANS_BOLD, 28), fill=C_COBALT)


def render_frame(
    bg: Image.Image,
    t: float,
    fi: int,
    sim: FunnelSimulation,
    timeline: dict[str, float],
    chunks: list[dict],
) -> Image.Image:
    frame = bg.copy()
    draw = ImageDraw.Draw(frame)
    card_rect = (70, 388, 1010, 1410)

    if t < timeline["g1"]:
        hl, sub, prog, surv, pct = "HOW RARE ARE YOU?", "YOU?", clamp(t / 0.5), "8.28B", "100%"
    elif t < timeline["g2"]:
        hl, sub, prog, surv, pct = "2.1 BILLION STILL OFFLINE", "2.1 BILLION", clamp((t - timeline["g1"]) / 0.5), "6.13B", "74%"
    elif t < timeline["g3"]:
        hl, sub, prog, surv, pct = "3.5 BILLION LACK SAFE WATER", "3.5 BILLION", clamp((t - timeline["g2"]) / 0.5), "4.72B", "57%"
    elif t < timeline["g4"]:
        hl, sub, prog, surv, pct = "9 IN 10 NEVER FLY ALL YEAR", "9 IN 10", clamp((t - timeline["g3"]) / 0.5), "0.91B", "11%"
    elif t < timeline["g5"]:
        hl, sub, prog, surv, pct = "ONLY 4% FLY INTERNATIONALLY", "ONLY 4%", clamp((t - timeline["g4"]) / 0.5), "330M", "4%"
    elif t < timeline["cta"]:
        hl, sub, prog, surv, pct = "1% CAUSE HALF THE CO2", "1%", clamp((t - timeline["g5"]) / 0.5), "83M", "1%"
    else:
        hl, sub, prog, surv, pct = "HOW MANY DID YOU PASS?", "YOU PASS?", clamp((t - timeline["cta"]) / 0.45), "1 - 5", "SCORE"

    draw_masthead(draw, hl, sub, prog, surv, pct)

    if t < timeline["cta"]:
        draw_funnel_arena(draw, t, fi, sim, timeline, card_rect)
    else:
        draw_finale_checklist(draw, t, timeline["cta"], card_rect)

    draw_subtitles(draw, t, chunks)
    src_txt = "Sources: UN WPP / World Bank · ITU (Nov 2026) · WHO/UNICEF JMP · Gossling & Humpe (2020)"
    draw_centered_text(draw, 540, 1605, src_txt, font(FONT_SANS_REG, 21), C_MUTED)
    return frame


def render_thumbnail(bg: Image.Image) -> Image.Image:
    """Cohesive Warm Editorial 1:1 safe-center cover matching Brain Test #1."""
    img = bg.copy()
    d = ImageDraw.Draw(img)

    draw_editorial_box(d, (265, 440, 815, 524), fill=C_INK, outline=C_INK, width=4, radius=16, shadow_offset=8)
    draw_centered_text(d, 540, 482, "8B SURVIVOR #1", font(FONT_SANS_BOLD, 46), C_YELLOW)

    draw_editorial_box(d, (96, 570, 984, 1340), fill=C_COBALT, outline=C_INK, width=6, radius=32, shadow_offset=14)
    # Upper white contrast plate: 8.3B [vector arrow] 4% with generous margins
    draw_editorial_box(d, (146, 625, 934, 960), fill=C_PAPER_CARD, outline=C_INK, width=5, radius=24, shadow_offset=8)
    draw_centered_text(d, 342, 752, "8.3B", font(FONT_MONO_BOLD, 120), C_INK)
    # Crisp vector arrow polygon between 8.3B and 4%
    d.rectangle((508, 742, 572, 764), fill=C_RED)
    d.polygon([(568, 720), (618, 753), (568, 786)], fill=C_RED)
    draw_centered_text(d, 745, 752, "4%", font(FONT_MONO_BOLD, 128), C_COBALT)

    d.rounded_rectangle((200, 868, 880, 932), radius=12, fill=C_YELLOW)
    draw_centered_text(d, 540, 900, "HOW MANY GATES DO YOU PASS?", font(FONT_SANS_BOLD, 34), C_INK)

    # Lower contrast strip with Stick-YOU
    draw_editorial_box(d, (146, 1005, 934, 1290), fill=C_PAPER_CARD, outline=C_INK, width=5, radius=24, shadow_offset=8)
    draw_stick_you(d, 265, 1170, scale=1.28, pose="cheer", phase_t=0.2)
    d.text((385, 1042), "HOW RARE", font=font(FONT_SERIF_BOLD, 64), fill=C_INK)
    d.text((385, 1118), "ARE YOU?", font=font(FONT_SERIF_BOLD, 66), fill=C_RED)
    d.rounded_rectangle((385, 1206, 892, 1260), radius=10, fill=C_INK)
    draw_centered_text(d, 638, 1233, "5 REAL GLOBAL SURVIVAL GATES", font(FONT_MONO_BOLD, 25), C_YELLOW)

    return img


def encode_video(
    bg: Image.Image,
    stereo_audio: np.ndarray,
    sim: FunnelSimulation,
    timeline: dict[str, float],
    chunks: list[dict],
    out_mp4: Path,
) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    duration_s = stereo_audio.shape[1] / SAMPLE_RATE
    total_frames = sim.frames_x.shape[0]
    print(f"[survivor_2d_v4] Rendering {total_frames} frames ({duration_s:.2f}s @ {FPS}fps) -> {out_mp4}")

    t0_wall = time.time()
    with av.open(str(out_mp4), mode="w") as container:
        vstream = container.add_stream("libx264", rate=FPS)
        vstream.width = WIDTH
        vstream.height = HEIGHT
        vstream.pix_fmt = "yuv420p"
        vstream.options = {"crf": "18", "preset": "fast", "movflags": "+faststart"}

        astream = container.add_stream("aac", rate=SAMPLE_RATE)
        astream.layout = "stereo"
        astream.bit_rate = 192000

        for fi in range(total_frames):
            t_s = fi / FPS
            img = render_frame(bg, t_s, fi, sim, timeline, chunks)
            vframe = av.VideoFrame.from_image(img)
            for pkt in vstream.encode(vframe):
                container.mux(pkt)
            if fi % 200 == 0 and fi > 0:
                print(f"  frame {fi}/{total_frames} ({100*fi/total_frames:.0f}%, {time.time()-t0_wall:.1f}s)")

        for pkt in vstream.encode():
            container.mux(pkt)

        chunk_sz = 1024
        n_samp = stereo_audio.shape[1]
        for start in range(0, n_samp, chunk_sz):
            end = min(n_samp, start + chunk_sz)
            seg = np.ascontiguousarray(stereo_audio[:, start:end], dtype=np.float32)
            aframe = av.AudioFrame.from_ndarray(seg, format="fltp", layout="stereo")
            aframe.sample_rate = SAMPLE_RATE
            for pkt in astream.encode(aframe):
                container.mux(pkt)
        for pkt in astream.encode():
            container.mux(pkt)

    print(f"[survivor_2d_v4] Done in {time.time()-t0_wall:.1f}s | Total duration: {duration_s:.2f}s")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qa", default="", help="Pass 'auto' to save 5 QA keyframes")
    parser.add_argument("--out", default=str(OUT_VIDEO))
    parser.add_argument("--thumb-out", default=str(OUT_THUMB))
    args = parser.parse_args()

    _ = load_verified_data()
    voice_mono, words, beat_spans = build_voice_track()
    chunks = build_caption_chunks(words)
    duration_s = len(voice_mono) / SAMPLE_RATE
    total_frames = int(math.ceil(duration_s * FPS))

    timeline = {
        "g1": beat_spans[1][0] + 1.10,   # Gate 1 (74% online) slams right on "Just being online..."
        "g2": beat_spans[2][0] + 0.40,   # Gate 2 (57% utilities)
        "g3": beat_spans[3][0] + 0.90,   # Gate 3 (11% cliff!)
        "g4": beat_spans[4][0] + 0.55,   # Gate 4 (4% international)
        "g5": beat_spans[5][0] + 0.55,   # Twist (1% = 50% CO2!)
        "cta": beat_spans[6][0] - 0.08,  # Finale 5-gate checklist
        "duration": duration_s,
    }
    gate_times = [timeline["g1"], timeline["g2"], timeline["g3"], timeline["g4"], timeline["g5"]]
    print("[survivor_2d_v4] Timeline:", {k: round(v, 2) for k, v in timeline.items()})

    sim = FunnelSimulation(gate_times, total_frames)
    bg = build_paper_background()
    stereo = build_stereo_mix(voice_mono, gate_times, timeline["g5"], timeline["cta"])

    thumb_path = Path(args.thumb_out)
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    render_thumbnail(bg).save(thumb_path, quality=94)
    print(f"[survivor_2d_v4] Saved thumbnail -> {thumb_path}")

    if args.qa == "auto":
        QA_DIR.mkdir(parents=True, exist_ok=True)
        qa_points = [
            ("01_frame0_pouring.png", 0.15),
            ("02_gate1_online_74.png", timeline["g1"] + 0.90),
            ("03_gate3_flight_cliff_11.png", timeline["g3"] + 1.10),
            ("04_twist_1pct_50co2.png", timeline["g5"] + 1.80),
            ("05_finale_checklist.png", duration_s - 0.65),
        ]
        for fname, qt in qa_points:
            qt_c = clamp(qt, 0.0, duration_s - 0.05)
            qfi = min(total_frames - 1, int(round(qt_c * FPS)))
            render_frame(bg, qt_c, qfi, sim, timeline, chunks).save(QA_DIR / fname)
            print(f"  QA saved: {QA_DIR / fname} (t={qt_c:.2f}s)")

    encode_video(bg, stereo, sim, timeline, chunks, Path(args.out))


if __name__ == "__main__":
    main()
