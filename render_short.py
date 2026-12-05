#!/usr/bin/env python3
"""
MovingData — Reusable JSON-Driven YouTube Shorts Engine (9:16 · 1080x1920 · 30fps)

Usage:
    python3 render_short.py --spec episodes/ep01_ai_sentiment.json
    python3 render_short.py --spec episodes/ep01_ai_sentiment.json --out output/custom.mp4

Features:
  - Data-driven 5-scene templates: title, stacked_bars, dual_lines, donut_and_cards, recap_cta
  - Neural voiceover via edge-tts with automatic caching & retry
  - Click-free cosine-faded voice + auto-ducked royalty-free ambient music + transition whoosh/chime SFX
  - Native planar float32 (fltp) 1024-sample AAC encoding + H.264 yuv420p video
  - Auto-exports per-scene PNG previews and ready-to-paste YouTube metadata.txt
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
from pathlib import Path

import av
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Canvas & Safe-Zone Constants (YouTube Shorts 9:16)
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
PAD_L = 64
PAD_R = 110
CONTENT_W = WIDTH - PAD_L - PAD_R  # 906 px

# Palette
BG_TOP = (10, 15, 28)
BG_BOT = (15, 23, 42)
CARD_BG = (22, 32, 54)
CARD_BORDER = (48, 66, 102)
GRID_DOT = (34, 47, 74)

TEXT_PRIMARY = (248, 250, 252)
TEXT_SECONDARY = (160, 174, 196)
TEXT_MUTED = (100, 116, 139)

PALETTE = {
    "neg": (244, 63, 94),       # Coral-red
    "neg_dark": (190, 18, 60),  # Crimson
    "neutral": (71, 85, 105),   # Slate
    "pos": (16, 185, 129),      # Emerald
    "amber": (245, 158, 11),    # Amber
    "blue": (59, 130, 246),     # Blue
    "orange": (249, 115, 22),   # Orange
    "purple": (168, 85, 247),   # Purple
    "cyan": (52, 242, 222),     # Electric cyan (positive low-loneliness / free-time highlight)
    "soft": (182, 196, 224),     # Soft slate-white connector
    "muted_dark": (40, 52, 74),
}


def _pick_font(candidates: list[str]) -> str:
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[0]


FONT_REGULAR = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
])
FONT_BOLD = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
])
FONT_MONO = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
    "/System/Library/Fonts/Menlo.ttc",
])

_font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def resolve_color(name_or_rgb) -> tuple[int, int, int]:
    if isinstance(name_or_rgb, (list, tuple)) and len(name_or_rgb) == 3:
        return (int(name_or_rgb[0]), int(name_or_rgb[1]), int(name_or_rgb[2]))
    return PALETTE.get(str(name_or_rgb), PALETTE["neg"])


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def seg_progress(t: float, start: float, end: float) -> float:
    if end <= start:
        return 1.0 if t >= end else 0.0
    return clamp((t - start) / (end - start))


def blend_color(c1, c2, alpha: float):
    a = clamp(alpha)
    return (
        int(c1[0] + (c2[0] - c1[0]) * a),
        int(c1[1] + (c2[1] - c1[1]) * a),
        int(c1[2] + (c2[2] - c1[2]) * a),
    )


def wrap_text(draw: ImageDraw.ImageDraw, text: str, font, max_w: int) -> list[str]:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textbbox((0, 0), test, font=font)[2] <= max_w:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def draw_rounded_rect(draw, xy, radius: int, fill=None, outline=None, width: int = 1):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def draw_pill(draw, x: int, y: int, text: str, bg, fg, font, pad_x=18, pad_y=9):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    h = th + pad_y * 2
    draw_rounded_rect(draw, (x, y, x + tw + pad_x * 2, y + h), radius=h // 2, fill=bg)
    draw.text((x + pad_x, y + pad_y - bbox[1]), text, font=font, fill=fg)
    return x + tw + pad_x * 2


def build_base_background() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend_color(BG_TOP, BG_BOT, y / HEIGHT))
    for gx in range(45, WIDTH, 45):
        for gy in range(45, HEIGHT, 45):
            draw.ellipse((gx - 1, gy - 1, gx + 1, gy + 1), fill=GRID_DOT)
    return img


def draw_chrome(draw, eyebrow: str, title: str, source_footer: str, alpha: float, total_p: float):
    draw.rectangle((0, 0, WIDTH, 10), fill=(25, 35, 58))
    bw = int(WIDTH * clamp(total_p))
    if bw > 0:
        draw.rectangle((0, 0, bw, 10), fill=PALETTE["neg"])

    y_off = int((1.0 - ease_out_cubic(alpha)) * 22)
    draw.text((PAD_L, 125 + y_off), eyebrow, font=get_font(FONT_MONO, 22), fill=blend_color(BG_TOP, PALETTE["amber"], alpha))

    f_title = get_font(FONT_BOLD, 54)
    lines = wrap_text(draw, title, f_title, CONTENT_W)
    for i, ln in enumerate(lines[:2]):
        draw.text((PAD_L, 165 + i * 64 + y_off), ln, font=f_title, fill=blend_color(BG_TOP, TEXT_PRIMARY, alpha))

    draw.text(
        (PAD_L, 1645),
        source_footer,
        font=get_font(FONT_REGULAR, 21),
        fill=blend_color(BG_BOT, TEXT_MUTED, alpha),
    )


def draw_summary_box(draw, label: str, summary_text: str, accent, alpha: float, y_top: int = 1415):
    if alpha <= 0.02:
        return
    shift = int((1.0 - ease_out_cubic(alpha)) * 24)
    y0 = y_top + shift
    h = 195
    draw_rounded_rect(
        draw,
        (PAD_L, y0, PAD_L + CONTENT_W, y0 + h),
        radius=20,
        fill=blend_color(BG_BOT, (24, 34, 58), alpha),
        outline=blend_color(BG_BOT, accent, alpha * 0.85),
        width=3,
    )
    draw_rounded_rect(
        draw,
        (PAD_L, y0 + 22, PAD_L + 10, y0 + h - 22),
        radius=5,
        fill=blend_color(BG_BOT, accent, alpha),
    )
    draw.text((PAD_L + 34, y0 + 22), label, font=get_font(FONT_MONO, 21), fill=blend_color(BG_BOT, accent, alpha))
    f_sum = get_font(FONT_BOLD, 31)
    for i, ln in enumerate(wrap_text(draw, summary_text, f_sum, CONTENT_W - 60)[:3]):
        draw.text((PAD_L + 34, y0 + 58 + i * 42), ln, font=f_sum, fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))


# ---------------------------------------------------------------------------
# Studio Audio Engine (edge-tts + Auto-Ducked Ambient Music + Transition SFX)
# ---------------------------------------------------------------------------
async def _gen_all_tts(scenes: list[dict], voice: str, rate: str, audio_dir: Path) -> list[Path]:
    audio_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for idx, sc in enumerate(scenes):
        out_mp3 = audio_dir / f"scene{idx + 1}.mp3"
        if out_mp3.exists() and out_mp3.stat().st_size > 1024:
            paths.append(out_mp3)
            continue
        last_err = None
        for attempt in range(4):
            try:
                comm = edge_tts.Communicate(sc["narration"], voice, rate=rate)
                await comm.save(str(out_mp3))
                if out_mp3.exists() and out_mp3.stat().st_size > 1024:
                    break
            except Exception as exc:
                last_err = exc
                await asyncio.sleep(1.5 * (attempt + 1))
        else:
            raise RuntimeError(f"Failed to generate TTS for scene {idx + 1}: {last_err}")
        await asyncio.sleep(0.5)
        paths.append(out_mp3)
    return paths


def decode_mp3_to_stereo_f32(mp3_path: Path, target_rate: int = 44100) -> np.ndarray:
    container = av.open(str(mp3_path))
    resampler = av.AudioResampler(format="fltp", layout="stereo", rate=target_rate)
    chunks = []
    for frame in container.decode(audio=0):
        for rframe in resampler.resample(frame):
            chunks.append(rframe.to_ndarray())
    for rframe in resampler.resample(None):
        chunks.append(rframe.to_ndarray())
    container.close()

    audio = np.concatenate(chunks, axis=1).astype(np.float32)
    audio -= np.mean(audio, axis=1, keepdims=True)

    n = audio.shape[1]
    fade_in = min(int(0.030 * target_rate), n // 4)
    fade_out = min(int(0.045 * target_rate), n // 4)
    if fade_in > 0:
        audio[:, :fade_in] *= 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fade_in, dtype=np.float32)))
    if fade_out > 0:
        audio[:, -fade_out:] *= 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_out, dtype=np.float32)))

    peak = float(np.max(np.abs(audio)))
    if peak > 1e-4:
        audio *= 0.80 / peak
    return audio


def synthesize_ambient_music(total_samples: int, sample_rate: int = 44100, music_gain: float = 0.22) -> np.ndarray:
    t = np.arange(total_samples, dtype=np.float32) / sample_rate
    left = np.zeros(total_samples, dtype=np.float32)
    right = np.zeros(total_samples, dtype=np.float32)

    chords = [
        [110.00, 164.81, 220.00, 261.63, 329.63, 493.88],  # Am9
        [87.31,  130.81, 174.61, 220.00, 261.63, 392.00],  # Fmaj9
        [130.81, 196.00, 261.63, 329.63, 392.00, 587.33],  # Cmaj9
        [98.00,  146.83, 196.00, 246.94, 329.63, 440.00],  # G6
    ]
    chord_samples = int(4.0 * sample_rate)
    xfade = int(0.85 * sample_rate)

    for start in range(0, total_samples, chord_samples):
        end = min(total_samples, start + chord_samples + xfade)
        seg_n = end - start
        freqs = chords[(start // chord_samples) % len(chords)]
        ts = t[start:end]

        env = np.ones(seg_n, dtype=np.float32)
        fi = min(xfade, seg_n // 2)
        fo = min(xfade, seg_n - fi)
        if fi > 0 and start > 0:
            env[:fi] = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fi, dtype=np.float32)))
        if fo > 0 and end < total_samples:
            env[-fo:] = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fo, dtype=np.float32)))

        pad_l = np.zeros(seg_n, dtype=np.float32)
        pad_r = np.zeros(seg_n, dtype=np.float32)
        for fi_idx, f in enumerate(freqs):
            w = 0.24 if fi_idx == 0 else (0.14 if fi_idx < 3 else 0.08)
            detune = 0.35 if fi_idx % 2 == 0 else -0.35
            pad_l += w * np.sin(2.0 * np.pi * (f + detune) * ts) + (w * 0.18) * np.sin(4.0 * np.pi * f * ts)
            pad_r += w * np.sin(2.0 * np.pi * (f - detune) * ts) + (w * 0.18) * np.sin(4.0 * np.pi * f * ts)

        left[start:end] += pad_l * env
        right[start:end] += pad_r * env

    step_n = int((60.0 / 96.0 / 2.0) * sample_rate)
    note_n = int(0.28 * sample_rate)
    nt = np.arange(note_n, dtype=np.float32) / sample_rate
    pluck_env = (1.0 - np.exp(-nt / 0.008)) * np.exp(-nt / 0.085)

    for step_idx, start in enumerate(range(0, total_samples - note_n, step_n)):
        arp = chords[(start // chord_samples) % len(chords)][2:]
        f = arp[step_idx % len(arp)] * (1.0 if step_idx % 4 != 3 else 2.0)
        vel = 0.055 if step_idx % 2 == 0 else 0.032
        tone = vel * pluck_env * (np.sin(2.0 * np.pi * f * nt) + 0.25 * np.sin(4.0 * np.pi * f * nt))
        pan = 0.5 + 0.28 * math.sin(step_idx * 0.9)
        left[start : start + note_n] += tone * (1.0 - pan)
        right[start : start + note_n] += tone * pan

    music = np.stack([left, right], axis=0)
    fi = min(int(1.2 * sample_rate), total_samples // 4)
    fo = min(int(1.8 * sample_rate), total_samples // 4)
    music[:, :fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    music[:, -fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)

    peak = float(np.max(np.abs(music)))
    if peak > 1e-4:
        music *= music_gain / peak
    return music


def synthesize_transition_sfx(sample_rate: int = 44100, pitch_shift: float = 1.0) -> np.ndarray:
    dur = 0.44
    n = int(dur * sample_rate)
    t = np.arange(n, dtype=np.float32) / sample_rate

    rng = np.random.default_rng(42)
    noise = rng.standard_normal(n).astype(np.float32)
    kernel = np.ones(28, dtype=np.float32) / 28.0
    for _ in range(3):
        noise = np.convolve(noise, kernel, mode="same")
    whoosh = noise * (np.sin(np.pi * t / dur) ** 2)
    w_peak = float(np.max(np.abs(whoosh)))
    if w_peak > 1e-5:
        whoosh *= 0.26 / w_peak

    pan = np.linspace(0.25, 0.75, n, dtype=np.float32)
    sfx_l = whoosh * (1.0 - pan)
    sfx_r = whoosh * pan

    chime_env = (1.0 - np.exp(-t / 0.015)) * np.exp(-t / 0.13)
    chime = 0.095 * chime_env * (
        np.sin(2.0 * np.pi * (523.25 * pitch_shift) * t)
        + 0.55 * np.sin(2.0 * np.pi * (783.99 * pitch_shift) * t)
    )
    sfx_l += chime * 0.9
    sfx_r += chime * 1.0

    edge = int(0.015 * sample_rate)
    sfx_l[:edge] *= np.linspace(0.0, 1.0, edge, dtype=np.float32)
    sfx_r[:edge] *= np.linspace(0.0, 1.0, edge, dtype=np.float32)
    sfx_l[-edge:] *= np.linspace(1.0, 0.0, edge, dtype=np.float32)
    sfx_r[-edge:] *= np.linspace(1.0, 0.0, edge, dtype=np.float32)
    return np.stack([sfx_l, sfx_r], axis=0)


def build_master_audio_and_timings(spec: dict, audio_dir: Path, sample_rate: int = 44100):
    voice = spec.get("voice", "en-US-AndrewNeural")
    rate = spec.get("voice_rate", "+6%")
    music_gain = float(spec.get("music_gain", 0.22))
    scenes = spec["scenes"]

    mp3_paths = asyncio.run(_gen_all_tts(scenes, voice, rate, audio_dir))

    lead_in_s, gap_s, tail_s = 0.25, 0.42, 0.90
    voice_clips = [decode_mp3_to_stereo_f32(p, sample_rate) for p in mp3_paths]

    cursor = int(lead_in_s * sample_rate)
    placements, timings = [], []
    for idx, clip in enumerate(voice_clips):
        n = clip.shape[1]
        dur = n / sample_rate
        start_s = (cursor / sample_rate) - (lead_in_s if idx == 0 else gap_s * 0.5)
        placements.append((cursor, clip))
        cursor += n
        if idx < len(voice_clips) - 1:
            cursor += int(gap_s * sample_rate)
            end_s = (cursor / sample_rate) - gap_s * 0.5
        else:
            cursor += int(tail_s * sample_rate)
            end_s = cursor / sample_rate
        timings.append((start_s, end_s))
        print(f"  Scene {idx + 1} ({scenes[idx]['type']}): {dur:.2f}s -> [{start_s:.2f}s, {end_s:.2f}s]")

    total_samples = cursor
    total_dur = total_samples / sample_rate

    voice_track = np.zeros((2, total_samples), dtype=np.float32)
    duck_mask = np.ones(total_samples, dtype=np.float32)
    for start_samp, clip in placements:
        n = clip.shape[1]
        voice_track[:, start_samp : start_samp + n] += clip
        duck_mask[start_samp : start_samp + n] = 0.50

    smooth_k = np.ones(int(0.25 * sample_rate), dtype=np.float32)
    smooth_k /= smooth_k.sum()
    duck_env = np.convolve(duck_mask, smooth_k, mode="same").astype(np.float32)

    music_track = synthesize_ambient_music(total_samples, sample_rate, music_gain) * duck_env[None, :]

    sfx_track = np.zeros((2, total_samples), dtype=np.float32)
    pitches = [1.0, 1.122, 1.26, 1.0]
    for idx in range(len(timings) - 1):
        trans_samp = int(timings[idx][1] * sample_rate)
        sfx = synthesize_transition_sfx(sample_rate, pitch_shift=pitches[idx % len(pitches)])
        half = sfx.shape[1] // 2
        s0 = max(0, trans_samp - half)
        s1 = min(total_samples, s0 + sfx.shape[1])
        sfx_track[:, s0:s1] += sfx[:, : s1 - s0]

    mix = np.tanh((voice_track + music_track + sfx_track) * 0.95).astype(np.float32)
    return mix, timings, total_dur


# ---------------------------------------------------------------------------
# Reusable Scene Templates
# ---------------------------------------------------------------------------
def render_title_scene(img: Image.Image, sc: dict, source_footer: str, lt: float, dur: float, total_p: float):
    draw = ImageDraw.Draw(img)
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.65))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, dur - 0.45, dur))
    alpha = fade_in * fade_out
    accent = resolve_color(sc.get("accent", "neg"))

    draw.rectangle((0, 0, WIDTH, 10), fill=(25, 35, 58))
    draw.rectangle((0, 0, int(WIDTH * total_p), 10), fill=accent)

    p_eye = ease_out_cubic(seg_progress(lt, 0.1, 0.7)) * fade_out
    if p_eye > 0.02:
        draw_pill(
            draw, PAD_L, 340 + int((1 - p_eye) * 20), sc["eyebrow"],
            bg=blend_color(BG_TOP, (52, 22, 40), p_eye),
            fg=blend_color(BG_TOP, accent, p_eye),
            font=get_font(FONT_MONO, 24), pad_x=22, pad_y=12,
        )

    p_h = ease_out_cubic(seg_progress(lt, 0.25, 0.95)) * fade_out
    f_huge = get_font(FONT_BOLD, 92)
    y_h = 445 + int((1 - p_h) * 32)
    lines = sc["headline_lines"]
    for i, ln in enumerate(lines[:3]):
        col = accent if i == len(lines[:3]) - 1 else TEXT_PRIMARY
        draw.text((PAD_L, y_h + i * 108), ln, font=f_huge, fill=blend_color(BG_TOP, col, p_h))

    bar_w = int(340 * ease_out_cubic(seg_progress(lt, 0.55, 1.2)) * fade_out)
    if bar_w > 2:
        draw_rounded_rect(draw, (PAD_L, y_h + 345, PAD_L + bar_w, y_h + 355), radius=5, fill=PALETTE["amber"])

    f_p = get_font(FONT_BOLD, 24)
    for i, p_txt in enumerate(sc.get("pills", [])[:4]):
        pp = ease_out_cubic(seg_progress(lt, 1.1 + i * 0.22, 1.7 + i * 0.22)) * fade_out
        if pp > 0.02:
            px = PAD_L + (i % 2) * 455
            py = 965 + (i // 2) * 80 + int((1 - pp) * 18)
            draw_pill(draw, px, py, p_txt, bg=blend_color(BG_BOT, CARD_BG, pp), fg=blend_color(BG_BOT, TEXT_PRIMARY, pp), font=f_p, pad_x=22, pad_y=14)

    draw_summary_box(draw, sc.get("summary_label", "THE VERDICT"), sc["summary"], accent, ease_out_cubic(seg_progress(lt, 1.4, 2.2)) * fade_out)
    draw.text((PAD_L, 1645), source_footer, font=get_font(FONT_REGULAR, 21), fill=blend_color(BG_BOT, TEXT_MUTED, alpha))


def render_stacked_bars_scene(img: Image.Image, sc: dict, source_footer: str, lt: float, dur: float, total_p: float):
    draw = ImageDraw.Draw(img)
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.55))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, dur - 0.45, dur))
    alpha = fade_in * fade_out

    draw_chrome(draw, sc["eyebrow"], sc["title"], source_footer, alpha, total_p)

    ly = 320
    f_leg = get_font(FONT_BOLD, 22)
    lx = PAD_L
    legend = sc.get("legend", [["neg", "Negative"], ["neutral", "Neutral"], ["pos", "Positive"]])
    for col_key, lbl in legend:
        col = resolve_color(col_key)
        draw_rounded_rect(draw, (lx, ly + 3, lx + 20, ly + 23), radius=5, fill=blend_color(BG_TOP, col, alpha))
        draw.text((lx + 28, ly), lbl, font=f_leg, fill=blend_color(BG_TOP, TEXT_SECONDARY, alpha))
        lx += draw.textbbox((0, 0), lbl, font=f_leg)[2] + 62

    start_y, row_gap, bar_h = 395, 235, 84
    f_name, f_sub, f_pct = get_font(FONT_BOLD, 34), get_font(FONT_REGULAR, 23), get_font(FONT_BOLD, 30)

    for idx, bar in enumerate(sc["bars"][:4]):
        ry = start_y + idx * row_gap
        p_row = ease_out_cubic(seg_progress(lt, 0.25 + idx * 0.55, 1.55 + idx * 0.55))
        a_row = clamp(seg_progress(lt, 0.15 + idx * 0.55, 0.65 + idx * 0.55)) * fade_out

        draw.text((PAD_L, ry), bar["name"], font=f_name, fill=blend_color(BG_BOT, TEXT_PRIMARY, a_row))
        draw.text((PAD_L, ry + 42), bar.get("sub", ""), font=f_sub, fill=blend_color(BG_BOT, TEXT_SECONDARY, a_row))

        by = ry + 84
        draw_rounded_rect(draw, (PAD_L, by, PAD_L + CONTENT_W, by + bar_h), radius=16, fill=blend_color(BG_BOT, CARD_BG, a_row), outline=blend_color(BG_BOT, CARD_BORDER, a_row), width=2)

        cx = PAD_L
        for seg_idx, (val, col_key) in enumerate([(bar["neg"], legend[0][0]), (bar["mid"], legend[1][0]), (bar["pos"], legend[2][0])]):
            w = int(CONTENT_W * (val * p_row / 100.0))
            if w > 6:
                rad = 10 if seg_idx == 1 else 14
                draw_rounded_rect(draw, (cx, by, cx + w, by + bar_h), radius=rad, fill=blend_color(BG_BOT, resolve_color(col_key), fade_out))
                if w > 65:
                    draw.text((cx + 16, by + 24), f"{int(round(val * p_row))}%", font=f_pct, fill=blend_color(BG_BOT, TEXT_PRIMARY, a_row))
                cx += w + 4

    draw_summary_box(draw, sc.get("summary_label", "SUMMARY"), sc["summary"], resolve_color(sc.get("accent", "neg")), ease_out_cubic(seg_progress(lt, 1.0, 1.8)) * fade_out)


def _draw_polyline(draw, pts, progress, color, width=7, dot_r=9):
    if progress <= 0 or len(pts) < 2:
        return
    n_segs = len(pts) - 1
    exact = progress * n_segs
    full = int(math.floor(exact))
    frac = exact - full
    drawn = pts[: min(full + 1, len(pts))]
    if full < n_segs and frac > 0:
        x0, y0 = pts[full]
        x1, y1 = pts[full + 1]
        drawn.append((x0 + (x1 - x0) * frac, y0 + (y1 - y0) * frac))
    if len(drawn) >= 2:
        draw.line(drawn, fill=color, width=width, joint="curve")
    for i in range(min(full + 1, len(pts))):
        px, py = pts[i]
        draw.ellipse((px - dot_r, py - dot_r, px + dot_r, py + dot_r), fill=color, outline=CARD_BG, width=2)
    lx, ly = drawn[-1]
    draw.ellipse((lx - dot_r - 2, ly - dot_r - 2, lx + dot_r + 2, ly + dot_r + 2), fill=color, outline=TEXT_PRIMARY, width=2)


def render_dual_lines_scene(img: Image.Image, sc: dict, source_footer: str, lt: float, dur: float, total_p: float):
    draw = ImageDraw.Draw(img)
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.55))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, dur - 0.45, dur))
    alpha = fade_in * fade_out

    draw_chrome(draw, sc["eyebrow"], sc["title"], source_footer, alpha, total_p)

    f_card_t, f_axis, f_val = get_font(FONT_BOLD, 30), get_font(FONT_MONO, 20), get_font(FONT_BOLD, 23)
    card_specs = [(325, 835, 0.35, 3.6), (868, 1380, 2.2, 6.2)]

    for ci, panel in enumerate(sc["panels"][:2]):
        cy0, cy1, t_start, t_end = card_specs[ci]
        draw_rounded_rect(draw, (PAD_L, cy0, PAD_L + CONTENT_W, cy1), radius=20, fill=blend_color(BG_BOT, CARD_BG, alpha), outline=blend_color(BG_BOT, CARD_BORDER, alpha), width=2)
        draw.text((PAD_L + 30, cy0 + 24), panel["title"], font=f_card_t, fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))

        x0, y0, x1, y1 = PAD_L + 95, cy0 + 88, PAD_L + CONTENT_W - 42, cy1 - 98
        y_min = float(panel.get("y_min", 0))
        y_max = float(panel.get("y_max", 68))
        y_span = max(1e-6, y_max - y_min)
        y_ticks = panel.get("y_ticks", [0, 20, 40, 60])
        suffix = panel.get("y_suffix", "%")

        for tick in y_ticks:
            gy = int(y1 - ((tick - y_min) / y_span) * (y1 - y0))
            draw.line([(x0, gy), (x1, gy)], fill=blend_color(CARD_BG, (42, 56, 86), alpha), width=1)
            draw.text((x0 - 66, gy - 11), f"{tick}{suffix}", font=f_axis, fill=blend_color(CARD_BG, TEXT_MUTED, alpha))

        x_labels = panel["x_labels"]
        n_pts = len(x_labels)
        xs = [int(x0 + (i / max(1, n_pts - 1)) * (x1 - x0)) for i in range(n_pts)]
        for i, xl in enumerate(x_labels):
            draw.text((xs[i] - 26, y1 + 14), str(xl), font=f_axis, fill=blend_color(CARD_BG, TEXT_SECONDARY, alpha))

        s1, s2 = panel["series"][0], panel["series"][1]
        pts1 = [(xs[i], int(y1 - ((s1["values"][i] - y_min) / y_span) * (y1 - y0))) for i in range(n_pts)]
        pts2 = [(xs[i], int(y1 - ((s2["values"][i] - y_min) / y_span) * (y1 - y0))) for i in range(n_pts)]

        p_anim = ease_in_out_cubic(seg_progress(lt, t_start, t_end))
        c1 = blend_color(CARD_BG, resolve_color(s1["color"]), alpha)
        c2 = blend_color(CARD_BG, resolve_color(s2["color"]), alpha)

        _draw_polyline(draw, pts2, p_anim, c2)
        _draw_polyline(draw, pts1, p_anim, c1)

        reached = int(math.floor(p_anim * (n_pts - 1)))
        for i in range(min(reached + 1, n_pts)):
            xo = -4 if i == 0 else -22
            dy1 = -38 if s1["values"][i] >= s2["values"][i] else 16
            dy2 = -38 if s2["values"][i] > s1["values"][i] else 16
            draw.text((pts1[i][0] + xo, pts1[i][1] + dy1), f"{s1['values'][i]}{suffix}", font=f_val, fill=c1)
            draw.text((pts2[i][0] + xo, pts2[i][1] + dy2), f"{s2['values'][i]}{suffix}", font=f_val, fill=c2)

        if "highlight_index" in panel:
            hi = int(panel["highlight_index"])
            p_hi = ease_out_cubic(seg_progress(lt, t_end - 1.0, t_end - 0.2)) * fade_out
            if p_hi > 0.02 and 0 <= hi < n_pts:
                hx, hy = xs[hi], int((pts1[hi][1] + pts2[hi][1]) / 2)
                draw.ellipse((hx - 18, hy - 18, hx + 18, hy + 18), outline=blend_color(CARD_BG, PALETTE["amber"], p_hi), width=4)

        pill_y = cy1 - 56
        nx = draw_pill(draw, PAD_L + 30, pill_y, s1["pill"], bg=blend_color(CARD_BG, (30, 38, 62), alpha), fg=c1, font=get_font(FONT_BOLD, 20), pad_x=16, pad_y=7)
        draw_pill(draw, nx + 24, pill_y, s2["pill"], bg=blend_color(CARD_BG, (30, 38, 62), alpha), fg=c2, font=get_font(FONT_BOLD, 20), pad_x=16, pad_y=7)

    draw_summary_box(draw, sc.get("summary_label", "SUMMARY"), sc["summary"], resolve_color(sc.get("accent", "blue")), ease_out_cubic(seg_progress(lt, 2.0, 2.8)) * fade_out)


def render_donut_and_cards_scene(img: Image.Image, sc: dict, source_footer: str, lt: float, dur: float, total_p: float):
    draw = ImageDraw.Draw(img)
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.55))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, dur - 0.45, dur))
    alpha = fade_in * fade_out

    draw_chrome(draw, sc["eyebrow"], sc["title"], source_footer, alpha, total_p)

    draw_rounded_rect(draw, (PAD_L, 330, PAD_L + CONTENT_W, 1130), radius=24, fill=blend_color(BG_BOT, CARD_BG, alpha), outline=blend_color(BG_BOT, CARD_BORDER, alpha), width=2)
    draw.text((PAD_L + 36, 360), sc["donut_subtitle"], font=get_font(FONT_REGULAR, 24), fill=blend_color(BG_BOT, TEXT_SECONDARY, alpha))

    cx, cy, r_out, ring_w = PAD_L + CONTENT_W // 2, 675, 225, 58
    bbox = (cx - r_out, cy - r_out, cx + r_out, cy + r_out)
    draw.arc(bbox, start=0, end=360, fill=blend_color(CARD_BG, (34, 46, 72), alpha), width=ring_w)

    p_sweep = ease_out_cubic(seg_progress(lt, 0.35, 2.9))
    total_deg = 360.0 * p_sweep
    cur_angle = -90.0
    for sl in sc["slices"]:
        s_deg = (sl["pct"] / 100.0) * 360.0
        d_deg = min(s_deg, max(0.0, total_deg - (cur_angle + 90.0)))
        if d_deg > 0.5:
            draw.arc(bbox, start=cur_angle, end=cur_angle + d_deg - 1.2, fill=blend_color(CARD_BG, resolve_color(sl["color"]), alpha), width=ring_w)
        cur_angle += s_deg

    center_val = int(round(sc["center_pct"] * p_sweep))
    num_str = f"{center_val}%"
    f_huge = get_font(FONT_BOLD, 108)
    nb = draw.textbbox((0, 0), num_str, font=f_huge)
    draw.text((cx - (nb[2] - nb[0]) // 2, cy - (nb[3] - nb[1]) // 2 - 28), num_str, font=f_huge, fill=blend_color(CARD_BG, resolve_color(sc.get("accent", "neg")), alpha))
    lbl_c = sc.get("center_label", "CONCERNED")
    sb = draw.textbbox((0, 0), lbl_c, font=get_font(FONT_MONO, 24))
    draw.text((cx - (sb[2] - sb[0]) // 2, cy + 52), lbl_c, font=get_font(FONT_MONO, 24), fill=blend_color(CARD_BG, TEXT_PRIMARY, alpha))

    leg_pos = [(PAD_L + 55, 965), (PAD_L + 475, 965), (PAD_L + 55, 1030), (PAD_L + 475, 1030)]
    f_dl = get_font(FONT_BOLD, 24)
    for i, sl in enumerate(sc["slices"][:4]):
        lx, ly = leg_pos[i]
        draw_rounded_rect(draw, (lx, ly + 4, lx + 20, ly + 24), radius=5, fill=blend_color(CARD_BG, resolve_color(sl["color"]), alpha))
        draw.text((lx + 32, ly), f"{sl['pct']}% {sl['label']}", font=f_dl, fill=blend_color(CARD_BG, TEXT_PRIMARY, alpha))

    p_cards = ease_out_cubic(seg_progress(lt, 2.8, 3.8)) * fade_out
    if p_cards > 0.02:
        y_mc = 1165 + int((1 - p_cards) * 20)
        half_w = (CONTENT_W - 24) // 2
        for i, card in enumerate(sc.get("mini_cards", [])[:2]):
            mx0 = PAD_L + i * (half_w + 24)
            draw_rounded_rect(draw, (mx0, y_mc, mx0 + half_w, y_mc + 215), radius=20, fill=blend_color(BG_BOT, CARD_BG, p_cards), outline=blend_color(BG_BOT, CARD_BORDER, p_cards), width=2)
            draw.text((mx0 + 26, y_mc + 22), card["stat"], font=get_font(FONT_BOLD, 56), fill=blend_color(BG_BOT, resolve_color(card["color"]), p_cards))
            for li, ln in enumerate(wrap_text(draw, card["text"], get_font(FONT_REGULAR, 22), half_w - 50)[:3]):
                draw.text((mx0 + 26, y_mc + 100 + li * 31), ln, font=get_font(FONT_REGULAR, 22), fill=blend_color(BG_BOT, TEXT_SECONDARY, p_cards))

    draw_summary_box(draw, sc.get("summary_label", "SUMMARY"), sc["summary"], resolve_color(sc.get("accent", "neg")), ease_out_cubic(seg_progress(lt, 1.0, 1.8)) * fade_out)


def render_recap_cta_scene(img: Image.Image, sc: dict, source_footer: str, lt: float, dur: float, total_p: float):
    draw = ImageDraw.Draw(img)
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.55))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, dur - 0.5, dur))
    alpha = fade_in * fade_out

    draw_chrome(draw, sc["eyebrow"], sc["title"], source_footer, alpha, total_p)

    ry0, rh, rgap = 365, 235, 36
    for i, item in enumerate(sc["recap"][:3]):
        pr = ease_out_cubic(seg_progress(lt, 0.25 + i * 0.4, 1.05 + i * 0.4)) * fade_out
        if pr <= 0.02:
            continue
        cy0 = ry0 + i * (rh + rgap)
        sx = int((1 - pr) * 45)
        acc = resolve_color(item["color"])
        draw_rounded_rect(draw, (PAD_L + sx, cy0, PAD_L + CONTENT_W + sx, cy0 + rh), radius=22, fill=blend_color(BG_BOT, CARD_BG, pr), outline=blend_color(BG_BOT, CARD_BORDER, pr), width=2)
        draw_rounded_rect(draw, (PAD_L + sx, cy0 + 26, PAD_L + sx + 10, cy0 + rh - 26), radius=5, fill=blend_color(BG_BOT, acc, pr))
        draw.text((PAD_L + sx + 38, cy0 + 76), item["stat"], font=get_font(FONT_BOLD, 66), fill=blend_color(BG_BOT, acc, pr))
        tx = PAD_L + sx + 315
        for li, ln in enumerate(wrap_text(draw, item["text"], get_font(FONT_BOLD, 28), CONTENT_W - 345)[:3]):
            draw.text((tx, cy0 + 62 + li * 40), ln, font=get_font(FONT_BOLD, 28), fill=blend_color(BG_BOT, TEXT_PRIMARY, pr))

    draw_summary_box(draw, sc.get("cta_label", "JOIN THE DEBATE"), sc["cta_text"], resolve_color(sc.get("accent", "amber")), ease_out_cubic(seg_progress(lt, 1.4, 2.2)) * fade_out, y_top=1240)


def _layout_territories(x0: float, y0: float, x1: float, y1: float, weights: list[float], horiz: bool = True) -> list[tuple[float, float, float, float]]:
    """Stable recursive binary-split treemap so territory borders glide smoothly with zero jitter."""
    n = len(weights)
    if n == 0:
        return []
    if n == 1:
        return [(x0, y0, x1, y1)]

    total = sum(max(0.01, w) for w in weights)
    # Fixed split topology by count guarantees 100% smooth, continuous border morphing with zero flips
    split = 1 if n <= 3 else (n // 2)
    w_a = sum(max(0.01, w) for w in weights[:split])
    frac = clamp(w_a / total, 0.04, 0.96)

    if horiz:
        mx = x0 + (x1 - x0) * frac
        return (
            _layout_territories(x0, y0, mx, y1, weights[:split], not horiz)
            + _layout_territories(mx, y0, x1, y1, weights[split:], not horiz)
        )
    my = y0 + (y1 - y0) * frac
    return (
        _layout_territories(x0, y0, x1, my, weights[:split], not horiz)
        + _layout_territories(x0, my, x1, y1, weights[split:], not horiz)
    )


def render_territory_map_scene(img: Image.Image, sc: dict, source_footer: str, lt: float, dur: float, total_p: float):
    """Animated time-series territory map where each entity's area smoothly morphs as % share changes."""
    draw = ImageDraw.Draw(img)
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.55))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, dur - 0.45, dur))
    alpha = fade_in * fade_out

    draw_chrome(draw, sc["eyebrow"], sc["title"], source_footer, alpha, total_p)

    frames = sc["frames"]  # [{"label": "Aug 2025", "values": [73.3, 12.9, 1.9, 11.9]}, ...]
    entities = sc["entities"]  # [{"name": "ChatGPT", "color": "pos"}, ...]
    n_kf = len(frames)

    # Animate smoothly across keyframes from 0.7s -> dur - 1.4s (brief hold at start & end)
    t_anim = seg_progress(lt, 0.7, max(1.8, dur - 1.4))
    exact = t_anim * max(1, n_kf - 1)
    idx0 = min(int(math.floor(exact)), max(0, n_kf - 2))
    idx1 = min(idx0 + 1, n_kf - 1)
    local_f = ease_in_out_cubic(exact - idx0) if n_kf > 1 else 0.0

    cur_vals = [
        frames[idx0]["values"][i] + (frames[idx1]["values"][i] - frames[idx0]["values"][i]) * local_f
        for i in range(len(entities))
    ]
    start_vals = frames[0]["values"]
    active_label = frames[min(int(round(exact)), n_kf - 1)]["label"]

    # --- Timeline Scrubber Header (y: 312..395) ---
    tx0, tx1, ty = PAD_L + 10, PAD_L + CONTENT_W - 220, 355
    draw_rounded_rect(draw, (tx0, ty - 4, tx1, ty + 4), radius=4, fill=blend_color(BG_BOT, (42, 56, 86), alpha))
    prog_x = int(tx0 + (tx1 - tx0) * t_anim)
    if prog_x > tx0 + 2:
        draw_rounded_rect(draw, (tx0, ty - 4, prog_x, ty + 4), radius=4, fill=blend_color(BG_BOT, PALETTE["amber"], alpha))

    f_tick = get_font(FONT_MONO, 17)
    for ki, fr in enumerate(frames):
        kx = int(tx0 + (ki / max(1, n_kf - 1)) * (tx1 - tx0))
        reached = ki <= exact + 0.05
        dot_c = PALETTE["amber"] if reached else (71, 85, 105)
        draw.ellipse((kx - 7, ty - 7, kx + 7, ty + 7), fill=blend_color(BG_BOT, dot_c, alpha), outline=BG_BOT, width=2)
        if ki in (0, n_kf - 1) or n_kf <= 5:
            lbl = fr["label"]
            lb = draw.textbbox((0, 0), lbl, font=f_tick)
            draw.text((kx - (lb[2] - lb[0]) // 2, ty + 14), lbl, font=f_tick, fill=blend_color(BG_BOT, TEXT_SECONDARY if reached else TEXT_MUTED, alpha))

    # Big current date pill on right
    draw_pill(
        draw,
        PAD_L + CONTENT_W - 195,
        326,
        active_label,
        bg=blend_color(BG_BOT, (58, 42, 16), alpha),
        fg=blend_color(BG_BOT, PALETTE["amber"], alpha),
        font=get_font(FONT_BOLD, 28),
        pad_x=22,
        pad_y=10,
    )

    # --- Dynamic 100% Territory Map Box (y: 418..1372) ---
    mx0, my0, mx1, my1 = PAD_L, 418, PAD_L + CONTENT_W, 1372
    draw_rounded_rect(
        draw,
        (mx0 - 4, my0 - 4, mx1 + 4, my1 + 4),
        radius=24,
        fill=blend_color(BG_BOT, (14, 20, 36), alpha),
        outline=blend_color(BG_BOT, CARD_BORDER, alpha),
        width=2,
    )

    # First split vertically (top vs bottom) for portrait 9:16 proportions -> feels like shifting continents!
    rects = _layout_territories(mx0, my0, mx1, my1, cur_vals, horiz=False)
    gap = 5

    for i, (rx0, ry0, rx1, ry1) in enumerate(rects):
        ent = entities[i]
        val = cur_vals[i]
        delta = val - start_vals[i]
        base_col = resolve_color(ent["color"])
        # Rich deep territory fill + bright border
        fill_col = blend_color(BG_BOT, blend_color(BG_TOP, base_col, 0.78), alpha)
        edge_col = blend_color(BG_BOT, base_col, alpha)

        ix0, iy0 = int(rx0) + gap, int(ry0) + gap
        ix1, iy1 = int(rx1) - gap, int(ry1) - gap
        w, h = ix1 - ix0, iy1 - iy0
        if w < 10 or h < 10:
            continue

        draw_rounded_rect(draw, (ix0, iy0, ix1, iy1), radius=16, fill=fill_col, outline=edge_col, width=3)

        # Adaptive typography inside each territory tile
        pct_str = f"{val:.1f}%"
        delta_str = f"{delta:+.1f} pts" if abs(delta) >= 0.4 and t_anim > 0.08 else ""

        if w >= 280 and h >= 190:
            f_n = get_font(FONT_BOLD, 38)
            f_p = get_font(FONT_BOLD, 74)
            f_d = get_font(FONT_MONO, 24)
            nb = draw.textbbox((0, 0), ent["name"], font=f_n)
            pb = draw.textbbox((0, 0), pct_str, font=f_p)
            cx_t, cy_t = (ix0 + ix1) // 2, (iy0 + iy1) // 2
            draw.text((cx_t - (nb[2] - nb[0]) // 2, cy_t - 76), ent["name"], font=f_n, fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))
            draw.text((cx_t - (pb[2] - pb[0]) // 2, cy_t - 26), pct_str, font=f_p, fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))
            if delta_str:
                db = draw.textbbox((0, 0), delta_str, font=f_d)
                draw.text((cx_t - (db[2] - db[0]) // 2, cy_t + 62), delta_str, font=f_d, fill=blend_color(BG_BOT, (240, 248, 255), alpha))
        elif w >= 180 and h >= 105:
            f_n = get_font(FONT_BOLD, 28)
            f_p = get_font(FONT_BOLD, 42)
            nb = draw.textbbox((0, 0), ent["name"], font=f_n)
            pb = draw.textbbox((0, 0), pct_str, font=f_p)
            cx_t, cy_t = (ix0 + ix1) // 2, (iy0 + iy1) // 2
            draw.text((cx_t - (nb[2] - nb[0]) // 2, cy_t - 40), ent["name"], font=f_n, fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))
            draw.text((cx_t - (pb[2] - pb[0]) // 2, cy_t + 2), pct_str, font=f_p, fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))
        elif w >= 115 and h >= 44:
            txt = f"{ent['name']} {val:.0f}%"
            f_s = get_font(FONT_BOLD, 22)
            tb = draw.textbbox((0, 0), txt, font=f_s)
            draw.text(((ix0 + ix1 - (tb[2] - tb[0])) // 2, (iy0 + iy1 - (tb[3] - tb[1])) // 2 - 2), txt, font=f_s, fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))

    draw_summary_box(draw, sc.get("summary_label", "TERRITORY SHIFT"), sc["summary"], resolve_color(sc.get("accent", "amber")), ease_out_cubic(seg_progress(lt, 0.8, 1.6)) * fade_out)


_battle_cache: dict[int, dict] = {}


def _get_battle_state(sc: dict) -> dict:
    """Lazily pre-build grid distances and reusable Voronoi bias state for a territory_battle scene."""
    key = id(sc)
    if key in _battle_cache:
        return _battle_cache[key]

    cols, rows = 28, 30
    entities = sc["entities"]
    default_seeds = [(5, 6), (22, 6), (6, 24), (22, 24), (14, 28), (14, 15)]
    xs = np.arange(cols, dtype=np.float32)[None, :]
    ys = np.arange(rows, dtype=np.float32)[:, None]
    dists = np.zeros((len(entities), rows, cols), dtype=np.float32)
    rng = np.random.default_rng(7)
    terrain = rng.normal(0.0, 0.42, size=(rows, cols)).astype(np.float32)
    for i, ent in enumerate(entities):
        sx, sy = ent.get("seed", default_seeds[i % len(default_seeds)])
        dists[i] = np.sqrt((xs - sx) ** 2 + (ys - sy) ** 2) + terrain

    orbs = []
    for i, ent in enumerate(entities):
        sx, sy = ent.get("seed", default_seeds[i % len(default_seeds)])
        ang = rng.uniform(0, 2 * math.pi)
        orbs.append([float(sx), float(sy), math.cos(ang) * 0.42, math.sin(ang) * 0.42])

    state = {
        "cols": cols,
        "rows": rows,
        "dists": dists,
        "bias": np.zeros(len(entities), dtype=np.float32),
        "prev_owner": None,
        "flash": np.zeros((rows, cols), dtype=np.float32),
        "orbs": orbs,
        "rng": np.random.default_rng(123),
    }
    _battle_cache[key] = state
    return state


def render_territory_battle_scene(img: Image.Image, sc: dict, source_footer: str, lt: float, dur: float, total_p: float):
    """Gamified 28x30 pixel-conquest territory battle with bouncing orbs, capture flashes, banners, and auto-sorting leaderboard."""
    draw = ImageDraw.Draw(img)
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.50))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, dur - 0.45, dur))
    alpha = fade_in * fade_out

    draw_chrome(draw, sc["eyebrow"], sc["title"], source_footer, alpha, total_p)

    st = _get_battle_state(sc)
    cols, rows = st["cols"], st["rows"]
    n_tiles = cols * rows
    entities = sc["entities"]
    frames = sc["frames"]
    n_kf = len(frames)

    p_time = seg_progress(lt, 0.55, max(1.6, dur - 1.4))
    exact = p_time * max(1, n_kf - 1)
    i0 = min(int(math.floor(exact)), max(0, n_kf - 2))
    i1 = min(i0 + 1, n_kf - 1)
    frac = ease_in_out_cubic(exact - i0) if n_kf > 1 else 0.0

    cur_pcts = [
        frames[i0]["values"][k] + (frames[i1]["values"][k] - frames[i0]["values"][k]) * frac
        for k in range(len(entities))
    ]
    lbl = frames[min(int(round(exact)), n_kf - 1)]["label"]

    # Solve weighted Voronoi grid to match exact percentage share
    tot = sum(cur_pcts) or 100.0
    targets = np.array([round(n_tiles * (p / tot)) for p in cur_pcts], dtype=np.int32)
    targets[0] += n_tiles - int(targets.sum())
    bias = st["bias"]
    dists = st["dists"]
    for _ in range(24):
        owner = np.argmin(dists - bias[:, None, None], axis=0)
        counts = np.bincount(owner.ravel(), minlength=len(entities))
        diff = targets - counts
        if np.max(np.abs(diff)) <= 1:
            break
        bias += diff.astype(np.float32) * 0.045
        bias -= np.mean(bias)
    owner = np.argmin(dists - bias[:, None, None], axis=0).astype(np.int32)
    st["bias"] = bias

    st["flash"] *= 0.80
    if st["prev_owner"] is not None:
        flipped = owner != st["prev_owner"]
        st["flash"][flipped] = 1.0
    st["prev_owner"] = owner.copy()

    # Date Pill + Timeline Scrubber (y: 298..356)
    arena_x0, arena_y0 = PAD_L + 5, 372
    tile_sz = 32
    arena_w, arena_h = cols * tile_sz, rows * tile_sz  # 896 x 960

    draw_rounded_rect(
        draw, (arena_x0, 298, arena_x0 + 210, 354), radius=14,
        fill=blend_color(BG_TOP, (52, 36, 14), alpha),
        outline=blend_color(BG_TOP, PALETTE["amber"], alpha), width=3,
    )
    draw.text((arena_x0 + 28, 309), str(lbl), font=get_font(FONT_MONO, 30), fill=blend_color(BG_TOP, PALETTE["amber"], alpha))

    sx0, sx1, sy = arena_x0 + 235, arena_x0 + arena_w, 326
    draw_rounded_rect(draw, (sx0, sy - 5, sx1, sy + 5), radius=5, fill=blend_color(BG_TOP, (36, 48, 76), alpha))
    fx = int(sx0 + (sx1 - sx0) * p_time)
    if fx > sx0 + 2:
        draw_rounded_rect(draw, (sx0, sy - 5, fx, sy + 5), radius=5, fill=blend_color(BG_TOP, PALETTE["amber"], alpha))

    # Battle Arena Frame
    draw_rounded_rect(
        draw, (arena_x0 - 6, arena_y0 - 6, arena_x0 + arena_w + 6, arena_y0 + arena_h + 6),
        radius=18, fill=blend_color(BG_BOT, (10, 15, 28), alpha), outline=blend_color(BG_BOT, CARD_BORDER, alpha), width=3,
    )

    cols_rgb = [resolve_color(e["color"]) for e in entities]
    darks_rgb = [blend_color(BG_TOP, c, 0.52) for c in cols_rgb]
    fl = st["flash"]

    for r in range(rows):
        py0 = arena_y0 + r * tile_sz
        for c in range(cols):
            px0 = arena_x0 + c * tile_sz
            f_idx = int(owner[r, c])
            is_edge = (
                (r > 0 and owner[r - 1, c] != f_idx)
                or (r < rows - 1 and owner[r + 1, c] != f_idx)
                or (c > 0 and owner[r, c - 1] != f_idx)
                or (c < cols - 1 and owner[r, c + 1] != f_idx)
            )
            tc = cols_rgb[f_idx] if is_edge else blend_color(darks_rgb[f_idx], cols_rgb[f_idx], 0.72)
            if fl[r, c] > 0.08:
                tc = blend_color(tc, (255, 255, 255), min(1.0, float(fl[r, c]) * 0.9))
            draw.rounded_rectangle((px0 + 1, py0 + 1, px0 + tile_sz - 2, py0 + tile_sz - 2), radius=5, fill=blend_color(BG_BOT, tc, alpha))

    # Bouncing orbs + Centroid labels
    rng = st["rng"]
    for i, ent in enumerate(entities):
        ys_i, xs_i = np.where(owner == i)
        if len(xs_i) == 0:
            continue
        ox, oy, vx, vy = st["orbs"][i]
        nx, ny = ox + vx, oy + vy
        cx_m, cy_m = float(np.mean(xs_i)), float(np.mean(ys_i))
        if not (0 <= int(nx) < cols and 0 <= int(ny) < rows and owner[int(ny), int(nx)] == i):
            dx, dy = cx_m - ox, cy_m - oy
            d = math.hypot(dx, dy) + 1e-5
            vx = (dx / d) * 0.42 + float(rng.uniform(-0.1, 0.1))
            vy = (dy / d) * 0.42 + float(rng.uniform(-0.1, 0.1))
            nx, ny = ox + vx, oy + vy
        st["orbs"][i] = [clamp(nx, 0.5, cols - 1.5), clamp(ny, 0.5, rows - 1.5), vx, vy]

        opx, opy = int(arena_x0 + st["orbs"][i][0] * tile_sz), int(arena_y0 + st["orbs"][i][1] * tile_sz)
        draw.ellipse((opx - 13, opy - 13, opx + 13, opy + 13), fill=blend_color(BG_BOT, cols_rgb[i], alpha), outline=blend_color(BG_BOT, TEXT_PRIMARY, alpha), width=3)

        if cur_pcts[i] >= 6.0:
            lpx, lpy = int(arena_x0 + cx_m * tile_sz), int(arena_y0 + cy_m * tile_sz)
            f_lbl = get_font(FONT_BOLD, 32 if cur_pcts[i] >= 22 else 23)
            txt = f"{ent['name']} {cur_pcts[i]:.1f}%"
            tb = draw.textbbox((0, 0), txt, font=f_lbl)
            tw, th = tb[2] - tb[0], tb[3] - tb[1]
            draw_rounded_rect(draw, (lpx - tw // 2 - 14, lpy - th // 2 - 8, lpx + tw // 2 + 14, lpy + th // 2 + 10), radius=10, fill=blend_color(BG_BOT, (10, 15, 28), alpha * 0.92))
            draw.text((lpx - tw // 2, lpy - th // 2 - 2), txt, font=f_lbl, fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))

    # Optional milestone event banners (specified by normalized progress [start_p, end_p])
    for ev in sc.get("events", []):
        if ev["start_p"] <= p_time <= ev["end_p"]:
            btxt = ev["text"]
            bcol = resolve_color(ev.get("color", "amber"))
            fb = get_font(FONT_BOLD, 32)
            bb = draw.textbbox((0, 0), btxt, font=fb)
            bw = bb[2] - bb[0]
            bx0 = (WIDTH - bw) // 2 - 26
            draw_rounded_rect(draw, (bx0, arena_y0 + 22, bx0 + bw + 52, arena_y0 + 84), radius=16, fill=blend_color(BG_BOT, (12, 18, 34), alpha), outline=blend_color(BG_BOT, bcol, alpha), width=4)
            draw.text((bx0 + 26, arena_y0 + 34), btxt, font=fb, fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))
            break

    # Live Auto-Sorting Leaderboard HUD (y: 1352..1632)
    ranked = sorted(range(len(entities)), key=lambda k: cur_pcts[k], reverse=True)
    ly0 = 1354
    max_bar_pct = max(45.0, max(max(f["values"]) for f in frames) * 1.05)
    for rank_i, f_idx in enumerate(ranked[:5]):
        ent = entities[f_idx]
        val = cur_pcts[f_idx]
        ry = ly0 + rank_i * 54
        tag = "#1" if rank_i == 0 else f"#{rank_i + 1}"
        draw.text((arena_x0, ry + 6), tag, font=get_font(FONT_MONO, 23), fill=blend_color(BG_BOT, PALETTE["amber"] if rank_i == 0 else TEXT_SECONDARY, alpha))
        draw.text((arena_x0 + 50, ry + 4), ent["name"], font=get_font(FONT_BOLD, 26), fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))

        bx0, bx1 = arena_x0 + 240, arena_x0 + arena_w - 110
        draw_rounded_rect(draw, (bx0, ry + 7, bx1, ry + 34), radius=9, fill=blend_color(BG_BOT, CARD_BG, alpha))
        bw = int((bx1 - bx0) * clamp(val / max_bar_pct))
        if bw > 6:
            draw_rounded_rect(draw, (bx0, ry + 7, bx0 + bw, ry + 34), radius=9, fill=blend_color(BG_BOT, cols_rgb[f_idx], alpha))
        draw.text((bx1 + 14, ry + 5), f"{val:.1f}%", font=get_font(FONT_MONO, 24), fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))


SCENE_RENDERERS = {
    "title": render_title_scene,
    "stacked_bars": render_stacked_bars_scene,
    "dual_lines": render_dual_lines_scene,
    "donut_and_cards": render_donut_and_cards_scene,
    "recap_cta": render_recap_cta_scene,
    "territory_map": render_territory_map_scene,
    "territory_battle": render_territory_battle_scene,
}


# ---------------------------------------------------------------------------
# High-CTR Vertical Thumbnail Generator (1080x1920, 1:1 center-crop safe for IG)
# ---------------------------------------------------------------------------
def render_thumbnail(spec: dict, out_video: Path) -> Path:
    """Generate a bold 1080x1920 JPEG thumbnail (<2MB) safe for both Shorts & IG Reels."""
    thumb_path = out_video.with_name(f"{out_video.stem}_thumbnail.jpg")
    th = spec.get("thumbnail", {})
    scenes = spec.get("scenes") or [{}]
    title_sc = next((s for s in scenes if s.get("type") == "title"), scenes[0])

    accent = resolve_color(th.get("accent", title_sc.get("accent", "neg")))
    hero_stat = th.get("hero_stat", "73%")
    hero_sub = th.get("hero_sub", "CONCERNED ABOUT AI")
    headline = th.get("headline", " ".join(title_sc.get("headline_lines", ["MovingData"])))
    kicker = th.get("kicker", "OUR WORLD IN DATA · 2026")
    brand = th.get("brand", "MOVINGDATA")

    img = build_base_background()
    draw = ImageDraw.Draw(img)

    # Bold top & bottom accent bars
    draw.rectangle((0, 0, WIDTH, 16), fill=accent)
    draw.rectangle((0, HEIGHT - 16, WIDTH, HEIGHT), fill=accent)

    # Center-safe card (y: 410..1510 -> fits cleanly inside Instagram's 1080x1080 grid crop!)
    cx0, cy0, cx1, cy1 = 72, 410, WIDTH - 72, 1510
    draw_rounded_rect(draw, (cx0, cy0, cx1, cy1), radius=34, fill=CARD_BG, outline=accent, width=5)

    # Top brand & kicker pills inside safe square
    f_mono = get_font(FONT_MONO, 26)
    draw_pill(draw, cx0 + 44, cy0 + 46, brand, bg=accent, fg=TEXT_PRIMARY, font=f_mono, pad_x=24, pad_y=12)
    draw.text((cx0 + 44, cy0 + 124), kicker, font=get_font(FONT_MONO, 24), fill=PALETTE["amber"])

    # Giant Hero Stat (supports multi-color `hero_segments` + auto-fits cleanly inside card margins)
    hero_segments = th.get("hero_segments")
    stat_text_full = "".join(seg[0] for seg in hero_segments) if hero_segments else hero_stat
    stat_size = 210
    max_stat_w = (cx1 - cx0) - 88
    f_stat = get_font(FONT_BOLD, stat_size)
    sb = draw.textbbox((0, 0), stat_text_full, font=f_stat)
    while stat_size > 84 and (sb[2] - sb[0]) > max_stat_w:
        stat_size -= 6
        f_stat = get_font(FONT_BOLD, stat_size)
        sb = draw.textbbox((0, 0), stat_text_full, font=f_stat)
    sh = sb[3] - sb[1]
    stat_y = cy0 + 185 + max(0, (190 - sh) // 2)
    if hero_segments:
        seg_advs = [draw.textlength(seg[0], font=f_stat) for seg in hero_segments]
        tot_adv = sum(seg_advs)
        cur_x = (WIDTH - tot_adv) / 2.0
        for (seg_txt, seg_col), adv in zip(hero_segments, seg_advs):
            draw.text((int(round(cur_x)), stat_y), seg_txt, font=f_stat, fill=resolve_color(seg_col))
            cur_x += adv
    else:
        sw = sb[2] - sb[0]
        draw.text(((WIDTH - sw) // 2, stat_y), hero_stat, font=f_stat, fill=accent)

    # Hero Stat Subtitle Pill
    f_hsub = get_font(FONT_BOLD, 34)
    hsb = draw.textbbox((0, 0), hero_sub, font=f_hsub)
    hsw = hsb[2] - hsb[0]
    draw_pill(
        draw,
        (WIDTH - hsw - 56) // 2,
        cy0 + 435,
        hero_sub,
        bg=(48, 22, 38),
        fg=TEXT_PRIMARY,
        font=f_hsub,
        pad_x=28,
        pad_y=14,
    )

    # Divider line
    draw_rounded_rect(draw, (cx0 + 44, cy0 + 545, cx1 - 44, cy0 + 553), radius=4, fill=CARD_BORDER)

    # Big bold wrapped headline
    f_head = get_font(FONT_BOLD, 76)
    lines = wrap_text(draw, headline, f_head, (cx1 - cx0) - 88)
    hy = cy0 + 595
    for i, ln in enumerate(lines[:3]):
        lb = draw.textbbox((0, 0), ln, font=f_head)
        lw = lb[2] - lb[0]
        draw.text(((WIDTH - lw) // 2, hy + i * 94), ln, font=f_head, fill=TEXT_PRIMARY)

    # Bottom footer inside card
    footer_txt = spec.get("source_footer", "Source: Our World in Data")
    f_foot = get_font(FONT_REGULAR, 24)
    fb = draw.textbbox((0, 0), footer_txt, font=f_foot)
    draw.text(((WIDTH - (fb[2] - fb[0])) // 2, cy1 - 74), footer_txt, font=f_foot, fill=TEXT_SECONDARY)

    img.save(thumb_path, format="JPEG", quality=92, optimize=True)
    return thumb_path


# ---------------------------------------------------------------------------
# Main CLI Pipeline
# ---------------------------------------------------------------------------
def write_metadata_file(spec: dict, out_video: Path):
    meta_path = out_video.with_name(f"{out_video.stem}_metadata.txt")
    yt = spec.get("youtube", {})
    ig = spec.get("instagram", {})
    fb = spec.get("facebook", {})
    yt_title = yt.get("title", spec.get("slug", "MovingData Short"))
    yt_tags = " ".join(yt.get("hashtags", ["#Shorts", "#MovingData"]))
    ig_tags = " ".join(ig.get("hashtags", ["#Reels", "#DataVisualization", "#MovingData"]))
    ig_caption = ig.get("caption", yt.get("description", "")).strip()

    import re as _re
    fb_title = fb.get("title") or _re.sub(r"\s*#shorts\b", "", yt_title, flags=_re.IGNORECASE).strip()
    fb_caption = (fb.get("caption") or ig_caption).strip()
    fb_tags = " ".join(fb.get("hashtags", ig.get("hashtags", ["#Reels", "#DataVisualization", "#MovingData"])))

    content = (
        f"=== YOUTUBE SHORTS ===\n"
        f"TITLE:\n{yt_title}\n\n"
        f"DESCRIPTION:\n{yt.get('description', '').strip()}\n\n{yt_tags}\n\n"
        f"=== INSTAGRAM REELS ===\n"
        f"CAPTION:\n{ig_caption}\n\n{ig_tags}\n\n"
        f"=== FACEBOOK PAGE REELS ===\n"
        f"TITLE:\n{fb_title}\n\n"
        f"CAPTION:\n{fb_caption}\n\n{fb_tags}\n"
    )
    meta_path.write_text(content, encoding="utf-8")
    return meta_path


def main():
    parser = argparse.ArgumentParser(description="Render a MovingData YouTube Short / IG Reel from a JSON episode spec.")
    parser.add_argument("--spec", required=True, help="Path to episode JSON spec (e.g. episodes/ep01_ai_sentiment.json)")
    parser.add_argument("--out", default=None, help="Optional output MP4 path (defaults to output/<slug>.mp4)")
    parser.add_argument("--force-tts", action="store_true", help="Re-generate TTS clips even if cached")
    parser.add_argument("--thumbnail-only", action="store_true", help="Only render the 1080x1920 JPEG thumbnail and metadata")
    args = parser.parse_args()

    spec_path = Path(args.spec).resolve()
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    slug = spec.get("slug", spec_path.stem)
    source_footer = spec.get("source_footer", "Source: Our World in Data")

    out_dir = Path(__file__).resolve().parent / "output"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_video = Path(args.out).resolve() if args.out else (out_dir / f"{slug}.mp4")
    audio_dir = out_dir / "voice_cache" / slug

    thumb_path = render_thumbnail(spec, out_video)
    meta_path = write_metadata_file(spec, out_video)
    print(f"Generated thumbnail: {thumb_path} ({os.path.getsize(thumb_path) / 1024:.0f} KB)")
    if args.thumbnail_only:
        print(f"Generated metadata:  {meta_path}")
        return

    if args.force_tts and audio_dir.exists():
        for f in audio_dir.glob("*.mp3"):
            f.unlink()

    print(f"=== Rendering MovingData Short: {slug} ===")
    print("1/3 Building studio audio mix (neural voiceover + ambient music + transition SFX)...")
    sample_rate = 48000
    master_audio, timings, total_dur = build_master_audio_and_timings(spec, audio_dir, sample_rate)
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"    Total synced duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    print("2/3 Rendering 1080x1920 frames...")
    base_bg = build_base_background()
    container = av.open(str(out_video), mode="w", options={"movflags": "faststart"})

    vstream = container.add_stream("libx264", rate=FPS)
    vstream.width, vstream.height, vstream.pix_fmt = WIDTH, HEIGHT, "yuv420p"
    vstream.options = {"crf": "18", "preset": "medium"}

    astream = container.add_stream("aac", rate=sample_rate)
    astream.layout = "stereo"
    astream.bit_rate = 192000

    preview_map = {int((s + (e - s) * 0.55) * FPS): f"{slug}_scene{i + 1}.png" for i, (s, e) in enumerate(timings)}
    scenes = spec["scenes"]

    for frame_idx in range(total_frames):
        t = frame_idx / FPS
        total_p = frame_idx / max(1, total_frames - 1)
        frame_img = base_bg.copy()

        scene_idx = len(timings) - 1
        for i, (s, e) in enumerate(timings):
            if t < e:
                scene_idx = i
                break
        s_start, s_end = timings[scene_idx]
        sc = scenes[scene_idx]
        renderer = SCENE_RENDERERS[sc["type"]]
        renderer(frame_img, sc, source_footer, max(0.0, t - s_start), s_end - s_start, total_p)

        if frame_idx in preview_map:
            frame_img.save(out_dir / preview_map[frame_idx])

        vframe = av.VideoFrame.from_image(frame_img)
        for pkt in vstream.encode(vframe):
            container.mux(pkt)

        if (frame_idx + 1) % 200 == 0 or frame_idx == total_frames - 1:
            print(f"    Video: {frame_idx + 1}/{total_frames} frames ({100.0 * (frame_idx + 1) / total_frames:.0f}%)")

    for pkt in vstream.encode():
        container.mux(pkt)

    print("3/3 Encoding and muxing mastered AAC audio (fltp 1024-sample frames)...")
    chunk_samples = 1024
    rem = master_audio.shape[1] % chunk_samples
    if rem != 0:
        master_audio = np.concatenate([master_audio, np.zeros((2, chunk_samples - rem), dtype=np.float32)], axis=1)

    pts = 0
    for offset in range(0, master_audio.shape[1], chunk_samples):
        chunk = np.ascontiguousarray(master_audio[:, offset : offset + chunk_samples], dtype=np.float32)
        aframe = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
        aframe.sample_rate = sample_rate
        aframe.pts = pts
        pts += chunk_samples
        for pkt in astream.encode(aframe):
            container.mux(pkt)

    for pkt in astream.encode():
        container.mux(pkt)

    container.close()
    size_mb = os.path.getsize(out_video) / (1024 * 1024)
    print(f"Done! Video:     {out_video} ({size_mb:.2f} MB, {total_dur:.1f}s)")
    print(f"      Thumbnail: {thumb_path}")
    print(f"      Metadata:  {meta_path}")


if __name__ == "__main__":
    main()
