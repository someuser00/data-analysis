#!/usr/bin/env python3
"""
EXPERIMENT #29 — "2026 WRAPPED: Where Did Your 8,760 Hours Go?" [ep41, Multi-Platform Day-0 Special]
1080x1920 @ 30fps | 48 kHz Stereo AAC | 8,760-Cell Luminous Hour Vault (120x73 = 8,760 exact hours)

Verified Primary Data (experiments/data/wrapped_2026_atus_8760h.csv):
  - U.S. Bureau of Labor Statistics, American Time Use Survey (ATUS) 2025 Table 1 (released June 25, 2026):
      * Sleeping:              9.03 h/day = 3,296 hrs/yr (137.3 full days, 37.6%)
      * Working & related:     3.32 h/day = 1,212 hrs/yr ( 50.5 full days, 13.8%)
      * Chores, eating, care:  6.49 h/day = 2,368 hrs/yr ( 98.7 full days, 27.0%)
      * Watching TV (primary): 2.61 h/day =   953 hrs/yr ( 39.7 full days, 10.9%)
      * Games & leisure PC:    0.62 h/day =   226 hrs/yr (  9.4 full days,  2.6%)  [37 min/day, up from 25 min in 2015]
      * Other leisure:         1.01 h/day =   369 hrs/yr ( 15.4 full days,  4.2%)
      * Socializing (friends): 0.58 h/day =   212 hrs/yr (  8.8 full days,  2.4%)  [35 min/day, down from 41 min in 2015]
      * Sports & exercise:     0.34 h/day =   124 hrs/yr (  5.2 full days,  1.4%)
      * Exact Sum = 24.00 h/day = 8,760 hours/year (120 rows x 73 cols = 8,760 cells!)
  - GWI Q2 2026 / DataReportal Digital Overview:
      * Total US online media multitasking = 6h 18m/day (~2,300 hrs = 96 full 24h days/year)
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
DATA_CSV = ROOT / "experiments" / "data" / "wrapped_2026_atus_8760h.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_wrapped_2026"
TTS_CACHE = OUT_DIR / "cache_wrapped_2026_tts"
OUT_VIDEO = OUT_DIR / "exp_wrapped_2026_8760_hours_v1.mp4"

# 7 tight beats: Beat 0 = 9 words, total = 108 words (~36-38s at +0%!)
NARRATION_BEATS = [
    "Where did all your hours go in twenty twenty-six?",
    "Watch every single hour of the year fill this neon grid, using official American time diaries.",
    "Sleep eats nearly four in ten blocks first. Work, meals, and daily chores claim almost half.",
    "Now watch crimson flood in: TV and leisure screens alone swallowed forty-nine full twenty-four-hour days.",
    "Count phones multitasking through the day too, and screens claim ninety-six full days out of your year.",
    "Here is the shock: real time with friends was under nine days, and exercise barely hit five — TV took four times more than friends.",
    "Drop your daily screen hours below and save this before New Year's. Follow for our first 2027 test.",
]
BEAT_GAPS = [0.24, 0.26, 0.28, 0.28, 0.30, 0.26]
LEAD_IN_S = 0.06
TAIL_PAD_S = 0.50

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "forty-nine": ("forty-nine", "forty", "49"),
    "ninety-six": ("ninety-six", "ninety", "96"),
    "nine": ("nine", "9"),
    "five": ("five", "5"),
    "2027": ("2027", "twenty", "twenty-seven"),
}


def load_wrapped_dataset() -> list[dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: list[dict] = []
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows.append(
                {
                    "key": row["key"].strip(),
                    "label": row["label"].strip(),
                    "hours_per_day": float(row["hours_per_day"]),
                    "hours_per_year": int(row["hours_per_year"]),
                    "days_per_year": float(row["days_per_year"]),
                    "pct_of_year": float(row["pct_of_year"]),
                    "color_role": row["color_role"].strip(),
                }
            )
    by_k = {r["key"]: r for r in rows}
    total_hrs = sum(r["hours_per_year"] for r in rows)
    assert total_hrs == 8760, f"Hours must sum to 8760, got {total_hrs}"
    assert by_k["sleep"]["hours_per_year"] == 3296
    assert by_k["tv_watch"]["hours_per_year"] == 953
    assert by_k["games_pc"]["hours_per_year"] == 226
    assert by_k["socializing"]["hours_per_year"] == 212
    assert by_k["exercise"]["hours_per_year"] == 124
    return rows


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
    if mp3_path.exists() and wb_path.exists() and mp3_path.stat().st_size > 500:
        return mp3_path.read_bytes(), json.loads(wb_path.read_text(encoding="utf-8"))

    last_err = None
    for attempt in range(5):
        try:
            comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE, boundary="WordBoundary")
            audio_buf = bytearray()
            words: list[dict] = []
            async for chunk in comm.stream():
                ctype = chunk.get("type")
                if ctype == "audio":
                    audio_buf.extend(chunk["data"])
                elif ctype == "WordBoundary":
                    words.append(
                        {
                            "text": str(chunk.get("text", "")),
                            "offset_s": float(chunk.get("offset", 0)) / 10_000_000.0,
                            "dur_s": float(chunk.get("duration", 0)) / 10_000_000.0,
                        }
                    )
            if len(audio_buf) > 500:
                data = bytes(audio_buf)
                tmp = mp3_path.with_suffix(".tmp.mp3")
                tmp.write_bytes(data)
                tmp.replace(mp3_path)
                wb_path.write_text(json.dumps(words), encoding="utf-8")
                return data, words
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(1.4 * (attempt + 1))
    raise RuntimeError(f"edge-tts failed after retries: {last_err}")


def trim_and_tighten_speech(
    mono: np.ndarray,
    words: list[dict],
    sr: int = SAMPLE_RATE,
    edge_pad_ms: float = 18.0,
    max_pause_s: float = 0.24,
    keep_pause_s: float = 0.15,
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
    print("[exp29] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...", flush=True)

    async def _synth_all():
        return await asyncio.gather(*(synth_beat_tts(txt) for txt in NARRATION_BEATS))

    raw_results = asyncio.run(_synth_all())

    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict]] = []
    for mp3_bytes, wb in raw_results:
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

        clean_tokens = txt.split()
        ev_idx = 0
        aligned: list[dict] = []
        for tok in clean_tokens:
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

        sentences: list[list[dict]] = []
        cur_s: list[dict] = []
        for item in aligned:
            cur_s.append(item)
            if item["word"][-1] in ".?!":
                sentences.append(cur_s)
                cur_s = []
        if cur_s:
            sentences.append(cur_s)

        chunks: list[list[dict]] = []
        for sent in sentences:
            if len(sent) <= 6:
                chunks.append(sent)
                continue
            cur: list[dict] = []
            for idx_w, item in enumerate(sent):
                cur.append(item)
                rem = len(sent) - (idx_w + 1)
                ends_pause = item["word"][-1] in ",:"
                if (ends_pause and len(cur) >= 3 and rem >= 2) or (len(cur) >= 5 and rem >= 2):
                    chunks.append(cur)
                    cur = []
            if cur:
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
    b0, b1, b2, b3, b4, b5, b6 = beat_words

    t_grid = bw[1][0]
    t_sleep = bw[2][0]
    t_work = word_time(b2, ("work", "daily"), bw[2][0] + 2.2, min_t=bw[2][0] + 1.0)
    t_crimson = bw[3][0]
    t_49days = word_time(b3, ("forty-nine", "swallowed"), bw[3][0] + 2.2, min_t=bw[3][0] + 1.0)
    t_96days = bw[4][0]
    t_shock = bw[5][0]
    t_friends = word_time(b5, ("friends", "nine"), bw[5][0] + 1.2, min_t=bw[5][0] + 0.4)
    t_exercise = word_time(b5, ("exercise", "five"), bw[5][1] - 1.2, min_t=t_friends + 0.5)
    t_cta = bw[6][0]
    t_follow = word_time(b6, ("follow", "2027"), bw[6][1] - 1.5, min_t=t_cta + 1.0)

    tr = {
        "t_grid": t_grid,
        "t_sleep": t_sleep,
        "t_work": t_work,
        "t_crimson": t_crimson,
        "t_49days": t_49days,
        "t_96days": t_96days,
        "t_shock": t_shock,
        "t_friends": t_friends,
        "t_exercise": t_exercise,
        "t_cta": t_cta,
        "t_follow": t_follow,
        "total_dur": total_dur,
    }
    print(f"[exp29] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert total_dur - t_follow <= 3.5, f"Final hold too long: {total_dur - t_follow:.2f}s"
    return tr


def synthesize_mix(voice: np.ndarray, tr: dict) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Crisp 116 BPM clockwork time-pulse bed (soft bass + gentle stereo arpeggio shimmer)
    bpm = 116.0
    beat_p = (t * (bpm / 60.0)) % 1.0
    bar_idx = np.floor((t * (bpm / 60.0)) / 4.0).astype(int) % 4
    roots = np.array([65.41, 58.27, 55.00, 61.74])  # C2, Bb1, A1, B1
    f0 = roots[bar_idx]

    kick_env = np.exp(-beat_p * 12.0)
    kick_phase = 2.0 * math.pi * np.cumsum(f0 * (1.0 + 0.85 * np.exp(-beat_p * 22.0))) / SAMPLE_RATE
    sub = 0.052 * np.sin(kick_phase) * kick_env

    # Subtle mechanical clockwork 8th-note tick
    eighth = (t * (bpm / 30.0)) % 1.0
    tick_env = np.exp(-eighth * 55.0)
    tick = 0.014 * np.sin(2.0 * math.pi * 1840.0 * t) * tick_env

    pad_l = 0.022 * (np.sin(2 * math.pi * f0 * 4.0 * t) + 0.35 * np.sin(2 * math.pi * f0 * 6.0 * t + 0.3))
    pad_r = 0.022 * (np.sin(2 * math.pi * f0 * 4.0 * t + 0.2) + 0.35 * np.sin(2 * math.pi * f0 * 6.0 * t))
    bed = np.vstack([sub + tick + pad_l, sub + tick + pad_r])

    # Wide 0.75s anti-pumping ducking (~0.085 under voice, ~0.19 in gaps)
    v_abs = np.abs(voice[0])
    win = int(SAMPLE_RATE * 0.75)
    v_env = np.convolve(v_abs, np.ones(win) / win, mode="same")
    duck = 0.19 - 0.105 * np.clip(v_env * 9.0, 0.0, 1.0)
    mix = bed * (duck * 4.8) + voice

    def add_chime(t_hit: float, freq: float, amp: float = 0.9):
        s0 = int(round(t_hit * SAMPLE_RATE))
        cnt = int(round(0.42 * SAMPLE_RATE))
        if 0 <= s0 < n:
            a1 = min(n, s0 + cnt)
            lt = np.arange(a1 - s0) / SAMPLE_RATE
            boom = 0.22 * amp * np.sin(2 * math.pi * (92 * np.exp(-lt * 6.5)) * lt) * np.exp(-lt * 6.5)
            tone = 0.14 * amp * np.sin(2 * math.pi * freq * lt) * np.exp(-lt * 7.0)
            mix[0, s0:a1] += boom + tone
            mix[1, s0:a1] += boom + tone * 1.04

    add_chime(0.06, 523.25, 0.85)
    add_chime(tr["t_sleep"], 440.00, 0.75)
    add_chime(tr["t_work"], 493.88, 0.75)
    add_chime(tr["t_crimson"], 392.00, 0.95)
    add_chime(tr["t_96days"], 349.23, 0.90)

    # Glass shatter on shock reveal (friends 8.8d / exercise 5.2d!)
    s_sh = int(round(tr["t_shock"] * SAMPLE_RATE))
    c_sh = int(round(0.55 * SAMPLE_RATE))
    if 0 <= s_sh < n:
        a1 = min(n, s_sh + c_sh)
        lt = np.arange(a1 - s_sh) / SAMPLE_RATE
        rng = np.random.RandomState(8760)
        boom = 0.34 * np.sin(2 * math.pi * (86 * np.exp(-lt * 6.0)) * lt) * np.exp(-lt * 5.2)
        shards = 0.20 * rng.randn(lt.size) * np.exp(-lt * 14.0)
        glass = 0.14 * (
            np.sin(2 * math.pi * 2450 * lt) * np.exp(-lt * 16)
            + np.sin(2 * math.pi * 3320 * lt) * np.exp(-lt * 20)
        )
        mix[0, s_sh:a1] += boom + shards + glass
        mix[1, s_sh:a1] += boom + shards * 0.92 + glass * 1.08

    add_chime(tr["t_exercise"], 659.25, 0.85)
    add_chime(tr["t_cta"], 783.99, 0.80)

    f_len = min(int(0.025 * SAMPLE_RATE), n // 10)
    if f_len > 0:
        fade_in = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, f_len)))
        fade_out = 0.5 * (1.0 + np.cos(np.linspace(0.0, math.pi, f_len)))
        mix[:, :f_len] *= fade_in
        mix[:, -f_len:] *= fade_out
    mix = np.tanh(mix * 0.94) / np.tanh(0.94)
    return mix


def build_html(sim: dict) -> str:
    sim_json = json.dumps(sim)
    tmpl = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #070A14; }
  canvas { display: block; width: 1080px; height: 1920px; }
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
(() => {
  const SIM = __SIM_JSON__;
  const tr = SIM.tr;
  const subs = SIM.subtitles;
  const canvas = document.getElementById("c");
  const ctx = canvas.getContext("2d");

  const W = 1080, H = 1920;
  // Safe zone strictly respects right rail (x <= 916) and bottom UI (y <= 1710)
  const GRID_X = 56, GRID_Y = 398, GRID_W = 848, GRID_H = 856;
  const COLS = 73, ROWS = 120; // 73 * 120 = 8,760 EXACT HOURS!

  // Verified BLS ATUS 2025 cumulative boundaries (exact sum = 8760)
  const SEGMENTS = [
    { key: "sleep",   label: "SLEEP",           days: "137.3 DAYS", hrs: 3296, color: "#3B5BDB", glow: "#6384FF" },
    { key: "work",    label: "WORK & COMMUTE",  days: "50.5 DAYS",  hrs: 1212, color: "#F5B82E", glow: "#FFE066" },
    { key: "chores",  label: "CHORES & MEALS",  days: "98.7 DAYS",  hrs: 2368, color: "#475569", glow: "#94A3B8" },
    { key: "other",   label: "OTHER LEISURE",   days: "15.4 DAYS",  hrs:  369, color: "#64748B", glow: "#CBD5E1" },
    { key: "screens", label: "TV + GAMES/PC",   days: "49.1 DAYS",  hrs: 1179, color: "#FF3B5C", glow: "#FF758F" },
    { key: "friends", label: "FRIENDS",         days: "8.8 DAYS",   hrs:  212, color: "#38EFF0", glow: "#8CF9FA" },
    { key: "sport",   label: "EXERCISE",        days: "5.2 DAYS",   hrs:  124, color: "#22C55E", glow: "#6EE7B7" },
  ];
  let acc = 0;
  for (const s of SEGMENTS) { s.start = acc; acc += s.hrs; s.end = acc; }

  // Precompute shatter shards for t_shock
  const SHARDS = [];
  for (let i = 0; i < 42; i++) {
    const a = (i / 42) * Math.PI * 2 + (i % 3) * 0.17;
    const spd = 240 + (i * 53) % 420;
    SHARDS.push({
      x: GRID_X + GRID_W * 0.5 + ((i * 71) % 360 - 180),
      y: GRID_Y + GRID_H * 0.88 + ((i * 29) % 70 - 35),
      vx: Math.cos(a) * spd,
      vy: Math.sin(a) * spd - 160,
      rot: (i * 1.3) % 6.28,
      vr: ((i % 2 === 0 ? 1 : -1) * (4 + (i % 6))),
      sz: 12 + (i % 14),
      col: i % 3 === 0 ? "#38EFF0" : (i % 3 === 1 ? "#FF3B5C" : "#FFE066"),
    });
  }

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function easeOutCubic(u) { u = clamp(u, 0, 1); return 1 - Math.pow(1 - u, 3); }
  function easeInOut(u) { u = clamp(u, 0, 1); return u < 0.5 ? 2 * u * u : 1 - Math.pow(-2 * u + 2, 2) / 2; }

  function rrect(x, y, w, h, r) {
    ctx.beginPath();
    ctx.roundRect(x, y, w, h, r);
  }

  function activeSubtitle(t) {
    for (const s of subs) {
      if (t >= s.t0 && t <= s.t1) return s;
    }
    return subs[subs.length - 1];
  }

  function drawBackground(t) {
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, "#050812");
    g.addColorStop(0.45, "#080D1D");
    g.addColorStop(1, "#050710");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    // Subtle ambient top cyan & bottom crimson radial aura
    const r1 = ctx.createRadialGradient(480, 260, 40, 480, 260, 620);
    r1.addColorStop(0, "rgba(56, 239, 240, 0.11)");
    r1.addColorStop(1, "rgba(56, 239, 240, 0)");
    ctx.fillStyle = r1;
    ctx.fillRect(0, 0, W, H);

    const crimBoost = clamp((t - tr.t_crimson) / 1.0, 0, 1);
    const r2 = ctx.createRadialGradient(480, 1180, 40, 480, 1180, 560);
    r2.addColorStop(0, `rgba(255, 59, 92, ${0.06 + 0.12 * crimBoost})`);
    r2.addColorStop(1, "rgba(255, 59, 92, 0)");
    ctx.fillStyle = r2;
    ctx.fillRect(0, 0, W, H);
  }

  function drawHeader(t) {
    // Series badge (top-left inside safe zone)
    rrect(56, 86, 258, 52, 12);
    ctx.fillStyle = "rgba(56, 239, 240, 0.15)";
    ctx.fill();
    ctx.strokeStyle = "#38EFF0";
    ctx.lineWidth = 2.5;
    ctx.stroke();

    ctx.font = "900 28px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#38EFF0";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText("2026 WRAPPED", 76, 113);

    // Top-right verified tag (kept inside x <= 904)
    rrect(644, 86, 260, 52, 12);
    ctx.fillStyle = "rgba(255, 255, 255, 0.06)";
    ctx.fill();
    ctx.strokeStyle = "rgba(148, 163, 184, 0.35)";
    ctx.lineWidth = 1.8;
    ctx.stroke();
    ctx.font = "700 22px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#CBD5E1";
    ctx.textAlign = "center";
    ctx.fillText("BLS ATUS + GWI 2026", 774, 113);

    // 2-tier contrast hero headline (Frame 0 legible on mute!)
    ctx.textAlign = "left";
    ctx.font = "900 64px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#FFFFFF";
    ctx.fillText("8,760 HRS", 56, 198);

    ctx.fillStyle = "#94A3B8";
    ctx.font = "800 42px 'Liberation Sans', sans-serif";
    ctx.fillText("vs", 376, 200);

    const shockOn = t >= tr.t_shock;
    ctx.font = "900 64px 'Liberation Sans', sans-serif";
    ctx.fillStyle = shockOn ? "#38EFF0" : "#FF3B5C";
    ctx.fillText(shockOn ? "8.8 DAYS" : "49+ DAYS", 442, 198);

    ctx.font = "800 32px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#E2E8F0";
    const subLine = shockOn
      ? "TV TOOK 4.5x MORE OF 2026 THAN FRIENDS"
      : "WHERE EVERY SINGLE HOUR OF YOUR 2026 WENT";
    ctx.fillText(subLine, 56, 256);

    // Live odometer bar above vault
    const fillProg = clamp((t + 0.35) / Math.max(1.0, tr.t_shock + 1.8), 0.08, 1.0);
    const liveHours = Math.min(8760, Math.round(fillProg * 8760));
    rrect(56, 294, 848, 76, 16);
    ctx.fillStyle = "rgba(15, 23, 42, 0.92)";
    ctx.fill();
    ctx.strokeStyle = "rgba(148, 163, 184, 0.30)";
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.font = "800 24px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#94A3B8";
    ctx.fillText("1 CELL = 1 HOUR OF 2026", 80, 333);

    ctx.textAlign = "right";
    ctx.font = "900 36px 'Liberation Mono', monospace";
    ctx.fillStyle = "#38EFF0";
    ctx.fillText(`${liveHours.toLocaleString()} / 8,760 H`, 882, 333);
    ctx.textAlign = "left";
  }

  function computeSegmentProgress(t) {
    // Frame 0 already actively pouring Sleep cells (~700 cells in motion at t=0.0!)
    const pSleep  = easeOutCubic(clamp((t + 0.55) / (tr.t_work - 0.1 + 0.55), 0.18, 1));
    const pWork   = easeOutCubic(clamp((t - tr.t_work + 0.15) / 2.2, 0, 1));
    const pChores = easeOutCubic(clamp((t - (tr.t_work + 1.1)) / 2.6, 0, 1));
    const pOther  = easeOutCubic(clamp((t - (tr.t_crimson - 0.6)) / 1.0, 0, 1));
    const pScreen = easeOutCubic(clamp((t - tr.t_crimson) / 2.8, 0, 1));
    const pFriend = easeOutCubic(clamp((t - tr.t_shock) / 1.2, 0, 1));
    const pSport  = easeOutCubic(clamp((t - tr.t_exercise) / 1.1, 0, 1));
    return [pSleep, pWork, pChores, pOther, pScreen, pFriend, pSport];
  }

  function drawHourVault(t) {
    // Glass outer container
    rrect(GRID_X - 10, GRID_Y - 10, GRID_W + 20, GRID_H + 20, 20);
    ctx.fillStyle = "rgba(10, 16, 32, 0.94)";
    ctx.fill();
    ctx.strokeStyle = "rgba(56, 239, 240, 0.32)";
    ctx.lineWidth = 2.5;
    ctx.stroke();

    const cw = GRID_W / COLS;
    const ch = GRID_H / ROWS;
    const progs = computeSegmentProgress(t);

    // Draw dark obsidian base grid first (subtle empty slots)
    ctx.fillStyle = "rgba(30, 41, 59, 0.42)";
    ctx.fillRect(GRID_X, GRID_Y, GRID_W, GRID_H);

    // Draw each segment row-by-row in crisp horizontal bands + live leading-edge sparks!
    for (let si = 0; si < SEGMENTS.length; si++) {
      const seg = SEGMENTS[si];
      const prog = progs[si];
      if (prog <= 0) continue;
      const filledCount = Math.round(seg.hrs * prog);
      const cStart = seg.start;
      const cEnd = seg.start + filledCount;

      const rStart = Math.floor(cStart / COLS);
      const rEnd = Math.floor((cEnd - 1) / COLS);

      // Highlight active beat segment with subtle pulse
      const pulse = 0.88 + 0.12 * Math.sin(t * 7.5 + si);
      ctx.fillStyle = seg.color;
      ctx.globalAlpha = 0.92;

      // Optimize drawing: full rows as crisp strips with 1.2px vertical cell gap for unmistakable block texture
      for (let r = rStart; r <= rEnd; r++) {
        const rowFirst = r * COLS;
        const x0Idx = Math.max(0, cStart - rowFirst);
        const x1Idx = Math.min(COLS, cEnd - rowFirst);
        if (x1Idx <= x0Idx) continue;
        const rx = GRID_X + x0Idx * cw;
        const ry = GRID_Y + r * ch;
        const rw = (x1Idx - x0Idx) * cw;
        ctx.fillRect(rx, ry + 0.8, rw - 0.8, Math.max(2.0, ch - 1.6));
      }

      // Bright glowing frontier cells while segment is actively filling
      if (prog > 0.01 && prog < 0.995) {
        const leadRow = Math.floor((cEnd - 1) / COLS);
        const leadCol = (cEnd - 1) % COLS;
        const lx = GRID_X + leadCol * cw;
        const ly = GRID_Y + leadRow * ch;
        ctx.globalAlpha = 1.0;
        ctx.fillStyle = "#FFFFFF";
        ctx.fillRect(lx - 2, ly - 1, cw * 3.5, ch + 2);
        // Falling energy sparks into the frontier
        for (let k = 0; k < 5; k++) {
          const spY = ly - 12 - ((t * 280 + k * 23) % 75);
          const spX = clamp(lx + Math.sin(t * 9 + k * 1.9) * 38, GRID_X + 6, GRID_X + GRID_W - 10);
          ctx.fillStyle = seg.glow;
          ctx.globalAlpha = 0.85 * pulse;
          ctx.fillRect(spX, spY, 6, 6);
        }
      }
      ctx.globalAlpha = 1.0;
    }

    // Subtle vertical grid lines every 10 columns for tactile 8,760-cell feel
    ctx.strokeStyle = "rgba(7, 10, 20, 0.42)";
    ctx.lineWidth = 1;
    for (let c = 1; c < COLS; c += 2) {
      const gx = GRID_X + c * cw;
      ctx.beginPath();
      ctx.moveTo(gx, GRID_Y);
      ctx.lineTo(gx, GRID_Y + GRID_H);
      ctx.stroke();
    }

    // Inline glowing band callout pills cleanly overlaid on completed bands (zero collision with EXP gate or shock cards)
    const bandPills = [
      { segIdx: 0, showT: 0.10, hideT: 999, text: "SLEEP: 3,296 HRS (137 DAYS)", bg: "rgba(15,23,42,0.88)", bd: "#6384FF", fg: "#DBEAFE", yOff: 0 },
      { segIdx: 1, showT: tr.t_work + 0.35, hideT: 999, text: "WORK & COMMUTE: 1,212 HRS (51 DAYS)", bg: "rgba(15,23,42,0.90)", bd: "#F5B82E", fg: "#FEF08A", yOff: 0 },
      { segIdx: 2, showT: tr.t_work + 1.65, hideT: 999, text: "CHORES, MEALS & CARE: 2,368 HRS (99 DAYS)", bg: "rgba(15,23,42,0.90)", bd: "#94A3B8", fg: "#E2E8F0", yOff: -12 },
      { segIdx: 4, showT: tr.t_crimson + 0.55, hideT: tr.t_shock - 0.05, text: "TV + GAMES ALONE: 1,179 HRS (49 FULL DAYS)", bg: "rgba(45,8,18,0.95)", bd: "#FF3B5C", fg: "#FFE4E6", yOff: -28 },
    ];
    for (const bp of bandPills) {
      if (t < bp.showT || t >= bp.hideT) continue;
      const seg = SEGMENTS[bp.segIdx];
      const midCell = (seg.start + seg.end) * 0.5;
      const midY = GRID_Y + (midCell / COLS) * ch + (bp.yOff || 0);
      const fadeIn = easeOutCubic(clamp((t - bp.showT) / 0.35, 0, 1));
      const fadeOut = bp.hideT < 900 ? clamp((bp.hideT - t) / 0.20, 0, 1) : 1.0;
      const alpha = fadeIn * fadeOut;
      ctx.save();
      ctx.globalAlpha = alpha;
      const pw = 690, ph = 44;
      const px = GRID_X + (GRID_W - pw) * 0.5;
      rrect(px, midY - ph * 0.5, pw, ph, 12);
      ctx.fillStyle = bp.bg;
      ctx.fill();
      ctx.strokeStyle = bp.bd;
      ctx.lineWidth = 2.4;
      ctx.stroke();
      ctx.font = "900 25px 'Liberation Sans', sans-serif";
      ctx.fillStyle = bp.fg;
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillText(bp.text, GRID_X + GRID_W * 0.5, midY + 1);
      ctx.restore();
    }

    // Beat 4: GWI 96-day multitasking screen callout floating banner cleanly in middle band (zero overlap!)
    if (t >= tr.t_96days && t < tr.t_shock + 0.15) {
      const a = easeOutCubic(clamp((t - tr.t_96days) / 0.35, 0, 1)) * (1 - clamp((t - tr.t_shock) / 0.15, 0, 1));
      ctx.save();
      ctx.globalAlpha = a;
      const bx = GRID_X + 34, by = GRID_Y + 564, bw = GRID_W - 68, bh = 94;
      rrect(bx, by, bw, bh, 16);
      ctx.fillStyle = "rgba(127, 17, 38, 0.96)";
      ctx.fill();
      ctx.strokeStyle = "#FF5C77";
      ctx.lineWidth = 3;
      ctx.stroke();
      ctx.textAlign = "center";
      ctx.font = "900 33px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#FFFFFF";
      ctx.fillText("+ MULTITASKING PHONES: 96 FULL DAYS", bx + bw * 0.5, by + 34);
      ctx.font = "700 23px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#FECDD3";
      ctx.fillText("US online media avg: 6h 18m/day = 2,300 hrs (GWI Q2 2026)", bx + bw * 0.5, by + 68);
      ctx.restore();
    }

    // Holographic Mystery Gate over the bottom 336 cells (Friends + Exercise) UNTIL t_shock!
    const bottomRowY = GRID_Y + (SEGMENTS[5].start / COLS) * ch;
    const bottomH = GRID_Y + GRID_H - bottomRowY;
    if (t < tr.t_shock) {
      const glow = 0.65 + 0.35 * Math.sin(t * 5.2);
      ctx.save();
      ctx.fillStyle = "rgba(10, 22, 42, 0.92)";
      ctx.fillRect(GRID_X, bottomRowY, GRID_W, bottomH);
      // Dashed cyan laser gate line
      ctx.setLineDash([12, 8]);
      ctx.strokeStyle = `rgba(56, 239, 240, ${glow})`;
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.moveTo(GRID_X, bottomRowY);
      ctx.lineTo(GRID_X + GRID_W, bottomRowY);
      ctx.stroke();
      ctx.setLineDash([]);

      // Legible >=23px bold pill cleanly ABOVE the gate line (tight to line so zero collision with red pill)
      rrect(GRID_X + 124, bottomRowY - 44, 600, 38, 10);
      ctx.fillStyle = "#0B162C";
      ctx.fill();
      ctx.strokeStyle = "#38EFF0";
      ctx.lineWidth = 2.4;
      ctx.stroke();
      ctx.textAlign = "center";
      ctx.font = "900 24px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#38EFF0";
      ctx.fillText("EXP: FRIENDS + EXERCISE = ??? DAYS", GRID_X + GRID_W * 0.5, bottomRowY - 24);
      ctx.restore();
    } else {
      // Shatter flying shards for 0.9s after t_shock!
      const dt = t - tr.t_shock;
      if (dt < 0.95) {
        ctx.save();
        for (const sh of SHARDS) {
          const sx = sh.x + sh.vx * dt;
          const sy = sh.y + sh.vy * dt + 520 * dt * dt;
          ctx.save();
          ctx.translate(sx, sy);
          ctx.rotate(sh.rot + sh.vr * dt);
          ctx.globalAlpha = clamp(1 - dt / 0.95, 0, 1);
          ctx.fillStyle = sh.col;
          ctx.beginPath();
          ctx.moveTo(-sh.sz, -sh.sz * 0.5);
          ctx.lineTo(sh.sz, 0);
          ctx.lineTo(-sh.sz * 0.4, sh.sz * 0.7);
          ctx.closePath();
          ctx.fill();
          ctx.restore();
        }
        ctx.restore();
      }

      // Dramatic side-by-side shock badge right above the thin cyan/mint sliver
      const a = easeOutCubic(clamp(dt / 0.35, 0, 1));
      ctx.save();
      ctx.globalAlpha = a;
      const bw = 408, bh = 86;
      const by = bottomRowY - 102;
      // Friends card
      rrect(GRID_X + 10, by, bw, bh, 14);
      ctx.fillStyle = "rgba(8, 36, 48, 0.96)";
      ctx.fill();
      ctx.strokeStyle = "#38EFF0";
      ctx.lineWidth = 3;
      ctx.stroke();
      ctx.textAlign = "center";
      ctx.font = "900 34px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#38EFF0";
      ctx.fillText("FRIENDS: 8.8 DAYS", GRID_X + 10 + bw * 0.5, by + 32);
      ctx.font = "700 22px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#CCFBF1";
      ctx.fillText("212 hrs/yr (35 min/day)", GRID_X + 10 + bw * 0.5, by + 64);

      // Exercise card
      rrect(GRID_X + GRID_W - bw - 10, by, bw, bh, 14);
      ctx.fillStyle = "rgba(6, 40, 26, 0.96)";
      ctx.fill();
      ctx.strokeStyle = "#22C55E";
      ctx.lineWidth = 3;
      ctx.stroke();
      ctx.font = "900 34px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#4ADE80";
      ctx.fillText("EXERCISE: 5.2 DAYS", GRID_X + GRID_W - bw - 10 + bw * 0.5, by + 32);
      ctx.font = "700 22px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#DCFCE7";
      ctx.fillText("124 hrs/yr (20 min/day)", GRID_X + GRID_W - bw - 10 + bw * 0.5, by + 64);
      ctx.restore();
    }
  }

  function drawBottomPanel(t) {
    // Below grid (y = 1280..1535): live "Find Yourself" 2026 Receipt + CTA bar (strictly x <= 904!)
    const py = 1280;
    rrect(56, py, 848, 178, 18);
    ctx.fillStyle = "rgba(12, 19, 36, 0.94)";
    ctx.fill();
    ctx.strokeStyle = t >= tr.t_cta ? "#38EFF0" : "rgba(148, 163, 184, 0.28)";
    ctx.lineWidth = t >= tr.t_cta ? 3.0 : 2.0;
    ctx.stroke();

    const cards = [
      { label: "SLEEP",    val: "137d", col: "#818CF8", show: true },
      { label: "SCREENS",  val: t >= tr.t_96days ? "49-96d" : "49d", col: "#FF3B5C", show: t >= tr.t_crimson - 0.1 },
      { label: "FRIENDS",  val: t >= tr.t_shock ? "8.8d" : "???", col: "#38EFF0", show: true },
      { label: "EXERCISE", val: t >= tr.t_exercise ? "5.2d" : "???", col: "#4ADE80", show: true },
    ];
    const cw = 194, gap = 14, sx = 72;
    for (let i = 0; i < cards.length; i++) {
      const c = cards[i];
      const cx = sx + i * (cw + gap);
      rrect(cx, py + 18, cw, 92, 12);
      ctx.fillStyle = "rgba(7, 10, 20, 0.85)";
      ctx.fill();
      ctx.strokeStyle = c.show ? c.col : "rgba(148,163,184,0.22)";
      ctx.lineWidth = 2;
      ctx.stroke();

      ctx.textAlign = "center";
      ctx.font = "800 20px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#94A3B8";
      ctx.fillText(c.label, cx + cw * 0.5, py + 42);

      ctx.font = "900 34px 'Liberation Sans', sans-serif";
      ctx.fillStyle = c.show ? c.col : "#475569";
      ctx.fillText(c.show ? c.val : "---", cx + cw * 0.5, py + 84);
    }

    // CTA / Self-Location strip at bottom of receipt card
    const ctaPulse = t >= tr.t_cta ? (0.85 + 0.15 * Math.sin(t * 8)) : 0.7;
    rrect(72, py + 122, 816, 42, 10);
    ctx.fillStyle = t >= tr.t_cta ? `rgba(56, 239, 240, ${0.20 * ctaPulse})` : "rgba(30, 41, 59, 0.72)";
    ctx.fill();
    ctx.font = "900 23px 'Liberation Sans', sans-serif";
    ctx.fillStyle = t >= tr.t_cta ? "#38EFF0" : "#CBD5E1";
    ctx.textAlign = "center";
    const ctaText = t >= tr.t_cta
      ? "DROP YOUR DAILY SCREEN HRS · SAVE FOR 2027 · FOLLOW"
      : "YOU? CHECK YOUR PHONE SCREEN TIME RIGHT NOW";
    ctx.fillText(ctaText, 480, py + 144);
  }

  function drawSubtitlePill(t, sub) {
    if (!sub) return;
    // Subtitle pill populated from t = 0.00s, cleanly above safe zone y <= 1650, x <= 904
    const yCenter = 1544;
    const words = sub.words || [];
    ctx.font = "900 40px 'Liberation Sans', sans-serif";
    const maxW = 804;

    // Word-wrap into 1-2 lines
    const lines = [];
    let cur = [];
    let curW = 0;
    const spW = ctx.measureText(" ").width;
    for (const w of words) {
      const ww = ctx.measureText(w.word).width;
      if (cur.length && curW + spW + ww > maxW) {
        lines.push(cur);
        cur = [w];
        curW = ww;
      } else {
        cur.push(w);
        curW = cur.length === 1 ? ww : curW + spW + ww;
      }
    }
    if (cur.length) lines.push(cur);

    const lineH = 50;
    const boxH = lines.length * lineH + 34;
    const boxY = yCenter - boxH * 0.5;
    rrect(56, boxY, 848, boxH, 18);
    ctx.fillStyle = "rgba(6, 10, 22, 0.92)";
    ctx.fill();
    ctx.strokeStyle = "rgba(56, 239, 240, 0.45)";
    ctx.lineWidth = 2.4;
    ctx.stroke();

    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    for (let li = 0; li < lines.length; li++) {
      const ln = lines[li];
      const fullStr = ln.map(x => x.word).join(" ");
      const fullW = ctx.measureText(fullStr).width;
      let x = 480 - fullW * 0.5;
      const ly = boxY + 17 + (li + 0.5) * lineH;
      for (const item of ln) {
        const isNow = t >= item.t0 - 0.03 && t <= item.t1 + 0.06;
        const ww = ctx.measureText(item.word).width;
        if (isNow) {
          rrect(x - 6, ly - 22, ww + 12, 44, 8);
          ctx.fillStyle = "rgba(56, 239, 240, 0.22)";
          ctx.fill();
          ctx.fillStyle = "#38EFF0";
        } else {
          ctx.fillStyle = "#FFFFFF";
        }
        ctx.fillText(item.word, x, ly);
        x += ww + spW;
      }
    }
  }

  function drawFooter() {
    ctx.textAlign = "left";
    ctx.font = "700 20px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#64748B";
    ctx.fillText("Sources: BLS American Time Use Survey 2025 (Table 1) & GWI Q2 2026 | @movingdata_k6q", 56, 1666);
  }

  window.renderFrame = function(t) {
    let sx = 0, sy = 0;
    if (t >= tr.t_shock && t < tr.t_shock + 0.30) {
      const u = 1 - (t - tr.t_shock) / 0.30;
      sx = Math.sin(t * 95) * 14 * u;
      sy = Math.cos(t * 82) * 11 * u;
    }
    ctx.save();
    ctx.translate(sx, sy);
    drawBackground(t);
    drawHeader(t);
    drawHourVault(t);
    drawBottomPanel(t);
    drawSubtitlePill(t, activeSubtitle(t));
    drawFooter();
    ctx.restore();
  };
  window.renderFrame(0.0);
})();
</script>
</body>
</html>"""
    return tmpl.replace("__SIM_JSON__", sim_json)


