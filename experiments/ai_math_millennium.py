#!/usr/bin/env python3
"""
EXPERIMENT #27 — "MATH SHOCK #1: Can You Read AI's 3 Millennium Proofs?" [ep29, YouTube Track]
1080x1920 @ 30fps | 48 kHz Stereo AAC | 3D Exponential Velocity Curve + 7 Holographic $1M Vaults

Verified Primary Data (experiments/data/ai_math_millennium_2026.csv, as of Dec 20, 2026):
  - Damon Binder (Coefficient Giving, Dec 2026):
      * Historical pace on top 100 most-cited unsolved math problems (1992-2025): ~1/year (prev record: 4/yr)
      * Last 6 months of 2026: 32 of top 100 resolved (>34 years combined); 95 of top 300 (88 AI-assisted)
      * ~$110 AI compute replacing ~$30,000 human mathematician time
  - Clay Mathematics Institute (7 Millennium Prize Problems, $1M each, set in 2000):
      * 2000-Aug 2026 (26 yrs): 1/7 officially solved — Poincare Conjecture (Grigori Perelman, 2003/2010)
      * Sep 2026: Navier-Stokes — OpenAI (~10,000 AI agents x 88 hrs); Clay (Sep 11): "apparently been settled"
      * Nov 20-21, 2026: Riemann Hypothesis (open 167 yrs since 1859) — Levent Alpoge + Claude (~17M lines of Lean),
        certified by Lean FRO & Mathlib Nov 21; Clay (Dec 4): "enormous historic significance"
      * Dec 19-20, 2026: Birch & Swinnerton-Dyer — OpenAI (4 manuscripts, 2,569 pages, awaiting independent review)
      * Official Clay score STILL 1/7 ($0 paid in 2026): 2-year rule + human understanding; 25 Fields Medalists warning
      * Still open: Yang-Mills (partial progress), Hodge Conjecture, and P vs NP (modern encryption foundation)
  - Science / AAAS (Dec 17, 2026): Named "The AI Revolution in Math" its 2026 Breakthrough of the Year.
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
DATA_CSV = ROOT / "experiments" / "data" / "ai_math_millennium_2026.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_ai_math_millennium"
TTS_CACHE = OUT_DIR / "cache_ai_math_tts"
OUT_VIDEO = OUT_DIR / "exp_ai_math_millennium_v1.mp4"

# 8 tight beats (~109 words -> ~37-39s runtime, <= 10-word opener, sharpest twist held to end!)
NARRATION_BEATS = [
    "AI just broke math history. Twenty-six years for one million-dollar prize.",
    "Top unsolved math problems fell once a year. In six months, thirty-two collapsed.",
    "Then the Millennium Prizes cracked. September: ten thousand AI agents hit Navier-Stokes.",
    "November: the Riemann Hypothesis fell—checked in seventeen million lines of code.",
    "Yesterday: Birch and Swinnerton-Dyer claimed too. Science named it Breakthrough of the Year.",
    "Think four prizes are won? Nope. Clay's official scoreboard still reads one of seven.",
    "No human can read seventeen million lines of proof yet. And P versus NP—guarding all encryption—still stands.",
    "What year does P versus NP fall? Drop your year, and send this to a math nerd.",
]
BEAT_GAPS = [0.22, 0.22, 0.22, 0.22, 0.24, 0.24, 0.24]
LEAD_IN_S = 0.06
TAIL_PAD_S = 0.55

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "thirty-two": ("thirty-two", "thirty", "32"),
    "ten": ("ten", "10"),
    "seventeen": ("seventeen", "17"),
    "four": ("four", "4"),
    "one": ("one", "1"),
    "seven": ("seven", "7"),
}


# ---------------------------------------------------------------------------
# Strict CSV Verification
# ---------------------------------------------------------------------------
def load_math_dataset() -> dict:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["key"].strip()] = {
                "label": row["label"].strip(),
                "year": int(row["year"]),
                "value": float(row["value"]),
                "unit": row["unit"].strip(),
                "status": row["status"].strip(),
                "source": row["source"].strip(),
            }
    assert rows["hist_top100_rate"]["value"] == 1.0
    assert rows["hist_best_year"]["value"] == 4.0
    assert rows["ai_burst_top100"]["value"] == 32.0
    assert rows["ai_burst_top300"]["value"] == 95.0
    assert rows["navier_stokes"]["value"] == 10000.0
    assert rows["riemann"]["value"] == 17.0
    assert rows["bsd"]["value"] == 2569.0
    assert rows["clay_official_count"]["value"] == 1.0
    assert rows["fields_medalists_letter"]["value"] == 25.0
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
    print("[exp27] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...", flush=True)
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
        # Clean em-dash joins back onto preceding token for smooth typography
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

        # Sentence-aware chunking (up to 6 words so short sentences never orphan words across .?!)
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

    t_26yr = word_time(b0, ("twenty-six", "twenty"), bw[0][0] + 1.5, min_t=bw[0][0] + 0.6)
    t_pace = bw[1][0]
    t_32 = word_time(b1, ("thirty-two", "thirty"), bw[1][0] + 2.4, min_t=bw[1][0] + 1.2)

    t_mill = bw[2][0]
    t_navier = word_time(b2, ("september", "ten", "navier"), bw[2][0] + 1.4, min_t=bw[2][0] + 0.7)

    t_riemann = bw[3][0]
    t_17m = word_time(b3, ("seventeen", "million"), bw[3][0] + 2.0, min_t=bw[3][0] + 1.0)

    t_bsd = bw[4][0]
    t_science = word_time(b4, ("science", "breakthrough"), bw[4][0] + 2.2, min_t=bw[4][0] + 1.2)

    t_gate = bw[5][0]
    t_nope = word_time(b5, ("nope",), bw[5][0] + 1.3, min_t=bw[5][0] + 0.6)
    t_one7 = word_time(b5, ("one",), t_nope + 0.8, min_t=t_nope + 0.3)

    t_matrix = bw[6][0]
    t_pnp = word_time(b6, ("versus", "np"), bw[6][0] + 3.0, min_t=bw[6][0] + 2.2)

    t_cta = bw[7][0]
    t_drop = word_time(b7, ("drop",), bw[7][0] + 1.5, min_t=t_cta + 0.6)

    tr = {
        "t_26yr": t_26yr,
        "t_pace": t_pace,
        "t_32": t_32,
        "t_mill": t_mill,
        "t_navier": t_navier,
        "t_riemann": t_riemann,
        "t_17m": t_17m,
        "t_bsd": t_bsd,
        "t_science": t_science,
        "t_gate": t_gate,
        "t_nope": t_nope,
        "t_one7": t_one7,
        "t_matrix": t_matrix,
        "t_pnp": t_pnp,
        "t_cta": t_cta,
        "t_drop": t_drop,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp27] Beat windows & WordBoundary events:")
    for idx, ((b0s, b1s), ws) in enumerate(zip(bw, beat_words)):
        wc = sum(1 for w in NARRATION_BEATS[idx].split() if any(ch.isalnum() for ch in w))
        wpm = wc / max(0.2, b1s - b0s) * 60.0
        sample_w = ", ".join(f"{w['text']}@{w['t0']:.2f}" for w in ws[:14])
        print(f"  Beat {idx} [{b0s:.2f}s -> {b1s:.2f}s] ({b1s-b0s:.2f}s, {wpm:.0f} wpm): {sample_w}")
    print("[exp27] Key triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:12s} = {v:.2f}s")
    print(f"[exp27] Final hold after t_drop = {total_dur - t_drop:.2f}s (must be <= 3.50s)")
    assert total_dur - t_drop <= 3.5, f"Final hold too long: {total_dur - t_drop:.2f}s"
    return tr


# ---------------------------------------------------------------------------
# 48 kHz Stereo Studio Mix (Deep Sci-Fi Pulse + Vault Locks + Glass Shatter)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # 118 BPM cyber-pulse bed (accelerates with crisp hi-hat ticks after the 32-problem breakout!)
    bpm = 118.0
    beat_p = (t * (bpm / 60.0)) % 1.0
    bar_idx = np.floor((t * (bpm / 60.0)) / 4.0).astype(int) % 4
    roots = np.array([55.0, 49.0, 65.41, 61.74])  # A1, G1, C2, B1
    f0 = roots[bar_idx]

    kick_env = np.exp(-beat_p * 12.0)
    kick_phase = 2.0 * math.pi * np.cumsum(f0 * (1.0 + 1.1 * np.exp(-beat_p * 26.0))) / SAMPLE_RATE
    sub = 0.056 * np.sin(kick_phase) * kick_env

    # Accelerating data-pulse shimmer after t_32
    sixteenth = (t * (bpm / 15.0)) % 1.0
    tick_env = np.exp(-sixteenth * 44.0) * np.where(t >= tr["t_32"], 1.0, 0.35)
    rng_a = np.random.RandomState(2026)
    hiss = rng_a.randn(n)
    hiss_hp = hiss - np.convolve(hiss, np.ones(10) / 10.0, mode="same")
    hat = 0.0085 * hiss_hp * tick_env

    pad_l = 0.020 * (np.sin(2 * math.pi * f0 * 4.0 * t) + 0.35 * np.sin(2 * math.pi * f0 * 6.0 * t + 0.25))
    pad_r = 0.020 * (np.sin(2 * math.pi * f0 * 4.0 * t + 0.2) + 0.35 * np.sin(2 * math.pi * f0 * 6.0 * t))
    bed = np.vstack([sub + hat + pad_l, sub + hat + pad_r])

    # Smooth anti-pumping sidechain ducking under voice
    v_abs = np.abs(voice[0])
    win = int(SAMPLE_RATE * 0.080)
    v_env = np.convolve(v_abs, np.ones(win) / win, mode="same")
    duck = 1.0 - 0.65 * np.clip(v_env * 7.0, 0.0, 1.0)
    mix = bed * duck + voice

    def add_tone(t_hit: float, freq: float, dur: float, amp: float, pan: float = 0.0):
        s0 = int(round(t_hit * SAMPLE_RATE))
        cnt = int(round(dur * SAMPLE_RATE))
        if s0 >= n or s0 + cnt <= 0:
            return
        a0, a1 = max(0, s0), min(n, s0 + cnt)
        lt = (np.arange(a0, a1) - s0) / SAMPLE_RATE
        env = np.exp(-lt / max(0.02, dur * 0.36)) * np.minimum(1.0, lt / 0.005)
        sig = amp * (0.76 * np.sin(2 * math.pi * freq * lt) + 0.24 * np.sin(2 * math.pi * freq * 2.0 * lt)) * env
        mix[0, a0:a1] += sig * (0.5 - 0.35 * pan) * 1.4
        mix[1, a0:a1] += sig * (0.5 + 0.35 * pan) * 1.4

    def add_vault_boom(t_hit: float, freq: float, amp: float = 1.0):
        s0 = int(round(t_hit * SAMPLE_RATE))
        cnt = int(round(0.45 * SAMPLE_RATE))
        if 0 <= s0 < n:
            a1 = min(n, s0 + cnt)
            lt = np.arange(a1 - s0) / SAMPLE_RATE
            boom = 0.28 * amp * np.sin(2 * math.pi * (105 * np.exp(-lt * 7.5)) * lt) * np.exp(-lt * 7.0)
            chime = 0.16 * amp * np.sin(2 * math.pi * freq * lt) * np.exp(-lt * 6.5)
            mix[0, s0:a1] += boom + chime
            mix[1, s0:a1] += boom + chime * 1.06

    # 1) Opening sonic ping + 32-problem ceiling-break rising sweep!
    add_tone(0.08, 440.0, 0.25, 0.14)
    s_up = int(round(tr["t_32"] * SAMPLE_RATE))
    c_up = int(round(0.55 * SAMPLE_RATE))
    if 0 <= s_up < n:
        a1 = min(n, s_up + c_up)
        lt = np.arange(a1 - s_up) / SAMPLE_RATE
        u = lt / 0.55
        sweep = 0.20 * np.sin(2 * math.pi * (240 + 880 * (u ** 1.6)) * lt) * np.sin(math.pi * u)
        mix[0, s_up:a1] += sweep
        mix[1, s_up:a1] += sweep

    # 2) 3 Millennium Vault detonations (ascending harmonic power chords!)
    add_vault_boom(tr["t_navier"], 523.25, 0.95)   # C5 — Navier-Stokes
    add_vault_boom(tr["t_riemann"], 659.25, 1.15)  # E5 — Riemann Hypothesis
    add_vault_boom(tr["t_bsd"], 783.99, 1.0)       # G5 — BSD Conjecture
    add_tone(tr["t_science"], 1046.5, 0.30, 0.15)  # C6 — Science Breakthrough

    # 3) MEGA GLASS SHATTER on "Nope." (Clay still 1/7!)
    s_sh = int(round(tr["t_nope"] * SAMPLE_RATE))
    c_sh = int(round(0.55 * SAMPLE_RATE))
    if 0 <= s_sh < n:
        a1 = min(n, s_sh + c_sh)
        lt = np.arange(a1 - s_sh) / SAMPLE_RATE
        rng = np.random.RandomState(2026)
        boom = 0.36 * np.sin(2 * math.pi * (92 * np.exp(-lt * 6.5)) * lt) * np.exp(-lt * 5.0)
        shards = 0.22 * rng.randn(lt.size) * np.exp(-lt * 13.0)
        glass = 0.14 * (
            np.sin(2 * math.pi * 2780 * lt) * np.exp(-lt * 15)
            + np.sin(2 * math.pi * 3640 * lt) * np.exp(-lt * 19)
        )
        mix[0, s_sh:a1] += boom + shards + glass
        mix[1, s_sh:a1] += boom + shards * 0.92 + glass * 1.08

    # 4) Heavy crimson lock clank on P vs NP
    add_vault_boom(tr["t_pnp"], 220.0, 0.90)

    # 25ms cosine edge fades + soft saturation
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
# HTML5 Canvas 2D — 3D Exponential Velocity Vault + 7 Millennium Vaults
# ---------------------------------------------------------------------------
def build_html(sim: dict) -> str:
    sim_json = json.dumps(sim, separators=(",", ":"))
    tmpl = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body { margin: 0; padding: 0; width: 1080px; height: 1920px; overflow: hidden; background: #040712; }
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
    bg0: "#050814", bg1: "#0a1228",
    white: "#f8fafc", dim: "#94a3b8",
    cyan: "#38eff0", cyanHi: "#bdfdff",
    mint: "#22e584", mintHi: "#a6ffd3",
    gold: "#ffd63e", goldHi: "#fff5c2",
    amber: "#ff9e32",
    crim: "#ff3b5c", crimHi: "#ffa0b4",
  };

  // Verified annual/6-month resolution curve (1992..2026 top-100 unsolved math pace: ~1/yr, max 4 -> 32 in 6 mo!)
  const PACE_PTS = [
    { yr: 1995, v: 1.0 }, { yr: 2000, v: 1.2 }, { yr: 2005, v: 1.5 },
    { yr: 2010, v: 1.1 }, { yr: 2015, v: 2.0 }, { yr: 2020, v: 1.4 },
    { yr: 2023, v: 2.2 }, { yr: 2025, v: 4.0 }, { yr: 2026.2, v: 9.0 },
    { yr: 2026.7, v: 21.0 }, { yr: 2026.95, v: 32.0 },
  ];

  // 7 Clay Millennium Prize Problems ($1M each, set in 2000)
  const VAULTS = [
    { id: "poincare",  name: "POINCARE",      lockedSub: "3D TOPOLOGY",        sub: "2003 · HUMAN",       badge: "OFFICIAL #1",   row: 0, col: 0 },
    { id: "navier",    name: "NAVIER-STOKES", lockedSub: "FLUID PHYSICS",      sub: "SEP 2026 · 10K AI",  badge: "CLAY: ACTIVE",  row: 0, col: 1 },
    { id: "riemann",   name: "RIEMANN",       lockedSub: "PRIMES (1859)",      sub: "NOV 2026 · 17M LN",  badge: "LEAN CERT",     row: 0, col: 2 },
    { id: "bsd",       name: "BSD RANK",      lockedSub: "ELLIPTIC CURVES",    sub: "DEC 2026 · 2,569p",  badge: "AI CLAIMED",    row: 0, col: 3 },
    { id: "yang",      name: "YANG-MILLS",    lockedSub: "QUANTUM MASS GAP",   sub: "OCT 2026 · PARTIAL", badge: "OPEN",          row: 1, col: 0 },
    { id: "hodge",     name: "HODGE",         lockedSub: "ALGEBRAIC GEOM.",    sub: "ALGEBRAIC GEOM.",    badge: "UNSOLVED",      row: 1, col: 1 },
    { id: "pnp",       name: "P vs NP",       lockedSub: "ENCRYPTION LOCK",    sub: "ENCRYPTION LOCK",    badge: "STILL STANDS",  row: 1, col: 2 },
  ];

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
      col: i % 3 === 0 ? COL.crim : (i % 3 === 1 ? COL.cyan : COL.gold),
    };
  });

  const CODE_LINES = [
    "theorem riemann_zeta_zeros (s : C) : zeta s = 0 -> s.re = 1/2",
    "  have h1 := euler_product_analytic_cont (by linarith)",
    "  exact zero_free_strip_closure h_spectral_gap -- line 14,802,911",
    "lemma navier_stokes_blowup_3d : exists T > 0, norm_u(T) = inf",
    "  apply self_similar_vortex_cascade -- 10,000 agents x 88 hrs",
    "theorem bsd_rank_eq_ord (E : EllipticCurve Q) : rank E = ord_1 L(E)",
    "  #check LeanFRO.Mathlib.Certify -- 17,000,000 lines verified OK",
    "warning: human_peer_review_eta = 24+ months (Clay CMI rules)",
  ];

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
    const grad = g.createLinearGradient(0, 0, 0, H);
    grad.addColorStop(0, COL.bg0);
    grad.addColorStop(0.5, COL.bg1);
    grad.addColorStop(1, "#03050d");
    g.fillStyle = grad;
    g.fillRect(0, 0, W, H);

    // Subtle 3D cyber-grid floor glow receding across full width
    g.save();
    g.strokeStyle = "rgba(56,185,255,0.08)";
    g.lineWidth = 1.2;
    for (let x = -400; x <= W + 400; x += 95) {
      g.beginPath(); g.moveTo(SPINE.cx + (x - SPINE.cx) * 0.22, 306); g.lineTo(x, 1422); g.stroke();
    }
    for (let y = 340; y <= 1400; y += 88) {
      g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke();
    }
    g.restore();

    // Top 8px gradient progress bar
    const prog = clamp(t / SIM.totalDur);
    g.fillStyle = "#10172e";
    g.fillRect(0, 0, W, 8);
    const pg = g.createLinearGradient(0, 0, W, 0);
    pg.addColorStop(0, COL.cyan);
    pg.addColorStop(0.5, COL.gold);
    pg.addColorStop(1, COL.crim);
    g.fillStyle = pg;
    g.fillRect(0, 0, W * prog, 8);
  }

  function drawHeader(g, t) {
    const tr = SIM.tr;
    const cx = SPINE.cx;

    // Series badge + channel stamp
    fillStrokeRRect(g, SPINE.x, 22, 260, 46, 12, "#071f2b", COL.cyan, 2.4);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.cyanHi; g.font = `700 24px ${FONT_SANS}`;
    g.fillText("MATH SHOCK #1", SPINE.x + 130, 45);

    g.textAlign = "right"; g.fillStyle = "#94a3b8"; g.font = `700 18px ${FONT_MONO}`;
    g.fillText("MOVINGDATA", SPINE.r, 45);

    if (t >= tr.t_cta) {
      g.textAlign = "center";
      g.fillStyle = COL.white; g.font = `700 50px ${FONT_SANS}`;
      g.fillText("WHEN DOES P vs NP FALL?", cx, 122);

      const pulse = 1 + 0.022 * Math.sin(t * 7.5);
      const ctaTxt = "DROP YOUR YEAR · SEND TO A MATH NERD";
      g.save(); g.translate(cx, 194); g.scale(pulse, pulse);
      fillStrokeRRect(g, -370, -28, 740, 56, 16, "#241b05", COL.gold, 2.6);
      g.fillStyle = COL.gold;
      const cPx = fitTextSize(g, ctaTxt, FONT_SANS, 700, 24, 17);
      g.font = `700 ${cPx}px ${FONT_SANS}`;
      g.fillText(ctaTxt, 0, 1);
      g.restore();

      g.fillStyle = COL.cyanHi; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("SCIENCE 2026 BREAKTHROUGH OF THE YEAR (DEC 17)", cx, 254);
      return;
    }

    // Dynamic Hero Stat Counter Header!
    let kicker = "THE 2026 AI MATH SINGULARITY";
    let heroVal = "1 vs 3 in 90d";
    let heroCol = COL.cyan;
    let subBar = "26 YEARS FOR 1 MILLENNIUM PRIZE · THEN AI HIT 3";
    let subCol = COL.gold;

    if (t >= tr.t_pnp) {
      kicker = "THE LAST ENCRYPTION BOSS · $1,000,000";
      heroVal = "P vs NP";
      heroCol = COL.crim;
      subBar = "STILL UNSOLVED · GUARDS INTERNET ENCRYPTION";
      subCol = COL.crimHi;
    } else if (t >= tr.t_matrix) {
      kicker = "RIEMANN HYPOTHESIS · LEAN 4 PROOF SIZE";
      heroVal = "17,000,000";
      heroCol = COL.mint;
      subBar = "LINES OF MACHINE CODE · NO HUMAN CAN READ IT YET";
      subCol = COL.mintHi;
    } else if (t >= tr.t_nope) {
      kicker = "OFFICIAL CLAY INSTITUTE SCOREBOARD";
      heroVal = "STILL 1 / 7";
      heroCol = COL.crim;
      subBar = "$0 PAID IN 2026 · 2-YEAR HUMAN REVIEW RULE";
      subCol = COL.crimHi;
    } else if (t >= tr.t_bsd) {
      kicker = "MILLENNIUM PRIZE VAULTS HIT (SEP-DEC 2026)";
      heroVal = "4 OF 7 HIT";
      heroCol = COL.cyan;
      subBar = "SCIENCE 2026 BREAKTHROUGH OF THE YEAR (DEC 17)";
      subCol = COL.gold;
    } else if (t >= tr.t_riemann) {
      kicker = "OPEN 167 YEARS (1859) · LEAN CERTIFIED NOV 21";
      heroVal = "RIEMANN HIT";
      heroCol = COL.gold;
      subBar = "ALPOGE + CLAUDE · 17 MILLION LINES OF LEAN CODE";
      subCol = COL.cyanHi;
    } else if (t >= tr.t_navier) {
      kicker = "SEP 2026 · OPENAI 10,000 AGENTS x 88 HRS";
      heroVal = "NAVIER-STOKES";
      heroCol = COL.cyan;
      subBar = "CLAY INSTITUTE: 'APPARENTLY BEEN SETTLED'";
      subCol = COL.gold;
    } else if (t >= tr.t_32) {
      const n32 = Math.round(lerp(4, 32, easeOutCubic((t - tr.t_32) / 0.85)));
      kicker = "TOP 100 UNSOLVED MATH PROBLEMS (6 MONTHS)";
      heroVal = `${n32} SOLVED`;
      heroCol = COL.gold;
      subBar = "MORE THAN 1992-2025 (34 YEARS) COMBINED!";
      subCol = COL.cyanHi;
    } else if (t >= tr.t_pace) {
      kicker = "HISTORICAL PACE (1992-2025)";
      heroVal = "~1 / YEAR";
      heroCol = "#cbd5e1";
      subBar = "PREVIOUS ALL-TIME RECORD: 4 IN A SINGLE YEAR";
      subCol = COL.amber;
    }

    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = "#94a3b8"; g.font = `700 18px ${FONT_MONO}`;
    g.fillText(kicker, cx, 94);

    g.fillStyle = heroCol;
    const hPx = fitTextSize(g, heroVal, FONT_MONO, SPINE.w - 30, 86, 48);
    g.font = `700 ${hPx}px ${FONT_MONO}`;
    g.shadowColor = heroCol; g.shadowBlur = 24;
    g.fillText(heroVal, cx, 166);
    g.shadowBlur = 0;

    fillStrokeRRect(g, SPINE.x + 14, 226, SPINE.w - 28, 48, 14, "rgba(8,15,34,0.92)", subCol + "99", 2.0);
    g.fillStyle = subCol;
    const sPx = fitTextSize(g, subBar, FONT_MONO, SPINE.w - 64, 18, 13);
    g.font = `700 ${sPx}px ${FONT_MONO}`;
    g.fillText(subBar, cx, 250);
  }

  // Upper Half Arena (y = 308..820): 3D Exponential Velocity Curve OR 17M-Line Lean Matrix Cascade!
  function drawVelocityArena(g, t) {
    const tr = SIM.tr;
    if (t >= tr.t_cta) return;

    const ax = SPINE.x, ay = 304, aw = SPINE.w, ah = 516;
    fillStrokeRRect(g, ax, ay, aw, ah, 24, "rgba(6,11,26,0.92)", t >= tr.t_nope ? "#3b1c30" : "#1e325c", 2.4);

    g.save();
    rrectPath(g, ax + 2, ay + 2, aw - 4, ah - 4, 22);
    g.clip();

    // Stage B (t >= tr.t_matrix): 17,000,000-Line Lean Proof Matrix Cascade + P vs NP Spotlight!
    if (t >= tr.t_matrix) {
      const scroll = (t - tr.t_matrix) * 78;
      g.textAlign = "left"; g.textBaseline = "middle";
      g.font = `700 16px ${FONT_MONO}`;
      for (let i = 0; i < 18; i++) {
        const ly = ay + 28 + ((i * 34 + scroll) % (ah + 30)) - 15;
        const txt = CODE_LINES[i % CODE_LINES.length];
        g.fillStyle = i % 3 === 0 ? "rgba(34,229,132,0.34)" : "rgba(56,239,240,0.22)";
        g.fillText(txt, ax + 22, ly);
      }
      // Dark vignette center card
      const isPnp = t >= tr.t_pnp;
      const boxCol = isPnp ? COL.crim : COL.mint;
      fillStrokeRRect(g, ax + 48, ay + 108, aw - 96, 300, 22, "rgba(5,10,22,0.95)", boxCol, 3.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      if (!isPnp) {
        g.fillStyle = COL.mintHi; g.font = `700 22px ${FONT_MONO}`;
        g.fillText("THE 'GALACTIC PROOF' PARADOX", SPINE.cx, ay + 158);
        g.fillStyle = COL.white; g.font = `700 44px ${FONT_SANS}`;
        g.fillText("17,000,000 LINES", SPINE.cx, ay + 222);
        g.fillStyle = COL.gold; g.font = `700 24px ${FONT_SANS}`;
        g.fillText("MACHINES VERIFY IT IN 1 DAY", SPINE.cx, ay + 284);
        g.fillStyle = COL.crimHi; g.font = `700 20px ${FONT_MONO}`;
        g.fillText("25 FIELDS MEDALISTS WARN: HUMANS CAN'T READ IT", SPINE.cx, ay + 344);
      } else {
        const pulse = 0.5 + 0.5 * Math.sin(t * 11);
        g.fillStyle = COL.crimHi; g.font = `700 22px ${FONT_MONO}`;
        g.fillText("MILLENNIUM VAULT #7 · STILL LOCKED", SPINE.cx, ay + 154);
        g.fillStyle = COL.crim; g.font = `700 72px ${FONT_MONO}`;
        g.shadowColor = COL.crim; g.shadowBlur = 18 + 12 * pulse;
        g.fillText("P vs NP", SPINE.cx, ay + 234);
        g.shadowBlur = 0;
        g.fillStyle = COL.white; g.font = `700 24px ${FONT_SANS}`;
        g.fillText("IF P = NP FALLS, ENCRYPTION BREAKS", SPINE.cx, ay + 306);
        g.fillStyle = COL.gold; g.font = `700 18px ${FONT_MONO}`;
        g.fillText("BANKS · PASSWORDS · CRYPTOGRAPHY AT STAKE", SPINE.cx, ay + 354);
      }
      g.restore();
      return;
    }

    // Stage A: 3D Exponential Velocity Curve (1992 -> Dec 2026!)
    // Title row inside chart
    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = "#94a3b8"; g.font = `700 16px ${FONT_MONO}`;
    g.fillText("TOP-100 UNSOLVED MATH PROBLEMS SOLVED / PACE", ax + 24, ay + 30);
    g.textAlign = "right";
    g.fillStyle = t >= tr.t_32 ? COL.gold : COL.cyanHi;
    g.fillText(t >= tr.t_32 ? "32 IN 6 MO (>34 YRS!)" : "BASELINE: ~1 / YEAR", ax + aw - 24, ay + 30);

    const gx0 = ax + 78, gx1 = ax + aw - 38, gw = gx1 - gx0;
    const gy0 = ay + 66, gy1 = ay + ah - 64, gh = gy1 - gy0;
    const maxV = 35.0;

    // Horizontal gridlines & Y ticks (0, 10, 20, 30)
    g.font = `700 15px ${FONT_MONO}`;
    for (const yv of [0, 10, 20, 30]) {
      const py = gy1 - (yv / maxV) * gh;
      g.strokeStyle = "rgba(148,163,184,0.16)"; g.lineWidth = 1.2;
      g.beginPath(); g.moveTo(gx0, py); g.lineTo(gx1, py); g.stroke();
      g.textAlign = "right"; g.fillStyle = "#64748b";
      g.fillText(String(yv), gx0 - 12, py);
    }

    // X axis labels (evenly spaced, DEC '26 right-aligned so zero collision!)
    g.textAlign = "center"; g.fillStyle = "#64748b";
    for (const [yr, lbl] of [[1995, "1995"], [2005, "2005"], [2015, "2015"], [2021, "2021"]]) {
      const px = gx0 + ((yr - 1995) / (2026.95 - 1995)) * gw;
      g.fillText(lbl, px, gy1 + 26);
    }
    g.textAlign = "right"; g.fillStyle = COL.gold;
    g.fillText("DEC '26", gx1 + 4, gy1 + 26);

    // Glowing Amber Glass Ceiling: "PREV ALL-TIME RECORD: 4 / YR"
    const recY = gy1 - (4.0 / maxV) * gh;
    g.strokeStyle = COL.amber + "aa"; g.lineWidth = 2.0;
    g.setLineDash([8, 6]);
    g.beginPath(); g.moveTo(gx0, recY); g.lineTo(gx1, recY); g.stroke();
    g.setLineDash([]);
    fillStrokeRRect(g, gx0 + 16, recY - 34, 300, 26, 8, "rgba(38,24,6,0.92)", COL.amber, 1.5);
    g.textAlign = "center"; g.fillStyle = COL.amber; g.font = `700 14px ${FONT_MONO}`;
    g.fillText("PREV RECORD: 4 / YEAR", gx0 + 166, recY - 21);

    // Curve progress driven live from Frame 0 (already moving!) -> blasts vertical right on t_32!
    let curveProg;
    if (t < tr.t_pace) {
      curveProg = lerp(0.18, 0.58, clamp(t / Math.max(0.2, tr.t_pace)));
    } else if (t < tr.t_32) {
      curveProg = lerp(0.58, 0.72, clamp((t - tr.t_pace) / Math.max(0.2, tr.t_32 - tr.t_pace)));
    } else {
      curveProg = lerp(0.72, 1.0, easeOutCubic((t - tr.t_32) / 0.90));
    }

    const mapped = PACE_PTS.map(p => ({
      x: gx0 + ((p.yr - 1995) / (2026.95 - 1995)) * gw,
      y: gy1 - (p.v / maxV) * gh,
      v: p.v,
    }));

    const maxIdx = curveProg * (mapped.length - 1);
    const drawPts = [];
    for (let i = 0; i < mapped.length; i++) {
      if (i <= maxIdx) {
        drawPts.push(mapped[i]);
      } else {
        const prev = mapped[i - 1];
        const frac = maxIdx - (i - 1);
        drawPts.push({ x: lerp(prev.x, mapped[i].x, frac), y: lerp(prev.y, mapped[i].y, frac), v: lerp(prev.v, mapped[i].v, frac) });
        break;
      }
    }

    // Glowing area fill under exponential curve
    if (drawPts.length >= 2) {
      const ag = g.createLinearGradient(0, gy0, 0, gy1);
      ag.addColorStop(0, "rgba(56,239,240,0.45)");
      ag.addColorStop(0.6, "rgba(255,214,62,0.18)");
      ag.addColorStop(1, "rgba(56,239,240,0.02)");
      g.fillStyle = ag;
      g.beginPath();
      g.moveTo(drawPts[0].x, gy1);
      for (const p of drawPts) g.lineTo(p.x, p.y);
      g.lineTo(drawPts[drawPts.length - 1].x, gy1);
      g.closePath();
      g.fill();

      // Main luminous neon curve
      const lg = g.createLinearGradient(gx0, gy1, gx1, gy0);
      lg.addColorStop(0, "#64748b");
      lg.addColorStop(0.68, COL.cyan);
      lg.addColorStop(1, COL.gold);
      g.save();
      g.strokeStyle = lg; g.lineWidth = 6.5; g.lineCap = "round"; g.lineJoin = "round";
      g.shadowColor = COL.cyan; g.shadowBlur = 18;
      g.beginPath();
      g.moveTo(drawPts[0].x, drawPts[0].y);
      for (let i = 1; i < drawPts.length; i++) g.lineTo(drawPts[i].x, drawPts[i].y);
      g.stroke();
      g.restore();

      // Leading glowing orb + pulsing shockwave ring at curve tip!
      const tip = drawPts[drawPts.length - 1];
      const pulse = 0.5 + 0.5 * Math.sin(t * 12);
      g.save();
      g.strokeStyle = COL.gold; g.lineWidth = 2.6;
      g.beginPath(); g.arc(tip.x, tip.y, 16 + 10 * pulse, 0, Math.PI * 2); g.stroke();
      g.fillStyle = "#ffffff";
      g.shadowColor = COL.gold; g.shadowBlur = 20;
      g.beginPath(); g.arc(tip.x, tip.y, 9, 0, Math.PI * 2); g.fill();
      g.restore();

      // Breakout Callout Card once 32 hits (hidden cleanly when Myth Gate / Shatter takes focus!)
      if (t >= tr.t_32 + 0.25 && t < tr.t_gate) {
        const bu = easeOutCubic((t - tr.t_32 - 0.25) / 0.35);
        g.save(); g.globalAlpha = bu;
        fillStrokeRRect(g, gx0 + 20, gy0 + 16, 510, 134, 18, "rgba(7,16,38,0.96)", COL.gold, 2.6);
        g.textAlign = "left"; g.textBaseline = "middle";
        g.fillStyle = COL.gold;
        const bTitle = "32 SOLVED IN 6 MONTHS";
        const bPx = fitTextSize(g, bTitle, FONT_SANS, 466, 30, 22);
        g.font = `700 ${bPx}px ${FONT_SANS}`;
        g.fillText(bTitle, gx0 + 42, gy0 + 52);
        g.fillStyle = COL.cyanHi; g.font = `700 18px ${FONT_MONO}`;
        g.fillText("88 OF 95 TOP-300 AI-ASSISTED", gx0 + 42, gy0 + 91);
        g.fillStyle = "#cbd5e1"; g.font = `700 16px ${FONT_MONO}`;
        g.fillText("$110 AI COMPUTE = $30K HUMAN TIME", gx0 + 42, gy0 + 124);
        g.restore();
      }
    }

    // Science 2026 Breakthrough ribbon on Beat 4!
    if (t >= tr.t_science && t < tr.t_gate) {
      const su = easeOutCubic((t - tr.t_science) / 0.3);
      g.save(); g.globalAlpha = su;
      fillStrokeRRect(g, gx0 + 20, gy0 + 168, 510, 52, 14, "rgba(6,34,26,0.96)", COL.mint, 2.4);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.mintHi; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("SCIENCE: 2026 BREAKTHROUGH OF THE YEAR", gx0 + 275, gy0 + 194);
      g.restore();
    }

    // Holographic Myth Gate ("OFFICIAL CLAY SCORE: 4 / 7?") right before "Nope."!
    if (t >= tr.t_gate && t < tr.t_nope) {
      const gu = easeOutCubic((t - tr.t_gate) / 0.24);
      const pulse = 0.5 + 0.5 * Math.sin(t * 10);
      g.save(); g.globalAlpha = gu;
      fillStrokeRRect(g, SPINE.cx - 340, ay + 170, 680, 146, 22, `rgba(10,22,46,${(0.92 + 0.06 * pulse).toFixed(2)})`, COL.cyan, 3.4);
      g.setLineDash([12, 8]);
      rrectPath(g, SPINE.cx - 328, ay + 182, 656, 122, 16);
      g.strokeStyle = COL.gold; g.lineWidth = 2.0; g.stroke();
      g.setLineDash([]);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyanHi; g.font = `700 20px ${FONT_MONO}`;
      g.fillText("EXPECTATION CHECK:", SPINE.cx, ay + 214);
      g.fillStyle = COL.gold;
      const gPx = fitTextSize(g, "4 OF 7 PRIZES OFFICIALLY WON?", FONT_SANS, 620, 35, 24);
      g.font = `700 ${gPx}px ${FONT_SANS}`;
      g.fillText("4 OF 7 PRIZES OFFICIALLY WON?", SPINE.cx, ay + 266);
      g.restore();
    }

    // Shatter shards on "Nope." + Crimson Clay Reality Stamp!
    if (t >= tr.t_nope && t < tr.t_nope + 1.4) {
      const dt = t - tr.t_nope;
      const alpha = clamp(1 - dt / 1.4);
      for (const sh of SHARDS) {
        const sx = SPINE.cx + sh.ox + sh.vx * dt;
        const sy = ay + 245 + sh.oy + sh.vy * dt + 560 * dt * dt;
        g.save(); g.translate(sx, sy); g.rotate(sh.rot + sh.vr * dt);
        g.globalAlpha = alpha; g.fillStyle = sh.col;
        g.beginPath();
        g.moveTo(0, -sh.sz); g.lineTo(sh.sz * 0.72, sh.sz * 0.65); g.lineTo(-sh.sz * 0.72, sh.sz * 0.42);
        g.closePath(); g.fill();
        g.restore();
      }
    }
    if (t >= tr.t_nope + 0.12 && t < tr.t_matrix) {
      const ru = easeOutCubic((t - tr.t_nope - 0.12) / 0.25);
      g.save(); g.globalAlpha = ru;
      fillStrokeRRect(g, SPINE.cx - 350, ay + 178, 700, 146, 22, "rgba(42,8,20,0.96)", COL.crim, 3.4);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.crimHi; g.font = `700 22px ${FONT_MONO}`;
      g.fillText("CLAY INSTITUTE OFFICIAL SCOREBOARD:", SPINE.cx, ay + 216);
      g.fillStyle = COL.white;
      const rTxt = "STILL ONLY 1 OF 7 ($0 PAID)";
      const rPx = fitTextSize(g, rTxt, FONT_SANS, 640, 42, 28);
      g.font = `700 ${rPx}px ${FONT_SANS}`;
      g.fillText(rTxt, SPINE.cx, ay + 276);
      g.restore();
    }

    g.restore();
  }

  // Lower Half Arena (y = 840..1410): The 7 Holographic $1M Millennium Prize Vault Wall!
  function drawMillenniumVaults(g, t) {
    const tr = SIM.tr;
    if (t >= tr.t_cta) return;

    const wx = SPINE.x, wy = 840, ww = SPINE.w, wh = 568;
    fillStrokeRRect(g, wx, wy, ww, wh, 24, "rgba(6,11,26,0.92)", "#1e325c", 2.4);

    // Header row inside vault wall
    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = COL.gold; g.font = `700 18px ${FONT_MONO}`;
    g.fillText("THE 7 MILLENNIUM PRIZE VAULTS ($1M EACH · SET 2000)", wx + 24, wy + 34);

    // Dynamic live tally pill at top-right of vault wall
    let tallyTxt = "1 / 7 SOLVED (26 YRS)";
    let tallyCol = COL.gold;
    if (t >= tr.t_nope) { tallyTxt = "OFFICIAL: 1/7 · AI: +3"; tallyCol = COL.crim; }
    else if (t >= tr.t_bsd) { tallyTxt = "4 / 7 HIT (+3 IN 90 DAYS)"; tallyCol = COL.cyan; }
    else if (t >= tr.t_riemann) { tallyTxt = "3 / 7 HIT (RIEMANN!)"; tallyCol = COL.gold; }
    else if (t >= tr.t_navier) { tallyTxt = "2 / 7 HIT (NAVIER-STOKES)"; tallyCol = COL.cyan; }
    fillStrokeRRect(g, wx + ww - 294, wy + 16, 274, 36, 10, "rgba(8,18,38,0.95)", tallyCol, 2.0);
    g.textAlign = "center"; g.fillStyle = tallyCol;
    const tPx = fitTextSize(g, tallyTxt, FONT_MONO, 254, 15, 12);
    g.font = `700 ${tPx}px ${FONT_MONO}`;
    g.fillText(tallyTxt, wx + ww - 157, wy + 35);

    // Compute per-vault live unlock state
    function vaultState(v) {
      if (v.id === "poincare") return { lit: true, col: COL.gold, bg: "#241b05", sub: v.sub, tag: "OFFICIAL #1", active: t < tr.t_pace };
      if (v.id === "navier") {
        const on = t >= tr.t_navier;
        return { lit: on, col: on ? COL.cyan : "#334155", bg: on ? "#06212e" : "#0b1224", sub: on ? v.sub : v.lockedSub, tag: on ? "SEP '26 · AI" : "LOCKED · $1M", active: t >= tr.t_navier && t < tr.t_riemann };
      }
      if (v.id === "riemann") {
        const on = t >= tr.t_riemann;
        return { lit: on, col: on ? COL.mint : "#334155", bg: on ? "#062418" : "#0b1224", sub: on ? v.sub : v.lockedSub, tag: on ? "NOV '26 · LEAN" : "LOCKED · $1M", active: t >= tr.t_riemann && t < tr.t_bsd };
      }
      if (v.id === "bsd") {
        const on = t >= tr.t_bsd;
        return { lit: on, col: on ? COL.cyan : "#334155", bg: on ? "#06212e" : "#0b1224", sub: on ? v.sub : v.lockedSub, tag: on ? "DEC '26 · CLAIM" : "LOCKED · $1M", active: t >= tr.t_bsd && t < tr.t_gate };
      }
      if (v.id === "yang") {
        const on = t >= tr.t_bsd;
        return { lit: false, col: on ? COL.amber : "#334155", bg: "#0b1224", sub: on ? v.sub : v.lockedSub, tag: on ? "PARTIAL" : "LOCKED · $1M", active: false };
      }
      if (v.id === "hodge") {
        return { lit: false, col: "#334155", bg: "#0b1224", sub: v.lockedSub, tag: "UNSOLVED", active: false };
      }
      const isPnp = t >= tr.t_pnp;
      return { lit: isPnp, col: isPnp ? COL.crim : "#475569", bg: isPnp ? "#2b0916" : "#111629", sub: v.sub, tag: isPnp ? "STILL STANDS!" : "ENCRYPTION", active: isPnp };
    }

    const padX = 22, gapX = 14;
    const r0W = (ww - padX * 2 - gapX * 3) / 4;
    const r0Y = wy + 72, r0H = 224;
    const r1W = (ww - padX * 2 - gapX * 2) / 3;
    const r1Y = wy + 314, r1H = 228;

    for (const v of VAULTS) {
      const st = vaultState(v);
      const isR0 = v.row === 0;
      const vx = wx + padX + v.col * ((isR0 ? r0W : r1W) + gapX);
      const vy = isR0 ? r0Y : r1Y;
      const vw = isR0 ? r0W : r1W;
      const vh = isR0 ? r0H : r1H;
      const pulse = st.active ? (0.5 + 0.5 * Math.sin(t * 11)) : 0;

      g.save();
      if (st.active) { g.shadowColor = st.col; g.shadowBlur = 18 + 10 * pulse; }
      fillStrokeRRect(g, vx, vy, vw, vh, 18, st.bg, st.col, st.active ? 3.4 : (st.lit ? 2.4 : 1.6));
      g.shadowBlur = 0;

      g.fillStyle = st.col;
      rrectPath(g, vx + 16, vy + 14, vw - 32, 7, 4);
      g.fill();

      const icx = vx + vw / 2, icy = vy + 64;
      g.strokeStyle = st.col; g.lineWidth = 3.0;
      g.beginPath(); g.arc(icx, icy, 22, 0, Math.PI * 2); g.stroke();
      if (st.lit && v.id !== "pnp") {
        g.beginPath();
        g.moveTo(icx - 9, icy + 1); g.lineTo(icx - 2, icy + 8); g.lineTo(icx + 11, icy - 8);
        g.stroke();
      } else {
        g.fillStyle = st.col;
        g.fillRect(icx - 8, icy - 1, 16, 12);
        g.beginPath(); g.arc(icx, icy - 3, 5.5, Math.PI, 0); g.stroke();
      }

      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = st.lit || st.active ? COL.white : "#cbd5e1";
      const nPx = fitTextSize(g, v.name, FONT_SANS, vw - 22, isR0 ? 22 : 27, 15);
      g.font = `700 ${nPx}px ${FONT_SANS}`;
      g.fillText(v.name, icx, vy + 118);

      g.fillStyle = st.lit ? st.col : "#64748b";
      const sPx = fitTextSize(g, st.sub, FONT_MONO, vw - 20, isR0 ? 13 : 16, 11);
      g.font = `700 ${sPx}px ${FONT_MONO}`;
      g.fillText(st.sub, icx, vy + 150);

      fillStrokeRRect(g, vx + 12, vy + vh - 46, vw - 24, 32, 10, "rgba(4,8,20,0.85)", st.col + "cc", 1.5);
      g.fillStyle = st.lit || st.active ? COL.white : "#94a3b8";
      const bPx = fitTextSize(g, st.tag, FONT_MONO, vw - 34, 14, 11);
      g.font = `700 ${bPx}px ${FONT_MONO}`;
      g.fillText(st.tag, icx, vy + vh - 30);

      g.restore();
    }
  }

  // Finale Saveable Millennium Scoreboard Card (Beat 7!)
  function drawFinaleScoreboard(g, t) {
    const tr = SIM.tr;
    if (t < tr.t_cta) return;
    const u = easeOutCubic((t - tr.t_cta) / 0.42);
    const cardX = SPINE.x, cardY = 300, cardW = SPINE.w, cardH = 1106;

    g.save();
    g.globalAlpha = u;
    g.translate(0, (1 - u) * 40);
    fillStrokeRRect(g, cardX, cardY, cardW, cardH, 26, "rgba(8,14,32,0.96)", "#283e70", 2.6);

    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.gold; g.font = `700 28px ${FONT_SANS}`;
    g.fillText("MILLENNIUM PRIZE SCOREBOARD (DEC 2026)", SPINE.cx, cardY + 52);
    g.fillStyle = "#94a3b8"; g.font = `700 17px ${FONT_MONO}`;
    g.fillText("TOP-100 MATH PACE: ~1/YR -> 32 IN 6 MONTHS", SPINE.cx, cardY + 88);

    const rows = [
      { pill: "1 / 7",    title: "OFFICIALLY SOLVED",     sub: "Poincare Conjecture (Perelman, 2003 · Human)",   col: COL.gold, bg: "#241b05" },
      { pill: "+3 IN 90d",title: "AI-CRACKED / CLAIMED",  sub: "Navier-Stokes (Sep) · Riemann (Nov) · BSD (Dec)", col: COL.cyan, bg: "#06202e" },
      { pill: "17M LINES",title: "HUMAN REVIEW BOTTLENECK",sub: "Lean certified Riemann · Clay still paid $0",     col: COL.mint, bg: "#062417" },
      { pill: "3 LEFT",   title: "STILL STANDING OPEN",   sub: "Yang-Mills · Hodge · P vs NP (Encryption Boss)",  col: COL.crim, bg: "#2b0917" },
    ];

    const startY = cardY + 136;
    const rowH = 172;
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      const ru = easeOutCubic((t - tr.t_cta - i * 0.07) / 0.34);
      const ry = startY + i * (rowH + 18);
      g.save(); g.globalAlpha = u * ru;
      fillStrokeRRect(g, cardX + 26, ry, cardW - 52, rowH, 20, r.bg, r.col, i === 3 ? 3.2 : 2.2);

      fillStrokeRRect(g, cardX + 46, ry + 38, 224, 96, 16, "rgba(4,8,20,0.88)", r.col, 2.2);
      g.textAlign = "center"; g.fillStyle = r.col;
      const pPx = fitTextSize(g, r.pill, FONT_MONO, 204, 34, 22);
      g.font = `700 ${pPx}px ${FONT_MONO}`;
      g.fillText(r.pill, cardX + 158, ry + 86);

      g.textAlign = "left"; g.fillStyle = COL.white;
      const tPx = fitTextSize(g, r.title, FONT_SANS, cardW - 350, 31, 20);
      g.font = `700 ${tPx}px ${FONT_SANS}`;
      g.fillText(r.title, cardX + 296, ry + 64);

      g.fillStyle = "#cbd5e1";
      const sPx = fitTextSize(g, r.sub, FONT_MONO, cardW - 350, 17, 13);
      g.font = `700 ${sPx}px ${FONT_MONO}`;
      g.fillText(r.sub, cardX + 296, ry + 114);
      g.restore();
    }

    const pulse = 1 + 0.02 * Math.sin(t * 8);
    g.save();
    g.translate(SPINE.cx, cardY + cardH - 86);
    g.scale(pulse, pulse);
    fillStrokeRRect(g, -372, -44, 744, 88, 18, "#290a17", COL.crim, 2.8);
    g.textAlign = "center";
    g.fillStyle = COL.white; g.font = `700 26px ${FONT_SANS}`;
    g.fillText("WHAT YEAR DOES P vs NP FALL? COMMENT!", 0, -10);
    g.fillStyle = COL.gold; g.font = `700 18px ${FONT_MONO}`;
    g.fillText("SAVE THIS SCOREBOARD · SUBSCRIBE @MOVINGDATA-K6Q", 0, 22);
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

    const cyanKW = new Set(["ai", "millennium", "riemann", "seventeen", "million", "science", "breakthrough", "lean", "code"]);
    const goldKW = new Set(["math", "million-dollar", "thirty-two", "collapsed", "navier-stokes", "birch", "year", "drop"]);
    const crimKW = new Set(["broke", "nope", "still", "one", "seven", "no", "p", "np", "encryption", "fall"]);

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
    g.fillText("Sources: Clay Math Inst.; Science (Dec 17 2026); Damon Binder; Lean/Mathlib", SPINE.cx, 1572);
  }

  window.renderFrame = function(t) {
    const tr = SIM.tr;
    let sx = 0, sy = 0;
    const shakes = [
      [tr.t_32,      0.22, 8.5],
      [tr.t_navier,  0.18, 7.0],
      [tr.t_riemann, 0.24, 10.0],
      [tr.t_bsd,     0.18, 7.0],
      [tr.t_nope,    0.26, 12.0],
      [tr.t_pnp,     0.20, 8.5],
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
    drawVelocityArena(ctx, t);
    drawMillenniumVaults(ctx, t);
    drawFinaleScoreboard(ctx, t);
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
    parser = argparse.ArgumentParser(description="Render ep29 MATH SHOCK #1 — AI Math & Millennium Prize Explosion")
    parser.add_argument("--qa", default=None, help="Render QA keyframes only ('auto' or comma-separated seconds)")
    args = parser.parse_args()

    load_math_dataset()
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    tr = build_triggers(beat_windows, beat_words, total_dur)
    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside 35.0-42.5s window!"

    total_frames = int(round(total_dur * FPS))
    print(f"[exp27] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    sim = {
        "totalDur": total_dur,
        "tr": {k: round(v, 4) for k, v in tr.items() if k != "bw"},
        "subtitles": subtitles,
    }
    html = build_html(sim)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    html_path = OUT_DIR / "exp_ai_math_canvas.html"
    html_path.write_text(html, encoding="utf-8")

    qa_times: list[tuple[str, float]] = [
        ("qa_01_frame0_hook.png", 0.15),
        ("qa_02_top100_breakout.png", round(tr["t_32"] + 0.95, 2)),
        ("qa_03_riemann_vault.png", round(tr["t_riemann"] + 1.20, 2)),
        ("qa_04_science_bsd.png", round(tr["t_science"] + 0.45, 2)),
        ("qa_05_clay_shatter.png", round(tr["t_nope"] + 0.30, 2)),
        ("qa_06_matrix_pnp.png", round(tr["t_pnp"] + 0.55, 2)),
        ("qa_07_finale_scoreboard.png", round(tr["t_drop"] + 0.35, 2)),
    ]

    with sync_playwright() as p:
        launch_kw = {"headless": True, "args": ["--no-sandbox", "--disable-gpu-sandbox"]}
        if CHROME_PATH:
            launch_kw["executable_path"] = CHROME_PATH
        print(f"[exp27] Launching headless Chromium ({CHROME_PATH or 'bundled'})...")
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

        print("[exp27] Mixing 48 kHz stereo audio...")
        audio = synthesize_mix(voice, tr)
        pk = float(np.max(np.abs(audio)))
        rms_db = 20.0 * math.log10(max(1e-9, float(np.sqrt(np.mean(audio * audio)))))
        print(f"[exp27] Audio stats: peak={pk:.3f}, RMS={rms_db:.1f} dBFS, samples={audio.shape[1]}")

        print(f"[exp27] Encoding {WIDTH}x{HEIGHT} H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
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
    print(f"[exp27] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
