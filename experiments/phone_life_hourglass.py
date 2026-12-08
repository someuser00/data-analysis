#!/usr/bin/env python3
"""
EXPERIMENT #16 — "Living Hourglass + Doomscroll Siphon" (Instagram Track R&D)
1080x1920 @ 30fps | 48 kHz Stereo AAC | Cinema-Grade HTML5 Canvas + Headless Chrome Engine

Visual & Retention Innovation over exp15 (phone_life_grid.py):
  - Replaces the flat 24x40 tile grid with a luminous 4-Act physical glass machine:
    Act 1 (0.00s -> 5.51s): Upper 80-Year Glass Hourglass Bulb (1,920 glowing orbs) ALREADY
      pouring at Frame 0 through pneumatic glass conduits into Sleep (640), Work (288),
      Chores (312) vials, then roaring down into the Central Free-Life Glass Vault (680 orbs).
    Act 2 (5.51s -> 6.76s): Mandatory vials dock into a compact 3-capsule top shelf, Free Vault
      glides left and expands heroically, and a 3D Titanium Smartphone slams in on the right
      with a live continuously scrolling Reels/TikTok UI inside its OLED screen.
    Act 3 (6.76s -> 16.10s): Curved Crimson Glass Siphon extracts 396 topmost golden orbs
      off the cratering sand mountain, turning them crimson & bursting glowing hearts inside
      the live feed, shattering the etched "50% FREE LIFE" crystal ring at t = 11.93s into
      45 240Hz crystal shards + shockwave + camera shake.
    Act 4 (16.55s -> 22.58s): Smooth damped dolly push-in (1.075x) framing the remaining
      11.8-year puddle (284 orbs) & crisp CTA banner ("CHECK YOUR SCREEN TIME" ->
      "SEND THIS TO SOMEONE WORSE").
"""

from __future__ import annotations

import argparse
import asyncio
import base64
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
# Config & Verified 1,920-Orb Budget (1 orb = 1/24 year = 15.2 days)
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
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_phone_life_hourglass"
TTS_CACHE = OUT_DIR / "cache_phone_life_grid_v2_tts"
OUT_VIDEO = OUT_DIR / "exp_phone_life_hourglass_v1.mp4"

N_SLEEP = 640       # 26.67 yrs (8.0 hrs/day)
N_WORK = 288        # 12.00 yrs (BLS ATUS + OECD career/school/commute)
N_CHORE = 312       # 13.00 yrs (BLS ATUS 2025 ~3.9 hrs/day chores/meals/upkeep)
N_PHONE4 = 264      # 11.00 yrs (4.0 hrs/day)
N_PHONE6 = 132      # +5.50 yrs (6.0 hrs/day total 396 orbs = 16.50 yrs = 58.2% of free life)
N_LEFT = 284        # 11.83 yrs truly yours
N_ORBS = N_SLEEP + N_WORK + N_CHORE + N_PHONE4 + N_PHONE6 + N_LEFT
assert N_ORBS == 1920

N_FREE = N_PHONE4 + N_PHONE6 + N_LEFT  # 680 = 28.33 yrs
N_PHONE_TOTAL = N_PHONE4 + N_PHONE6    # 396 = 16.50 yrs
assert N_FREE == 680 and N_PHONE_TOTAL == 396

# Verified v2 narration beats (~60 words, 158-200 wpm at natural +0% + 0.55s breath gaps)
NARRATION_BEATS = [
    "Your whole eighty-year life. Sleep, work, and chores leave just twenty-eight free years.",
    "Now add your phone. Four hours a day? That steals eleven full years.",
    "Scroll six hours a day? That shatters half your free life. Sixteen and a half years, gone.",
    "Under twelve free years left. Out of eighty.",
    "Check your Screen Time. Send this to someone worse.",
]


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

        raw_tokens: list[str] = [tok for tok in txt.split() if tok != "—"]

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

    bridged: list[dict] = []
    for idx, (s0, _s1, txt, wlist) in enumerate(subtitles):
        st = 0.0 if idx == 0 else s0
        et = subtitles[idx + 1][0] if idx + 1 < len(subtitles) else total_dur
        bridged.append({"t0": st, "t1": et, "text": txt, "words": wlist})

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
    print("[exp16] WordBoundary triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:16s} = {v:.2f}s")
    return tr


# ---------------------------------------------------------------------------
# Audio Micro-SFX Schedule & 48 kHz Stereo Studio Mix
# ---------------------------------------------------------------------------
def build_audio_sfx_events(tr: dict) -> tuple[list[tuple[float, float]], list[tuple[float, float, float]]]:
    """Deterministic mirror of the JS orb pour & siphon capture timestamps."""
    sand_events: list[tuple[float, float]] = []
    # Sleep pour (left pan ~0.18)
    s0, s1 = tr["t_sleep_start"], max(tr["t_sleep_start"] + 0.85, tr["t_work_start"] - 0.06)
    for k in range(0, N_SLEEP, 14):
        ts = s0 + (k / N_SLEEP) * (s1 - s0) + 0.25
        if ts >= 0.0:
            sand_events.append((ts, 0.18))
    # Work pour (right pan ~0.80)
    w0, w1 = tr["t_work_start"] + 0.03, max(tr["t_work_start"] + 0.45, tr["t_chores_start"] - 0.06)
    for k in range(0, N_WORK, 12):
        ts = w0 + (k / N_WORK) * (w1 - w0) + 0.24
        sand_events.append((ts, 0.80))
    # Chores pour (right pan ~0.82)
    c0, c1 = tr["t_chores_start"] + 0.03, max(tr["t_chores_start"] + 0.50, tr["t_free_reveal"] - 0.06)
    for k in range(0, N_CHORE, 12):
        ts = c0 + (k / N_CHORE) * (c1 - c0) + 0.26
        sand_events.append((ts, 0.82))
    # Free waterfall into vault (center pan 0.50)
    f0, f1 = tr["t_free_reveal"] - 0.04, tr["t_phone_in"] - 0.34
    for k in range(0, N_FREE, 16):
        ts = f0 + (k / N_FREE) * (f1 - f0) + 0.28
        sand_events.append((ts, 0.50))

    siphon_events: list[tuple[float, float, float]] = []
    # 4h/day siphon arrivals (264 orbs)
    p4_0, p4_1 = tr["t_phone4_start"], max(tr["t_phone4_start"] + 0.65, tr["t_phone4_end"] - 0.46)
    for k in range(N_PHONE4):
        ts = p4_0 + (k / N_PHONE4) * (p4_1 - p4_0) + 0.44
        siphon_events.append((ts, 0.72, k / N_PHONE_TOTAL))
    # 6h/day siphon arrivals (132 orbs crossing mid cleanly at t_half_shatter)
    p6_0 = tr["t_heavy_start"] + 0.05
    p6_mid = max(p6_0 + 0.40, tr["t_half_shatter"] - 0.38)
    p6_1 = max(p6_mid + 0.45, tr["t_phone6_end"] - 0.42)
    n_pre = 76
    n_post = N_PHONE6 - n_pre
    for k in range(n_pre):
        ts = p6_0 + (k / max(1, n_pre - 1)) * (p6_mid - p6_0) + 0.38
        siphon_events.append((ts, 0.76, (N_PHONE4 + k) / N_PHONE_TOTAL))
    for k in range(n_post):
        ts = p6_mid + ((k + 1) / max(1, n_post)) * (p6_1 - p6_mid) + 0.38
        siphon_events.append((ts, 0.78, (N_PHONE4 + n_pre + k) / N_PHONE_TOTAL))

    return sand_events, siphon_events


