#!/usr/bin/env python3
"""
EXPERIMENT 2D v4 #3 — "Will Your Resolution Survive Friday, Jan 8?" [2027 SPECIAL]
1080x1920 @ 30fps | 48 kHz Stereo AAC | Warm Editorial Paper & Ink 2D 100-Runner Survival Track

Verified Primary-Source Data (experiments/data/quitters_day_2027.csv):
  - Strava (2018, 31.5M Jan uploads): 2nd Friday of January = Quitter's Day -> Friday, Jan 8, 2027
  - Norcross & Vangarelli (1988, n=200): 1 wk 77%, 1 mo 55%, 3 mo 43%, 6 mo 40%, 2 yr 19%
    (53% of 2-year winners slipped at least once without quitting)
  - Norcross et al. (2002, J. Clin. Psychol., n=159 vs 123): 46% resolvers vs 4% non-resolvers
    continuously successful at 6 months (11.5x odds)
  - Oscarsson et al. (2020, PLOS ONE, n=1,066): Approach goals ("Start X") 58.9% vs Avoidance
    goals ("Quit X") 47.1% at 1 year (p=0.002)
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
DATA_CSV = ROOT / "experiments" / "data" / "quitters_day_2027.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_quitters_day_2d_v4"
TTS_CACHE = ROOT / "experiments" / "tts_cache" / "quitters_day_v4"
OUT_VIDEO = OUT_DIR / "exp_quitters_day_2027_2d_v4.mp4"
OUT_THUMB = OUT_DIR / "exp_quitters_day_2027_2d_v4_thumbnail.jpg"

FONT_SERIF_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
FONT_SANS_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_SANS_REG = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
FONT_MONO_BOLD = "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"

# Cohesive Warm Editorial Paper & Ink Palette (shared across 2D v4 series)
C_PAPER = (245, 241, 232)
C_PAPER_CARD = (255, 253, 248)
C_GRID = (231, 224, 211)
C_INK = (20, 22, 25)
C_MUTED = (99, 94, 86)
C_RED = (220, 38, 38)
C_RED_SOFT = (254, 226, 226)
C_RED_DARK = (153, 27, 27)
C_GREEN = (22, 163, 74)
C_GREEN_SOFT = (220, 252, 231)
C_GREEN_DARK = (21, 128, 61)
C_COBALT = (29, 78, 216)
C_COBALT_LIGHT = (219, 234, 254)
C_YELLOW = (253, 224, 71)
C_AMBER = (217, 119, 6)
C_WHITE = (255, 255, 255)

# 7 tight beats (94 words, ~29-31s, Beat 0 = 8 words!)
NARRATION_BEATS = [
    "Will your resolution survive Friday, January eighth?",
    "Strava calls it Quitter's Day. Watch one hundred resolvers race across a real two-year study.",
    "At week one, seventy-seven survive. By month one, nearly half are already gone.",
    "After three months, forty-three remain. And by year two, only nineteen cross the finish line.",
    "Still think resolutions are pointless? Resolvers beat non-resolvers forty-six percent to four at six months.",
    "And here's how to win: goals about starting a habit beat quitting a habit, fifty-nine percent to forty-seven.",
    "Drop your twenty-twenty-seven goal below, and save this before January eighth.",
]

BEAT_GAPS_S = [0.20, 0.25, 0.26, 0.28, 0.28, 0.28, 0.0]


def load_verified_data() -> dict[str, float]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    vals: dict[str, float] = {}
    with DATA_CSV.open("r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            vals[r["key"]] = float(r["pct"])
    assert vals["day_1"] == 100.0
    assert vals["week_1"] == 77.0
    assert vals["month_1"] == 55.0
    assert vals["month_3"] == 43.0
    assert vals["year_2"] == 19.0
    assert vals["resolvers_6m"] == 46.0 and vals["nonresolvers_6m"] == 4.0
    assert vals["approach_1y"] == 58.9 and vals["avoidance_1y"] == 47.1
    return vals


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


def tighten_silences(mono: np.ndarray, words: list[dict[str, float | str]], max_sil_s: float = 0.23) -> tuple[np.ndarray, list[dict[str, float | str]]]:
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
            beat_arrays.append(np.zeros(int(round(gap_s * SAMPLE_RATE)), dtype=np.float32))
            cursor += gap_s

    beat_arrays.append(np.zeros(int(round(0.55 * SAMPLE_RATE)), dtype=np.float32))
    voice_mono = np.concatenate(beat_arrays)
    peak = float(np.max(np.abs(voice_mono))) if len(voice_mono) else 1.0
    if peak > 1e-6:
        voice_mono = voice_mono * (0.82 / peak)
    return voice_mono, all_words, beat_spans


# ---------------------------------------------------------------------------
# Studio Stereo Audio Mix (Start Gun, Dropout Ticks, Stamp Impacts)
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


def synth_thump(heavy: bool = False) -> np.ndarray:
    dur = 0.22 if heavy else 0.14
    t = np.arange(int(dur * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    rng = np.random.default_rng(19 if heavy else 31)
    f = (105.0 if heavy else 145.0) * np.exp(-t * 16.0) + 42.0
    thump = np.sin(2 * np.pi * f * t) * np.exp(-t * (15.0 if heavy else 24.0))
    clack = rng.standard_normal(len(t)).astype(np.float32) * np.exp(-t * 55.0) * 0.30
    return thump + clack


def synth_ping(freq: float) -> np.ndarray:
    t = np.arange(int(0.24 * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    return 0.65 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 12.0) + 0.35 * np.sin(2 * np.pi * freq * 1.5 * t) * np.exp(-t * 18.0)


def synth_drop_tick(freq: float) -> np.ndarray:
    t = np.arange(int(0.03 * SAMPLE_RATE), dtype=np.float32) / SAMPLE_RATE
    return np.sin(2 * np.pi * freq * t) * np.exp(-t * 110.0)


def build_stereo_mix(voice_mono: np.ndarray, timeline: dict[str, float]) -> np.ndarray:
    n = len(voice_mono)
    mix = np.zeros((2, n), dtype=np.float32)
    mix[0] = voice_mono
    mix[1] = voice_mono

    # Energetic warm editorial marimba pulse
    chords = [
        (146.83, 220.00, 293.66),
        (164.81, 246.94, 329.63),
        (130.81, 196.00, 261.63),
        (196.00, 246.94, 293.66),
    ]
    bed_l = np.zeros(n, dtype=np.float32)
    bed_r = np.zeros(n, dtype=np.float32)
    step_n = int(0.40 * SAMPLE_RATE)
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

    # SFX synced to race gates, 11.5x slam, and approach-vs-avoidance twist
    add_sfx_stereo(mix, 0.06, synth_ping(880.0), gain=0.22)
    rng = np.random.default_rng(2027)
    for key, heavy in [("wk1", False), ("mo1", True), ("mo3", False), ("yr2", True)]:
        gt = timeline[key]
        add_sfx_stereo(mix, gt, synth_thump(heavy=heavy), gain=0.38 if heavy else 0.28)
        for k in range(10):
            add_sfx_stereo(mix, gt + 0.06 + k * 0.06, synth_drop_tick(float(rng.choice([440, 523, 587, 659]))), gain=0.09, pan=float(rng.uniform(-0.4, 0.4)))

    add_sfx_stereo(mix, timeline["comp_start"], synth_thump(heavy=False), gain=0.30)
    add_sfx_stereo(mix, timeline["comp_start"] + 1.45, synth_thump(heavy=True), gain=0.45)
    add_sfx_stereo(mix, timeline["twist_start"], synth_thump(heavy=False), gain=0.30)
    add_sfx_stereo(mix, timeline["twist_start"] + 1.80, synth_ping(1046.5), gain=0.30)
    add_sfx_stereo(mix, timeline["cta_start"], synth_thump(heavy=False), gain=0.28)

    return np.tanh(mix * 1.05).astype(np.float32)


# ---------------------------------------------------------------------------
# Warm Paper Background + Stick-YOU Mascot
# ---------------------------------------------------------------------------
def build_paper_background() -> Image.Image:
    rng = np.random.default_rng(2027)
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


def draw_stick_you(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float = 1.0, pose: str = "cheer", phase_t: float = 0.0) -> None:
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

    if pose == "stressed":
        # Worried flat/frown mouth + sweat drop
        draw.arc((hx - 8 * s, ey + 9 * s, hx + 8 * s, ey + 20 * s), start=195, end=345, fill=C_RED, width=max(2, int(4 * s)))
        sx, sy = hx + head_r + int(10 * s), hy - int(4 * s)
        draw.ellipse((sx - 5 * s, sy - 5 * s, sx + 5 * s, sy + 7 * s), fill=C_COBALT)
    else:
        draw.arc((hx - 8 * s, ey + 4 * s, hx + 8 * s, ey + 15 * s), start=15, end=165, fill=C_INK, width=max(2, int(3 * s)))

    neck_y = hy + head_r
    hip_y = cy + 2 * s + bob * 0.4
    sh_y = neck_y + 11 * s
    draw.line([(hx, neck_y), (hx, hip_y)], fill=C_INK, width=ink_w)

    if pose == "cheer":
        draw.line([(hx, sh_y), (hx - 24 * s, sh_y - 18 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + 24 * s, sh_y - 18 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx - 16 * s, cy + 40 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx + 16 * s, cy + 40 * s)], fill=C_INK, width=ink_w)
    elif pose == "stressed":
        draw.line([(hx, sh_y), (hx - 22 * s, sh_y + 22 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + 22 * s, sh_y + 22 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx - 14 * s, cy + 40 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx + 14 * s, cy + 40 * s)], fill=C_INK, width=ink_w)
    elif pose == "sprint":
        sw = math.sin(phase_t * 16.0) * 20 * s
        draw.line([(hx, sh_y), (hx - sw, sh_y + 18 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, sh_y), (hx + sw, sh_y + 18 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx - sw, cy + 40 * s)], fill=C_INK, width=ink_w)
        draw.line([(hx, hip_y), (hx + sw, cy + 40 * s)], fill=C_INK, width=ink_w)


# ---------------------------------------------------------------------------
# 100-Runner Live Survival Race Simulation (Norcross & Vangarelli 1988)
# ---------------------------------------------------------------------------
class RunnerRaceSim:
    """100 individual runners (99 charcoal + 1 Hero Cobalt YOU) racing left -> right across 5 milestones."""

    def __init__(self, timeline: dict[str, float]) -> None:
        self.n = 100
        self.rng = np.random.default_rng(202701)
        # Milestone x positions inside card (x=70..1010 -> track x=116..964)
        self.x_marks = [140.0, 340.0, 540.0, 740.0, 932.0]  # Start, Wk1(77), Mo1(55), Mo3(43), Yr2(19)
        self.t_marks = [0.0, timeline["wk1"], timeline["mo1"], timeline["mo3"], timeline["yr2"]]
        # Dropout waves matching exact Norcross 1988 percentages:
        # 23 drop at wk1 (77 left), 22 at mo1 (55 left), 12 at mo3 (43 left), 24 before yr2 (19 left)
        drop_stage = np.array([1] * 23 + [2] * 22 + [3] * 12 + [4] * 24 + [5] * 19, dtype=np.int32)
        self.rng.shuffle(drop_stage)
        drop_stage[0] = 5  # Hero YOU runner always survives to finish line!
        self.drop_stage = drop_stage

        # Lane y in track (y = 655..1075 -> 420px tall stadium track)
        self.lane_y = np.linspace(672.0, 1058.0, self.n).astype(np.float32)
        self.rng.shuffle(self.lane_y)
        self.lane_y[0] = 865.0  # Hero YOU centered cleanly on track!

        self.x_jitter = self.rng.uniform(-24.0, 24.0, self.n).astype(np.float32)
        self.x_jitter[0] = 8.0
        # Exact drop time offset inside each stage window so dropouts cascade continuously
        self.drop_t_off = self.rng.uniform(0.0, 0.75, self.n).astype(np.float32)
        self.ditch_y = self.rng.uniform(1216.0, 1352.0, self.n).astype(np.float32)

    def pack_x_at(self, t: float) -> float:
        """Piecewise smooth horizontal progress of the active survivor pack across the 5 milestones."""
        for i in range(4):
            if t <= self.t_marks[i + 1]:
                u = clamp((t - self.t_marks[i]) / max(0.1, self.t_marks[i + 1] - self.t_marks[i]))
                return self.x_marks[i] + (self.x_marks[i + 1] - self.x_marks[i]) * u
        return self.x_marks[-1]

    def sample(self, t: float) -> tuple[np.ndarray, np.ndarray, np.ndarray, int]:
        pack_x = self.pack_x_at(t)
        xs = np.zeros(self.n, dtype=np.float32)
        ys = np.zeros(self.n, dtype=np.float32)
        dropped = np.zeros(self.n, dtype=bool)

        for i in range(self.n):
            ds = int(self.drop_stage[i])
            if ds <= 4:
                drop_t = self.t_marks[ds] - 0.15 + float(self.drop_t_off[i]) * (0.55 if ds < 4 else 1.2)
                if t >= drop_t:
                    dropped[i] = True
                    dt_d = t - drop_t
                    u_fall = ease_out_cubic(dt_d / 0.55)
                    drop_x = self.pack_x_at(drop_t) + float(self.x_jitter[i])
                    xs[i] = clamp(drop_x - dt_d * 18.0, 128.0, 950.0)
                    ys[i] = self.lane_y[i] + (self.ditch_y[i] - self.lane_y[i]) * u_fall
                    continue
            # Active runner sprinting!
            bob = math.sin(t * 16.0 + i * 0.7) * 3.5
            xs[i] = clamp(pack_x + float(self.x_jitter[i]), 124.0, 952.0)
            ys[i] = self.lane_y[i] + bob

        n_alive = int(np.sum(~dropped))
        return xs, ys, dropped, n_alive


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


def draw_masthead(draw: ImageDraw.ImageDraw, headline: str, highlight_sub: str | None, hl_prog: float, right_pill: str, right_col: tuple[int, int, int]) -> None:
    draw_editorial_box(draw, (70, 148, 386, 212), fill=C_INK, outline=C_INK, width=3, radius=12, shadow_offset=5)
    draw_centered_text(draw, 228, 180, "2027 SPECIAL", font(FONT_SANS_BOLD, 30), C_YELLOW)

    draw_editorial_box(draw, (648, 148, 1010, 212), fill=C_PAPER_CARD, outline=C_INK, width=3, radius=12, shadow_offset=5)
    draw_centered_text(draw, 829, 180, right_pill, font(FONT_MONO_BOLD, 25), right_col)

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
# Phase Cards
# ---------------------------------------------------------------------------
def draw_race_card(
    draw: ImageDraw.ImageDraw,
    t: float,
    sim: RunnerRaceSim,
    timeline: dict[str, float],
    card_rect: tuple[int, int, int, int],
) -> int:
    x0, y0, x1, y1 = card_rect
    draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

    draw.rounded_rectangle((x0 + 32, y0 + 24, x1 - 32, y0 + 82), radius=12, fill=C_INK)
    draw_centered_text(draw, 540, y0 + 53, "100 NEW YEAR RESOLVERS  ·  2-YEAR SURVIVAL TRACK", font(FONT_MONO_BOLD, 23), C_PAPER)

    xs, ys, dropped, n_alive = sim.sample(t)

    # Top milestone stat pills (5 columns aligned over track x_marks)
    milestones = [
        ("JAN 1", "100%", sim.x_marks[0], 0.0, C_INK),
        ("JAN 8", "77%", sim.x_marks[1], timeline["wk1"], C_RED),
        ("1 MO", "55%", sim.x_marks[2], timeline["mo1"], C_AMBER),
        ("3 MO", "43%", sim.x_marks[3], timeline["mo3"], C_COBALT),
        ("2 YR", "19%", sim.x_marks[4], timeline["yr2"], C_GREEN_DARK),
    ]

    # Stadium Track Background (y = 635..1095)
    trk_rect = (x0 + 36, y0 + 225, x1 - 36, y0 + 715)
    draw.rounded_rectangle(trk_rect, radius=20, fill=C_PAPER, outline=C_INK, width=4)

    # Subtle horizontal track lane lines
    for ly in range(trk_rect[1] + 70, trk_rect[3] - 20, 70):
        draw.line([(trk_rect[0] + 10, ly), (trk_rect[2] - 10, ly)], fill=C_GRID, width=2)

    # Vertical gate lines + milestone cards cleanly ABOVE the track (y = y0+104..y0+204)
    for idx, (m_lbl, m_pct, mx, mt, col) in enumerate(milestones):
        passed = t >= mt
        mx_i = int(mx)
        # Vertical gate stripe across track
        if idx == 1:  # JAN 8 QUITTER'S DAY!
            draw.line([(mx_i, trk_rect[1] + 4), (mx_i, trk_rect[3] - 4)], fill=C_RED, width=5)
        else:
            for yy in range(trk_rect[1] + 8, trk_rect[3] - 8, 18):
                draw.line([(mx_i, yy), (mx_i, min(trk_rect[3] - 8, yy + 10))], fill=col if passed else C_GRID, width=3)

        # Compact milestone card above track
        bw = 148
        bx0 = int(clamp(mx_i - bw / 2, x0 + 36, x1 - 36 - bw))
        by0, by1 = y0 + 102, y0 + 206
        if passed:
            draw_editorial_box(draw, (bx0, by0, bx0 + bw, by1), fill=col, outline=C_INK, width=3, radius=12, shadow_offset=4)
            draw_centered_text(draw, bx0 + bw / 2, by0 + 28, m_lbl, font(FONT_SANS_BOLD, 22), C_WHITE)
            draw_centered_text(draw, bx0 + bw / 2, by0 + 70, m_pct, font(FONT_MONO_BOLD, 34), C_YELLOW if idx != 0 else C_WHITE)
        else:
            draw.rounded_rectangle((bx0, by0, bx0 + bw, by1), radius=12, fill=(238, 234, 226), outline=C_MUTED, width=2)
            draw_centered_text(draw, bx0 + bw / 2, by0 + 28, m_lbl, font(FONT_SANS_BOLD, 22), C_MUTED)
            draw_centered_text(draw, bx0 + bw / 2, by0 + 70, "?", font(FONT_MONO_BOLD, 34), C_MUTED)

    # Red "QUITTER'S DAY" banner tag pinned directly on Jan 8 gate inside track top
    qx = int(sim.x_marks[1])
    draw.rounded_rectangle((qx - 92, trk_rect[1] + 10, qx + 92, trk_rect[1] + 46), radius=8, fill=C_RED, outline=C_INK, width=2)
    draw_centered_text(draw, qx, trk_rect[1] + 28, "QUITTER'S DAY", font(FONT_SANS_BOLD, 19), C_WHITE)

    # Bottom DROPPED OUT ditch (y = y0+748..y1-34)
    ditch_rect = (x0 + 36, y0 + 748, x1 - 36, y1 - 34)
    draw.rounded_rectangle(ditch_rect, radius=20, fill=C_RED_SOFT, outline=C_RED, width=3)
    draw.rounded_rectangle((ditch_rect[0] + 18, ditch_rect[1] + 14, ditch_rect[0] + 282, ditch_rect[1] + 58), radius=10, fill=C_RED)
    draw_centered_text(draw, ditch_rect[0] + 150, ditch_rect[1] + 36, f"DROPPED OUT: {100 - n_alive}%", font(FONT_MONO_BOLD, 24), C_WHITE)

    # Draw 99 runners (crisp mini editorial dot-figures: dark ink if alive, vermilion red if dropped!)
    for i in range(1, sim.n):
        rx, ry = int(xs[i]), int(ys[i])
        col = C_RED if dropped[i] else C_INK
        draw.ellipse((rx - 7, ry - 7, rx + 7, ry + 7), fill=col, outline=C_PAPER_CARD if not dropped[i] else C_RED_DARK, width=2)

    # Draw Hero Cobalt YOU runner with pulsing yellow halo!
    ux, uy = int(xs[0]), int(ys[0])
    pulse = 1.0 + 0.22 * math.sin(t * 10.0)
    hr = int(20 * pulse)
    draw.ellipse((ux - hr, uy - hr, ux + hr, uy + hr), fill=C_YELLOW, outline=C_INK, width=3)
    draw.ellipse((ux - 11, uy - 11, ux + 11, uy + 11), fill=C_COBALT, outline=C_WHITE, width=2)
    draw.rounded_rectangle((ux - 36, uy - 50, ux + 36, uy - 22), radius=7, fill=C_COBALT, outline=C_INK, width=2)
    draw_centered_text(draw, ux, uy - 36, "YOU", font(FONT_SANS_BOLD, 18), C_WHITE)

    return n_alive


def draw_compare_6m_card(draw: ImageDraw.ImageDraw, t: float, comp_start: float, card_rect: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = card_rect
    dt_c = t - comp_start
    draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

    draw.rounded_rectangle((x0 + 32, y0 + 26, x1 - 32, y0 + 88), radius=14, fill=C_INK)
    draw_centered_text(draw, 540, y0 + 57, "6-MONTH SUCCESS  (NORCROSS ET AL. 2002)", font(FONT_MONO_BOLD, 25), C_YELLOW)

    p1 = ease_out_cubic(dt_c / 0.70)
    p2 = ease_out_cubic((dt_c - 0.55) / 0.65)
    p_stamp = ease_out_back((dt_c - 1.30) / 0.40)

    # Floor line for twin giant editorial columns
    floor_y = y0 + 785
    max_h = 540
    draw.line([(x0 + 60, floor_y), (x1 - 60, floor_y)], fill=C_INK, width=5)

    # Left giant column: MADE A RESOLUTION = 46%
    h_res = int(max_h * (46.0 / 55.0) * p1)
    lx0, lx1 = x0 + 110, 500
    if h_res > 14:
        draw_editorial_box(draw, (lx0, floor_y - h_res, lx1, floor_y), fill=C_GREEN, outline=C_INK, width=5, radius=18, shadow_offset=8)
        if p1 > 0.3:
            draw_centered_text(draw, (lx0 + lx1) / 2, floor_y - h_res - 52, f"{int(round(46 * p1))}%", font(FONT_MONO_BOLD, 76), C_GREEN_DARK)
            draw_stick_you(draw, (lx0 + lx1) / 2, floor_y - h_res / 2 + 12, scale=1.22, pose="cheer", phase_t=t)

    # Right tiny column: JUST WISHED TO CHANGE = 4%
    h_non = max(24, int(max_h * (4.0 / 55.0) * p2))
    rx0, rx1 = 580, x1 - 110
    if p2 > 0.05:
        draw_editorial_box(draw, (rx0, floor_y - h_non, rx1, floor_y), fill=C_RED, outline=C_INK, width=5, radius=12, shadow_offset=6)
        draw_centered_text(draw, (rx0 + rx1) / 2, floor_y - h_non - 52, f"{int(round(4 * p2))}%", font(FONT_MONO_BOLD, 76), C_RED)

    # Labels below floor
    draw_centered_text(draw, (lx0 + lx1) / 2, floor_y + 38, "MADE A RESOLUTION", font(FONT_SANS_BOLD, 30), C_INK)
    draw_centered_text(draw, (lx0 + lx1) / 2, floor_y + 74, "n = 159 resolvers", font(FONT_SANS_REG, 24), C_MUTED)
    draw_centered_text(draw, (rx0 + rx1) / 2, floor_y + 38, "NO RESOLUTION", font(FONT_SANS_BOLD, 30), C_INK)
    draw_centered_text(draw, (rx0 + rx1) / 2, floor_y + 74, "n = 123 non-resolvers", font(FONT_SANS_REG, 24), C_MUTED)

    # Slamming yellow stamp: 11.5x HIGHER ODDS!
    if p_stamp > 0.1:
        st_rect = (548, y0 + 265, x1 - 54, y0 + 430)
        draw_editorial_box(draw, st_rect, fill=C_YELLOW, outline=C_INK, width=5, radius=20, shadow_offset=8)
        draw_centered_text(draw, (st_rect[0] + st_rect[2]) / 2, st_rect[1] + 58, "11.5x ODDS", font(FONT_MONO_BOLD, 56), C_INK)
        draw_centered_text(draw, (st_rect[0] + st_rect[2]) / 2, st_rect[1] + 122, "RESOLVING ACTUALLY WORKS", font(FONT_SANS_BOLD, 24), C_RED_DARK)


def draw_twist_approach_card(draw: ImageDraw.ImageDraw, t: float, twist_start: float, card_rect: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = card_rect
    dt_t = t - twist_start
    draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

    draw.rounded_rectangle((x0 + 32, y0 + 26, x1 - 32, y0 + 88), radius=14, fill=C_COBALT)
    draw_centered_text(draw, 540, y0 + 57, "HOW TO WIN  (OSCARSSON ET AL., N=1,066)", font(FONT_MONO_BOLD, 25), C_WHITE)

    p_left = ease_out_cubic(dt_t / 0.55)
    p_right = ease_out_cubic((dt_t - 0.85) / 0.55)
    p_win = ease_out_back((dt_t - 1.65) / 0.40)

    # Top card: START A HABIT (APPROACH) = 58.9% (EMERALD WINNER!)
    c1 = (x0 + 46, y0 + 122, x1 - 46, y0 + 485)
    if p_left > 0.05:
        draw_editorial_box(draw, c1, fill=C_GREEN_SOFT, outline=C_INK, width=5, radius=24, shadow_offset=8)
        draw_stick_you(draw, c1[0] + 106, c1[1] + 218, scale=1.18, pose="cheer", phase_t=t)
        draw.rounded_rectangle((c1[0] + 195, c1[1] + 26, c1[0] + 545, c1[1] + 74), radius=10, fill=C_GREEN_DARK)
        draw_centered_text(draw, c1[0] + 370, c1[1] + 50, "START A HABIT (APPROACH)", font(FONT_SANS_BOLD, 23), C_WHITE)
        draw.text((c1[0] + 195, c1[1] + 92), "58.9%", font=font(FONT_MONO_BOLD, 108), fill=C_GREEN_DARK)
        draw.text((c1[0] + 195, c1[1] + 224), '"Walk 20 min" · "Eat 1 fruit"', font=font(FONT_SANS_BOLD, 30), fill=C_INK)
        draw.text((c1[0] + 195, c1[1] + 268), "1-Year Success Rate (PLOS ONE)", font=font(FONT_SANS_REG, 24), fill=C_MUTED)

    # Bottom card: QUIT A HABIT (AVOIDANCE) = 47.1% (VERMILION)
    c2 = (x0 + 46, y0 + 520, x1 - 46, y0 + 845)
    if p_right > 0.05:
        draw_editorial_box(draw, c2, fill=C_RED_SOFT, outline=C_INK, width=5, radius=24, shadow_offset=8)
        draw_stick_you(draw, c2[0] + 106, c2[1] + 195, scale=1.15, pose="stressed", phase_t=t)
        draw.rounded_rectangle((c2[0] + 195, c2[1] + 24, c2[0] + 545, c2[1] + 72), radius=10, fill=C_RED)
        draw_centered_text(draw, c2[0] + 370, c2[1] + 48, "QUIT A HABIT (AVOIDANCE)", font(FONT_SANS_BOLD, 23), C_WHITE)
        draw.text((c2[0] + 195, c2[1] + 88), "47.1%", font=font(FONT_MONO_BOLD, 102), fill=C_RED_DARK)
        draw.text((c2[0] + 195, c2[1] + 214), '"Stop scrolling" · "Quit sugar"', font=font(FONT_SANS_BOLD, 30), fill=C_INK)
        draw.text((c2[0] + 195, c2[1] + 258), "1-Year Success Rate (p = 0.002)", font=font(FONT_SANS_REG, 24), fill=C_MUTED)

    # Bottom yellow takeaway strip
    if p_win > 0.1:
        b_rect = (x0 + 46, y1 - 135, x1 - 46, y1 - 34)
        draw_editorial_box(draw, b_rect, fill=C_YELLOW, outline=C_INK, width=4, radius=18, shadow_offset=6)
        draw_centered_text(draw, 540, (b_rect[1] + b_rect[3]) / 2, "FLIP YOUR GOAL: ADD A HABIT (+11.8% HIGHER!)", font(FONT_SANS_BOLD, 31), C_INK)


def draw_finale_card(draw: ImageDraw.ImageDraw, t: float, cta_start: float, card_rect: tuple[int, int, int, int]) -> None:
    x0, y0, x1, y1 = card_rect
    dt_c = t - cta_start
    draw_editorial_box(draw, card_rect, fill=C_PAPER_CARD, outline=C_INK, width=5, radius=28, shadow_offset=12)

    draw.rounded_rectangle((x0 + 36, y0 + 26, x1 - 36, y0 + 90), radius=14, fill=C_INK)
    draw_centered_text(draw, 540, y0 + 58, "2027 QUITTER'S DAY SURVIVAL CHEAT SHEET", font(FONT_MONO_BOLD, 25), C_YELLOW)

    rows = [
        ("JAN 8", "QUITTER'S DAY CHECKPOINT", "77% still survive Week 1", C_RED, C_WHITE),
        ("11.5x", "MAKE IT OFFICIAL", "46% vs 4% at 6 months", C_COBALT, C_WHITE),
        ("58.9%", "START > QUIT GOALS", "Beats avoidance (47.1%)", C_GREEN_DARK, C_WHITE),
        ("53%", "1 SLIP IS NOT QUITTING", "Over half of winners slipped!", C_YELLOW, C_INK),
    ]

    ry = y0 + 124
    for idx, (badge, title, sub, bg, fg) in enumerate(rows):
        pop = ease_out_cubic((dt_c - idx * 0.07) / 0.28)
        ox = int((1.0 - pop) * 38)
        r = (x0 + 48 + ox, ry, x1 - 48 + ox, ry + 144)
        draw_editorial_box(draw, r, fill=C_PAPER, outline=C_INK, width=4, radius=18, shadow_offset=6)

        b_r = (r[0] + 18, r[1] + 20, r[0] + 220, r[3] - 20)
        draw.rounded_rectangle(b_r, radius=12, fill=bg, outline=C_INK, width=3)
        draw_centered_text(draw, (b_r[0] + b_r[2]) / 2, (b_r[1] + b_r[3]) / 2, badge, font(FONT_MONO_BOLD, 42), fg)

        draw.text((b_r[2] + 24, r[1] + 26), title, font=font(FONT_SANS_BOLD, 31), fill=C_INK)
        draw.text((b_r[2] + 24, r[1] + 76), sub, font=font(FONT_SANS_REG, 26), fill=C_MUTED)
        ry += 164

    cta_y0 = y1 - 196
    draw_editorial_box(draw, (x0 + 48, cta_y0, x1 - 48, y1 - 36), fill=C_YELLOW, outline=C_INK, width=4, radius=20, shadow_offset=7)
    draw_stick_you(draw, x0 + 128, cta_y0 + 104, scale=0.70, pose="cheer", phase_t=t)
    draw.text((x0 + 210, cta_y0 + 34), "COMMENT YOUR 2027 GOAL!", font=font(FONT_SANS_BOLD, 37), fill=C_INK)
    draw.text((x0 + 210, cta_y0 + 90), "Save before Jan 8 · Follow @movingdata_k6q", font=font(FONT_SANS_BOLD, 25), fill=C_COBALT)


def render_frame(
    bg: Image.Image,
    t: float,
    sim: RunnerRaceSim,
    timeline: dict[str, float],
    chunks: list[dict],
) -> Image.Image:
    frame = bg.copy()
    draw = ImageDraw.Draw(frame)
    card_rect = (70, 388, 1010, 1410)

    if t < timeline["comp_start"]:
        n_alive = draw_race_card(draw, t, sim, timeline, card_rect)
        if t < timeline["wk1"]:
            draw_masthead(draw, "WILL YOU SURVIVE JAN 8?", "JAN 8?", clamp(t / 0.5), f"ALIVE: {n_alive}%", C_COBALT)
        elif t < timeline["mo1"]:
            draw_masthead(draw, "WEEK 1: 77% STILL IN", "77%", clamp((t - timeline["wk1"]) / 0.5), f"ALIVE: {n_alive}%", C_RED)
        elif t < timeline["mo3"]:
            draw_masthead(draw, "MONTH 1: NEARLY HALF GONE", "HALF GONE", clamp((t - timeline["mo1"]) / 0.5), f"ALIVE: {n_alive}%", C_AMBER)
        else:
            draw_masthead(draw, "YEAR 2: ONLY 19% FINISH", "19%", clamp((t - timeline["mo3"]) / 0.5), f"ALIVE: {n_alive}%", C_GREEN_DARK)
    elif t < timeline["twist_start"]:
        draw_masthead(draw, "RESOLVING = 11.5x ODDS", "11.5x ODDS", clamp((t - timeline["comp_start"]) / 0.5), "6-MO DATA", C_GREEN_DARK)
        draw_compare_6m_card(draw, t, timeline["comp_start"], card_rect)
    elif t < timeline["cta_start"]:
        draw_masthead(draw, "START > QUIT HABITS", "START > QUIT", clamp((t - timeline["twist_start"]) / 0.5), "N = 1,066", C_COBALT)
        draw_twist_approach_card(draw, t, timeline["twist_start"], card_rect)
    else:
        draw_masthead(draw, "BEAT QUITTER'S DAY!", "QUITTER'S DAY!", clamp((t - timeline["cta_start"]) / 0.45), "JAN 8, 2027", C_RED)
        draw_finale_card(draw, t, timeline["cta_start"], card_rect)

    draw_subtitles(draw, t, chunks)
    src_txt = "Sources: Norcross 1988 & 2002 (J. Clin. Psychol.) · Oscarsson et al. 2020 (PLOS ONE) · Strava"
    draw_centered_text(draw, 540, 1605, src_txt, font(FONT_SANS_REG, 21), C_MUTED)
    return frame


def render_thumbnail(bg: Image.Image) -> Image.Image:
    """Cohesive Warm Editorial 1:1 safe-center cover matching Brain Test #1 & 8B Survivor #1."""
    img = bg.copy()
    d = ImageDraw.Draw(img)

    draw_editorial_box(d, (275, 440, 805, 524), fill=C_INK, outline=C_INK, width=4, radius=16, shadow_offset=8)
    draw_centered_text(d, 540, 482, "2027 SPECIAL", font(FONT_SANS_BOLD, 46), C_YELLOW)

    draw_editorial_box(d, (96, 570, 984, 1340), fill=C_RED, outline=C_INK, width=6, radius=32, shadow_offset=14)
    # Upper white contrast plate: JAN 8
    draw_editorial_box(d, (146, 625, 934, 960), fill=C_PAPER_CARD, outline=C_INK, width=5, radius=24, shadow_offset=8)
    draw_centered_text(d, 540, 750, "JAN 8", font(FONT_MONO_BOLD, 168), C_INK)
    d.rounded_rectangle((200, 868, 880, 932), radius=12, fill=C_YELLOW)
    draw_centered_text(d, 540, 900, "WILL YOUR GOAL SURVIVE?", font(FONT_SANS_BOLD, 36), C_INK)

    # Lower contrast strip with sprinting Stick-YOU
    draw_editorial_box(d, (146, 1005, 934, 1290), fill=C_PAPER_CARD, outline=C_INK, width=5, radius=24, shadow_offset=8)
    draw_stick_you(d, 265, 1170, scale=1.28, pose="sprint", phase_t=0.25)
    d.text((385, 1042), "QUITTER'S", font=font(FONT_SERIF_BOLD, 64), fill=C_INK)
    d.text((385, 1118), "DAY 2027", font=font(FONT_SERIF_BOLD, 66), fill=C_RED)
    d.rounded_rectangle((385, 1206, 892, 1260), radius=10, fill=C_INK)
    draw_centered_text(d, 638, 1233, "100 RESOLVERS · 2-YEAR DATA", font(FONT_MONO_BOLD, 25), C_YELLOW)

    return img