def main():
    parser = argparse.ArgumentParser(description="Render ep41 2026 WRAPPED — Where Did Your 8,760 Hours Go?")
    parser.add_argument("--qa", default=None, help="Render QA keyframes only ('auto' or comma-separated seconds)")
    args = parser.parse_args()

    load_wrapped_dataset()
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    tr = build_triggers(beat_windows, beat_words, total_dur)
    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 35-42.5s window!"

    total_frames = int(round(total_dur * FPS))
    print(f"[exp29] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    sim = {
        "totalDur": total_dur,
        "tr": {k: round(v, 4) for k, v in tr.items()},
        "subtitles": subtitles,
    }
    html = build_html(sim)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    html_path = OUT_DIR / "exp_wrapped_2026_canvas.html"
    html_path.write_text(html, encoding="utf-8")

    qa_times: list[tuple[str, float]] = [
        ("qa_01_frame0.png", 0.12),
        ("qa_02_sleep_work_drop.png", round(tr["t_work"] + 1.8, 2)),
        ("qa_03_crimson_screens.png", round(tr["t_96days"] + 0.85, 2)),
        ("qa_04_shock_finale.png", round(tr["t_cta"] + 0.85, 2)),
    ]

    with sync_playwright() as p:
        launch_kw = {"headless": True, "args": ["--no-sandbox", "--disable-gpu-sandbox"]}
        if CHROME_PATH:
            launch_kw["executable_path"] = CHROME_PATH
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

        print("[exp29] Mixing 48 kHz stereo audio...")
        audio = synthesize_mix(voice, tr)
        print(f"[exp29] Encoding {WIDTH}x{HEIGHT} H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
        container = av.open(str(OUT_VIDEO), mode="w", options={"movflags": "+faststart"})
        vstream = container.add_stream("libx264", rate=FPS)
        vstream.width = WIDTH
        vstream.height = HEIGHT
        vstream.pix_fmt = "yuv420p"
        vstream.options = {"crf": "17", "preset": "medium", "profile": "high"}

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
    print(f"[exp29] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
