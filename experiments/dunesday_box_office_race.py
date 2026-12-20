#!/usr/bin/env python3
"""
EXPERIMENT #28 — "BOX OFFICE #1: Dunesday Velocity Race — Doomsday vs Dune 3 Acceleration" [ep30, Instagram Track]
1080x1920 @ 30fps | 48 kHz Stereo AAC | 3D Neon Box-Office Launch Bars + Historical Acceleration Divergence Curves

Verified Primary Data (experiments/data/dunesday_box_office_2026.csv, as of Dec 20, 2026):
  - Avengers: Doomsday (Dec 18, 2026):
      * $180M US opening day (NEW ALL-TIME RECORD vs Spider-Man: Brand New Day $169.8M & Endgame $157.5M)
      * $377M est. US opening weekend (tracking #1 all-time vs Brand New Day $360.1M & Endgame $357.1M)
      * $533M+ worldwide entering Saturday ($353M overseas: China $100M+ in 4d, India Rs 274+ Cr net in 3d)
      * 40% Rotten Tomatoes critics score (controversial Infinity Vision rollout)
  - Dune: Part Three (Dec 18, 2026):
      * $40M US opening day (franchise record; nearly matches Dune 1's entire $41M weekend in 1 day; +24% vs Dune 2's $32.2M)
      * $79M-$85M est. US opening weekend (~$84M midpoint; Dune 2 opened at $82.5M -> $715.2M WW at 3.43x legs)
      * $92.4M+ WW by Friday (~$190M est. global opening), BEFORE China releases Dec 31
      * 78% Rotten Tomatoes, A- CinemaScore, 90% Audience, exclusive IMAX for 2 more weeks
  - Verified Historical Benchmarks (No invented projections — explicit benchmark multiplier envelopes):
      * Avengers: Endgame (2019 + Oct 2026 Encore): $2.925B WW (#1 all-time), 2.40x domestic legs
      * Avatar (2009): $2.923B WW (#2 all-time), $77M US wknd -> 9.73x December holiday legs
      * Spider-Man: Brand New Day (Aug 2026): $2.541B WW (#3 all-time), $360.1M US / $927M global wknd
      * Batman v Superman (2016, 29% RT): $166M US wknd -> 1.96x steep cliff-drop benchmark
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
DATA_CSV = ROOT / "experiments" / "data" / "dunesday_box_office_2026.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_dunesday_box_office"
TTS_CACHE = OUT_DIR / "cache_dunesday_tts"
OUT_VIDEO = OUT_DIR / "exp_dunesday_box_office_race_v1.mp4"

# 8 tight beats (~101 words -> ~39-40s runtime, <= 9-word opener, DM-share CTA!)
NARRATION_BEATS = [
    "Avengers Doomsday just broke box office history. One eighty million in one day.",
    "It beat Endgame and Spider-Man—passing half a billion worldwide in forty-eight hours.",
    "In America, China, and India, records fell. Yet beside it, Dune Three is accelerating.",
    "Dune Three hit forty million day one—matching Dune One's entire weekend, before China opens.",
    "Think Doomsday automatically wins three billion? Wait. Critics hammered it at forty percent.",
    "History splits here. Badly reviewed mega-openers drop in week two, while Avatar multiplied nine times.",
    "Dune holds seventy-eight percent, exclusive IMAX, and China's holiday launch. Speed versus legs.",
    "Doom or Dune—who wins by New Year's? Drop your pick, and send this to your movie crew.",
]
BEAT_GAPS = [0.16, 0.16, 0.18, 0.18, 0.20, 0.18, 0.20]
LEAD_IN_S = 0.06
TAIL_PAD_S = 0.50

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "eighty": ("eighty", "80"),
    "forty": ("forty", "40"),
    "three": ("three", "3"),
    "nine": ("nine", "9"),
    "seventy-eight": ("seventy-eight", "seventy", "78"),
}


# ---------------------------------------------------------------------------
# Strict CSV Verification
# ---------------------------------------------------------------------------
def load_box_office_dataset() -> dict:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["key"].strip()] = {
                "title": row["title"].strip(),
                "year": int(row["year"]),
                "us_day1_m": float(row["us_day1_m"]),
                "us_wknd_m": float(row["us_wknd_m"]),
                "ww_wknd_m": float(row["ww_wknd_m"]),
                "us_legs_x": float(row["us_legs_x"]),
                "ww_final_m": float(row["ww_final_m"]),
                "rt_pct": int(row["rt_pct"]),
                "status": row["status"].strip(),
            }
    assert rows["avengers_doomsday"]["us_day1_m"] == 180.0
    assert rows["avengers_doomsday"]["us_wknd_m"] == 377.0
    assert rows["avengers_doomsday"]["ww_wknd_m"] == 533.0
    assert rows["avengers_doomsday"]["rt_pct"] == 40
    assert rows["dune_3"]["us_day1_m"] == 40.0
    assert rows["dune_3"]["us_wknd_m"] == 84.0
    assert rows["dune_3"]["rt_pct"] == 78
    assert rows["avengers_endgame"]["ww_final_m"] == 2925.5
    assert rows["avatar_2009"]["us_legs_x"] == 9.73
    assert rows["spiderman_bnd"]["us_wknd_m"] == 360.1
    assert rows["bvs_2016"]["us_legs_x"] == 1.96
    return rows


# ---------------------------------------------------------------------------
# Audio Helpers (Concurrent edge-tts + WordBoundary + Silence Tightening)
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
                    words.append({
                        "text": str(chunk.get("text", "")),
                        "offset_s": float(chunk.get("offset", 0)) / 10_000_000.0,
                        "dur_s": float(chunk.get("duration", 0)) / 10_000_000.0,
                    })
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
    print("[exp28] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...", flush=True)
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

        disp_tokens = txt.replace("—", " — ").split()
        clean_tokens: list[str] = []
        for tk in disp_tokens:
            if tk == "—" and clean_tokens:
                clean_tokens[-1] = clean_tokens[-1] + "—"
            else:
                clean_tokens.append(tk)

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

        # Sentence-aware chunking (up to 6 words, never orphaning words across .?!)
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
                ends_pause = item["word"][-1] in ",:—"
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
    b0, b1, b2, b3, b4, b5, b6, b7 = beat_words

    t_180 = word_time(b0, ("eighty", "million"), bw[0][0] + 1.8, min_t=bw[0][0] + 0.8)
    t_500 = bw[1][0]
    t_halfb = word_time(b1, ("half", "billion"), bw[1][0] + 1.6, min_t=bw[1][0] + 0.8)

    t_global = bw[2][0]
    t_dune_enter = word_time(b2, ("dune",), bw[2][0] + 2.2, min_t=bw[2][0] + 1.2)

    t_dune_ladder = bw[3][0]
    t_china = word_time(b3, ("china",), bw[3][1] - 1.1, min_t=bw[3][0] + 2.0)

    t_gate = bw[4][0]
    t_wait = word_time(b4, ("wait",), bw[4][0] + 1.9, min_t=bw[4][0] + 1.0)
    t_40rt = word_time(b4, ("forty", "critics"), t_wait + 0.6, min_t=t_wait + 0.2)

    t_split = bw[5][0]
    t_avatar = word_time(b5, ("avatar", "nine"), bw[5][0] + 2.6, min_t=bw[5][0] + 1.4)

    t_dune_legs = bw[6][0]
    t_speed_legs = word_time(b6, ("speed", "legs"), bw[6][1] - 1.1, min_t=bw[6][0] + 2.0)

    t_cta = bw[7][0]
    t_drop = word_time(b7, ("drop",), bw[7][0] + 1.6, min_t=t_cta + 0.7)

    tr = {
        "t_180": t_180,
        "t_500": t_500,
        "t_halfb": t_halfb,
        "t_global": t_global,
        "t_dune_enter": t_dune_enter,
        "t_dune_ladder": t_dune_ladder,
        "t_china": t_china,
        "t_gate": t_gate,
        "t_wait": t_wait,
        "t_40rt": t_40rt,
        "t_split": t_split,
        "t_avatar": t_avatar,
        "t_dune_legs": t_dune_legs,
        "t_speed_legs": t_speed_legs,
        "t_cta": t_cta,
        "t_drop": t_drop,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp28] Beat windows & WordBoundary events:")
    for idx, ((b0s, b1s), ws) in enumerate(zip(bw, beat_words)):
        wc = sum(1 for w in NARRATION_BEATS[idx].split() if any(ch.isalnum() for ch in w))
        wpm = wc / max(0.2, b1s - b0s) * 60.0
        sample_w = ", ".join(f"{w['text']}@{w['t0']:.2f}" for w in ws[:14])
        print(f"  Beat {idx} [{b0s:.2f}s -> {b1s:.2f}s] ({b1s-b0s:.2f}s, {wpm:.0f} wpm): {sample_w}")
    print("[exp28] Key triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:14s} = {v:.2f}s")
    print(f"[exp28] Final hold after t_drop = {total_dur - t_drop:.2f}s (must be <= 3.50s)")
    assert total_dur - t_drop <= 3.5, f"Final hold too long: {total_dur - t_drop:.2f}s"
    return tr


# ---------------------------------------------------------------------------
# 48 kHz Stereo Studio Mix (Cinematic Hans-Zimmer/Avengers Pulse + Impacts)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # 120 BPM cinematic blockbuster pulse (deep sub brass + ticking trailer ostinato!)
    bpm = 120.0
    beat_p = (t * (bpm / 60.0)) % 1.0
    bar_idx = np.floor((t * (bpm / 60.0)) / 4.0).astype(int) % 4
    roots = np.array([55.0, 51.91, 49.0, 58.27])  # A1, G#1, G1, A#1 (cinematic tension)
    f0 = roots[bar_idx]

    kick_env = np.exp(-beat_p * 11.5)
    kick_phase = 2.0 * math.pi * np.cumsum(f0 * (1.0 + 1.15 * np.exp(-beat_p * 24.0))) / SAMPLE_RATE
    sub = 0.060 * np.sin(kick_phase) * kick_env

    sixteenth = (t * (bpm / 15.0)) % 1.0
    tick_env = np.exp(-sixteenth * 45.0) * (0.40 + 0.60 * (np.floor(t * bpm / 30.0) % 2))
    rng_a = np.random.RandomState(2026)
    hiss = rng_a.randn(n)
    hiss_hp = hiss - np.convolve(hiss, np.ones(10) / 10.0, mode="same")
    hat = 0.008 * hiss_hp * tick_env

    # Cinematic stereo brass-pad shimmer
    pad_l = 0.022 * (np.sin(2 * math.pi * f0 * 3.0 * t) + 0.4 * np.sin(2 * math.pi * f0 * 6.0 * t + 0.25))
    pad_r = 0.022 * (np.sin(2 * math.pi * f0 * 3.0 * t + 0.18) + 0.4 * np.sin(2 * math.pi * f0 * 6.0 * t))
    bed = np.vstack([sub + hat + pad_l, sub + hat + pad_r])

    v_abs = np.abs(voice[0])
    win = int(SAMPLE_RATE * 0.080)
    v_env = np.convolve(v_abs, np.ones(win) / win, mode="same")
    duck = 1.0 - 0.66 * np.clip(v_env * 7.0, 0.0, 1.0)
    mix = bed * duck + voice

    def add_boom(t_hit: float, freq: float, amp: float = 1.0):
        s0 = int(round(t_hit * SAMPLE_RATE))
        cnt = int(round(0.45 * SAMPLE_RATE))
        if 0 <= s0 < n:
            a1 = min(n, s0 + cnt)
            lt = np.arange(a1 - s0) / SAMPLE_RATE
            boom = 0.30 * amp * np.sin(2 * math.pi * (98 * np.exp(-lt * 6.5)) * lt) * np.exp(-lt * 6.0)
            chime = 0.15 * amp * np.sin(2 * math.pi * freq * lt) * np.exp(-lt * 6.5)
            mix[0, s0:a1] += boom + chime
            mix[1, s0:a1] += boom + chime * 1.05

    # Launch rocket braaam + record hit + Dune spice chime
    add_boom(0.06, 440.0, 0.90)
    add_boom(tr["t_180"], 587.33, 1.05)
    add_boom(tr["t_halfb"], 659.25, 0.90)
    add_boom(tr["t_dune_ladder"], 523.25, 0.90)

    # Glass shatter on "Wait." (40% Rotten Tomatoes twist!)
    s_sh = int(round(tr["t_wait"] * SAMPLE_RATE))
    c_sh = int(round(0.55 * SAMPLE_RATE))
    if 0 <= s_sh < n:
        a1 = min(n, s_sh + c_sh)
        lt = np.arange(a1 - s_sh) / SAMPLE_RATE
        rng = np.random.RandomState(2026)
        boom = 0.36 * np.sin(2 * math.pi * (88 * np.exp(-lt * 6.0)) * lt) * np.exp(-lt * 5.0)
        shards = 0.22 * rng.randn(lt.size) * np.exp(-lt * 13.0)
        glass = 0.14 * (
            np.sin(2 * math.pi * 2650 * lt) * np.exp(-lt * 15)
            + np.sin(2 * math.pi * 3480 * lt) * np.exp(-lt * 19)
        )
        mix[0, s_sh:a1] += boom + shards + glass
        mix[1, s_sh:a1] += boom + shards * 0.92 + glass * 1.08

    add_boom(tr["t_avatar"], 783.99, 0.85)
    add_boom(tr["t_dune_legs"], 880.00, 0.90)

    f_len = min(int(0.025 * SAMPLE_RATE), n // 10)
    if f_len > 0:
        fade_in = 0.5 * (1.0 - np.cos(np.linspace(0.0, math.pi, f_len)))
        mix[:, :f_len] *= fade_in
        mix[:, -f_len:] *= fade_in[::-1]

    mix = np.tanh(mix * 0.94) / 0.94
    pk = float(np.max(np.abs(mix)))
    if pk > 0.92:
        mix *= 0.92 / pk
    return mix


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D — 3D Neon Box-Office Acceleration Race + Divergence Curves
# ---------------------------------------------------------------------------
def build_html(sim: dict) -> str:
    sim_json = json.dumps(sim, separators=(",", ":"))
    tmpl = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #050712; }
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
  const SPINE = { x: 44, w: 876, cx: 482, r: 920 };

  const COL = {
    bg0: "#050712", bg1: "#0c1126",
    white: "#f8fafc", dim: "#94a3b8",
    cyan: "#38eff0", cyanHi: "#bdfdff",
    mint: "#22e584", mintHi: "#a6ffd3",
    gold: "#ffd63e", goldHi: "#fff5c2",
    amber: "#ff9e32",
    crim: "#ff3b5c", crimHi: "#ffa0b4",
    doom: "#22e584",   // Doctor Doom emerald energy!
    dune: "#ffb830",   // Arrakis spice gold!
  };

  const SHARDS = Array.from({ length: 54 }, (_, i) => {
    const ang = (i / 54) * Math.PI * 2 + (i % 3) * 0.11;
    const spd = 240 + (i % 8) * 95;
    return {
      ox: Math.cos(ang) * (50 + (i % 5) * 45),
      oy: Math.sin(ang) * (20 + (i % 4) * 20),
      vx: Math.cos(ang) * spd,
      vy: Math.sin(ang) * spd - 210,
      sz: 9 + (i % 6) * 4.4,
      rot: i * 0.65,
      vr: (i % 2 === 0 ? 1 : -1) * (5 + (i % 5) * 2.4),
      col: i % 3 === 0 ? COL.crim : (i % 3 === 1 ? COL.doom : COL.dune),
    };
  });

  const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
  const lerp = (a, b, u) => a + (b - a) * u;
  const easeOutCubic = u => 1 - Math.pow(1 - clamp(u), 3);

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
  function fitTextSize(g, txt, fontFam, maxW, startPx, minPx = 13) {
    let px = startPx;
    while (px > minPx) {
      g.font = `700 ${px}px ${fontFam}`;
      if (g.measureText(txt).width <= maxW) return px;
      px -= 1;
    }
    return minPx;
  }

  function drawBackground(g, t) {
    const tr = SIM.tr;
    const grad = g.createLinearGradient(0, 0, 0, H);
    if (t >= tr.t_dune_ladder && t < tr.t_gate) {
      // Warm Arrakis desert-horizon tint during Dune section!
      grad.addColorStop(0, "#120c05");
      grad.addColorStop(0.5, "#1a130a");
      grad.addColorStop(1, "#060508");
    } else if (t >= tr.t_wait && t < tr.t_dune_legs) {
      // High-tension crimson-obsidian split!
      grad.addColorStop(0, "#12050c");
      grad.addColorStop(0.5, "#140b1e");
      grad.addColorStop(1, "#050712");
    } else {
      grad.addColorStop(0, "#04120c");
      grad.addColorStop(0.45, COL.bg1);
      grad.addColorStop(1, "#040610");
    }
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);

    // Full-bleed cinema 3D speed-track grid lines
    g.save();
    g.strokeStyle = t >= tr.t_dune_ladder && t < tr.t_gate ? "rgba(255,184,48,0.08)" : "rgba(34,229,132,0.08)";
    g.lineWidth = 1.2;
    for (let x = -380; x <= W + 380; x += 95) {
      g.beginPath(); g.moveTo(SPINE.cx + (x - SPINE.cx) * 0.22, 306); g.lineTo(x, 1422); g.stroke();
    }
    g.restore();

    // Top 8px gradient progress bar
    const prog = clamp(t / SIM.totalDur);
    g.fillStyle = "#10172e";
    g.fillRect(0, 0, W, 8);
    const pg = g.createLinearGradient(0, 0, W, 0);
    pg.addColorStop(0, COL.doom);
    pg.addColorStop(0.5, COL.dune);
    pg.addColorStop(1, COL.crim);
    g.fillStyle = pg;
    g.fillRect(0, 0, W * prog, 8);
  }

  function drawHeader(g, t) {
    const tr = SIM.tr;
    const cx = SPINE.cx;

    // Top-left series badge + top-right stamp
    fillStrokeRRect(g, SPINE.x, 22, 270, 46, 12, "#1c1506", COL.dune, 2.4);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.dune; g.font = `700 23px ${FONT_SANS}`;
    g.fillText("BOX OFFICE #1", SPINE.x + 135, 45);

    g.textAlign = "right"; g.fillStyle = "#94a3b8"; g.font = `700 18px ${FONT_MONO}`;
    g.fillText("DUNESDAY · DEC 2026", SPINE.r, 45);

    if (t >= tr.t_cta) {
      g.textAlign = "center";
      g.fillStyle = COL.white; g.font = `700 54px ${FONT_SANS}`;
      g.fillText("DOOM OR DUNE?", cx, 122);

      const pulse = 1 + 0.022 * Math.sin(t * 7.5);
      const ctaTxt = "DROP YOUR PICK · SEND TO YOUR MOVIE CREW";
      g.save(); g.translate(cx, 194); g.scale(pulse, pulse);
      fillStrokeRRect(g, -380, -28, 760, 56, 16, "#241b05", COL.gold, 2.6);
      g.fillStyle = COL.gold;
      const cPx = fitTextSize(g, ctaTxt, FONT_SANS, 720, 24, 17);
      g.font = `700 ${cPx}px ${FONT_SANS}`;
      g.fillText(ctaTxt, 0, 1);
      g.restore();

      g.fillStyle = COL.cyanHi; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("WHICH MOVIE WINS BY NEW YEAR'S?", cx, 254);
      return;
    }

    // Dynamic Hero Stat Counter Header!
    let kicker = "AVENGERS: DOOMSDAY · ALL-TIME DAY 1 RECORD";
    let heroVal = "$180M DAY 1";
    let heroCol = COL.doom;
    let subBar = "BEATS ENDGAME ($158M) & SPIDER-MAN ($170M)";
    let subCol = COL.cyanHi;

    if (t >= tr.t_dune_legs) {
      kicker = "DUNE: PART THREE · HOLIDAY ACCELERATION";
      heroVal = "78% RT · IMAX";
      heroCol = COL.dune;
      subBar = "A- CINEMASCORE · 90% AUDIENCE · CHINA DEC 31";
      subCol = COL.goldHi;
    } else if (t >= tr.t_avatar) {
      kicker = "THE DECEMBER HOLIDAY MULTIPLIER EFFECT";
      heroVal = "9.7x LEGS";
      heroCol = COL.cyan;
      subBar = "AVATAR OPENED $77M -> REACHED $2.92B WORLDWIDE";
      subCol = COL.cyanHi;
    } else if (t >= tr.t_wait) {
      kicker = "THE CRITICS vs CASH WARNING SIGNAL";
      heroVal = "40% ROTTEN";
      heroCol = COL.crim;
      subBar = "SUB-50% MEGA-OPENERS DROP HARD IN WEEK 2 (BvS: 1.96x)";
      subCol = COL.crimHi;
    } else if (t >= tr.t_dune_ladder) {
      kicker = "DUNE: PART THREE · FRANCHISE RECORD DAY 1";
      heroVal = "$40M DAY 1";
      heroCol = COL.dune;
      subBar = "NEARLY MATCHED DUNE 1'S ENTIRE $41M WEEKEND IN 1 DAY";
      subCol = COL.gold;
    } else if (t >= tr.t_global) {
      kicker = "GLOBAL 48-HOUR EXPLOSION · DEC 18-20, 2026";
      heroVal = "$533M+ WW";
      heroCol = COL.doom;
      subBar = "USA $180M · CHINA $100M+ · INDIA Rs 274 Cr (3 DAYS)";
      subCol = COL.gold;
    } else if (t >= tr.t_500) {
      const m = Math.round(lerp(180, 533, easeOutCubic((t - tr.t_500) / 1.4)));
      kicker = "DOOMSDAY WORLDWIDE IN 48 HOURS";
      heroVal = `$${m}M WW`;
      heroCol = COL.doom;
      subBar = "EST. $377M US WEEKEND · FASTEST LAUNCH IN HISTORY";
      subCol = COL.mintHi;
    } else {
      const d1 = Math.round(lerp(95, 180, easeOutCubic(t / Math.max(0.4, tr.t_180))));
      heroVal = `$${d1}M DAY 1`;
    }

    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = "#94a3b8"; g.font = `700 18px ${FONT_MONO}`;
    g.fillText(kicker, cx, 94);

    g.fillStyle = heroCol;
    const hPx = fitTextSize(g, heroVal, FONT_MONO, SPINE.w - 28, 86, 48);
    g.font = `700 ${hPx}px ${FONT_MONO}`;
    g.shadowColor = heroCol; g.shadowBlur = 24;
    g.fillText(heroVal, cx, 166);
    g.shadowBlur = 0;

    fillStrokeRRect(g, SPINE.x + 14, 226, SPINE.w - 28, 48, 14, "rgba(8,14,32,0.92)", subCol + "99", 2.0);
    g.fillStyle = subCol;
    const sPx = fitTextSize(g, subBar, FONT_MONO, SPINE.w - 60, 17, 13);
    g.font = `700 ${sPx}px ${FONT_MONO}`;
    g.fillText(subBar, cx, 250);
  }

  // Upper Arena (y = 304..816): 3D Neon Opening-Speed Race Bars OR Dune Franchise Acceleration Ladder!
  function drawVelocityBars(g, t) {
    const tr = SIM.tr;
    if (t >= tr.t_cta) return;

    const ax = SPINE.x, ay = 304, aw = SPINE.w, ah = 510;
    const isDuneMode = t >= tr.t_dune_ladder && t < tr.t_gate;
    fillStrokeRRect(g, ax, ay, aw, ah, 24, "rgba(6,10,24,0.92)", isDuneMode ? "#5c4218" : "#1d3852", 2.4);

    g.save();
    rrectPath(g, ax + 2, ay + 2, aw - 4, ah - 4, 22);
    g.clip();

    if (isDuneMode) {
      // DUNE FRANCHISE ACCELERATION LADDER (Dune 1 -> Dune 2 -> Dune 3!)
      g.textAlign = "left"; g.textBaseline = "middle";
      g.fillStyle = COL.dune; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("DUNE FRANCHISE ACCELERATION (US OPENING)", ax + 24, ay + 34);
      g.textAlign = "right"; g.fillStyle = COL.cyanHi;
      g.fillText("CHINA OPENS DEC 31", ax + aw - 24, ay + 34);

      const dRows = [
        { name: "DUNE (2021)",       val: 41.0,  tag: "$41M WKND -> $408M WW (2.7x)",  col: "#94a3b8", delay: 0.0 },
        { name: "DUNE: PART TWO",    val: 82.5,  tag: "$82.5M WKND -> $715M WW (3.4x)",col: COL.amber, delay: 0.22 },
        { name: "DUNE: PART THREE",  val: 84.0,  tag: "$40M DAY 1 · $84M EST. (IMAX)", col: COL.dune,  delay: 0.45 },
      ];
      const maxM = 100.0;
      const bx0 = ax + 26, bwMax = aw - 52;
      for (let i = 0; i < dRows.length; i++) {
        const r = dRows[i];
        const u = easeOutCubic((t - tr.t_dune_ladder - r.delay) / 0.65);
        const ry = ay + 82 + i * 134;
        g.textAlign = "left"; g.fillStyle = i === 2 ? COL.white : "#cbd5e1";
        g.font = `700 24px ${FONT_SANS}`;
        g.fillText(r.name, bx0, ry + 14);
        g.textAlign = "right"; g.fillStyle = r.col; g.font = `700 18px ${FONT_MONO}`;
        g.fillText(r.tag, bx0 + bwMax, ry + 14);

        // 3D beveled glowing race bar
        fillStrokeRRect(g, bx0, ry + 36, bwMax, 58, 14, "#0f172a", "#263554", 1.6);
        const fw = Math.max(24, (r.val / maxM) * bwMax * u);
        const bg = g.createLinearGradient(bx0, 0, bx0 + fw, 0);
        bg.addColorStop(0, r.col + "66");
        bg.addColorStop(1, r.col);
        if (i === 2) { g.shadowColor = COL.dune; g.shadowBlur = 18; }
        fillStrokeRRect(g, bx0 + 2, ry + 38, fw - 4, 54, 12, bg, null, 0);
        g.shadowBlur = 0;

        // Inside-bar acceleration pill
        g.textAlign = "left"; g.fillStyle = "#050712"; g.font = `700 22px ${FONT_MONO}`;
        const pctTxt = i === 0 ? "1.0x BASE" : (i === 1 ? "2.0x JUMP" : "2.05x + HOLIDAYS!");
        if (fw > 210) g.fillText(pctTxt, bx0 + 18, ry + 66);
      }
      g.restore();
      return;
    }

    // OPENING-WEEKEND SPEED SHOWDOWN (All-Time US Opening Weekend Pace!)
    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = "#94a3b8"; g.font = `700 17px ${FONT_MONO}`;
    g.fillText("ALL-TIME US OPENING WEEKEND VELOCITY", ax + 24, ay + 32);
    g.textAlign = "right";
    g.fillStyle = t >= tr.t_wait ? COL.crim : COL.doom;
    g.fillText(t >= tr.t_wait ? "DOOMSDAY: 40% RT RISK" : "NEW #1 LAUNCH RECORD!", ax + aw - 24, ay + 32);

    const bars = [
      { name: "AVENGERS: DOOMSDAY (2026)", val: 377.0, sub: t >= tr.t_wait ? "$180M DAY 1 · $377M EST · 40% RT" : "$180M DAY 1 · $377M EST · #1 EVER", col: COL.doom,  hi: true },
      { name: "SPIDER-MAN: BRAND NEW DAY", val: 360.1, sub: "$170M DAY 1 · $2.54B WW (AUG '26)", col: COL.cyan,  hi: false },
      { name: "AVENGERS: ENDGAME (2019)",  val: 357.1, sub: "$158M DAY 1 · $2.925B #1 WW",       col: COL.gold,  hi: false },
      { name: "DUNE: PART THREE (2026)",   val: 84.0,  sub: t >= tr.t_dune_legs ? "$40M DAY 1 · $84M EST · 78% RT" : "$40M DAY 1 · $84M EST · DUNE RECORD", col: COL.dune,  hi: t >= tr.t_dune_enter },
      { name: "AVATAR (2009 · #2 ALL-TIME)",val: 77.0, sub: "SLOW $77M START -> 9.7x -> $2.92B!", col: "#60a5fa", hi: t >= tr.t_avatar },
    ];
    const maxWVal = 405.0;
    const bx0 = ax + 24, bwMax = aw - 48;

    for (let i = 0; i < bars.length; i++) {
      const b = bars[i];
      const ry = ay + 64 + i * 86;
      // Frame-0 motion already accelerating smoothly!
      const prog = i === 0
        ? lerp(0.55, 1.0, easeOutCubic(t / Math.max(0.5, tr.t_500)))
        : easeOutCubic((t + 0.35 - i * 0.14) / 0.85);
      const fw = Math.max(18, (b.val / maxWVal) * bwMax * prog);

      g.textAlign = "left"; g.fillStyle = b.hi ? COL.white : "#cbd5e1";
      g.font = `700 19px ${FONT_SANS}`;
      g.fillText(b.name, bx0, ry + 11);
      g.textAlign = "right"; g.fillStyle = b.hi ? b.col : "#94a3b8";
      g.font = `700 15px ${FONT_MONO}`;
      g.fillText(b.sub, bx0 + bwMax, ry + 11);

      fillStrokeRRect(g, bx0, ry + 26, bwMax, 40, 10, "#0d1428", b.hi ? b.col + "aa" : "#1e2e4f", b.hi ? 2.2 : 1.4);
      const bg = g.createLinearGradient(bx0, 0, bx0 + fw, 0);
      bg.addColorStop(0, b.col + "55");
      bg.addColorStop(1, b.col);
      if (b.hi) { g.shadowColor = b.col; g.shadowBlur = 14; }
      fillStrokeRRect(g, bx0 + 2, ry + 28, fw - 4, 36, 8, bg, null, 0);
      g.shadowBlur = 0;

      // Value readout right at bar tip
      const valTxt = `$${Math.round(b.val * prog)}M`;
      g.font = `700 18px ${FONT_MONO}`;
      if (fw > 110) {
        g.textAlign = "right"; g.fillStyle = "#040712";
        g.fillText(valTxt, bx0 + fw - 12, ry + 47);
      } else {
        g.textAlign = "left"; g.fillStyle = b.col;
        g.fillText(valTxt, bx0 + fw + 10, ry + 47);
      }
    }

    // Holographic Myth Gate BEFORE "Wait."!
    if (t >= tr.t_gate && t < tr.t_wait) {
      const gu = easeOutCubic((t - tr.t_gate) / 0.24);
      const pulse = 0.5 + 0.5 * Math.sin(t * 10);
      g.save(); g.globalAlpha = gu;
      fillStrokeRRect(g, SPINE.cx - 340, ay + 166, 680, 148, 22, `rgba(8,22,42,${(0.92 + 0.06 * pulse).toFixed(2)})`, COL.doom, 3.4);
      g.setLineDash([12, 8]);
      rrectPath(g, SPINE.cx - 328, ay + 178, 656, 124, 16);
      g.strokeStyle = COL.gold; g.lineWidth = 2.0; g.stroke();
      g.setLineDash([]);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.mintHi; g.font = `700 20px ${FONT_MONO}`;
      g.fillText("HYPE CHECK:", SPINE.cx, ay + 210);
      g.fillStyle = COL.gold;
      const gPx = fitTextSize(g, "DOOMSDAY LOCKS $3B #1 CROWN?", FONT_SANS, 620, 35, 24);
      g.font = `700 ${gPx}px ${FONT_SANS}`;
      g.fillText("DOOMSDAY LOCKS $3B #1 CROWN?", SPINE.cx, ay + 262);
      g.restore();
    }

    // Shatter Shards + Immediate 40% RT Warning Stamp on "Wait."!
    if (t >= tr.t_wait && t < tr.t_wait + 1.35) {
      const dt = t - tr.t_wait;
      const alpha = clamp(1 - dt / 1.35);
      for (const sh of SHARDS) {
        const sx = SPINE.cx + sh.ox + sh.vx * dt;
        const sy = ay + 240 + sh.oy + sh.vy * dt + 560 * dt * dt;
        g.save(); g.translate(sx, sy); g.rotate(sh.rot + sh.vr * dt);
        g.globalAlpha = alpha; g.fillStyle = sh.col;
        g.beginPath();
        g.moveTo(0, -sh.sz); g.lineTo(sh.sz * 0.72, sh.sz * 0.65); g.lineTo(-sh.sz * 0.72, sh.sz * 0.42);
        g.closePath(); g.fill();
        g.restore();
      }
    }
    if (t >= tr.t_wait + 0.12 && t < tr.t_split) {
      const ru = easeOutCubic((t - tr.t_wait - 0.12) / 0.24);
      g.save(); g.globalAlpha = ru;
      fillStrokeRRect(g, SPINE.cx - 345, ay + 174, 690, 148, 22, "rgba(44,8,20,0.96)", COL.crim, 3.4);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.crimHi; g.font = `700 22px ${FONT_MONO}`;
      g.fillText("ROTTEN TOMATOES CRITICS SHOCK:", SPINE.cx, ay + 214);
      g.fillStyle = COL.white;
      const rTxt = "DOOMSDAY 40% vs DUNE 78%";
      const rPx = fitTextSize(g, rTxt, FONT_SANS, 636, 42, 28);
      g.font = `700 ${rPx}px ${FONT_SANS}`;
      g.fillText(rTxt, SPINE.cx, ay + 272);
      g.restore();
    }

    g.restore();
  }

  // Lower Arena (y = 834..1410): Cumulative Worldwide Acceleration & Historical Multiplier Envelopes!
  function drawAccelerationCurve(g, t) {
    const tr = SIM.tr;
    if (t >= tr.t_cta) return;

    const cx0 = SPINE.x, cy0 = 834, cw = SPINE.w, ch = 574;
    fillStrokeRRect(g, cx0, cy0, cw, ch, 24, "rgba(6,10,24,0.93)", "#20365c", 2.4);

    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = COL.gold; g.font = `700 17px ${FONT_MONO}`;
    g.fillText("CUMULATIVE BOX OFFICE ACCELERATION (WW $B)", cx0 + 24, cy0 + 32);
    g.textAlign = "right";
    g.fillStyle = t >= tr.t_split ? COL.crimHi : COL.cyanHi;
    g.fillText(t >= tr.t_split ? "HISTORICAL MULTIPLIER PATHS" : "OPENING SPEED vs LEGS", cx0 + cw - 24, cy0 + 32);

    const gx0 = cx0 + 78, gx1 = cx0 + cw - 36, gw = gx1 - gx0;
    const gy0 = cy0 + 68, gy1 = cy0 + ch - 70, gh = gy1 - gy0;
    const maxB = 3.35; // Slight extra headroom so top pill never crowds header

    // Grid & Y labels ($0B, $1B, $2B, $3B)
    g.font = `700 15px ${FONT_MONO}`;
    for (const bv of [0, 1, 2, 3]) {
      const py = gy1 - (bv / maxB) * gh;
      g.strokeStyle = bv === 3 ? "rgba(255,214,62,0.28)" : "rgba(148,163,184,0.16)";
      g.lineWidth = bv === 3 ? 1.8 : 1.2;
      g.beginPath(); g.moveTo(gx0, py); g.lineTo(gx1, py); g.stroke();
      g.textAlign = "right"; g.fillStyle = bv === 3 ? COL.gold : "#64748b";
      g.fillText(`$${bv}B`, gx0 - 12, py);
    }

    const xTicks = [[0.0, "DAY 1"], [0.18, "WKND 1"], [0.42, "WK 2"], [0.68, "WK 4"], [1.0, "FINAL"]];
    g.textAlign = "center"; g.fillStyle = "#64748b";
    for (const [u, lbl] of xTicks) {
      g.fillText(lbl, gx0 + u * gw, gy1 + 26);
    }

    const pendingLabels = [];
    function queuePill(x, y, txt, col, align = "center") {
      pendingLabels.push({ x, y, txt, col, align });
    }

    function plotCurve(pts, col, lw, dashed, prog) {
      if (prog <= 0.01) return;
      const maxI = prog * (pts.length - 1);
      const draw = [];
      for (let i = 0; i < pts.length; i++) {
        if (i <= maxI) draw.push(pts[i]);
        else {
          const prev = pts[i - 1], f = maxI - (i - 1);
          draw.push([lerp(prev[0], pts[i][0], f), lerp(prev[1], pts[i][1], f)]);
          break;
        }
      }
      g.save();
      g.strokeStyle = col; g.lineWidth = lw; g.lineCap = "round"; g.lineJoin = "round";
      if (dashed) g.setLineDash([10, 7]);
      g.shadowColor = col; g.shadowBlur = dashed ? 8 : 14;
      g.beginPath();
      for (let i = 0; i < draw.length; i++) {
        const px = gx0 + draw[i][0] * gw;
        const py = gy1 - (draw[i][1] / maxB) * gh;
        if (i === 0) g.moveTo(px, py); else g.lineTo(px, py);
      }
      g.stroke();
      g.setLineDash([]);
      g.shadowBlur = 0;
      const last = draw[draw.length - 1];
      const lx = gx0 + last[0] * gw, ly = gy1 - (last[1] / maxB) * gh;
      g.fillStyle = col;
      g.beginPath(); g.arc(lx, ly, lw >= 4 ? 7 : 5, 0, Math.PI * 2); g.fill();
      g.restore();
    }

    // 1) Verified Historical Reference Curves (Endgame $2.925B & Avatar $2.923B)
    const endgamePts = [[0, 0.30], [0.18, 1.22], [0.42, 2.19], [0.68, 2.62], [1.0, 2.925]];
    const avatarPts  = [[0, 0.08], [0.18, 0.24], [0.42, 0.62], [0.68, 1.34], [1.0, 2.923]];
    const refProg = easeOutCubic((t + 0.5) / 2.2);
    plotCurve(endgamePts, "rgba(255,214,62,0.58)", 3.0, false, refProg);
    const avCol = t >= tr.t_avatar ? COL.cyan : "rgba(96,165,250,0.52)";
    const avLw = t >= tr.t_avatar ? 4.8 : 2.8;
    plotCurve(avatarPts, avCol, avLw, false, refProg);

    if (refProg > 0.72) {
      // Stagger Endgame label cleanly above WK 2 (left-center) and Avatar label cleanly below WK 2-4!
      queuePill(gx0 + 0.38 * gw, gy1 - (2.42 / maxB) * gh, "ENDGAME $2.92B (2.4x)", COL.gold, "center");
      queuePill(gx0 + 0.62 * gw, gy1 - (0.98 / maxB) * gh, "AVATAR $2.92B (9.7x DEC)", avCol, "center");
    }

    // 2) LIVE DOOMSDAY LAUNCH SEGMENT (Verified Day 1 -> Est. Wknd ~$0.98B global)
    const doomLaunchProg = easeOutCubic((t + 0.2) / Math.max(0.8, tr.t_halfb + 0.6));
    plotCurve([[0, 0.32], [0.18, 0.98]], COL.doom, 6.2, false, doomLaunchProg);

    // 3) DOOMSDAY HISTORICAL DIVERGENCE ENVELOPES (Explicitly benchmarked paths!)
    if (t >= tr.t_split) {
      const sp = easeOutCubic((t - tr.t_split) / 1.1);
      plotCurve([[0.18, 0.98], [0.42, 1.85], [0.68, 2.55], [1.0, 3.08]], COL.doom, 4.4, true, sp);
      plotCurve([[0.18, 0.98], [0.42, 1.48], [0.68, 1.72], [1.0, 1.88]], COL.crim, 4.8, true, sp);
      if (sp > 0.70) {
        queuePill(gx1 - 6, gy1 - (3.24 / maxB) * gh, "HOLIDAY LEGS? ~$3.0B+", COL.doom, "right");
        queuePill(gx1 - 6, gy1 - (1.62 / maxB) * gh, "40% RT DROP? ~$1.9B", COL.crim, "right");
      }
    }

    // 4) LIVE DUNE: PART THREE ACCELERATION CURVE (Franchise record + Holiday IMAX + China Dec 31)
    if (t >= tr.t_dune_enter) {
      const dp = easeOutCubic((t - tr.t_dune_enter) / 1.0);
      plotCurve([[0, 0.09], [0.18, 0.19]], COL.dune, 5.4, false, dp);
    }
    if (t >= tr.t_dune_legs) {
      const dlp = easeOutCubic((t - tr.t_dune_legs) / 1.1);
      plotCurve([[0.18, 0.19], [0.42, 0.48], [0.68, 0.78], [1.0, 0.98]], COL.dune, 5.2, true, dlp);
      if (dlp > 0.70) {
        queuePill(gx1 - 6, gy1 - (0.64 / maxB) * gh, "DUNE 3 + CHINA ~$1B?", COL.dune, "right");
      }
    }

    // Draw all queued curve labels on TOP of lines with solid dark-navy pill backdrops (zero line-through-text!)
    g.font = `700 14px ${FONT_MONO}`;
    for (const lb of pendingLabels) {
      const tw = g.measureText(lb.txt).width + 20;
      const th = 26;
      const px = lb.align === "right" ? lb.x - tw : lb.x - tw / 2;
      const py = lb.y - th / 2;
      fillStrokeRRect(g, px, py, tw, th, 8, "rgba(5,9,22,0.94)", lb.col + "cc", 1.6);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = lb.col;
      g.fillText(lb.txt, px + tw / 2, py + th / 2 + 1);
    }

    g.textAlign = "left"; g.fillStyle = "#94a3b8"; g.font = `700 14px ${FONT_MONO}`;
    g.fillText("SOLID = VERIFIED DEC 18-20 ACTUALS   ·   DASHED = HISTORICAL MULTIPLIER PATHS", cx0 + 24, cy0 + ch - 20);
  }

  // Finale Saveable "DUNESDAY FACE-OFF" Card (Beat 7!)
  function drawFinaleCard(g, t) {
    const tr = SIM.tr;
    if (t < tr.t_cta) return;
    const u = easeOutCubic((t - tr.t_cta) / 0.42);
    const cardX = SPINE.x, cardY = 300, cardW = SPINE.w, cardH = 1106;

    g.save();
    g.globalAlpha = u;
    g.translate(0, (1 - u) * 40);
    fillStrokeRRect(g, cardX, cardY, cardW, cardH, 26, "rgba(8,14,30,0.96)", "#283f6e", 2.6);

    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.gold; g.font = `700 28px ${FONT_SANS}`;
    g.fillText("DUNESDAY FACE-OFF · DEC 20, 2026", SPINE.cx, cardY + 52);
    g.fillStyle = "#94a3b8"; g.font = `700 17px ${FONT_MONO}`;
    g.fillText("RAW OPENING SPEED  vs  HOLIDAY ACCELERATION", SPINE.cx, cardY + 88);

    // Side-by-side comparison columns (Doomsday vs Dune 3)
    const colW = (cardW - 72) / 2;
    const cols = [
      {
        x: cardX + 26, title: "AVENGERS: DOOMSDAY", badge: "SPEED KING", col: COL.doom, bg: "#052115",
        stats: [
          ["US DAY 1",   "$180M (#1 EVER)"],
          ["US WEEKEND", "$377M EST. (#1)"],
          ["GLOBAL 48H", "$533M+ (IND Rs274Cr)"],
          ["CRITICS RT", "40% (DROP RISK!)"],
          ["2.0x-3.0x",  "$1.9B -> $3.0B+"],
        ],
      },
      {
        x: cardX + 46 + colW, title: "DUNE: PART THREE", badge: "LEGS KING", col: COL.dune, bg: "#241805",
        stats: [
          ["US DAY 1",   "$40M (DUNE RECORD)"],
          ["US WEEKEND", "$79M-$85M EST."],
          ["IMAX + CHN", "EXCL. IMAX + DEC 31"],
          ["CRITICS RT", "78% · A- AUDIENCE"],
          ["HOLIDAY",    "$900M -> $1.0B+"],
        ],
      },
    ];

    for (const c of cols) {
      fillStrokeRRect(g, c.x, cardY + 126, colW, 796, 22, c.bg, c.col, 3.0);
      fillStrokeRRect(g, c.x + colW / 2 - 110, cardY + 148, 220, 36, 10, "rgba(4,8,18,0.9)", c.col, 2.0);
      g.textAlign = "center"; g.fillStyle = c.col; g.font = `700 17px ${FONT_MONO}`;
      g.fillText(c.badge, c.x + colW / 2, cardY + 166);

      g.fillStyle = COL.white;
      const tPx = fitTextSize(g, c.title, FONT_SANS, colW - 30, 28, 19);
      g.font = `700 ${tPx}px ${FONT_SANS}`;
      g.fillText(c.title, c.x + colW / 2, cardY + 220);

      for (let i = 0; i < c.stats.length; i++) {
        const [k, v] = c.stats[i];
        const sy = cardY + 270 + i * 124;
        fillStrokeRRect(g, c.x + 18, sy, colW - 36, 104, 16, "rgba(5,9,20,0.86)", c.col + "66", 1.8);
        g.textAlign = "center";
        g.fillStyle = "#94a3b8"; g.font = `700 16px ${FONT_MONO}`;
        g.fillText(k, c.x + colW / 2, sy + 32);
        const vCol = (k === "CRITICS RT" && v.startsWith("40%")) ? COL.crim : c.col;
        g.fillStyle = vCol;
        const vPx = fitTextSize(g, v, FONT_MONO, colW - 56, 26, 17);
        g.font = `700 ${vPx}px ${FONT_MONO}`;
        g.fillText(v, c.x + colW / 2, sy + 72);
      }
    }

    // Bottom DM-share CTA strip inside finale card!
    const pulse = 1 + 0.02 * Math.sin(t * 8);
    g.save();
    g.translate(SPINE.cx, cardY + cardH - 86);
    g.scale(pulse, pulse);
    fillStrokeRRect(g, -372, -44, 744, 88, 18, "#072030", COL.cyan, 2.8);
    g.textAlign = "center";
    g.fillStyle = COL.white; g.font = `700 26px ${FONT_SANS}`;
    g.fillText("COMMENT 'DOOM' OR 'DUNE' BELOW!", 0, -10);
    g.fillStyle = COL.gold; g.font = `700 18px ${FONT_MONO}`;
    g.fillText("SEND TO YOUR MOVIE CREW · FOLLOW @MOVINGDATA_K6Q", 0, 22);
    g.restore();

    g.restore();
  }

  function activeSubtitle(t) {
    const subs = SIM.subtitles;
    for (let i = 0; i < subs.length; i++) if (t >= subs[i].t0 && t < subs[i].t1) return subs[i];
    return subs[subs.length - 1];
  }

  function drawSubtitlePill(g, t, sub) {
    const bx = SPINE.x, by = 1446, bw = SPINE.w, bh = 96;
    fillStrokeRRect(g, bx, by, bw, bh, 20, "rgba(8,14,32,0.93)", "#2b3f6b", 2.0);
    if (!sub || !sub.text) return;

    const cyanKW = new Set(["doomsday", "eighty", "billion", "endgame", "spider-man", "avatar", "imax", "china"]);
    const goldKW = new Set(["dune", "forty", "three", "nine", "seventy-eight", "pick", "crew", "new"]);
    const crimKW = new Set(["broke", "wait", "critics", "hammered", "crash", "poorly", "drop", "doom"]);

    const words = sub.words || [];
    const tokens = words.length ? words : sub.text.split(" ").map(w => ({ word: w, t0: sub.t0, t1: sub.t1 }));
    let px = 38;
    const maxW = bw - 48;
    while (px > 22) {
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

    for (const tk of tokens) {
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
    g.fillStyle = "#7e8fa8"; g.font = `700 15px ${FONT_MONO}`;
    g.fillText("Sources: Boxoffice Pro; The Numbers; Deadline; Box Office Mojo (Dec 20 2026)", SPINE.cx, 1572);
  }

  window.renderFrame = function(t) {
    const tr = SIM.tr;
    let sx = 0, sy = 0;
    const shakes = [
      [tr.t_180,         0.20, 8.5],
      [tr.t_halfb,       0.18, 7.0],
      [tr.t_dune_ladder, 0.18, 7.0],
      [tr.t_wait,        0.26, 12.0],
      [tr.t_dune_legs,   0.18, 7.0],
    ];
    for (const [ts, dur, amp] of shakes) {
      if (t >= ts && t < ts + dur) {
        const u = 1 - (t - ts) / dur;
        sx += Math.sin(t * 96) * amp * u;
        sy += Math.cos(t * 82) * amp * 0.8 * u;
      }
    }
    ctx.save();
    ctx.translate(sx, sy);
    drawBackground(ctx, t);
    drawVelocityBars(ctx, t);
    drawAccelerationCurve(ctx, t);
    drawFinaleCard(ctx, t);
    drawHeader(ctx, t);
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
# Main Render Pipeline
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Render ep30 BOX OFFICE #1 — Dunesday Velocity & Acceleration Race")
    parser.add_argument("--qa", default=None, help="Render QA keyframes only ('auto' or comma-separated seconds)")
    args = parser.parse_args()

    load_box_office_dataset()
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    tr = build_triggers(beat_windows, beat_words, total_dur)
    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 35.0-42.5s window!"

    total_frames = int(round(total_dur * FPS))
    print(f"[exp28] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    sim = {
        "totalDur": total_dur,
        "tr": {k: round(v, 4) for k, v in tr.items() if k != "bw"},
        "subtitles": subtitles,
    }
    html = build_html(sim)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    html_path = OUT_DIR / "exp_dunesday_canvas.html"
    html_path.write_text(html, encoding="utf-8")

    qa_times: list[tuple[str, float]] = [
        ("qa_01_frame0_launch.png", 0.20),
        ("qa_02_doomsday_533m.png", round(tr["t_global"] + 0.65, 2)),
        ("qa_03_dune_ladder.png", round(tr["t_dune_ladder"] + 1.45, 2)),
        ("qa_04_rt_shatter.png", round(tr["t_wait"] + 0.30, 2)),
        ("qa_05_split_curves.png", round(tr["t_avatar"] + 0.55, 2)),
        ("qa_06_dune_holiday_legs.png", round(tr["t_dune_legs"] + 1.40, 2)),
        ("qa_07_finale_faceoff.png", round(tr["t_drop"] + 0.35, 2)),
    ]

    with sync_playwright() as p:
        launch_kw = {"headless": True, "args": ["--no-sandbox", "--disable-gpu-sandbox"]}
        if CHROME_PATH:
            launch_kw["executable_path"] = CHROME_PATH
        print(f"[exp28] Launching headless Chromium ({CHROME_PATH or 'bundled'})...")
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

        print("[exp28] Mixing 48 kHz stereo audio...")
        audio = synthesize_mix(voice, tr)
        pk = float(np.max(np.abs(audio)))
        rms_db = 20.0 * math.log10(max(1e-9, float(np.sqrt(np.mean(audio * audio)))))
        print(f"[exp28] Audio stats: peak={pk:.3f}, RMS={rms_db:.1f} dBFS, samples={audio.shape[1]}")

        print(f"[exp28] Encoding {WIDTH}x{HEIGHT} H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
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
    print(f"[exp28] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
