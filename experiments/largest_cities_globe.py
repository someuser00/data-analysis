#!/usr/bin/env python3
"""
EXPERIMENT #18 — "World's Largest Cities (1000 AD -> 2050)" [ep13, Universal YT Shorts + IG Reels]
1080x1920 @ 30fps | 48 kHz Stereo AAC | Cinema-Grade 3D Night-Earth Globe + Rising Light Spires (HTML5 Canvas + Chrome)

Data sources (verified locally in experiments/data/):
  - experiments/data/largest_cities_1000_2050.csv
      * 1000-1965: Chandler (1987), Modelski (2003), Morris (2010) historical milestones
      * 1975-2050: Official UN DESA World Urbanization Prospects 2025 (DEGURBA Top-100 Cities)
  - experiments/data/ne_110m_land_compact.json
      * Natural Earth 110m land boundaries clipped in 3D against z >= 0 with horizon arc stitching

Narrative & Visual Architecture (v2, chronological, no cold open):
  - t = 0.00s: 1000 AD Night Earth already spinning west from Kaifeng toward Baghdad (1.2M, #1).
  - 1000 -> 1800: Golden crown arcs leap Baghdad (1.2M) -> Hangzhou (1.5M) -> Beijing (1.1M).
  - 1800 -> 1950: Globe sweeps west to London (6M+) and New York (first to 10M).
  - 1950 -> 2005: Westward Pacific spin brings the crown back to Tokyo for decades.
  - UN 2025 map: Golden arc + SHATTER #1 hands #1 to Jakarta (41.9M); Dhaka leaps #9 -> #2 (36.6M); Tokyo #3.
  - 2050: Dhaka smashes the 50M orbital barrier (SHATTER #2 -> 52.1M #1) while Tokyo falls to #7.
  - Finale: share prompt "GOT A FRIEND IN ONE OF THESE CITIES? / SEND THIS TO THEM" + 0.45s loop fade.
  - Captions sit in the lower third directly under the globe (x <= 904, clear of the right rail).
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
DATA_DIR = ROOT / "experiments" / "data"
CITIES_CSV = DATA_DIR / "largest_cities_1000_2050.csv"
LAND_JSON = DATA_DIR / "ne_110m_land_compact.json"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_largest_cities_globe"
TTS_CACHE = OUT_DIR / "cache_largest_cities_globe_tts"
OUT_VIDEO = OUT_DIR / "exp_largest_cities_globe_v2.mp4"
LOOP_FADE_S = 0.45

NARRATION_BEATS = [
    "For a thousand years, the world's biggest city kept changing hands.",
    "Baghdad led first. Then Hangzhou, then Beijing. For eight centuries, the crown barely left Asia.",
    "Then factories flipped everything. London surged past six million. New York was first to hit ten.",
    "After the war, Tokyo took the crown back to Asia — and kept it for decades.",
    "Then the UN redrew the map. Jakarta is now number one at forty-two million.",
    "Dhaka leaped from ninth to second. And Tokyo? Shrinking in third.",
    "By twenty-fifty, Dhaka breaks fifty million — and Tokyo falls to seventh.",
    "Got a friend in one of these cities? Send this to them.",
]
BEAT_GAPS = [0.30, 0.32, 0.32, 0.30, 0.28, 0.32, 0.36]
LEAD_IN_S = 0.08
TAIL_PAD_S = 0.85


# ---------------------------------------------------------------------------
# Data Loading & Geometry Prep
# ---------------------------------------------------------------------------
def load_land_rings() -> tuple[list[list[list[float]]], list[list[list[float]]]]:
    raw = json.loads(LAND_JSON.read_text(encoding="utf-8"))
    normal_rings: list[list[list[float]]] = []
    coast_only_rings: list[list[list[float]]] = []
    for ring in raw:
        lons = [p[0] for p in ring]
        lats = [p[1] for p in ring]
        # Antarctica antimeridian polar strip spans 360 deg down to -90
        if (max(lons) - min(lons) > 350.0) and min(lats) < -85.0:
            coast_only_rings.append(ring)
            continue
        # Ensure CCW winding in lon/lat (positive signed shoelace area) for horizon stitching
        n = len(ring)
        area2 = 0.0
        for i in range(n):
            x1, y1 = ring[i]
            x2, y2 = ring[(i + 1) % n]
            area2 += x1 * y2 - x2 * y1
        normal_rings.append(list(reversed(ring)) if area2 < 0.0 else ring)
    return normal_rings, coast_only_rings


def load_city_epochs() -> tuple[list[int], dict[str, dict]]:
    rows = list(csv.DictReader(CITIES_CSV.open("r", encoding="utf-8")))
    years = sorted({int(r["year"]) for r in rows})
    cities: dict[str, dict] = {}
    for r in rows:
        name = r["city"]
        yr = int(r["year"])
        pop_m = round(float(r["pop_k"]) / 1000.0, 3)
        if name not in cities:
            cities[name] = {
                "city": name,
                "country": r["country"],
                "region": r["region"],
                "lat": float(r["lat"]),
                "lon": float(r["lon"]),
                "series": {},
                "ranks": {},
            }
        cities[name]["series"][str(yr)] = pop_m
        cities[name]["ranks"][str(yr)] = int(r["rank"])
    return years, cities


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


def decode_audio_48k_stereo(path: Path, evs: list[dict], max_pause_s: float = 0.26) -> tuple[np.ndarray, list[dict]]:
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
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade, dtype=np.float32))
        arr[:, :fade] *= ramp
        arr[:, -fade:] *= ramp[::-1]
    return arr, remapped_evs


def build_voice_and_subtitles():
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict]] = []

    for idx, txt in enumerate(NARRATION_BEATS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|largest_cities_v1|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"lcbeat_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"lcbeat_{idx}_{h}.json"
        if not (mp3_path.exists() and mp3_path.stat().st_size > 500 and json_path.exists()):
            asyncio.run(_tts_save_with_words(txt, mp3_path, json_path))
        raw_evs = json.loads(json_path.read_text(encoding="utf-8"))
        arr, mapped_evs = decode_audio_48k_stereo(mp3_path, raw_evs)
        clips.append(arr)
        raw_words_per_beat.append(mapped_evs)

    beat_windows: list[tuple[float, float]] = []
    cursor = LEAD_IN_S
    for idx, clip in enumerate(clips):
        dur = clip.shape[1] / SAMPLE_RATE
        beat_windows.append((cursor, cursor + dur))
        gap = BEAT_GAPS[idx] if idx < len(BEAT_GAPS) else 0.0
        cursor += dur + gap
    total_dur = beat_windows[-1][1] + TAIL_PAD_S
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
                if clean_tok and (clean_tok in ev_txt or ev_txt in clean_tok or clean_tok.split("-")[0] in ev_txt):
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
        dangling = {"a", "an", "the", "on", "in", "at", "to", "of", "for", "then", "and", "or", "by", "from", "is", "was"}
        for item in mapped:
            tok = item[0]
            clean_cur = tok.lower().strip(".,:—?!-")
            if len(cur) >= 4 and clean_cur in dangling:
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
    b0, b1, b2, b3, b4, b5, b6, b7 = beat_words

    t_baghdad = word_time(b1, "baghdad", bw[1][0] + 0.10)
    t_hangzhou = max(t_baghdad + 0.70, word_time(b1, "hangzhou", bw[1][0] + 1.3))
    t_beijing = max(t_hangzhou + 0.65, word_time(b1, "beijing", bw[1][0] + 2.1))

    t_west = bw[2][0] - 0.06
    t_london = word_time(b2, "london", bw[2][0] + 1.4)
    t_six = max(t_london + 0.60, word_time(b2, "six", bw[2][0] + 2.2))
    t_nyc = max(t_six + 0.55, word_time(b2, "york", bw[2][0] + 3.2))
    t_ten = max(t_nyc + 0.55, word_time(b2, "ten", bw[2][1] - 0.35))

    t_tokyo_return = bw[3][0] - 0.06
    t_tokyo_word = word_time(b3, "tokyo", bw[3][0] + 0.8)

    t_un_shock = bw[4][0] - 0.06
    t_jakarta = word_time(b4, "jakarta", bw[4][0] + 1.6)
    t_dhaka_word = word_time(b5, "dhaka", bw[5][0] + 0.10)
    t_tokyo_shrink = max(t_dhaka_word + 0.80, word_time(b5, "shrinking", bw[5][1] - 0.8))

    t_2050_start = bw[6][0] - 0.06
    t_50m_shatter = word_time(b6, "million", bw[6][0] + 2.35)
    t_2050_arrive = min(total_dur - 2.95, bw[7][0] + 0.72)
    t_cta = bw[7][0]

    tr = {
        "t_baghdad": t_baghdad,
        "t_hangzhou": t_hangzhou,
        "t_beijing": t_beijing,
        "t_west": t_west,
        "t_london": t_london,
        "t_six": t_six,
        "t_nyc": t_nyc,
        "t_ten": t_ten,
        "t_tokyo_return": t_tokyo_return,
        "t_tokyo_word": t_tokyo_word,
        "t_un_shock": t_un_shock,
        "t_jakarta": t_jakarta,
        "t_dhaka_word": t_dhaka_word,
        "t_tokyo_shrink": t_tokyo_shrink,
        "t_2050_start": t_2050_start,
        "t_50m_shatter": t_50m_shatter,
        "t_2050_arrive": t_2050_arrive,
        "t_cta": t_cta,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp18] WordBoundary triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:16s} = {v:.2f}s")
    print(f"[exp18] Final timeline hold = {total_dur - t_2050_arrive:.2f}s (must be <= 3.50s)")
    return tr


# ---------------------------------------------------------------------------
# 48 kHz Stereo Audio Mix (Atmospheric Bed + Ducking + Shatters + Rewind + Arcs)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Deep orbital pulse synth bed (D minor / F / C / A progression)
    freqs = np.select(
        [(t % 8.0) < 2.0, (t % 8.0) < 4.0, (t % 8.0) < 6.0],
        [73.42, 87.31, 65.41],
        default=55.00,
    )
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.32 * np.sin(phase) + 0.11 * np.sin(2.0 * phase)
    pulse = 0.56 + 0.44 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (108.0 / 60.0) * t))
    pad_l = 0.105 * np.sin(2.0 * math.pi * 293.66 * t + 0.25 * np.sin(2.0 * math.pi * 0.20 * t))
    pad_r = 0.105 * np.sin(2.0 * math.pi * 440.00 * t - 0.25 * np.sin(2.0 * math.pi * 0.20 * t))
    tension = np.where(t >= tr["t_un_shock"], 1.15, 0.92).astype(np.float32)
    music = np.vstack([
        (bass * pulse * tension + pad_l).astype(np.float32),
        (bass * pulse * tension + pad_r).astype(np.float32),
    ])

    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    ker = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, ker, mode="same")
    duck = np.where(smooth_v > 0.012, 0.080, 0.185).astype(np.float32)
    music *= np.convolve(duck, ker, mode="same")

    sfx = np.zeros_like(voice)

    def put(i0: int, w: np.ndarray, pan: float = 0.5):
        ln = len(w)
        if i0 < 0 or i0 + ln >= n:
            return
        sfx[0, i0 : i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (w * pan).astype(np.float32)

    def tone(ts: float, f: float, amp: float, pan: float = 0.5, dur: float = 0.16, decay: float = 16.0):
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.35 * amp * np.sin(4.0 * math.pi * f * lt)) * np.exp(-lt * decay)
        put(int(ts * SAMPLE_RATE), w.astype(np.float32), pan)

    def shatter(ts: float, seed: int = 71, amp: float = 1.0):
        dur = 0.35
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 108.0 * ((34.0 / 108.0) ** (lt / dur))
        sub = 0.24 * amp * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 10.5)
        nz = np.random.RandomState(seed).normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(nz, prepend=nz[0])
        glass = (
            0.095 * hp
            + 0.065 * np.sin(2.0 * math.pi * 2380.0 * lt)
            + 0.055 * np.sin(2.0 * math.pi * 3210.0 * lt)
            + 0.042 * np.sin(2.0 * math.pi * 4150.0 * lt)
        ) * amp * np.exp(-lt * 13.0)
        put(int(ts * SAMPLE_RATE), (sub + glass).astype(np.float32), 0.5)

    # Opening shimmer (Frame 0)
    tone(0.02, 587.33, 0.05, 0.55, dur=0.22, decay=12.0)

    # Historical crown-steal chimes (panned across Asia -> Europe -> Americas -> Asia -> SE Asia -> South Asia)
    crown_hits = [
        (tr["t_baghdad"], 523.25, 0.35),
        (tr["t_hangzhou"], 587.33, 0.65),
        (tr["t_beijing"], 659.25, 0.62),
        (tr["t_london"], 740.00, 0.30),
        (tr["t_nyc"], 880.00, 0.25),
        (tr["t_ten"], 1046.50, 0.45),
        (tr["t_tokyo_word"], 783.99, 0.65),
    ]
    for ts, f, pan in crown_hits:
        tone(ts, f, 0.055, pan, dur=0.25, decay=11.0)
        tone(ts + 0.06, f * 1.25, 0.045, pan, dur=0.26, decay=10.0)

    # Discrete city-growth light pings (>3/sec across progression spans)
    ping_spans = [
        (0.04, tr["t_west"] - 0.1, 30),
        (tr["t_west"], tr["t_tokyo_return"] - 0.1, 18),
        (tr["t_tokyo_return"], tr["t_un_shock"] - 0.1, 12),
        (tr["t_un_shock"], tr["t_2050_arrive"], 30),
    ]
    rng = np.random.RandomState(901)
    for t0, t1, cnt in ping_spans:
        if t1 <= t0:
            continue
        for k in range(cnt):
            ts = t0 + (k + 0.3) / cnt * (t1 - t0)
            tone(ts, 440.0 + float(rng.uniform(0.0, 480.0)), 0.018, float(rng.uniform(0.25, 0.75)), dur=0.065, decay=48.0)

    # UN 2025 SHATTER #2 on Jakarta & 2050 50M SHATTER #3 on Dhaka
    shatter(tr["t_jakarta"], seed=37, amp=1.0)
    tone(tr["t_dhaka_word"], 987.77, 0.055, 0.38, dur=0.24, decay=12.0)
    shatter(tr["t_50m_shatter"], seed=53, amp=1.08)
    # Share-prompt chime
    tone(tr["t_cta"], 783.99, 0.05, 0.42, dur=0.30, decay=9.0)
    tone(tr["t_cta"] + 0.07, 1046.50, 0.045, 0.58, dur=0.32, decay=8.5)
    for idx, f in enumerate([523.25, 659.25, 783.99, 1046.50]):
        tone(tr["t_50m_shatter"] + 0.06 + idx * 0.05, f, 0.052, 0.45, dur=0.45, decay=6.5)

    fo = min(int(0.42 * SAMPLE_RATE), n)
    music[:, -fo:] *= np.linspace(1.0, 0.32, fo, dtype=np.float32)

    mixed = np.nan_to_num(np.tanh((voice * 1.32 + music + sfx) * 1.58)).astype(np.float32)
    return mixed


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D — 3D Night-Earth Globe + Rising Light Spires Engine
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
  const GLOBE_CX = 505, GLOBE_CY = 862, GLOBE_R = 434;
  const c = document.getElementById("c");
  const ctx = c.getContext("2d");

  const FONT_SANS = '"LibSans", "Liberation Sans", sans-serif';
  const FONT_MONO = '"LibMono", "Liberation Mono", monospace';

  const COL = {
    bgTop: "#050814",
    bgBot: "#0b1228",
    white: "#f8faff",
    soft: "#bac8e4",
    dim: "#7082aa",
    goldLo: "#c8860f",
    goldHi: "#ffd43c",
    goldCap: "#fff6be",
    cyanLo: "#0f8aa6",
    cyan: "#34f2de",
    cyanCap: "#dafffa",
    crimLo: "#b01430",
    crimHi: "#fc385a",
    crimCap: "#ffd4dc",
    oceanCtr: "#0d1f42",
    oceanRim: "#040a18",
    landFill: "#14294c",
    coastStroke: "rgba(92, 178, 255, 0.58)",
  };

  function clamp(v, a = 0, b = 1) { return v < a ? a : (v > b ? b : v); }
  function lerp(a, b, t) { return a + (b - a) * clamp(t); }
  function easeOutCubic(u) { u = clamp(u); return 1 - Math.pow(1 - u, 3); }
  function easeInOutCubic(u) { u = clamp(u); return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; }
  function smoothstep(a, b, x) { const u = clamp((x - a) / (b - a)); return u * u * (3 - 2 * u); }

  function mulberry32(seed) {
    let a = seed >>> 0;
    return () => {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }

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

  let SIM = null;
  let frame0Canvas = null;

  // -------------------------------------------------------------------------
  // 3D Spherical Projection + D3-style Horizon Ring Clipping
  // -------------------------------------------------------------------------
  function projectPt(lonDeg, latDeg, camLonDeg, camLatDeg) {
    const dl = (lonDeg - camLonDeg) * Math.PI / 180;
    const ph = latDeg * Math.PI / 180;
    const th = camLatDeg * Math.PI / 180;
    const ct = Math.cos(th), st = Math.sin(th);
    const cph = Math.cos(ph), sph = Math.sin(ph);
    const x1 = cph * Math.sin(dl);
    const y1 = sph;
    const z1 = cph * Math.cos(dl);
    return [x1, y1 * ct - z1 * st, y1 * st + z1 * ct];
  }

  function unitWorldVec(lonDeg, latDeg) {
    const la = lonDeg * Math.PI / 180;
    const ph = latDeg * Math.PI / 180;
    const cph = Math.cos(ph);
    return [cph * Math.sin(la), Math.sin(ph), cph * Math.cos(la)];
  }

  function rotWorldVec(v, camLonDeg, camLatDeg) {
    const cl = camLonDeg * Math.PI / 180;
    const th = camLatDeg * Math.PI / 180;
    const cL = Math.cos(-cl), sL = Math.sin(-cl);
    const x1 = v[0] * cL + v[2] * sL;
    const y1 = v[1];
    const z1 = -v[0] * sL + v[2] * cL;
    const ct = Math.cos(th), st = Math.sin(th);
    return [x1, y1 * ct - z1 * st, y1 * st + z1 * ct];
  }

  function clipRing(ring, camLonDeg, camLatDeg, cx, cy, R) {
    const n = ring.length;
    const pts3 = new Array(n);
    const ins = new Array(n);
    let anyIn = false, allIn = true;
    for (let i = 0; i < n; i++) {
      const p = projectPt(ring[i][0], ring[i][1], camLonDeg, camLatDeg);
      pts3[i] = p;
      const inside = p[2] >= 0;
      ins[i] = inside;
      if (inside) anyIn = true;
      else allIn = false;
    }
    if (!anyIn) return { polys: [], segs: [] };
    if (allIn) {
      const p2 = pts3.map(p => [cx + R * p[0], cy - R * p[1]]);
      return { polys: [p2], segs: [p2] };
    }

    let start = 0;
    for (let i = 0; i < n; i++) {
      if (!ins[i]) { start = i; break; }
    }
    const segs3 = [];
    let cur = null;
    for (let k = 0; k < n; k++) {
      const i = (start + k) % n;
      const j = (i + 1) % n;
      const a = pts3[i], b = pts3[j];
      const ia = ins[i], ib = ins[j];
      if (!ia && ib) {
        const t = -a[2] / (b[2] - a[2]);
        const ix = a[0] + t * (b[0] - a[0]);
        const iy = a[1] + t * (b[1] - a[1]);
        const m = Math.hypot(ix, iy) || 1;
        cur = [[ix / m, iy / m], [b[0], b[1]]];
      } else if (ia && ib) {
        if (cur) cur.push([b[0], b[1]]);
      } else if (ia && !ib) {
        const t = -a[2] / (b[2] - a[2]);
        const ix = a[0] + t * (b[0] - a[0]);
        const iy = a[1] + t * (b[1] - a[1]);
        const m = Math.hypot(ix, iy) || 1;
        if (cur) {
          cur.push([ix / m, iy / m]);
          segs3.push(cur);
          cur = null;
        }
      }
    }
    const segs2 = segs3.map(s => s.map(p => [cx + R * p[0], cy - R * p[1]]));
    const entries = segs3.map((s, si) => ({
      si,
      angS: Math.atan2(s[0][1], s[0][0]),
      angE: Math.atan2(s[s.length - 1][1], s[s.length - 1][0]),
    }));
    const used = new Set();
    const polys = [];
    const TWO_PI = Math.PI * 2;
    for (let s0 = 0; s0 < segs3.length; s0++) {
      if (used.has(s0)) continue;
      const poly = [];
      let si = s0;
      for (let step = 0; step <= segs3.length; step++) {
        if (used.has(si)) break;
        used.add(si);
        const s = segs2[si];
        for (let q = 0; q < s.length; q++) poly.push(s[q]);
        const angE = entries[si].angE;
        let bestJ = 0, bestD = 99;
        for (let sj = 0; sj < entries.length; sj++) {
          let d = (entries[sj].angS - angE) % TWO_PI;
          if (d < 0) d += TWO_PI;
          if (d < bestD) { bestD = d; bestJ = sj; }
        }
        const arcSteps = Math.max(2, Math.floor(bestD / 0.08));
        for (let st = 1; st < arcSteps; st++) {
          const a = angE + bestD * (st / arcSteps);
          poly.push([cx + R * Math.cos(a), cy - R * Math.sin(a)]);
        }
        si = bestJ;
        if (si === s0) break;
      }
      if (poly.length >= 3) polys.push(poly);
    }
    return { polys, segs: segs2 };
  }

  function clipCoastSegments(ring, camLonDeg, camLatDeg, cx, cy, R) {
    const n = ring.length;
    const pts3 = new Array(n);
    let anyIn = false;
    for (let i = 0; i < n; i++) {
      pts3[i] = projectPt(ring[i][0], ring[i][1], camLonDeg, camLatDeg);
      if (pts3[i][2] >= 0) anyIn = true;
    }
    if (!anyIn) return [];
    const segs = [];
    let cur = [];
    for (let i = 0; i < n; i++) {
      const p = pts3[i];
      if (p[2] >= 0) {
        cur.push([cx + R * p[0], cy - R * p[1]]);
      } else if (cur.length >= 2) {
        segs.push(cur);
        cur = [];
      } else {
        cur = [];
      }
    }
    if (cur.length >= 2) segs.push(cur);
    return segs;
  }

  // -------------------------------------------------------------------------
  // Simulation Init & Timeline Interpolation
  // -------------------------------------------------------------------------
  window.initSim = function (cfg) {
    const rng = mulberry32(20261208);
    const stars = [];
    for (let i = 0; i < 95; i++) {
      stars.push({
        x: rng() * W,
        y: rng() * H,
        r: 0.9 + rng() * 1.9,
        a: 0.14 + rng() * 0.42,
        ph: rng() * 6.28,
        sp: 4 + rng() * 14,
      });
    }

    // Build sorted shard bursts anchored to exact WordBoundary trigger times
    function makeShards(t0, cx, cy, colA, colB, count = 42, seed = 101) {
      const lrng = mulberry32(seed);
      const arr = [];
      for (let i = 0; i < count; i++) {
        const ang = (i / count) * Math.PI * 2 + (lrng() - 0.5) * 0.35;
        const spd = 160 + lrng() * 340;
        arr.push({
          t0,
          cx, cy,
          vx: Math.cos(ang) * spd,
          vy: Math.sin(ang) * spd - 45,
          sz: 5 + lrng() * 9,
          rot0: lrng() * 6.28,
          vr: (lrng() - 0.5) * 14,
          col: lrng() < 0.6 ? colA : colB,
          dur: 0.55 + lrng() * 0.40,
        });
      }
      return arr;
    }

    const tr = cfg.tr;
    // Ambient surface sparkles continuously rising from top visible spires (>3/sec visual energy)
    const spireSparks = [];
    for (let i = 0; i < 42; i++) {
      spireSparks.push({
        slot: i % 6,
        phase: (i * 0.237) % 1.0,
        jitterX: (rng() - 0.5) * 16,
        speed: 0.85 + rng() * 0.65,
        sz: 2.4 + rng() * 2.6,
      });
    }

    // Tokyo shrinking red embers starting at UN 2025 reveal
    const shrinkEmbers = [];
    for (let i = 0; i < 24; i++) {
      shrinkEmbers.push({
        phase: (i * 0.193) % 1.0,
        dx: (rng() - 0.5) * 26,
        sz: 2.2 + rng() * 2.4,
      });
    }

    // Historical epoch keys
    const cityList = Object.values(cfg.cities);
    for (const cObj of cityList) {
      cObj.yrs = Object.keys(cObj.series).map(Number).sort((a, b) => a - b);
    }

    SIM = {
      cfg,
      epochs: cfg.epochs,
      tr,
      stars,
      spireSparks,
      shrinkEmbers,
      cityList,
      maxBeamH: 185,
      bursts: [],
    };

    function spireTipAt(cityName, ts, overridePop = null) {
      const cObj = cfg.cities[cityName];
      const yr = yearAt(ts);
      const cam = cameraAt(ts);
      const sRef = scaleRefAt(yr);
      const R = GLOBE_R * cam.zoom;
      const p3 = projectPt(cObj.lon, cObj.lat, cam.lon, cam.lat);
      const pop = overridePop !== null ? overridePop : cityPopAt(cObj, yr);
      const lenNorm = Math.pow(clamp(pop / sRef, 0.03, 1.15), 0.85);
      const beamH = (22 + SIM.maxBeamH * lenNorm) * (0.50 + 0.50 * clamp(p3[2]));
      const bx = GLOBE_CX + R * p3[0];
      const by = GLOBE_CY - R * p3[1];
      let dirX = p3[0] * 0.65;
      let dirY = (-p3[1]) * 0.65 - 0.45 * clamp(p3[2]);
      const dm = Math.hypot(dirX, dirY) || 1;
      dirX /= dm; dirY /= dm;
      return [bx + dirX * beamH, by + dirY * beamH];
    }

    const b1Pt = spireTipAt("Jakarta", tr.t_jakarta);
    const b2Pt = spireTipAt("Dhaka", tr.t_50m_shatter, 50.0);
    SIM.bursts = [
      makeShards(tr.t_jakarta, b1Pt[0], b1Pt[1], COL.goldHi, COL.cyan, 44, 521),
      makeShards(tr.t_50m_shatter, b2Pt[0], b2Pt[1], COL.cyan, COL.goldHi, 50, 733),
    ];
  };

  function cityPopAt(cityObj, yr) {
    const epochs = SIM.epochs;
    if (!epochs || !epochs.length) return 0;
    if (yr <= epochs[0]) return cityObj.series[String(epochs[0])] || 0;
    const lastE = epochs[epochs.length - 1];
    if (yr >= lastE) return cityObj.series[String(lastE)] || 0;
    let e0 = epochs[0], e1 = lastE;
    for (let i = 0; i < epochs.length - 1; i++) {
      if (yr >= epochs[i] && yr <= epochs[i + 1]) {
        e0 = epochs[i]; e1 = epochs[i + 1]; break;
      }
    }
    const p0 = cityObj.series[String(e0)] || 0;
    const p1 = cityObj.series[String(e1)] || 0;
    if (p0 === 0 && p1 === 0) return 0;
    const u = (yr - e0) / Math.max(1e-6, e1 - e0);
    return lerp(p0, p1, u);
  }

  function interpKeyTrack(keys, t) {
    if (t <= keys[0][0]) return keys[0][1];
    for (let i = 0; i < keys.length - 1; i++) {
      const [t0, v0] = keys[i];
      const [t1, v1] = keys[i + 1];
      if (t <= t1) {
        const u = easeInOutCubic((t - t0) / Math.max(1e-5, t1 - t0));
        return v0 + (v1 - v0) * u;
      }
    }
    return keys[keys.length - 1][1];
  }

  function yearAt(t) {
    const tr = SIM.tr;
    return interpKeyTrack([
      [0.0, 1000],
      [tr.t_baghdad, 1070],
      [tr.t_hangzhou, 1296],
      [tr.t_beijing, 1540],
      [tr.t_west, 1800],
      [tr.t_london, 1875],
      [tr.t_nyc, 1925],
      [tr.t_ten, 1942],
      [tr.t_tokyo_return, 1955],
      [tr.t_tokyo_word + 1.2, 1985],
      [tr.t_un_shock, 2005],
      [tr.t_jakarta, 2016],
      [tr.t_dhaka_word, 2023],
      [tr.t_tokyo_shrink - 0.15, 2025],
      [tr.t_2050_start, 2025],
      [tr.t_50m_shatter, 2049.2],
      [tr.t_2050_arrive, 2050],
      [tr.total_dur, 2050],
    ], t);
  }

  function cameraAt(t) {
    const tr = SIM.tr;
    // Notice smooth westward circumnavigation from New York (-68 deg) across Pacific to Tokyo (-224 deg = +136 E)!
    const lon = interpKeyTrack([
      [0.0, 100],
      [tr.t_baghdad, 56],
      [tr.t_hangzhou, 116],
      [tr.t_beijing, 112],
      [tr.t_west, 102],
      [tr.t_london, 4],
      [tr.t_nyc, -68],
      [tr.t_tokyo_return - 0.1, -72],
      [tr.t_tokyo_word + 1.0, -222], // = 138E
      [tr.t_un_shock, -228],          // = 132E
      [tr.t_jakarta, -254],           // = 106E
      [tr.t_dhaka_word, -258],        // = 102E
      [tr.t_2050_start, -258],        // = 102E
      [tr.t_50m_shatter, -264],       // = 96E
      [tr.total_dur, -266],           // = 94E
    ], t);

    const lat = interpKeyTrack([
      [0.0, 31],
      [tr.t_baghdad, 32],
      [tr.t_hangzhou, 33],
      [tr.t_west, 36],
      [tr.t_london, 46],
      [tr.t_nyc, 38],
      [tr.t_tokyo_word + 1.0, 30],
      [tr.t_un_shock, 24],
      [tr.t_jakarta, 16],
      [tr.t_2050_start, 16],
      [tr.total_dur, 18],
    ], t);

    const zoom = interpKeyTrack([
      [0.0, 1.00],
      [tr.t_un_shock, 1.00],
      [tr.t_jakarta + 0.4, 1.07],
      [tr.t_2050_arrive, 1.11],
      [tr.total_dur, 1.125],
    ], t);

    // Subtle alive breathing oscillation on longitude even during pauses
    const micro = 0.65 * Math.sin(t * 0.85);
    return { lon: lon + micro, lat, zoom };
  }

  function scaleRefAt(yr) {
    // Smooth adaptive vertical scale (millions) matching era magnitudes
    const u1 = smoothstep(1815, 1920, yr);
    const u2 = smoothstep(1950, 1985, yr);
    const s1 = lerp(1.65, 14.0, u1);
    return lerp(s1, 53.5, u2);
  }

  // -------------------------------------------------------------------------
  // HUD, Subtitles, Leaderboard Strip & Finale CTA Drawing
  // -------------------------------------------------------------------------
  function drawSubtitlePill(g, t, sub) {
    const bx = 44, by = 1346, bw = 860, bh = 88;
    fillStrokeRRect(g, bx, by, bw, bh, 18, "#0e1528", "#384e7c", 2);

    const goldKw = new Set([
      "tokyo", "crown", "jakarta", "forty-two", "forty", "two", "beijing",
      "baghdad", "hangzhou", "ten", "first", "six", "decades", "one", "number", "friend", "friends", "send", "cities"
    ]);
    const redKw = new Set([
      "not", "second", "anymore", "shrinking", "third", "seventh", "falls", "factories", "rewrote", "redrew"
    ]);
    const cyanKw = new Set([
      "rewind", "thousand", "dhaka", "ninth", "fifty", "twenty-fifty", "london", "new", "york", "asia", "guess"
    ]);

    const words = sub.words || [];
    const tokens = (sub.text || "").split(/\s+/).filter(Boolean);
    let fSz = 29;
    const maxLineW = bw - 56;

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
    while (lay.widths.some(w => w > maxLineW) && fSz > 20) {
      fSz -= 1;
      lay = layout(fSz);
    }

    g.font = `700 ${fSz}px ${FONT_SANS}`;
    g.textAlign = "left";
    g.textBaseline = "middle";
    const lineH = fSz + 10;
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

  function drawTopChrome(g) {
    g.fillStyle = COL.goldHi; g.fillRect(0, 0, W / 2, 8);
    g.fillStyle = COL.cyan; g.fillRect(W / 2, 0, W / 2, 8);

    g.fillStyle = COL.goldHi;
    g.font = `700 18px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("MOVINGDATA · UN WUP 2025 + CHANDLER · 1000 TO 2050", W / 2, 32);

    const title = "WORLD'S LARGEST CITIES";
    const tSz = fitTextSize(g, title, FONT_SANS, W - 80, 52, 34);
    g.fillStyle = COL.white;
    g.font = `700 ${tSz}px ${FONT_SANS}`;
    g.fillText(title, W / 2, 78);

    g.fillStyle = COL.soft;
    g.font = `700 20px ${FONT_SANS}`;
    g.fillText("1,000 YEARS OF CROWNS · TO SCALE ON A 3D NIGHT EARTH", W / 2, 122);
  }

  function drawHudCard(g, t, yr, topCities, scaleRefM) {
    const tr = SIM.tr;
    fillStrokeRRect(g, 44, 148, W - 88, 116, 18, "#0b1020", "#28385c", 2);

    const projected = yr > 2025.4;

    g.fillStyle = COL.dim;
    g.font = `700 16px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("YEAR", 172, 168);

    g.fillStyle = projected ? COL.cyan : COL.goldHi;
    g.font = `700 66px ${FONT_MONO}`;
    g.fillText(`${Math.round(yr)}`, 172, 216);

    if (projected) {
      g.fillStyle = COL.cyan;
      g.font = `700 14px ${FONT_MONO}`;
      g.fillText("UN PROJECTED", 172, 251);
    }

    g.strokeStyle = "#28385c"; g.lineWidth = 2;
    g.beginPath(); g.moveTo(300, 164); g.lineTo(300, 248); g.stroke();

    const hero = topCities[0] || { city: "Jakarta", country: "Indonesia", pop: 41.9 };
    let heroTitle, subLine, eraLine, eraCol;

    if (t < tr.t_west) {
      heroTitle = `${hero.city.toUpperCase()}  ·  #1`;
      subLine = `${hero.country.toUpperCase()} · ~${hero.pop.toFixed(1)}M PEOPLE`;
      eraLine = "ASIA CROWN REIGN · 800+ YEARS";
      eraCol = COL.goldHi;
    } else if (t < tr.t_tokyo_return) {
      heroTitle = `${hero.city.toUpperCase()}  ·  #1`;
      subLine = `${hero.country.toUpperCase()} · ${hero.pop.toFixed(1)}M PEOPLE`;
      eraLine = hero.city === "New York" ? "INDUSTRIAL ERA · 1ST TO 10 MILLION" : "INDUSTRIAL DETOUR · WEST TAKES LEAD";
      eraCol = COL.crimHi;
    } else if (t < tr.t_un_shock) {
      heroTitle = "TOKYO  ·  #1";
      subLine = `JAPAN · ${hero.pop.toFixed(1)}M PEOPLE`;
      eraLine = "BACK TO ASIA · TOKYO REIGNS FOR DECADES";
      eraCol = COL.goldHi;
    } else if (t < tr.t_2050_start) {
      heroTitle = `${hero.city.toUpperCase()}  ·  #1`;
      subLine = `${hero.country.toUpperCase()} · ${hero.pop.toFixed(1)}M PEOPLE`;
      eraLine = t >= tr.t_dhaka_word ? "DHAKA #9 -> #2 · TOKYO SHRINKING IN #3" : "UN 2025 REMAP · JAKARTA OVERTAKES TOKYO";
      eraCol = t >= tr.t_dhaka_word ? COL.cyan : COL.goldHi;
    } else {
      heroTitle = `${hero.city.toUpperCase()}  ·  #1`;
      subLine = `${hero.country.toUpperCase()} · ${hero.pop.toFixed(1)}M PEOPLE`;
      eraLine = t >= tr.t_50m_shatter ? "2050 · FIRST 50M+ CITY · TOKYO FALLS TO #7" : "ASIA SURGES TOWARD FIRST 50M MEGACITY";
      eraCol = COL.cyan;
    }

    g.textAlign = "left"; g.textBaseline = "middle";
    const f1 = fitTextSize(g, heroTitle, FONT_SANS, 680, 32, 20);
    g.fillStyle = (hero.city === "London" || hero.city === "New York" ? COL.crimHi : (hero.city === "Dhaka" && t >= tr.t_50m_shatter ? COL.cyan : COL.white));
    g.font = `700 ${f1}px ${FONT_SANS}`;
    g.fillText(heroTitle, 324, 174);

    const f2 = fitTextSize(g, subLine, FONT_SANS, 680, 22, 15);
    g.fillStyle = COL.soft;
    g.font = `700 ${f2}px ${FONT_SANS}`;
    g.fillText(subLine, 324, 210);

    const f3 = fitTextSize(g, eraLine, FONT_SANS, 680, 19, 14);
    g.fillStyle = eraCol;
    g.font = `700 ${f3}px ${FONT_SANS}`;
    g.fillText(eraLine, 324, 242);
  }

  function cityColor(city, yr, rank, t) {
    const tr = SIM.tr;
    if (rank === 1) return { base: COL.goldHi, cap: COL.goldCap, glow: "rgba(255, 212, 60, 0.55)" };
    if (city === "Tokyo" && t >= tr.t_dhaka_word && yr >= 2018) {
      return { base: COL.crimHi, cap: COL.crimCap, glow: "rgba(252, 56, 90, 0.50)" };
    }
    if (city === "London" || city === "New York" || city === "Paris" || city === "Chicago" || city === "Berlin") {
      return { base: COL.crimHi, cap: COL.crimCap, glow: "rgba(252, 56, 90, 0.44)" };
    }
    return { base: COL.cyan, cap: COL.cyanCap, glow: "rgba(52, 242, 222, 0.45)" };
  }

  function drawLeaderboardOrCta(g, t, yr, topCities) {
    const tr = SIM.tr;
    // Left-shifted bottom container (x = 44..904) completely clear of right-rail UI (x > 920, y = 1020..1720)
    const bx = 44, by = 1452, bw = 860, bh = 166;
    const uCta = t >= tr.t_cta - 0.15 ? easeOutCubic((t - (tr.t_cta - 0.15)) / 0.35) : 0;

    if (uCta < 0.99) {
      g.save();
      g.globalAlpha = 1 - uCta;
      fillStrokeRRect(g, bx, by, bw, bh, 18, "#0b1124", "#28385c", 2);

      const list = topCities.slice(0, 5);

      const maxPop = Math.max(0.5, list[0].pop);
      for (let i = 0; i < list.length; i++) {
        const it = list[i];
        const ry = by + 13 + i * 29;
        if (it.hidden) {
          g.fillStyle = COL.dim;
          g.font = `700 17px ${FONT_MONO}`;
          g.textAlign = "left"; g.textBaseline = "middle";
          g.fillText(`#${i + 1}  ???`, bx + 18, ry + 11);
          fillStrokeRRect(g, bx + 230, ry + 5, bw - 350, 12, 6, "#141e38", null, 0);
          g.fillStyle = COL.dim;
          g.textAlign = "right";
          g.fillText("??.?M", bx + bw - 18, ry + 11);
          continue;
        }
        const col = cityColor(it.city, yr, i + 1, t);
        g.fillStyle = i === 0 ? COL.goldHi : COL.white;
        g.font = `700 18px ${FONT_SANS}`;
        g.textAlign = "left"; g.textBaseline = "middle";
        g.fillText(`#${i + 1} ${it.city.toUpperCase()}`, bx + 18, ry + 11);

        const barX = bx + 230, barMaxW = bw - 365;
        const barW = Math.max(12, barMaxW * (it.pop / maxPop));
        fillStrokeRRect(g, barX, ry + 5, barMaxW, 12, 6, "#121b33", null, 0);
        fillStrokeRRect(g, barX, ry + 5, barW, 12, 6, col.base, null, 0);

        g.fillStyle = col.base;
        g.font = `700 17px ${FONT_MONO}`;
        g.textAlign = "right";
        g.fillText(`${it.pop.toFixed(1)}M`, bx + bw - 18, ry + 11);
      }
      g.restore();
    }

    if (uCta > 0.01) {
      g.save();
      g.globalAlpha = uCta;
      const cy = by + bh / 2 + Math.round(18 * (1 - uCta));
      const pulse = 0.5 + 0.5 * Math.sin(t * 6.0);
      fillStrokeRRect(g, bx, cy - 72, bw, 144, 28, "#0c152c", COL.goldHi, 3);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      g.font = `700 34px ${FONT_SANS}`;
      g.fillText("GOT A FRIEND IN ONE OF THESE CITIES?", bx + bw / 2, cy - 24);
      // Vector paper-plane "send" icon (zero emoji / Unicode glyphs)
      g.font = `700 30px ${FONT_SANS}`;
      const sendTxt = "SEND THIS TO THEM";
      const sw = g.measureText(sendTxt).width;
      const ix = bx + bw / 2 - sw / 2 - 30, iy = cy + 28;
      const sendCol = pulse > 0.5 ? COL.goldHi : COL.cyan;
      g.fillStyle = sendCol;
      g.beginPath();
      g.moveTo(ix - 16, iy - 10);
      g.lineTo(ix + 16, iy);
      g.lineTo(ix - 16, iy + 10);
      g.lineTo(ix - 9, iy);
      g.closePath();
      g.fill();
      g.fillText(sendTxt, bx + bw / 2 + 12, cy + 29);
      g.restore();
    }
  }

  // -------------------------------------------------------------------------
  // Main 3D Globe Scene Renderer
  // -------------------------------------------------------------------------
  function drawSceneCore(t) {
    const tr = SIM.tr;
    const yr = yearAt(t);
    const cam = cameraAt(t);
    const scaleRefM = scaleRefAt(yr);
    const coldMask = false;

    // Micro camera shake during the 3 shatter events
    let shx = 0, shy = 0;
    for (const ts of [tr.t_jakarta, tr.t_50m_shatter]) {
      const age = t - ts;
      if (age >= 0 && age < 0.34) {
        const amp = 7.5 * Math.pow(1 - age / 0.34, 1.5);
        shx += Math.sin(t * 79) * amp;
        shy += Math.cos(t * 65) * amp;
      }
    }

    // 1. Deep Obsidian Space Backdrop + Starfield
    const bg = ctx.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, COL.bgTop);
    bg.addColorStop(1, COL.bgBot);
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);

    for (let i = 0; i < SIM.stars.length; i++) {
      const s = SIM.stars[i];
      const sy = ((s.y - t * s.sp * 0.35) % H + H) % H;
      const a = s.a * (0.65 + 0.35 * Math.sin(t * 2.2 + s.ph));
      ctx.fillStyle = `rgba(186,214,255,${a.toFixed(3)})`;
      ctx.beginPath(); ctx.arc(s.x, sy, s.r, 0, Math.PI * 2); ctx.fill();
    }

    // 2. Globe Arena Transform
    const cx = GLOBE_CX + shx;
    const cy = GLOBE_CY + shy;
    const R = GLOBE_R * cam.zoom;

    // Atmospheric Outer Halo
    const halo = ctx.createRadialGradient(cx, cy, R * 0.85, cx, cy, R * 1.24);
    halo.addColorStop(0, "rgba(42, 138, 255, 0.24)");
    halo.addColorStop(0.55, "rgba(24, 90, 210, 0.12)");
    halo.addColorStop(1, "rgba(0, 0, 0, 0)");
    ctx.fillStyle = halo;
    ctx.beginPath(); ctx.arc(cx, cy, R * 1.24, 0, Math.PI * 2); ctx.fill();

    // Globe Disk + Clip
    ctx.save();
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2);
    const oceanG = ctx.createRadialGradient(cx - R * 0.22, cy - R * 0.25, R * 0.08, cx, cy, R);
    oceanG.addColorStop(0, COL.oceanCtr);
    oceanG.addColorStop(0.72, "#07132c");
    oceanG.addColorStop(1, COL.oceanRim);
    ctx.fillStyle = oceanG;
    ctx.fill();
    ctx.clip();

    // Subtle Lat/Lon Graticule
    ctx.strokeStyle = "rgba(82, 134, 218, 0.14)";
    ctx.lineWidth = 1.2;
    for (let lat = -60; lat <= 60; lat += 30) {
      ctx.beginPath();
      let pen = false;
      for (let lon = -180; lon <= 180; lon += 6) {
        const p = projectPt(lon, lat, cam.lon, cam.lat);
        if (p[2] >= 0) {
          const sx = cx + R * p[0], sy = cy - R * p[1];
          if (!pen) { ctx.moveTo(sx, sy); pen = true; }
          else ctx.lineTo(sx, sy);
        } else {
          pen = false;
        }
      }
      ctx.stroke();
    }
    for (let lon = -150; lon <= 180; lon += 30) {
      ctx.beginPath();
      let pen = false;
      for (let lat = -84; lat <= 84; lat += 6) {
        const p = projectPt(lon, lat, cam.lon, cam.lat);
        if (p[2] >= 0) {
          const sx = cx + R * p[0], sy = cy - R * p[1];
          if (!pen) { ctx.moveTo(sx, sy); pen = true; }
          else ctx.lineTo(sx, sy);
        } else {
          pen = false;
        }
      }
      ctx.stroke();
    }

    // D3-Clipped Continent Polygons + Glowing Coastlines
    const allSegs = [];
    ctx.fillStyle = COL.landFill;
    for (let ri = 0; ri < SIM.cfg.land.length; ri++) {
      const res = clipRing(SIM.cfg.land[ri], cam.lon, cam.lat, cx, cy, R);
      for (let pi = 0; pi < res.polys.length; pi++) {
        const poly = res.polys[pi];
        ctx.beginPath();
        ctx.moveTo(poly[0][0], poly[0][1]);
        for (let k = 1; k < poly.length; k++) ctx.lineTo(poly[k][0], poly[k][1]);
        ctx.closePath();
        ctx.fill();
      }
      for (let si = 0; si < res.segs.length; si++) allSegs.push(res.segs[si]);
    }
    for (let ri = 0; ri < SIM.cfg.coastOnly.length; ri++) {
      const segs = clipCoastSegments(SIM.cfg.coastOnly[ri], cam.lon, cam.lat, cx, cy, R);
      for (let si = 0; si < segs.length; si++) allSegs.push(segs[si]);
    }
    ctx.strokeStyle = COL.coastStroke;
    ctx.lineWidth = 1.65;
    for (let si = 0; si < allSegs.length; si++) {
      const s = allSegs[si];
      if (s.length < 2) continue;
      ctx.beginPath();
      ctx.moveTo(s[0][0], s[0][1]);
      for (let k = 1; k < s.length; k++) ctx.lineTo(s[k][0], s[k][1]);
      ctx.stroke();
    }

    // Spherical Limb Vignette
    const rimV = ctx.createRadialGradient(cx - R * 0.16, cy - R * 0.18, R * 0.55, cx, cy, R);
    rimV.addColorStop(0, "rgba(0,0,0,0)");
    rimV.addColorStop(1, "rgba(3, 7, 18, 0.58)");
    ctx.fillStyle = rimV;
    ctx.fillRect(cx - R, cy - R, R * 2, R * 2);
    ctx.restore(); // end globe disk clip

    // Outer Globe Crisp Fresnel Rim
    ctx.strokeStyle = "rgba(96, 184, 255, 0.62)";
    ctx.lineWidth = 2.6;
    ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();

    // 3. Evaluate Active Cities at current year `yr`
    const active = [];
    for (let i = 0; i < SIM.cityList.length; i++) {
      const cObj = SIM.cityList[i];
      const pop = cityPopAt(cObj, yr);
      if (pop <= 0.04) continue;
      active.push({
        city: cObj.city,
        country: cObj.country,
        lat: cObj.lat,
        lon: cObj.lon,
        pop,
      });
    }
    active.sort((a, b) => b.pop - a.pop);

    // Project cities & build spire vectors (drawn back-to-front by z)
    const maxBeamH = SIM.maxBeamH || 185;
    const projected = [];
    for (let i = 0; i < active.length; i++) {
      const it = active[i];
      const rank = i + 1;
      const p3 = projectPt(it.lon, it.lat, cam.lon, cam.lat);
      if (p3[2] < -0.02) continue;

      const displayPop = it.pop;
      const isMask = false;

      const lenNorm = Math.pow(clamp(displayPop / scaleRefM, 0.03, 1.15), 0.85);
      // Foreshorten lightly at extreme limb while preserving tall upward relief
      const beamH = (22 + maxBeamH * lenNorm) * (0.50 + 0.50 * clamp(p3[2]));
      const bx = cx + R * p3[0];
      const by = cy - R * p3[1];
      const nx = p3[0], ny = -p3[1];
      // Blend outward radial vector with upward lift so towers near center rise visibly without stretching across continents
      let dirX = nx * 0.65;
      let dirY = ny * 0.65 - 0.45 * clamp(p3[2]);
      const dm = Math.hypot(dirX, dirY) || 1;
      dirX /= dm; dirY /= dm;

      const tx = bx + dirX * beamH;
      const ty = by + dirY * beamH;
      const isCrown = coldMask ? (it.city === "Tokyo") : (rank === 1);
      const col = isMask
        ? { base: "#5e749e", cap: "#a8bde2", glow: "rgba(110,145,200,0.28)" }
        : cityColor(it.city, yr, isCrown ? 1 : (rank === 1 ? 2 : rank), t);

      projected.push({
        city: it.city,
        country: it.country,
        rank,
        pop: it.pop,
        displayPop,
        z: p3[2],
        bx, by, tx, ty, dirX, dirY,
        beamH,
        col,
        isCrown,
        isMask,
      });
    }
    projected.sort((a, b) => a.z - b.z);

    // Draw Spires + Surface Glow Pools
    for (let i = 0; i < projected.length; i++) {
      const sp = projected[i];
      const visA = clamp((sp.z + 0.02) / 0.14);
      ctx.save();
      ctx.globalAlpha = visA;

      // Glowing base city-light pool on surface
      const poolR = sp.isCrown ? 28 : 18;
      const pg = ctx.createRadialGradient(sp.bx, sp.by, 1, sp.bx, sp.by, poolR);
      pg.addColorStop(0, sp.col.cap);
      pg.addColorStop(0.42, sp.col.glow);
      pg.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = pg;
      ctx.beginPath(); ctx.arc(sp.bx, sp.by, poolR, 0, Math.PI * 2); ctx.fill();

      // Volumetric tapered beam polygon
      const perpX = -sp.dirY, perpY = sp.dirX;
      const bw = sp.isCrown ? 8.5 : 5.5;
      const tw = sp.isCrown ? 2.6 : 1.6;
      const beamGrad = ctx.createLinearGradient(sp.bx, sp.by, sp.tx, sp.ty);
      beamGrad.addColorStop(0, sp.col.base);
      beamGrad.addColorStop(0.75, sp.col.cap);
      beamGrad.addColorStop(1, "#ffffff");

      ctx.fillStyle = beamGrad;
      ctx.beginPath();
      ctx.moveTo(sp.bx - perpX * bw, sp.by - perpY * bw);
      ctx.lineTo(sp.bx + perpX * bw, sp.by + perpY * bw);
      ctx.lineTo(sp.tx + perpX * tw, sp.ty + perpY * tw);
      ctx.lineTo(sp.tx - perpX * tw, sp.ty - perpY * tw);
      ctx.closePath();
      ctx.fill();

      // White-hot inner core line
      ctx.strokeStyle = "rgba(255,255,255,0.85)";
      ctx.lineWidth = sp.isCrown ? 2.6 : 1.5;
      ctx.beginPath(); ctx.moveTo(sp.bx, sp.by); ctx.lineTo(sp.tx, sp.ty); ctx.stroke();

      // Tip Sparkle Orb
      const orbR = sp.isCrown ? 11 : 6.5;
      const tg = ctx.createRadialGradient(sp.tx, sp.ty, 0.5, sp.tx, sp.ty, orbR * 2.2);
      tg.addColorStop(0, "#ffffff");
      tg.addColorStop(0.35, sp.col.cap);
      tg.addColorStop(0.7, sp.col.glow);
      tg.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = tg;
      ctx.beginPath(); ctx.arc(sp.tx, sp.ty, orbR * 2.2, 0, Math.PI * 2); ctx.fill();

      // Rising discrete light particles along top 5 visible spires
      if (sp.rank <= 6) {
        for (let k = 0; k < SIM.spireSparks.length; k++) {
          const pk = SIM.spireSparks[k];
          if (pk.slot !== (sp.rank - 1)) continue;
          const u = (pk.phase + t * pk.speed) % 1.0;
          const sx = lerp(sp.bx, sp.tx, u) + pk.jitterX * (1 - u);
          const sy = lerp(sp.by, sp.ty, u);
          ctx.fillStyle = sp.col.cap;
          ctx.globalAlpha = visA * (1 - u) * 0.9;
          ctx.beginPath(); ctx.arc(sx, sy, pk.sz, 0, Math.PI * 2); ctx.fill();
        }
      }

      // Cold-open Tokyo dashed "#1?" ring halo before Shatter #1
      if (sp.city === "Tokyo" && coldMask) {
        const pulse = 1 + 0.14 * Math.sin(t * 9.0);
        ctx.strokeStyle = COL.goldHi;
        ctx.lineWidth = 3;
        ctx.setLineDash([8, 6]);
        ctx.beginPath(); ctx.arc(sp.tx, sp.ty, 28 * pulse, 0, Math.PI * 2); ctx.stroke();
        ctx.setLineDash([]);
      }

      // 50M Breakthrough Orbital Ring around Dhaka before/during Shatter #3
      if (sp.city === "Dhaka" && t >= tr.t_2050_start && t < tr.t_50m_shatter) {
        const targetH = (22 + maxBeamH * Math.pow(clamp(50.0 / scaleRefM, 0.03, 1.15), 0.85)) * (0.50 + 0.50 * clamp(sp.z));
        const rx = sp.bx + sp.dirX * targetH;
        const ry = sp.by + sp.dirY * targetH;
        ctx.strokeStyle = COL.goldHi;
        ctx.lineWidth = 3;
        ctx.beginPath(); ctx.ellipse(rx, ry, 42, 16, -0.25, 0, Math.PI * 2); ctx.stroke();
        fillStrokeRRect(ctx, rx - 78, ry - 48, 156, 28, 8, "#0e162c", COL.goldHi, 2);
        ctx.fillStyle = COL.goldHi;
        ctx.font = `700 17px ${FONT_MONO}`;
        gAlignCenter(ctx);
        ctx.fillText("50M · 1ST EVER", rx, ry - 34);
      }

      // Shrinking Tokyo downward red embers (UN 2025 -> 2050)
      if (sp.city === "Tokyo" && t >= tr.t_dhaka_word) {
        for (let ek = 0; ek < SIM.shrinkEmbers.length; ek++) {
          const em = SIM.shrinkEmbers[ek];
          const u = (em.phase + t * 0.72) % 1.0;
          const ex = lerp(sp.tx, sp.bx, u) + em.dx * u;
          const ey = lerp(sp.ty, sp.by, u) + u * 18;
          ctx.fillStyle = COL.crimHi;
          ctx.globalAlpha = visA * (1 - u) * 0.92;
          ctx.beginPath(); ctx.arc(ex, ey, em.sz, 0, Math.PI * 2); ctx.fill();
        }
      }

      ctx.restore();
    }

    // 4. Golden Great-Circle Crown Arcs across transitions!
    const arcLinks = [
      { t0: tr.t_hangzhou, dur: 0.75, from: "Baghdad", to: "Hangzhou" },
      { t0: tr.t_beijing, dur: 0.75, from: "Hangzhou", to: "Beijing" },
      { t0: tr.t_london, dur: 0.95, from: "Beijing", to: "London" },
      { t0: tr.t_nyc, dur: 0.85, from: "London", to: "New York" },
      { t0: tr.t_tokyo_return + 0.15, dur: 1.05, from: "New York", to: "Tokyo" },
      { t0: tr.t_jakarta, dur: 0.65, from: "Tokyo", to: "Jakarta" },
      { t0: tr.t_50m_shatter - 0.15, dur: 0.75, from: "Jakarta", to: "Dhaka" },
    ];
    for (const al of arcLinks) {
      if (t < al.t0 || t > al.t0 + al.dur + 0.35) continue;
      const cA = SIM.cfg.cities[al.from], cB = SIM.cfg.cities[al.to];
      if (!cA || !cB) continue;
      const uHead = clamp((t - al.t0) / al.dur);
      const fadeOut = 1 - clamp((t - (al.t0 + al.dur)) / 0.35);
      const vA = unitWorldVec(cA.lon, cA.lat);
      const vB = unitWorldVec(cB.lon, cB.lat);
      const dot = clamp(vA[0]*vB[0] + vA[1]*vB[1] + vA[2]*vB[2], -0.999, 0.999);
      const omega = Math.acos(dot);

      ctx.save();
      ctx.globalAlpha = fadeOut;
      ctx.strokeStyle = COL.goldHi;
      ctx.lineWidth = 4.2;
      ctx.beginPath();
      let pen = false;
      let headPt = null;
      const steps = 34;
      const maxK = Math.max(1, Math.floor(steps * uHead));
      for (let k = 0; k <= maxK; k++) {
        const u = k / steps;
        const s0 = omega < 1e-4 ? 1 - u : Math.sin((1 - u) * omega) / Math.sin(omega);
        const s1 = omega < 1e-4 ? u : Math.sin(u * omega) / Math.sin(omega);
        const wx = s0 * vA[0] + s1 * vB[0];
        const wy = s0 * vA[1] + s1 * vB[1];
        const wz = s0 * vA[2] + s1 * vB[2];
        const rv = rotWorldVec([wx, wy, wz], cam.lon, cam.lat);
        const lift = 1 + 0.30 * Math.sin(Math.PI * u);
        if (rv[2] * lift > -0.15) {
          const sx = cx + R * rv[0] * lift;
          const sy = cy - R * rv[1] * lift;
          if (!pen) { ctx.moveTo(sx, sy); pen = true; }
          else ctx.lineTo(sx, sy);
          headPt = [sx, sy];
        } else {
          pen = false;
        }
      }
      ctx.stroke();

      if (headPt && uHead < 1.0) {
        const hg = ctx.createRadialGradient(headPt[0], headPt[1], 1, headPt[0], headPt[1], 18);
        hg.addColorStop(0, "#ffffff");
        hg.addColorStop(0.45, COL.goldHi);
        hg.addColorStop(1, "rgba(0,0,0,0)");
        ctx.fillStyle = hg;
        ctx.beginPath(); ctx.arc(headPt[0], headPt[1], 18, 0, Math.PI * 2); ctx.fill();
      }
      ctx.restore();
    }

    // 5. Shatter Shards + Radial Shockwaves
    for (let bi = 0; bi < SIM.bursts.length; bi++) {
      const shards = SIM.bursts[bi];
      const t0 = shards[0].t0;
      const age = t - t0;
      if (age < 0 || age > 0.98) continue;

      // Expanding Radial Shockwave Ring
      if (age < 0.48) {
        const u = age / 0.48;
        ctx.save();
        ctx.strokeStyle = bi === 2 ? COL.cyan : COL.goldHi;
        ctx.globalAlpha = (1 - u) * 0.88;
        ctx.lineWidth = 4.5 * (1 - u) + 1.5;
        ctx.beginPath(); ctx.arc(shards[0].cx, shards[0].cy, 22 + 230 * easeOutCubic(u), 0, Math.PI * 2); ctx.stroke();
        ctx.restore();
      }
      for (let i = 0; i < shards.length; i++) {
        const sd = shards[i];
        if (age > sd.dur) continue;
        const u = age / sd.dur;
        const sx = sd.cx + sd.vx * age;
        const sy = sd.cy + sd.vy * age + 180 * age * age;
        const rot = sd.rot0 + sd.vr * age;
        ctx.save();
        ctx.globalAlpha = 1 - u;
        ctx.translate(sx, sy); ctx.rotate(rot);
        ctx.fillStyle = sd.col;
        ctx.beginPath();
        ctx.moveTo(0, -sd.sz);
        ctx.lineTo(sd.sz * 0.72, sd.sz * 0.62);
        ctx.lineTo(-sd.sz * 0.65, sd.sz * 0.45);
        ctx.closePath();
        ctx.fill();
        ctx.restore();
      }
    }

    // 6. Floating Collision-Resolved Callout Pills (strictly clear of right rail x > 920)
    let visibleForLabels = projected
      .filter(p => {
        if (p.z <= 0.24) return false;
        if (coldMask) return p.city === "Tokyo" || p.city === "Jakarta" || p.city === "Dhaka";
        return p.isCrown || p.rank <= 4 || (t >= tr.t_un_shock && (p.city === "Dhaka" || p.city === "Jakarta" || p.city === "Tokyo" || p.city === "Karachi" || p.city === "Cairo"));
      })
      .sort((a, b) => b.displayPop - a.displayPop);
    if (t >= tr.t_2050_start) {
      const tokyoItem = visibleForLabels.find(p => p.city === "Tokyo");
      const others = visibleForLabels.filter(p => p.city !== "Tokyo").slice(0, tokyoItem ? 4 : 5);
      visibleForLabels = tokyoItem ? [...others, tokyoItem] : others;
    } else {
      visibleForLabels = visibleForLabels.slice(0, 5);
    }

    const pills = [];
    for (let i = 0; i < visibleForLabels.length; i++) {
      const p = visibleForLabels[i];
      let txt;
      if (p.isMask) txt = `${p.city.toUpperCase()} · ??`;
      else if (coldMask && p.city === "Tokyo") txt = "TOKYO · 33.4M · #1?";
      else if (p.city === "Dhaka" && t >= tr.t_dhaka_word && t < tr.t_2050_start) txt = `DHAKA · #9->#2 · ${p.pop.toFixed(1)}M`;
      else if (p.city === "Tokyo" && t >= tr.t_tokyo_shrink && t < tr.t_2050_start) txt = "TOKYO · #3 SHRINKING";
      else if (p.city === "New York" && t >= tr.t_ten && t < tr.t_tokyo_return) txt = `NEW YORK · ${p.pop.toFixed(1)}M · 1ST>10M`;
      else if (p.city === "Dhaka" && t >= tr.t_50m_shatter) txt = `DHAKA · ${p.pop.toFixed(1)}M · #${p.rank}`;
      else if (p.city === "Tokyo" && t >= tr.t_2050_start) txt = `TOKYO · #${p.rank} · ${p.pop.toFixed(1)}M`;
      else txt = `${p.city.toUpperCase()} · ${p.pop >= 5 ? p.pop.toFixed(1) : p.pop.toFixed(2)}M`;

      ctx.font = `700 ${p.isCrown ? 21 : 18}px ${FONT_SANS}`;
      const pw = ctx.measureText(txt).width + 24;
      const ph = p.isCrown ? 36 : 30;
      const px = clamp(p.tx - pw / 2 + p.dirX * 14, 48, 898 - pw);
      const py = clamp(p.ty - ph - 12, 300, 1320 - ph);
      pills.push({ p, txt, pw, ph, px, py, col: p.col.base });
    }
    // Two-pass greedy separation so zero city pills ever overlap!
    pills.sort((a, b) => a.py - b.py);
    for (let pass = 0; pass < 3; pass++) {
      for (let i = 0; i < pills.length; i++) {
        for (let j = i + 1; j < pills.length; j++) {
          const A = pills[i], B = pills[j];
          const xOverlap = !(A.px + A.pw + 8 < B.px || B.px + B.pw + 8 < A.px);
          const yOverlap = (B.py < A.py + A.ph + 6) && (A.py < B.py + B.ph + 6);
          if (xOverlap && yOverlap) {
            const push = (A.py + A.ph + 8) - B.py;
            B.py = clamp(B.py + push, 300, 1324 - B.ph);
          }
        }
      }
    }
    for (const pl of pills) {
      ctx.strokeStyle = pl.col;
      ctx.lineWidth = 1.6;
      ctx.globalAlpha = 0.72;
      ctx.beginPath();
      ctx.moveTo(pl.p.tx, pl.p.ty);
      ctx.lineTo(pl.px + pl.pw / 2, pl.py + pl.ph / 2);
      ctx.stroke();
      ctx.globalAlpha = 1.0;

      fillStrokeRRect(ctx, pl.px, pl.py, pl.pw, pl.ph, 10, "#0b1226", pl.col, pl.p.isCrown ? 2.6 : 1.8);
      ctx.fillStyle = pl.p.isCrown ? COL.goldHi : pl.col;
      ctx.font = `700 ${pl.p.isCrown ? 21 : 18}px ${FONT_SANS}`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      ctx.fillText(pl.txt, pl.px + pl.pw / 2, pl.py + pl.ph / 2 + 1);
    }

    // 8. Adaptive Spire Scale Badge (upper-left inside globe arena)
    fillStrokeRRect(ctx, 44, 280, 214, 48, 12, "rgba(11,17,36,0.88)", "#2e4270", 1.8);
    ctx.fillStyle = COL.dim;
    ctx.font = `700 13px ${FONT_MONO}`;
    ctx.textAlign = "left"; ctx.textBaseline = "middle";
    ctx.fillText("ADAPTIVE SPIRE SCALE", 58, 294);
    ctx.fillStyle = COL.cyan;
    ctx.font = `700 17px ${FONT_MONO}`;
    ctx.fillText(`FULL BEAM = ${scaleRefM >= 5 ? Math.round(scaleRefM) + "M" : scaleRefM.toFixed(1) + "M"}`, 58, 314);

    // 9. Chrome, Captions, Telemetry Card, Top-5/CTA Strip & Source Footer
    drawTopChrome(ctx);
    const sub = activeSubtitle(t);
    drawSubtitlePill(ctx, t, sub);
    drawHudCard(ctx, t, yr, active, scaleRefM);
    drawLeaderboardOrCta(ctx, t, yr, active);

    ctx.fillStyle = COL.dim;
    ctx.font = `700 16px ${FONT_MONO}`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText("Source: Chandler (1987) · Modelski (2003) · UN WUP 2025", 474, 1648);
  }

  function gAlignCenter(g) { g.textAlign = "center"; g.textBaseline = "middle"; }

  function activeSubtitle(t) {
    const subs = SIM.cfg.subtitles;
    for (let i = 0; i < subs.length; i++) {
      if (t >= subs[i].t0 && t < subs[i].t1) return subs[i];
    }
    return subs[subs.length - 1];
  }

  function renderScene(t) {
    const totalDur = SIM.tr.total_dur;
    const loopFade = SIM.cfg.loopFade || 0.45;
    if (frame0Canvas && t > totalDur - loopFade) {
      drawSceneCore(t);
      const u = easeInOutCubic((t - (totalDur - loopFade)) / loopFade);
      ctx.save();
      ctx.globalAlpha = u;
      ctx.drawImage(frame0Canvas, 0, 0);
      ctx.restore();
      return;
    }
    drawSceneCore(t);
  }

  window.captureFrame0 = function () {
    drawSceneCore(0);
    frame0Canvas = document.createElement("canvas");
    frame0Canvas.width = W;
    frame0Canvas.height = H;
    frame0Canvas.getContext("2d").drawImage(c, 0, 0);
  };

  window.renderFrameDataURL = function (fi, mime = "image/jpeg", q = 0.94) {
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
    ap.add_argument("--qa", default="", help="'auto' or comma-separated timestamps for QA PNGs only")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    print("[exp18] Loading Natural Earth land polygons & UN WUP 2025 + millennium dataset...")
    land_rings, coast_only = load_land_rings()
    years, cities = load_city_epochs()
    print(f"[exp18] Loaded {len(land_rings)} land rings (+{len(coast_only)} polar strips), {len(cities)} cities across {len(years)} epochs ({years[0]}..{years[-1]})")

    print("[exp18] Building +0% AndrewNeural voiceover + WordBoundary sync...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp18] Duration {total_dur:.2f}s ({total_frames} frames)")
    for bi, (b_t0, b_t1) in enumerate(beat_windows):
        bdur = max(0.01, b_t1 - b_t0)
        wc = sum(1 for w in NARRATION_BEATS[bi].split() if any(ch.isalnum() for ch in w))
        print(f"  Beat {bi}: {b_t0:.2f}s..{b_t1:.2f}s ({bdur:.2f}s, {wc} words, {wc / bdur * 60.0:.0f} wpm)")

    tr = build_triggers(beat_windows, beat_words, total_dur)

    qa_targets = {
        min(total_frames - 1, 2): "01_frame0.png",
        min(total_frames - 1, int(round((tr["t_baghdad"] + 0.30) * FPS))): "02_baghdad.png",
        min(total_frames - 1, int(round((tr["t_beijing"] + 0.30) * FPS))): "03_beijing.png",
        min(total_frames - 1, int(round((tr["t_hangzhou"] + 0.20) * FPS))): "04_asia_1300.png",
        min(total_frames - 1, int(round((tr["t_ten"] + 0.18) * FPS))): "05_west_nyc.png",
        min(total_frames - 1, int(round((tr["t_tokyo_word"] + 1.25) * FPS))): "06_tokyo_king.png",
        min(total_frames - 1, int(round((tr["t_tokyo_shrink"] + 0.25) * FPS))): "07_un2025_jakarta.png",
        min(total_frames - 1, int(round((tr["t_50m_shatter"] + 0.22) * FPS))): "08_2050_dhaka_50m.png",
        min(total_frames - 1, int(round((tr["t_cta"] + 1.15) * FPS))): "09_finale_cta.png",
        max(0, total_frames - 2): "10_loop_fade.png",
    }

    sim_cfg = {
        "fps": FPS,
        "totalFrames": total_frames,
        "loopFade": LOOP_FADE_S,
        "epochs": years,
        "tr": tr,
        "subtitles": subtitles,
        "land": land_rings,
        "coastOnly": coast_only,
        "cities": cities,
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
        page.evaluate("() => window.captureFrame0()")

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

        print("[exp18] Mixing 48 kHz stereo audio...")
        master_audio = synthesize_mix(voice, tr)
        pad = (-master_audio.shape[1]) % 1024
        if pad:
            master_audio = np.pad(master_audio, ((0, 0), (0, pad)))
        master_audio = np.nan_to_num(master_audio).astype(np.float32)

        peak = float(np.max(np.abs(master_audio)))
        rms_db = 20.0 * math.log10(max(1e-8, float(np.sqrt(np.mean(master_audio ** 2)))))
        print(f"[exp18] Audio stats: peak={peak:.3f}, RMS={rms_db:.1f} dBFS, samples={master_audio.shape[1]}")

        print(f"[exp18] Encoding 1080x1920 H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
        cont = av.open(str(OUT_VIDEO), mode="w")
        vs = cont.add_stream("libx264", rate=FPS)
        vs.width, vs.height, vs.pix_fmt = WIDTH, HEIGHT, "yuv420p"
        vs.options = {"crf": "18", "preset": "medium", "profile": "high"}
        as_ = cont.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
        as_.bit_rate = 192000

        for fi in range(total_frames):
            du = page.evaluate("fi => window.renderFrameDataURL(fi, 'image/jpeg', 0.94)", fi)
            rgb = data_url_to_rgb(du)
            if fi in qa_targets:
                Image.fromarray(rgb).save(QA_DIR / qa_targets[fi])
            vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
            for p in vs.encode(vf):
                cont.mux(p)
            if (fi + 1) % 180 == 0 or fi == total_frames - 1:
                print(f"  rendered {fi + 1}/{total_frames} frames")

        for p in vs.encode(None):
            cont.mux(p)

        for s0 in range(0, master_audio.shape[1], 1024):
            chunk = np.ascontiguousarray(master_audio[:, s0 : s0 + 1024])
            af = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
            af.sample_rate = SAMPLE_RATE
            af.pts = s0
            for p in as_.encode(af):
                cont.mux(p)
        for p in as_.encode(None):
            cont.mux(p)

        cont.close()
        browser.close()

    mb = OUT_VIDEO.stat().st_size / (1024 * 1024)
    print(f"[exp18] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
