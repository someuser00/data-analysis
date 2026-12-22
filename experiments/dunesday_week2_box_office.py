#!/usr/bin/env python3
"""
EXPERIMENT #30 — "BOX OFFICE #2: Doomsday's $977M Global Debut vs All-Time Box Office Legs" [ep43, Instagram Track]
1080x1920 @ 30fps | 48 kHz Stereo AAC | 5-Tower Global Opening vs Final Multiplier Vault + China -76% Shatter

Verified Primary Data (experiments/data/dunesday_box_office_global_2026.csv, finalized Dec 21-22 2026):
  - Avengers: Endgame (2019 + Oct 2026 Encore): $1,223.6M WW opening -> $2,925.5M final (2.39x WW legs, 94% RT)
  - Avengers: Doomsday (Dec 2026): $977.2M finalized WW opening (#2 all-time!), $365.3M US (#1 all-time!),
    $612.2M intl (China $120.9M, UK $55.9M, India $41.9M / Rs 380Cr net), 40% RT — China first Monday -76% ($4.22M)
  - Spider-Man: Brand New Day (Aug 2026): $927.0M WW opening -> $2,541.0M final (2.74x WW legs, 90% RT)
  - Avengers: Infinity War (2018): $640.5M WW opening -> $2,052.4M final (3.20x WW legs, 85% RT)
  - Avatar (2009): $241.6M WW opening -> $2,923.7M final (12.10x WW legs, 81% RT)
  - Dune: Part Three (Dec 2026): $181.0M WW opening ($78.0M US, India Rs 26.3Cr), 78% RT, China opens Dec 31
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
DATA_CSV = ROOT / "experiments" / "data" / "dunesday_box_office_global_2026.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_box_office_2"
TTS_CACHE = OUT_DIR / "cache_box_office_2_tts"
OUT_VIDEO = OUT_DIR / "exp_dunesday_box_office_global_v1.mp4"

# 7 crisp beats: Beat 0 = 9 words, total = 98 words (~36-38s at +0%)
NARRATION_BEATS = [
    "Doomsday nearly hit one billion in three days flat.",
    "Final weekend numbers just locked: nine seventy-seven million worldwide — second biggest opening in cinema history.",
    "It beat Spider-Man Brand New Day and Infinity War, trailing only Endgame's one point two billion.",
    "America set a new record, and India exploded past three eighty crore while Dune Three opened smaller before China.",
    "Now watch the crown above each tower: final totals depend on holiday legs, not opening weekend.",
    "Avatar opened under a quarter billion yet multiplied twelve times. Meanwhile Doomsday just plunged seventy-six percent Monday in China.",
    "Does Doomsday still cross two billion? Comment yes or no, save this chart, and follow for Box Office 3.",
]
BEAT_GAPS = [0.16, 0.16, 0.18, 0.18, 0.20, 0.18]
LEAD_IN_S = 0.06
TAIL_PAD_S = 0.50

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "seventy-seven": ("seventy-seven", "seventy", "977"),
    "twelve": ("twelve", "12"),
    "seventy-six": ("seventy-six", "seventy", "76"),
    "two": ("two", "2"),
}


def load_global_dataset() -> dict[str, dict]:
    assert DATA_CSV.exists(), f"Missing verified CSV: {DATA_CSV}"
    rows: dict[str, dict] = {}
    with DATA_CSV.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            rows[row["key"].strip()] = {
                "title": row["title"].strip(),
                "short_label": row["short_label"].strip(),
                "year": int(row["year"]),
                "ww_open_m": float(row["ww_open_m"]),
                "ww_final_m": float(row["ww_final_m"]),
                "ww_legs_x": float(row["ww_legs_x"]),
                "us_open_m": float(row["us_open_m"]),
                "rt_pct": int(row["rt_pct"]),
                "status": row["status"].strip(),
            }
    assert rows["avengers_doomsday"]["ww_open_m"] == 977.2
    assert rows["avengers_doomsday"]["us_open_m"] == 365.3
    assert rows["avengers_doomsday"]["rt_pct"] == 40
    assert rows["avengers_endgame"]["ww_open_m"] == 1223.6
    assert rows["spiderman_bnd"]["ww_open_m"] == 927.0
    assert rows["infinity_war"]["ww_open_m"] == 640.5
    assert rows["avatar_2009"]["ww_open_m"] == 241.6
    assert rows["avatar_2009"]["ww_legs_x"] == 12.10
    assert rows["dune_3"]["ww_open_m"] == 181.0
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
    print("[exp30] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...", flush=True)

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

        clean_tokens = [tk for tk in txt.replace("—", " ").split() if tk]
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

    t_977 = bw[1][0]
    t_rivals = bw[2][0]
    t_regions = bw[3][0]
    t_crowns = bw[4][0]
    t_avatar = bw[5][0]
    t_crash = word_time(b5, ("meanwhile", "plunged", "seventy-six"), bw[5][0] + 2.8, min_t=bw[5][0] + 1.5)
    t_cta = bw[6][0]
    t_follow = word_time(b6, ("follow", "box"), bw[6][1] - 1.5, min_t=t_cta + 1.2)

    tr = {
        "t_977": t_977,
        "t_rivals": t_rivals,
        "t_regions": t_regions,
        "t_crowns": t_crowns,
        "t_avatar": t_avatar,
        "t_crash": t_crash,
        "t_cta": t_cta,
        "t_follow": t_follow,
        "total_dur": total_dur,
    }
    print(f"[exp30] Total duration = {total_dur:.2f}s | Final hold after t_follow = {total_dur - t_follow:.2f}s")
    for k, v in tr.items():
        print(f"  {k:12s} = {v:.2f}s")
    assert total_dur - t_follow <= 3.5, f"Final hold too long: {total_dur - t_follow:.2f}s"
    return tr


def synthesize_mix(voice: np.ndarray, tr: dict) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    bpm = 122.0
    beat_p = (t * (bpm / 60.0)) % 1.0
    bar_idx = np.floor((t * (bpm / 60.0)) / 4.0).astype(int) % 4
    roots = np.array([55.0, 51.91, 49.0, 58.27])
    f0 = roots[bar_idx]

    kick_env = np.exp(-beat_p * 11.5)
    kick_phase = 2.0 * math.pi * np.cumsum(f0 * (1.0 + 1.1 * np.exp(-beat_p * 24.0))) / SAMPLE_RATE
    sub = 0.056 * np.sin(kick_phase) * kick_env

    pad_l = 0.022 * (np.sin(2 * math.pi * f0 * 3.0 * t) + 0.35 * np.sin(2 * math.pi * f0 * 6.0 * t + 0.25))
    pad_r = 0.022 * (np.sin(2 * math.pi * f0 * 3.0 * t + 0.18) + 0.35 * np.sin(2 * math.pi * f0 * 6.0 * t))
    bed = np.vstack([sub + pad_l, sub + pad_r])

    v_abs = np.abs(voice[0])
    win = int(SAMPLE_RATE * 0.75)
    v_env = np.convolve(v_abs, np.ones(win) / win, mode="same")
    duck = 0.19 - 0.105 * np.clip(v_env * 9.0, 0.0, 1.0)
    mix = bed * (duck * 4.8) + voice

    def add_boom(t_hit: float, freq: float, amp: float = 0.9):
        s0 = int(round(t_hit * SAMPLE_RATE))
        cnt = int(round(0.42 * SAMPLE_RATE))
        if 0 <= s0 < n:
            a1 = min(n, s0 + cnt)
            lt = np.arange(a1 - s0) / SAMPLE_RATE
            boom = 0.26 * amp * np.sin(2 * math.pi * (94 * np.exp(-lt * 6.5)) * lt) * np.exp(-lt * 6.0)
            chime = 0.14 * amp * np.sin(2 * math.pi * freq * lt) * np.exp(-lt * 6.5)
            mix[0, s0:a1] += boom + chime
            mix[1, s0:a1] += boom + chime * 1.05

    add_boom(0.06, 440.0, 0.90)
    add_boom(tr["t_977"], 587.33, 0.95)
    add_boom(tr["t_rivals"], 523.25, 0.80)
    add_boom(tr["t_crowns"], 659.25, 0.90)
    add_boom(tr["t_avatar"], 783.99, 0.90)

    # Glass shatter on China -76% Monday plunge
    s_sh = int(round(tr["t_crash"] * SAMPLE_RATE))
    c_sh = int(round(0.55 * SAMPLE_RATE))
    if 0 <= s_sh < n:
        a1 = min(n, s_sh + c_sh)
        lt = np.arange(a1 - s_sh) / SAMPLE_RATE
        rng = np.random.RandomState(977)
        boom = 0.36 * np.sin(2 * math.pi * (86 * np.exp(-lt * 6.0)) * lt) * np.exp(-lt * 5.0)
        shards = 0.22 * rng.randn(lt.size) * np.exp(-lt * 13.5)
        glass = 0.14 * (
            np.sin(2 * math.pi * 2550 * lt) * np.exp(-lt * 15)
            + np.sin(2 * math.pi * 3400 * lt) * np.exp(-lt * 19)
        )
        mix[0, s_sh:a1] += boom + shards + glass
        mix[1, s_sh:a1] += boom + shards * 0.92 + glass * 1.08

    add_boom(tr["t_cta"], 698.46, 0.80)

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
  // Unified 5-tower arena strictly inside safe zone (x <= 908, y <= 1710)
  const ARENA_X = 56, ARENA_Y = 398, ARENA_W = 848, ARENA_H = 852;
  const BASE_Y = ARENA_Y + ARENA_H - 96;
  const MAX_BAR_H = 660;
  const MAX_USD_M = 3100; // $3.1B ceiling so both opening & $2.925B final fit cleanly!

  const TOWERS = [
    { key: "avatar",    label: "AVATAR",     yr: "2009", openM:  241.6, finalM: 2923.7, legs: "12.1x", rt: "81% RT", col: "#38EFF0", crown: "#22D3EE" },
    { key: "infwar",    label: "INF. WAR",   yr: "2018", openM:  640.5, finalM: 2052.4, legs: "3.2x",  rt: "85% RT", col: "#818CF8", crown: "#A5B4FC" },
    { key: "spidey",    label: "SPIDER-MAN", yr: "2026", openM:  927.0, finalM: 2541.0, legs: "2.7x",  rt: "90% RT", col: "#F5B82E", crown: "#FDE047" },
    { key: "doomsday",  label: "DOOMSDAY",   yr: "2026", openM:  977.2, finalM:    0.0, legs: "???",   rt: "40% RT", col: "#FF3B5C", crown: "#FF5C77", mystery: true },
    { key: "endgame",   label: "ENDGAME",    yr: "2019", openM: 1223.6, finalM: 2925.5, legs: "2.4x",  rt: "94% RT", col: "#22C55E", crown: "#86EFAC" },
  ];

  const SHARDS = [];
  for (let i = 0; i < 36; i++) {
    const a = (i / 36) * Math.PI * 2 + 0.13;
    const spd = 220 + (i * 47) % 380;
    SHARDS.push({
      x: ARENA_X + (3.5 / 5) * ARENA_W,
      y: BASE_Y - (2100 / MAX_USD_M) * MAX_BAR_H,
      vx: Math.cos(a) * spd,
      vy: Math.sin(a) * spd - 140,
      rot: (i * 1.1) % 6.28,
      vr: ((i % 2 === 0 ? 1 : -1) * (4 + (i % 5))),
      sz: 12 + (i % 12),
      col: i % 2 === 0 ? "#FF3B5C" : "#FDE047",
    });
  }

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function easeOutCubic(u) { u = clamp(u, 0, 1); return 1 - Math.pow(1 - u, 3); }
  function rrect(x, y, w, h, r) { ctx.beginPath(); ctx.roundRect(x, y, w, h, r); }

  function activeSubtitle(t) {
    for (const s of subs) { if (t >= s.t0 && t <= s.t1) return s; }
    return subs[subs.length - 1];
  }

  function drawBackground(t) {
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, "#050812");
    g.addColorStop(0.5, "#090E1E");
    g.addColorStop(1, "#050710");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, W, H);

    const crashOn = clamp((t - tr.t_crash) / 0.6, 0, 1);
    const rg = ctx.createRadialGradient(540, 620, 40, 540, 620, 640);
    rg.addColorStop(0, `rgba(255, 59, 92, ${0.09 + 0.12 * crashOn})`);
    rg.addColorStop(1, "rgba(255, 59, 92, 0)");
    ctx.fillStyle = rg;
    ctx.fillRect(0, 0, W, H);
  }

  function drawHeader(t) {
    // Series badge
    rrect(56, 86, 260, 52, 12);
    ctx.fillStyle = "rgba(245, 184, 46, 0.16)";
    ctx.fill();
    ctx.strokeStyle = "#F5B82E";
    ctx.lineWidth = 2.5;
    ctx.stroke();
    ctx.font = "900 28px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#F5B82E";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillText("BOX OFFICE #2", 76, 113);

    rrect(584, 86, 320, 52, 12);
    ctx.fillStyle = "rgba(255,255,255,0.06)";
    ctx.fill();
    ctx.strokeStyle = "rgba(148,163,184,0.35)";
    ctx.lineWidth = 1.8;
    ctx.stroke();
    ctx.font = "700 21px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#CBD5E1";
    ctx.textAlign = "center";
    ctx.fillText("FINALIZED GLOBAL DEBUT", 744, 113);

    // 2-tier contrast headline
    ctx.textAlign = "left";
    ctx.font = "900 64px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#38EFF0";
    ctx.fillText("$977M", 56, 198);

    ctx.font = "800 40px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#94A3B8";
    ctx.fillText("vs", 282, 200);

    const crash = t >= tr.t_crash;
    ctx.font = "900 64px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#FF3B5C";
    ctx.fillText(crash ? "-76% MON" : "40% RT", 346, 198);

    ctx.font = "800 31px 'Liberation Sans', sans-serif";
    ctx.fillStyle = "#E2E8F0";
    ctx.fillText(
      crash ? "CHINA PLUNGED -76% MONDAY — CAN IT HIT $2B?" : "#2 GLOBAL OPENING EVER — CAN IT CATCH AVATAR?",
      56, 256
    );

    // Regional live bar (US #1, India Rs 380Cr vs Dune Rs 26Cr!)
    rrect(56, 294, 848, 76, 16);
    ctx.fillStyle = "rgba(15, 23, 42, 0.92)";
    ctx.fill();
    ctx.strokeStyle = t >= tr.t_regions ? "#38EFF0" : "rgba(148, 163, 184, 0.30)";
    ctx.lineWidth = 2;
    ctx.stroke();

    ctx.textAlign = "center";
    ctx.font = "800 23px 'Liberation Sans', sans-serif";
    ctx.fillStyle = t >= tr.t_regions ? "#38EFF0" : "#CBD5E1";
    const ticker = t >= tr.t_regions
      ? "US $365M (#1!)  |  CHINA $121M  |  INDIA Rs 380Cr (DUNE 3: Rs 26Cr)"
      : "SOLID = 3-DAY GLOBAL OPENING  |  CROWN = FINAL BOX OFFICE TOTAL";
    ctx.fillText(ticker, 480, 333);
    ctx.textAlign = "left";
  }

  function drawArena(t) {
    // Glass arena shell
    rrect(ARENA_X - 8, ARENA_Y - 8, ARENA_W + 16, ARENA_H + 16, 20);
    ctx.fillStyle = "rgba(10, 16, 32, 0.94)";
    ctx.fill();
    ctx.strokeStyle = "rgba(56, 239, 240, 0.28)";
    ctx.lineWidth = 2.4;
    ctx.stroke();

    // Horizontal reference grid lines ($1B, $2B, $2.92B record) with pills in clean open lane (col 4 top / col 2 top)
    const refLines = [
      { m: 1000, lbl: "$1.0B", col: "rgba(148, 163, 184, 0.28)", txt: "#94A3B8", px: ARENA_X + 20 },
      { m: 2000, lbl: "$2.0B CLUB", col: "rgba(245, 184, 46, 0.42)", txt: "#FDE047", px: ARENA_X + 368 },
      { m: 2925, lbl: "$2.92B RECORD", col: "rgba(56, 239, 240, 0.50)", txt: "#38EFF0", px: ARENA_X + 344 },
    ];
    for (const rl of refLines) {
      const ly = BASE_Y - (rl.m / MAX_USD_M) * MAX_BAR_H;
      ctx.save();
      ctx.setLineDash([8, 8]);
      ctx.strokeStyle = rl.col;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(ARENA_X + 12, ly);
      ctx.lineTo(ARENA_X + ARENA_W - 12, ly);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.font = "900 18px 'Liberation Sans', sans-serif";
      const twLbl = ctx.measureText(rl.lbl).width + 18;
      rrect(rl.px, ly - 26, twLbl, 24, 6);
      ctx.fillStyle = "rgba(7, 10, 20, 0.90)";
      ctx.fill();
      ctx.fillStyle = rl.txt;
      ctx.textAlign = "left";
      ctx.textBaseline = "middle";
      ctx.fillText(rl.lbl, rl.px + 9, ly - 14);
      ctx.restore();
    }

    // 5 Glass Shafts
    const slotW = ARENA_W / 5;
    const barW = slotW - 34;

    // Opening bars ALREADY rising live at Frame 0!
    const pOpenDoom = easeOutCubic(clamp((t + 0.35) / 1.4, 0.25, 1));
    const pOpenAll  = easeOutCubic(clamp((t - tr.t_rivals + 0.5) / 1.5, 0.22, 1));
    const pCrowns   = easeOutCubic(clamp((t - tr.t_crowns) / 1.8, 0, 1));
    const pAvatar   = easeOutCubic(clamp((t - tr.t_avatar) / 1.3, 0, 1));

    for (let i = 0; i < TOWERS.length; i++) {
      const tw = TOWERS[i];
      const cx = ARENA_X + i * slotW + slotW * 0.5;
      const bx = cx - barW * 0.5;

      // Glass shaft outline
      rrect(bx, ARENA_Y + 24, barW, BASE_Y - (ARENA_Y + 24), 12);
      ctx.fillStyle = "rgba(15, 23, 42, 0.58)";
      ctx.fill();
      ctx.strokeStyle = tw.mystery ? "rgba(255, 59, 92, 0.45)" : "rgba(148, 163, 184, 0.22)";
      ctx.lineWidth = 2;
      ctx.stroke();

      // 1. Solid Opening Weekend Core (quantized into glowing gold/neon bullion bricks!)
      const pOp = tw.mystery ? pOpenDoom : pOpenAll;
      const openH = (tw.openM / MAX_USD_M) * MAX_BAR_H * pOp;
      const openY = BASE_Y - openH;
      const brickH = 14;
      const nBricks = Math.max(1, Math.floor(openH / brickH));
      for (let b = 0; b < nBricks; b++) {
        const by = BASE_Y - (b + 1) * brickH;
        rrect(bx + 5, by + 1.5, barW - 10, brickH - 3, 4);
        ctx.fillStyle = tw.col;
        ctx.fill();
      }

      // 2. Final Box Office Crown (rising above opening weekend!)
      if (!tw.mystery) {
        const cProg = tw.key === "avatar" ? Math.max(pCrowns * 0.35, pAvatar) : pCrowns;
        if (cProg > 0.01) {
          const extraH = ((tw.finalM - tw.openM) / MAX_USD_M) * MAX_BAR_H * cProg;
          const topY = openY - extraH;
          rrect(bx + 6, topY, barW - 12, extraH - 2, 8);
          ctx.fillStyle = tw.crown;
          ctx.globalAlpha = 0.28;
          ctx.fill();
          ctx.globalAlpha = 0.90;
          ctx.strokeStyle = tw.crown;
          ctx.lineWidth = 2.6;
          ctx.stroke();
          ctx.globalAlpha = 1.0;

          // Final total + multiplier pill anchored on top of settled crown
          if (cProg > 0.6) {
            ctx.textAlign = "center";
            ctx.font = "900 24px 'Liberation Sans', sans-serif";
            ctx.fillStyle = "#FFFFFF";
            ctx.fillText(`$${(tw.finalM / 1000).toFixed(2)}B`, cx, topY - 34);
            ctx.font = "900 21px 'Liberation Sans', sans-serif";
            ctx.fillStyle = tw.crown;
            ctx.fillText(`${tw.legs} LEGS`, cx, topY - 12);
          }
        }
      } else {
        // Mystery Doomsday EXP gate above $977M until t_crash, then SHATTER!
        const expTopY = BASE_Y - (2500 / MAX_USD_M) * MAX_BAR_H;
        const expH = openY - expTopY;
        if (t < tr.t_crash) {
          const pulse = 0.55 + 0.45 * Math.sin(t * 6.0);
          rrect(bx + 6, expTopY, barW - 12, expH - 2, 8);
          ctx.fillStyle = `rgba(255, 59, 92, ${0.14 * pulse})`;
          ctx.fill();
          ctx.setLineDash([8, 6]);
          ctx.strokeStyle = "#FF5C77";
          ctx.lineWidth = 2.8;
          ctx.stroke();
          ctx.setLineDash([]);

          // Bold >=23px pill cleanly above gate
          rrect(bx - 12, expTopY - 46, barW + 24, 38, 9);
          ctx.fillStyle = "#2A0A14";
          ctx.fill();
          ctx.strokeStyle = "#FF5C77";
          ctx.lineWidth = 2.2;
          ctx.stroke();
          ctx.textAlign = "center";
          ctx.font = "900 22px 'Liberation Sans', sans-serif";
          ctx.fillStyle = "#FFE4E6";
          ctx.fillText("EXP $2.5B+?", cx, expTopY - 26);
        } else {
          // Shattered red warning badge!
          const dt = t - tr.t_crash;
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
          const a = easeOutCubic(clamp(dt / 0.35, 0, 1));
          ctx.save();
          ctx.globalAlpha = a;
          rrect(bx - 22, openY - 118, barW + 44, 96, 12);
          ctx.fillStyle = "rgba(88, 10, 26, 0.96)";
          ctx.fill();
          ctx.strokeStyle = "#FF3B5C";
          ctx.lineWidth = 3;
          ctx.stroke();
          ctx.textAlign = "center";
          ctx.font = "900 25px 'Liberation Sans', sans-serif";
          ctx.fillStyle = "#FFE4E6";
          ctx.fillText("CHINA MON:", cx, openY - 86);
          ctx.font = "900 32px 'Liberation Sans', sans-serif";
          ctx.fillStyle = "#FF5C77";
          ctx.fillText("-76% DROP", cx, openY - 46);
          ctx.restore();
        }
      }

      // Opening value pill with crisp dark contrast backing (100% legible on yellow/cyan/green bricks!)
      ctx.textAlign = "center";
      ctx.font = "900 22px 'Liberation Sans', sans-serif";
      const opLbl = tw.openM >= 1000 ? `$${(tw.openM / 1000).toFixed(2)}B` : `$${Math.round(tw.openM)}M`;
      const opBadgeY = openH > 46 ? BASE_Y - openH * 0.5 : openY - 18;
      const opW = ctx.measureText(opLbl).width + 18;
      rrect(cx - opW * 0.5, opBadgeY - 15, opW, 30, 7);
      ctx.fillStyle = "rgba(7, 10, 20, 0.86)";
      ctx.fill();
      ctx.fillStyle = "#FFFFFF";
      ctx.fillText(opLbl, cx, opBadgeY + 1);

      // X-axis label + Rotten Tomatoes pill below shaft
      ctx.font = "900 22px 'Liberation Sans', sans-serif";
      ctx.fillStyle = tw.mystery ? "#FF5C77" : "#FFFFFF";
      ctx.fillText(tw.label, cx, BASE_Y + 26);

      ctx.font = "800 19px 'Liberation Sans', sans-serif";
      ctx.fillStyle = tw.mystery ? "#FCA5A5" : "#94A3B8";
      ctx.fillText(`${tw.yr} · ${tw.rt}`, cx, BASE_Y + 54);
    }
  }

  function drawBottomScorecard(t) {
    const py = 1280;
    rrect(56, py, 848, 178, 18);
    ctx.fillStyle = "rgba(12, 19, 36, 0.94)";
    ctx.fill();
    ctx.strokeStyle = t >= tr.t_cta ? "#F5B82E" : "rgba(148, 163, 184, 0.28)";
    ctx.lineWidth = t >= tr.t_cta ? 3.0 : 2.0;
    ctx.stroke();

    const cards = [
      { label: "DOOMSDAY WW", val: "$977M", sub: "#2 ALL-TIME", col: "#FF5C77" },
      { label: "DUNE 3 WW",   val: "$181M", sub: "CHINA DEC 31", col: "#F5B82E" },
      { label: "AVATAR LEGS", val: "12.1x", sub: "$242M -> $2.92B", col: "#38EFF0" },
      { label: "CHINA MON",   val: t >= tr.t_crash ? "-76%" : "WATCHING", sub: "40% RT CLIFF", col: "#FF3B5C" },
    ];
    const cw = 194, gap = 14, sx = 72;
    for (let i = 0; i < cards.length; i++) {
      const c = cards[i];
      const cx = sx + i * (cw + gap);
      rrect(cx, py + 16, cw, 94, 12);
      ctx.fillStyle = "rgba(7, 10, 20, 0.85)";
      ctx.fill();
      ctx.strokeStyle = c.col;
      ctx.lineWidth = 2;
      ctx.stroke();

      ctx.textAlign = "center";
      ctx.font = "800 18px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#94A3B8";
      ctx.fillText(c.label, cx + cw * 0.5, py + 36);
      ctx.font = "900 32px 'Liberation Sans', sans-serif";
      ctx.fillStyle = c.col;
      ctx.fillText(c.val, cx + cw * 0.5, py + 70);
      ctx.font = "700 16px 'Liberation Sans', sans-serif";
      ctx.fillStyle = "#CBD5E1";
      ctx.fillText(c.sub, cx + cw * 0.5, py + 96);
    }

    const pulse = t >= tr.t_cta ? (0.85 + 0.15 * Math.sin(t * 8)) : 0.7;
    rrect(72, py + 122, 816, 42, 10);
    ctx.fillStyle = t >= tr.t_cta ? `rgba(245, 184, 46, ${0.22 * pulse})` : "rgba(30, 41, 59, 0.72)";
    ctx.fill();
    ctx.font = "900 23px 'Liberation Sans', sans-serif";
    ctx.fillStyle = t >= tr.t_cta ? "#FDE047" : "#CBD5E1";
    ctx.textAlign = "center";
    ctx.fillText(
      t >= tr.t_cta
        ? "DOES DOOMSDAY PASS $2B? COMMENT YES OR NO · SAVE · FOLLOW"
        : "SAVE THIS GLOBAL OPENING LADDER — FOLLOW FOR BOX OFFICE #3",
      480, py + 144
    );
  }

  function drawSubtitlePill(t, sub) {
    if (!sub) return;
    const yCenter = 1544;
    const words = sub.words || [];
    ctx.font = "900 40px 'Liberation Sans', sans-serif";
    const maxW = 804;

    const lines = [];
    let cur = [], curW = 0;
    const spW = ctx.measureText(" ").width;
    for (const w of words) {
      const ww = ctx.measureText(w.word).width;
      if (cur.length && curW + spW + ww > maxW) {
        lines.push(cur); cur = [w]; curW = ww;
      } else {
        cur.push(w); curW = cur.length === 1 ? ww : curW + spW + ww;
      }
    }
    if (cur.length) lines.push(cur);

    const lineH = 50;
    const boxH = lines.length * lineH + 34;
    const boxY = yCenter - boxH * 0.5;
    rrect(56, boxY, 848, boxH, 18);
    ctx.fillStyle = "rgba(6, 10, 22, 0.92)";
    ctx.fill();
    ctx.strokeStyle = "rgba(245, 184, 46, 0.45)";
    ctx.lineWidth = 2.4;
    ctx.stroke();

    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    for (let li = 0; li < lines.length; li++) {
      const ln = lines[li];
      const fullW = ctx.measureText(ln.map(x => x.word).join(" ")).width;
      let x = 480 - fullW * 0.5;
      const ly = boxY + 17 + (li + 0.5) * lineH;
      for (const item of ln) {
        const isNow = t >= item.t0 - 0.03 && t <= item.t1 + 0.06;
        const ww = ctx.measureText(item.word).width;
        if (isNow) {
          rrect(x - 6, ly - 22, ww + 12, 44, 8);
          ctx.fillStyle = "rgba(245, 184, 46, 0.24)";
          ctx.fill();
          ctx.fillStyle = "#FDE047";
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
    ctx.fillText("Sources: Box Office Mojo, The Numbers, Guardian, Livemint (Dec 21-22 2026) | @movingdata_k6q", 56, 1666);
  }

  window.renderFrame = function(t) {
    let sx = 0, sy = 0;
    if (t >= tr.t_crash && t < tr.t_crash + 0.30) {
      const u = 1 - (t - tr.t_crash) / 0.30;
      sx = Math.sin(t * 95) * 14 * u;
      sy = Math.cos(t * 82) * 11 * u;
    }
    ctx.save();
    ctx.translate(sx, sy);
    drawBackground(t);
    drawHeader(t);
    drawArena(t);
    drawBottomScorecard(t);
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
    parser = argparse.ArgumentParser(description="Render ep43 BOX OFFICE #2 — Doomsday $977M Global Debut vs All-Time Legs")
    parser.add_argument("--qa", default=None, help="Render QA keyframes only ('auto' or comma-separated seconds)")
    args = parser.parse_args()

    load_global_dataset()
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    tr = build_triggers(beat_windows, beat_words, total_dur)
    assert 33.0 <= total_dur <= 43.5, f"Runtime {total_dur:.2f}s outside 33-43.5s window!"

    total_frames = int(round(total_dur * FPS))
    print(f"[exp30] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    sim = {
        "totalDur": total_dur,
        "tr": {k: round(v, 4) for k, v in tr.items()},
        "subtitles": subtitles,
    }
    html = build_html(sim)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)
    html_path = OUT_DIR / "exp_box_office_2_canvas.html"
    html_path.write_text(html, encoding="utf-8")

    qa_times: list[tuple[str, float]] = [
        ("qa_01_frame0.png", 0.12),
        ("qa_02_rivals_opening.png", round(tr["t_regions"] + 0.60, 2)),
        ("qa_03_crowns_avatar.png", round(tr["t_avatar"] + 1.10, 2)),
        ("qa_04_china_crash_finale.png", round(tr["t_cta"] + 0.85, 2)),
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

        print("[exp30] Mixing 48 kHz stereo audio...")
        audio = synthesize_mix(voice, tr)
        print(f"[exp30] Encoding {WIDTH}x{HEIGHT} H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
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
    print(f"[exp30] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
