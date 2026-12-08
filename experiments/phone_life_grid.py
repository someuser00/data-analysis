#!/usr/bin/env python3
"""
EXPERIMENTAL #15 — "How Much Life Does Your Phone Actually Steal? (960-Month Grid)"
Instagram-Track R&D Prototype (1080x1920 @ 30fps, 48 kHz stereo AAC)

Visual & Retention Design:
  1. 80-Year Life Grid (24 cols x 40 rows = 960 glowing monthly blocks, 1 block = 1 month):
     - Frame 0 (t = 0.00s): Sleep blocks ALREADY detaching and tumbling down with motion wakes,
       paired with t = 0.00s karaoke subtitle pills (zero opening freeze, zero blank flash).
     - Waves 1-3 (Mandatory Life): Sleep (26.7 yrs / 320 blk), Work & School (12.0 yrs / 144 blk),
       and Chores/Meals/Errands (13.0 yrs / 156 blk) cascade out, isolating 340 glowing 24K Gold
       blocks (28.3 true free years) against dark obsidian (zero bright inverse filler).
     - Waves 4-5 (Smartphone Vortex): Sleek glowing smartphone opens in the cleared upper void and
       physically vacuums 132 blocks (4h/day = 11.0 yrs), then shatters the "50% FREE LIFE" cyan
       gate into 38 240 Hz glass shards as 6h/day pulls 198 blocks (16.5 yrs = 58.2% of free life),
       leaving just 142 glowing blocks (11.8 yrs) truly yours.
  2. Verified Data Checksum: 320 + 144 + 156 + 132 + 66 + 142 = 960 months (80.0 yrs).
  3. Built-in 4-Keyframe QA (`output/qa_phone_life_grid/kf0_frame0.png` .. `kf3_finale.png`).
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
# Config & Verified 960-Month Budget
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
SAMPLE_RATE = 48000
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+0%"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_phone_life_grid_v2"
TTS_CACHE = OUT_DIR / "cache_phone_life_grid_v2_tts"
OUT_VIDEO = OUT_DIR / "exp_phone_life_grid_v2.mp4"

# Exact 960-month breakdown (24 x 40 = 960, 1 block = 1 month = 1/12 yr)
N_COLS = 24
N_ROWS = 40
N_BLOCKS = N_COLS * N_ROWS  # 960 = 80.0 yrs

BLK_SLEEP = 320     # 26.7 yrs (8.0 hrs/day)
BLK_WORK = 144      # 12.0 yrs (BLS ATUS + OECD career/school/commute)
BLK_CHORES = 156    # 13.0 yrs (BLS ATUS 2025 ~3.9 hrs/day chores/meals/upkeep)
BLK_PHONE_4H = 132  # 11.0 yrs (4.0 hrs/day age 14->80)
BLK_PHONE_6H = 66   # +5.5 yrs (6.0 hrs/day total 16.5 yrs = 198 blocks)
BLK_LEFT = 142      # 11.8 yrs remaining truly yours

assert BLK_SLEEP + BLK_WORK + BLK_CHORES + BLK_PHONE_4H + BLK_PHONE_6H + BLK_LEFT == N_BLOCKS
FREE_TOTAL_BLOCKS = N_BLOCKS - (BLK_SLEEP + BLK_WORK + BLK_CHORES)  # 340 = 28.3 yrs
IDX_WORK_START = BLK_SLEEP                                          # 320
IDX_CHORES_START = IDX_WORK_START + BLK_WORK                        # 464
IDX_FREE_START = IDX_CHORES_START + BLK_CHORES                      # 620
IDX_PHONE4_END = IDX_FREE_START + BLK_PHONE_4H                      # 752
IDX_HALF_FREE = IDX_FREE_START + FREE_TOTAL_BLOCKS // 2             # 790
IDX_PHONE6_END = IDX_PHONE4_END + BLK_PHONE_6H                      # 818

# Safe-Zone Geometry (x = 46..972, footer <= 1745)
ARENA_L, ARENA_T, ARENA_R, ARENA_B = 46, 306, 972, 1524
GRID_X0 = 98
GRID_Y0 = 328
CELL_DX = 36
CELL_DY = 29
BLK_W = 30
BLK_H = 23

# Cleared upper-cavity Smartphone Vortex anchor (y = 399..725, clear of top deduction strip y = 320..356)
PHONE_CX = 527
PHONE_CY = 562
PHONE_W = 184
PHONE_H = 326

# Palette (High-Contrast Dark Obsidian + 24K Gold / Electric Cyan / Neon Crimson)
BG_TOP = (6, 9, 20)
BG_BOT = (11, 16, 34)
TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (186, 200, 228)
TEXT_DIM = (114, 130, 166)

GOLD_LO = (206, 142, 18)
GOLD_HI = (255, 212, 60)
GOLD_CAP = (255, 246, 190)

SLATE_LO = (50, 64, 118)
SLATE_HI = (94, 120, 198)
SLATE_CAP = (180, 200, 255)

WORK_LO = (34, 92, 146)
WORK_HI = (68, 162, 232)
WORK_CAP = (178, 228, 255)

CHORE_LO = (22, 116, 124)
CHORE_HI = (48, 188, 192)
CHORE_CAP = (176, 248, 246)

CYAN_LO = (18, 148, 178)
CYAN_CONN = (52, 242, 222)
CYAN_CAP = (218, 255, 250)

CRIMSON_LO = (176, 20, 48)
CRIMSON_HI = (252, 56, 90)
CRIMSON_CAP = (255, 212, 220)

# Unhurried, punchy 5-beat script (~60 words, natural +0% cadence + 0.55s breath gaps)
NARRATION_BEATS = [
    "Your whole eighty-year life. Sleep, work, and chores leave just twenty-eight free years.",
    "Now add your phone. Four hours a day? That steals eleven full years.",
    "Scroll six hours a day? That shatters half your free life. Sixteen and a half years, gone.",
    "Under twelve free years left. Out of eighty.",
    "Check your Screen Time. Send this to someone worse.",
]


# ---------------------------------------------------------------------------
# Fonts & Drawing Primitives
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


def ease_in_out(u: float) -> float:
    u = clamp(u)
    return u * u * (3.0 - 2.0 * u)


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


def draw_dashed_h(draw: ImageDraw.ImageDraw, x0: int, x1: int, y: int, col, width: int = 3, dash: int = 12, gap: int = 8):
    x = x0
    while x < x1:
        draw.line((x, y, min(x1, x + dash), y), fill=col, width=width)
        x += dash + gap


# ---------------------------------------------------------------------------
# Edge-TTS WordBoundary Streaming + Silence Tightening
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


def decode_audio_48k_stereo(path: Path, evs: list[dict], max_pause_s: float = 0.55) -> tuple[np.ndarray, list[dict]]:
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

    fade = min(int(0.025 * SAMPLE_RATE), arr.shape[1] // 4)
    if fade > 8:
        ramp = (0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade, dtype=np.float32)))
        arr[:, :fade] *= ramp
        arr[:, -fade:] *= ramp[::-1]
    return arr, remapped_evs


def build_voice_and_subtitles():
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict]] = []

    for idx, txt in enumerate(NARRATION_BEATS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|phone_grid_v2|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"pgbeat_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"pgbeat_{idx}_{h}.json"
        if not (mp3_path.exists() and mp3_path.stat().st_size > 500 and json_path.exists()):
            asyncio.run(_tts_save_with_words(txt, mp3_path, json_path))
        raw_evs = json.loads(json_path.read_text(encoding="utf-8"))
        arr, mapped_evs = decode_audio_48k_stereo(mp3_path, raw_evs)
        clips.append(arr)
        raw_words_per_beat.append(mapped_evs)

    lead_in = 0.12
    inter_gap = 0.55
    tail_pad = 0.32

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

    for _b_idx, ((t0, t1), clip, txt, evs) in enumerate(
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
        dangling = {"a", "an", "the", "on", "in", "at", "to", "of", "for", "per", "out", "or", "your"}
        for item in mapped:
            tok = item[0]
            clean_cur = tok.lower().strip(".,:—?!-")
            if len(cur) >= 5 and clean_cur in dangling:
                chunks.append(cur)
                cur = []
            cur.append(item)
            if len(cur) >= 8 or (len(cur) >= 3 and tok.endswith((",", ".", ":", "?", "—"))):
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


def build_triggers(beat_windows: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    bw = beat_windows
    b0, b1, b2, b3, b4 = beat_words
    t_sleep_start = -0.35
    t_sleep_end = word_time(b0, "work", bw[0][0] + 1.8)
    t_work_start = max(0.85, t_sleep_end - 0.10)
    t_chores_start = max(t_work_start + 0.55, word_time(b0, "chores", bw[0][0] + 2.4))
    t_free_reveal = max(t_chores_start + 0.65, word_time(b0, "twenty-eight", bw[0][1] - 1.1))
    t_phone_in = bw[1][0] - 0.10
    t_phone4_start = word_time(b1, "four", bw[1][0] + 1.3)
    t_phone4_end = max(t_phone4_start + 1.6, bw[1][1] + 0.15)
    t_heavy_start = word_time(b2, "six", bw[2][0] + 0.35)
    t_half_shatter = word_time(b2, "shatters", bw[2][0] + 1.5)
    t_phone6_end = max(t_half_shatter + 1.4, bw[2][1] + 0.10)
    t_yours_badge = word_time(b3, "twelve", bw[3][0] + 0.8)
    t_finale = bw[4][0]
    t_send = word_time(b4, "send", bw[4][0] + 2.0)

    tr = {
        "t_sleep_start": t_sleep_start,
        "t_sleep_end": t_sleep_end,
        "t_work_start": t_work_start,
        "t_chores_start": t_chores_start,
        "t_free_reveal": t_free_reveal,
        "t_phone_in": t_phone_in,
        "t_phone4_start": t_phone4_start,
        "t_phone4_end": t_phone4_end,
        "t_heavy_start": t_heavy_start,
        "t_half_shatter": t_half_shatter,
        "t_phone6_end": t_phone6_end,
        "t_yours_badge": t_yours_badge,
        "t_finale": t_finale,
        "t_send": t_send,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp15-v2] WordBoundary triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:16s} = {v:.2f}s")
    return tr


# ---------------------------------------------------------------------------
# Pre-rendered High-Craft Sprites & Static Arena Background
# ---------------------------------------------------------------------------
def _make_block_sprite(body: tuple[int, int, int], hi: tuple[int, int, int], rim: tuple[int, int, int]) -> Image.Image:
    im = Image.new("RGB", (BLK_W, BLK_H), (8, 12, 24))
    d = ImageDraw.Draw(im)
    draw_rrect(d, (0, 0, BLK_W - 1, BLK_H - 1), r=4, fill=body, outline=hi, width=1)
    d.line((3, 2, BLK_W - 4, 2), fill=rim, width=2)
    return im


def _make_socket_sprite() -> Image.Image:
    im = Image.new("RGB", (BLK_W, BLK_H), (8, 12, 24))
    d = ImageDraw.Draw(im)
    draw_rrect(d, (1, 1, BLK_W - 2, BLK_H - 2), r=4, fill=(11, 16, 30), outline=(22, 31, 54), width=1)
    return im


SPRITE_GOLD = _make_block_sprite(GOLD_LO, GOLD_HI, GOLD_CAP)
SPRITE_GOLD_SHIMMER = _make_block_sprite(GOLD_HI, GOLD_CAP, TEXT_WHITE)
SPRITE_SLEEP = _make_block_sprite(SLATE_LO, SLATE_HI, SLATE_CAP)
SPRITE_WORK = _make_block_sprite(WORK_LO, WORK_HI, WORK_CAP)
SPRITE_CHORES = _make_block_sprite(CHORE_LO, CHORE_HI, CHORE_CAP)
SPRITE_CRIMSON = _make_block_sprite(CRIMSON_LO, CRIMSON_HI, CRIMSON_CAP)
SPRITE_SOCKET = _make_socket_sprite()


def grid_xy(idx: int) -> tuple[int, int]:
    r = idx // N_COLS
    c = idx % N_COLS
    return GRID_X0 + c * CELL_DX, GRID_Y0 + r * CELL_DY


def build_static_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))

    # Top & Bottom edge accent strips
    draw.rectangle((0, 0, WIDTH // 2, 8), fill=GOLD_HI)
    draw.rectangle((WIDTH // 2, 0, WIDTH, 8), fill=CRIMSON_HI)
    draw.rectangle((0, HEIGHT - 8, WIDTH // 2, HEIGHT), fill=GOLD_HI)
    draw.rectangle((WIDTH // 2, HEIGHT - 8, WIDTH, HEIGHT), fill=CRIMSON_HI)

    # Top kicker + subtle Part 1 series badge (x <= 972)
    draw.text((48, 28), "80-YEAR LIFE BUDGET  |  960 MONTHS", font=get_font(FONT_MONO, 18), fill=GOLD_HI, anchor="la")
    draw_rrect(draw, (862, 22, 970, 50), r=8, fill=(14, 24, 46), outline=CYAN_CONN, width=2)
    draw.text((916, 36), "PART 1", font=get_font(FONT_BOLD, 16), fill=CYAN_CONN, anchor="mm")

    # Crisp single-line headline
    headline = "HOW MUCH LIFE DOES YOUR PHONE STEAL?"
    f_h1 = fit_font(draw, headline, FONT_BOLD, 920, 42, min_size=28)
    draw.text((509, 64), headline, font=f_h1, fill=TEXT_WHITE, anchor="ma")

    # Arena shell
    draw_rrect(draw, (ARENA_L, ARENA_T, ARENA_R, ARENA_B), r=16, fill=(8, 12, 24), outline=(34, 49, 84), width=2)

    # Pre-bake all 960 dark obsidian empty sockets + left decade markers
    f_dec = get_font(FONT_MONO, 13)
    for idx in range(N_BLOCKS):
        bx, by = grid_xy(idx)
        img.paste(SPRITE_SOCKET, (bx, by))
    for dec in range(10, 81, 10):
        row = (dec // 2) - 1  # 10Y=row4, 20Y=row9, ..., 80Y=row39
        gy = GRID_Y0 + row * CELL_DY + BLK_H // 2
        draw.text((90, gy), f"{dec}Y", font=f_dec, fill=(84, 104, 146), anchor="rm")

    # Source footer safely above bottom UI (y = 1708 < 1750)
    draw.text(
        (509, 1708),
        "Source: BLS ATUS (2025) | DataReportal & eMarketer (2026) | OECD",
        font=get_font(FONT_MONO, 16),
        fill=TEXT_DIM,
        anchor="ma",
    )
    return img


STATIC_BG = build_static_bg()


# ---------------------------------------------------------------------------
# 240 Hz Physics Simulation (Falling Waves + Spiral Vortex + Gate Shatter)
# ---------------------------------------------------------------------------
def _build_detach_schedule(tr: dict) -> np.ndarray:
    """Exact detach timestamp t_det[0..817] for all 818 removed blocks."""
    t_det = np.full(N_BLOCKS, 1e9, dtype=np.float64)

    # Wave 1: Sleep (0..319) — ALREADY detaching before t=0.00s for Frame-0 motion!
    s_t0 = tr["t_sleep_start"]
    s_t1 = max(s_t0 + 0.85, tr["t_work_start"] - 0.05)
    for i in range(BLK_SLEEP):
        row = i // N_COLS
        col = i % N_COLS
        u = (row + 0.35 * (col / N_COLS)) / (BLK_SLEEP / N_COLS)
        t_det[i] = s_t0 + clamp(u) * (s_t1 - s_t0)

    # Wave 2: Work & School (320..463)
    w_t0 = tr["t_work_start"] + 0.05
    w_t1 = max(w_t0 + 0.45, tr["t_chores_start"] - 0.05)
    for k, i in enumerate(range(IDX_WORK_START, IDX_CHORES_START)):
        col = i % N_COLS
        u = (k / BLK_WORK) * 0.88 + 0.12 * (col / N_COLS)
        t_det[i] = w_t0 + clamp(u) * (w_t1 - w_t0)

    # Wave 3: Chores, Meals & Errands (464..619)
    c_t0 = tr["t_chores_start"] + 0.05
    c_t1 = max(c_t0 + 0.55, tr["t_free_reveal"] - 0.10)
    for k, i in enumerate(range(IDX_CHORES_START, IDX_FREE_START)):
        col = i % N_COLS
        u = (k / BLK_CHORES) * 0.88 + 0.12 * (1.0 - col / N_COLS)
        t_det[i] = c_t0 + clamp(u) * (c_t1 - c_t0)

    # Wave 4: 4h/day Phone Vortex (620..751) — sweeps smoothly across 132 blocks
    p4_t0 = tr["t_phone4_start"]
    p4_t1 = max(p4_t0 + 0.65, tr["t_phone4_end"] - 0.56)
    for k, i in enumerate(range(IDX_FREE_START, IDX_PHONE4_END)):
        col = i % N_COLS
        u = (k / BLK_PHONE_4H) * 0.90 + 0.10 * (abs(col - 11.5) / 12.0)
        t_det[i] = p4_t0 + clamp(u) * (p4_t1 - p4_t0)

    # Wave 5: 6h/day Heavy Scroll (752..817) — crosses IDX_HALF_FREE (790) cleanly at tr["t_half_shatter"]!
    p6_t0 = tr["t_heavy_start"] + 0.08
    p6_mid = max(p6_t0 + 0.45, tr["t_half_shatter"] - 0.04)
    p6_t1 = max(p6_mid + 0.50, tr["t_phone6_end"] - 0.44)
    n_pre_half = IDX_HALF_FREE - IDX_PHONE4_END + 1   # 752..790 (39 blocks)
    n_post_half = IDX_PHONE6_END - IDX_HALF_FREE - 1  # 791..817 (27 blocks)
    for k, i in enumerate(range(IDX_PHONE4_END, IDX_HALF_FREE + 1)):
        u = k / max(1, n_pre_half - 1)
        t_det[i] = p6_t0 + u * (p6_mid - p6_t0)
    for k, i in enumerate(range(IDX_HALF_FREE + 1, IDX_PHONE6_END)):
        u = (k + 1) / max(1, n_post_half)
        t_det[i] = p6_mid + u * (p6_t1 - p6_mid)

    return t_det


def simulate_physics(total_frames: int, tr: dict):
    t_det = _build_detach_schedule(tr)
    sub_steps = 8  # 240 Hz
    dt_frame = 1.0 / FPS
    dt_sub = dt_frame / sub_steps

    # Pre-warm from t = -0.35s so Frame 0 already has 20+ falling blocks!
    start_fi = -int(math.ceil(0.36 * FPS))

    # Block states: 0=attached, 1=falling (mandatory), 2=spiraling (phone), 3=gone
    state = np.zeros(N_BLOCKS, dtype=np.int32)
    bx_pos = np.array([grid_xy(i)[0] + BLK_W * 0.5 for i in range(N_BLOCKS)], dtype=np.float64)
    by_pos = np.array([grid_xy(i)[1] + BLK_H * 0.5 for i in range(N_BLOCKS)], dtype=np.float64)
    bvx = np.zeros(N_BLOCKS, dtype=np.float64)
    bvy = np.zeros(N_BLOCKS, dtype=np.float64)

    # Spiral parameters for phone-stolen blocks
    sp_start_x = bx_pos.copy()
    sp_start_y = by_pos.copy()
    sp_t0 = np.zeros(N_BLOCKS, dtype=np.float64)
    sp_dur = np.full(N_BLOCKS, 0.58, dtype=np.float64)
    sp_dir = np.where((np.arange(N_BLOCKS) % N_COLS) < 12, -1.0, 1.0)

    shards: list[dict] = []
    shards_spawned = False
    embers: list[dict] = []

    drop_sfx_times: list[tuple[float, float]] = []     # (t, pan)
    vortex_sfx_times: list[tuple[float, float, int]] = []  # (t, pan, idx)

    frame_attached_mask: list[np.ndarray] = []
    frame_falling: list[list[tuple[float, float, float, float, int]]] = []  # (cx, cy, vx, vy, kind)
    frame_vortex: list[list[tuple[float, float, float, float, float, int]]] = []  # (cx, cy, px, py, u, idx)
    frame_shards: list[list[tuple]] = []
    frame_embers: list[list[tuple]] = []
    frame_shake: list[tuple[int, int]] = []
    frame_counts: list[tuple[int, int, int]] = []  # (detached_total, phone_ingested, remaining_attached)

    phone_ingested = 0
    rng = np.random.RandomState(2026)

    for fi in range(start_fi, total_frames):
        t_frame_start = fi * dt_frame
        for s in range(sub_steps):
            t = t_frame_start + s * dt_sub

            # Spawn newly detached blocks
            newly = np.flatnonzero((state == 0) & (t_det <= t))
            for idx in newly:
                col = int(idx % N_COLS)
                pan = clamp((col / (N_COLS - 1)) * 0.8 + 0.1, 0.08, 0.92)
                if idx < IDX_FREE_START:
                    state[idx] = 1
                    bvx[idx] = rng.uniform(-75.0, 75.0)
                    bvy[idx] = rng.uniform(160.0, 320.0)
                    if t >= 0.0:
                        drop_sfx_times.append((t, pan))
                else:
                    state[idx] = 2
                    sp_start_x[idx] = bx_pos[idx]
                    sp_start_y[idx] = by_pos[idx]
                    sp_t0[idx] = t
                    sp_dur[idx] = 0.56 if idx < IDX_PHONE4_END else 0.44

            # Update falling blocks (gravity downward)
            fall_ids = np.flatnonzero(state == 1)
            if len(fall_ids):
                bvy[fall_ids] += 3400.0 * dt_sub
                bx_pos[fall_ids] += bvx[fall_ids] * dt_sub
                by_pos[fall_ids] += bvy[fall_ids] * dt_sub
                gone_f = fall_ids[by_pos[fall_ids] > ARENA_B + 32]
                if len(gone_f):
                    state[gone_f] = 3

            # Update spiral vortex blocks (curving upward into Smartphone screen!)
            vort_ids = np.flatnonzero(state == 2)
            for idx in vort_ids:
                u = (t - sp_t0[idx]) / sp_dur[idx]
                if u >= 1.0:
                    state[idx] = 3
                    phone_ingested += 1
                    col = int(idx % N_COLS)
                    pan = clamp((col / (N_COLS - 1)) * 0.8 + 0.1, 0.1, 0.9)
                    vortex_sfx_times.append((t, pan, int(idx)))
                    # Burst crimson spark inside phone screen on capture
                    embers.append({
                        "x": PHONE_CX + rng.uniform(-34, 34),
                        "y": PHONE_CY + rng.uniform(-52, 52),
                        "vx": rng.uniform(-110, 110),
                        "vy": rng.uniform(-120, 40),
                        "life": 0.30,
                        "max_life": 0.30,
                        "kind": "crimson",
                    })
                else:
                    eu = u * u * (3.0 - 2.0 * u)
                    sx, sy = sp_start_x[idx], sp_start_y[idx]
                    # Arc cleanly inside arena toward (PHONE_CX, PHONE_CY)
                    ctrl_x = clamp(sx + sp_dir[idx] * (92.0 + 48.0 * (1.0 - u)), ARENA_L + 34.0, ARENA_R - 34.0)
                    ctrl_y = 0.5 * (sy + PHONE_CY) - 24.0
                    om = 1.0 - eu
                    nx = om * om * sx + 2.0 * om * eu * ctrl_x + eu * eu * PHONE_CX
                    ny = om * om * sy + 2.0 * om * eu * ctrl_y + eu * eu * PHONE_CY
                    # Small helical swirl wobble that converges to 0 at impact
                    swirl = math.sin(u * math.pi * 2.0) * (1.0 - u) * 20.0 * sp_dir[idx]
                    bx_pos[idx] = nx + swirl
                    by_pos[idx] = ny

            # Spawn 50% FREE LIFE shatter shards on exact WordBoundary trigger
            if not shards_spawned and t >= tr["t_half_shatter"]:
                shards_spawned = True
                gy_half = GRID_Y0 + (IDX_HALF_FREE // N_COLS) * CELL_DY
                for k_sh in range(38):
                    sx_sh = GRID_X0 + (k_sh + 0.5) * ((N_COLS * CELL_DX - 6) / 38.0)
                    shards.append({
                        "x": sx_sh,
                        "y": float(gy_half) + rng.uniform(-6, 6),
                        "vx": rng.uniform(-240.0, 240.0),
                        "vy": rng.uniform(-420.0, 80.0),
                        "ang": rng.uniform(0, 6.28),
                        "vang": rng.uniform(-14.0, 14.0),
                        "sz": rng.uniform(9.0, 17.0),
                        "col": CYAN_CAP if k_sh % 2 == 0 else CYAN_CONN,
                        "life": rng.uniform(0.55, 0.95),
                        "max_life": 0.95,
                    })

            # Ambient golden embers rising off surviving blocks during late game
            if t >= tr["t_free_reveal"] and s == 0 and fi % 3 == 0:
                alive_gold = np.flatnonzero(state == 0)
                if len(alive_gold):
                    pick_idx = int(alive_gold[rng.randint(0, len(alive_gold))])
                    gx, gy = grid_xy(pick_idx)
                    embers.append({
                        "x": gx + rng.uniform(4, BLK_W - 4),
                        "y": float(gy),
                        "vx": rng.uniform(-22, 22),
                        "vy": rng.uniform(-95, -45),
                        "life": 0.65,
                        "max_life": 0.65,
                        "kind": "gold",
                    })

            # Step shards
            alive_sh = []
            for sh in shards:
                sh["vy"] += 1550.0 * dt_sub
                sh["x"] += sh["vx"] * dt_sub
                sh["y"] += sh["vy"] * dt_sub
                sh["ang"] += sh["vang"] * dt_sub
                sh["life"] -= dt_sub
                if sh["life"] > 0 and ARENA_T < sh["y"] < ARENA_B:
                    alive_sh.append(sh)
            shards = alive_sh

            # Step embers
            alive_em = []
            for em in embers:
                em["x"] += em["vx"] * dt_sub
                em["y"] += em["vy"] * dt_sub
                em["life"] -= dt_sub
                if em["life"] > 0:
                    alive_em.append(em)
            embers = alive_em

        if fi >= 0:
            t_now = fi * dt_frame
            sx_sh, sy_sh = 0, 0
            age_sh = t_now - tr["t_half_shatter"]
            if 0.0 <= age_sh < 0.28:
                amp = 6.0 * (1.0 - age_sh / 0.28) ** 1.5
                sx_sh = int(round(math.sin(t_now * 80.0) * amp))
                sy_sh = int(round(math.cos(t_now * 64.0) * amp))
            frame_shake.append((sx_sh, sy_sh))
            frame_attached_mask.append(state == 0)

            falls = []
            for idx in np.flatnonzero(state == 1):
                kind = 0 if idx < IDX_WORK_START else (1 if idx < IDX_CHORES_START else 2)
                falls.append((float(bx_pos[idx]), float(by_pos[idx]), float(bvx[idx]), float(bvy[idx]), kind))
            frame_falling.append(falls)

            vorts = []
            for idx in np.flatnonzero(state == 2):
                u = clamp((t_now - sp_t0[idx]) / sp_dur[idx])
                # Compute trailing point slightly earlier along path for crisp comet tail
                u_prev = max(0.0, u - 0.14)
                eu_p = u_prev * u_prev * (3.0 - 2.0 * u_prev)
                sx, sy = sp_start_x[idx], sp_start_y[idx]
                ctrl_x = clamp(sx + sp_dir[idx] * (92.0 + 48.0 * (1.0 - u_prev)), ARENA_L + 34.0, ARENA_R - 34.0)
                ctrl_y = 0.5 * (sy + PHONE_CY) - 24.0
                om = 1.0 - eu_p
                px = om * om * sx + 2.0 * om * eu_p * ctrl_x + eu_p * eu_p * PHONE_CX
                py = om * om * sy + 2.0 * om * eu_p * ctrl_y + eu_p * eu_p * PHONE_CY
                swirl_p = math.sin(u_prev * math.pi * 2.0) * (1.0 - u_prev) * 20.0 * sp_dir[idx]
                vorts.append((float(bx_pos[idx]), float(by_pos[idx]), float(px + swirl_p), float(py), float(u), int(idx)))
            frame_vortex.append(vorts)

            frame_shards.append([(sh["x"], sh["y"], sh["ang"], sh["sz"], sh["col"], clamp(sh["life"] / sh["max_life"])) for sh in shards])
            frame_embers.append([(em["x"], em["y"], clamp(em["life"] / em["max_life"]), em["kind"]) for em in embers])

            det_total = int(np.count_nonzero(state != 0))
            rem_att = int(np.count_nonzero(state == 0))
            frame_counts.append((det_total, phone_ingested, rem_att))

    return (
        frame_attached_mask,
        frame_falling,
        frame_vortex,
        frame_shards,
        frame_embers,
        frame_shake,
        frame_counts,
        drop_sfx_times,
        vortex_sfx_times,
    )


# ---------------------------------------------------------------------------
# Studio 48 kHz Stereo Audio Mix (0.75s Anti-Pumping Ducking + Micro-SFX)
# ---------------------------------------------------------------------------
def synthesize_music_and_sfx(
    voice: np.ndarray,
    tr: dict,
    drop_sfx_times: list[tuple[float, float]],
    vortex_sfx_times: list[tuple[float, float, int]],
) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # 112 BPM subtle dark pulse in D minor, intensifies slightly once Phone Vortex opens
    freqs = np.select(
        [(t % 8.0) < 2.0, (t % 8.0) < 4.0, (t % 8.0) < 6.0],
        [73.42, 65.41, 82.41],
        default=55.00,
    )
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.34 * np.sin(phase) + 0.11 * np.sin(2.0 * phase)
    beat_hz = 112.0 / 60.0
    pulse_env = 0.54 + 0.46 * (0.5 + 0.5 * np.sin(2.0 * math.pi * beat_hz * t))
    pad_l = 0.10 * np.sin(2.0 * math.pi * 293.66 * t + 0.30 * np.sin(2.0 * math.pi * 0.25 * t))
    pad_r = 0.10 * np.sin(2.0 * math.pi * 440.00 * t - 0.30 * np.sin(2.0 * math.pi * 0.25 * t))

    # Subtle sub-harmonic tension boost during phone vortex
    vortex_boost = np.where(t >= tr["t_phone_in"], 1.15, 0.92).astype(np.float32)
    music = np.vstack([
        (bass * pulse_env * vortex_boost + pad_l).astype(np.float32),
        (bass * pulse_env * vortex_boost + pad_r).astype(np.float32),
    ])

    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, kernel, mode="same")
    duck = np.where(smooth_v > 0.012, 0.082, 0.185).astype(np.float32)
    music *= np.convolve(duck, kernel, mode="same")

    sfx = np.zeros_like(voice)

    def add_tone(ts: float, f: float, amp: float, pan: float, dur: float = 0.08, decay: float = 42.0):
        i0 = int(ts * SAMPLE_RATE)
        ln = int(dur * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.35 * amp * np.sin(2.0 * math.pi * (2.0 * f) * lt)) * np.exp(-lt * decay)
        sfx[0, i0 : i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (w * pan).astype(np.float32)

    def add_shatter(ts: float):
        i0 = int(ts * SAMPLE_RATE)
        dur = 0.30
        ln = int(dur * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 98.0 * ((34.0 / 98.0) ** (lt / dur))
        sub = 0.24 * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 12.0)
        rng = np.random.RandomState(7712)
        noise = rng.normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(noise, prepend=noise[0])
        glass = (
            0.095 * hp
            + 0.065 * np.sin(2.0 * math.pi * 2240.0 * lt)
            + 0.055 * np.sin(2.0 * math.pi * 3080.0 * lt)
            + 0.045 * np.sin(2.0 * math.pi * 3890.0 * lt)
        ) * np.exp(-lt * 14.0)
        w = (sub + glass).astype(np.float32)
        sfx[0, i0 : i0 + ln] += w
        sfx[1, i0 : i0 + ln] += w

    # Throttled micro-clicks for mandatory block peel-off
    last_dr = -1.0
    for ts, pan in drop_sfx_times:
        if ts - last_dr < 0.060:
            continue
        last_dr = ts
        add_tone(ts, 210.0 + pan * 90.0, 0.022, pan, dur=0.045, decay=68.0)

    # Rising digital vacuum plinks when smartphone captures blocks
    last_vx = -1.0
    for ts, pan, idx in vortex_sfx_times:
        if ts - last_vx < 0.050:
            continue
        last_vx = ts
        progress = clamp((idx - IDX_FREE_START) / 198.0)
        add_tone(ts, 420.0 + progress * 360.0, 0.032, pan, dur=0.065, decay=44.0)

    # Phone activation sweep
    add_tone(tr["t_phone_in"], 146.83, 0.065, 0.50, dur=0.22, decay=14.0)
    add_tone(tr["t_phone_in"] + 0.05, 220.00, 0.055, 0.50, dur=0.24, decay=12.0)

    # 50% FREE LIFE glass shatter
    add_shatter(tr["t_half_shatter"])

    fade_out_n = min(int(0.32 * SAMPLE_RATE), n)
    music[:, -fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)

    return np.tanh((voice * 1.12 + music + sfx) * 0.94).astype(np.float32)


# ---------------------------------------------------------------------------
# Frame Renderer (Smartphone Vortex, Gate Shatter, KPIs, Safe-Zone Captions)
# ---------------------------------------------------------------------------
def active_beat_index(t: float, bw: list[tuple[float, float]]) -> int:
    for idx in range(len(bw) - 1, -1, -1):
        th = 0.0 if idx == 0 else bw[idx][0] - 0.14
        if t >= th:
            return idx
    return 0


def draw_kpi_and_milestone(draw: ImageDraw.ImageDraw, t: float, tr: dict, det_total: int, phone_ingested: int, rem_att: int):
    # Remaining years derived smoothly from attached + spiraling blocks (exact 80.0 -> 11.8)
    rem_yrs = (rem_att / 12.0)
    b_idx = active_beat_index(t, tr["bw"])

    if t < tr["t_work_start"]:
        drain_txt = "SLEEP: -26.7 YRS"
        drain_col = SLATE_CAP
        mile_txt = "1/3 OF YOUR LIFE VANISHES IN SLEEP"
        mile_col = SLATE_CAP
    elif t < tr["t_chores_start"]:
        drain_txt = "WORK & SCHOOL: -12.0 YRS"
        drain_col = WORK_CAP
        mile_txt = "WORK & SCHOOL WIPE OUT 12 MORE YEARS"
        mile_col = WORK_CAP
    elif t < tr["t_free_reveal"]:
        drain_txt = "CHORES & MEALS: -13.0 YRS"
        drain_col = CHORE_CAP
        mile_txt = "CHORES & ERRANDS TAKE 13 MORE YEARS"
        mile_col = CHORE_CAP
    elif t < tr["t_phone4_start"]:
        drain_txt = "TRUE FREE TIME: 28.3 YRS"
        drain_col = GOLD_HI
        mile_txt = "ONLY 28.3 YEARS OUT OF 80 ARE TRULY FREE"
        mile_col = GOLD_HI
    elif t < tr["t_heavy_start"]:
        yrs_p = min(11.0, phone_ingested / 12.0)
        drain_txt = f"4H/DAY PHONE: -{yrs_p:.1f} YRS"
        drain_col = CRIMSON_HI
        mile_txt = "4 HRS/DAY ON PHONE STEALS 11.0 FREE YEARS"
        mile_col = CRIMSON_HI
    elif t < tr["t_phone6_end"]:
        yrs_p = min(16.5, phone_ingested / 12.0)
        drain_txt = f"6H/DAY PHONE: -{yrs_p:.1f} YRS"
        drain_col = CRIMSON_HI
        mile_txt = "6 HRS/DAY SHATTERS HALF YOUR FREE LIFE"
        mile_col = CRIMSON_HI
    elif t < tr["t_finale"]:
        drain_txt = "6H/DAY PHONE: -16.5 YRS"
        drain_col = CRIMSON_HI
        mile_txt = "UNDER 12 FREE YEARS LEFT OUT OF 80"
        mile_col = GOLD_HI
    else:
        drain_txt = "6H/DAY PHONE: -16.5 YRS"
        drain_col = CRIMSON_HI
        mile_txt = "ONLY 11.8 FREE YEARS LEFT — OUT OF 80"
        mile_col = GOLD_HI if t < tr["t_send"] else CYAN_CONN

    rem_col = CRIMSON_HI if t >= tr["t_phone4_start"] + 0.5 else (GOLD_HI if t >= tr["t_free_reveal"] else TEXT_WHITE)
    rem_label = "FREE LIFE LEFT" if t >= tr["t_free_reveal"] else "REMAINING LIFE"

    # Left KPI pill (x = 46..498, y = 122..198)
    draw_rrect(draw, (46, 122, 498, 198), r=14, fill=(13, 20, 38), outline=rem_col, width=2)
    draw.text((64, 132), rem_label, font=get_font(FONT_MONO, 14), fill=TEXT_SOFT, anchor="la")
    draw.text((272, 168), f"{rem_yrs:.1f} YRS", font=get_font(FONT_MONO, 36), fill=rem_col, anchor="mm")

    # Right KPI pill (x = 512..972, y = 122..198)
    draw_rrect(draw, (512, 122, 972, 198), r=14, fill=(13, 20, 38), outline=drain_col, width=2)
    draw.text((530, 132), "ACTIVE DRAIN", font=get_font(FONT_MONO, 14), fill=TEXT_SOFT, anchor="la")
    f_dr = fit_font(draw, drain_txt, FONT_BOLD, 424, 28, min_size=18)
    draw.text((742, 168), drain_txt, font=f_dr, fill=drain_col, anchor="mm")

    # Milestone banner (x = 46..972, y = 212..264)
    draw_rrect(draw, (46, 212, 972, 264), r=12, fill=(15, 23, 44), outline=mile_col, width=2)
    f_mile = fit_font(draw, mile_txt, FONT_BOLD, 886, 23, min_size=16)
    draw.text((509, 238), mile_txt, font=f_mile, fill=mile_col, anchor="mm")


def draw_smartphone_vortex(
    draw: ImageDraw.ImageDraw,
    t: float,
    tr: dict,
    phone_ingested: int,
    sx_sh: int,
    sy_sh: int,
):
    if t < tr["t_phone_in"] - 0.05:
        return
    u_in = ease_out_cubic((t - (tr["t_phone_in"] - 0.05)) / 0.38)
    scale = 0.25 + 0.75 * u_in
    pw = int(round(PHONE_W * scale))
    ph = int(round(PHONE_H * scale))
    cx = PHONE_CX + sx_sh
    cy = PHONE_CY + sy_sh
    x0, y0, x1, y1 = cx - pw // 2, cy - ph // 2, cx + pw // 2, cy + ph // 2

    # Expanding crimson vortex radar rings behind phone
    for ri in range(3):
        rp = ((t - tr["t_phone_in"]) * 1.45 + ri * 0.33) % 1.0
        rx_r = int(pw * 0.55 + 95 * rp)
        ry_r = int(ph * 0.52 + 54 * rp)
        rc = blend(CRIMSON_HI, (12, 16, 30), rp * 0.88)
        draw.ellipse((cx - rx_r, cy - ry_r, cx + rx_r, cy + ry_r), outline=rc, width=2)

    # Outer titanium phone chassis
    draw_rrect(draw, (x0 - 4, y0 - 4, x1 + 4, y1 + 4), r=int(26 * scale), fill=(26, 32, 48), outline=CRIMSON_HI, width=2)
    draw_rrect(draw, (x0, y0, x1, y1), r=int(22 * scale), fill=(12, 16, 28), outline=(92, 108, 146), width=2)

    if scale < 0.72:
        return

    # Inner OLED screen
    sx0, sy0, sx1, sy1 = x0 + 11, y0 + 14, x1 - 11, y1 - 16
    draw_rrect(draw, (sx0, sy0, sx1, sy1), r=14, fill=(18, 10, 18), outline=(66, 26, 42), width=1)

    # Dynamic Island / top speaker notch
    draw_rrect(draw, (cx - 26, sy0 + 6, cx + 26, sy0 + 16), r=5, fill=(6, 8, 14))

    # Live crimson drain fill rising inside OLED screen
    fill_frac = clamp(phone_ingested / (BLK_PHONE_4H + BLK_PHONE_6H))
    scr_h = (sy1 - 4) - (sy0 + 26)
    if fill_frac > 0.01:
        fy_top = int(round((sy1 - 4) - scr_h * fill_frac))
        draw_rrect(draw, (sx0 + 4, fy_top, sx1 - 4, sy1 - 4), r=10, fill=(78, 16, 32), outline=CRIMSON_HI, width=1)

    yrs_stolen = phone_ingested / 12.0
    hrs_lbl = "6H / DAY" if t >= tr["t_heavy_start"] else "4H / DAY"
    draw.text((cx, sy0 + 54), hrs_lbl, font=get_font(FONT_MONO, 19), fill=TEXT_SOFT, anchor="mm")
    draw.text((cx, sy0 + 102), f"-{yrs_stolen:.1f}", font=get_font(FONT_MONO, 48), fill=CRIMSON_CAP, anchor="mm")
    draw.text((cx, sy0 + 140), "YEARS STOLEN", font=get_font(FONT_BOLD, 17), fill=CRIMSON_HI, anchor="mm")

    pct_free = (phone_ingested / FREE_TOTAL_BLOCKS) * 100.0
    draw_rrect(draw, (sx0 + 14, sy0 + 172, sx1 - 14, sy0 + 210), r=8, fill=(44, 12, 24), outline=CRIMSON_HI, width=1)
    draw.text((cx, sy0 + 191), f"{pct_free:.0f}% OF FREE", font=get_font(FONT_BOLD, 17), fill=TEXT_WHITE, anchor="mm")

    # Pulsing red notification dot on top-right corner of phone
    pulse_dot = 0.5 + 0.5 * math.sin(t * 9.0)
    dot_r = int(12 + 3 * pulse_dot)
    draw.ellipse((x1 - 12 - dot_r, y0 + 10 - dot_r, x1 - 12 + dot_r, y0 + 10 + dot_r), fill=CRIMSON_HI, outline=TEXT_WHITE, width=2)
    draw.text((x1 - 12, y0 + 10), "!", font=get_font(FONT_BOLD, 17), fill=TEXT_WHITE, anchor="mm")


def draw_subtitle_pill(draw: ImageDraw.ImageDraw, t: float, text: str, word_timings: list[dict]):
    """Burned-in centered caption pill at y = 1558..1674 (max width 890px, 1-2 wrapped lines)."""
    box_x0, box_y0, box_x1, box_y1 = 64, 1558, 954, 1674
    draw_rrect(draw, (box_x0, box_y0, box_x1, box_y1), r=18, fill=(14, 21, 40), outline=(56, 78, 124), width=2)

    gold_kw = {"eighty-year", "eighty", "twenty-eight", "free", "yours", "twelve", "real", "screen", "time"}
    red_kw = {"vanishes", "wipe", "steals", "phone", "eleven", "sixteen", "half", "shatters", "gone", "worse"}
    cyan_kw = {"sleep", "work", "school", "chores", "drop", "hours", "send", "someone"}

    tokens = text.split()
    f_sub = get_font(FONT_BOLD, 30)
    max_line_w = (box_x1 - box_x0) - 56  # 834px inner text budget
    sp_w = draw.textbbox((0, 0), " ", font=f_sub)[2]

    # Split into 1 or 2 balanced lines
    lines: list[list[tuple[int, str]]] = [[]]
    cur_w = 0
    for idx, tok in enumerate(tokens):
        tw = draw.textbbox((0, 0), tok, font=f_sub)[2]
        add_w = tw if not lines[-1] else (sp_w + tw)
        if lines[-1] and cur_w + add_w > max_line_w and len(lines) < 2:
            lines.append([(idx, tok)])
            cur_w = tw
        else:
            lines[-1].append((idx, tok))
            cur_w += add_w

    # Shrink font slightly if 2 lines still exceed max_line_w
    def line_width(line_items):
        if not line_items:
            return 0
        ws = [draw.textbbox((0, 0), tok, font=f_sub)[2] for _, tok in line_items]
        return sum(ws) + sp_w * (len(line_items) - 1)

    while any(line_width(ln) > max_line_w for ln in lines) and f_sub.size > 21:
        f_sub = get_font(FONT_BOLD, f_sub.size - 1)
        sp_w = draw.textbbox((0, 0), " ", font=f_sub)[2]

    line_h = f_sub.size + 10
    total_h = len(lines) * line_h - 10
    y_start = (box_y0 + box_y1) // 2 - total_h // 2

    for li, ln in enumerate(lines):
        lw = line_width(ln)
        cx = (box_x0 + box_x1 - lw) // 2
        cy = y_start + li * line_h
        for idx, tok in ln:
            clean_w = tok.lower().replace("’", "'").strip(".,:—?!")
            if clean_w in red_kw:
                col = CRIMSON_HI
            elif clean_w in cyan_kw:
                col = CYAN_CONN
            elif clean_w in gold_kw:
                col = GOLD_HI
            else:
                col = TEXT_WHITE
            draw.text((cx, cy), tok, font=f_sub, fill=col)
            tw = draw.textbbox((0, 0), tok, font=f_sub)[2]
            if idx < len(word_timings):
                wt = word_timings[idx]
                if wt["t0"] <= t <= wt["t1"] + 0.04:
                    draw.line((cx, cy + f_sub.size + 3, cx + tw, cy + f_sub.size + 3), fill=GOLD_HI if col == TEXT_WHITE else col, width=3)
            cx += tw + sp_w


def render_frame(
    t: float,
    tr: dict,
    attached_mask: np.ndarray,
    falling_now: list[tuple[float, float, float, float, int]],
    vortex_now: list[tuple[float, float, float, float, float, int]],
    shards_now: list[tuple],
    embers_now: list[tuple],
    shake_xy: tuple[int, int],
    counts_now: tuple[int, int, int],
    active_sub: str,
    sub_words: list[dict],
) -> np.ndarray:
    img = STATIC_BG.copy()
    det_total, phone_ingested, rem_att = counts_now
    sx_sh, sy_sh = shake_xy

    # 1. Paste attached blocks quickly at C-level Pillow speed
    shimmer_row = int((t * 14.0) % N_ROWS)
    attached_ids = np.flatnonzero(attached_mask)
    for idx in attached_ids:
        bx, by = grid_xy(int(idx))
        r = int(idx // N_COLS)
        if idx >= IDX_FREE_START and r == shimmer_row and t >= tr["t_free_reveal"]:
            img.paste(SPRITE_GOLD_SHIMMER, (bx + sx_sh, by + sy_sh))
        else:
            img.paste(SPRITE_GOLD, (bx + sx_sh, by + sy_sh))

    draw = ImageDraw.Draw(img)

    # 2. Header KPIs & Milestone Banner
    draw_kpi_and_milestone(draw, t, tr, det_total, phone_ingested, rem_att)

    # 3. 50% FREE LIFE Laser Gate (between row 31 & 32 -> gy_half = 1254)
    gy_half = GRID_Y0 + (IDX_HALF_FREE // N_COLS) * CELL_DY - 2 + sy_sh
    if tr["t_free_reveal"] + 0.25 <= t:
        shattered = t >= tr["t_half_shatter"]
        if not shattered:
            draw.line((GRID_X0 - 4, gy_half, GRID_X0 + N_COLS * CELL_DX - 2, gy_half), fill=CYAN_CONN, width=3)
            # Sweeping pulse dot along gate
            px_g = GRID_X0 + ((t * 420.0) % (N_COLS * CELL_DX - 10))
            draw.line((max(GRID_X0, int(px_g - 35)), gy_half, min(GRID_X0 + N_COLS * CELL_DX - 6, int(px_g + 35)), gy_half), fill=CYAN_CAP, width=5)
        else:
            draw_dashed_h(draw, GRID_X0 - 4, GRID_X0 + N_COLS * CELL_DX - 2, gy_half, col=CYAN_LO, width=2)

        # Gate pill strictly ABOVE gate line (never crossed by dashes!)
        pill_txt = "50% FREE LIFE"
        f_gate = get_font(FONT_BOLD, 23)
        tw_g = draw.textbbox((0, 0), pill_txt, font=f_gate)[2]
        pw_g = tw_g + 22
        gx_c = 212 + sx_sh
        draw_rrect(draw, (gx_c - pw_g // 2, gy_half - 38, gx_c + pw_g // 2, gy_half - 6), r=8, fill=(8, 22, 38), outline=CYAN_CONN if not shattered else CYAN_LO, width=2)
        draw.text((gx_c, gy_half - 22), pill_txt, font=f_gate, fill=CYAN_CAP if not shattered else CYAN_CONN, anchor="mm")

    # Expanding shockwave ring on 50% shatter
    age_sh = t - tr["t_half_shatter"]
    if 0.0 <= age_sh <= 0.50:
        u_sw = age_sh / 0.50
        rad = int(16 + 240 * ease_out_cubic(u_sw))
        rc = blend(CYAN_CAP, BG_TOP, u_sw * 0.88)
        draw.ellipse((PHONE_CX - rad, gy_half - rad, PHONE_CX + rad, gy_half + rad), outline=rc, width=max(1, int(4 * (1.0 - u_sw))))

    # 4. Spiraling Phone-Stolen Blocks (rendered cleanly into phone bezel behind OLED readout)
    for cx_f, cy_f, px_f, py_f, u, _idx in vortex_now:
        sc = max(0.38, 1.0 - 0.55 * u)
        hw = max(5, int(round(BLK_W * 0.5 * sc)))
        hh = max(4, int(round(BLK_H * 0.5 * sc)))
        col_fill = blend(GOLD_HI, CRIMSON_HI, clamp(u * 1.4))
        col_rim = blend(GOLD_CAP, CRIMSON_CAP, clamp(u * 1.4))
        draw.line((int(px_f + sx_sh), int(py_f + sy_sh), int(cx_f + sx_sh), int(cy_f + sy_sh)), fill=CRIMSON_LO, width=max(2, int(9 * sc)))
        draw.line((int(0.5 * (px_f + cx_f) + sx_sh), int(0.5 * (py_f + cy_f) + sy_sh), int(cx_f + sx_sh), int(cy_f + sy_sh)), fill=col_rim, width=max(1, int(4 * sc)))
        draw_rrect(draw, (int(cx_f + sx_sh) - hw, int(cy_f + sy_sh) - hh, int(cx_f + sx_sh) + hw, int(cy_f + sy_sh) + hh), r=3, fill=col_fill, outline=col_rim, width=1)

    # 5. Smartphone Vortex in cleared upper cavity
    draw_smartphone_vortex(draw, t, tr, phone_ingested, sx_sh, sy_sh)

    # 5b. Compact 3-chip Mandatory Deductions Strip above Phone (x = 112..922, y = 320..356)
    if t >= tr["t_free_reveal"]:
        chips = [
            (112, 374, "SLEEP: -26.7Y", SLATE_HI, SLATE_CAP),
            (386, 648, "WORK: -12.0Y", WORK_HI, WORK_CAP),
            (660, 922, "CHORES: -13.0Y", CHORE_HI, CHORE_CAP),
        ]
        f_ch = get_font(FONT_MONO, 15)
        for cx0, cx1, clbl, chi, ccap in chips:
            draw_rrect(draw, (cx0, 320, cx1, 356), r=8, fill=(14, 20, 36), outline=chi, width=2)
            draw.text(((cx0 + cx1) // 2, 338), clbl, font=f_ch, fill=ccap, anchor="mm")

    # 6. Summary Comparison Cards in cleared mid-cavity (below phone y=399..725, above CTA/island)
    if t >= tr["t_phone4_end"] - 0.15:
        draw_rrect(draw, (112, 758, 496, 846), r=14, fill=(24, 14, 24), outline=CRIMSON_HI, width=2)
        draw.text((304, 780), "4 HRS / DAY PHONE", font=get_font(FONT_BOLD, 18), fill=TEXT_SOFT, anchor="mm")
        draw.text((304, 816), "-11.0 YRS STOLEN", font=fit_font(draw, "-11.0 YRS STOLEN", FONT_MONO, 350, 26, min_size=18), fill=CRIMSON_CAP, anchor="mm")

    if t >= tr["t_heavy_start"] + 0.35:
        yrs_6h = min(16.5, phone_ingested / 12.0)
        pct_6h = min(58, int(round((phone_ingested / FREE_TOTAL_BLOCKS) * 100.0)))
        c6_txt = "-16.5 YRS (58% FREE)" if t >= tr["t_phone6_end"] - 0.05 else f"-{yrs_6h:.1f} YRS ({pct_6h}% FREE)"
        draw_rrect(draw, (538, 758, 922, 846), r=14, fill=(38, 12, 22), outline=CRIMSON_HI, width=3)
        draw.text((730, 780), "6 HRS / DAY PHONE", font=get_font(FONT_BOLD, 18), fill=CRIMSON_CAP, anchor="mm")
        draw.text((730, 816), c6_txt, font=fit_font(draw, c6_txt, FONT_MONO, 350, 24, min_size=16), fill=GOLD_HI, anchor="mm")

    # 7. Island Hero Badges (anchored above surviving golden blocks!)
    if tr["t_free_reveal"] <= t < tr["t_phone4_start"] + 0.3:
        top_y_free = GRID_Y0 + (IDX_FREE_START // N_COLS) * CELL_DY
        draw_rrect(draw, (326, top_y_free - 54, 728, top_y_free - 10), r=12, fill=(28, 22, 10), outline=GOLD_HI, width=2)
        draw.text((527, top_y_free - 32), "28.3 YRS TRUE FREE LIFE", font=get_font(FONT_BOLD, 24), fill=GOLD_HI, anchor="mm")

    if t >= tr["t_yours_badge"]:
        # Surviving 142 blocks start at row 34 -> y = 1314
        top_y_surv = GRID_Y0 + (IDX_PHONE6_END // N_COLS) * CELL_DY
        draw_rrect(draw, (316, top_y_surv - 54, 738, top_y_surv - 10), r=12, fill=(28, 22, 10), outline=GOLD_HI, width=3)
        draw.text((527, top_y_surv - 32), "ONLY 11.8 YRS LEFT YOURS", font=get_font(FONT_BOLD, 23), fill=GOLD_CAP, anchor="mm")

    if t >= tr["t_finale"]:
        # Interactive CTA pill inside cleared space above surviving badge
        cta_txt = "SEND THIS TO SOMEONE WORSE" if t >= tr["t_send"] else "CHECK YOUR SCREEN TIME"
        cta_col = CYAN_CONN if t >= tr["t_send"] else GOLD_HI
        draw_rrect(draw, (148, 876, 906, 932), r=14, fill=(12, 22, 42), outline=cta_col, width=2)
        draw.text((527, 904), cta_txt, font=fit_font(draw, cta_txt, FONT_BOLD, 720, 23, min_size=16), fill=cta_col, anchor="mm")

    # 8. Flying Mandatory Blocks (downward tumble + color-coded wake trail)
    for cx_f, cy_f, _vx, vy_f, kind in falling_now:
        x0 = int(round(cx_f - BLK_W * 0.5)) + sx_sh
        y0 = int(round(cy_f - BLK_H * 0.5)) + sy_sh
        if ARENA_T - 20 <= y0 <= ARENA_B + 10:
            wake_h = int(clamp(vy_f * 0.025, 6.0, 32.0))
            if kind == 0:
                wake_col, sp = SLATE_LO, SPRITE_SLEEP
            elif kind == 1:
                wake_col, sp = WORK_LO, SPRITE_WORK
            else:
                wake_col, sp = CHORE_LO, SPRITE_CHORES
            draw.rectangle((x0 + 6, y0 - wake_h, x0 + BLK_W - 6, y0), fill=wake_col)
            img.paste(sp, (x0, y0))

    # 9. Spinning 240 Hz Glass Shards
    for shx, shy, ang, sz, scol, alpha in shards_now:
        pts = []
        for kv in range(3):
            va = ang + kv * 2.15 + (0.2 if kv == 1 else 0.0)
            rr = sz * (1.0 if kv == 0 else 0.68)
            pts.append((shx + sx_sh + rr * math.cos(va), shy + sy_sh + rr * math.sin(va)))
        draw.polygon(pts, fill=blend((14, 20, 38), scol, alpha), outline=TEXT_WHITE if alpha > 0.45 else None)

    # 10. Sparks & Golden Embers
    for emx, emy, ea, ekind in embers_now:
        r = max(2, int(4.5 * ea))
        ecol = blend(GOLD_LO, GOLD_CAP, ea) if ekind == "gold" else blend(CRIMSON_LO, CRIMSON_CAP, ea)
        draw.ellipse((int(emx + sx_sh) - r, int(emy + sy_sh) - r, int(emx + sx_sh) + r, int(emy + sy_sh) + r), fill=ecol)

    # 11. Burned-In Frame-0 Muted Captions
    draw_subtitle_pill(draw, t, active_sub or NARRATION_BEATS[0], sub_words)

    return np.asarray(img, dtype=np.uint8)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default="", help="'auto' or comma-separated timestamps to save QA PNGs only")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    np.random.seed(42)

    print("[exp15-v2] Synthesizing +0% AndrewNeural voiceover + WordBoundary sync...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp15-v2] Duration {total_dur:.2f}s ({total_frames} frames) | block checksum = {N_BLOCKS}")
    for bi, ((b_t0, b_t1), _bw) in enumerate(zip(beat_windows, beat_words)):
        bdur = max(0.01, b_t1 - b_t0)
        wc = sum(1 for w in NARRATION_BEATS[bi].split() if any(ch.isalnum() for ch in w))
        print(f"  Beat {bi}: {b_t0:.2f}s..{b_t1:.2f}s ({bdur:.2f}s, {wc} words, {wc / bdur * 60.0:.0f} wpm)")

    tr = build_triggers(beat_windows, beat_words, total_dur)

    print("[exp15-v2] Simulating 240 Hz 960-month physics, smartphone vortex & 50% gate shatter...")
    (
        frame_attached_mask,
        frame_falling,
        frame_vortex,
        frame_shards,
        frame_embers,
        frame_shake,
        frame_counts,
        drop_sfx_times,
        vortex_sfx_times,
    ) = simulate_physics(total_frames, tr)
    print(f"[exp15-v2] Finale hold = {total_dur - tr['t_finale']:.2f}s | vortex captures = {len(vortex_sfx_times)}")

    def sub_at(t: float) -> tuple[str, list[dict]]:
        for s0, s1, txt, wlist in subtitles:
            if s0 <= t <= s1:
                return txt, wlist
        return subtitles[0][2], subtitles[0][3]

    qa_targets = {
        min(total_frames - 1, 2): "kf0_frame0.png",
        min(total_frames - 1, int(round((tr["t_phone4_start"] + 0.80) * FPS))): "kf1_phone_drop.png",
        min(total_frames - 1, int(round((tr["t_half_shatter"] + 0.16) * FPS))): "kf2_half_shatter.png",
        max(0, total_frames - 15): "kf3_finale.png",
    }

    if args.qa:
        if args.qa.strip().lower() == "auto":
            pts = sorted(qa_targets.items())
        else:
            pts = [(min(total_frames - 1, max(0, int(round(float(x) * FPS)))), f"t{float(x):05.2f}.png") for x in args.qa.split(",") if x.strip()]
        for fi, fname in pts:
            ft = fi / FPS
            sub_txt, sub_w = sub_at(ft)
            rgb = render_frame(
                ft, tr,
                frame_attached_mask[fi], frame_falling[fi], frame_vortex[fi],
                frame_shards[fi], frame_embers[fi], frame_shake[fi], frame_counts[fi],
                sub_txt, sub_w,
            )
            out_png = QA_DIR / fname
            Image.fromarray(rgb).save(out_png)
            print(f"  saved QA -> {out_png} (t={ft:.2f}s)")
        return

    print("[exp15] Mixing 48 kHz stereo audio...")
    master_audio = synthesize_music_and_sfx(voice, tr, drop_sfx_times, vortex_sfx_times)

    print(f"[exp15] Encoding 1080x1920 H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
    container = av.open(str(OUT_VIDEO), mode="w")
    v_stream = container.add_stream("libx264", rate=FPS)
    v_stream.width = WIDTH
    v_stream.height = HEIGHT
    v_stream.pix_fmt = "yuv420p"
    v_stream.options = {"crf": "18", "preset": "medium", "profile": "high"}

    a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    a_stream.bit_rate = 192000

    for fi in range(total_frames):
        t = fi / FPS
        sub_txt, sub_w = sub_at(t)
        rgb = render_frame(
            t, tr,
            frame_attached_mask[fi], frame_falling[fi], frame_vortex[fi],
            frame_shards[fi], frame_embers[fi], frame_shake[fi], frame_counts[fi],
            sub_txt, sub_w,
        )
        if fi in qa_targets:
            Image.fromarray(rgb).save(QA_DIR / qa_targets[fi])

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
    print(f"[exp15] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