def synthesize_music_and_sfx(
    voice: np.ndarray,
    tr: dict,
    sand_events: list[tuple[float, float]],
    siphon_events: list[tuple[float, float, float]],
) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Warm obsidian ambient synth + 112 BPM pulse tightening smoothly on Smartphone arrival
    freqs = np.select(
        [(t % 8.0) < 2.0, (t % 8.0) < 4.0, (t % 8.0) < 6.0],
        [73.42, 65.41, 82.41],
        default=55.00,
    )
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.34 * np.sin(phase) + 0.12 * np.sin(2.0 * phase)
    beat_hz = 112.0 / 60.0
    pulse_env = 0.56 + 0.44 * (0.5 + 0.5 * np.sin(2.0 * math.pi * beat_hz * t))
    pad_l = 0.11 * np.sin(2.0 * math.pi * 293.66 * t + 0.25 * np.sin(2.0 * math.pi * 0.22 * t))
    pad_r = 0.11 * np.sin(2.0 * math.pi * 440.00 * t - 0.25 * np.sin(2.0 * math.pi * 0.22 * t))

    tension = np.where(t >= tr["t_phone_in"], 1.16, 0.90).astype(np.float32)
    music = np.vstack([
        (bass * pulse_env * tension + pad_l).astype(np.float32),
        (bass * pulse_env * tension + pad_r).astype(np.float32),
    ])

    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, kernel, mode="same")
    duck = np.where(smooth_v > 0.012, 0.085, 0.195).astype(np.float32)
    music *= np.convolve(duck, kernel, mode="same")

    sfx = np.zeros_like(voice)

    def add_tone(ts: float, f: float, amp: float, pan: float, dur: float = 0.08, decay: float = 42.0):
        i0 = int(ts * SAMPLE_RATE)
        ln = int(dur * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (
            amp * np.sin(2.0 * math.pi * f * lt)
            + 0.32 * amp * np.sin(2.0 * math.pi * (2.0 * f) * lt)
        ) * np.exp(-lt * decay)
        sfx[0, i0 : i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (w * pan).astype(np.float32)

    def add_sub_boom(ts: float, f0: float = 110.0, f1: float = 42.0, amp: float = 0.20, dur: float = 0.26):
        i0 = int(ts * SAMPLE_RATE)
        ln = int(dur * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = f0 * ((f1 / f0) ** (lt / dur))
        w = (amp * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 11.0)).astype(np.float32)
        sfx[0, i0 : i0 + ln] += w
        sfx[1, i0 : i0 + ln] += w

    def add_shatter(ts: float):
        i0 = int(ts * SAMPLE_RATE)
        dur = 0.34
        ln = int(dur * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 104.0 * ((32.0 / 104.0) ** (lt / dur))
        sub = 0.28 * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 11.0)
        rng = np.random.RandomState(7712)
        noise = rng.normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(noise, prepend=noise[0])
        glass = (
            0.105 * hp
            + 0.072 * np.sin(2.0 * math.pi * 2340.0 * lt)
            + 0.060 * np.sin(2.0 * math.pi * 3190.0 * lt)
            + 0.048 * np.sin(2.0 * math.pi * 4120.0 * lt)
        ) * np.exp(-lt * 13.5)
        w = (sub + glass).astype(np.float32)
        sfx[0, i0 : i0 + ln] += w
        sfx[1, i0 : i0 + ln] += w

    # Delicate crystalline sand chimes during Hourglass waterfall
    last_s = -1.0
    for ts, pan in sand_events:
        if ts - last_s < 0.065:
            continue
        last_s = ts
        add_tone(ts, 520.0 + pan * 260.0, 0.020, pan, dur=0.055, decay=58.0)

    # Rising crystalline heart/notification pop blips when orbs siphon into the smartphone
    last_x = -1.0
    for ts, pan, prog in siphon_events:
        if ts - last_x < 0.052:
            continue
        last_x = ts
        add_tone(ts, 460.0 + prog * 440.0, 0.030, pan, dur=0.075, decay=40.0)

    # Magnetic glass dock thud + chime when 3D Smartphone enters
    add_sub_boom(tr["t_phone_in"], f0=125.0, f1=46.0, amp=0.18, dur=0.22)
    add_tone(tr["t_phone_in"] + 0.04, 196.0, 0.055, 0.65, dur=0.22, decay=14.0)

    # 50% FREE LIFE crystal glass shatter impact
    add_shatter(tr["t_half_shatter"])

    fade_out_n = min(int(0.32 * SAMPLE_RATE), n)
    music[:, -fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)

    return np.tanh((voice * 1.12 + music + sfx) * 0.94).astype(np.float32)


# ---------------------------------------------------------------------------
# Cinema-Grade HTML5 Canvas Engine (Living Hourglass + Doomscroll Siphon)
# ---------------------------------------------------------------------------
HTML_TEMPLATE = r"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  @font-face {
    font-family: "LibSans";
    font-weight: 700;
    src: url("file:///usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf");
  }
  @font-face {
    font-family: "LibMono";
    font-weight: 700;
    src: url("file:///usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf");
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { width: 1080px; height: 1920px; overflow: hidden; background: #050814; }
  canvas { display: block; width: 1080px; height: 1920px; }
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
(() => {
  const W = 1080, H = 1920;
  const ARENA = { l: 44, t: 274, r: 974, b: 1536, w: 930, h: 1262 };
  const c = document.getElementById("c");
  const ctx = c.getContext("2d");

  const FONT_SANS = '"LibSans", "Liberation Sans", sans-serif';
  const FONT_MONO = '"LibMono", "Liberation Mono", monospace';

  // Semantic Palette
  const COL = {
    bgTop: "#050814",
    bgBot: "#0b1228",
    white: "#f8faff",
    soft: "#bac8e4",
    dim: "#7282a6",
    goldLo: "#ce8e12",
    goldHi: "#ffd43c",
    goldCap: "#fff6be",
    sleepLo: "#324076",
    sleepHi: "#6482dc",
    sleepCap: "#b4c8ff",
    workLo: "#225c92",
    workHi: "#44a2e8",
    workCap: "#b2e4ff",
    choreLo: "#16747c",
    choreHi: "#30bcc0",
    choreCap: "#b0f8f6",
    cyanLo: "#1294b2",
    cyan: "#34f2de",
    cyanCap: "#dafffa",
    crimLo: "#b01430",
    crimHi: "#fc385a",
    crimCap: "#ffd4dc",
  };

  function clamp(v, a = 0, b = 1) { return v < a ? a : (v > b ? b : v); }
  function lerp(a, b, t) { return a + (b - a) * clamp(t); }
  function easeOutCubic(u) { u = clamp(u); return 1 - Math.pow(1 - u, 3); }
  function easeInOutCubic(u) { u = clamp(u); return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; }

  function mulberry32(seed) {
    let a = seed >>> 0;
    return () => {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

  function makeOrbSprite(core, mid, glowRgba, sz = 28) {
    const sc = document.createElement("canvas");
    sc.width = sc.height = sz;
    const g = sc.getContext("2d");
    const r = sz / 2;
    const grad = g.createRadialGradient(r, r, 0.5, r, r, r);
    grad.addColorStop(0.0, core);
    grad.addColorStop(0.32, mid);
    grad.addColorStop(0.62, glowRgba);
    grad.addColorStop(1.0, "rgba(0,0,0,0)");
    g.fillStyle = grad;
    g.fillRect(0, 0, sz, sz);
    return sc;
  }

  function makeHeartSprite(sz = 28) {
    const sc = document.createElement("canvas");
    sc.width = sc.height = sz;
    const g = sc.getContext("2d");
    const cx = sz / 2, cy = sz / 2;
    const aura = g.createRadialGradient(cx, cy, 1, cx, cy, sz * 0.48);
    aura.addColorStop(0, "rgba(255,70,115,0.85)");
    aura.addColorStop(0.6, "rgba(252,56,90,0.28)");
    aura.addColorStop(1, "rgba(252,56,90,0)");
    g.fillStyle = aura;
    g.fillRect(0, 0, sz, sz);

    g.save();
    g.translate(cx, cy + 1);
    const s = sz * 0.026;
    g.beginPath();
    g.moveTo(0, 8 * s);
    g.bezierCurveTo(-11 * s, 1 * s, -11 * s, -9 * s, -5 * s, -9 * s);
    g.bezierCurveTo(-1.5 * s, -9 * s, 0, -5.5 * s, 0, -4 * s);
    g.bezierCurveTo(0, -5.5 * s, 1.5 * s, -9 * s, 5 * s, -9 * s);
    g.bezierCurveTo(11 * s, -9 * s, 11 * s, 1 * s, 0, 8 * s);
    g.closePath();
    g.fillStyle = "#ff4c78";
    g.fill();
    g.strokeStyle = "#ffdce4";
    g.lineWidth = 1.1;
    g.stroke();
    g.restore();
    return sc;
  }

  const SP = {
    gold: makeOrbSprite("#fffde8", "#ffd43c", "rgba(255,180,24,0.42)", 26),
    goldHot: makeOrbSprite("#ffffff", "#ffe978", "rgba(255,212,60,0.58)", 28),
    sleep: makeOrbSprite("#eff4ff", "#6e8eff", "rgba(74,104,216,0.44)", 24),
    work: makeOrbSprite("#e8f8ff", "#44a2e8", "rgba(34,132,224,0.44)", 24),
    chore: makeOrbSprite("#ebfffe", "#30bcc0", "rgba(28,176,184,0.44)", 24),
    crimson: makeOrbSprite("#ffe8ee", "#fc385a", "rgba(232,20,62,0.52)", 28),
    heart: makeHeartSprite(30),
  };

  function rrectPath(g, x, y, w, h, r) {
    r = Math.max(1, Math.min(r, w / 2, h / 2));
    g.beginPath();
    g.moveTo(x + r, y);
    g.lineTo(x + w - r, y);
    g.quadraticCurveTo(x + w, y, x + w, y + r);
    g.lineTo(x + w, y + h - r);
    g.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
    g.lineTo(x + r, y + h);
    g.quadraticCurveTo(x, y + h, x, y + h - r);
    g.lineTo(x, y + r);
    g.quadraticCurveTo(x, y, x + r, y);
    g.closePath();
  }

  function fillStrokeRRect(g, x, y, w, h, r, fill, stroke, lw = 2) {
    rrectPath(g, x, y, w, h, r);
    if (fill) { g.fillStyle = fill; g.fill(); }
    if (stroke && lw > 0) { g.strokeStyle = stroke; g.lineWidth = lw; g.stroke(); }
  }

  function fitTextSize(g, txt, family, maxW, maxSize, minSize = 14) {
    let sz = maxSize;
    while (sz > minSize) {
      g.font = `700 ${sz}px ${family}`;
      if (g.measureText(txt).width <= maxW) break;
      sz -= 1;
    }
    return sz;
  }

  // Vector icons (zero Unicode emojis!)
  function drawMoonIcon(g, cx, cy, r, col) {
    g.save();
    g.fillStyle = col;
    g.beginPath();
    g.arc(cx, cy, r, 0.35 * Math.PI, 1.85 * Math.PI, false);
    g.arc(cx + r * 0.42, cy - r * 0.25, r * 0.78, 1.78 * Math.PI, 0.48 * Math.PI, true);
    g.closePath();
    g.fill();
    g.restore();
  }

  function drawBriefcaseIcon(g, cx, cy, r, col) {
    g.save();
    g.strokeStyle = col;
    g.fillStyle = col;
    g.lineWidth = 2;
    const w = r * 1.9, h = r * 1.35;
    rrectPath(g, cx - w / 2, cy - h / 2 + 2, w, h, 3);
    g.stroke();
    g.beginPath();
    g.moveTo(cx - r * 0.42, cy - h / 2 + 2);
    g.lineTo(cx - r * 0.42, cy - h / 2 - 2);
    g.lineTo(cx + r * 0.42, cy - h / 2 - 2);
    g.lineTo(cx + r * 0.42, cy - h / 2 + 2);
    g.stroke();
    g.fillRect(cx - 2.5, cy, 5, 4);
    g.restore();
  }

  function drawSparkleIcon(g, cx, cy, r, col) {
    g.save();
    g.fillStyle = col;
    g.beginPath();
    g.moveTo(cx, cy - r);
    g.quadraticCurveTo(cx + r * 0.16, cy - r * 0.16, cx + r, cy);
    g.quadraticCurveTo(cx + r * 0.16, cy + r * 0.16, cx, cy + r);
    g.quadraticCurveTo(cx - r * 0.16, cy + r * 0.16, cx - r, cy);
    g.quadraticCurveTo(cx - r * 0.16, cy - r * 0.16, cx, cy - r);
    g.closePath();
    g.fill();
    g.restore();
  }

  // Geometry helpers
  function evalCubicBezier(p0, p1, p2, p3, u) {
    const m = 1 - u;
    return [
      m*m*m*p0[0] + 3*m*m*u*p1[0] + 3*m*u*u*p2[0] + u*u*u*p3[0],
      m*m*m*p0[1] + 3*m*m*u*p1[1] + 3*m*u*u*p2[1] + u*u*u*p3[1],
    ];
  }

  function vaultRect(uPhone) {
    const cx = lerp(509, 264, uPhone);
    const w = lerp(320, 340, uPhone);
    const top = lerp(695, 430, uPhone);
    const bot = lerp(1445, 1380, uPhone);
    return { cx, x: cx - w / 2, w, top, bot, h: bot - top, floorY: bot - 12 };
  }

  function upperBulbHalfW(y) {
    // Upper hourglass bulb spans y = 308 (halfW=132) down to neck y = 584 (halfW=15)
    const u = clamp((y - 308) / (584 - 308));
    if (u < 0.34) return 132 - 8 * Math.pow(u / 0.34, 2);
    const v = (u - 0.34) / 0.66;
    const s = v * v * (3 - 2 * v);
    return lerp(124, 15, s);
  }

  function traceUpperBulb(g) {
    const ptsL = [], ptsR = [];
    for (let i = 0; i <= 28; i++) {
      const y = 308 + (584 - 308) * (i / 28);
      const hw = upperBulbHalfW(y);
      ptsL.push([509 - hw, y]);
      ptsR.push([509 + hw, y]);
    }
    g.beginPath();
    g.moveTo(ptsL[0][0], ptsL[0][1]);
    for (let i = 1; i < ptsL.length; i++) g.lineTo(ptsL[i][0], ptsL[i][1]);
    for (let i = ptsR.length - 1; i >= 0; i--) g.lineTo(ptsR[i][0], ptsR[i][1]);
    g.closePath();
  }

  // Simulation state
  let SIM = null;

  window.initSim = function (cfg) {
    const tr = cfg.tr;
    const rng = mulberry32(20261207);

    // 1. Pre-compute ambient stardust bokeh
    const bokeh = [];
    for (let i = 0; i < 64; i++) {
      bokeh.push({
        x: rng() * W,
        y: rng() * H,
        r: 1.0 + rng() * 2.4,
        sp: 8 + rng() * 22,
        a: 0.08 + rng() * 0.22,
        ph: rng() * 6.28,
      });
    }

    // 2. Upper bulb packed decorative gold sand orbs (bottom-up sorted so drain peels cleanly)
    const bulbOrbs = [];
    for (let i = 0; i < 520; i++) {
      // Sample evenly across bulb height with non-uniform funnel bias toward wider upper cross-section
      const uArea = Math.pow((i + rng() * 0.85) / 520, 0.72);
      const y = lerp(576, 326, uArea);
      const hw = upperBulbHalfW(y) - 10;
      const rx = (rng() * 2 - 1);
      const x = 509 + rx * hw;
      bulbOrbs.push({ x, y, rx, yNorm: clamp((y - 326) / (576 - 326)), hot: rng() < 0.22, ph: rng() * 6.28 });
    }
    // Sort top-to-bottom so draining removes top orbs first!
    bulbOrbs.sort((a, b) => a.y - b.y);

    // 3. Sleep, Work, Chores packed side-vial orbs
    const sleepPack = [], workPack = [], chorePack = [];
    for (let i = 0; i < 200; i++) {
      sleepPack.push({ rowU: i / 200, colU: rng() * 2 - 1, ph: rng() * 6.28 });
    }
    for (let i = 0; i < 110; i++) {
      workPack.push({ rowU: i / 110, colU: rng() * 2 - 1, ph: rng() * 6.28 });
    }
    for (let i = 0; i < 120; i++) {
      chorePack.push({ rowU: i / 120, colU: rng() * 2 - 1, ph: rng() * 6.28 });
    }

    // 4. All 680 Free Vault orbs (ordered bottom 0..283 surviving, 284..415 6h-stolen, 416..679 4h-stolen)
    const freeOrbs = [];
    const s0 = tr.t_sleep_start;
    const s1 = Math.max(s0 + 0.85, tr.t_work_start - 0.06);
    const w0 = tr.t_work_start + 0.03;
    const w1 = Math.max(w0 + 0.45, tr.t_chores_start - 0.06);
    const c0 = tr.t_chores_start + 0.03;
    const c1 = Math.max(c0 + 0.50, tr.t_free_reveal - 0.06);
    const f0 = tr.t_free_reveal - 0.04;
    const f1 = tr.t_phone_in - 0.34;

    const p4_0 = tr.t_phone4_start;
    const p4_1 = Math.max(p4_0 + 0.65, tr.t_phone4_end - 0.46);
    const p6_0 = tr.t_heavy_start + 0.05;
    const p6_mid = Math.max(p6_0 + 0.40, tr.t_half_shatter - 0.38);
    const p6_1 = Math.max(p6_mid + 0.45, tr.t_phone6_end - 0.42);

    const nLeft = 284, nP6 = 132, nP4 = 264, nFree = 680;
    const nPreHalf = 76; // crosses 340 half threshold cleanly at t_half_shatter!

    for (let idx = 0; idx < nFree; idx++) {
      // Bottom 0..679 height mapping: row jitter + domed crown when freshly landed
      const baseH = (idx + 0.5) / nFree;
      const colU = (rng() * 2 - 1);
      // Center slightly taller early, flatter when cratered during siphon
      const heapBias = 0.022 * (1 - colU * colU);
      const hFrac = clamp(baseH * 0.985 + (rng() - 0.5) * 0.018 + heapBias, 0.008, 1.015);

      // Waterfall arrival into Free Vault (in Act 1 before t_phone_in):
      const detFree = f0 + (idx / nFree) * (f1 - f0) + (rng() - 0.5) * 0.04;
      const landFree = detFree + 0.28;

      // Siphon schedule for top 396 orbs (idx = 679 down to 284):
      let siphonStart = 1e9, siphonDur = 0.42;
      if (idx >= nLeft) {
        const orderFromTop = (nFree - 1) - idx; // 0..395
        if (orderFromTop < nP4) {
          siphonStart = p4_0 + (orderFromTop / nP4) * (p4_1 - p4_0);
          siphonDur = 0.44;
        } else {
          const j = orderFromTop - nP4; // 0..131
          if (j < nPreHalf) {
            siphonStart = p6_0 + (j / Math.max(1, nPreHalf - 1)) * (p6_mid - p6_0);
          } else {
            siphonStart = p6_mid + ((j - nPreHalf + 1) / Math.max(1, nP6 - nPreHalf)) * (p6_1 - p6_mid);
          }
          siphonDur = 0.38;
        }
      }
      freeOrbs.push({
        idx,
        colU,
        hFrac,
        detFree,
        landFree,
        siphonStart,
        siphonDur,
        hot: rng() < 0.25,
        swirlDir: (rng() < 0.5 ? -1 : 1),
        ph: rng() * 6.28,
      });
    }

    // Stream particles for Sleep/Work/Chores pipes (visual high-density flow)
    const pipeOrbs = [];
    for (let k = 0; k < 220; k++) {
      pipeOrbs.push({ kind: 0, t0: lerp(s0, s1, k / 220), dur: 0.28, spread: (rng() - 0.5) * 6, hot: rng() < 0.3 });
    }
    for (let k = 0; k < 110; k++) {
      pipeOrbs.push({ kind: 1, t0: lerp(w0, w1, k / 110), dur: 0.26, spread: (rng() - 0.5) * 5, hot: rng() < 0.3 });
    }
    for (let k = 0; k < 120; k++) {
      pipeOrbs.push({ kind: 2, t0: lerp(c0, c1, k / 120), dur: 0.29, spread: (rng() - 0.5) * 5, hot: rng() < 0.3 });
    }

    // Live animated Reels feed cards inside phone
    const reelCards = [
      { g0: "#34144c", g1: "#a32258", tag: "@nightscroll", w: 0.72, accent: "#ff5c8a" },
      { g0: "#10324c", g1: "#187a8c", tag: "@dailyclips", w: 0.84, accent: "#34f2de" },
      { g0: "#471e14", g1: "#ba4d1c", tag: "@one_more_vid", w: 0.64, accent: "#ffd43c" },
      { g0: "#182b52", g1: "#4942a8", tag: "@fyp_loop", w: 0.78, accent: "#7da2ff" },
      { g0: "#3d122c", g1: "#b8254d", tag: "@midnight_feed", w: 0.68, accent: "#ff7296" },
    ];

    SIM = {
      cfg,
      tr,
      bokeh,
      bulbOrbs,
      sleepPack,
      workPack,
      chorePack,
      freeOrbs,
      pipeOrbs,
      reelCards,
      timings: { s0, s1, w0, w1, c0, c1, f0, f1, p4_0, p4_1, p6_0, p6_1 },
      hearts: [],
      sparks: [],
      shards: [],
      embers: [],
      shardsSpawned: false,
      phoneDockSpawned: false,
      siphonedSeen: new Set(),
      feedScroll: 0,
      curFrame: -1,
      curTime: 0,
      rng: mulberry32(99173),
    };
    window.stepToFrame(0);
  };

  function stepDt(t, dt) {
    const { tr, timings } = SIM;
    const isHeavy = t >= tr.t_heavy_start;
    if (t >= tr.t_phone_in) {
      SIM.feedScroll += dt * (isHeavy ? 235 : 108);
    }

    // Smartphone dock sparks
    if (!SIM.phoneDockSpawned && t >= tr.t_phone_in + 0.08) {
      SIM.phoneDockSpawned = true;
      for (let k = 0; k < 26; k++) {
        const ang = SIM.rng() * 6.28;
        const spd = 90 + SIM.rng() * 220;
        SIM.sparks.push({
          x: 760 + (SIM.rng() - 0.5) * 180,
          y: 805 + (SIM.rng() - 0.5) * 320,
          vx: Math.cos(ang) * spd,
          vy: Math.sin(ang) * spd,
          life: 0.45,
          maxLife: 0.45,
          col: COL.crimCap,
          r: 3 + SIM.rng() * 2.5,
        });
      }
    }

    // Waterfall splash sparks inside Vault during Act 1 free pour
    if (t >= timings.f0 + 0.25 && t <= timings.f1 + 0.2 && SIM.rng() < 0.72) {
      const uPhone = t < tr.t_phone_in ? 0 : easeInOutCubic((t - tr.t_phone_in) / 0.65);
      const vr = vaultRect(uPhone);
      const fillRatio = clamp((t - timings.f0 - 0.22) / (timings.f1 - timings.f0));
      const topY = vr.floorY - fillRatio * 510;
      for (let k = 0; k < 2; k++) {
        SIM.sparks.push({
          x: vr.cx + (SIM.rng() - 0.5) * 28,
          y: topY,
          vx: (SIM.rng() - 0.5) * 190,
          vy: -60 - SIM.rng() * 140,
          life: 0.34,
          maxLife: 0.34,
          col: COL.goldCap,
          r: 2.5 + SIM.rng() * 2.0,
        });
      }
    }

    // Track siphon captures -> spawn glowing hearts & sparks inside phone OLED
    for (let i = 0; i < SIM.freeOrbs.length; i++) {
      const o = SIM.freeOrbs[i];
      if (o.idx < 284) continue;
      if (t >= o.siphonStart + o.siphonDur && !SIM.siphonedSeen.has(o.idx)) {
        SIM.siphonedSeen.add(o.idx);
        if (SIM.siphonedSeen.size % 3 === 0 || o.idx === 679 || o.idx === 284) {
          SIM.hearts.push({
            x: 615 + SIM.rng() * 270,
            y: 755 + (SIM.rng() - 0.5) * 56,
            vy: -(90 + SIM.rng() * 115),
            swayPh: SIM.rng() * 6.28,
            swayAmp: 12 + SIM.rng() * 16,
            sc: 0.72 + SIM.rng() * 0.55,
            life: 1.45,
            maxLife: 1.45,
          });
        }
        if (SIM.siphonedSeen.size % 2 === 0) {
          SIM.sparks.push({
            x: 590 + SIM.rng() * 34,
            y: 760 + (SIM.rng() - 0.5) * 24,
            vx: 70 + SIM.rng() * 150,
            vy: (SIM.rng() - 0.5) * 140,
            life: 0.28,
            maxLife: 0.28,
            col: COL.crimCap,
            r: 2.8,
          });
        }
      }
    }

    // Continuous subtle red hearts while doomscrolling even after 6h finishes
    if (t >= tr.t_phone_in + 0.65 && SIM.rng() < (t < tr.t_phone6_end ? 0.38 : 0.22)) {
      SIM.hearts.push({
        x: 630 + SIM.rng() * 265,
        y: 1120,
        vy: -(85 + SIM.rng() * 85),
        swayPh: SIM.rng() * 6.28,
        swayAmp: 10 + SIM.rng() * 12,
        sc: 0.65 + SIM.rng() * 0.45,
        life: 1.85,
        maxLife: 1.85,
      });
    }

    // Ambient golden embers rising gently off surviving Free Vault orbs
    if (t >= tr.t_free_reveal + 0.3 && SIM.rng() < 0.45) {
      const uPhone = t < tr.t_phone_in ? 0 : easeInOutCubic((t - tr.t_phone_in) / 0.65);
      const vr = vaultRect(uPhone);
      SIM.embers.push({
        x: vr.x + 26 + SIM.rng() * (vr.w - 52),
        y: vr.floorY - 40 - SIM.rng() * 240,
        vx: (SIM.rng() - 0.5) * 22,
        vy: -(38 + SIM.rng() * 55),
        life: 0.85,
        maxLife: 0.85,
        r: 1.8 + SIM.rng() * 2.4,
      });
    }

    // Spawn 45 crisp rotating 240 Hz crystal shards at exact 50% FREE LIFE shatter
    if (!SIM.shardsSpawned && t >= tr.t_half_shatter) {
      SIM.shardsSpawned = true;
      const yRing = 1008;
      for (let k = 0; k < 45; k++) {
        const sx = 98 + (k + 0.5) * (332 / 45);
        SIM.shards.push({
          x: sx,
          y: yRing + 2 + SIM.rng() * 8,
          vx: (sx < 264 ? -1 : 1) * (80 + SIM.rng() * 240) + (SIM.rng() - 0.5) * 140,
          vy: -80 + SIM.rng() * 360,
          ang: SIM.rng() * 6.28,
          vang: (SIM.rng() - 0.5) * 20,
          sz: 9 + SIM.rng() * 11,
          col: k % 2 === 0 ? COL.cyanCap : COL.cyan,
          life: 0.70 + SIM.rng() * 0.45,
          maxLife: 1.15,
        });
      }
    }

    // Integrate sparks
    for (let i = SIM.sparks.length - 1; i >= 0; i--) {
      const sp = SIM.sparks[i];
      sp.vy += 420 * dt;
      sp.x += sp.vx * dt;
      sp.y += sp.vy * dt;
      sp.life -= dt;
      if (sp.life <= 0) SIM.sparks.splice(i, 1);
    }
    // Integrate hearts
    for (let i = SIM.hearts.length - 1; i >= 0; i--) {
      const h = SIM.hearts[i];
      h.y += h.vy * dt;
      h.life -= dt;
      if (h.life <= 0 || h.y < 445) SIM.hearts.splice(i, 1);
    }
    // Integrate embers
    for (let i = SIM.embers.length - 1; i >= 0; i--) {
      const em = SIM.embers[i];
      em.x += em.vx * dt;
      em.y += em.vy * dt;
      em.life -= dt;
      if (em.life <= 0) SIM.embers.splice(i, 1);
    }
    // Integrate crystal shards
    for (let i = SIM.shards.length - 1; i >= 0; i--) {
      const sh = SIM.shards[i];
      sh.vy += 1500 * dt;
      sh.x += sh.vx * dt;
      sh.y += sh.vy * dt;
      sh.ang += sh.vang * dt;
      sh.life -= dt;
      if (sh.life <= 0 || sh.y > ARENA.b + 40) SIM.shards.splice(i, 1);
    }
  }

  window.stepToFrame = function (fi) {
    if (fi <= SIM.curFrame) return;
    const fps = SIM.cfg.fps;
    const subSteps = 2;
    const dtSub = 1 / (fps * subSteps);
    if (SIM.curFrame < 0) {
      // Pre-roll from -0.40s to 0.00s so Frame 0 already has active waterfall + Sleep pile!
      for (let tPre = -0.40; tPre < 0; tPre += dtSub) {
        stepDt(tPre, dtSub);
      }
      SIM.curFrame = 0;
      SIM.curTime = 0;
    }
    while (SIM.curFrame < fi) {
      for (let s = 0; s < subSteps; s++) {
        stepDt(SIM.curTime + s * dtSub, dtSub);
      }
      SIM.curFrame += 1;
      SIM.curTime = SIM.curFrame / fps;
    }
  };

  function computeMetricsAt(t) {
    const { tr, timings } = SIM;
    const sleepFrac = clamp((t - timings.s0) / (timings.s1 - timings.s0));
    const workFrac = clamp((t - timings.w0) / (timings.w1 - timings.w0));
    const choreFrac = clamp((t - timings.c0) / (timings.c1 - timings.c0));
    const freeLandedFrac = clamp((t - (timings.f0 + 0.22)) / (timings.f1 - timings.f0));

    const sleepCnt = Math.round(640 * sleepFrac);
    const workCnt = Math.round(288 * workFrac);
    const choreCnt = Math.round(312 * choreFrac);

    let stolenExact = 0;
    for (let i = 0; i < SIM.freeOrbs.length; i++) {
      const o = SIM.freeOrbs[i];
      if (o.idx >= 284 && t >= o.siphonStart + o.siphonDur) stolenExact += 1;
    }
    // Smooth fractional count for glassy OLED counter ticks
    let stolenSmooth = 0;
    for (let i = 0; i < SIM.freeOrbs.length; i++) {
      const o = SIM.freeOrbs[i];
      if (o.idx >= 284 && t > o.siphonStart) {
        stolenSmooth += clamp((t - o.siphonStart) / o.siphonDur);
      }
    }

    const totalDrainedBulb = Math.min(1920,
      sleepCnt + workCnt + choreCnt + Math.round(680 * clamp((t - timings.f0) / (timings.f1 - timings.f0)))
    );
    const remYrs = Math.max(11.8, 80.0 - (sleepCnt + workCnt + choreCnt + stolenSmooth) / 24.0);
    return {
      sleepFrac, workFrac, choreFrac, freeLandedFrac,
      sleepCnt, workCnt, choreCnt,
      totalDrainedBulb,
      stolenExact,
      stolenYrs: clamp(stolenSmooth / 24.0, 0, 16.5),
      remYrs,
    };
  }

  function activeSubtitle(t) {
    const subs = SIM.cfg.subtitles;
    for (let i = 0; i < subs.length; i++) {
      if (t >= subs[i].t0 && t <= subs[i].t1) return subs[i];
    }
    return subs[0];
  }

  function drawGlassVial(g, x, y, w, h, fillFrac, spOrb, colLo, colHi, colCap, label, subTxt, iconFn) {
    g.save();
    // Outer soft glow
    g.strokeStyle = colHi;
    g.globalAlpha = 0.26;
    g.lineWidth = 4;
    rrectPath(g, x, y, w, h, 16);
    g.stroke();
    g.globalAlpha = 1;

    // Dark tinted glass body
    fillStrokeRRect(g, x, y, w, h, 16, "rgba(10,16,34,0.88)", colHi, 2);

    // Clipped liquid + packed glowing orbs inside
    g.save();
    rrectPath(g, x + 4, y + 6, w - 8, h - 12, 12);
    g.clip();

    const innerH = h - 16;
    const fillH = innerH * clamp(fillFrac);
    if (fillH > 2) {
      const topY = y + h - 8 - fillH;
      const grad = g.createLinearGradient(0, topY, 0, y + h);
      grad.addColorStop(0, colHi);
      grad.addColorStop(1, colLo);
      g.globalAlpha = 0.42;
      g.fillStyle = grad;
      g.fillRect(x + 4, topY, w - 8, fillH + 4);
      g.globalAlpha = 0.85;
      g.strokeStyle = colCap;
      g.lineWidth = 2;
      g.beginPath();
      g.moveTo(x + 6, topY);
      g.lineTo(x + w - 6, topY);
      g.stroke();
    }
    g.globalAlpha = 1;
    // Draw glowing packed orbs inside liquid level
    const packArr = iconFn === "moon" ? SIM.sleepPack : (iconFn === "work" ? SIM.workPack : SIM.chorePack);
    const nShow = Math.floor(packArr.length * clamp(fillFrac));
    const spSz = 16;
    for (let i = 0; i < nShow; i++) {
      const p = packArr[i];
      const oy = (y + h - 14) - p.rowU * (innerH - 12);
      const ox = x + w / 2 + p.colU * (w * 0.39);
      g.drawImage(spOrb, ox - spSz / 2, oy - spSz / 2, spSz, spSz);
    }

    // Glass specular sheen left side
    const sheen = g.createLinearGradient(x + 6, 0, x + 28, 0);
    sheen.addColorStop(0, "rgba(255,255,255,0.22)");
    sheen.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = sheen;
    g.fillRect(x + 6, y + 8, 22, h - 16);
    g.restore();

    // Brass top & bottom collars
    fillStrokeRRect(g, x + 14, y - 5, w - 28, 10, 4, "#8a621c", "#ffd43c", 1.2);
    fillStrokeRRect(g, x + 10, y + h - 5, w - 20, 10, 4, "#6b4c16", "#ce8e12", 1.2);

    // Top frosted header badge inside vial
    fillStrokeRRect(g, x + 10, y + 10, w - 20, 56, 10, "rgba(8,12,26,0.82)", "rgba(255,255,255,0.12)", 1);
    if (iconFn === "moon") drawMoonIcon(g, x + 28, y + 28, 8, colCap);
    else if (iconFn === "work") drawBriefcaseIcon(g, x + 28, y + 28, 7.5, colCap);
    else drawSparkleIcon(g, x + 28, y + 28, 8.5, colCap);

    g.fillStyle = COL.soft;
    g.font = `700 16px ${FONT_SANS}`;
    g.textAlign = "left";
    g.textBaseline = "middle";
    g.fillText(label, x + 44, y + 28);

    g.fillStyle = colCap;
    g.font = `700 20px ${FONT_MONO}`;
    g.textAlign = "center";
    g.fillText(subTxt, x + w / 2, y + 51);
    g.restore();
  }

  function drawGlassTube(g, p0, p1, p2, p3, glowCol, activeFrac, boreW = 22) {
    g.save();
    g.lineCap = "round";
    g.beginPath();
    g.moveTo(p0[0], p0[1]);
    g.bezierCurveTo(p1[0], p1[1], p2[0], p2[1], p3[0], p3[1]);
    g.strokeStyle = "rgba(12, 18, 36, 0.86)";
    g.lineWidth = boreW + 4;
    g.stroke();

    g.strokeStyle = activeFrac > 0.02 ? glowCol : "rgba(74, 96, 138, 0.35)";
    g.globalAlpha = activeFrac > 0.02 ? 0.42 : 0.25;
    g.lineWidth = boreW;
    g.stroke();

    g.strokeStyle = activeFrac > 0.02 ? glowCol : "rgba(120, 145, 195, 0.45)";
    g.globalAlpha = 0.72;
    g.lineWidth = 2;
    g.stroke();
    g.restore();
  }

  function drawGlassTubeSheen(g, p0, p1, p2, p3) {
    g.save();
    g.lineCap = "round";
    g.beginPath();
    g.moveTo(p0[0], p0[1] - 4);
    g.bezierCurveTo(p1[0], p1[1] - 4, p2[0], p2[1] - 4, p3[0], p3[1] - 4);
    g.strokeStyle = "rgba(255, 255, 255, 0.36)";
    g.lineWidth = 3.5;
    g.stroke();
    g.restore();
  }

  function drawSmartphone3D(g, t, x, y, w, h, m) {
    const { tr } = SIM;
    const isHeavy = t >= tr.t_heavy_start;
    const stolenOrbs = m.stolenExact;
    const stolenYrs = m.stolenYrs;
    const pctFree = clamp((stolenYrs / 28.33) * 100, 0, 58);

    g.save();
    // Soft crimson outer aura
    const aura = g.createRadialGradient(x + w / 2, y + h / 2, 40, x + w / 2, y + h / 2, 340);
    aura.addColorStop(0, "rgba(252,56,90,0.30)");
    aura.addColorStop(0.65, "rgba(176,20,48,0.10)");
    aura.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = aura;
    g.fillRect(x - 160, y - 160, w + 320, h + 320);

    // Side metallic buttons
    g.fillStyle = "#5b6a8e";
    fillStrokeRRect(g, x + w - 1, y + 175, 5, 68, 2, "#6d7ea8", "#b4c3e8", 1);
    fillStrokeRRect(g, x - 4, y + 145, 4, 48, 2, "#6d7ea8", null, 0);
    fillStrokeRRect(g, x - 4, y + 205, 4, 48, 2, "#6d7ea8", null, 0);

    // Outer Titanium 3D Bezel
    const rimGrad = g.createLinearGradient(x, y, x + w, y + h);
    rimGrad.addColorStop(0, "#3b4768");
    rimGrad.addColorStop(0.4, "#1a2033");
    rimGrad.addColorStop(1, "#4e283b");
    fillStrokeRRect(g, x - 4, y - 4, w + 8, h + 8, 42, rimGrad, COL.crimHi, 2.5);
    fillStrokeRRect(g, x, y, w, h, 38, "#0c101d", "#7486b0", 1.5);

    // Clipped OLED Screen
    const sx = x + 16, sy = y + 18, sw = w - 32, sh = h - 38;
    g.save();
    rrectPath(g, sx, sy, sw, sh, 26);
    g.clip();
    g.fillStyle = "#0b0d1a";
    g.fillRect(sx, sy, sw, sh);

    // 1. Live Continuously Scrolling Reels/Short-Form Feed Cards!
    const cardH = 236, gap = 14, pitch = cardH + gap;
    const totalFeedH = SIM.reelCards.length * pitch;
    const baseOff = SIM.feedScroll % totalFeedH;

    for (let rep = -1; rep <= 1; rep++) {
      for (let ci = 0; ci < SIM.reelCards.length; ci++) {
        const card = SIM.reelCards[ci];
        const cyTop = sy + 44 + ci * pitch - baseOff + rep * totalFeedH;
        if (cyTop > sy + sh || cyTop + cardH < sy) continue;

        const cGrad = g.createLinearGradient(sx + 10, cyTop, sx + sw - 10, cyTop + cardH);
        cGrad.addColorStop(0, card.g0);
        cGrad.addColorStop(1, card.g1);
        fillStrokeRRect(g, sx + 10, cyTop, sw - 20, cardH, 16, cGrad, "rgba(255,255,255,0.14)", 1);

        // Decorative glowing play aura inside card thumbnail
        g.save();
        g.globalAlpha = 0.25;
        g.fillStyle = card.accent;
        g.beginPath();
        g.arc(sx + sw * 0.44, cyTop + cardH * 0.46, 38, 0, Math.PI * 2);
        g.fill();
        g.globalAlpha = 0.65;
        g.fillStyle = "#ffffff";
        g.beginPath();
        g.moveTo(sx + sw * 0.44 - 8, cyTop + cardH * 0.46 - 12);
        g.lineTo(sx + sw * 0.44 + 14, cyTop + cardH * 0.46);
        g.lineTo(sx + sw * 0.44 - 8, cyTop + cardH * 0.46 + 12);
        g.closePath();
        g.fill();
        g.restore();

        // Bottom caption skeleton bars + handle
        g.fillStyle = "rgba(255,255,255,0.78)";
        g.font = `700 13px ${FONT_MONO}`;
        g.textAlign = "left";
        g.textBaseline = "middle";
        g.fillText(card.tag, sx + 22, cyTop + cardH - 42);
        fillStrokeRRect(g, sx + 22, cyTop + cardH - 26, (sw - 96) * card.w, 8, 4, "rgba(255,255,255,0.36)", null, 0);
        fillStrokeRRect(g, sx + 22, cyTop + cardH - 12, sw - 44, 3, 1.5, "rgba(255,255,255,0.65)", null, 0);

        // Right-rail mini heart + comment circles inside card
        const rx = sx + sw - 34;
        g.drawImage(SP.heart, rx - 11, cyTop + cardH - 96, 22, 22);
        g.fillStyle = "rgba(255,255,255,0.55)";
        g.beginPath(); g.arc(rx, cyTop + cardH - 54, 7, 0, Math.PI * 2); g.fill();
        g.beginPath(); g.moveTo(rx - 7, cyTop + cardH - 34); g.lineTo(rx + 8, cyTop + cardH - 34); g.lineTo(rx + 2, cyTop + cardH - 40); g.strokeStyle = "rgba(255,255,255,0.55)"; g.lineWidth = 2; g.stroke();
      }
    }

    // 2. Rising Crimson Screen Fill (scales with stolen orbs!)
    const fillFrac = clamp(stolenYrs / 16.5);
    if (fillFrac > 0.005) {
      const fH = sh * fillFrac;
      const fTop = sy + sh - fH;
      const crGrad = g.createLinearGradient(0, fTop, 0, sy + sh);
      crGrad.addColorStop(0, "rgba(180, 22, 54, 0.56)");
      crGrad.addColorStop(1, "rgba(74, 8, 24, 0.86)");
      g.fillStyle = crGrad;
      g.fillRect(sx, fTop, sw, fH);
      g.strokeStyle = COL.crimHi;
      g.lineWidth = 2.5;
      g.beginPath();
      g.moveTo(sx, fTop);
      g.lineTo(sx + sw, fTop);
      g.stroke();
    }

    // 3. Rising Glowing Hearts + Crimson Capture Sparks inside screen!
    for (let i = 0; i < SIM.hearts.length; i++) {
      const hObj = SIM.hearts[i];
      const u = clamp(hObj.life / hObj.maxLife);
      const hx = hObj.x + Math.sin(t * 4.5 + hObj.swayPh) * hObj.swayAmp;
      const sz = 26 * hObj.sc;
      g.save();
      g.globalAlpha = clamp(u * 1.4);
      g.drawImage(SP.heart, hx - sz / 2, hObj.y - sz / 2, sz, sz);
      g.restore();
    }

    // 4. Frosted Dark-Obsidian Central HUD Card (crisp legibility over scrolling feed!)
    const cx = x + w / 2;
    fillStrokeRRect(g, sx + 18, y + 230, sw - 36, 266, 22, "rgba(8, 10, 22, 0.86)", COL.crimHi, 2);

    fillStrokeRRect(g, cx - 72, y + 248, 144, 34, 10, isHeavy ? "rgba(120,18,44,0.9)" : "rgba(42,16,32,0.9)", COL.crimHi, 1.5);
    g.fillStyle = COL.white;
    g.font = `700 20px ${FONT_MONO}`;
    g.textAlign = "center";
    g.textBaseline = "middle";
    g.fillText(isHeavy ? "6H / DAY" : "4H / DAY", cx, y + 266);

    g.fillStyle = COL.crimCap;
    g.font = `700 62px ${FONT_MONO}`;
    g.fillText(`-${stolenYrs.toFixed(1)}`, cx, y + 340);

    g.fillStyle = COL.crimHi;
    g.font = `700 21px ${FONT_SANS}`;
    g.fillText("YEARS STOLEN", cx, y + 392);

    fillStrokeRRect(g, sx + 38, y + 424, sw - 76, 46, 12, "rgba(56,12,28,0.92)", COL.crimHi, 1.5);
    g.fillStyle = COL.white;
    g.font = `700 21px ${FONT_SANS}`;
    g.fillText(`${Math.round(pctFree)}% OF FREE LIFE`, cx, y + 448);

    // Dynamic Island notch
    fillStrokeRRect(g, cx - 44, sy + 10, 88, 22, 11, "#05070e", "rgba(255,255,255,0.08)", 1);
    g.beginPath(); g.arc(cx + 24, sy + 21, 5, 0, Math.PI * 2); g.fillStyle = "#17203a"; g.fill();

    // OLED inner glass reflection diagonal sheen
    const olSheen = g.createLinearGradient(sx, sy, sx + sw * 0.7, sy + sh * 0.45);
    olSheen.addColorStop(0, "rgba(255,255,255,0.10)");
    olSheen.addColorStop(0.5, "rgba(255,255,255,0.02)");
    olSheen.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = olSheen;
    g.fillRect(sx, sy, sw, sh);
    g.restore();

    // Pulsing Crimson "!" Notification Badge top-right
    const pulse = 0.5 + 0.5 * Math.sin(t * 9.0);
    const pr = 16 + 3.5 * pulse;
    g.save();
    g.beginPath(); g.arc(x + w - 16, y + 16, pr, 0, Math.PI * 2);
    g.fillStyle = COL.crimHi; g.fill();
    g.strokeStyle = COL.white; g.lineWidth = 2.5; g.stroke();
    g.fillStyle = COL.white;
    g.font = `700 22px ${FONT_SANS}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("!", x + w - 16, y + 17);
    g.restore();

    g.restore();
  }

  function drawSubtitlePill(g, t, sub) {
    const bx = 64, by = 1558, bw = 890, bh = 116;
    fillStrokeRRect(g, bx, by, bw, bh, 18, "#0e1528", "#384e7c", 2);

    const goldKw = new Set(["eighty-year","eighty","twenty-eight","free","twelve","screen","time"]);
    const redKw = new Set(["vanishes","steals","phone","eleven","sixteen","half","shatters","gone","worse"]);
    const cyanKw = new Set(["sleep","work","school","chores","send","someone"]);

    const words = sub.words || [];
    const tokens = (sub.text || "").split(/\s+/).filter(Boolean);
    let fSz = 30;
    const maxLineW = bw - 60;

    function layout(size) {
      g.font = `700 ${size}px ${FONT_SANS}`;
      const spW = g.measureText(" ").width;
      const lines = [[]];
      let curW = 0;
      for (let i = 0; i < tokens.length; i++) {
        const tok = tokens[i];
        const tw = g.measureText(tok).width;
        const addW = lines[lines.length - 1].length === 0 ? tw : spW + tw;
        if (lines[lines.length - 1].length > 0 && curW + addW > maxLineW && lines.length < 2) {
          lines.push([{ idx: i, tok, tw }]);
          curW = tw;
        } else {
          lines[lines.length - 1].push({ idx: i, tok, tw });
          curW += addW;
        }
      }
      const widths = lines.map(ln => ln.reduce((s, o, j) => s + o.tw + (j > 0 ? spW : 0), 0));
      return { lines, widths, spW };
    }

    let lay = layout(fSz);
    while (lay.widths.some(w => w > maxLineW) && fSz > 21) {
      fSz -= 1;
      lay = layout(fSz);
    }

    g.font = `700 ${fSz}px ${FONT_SANS}`;
    g.textAlign = "left";
    g.textBaseline = "middle";
    const lineH = fSz + 12;
    const yStart = by + bh / 2 - ((lay.lines.length - 1) * lineH) / 2;

    for (let li = 0; li < lay.lines.length; li++) {
      const ln = lay.lines[li];
      let cx = bx + (bw - lay.widths[li]) / 2;
      const cy = yStart + li * lineH;
      for (let k = 0; k < ln.length; k++) {
        const item = ln[k];
        const clean = item.tok.toLowerCase().replace(/[.,:—?!'-]/g, "");
        let col = COL.white;
        if (redKw.has(clean)) col = COL.crimHi;
        else if (cyanKw.has(clean)) col = COL.cyan;
        else if (goldKw.has(clean)) col = COL.goldHi;

        g.fillStyle = col;
        g.fillText(item.tok, cx, cy);

        if (item.idx < words.length) {
          const wt = words[item.idx];
          if (t >= wt.t0 && t <= wt.t1 + 0.05) {
            g.strokeStyle = col === COL.white ? COL.goldHi : col;
            g.lineWidth = 3.2;
            g.beginPath();
            g.moveTo(cx, cy + fSz * 0.56);
            g.lineTo(cx + item.tw, cy + fSz * 0.56);
            g.stroke();
          }
        }
        cx += item.tw + lay.spW;
      }
    }
  }

  function renderScene(t) {
    const { tr, timings } = SIM;
    const m = computeMetricsAt(t);
    const uPhone = t < tr.t_phone_in ? 0 : easeInOutCubic((t - tr.t_phone_in) / 0.65);

    // Impact shake at 50% FREE LIFE glass shatter
    let shx = 0, shy = 0;
    const ageSh = t - tr.t_half_shatter;
    if (ageSh >= 0 && ageSh < 0.34) {
      const amp = 8 * Math.pow(1 - ageSh / 0.34, 1.5);
      shx = Math.sin(t * 78) * amp;
      shy = Math.cos(t * 62) * amp;
    }

    // 1. Deep Obsidian Studio Backdrop
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, COL.bgTop);
    bg.addColorStop(1, COL.bgBot);
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    // Ambient stardust bokeh
    for (let i = 0; i < SIM.bokeh.length; i++) {
      const b = SIM.bokeh[i];
      const by = ((b.y - t * b.sp) % H + H) % H;
      const a = b.a * (0.65 + 0.35 * Math.sin(t * 2 + b.ph));
      ctx.fillStyle = `rgba(180,206,255,${a.toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(b.x, by, b.r, 0, Math.PI * 2);
      ctx.fill();
    }

    // Top & Bottom Accent Strips
    ctx.fillStyle = COL.goldHi; ctx.fillRect(0, 0, W / 2, 8); ctx.fillRect(0, H - 8, W / 2, 8);
    ctx.fillStyle = COL.crimHi; ctx.fillRect(W / 2, 0, W / 2, 8); ctx.fillRect(W / 2, H - 8, W / 2, 8);

    // 2. Top Kicker, PART 1 Badge & Main Headline (fixed screen-space chrome)
    ctx.fillStyle = COL.goldHi;
    ctx.font = `700 18px ${FONT_MONO}`;
    ctx.textAlign = "left"; ctx.textBaseline = "middle";
    ctx.fillText("80-YEAR LIFE BUDGET  |  1,920 GLOWING ORBS", 48, 34);

    fillStrokeRRect(ctx, 862, 20, 108, 28, 8, "#0e182e", COL.cyan, 2);
    ctx.fillStyle = COL.cyan;
    ctx.font = `700 16px ${FONT_SANS}`;
    ctx.textAlign = "center";
    ctx.fillText("PART 1", 916, 34);

    const hTxt = "HOW MUCH LIFE DOES YOUR PHONE STEAL?";
    const hSz = fitTextSize(ctx, hTxt, FONT_SANS, 920, 40, 26);
    ctx.fillStyle = COL.white;
    ctx.font = `700 ${hSz}px ${FONT_SANS}`;
    ctx.fillText(hTxt, 509, 80);

    // 3. Dual KPI Pills + Milestone Banner
    let drainTxt, drainCol, mileTxt, mileCol;
    if (t < tr.t_work_start) {
      drainTxt = "SLEEP: -26.7 YRS"; drainCol = COL.sleepCap;
      mileTxt = "1/3 OF YOUR LIFE VANISHES IN SLEEP"; mileCol = COL.sleepCap;
    } else if (t < tr.t_chores_start) {
      drainTxt = "WORK & SCHOOL: -12.0 YRS"; drainCol = COL.workCap;
      mileTxt = "WORK & SCHOOL WIPE OUT 12 MORE YEARS"; mileCol = COL.workCap;
    } else if (t < tr.t_free_reveal) {
      drainTxt = "CHORES & MEALS: -13.0 YRS"; drainCol = COL.choreCap;
      mileTxt = "CHORES & ERRANDS TAKE 13 MORE YEARS"; mileCol = COL.choreCap;
    } else if (t < tr.t_phone4_start) {
      drainTxt = "TRUE FREE TIME: 28.3 YRS"; drainCol = COL.goldHi;
      mileTxt = "ONLY 28.3 YEARS OUT OF 80 ARE TRULY FREE"; mileCol = COL.goldHi;
    } else if (t < tr.t_heavy_start) {
      const y4 = Math.min(11.0, m.stolenYrs);
      drainTxt = `4H/DAY PHONE: -${y4.toFixed(1)} YRS`; drainCol = COL.crimHi;
      mileTxt = "4 HRS/DAY ON PHONE STEALS 11.0 FREE YEARS"; mileCol = COL.crimHi;
    } else if (t < tr.t_phone6_end) {
      drainTxt = `6H/DAY PHONE: -${m.stolenYrs.toFixed(1)} YRS`; drainCol = COL.crimHi;
      mileTxt = "6 HRS/DAY SHATTERS HALF YOUR FREE LIFE"; mileCol = COL.crimHi;
    } else if (t < tr.t_finale) {
      drainTxt = "6H/DAY PHONE: -16.5 YRS"; drainCol = COL.crimHi;
      mileTxt = "UNDER 12 FREE YEARS LEFT OUT OF 80"; mileCol = COL.goldHi;
    } else {
      drainTxt = "6H/DAY PHONE: -16.5 YRS"; drainCol = COL.crimHi;
      mileTxt = "ONLY 11.8 FREE YEARS LEFT — OUT OF 80"; mileCol = t < tr.t_send ? COL.goldHi : COL.cyan;
    }

    const remCol = t >= tr.t_phone4_start + 0.35 ? COL.crimHi : (t >= tr.t_free_reveal ? COL.goldHi : COL.white);
    const remLbl = t >= tr.t_free_reveal ? "FREE LIFE LEFT" : "REMAINING LIFE";

    fillStrokeRRect(ctx, 46, 118, 452, 76, 14, "#0d1426", remCol, 2);
    ctx.fillStyle = COL.soft; ctx.font = `700 14px ${FONT_MONO}`; ctx.textAlign = "left";
    ctx.fillText(remLbl, 64, 134);
    ctx.fillStyle = remCol; ctx.font = `700 36px ${FONT_MONO}`; ctx.textAlign = "center";
    ctx.fillText(`${m.remYrs.toFixed(1)} YRS`, 272, 168);

    fillStrokeRRect(ctx, 512, 118, 460, 76, 14, "#0d1426", drainCol, 2);
    ctx.fillStyle = COL.soft; ctx.font = `700 14px ${FONT_MONO}`; ctx.textAlign = "left";
    ctx.fillText("ACTIVE DRAIN", 530, 134);
    const dSz = fitTextSize(ctx, drainTxt, FONT_SANS, 424, 27, 17);
    ctx.fillStyle = drainCol; ctx.font = `700 ${dSz}px ${FONT_SANS}`; ctx.textAlign = "center";
    ctx.fillText(drainTxt, 742, 168);

    fillStrokeRRect(ctx, 46, 206, 926, 50, 12, "#0f172c", mileCol, 2);
    const mSz = fitTextSize(ctx, mileTxt, FONT_SANS, 886, 22, 15);
    ctx.fillStyle = mileCol; ctx.font = `700 ${mSz}px ${FONT_SANS}`;
    ctx.fillText(mileTxt, 509, 232);

    // 4. Clipped Cinema Arena (44..974, 274..1536)
    ctx.save();
    rrectPath(ctx, ARENA.l, ARENA.t, ARENA.w, ARENA.h, 22);
    ctx.fillStyle = "#070b18";
    ctx.fill();
    ctx.clip();

    // Dynamic ambient volumetric lighting inside arena
    const vrCur = vaultRect(uPhone);
    const goldDim = clamp(1 - m.stolenYrs / 26);
    const gGlow = ctx.createRadialGradient(vrCur.cx, (vrCur.top + vrCur.bot) * 0.55, 20, vrCur.cx, (vrCur.top + vrCur.bot) * 0.55, 480);
    gGlow.addColorStop(0, `rgba(255,196,42,${(0.20 * goldDim).toFixed(3)})`);
    gGlow.addColorStop(1, "rgba(0,0,0,0)");
    ctx.fillStyle = gGlow;
    ctx.fillRect(ARENA.l, ARENA.t, ARENA.w, ARENA.h);

    if (uPhone > 0.01) {
      const cGlow = ctx.createRadialGradient(760, 805, 30, 760, 805, 450);
      cGlow.addColorStop(0, `rgba(252,56,90,${(0.24 * uPhone).toFixed(3)})`);
      cGlow.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = cGlow;
      ctx.fillRect(ARENA.l, ARENA.t, ARENA.w, ARENA.h);
    }

    // Smooth damped Finale Camera Push-In (1.00 -> 1.075 around pivot 516, 895)
    const camZoom = t >= tr.t_yours_badge ? 1 + 0.075 * easeInOutCubic((t - tr.t_yours_badge) / 2.2) : 1.0;

    ctx.save();
    ctx.translate(516 + shx, 895 + shy);
    ctx.scale(camZoom, camZoom);
    ctx.translate(-516, -895);

    // --- ACT 1: Upper 80-Year Glass Hourglass + Pneumatic Pipes (fades smoothly during uPhone 0->1) ---
    const act1Alpha = clamp(1 - uPhone * 1.45);
    if (act1Alpha > 0.01) {
      ctx.save();
      ctx.globalAlpha = act1Alpha;
      const ty = -uPhone * 70;
      ctx.translate(0, ty);

      // Glass Distribution Pipes below neck (509, 594)
      const pSleep = [[504, 594], [380, 610], [210, 610], [179, 665]];
      const pWork  = [[514, 594], [640, 608], [805, 610], [839, 665]];
      const pChore = [[514, 594], [615, 735], [668, 915], [744, 945]];

      const actS = (t >= timings.s0 && t <= timings.s1 + 0.28) ? 1 : 0;
      const actW = (t >= timings.w0 && t <= timings.w1 + 0.28) ? 1 : 0;
      const actC = (t >= timings.c0 && t <= timings.c1 + 0.28) ? 1 : 0;
      const actF = (t >= timings.f0 && t <= timings.f1 + 0.30) ? 1 : 0;

      drawGlassTube(ctx, pSleep[0], pSleep[1], pSleep[2], pSleep[3], COL.sleepHi, actS);
      drawGlassTube(ctx, pWork[0], pWork[1], pWork[2], pWork[3], COL.workHi, actW);
      drawGlassTube(ctx, pChore[0], pChore[1], pChore[2], pChore[3], COL.choreHi, actC);

      // Center vertical chute down into Free Vault
      ctx.save();
      ctx.fillStyle = actF ? "rgba(255,212,60,0.22)" : "rgba(40,56,94,0.25)";
      ctx.fillRect(496, 592, 26, 108);
      ctx.strokeStyle = "rgba(220,240,255,0.28)";
      ctx.lineWidth = 2;
      ctx.strokeRect(496, 592, 26, 108);
      ctx.restore();

      // Racing pipe orbs along Sleep / Work / Chores Bezier tubes!
      for (let i = 0; i < SIM.pipeOrbs.length; i++) {
        const po = SIM.pipeOrbs[i];
        if (t < po.t0 || t > po.t0 + po.dur) continue;
        const u = clamp((t - po.t0) / po.dur);
        const pts = po.kind === 0 ? pSleep : (po.kind === 1 ? pWork : pChore);
        const [px, py] = evalCubicBezier(pts[0], pts[1], pts[2], pts[3], u);
        const sp = po.kind === 0 ? SP.sleep : (po.kind === 1 ? SP.work : SP.chore);
        ctx.drawImage(sp, px + po.spread - 10, py + po.spread * 0.5 - 10, 20, 20);
      }

      // Upper 80-Year Glass Hourglass Bulb
      ctx.save();
      traceUpperBulb(ctx);
      ctx.fillStyle = "rgba(10, 15, 32, 0.88)";
      ctx.fill();
      ctx.clip();

      const remFrac = clamp((1920 - m.totalDrainedBulb) / 1920);
      if (remFrac > 0.004) {
        const ySandBase = lerp(584, 326, Math.pow(remFrac, 0.65));
        const funnelDip = 28 * Math.sin(Math.PI * clamp(1 - remFrac));

        // Luminous volumetric golden body clipped under V-funnel surface!
        ctx.save();
        ctx.beginPath();
        ctx.moveTo(360, ySandBase);
        ctx.lineTo(509, Math.min(584, ySandBase + funnelDip));
        ctx.lineTo(658, ySandBase);
        ctx.lineTo(658, 590);
        ctx.lineTo(360, 590);
        ctx.closePath();
        ctx.clip();

        const bGrad = ctx.createLinearGradient(0, ySandBase, 0, 584);
        bGrad.addColorStop(0, "rgba(255,216,74,0.86)");
        bGrad.addColorStop(1, "rgba(196,126,12,0.94)");
        ctx.fillStyle = bGrad;
        ctx.fillRect(360, ySandBase, 300, 590 - ySandBase);

        // Layer packed shimmering gold orbs inside sand body
        for (let i = 0; i < SIM.bulbOrbs.length; i++) {
          const bo = SIM.bulbOrbs[i];
          const surfAtX = ySandBase + funnelDip * (1 - Math.abs(bo.rx));
          if (bo.y >= surfAtX - 4) {
            ctx.drawImage(bo.hot ? SP.goldHot : SP.gold, bo.x - 11.5, bo.y - 11.5, 23, 23);
          }
        }
        ctx.restore();

        // Rim shimmer along carved V-funnel
        ctx.strokeStyle = COL.goldCap;
        ctx.lineWidth = 2.5;
        ctx.beginPath();
        ctx.moveTo(365, ySandBase);
        ctx.lineTo(509, Math.min(584, ySandBase + funnelDip));
        ctx.lineTo(653, ySandBase);
        ctx.stroke();
      }

      // Frosted inner glass reflection streak on left of upper bulb
      ctx.strokeStyle = "rgba(255,255,255,0.28)";
      ctx.lineWidth = 7;
      ctx.beginPath();
      ctx.moveTo(395, 322);
      ctx.quadraticCurveTo(405, 455, 488, 572);
      ctx.stroke();

      // Etched 80-Year Reservoir HUD badge near top of upper bulb
      const resYrs = Math.max(0, (1920 - m.totalDrainedBulb) / 24);
      fillStrokeRRect(ctx, 417, 322, 184, 52, 10, "rgba(8,12,24,0.78)", "rgba(255,212,60,0.45)", 1.5);
      ctx.fillStyle = COL.goldCap;
      ctx.font = `700 22px ${FONT_MONO}`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(`${resYrs.toFixed(1)} YRS`, 509, 341);
      ctx.fillStyle = COL.soft;
      ctx.font = `700 11px ${FONT_MONO}`;
      ctx.fillText("80-YR RESERVOIR", 509, 362);

      ctx.restore();

      // Outer luminous rim around upper bulb + brass caps
      traceUpperBulb(ctx);
      ctx.strokeStyle = "rgba(180,210,255,0.55)";
      ctx.lineWidth = 3;
      ctx.stroke();

      const capGrad = ctx.createLinearGradient(362, 0, 656, 0);
      capGrad.addColorStop(0, "#704d14");
      capGrad.addColorStop(0.5, "#ffd452");
      capGrad.addColorStop(1, "#704d14");
      fillStrokeRRect(ctx, 362, 290, 294, 20, 6, capGrad, COL.goldCap, 1.5);
      fillStrokeRRect(ctx, 487, 576, 44, 18, 5, capGrad, COL.goldCap, 1.2);

      ctx.restore();
    }

    // --- ACT 1 Mandatory Side Vials -> Smoothly morph up to Act 2 Compact 3-Capsule Shelf ---
    const sxSleep = lerp(84, 84, uPhone),  sySleep = lerp(665, 292, uPhone),  swSleep = lerp(190, 270, uPhone), shSleep = lerp(300, 56, uPhone);
    const sxWork  = lerp(744, 374, uPhone), syWork  = lerp(665, 292, uPhone),  swWork  = lerp(190, 270, uPhone), shWork  = lerp(180, 56, uPhone);
    const sxChore = lerp(744, 664, uPhone), syChore = lerp(875, 292, uPhone),  swChore = lerp(190, 270, uPhone), shChore = lerp(190, 56, uPhone);

    if (uPhone < 0.72) {
      ctx.save();
      ctx.globalAlpha = clamp(1 - uPhone / 0.72);
      drawGlassVial(ctx, sxSleep, sySleep, swSleep, shSleep, m.sleepFrac, SP.sleep, COL.sleepLo, COL.sleepHi, COL.sleepCap, "SLEEP", `-${(26.7 * m.sleepFrac).toFixed(1)}Y`, "moon");
      drawGlassVial(ctx, sxWork,  syWork,  swWork,  shWork,  m.workFrac,  SP.work,  COL.workLo,  COL.workHi,  COL.workCap,  "WORK",  `-${(12.0 * m.workFrac).toFixed(1)}Y`, "work");
      drawGlassVial(ctx, sxChore, syChore, swChore, shChore, m.choreFrac, SP.chore, COL.choreLo, COL.choreHi, COL.choreCap, "CHORES",`-${(13.0 * m.choreFrac).toFixed(1)}Y`, "chore");
      ctx.restore();
    }

    // --- ACT 2+ Free Vault Glass Chamber (glides left from 349..669 to 94..434) ---
    const vr = vrCur;
    const maxStackH = lerp(520, 720, uPhone);
    const fullFreeY = vr.floorY - maxStackH;
    const halfRingY = vr.floorY - maxStackH * 0.50; // 1368 - 360 = 1008 exact!
    const remFraction = clamp((680 - m.stolenExact) / 680);

    // Draw Free Vault Glass Chamber
    ctx.save();
    fillStrokeRRect(ctx, vr.x, vr.top, vr.w, vr.h, 22, "rgba(8, 13, 28, 0.88)", "rgba(130, 160, 214, 0.55)", 2.5);

    ctx.save();
    rrectPath(ctx, vr.x + 6, vr.top + 8, vr.w - 12, vr.h - 20, 16);
    ctx.clip();

    // Etched glass scale ticks (25Y, 20Y, 10Y, 5Y — skip 15Y so 50% FREE LIFE pill stays clean)
    if (uPhone > 0.25) {
      ctx.save();
      ctx.globalAlpha = clamp((uPhone - 0.25) / 0.5) * 0.65;
      for (let yr = 5; yr <= 25; yr += 5) {
        if (yr === 15) continue;
        const ty = vr.floorY - (yr / 28.33) * maxStackH;
        ctx.strokeStyle = "rgba(130, 165, 225, 0.45)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(vr.x + 12, ty);
        ctx.lineTo(vr.x + 28, ty);
        ctx.stroke();
        ctx.fillStyle = COL.dim;
        ctx.font = `700 13px ${FONT_MONO}`;
        ctx.textAlign = "left"; ctx.textBaseline = "middle";
        ctx.fillText(`${yr}Y`, vr.x + 32, ty);
      }
      ctx.restore();
    }

    // Volumetric glowing 24K gold sand bed under settled orbs
    const settledTopFrac = m.freeLandedFrac * remFraction;
    if (settledTopFrac > 0.005) {
      const topPileY = vr.floorY - settledTopFrac * maxStackH;
      const dipDepth = (t >= tr.t_phone4_start && m.stolenExact < 396) ? 24 * clamp((t - tr.t_phone4_start) / 1.2) : 0;
      const bedGrad = ctx.createLinearGradient(0, topPileY, 0, vr.floorY);
      bedGrad.addColorStop(0.0, "rgba(255, 214, 62, 0.72)");
      bedGrad.addColorStop(0.45, "rgba(210, 134, 14, 0.86)");
      bedGrad.addColorStop(1.0, "rgba(128, 74, 8, 0.94)");
      ctx.fillStyle = bedGrad;
      ctx.beginPath();
      ctx.moveTo(vr.x + 8, topPileY + dipDepth * 0.3);
      ctx.quadraticCurveTo(vr.cx, topPileY - 10 + dipDepth, vr.x + vr.w - 8, topPileY);
      ctx.lineTo(vr.x + vr.w - 8, vr.floorY);
      ctx.lineTo(vr.x + 8, vr.floorY);
      ctx.closePath();
      ctx.fill();
    }

    // Individual settled + pouring + lifting orbs inside Vault!
    const orbSprSz = lerp(22, 26, uPhone);
    for (let i = 0; i < SIM.freeOrbs.length; i++) {
      const o = SIM.freeOrbs[i];
      if (t < o.detFree) continue;
      if (o.idx >= 284 && t >= o.siphonStart) continue; // currently in siphon or captured!

      const settleX = vr.cx + o.colU * (vr.w * 0.43);
      const settleY = vr.floorY - 10 - o.hFrac * (maxStackH - 16);

      if (t < o.landFree) {
        // Pouring straight down center waterfall from upper neck!
        const u = clamp((t - o.detFree) / (o.landFree - o.detFree));
        const yTopStart = 594;
        const px = lerp(509 + o.colU * 11, settleX, u * u);
        const py = lerp(yTopStart, settleY, u * u);
        ctx.drawImage(o.hot ? SP.goldHot : SP.gold, px - 10.5, py - 10.5, 21, 21);
      } else {
        ctx.drawImage(o.hot ? SP.goldHot : SP.gold, settleX - orbSprSz / 2, settleY - orbSprSz / 2, orbSprSz, orbSprSz);
      }
    }

    // Golden ambient embers inside Free Vault
    for (let i = 0; i < SIM.embers.length; i++) {
      const em = SIM.embers[i];
      const ea = clamp(em.life / em.maxLife);
      ctx.fillStyle = `rgba(255,244,178,${(ea * 0.85).toFixed(3)})`;
      ctx.beginPath(); ctx.arc(em.x, em.y, em.r, 0, Math.PI * 2); ctx.fill();
    }

    // Left vertical glass sheen reflection inside Free Vault
    const vSheen = ctx.createLinearGradient(vr.x + 8, 0, vr.x + 42, 0);
    vSheen.addColorStop(0, "rgba(255,255,255,0.22)");
    vSheen.addColorStop(1, "rgba(255,255,255,0)");
    ctx.fillStyle = vSheen;
    ctx.fillRect(vr.x + 8, vr.top + 8, 34, vr.h - 20);

    ctx.restore(); // end vault inner clip

    // Brass pedestal base of Free Vault
    const pedGrad = ctx.createLinearGradient(vr.x - 10, 0, vr.x + vr.w + 10, 0);
    pedGrad.addColorStop(0, "#664512");
    pedGrad.addColorStop(0.5, "#ffd452");
    pedGrad.addColorStop(1, "#664512");
    fillStrokeRRect(ctx, vr.x - 8, vr.bot - 14, vr.w + 16, 20, 8, pedGrad, COL.goldCap, 1.5);
    fillStrokeRRect(ctx, vr.x + 28, vr.top - 7, vr.w - 56, 12, 5, pedGrad, COL.goldCap, 1.2);

    // 50% FREE LIFE Etched Cyan Gate Ring + 23px Bold Pill cleanly in Act 2+
    if (t >= tr.t_phone_in + 0.45) {
      const gateY = halfRingY;
      const shattered = t >= tr.t_half_shatter;
      ctx.save();
      if (!shattered) {
        ctx.strokeStyle = COL.cyan;
        ctx.lineWidth = 3.2;
        ctx.beginPath();
        ctx.moveTo(vr.x + 4, gateY);
        ctx.lineTo(vr.x + vr.w - 4, gateY);
        ctx.stroke();
        // Sweeping cyan pulse glint
        const gxPulse = vr.x + 24 + ((t * 280) % (vr.w - 48));
        ctx.strokeStyle = COL.cyanCap;
        ctx.lineWidth = 5;
        ctx.beginPath();
        ctx.moveTo(gxPulse - 22, gateY);
        ctx.lineTo(gxPulse + 22, gateY);
        ctx.stroke();
      } else {
        ctx.strokeStyle = COL.cyanLo;
        ctx.lineWidth = 2;
        ctx.setLineDash([10, 8]);
        ctx.beginPath();
        ctx.moveTo(vr.x + 6, gateY);
        ctx.lineTo(vr.x + vr.w - 6, gateY);
        ctx.stroke();
        ctx.setLineDash([]);
      }
      // Pill strictly ABOVE gateY (never crossed by dashes!)
      fillStrokeRRect(ctx, vr.cx - 106, gateY - 40, 212, 32, 8, "#081626", shattered ? COL.cyanLo : COL.cyan, 2);
      ctx.fillStyle = shattered ? COL.cyan : COL.cyanCap;
      ctx.font = `700 22px ${FONT_SANS}`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText("50% FREE LIFE", vr.cx, gateY - 23);
      ctx.restore();
    }

    // Expanding shockwave ring on 50% FREE LIFE glass shatter
    if (ageSh >= 0 && ageSh <= 0.55) {
      const uw = ageSh / 0.55;
      const rad = 18 + 240 * easeOutCubic(uw);
      ctx.save();
      ctx.strokeStyle = COL.cyanCap;
      ctx.globalAlpha = 1 - uw;
      ctx.lineWidth = Math.max(1.5, 4.5 * (1 - uw));
      ctx.beginPath();
      ctx.arc(vr.cx, halfRingY, rad, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();
    }

    // Island Badges inside Free Vault cavity
    if (t >= tr.t_free_reveal && t < tr.t_phone4_start + 0.25) {
      const bY = Math.max(vr.top + 38, fullFreeY - 64);
      fillStrokeRRect(ctx, vr.cx - 156, bY, 312, 44, 12, "rgba(28, 22, 10, 0.92)", COL.goldHi, 2);
      ctx.fillStyle = COL.goldHi;
      ctx.font = `700 22px ${FONT_SANS}`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText("28.3 YRS TRUE FREE LIFE", vr.cx, bY + 23);
    }
    if (t >= tr.t_yours_badge) {
      fillStrokeRRect(ctx, vr.cx - 152, 820, 304, 52, 12, "rgba(28, 22, 10, 0.94)", COL.goldHi, 2.5);
      ctx.fillStyle = COL.goldCap;
      ctx.font = `700 21px ${FONT_SANS}`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText("ONLY 11.8 YRS LEFT YOURS", vr.cx, 847);
    }

    ctx.restore(); // end vault block

    // --- ACT 2+ Curved Crimson Glass Siphon + 3D Smartphone + Comparison Cards ---
    if (uPhone > 0.01) {
      const phScale = 0.68 + 0.32 * uPhone;
      const phW = 356, phH = 750;
      const phX = lerp(980, 582, uPhone), phY = 430;

      // Draw Arched Crimson Glass Siphon Bridge cleanly between Vault side port (434, 760) & Phone port
      if (uPhone > 0.35) {
        const sA = clamp((uPhone - 0.35) / 0.65);
        ctx.save();
        ctx.globalAlpha = sA;
        const portX = vr.x + vr.w;
        const portY = 760;
        const p0 = [portX - 2, portY];
        const p1 = [portX + 46, portY - 48];
        const p2 = [phX - 44, portY + 38];
        const p3 = [phX + 6, portY];
        const siphActive = (t >= tr.t_phone4_start && t <= tr.t_phone6_end) ? 1 : 0;

        // Inner suction nozzle cone anchored inside right edge of Vault
        fillStrokeRRect(ctx, portX - 10, portY - 18, 16, 36, 5, "#421526", siphActive ? COL.crimHi : COL.crimLo, 2);

        drawGlassTube(ctx, p0, p1, p2, p3, siphActive ? COL.crimHi : COL.crimLo, siphActive, 24);

        // Soft glowing suction rings racing through glass bore while draining
        if (siphActive) {
          for (let q = 0; q < 4; q++) {
            const pu = ((t * 1.45 + q * 0.25) % 1);
            const [qx, qy] = evalCubicBezier(p0, p1, p2, p3, pu);
            ctx.fillStyle = `rgba(255,110,145,${(0.65 * Math.sin(Math.PI * pu)).toFixed(3)})`;
            ctx.beginPath(); ctx.arc(qx, qy, 5.5, 0, Math.PI * 2); ctx.fill();
          }
        }

        // All active siphoning orbs: lift off sand heap -> pull into port -> race cleanly INSIDE bore!
        for (let i = 0; i < SIM.freeOrbs.length; i++) {
          const o = SIM.freeOrbs[i];
          if (o.idx < 284) continue;
          if (t < o.siphonStart || t >= o.siphonStart + o.siphonDur) continue;
          const u = clamp((t - o.siphonStart) / o.siphonDur);

          const startX = vr.cx + o.colU * (vr.w * 0.40);
          const startY = vr.floorY - 10 - o.hFrac * (maxStackH - 16);
          let sx_orb, sy_orb, drawSz;
          if (u < 0.44) {
            // Smooth vortex lift upward from gold heap straight into Vault extraction port (portX, portY)
            const lu = easeInOutCubic(u / 0.44);
            const midX = lerp(startX, portX - 24, 0.55);
            const midY = Math.min(startY, portY) - 24;
            const om = 1 - lu;
            sx_orb = om * om * startX + 2 * om * lu * midX + lu * lu * (portX - 2);
            sy_orb = om * om * startY + 2 * om * lu * midY + lu * lu * portY;
            drawSz = 19;
          } else {
            // Inside 24px translucent glass siphon bridge (keep 15px crisp so orbs stay inside the tube!)
            const tu = clamp((u - 0.44) / 0.56);
            [sx_orb, sy_orb] = evalCubicBezier(p0, p1, p2, p3, tu);
            sx_orb += Math.sin(u * 14 + o.ph) * 2.0;
            sy_orb += Math.cos(u * 14 + o.ph) * 2.0;
            drawSz = 16;
          }
          if (u < 0.48) {
            ctx.globalAlpha = sA * (1 - u / 0.52);
            ctx.drawImage(SP.goldHot, sx_orb - drawSz / 2, sy_orb - drawSz / 2, drawSz, drawSz);
          }
          if (u > 0.24) {
            ctx.globalAlpha = sA * clamp((u - 0.24) / 0.28);
            ctx.drawImage(SP.crimson, sx_orb - drawSz / 2, sy_orb - drawSz / 2, drawSz, drawSz);
          }
          ctx.globalAlpha = sA;
        }

        // Specular glass highlight OVER orbs so they visibly travel inside glass bore!
        drawGlassTubeSheen(ctx, p0, p1, p2, p3);
        ctx.restore();
      }

      // Draw 3D Smartphone scaled softly into (582..938, 430..1180)
      ctx.save();
      ctx.globalAlpha = uPhone;
      const cxP = phX + phW / 2, cyP = phY + phH / 2;
      ctx.translate(cxP, cyP);
      ctx.scale(phScale, phScale);
      ctx.translate(-cxP, -cyP);
      drawSmartphone3D(ctx, t, phX, phY, phW, phH, m);
      ctx.restore();
    }

    // Comparison Cards cleanly below Smartphone (x = 564..936, y = 1202..1380)
    if (t >= tr.t_phone4_end - 0.15) {
      fillStrokeRRect(ctx, 564, 1202, 372, 78, 14, "#180e18", COL.crimHi, 2);
      ctx.fillStyle = COL.soft; ctx.font = `700 17px ${FONT_SANS}`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText("4 HRS / DAY PHONE", 750, 1225);
      ctx.fillStyle = COL.crimCap; ctx.font = `700 24px ${FONT_MONO}`;
      ctx.fillText("-11.0 YRS STOLEN", 750, 1258);
    }

    if (t >= tr.t_heavy_start + 0.35) {
      const pct = Math.min(58, Math.round((m.stolenYrs / 28.33) * 100));
      const c6Txt = t >= tr.t_phone6_end - 0.05 ? "-16.5 YRS (58% FREE)" : `-${m.stolenYrs.toFixed(1)} YRS (${pct}% FREE)`;
      fillStrokeRRect(ctx, 564, 1296, 372, 84, 14, "#260c16", COL.crimHi, 3);
      ctx.fillStyle = COL.crimCap; ctx.font = `700 17px ${FONT_SANS}`; ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText("6 HRS / DAY PHONE", 750, 1320);
      ctx.fillStyle = COL.goldHi; ctx.font = `700 23px ${FONT_MONO}`;
      ctx.fillText(c6Txt, 750, 1356);
    }

    // Spinning 240 Hz Crystal Glass Shards
    for (let i = 0; i < SIM.shards.length; i++) {
      const sh = SIM.shards[i];
      const alpha = clamp(sh.life / sh.maxLife);
      ctx.save();
      ctx.globalAlpha = alpha;
      ctx.fillStyle = sh.col;
      ctx.beginPath();
      for (let kv = 0; kv < 3; kv++) {
        const va = sh.ang + kv * 2.15 + (kv === 1 ? 0.2 : 0);
        const rr = sh.sz * (kv === 0 ? 1.0 : 0.68);
        const vx = sh.x + rr * Math.cos(va), vy = sh.y + rr * Math.sin(va);
        if (kv === 0) ctx.moveTo(vx, vy); else ctx.lineTo(vx, vy);
      }
      ctx.closePath();
      ctx.fill();
      if (alpha > 0.4) { ctx.strokeStyle = COL.white; ctx.lineWidth = 1.2; ctx.stroke(); }
      ctx.restore();
    }

    // Sparks
    for (let i = 0; i < SIM.sparks.length; i++) {
      const sp = SIM.sparks[i];
      ctx.save();
      ctx.globalAlpha = clamp(sp.life / sp.maxLife);
      ctx.fillStyle = sp.col;
      ctx.beginPath(); ctx.arc(sp.x, sp.y, sp.r, 0, Math.PI * 2); ctx.fill();
      ctx.restore();
    }

    ctx.restore(); // end smooth finale camera transform

    // Screen-Space Docked 3-Capsule Shelf inside top of arena (y = 292..348, never zooms/clips)
    if (uPhone >= 0.65) {
      const shA = clamp((uPhone - 0.65) / 0.35);
      ctx.save();
      ctx.globalAlpha = shA;
      const chips = [
        { x: 84,  w: 270, txt: "SLEEP: -26.7Y",  hi: COL.sleepHi, cap: COL.sleepCap, icon: "moon",  bar: 0.92 },
        { x: 374, w: 270, txt: "WORK: -12.0Y",   hi: COL.workHi,  cap: COL.workCap,  icon: "work",  bar: 0.45 },
        { x: 664, w: 270, txt: "CHORES: -13.0Y", hi: COL.choreHi, cap: COL.choreCap, icon: "chore", bar: 0.48 },
      ];
      for (const ch of chips) {
        fillStrokeRRect(ctx, ch.x, 292, ch.w, 56, 12, "rgba(12, 18, 34, 0.92)", ch.hi, 2);
        if (ch.icon === "moon") drawMoonIcon(ctx, ch.x + 24, 314, 7.5, ch.cap);
        else if (ch.icon === "work") drawBriefcaseIcon(ctx, ch.x + 24, 314, 7, ch.cap);
        else drawSparkleIcon(ctx, ch.x + 24, 314, 8, ch.cap);

        ctx.fillStyle = ch.cap;
        ctx.font = `700 17px ${FONT_MONO}`;
        ctx.textAlign = "left"; ctx.textBaseline = "middle";
        ctx.fillText(ch.txt, ch.x + 42, 315);

        fillStrokeRRect(ctx, ch.x + 16, 336, ch.w - 32, 6, 3, "rgba(255,255,255,0.08)", null, 0);
        fillStrokeRRect(ctx, ch.x + 16, 336, (ch.w - 32) * ch.bar, 6, 3, ch.hi, null, 0);
      }
      ctx.restore();
    }

    // Bottom CTA Pill pinned cleanly inside lower arena (x = 94..924, y = 1432..1498, un-zoomed)
    if (t >= tr.t_finale) {
      const ctaIn = easeOutCubic((t - tr.t_finale) / 0.25);
      ctx.save();
      ctx.globalAlpha = ctaIn;
      const isSend = t >= tr.t_send;
      const ctaTxt = isSend ? "SEND THIS TO SOMEONE WORSE" : "CHECK YOUR SCREEN TIME";
      const ctaCol = isSend ? COL.cyan : COL.goldHi;
      fillStrokeRRect(ctx, 94, 1432, 830, 66, 16, "#0c162a", ctaCol, 2.5);
      ctx.fillStyle = ctaCol;
      ctx.font = `700 26px ${FONT_SANS}`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(ctaTxt, 509, 1466);
      ctx.restore();
    }

    ctx.restore(); // end arena clip

    // Arena glass border
    rrectPath(ctx, ARENA.l, ARENA.t, ARENA.w, ARENA.h, 22);
    ctx.strokeStyle = "#223154";
    ctx.lineWidth = 2;
    ctx.stroke();

    // 5. Burned-In Frame-0 Muted Captions
    const sub = activeSubtitle(t);
    drawSubtitlePill(ctx, t, sub);

    // 6. Source Footer cleanly above Reels/Shorts bottom UI (y = 1708 < 1750)
    ctx.fillStyle = COL.dim;
    ctx.font = `700 16px ${FONT_MONO}`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText("Source: BLS ATUS (2025) | DataReportal & eMarketer (2026) | OECD", 509, 1712);
  }

  window.renderFrameDataURL = function (fi, mime = "image/jpeg", q = 0.94) {
    window.stepToFrame(fi);
    renderScene(fi / SIM.cfg.fps);
    return c.toDataURL(mime, q);
  };
})();
</script>
</body>
</html>
"""


def data_url_to_rgb(data_url: str) -> np.ndarray:
    raw = base64.b64decode(data_url.split(",", 1)[1])
    return np.asarray(Image.open(io.BytesIO(raw)).convert("RGB"), dtype=np.uint8)


def data_url_to_bytes(data_url: str) -> bytes:
    return base64.b64decode(data_url.split(",", 1)[1])


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default="", help="'auto' or comma-separated timestamps to save QA PNGs only")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    print("[exp16] Loading +0% AndrewNeural voiceover + WordBoundary sync...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp16] Duration {total_dur:.2f}s ({total_frames} frames) | orb checksum = {N_ORBS} (free={N_FREE}, stolen={N_PHONE_TOTAL}, left={N_LEFT})")
    for bi, ((b_t0, b_t1), _bw) in enumerate(zip(beat_windows, beat_words)):
        bdur = max(0.01, b_t1 - b_t0)
        wc = sum(1 for w in NARRATION_BEATS[bi].split() if any(ch.isalnum() for ch in w))
        print(f"  Beat {bi}: {b_t0:.2f}s..{b_t1:.2f}s ({bdur:.2f}s, {wc} words, {wc / bdur * 60.0:.0f} wpm)")

    tr = build_triggers(beat_windows, beat_words, total_dur)
    finale_hold = total_dur - tr["t_finale"]
    print(f"[exp16] Finale hold = {finale_hold:.2f}s | t_phone_in = {tr['t_phone_in']:.2f}s")

    sand_events, siphon_events = build_audio_sfx_events(tr)

    qa_targets = {
        min(total_frames - 1, 2): "kf0_frame0.png",
        min(total_frames - 1, int(round((tr["t_phone_in"] - 0.16) * FPS))): "kf1_vault_and_vials.png",
        min(total_frames - 1, int(round((tr["t_phone4_start"] + 1.15) * FPS))): "kf1b_siphon_4h.png",
        min(total_frames - 1, int(round((tr["t_half_shatter"] + 0.16) * FPS))): "kf2_siphon_shatter.png",
        max(0, total_frames - 14): "kf3_finale.png",
    }

    sim_cfg = {
        "fps": FPS,
        "totalFrames": total_frames,
        "tr": tr,
        "subtitles": subtitles,
    }

    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-gpu"],
            **({"executable_path": CHROME_PATH} if CHROME_PATH else {}),
        )
        page = browser.new_page(viewport={"width": WIDTH, "height": HEIGHT})
        page.set_content(HTML_TEMPLATE)
        page.evaluate("async () => { await document.fonts.ready; }")
        page.evaluate("cfg => window.initSim(cfg)", sim_cfg)

        if args.qa:
            if args.qa.strip().lower() == "auto":
                pts = sorted(qa_targets.items())
            else:
                pts = [
                    (min(total_frames - 1, max(0, int(round(float(x) * FPS)))), f"t{float(x):05.2f}.png")
                    for x in args.qa.split(",")
                    if x.strip()
                ]
            for fi, fname in pts:
                ft = fi / FPS
                du = page.evaluate("fi => window.renderFrameDataURL(fi, 'image/png', 1.0)", fi)
                out_png = QA_DIR / fname
                out_png.write_bytes(data_url_to_bytes(du))
                print(f"  saved QA -> {out_png} (t={ft:.2f}s)")
            browser.close()
            return

        print("[exp16] Mixing 48 kHz stereo audio...")
        master_audio = synthesize_music_and_sfx(voice, tr, sand_events, siphon_events)

        print(f"[exp16] Encoding 1080x1920 H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
        container = av.open(str(OUT_VIDEO), mode="w")
        v_stream = container.add_stream("libx264", rate=FPS)
        v_stream.width = WIDTH
        v_stream.height = HEIGHT
        v_stream.pix_fmt = "yuv420p"
        v_stream.options = {"crf": "18", "preset": "medium", "profile": "high"}

        a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
        a_stream.bit_rate = 192000

        for fi in range(total_frames):
            du = page.evaluate("fi => window.renderFrameDataURL(fi, 'image/jpeg', 0.94)", fi)
            rgb = data_url_to_rgb(du)
            if fi in qa_targets:
                Image.fromarray(rgb).save(QA_DIR / qa_targets[fi])

            vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
            for pkt in v_stream.encode(vf):
                container.mux(pkt)

            if (fi + 1) % 180 == 0 or fi == total_frames - 1:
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
        browser.close()

    mb = OUT_VIDEO.stat().st_size / (1024 * 1024)
    print(f"[exp16] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
