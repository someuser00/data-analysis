#!/usr/bin/env python3
"""
EXPERIMENT #25 — "YOU vs 8 BILLION #1: Are You Richer Than You Think?" [ep19, Instagram Track]
1080x1920 @ 30fps | 48 kHz Stereo AAC | HTML5 Canvas 2D + Playwright + PyAV

Verified Primary Data (experiments/data/global_income_percentiles_wb_pip_2026.csv):
  - World Bank Poverty and Inequality Platform (PIP), September 2026 release, 2021 PPP
    (queried live from api.worldbank.org/pip/v1/pip-grp & pip, per person after tax / consumption):
      * Global population (2026 nowcast): 8.28 billion (8,280,214,874)
      * Extreme poverty ($3.00/day = $1,095/yr): 9.79% below (0.81B)
      * Global Median ($9.59/day = $3,500/yr): 49.99% below (4.14B) — half of Earth < $10/day
      * $10,000/yr ($27.40/day): 78.37% below (6.49B) -> Top 22% (21.63%)
      * $20,294/yr ($55.60/day): 90.04% below (7.46B) -> Top 10% (9.96%)
      * $30,660/yr ($84.00/day): 95.01% below (7.87B) -> Top 5% (4.99%)
      * $61,002/yr ($167.13/day): 99.00% below (8.20B) -> Global Top 1% (1.00%, 83M above)
      * Twist (USA 2024 PIP p10 = $26.30/day = $9,600/yr): beats 77.55% of humanity (6.42B — >3 in 4!)

Visual Innovation ("YOU vs 8 BILLION #1" Signature Engine):
  - 414 luminous neon human-orbs (1 orb = 20 million people -> 414 x 20M = 8.28B) pouring with
    bouncy drop physics from Frame 0 into a tapered 7-band Global Wealth Pyramid.
  - Electric-Cyan "YOU" laser elevator climbing live across the pyramid with a real-time
    "RICHER THAN X.XX BILLION" odometer & "TOP XX%" badge.
  - Holographic "EXP: GLOBAL 1% = $1,000,000+?" barrier shattered on "Nope." into $61K/yr
    (only 4 radiant diamond orbs left above you!).
  - US Poorest 10% ($9.6K) twist spotlight slicing across 77.6% of the pyramid.
  - Complete 6-rung saveable "Find Yourself" Global Income Ladder parked cleanly in the final 3s.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import csv
import hashlib
import io
import json
import math
import shutil
from pathlib import Path

import av
import edge_tts
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright

# ---------------------------------------------------------------------------
# Config & Paths
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
SAMPLE_RATE = 48000
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+0%"
CHROME_PATH = (
    shutil.which("google-chrome")
    or shutil.which("chromium")
    or shutil.which("chromium-browser")
    or ("/usr/bin/google-chrome" if Path("/usr/bin/google-chrome").exists() else None)
)

ROOT = Path(__file__).resolve().parent.parent
DATA_CSV = ROOT / "experiments" / "data" / "global_income_percentiles_wb_pip_2026.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_you_vs_8b_income"
TTS_CACHE = OUT_DIR / "cache_you_vs_8b_income_tts"
OUT_VIDEO = OUT_DIR / "exp_you_vs_8b_income_v1.mp4"
LOOP_FADE_S = 0.0  # Hard seamless loop into Frame 0

NARRATION_BEATS = [
    "Think you're not rich? Let's rank you against eight point three billion people.",
    "Half of humanity lives on under ten dollars a day. That's thirty-five hundred a year.",
    "Make ten thousand a year after tax? You already beat six and a half billion people. Top twenty-two percent.",
    "At twenty thousand, you're in the richest ten percent on Earth. At thirty thousand, top five percent.",
    "Think the global one percent means private jets? Nope. Sixty-one thousand a year puts you ahead of eight point two billion people.",
    "Here's the wildest part. Even the poorest ten percent in America still out-earn three out of four people on Earth.",
    "So where do you land? Save this ladder to check yours, and drop your top percent below.",
]
BEAT_GAPS = [0.24, 0.28, 0.28, 0.28, 0.30, 0.28]
LEAD_IN_S = 0.08
TAIL_PAD_S = 0.65

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "ten": ("ten", "10"),
    "thirty-five": ("thirty-five", "thirty", "35", "3500"),
    "twenty-two": ("twenty-two", "twenty", "22"),
    "twenty": ("twenty", "20"),
    "thirty": ("thirty", "30"),
    "five": ("five", "5"),
    "sixty-one": ("sixty-one", "sixty", "61"),
    "three": ("three", "3"),
    "four": ("four", "4"),
}


# ---------------------------------------------------------------------------
# Data Loading & Strict CSV Verification
# ---------------------------------------------------------------------------
def load_income_dataset() -> dict:
    assert DATA_CSV.exists(), f"Missing verified dataset: {DATA_CSV}"
    thresholds: dict[str, dict] = {}
    countries: dict[str, dict] = {}
    summary: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rt = row["record_type"].strip()
            key = row["key"].strip()
            rec = {
                "key": key,
                "label": row["label"].strip(),
                "daily": float(row["daily_ppp_2021"]),
                "annual": float(row["annual_ppp_2021"]),
                "below_pct": float(row["below_pct"]),
                "top_pct": float(row["top_pct"]),
                "below_b": float(row["below_billions"]),
                "above_b": float(row["above_billions"]),
                "note": row["note"].strip(),
            }
            if rt == "threshold":
                thresholds[key] = rec
            elif rt == "country_ref":
                countries[key] = rec
            elif rt == "summary":
                summary[key] = rec

    # Strict assertions against live World Bank PIP 2026 (2021 PPP) pull
    assert abs(summary["world_pop_2026"]["below_b"] - 8.2802) < 0.01
    assert abs(thresholds["p10_extreme"]["below_pct"] - 9.79) < 0.05
    assert abs(thresholds["p50_median"]["annual"] - 3500) < 5
    assert abs(thresholds["p78_10k"]["below_pct"] - 78.37) < 0.05
    assert abs(thresholds["p90_20k"]["below_pct"] - 90.04) < 0.05
    assert abs(thresholds["p95_31k"]["below_pct"] - 95.01) < 0.05
    assert abs(thresholds["p99_61k"]["annual"] - 61002) < 10
    assert abs(thresholds["p99_61k"]["below_pct"] - 99.00) < 0.05
    assert abs(countries["usa_p10"]["below_pct"] - 77.55) < 0.05

    ordered_keys = ["p10_extreme", "p50_median", "p78_10k", "p90_20k", "p95_31k", "p99_61k"]
    return {
        "world_pop_b": summary["world_pop_2026"]["below_b"],
        "rungs": [thresholds[k] for k in ordered_keys],
        "usa_p10": countries["usa_p10"],
        "usa_median": countries["usa_median"],
    }


# ---------------------------------------------------------------------------
# Audio Helpers (edge-tts WordBoundary + Silence Tightening)
# ---------------------------------------------------------------------------
def decode_mp3_mono(mp3_bytes: bytes, target_sr: int = SAMPLE_RATE) -> np.ndarray:
    container = av.open(io.BytesIO(mp3_bytes))
    resampler = av.audio.resampler.AudioResampler(format="flt", layout="mono", rate=target_sr)
    chunks = []
    for frame in container.decode(audio=0):
        for r in resampler.resample(frame):
            chunks.append(r.to_ndarray().reshape(-1))
    for r in resampler.resample(None):
        chunks.append(r.to_ndarray().reshape(-1))
    container.close()
    return np.concatenate(chunks).astype(np.float64) if chunks else np.zeros(0, dtype=np.float64)


async def synth_beat_tts(text: str) -> tuple[bytes, list[dict]]:
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(f"{VOICE}|{VOICE_RATE}|wb3|{text}".encode()).hexdigest()[:16]
    mp3_path = TTS_CACHE / f"{key}.mp3"
    wb_path = TTS_CACHE / f"{key}.words.json"
    if mp3_path.exists() and wb_path.exists():
        return mp3_path.read_bytes(), json.loads(wb_path.read_text(encoding="utf-8"))

    comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE, boundary="WordBoundary")
    audio_buf = bytearray()
    words: list[dict] = []
    async for chunk in comm.stream():
        ctype = chunk.get("type")
        if ctype == "audio":
            audio_buf.extend(chunk["data"])
        elif ctype == "WordBoundary":
            words.append({
                "text": str(chunk.get("text", "")),
                "offset_s": float(chunk.get("offset", 0)) / 10_000_000.0,
                "dur_s": float(chunk.get("duration", 0)) / 10_000_000.0,
            })
    data = bytes(audio_buf)
    mp3_path.write_bytes(data)
    wb_path.write_text(json.dumps(words), encoding="utf-8")
    return data, words


def trim_and_tighten_speech(
    mono: np.ndarray,
    words: list[dict],
    sr: int = SAMPLE_RATE,
    edge_pad_ms: float = 18.0,
    max_pause_s: float = 0.24,
    keep_pause_s: float = 0.16,
) -> tuple[np.ndarray, list[dict]]:
    if mono.size == 0:
        return mono, words
    win = max(1, int(sr * 0.010))
    sq = mono * mono
    rms = np.sqrt(np.convolve(sq, np.ones(win) / win, mode="same"))
    thr = max(0.012, float(np.max(rms)) * 0.032)
    active = np.where(rms > thr)[0]
    if active.size == 0:
        return mono, words

    pad = int(sr * edge_pad_ms / 1000.0)
    a0 = max(0, int(active[0]) - pad)
    a1 = min(mono.size, int(active[-1]) + pad)
    trimmed = mono[a0:a1].copy()
    trim_shift_s = a0 / sr

    sil = rms[a0:a1] < thr * 0.72
    n = trimmed.size
    min_run = int(sr * max_pause_s)
    keep_run = int(sr * keep_pause_s)

    cuts: list[tuple[int, int]] = []
    i = 0
    while i < n:
        if sil[i]:
            j = i
            while j < n and sil[j]:
                j += 1
            if j - i > min_run:
                rm_start = i + keep_run // 2
                rm_end = j - (keep_run - keep_run // 2)
                if rm_end > rm_start:
                    cuts.append((rm_start, rm_end))
            i = j
        else:
            i += 1

    if not cuts:
        out_audio = trimmed
    else:
        pieces = []
        prev = 0
        xf = min(int(sr * 0.012), 576)
        for s0, s1 in cuts:
            pieces.append(trimmed[prev:s0])
            prev = s1
        pieces.append(trimmed[prev:])
        out = pieces[0].copy()
        for nxt in pieces[1:]:
            if out.size >= xf and nxt.size >= xf and xf > 4:
                fade = np.linspace(0.0, 1.0, xf)
                out[-xf:] = out[-xf:] * (1.0 - fade) + nxt[:xf] * fade
                out = np.concatenate([out, nxt[xf:]])
            else:
                out = np.concatenate([out, nxt])
        out_audio = out

    def remap_t(orig_s: float) -> float:
        rel_samp = orig_s * sr - a0
        removed = 0.0
        for s0, s1 in cuts:
            if rel_samp >= s1:
                removed += (s1 - s0)
            elif rel_samp > s0:
                removed += (rel_samp - s0)
        return max(0.0, (rel_samp - removed) / sr)

    new_words = []
    for w in words:
        nt0 = remap_t(w["offset_s"])
        nt1 = max(nt0 + 0.04, remap_t(w["offset_s"] + max(0.04, w["dur_s"])))
        new_words.append({"text": w["text"], "t0": nt0, "t1": nt1})
    return out_audio, new_words


def build_voice_and_subtitles():
    print("[exp25] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...")
    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict]] = []
    for idx, txt in enumerate(NARRATION_BEATS):
        mp3_bytes, wb = asyncio.run(synth_beat_tts(txt))
        mono = decode_mp3_mono(mp3_bytes)
        tight, mapped_w = trim_and_tighten_speech(mono, wb)
        pk = float(np.max(np.abs(tight))) if tight.size else 1.0
        if pk > 1e-6:
            tight = tight * (0.88 / pk)
        clips.append(tight)
        raw_words_per_beat.append(mapped_w)

    beat_windows: list[tuple[float, float]] = []
    cursor = LEAD_IN_S
    for idx, clip in enumerate(clips):
        dur = clip.size / SAMPLE_RATE
        beat_windows.append((cursor, cursor + dur))
        gap = BEAT_GAPS[idx] if idx < len(BEAT_GAPS) else 0.0
        cursor += dur + gap
    total_dur = beat_windows[-1][1] + TAIL_PAD_S
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))
    voice = np.zeros((2, total_samples), dtype=np.float64)

    beat_words: list[list[dict]] = []
    subtitles: list[tuple[float, float, str, list[dict]]] = []

    for (t0, t1), clip, txt, evs in zip(beat_windows, clips, NARRATION_BEATS, raw_words_per_beat):
        s0 = int(round(t0 * SAMPLE_RATE))
        s1 = min(total_samples, s0 + clip.size)
        n = s1 - s0
        voice[0, s0:s1] += clip[:n]
        voice[1, s0:s1] += clip[:n]

        shifted_evs = [
            {"text": w["text"], "t0": t0 + w["t0"], "t1": min(t1, t0 + w["t1"])}
            for w in evs
        ]
        beat_words.append(shifted_evs)

        disp_tokens = txt.split()
        ev_idx = 0
        aligned: list[dict] = []
        for tok in disp_tokens:
            clean = "".join(ch for ch in tok.lower() if ch.isalnum())
            matched = None
            for look in range(ev_idx, min(len(shifted_evs), ev_idx + 4)):
                ec = "".join(ch for ch in shifted_evs[look]["text"].lower() if ch.isalnum())
                if ec == clean or (clean and ec and (clean.startswith(ec) or ec.startswith(clean))):
                    matched = shifted_evs[look]
                    ev_idx = look + 1
                    break
            if matched is None and ev_idx < len(shifted_evs):
                matched = shifted_evs[ev_idx]
                ev_idx += 1
            wt0 = matched["t0"] if matched else t0
            wt1 = matched["t1"] if matched else t1
            aligned.append({"word": tok, "t0": wt0, "t1": wt1})

        # Split into punchy 3-5 word chunks with sentence breaks
        chunks: list[list[dict]] = []
        cur: list[dict] = []
        for item in aligned:
            cur.append(item)
            ends_clause = item["word"][-1] in ".?!,"
            if len(cur) >= 5 or (ends_clause and len(cur) >= 2):
                chunks.append(cur)
                cur = []
        if cur:
            if len(cur) == 1 and chunks and len(chunks[-1]) <= 4:
                chunks[-1].extend(cur)
            else:
                chunks.append(cur)

        for ci, ch in enumerate(chunks):
            ct0 = ch[0]["t0"] if ci > 0 else t0
            ct1 = chunks[ci + 1][0]["t0"] if ci + 1 < len(chunks) else t1
            subtitles.append((
                ct0,
                max(ct0 + 0.18, ct1),
                " ".join(x["word"] for x in ch),
                ch,
            ))

    # Bridge subtitle gaps so bar is NEVER empty from t=0 to total_dur
    bridged: list[dict] = []
    for idx, (st, et, txt, ch) in enumerate(subtitles):
        st = 0.0 if idx == 0 else bridged[-1]["t1"]
        et = subtitles[idx + 1][0] if idx + 1 < len(subtitles) else total_dur
        bridged.append({"t0": round(st, 4), "t1": round(et, 4), "text": txt, "words": ch})

    return voice, beat_windows, beat_words, bridged, total_dur


def word_time(words: list[dict], needles: tuple[str, ...], fallback: float, min_t: float = 0.0) -> float:
    expanded: set[str] = set()
    for n in needles:
        nl = n.lower()
        expanded.add(nl)
        for alias in NUM_ALIASES.get(nl, ()):
            expanded.add(alias.lower())
    for w in words:
        if w["t0"] < min_t:
            continue
        clean = "".join(ch for ch in w["text"].lower() if ch.isalnum() or ch == "-")
        if any(clean == needle or clean.startswith(needle) for needle in expanded):
            return w["t0"]
    return fallback


def build_triggers(beat_windows: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    bw = beat_windows
    _b0, b1, b2, b3, b4, b5, b6 = beat_words

    t_half = word_time(b1, ("half",), bw[1][0])
    t_ten_day = word_time(b1, ("ten",), bw[1][0] + 1.4, min_t=bw[1][0] + 0.4)
    t_3500 = word_time(b1, ("thirty-five", "thirty"), bw[1][1] - 1.1, min_t=t_ten_day + 0.3)

    t_10k = word_time(b2, ("ten",), bw[2][0] + 0.3, min_t=bw[2][0])
    t_65b = word_time(b2, ("six",), bw[2][0] + 2.2, min_t=t_10k + 0.5)
    t_top22 = word_time(b2, ("twenty-two", "twenty"), bw[2][1] - 0.8, min_t=t_65b + 0.3)

    t_20k = word_time(b3, ("twenty",), bw[3][0] + 0.2, min_t=bw[3][0])
    t_top10 = word_time(b3, ("ten",), bw[3][0] + 1.8, min_t=t_20k + 0.5)
    t_30k = word_time(b3, ("thirty",), bw[3][0] + 3.2, min_t=t_top10 + 0.4)
    t_top5 = word_time(b3, ("five",), bw[3][1] - 0.7, min_t=t_30k + 0.3)

    t_gate = bw[4][0]
    t_nope = word_time(b4, ("nope",), bw[4][0] + 2.5, min_t=bw[4][0] + 1.2)
    t_61k = word_time(b4, ("sixty-one", "sixty"), t_nope + 0.45, min_t=t_nope + 0.15)
    t_82b = word_time(b4, ("eight",), bw[4][1] - 1.2, min_t=t_61k + 0.4)

    t_wild = bw[5][0]
    t_us = word_time(b5, ("poorest", "america"), bw[5][0] + 1.3, min_t=bw[5][0] + 0.6)
    t_3in4 = word_time(b5, ("three",), bw[5][1] - 1.5, min_t=t_us + 0.5)

    t_cta = bw[6][0]
    t_save = word_time(b6, ("save",), bw[6][0] + 1.1, min_t=t_cta + 0.4)
    t_drop = word_time(b6, ("drop",), bw[6][1] - 1.5, min_t=t_save + 0.4)

    tr = {
        "t_half": t_half,
        "t_ten_day": t_ten_day,
        "t_3500": t_3500,
        "t_10k": t_10k,
        "t_65b": t_65b,
        "t_top22": t_top22,
        "t_20k": t_20k,
        "t_top10": t_top10,
        "t_30k": t_30k,
        "t_top5": t_top5,
        "t_gate": t_gate,
        "t_nope": t_nope,
        "t_61k": t_61k,
        "t_82b": t_82b,
        "t_wild": t_wild,
        "t_us": t_us,
        "t_3in4": t_3in4,
        "t_cta": t_cta,
        "t_save": t_save,
        "t_drop": t_drop,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp25] Beat windows & WordBoundary events:")
    for idx, ((b0s, b1s), ws) in enumerate(zip(bw, beat_words)):
        wc = sum(1 for w in NARRATION_BEATS[idx].split() if any(ch.isalnum() for ch in w))
        wpm = wc / max(0.2, b1s - b0s) * 60.0
        sample_w = ", ".join(f"{w['text']}@{w['t0']:.2f}" for w in ws[:14])
        print(f"  Beat {idx} [{b0s:.2f}s -> {b1s:.2f}s] ({b1s-b0s:.2f}s, {wpm:.0f} wpm): {sample_w}")
    print("[exp25] Key triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:12s} = {v:.2f}s")
    print(f"[exp25] Final hold after t_drop = {total_dur - t_drop:.2f}s (must be <= 3.50s)")
    assert total_dur - t_drop <= 3.5, "Final hold too long"
    assert t_3500 <= 7.2, "First concrete data drop must land early"
    return tr


# ---------------------------------------------------------------------------
# 414 Luminous Neon Orbs (1 orb = 20 Million People -> 414 x 20M = 8.28B)
# ---------------------------------------------------------------------------
# Pyramid bands (bottom to top), exact population shares from World Bank PIP 2026:
#   Band 0 (<$1.1K / $3/d):    9.79% ->  41 orbs (0.81B)
#   Band 1 ($1.1K - $3.5K):   40.20% -> 166 orbs (3.33B)
#   Band 2 ($3.5K - $10K):    28.38% -> 118 orbs (2.35B)
#   Band 3 ($10K - $20.3K):   11.67% ->  48 orbs (0.97B)
#   Band 4 ($20.3K - $30.7K):  4.97% ->  20 orbs (0.41B)
#   Band 5 ($30.7K - $61K):    3.99% ->  17 orbs (0.33B)
#   Band 6 ($61K+ TOP 1%):     1.00% ->   4 orbs (0.08B)
#   Total = 414 orbs = 8.28B!
PYR_CX = 472.0
BAND_SPECS = [
    {"id": 0, "n": 41,  "yBot": 1416, "yTop": 1324, "wBot": 496, "wTop": 484, "r": 8.6, "col": "#ff3b6b", "hi": "#ff9ab5", "rows": 2},
    {"id": 1, "n": 166, "yBot": 1320, "yTop": 1094, "wBot": 480, "wTop": 416, "r": 8.6, "col": "#4f7cff", "hi": "#a5beff", "rows": 8},
    {"id": 2, "n": 118, "yBot": 1090, "yTop": 906,  "wBot": 408, "wTop": 318, "r": 8.5, "col": "#2ee8d6", "hi": "#a8fff6", "rows": 7},
    {"id": 3, "n": 48,  "yBot": 902,  "yTop": 786,  "wBot": 306, "wTop": 214, "r": 8.4, "col": "#22e584", "hi": "#9effcb", "rows": 4},
    {"id": 4, "n": 20,  "yBot": 782,  "yTop": 704,  "wBot": 202, "wTop": 146, "r": 8.2, "col": "#ffaa2c", "hi": "#ffe0a3", "rows": 3},
    {"id": 5, "n": 17,  "yBot": 700,  "yTop": 626,  "wBot": 138, "wTop": 96,  "r": 8.0, "col": "#ffd63e", "hi": "#fff3b8", "rows": 3},
    {"id": 6, "n": 4,   "yBot": 622,  "yTop": 556,  "wBot": 86,  "wTop": 58,  "r": 9.8, "col": "#fff0a0", "hi": "#ffffff", "rows": 2},
]


def build_orbs(tr: dict) -> list[dict]:
    rng = np.random.RandomState(20261216)
    orbs: list[dict] = []
    global_idx = 0
    for b in BAND_SPECS:
        n = b["n"]
        rows = b["rows"]
        y_bot, y_top = float(b["yBot"]), float(b["yTop"])
        w_bot, w_top = float(b["wBot"]), float(b["wTop"])
        rad = float(b["r"])

        # Distribute orbs across rows proportional to row width
        row_ws = []
        row_ys = []
        for ri in range(rows):
            u = (ri + 0.5) / rows
            y = y_bot - u * (y_bot - y_top)
            w = w_bot + u * (w_top - w_bot)
            row_ys.append(y)
            row_ws.append(w)
        w_sum = sum(row_ws)
        counts = [max(1, int(round(n * rw / w_sum))) for rw in row_ws]
        diff = n - sum(counts)
        ri_fix = 0
        while diff != 0:
            idx_r = ri_fix % rows
            if diff > 0:
                counts[idx_r] += 1
                diff -= 1
            elif counts[idx_r] > 1:
                counts[idx_r] -= 1
                diff += 1
            ri_fix += 1

        placed = 0
        for ri in range(rows):
            cnt = counts[ri]
            y = row_ys[ri]
            usable_w = max(22.0, row_ws[ri] - 2.0 * rad - 14.0)
            for ci in range(cnt):
                frac_x = 0.5 if cnt == 1 else ci / (cnt - 1)
                jx = (rng.rand() - 0.5) * 3.0
                jy = (rng.rand() - 0.5) * 2.4
                x = PYR_CX - usable_w * 0.5 + frac_x * usable_w + jx
                # Frame-0 motion: lower 240 orbs are already settled or mid-bounce at t=0,
                # remaining ~174 orbs cascade cleanly in between t=0.02s and t=3.2s!
                prog = global_idx / 414.0
                if global_idx < 195:
                    land_t = -0.35 - 0.25 * (1.0 - global_idx / 195.0)
                elif global_idx < 235:
                    # Mid-air / landing RIGHT AT FRAME 0 for electric instant motion!
                    land_t = 0.04 + (global_idx - 195) / 40.0 * 0.42
                else:
                    land_t = 0.46 + ((global_idx - 235) / 179.0) * min(3.1, tr["t_3500"] - 0.8) + (rng.rand() - 0.5) * 0.14
                orbs.append({
                    "band": b["id"],
                    "x": round(float(x), 1),
                    "y": round(float(y + jy), 1),
                    "r": rad,
                    "lt": round(float(land_t), 3),
                    "ph": round(float(rng.rand() * math.tau), 3),
                    "sp": round(float(2.2 + rng.rand() * 2.2), 2),
                })
                placed += 1
                global_idx += 1
        assert placed == n
    assert len(orbs) == 414
    return orbs


# ---------------------------------------------------------------------------
# 48 kHz Stereo Audio Mix (Modern Pulse Groove + Ascending Tier Chimes + Shatter)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict, orbs: list[dict]) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # 116 BPM sleek dark-luxe synth groove (warm sub + clean tick + airy chord pad)
    bpm = 116.0
    beat_p = (t * (bpm / 60.0)) % 1.0
    bar_idx = np.floor((t * (bpm / 60.0)) / 4.0).astype(int) % 4
    roots = np.array([55.0, 49.0, 65.41, 61.74])  # A1, G1, C2, B1 (cinematic tension)
    f0 = roots[bar_idx]

    # Soft sub-kick pulse on every beat
    kick_env = np.exp(-beat_p * 11.0)
    kick_phase = 2.0 * math.pi * np.cumsum(f0 * (1.0 + 0.9 * np.exp(-beat_p * 26.0))) / SAMPLE_RATE
    sub = 0.055 * np.sin(kick_phase) * kick_env

    # Subtle crisp 8th-note rhythmic tick
    eighth = (t * (bpm / 30.0)) % 1.0
    tick_env = np.exp(-eighth * 42.0) * (0.5 + 0.5 * (np.floor(t * bpm / 30.0) % 2))
    rng_a = np.random.RandomState(42)
    hiss = rng_a.randn(n)
    hiss_hp = hiss - np.convolve(hiss, np.ones(12) / 12.0, mode="same")
    hat = 0.008 * hiss_hp * tick_env

    # Warm harmonic pad (root + 5th + octave) that swells toward the 1% peak
    swell = 0.65 + 0.35 * np.clip((t - tr["t_10k"]) / max(1.0, tr["t_61k"] - tr["t_10k"]), 0.0, 1.0)
    pad_l = 0.022 * swell * (np.sin(2 * math.pi * f0 * 4.0 * t) + 0.45 * np.sin(2 * math.pi * f0 * 6.0 * t + 0.4))
    pad_r = 0.022 * swell * (np.sin(2 * math.pi * f0 * 4.0 * t + 0.25) + 0.45 * np.sin(2 * math.pi * f0 * 6.0 * t))

    bed = np.vstack([sub + hat + pad_l, sub + hat + pad_r])

    # Wide sidechain ducking under voice
    v_abs = np.abs(voice[0])
    win = int(SAMPLE_RATE * 0.065)
    v_env = np.convolve(v_abs, np.ones(win) / win, mode="same")
    duck = 1.0 - 0.64 * np.clip(v_env * 6.8, 0.0, 1.0)
    mix = bed * duck + voice

    def add_tone(t_hit: float, freq: float, dur: float, amp: float, pan: float = 0.0, shimmer: bool = True):
        s0 = int(round(t_hit * SAMPLE_RATE))
        cnt = int(round(dur * SAMPLE_RATE))
        if s0 >= n or s0 + cnt <= 0:
            return
        a0 = max(0, s0)
        a1 = min(n, s0 + cnt)
        lt = (np.arange(a0, a1) - s0) / SAMPLE_RATE
        env = np.exp(-lt / (dur * 0.28)) * np.minimum(1.0, lt / 0.004)
        sig = np.sin(2 * math.pi * freq * lt)
        if shimmer:
            sig = 0.72 * sig + 0.28 * np.sin(2 * math.pi * freq * 2.0 * lt)
        sig *= amp * env
        mix[0, a0:a1] += sig * (0.5 - 0.35 * pan) * 1.4
        mix[1, a0:a1] += sig * (0.5 + 0.35 * pan) * 1.4

    # Crystalline orb cascade pops during 0.0..3.5s
    for idx, o in enumerate(orbs):
        lt_ = o["lt"]
        if lt_ <= 0.02 or lt_ >= tr["total_dur"] - 0.2 or idx % 3 != 0:
            continue
        pan = (o["x"] - PYR_CX) / 260.0
        freq = 520.0 + o["band"] * 115.0 + (idx % 5) * 28.0
        add_tone(lt_, freq, 0.065, 0.032, pan=pan, shimmer=False)

    # Ascending harmonic power-up chimes on each income tier lock!
    tier_chimes = [
        (tr["t_3500"], 523.25, 0.30, 0.14),  # C5  ($3.5K - Top 50%)
        (tr["t_10k"],  659.25, 0.32, 0.15),  # E5  ($10K - Top 22%)
        (tr["t_20k"],  783.99, 0.35, 0.16),  # G5  ($20K - Top 10%)
        (tr["t_30k"],  987.77, 0.38, 0.17),  # B5  ($31K - Top 5%)
        (tr["t_61k"], 1174.66, 0.55, 0.20),  # D6  ($61K - Top 1%!)
    ]
    for ts, f, d, a in tier_chimes:
        add_tone(ts, f, d, a, pan=0.0, shimmer=True)
        add_tone(ts + 0.045, f * 1.5, d * 0.9, a * 0.55, pan=0.25, shimmer=False)

    # Glass shatter + sub-bass boom on "Nope." ($1M+ expectation gate shatter!)
    s0 = int(round(tr["t_nope"] * SAMPLE_RATE))
    cnt = int(round(0.55 * SAMPLE_RATE))
    if 0 <= s0 < n:
        a1 = min(n, s0 + cnt)
        lt = np.arange(a1 - s0) / SAMPLE_RATE
        rng = np.random.RandomState(2026)
        boom = 0.36 * np.sin(2 * math.pi * (95.0 * np.exp(-lt * 6.5)) * lt) * np.exp(-lt * 5.2)
        shards = 0.22 * rng.randn(lt.size) * np.exp(-lt * 13.0)
        glass_hi = 0.14 * (
            np.sin(2 * math.pi * 2640 * lt) * np.exp(-lt * 15)
            + np.sin(2 * math.pi * 3520 * lt) * np.exp(-lt * 19)
            + np.sin(2 * math.pi * 4400 * lt) * np.exp(-lt * 23)
        )
        mix[0, s0:a1] += boom + shards + glass_hi
        mix[1, s0:a1] += boom + shards * 0.92 + glass_hi * 1.08

    # US Poorest 10% twist sonar ping + CTA chime
    add_tone(tr["t_us"], 440.0, 0.45, 0.16, pan=-0.2, shimmer=True)
    add_tone(tr["t_cta"], 880.0, 0.40, 0.13, pan=0.0, shimmer=True)

    # Soft limiter & normalize
    mix = np.tanh(mix * 0.94) / 0.94
    pk = float(np.max(np.abs(mix)))
    if pk > 0.92:
        mix *= 0.92 / pk
    return mix


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D Renderer (Self-Contained Page)
# ---------------------------------------------------------------------------
def build_html(sim: dict) -> str:
    sim_json = json.dumps(sim, separators=(",", ":"))
    tmpl = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #050711; }
  canvas { display: block; width: 1080px; height: 1920px; }
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
(() => {
  const SIM = __SIM_JSON__;
  const W = 1080, H = 1920;
  const ctx = document.getElementById("c").getContext("2d", { alpha: false });

  const FONT_SANS = '"DejaVu Sans", "Liberation Sans", Arial, sans-serif';
  const FONT_MONO = '"DejaVu Sans Mono", "Liberation Mono", monospace';

  // Safe zone spine: x 44..920 (right 160px clear of IG/YT UI buttons)
  const SPINE = { x: 44, w: 876, cx: 482, r: 920 };
  const CARD  = { x: 44, y: 298, w: 876, h: 190 };
  const ARENA = { x: 44, y: 504, w: 876, h: 948, r: 920 };
  const PYR_CX = 472;

  const COL = {
    bg0: "#050711", bg1: "#0c1126",
    white: "#f8fafc", dim: "#94a3b8",
    cyan: "#38eff0", cyanHi: "#aefcff",
    mint: "#22e584", mintHi: "#9effcb",
    gold: "#ffd63e", goldHi: "#fff3b8",
    amber: "#ffaa2c",
    crim: "#ff3b6b", crimHi: "#ff9bb5",
    indigo: "#4f7cff",
  };

  // 6 verified World Bank PIP 2026 rungs (y = horizontal threshold line on pyramid)
  const RUNGS = [
    { y: 1322, inc: "$1.1K",  rank: "BOTTOM 10%", shortRank: "TOP 90%", belowB: 0.81, topPct: 90.2, annual: 1095,  col: COL.crim,   hi: COL.crimHi,   tHit: 0.0 },
    { y: 1092, inc: "$3.5K",  rank: "TOP 50%",    shortRank: "TOP 50%", belowB: 4.14, topPct: 50.0, annual: 3500,  col: COL.cyan,   hi: COL.cyanHi,   tHit: SIM.tr.t_3500 },
    { y: 904,  inc: "$10K",   rank: "TOP 22%",    shortRank: "TOP 22%", belowB: 6.49, topPct: 21.6, annual: 10000, col: COL.mint,   hi: COL.mintHi,   tHit: SIM.tr.t_10k },
    { y: 784,  inc: "$20.3K", rank: "TOP 10%",    shortRank: "TOP 10%", belowB: 7.46, topPct: 10.0, annual: 20294, col: COL.amber,  hi: "#ffe0a3",    tHit: SIM.tr.t_20k },
    { y: 702,  inc: "$30.7K", rank: "TOP 5%",     shortRank: "TOP 5%",  belowB: 7.87, topPct: 5.0,  annual: 30660, col: COL.gold,   hi: COL.goldHi,   tHit: SIM.tr.t_30k },
    { y: 624,  inc: "$61K+",  rank: "TOP 1%",     shortRank: "TOP 1%",  belowB: 8.20, topPct: 1.0,  annual: 61002, col: "#fff0a0",  hi: "#ffffff",    tHit: SIM.tr.t_61k },
  ];

  // US Poorest 10% ($9,600/yr -> 77.55% below, just under $10K line)
  const US_P10_Y = 918;

  // Deterministic dust bokeh & shatter shards
  const DUST = Array.from({ length: 42 }, (_, i) => ({
    x: ((i * 239 + 53) % 1060) + 10,
    y: ((i * 419 + 89) % 1880) + 20,
    r: 1.2 + (i % 4) * 0.65,
    s: 7 + (i % 5) * 4.5,
    a: 0.08 + (i % 4) * 0.045,
  }));

  const SHARDS = Array.from({ length: 40 }, (_, i) => {
    const ang = (i / 40) * Math.PI * 2 + (i % 3) * 0.14;
    const spd = 210 + (i % 7) * 95;
    return {
      ox: (i / 40 - 0.5) * 440,
      vx: Math.cos(ang) * spd,
      vy: Math.sin(ang) * spd - 210,
      sz: 8 + (i % 5) * 4.2,
      rot: i * 0.9,
      vr: (i % 2 === 0 ? 1 : -1) * (4.5 + (i % 4) * 2.5),
      col: i % 3 === 0 ? COL.gold : (i % 3 === 1 ? COL.cyan : "#ffffff"),
    };
  });

  // Pre-rendered orb sprite cache per band (dim vs lit) for ultra-fast smooth glow!
  const SPRITES = {};
  function makeOrbSprite(r, col, hi, lit) {
    const pad = lit ? 11 : 5;
    const sz = Math.ceil((r + pad) * 2);
    const cv = document.createElement("canvas");
    cv.width = sz; cv.height = sz;
    const g = cv.getContext("2d");
    const c = sz / 2;
    if (lit) {
      const glow = g.createRadialGradient(c, c, r * 0.2, c, c, r + pad);
      glow.addColorStop(0, col + "cc");
      glow.addColorStop(0.55, col + "44");
      glow.addColorStop(1, col + "00");
      g.fillStyle = glow;
      g.beginPath(); g.arc(c, c, r + pad, 0, Math.PI * 2); g.fill();
    }
    const body = g.createRadialGradient(c - r * 0.32, c - r * 0.34, r * 0.1, c, c, r);
    body.addColorStop(0, lit ? hi : col);
    body.addColorStop(0.65, col);
    body.addColorStop(1, "#090d1e");
    g.globalAlpha = lit ? 1.0 : 0.42;
    g.fillStyle = body;
    g.beginPath(); g.arc(c, c, r, 0, Math.PI * 2); g.fill();
    // specular dot
    g.globalAlpha = lit ? 0.85 : 0.25;
    g.fillStyle = "#ffffff";
    g.beginPath(); g.arc(c - r * 0.32, c - r * 0.34, r * 0.26, 0, Math.PI * 2); g.fill();
    return cv;
  }
  for (const b of SIM.bands) {
    SPRITES[b.id + "_lit"] = makeOrbSprite(b.r, b.col, b.hi, true);
    SPRITES[b.id + "_dim"] = makeOrbSprite(b.r, b.col, b.hi, false);
  }

  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, u) => a + (b - a) * u;
  const easeOutCubic = u => 1 - Math.pow(1 - clamp(u), 3);
  const easeInOutCubic = u => {
    const c = clamp(u);
    return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
  };

  function rrectPath(g, x, y, w, h, r) {
    const rr = Math.min(r, w / 2, h / 2);
    g.beginPath();
    g.moveTo(x + rr, y);
    g.arcTo(x + w, y, x + w, y + h, rr);
    g.arcTo(x + w, y + h, x, y + h, rr);
    g.arcTo(x, y + h, x, y, rr);
    g.arcTo(x, y, x + w, y, rr);
    g.closePath();
  }
  function fillStrokeRRect(g, x, y, w, h, r, fill, stroke, lw = 2) {
    rrectPath(g, x, y, w, h, r);
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (stroke && lw > 0) { g.strokeStyle = stroke; g.lineWidth = lw; g.stroke(); }
  }
  function fitTextSize(g, txt, fontFam, maxW, startPx, minPx = 14) {
    let px = startPx;
    while (px > minPx) {
      g.font = `700 ${px}px ${fontFam}`;
      if (g.measureText(txt).width <= maxW) return px;
      px -= 1;
    }
    return minPx;
  }

  // Compute live YOU laser elevator state (y, belowB, topPct, annual)
  function laserState(t) {
    const tr = SIM.tr;
    // Keyframe path: starts moving at t=0 (1355 -> 1092 -> 904 -> 784 -> 702 -> 624 -> 918 -> smooth sweep back for loop)
    const keys = [
      { t: 0.0,         y: 1355, b: 0.55, top: 93.0, inc: 950 },
      { t: tr.t_half,   y: 1210, b: 2.35, top: 71.6, inc: 2100 },
      { t: tr.t_3500,   y: 1092, b: 4.14, top: 50.0, inc: 3500 },
      { t: tr.t_10k - 0.15, y: 1092, b: 4.14, top: 50.0, inc: 3500 },
      { t: tr.t_10k + 0.55, y: 904,  b: 6.49, top: 21.6, inc: 10000 },
      { t: tr.t_20k - 0.12, y: 904,  b: 6.49, top: 21.6, inc: 10000 },
      { t: tr.t_20k + 0.50, y: 784,  b: 7.46, top: 10.0, inc: 20300 },
      { t: tr.t_30k - 0.10, y: 784,  b: 7.46, top: 10.0, inc: 20300 },
      { t: tr.t_30k + 0.45, y: 702,  b: 7.87, top: 5.0,  inc: 30700 },
      { t: tr.t_nope,       y: 688,  b: 7.93, top: 4.2,  inc: 35000 },
      { t: tr.t_61k + 0.35, y: 624,  b: 8.20, top: 1.0,  inc: 61000 },
      { t: tr.t_us - 0.15,  y: 624,  b: 8.20, top: 1.0,  inc: 61000 },
      { t: tr.t_us + 0.55,  y: US_P10_Y, b: 6.42, top: 22.5, inc: 9600 },
      { t: tr.t_cta - 0.10, y: US_P10_Y, b: 6.42, top: 22.5, inc: 9600 },
      { t: tr.t_cta + 1.20, y: 784,  b: 7.46, top: 10.0, inc: 20300 },
      { t: tr.total_dur,    y: 1355, b: 0.55, top: 93.0, inc: 950 },
    ];
    for (let i = 0; i < keys.length - 1; i++) {
      const k0 = keys[i], k1 = keys[i + 1];
      if (t >= k0.t && t <= k1.t) {
        const span = Math.max(0.001, k1.t - k0.t);
        const u = easeInOutCubic((t - k0.t) / span);
        return {
          y: lerp(k0.y, k1.y, u),
          b: lerp(k0.b, k1.b, u),
          top: lerp(k0.top, k1.top, u),
          inc: lerp(k0.inc, k1.inc, u),
        };
      }
    }
    return keys[keys.length - 1];
  }

  function drawBackground(g, t) {
    const grad = g.createLinearGradient(0, 0, 0, H);
    grad.addColorStop(0, COL.bg0);
    grad.addColorStop(0.55, COL.bg1);
    grad.addColorStop(1, "#04060d");
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);

    // Subtle luxury radial glow behind pyramid apex
    const tr = SIM.tr;
    const peakGlow = t >= tr.t_nope ? 0.24 : 0.12;
    const rg = g.createRadialGradient(PYR_CX, 640, 20, PYR_CX, 820, 520);
    rg.addColorStop(0, t >= tr.t_nope ? `rgba(255,214,62,${peakGlow})` : `rgba(56,239,240,${peakGlow})`);
    rg.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = rg;
    g.fillRect(0, 200, W, 1300);

    // Floating stardust
    for (const d of DUST) {
      const y = (d.y - t * d.s) % H;
      const yy = y < 0 ? y + H : y;
      g.fillStyle = `rgba(180,225,255,${d.a.toFixed(2)})`;
      g.beginPath(); g.arc(d.x, yy, d.r, 0, Math.PI * 2); g.fill();
    }

    // Top 8px gradient progress bar
    const p = clamp(t / SIM.totalDur);
    g.fillStyle = "#111830";
    g.fillRect(0, 0, W, 8);
    const pg = g.createLinearGradient(0, 0, W, 0);
    pg.addColorStop(0, COL.cyan);
    pg.addColorStop(0.45, COL.mint);
    pg.addColorStop(0.75, COL.gold);
    pg.addColorStop(1, COL.crim);
    g.fillStyle = pg;
    g.fillRect(0, 0, W * p, 8);
  }

  function drawHeader(g, t) {
    const tr = SIM.tr;
    const cx = SPINE.cx;

    // Top-left gold series badge (inside safe zone, unmistakable franchise brand)
    fillStrokeRRect(g, SPINE.x, 22, 344, 48, 12, "#1c1607", COL.gold, 2.4);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.gold; g.font = `700 24px ${FONT_SANS}`;
    g.fillText("YOU vs 8 BILLION #1", SPINE.x + 172, 46);

    // Top-right channel stamp
    g.textAlign = "right"; g.fillStyle = "#94a3b8"; g.font = `700 18px ${FONT_MONO}`;
    g.fillText("MOVINGDATA", SPINE.r, 46);

    // Kicker pill
    fillStrokeRRect(g, cx - 280, 82, 560, 32, 16, "#0d1630", "#2a3e6b", 1.5);
    g.textAlign = "center"; g.fillStyle = "#cbd5e1"; g.font = `700 17px ${FONT_MONO}`;
    g.fillText("WORLD BANK PIP 2026 · 8.28 BILLION PEOPLE", cx, 98);

    // Giant 2-tier contrast stat: $3.5K vs $61K
    const yStat = 166;
    const s1 = "$3.5K", s2 = " vs ", s3 = "$61K";
    g.font = `700 84px ${FONT_SANS}`; const w1 = g.measureText(s1).width;
    g.font = `700 42px ${FONT_SANS}`; const w2 = g.measureText(s2).width;
    g.font = `700 84px ${FONT_SANS}`; const w3 = g.measureText(s3).width;
    const x0 = cx - (w1 + w2 + w3) / 2;
    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = COL.cyan; g.font = `700 84px ${FONT_SANS}`; g.fillText(s1, x0, yStat);
    g.fillStyle = "#94a3b8"; g.font = `700 42px ${FONT_SANS}`; g.fillText(s2, x0 + w1, yStat + 6);
    g.fillStyle = COL.gold; g.font = `700 84px ${FONT_SANS}`; g.fillText(s3, x0 + w1 + w2, yStat);

    g.textAlign = "center"; g.font = `700 16px ${FONT_MONO}`;
    g.fillStyle = COL.cyanHi; g.fillText("HALF OF EARTH", x0 + w1 / 2, 214);
    g.fillStyle = COL.goldHi; g.fillText("GLOBAL TOP 1%", x0 + w1 + w2 + w3 / 2, 214);

    // Dynamic context sub-pill
    let txt = "WHERE DO YOU RANK IN 8.28 BILLION?", col = COL.cyan, bg = "#081c2c", bd = COL.cyan;
    if (t >= tr.t_cta) { txt = "YOU vs 8 BILLION #1 · GLOBAL INCOME LADDER"; col = COL.gold; bg = "#1c1706"; bd = COL.gold; }
    else if (t >= tr.t_us) { txt = "US POOREST 10% ($9.6K) > 77.6% OF EARTH"; col = COL.crimHi; bg = "#2b0d1b"; bd = COL.crim; }
    else if (t >= tr.t_61k) { txt = "$61K/YR = GLOBAL TOP 1% · 8.20B BELOW YOU"; col = COL.goldHi; bg = "#241d06"; bd = COL.gold; }
    else if (t >= tr.t_30k) { txt = "$30.7K/YR = TOP 5% · 7.87 BILLION BELOW YOU"; col = COL.gold; bg = "#201906"; bd = COL.amber; }
    else if (t >= tr.t_20k) { txt = "$20.3K/YR = RICHEST 10% ON EARTH"; col = COL.amber; bg = "#211607"; bd = COL.amber; }
    else if (t >= tr.t_10k) { txt = "$10K/YR BEATS 6.49 BILLION PEOPLE (TOP 22%)"; col = COL.mintHi; bg = "#092117"; bd = COL.mint; }
    else if (t >= tr.t_3500) { txt = "50% OF EARTH LIVES ON UNDER $9.59/DAY"; col = COL.cyanHi; bg = "#081c2c"; bd = COL.cyan; }

    fillStrokeRRect(g, SPINE.x, 232, SPINE.w, 52, 15, bg, bd, 2.2);
    g.fillStyle = col; g.textBaseline = "middle";
    g.font = `700 ${fitTextSize(g, txt, FONT_MONO, SPINE.w - 34, 24, 15)}px ${FONT_MONO}`;
    g.fillText(txt, cx, 258);
  }

  function drawYouAvatar(g, cx, cy, r, t, tint) {
    const pulse = 0.5 + 0.5 * Math.sin(t * 7.5);
    g.save();
    // Outer pulsing radar ring
    g.strokeStyle = tint;
    g.globalAlpha = 0.25 + 0.35 * pulse;
    g.lineWidth = 2.5;
    g.beginPath(); g.arc(cx, cy, r + 8 + 5 * pulse, 0, Math.PI * 2); g.stroke();
    g.globalAlpha = 1.0;
    // Inner glowing disc
    const rg = g.createRadialGradient(cx, cy, 4, cx, cy, r);
    rg.addColorStop(0, "#15364a");
    rg.addColorStop(1, "#081426");
    g.fillStyle = rg;
    g.beginPath(); g.arc(cx, cy, r, 0, Math.PI * 2); g.fill();
    g.strokeStyle = tint; g.lineWidth = 3.2; g.stroke();
    // Minimal clean human silhouette inside
    g.fillStyle = tint;
    g.beginPath(); g.arc(cx, cy - 15, 11, 0, Math.PI * 2); g.fill();
    g.beginPath();
    g.arc(cx, cy + 20, 21, Math.PI * 1.12, Math.PI * 1.88);
    g.lineTo(cx + 18, cy + 26);
    g.lineTo(cx - 18, cy + 26);
    g.closePath();
    g.fill();
    g.restore();
  }

  function drawTopCard(g, t, ls) {
    const tr = SIM.tr;
    const isCta = t >= tr.t_cta;
    const isUs = t >= tr.t_us && !isCta;
    const isPeak = t >= tr.t_nope && !isUs && !isCta;

    const borderCol = isCta ? COL.gold : (isUs ? COL.crim : (isPeak ? COL.gold : COL.cyan));
    const bgCol = isUs ? "#190a15" : (isCta ? "#12131f" : "#091024");
    fillStrokeRRect(g, CARD.x, CARD.y, CARD.w, CARD.h, 22, bgCol, borderCol, 2.8);

    if (isCta) {
      const u = easeOutCubic((t - tr.t_cta) / 0.35);
      g.save(); g.globalAlpha = u;
      drawYouAvatar(g, CARD.x + 86, CARD.y + CARD.h / 2, 46, t, COL.cyan);
      const tx = CARD.x + 510;
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white; g.font = `700 40px ${FONT_SANS}`;
      g.fillText("WHAT TOP % ARE YOU?", tx, CARD.y + 44);

      const pulse = 1 + 0.025 * Math.sin(t * 7);
      g.save(); g.translate(tx, CARD.y + 104); g.scale(pulse, pulse);
      fillStrokeRRect(g, -225, -25, 450, 50, 14, "#241b05", COL.gold, 2.6);
      g.fillStyle = COL.gold; g.font = `700 25px ${FONT_SANS}`;
      g.fillText("DROP YOUR % BELOW", 0, 1);
      g.restore();

      // Bookmark icon + SAVE THIS nudge (Gate-2 saves!)
      g.fillStyle = COL.cyan;
      const bx = tx - 236, by = CARD.y + 150;
      g.beginPath();
      g.moveTo(bx, by); g.lineTo(bx + 16, by); g.lineTo(bx + 16, by + 22);
      g.lineTo(bx + 8, by + 16); g.lineTo(bx, by + 22); g.closePath(); g.fill();
      g.fillStyle = COL.cyanHi; g.font = `700 21px ${FONT_MONO}`;
      g.fillText("SAVE THIS CHART · CHECK YOURS LATER", tx + 10, CARD.y + 161);
      g.restore();
      return;
    }

    if (isUs) {
      const u = easeOutCubic((t - tr.t_us) / 0.35);
      g.save(); g.globalAlpha = u;
      // Left US badge
      fillStrokeRRect(g, CARD.x + 26, CARD.y + 30, 178, 130, 16, "#280d1d", COL.crim, 2.4);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.crimHi; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("US POOREST", CARD.x + 115, CARD.y + 62);
      g.fillStyle = COL.white; g.font = `700 40px ${FONT_SANS}`;
      g.fillText("10%", CARD.x + 115, CARD.y + 104);
      g.fillStyle = COL.dim; g.font = `700 16px ${FONT_MONO}`;
      g.fillText("$9,600 / YR", CARD.x + 115, CARD.y + 140);

      // Center shocking stat
      g.textAlign = "left";
      g.fillStyle = COL.crimHi; g.font = `700 20px ${FONT_MONO}`;
      g.fillText("STILL OUT-EARNS", CARD.x + 230, CARD.y + 50);
      g.fillStyle = COL.white; g.font = `700 54px ${FONT_SANS}`;
      g.fillText("6.42 BILLION", CARD.x + 230, CARD.y + 104);
      g.fillStyle = COL.gold; g.font = `700 21px ${FONT_MONO}`;
      g.fillText("77.6% OF EARTH · >3 IN 4 PEOPLE", CARD.x + 230, CARD.y + 150);
      g.restore();
      return;
    }

    // Live YOU Odometer Card
    drawYouAvatar(g, CARD.x + 82, CARD.y + CARD.h / 2, 44, t, isPeak ? COL.gold : COL.cyan);

    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = COL.dim; g.font = `700 18px ${FONT_MONO}`;
    g.fillText("RICHER THAN", CARD.x + 152, CARD.y + 42);

    g.fillStyle = isPeak ? COL.goldHi : COL.white;
    g.font = `700 56px ${FONT_SANS}`;
    g.fillText(`${ls.b.toFixed(2)} BILLION`, CARD.x + 152, CARD.y + 98);

    const incStr = ls.inc >= 60500 ? "$61,000+ / YR" : `$${Math.round(ls.inc / 100) * 100 < 1000 ? Math.round(ls.inc) : (Math.round(ls.inc / 100) * 100).toLocaleString("en-US")} / YR`;
    g.fillStyle = COL.cyanHi; g.font = `700 19px ${FONT_MONO}`;
    g.fillText(`INCOME: ${incStr}  (2021 PPP)`, CARD.x + 152, CARD.y + 152);

    // Right live TOP % pill
    const topLabel = ls.top <= 1.2 ? "TOP 1%" : `TOP ${Math.max(1, Math.round(ls.top))}%`;
    const badgeCol = ls.top <= 1.5 ? COL.gold : (ls.top <= 11 ? COL.amber : (ls.top <= 25 ? COL.mint : COL.cyan));
    const badgeBg  = ls.top <= 1.5 ? "#292004" : (ls.top <= 11 ? "#241605" : (ls.top <= 25 ? "#082418" : "#072030"));
    const bw = 220, bx = CARD.x + CARD.w - bw - 22;
    fillStrokeRRect(g, bx, CARD.y + 34, bw, 122, 18, badgeBg, badgeCol, 2.8);
    g.textAlign = "center";
    g.fillStyle = COL.dim; g.font = `700 16px ${FONT_MONO}`;
    g.fillText("GLOBAL RANK", bx + bw / 2, CARD.y + 66);
    g.fillStyle = badgeCol;
    const tPx = fitTextSize(g, topLabel, FONT_SANS, bw - 28, 36, 24);
    g.font = `700 ${tPx}px ${FONT_SANS}`;
    g.fillText(topLabel, bx + bw / 2, CARD.y + 116);
  }

  function drawArena(g, t, ls) {
    const tr = SIM.tr;
    fillStrokeRRect(g, ARENA.x, ARENA.y, ARENA.w, ARENA.h, 24, "#070b1a", "#22345c", 2.2);

    // Subtle column headers inside arena
    g.textBaseline = "middle"; g.font = `700 15px ${FONT_MONO}`; g.fillStyle = "#64748b";
    g.textAlign = "center";
    g.fillText("ANNUAL (PPP)", 128, 526);
    g.fillText("8.28 BILLION PEOPLE · 1 ORB = 20M", PYR_CX, 526);
    g.fillText("GLOBAL RANK", 822, 526);

    // Draw tapered glass pyramid silhouette (7 stepped trapezoids)
    for (const b of SIM.bands) {
      const isCrown = b.id === 6;
      const litBand = ls.y <= (b.yTop + b.yBot) / 2 + 18 || t >= tr.t_cta;
      g.beginPath();
      g.moveTo(PYR_CX - b.wBot / 2 - 6, b.yBot + 2);
      g.lineTo(PYR_CX + b.wBot / 2 + 6, b.yBot + 2);
      g.lineTo(PYR_CX + b.wTop / 2 + 6, b.yTop - 2);
      g.lineTo(PYR_CX - b.wTop / 2 - 6, b.yTop - 2);
      g.closePath();
      g.fillStyle = isCrown && (t >= tr.t_61k || t >= tr.t_cta)
        ? "rgba(255,214,62,0.16)"
        : (litBand ? "rgba(22,36,72,0.44)" : "rgba(10,16,34,0.42)");
      g.fill();
      g.strokeStyle = isCrown && t >= tr.t_61k ? COL.gold : (litBand ? "rgba(100,150,230,0.42)" : "rgba(38,56,96,0.48)");
      g.lineWidth = isCrown ? 2.2 : 1.3;
      g.stroke();
    }

    // Draw horizontal dashed rung guide lines across pyramid
    for (let i = 0; i < RUNGS.length; i++) {
      const rg = RUNGS[i];
      const passed = ls.y <= rg.y + 4 || t >= tr.t_cta;
      g.save();
      g.setLineDash([6, 6]);
      g.strokeStyle = passed ? rg.col + "66" : "rgba(100,116,139,0.22)";
      g.lineWidth = 1.4;
      g.beginPath(); g.moveTo(206, rg.y); g.lineTo(738, rg.y); g.stroke();
      g.setLineDash([]);
      g.restore();
    }

    // Draw 414 luminous neon human-orbs with bouncy drop-in physics!
    const allLit = t >= tr.t_cta;
    for (const o of SIM.orbs) {
      const dt = t - o.lt;
      if (dt < -0.30) continue;
      let y = o.y;
      let alpha = 1.0;
      if (dt < 0) {
        // Falling cleanly from above into its slot
        const u = (dt + 0.30) / 0.30;
        const drop = (1 - u * u) * 140;
        y = o.y - drop;
        alpha = clamp(u * 1.4);
      } else if (dt < 0.22) {
        // Soft tactile landing bounce
        const bu = dt / 0.22;
        y = o.y - Math.sin(bu * Math.PI) * 7.5 * Math.exp(-bu * 3.5);
      } else {
        // Gentle living breath
        y = o.y + Math.sin(t * o.sp + o.ph) * 1.35;
      }

      const lit = allLit || (dt < 0.12) || (y >= ls.y - 2) || (o.band === 6 && t >= tr.t_61k);
      const sp = SPRITES[o.band + (lit ? "_lit" : "_dim")];
      g.globalAlpha = alpha;
      g.drawImage(sp, o.x - sp.width / 2, y - sp.height / 2);
    }
    g.globalAlpha = 1.0;

    // Crown star flare over the 4 global-1% diamond orbs!
    if (t >= tr.t_61k || t >= tr.t_cta) {
      const pulse = 0.7 + 0.3 * Math.sin(t * 7);
      const cg = g.createRadialGradient(PYR_CX, 588, 4, PYR_CX, 588, 62);
      cg.addColorStop(0, `rgba(255,244,175,${(0.42 * pulse).toFixed(2)})`);
      cg.addColorStop(1, "rgba(255,214,62,0)");
      g.fillStyle = cg;
      g.beginPath(); g.arc(PYR_CX, 588, 62, 0, Math.PI * 2); g.fill();
    }

    // Left income pills & Right rank badges (all 6 rungs, zero overlap!)
    for (let i = 0; i < RUNGS.length; i++) {
      const rg = RUNGS[i];
      const unlocked = t >= rg.tHit || t >= tr.t_cta || i === 0;
      const active = Math.abs(ls.y - rg.y) < 34 && !(t >= tr.t_us && t < tr.t_cta);
      const isHero = i === 5;

      // Left annual income pill
      const lBg = active ? "#0a2234" : (unlocked ? "#0e1730" : "#090f20");
      const lBd = active ? COL.cyan : (unlocked ? rg.col : "#1e2e4f");
      fillStrokeRRect(g, 56, rg.y - 21, 144, 42, 11, lBg, lBd, active || isHero ? 2.4 : 1.5);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = unlocked ? COL.white : "#64748b";
      g.font = `700 ${isHero ? 24 : 22}px ${FONT_MONO}`;
      g.fillText(rg.inc, 128, rg.y);

      // Right global rank badge
      const rBg = (isHero && unlocked) ? "#292004" : (active ? "#0a2234" : (unlocked ? "#0e1730" : "#090f20"));
      const rBd = active ? COL.cyan : (unlocked ? rg.col : "#1e2e4f");
      fillStrokeRRect(g, 742, rg.y - 21, 162, 42, 11, rBg, rBd, active || isHero ? 2.5 : 1.5);
      g.fillStyle = unlocked ? rg.col : "#475569";
      g.font = `700 ${i === 0 ? 19 : (isHero ? 23 : 21)}px ${FONT_SANS}`;
      g.fillText(rg.rank, 823, rg.y);
    }

    // Holographic Expectation Gate before Top 1% ("EXP: GLOBAL 1% = $1,000,000+?")
    if (t >= tr.t_gate && t < tr.t_nope) {
      const u = easeOutCubic((t - tr.t_gate) / 0.25);
      const pulse = 0.5 + 0.5 * Math.sin(t * 9);
      const gy = 656;
      g.save(); g.globalAlpha = u;
      g.fillStyle = `rgba(56,239,240,${(0.12 + 0.08 * pulse).toFixed(2)})`;
      g.fillRect(216, gy - 26, 512, 52);
      g.setLineDash([12, 8]);
      g.strokeStyle = COL.cyan; g.lineWidth = 3.0;
      g.strokeRect(216, gy - 26, 512, 52);
      g.setLineDash([]);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyanHi;
      const gPx = fitTextSize(g, "EXP: GLOBAL 1% = $1,000,000+?", FONT_SANS, 476, 23, 16);
      g.font = `700 ${gPx}px ${FONT_SANS}`;
      g.fillText("EXP: GLOBAL 1% = $1,000,000+?", PYR_CX, gy);
      g.restore();
    }

    // Shatter explosion shards when "Nope." smashes through the gate!
    if (t >= tr.t_nope && t < tr.t_nope + 1.35) {
      const dt = t - tr.t_nope;
      const alpha = clamp(1 - dt / 1.35);
      for (const sh of SHARDS) {
        const sx = PYR_CX + sh.ox + sh.vx * dt;
        const sy = 656 + sh.vy * dt + 520 * dt * dt;
        g.save();
        g.translate(sx, sy);
        g.rotate(sh.rot + sh.vr * dt);
        g.globalAlpha = alpha;
        g.fillStyle = sh.col;
        g.beginPath();
        g.moveTo(0, -sh.sz); g.lineTo(sh.sz * 0.72, sh.sz * 0.6); g.lineTo(-sh.sz * 0.72, sh.sz * 0.4);
        g.closePath(); g.fill();
        g.restore();
      }
    }

    // US Poorest 10% Twist Spotlight Overlay
    if (t >= tr.t_us && t < tr.t_cta) {
      const u = easeOutCubic((t - tr.t_us) / 0.35);
      g.save(); g.globalAlpha = u;
      // Shaded crimson glow over the 77.6% below US p10
      g.fillStyle = "rgba(255,59,107,0.10)";
      g.fillRect(214, US_P10_Y, 516, 1418 - US_P10_Y);
      // Glowing crimson horizontal line
      g.strokeStyle = COL.crim; g.lineWidth = 4.0;
      g.beginPath(); g.moveTo(206, US_P10_Y); g.lineTo(738, US_P10_Y); g.stroke();
      // Center callout pill sitting cleanly inside the upper empty space above the line
      const usTxt = "US POOREST 10% ($9.6K) BEATS 77.6%";
      fillStrokeRRect(g, 214, US_P10_Y - 76, 516, 54, 14, "#290a17", COL.crim, 2.8);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      const uPx = fitTextSize(g, usTxt, FONT_SANS, 476, 22, 15);
      g.font = `700 ${uPx}px ${FONT_SANS}`;
      g.fillText(usTxt, PYR_CX, US_P10_Y - 49);
      // Downward pointer badge inside the crowd
      const subTxt = "6.42 BILLION PEOPLE BELOW";
      fillStrokeRRect(g, PYR_CX - 178, US_P10_Y + 24, 356, 44, 12, "#240a15", COL.crimHi, 2.0);
      g.fillStyle = COL.crimHi;
      const sPx = fitTextSize(g, subTxt, FONT_MONO, 326, 20, 15);
      g.font = `700 ${sPx}px ${FONT_MONO}`;
      g.fillText(subTxt, PYR_CX, US_P10_Y + 46);
      g.restore();
    }

    // Electric-Cyan YOU Laser Scanner Beam (always alive!)
    const isUsPhase = t >= tr.t_us && t < tr.t_cta;
    const beamCol = isUsPhase ? COL.crim : (t >= tr.t_61k && t < tr.t_us ? COL.gold : COL.cyan);
    const ly = ls.y;

    // Wide soft laser glow
    const lg = g.createLinearGradient(0, ly - 18, 0, ly + 18);
    lg.addColorStop(0, "rgba(0,0,0,0)");
    lg.addColorStop(0.5, beamCol + "55");
    lg.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = lg;
    g.fillRect(204, ly - 18, 536, 36);

    // Core razor laser line
    g.strokeStyle = beamCol;
    g.lineWidth = 3.6;
    g.beginPath(); g.moveTo(204, ly); g.lineTo(740, ly); g.stroke();

    // Glowing "YOU" capsule riding on the center of the beam (hidden during US twist so callout is clean)
    if (!isUsPhase) {
      const tag = t >= tr.t_cta ? "YOU?" : "YOU";
      const tw = t >= tr.t_cta ? 98 : 86;
      fillStrokeRRect(g, PYR_CX - tw / 2, ly - 18, tw, 36, 18, "#051926", beamCol, 2.8);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = "#ffffff"; g.font = `700 20px ${FONT_SANS}`;
      g.fillText(tag, PYR_CX, ly + 1);
    }

    // Shockwave pulse ring on tier locks
    for (const rg of RUNGS) {
      if (rg.tHit <= 0.1) continue;
      const dt = t - rg.tHit;
      if (dt >= 0 && dt < 0.45) {
        const u = dt / 0.45;
        g.save();
        g.globalAlpha = (1 - u) * 0.75;
        g.strokeStyle = rg.col;
        g.lineWidth = 3.5 * (1 - u);
        g.beginPath();
        g.moveTo(204, rg.y - u * 26); g.lineTo(740, rg.y - u * 26);
        g.moveTo(204, rg.y + u * 26); g.lineTo(740, rg.y + u * 26);
        g.stroke();
        g.restore();
      }
    }

    // Arena bottom legend
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = "#94a3b8"; g.font = `700 15px ${FONT_MONO}`;
    g.fillText("PER-PERSON AFTER-TAX INCOME · ADJUSTED FOR LOCAL COST OF LIVING (2021 PPP)", SPINE.cx, 1438);
  }

  function activeSubtitle(t) {
    const subs = SIM.subtitles;
    for (let i = 0; i < subs.length; i++) if (t >= subs[i].t0 && t < subs[i].t1) return subs[i];
    return subs[subs.length - 1];
  }

  function drawSubtitlePill(g, t, sub) {
    const bx = SPINE.x, by = 1468, bw = SPINE.w, bh = 94;
    fillStrokeRRect(g, bx, by, bw, bh, 20, "#090f22", "#2b3f6b", 2.0);
    if (!sub || !sub.text) return;

    const cyanKW = new Set(["half", "humanity", "ten", "thirty-five", "hundred", "six", "billion", "save", "ladder"]);
    const goldKW = new Set(["rich", "twenty", "thirty", "sixty-one", "thousand", "top", "percent", "one", "eight", "point", "two"]);
    const crimKW = new Set(["nope", "poorest", "america", "three", "four", "wildest", "jets"]);

    const words = sub.words || [];
    const tokens = words.length ? words : sub.text.split(" ").map(w => ({ word: w, t0: sub.t0, t1: sub.t1 }));
    let px = 38;
    const maxW = bw - 48;
    while (px > 24) {
      g.font = `700 ${px}px ${FONT_SANS}`;
      if (g.measureText(sub.text).width <= maxW) break;
      px -= 1;
    }
    g.font = `700 ${px}px ${FONT_SANS}`;
    const totalW = g.measureText(sub.text).width;
    let x = bx + (bw - totalW) / 2;
    const y = by + bh / 2;
    g.textAlign = "left"; g.textBaseline = "middle";
    const spW = g.measureText(" ").width;

    for (let i = 0; i < tokens.length; i++) {
      const tk = tokens[i];
      const wStr = tk.word;
      const clean = wStr.toLowerCase().replace(/[^a-z0-9-]/g, "");
      const active = t >= tk.t0 - 0.03 && t <= tk.t1 + 0.08;
      let col = COL.white;
      if (crimKW.has(clean)) col = COL.crim;
      else if (goldKW.has(clean)) col = COL.gold;
      else if (cyanKW.has(clean)) col = COL.cyan;
      const ww = g.measureText(wStr).width;
      if (active) {
        g.fillStyle = col;
        g.fillRect(x - 1, y + px * 0.52, ww + 2, 4);
      }
      g.fillStyle = col;
      g.fillText(wStr, x, y);
      x += ww + spW;
    }
  }

  function drawFooter(g) {
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = "#7e8fa8"; g.font = `700 17px ${FONT_MONO}`;
    g.fillText("Source: World Bank PIP (2026) · 2021 PPP per person · 8.28B pop", SPINE.cx, 1590);
  }

  window.renderFrame = function(t) {
    const tr = SIM.tr;
    let sx = 0, sy = 0;
    if (t >= tr.t_nope && t < tr.t_nope + 0.24) {
      const u = 1 - (t - tr.t_nope) / 0.24;
      sx = Math.sin(t * 95) * 9 * u;
      sy = Math.cos(t * 78) * 7 * u;
    }
    ctx.save();
    ctx.translate(sx, sy);
    drawBackground(ctx, t);
    const ls = laserState(t);
    drawHeader(ctx, t);
    drawTopCard(ctx, t, ls);
    drawArena(ctx, t, ls);
    drawSubtitlePill(ctx, t, activeSubtitle(t));
    drawFooter(ctx);
    ctx.restore();
  };
  window.renderFrame(0.0);
})();
</script>
</body>
</html>"""
    return tmpl.replace("__SIM_JSON__", sim_json)


