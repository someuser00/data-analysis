#!/usr/bin/env python3
"""
EXPERIMENT #25 v2 — "YOU vs 8 BILLION #1: Are You Richer Than You Think?" [ep19, Instagram Track]
1080x1920 @ 30fps | 48 kHz Stereo AAC | 3D-Projected Glass Arena Elimination + Dynamic Camera

Verified Primary Data (experiments/data/global_income_percentiles_wb_pip_2026.csv):
  - World Bank Poverty and Inequality Platform (PIP), September 2026 release, 2021 PPP
    (per person after tax / consumption across 8.28B people):
      * Global population (2026 nowcast): 8.28 billion (8,280,214,874)
      * $1,095/yr ($3.00/day): Bottom 10% (9.79% below, 0.81B)
      * $3,500/yr ($9.59/day): Global Median (49.99% below, 4.14B) -> 250 / 500 fall!
      * $10,000/yr ($27.40/day): Top 22% (78.37% below, 6.49B) -> 142 more fall (108 left)
      * $20,294/yr ($55.60/day): Top 10% (90.04% below, 7.46B) -> 58 more fall (50 left)
      * $30,660/yr ($84.00/day): Top 5% (95.01% below, 7.87B) -> 25 more fall (25 left)
      * $61,002/yr ($167.13/day): Global Top 1% (99.00% below, 8.20B) -> 20 more fall (ONLY 5 OF 500 LEFT!)
      * Twist (USA 2024 PIP p10 = $9,600/yr): beats 77.55% of humanity (6.42B — 388 of 500!)

Visual Innovation ("3D Glass Arena Elimination" — Squid-Game / Last-Circle-Standing Physics):
  - Full-bleed 3D perspective floating glass stadium with 500 lively animated neon figures
    (1 figure = 16.56M humans -> 500 = 8.28B) + radiant Electric-Cyan YOU under a volumetric spotlight.
  - Real dynamic 3D camera zoom (1.0x -> 3.15x -> wide zoom-out) as each concentric glass ring
    cracks with electric fissures, splits into beveled 3D wedges, and collapses into the abyss while
    eliminated figures fling their arms up and plunge downward with motion trails.
  - Holographic "$1,000,000+? PRIVATE JETS?" dome shatters on "Nope." into 50 spinning glass shards,
    revealing ONLY 5 figures left standing on a tiny gleaming diamond disc at $61K/yr!
  - Camera pulls back into a 3D ghost-stadium reveal as a crimson laser slices across 77.6% for
    the US Poorest 10% ($9.6K) twist.
  - Finale smoothly elevates the 6-ring radar and fans open a crisp, saveable 6-rung Global Income Ladder.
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
QA_DIR = OUT_DIR / "qa_you_vs_8b_income_v2"
TTS_CACHE = OUT_DIR / "cache_you_vs_8b_income_v2_tts"
OUT_VIDEO = OUT_DIR / "exp_you_vs_8b_income_v1.mp4"
LOOP_FADE_S = 0.0  # Hard seamless loop into Frame 0

NARRATION_BEATS = [
    "Think you're not rich? Let's put you in an arena with eight point three billion people.",
    "Half of humanity lives on under ten dollars a day. That's thirty-five hundred a year. Watch half the floor vanish.",
    "Make ten thousand a year after tax? Six and a half billion drop away. You're already top twenty-two percent.",
    "At twenty thousand, you're in the richest ten percent on Earth. At thirty thousand, top five percent.",
    "Think the global one percent takes millions and private jets? Nope. Sixty-one thousand a year leaves just one in a hundred standing beside you.",
    "And here's the wildest part. Even the poorest ten percent in America still out-earn three out of four people on Earth.",
    "So which ring do you survive to? Save this ladder to check yours, and drop your top percent below.",
]
BEAT_GAPS = [0.22, 0.24, 0.24, 0.24, 0.26, 0.24]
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
    "hundred": ("hundred", "100"),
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

    assert abs(summary["world_pop_2026"]["below_b"] - 8.2802) < 0.01
    assert abs(thresholds["p10_extreme"]["below_pct"] - 9.79) < 0.05
    assert abs(thresholds["p50_median"]["annual"] - 3500) < 5
    assert abs(thresholds["p78_10k"]["below_pct"] - 78.37) < 0.05
    assert abs(thresholds["p90_20k"]["below_pct"] - 90.04) < 0.05
    assert abs(thresholds["p95_31k"]["below_pct"] - 95.01) < 0.05
    assert abs(thresholds["p99_61k"]["annual"] - 61002) < 10
    assert abs(thresholds["p99_61k"]["below_pct"] - 99.00) < 0.05
    assert abs(countries["usa_p10"]["below_pct"] - 77.55) < 0.05
    return {
        "world_pop_b": summary["world_pop_2026"]["below_b"],
        "thresholds": thresholds,
        "usa_p10": countries["usa_p10"],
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

    last_err = None
    for attempt in range(4):
        try:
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
            if audio_buf:
                data = bytes(audio_buf)
                mp3_path.write_bytes(data)
                wb_path.write_text(json.dumps(words), encoding="utf-8")
                return data, words
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after retries: {last_err}")


def trim_and_tighten_speech(
    mono: np.ndarray,
    words: list[dict],
    sr: int = SAMPLE_RATE,
    edge_pad_ms: float = 18.0,
    max_pause_s: float = 0.22,
    keep_pause_s: float = 0.14,
) -> tuple[np.ndarray, list[dict]]:
    if mono.size == 0:
        return mono, words
    win = max(1, int(sr * 0.010))
    rms = np.sqrt(np.convolve(mono * mono, np.ones(win) / win, mode="same"))
    thr = max(0.012, float(np.max(rms)) * 0.032)
    active = np.where(rms > thr)[0]
    if active.size == 0:
        return mono, words

    pad = int(sr * edge_pad_ms / 1000.0)
    a0 = max(0, int(active[0]) - pad)
    a1 = min(mono.size, int(active[-1]) + pad)
    trimmed = mono[a0:a1].copy()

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
    print("[exp25-v2] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...")
    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict]] = []
    for txt in NARRATION_BEATS:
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
            subtitles.append((ct0, max(ct0 + 0.18, ct1), " ".join(x["word"] for x in ch), ch))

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
    t_ten_day = word_time(b1, ("ten",), bw[1][0] + 1.3, min_t=bw[1][0] + 0.4)
    t_3500 = word_time(b1, ("thirty-five", "thirty"), bw[1][0] + 2.5, min_t=t_ten_day + 0.3)
    t_drop1 = word_time(b1, ("vanish", "watch"), bw[1][1] - 0.8, min_t=t_3500 + 0.3)

    t_10k = word_time(b2, ("ten",), bw[2][0] + 0.2, min_t=bw[2][0])
    t_drop2 = word_time(b2, ("six", "drop"), bw[2][0] + 2.1, min_t=t_10k + 0.6)
    t_top22 = word_time(b2, ("twenty-two", "twenty"), bw[2][1] - 0.8, min_t=t_drop2 + 0.4)

    t_20k = word_time(b3, ("twenty",), bw[3][0] + 0.2, min_t=bw[3][0])
    t_drop3 = word_time(b3, ("richest", "ten"), bw[3][0] + 1.1, min_t=t_20k + 0.3)
    t_30k = word_time(b3, ("thirty",), bw[3][0] + 3.0, min_t=t_drop3 + 0.5)
    t_drop4 = word_time(b3, ("top", "five"), bw[3][1] - 1.0, min_t=t_30k + 0.25)

    t_gate = bw[4][0]
    t_nope = word_time(b4, ("nope",), bw[4][0] + 2.8, min_t=bw[4][0] + 1.4)
    t_61k = word_time(b4, ("sixty-one", "sixty"), t_nope + 0.45, min_t=t_nope + 0.15)
    t_one100 = word_time(b4, ("hundred", "standing"), bw[4][1] - 1.4, min_t=t_61k + 0.5)

    t_wild = bw[5][0]
    t_us = word_time(b5, ("poorest", "america"), bw[5][0] + 1.4, min_t=bw[5][0] + 0.6)
    t_3in4 = word_time(b5, ("three",), bw[5][1] - 1.5, min_t=t_us + 0.5)

    t_cta = bw[6][0]
    t_save = word_time(b6, ("save",), bw[6][0] + 1.3, min_t=t_cta + 0.4)
    t_drop = word_time(b6, ("drop",), bw[6][1] - 1.5, min_t=t_save + 0.4)

    tr = {
        "t_half": t_half,
        "t_ten_day": t_ten_day,
        "t_3500": t_3500,
        "t_drop1": t_drop1,
        "t_10k": t_10k,
        "t_drop2": t_drop2,
        "t_top22": t_top22,
        "t_20k": t_20k,
        "t_drop3": t_drop3,
        "t_30k": t_30k,
        "t_drop4": t_drop4,
        "t_gate": t_gate,
        "t_nope": t_nope,
        "t_61k": t_61k,
        "t_one100": t_one100,
        "t_wild": t_wild,
        "t_us": t_us,
        "t_3in4": t_3in4,
        "t_cta": t_cta,
        "t_save": t_save,
        "t_drop": t_drop,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp25-v2] Beat windows & WordBoundary events:")
    for idx, ((b0s, b1s), ws) in enumerate(zip(bw, beat_words)):
        wc = sum(1 for w in NARRATION_BEATS[idx].split() if any(ch.isalnum() for ch in w))
        wpm = wc / max(0.2, b1s - b0s) * 60.0
        sample_w = ", ".join(f"{w['text']}@{w['t0']:.2f}" for w in ws[:14])
        print(f"  Beat {idx} [{b0s:.2f}s -> {b1s:.2f}s] ({b1s-b0s:.2f}s, {wpm:.0f} wpm): {sample_w}")
    print("[exp25-v2] Key triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:12s} = {v:.2f}s")
    print(f"[exp25-v2] Final hold after t_drop = {total_dur - t_drop:.2f}s (must be <= 3.50s)")
    assert total_dur - t_drop <= 3.5, "Final hold too long"
    assert t_ten_day <= 6.5, "First concrete data drop must land by ~6s"
    return tr


# ---------------------------------------------------------------------------
# 500 Living Figures across 6 Concentric 3D Glass Rings (1 fig = 16.56M)
# Exact World Bank PIP 2026 shares:
#   Ring 5 (outermost, <$3.5K):    250 figs (50.0% — 4.14B)  r: 304..420
#   Ring 4 ($3.5K - $10K):         142 figs (28.4% — 2.35B)  r: 206..302
#   Ring 3 ($10K - $20.3K):         58 figs (11.6% — 0.97B)  r: 144..204
#   Ring 2 ($20.3K - $30.7K):       25 figs ( 5.0% — 0.41B)  r: 100..142
#   Ring 1 ($30.7K - $61K):         20 figs ( 4.0% — 0.33B)  r:  50.. 98
#   Ring 0 (CORE TOP 1%, $61K+):     5 figs ( 1.0% — 0.08B)  r:   0.. 48  (4 gold + YOU!)
#   Total = 500 figures!
# ---------------------------------------------------------------------------
RING_SPECS = [
    {"id": 0, "rIn": 0,   "rOut": 48,  "n": 5,   "wedges": 12, "col": "#fff09c", "edge": "#ffd63e", "fill": "rgba(255,214,62,0.22)",  "label": "$61K+",  "rank": "TOP 1%"},
    {"id": 1, "rIn": 50,  "rOut": 98,  "n": 20,  "wedges": 16, "col": "#ffd63e", "edge": "#ffbf2b", "fill": "rgba(255,190,40,0.16)",  "label": "$30.7K", "rank": "TOP 5%"},
    {"id": 2, "rIn": 100, "rOut": 142, "n": 25,  "wedges": 18, "col": "#ff9e32", "edge": "#ff8820", "fill": "rgba(255,136,32,0.15)",  "label": "$20.3K", "rank": "TOP 10%"},
    {"id": 3, "rIn": 144, "rOut": 204, "n": 58,  "wedges": 20, "col": "#22e584", "edge": "#18c972", "fill": "rgba(34,229,132,0.14)",  "label": "$10K",   "rank": "TOP 22%"},
    {"id": 4, "rIn": 206, "rOut": 302, "n": 142, "wedges": 24, "col": "#38eff0", "edge": "#20c4d8", "fill": "rgba(56,239,240,0.12)",  "label": "$3.5K",  "rank": "TOP 50%"},
    {"id": 5, "rIn": 304, "rOut": 420, "n": 250, "wedges": 28, "col": "#5c85ff", "edge": "#4368e8", "fill": "rgba(79,124,255,0.12)",  "label": "<$3.5K", "rank": "BOTTOM 50%"},
]


def build_crowd_and_wedges(tr: dict) -> tuple[list[dict], list[dict]]:
    rng = np.random.RandomState(20261216)
    drop_times = {
        5: tr["t_drop1"],   # 250 fall (<$3.5K)
        4: tr["t_drop2"],   # 142 fall ($3.5K-$10K)
        3: tr["t_drop3"],   # 58 fall ($10K-$20.3K)
        2: tr["t_drop4"],   # 25 fall ($20.3K-$30.7K)
        1: tr["t_nope"],    # 20 fall ($30.7K-$61K) — SHATTER INTO TOP 1%!
        0: 999.0,           # 5 SURVIVE FOREVER!
    }

    wedges: list[dict] = []
    wedge_delay_map: dict[tuple[int, int], float] = {}
    for rs in RING_SPECS:
        rid = rs["id"]
        nw = rs["wedges"]
        dt_base = drop_times[rid]
        for wi in range(nw):
            a0 = (wi / nw) * math.tau
            a1 = ((wi + 1) / nw) * math.tau
            am = 0.5 * (a0 + a1)
            # Domino swirl collapse starting from the front-right so the viewer watches the fracture race around!
            swirl = ((am + math.pi * 0.35) % math.tau) / math.tau
            delay = swirl * 0.24 + rng.rand() * 0.06
            wedge_delay_map[(rid, wi)] = delay
            wedges.append({
                "r": rid,
                "a0": round(a0, 4),
                "a1": round(a1, 4),
                "dt": round(dt_base + delay, 3) if dt_base < 900 else 999.0,
                "wt": round(dt_base - 0.65, 3) if dt_base < 900 else 999.0,
                "vx": round(float(math.cos(am) * (45 + rng.rand() * 65)), 1),
                "vy": round(float(math.sin(am) * (45 + rng.rand() * 65)), 1),
                "spin": round(float((rng.rand() - 0.5) * 2.8), 2),
                "tilt": round(float(0.6 + rng.rand() * 1.1), 2),
            })

    # Place 500 living figures using golden-angle phyllotaxis inside each ring's exact area
    # so crowd density is organic, lively, and uniform (zero rigid pegboard rows!)
    golden = math.pi * (3.0 - math.sqrt(5.0))
    figures: list[dict] = []
    for rs in RING_SPECS:
        rid = rs["id"]
        n = rs["n"]
        r_in = float(rs["rIn"])
        r_out = float(rs["rOut"])
        nw = rs["wedges"]
        dt_base = drop_times[rid]

        if rid == 0:
            # YOU at exact center (0, 0) + 4 radiant Top-1% golden peers around you!
            figures.append({
                "r": 0, "x": 0.0, "y": 0.0, "you": 1,
                "dt": 999.0, "ph": 0.0, "sp": 4.2, "h": 1.38, "vx": 0.0, "vy": 0.0, "spin": 0.0,
            })
            for k in range(4):
                ang = k * (math.tau / 4.0) + 0.62
                rad = 29.0
                figures.append({
                    "r": 0,
                    "x": round(math.cos(ang) * rad, 1),
                    "y": round(math.sin(ang) * rad, 1),
                    "you": 0, "dt": 999.0,
                    "ph": round(float(k * 1.4), 2),
                    "sp": round(float(3.2 + k * 0.35), 2),
                    "h": 1.08, "vx": 0.0, "vy": 0.0, "spin": 0.0,
                })
        else:
            pad_in = r_in + 6.5
            pad_out = r_out - 6.5
            r_in2 = pad_in * pad_in
            r_out2 = pad_out * pad_out
            for k in range(n):
                u = (k + 0.5) / n
                rad = math.sqrt(r_in2 + u * (r_out2 - r_in2))
                ang = (k * golden + rid * 1.17 + (rng.rand() - 0.5) * 0.08) % math.tau
                x = math.cos(ang) * rad
                y = math.sin(ang) * rad
                wi = int((ang / math.tau) * nw) % nw
                delay = wedge_delay_map[(rid, wi)] + (rng.rand() - 0.5) * 0.04
                figures.append({
                    "r": rid,
                    "x": round(float(x), 1),
                    "y": round(float(y), 1),
                    "you": 0,
                    "dt": round(float(dt_base + max(0.0, delay)), 3),
                    "ph": round(float(rng.rand() * math.tau), 2),
                    "sp": round(float(2.8 + rng.rand() * 2.4), 2),
                    "h": round(float(0.90 + rng.rand() * 0.22), 2),
                    "vx": round(float(math.cos(ang) * (55 + rng.rand() * 90)), 1),
                    "vy": round(float(math.sin(ang) * (55 + rng.rand() * 90)), 1),
                    "spin": round(float((rng.rand() - 0.5) * 5.2), 2),
                })

    assert len(figures) == 500, f"Expected 500 figures, got {len(figures)}"
    return figures, wedges


# ---------------------------------------------------------------------------
# 48 kHz Stereo Audio Mix (Tension Pulse + Glass Crack + Abyss Drops + Shatter)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # 120 BPM sleek cinematic game-show tension pulse (deep sub heartbeat + crisp hi-tick + rising pad)
    bpm = 120.0
    beat_p = (t * (bpm / 60.0)) % 1.0
    bar_idx = np.floor((t * (bpm / 60.0)) / 4.0).astype(int) % 4
    roots = np.array([55.0, 55.0, 49.0, 61.74])  # A1, A1, G1, B1 (tense dramatic progression)
    f0 = roots[bar_idx]

    # Deep sub pulse on beats
    kick_env = np.exp(-beat_p * 12.5)
    kick_phase = 2.0 * math.pi * np.cumsum(f0 * (1.0 + 1.15 * np.exp(-beat_p * 28.0))) / SAMPLE_RATE
    sub = 0.062 * np.sin(kick_phase) * kick_env

    # Tense clockwork 16th/8th percussion tick
    eighth = (t * (bpm / 30.0)) % 1.0
    tick_env = np.exp(-eighth * 46.0) * (0.45 + 0.55 * (np.floor(t * bpm / 30.0) % 2))
    rng_a = np.random.RandomState(2026)
    hiss = rng_a.randn(n)
    hiss_hp = hiss - np.convolve(hiss, np.ones(10) / 10.0, mode="same")
    hat = 0.009 * hiss_hp * tick_env

    # Harmonic tension pad that brightens as platform shrinks toward Top 1%
    tension = np.clip((t - tr["t_drop1"]) / max(1.0, tr["t_nope"] - tr["t_drop1"]), 0.0, 1.0)
    pad_l = (0.018 + 0.020 * tension) * (
        np.sin(2 * math.pi * f0 * 4.0 * t)
        + 0.40 * np.sin(2 * math.pi * f0 * 6.0 * t + 0.35)
    )
    pad_r = (0.018 + 0.020 * tension) * (
        np.sin(2 * math.pi * f0 * 4.0 * t + 0.22)
        + 0.40 * np.sin(2 * math.pi * f0 * 6.0 * t)
    )
    bed = np.vstack([sub + hat + pad_l, sub + hat + pad_r])

    # Wide sidechain ducking under voice
    v_abs = np.abs(voice[0])
    win = int(SAMPLE_RATE * 0.060)
    v_env = np.convolve(v_abs, np.ones(win) / win, mode="same")
    duck = 1.0 - 0.64 * np.clip(v_env * 7.0, 0.0, 1.0)
    mix = bed * duck + voice

    def add_ring_collapse(t_hit: float, intensity: float = 1.0, pitch_up: float = 1.0):
        # 1) Pre-crack glass ping (-0.25s)
        for dt_c, fr in [(-0.26, 2200 * pitch_up), (-0.12, 2950 * pitch_up)]:
            s0 = int(round((t_hit + dt_c) * SAMPLE_RATE))
            cnt = int(round(0.11 * SAMPLE_RATE))
            if 0 <= s0 < n:
                a1 = min(n, s0 + cnt)
                lt = np.arange(a1 - s0) / SAMPLE_RATE
                sig = 0.075 * intensity * np.sin(2 * math.pi * fr * lt) * np.exp(-lt * 34.0)
                mix[0, s0:a1] += sig * 0.85
                mix[1, s0:a1] += sig * 1.15
        # 2) Glass floor collapse + sub-bass drop + rushing air whoosh
        s0 = int(round(t_hit * SAMPLE_RATE))
        cnt = int(round(0.68 * SAMPLE_RATE))
        if 0 <= s0 < n:
            a1 = min(n, s0 + cnt)
            lt = np.arange(a1 - s0) / SAMPLE_RATE
            rng = np.random.RandomState(int(t_hit * 1000) % 10000)
            boom = 0.30 * intensity * np.sin(2 * math.pi * (92.0 * np.exp(-lt * 5.8)) * lt) * np.exp(-lt * 4.6)
            crackle = 0.14 * intensity * rng.randn(lt.size) * np.exp(-lt * 11.5)
            # Falling wind whoosh (band-limited downward sweep)
            whoosh = 0.08 * intensity * np.sin(2 * math.pi * (420.0 * np.exp(-lt * 3.2)) * lt) * np.sin(math.pi * np.clip(lt / 0.55, 0, 1))
            # Crystalline confirmation chime for YOU surviving!
            chime_f = 523.25 * pitch_up
            chime = 0.11 * intensity * (
                np.sin(2 * math.pi * chime_f * lt) + 0.35 * np.sin(2 * math.pi * chime_f * 1.5 * lt)
            ) * np.exp(-lt * 6.5) * np.minimum(1.0, lt / 0.015)
            mix[0, s0:a1] += boom + crackle * 0.95 + whoosh + chime * 1.1
            mix[1, s0:a1] += boom + crackle * 1.05 + whoosh + chime * 0.9

    # 4 progressive ring collapses with ascending harmonic triumph pitch
    add_ring_collapse(tr["t_drop1"], intensity=1.12, pitch_up=1.00)  # 50% vanish!
    add_ring_collapse(tr["t_drop2"], intensity=1.02, pitch_up=1.19)  # Top 22%
    add_ring_collapse(tr["t_drop3"], intensity=0.96, pitch_up=1.33)  # Top 10%
    add_ring_collapse(tr["t_drop4"], intensity=0.96, pitch_up=1.50)  # Top 5%

    # MEGA SHATTER BOOM on "Nope." ($1M+ glass wall + Ring 5 collapse -> Top 1% diamond!)
    add_ring_collapse(tr["t_nope"], intensity=1.32, pitch_up=2.00)
    s0 = int(round(tr["t_nope"] * SAMPLE_RATE))
    cnt = int(round(0.48 * SAMPLE_RATE))
    if 0 <= s0 < n:
        a1 = min(n, s0 + cnt)
        lt = np.arange(a1 - s0) / SAMPLE_RATE
        glass_burst = 0.16 * (
            np.sin(2 * math.pi * 2637 * lt) * np.exp(-lt * 14)
            + np.sin(2 * math.pi * 3520 * lt) * np.exp(-lt * 18)
            + np.sin(2 * math.pi * 4698 * lt) * np.exp(-lt * 22)
        )
        mix[0, s0:a1] += glass_burst * 1.1
        mix[1, s0:a1] += glass_burst * 0.9

    # Zoom-out reverse-whoosh + sonar ping on US Poorest 10% twist & finale shimmer
    for t_ev, fr, amp in [(tr["t_us"], 440.0, 0.15), (tr["t_cta"], 880.0, 0.13)]:
        s0 = int(round(t_ev * SAMPLE_RATE))
        cnt = int(round(0.45 * SAMPLE_RATE))
        if 0 <= s0 < n:
            a1 = min(n, s0 + cnt)
            lt = np.arange(a1 - s0) / SAMPLE_RATE
            sig = amp * (np.sin(2 * math.pi * fr * lt) + 0.4 * np.sin(2 * math.pi * fr * 1.5 * lt)) * np.exp(-lt * 6.0)
            mix[0, s0:a1] += sig
            mix[1, s0:a1] += sig

    mix = np.tanh(mix * 0.94) / 0.94
    pk = float(np.max(np.abs(mix)))
    if pk > 0.92:
        mix *= 0.92 / pk
    return mix


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D — True 3D-Projected Glass Arena Elimination Engine
# ---------------------------------------------------------------------------
def build_html(sim: dict) -> str:
    sim_json = json.dumps(sim, separators=(",", ":"))
    tmpl = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #040610; }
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

  // Safe zone spine: x 44..920 (right 160px clear for IG/YT action rail; bottom 300px clear for captions)
  const SPINE = { x: 44, w: 876, cx: 482, r: 920 };

  const COL = {
    bg0: "#040610", bg1: "#0a1026",
    white: "#f8fafc", dim: "#94a3b8",
    cyan: "#38eff0", cyanHi: "#bdfdff",
    mint: "#22e584", mintHi: "#a6ffd3",
    gold: "#ffd63e", goldHi: "#fff5c2",
    amber: "#ff9e32",
    crim: "#ff3b6b", crimHi: "#ffa0b8",
    indigo: "#5c85ff",
  };

  // Verified World Bank PIP 2026 rungs for the saveable Finale Ladder
  const LADDER = [
    { inc: "$61K+ / yr",  daily: "$167/d", rank: "TOP 1%",     below: "8.20B below", col: "#fff09c", hi: "#ffffff",  badgeBg: "#2e2405", ringId: 0 },
    { inc: "$30.7K / yr", daily: "$84/d",  rank: "TOP 5%",     below: "7.87B below", col: "#ffd63e", hi: "#fff3b8",  badgeBg: "#261c05", ringId: 1 },
    { inc: "$20.3K / yr", daily: "$56/d",  rank: "TOP 10%",    below: "7.46B below", col: "#ff9e32", hi: "#ffe0b0",  badgeBg: "#261505", ringId: 2 },
    { inc: "$10K / yr",   daily: "$27/d",  rank: "TOP 22%",    below: "6.49B below", col: "#22e584", hi: "#a6ffd3",  badgeBg: "#072416", ringId: 3 },
    { inc: "$3.5K / yr",  daily: "$9.6/d", rank: "TOP 50%",    below: "4.14B below", col: "#38eff0", hi: "#bdfdff",  badgeBg: "#072130", ringId: 4 },
    { inc: "$1.1K / yr",  daily: "$3/d",   rank: "BOTTOM 10%", below: "0.81B below", col: "#ff3b6b", hi: "#ffa0b8",  badgeBg: "#290a17", ringId: 5 },
  ];

  // Deterministic abyss star streaks + shatter shards
  const STREAKS = Array.from({ length: 46 }, (_, i) => ({
    x: ((i * 227 + 41) % 1040) + 20,
    y: ((i * 389 + 73) % 1880) + 20,
    len: 16 + (i % 5) * 14,
    spd: 28 + (i % 6) * 18,
    a: 0.05 + (i % 4) * 0.035,
  }));

  const SHARDS = Array.from({ length: 52 }, (_, i) => {
    const ang = (i / 52) * Math.PI * 2 + (i % 3) * 0.12;
    const spd = 230 + (i % 8) * 95;
    return {
      ox: Math.cos(ang) * (40 + (i % 5) * 38),
      oy: Math.sin(ang) * (20 + (i % 4) * 18),
      vx: Math.cos(ang) * spd,
      vy: Math.sin(ang) * spd - 240,
      sz: 9 + (i % 6) * 4.5,
      rot: i * 0.7,
      vr: (i % 2 === 0 ? 1 : -1) * (5 + (i % 5) * 2.4),
      col: i % 3 === 0 ? COL.gold : (i % 3 === 1 ? COL.cyan : "#ffffff"),
    };
  });

  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, u) => a + (b - a) * u;
  const easeOutCubic = u => 1 - Math.pow(1 - clamp(u), 3);
  const easeInOutCubic = u => {
    const c = clamp(u);
    return c < 0.5 ? 4 * c * c * c : 1 - Math.pow(-2 * c + 2, 3) / 2;
  };
  const easeOutBack = u => {
    const c = clamp(u), c1 = 1.70158, c3 = c1 + 1;
    return 1 + c3 * Math.pow(c - 1, 3) + c1 * Math.pow(c - 1, 2);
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

  // Dynamic 3D Camera State: (zoom, cy, squash/pitch, yaw)
  function cameraState(t) {
    const tr = SIM.tr;
    // Keyframes: dramatic progressive zoom as each ring drops, then cinematic zoom-out for US twist,
    // then sleek elevation to top showcase for the saveable ladder finale!
    const keys = [
      { t: 0.0,              z: 0.96, cy: 795, sq: 0.56 },
      { t: 0.85,             z: 1.04, cy: 790, sq: 0.55 },
      { t: tr.t_drop1 - 0.1, z: 1.06, cy: 790, sq: 0.55 },
      { t: tr.t_drop1 + 1.0, z: 1.38, cy: 785, sq: 0.56 },
      { t: tr.t_drop2 - 0.1, z: 1.41, cy: 785, sq: 0.56 },
      { t: tr.t_drop2 + 1.0, z: 1.80, cy: 780, sq: 0.57 },
      { t: tr.t_drop3 - 0.1, z: 1.84, cy: 780, sq: 0.57 },
      { t: tr.t_drop3 + 0.8, z: 2.24, cy: 775, sq: 0.58 },
      { t: tr.t_drop4 - 0.1, z: 2.28, cy: 775, sq: 0.58 },
      { t: tr.t_drop4 + 0.8, z: 2.68, cy: 775, sq: 0.59 },
      { t: tr.t_nope - 0.05, z: 2.74, cy: 775, sq: 0.59 },
      { t: tr.t_nope + 0.95, z: 3.32, cy: 775, sq: 0.61 },
      { t: tr.t_us - 0.35,   z: 3.32, cy: 775, sq: 0.61 },
      { t: tr.t_us + 0.75,   z: 1.04, cy: 805, sq: 0.55 },
      { t: tr.t_cta - 0.15,  z: 1.04, cy: 805, sq: 0.55 },
      { t: tr.t_cta + 0.70,  z: 0.56, cy: 505, sq: 0.50 },
      { t: tr.total_dur,     z: 0.56, cy: 505, sq: 0.50 },
    ];
    let z = 1, cy = 925, sq = 0.55;
    for (let i = 0; i < keys.length - 1; i++) {
      const a = keys[i], b = keys[i + 1];
      if (t >= a.t && t <= b.t) {
        const u = easeInOutCubic((t - a.t) / Math.max(0.001, b.t - a.t));
        z = lerp(a.z, b.z, u);
        cy = lerp(a.cy, b.cy, u);
        sq = lerp(a.sq, b.sq, u);
        break;
      }
    }
    // Gentle continuous orbital rotation so the 3D glass stadium always feels alive!
    const yaw = t * 0.11;
    return { z, cy, sq, yaw, cx: SPINE.cx };
  }

  // Project 3D arena point (wx, wy, wz) -> screen (sx, sy, persp)
  // wz > 0 is UP above the floor; wz < 0 is FALLING into the abyss!
  function proj(wx, wy, wz, cam) {
    const ca = Math.cos(cam.yaw), sa = Math.sin(cam.yaw);
    const rx = wx * ca - wy * sa;
    const ry = wx * sa + wy * ca;
    // Perspective depth factor: front (ry > 0) slightly bigger, back (ry < 0) slightly smaller, falling shrinks!
    const depth = 1.0 + (ry * cam.z) / 1750.0 + (wz * cam.z) / 2200.0;
    const p = clamp(depth, 0.35, 1.85);
    const sx = cam.cx + rx * cam.z * p;
    const sy = cam.cy + ry * cam.z * cam.sq * p - wz * cam.z * p;
    return { sx, sy, ry, p };
  }

  // Live stage telemetry (survivors, income, topPct, accent)
  function stageInfo(t) {
    const tr = SIM.tr;
    if (t >= tr.t_cta)   return { surv: "8.28B", leftN: 500, inc: "FIND YOUR RING",   top: "TOP ?%",   col: COL.gold,  sub: "WHICH RING DO YOU SURVIVE TO?" };
    if (t >= tr.t_us)    return { surv: "6.42B", leftN: 112, inc: "US POOREST 10% ($9.6K)", top: "TOP 22.5%", col: COL.crim, sub: "BEATS 77.6% OF EARTH (>3 IN 4 PEOPLE)" };
    if (t >= tr.t_nope)  return { surv: "83 MILLION", leftN: 5, inc: "$61,000 / YR", top: "TOP 1%",   col: COL.gold,  sub: "ONLY 5 OF 500 STANDING · 8.20B GONE" };
    if (t >= tr.t_drop4) return { surv: "413 MILLION", leftN: 25, inc: "$30,700 / YR", top: "TOP 5%",  col: COL.gold,  sub: "7.87 BILLION DROPPED AWAY" };
    if (t >= tr.t_drop3) return { surv: "825 MILLION", leftN: 50, inc: "$20,300 / YR", top: "TOP 10%", col: COL.amber, sub: "7.46 BILLION DROPPED AWAY" };
    if (t >= tr.t_drop2) return { surv: "1.79 BILLION", leftN: 108, inc: "$10,000 / YR", top: "TOP 22%", col: COL.mint, sub: "6.49 BILLION DROPPED AWAY" };
    if (t >= tr.t_drop1) return { surv: "4.14 BILLION", leftN: 250, inc: "$3,500 / YR", top: "TOP 50%", col: COL.cyan, sub: "HALF OF EARTH (<$10/DAY) JUST VANISHED" };
    if (t >= tr.t_ten_day) return { surv: "8.28 BILLION", leftN: 500, inc: "UNDER $10 / DAY", top: "100%", col: COL.crim, sub: "HALF THE FLOOR IS ABOUT TO DROP..." };
    return { surv: "8.28 BILLION", leftN: 500, inc: "HOW RICH ARE YOU ACTUALLY?", top: "500 = 8.28B", col: COL.cyan, sub: "WATCH THE ARENA DROP BY INCOME" };
  }

  function drawBackground(g, t, cam) {
    const grad = g.createLinearGradient(0, 0, 0, H);
    grad.addColorStop(0, COL.bg0);
    grad.addColorStop(0.45, COL.bg1);
    grad.addColorStop(0.85, "#050918");
    grad.addColorStop(1, "#020308");
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);

    // Abyss vertical speed streaks
    for (const st of STREAKS) {
      const y = (st.y - t * st.spd * (0.7 + cam.z * 0.25)) % H;
      const yy = y < 0 ? y + H : y;
      g.strokeStyle = `rgba(110,180,255,${st.a.toFixed(3)})`;
      g.lineWidth = 1.5;
      g.beginPath(); g.moveTo(st.x, yy); g.lineTo(st.x, yy + st.len); g.stroke();
    }

    // Deep abyss concentric echo rings receding below the arena
    const tr = SIM.tr;
    if (t < tr.t_cta + 0.5) {
      const alphaFade = t >= tr.t_cta ? clamp(1 - (t - tr.t_cta) / 0.5) : 1.0;
      for (let k = 1; k <= 4; k++) {
        const dz = -k * 160;
        const p = proj(0, 0, dz, cam);
        const rx = 430 * cam.z * p.p;
        const ry = 430 * cam.z * cam.sq * p.p;
        g.save();
        g.globalAlpha = (0.14 / k) * alphaFade;
        g.strokeStyle = t >= tr.t_us ? COL.crim : (t >= tr.t_nope ? COL.gold : COL.cyan);
        g.lineWidth = 1.6;
        g.beginPath(); g.ellipse(p.sx, p.sy, rx, ry, 0, 0, Math.PI * 2); g.stroke();
        g.restore();
      }
    }

    // Volumetric spotlight cone shining down from top onto YOU!
    const spotP = proj(0, 0, 0, cam);
    const coneW = (t >= tr.t_cta ? 140 : 125 + 68 / cam.z);
    const coneCol = t >= tr.t_us && t < tr.t_cta ? "255,59,107" : (t >= tr.t_nope && t < tr.t_us ? "255,214,62" : "56,239,240");
    const cg = g.createLinearGradient(spotP.sx, 180, spotP.sx, spotP.sy + 40);
    cg.addColorStop(0, `rgba(${coneCol},0.0)`);
    cg.addColorStop(0.35, `rgba(${coneCol},0.07)`);
    cg.addColorStop(1, `rgba(${coneCol},0.17)`);
    g.fillStyle = cg;
    g.beginPath();
    g.moveTo(spotP.sx - 44, 180);
    g.lineTo(spotP.sx + 44, 180);
    g.lineTo(spotP.sx + coneW, spotP.sy + 26);
    g.lineTo(spotP.sx - coneW, spotP.sy + 26);
    g.closePath();
    g.fill();

    // Top 8px gradient progress bar
    const prog = clamp(t / SIM.totalDur);
    g.fillStyle = "#10172e";
    g.fillRect(0, 0, W, 8);
    const pg = g.createLinearGradient(0, 0, W, 0);
    pg.addColorStop(0, COL.cyan);
    pg.addColorStop(0.45, COL.mint);
    pg.addColorStop(0.75, COL.gold);
    pg.addColorStop(1, COL.crim);
    g.fillStyle = pg;
    g.fillRect(0, 0, W * prog, 8);
  }

  function drawHeader(g, t, st) {
    const tr = SIM.tr;
    const cx = SPINE.cx;

    // Top-left series brand badge + top-right channel stamp
    fillStrokeRRect(g, SPINE.x, 22, 340, 46, 12, "#1c1607", COL.gold, 2.4);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.gold; g.font = `700 23px ${FONT_SANS}`;
    g.fillText("YOU vs 8 BILLION #1", SPINE.x + 170, 45);

    g.textAlign = "right"; g.fillStyle = "#94a3b8"; g.font = `700 18px ${FONT_MONO}`;
    g.fillText("MOVINGDATA", SPINE.r, 45);

    // Floating kinetic HUD
    if (t >= tr.t_cta) {
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white; g.font = `700 54px ${FONT_SANS}`;
      g.fillText("WHICH RING ARE YOU?", cx, 124);

      const pulse = 1 + 0.02 * Math.sin(t * 7.5);
      const ctaTxt = "SAVE THIS CHART · DROP YOUR % BELOW";
      g.save(); g.translate(cx, 196); g.scale(pulse, pulse);
      fillStrokeRRect(g, -356, -28, 712, 56, 16, "#241b05", COL.gold, 2.6);
      g.fillStyle = COL.gold;
      const cPx = fitTextSize(g, ctaTxt, FONT_SANS, 668, 25, 18);
      g.font = `700 ${cPx}px ${FONT_SANS}`;
      g.fillText(ctaTxt, 0, 1);
      g.restore();

      g.fillStyle = COL.cyanHi; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("WORLD BANK PIP 2026 · PER PERSON AFTER TAX (2021 PPP)", cx, 254);
      return;
    }

    // Small uppercase label above hero stat
    g.textAlign = "center"; g.textBaseline = "middle";
    const kicker = t >= tr.t_us ? "US POOREST 10% ($9,600 / YR) STILL OUT-EARNS" : (t >= tr.t_drop1 ? "STILL STANDING IN THE ARENA" : "WORLD BANK PIP 2026 · GLOBAL INCOME ARENA");
    g.fillStyle = t >= tr.t_us ? COL.crimHi : "#94a3b8";
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText(kicker, cx, 94);

    // GIANT HERO NUMBER with impact bounce right after each drop!
    let pop = 0;
    for (const dt of [tr.t_drop1, tr.t_drop2, tr.t_drop3, tr.t_drop4, tr.t_nope, tr.t_us]) {
      const d = t - dt;
      if (d >= 0 && d < 0.35) pop = Math.max(pop, Math.sin((d / 0.35) * Math.PI) * 0.12);
    }
    g.save();
    g.translate(cx, 152);
    g.scale(1 + pop, 1 + pop);
    g.fillStyle = st.col;
    const heroTxt = t >= tr.t_us ? "6.42 BILLION" : st.surv;
    const hPx = fitTextSize(g, heroTxt, FONT_SANS, SPINE.w - 40, 82, 54);
    g.font = `700 ${hPx}px ${FONT_SANS}`;
    g.shadowColor = st.col; g.shadowBlur = 22;
    g.fillText(heroTxt, 0, 0);
    g.shadowBlur = 0;
    g.restore();

    // Sleek 2-pill inline telemetry bar (Income cutoff + Global Rank)
    const pillY = 226;
    const leftTxt = st.inc;
    const rightTxt = st.top;
    fillStrokeRRect(g, SPINE.x + 12, pillY - 25, 560, 50, 15, "rgba(10,18,38,0.86)", st.col, 2.2);
    g.fillStyle = COL.white;
    const lPx = fitTextSize(g, leftTxt, FONT_MONO, 524, 24, 16);
    g.font = `700 ${lPx}px ${FONT_MONO}`;
    g.fillText(leftTxt, SPINE.x + 292, pillY);

    fillStrokeRRect(g, SPINE.x + 592, pillY - 25, 272, 50, 15, t >= tr.t_nope && t < tr.t_us ? "#291f04" : "rgba(10,18,38,0.92)", st.col, 2.6);
    g.fillStyle = st.col;
    const rPx = fitTextSize(g, rightTxt, FONT_SANS, 244, 27, 18);
    g.font = `700 ${rPx}px ${FONT_SANS}`;
    g.fillText(rightTxt, SPINE.x + 728, pillY);

    // Crisp floating status line
    g.fillStyle = st.col; g.font = `700 18px ${FONT_MONO}`;
    g.fillText(st.sub, cx, 274);

    // Sleek 5-round survival progress stepper (y = 326) bridging header and 3D stage!
    const steps = [
      { lbl: "$3.5K", sub: "50%", t: tr.t_drop1, col: COL.cyan },
      { lbl: "$10K",  sub: "22%", t: tr.t_drop2, col: COL.mint },
      { lbl: "$20.3K",sub: "10%", t: tr.t_drop3, col: COL.amber },
      { lbl: "$30.7K",sub: "5%",  t: tr.t_drop4, col: COL.gold },
      { lbl: t >= tr.t_nope ? "$61K" : "$???",  sub: "1%",  t: tr.t_nope,  col: "#fff09c" },
    ];
    const sy = 330;
    const xL = SPINE.x + 68, xR = SPINE.r - 68;
    // Connecting track line
    g.strokeStyle = "#1d2d52"; g.lineWidth = 3;
    g.beginPath(); g.moveTo(xL, sy); g.lineTo(xR, sy); g.stroke();
    let passedIdx = -1;
    for (let i = 0; i < steps.length; i++) if (t >= steps[i].t) passedIdx = i;
    if (passedIdx >= 0) {
      const pxEnd = xL + (passedIdx / (steps.length - 1)) * (xR - xL);
      const sg = g.createLinearGradient(xL, 0, xR, 0);
      sg.addColorStop(0, COL.cyan); sg.addColorStop(0.5, COL.mint); sg.addColorStop(1, COL.gold);
      g.strokeStyle = sg; g.lineWidth = 3.5;
      g.beginPath(); g.moveTo(xL, sy); g.lineTo(pxEnd, sy); g.stroke();
    }
    for (let i = 0; i < steps.length; i++) {
      const s = steps[i];
      const sx = xL + (i / (steps.length - 1)) * (xR - xL);
      const done = t >= s.t;
      const cur = i === passedIdx;
      const r = cur ? 13 : (done ? 10 : 8);
      g.save();
      if (cur) { g.shadowColor = s.col; g.shadowBlur = 14; }
      g.fillStyle = done ? s.col : "#0c152e";
      g.strokeStyle = done ? "#ffffff" : "#2f4370";
      g.lineWidth = cur ? 2.5 : 1.8;
      g.beginPath(); g.arc(sx, sy, r, 0, Math.PI * 2); g.fill(); g.stroke();
      g.restore();

      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = done ? COL.white : "#64748b";
      g.font = `700 17px ${FONT_MONO}`;
      g.fillText(s.lbl, sx, sy + 26);
      g.fillStyle = done ? s.col : "#475569";
      g.font = `700 14px ${FONT_MONO}`;
      g.fillText("TOP " + s.sub, sx, sy + 46);
    }
  }

  // Draw a single 3D beveled glass wedge tile (either intact, trembling/cracking, falling, or ghost!)
  function drawWedge(g, w, rs, t, cam, ghostMode) {
    const dt = t - w.dt;
    const isFalling = !ghostMode && dt >= 0;
    if (isFalling && dt > 1.75) return; // vanished into abyss

    // Micro-tremble right before collapse!
    const warning = !ghostMode && t >= w.wt && t < w.dt;
    let dx = 0, dy = 0, dz = 0, alpha = 1.0;
    let rIn = rs.rIn, rOut = rs.rOut;

    if (warning) {
      const wu = clamp((t - w.wt) / Math.max(0.1, w.dt - w.wt));
      const shk = wu * 3.5;
      dx = Math.sin(t * 70 + w.a0 * 9) * shk;
      dy = Math.cos(t * 63 + w.a0 * 7) * shk;
    } else if (isFalling) {
      // Real 3D gravity plunge + outward fling + fade into abyss!
      dx = w.vx * dt;
      dy = w.vy * dt;
      dz = -580 * dt * dt;
      alpha = clamp(1.0 - (dt - 0.55) / 1.15);
      // Slight tilt illusion by narrowing radial thickness as tile tumbles
      const tScale = Math.max(0.28, Math.abs(Math.cos(dt * w.tilt * 2.4)));
      const rm = 0.5 * (rIn + rOut), rh = 0.5 * (rOut - rIn) * tScale;
      rIn = rm - rh; rOut = rm + rh;
    }

    const segs = 3;
    const topPts = [];
    const botPts = [];
    const thick = ghostMode ? 4 : 11;
    for (let i = 0; i <= segs; i++) {
      const a = lerp(w.a0, w.a1, i / segs);
      topPts.push(proj(Math.cos(a) * rOut + dx, Math.sin(a) * rOut + dy, dz, cam));
      botPts.push(proj(Math.cos(a) * rOut + dx, Math.sin(a) * rOut + dy, dz - thick, cam));
    }
    const inPts = [];
    for (let i = segs; i >= 0; i--) {
      const a = lerp(w.a0, w.a1, i / segs);
      inPts.push(proj(Math.cos(a) * rIn + dx, Math.sin(a) * rIn + dy, dz, cam));
    }

    g.save();
    g.globalAlpha = ghostMode ? 0.34 : alpha;

    // 1) Extruded 3D glass rim thickness on front-facing outer edge
    if (topPts[1].ry > -40) {
      g.beginPath();
      g.moveTo(topPts[0].sx, topPts[0].sy);
      for (let i = 1; i <= segs; i++) g.lineTo(topPts[i].sx, topPts[i].sy);
      for (let i = segs; i >= 0; i--) g.lineTo(botPts[i].sx, botPts[i].sy);
      g.closePath();
      g.fillStyle = warning ? "rgba(255,59,107,0.45)" : (rs.id === 0 ? "rgba(255,214,62,0.55)" : "rgba(18,34,74,0.72)");
      g.fill();
    }

    // 2) Top glass tile surface
    g.beginPath();
    g.moveTo(topPts[0].sx, topPts[0].sy);
    for (let i = 1; i <= segs; i++) g.lineTo(topPts[i].sx, topPts[i].sy);
    for (let i = 0; i <= segs; i++) g.lineTo(inPts[i].sx, inPts[i].sy);
    g.closePath();

    if (warning) {
      const fl = 0.5 + 0.5 * Math.sin(t * 28 + w.a0 * 4);
      g.fillStyle = `rgba(255,59,107,${(0.18 + 0.24 * fl).toFixed(2)})`;
      g.strokeStyle = COL.crim;
      g.lineWidth = 2.2;
    } else if (ghostMode) {
      g.fillStyle = rs.id >= 4 ? "rgba(255,59,107,0.22)" : "rgba(40,65,115,0.16)";
      g.strokeStyle = rs.id >= 4 ? "rgba(255,90,130,0.55)" : "rgba(100,140,210,0.35)";
      g.lineWidth = 1.2;
    } else {
      g.fillStyle = rs.fill;
      g.strokeStyle = isFalling ? COL.crimHi : rs.edge + "99";
      g.lineWidth = rs.id === 0 ? 2.4 : 1.3;
    }
    g.fill();
    g.stroke();

    // Jagged crack lightning highlight during warning!
    if (warning) {
      g.strokeStyle = "#ffffff";
      g.lineWidth = 1.6;
      g.beginPath();
      g.moveTo(topPts[1].sx, topPts[1].sy);
      g.lineTo((topPts[1].sx + inPts[2].sx) * 0.5 + 4, (topPts[1].sy + inPts[2].sy) * 0.5);
      g.lineTo(inPts[2].sx, inPts[2].sy);
      g.stroke();
    }
    g.restore();
  }

  // Draw a lively stylized 3D human figure (standing + bobbing, OR flinging arms UP while falling!)
  function drawFigure(g, fig, rs, t, cam, ghostMode) {
    const dt = t - fig.dt;
    const isFalling = !ghostMode && dt >= 0;
    if (isFalling && dt > 1.75) return;

    let wx = fig.x, wy = fig.y, wz = 0, alpha = 1.0, rot = 0;
    if (isFalling) {
      wx += fig.vx * dt;
      wy += fig.vy * dt;
      wz = -620 * dt * dt + 42 * dt; // tiny startled pop upward before plunging down!
      alpha = clamp(1.0 - (dt - 0.55) / 1.10);
      rot = fig.spin * dt;
    } else {
      // Lively subtle crowd breathing/bobbing
      wz = Math.max(0, Math.sin(t * fig.sp + fig.ph)) * (fig.you ? 3.5 : 2.0);
    }

    const pt = proj(wx, wy, wz, cam);
    const sc = cam.z * pt.p * fig.h;
    const bodyH = 12.5 * sc;
    const headR = 3.2 * sc;

    g.save();
    g.globalAlpha = ghostMode ? 0.55 : alpha;

    // Ground shadow for intact figures
    if (!isFalling && !ghostMode) {
      const shP = proj(wx, wy, 0, cam);
      g.fillStyle = fig.you ? "rgba(56,239,240,0.38)" : "rgba(0,0,0,0.42)";
      g.beginPath();
      g.ellipse(shP.sx, shP.sy, (fig.you ? 9 : 4.2) * sc, (fig.you ? 5 : 2.2) * sc, 0, 0, Math.PI * 2);
      g.fill();
    }

    // Neon falling streak trail!
    if (isFalling && dt > 0.08 && sc > 0.3) {
      const trP = proj(wx - fig.vx * 0.06, wy - fig.vy * 0.06, wz + 58 * dt, cam);
      g.strokeStyle = rs.col + "88";
      g.lineWidth = Math.max(1.2, 2.2 * sc);
      g.beginPath(); g.moveTo(pt.sx, pt.sy); g.lineTo(trP.sx, trP.sy); g.stroke();
    }

    g.translate(pt.sx, pt.sy);
    if (rot !== 0) g.rotate(rot);

    // Electric-Cyan YOU character — iconic glowing beacon!
    if (fig.you) {
      const pulse = 0.5 + 0.5 * Math.sin(t * 7.5);
      // Pulsing ring under YOU
      g.strokeStyle = COL.cyan;
      g.lineWidth = Math.max(2, 2.4 * sc);
      g.beginPath();
      g.ellipse(0, 0, (13 + 5 * pulse) * sc, (7 + 2.8 * pulse) * sc, 0, 0, Math.PI * 2);
      g.stroke();

      g.shadowColor = COL.cyan; g.shadowBlur = 18;
      g.fillStyle = COL.cyanHi;
      // Capsule torso
      g.beginPath();
      g.moveTo(-4.6 * sc, -1.5 * sc);
      g.lineTo(4.6 * sc, -1.5 * sc);
      g.lineTo(3.4 * sc, -bodyH * 0.85);
      g.lineTo(-3.4 * sc, -bodyH * 0.85);
      g.closePath(); g.fill();
      // Head
      g.beginPath(); g.arc(0, -bodyH - headR * 0.7, headR * 1.18, 0, Math.PI * 2); g.fill();
      g.shadowBlur = 0;

      // Crisp floating "YOU" badge right above your head (always readable!)
      const tagY = -bodyH - headR * 2.5 - 24;
      const tag = SIM.tr.t_cta <= t ? "YOU?" : "YOU";
      fillStrokeRRect(g, -38, tagY - 15, 76, 30, 15, "#051a2a", COL.cyan, 2.4);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = "#ffffff"; g.font = `700 18px ${FONT_SANS}`;
      g.fillText(tag, 0, tagY + 1);
      // tiny downward arrow
      g.fillStyle = COL.cyan;
      g.beginPath(); g.moveTo(-6, tagY + 15); g.lineTo(6, tagY + 15); g.lineTo(0, tagY + 22); g.closePath(); g.fill();
      g.restore();
      return;
    }

    // Standard arena figure (color-coded by ring, or crimson in US-twist ghost view!)
    const fCol = ghostMode
      ? (Math.hypot(fig.x, fig.y) >= 211 ? COL.crim : "#64748b")
      : (isFalling ? COL.crimHi : rs.col);

    g.fillStyle = fCol;
    g.strokeStyle = fCol;
    g.lineCap = "round";

    // Tapered stylized body
    g.beginPath();
    g.moveTo(-2.8 * sc, 0);
    g.lineTo(2.8 * sc, 0);
    g.lineTo(2.1 * sc, -bodyH * 0.82);
    g.lineTo(-2.1 * sc, -bodyH * 0.82);
    g.closePath();
    g.fill();

    // Head
    g.beginPath(); g.arc(0, -bodyH - headR * 0.45, headR, 0, Math.PI * 2); g.fill();

    // Expressive arms! When falling -> arms flung UP in comic panic! When Top-1% -> subtle victory poise!
    if (isFalling && sc > 0.45) {
      g.lineWidth = Math.max(1.2, 1.8 * sc);
      g.beginPath();
      g.moveTo(-2.0 * sc, -bodyH * 0.72); g.lineTo(-6.2 * sc, -bodyH * 1.35);
      g.moveTo(2.0 * sc, -bodyH * 0.72);  g.lineTo(6.2 * sc, -bodyH * 1.35);
      g.stroke();
    } else if (rs.id === 0 && !ghostMode && sc > 0.7) {
      g.shadowColor = COL.gold; g.shadowBlur = 12;
      g.beginPath(); g.arc(0, -bodyH - headR * 0.45, headR * 1.05, 0, Math.PI * 2); g.fill();
      g.shadowBlur = 0;
    }
    g.restore();
  }

  function drawArena3D(g, t, cam) {
    const tr = SIM.tr;
    const isUsGhost = t >= tr.t_us && t < tr.t_cta;
    const isFinale = t >= tr.t_cta;

    // Clip all falling wedges/figures cleanly above the subtitle bar (y <= 1432) so captions stay razor-clean!
    g.save();
    g.beginPath();
    g.rect(0, 0, W, 1432);
    g.clip();

    // 1) Draw all 3D glass wedges (outer-to-inner, then back-to-front by yaw)
    const wedgeList = [];
    for (const w of SIM.wedges) {
      const rs = SIM.rings[w.r];
      const am = 0.5 * (w.a0 + w.a1) + cam.yaw;
      const depthKey = Math.sin(am) * (rs.rIn + rs.rOut);
      wedgeList.push({ w, rs, depthKey });
    }
    wedgeList.sort((a, b) => a.depthKey - b.depthKey);

    for (const item of wedgeList) {
      const ghost = isUsGhost && item.w.r >= 1;
      drawWedge(g, item.w, item.rs, isFinale ? 0.0 : t, cam, ghost);
    }

    // 2) Glowing concentric neon border rims + Frame-0 electric scanner wave!
    for (let rid = 5; rid >= 0; rid--) {
      const rs = SIM.rings[rid];
      const dropT = rid === 5 ? tr.t_drop1 : (rid === 4 ? tr.t_drop2 : (rid === 3 ? tr.t_drop3 : (rid === 2 ? tr.t_drop4 : (rid === 1 ? tr.t_nope : 999))));
      const intact = isFinale || t < dropT;
      if (!intact && !isUsGhost) continue;
      const p0 = proj(0, 0, 0, cam);
      const rx = rs.rOut * cam.z * p0.p;
      const ry = rs.rOut * cam.z * cam.sq * p0.p;
      g.save();
      g.strokeStyle = intact ? rs.edge : "rgba(100,130,190,0.28)";
      g.lineWidth = rid === 0 ? 3.2 : (intact ? 2.2 : 1.2);
      if (rid === 0 && (t >= tr.t_nope || isFinale)) {
        g.shadowColor = COL.gold; g.shadowBlur = 18;
      }
      g.beginPath(); g.ellipse(p0.sx, p0.sy, rx, ry, 0, 0, Math.PI * 2); g.stroke();
      g.restore();
    }

    // Frame-0..4s continuous cyan radar pulse sweeping outward from YOU across the 500-person arena!
    if (t < tr.t_drop1) {
      const waveU = (t * 0.72 + 0.25) % 1.0;
      const p0 = proj(0, 0, 0, cam);
      const wr = 35 + waveU * 405;
      g.save();
      g.globalAlpha = (1 - waveU) * 0.75;
      g.strokeStyle = COL.cyanHi; g.lineWidth = 3.6;
      g.beginPath(); g.ellipse(p0.sx, p0.sy, wr * cam.z * p0.p, wr * cam.z * cam.sq * p0.p, 0, 0, Math.PI * 2); g.stroke();
      g.restore();
    }

    // 3) Draw all 500 living figures sorted back-to-front in 3D space!
    if (!isFinale) {
      const ca = Math.cos(cam.yaw), sa = Math.sin(cam.yaw);
      const sortedFigs = SIM.figures.map(f => ({
        f,
        ry: f.x * sa + f.y * ca,
      })).sort((a, b) => a.ry - b.ry);

      for (const item of sortedFigs) {
        const f = item.f;
        const rs = SIM.rings[f.r];
        const ghost = isUsGhost && f.r >= 1;
        if (!ghost && t - f.dt > 1.75) continue;
        drawFigure(g, f, rs, isUsGhost ? 0.0 : t, cam, ghost);
      }
    } else {
      // Finale compact glowing arena center beacon ("YOU?")
      const p0 = proj(0, 0, 0, cam);
      const pulse = 0.5 + 0.5 * Math.sin(t * 7);
      g.save();
      g.strokeStyle = COL.cyan; g.lineWidth = 2.6;
      g.beginPath(); g.ellipse(p0.sx, p0.sy, 26 + 8 * pulse, 13 + 4 * pulse, 0, 0, Math.PI * 2); g.stroke();
      fillStrokeRRect(g, p0.sx - 44, p0.sy - 20, 88, 36, 18, "#051926", COL.cyan, 2.6);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = "#ffffff"; g.font = `700 20px ${FONT_SANS}`;
      g.fillText("YOU?", p0.sx, p0.sy - 1);
      g.restore();
    }

    // 4) Expanding shockwave rings + floating "-X.XXB GONE!" burst on each floor collapse!
    const events = [
      { t: tr.t_drop1, r: 304, col: COL.cyan,  txt: "-4.14 BILLION GONE!", sub: "< $3,500 / YR" },
      { t: tr.t_drop2, r: 206, col: COL.mint,  txt: "6.49 BILLION BELOW YOU!", sub: "$10,000 / YR · TOP 22%" },
      { t: tr.t_drop3, r: 144, col: COL.amber, txt: "RICHEST 10% ON EARTH!", sub: "$20,300 / YR" },
      { t: tr.t_drop4, r: 100, col: COL.gold,  txt: "TOP 5% · ONLY 25 LEFT!", sub: "$30,700 / YR" },
      { t: tr.t_nope,  r: 50,  col: COL.gold,  txt: "$61,000 = GLOBAL TOP 1%!", sub: "ONLY 5 OF 500 LEFT" },
    ];
    for (const ev of events) {
      const dt = t - ev.t;
      if (dt >= 0 && dt < 2.2 && !isFinale && !isUsGhost) {
        if (dt < 0.75) {
          const u = dt / 0.75;
          const p0 = proj(0, 0, 0, cam);
          const rx = (ev.r + u * 160) * cam.z * p0.p;
          const ry = (ev.r + u * 160) * cam.z * cam.sq * p0.p;
          g.save();
          g.globalAlpha = (1 - u) * 0.85;
          g.strokeStyle = ev.col; g.lineWidth = 4.5 * (1 - u);
          g.beginPath(); g.ellipse(p0.sx, p0.sy, rx, ry, 0, 0, Math.PI * 2); g.stroke();
          g.restore();
        }
        const popU = easeOutBack(dt / 0.28);
        const fadeOut = dt > 1.65 ? clamp(1 - (dt - 1.65) / 0.55) : 1.0;
        const py = 1235 - dt * 16;
        g.save();
        g.globalAlpha = fadeOut;
        g.translate(SPINE.cx, py);
        g.scale(0.85 + 0.15 * popU, 0.85 + 0.15 * popU);
        fillStrokeRRect(g, -290, -40, 580, 82, 18, "rgba(6,11,26,0.92)", ev.col, 2.8);
        g.textAlign = "center"; g.textBaseline = "middle";
        g.fillStyle = ev.col;
        const p1 = fitTextSize(g, ev.txt, FONT_SANS, 540, 31, 20);
        g.font = `700 ${p1}px ${FONT_SANS}`;
        g.fillText(ev.txt, 0, -10);
        g.fillStyle = COL.white; g.font = `700 18px ${FONT_MONO}`;
        g.fillText(ev.sub, 0, 22);
        g.restore();
      }
    }

    // 5) Holographic "$1,000,000+? PRIVATE JETS?" dome cleanly ABOVE the arena BEFORE "Nope."!
    if (t >= tr.t_gate && t < tr.t_nope) {
      const u = easeOutCubic((t - tr.t_gate) / 0.28);
      const pulse = 0.5 + 0.5 * Math.sin(t * 9.5);
      const gy = 486;
      g.save(); g.globalAlpha = u;
      fillStrokeRRect(g, SPINE.cx - 320, gy - 54, 640, 112, 20, `rgba(12,26,48,${(0.88 + 0.08 * pulse).toFixed(2)})`, COL.cyan, 3.2);
      g.setLineDash([12, 8]);
      rrectPath(g, SPINE.cx - 310, gy - 44, 620, 92, 15);
      g.strokeStyle = COL.gold; g.lineWidth = 2.0; g.stroke();
      g.setLineDash([]);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyanHi; g.font = `700 20px ${FONT_MONO}`;
      g.fillText("WHAT PEOPLE THINK GLOBAL TOP 1% TAKES:", SPINE.cx, gy - 18);
      g.fillStyle = COL.gold; g.font = `700 42px ${FONT_SANS}`;
      g.fillText("$1,000,000+ / YR ?", SPINE.cx, gy + 24);
      g.restore();
    }

    // 6) MEGA SHATTER SHARDS exploding outward on "Nope."!
    if (t >= tr.t_nope && t < tr.t_nope + 1.45) {
      const dt = t - tr.t_nope;
      const alpha = clamp(1 - dt / 1.45);
      for (const sh of SHARDS) {
        const sx = SPINE.cx + sh.ox + sh.vx * dt;
        const sy = 500 + sh.oy + sh.vy * dt + 560 * dt * dt;
        g.save();
        g.translate(sx, sy);
        g.rotate(sh.rot + sh.vr * dt);
        g.globalAlpha = alpha;
        g.fillStyle = sh.col;
        g.beginPath();
        g.moveTo(0, -sh.sz); g.lineTo(sh.sz * 0.72, sh.sz * 0.65); g.lineTo(-sh.sz * 0.72, sh.sz * 0.42);
        g.closePath(); g.fill();
        g.restore();
      }
    }

    // 7) US Poorest 10% ($9.6K) Crimson Laser Ring slicing across the 3D ghost stadium!
    if (isUsGhost) {
      const u = easeOutCubic((t - tr.t_us) / 0.45);
      const p0 = proj(0, 0, 0, cam);
      const usR = 211;
      const rx = usR * cam.z * p0.p;
      const ry = usR * cam.z * cam.sq * p0.p;
      g.save(); g.globalAlpha = u;
      g.strokeStyle = COL.crim; g.lineWidth = 5.0;
      g.shadowColor = COL.crim; g.shadowBlur = 24;
      g.beginPath(); g.ellipse(p0.sx, p0.sy, rx, ry, 0, 0, Math.PI * 2); g.stroke();
      g.shadowBlur = 0;

      fillStrokeRRect(g, SPINE.cx - 340, 1175, 680, 96, 18, "rgba(38,10,22,0.94)", COL.crim, 2.8);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white; g.font = `700 28px ${FONT_SANS}`;
      g.fillText("US POOREST 10% ($9,600 / YR)", SPINE.cx, 1207);
      g.fillStyle = COL.gold; g.font = `700 21px ${FONT_MONO}`;
      g.fillText("STILL BEATS 388 OF 500 (77.6% · 6.42B PEOPLE)", SPINE.cx, 1243);
      g.restore();
    }

    g.restore(); // end arena clip above subtitle pill
  }

  // Saveable 6-Rung Global Income Reference Card (slides up cleanly in Finale!)
  function drawFinaleLadder(g, t) {
    const tr = SIM.tr;
    if (t < tr.t_cta) return;
    const uAll = easeOutCubic((t - tr.t_cta) / 0.55);

    const cardX = SPINE.x, cardY = 735, cardW = SPINE.w, cardH = 668;
    g.save();
    g.globalAlpha = uAll;
    g.translate(0, (1 - uAll) * 55);
    fillStrokeRRect(g, cardX, cardY, cardW, cardH, 24, "rgba(8,14,32,0.94)", "#2a3f70", 2.4);

    // Table header
    g.textBaseline = "middle"; g.font = `700 16px ${FONT_MONO}`; g.fillStyle = "#94a3b8";
    g.textAlign = "left";   g.fillText("ANNUAL INCOME (PPP)", cardX + 34, cardY + 34);
    g.textAlign = "center"; g.fillText("PEOPLE BELOW YOU", cardX + 478, cardY + 34);
    g.textAlign = "right";  g.fillText("GLOBAL RANK", cardX + cardW - 34, cardY + 34);

    const rowH = 92;
    const rowStart = cardY + 62;
    for (let i = 0; i < LADDER.length; i++) {
      const row = LADDER[i];
      const ru = easeOutCubic((t - tr.t_cta - i * 0.06) / 0.35);
      const ry = rowStart + i * (rowH + 6);
      const isTop1 = i === 0;
      g.save();
      g.globalAlpha = uAll * ru;
      fillStrokeRRect(
        g, cardX + 20, ry, cardW - 40, rowH - 6, 16,
        isTop1 ? "rgba(48,36,8,0.88)" : "rgba(13,22,46,0.84)",
        isTop1 ? COL.gold : row.col + "66",
        isTop1 ? 2.8 : 1.6
      );

      // Glowing color orb indicator
      g.fillStyle = row.col;
      g.shadowColor = row.col; g.shadowBlur = 12;
      g.beginPath(); g.arc(cardX + 52, ry + 43, 11, 0, Math.PI * 2); g.fill();
      g.shadowBlur = 0;

      // Income + daily subtext
      g.textAlign = "left";
      g.fillStyle = COL.white; g.font = `700 30px ${FONT_SANS}`;
      g.fillText(row.inc, cardX + 80, ry + 32);
      g.fillStyle = "#94a3b8"; g.font = `700 16px ${FONT_MONO}`;
      g.fillText(row.daily + " per person", cardX + 80, ry + 62);

      // People below
      g.textAlign = "center";
      g.fillStyle = row.hi; g.font = `700 22px ${FONT_MONO}`;
      g.fillText(row.below, cardX + 478, ry + 43);

      // Right rank pill
      fillStrokeRRect(g, cardX + cardW - 224, ry + 15, 186, 56, 13, row.badgeBg, row.col, isTop1 ? 2.6 : 1.8);
      g.fillStyle = row.col;
      const rPx = fitTextSize(g, row.rank, FONT_SANS, 164, 26, 18);
      g.font = `700 ${rPx}px ${FONT_SANS}`;
      g.fillText(row.rank, cardX + cardW - 131, ry + 43);
      g.restore();
    }
    g.restore();
  }

  function activeSubtitle(t) {
    const subs = SIM.subtitles;
    for (let i = 0; i < subs.length; i++) if (t >= subs[i].t0 && t < subs[i].t1) return subs[i];
    return subs[subs.length - 1];
  }

  function drawSubtitlePill(g, t, sub) {
    const bx = SPINE.x, by = 1446, bw = SPINE.w, bh = 96;
    fillStrokeRRect(g, bx, by, bw, bh, 20, "rgba(8,14,32,0.92)", "#2b3f6b", 2.0);
    if (!sub || !sub.text) return;

    const cyanKW = new Set(["arena", "half", "humanity", "ten", "thirty-five", "vanish", "six", "billion", "save", "ladder"]);
    const goldKW = new Set(["rich", "twenty", "thirty", "sixty-one", "thousand", "top", "percent", "one", "hundred", "ring", "survive"]);
    const crimKW = new Set(["nope", "poorest", "america", "three", "four", "wildest", "jets", "millions", "drop"]);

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
    g.fillText("Source: World Bank PIP (2026) · 2021 PPP per person after tax · 8.28B pop", SPINE.cx, 1572);
  }

  window.renderFrame = function(t) {
    const tr = SIM.tr;
    // Dynamic camera impact micro-shake on every ring collapse + mega shake on "Nope."!
    let sx = 0, sy = 0;
    const shakes = [
      [tr.t_drop1, 0.20, 6.5],
      [tr.t_drop2, 0.18, 5.5],
      [tr.t_drop3, 0.16, 5.0],
      [tr.t_drop4, 0.16, 5.0],
      [tr.t_nope,  0.28, 11.5],
    ];
    for (const [ts, dur, amp] of shakes) {
      if (t >= ts && t < ts + dur) {
        const u = 1 - (t - ts) / dur;
        sx += Math.sin(t * 95) * amp * u;
        sy += Math.cos(t * 78) * amp * 0.8 * u;
      }
    }

    ctx.save();
    ctx.translate(sx, sy);
    const cam = cameraState(t);
    const st = stageInfo(t);
    drawBackground(ctx, t, cam);
    drawArena3D(ctx, t, cam);
    drawFinaleLadder(ctx, t);
    drawHeader(ctx, t, st);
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
    parser = argparse.ArgumentParser(description="Render ep19 v2 — 3D Glass Arena Elimination")
    parser.add_argument("--qa", default=None, help="Render QA keyframes only ('auto' or comma-separated seconds)")
    args = parser.parse_args()

    load_income_dataset()
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    assert 34.5 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside strict 34.5-42.5s window!"

    tr = build_triggers(beat_windows, beat_words, total_dur)
    figures, wedges = build_crowd_and_wedges(tr)
    print(f"[exp25-v2] Built {len(figures)} living 3D figures across {len(wedges)} beveled glass wedges")

    total_frames = int(round(total_dur * FPS))
    print(f"[exp25-v2] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    sim = {
        "totalDur": total_dur,
        "tr": {k: round(v, 4) for k, v in tr.items() if k != "bw"},
        "rings": RING_SPECS,
        "wedges": wedges,
        "figures": figures,
        "subtitles": subtitles,
    }
    html = build_html(sim)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    html_path = OUT_DIR / "exp_you_vs_8b_income_v2_canvas.html"
    html_path.write_text(html, encoding="utf-8")

    qa_times: list[tuple[str, float]] = [
        ("qa_01_frame0.png", 0.12),
        ("qa_02_drop1_midfall.png", round(tr["t_drop1"] + 0.42, 2)),
        ("qa_03_zoom_top22.png", round(tr["t_drop2"] + 0.55, 2)),
        ("qa_04_gate_1m.png", round(tr["t_nope"] - 0.35, 2)),
        ("qa_05_shatter_top1_diamond.png", round(tr["t_nope"] + 0.60, 2)),
        ("qa_06_us_twist_3d.png", round(tr["t_us"] + 1.15, 2)),
        ("qa_07_finale_ladder.png", round(tr["t_drop"] + 0.35, 2)),
    ]

    with sync_playwright() as p:
        launch_kw = {"headless": True, "args": ["--no-sandbox", "--disable-gpu-sandbox"]}
        if CHROME_PATH:
            launch_kw["executable_path"] = CHROME_PATH
        print(f"[exp25-v2] Launching headless Chromium ({CHROME_PATH or 'bundled'})...")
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

        print("[exp25-v2] Mixing 48 kHz stereo audio...")
        audio = synthesize_mix(voice, tr)
        pk = float(np.max(np.abs(audio)))
        rms_db = 20.0 * math.log10(max(1e-9, float(np.sqrt(np.mean(audio * audio)))))
        print(f"[exp25-v2] Audio stats: peak={pk:.3f}, RMS={rms_db:.1f} dBFS, samples={audio.shape[1]}")

        print(f"[exp25-v2] Encoding {WIDTH}x{HEIGHT} H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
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
    print(f"[exp25-v2] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