def encode_video(
    bg: Image.Image,
    stereo_audio: np.ndarray,
    sim: RunnerRaceSim,
    timeline: dict[str, float],
    chunks: list[dict],
    out_mp4: Path,
) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    duration_s = stereo_audio.shape[1] / SAMPLE_RATE
    total_frames = int(math.ceil(duration_s * FPS))
    print(f"[quitters_2d_v4] Rendering {total_frames} frames ({duration_s:.2f}s @ {FPS}fps) -> {out_mp4}")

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
            img = render_frame(bg, t_s, sim, timeline, chunks)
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

    print(f"[quitters_2d_v4] Done in {time.time()-t0_wall:.1f}s | Total duration: {duration_s:.2f}s")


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

    timeline = {
        "wk1": beat_spans[2][0] + 0.15,          # "At week one, seventy-seven survive."
        "mo1": beat_spans[2][0] + 2.30,          # "By month one, nearly half..."
        "mo3": beat_spans[3][0] + 0.25,          # "After three months, forty-three remain."
        "yr2": beat_spans[3][0] + 2.45,          # "And by year two, only nineteen..."
        "comp_start": beat_spans[4][0] - 0.08,   # 46% vs 4% (11.5x odds)
        "twist_start": beat_spans[5][0] - 0.08,  # 58.9% Start vs 47.1% Quit
        "cta_start": beat_spans[6][0] - 0.08,    # 2027 Survival Cheat Sheet
        "duration": duration_s,
    }
    print("[quitters_2d_v4] Timeline:", {k: round(v, 2) for k, v in timeline.items()})

    sim = RunnerRaceSim(timeline)
    bg = build_paper_background()
    stereo = build_stereo_mix(voice_mono, timeline)

    thumb_path = Path(args.thumb_out)
    thumb_path.parent.mkdir(parents=True, exist_ok=True)
    render_thumbnail(bg).save(thumb_path, quality=94)
    print(f"[quitters_2d_v4] Saved thumbnail -> {thumb_path}")

    if args.qa == "auto":
        QA_DIR.mkdir(parents=True, exist_ok=True)
        qa_points = [
            ("01_frame0_start.png", 0.15),
            ("02_wk1_mo1_race.png", timeline["mo1"] + 0.85),
            ("03_compare_11x.png", timeline["comp_start"] + 2.40),
            ("04_twist_approach_vs_avoid.png", timeline["twist_start"] + 2.60),
            ("05_finale_cheatsheet.png", duration_s - 0.65),
        ]
        for fname, qt in qa_points:
            qt_c = clamp(qt, 0.0, duration_s - 0.05)
            render_frame(bg, qt_c, sim, timeline, chunks).save(QA_DIR / fname)
            print(f"  QA saved: {QA_DIR / fname} (t={qt_c:.2f}s)")

    encode_video(bg, stereo, sim, timeline, chunks, Path(args.out))


if __name__ == "__main__":
    main()
