#!/usr/bin/env python3
"""
EXPERIMENT 2D v4 #1 — "Can Your Brain Pass This 15-Second Reaction Test?" [BRAIN TEST #1]
1080x1920 @ 60fps | 48 kHz Stereo AAC | Warm Editorial Paper & Ink 2D + Live Playable 60fps Stopwatch

Format Breakthroughs Integrated (LEARNINGS.md §7 — 2D v4):
  1. Screen-as-Instrument Interactive Challenge: 2 live playable "Tap to Pause on Green" rounds
     with a true 60fps (16.7ms/frame) millisecond stopwatch turning Shorts/Reels pause into a real test.
  2. Warm Editorial Paper & Ink Aesthetic (#F5F1E8 archival paper + charcoal ink + vermilion + emerald
     + blueprint cobalt + animated highlighter yellow) — breaks "AI dark-neon slop" feed fatigue.
  3. Recurring Minimalist 2D Character ("Stick-YOU") physically reacting at the buzzer, sliding on
     the benchmark ruler, and splitting brain vs finger on the twist.
  4. Tight ~28s runtime (~74 spoken words, zero dead air at t=0.00s, visuals carry mute retention).
  5. Primary-Source Peer-Reviewed Twist: Woods et al. (2015, Front. Hum. Neurosci., n=1,469) +
     Human Benchmark (81M+ clicks) + World Athletics (100ms false-start rule).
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
FPS = 60
SAMPLE_RATE = 48000
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+0%"

ROOT = Path(__file__).resolve().parent.parent
DATA_CSV = ROOT / "experiments" / "data" / "reaction_time_woods_2015.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_reaction_time_2d_v4"
TTS_CACHE = ROOT / "experiments" / "tts_cache" / "reaction_time_v4"
OUT_VIDEO = OUT_DIR / "exp_reaction_time_2d_v4.mp4"
OUT_THUMB = OUT_DIR / "exp_reaction_time_2d_v4_thumbnail.jpg"

FONT_SERIF_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
FONT_SANS_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_SANS_REG = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
FONT_MONO_BOLD = "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"
FONT_MONO_REG = "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"

# Warm Editorial Paper & Ink Palette
C_PAPER = (245, 241, 232)
C_PAPER_CARD = (255, 253, 248)
C_GRID = (231, 224, 211)
C_INK = (20, 22, 25)
C_MUTED = (99, 94, 86)
C_FAINT = (165, 158, 146)
C_RED = (220, 38, 38)
C_RED_DARK = (153, 27, 27)
C_GREEN = (22, 163, 74)
C_GREEN_DARK = (21, 128, 61)
C_COBALT = (29, 78, 216)
C_COBALT_LIGHT = (219, 234, 254)
C_YELLOW = (253, 224, 71)
C_AMBER = (217, 119, 6)
C_WHITE = (255, 255, 255)

# 7 tight beats (74 words total, ~28s runtime, zero fluff)
NARRATION_BEATS = [
    "Tap to pause the second this turns green.",
    "Get ready. Eyes locked.",
    "Too slow? Round two. Don't blink.",
    "Across eighty million clicks, the global median is two-seventy-three milliseconds with phone lag.",
    "In calibrated labs, twenty-year-olds hit two hundred, and sixty-five-year-olds hit two-twenty-one.",
    "Here's the wild part. Your brain still spots the flash in one-thirty-one at every age. Only your finger slows down.",
    "Drop your millisecond score below. Replay to beat two hundred.",
]

# Explicit beat gaps (seconds): Beats 1->2 and 2->3 hold the live playable RED->GREEN flash windows!
BEAT_GAPS_S = [
    0.18,  # Beat 0 -> Beat 1 ("Tap to pause..." -> "Get ready. Eyes locked.")
    3.45,  # Beat 1 -> Beat 2 (Red Wait 1: ~2.15s + Live 60fps Green Flash 1: 0.70s + brief hold: 0.60s)
    2.65,  # Beat 2 -> Beat 3 (Short Surprise Red Wait 2: ~1.35s + Live 60fps Green Flash 2: 0.70s + hold: 0.60s)
    0.26,  # Beat 3 -> Beat 4
    0.28,  # Beat 4 -> Beat 5
    0.28,  # Beat 5 -> Beat 6
    0.00,
]


def load_verified_data() -> dict[str, dict[str, float | str]]:
    """Load and assert verified figures from experiments/data/reaction_time_woods_2015.csv."""
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict[str, float | str]] = {}
    with DATA_CSV.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows[r["category"]] = {
                "label": r["label"],
                "raw_ms": float(r["raw_ms"]),
                "calibrated_ms": float(r["calibrated_ms"]),
                "brain_sdt_ms": float(r["brain_sdt_ms"]),
                "motor_mit_ms": float(r["motor_mit_ms"]),
                "source": r["source"],
            }
    # Assert primary-source data invariants
    assert rows["false_start"]["calibrated_ms"] == 100.0
    assert rows["brain_floor"]["calibrated_ms"] == 131.0
    assert rows["age_18_24"]["calibrated_ms"] == 200.0
    assert rows["lab_mean"]["calibrated_ms"] == 213.0
    assert rows["age_59_65"]["calibrated_ms"] == 221.0
    assert rows["web_median"]["raw_ms"] == 273.0
    assert rows["age_18_24"]["brain_sdt_ms"] == rows["age_59_65"]["brain_sdt_ms"] == 131.0
    assert rows["age_59_65"]["motor_mit_ms"] - rows["age_18_24"]["motor_mit_ms"] == 21.0
    return rows


# ---------------------------------------------------------------------------
# Font cache & helpers
# ---------------------------------------------------------------------------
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


def ease_in_out(t: float) -> float:
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def lerp_rgb(c1: tuple[int, int, int], c2: tuple[int, int, int], u: float) -> tuple[int, int, int]:
    u = clamp(u)
    return (
        int(round(c1[0] + (c2[0] - c1[0]) * u)),
        int(round(c1[1] + (c2[1] - c1[1]) * u)),
        int(round(c1[2] + (c2[2] - c1[2]) * u)),
    )


def text_size(draw: ImageDraw.ImageDraw, text: str, fnt: ImageFont.FreeTypeFont) -> tuple[int, int]:
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0], box[3] - box[1]


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    fnt: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int] | tuple[int, int, int, int],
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
# TTS Synthesis with 5-attempt atomic retry + silence tightening + WordBoundary
# ---------------------------------------------------------------------------
def decode_mp3_to_mono_48k(mp3_path: Path) -> np.ndarray:
    chunks: list[np.ndarray] = []
    with av.open(str(mp3_path)) as container:
        stream = container.streams.audio[0]
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=SAMPLE_RATE)
        for frame in container.decode(stream):
            for rf in resampler.resample(frame):
                chunks.append(rf.to_ndarray()[0].astype(np.float32))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks)


def tighten_silences(
    mono: np.ndarray,
    words: list[dict[str, float | str]],
    max_sil_s: float = 0.22,
    trim_lead: bool = False,
) -> tuple[np.ndarray, list[dict[str, float | str]]]:
    """Cap internal digital dead air and optionally strip leading silence, remapping WordBoundary via cumsum."""
    if len(mono) == 0:
        return mono, words
    thresh = 0.006
    keep = np.ones(len(mono), dtype=bool)
    max_run = int(max_sil_s * SAMPLE_RATE)

    # Identify quiet runs
    quiet = np.abs(mono) <= thresh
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
        if i == 0 and trim_lead:
            # Leave at most 15ms before the first syllable for zero-lag t=0.00s start
            keep_lead = min(run_len, int(0.015 * SAMPLE_RATE))
            if run_len > keep_lead:
                keep[i : j - keep_lead] = False
        elif j == n:
            # Trim trailing digital tail to 40ms
            keep_tail = min(run_len, int(0.040 * SAMPLE_RATE))
            if run_len > keep_tail:
                keep[i + keep_tail : j] = False
        elif run_len > max_run:
            # Cap internal pauses
            keep[i + max_run : j] = False
        i = j

    prefix = np.cumsum(keep, dtype=np.int64)
    new_mono = mono[keep]

    def remap(t_s: float) -> float:
        idx = int(clamp(t_s * SAMPLE_RATE, 0, n - 1))
        return float(prefix[idx]) / SAMPLE_RATE

    remapped: list[dict[str, float | str]] = []
    for w in words:
        s0 = remap(float(w["start"]))
        s1 = max(s0 + 0.04, remap(float(w["end"])))
        remapped.append({"text": str(w["text"]), "start": s0, "end": s1})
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
            raise RuntimeError(f"Empty TTS output ({tmp_mp3.stat().st_size if tmp_mp3.exists() else 0} bytes)")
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
        clean_mono, clean_words = tighten_silences(raw_mono, raw_words, max_sil_s=0.22, trim_lead=True)

        # Apply subtle 15ms cosine fade in/out to prevent clicks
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
            all_words.append(
                {
                    "text": w["text"],
                    "start": b_start + float(w["start"]),
                    "end": b_start + float(w["end"]),
                    "beat": idx,
                }
            )
        beat_arrays.append(clean_mono)
        cursor = b_end

        gap_s = BEAT_GAPS_S[idx]
        if gap_s > 0:
            gap_n = int(round(gap_s * SAMPLE_RATE))
            beat_arrays.append(np.zeros(gap_n, dtype=np.float32))
            cursor += gap_n / SAMPLE_RATE

    # Short 0.45s crisp loop tail after final spoken word
    tail_n = int(round(0.45 * SAMPLE_RATE))
    beat_arrays.append(np.zeros(tail_n, dtype=np.float32))
    voice_mono = np.concatenate(beat_arrays)
    # Normalize voice to clean -2 dBFS peak
    peak = float(np.max(np.abs(voice_mono))) if len(voice_mono) else 1.0
    if peak > 1e-6:
        voice_mono = voice_mono * (0.82 / peak)
    return voice_mono, all_words, beat_spans


# ---------------------------------------------------------------------------
# Studio Stereo Audio Mix (Heartbeat ticks, Green GO Chime, Stopwatch, Paper SFX)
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


def synth_relay_tick(freq: float = 920.0, dur: float = 0.045) -> np.ndarray:
    t = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    env = np.exp(-t * 85.0)
    return (np.sin(2 * np.pi * freq * t) * 0.7 + np.sin(2 * np.pi * freq * 2.1 * t) * 0.3) * env


def synth_heartbeat(dur: float = 0.16) -> np.ndarray:
    t = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    f = 72.0 * np.exp(-t * 10.0) + 42.0
    phase = 2 * np.pi * np.cumsum(f) / SAMPLE_RATE
    env = np.sin(np.pi * np.minimum(t / 0.02, 1.0)) * np.exp(-t * 24.0)
    return np.sin(phase) * env


def synth_go_flash(dur: float = 0.42) -> np.ndarray:
    t = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    # Crisp bright two-tone studio trigger bell (G5 + D6 + transient click)
    click = np.exp(-t * 240.0) * np.sin(2 * np.pi * 2400.0 * t) * 0.65
    bell = (
        0.55 * np.sin(2 * np.pi * 783.99 * t) * np.exp(-t * 10.0)
        + 0.45 * np.sin(2 * np.pi * 1174.66 * t) * np.exp(-t * 13.0)
        + 0.25 * np.sin(2 * np.pi * 1567.98 * t) * np.exp(-t * 18.0)
    )
    return click + bell


def synth_stamp_thump(dur: float = 0.18) -> np.ndarray:
    t = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    rng = np.random.default_rng(42)
    noise = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t * 55.0) * 0.25
    thump = np.sin(2 * np.pi * (115.0 * np.exp(-t * 18.0) + 48.0) * t) * np.exp(-t * 20.0)
    return thump + noise


def synth_whoosh(dur: float = 0.22) -> np.ndarray:
    n = int(dur * SAMPLE_RATE)
    t = np.arange(n, dtype=np.float32) / SAMPLE_RATE
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n).astype(np.float32)
    # Smooth low-pass moving average for warm paper whoosh
    k = 18
    kernel = np.ones(k, dtype=np.float32) / k
    filt = np.convolve(noise, kernel, mode="same")
    env = np.sin(np.pi * (t / dur)) ** 1.6
    return filt * env * 1.4


def synth_ping(freq: float = 1046.5, dur: float = 0.22) -> np.ndarray:
    t = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    return (
        0.7 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 14.0)
        + 0.3 * np.sin(2 * np.pi * freq * 2.0 * t) * np.exp(-t * 22.0)
    )


def build_stereo_mix(
    voice_mono: np.ndarray,
    timeline: dict[str, float],
) -> np.ndarray:
    n = len(voice_mono)
    mix = np.zeros((2, n), dtype=np.float32)
    mix[0] = voice_mono
    mix[1] = voice_mono

    # Subtle warm editorial marimba/pulse underscore (very light, silent during red-wait suspense)
    t_arr = np.arange(n, dtype=np.float32) / SAMPLE_RATE
    # 120 BPM warm muted pulse (C3, G3, A2, F3 gentle editorial progression)
    chords = [
        (130.81, 196.00, 261.63),
        (146.83, 220.00, 293.66),
        (110.00, 164.81, 220.00),
        (174.61, 220.00, 261.63),
    ]
    bed_l = np.zeros(n, dtype=np.float32)
    bed_r = np.zeros(n, dtype=np.float32)
    step_s = 0.50
    step_n = int(step_s * SAMPLE_RATE)
    for si in range(int(n / step_n) + 1):
        s0 = si * step_n
        s1 = min(n, s0 + step_n)
        if s1 <= s0:
            break
        lt = np.arange(s1 - s0, dtype=np.float32) / SAMPLE_RATE
        f1, f2, f3 = chords[(si // 4) % len(chords)]
        env = np.exp(-lt * 5.2) * (1.0 - np.exp(-lt * 120.0))
        note = 0.45 * np.sin(2 * np.pi * f1 * lt) + 0.32 * np.sin(2 * np.pi * f2 * lt) + 0.23 * np.sin(2 * np.pi * f3 * lt)
        bed_l[s0:s1] = note * env
        bed_r[s0:s1] = (0.45 * np.sin(2 * np.pi * f1 * lt + 0.25) + 0.32 * np.sin(2 * np.pi * f2 * lt - 0.2) + 0.23 * np.sin(2 * np.pi * f3 * lt)) * env

    # Anti-pumping smooth envelope ducking (0.75s window)
    voice_env = np.abs(voice_mono)
    win = int(0.75 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(voice_env, kernel, mode="same")
    duck = np.clip(0.15 - 0.11 * np.clip(smooth_v * 14.0, 0.0, 1.0), 0.045, 0.15)

    # Extra tension drop during Red Wait 1 & 2 (so the green GO flash hits like thunder!)
    for ws, we in [
        (timeline["r1_red_start"], timeline["r1_flash"]),
        (timeline["r2_red_start"], timeline["r2_flash"]),
    ]:
        i0 = int(clamp(ws * SAMPLE_RATE, 0, n))
        i1 = int(clamp(we * SAMPLE_RATE, 0, n))
        duck[i0:i1] *= 0.25

    mix[0] += bed_l * duck
    mix[1] += bed_r * duck

    # --- Interactive SFX ---
    # Round 1: 5 F1 red lights lighting up + 2 heartbeats + GREEN GO FLASH + stopwatch ticks
    r1_rs = timeline["r1_red_start"]
    r1_fl = timeline["r1_flash"]
    light_span = (r1_fl - r1_rs) * 0.66
    for li in range(5):
        lt = r1_rs + (li / 5.0) * light_span
        add_sfx_stereo(mix, lt, synth_relay_tick(780.0 + li * 45.0), gain=0.26, pan=(li - 2) * 0.18)
    add_sfx_stereo(mix, r1_fl - 0.55, synth_heartbeat(), gain=0.32)
    add_sfx_stereo(mix, r1_fl - 0.22, synth_heartbeat(), gain=0.36)
    add_sfx_stereo(mix, r1_fl, synth_go_flash(), gain=0.52)
    for k in range(1, 7):
        add_sfx_stereo(mix, r1_fl + k * 0.10, synth_relay_tick(1450.0, 0.025), gain=0.14)

    # Round 2: shorter surprise wait -> 3 fast red lights + GREEN GO FLASH #2
    r2_rs = timeline["r2_red_start"]
    r2_fl = timeline["r2_flash"]
    add_sfx_stereo(mix, r2_rs, synth_whoosh(), gain=0.22)
    for li in range(3):
        lt = r2_rs + (li / 3.0) * (r2_fl - r2_rs) * 0.65
        add_sfx_stereo(mix, lt, synth_relay_tick(880.0 + li * 65.0), gain=0.28, pan=(li - 1) * 0.22)
    add_sfx_stereo(mix, r2_fl, synth_go_flash(), gain=0.55)
    for k in range(1, 7):
        add_sfx_stereo(mix, r2_fl + k * 0.10, synth_relay_tick(1520.0, 0.025), gain=0.14)

    # Phase transitions & data pops
    add_sfx_stereo(mix, timeline["bench_start"], synth_whoosh(), gain=0.28)
    add_sfx_stereo(mix, timeline["bench_start"] + 0.35, synth_ping(659.25), gain=0.20, pan=0.2)
    add_sfx_stereo(mix, timeline["age_start"] + 0.20, synth_ping(783.99), gain=0.22, pan=-0.2)
    add_sfx_stereo(mix, timeline["age_start"] + 1.35, synth_ping(880.00), gain=0.22, pan=0.2)
    add_sfx_stereo(mix, timeline["twist_start"], synth_whoosh(), gain=0.30)
    add_sfx_stereo(mix, timeline["twist_start"] + 1.25, synth_stamp_thump(), gain=0.45)
    add_sfx_stereo(mix, timeline["twist_start"] + 2.60, synth_ping(1046.5), gain=0.26)
    add_sfx_stereo(mix, timeline["cta_start"], synth_stamp_thump(), gain=0.30)

    # Soft limiting
    mix = np.tanh(mix * 1.05).astype(np.float32)
    return mix


# ---------------------------------------------------------------------------
# Pre-baked Warm Paper Background
# ---------------------------------------------------------------------------
def build_paper_background() -> Image.Image:
    rng = np.random.default_rng(2026)
    base = np.zeros((HEIGHT, WIDTH, 3), dtype=np.float32)
    base[:, :, 0] = C_PAPER[0]
    base[:, :, 1] = C_PAPER[1]
    base[:, :, 2] = C_PAPER[2]

    # Subtle paper fiber grain
    noise = rng.normal(0.0, 2.8, size=(HEIGHT, WIDTH, 1)).astype(np.float32)
    # Soft edge warmth vignette
    yy = np.linspace(-1.0, 1.0, HEIGHT, dtype=np.float32)[:, None]
    xx = np.linspace(-1.0, 1.0, WIDTH, dtype=np.float32)[None, :]
    vig = (xx * xx * 0.45 + yy * yy * 0.55)[:, :, None] * 14.0
    img_arr = np.clip(base + noise - vig, 0, 255).astype(np.uint8)
    bg = Image.fromarray(img_arr, mode="RGB")

    # Faint architectural drafting grid
    d = ImageDraw.Draw(bg)
    for x in range(48, WIDTH, 48):
        d.line([(x, 0), (x, HEIGHT)], fill=C_GRID, width=1)
    for y in range(48, HEIGHT, 48):
        d.line([(0, y), (WIDTH, y)], fill=C_GRID, width=1)
    return bg


# ---------------------------------------------------------------------------
# Recurring 2D Minimalist Mascot: "Stick-YOU"
# ---------------------------------------------------------------------------
def draw_stick_you(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    scale: float = 1.0,
    pose: str = "ready",
    phase_t: float = 0.0,
    tag_text: str | None = "YOU",
) -> None:
    """Crisp editorial minimalist ink character with cobalt headband/badge."""
    s = scale
    ink_w = max(3, int(round(7 * s)))
    head_r = int(round(26 * s))

    bob = 0.0
    if pose == "ready":
        bob = math.sin(phase_t * 14.0) * 2.5 * s
    elif pose == "slam":
        bob = 8.0 * s * math.exp(-phase_t * 10.0)
    elif pose == "walk":
        bob = abs(math.sin(phase_t * 12.0)) * -7.0 * s
    elif pose == "eureka":
        bob = math.sin(phase_t * 8.0) * -4.0 * s

    hx = cx
    hy = cy - 68 * s + bob

    # Head (warm paper fill with thick carbon ink outline + cobalt headband)
    draw.ellipse(
        (hx - head_r, hy - head_r, hx + head_r, hy + head_r),
        fill=C_PAPER_CARD,
        outline=C_INK,
        width=ink_w,
    )
    # Signature cobalt headband across forehead
    hb_y = hy - int(9 * s)
    draw.line([(hx - head_r + 3, hb_y), (hx + head_r - 3, hb_y)], fill=C_COBALT, width=max(4, int(9 * s)))

    # Expressive eyes
    ey = hy + int(3 * s)
    ex_off = int(9 * s)
    er = max(2, int(4 * s))
    if pose == "ready":
        # Wide focused eyes
        draw.ellipse((hx - ex_off - er, ey - er, hx - ex_off + er, ey + er), fill=C_INK)
        draw.ellipse((hx + ex_off - er, ey - er, hx + ex_off + er, ey + er), fill=C_INK)
        # Sweat drop trembling
        sw_x = hx + head_r + int(12 * s)
        sw_y = hy - int(8 * s) + int(math.sin(phase_t * 18.0) * 3 * s)
        draw.polygon(
            [(sw_x, sw_y - int(10 * s)), (sw_x - int(6 * s), sw_y + int(4 * s)), (sw_x + int(6 * s), sw_y + int(4 * s))],
            fill=C_COBALT,
        )
        draw.ellipse((sw_x - int(6 * s), sw_y - int(1 * s), sw_x + int(6 * s), sw_y + int(9 * s)), fill=C_COBALT)
    elif pose == "slam":
        # Intense determined eyes + open mouth
        draw.line([(hx - ex_off - 4 * s, ey - 3 * s), (hx - ex_off + 4 * s, ey + 2 * s)], fill=C_INK, width=max(2, int(4 * s)))
        draw.line([(hx + ex_off + 4 * s, ey - 3 * s), (hx + ex_off - 4 * s, ey + 2 * s)], fill=C_INK, width=max(2, int(4 * s)))
        draw.ellipse((hx - 5 * s, ey + 8 * s, hx + 5 * s, ey + 16 * s), fill=C_RED)
    else:
        draw.ellipse((hx - ex_off - er, ey - er, hx - ex_off + er, ey + er), fill=C_INK)
        draw.ellipse((hx + ex_off - er, ey - er, hx + ex_off + er, ey + er), fill=C_INK)
        draw.arc((hx - 8 * s, ey + 4 * s, hx + 8 * s, ey + 15 * s), start=15, end=165, fill=C_INK, width=max(2, int(3 * s)))

    # Torso
    neck_y = hy + head_r
    hip_y = cy + 2 * s + bob * 0.5
    draw.line([(hx, neck_y), (hx, hip_y)], fill=C_INK, width=ink_w)

    # Arms & legs by pose
    sh_y = neck_y + 12 * s
    if pose == "ready":
        # Poised right arm hovering over buzzer!
        draw.line([(hx, sh_y), (hx - 24 * s, sh_y + 24 * s)], fill=C_INK, width=ink_w)
        hover = math.sin(phase_t * 20.0) * 3.0 * s
        draw.line([(hx, sh_y), (hx + 34 * s, sh_y + 4 * s + hover), (hx + 58 * s, sh_y + 18 * s + hover)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx - 18 * s, cy + 44 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx + 18 * s, cy + 44 * s)], fill=C_INK, width=ink_w)
    elif pose == "slam":
        # Arm slammed DOWN on buzzer with impact rays!
        draw.line([(hx, sh_y), (hx - 28 * s, sh_y - 12 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + 36 * s, sh_y + 16 * s), (hx + 58 * s, sh_y + 38 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx - 22 * s, cy + 44 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx + 22 * s, cy + 44 * s)], fill=C_INK, width=ink_w)
        # Impact star lines
        bx, by = hx + 58 * s, sh_y + 38 * s
        for ang in (-140, -100, -55, -15):
            rad = math.radians(ang)
            r0, r1 = 16 * s, 32 * s
            draw.line(
                [(bx + math.cos(rad) * r0, by + math.sin(rad) * r0), (bx + math.cos(rad) * r1, by + math.sin(rad) * r1)],
                fill=C_YELLOW,
                width=max(3, int(5 * s)),
            )
    elif pose == "walk":
        swing = math.sin(phase_t * 12.0) * 20 * s
        draw.line([(hx, sh_y), (hx - swing, sh_y + 24 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + swing, sh_y + 24 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx - swing, cy + 44 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx + swing, cy + 44 * s)], fill=C_INK, width=ink_w)
    elif pose == "eureka":
        # Pointing up with yellow lightbulb spark above head!
        draw.line([(hx, sh_y), (hx - 24 * s, sh_y + 22 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + 30 * s, sh_y - 24 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx - 16 * s, cy + 44 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx + 16 * s, cy + 44 * s)], fill=C_INK, width=ink_w)
        # Glowing lightbulb above head
        lx, ly = hx, hy - head_r - 30 * s
        draw.ellipse((lx - 14 * s, ly - 14 * s, lx + 14 * s, ly + 14 * s), fill=C_YELLOW, outline=C_INK, width=3)
        for ang in range(-160, -10, 35):
            rad = math.radians(ang)
            draw.line(
                [(lx + math.cos(rad) * 20 * s, ly + math.sin(rad) * 20 * s), (lx + math.cos(rad) * 30 * s, ly + math.sin(rad) * 30 * s)],
                fill=C_AMBER,
                width=3,
            )
    elif pose == "heavy_hand":
        # Holding a heavy ink weight ("+21 ms MOTOR")
        draw.line([(hx, sh_y), (hx - 22 * s, sh_y + 22 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + 34 * s, sh_y + 26 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx - 16 * s, cy + 44 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx + 16 * s, cy + 44 * s)], fill=C_INK, width=ink_w)
        # Heavy weight block on hand
        wx, wy = hx + 36 * s, sh_y + 34 * s
        draw.rounded_rectangle((wx - 16 * s, wy - 6 * s, wx + 16 * s, wy + 20 * s), radius=4, fill=C_RED, outline=C_INK, width=3)

    if tag_text:
        f_tag = font(FONT_SANS_BOLD, max(18, int(22 * s)))
        tw, th = text_size(draw, tag_text, f_tag)
        px0 = int(hx - tw / 2 - 10)
        py0 = int(cy + 52 * s)
        draw.rounded_rectangle((px0, py0, px0 + tw + 20, py0 + th + 10), radius=8, fill=C_COBALT)
        draw_centered_text(draw, hx, py0 + (th + 10) / 2, tag_text, f_tag, C_WHITE)


# ---------------------------------------------------------------------------
# Subtitles (Warm Editorial Carbon Pill + Yellow Active Word, Frame 0 active)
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
    # Merge any 1-word orphan chunk back into its same-beat predecessor
    merged: list[dict] = []
    for ch in chunks:
        if merged and len(ch["words"]) == 1 and ch["words"][0]["beat"] == merged[-1]["words"][-1]["beat"]:
            merged[-1]["words"].extend(ch["words"])
            merged[-1]["end"] = ch["end"]
        else:
            merged.append(ch)
    return merged


def draw_subtitles(draw: ImageDraw.ImageDraw, t: float, chunks: list[dict], timeline: dict[str, float]) -> None:
    # During the live GREEN flash (0.7s), hide bottom text so eyes stay 100% locked on the stopwatch!
    if (timeline["r1_flash"] - 0.05 <= t <= timeline["r1_flash"] + 0.85) or (
        timeline["r2_flash"] - 0.05 <= t <= timeline["r2_flash"] + 0.85
    ):
        # Show punchy action cue instead of spoken subtitle
        pill = (150, 1458, 930, 1546)
        draw_editorial_box(draw, pill, fill=C_GREEN_DARK, outline=C_INK, width=4, radius=18, shadow_offset=6)
        draw_centered_text(draw, 540, 1502, "TAP SCREEN TO PAUSE NOW!", font(FONT_SANS_BOLD, 38), C_WHITE)
        return

    # Always pick nearest/active chunk so Frame 0 (t=0.00s) is populated and zero empty flashes occur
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
    # Measure total width
    space_w = text_size(draw, " ", f_sub)[0]
    w_widths = [text_size(draw, str(w["text"]), f_sub)[0] for w in words]
    total_w = sum(w_widths) + space_w * max(0, len(words) - 1)
    pad_x = 34
    pill_w = min(880, total_w + pad_x * 2)
    cx = 540
    x0 = int(cx - pill_w / 2)
    y0, y1 = 1456, 1546
    draw_editorial_box(draw, (x0, y0, x0 + pill_w, y1), fill=C_INK, outline=C_INK, width=3, radius=18, shadow_offset=6)

    cur_x = cx - total_w / 2
    cy = (y0 + y1) / 2
    for w, ww in zip(words, w_widths):
        is_spoken = float(w["start"]) - 0.04 <= t <= float(w["end"]) + 0.14
        col = C_YELLOW if is_spoken else C_PAPER
        draw_centered_text(draw, cur_x + ww / 2, cy, str(w["text"]), f_sub, col)
        cur_x += ww + space_w


# ---------------------------------------------------------------------------
# Phase Renderers
# ---------------------------------------------------------------------------
def draw_masthead(draw: ImageDraw.ImageDraw, t: float, headline: str, highlight_sub: str | None, hl_color: tuple[int, int, int], hl_prog: float) -> None:
    # Top editorial masthead bar (y = 148..212) — aligned cleanly with card x=70..1010
    draw_editorial_box(draw, (70, 148, 372, 212), fill=C_INK, outline=C_INK, width=3, radius=12, shadow_offset=5)
    draw_centered_text(draw, 221, 180, "BRAIN TEST #1", font(FONT_SANS_BOLD, 30), C_YELLOW)

    # Right live indicator pill (y=148..212 is well above right-rail UI at y=1020..1720)
    draw_editorial_box(draw, (748, 148, 1010, 212), fill=C_PAPER_CARD, outline=C_INK, width=3, radius=12, shadow_offset=5)
    pulse = 0.5 + 0.5 * math.sin(t * 7.0)
    dot_c = lerp_rgb(C_RED, C_RED_DARK, pulse)
    draw.ellipse((770, 169, 792, 191), fill=dot_c)
    draw_centered_text(draw, 898, 180, "60 FPS LIVE", font(FONT_MONO_BOLD, 26), C_INK)

    # Upper editorial serif headline (y = 248..352)
    f_head = font(FONT_SERIF_BOLD, 62)
    hw, hh = text_size(draw, headline, f_head)
    if hw > 920:
        f_head = font(FONT_SERIF_BOLD, 54)
        hw, hh = text_size(draw, headline, f_head)

    cx = 540
    x_start = cx - hw / 2
    cy = 302

    # Animated highlighter marker swipe behind target substring!
    if highlight_sub and highlight_sub in headline and hl_prog > 0.01:
        idx = headline.index(highlight_sub)
        prefix = headline[:idx]
        pre_w = text_size(draw, prefix, f_head)[0] if prefix else 0
        sub_w = text_size(draw, highlight_sub, f_head)[0]
        hx0 = int(x_start + pre_w - 8)
        hx1 = int(hx0 + (sub_w + 16) * ease_out_cubic(hl_prog))
        draw.rounded_rectangle((hx0, int(cy - 10), hx1, int(cy + hh / 2 + 12)), radius=6, fill=hl_color)

    draw_centered_text(draw, cx, cy, headline, f_head, C_INK)


def draw_live_test_card(
    draw: ImageDraw.ImageDraw,
    t: float,
    round_num: int,
    red_start: float,
    flash_t: float,
    card_rect: tuple[int, int, int, int],
) -> None:
    x0, y0, x1, y1 = card_rect
    cx = (x0 + x1) / 2
    is_green = t >= flash_t
    dt_flash = t - flash_t

    if not is_green:
        # RED WAIT STATE — tactile vermilion chamber with 5 F1-style lights + Stick-YOU poised
        draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

        # Round pill header inside card
        round_label = f"ROUND {round_num} OF 2  ·  WAIT FOR GREEN"
        draw.rounded_rectangle((x0 + 36, y0 + 28, x1 - 36, y0 + 88), radius=14, fill=C_INK)
        draw_centered_text(draw, cx, y0 + 58, round_label, font(FONT_MONO_BOLD, 28), C_PAPER)

        # Big vermilion signal chamber
        ch_rect = (x0 + 36, y0 + 112, x1 - 36, y0 + 690)
        # Subtle breathing pulse
        breath = 0.5 + 0.5 * math.sin(t * 6.5)
        bg_red = lerp_rgb(C_RED, (200, 30, 30), breath * 0.4)
        draw.rounded_rectangle(ch_rect, radius=24, fill=bg_red, outline=C_INK, width=5)

        # Concentric tension rings inside red chamber
        ch_cy = (ch_rect[1] + ch_rect[3]) / 2
        for k in range(3):
            rr = ((t * 140.0 + k * 115.0) % 340.0) + 70.0
            if rr < 275:
                draw.ellipse((cx - rr, ch_cy - rr, cx + rr, ch_cy + rr), outline=(248, 113, 113), width=3)

        # 5 F1-style countdown lights lighting up 1-by-1
        n_lights = 5 if round_num == 1 else 3
        span = max(0.2, (flash_t - red_start) * 0.66)
        lit_count = 0
        if t >= red_start:
            lit_count = min(n_lights, int(((t - red_start) / span) * n_lights) + 1)

        spacing = 128 if n_lights == 5 else 170
        start_lx = cx - ((n_lights - 1) * spacing) / 2
        ly = y0 + 235
        for li in range(n_lights):
            lx = start_lx + li * spacing
            is_lit = li < lit_count
            fill_l = C_YELLOW if is_lit else (115, 22, 22)
            draw.ellipse((lx - 38, ly - 38, lx + 38, ly + 38), fill=fill_l, outline=C_INK, width=5)
            if is_lit:
                draw.ellipse((lx - 18, ly - 18, lx + 18, ly + 18), fill=C_WHITE)

        # Giant WAIT text
        wait_word = "WAIT..." if round_num == 1 else "DON'T BLINK..."
        draw_centered_text(draw, cx, y0 + 440, wait_word, font(FONT_SANS_BOLD, 92 if round_num == 1 else 78), C_WHITE)
        sub_cue = "Tap to pause the instant this turns GREEN"
        draw_centered_text(draw, cx, y0 + 555, sub_cue, font(FONT_SANS_BOLD, 31), (254, 226, 226))

        # Target badge strip at bottom of chamber
        draw.rounded_rectangle((x0 + 96, y0 + 602, x1 - 96, y0 + 662), radius=12, fill=C_RED_DARK)
        draw_centered_text(draw, cx, y0 + 632, "TARGET TO BEAT:  273 MS (GLOBAL MEDIAN)", font(FONT_MONO_BOLD, 25), C_YELLOW)

        # Bottom floor inside card: Stick-YOU poised at physical red buzzer
        floor_y = y1 - 76
        draw.line([(x0 + 48, floor_y), (x1 - 48, floor_y)], fill=C_INK, width=4)
        draw_stick_you(draw, cx - 75, floor_y - 44, scale=1.25, pose="ready", phase_t=t, tag_text="YOU")
        # Physical buzzer pedestal on right of Stick-YOU
        bx = cx + 65
        draw.rounded_rectangle((bx - 56, floor_y - 46, bx + 56, floor_y), radius=10, fill=C_INK)
        draw.rounded_rectangle((bx - 38, floor_y - 68, bx + 38, floor_y - 40), radius=12, fill=C_RED, outline=C_INK, width=4)
        draw_centered_text(draw, bx + 168, floor_y - 38, "POISED...", font(FONT_MONO_BOLD, 26), C_MUTED)

    else:
        # LIVE EMERALD GREEN FLASH — TRUE 60FPS MILLISECOND STOPWATCH!
        live_ms = min(650, int(round(dt_flash * 1000.0)))
        done_counting = dt_flash >= 0.65

        # Full-card vivid emerald snap!
        bg_c = C_GREEN if not done_counting else C_GREEN_DARK
        draw_editorial_box(draw, card_rect, fill=bg_c, outline=C_INK, width=5, radius=28, shadow_offset=12)

        # Radial impact ink lines on first 0.18s
        if dt_flash < 0.18:
            for ang in range(0, 360, 24):
                rad = math.radians(ang)
                r0 = 260 + dt_flash * 400
                r1 = r0 + 70
                draw.line(
                    [(cx + math.cos(rad) * r0, y0 + 380 + math.sin(rad) * r0), (cx + math.cos(rad) * r1, y0 + 380 + math.sin(rad) * r1)],
                    fill=C_YELLOW,
                    width=5,
                )

        # Top banner
        top_txt = f"ROUND {round_num}  ·  GO! TAP TO PAUSE!" if not done_counting else f"ROUND {round_num} COMPLETE  ·  WHAT DID YOU HIT?"
        draw.rounded_rectangle((x0 + 36, y0 + 28, x1 - 36, y0 + 92), radius=14, fill=C_INK)
        draw_centered_text(draw, cx, y0 + 60, top_txt, font(FONT_MONO_BOLD, 28), C_YELLOW)

        # Giant white stopwatch plate in center for razor-sharp 60fps legibility on pause!
        plate = (x0 + 44, y0 + 135, x1 - 44, y0 + 495)
        draw_editorial_box(draw, plate, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=24, shadow_offset=8)

        ms_str = f"{live_ms:03d} ms"
        draw_centered_text(draw, cx, y0 + 288, ms_str, font(FONT_MONO_BOLD, 164), C_INK)

        # Live tier status badge right under stopwatch (updates in real time!)
        if live_ms < 100:
            tier_txt, tier_bg, tier_fg = "FALSE START (<100 MS)", C_RED, C_WHITE
        elif live_ms <= 200:
            tier_txt, tier_bg, tier_fg = "ELITE TIER  (<=200 MS!)", C_COBALT, C_WHITE
        elif live_ms <= 225:
            tier_txt, tier_bg, tier_fg = "LAB AVERAGE  (213 MS)", C_GREEN, C_WHITE
        elif live_ms <= 275:
            tier_txt, tier_bg, tier_fg = "GLOBAL MEDIAN  (273 MS)", C_AMBER, C_WHITE
        else:
            tier_txt, tier_bg, tier_fg = "SLOWER THAN MEDIAN (>273 MS)", C_INK, C_YELLOW

        draw.rounded_rectangle((x0 + 95, y0 + 398, x1 - 95, y0 + 466), radius=14, fill=tier_bg)
        draw_centered_text(draw, cx, y0 + 432, tier_txt, font(FONT_SANS_BOLD, 34), tier_fg)

        # Live horizontal progress bar across 0..500 ms with threshold notches
        bar_x0, bar_x1 = x0 + 64, x1 - 64
        bar_y0, bar_y1 = y0 + 545, y0 + 605
        draw.rounded_rectangle((bar_x0, bar_y0, bar_x1, bar_y1), radius=14, fill=C_PAPER_CARD, outline=C_INK, width=4)
        fill_u = clamp(live_ms / 500.0)
        if fill_u > 0.01:
            fx1 = int(bar_x0 + (bar_x1 - bar_x0) * fill_u)
            draw.rounded_rectangle((bar_x0 + 4, bar_y0 + 4, max(bar_x0 + 16, fx1 - 4), bar_y1 - 4), radius=10, fill=C_YELLOW)

        # Threshold ticks on progress bar
        for ms_mark, lbl in [(100, "100"), (200, "200"), (273, "273"), (400, "400")]:
            mx = int(bar_x0 + (bar_x1 - bar_x0) * (ms_mark / 500.0))
            draw.line([(mx, bar_y0 - 8), (mx, bar_y1 + 8)], fill=C_INK, width=4)
            draw_centered_text(draw, mx, bar_y1 + 30, lbl, font(FONT_MONO_BOLD, 24), C_WHITE)

        # Bottom floor: Stick-YOU SLAMMING the buzzer!
        floor_card = (x0 + 44, y0 + 688, x1 - 44, y1 - 34)
        draw.rounded_rectangle(floor_card, radius=20, fill=C_PAPER_CARD, outline=C_INK, width=4)
        floor_y = floor_card[3] - 46
        draw.line([(floor_card[0] + 28, floor_y), (floor_card[2] - 28, floor_y)], fill=C_INK, width=4)
        slam_pose = "slam" if dt_flash >= 0.16 else "ready"
        draw_stick_you(draw, cx - 75, floor_y - 42, scale=1.22, pose=slam_pose, phase_t=max(0.0, dt_flash - 0.16), tag_text="YOU")
        bx = cx + 65
        draw.rounded_rectangle((bx - 56, floor_y - 44, bx + 56, floor_y), radius=10, fill=C_INK)
        btn_h = 12 if slam_pose == "slam" else 26
        draw.rounded_rectangle((bx - 38, floor_y - 44 - btn_h, bx + 38, floor_y - 40), radius=10, fill=C_GREEN, outline=C_INK, width=4)
        stamp_t = "SMASHED!" if slam_pose == "slam" else "REACT!"
        draw_centered_text(draw, bx + 178, floor_y - 36, stamp_t, font(FONT_SANS_BOLD, 30), C_GREEN_DARK)


def draw_benchmarks_card(
    draw: ImageDraw.ImageDraw,
    t: float,
    bench_start: float,
    age_start: float,
    data: dict[str, dict[str, float | str]],
    card_rect: tuple[int, int, int, int],
) -> None:
    x0, y0, x1, y1 = card_rect
    cx = (x0 + x1) / 2
    draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

    # Top card header
    draw.rounded_rectangle((x0 + 36, y0 + 28, x1 - 36, y0 + 88), radius=14, fill=C_INK)
    draw_centered_text(draw, cx, y0 + 58, "VERIFIED HUMAN BENCHMARKS (MILLISECONDS)", font(FONT_MONO_BOLD, 25), C_PAPER)

    # 5 horizontal bars (lower ms = faster!)
    bars = [
        ("FALSE START LIMIT", "World Athletics rule", 100, "100 ms", C_RED, bench_start + 0.10),
        ("AGES 18-24 (LAB)", "Woods et al. calibrated", 200, "200 ms", C_GREEN, age_start + 0.15),
        ("ALL ADULTS (LAB)", "Mean ages 18-65", 213, "213 ms", C_COBALT, age_start + 0.65),
        ("AGES 59-65 (LAB)", "Only +21 ms slower!", 221, "221 ms", C_COBALT, age_start + 1.25),
        ("GLOBAL ONLINE MEDIAN", "81M+ clicks (w/ lag)", 273, "273 ms", C_AMBER, bench_start + 0.35),
    ]

    bar_left = x0 + 50
    bar_right = x1 - 185
    max_ms = 300.0
    row_y0 = y0 + 145
    row_step = 138

    # Subtle vertical gridlines (100, 200, 300 ms)
    for g_ms in (100, 200, 300):
        gx = int(bar_left + (bar_right - bar_left) * (g_ms / max_ms))
        draw.line([(gx, row_y0 - 20), (gx, row_y0 + row_step * 5 - 30)], fill=C_GRID, width=2)
        draw_centered_text(draw, gx, row_y0 - 34, f"{g_ms}ms", font(FONT_MONO_BOLD, 21), C_MUTED)

    f_lbl = font(FONT_SANS_BOLD, 27)
    f_sub = font(FONT_SANS_REG, 22)
    f_val = font(FONT_MONO_BOLD, 29)

    for idx, (title, sub, val_ms, val_str, col, start_t) in enumerate(bars):
        ry = row_y0 + idx * row_step
        prog = ease_out_cubic((t - start_t) / 0.55)

        # Label & dynamically spaced subtitle above bar
        draw.text((bar_left, ry - 4), title, font=f_lbl, fill=C_INK)
        tw = text_size(draw, title, f_lbl)[0]
        draw.text((bar_left + tw + 18, ry + 1), f"·  {sub}", font=f_sub, fill=C_MUTED)

        # Track background
        track = (bar_left, ry + 36, bar_right, ry + 92)
        draw.rounded_rectangle(track, radius=12, fill=C_PAPER, outline=C_INK, width=3)

        # Animated filled bar
        bw = int((bar_right - bar_left - 8) * (val_ms / max_ms) * prog)
        if bw > 14:
            draw.rounded_rectangle((bar_left + 4, ry + 40, bar_left + 4 + bw, ry + 88), radius=9, fill=col)

        # Crisp value pill on right of bar
        if prog > 0.15:
            vx0 = bar_right + 16
            draw.rounded_rectangle((vx0, ry + 38, vx0 + 126, ry + 90), radius=10, fill=col if idx in (1, 3, 4) else C_INK)
            draw_centered_text(draw, vx0 + 63, ry + 64, val_str, f_val, C_WHITE)

    # Editorial callout bracket highlighting ONLY +21 MS between Age 20 and Age 65
    if t >= age_start + 1.55:
        bp = ease_out_back((t - (age_start + 1.55)) / 0.40)
        box_y = y1 - 155
        draw_editorial_box(draw, (x0 + 48, box_y, x1 - 48, y1 - 36), fill=C_YELLOW, outline=C_INK, width=4, radius=18, shadow_offset=6)
        # Stick-YOU standing cleanly INSIDE the yellow box
        draw_stick_you(draw, x0 + 126, box_y + 78, scale=0.66, pose="walk", phase_t=t, tag_text=None)
        if bp > 0.2:
            draw.text((x0 + 196, box_y + 22), "45 YEARS OF AGING = ONLY +21 MS", font=font(FONT_SANS_BOLD, 33), fill=C_INK)
            draw.text((x0 + 196, box_y + 68), "So why did 65-year-olds barely slow down?", font=font(FONT_SANS_REG, 27), fill=C_INK)
    else:
        # Stick-YOU scanning along bottom
        u_walk = ease_in_out((t - bench_start) / max(0.5, age_start - bench_start + 1.4))
        sx = bar_left + 80 + (bar_right - bar_left - 160) * u_walk
        draw_stick_you(draw, sx, y1 - 92, scale=0.92, pose="walk", phase_t=t, tag_text="YOU")


def draw_twist_card(
    draw: ImageDraw.ImageDraw,
    t: float,
    twist_start: float,
    card_rect: tuple[int, int, int, int],
) -> None:
    x0, y0, x1, y1 = card_rect
    cx = (x0 + x1) / 2
    dt_tw = t - twist_start
    draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

    draw.rounded_rectangle((x0 + 36, y0 + 28, x1 - 36, y0 + 88), radius=14, fill=C_COBALT)
    draw_centered_text(draw, cx, y0 + 58, "THE NEUROSCIENCE SPLIT  (WOODS ET AL., N=1,469)", font(FONT_MONO_BOLD, 24), C_WHITE)

    # Legend pills
    draw.rounded_rectangle((x0 + 50, y0 + 114, x0 + 440, y0 + 162), radius=10, fill=C_COBALT)
    draw_centered_text(draw, x0 + 245, y0 + 138, "BRAIN SEES FLASH (SDT)", font(FONT_SANS_BOLD, 24), C_WHITE)

    draw.rounded_rectangle((x0 + 462, y0 + 114, x1 - 50, y0 + 162), radius=10, fill=C_RED)
    draw_centered_text(draw, (x0 + 462 + x1 - 50) / 2, y0 + 138, "FINGER MOVES (MOTOR)", font(FONT_SANS_BOLD, 24), C_WHITE)

    # Two giant stacked split bars: AGE 20 (131 + 69 = 200ms) vs AGE 65 (131 + 90 = 221ms)
    bar_x0 = x0 + 50
    bar_x1 = x1 - 50
    bar_w_full = bar_x1 - bar_x0  # 840px
    max_ms = 240.0

    p_brain = ease_out_cubic(dt_tw / 0.70)
    p_motor = ease_out_cubic((dt_tw - 0.85) / 0.70)
    p_stamp = ease_out_back((dt_tw - 1.35) / 0.40)

    brain_px = int(bar_w_full * (131.0 / max_ms) * p_brain)
    rows = [
        ("AGE 18 - 24", 131, 69, 200, y0 + 206),
        ("AGE 59 - 65", 131, 90, 221, y0 + 408),
    ]

    f_tot = font(FONT_MONO_BOLD, 29)
    for lbl, b_ms, m_ms, tot_ms, ry in rows:
        draw.text((bar_x0, ry), lbl, font=font(FONT_SANS_BOLD, 34), fill=C_INK)
        tot_s = f"TOTAL: {tot_ms} MS"
        tot_w = text_size(draw, tot_s, f_tot)[0]
        draw.text((bar_x1 - tot_w, ry + 3), tot_s, font=f_tot, fill=C_MUTED)

        by0, by1 = ry + 48, ry + 148
        # Outline track
        draw.rounded_rectangle((bar_x0, by0, bar_x1, by1), radius=14, fill=C_PAPER, outline=C_INK, width=4)

        # Left segment: BRAIN (131 ms — IDENTICAL!)
        if brain_px > 12:
            draw.rounded_rectangle((bar_x0 + 4, by0 + 4, bar_x0 + brain_px, by1 - 4), radius=10, fill=C_COBALT)
            if p_brain > 0.55:
                draw_centered_text(draw, bar_x0 + brain_px / 2, (by0 + by1) / 2, "131 ms", font(FONT_MONO_BOLD, 40), C_WHITE)

        # Right segment: FINGER MOTOR (69 ms vs 90 ms)
        m_px = int(bar_w_full * (m_ms / max_ms) * p_motor)
        if m_px > 12:
            mx0 = bar_x0 + brain_px + 4
            mx1 = min(bar_x1 - 4, mx0 + m_px)
            draw.rounded_rectangle((mx0, by0 + 4, mx1, by1 - 4), radius=10, fill=C_RED)
            if p_motor > 0.55:
                draw_centered_text(draw, (mx0 + mx1) / 2, (by0 + by1) / 2, f"+{m_ms} ms", font(FONT_MONO_BOLD, 34), C_WHITE)

    # Vertical dashed alignment line showing 131 ms is 100% LOCKED across both ages!
    if p_brain > 0.85:
        lx = bar_x0 + int(bar_w_full * (131.0 / max_ms))
        for yy in range(y0 + 248, y0 + 568, 18):
            draw.line([(lx, yy), (lx, min(y0 + 568, yy + 10))], fill=C_INK, width=4)

    # Editorial "0 MS LOST" stamp + twin Stick-YOU illustration (cleanly contained inside boxes!)
    if p_stamp > 0.05:
        box_y = y0 + 596
        # Left card: BRAIN = 0 MS LOST
        draw_editorial_box(draw, (x0 + 48, box_y, cx - 16, y1 - 36), fill=C_COBALT_LIGHT, outline=C_INK, width=4, radius=20, shadow_offset=6)
        draw_stick_you(draw, (x0 + 48 + cx - 16) / 2, box_y + 178, scale=0.92, pose="eureka", phase_t=t, tag_text=None)
        draw_centered_text(draw, (x0 + 48 + cx - 16) / 2, box_y + 266, "BRAIN SPEED", font(FONT_SANS_BOLD, 28), C_COBALT)
        draw.rounded_rectangle((x0 + 86, box_y + 296, cx - 54, box_y + 354), radius=10, fill=C_COBALT)
        draw_centered_text(draw, (x0 + 48 + cx - 16) / 2, box_y + 325, "0 MS LOST", font(FONT_MONO_BOLD, 32), C_WHITE)

        # Right card: FINGER = +21 MS LAG
        draw_editorial_box(draw, (cx + 16, box_y, x1 - 48, y1 - 36), fill=(254, 226, 226), outline=C_INK, width=4, radius=20, shadow_offset=6)
        draw_stick_you(draw, (cx + 16 + x1 - 48) / 2 - 10, box_y + 178, scale=0.92, pose="heavy_hand", phase_t=t, tag_text=None)
        draw_centered_text(draw, (cx + 16 + x1 - 48) / 2, box_y + 266, "FINGER OUTPUT", font(FONT_SANS_BOLD, 28), C_RED_DARK)
        draw.rounded_rectangle((cx + 54, box_y + 296, x1 - 86, box_y + 354), radius=10, fill=C_RED)
        draw_centered_text(draw, (cx + 16 + x1 - 48) / 2, box_y + 325, "+21 MS LAG", font(FONT_MONO_BOLD, 32), C_WHITE)


def draw_scorecard_cta(
    draw: ImageDraw.ImageDraw,
    t: float,
    cta_start: float,
    card_rect: tuple[int, int, int, int],
) -> None:
    x0, y0, x1, y1 = card_rect
    cx = (x0 + x1) / 2
    dt_c = t - cta_start
    draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

    draw.rounded_rectangle((x0 + 36, y0 + 28, x1 - 36, y0 + 92), radius=14, fill=C_INK)
    draw_centered_text(draw, cx, y0 + 60, "SCREENSHOT & FIND YOUR REACTION TIER", font(FONT_MONO_BOLD, 26), C_YELLOW)

    tiers = [
        ("< 200 ms", "ELITE / TOP LAB SPEED", "F1 & Esports zone", C_GREEN, C_WHITE),
        ("200 - 230 ms", "FAST  (LAB AVERAGE: 213)", "Beats 45 yrs of aging", C_COBALT, C_WHITE),
        ("231 - 273 ms", "ABOVE GLOBAL MEDIAN", "81M+ online clicks", C_INK, C_PAPER),
        ("131 ms", "BRAIN VISUAL FLOOR", "Unchanged to age 65!", C_YELLOW, C_INK),
    ]

    ry = y0 + 124
    for idx, (rng_txt, title, sub, bg, fg) in enumerate(tiers):
        pop = ease_out_cubic((dt_c - idx * 0.08) / 0.30)
        ox = int((1.0 - pop) * 40)
        row_r = (x0 + 48 + ox, ry, x1 - 48 + ox, ry + 144)
        draw_editorial_box(draw, row_r, fill=C_PAPER, outline=C_INK, width=4, radius=18, shadow_offset=6)

        # Left score badge
        b_r = (row_r[0] + 18, row_r[1] + 20, row_r[0] + 278, row_r[3] - 20)
        draw.rounded_rectangle(b_r, radius=12, fill=bg, outline=C_INK, width=3)
        draw_centered_text(draw, (b_r[0] + b_r[2]) / 2, (b_r[1] + b_r[3]) / 2, rng_txt, font(FONT_MONO_BOLD, 34), fg)

        # Right description
        draw.text((b_r[2] + 24, row_r[1] + 26), title, font=font(FONT_SANS_BOLD, 32), fill=C_INK)
        draw.text((b_r[2] + 24, row_r[1] + 76), sub, font=font(FONT_SANS_REG, 26), fill=C_MUTED)
        ry += 164

    # Bottom 1-number comment CTA + Stick-YOU (cleanly contained inside yellow box!)
    cta_y0 = y1 - 196
    draw_editorial_box(draw, (x0 + 48, cta_y0, x1 - 48, y1 - 36), fill=C_YELLOW, outline=C_INK, width=4, radius=20, shadow_offset=7)
    draw_stick_you(draw, x0 + 128, cta_y0 + 114, scale=0.68, pose="eureka", phase_t=t, tag_text=None)
    draw.text((x0 + 210, cta_y0 + 34), "COMMENT YOUR EXACT MS!", font=font(FONT_SANS_BOLD, 38), fill=C_INK)
    draw.text((x0 + 210, cta_y0 + 90), "Save this · Replay to beat 200 ms", font=font(FONT_SANS_BOLD, 28), fill=C_COBALT)


# ---------------------------------------------------------------------------
# Main Frame Composer
# ---------------------------------------------------------------------------
def render_frame(
    bg: Image.Image,
    t: float,
    timeline: dict[str, float],
    chunks: list[dict],
    data: dict[str, dict[str, float | str]],
) -> Image.Image:
    frame = bg.copy()
    draw = ImageDraw.Draw(frame)

    # Center editorial arena card: x = 70..1010
    card_rect = (70, 388, 1010, 1410)

    if t < timeline["r2_red_start"]:
        draw_masthead(draw, t, "TAP TO PAUSE ON GREEN", "ON GREEN", C_YELLOW, clamp(t / 0.55))
        draw_live_test_card(draw, t, 1, timeline["r1_red_start"], timeline["r1_flash"], card_rect)
    elif t < timeline["bench_start"]:
        draw_masthead(draw, t, "ROUND 2: BEAT 200 MS", "200 MS", C_YELLOW, clamp((t - timeline["r2_red_start"]) / 0.45))
        draw_live_test_card(draw, t, 2, timeline["r2_red_start"], timeline["r2_flash"], card_rect)
    elif t < timeline["twist_start"]:
        draw_masthead(draw, t, "WHERE DID YOU LAND?", "YOU", C_YELLOW, clamp((t - timeline["bench_start"]) / 0.50))
        draw_benchmarks_card(draw, t, timeline["bench_start"], timeline["age_start"], data, card_rect)
    elif t < timeline["cta_start"]:
        draw_masthead(draw, t, "YOUR BRAIN NEVER SLOWED", "NEVER SLOWED", C_YELLOW, clamp((t - timeline["twist_start"]) / 0.55))
        draw_twist_card(draw, t, timeline["twist_start"], card_rect)
    else:
        draw_masthead(draw, t, "WHAT WAS YOUR SCORE?", "YOUR SCORE?", C_YELLOW, clamp((t - timeline["cta_start"]) / 0.45))
        draw_scorecard_cta(draw, t, timeline["cta_start"], card_rect)

    # Subtitle pill (active from t=0.00s)
    draw_subtitles(draw, t, chunks, timeline)

    # Crisp editorial source citation (strictly above bottom safe-zone y <= 1650)
    src_txt = "Source: Woods et al. 2015 (Front. Hum. Neurosci., n=1,469) · Human Benchmark (81M+ clicks)"
    draw_centered_text(draw, 540, 1605, src_txt, font(FONT_SANS_REG, 21), C_MUTED)

    return frame


def render_thumbnail(bg: Image.Image) -> Image.Image:
    """2-tier high-contrast editorial cover (1:1 safe center y = 410..1510)."""
    img = bg.copy()
    d = ImageDraw.Draw(img)

    # Series badge in safe center top
    draw_editorial_box(d, (290, 440, 790, 524), fill=C_INK, outline=C_INK, width=4, radius=16, shadow_offset=8)
    draw_centered_text(d, 540, 482, "BRAIN TEST #1", font(FONT_SANS_BOLD, 46), C_YELLOW)

    # Split Red vs Green tactile card inside 1:1 center
    draw_editorial_box(d, (96, 570, 984, 1340), fill=C_GREEN, outline=C_INK, width=6, radius=32, shadow_offset=14)
    # Upper white stopwatch plate
    draw_editorial_box(d, (146, 625, 934, 960), fill=C_PAPER_CARD, outline=C_INK, width=5, radius=24, shadow_offset=8)
    draw_centered_text(d, 540, 755, "213 ms", font(FONT_MONO_BOLD, 168), C_INK)
    d.rounded_rectangle((220, 868, 860, 932), radius=12, fill=C_YELLOW)
    draw_centered_text(d, 540, 900, "CAN YOU BEAT 200 MS?", font(FONT_SANS_BOLD, 38), C_INK)

    # Lower contrast comparison strip
    draw_editorial_box(d, (146, 1005, 934, 1290), fill=C_PAPER_CARD, outline=C_INK, width=5, radius=24, shadow_offset=8)
    draw_stick_you(d, 275, 1175, scale=1.35, pose="slam", phase_t=0.05, tag_text=None)
    d.text((405, 1045), "TAP TO PAUSE", font=font(FONT_SERIF_BOLD, 60), fill=C_INK)
    d.text((405, 1122), "ON GREEN!", font=font(FONT_SERIF_BOLD, 66), fill=C_GREEN_DARK)
    d.rounded_rectangle((405, 1208, 888, 1262), radius=10, fill=C_RED)
    draw_centered_text(d, 646, 1235, "60 FPS LIVE REACTION TEST", font(FONT_MONO_BOLD, 28), C_WHITE)

    return img


# ---------------------------------------------------------------------------
# PyAV MP4 Encoder
# ---------------------------------------------------------------------------
def encode_video(
    bg: Image.Image,
    stereo_audio: np.ndarray,
    timeline: dict[str, float],
    chunks: list[dict],
    data: dict[str, dict[str, float | str]],
    out_mp4: Path,
) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    duration_s = stereo_audio.shape[1] / SAMPLE_RATE
    total_frames = int(math.ceil(duration_s * FPS))
    print(f"[reaction_2d_v4] Rendering {total_frames} frames ({duration_s:.2f}s @ {FPS}fps) -> {out_mp4}")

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
            img = render_frame(bg, t_s, timeline, chunks, data)
            vframe = av.VideoFrame.from_image(img)
            for pkt in vstream.encode(vframe):
                container.mux(pkt)
            if fi % 300 == 0 and fi > 0:
                print(f"  frame {fi}/{total_frames} ({100*fi/total_frames:.0f}%, {time.time()-t0_wall:.1f}s)")

        for pkt in vstream.encode():
            container.mux(pkt)

        # Encode stereo float32 planar audio in 1024-sample chunks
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

    print(f"[reaction_2d_v4] Done in {time.time()-t0_wall:.1f}s | Total duration: {duration_s:.2f}s")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--qa", default="", help="Pass 'auto' to save 4+ QA keyframes")
    parser.add_argument("--out", default=str(OUT_VIDEO))
    parser.add_argument("--thumb-out", default=str(OUT_THUMB))
    args = parser.parse_args()

    data = load_verified_data()
    voice_mono, words, beat_spans = build_voice_track()
    chunks = build_caption_chunks(words)
    duration_s = len(voice_mono) / SAMPLE_RATE

    # Exact synchronized phase timestamps anchored directly to spoken beats!
    b0_s, b0_e = beat_spans[0]
    b1_s, b1_e = beat_spans[1]
    b2_s, b2_e = beat_spans[2]
    b3_s, b3_e = beat_spans[3]
    b4_s, b4_e = beat_spans[4]
    b5_s, b5_e = beat_spans[5]
    b6_s, b6_e = beat_spans[6]

    timeline = {
        "r1_red_start": b1_s,
        "r1_flash": b1_e + 2.15,          # 2.15s red suspense -> live 60fps GREEN flash #1!
        "r2_red_start": b2_s - 0.05,      # switches to Round 2 right as Beat 2 starts
        "r2_flash": b2_e + 1.35,          # shorter 1.35s surprise wait -> live 60fps GREEN flash #2!
        "bench_start": b3_s - 0.08,       # Global 273ms online median + 100ms limit
        "age_start": b4_s - 0.05,         # Lab calibrated 200ms / 213ms / 221ms
        "twist_start": b5_s - 0.08,       # Brain 131ms flat vs Finger +21ms split!
        "cta_start": b6_s - 0.08,         # Saveable tier ladder + 1-number CTA
        "duration": duration_s,
    }
    print("[reaction_2d_v4] Timeline:", {k: round(v, 2) for k, v in timeline.items()})

    bg = build_paper_background()
    stereo = build_stereo_mix(voice_mono, timeline)

    # Save thumbnail
    thumb_path = Path(args.thumb_out)
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    render_thumbnail(bg).save(thumb_path, quality=94)
    print(f"[reaction_2d_v4] Saved thumbnail -> {thumb_path}")

    if args.qa == "auto":
        QA_DIR.mkdir(parents=True, exist_ok=True)
        qa_points = [
            ("01_frame0_hook.png", 0.12),
            ("02_round1_green_live.png", timeline["r1_flash"] + 0.213),
            ("03_benchmarks_age.png", timeline["age_start"] + 2.10),
            ("04_twist_brain_vs_finger.png", timeline["twist_start"] + 2.40),
            ("05_finale_scorecard.png", duration_s - 0.55),
        ]
        for fname, qt in qa_points:
            render_frame(bg, clamp(qt, 0.0, duration_s - 0.05), timeline, chunks, data).save(QA_DIR / fname)
            print(f"  QA saved: {QA_DIR / fname} (t={qt:.2f}s)")

    encode_video(bg, stereo, timeline, chunks, data, Path(args.out))


if __name__ == "__main__":
    main()