# ---------------------------------------------------------------------------
# Main Render Pipeline (Playwright + PyAV H.264/AAC)
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Render ep19 YOU vs 8 Billion #1 (Global Income Ladder)")
    parser.add_argument("--qa", default=None, help="Render QA keyframes only ('auto' or comma-separated seconds)")
    args = parser.parse_args()

    dataset = load_income_dataset()
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    assert 34.5 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside strict 34.5-42.5s window!"

    tr = build_triggers(beat_windows, beat_words, total_dur)
    orbs = build_orbs(tr)
    print(f"[exp25] Built {len(orbs)} luminous human-orbs (1 orb = 20M -> {len(orbs)*0.02:.2f}B)")

    total_frames = int(round(total_dur * FPS))
    print(f"[exp25] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    sim = {
        "totalDur": total_dur,
        "tr": {k: round(v, 4) for k, v in tr.items() if k != "bw"},
        "bands": BAND_SPECS,
        "orbs": orbs,
        "subtitles": subtitles,
        "worldPopB": dataset["world_pop_b"],
    }
    html = build_html(sim)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    html_path = OUT_DIR / "exp_you_vs_8b_income_canvas.html"
    html_path.write_text(html, encoding="utf-8")

    qa_times: list[tuple[str, float]] = [
        ("qa_01_frame0.png", 0.10),
        ("qa_02_median_drop.png", round(tr["t_3500"] + 0.35, 2)),
        ("qa_03_climb_top10.png", round(tr["t_20k"] + 0.55, 2)),
        ("qa_04_shatter_top1.png", round(tr["t_nope"] + 0.28, 2)),
        ("qa_05_us_twist.png", round(tr["t_us"] + 1.00, 2)),
        ("qa_06_finale_cta.png", round(tr["t_drop"] + 0.35, 2)),
    ]

    with sync_playwright() as p:
        launch_kw = {"headless": True, "args": ["--no-sandbox", "--disable-gpu-sandbox"]}
        if CHROME_PATH:
            launch_kw["executable_path"] = CHROME_PATH
        print(f"[exp25] Launching headless Chromium ({CHROME_PATH or 'bundled'})...")
        browser = p.chromium.launch(**launch_kw)
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT}, device_scale_factor=1)
        page.goto(f"file://{html_path}")
        page.wait_for_function("typeof window.renderFrame === 'function'")
        canvas = page.locator("#c")

        if args.qa:
            if args.qa != "auto":
                qa_times = [(f"qa_custom_{i+1:02d}.png", float(s)) for i, s in enumerate(args.qa.split(","))]
            for fname, ts in qa_times:
                page.evaluate("t => window.renderFrame(t)", float(ts))
                out_png = QA_DIR / fname
                canvas.screenshot(path=str(out_png), type="png")
                print(f"  saved QA -> {out_png} (t={ts:.2f}s)")
            browser.close()
            return

        print("[exp25] Mixing 48 kHz stereo audio...")
        audio = synthesize_mix(voice, tr, orbs)
        pk = float(np.max(np.abs(audio)))
        rms_db = 20.0 * math.log10(max(1e-9, float(np.sqrt(np.mean(audio * audio)))))
        print(f"[exp25] Audio stats: peak={pk:.3f}, RMS={rms_db:.1f} dBFS, samples={audio.shape[1]}")

        print(f"[exp25] Encoding {WIDTH}x{HEIGHT} H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
        container = av.open(str(OUT_VIDEO), mode="w")
        vstream = container.add_stream("libx264", rate=FPS)
        vstream.width = WIDTH
        vstream.height = HEIGHT
        vstream.pix_fmt = "yuv420p"
        vstream.options = {"crf": "17", "preset": "medium", "profile:v": "high", "movflags": "+faststart"}

        astream = container.add_stream("aac", rate=SAMPLE_RATE)
        astream.layout = "stereo"
        astream.bit_rate = 192000

        qa_frame_map = {int(round(ts * FPS)): fname for fname, ts in qa_times}
        for fi in range(total_frames):
            t = fi / FPS
            page.evaluate("t => window.renderFrame(t)", t)
            data_url: str = page.evaluate("() => document.getElementById('c').toDataURL('image/png')")
            png_bytes = base64.b64decode(data_url.split(",", 1)[1])
            if fi in qa_frame_map:
                (QA_DIR / qa_frame_map[fi]).write_bytes(png_bytes)
            img = Image.open(io.BytesIO(png_bytes)).convert("RGB")
            vf = av.VideoFrame.from_image(img)
            for pkt in vstream.encode(vf):
                container.mux(pkt)
            if (fi + 1) % 180 == 0 or fi + 1 == total_frames:
                print(f"  rendered {fi + 1}/{total_frames} frames")

        for pkt in vstream.encode(None):
            container.mux(pkt)

        # Mux 48 kHz stereo AAC (1024-sample fltp frames)
        audio_f32 = np.ascontiguousarray(audio.astype(np.float32))
        frame_sz = 1024
        n_samp = audio_f32.shape[1]
        pts = 0
        for pos in range(0, n_samp, frame_sz):
            chunk = audio_f32[:, pos : pos + frame_sz]
            if chunk.shape[1] < frame_sz:
                pad = np.zeros((2, frame_sz - chunk.shape[1]), dtype=np.float32)
                chunk = np.concatenate([chunk, pad], axis=1)
            af = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
            af.sample_rate = SAMPLE_RATE
            af.pts = pts
            pts += frame_sz
            for pkt in astream.encode(af):
                container.mux(pkt)
        for pkt in astream.encode(None):
            container.mux(pkt)

        container.close()
        browser.close()

    mb = OUT_VIDEO.stat().st_size / (1024 * 1024)
    print(f"[exp25] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
