#!/usr/bin/env python3
"""
EXPERIMENT #21 — "2026 Global Housing Shock: Years of Salary for 1 Home" [ep16, Instagram Track R&D]
1080x1920 @ 30fps | 48 kHz Stereo AAC | HTML5 Canvas 2D + Playwright + PyAV

Verified Primary Data (experiments/data/housing_affordability_2026.csv):
  - Demographia International Housing Affordability, 2026 Edition (Q3 2025, 96 major markets, 8 nations):
      * 3.0x & under = Affordable (1990s historical norm across AU/CA/IE/NZ/UK/US)
      * 0 of 96 major markets are Affordable in 2026 (best: Cleveland 3.1x, Pittsburgh 3.2x, Edmonton/St. Louis 3.6x)
      * 9.0x & over = Impossibly Unaffordable (11 of 96 markets)
      * Spotlight 5-Shaft Arena (Years of 100% gross median household income):
          1. New York (USA):     7.5x (US avg: 4.5x; San Jose 11.3x, LA 10.7x, SF 9.4x)
          2. London (UK):        8.5x (UK avg: 5.2x)
          3. Singapore (SGP):    4.3x (#25 overall, 90%+ homeownership, ~78% HDB flats — twist!)
          4. Vancouver (CAN):   10.8x (#5 worst globally; CA avg: 5.4x)
          5. Sydney (AUS):      14.0x (#2 worst globally — 4 of 5 Aussie cities >= 9x; AUS avg: 9.9x)
      * #1 Least Affordable Ceiling Laser: Hong Kong (HKG) = 14.1x (16th straight year)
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
DATA_CSV = ROOT / "experiments" / "data" / "housing_affordability_2026.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_global_housing_shock"
TTS_CACHE = OUT_DIR / "cache_global_housing_shock_tts"
OUT_VIDEO = OUT_DIR / "exp_global_housing_shock_v1.mp4"
LOOP_FADE_S = 0.0  # Hard seamless loop into Frame 0

NARRATION_BEATS = [
    "Could you buy a home with three years of pay?",
    "Thirty years ago, that was normal. Today, not one major city passes.",
    "New York now takes seven and a half years of full pay. London takes eight and a half.",
    "Then housing breaks completely. Vancouver smashes past ten years, right alongside LA and Silicon Valley.",
    "But the wildest shock is Australia. An entire continent, yet Sydney hit fourteen years, practically tying Hong Kong.",
    "So tiny islands must be doomed, right? Nope. Look at Singapore. Packed island, ninety percent own, just four years.",
    "How many years of pay is a home where you live? Drop your city and number below.",
]
BEAT_GAPS = [0.26, 0.28, 0.28, 0.28, 0.30, 0.30]
LEAD_IN_S = 0.08
TAIL_PAD_S = 0.85

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "3": ("3", "three"),
    "30": ("30", "thirty"),
    "7.5": ("7.5", "seven"),
    "8.5": ("8.5", "eight"),
    "10": ("10", "ten"),
    "14": ("14", "fourteen"),
    "90": ("90", "ninety"),
    "4": ("4", "four"),
}


# ---------------------------------------------------------------------------
# Data Loading & Strict CSV Verification
# ---------------------------------------------------------------------------
def load_housing_dataset() -> dict:
    thresholds: dict[str, float] = {}
    summary: dict[str, float] = {}
    national: dict[str, float] = {}
    cities: dict[str, dict] = {}

    with DATA_CSV.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rtype = row["record_type"].strip()
            key = row["key"].strip()
            val = float(row["median_multiple"])
            if rtype == "threshold":
                thresholds[key] = val
            elif rtype == "summary":
                summary[key] = val
            elif rtype == "national":
                national[key] = val
            elif rtype == "city":
                cities[key] = {
                    "code": key,
                    "name": row["label"].strip(),
                    "country": row["country"].strip(),
                    "multiple": val,
                    "note": row["rank_note"].strip(),
                }

    # Verify core primary numbers against CSV
    assert summary["total_markets"] == 96
    assert summary["affordable_count"] == 0
    assert summary["singapore_homeownership_pct"] == 90
    assert thresholds["affordable"] == 3.0
    assert thresholds["impossibly"] == 9.0
    assert cities["CLE"]["multiple"] == 3.1
    assert cities["NYC"]["multiple"] == 7.5
    assert cities["LON"]["multiple"] == 8.5
    assert cities["SGP"]["multiple"] == 4.3
    assert cities["VAN"]["multiple"] == 10.8
    assert cities["SYD"]["multiple"] == 14.0
    assert cities["HKG"]["multiple"] == 14.1

    shaft_order = ["NYC", "LON", "SGP", "VAN", "SYD"]
    shafts = [cities[k] for k in shaft_order]
    return {
        "thresholds": thresholds,
        "summary": summary,
        "national": national,
        "cities": cities,
        "shafts": shafts,
    }


# ---------------------------------------------------------------------------
# Edge-TTS WordBoundary Streaming & Silence Tightening (+0% Natural Pace)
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


def _tok_matches_ev(clean_tok: str, ev_txt: str) -> bool:
    if not clean_tok:
        return False
    if clean_tok in ev_txt or ev_txt in clean_tok:
        return True
    parts = [p for p in clean_tok.split("-") if p]
    if parts and parts[0] in ev_txt:
        return True
    aliases = NUM_ALIASES.get(clean_tok, ())
    return any(a == ev_txt or a in ev_txt.split() for a in aliases)


def build_voice_and_subtitles():
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips: list[np.ndarray] = []
    raw_words_per_beat: list[list[dict]] = []

    for idx, txt in enumerate(NARRATION_BEATS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|housing_shock_v1|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"hsbeat_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"hsbeat_{idx}_{h}.json"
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

    for b_idx, ((t0, t1), clip, txt, evs) in enumerate(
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
                if _tok_matches_ev(clean_tok, ev_txt):
                    ws_j = abs_words[j]["t0"]
                    we_j = abs_words[j]["t1"]
                    end_j = j
                    if "-" in clean_tok:
                        sub_parts = [p for p in clean_tok.split("-") if p]
                        while end_j + 1 < len(abs_words):
                            nxt = abs_words[end_j + 1]["text"].lower()
                            if any(sp == nxt or sp in nxt for sp in sub_parts[1:]):
                                end_j += 1
                                we_j = max(we_j, abs_words[end_j]["t1"])
                            else:
                                break
                    elif clean_tok in NUM_ALIASES:
                        al = NUM_ALIASES[clean_tok]
                        while end_j + 1 < len(abs_words):
                            nxt = abs_words[end_j + 1]["text"].lower()
                            if any(a == nxt or a in nxt.split("-") for a in al):
                                end_j += 1
                                we_j = max(we_j, abs_words[end_j]["t1"])
                            else:
                                break
                    mapped.append((tok, ws_j, we_j))
                    last_ev = ev_txt.split()[-1].strip(".,$")
                    if end_j > j or len(ev_txt.split()) == 1 or _tok_matches_ev(clean_tok, last_ev):
                        ei = end_j + 1
                    matched = True
                    break
            if not matched:
                prev_t = mapped[-1][2] if mapped else t0
                mapped.append((tok, prev_t, min(t1, prev_t + 0.20)))

        chunks: list[list[tuple[str, float, float]]] = []
        cur: list[tuple[str, float, float]] = []
        dangling = {"a", "an", "the", "on", "in", "at", "to", "of", "for", "then", "and", "or", "by", "from", "is", "was", "yet"}
        for item in mapped:
            tok = item[0]
            clean_cur = tok.lower().strip(".,:—?!-")
            if len(cur) >= 4 and clean_cur in dangling:
                chunks.append(cur)
                cur = []
            cur.append(item)
            if len(cur) >= 7 or (len(cur) >= 3 and tok.endswith((",", ".", ":", "?", "—"))):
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


def word_time(words: list[dict], needles: str | tuple[str, ...], fallback: float, min_t: float = -1.0) -> float:
    if isinstance(needles, str):
        needles = (needles,)
    for nl in needles:
        nll = nl.lower()
        for w in words:
            if w["t0"] < min_t:
                continue
            if nll in w["text"].lower():
                return float(w["t0"])
    return fallback


def build_triggers(beat_windows: list[tuple[float, float]], beat_words: list[list[dict]], total_dur: float) -> dict:
    bw = beat_windows
    b0, b1, b2, b3, b4, b5, b6 = beat_words

    # Beat 0: Hook (3 years of pay)
    t_3yr = word_time(b0, ("three", "3"), bw[0][0] + 1.25)

    # Beat 1: Zero major cities pass 3.0x
    t_zero_pass = word_time(b1, ("not", "one", "zero", "passes"), bw[1][0] + 1.85, min_t=bw[1][0] + 1.0)

    # Beat 2: NYC (7.5x) & London (8.5x)
    t_nyc_start = bw[2][0] - 0.15
    t_nyc_lock = word_time(b2, ("london", "eight"), bw[2][0] + 2.40, min_t=bw[2][0] + 1.50) - 0.12
    t_lon_lock = bw[2][1] + 0.05

    # Beat 3: Vancouver smashes 9.0x IMPOSSIBLE glass barrier -> 10.8x
    t_van_start = bw[3][0] - 0.15
    t_shatter_9x = word_time(b3, ("smashes", "past", "ten"), bw[3][0] + 1.65, min_t=bw[3][0] + 0.85)
    t_van_lock = bw[3][1] + 0.10

    # Beat 4: Sydney climbs to 14.0x against HK 14.1x laser
    t_syd_start = bw[4][0] - 0.15
    t_syd_14x = word_time(b4, ("fourteen", "14", "tying", "hong"), bw[4][0] + 2.85, min_t=bw[4][0] + 1.60)
    t_syd_lock = bw[4][1] + 0.08

    # Beat 5: Tiny island? Nope! Singapore holographic EXP ~14x? shatters -> 4.3x Gold
    t_sgp_pre = bw[5][0]
    t_sgp_shatter = word_time(b5, ("nope", "look", "singapore"), bw[5][0] + 1.45, min_t=bw[5][0] + 0.80)
    t_sgp_lock = min(bw[5][1] + 0.15, bw[6][0] - 0.05)

    # Beat 6: Personal 1-number CTA (keep final subtle drop/lock <= 3.0s from end)
    t_cta = bw[6][0] + 0.12
    t_drop_cta = word_time(b6, ("drop", "city", "below"), bw[6][0] + 1.65, min_t=t_cta + 0.60)

    tr = {
        "t_3yr": t_3yr,
        "t_zero_pass": t_zero_pass,
        "t_nyc_start": t_nyc_start,
        "t_nyc_lock": t_nyc_lock,
        "t_lon_lock": t_lon_lock,
        "t_van_start": t_van_start,
        "t_shatter_9x": t_shatter_9x,
        "t_van_lock": t_van_lock,
        "t_syd_start": t_syd_start,
        "t_syd_14x": t_syd_14x,
        "t_syd_lock": t_syd_lock,
        "t_sgp_pre": t_sgp_pre,
        "t_sgp_shatter": t_sgp_shatter,
        "t_sgp_lock": t_sgp_lock,
        "t_cta": t_cta,
        "t_drop_cta": t_drop_cta,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp21] Beat windows & WordBoundary events:")
    for idx, ((b0s, b1s), ws) in enumerate(zip(bw, beat_words)):
        wc = sum(1 for w in NARRATION_BEATS[idx].split() if any(ch.isalnum() for ch in w))
        wpm = wc / max(0.2, b1s - b0s) * 60.0
        sample_w = ", ".join(f"{w['text']}@{w['t0']:.2f}" for w in ws[:12])
        print(f"  Beat {idx} [{b0s:.2f}s -> {b1s:.2f}s] ({b1s-b0s:.2f}s, {wpm:.0f} wpm): {sample_w}")
    print("[exp21] Key triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:16s} = {v:.2f}s")
    print(f"[exp21] Final hold after t_drop_cta = {total_dur - t_drop_cta:.2f}s (must be <= 3.50s)")
    return tr


# ---------------------------------------------------------------------------
# Discrete Slab Physics Schedule (Pre-computed in Python for Audio + Canvas Parity)
# ---------------------------------------------------------------------------
def build_slab_schedule(tr: dict) -> list[dict]:
    """
    91 discrete physical Annual Paycheck Slabs (1 slab = 0.5 years of 100% salary):
      Col 0 NYC (7.5x): 15 slabs
      Col 1 LON (8.5x): 17 slabs
      Col 2 SGP (4.3x):  9 slabs (8 x 0.5x + 1 x 0.3x crown)
      Col 3 VAN (10.8x): 22 slabs (21 x 0.5x + 1 x 0.3x crown)
      Col 4 SYD (14.0x): 28 slabs
    Frame 0 (t=0.00s) is already alive: 3 base slabs settled + 5 mid-air falling slabs!
    """
    bw = tr["bw"]
    specs = [
        # (col_idx, count, top_frac, col_type, pre_settled, pre_midair_times, t_start, t_end)
        # NYC: 2 pre-settled, 1 midair at t=0, 3 more up to 3.0x by t_zero_pass, rest to 7.5x by t_nyc_lock
        (0, 15, 0.5, "nyc", 2, [0.16], tr["t_nyc_start"], tr["t_nyc_lock"]),
        # LON: 1 pre-settled, 1 midair at t=0, rest climbing to 8.5x by t_lon_lock
        (1, 17, 0.5, "lon", 1, [0.22], bw[1][0] + 0.45, tr["t_lon_lock"]),
        # SGP: drops fast right after holographic shatter in Beat 5 -> locks at 4.3x
        (2, 9, 0.3, "sgp", 0, [], tr["t_sgp_shatter"] + 0.14, tr["t_sgp_lock"]),
        # VAN: 1 pre-settled, 1 midair at t=0, steady rise through Beat 2 then rockets through 9x at t_shatter_9x -> 10.8x
        (3, 22, 0.3, "van", 1, [0.18], bw[1][0] + 0.85, tr["t_van_lock"]),
        # SYD: 1 pre-settled, 2 midair at t=0, climbs steadily then surges in Beat 4 up to 14.0x!
        (4, 28, 0.5, "syd", 1, [0.12, 0.25], bw[1][0] + 0.70, tr["t_syd_lock"]),
    ]

    slabs: list[dict] = []
    for col_idx, count, top_frac, ctype, pre_settled, pre_mid, t_start, t_end in specs:
        for idx in range(count):
            unit_h = top_frac if idx == count - 1 else 0.5
            cum_after = idx * 0.5 + unit_h
            cum_before = idx * 0.5
            drop_dur = 0.26 if ctype == "sgp" else 0.34

            if idx < pre_settled:
                # Settled before t=0 so base towers already exist on Frame 0
                land_t = -0.30 - (pre_settled - 1 - idx) * 0.18
                drop_t = land_t - drop_dur
            elif idx - pre_settled < len(pre_mid):
                # Actively mid-air falling on Frame 0 (t=0.00s)!
                land_t = pre_mid[idx - pre_settled]
                drop_t = land_t - drop_dur
            else:
                rem_idx = idx - pre_settled - len(pre_mid)
                rem_tot = max(1, count - pre_settled - len(pre_mid))
                frac = (rem_idx + 1) / rem_tot
                if ctype == "nyc" and idx < 6:
                    # Cross 3.0x by Beat 1 ("not one major city passes")
                    u = (idx - pre_settled - len(pre_mid) + 1) / max(1, 6 - pre_settled - len(pre_mid))
                    land_t = 0.75 + u * max(0.8, tr["t_zero_pass"] - 0.85)
                elif ctype == "van":
                    # First 17 slabs (to 8.5x) land before t_shatter_9x, slab 18 (9.0x) lands right on t_shatter_9x!
                    if idx <= 17:
                        u = rem_idx / max(1, 17 - pre_settled - len(pre_mid))
                        land_t = t_start + u * max(0.5, tr["t_shatter_9x"] - 0.10 - t_start)
                    elif idx == 18:
                        land_t = tr["t_shatter_9x"]
                    else:
                        u = (idx - 18) / max(1, count - 1 - 18)
                        land_t = tr["t_shatter_9x"] + 0.18 + u * max(0.35, t_end - (tr["t_shatter_9x"] + 0.22))
                elif ctype == "syd":
                    # First 16 slabs (to 8.0x) climb smoothly through Beats 1-3; last 12 surge in Beat 4 up to 14.0x
                    pivot = 16
                    if idx < pivot:
                        u = rem_idx / max(1, pivot - pre_settled - len(pre_mid))
                        land_t = t_start + u * max(0.8, tr["t_syd_start"] - 0.10 - t_start)
                    else:
                        u = (idx - pivot + 1) / max(1, count - pivot)
                        land_t = tr["t_syd_start"] + 0.10 + u * max(0.6, tr["t_syd_14x"] + 0.25 - (tr["t_syd_start"] + 0.10))
                else:
                    land_t = t_start + frac * max(0.3, t_end - t_start)
                drop_t = land_t - drop_dur

            slabs.append({
                "col": col_idx,
                "idx": idx,
                "unit_h": unit_h,
                "cum_before": round(cum_before, 2),
                "cum_after": round(cum_after, 2),
                "drop_t": round(drop_t, 4),
                "land_t": round(land_t, 4),
            })
    return slabs


# ---------------------------------------------------------------------------
# 48 kHz Stereo Audio Mix (Original Synth Tension Bed + Wide Ducking + SFX)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict, slabs: list[dict]) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Minor-key architectural tension progression (Cm -> Abmaj7 -> Fm9 -> Gsus4)
    bar = (t % 8.0)
    root_f = np.select(
        [bar < 2.0, bar < 4.0, bar < 6.0],
        [65.41, 103.83, 87.31],
        default=98.00,
    )
    mid_f = np.select(
        [bar < 2.0, bar < 4.0, bar < 6.0],
        [196.00, 207.65, 174.61],
        default=196.00,
    )
    hi_f = np.select(
        [bar < 2.0, bar < 4.0, bar < 6.0],
        [311.13, 261.63, 261.63],
        default=293.66,
    )

    ph_bass = 2.0 * math.pi * np.cumsum(root_f) / SAMPLE_RATE
    bass = 0.28 * np.sin(ph_bass) + 0.08 * np.sin(2.0 * ph_bass)
    # 112 BPM crisp kinetic pulse
    pulse = 0.58 + 0.42 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (112.0 / 60.0) * t))

    ph_mid = 2.0 * math.pi * np.cumsum(mid_f) / SAMPLE_RATE
    ph_hi = 2.0 * math.pi * np.cumsum(hi_f) / SAMPLE_RATE
    pad_l = 0.085 * np.sin(ph_mid + 0.18 * np.sin(2.0 * math.pi * 0.30 * t)) + 0.052 * np.sin(ph_hi)
    pad_r = 0.085 * np.sin(ph_hi - 0.18 * np.sin(2.0 * math.pi * 0.30 * t)) + 0.052 * np.sin(ph_mid)

    # Bright gold-shift lift when Singapore reveals 4.3x
    lift = np.where(t >= tr["t_sgp_shatter"], 1.12, 0.96).astype(np.float32)
    music = np.vstack([
        (bass * pulse * lift + pad_l).astype(np.float32),
        (bass * pulse * lift + pad_r).astype(np.float32),
    ])

    # Wide 0.75s anti-pumping ducking envelope
    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    ker = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, ker, mode="same")
    duck = np.where(smooth_v > 0.012, 0.082, 0.195).astype(np.float32)
    music *= np.convolve(duck, ker, mode="same")

    sfx = np.zeros_like(voice)

    def put(i0: int, w: np.ndarray, pan: float = 0.5):
        ln = len(w)
        if i0 < 0 or i0 + ln >= n:
            return
        sfx[0, i0 : i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (w * pan).astype(np.float32)

    def tone(ts: float, f: float, amp: float, pan: float = 0.5, dur: float = 0.12, decay: float = 24.0):
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.28 * amp * np.sin(3.0 * math.pi * f * lt)) * np.exp(-lt * decay)
        put(int(ts * SAMPLE_RATE), w.astype(np.float32), pan)

    def shatter(ts: float, seed: int = 90, amp: float = 1.0, pan: float = 0.65):
        dur = 0.36
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 115.0 * ((34.0 / 115.0) ** (lt / dur))
        sub = 0.24 * amp * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 10.5)
        nz = np.random.RandomState(seed).normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(nz, prepend=nz[0])
        glass = (
            0.090 * hp
            + 0.060 * np.sin(2.0 * math.pi * 2450.0 * lt)
            + 0.048 * np.sin(2.0 * math.pi * 3340.0 * lt)
            + 0.036 * np.sin(2.0 * math.pi * 4210.0 * lt)
        ) * amp * np.exp(-lt * 13.0)
        put(int(ts * SAMPLE_RATE), (sub + glass).astype(np.float32), pan)

    # Stereo-panned discrete slab thuds/clinks synced directly to slab land_t!
    col_pans = [0.22, 0.36, 0.50, 0.66, 0.80]
    penta = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25, 587.33, 659.25]
    for sl in slabs:
        lt = sl["land_t"]
        if lt <= 0.02 or lt >= tr["total_dur"] - 0.15:
            continue
        c = sl["col"]
        f_note = penta[(sl["idx"] + c) % len(penta)] * (1.25 if c == 2 else 1.0)
        amp = 0.030 if c == 2 else 0.020
        tone(lt, f_note, amp=amp, pan=col_pans[c], dur=0.085, decay=36.0)

    # 3.0x "0 / 96 PASS" stamp alert
    tone(tr["t_zero_pass"], 220.0, 0.055, 0.45, dur=0.20, decay=14.0)
    tone(tr["t_zero_pass"] + 0.06, 196.0, 0.050, 0.45, dur=0.22, decay=13.0)

    # 9.0x IMPOSSIBLE glass shatter on Vancouver
    shatter(tr["t_shatter_9x"], seed=90, amp=1.02, pan=0.66)

    # Sydney 14.0x high-tension spark chime near 14.1x laser
    tone(tr["t_syd_14x"], 880.0, 0.050, 0.80, dur=0.22, decay=14.0)
    tone(tr["t_syd_14x"] + 0.05, 1174.66, 0.044, 0.80, dur=0.22, decay=14.0)

    # Singapore holographic shatter -> 24K Gold victory chord!
    shatter(tr["t_sgp_shatter"], seed=43, amp=0.98, pan=0.50)
    tone(tr["t_sgp_lock"], 783.99, 0.056, 0.50, dur=0.32, decay=8.5)
    tone(tr["t_sgp_lock"] + 0.05, 1046.50, 0.052, 0.50, dur=0.34, decay=8.0)

    # Finale CTA chime
    tone(tr["t_drop_cta"], 783.99, 0.048, 0.50, dur=0.28, decay=9.5)

    fo = min(int(0.40 * SAMPLE_RATE), n)
    music[:, -fo:] *= np.linspace(1.0, 0.30, fo, dtype=np.float32)

    mixed = np.nan_to_num(np.tanh((voice * 1.32 + music + sfx) * 1.56)).astype(np.float32)
    return mixed


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D — Unified 5-Shaft Salary-Stacking Arena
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
  html, body { width: 1080px; height: 1920px; overflow: hidden; background: #070a14; }
  canvas { display: block; width: 1080px; height: 1920px; }
</style>
</head>
<body>
<canvas id="c" width="1080" height="1920"></canvas>
<script>
(() => {
  const W = 1080, H = 1920;
  const c = document.getElementById("c");
  const ctx = c.getContext("2d");

  const FONT_SANS = '"LibSans", "Liberation Sans", sans-serif';
  const FONT_MONO = '"LibMono", "Liberation Mono", monospace';

  const COL = {
    bgTop: "#060914",
    bgBot: "#0c1226",
    panel: "#0b1123",
    stroke: "#26375d",
    white: "#f8faff",
    soft: "#bccae6",
    dim: "#7a8db5",
    gold: "#ffd63e",
    goldHi: "#fff3b0",
    goldLo: "#9c6a06",
    crim: "#ff3b5c",
    crimHi: "#ff99ab",
    crimLo: "#82102a",
    cyan: "#38eff0",
    cyanLo: "#0c5e68",
    mint: "#22e584",
    mintLo: "#0e5c39",
    amber: "#ff9b3d",
  };

  // Strict IG/YT right-rail & bottom UI safe spine (x: 46..906, y <= 1620)
  const SPINE = { x: 46, w: 860, r: 906, cx: 476 };
  const ARENA = { x: 46, y: 312, w: 860, h: 1134, r: 906, b: 1446 };
  const FLOOR_Y = 1358;
  const CEIL_Y = 338;
  const PX_PER_X = 68.0; // (1358 - 338) / 15.0 = 68.0 px per 1.0x salary year

  const SHAFTS_META = [
    { code: "NYC", city: "NEW YORK", country: "US", x: 46,  w: 156, cx: 124, mult: 7.5,  pal: "amber" },
    { code: "LON", city: "LONDON",   country: "UK", x: 222, w: 156, cx: 300, mult: 8.5,  pal: "crim"  },
    { code: "SGP", city: "SINGAPORE",country: "SG", x: 398, w: 156, cx: 476, mult: 4.3,  pal: "gold"  },
    { code: "VAN", city: "VANCOUVER",country: "CA", x: 574, w: 156, cx: 652, mult: 10.8, pal: "crimHi"},
    { code: "SYD", city: "SYDNEY",   country: "AU", x: 750, w: 156, cx: 828, mult: 14.0, pal: "crim"  },
  ];

  function yForX(mult) {
    return FLOOR_Y - mult * PX_PER_X;
  }

  function clamp(v, a = 0, b = 1) { return v < a ? a : (v > b ? b : v); }
  function lerp(a, b, t) { return a + (b - a) * clamp(t); }
  function easeOutCubic(u) { u = clamp(u); return 1 - Math.pow(1 - u, 3); }
  function easeInCubic(u) { u = clamp(u); return u * u * u; }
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

  // Vector Flags (Zero Unicode/emoji glyphs)
  function drawVectorFlag(g, code, cx, cy, fw = 32, fh = 21) {
    const x = cx - fw / 2, y = cy - fh / 2;
    g.save();
    rrectPath(g, x, y, fw, fh, 3);
    g.clip();
    if (code === "US") {
      for (let i = 0; i < 7; i++) {
        g.fillStyle = i % 2 === 0 ? "#e63950" : "#f8fafc";
        g.fillRect(x, y + (i * fh) / 7, fw, fh / 7 + 0.5);
      }
      g.fillStyle = "#1d4ed8";
      g.fillRect(x, y, fw * 0.45, fh * 0.56);
    } else if (code === "UK") {
      g.fillStyle = "#1e3a8a";
      g.fillRect(x, y, fw, fh);
      g.strokeStyle = "#ffffff"; g.lineWidth = 4.2;
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + fw, y + fh); g.moveTo(x + fw, y); g.lineTo(x, y + fh); g.stroke();
      g.strokeStyle = "#ef4444"; g.lineWidth = 2.0;
      g.beginPath(); g.moveTo(x, y); g.lineTo(x + fw, y + fh); g.moveTo(x + fw, y); g.lineTo(x, y + fh); g.stroke();
      g.fillStyle = "#ffffff";
      g.fillRect(x + fw * 0.38, y, fw * 0.24, fh);
      g.fillRect(x, y + fh * 0.34, fw, fh * 0.32);
      g.fillStyle = "#dc2626";
      g.fillRect(x + fw * 0.43, y, fw * 0.14, fh);
      g.fillRect(x, y + fh * 0.40, fw, fh * 0.20);
    } else if (code === "SG") {
      g.fillStyle = "#ef4444"; g.fillRect(x, y, fw, fh * 0.5);
      g.fillStyle = "#ffffff"; g.fillRect(x, y + fh * 0.5, fw, fh * 0.5);
      g.fillStyle = "#ffffff";
      g.beginPath(); g.arc(x + fw * 0.26, y + fh * 0.26, fh * 0.16, 0, Math.PI * 2); g.fill();
      g.fillStyle = "#ef4444";
      g.beginPath(); g.arc(x + fw * 0.31, y + fh * 0.26, fh * 0.13, 0, Math.PI * 2); g.fill();
    } else if (code === "CA") {
      g.fillStyle = "#dc2626"; g.fillRect(x, y, fw * 0.26, fh); g.fillRect(x + fw * 0.74, y, fw * 0.26, fh);
      g.fillStyle = "#ffffff"; g.fillRect(x + fw * 0.26, y, fw * 0.48, fh);
      g.fillStyle = "#dc2626";
      g.beginPath();
      g.moveTo(cx, y + 4); g.lineTo(cx + 4, cy); g.lineTo(cx, cy + 5); g.lineTo(cx - 4, cy);
      g.closePath(); g.fill();
    } else if (code === "AU") {
      g.fillStyle = "#172554"; g.fillRect(x, y, fw, fh);
      g.fillStyle = "#ffffff";
      g.fillRect(x + fw * 0.18, y, fw * 0.08, fh * 0.5);
      g.fillRect(x, y + fh * 0.20, fw * 0.44, fh * 0.10);
      g.fillStyle = "#ef4444";
      g.fillRect(x + fw * 0.20, y, fw * 0.04, fh * 0.5);
      g.fillRect(x, y + fh * 0.22, fw * 0.44, fh * 0.06);
      g.fillStyle = "#ffffff";
      for (const [sx, sy, sr] of [[0.72, 0.25, 1.5], [0.85, 0.45, 1.5], [0.74, 0.68, 1.5], [0.62, 0.48, 1.4], [0.24, 0.75, 2.0]]) {
        g.beginPath(); g.arc(x + fw * sx, y + fh * sy, sr, 0, Math.PI * 2); g.fill();
      }
    }
    g.restore();
    rrectPath(g, x, y, fw, fh, 3);
    g.strokeStyle = "#475569"; g.lineWidth = 1.2; g.stroke();
  }

  let SIM = null;
  let frame0Canvas = null;

  function buildSimData(cfg) {
    const rng = mulberry32(20261211);
    const stars = [];
    for (let i = 0; i < 80; i++) {
      stars.push({
        x: rng() * W,
        y: rng() * H,
        r: 0.9 + rng() * 1.8,
        ph: rng() * 6.28,
        sp: 9 + rng() * 14,
      });
    }

    const tr = cfg.triggers;

    function makeShards(tStart, x0, x1, y0, y1, count, seedBase, palette) {
      const r2 = mulberry32(seedBase);
      const out = [];
      for (let i = 0; i < count; i++) {
        const cx = lerp(x0, x1, r2());
        const cy = lerp(y0, y1, r2());
        const ang = (i / count) * Math.PI * 2 + (r2() - 0.5) * 0.45;
        const spd = 160 + r2() * 340;
        out.push({
          tStart,
          cx,
          cy,
          vx: Math.cos(ang) * spd,
          vy: Math.sin(ang) * spd - 110,
          rot0: r2() * 6.28,
          vrot: (r2() - 0.5) * 15,
          sz: 5.5 + r2() * 7.5,
          col: palette[i % palette.length],
        });
      }
      return out;
    }

    // 48 sub-stepped 240 Hz shards when Vancouver smashes 9.0x IMPOSSIBLE barrier
    const y9 = yForX(9.0);
    const shards9x = makeShards(
      tr.t_shatter_9x,
      574, 730, y9 - 10, y9 + 10,
      48, 900,
      [COL.cyan, COL.crim, COL.white, COL.gold]
    );

    // 44 shards when Singapore's holographic EXP ~14x? shatters on "Nope."
    const shardsSgp = makeShards(
      tr.t_sgp_shatter,
      404, 548, yForX(13.5), yForX(4.8),
      44, 430,
      [COL.cyan, COL.gold, COL.white]
    );

    // Subtle spark embers near Sydney 14.0x & HK 14.1x laser
    const sydSparks = [];
    const r3 = mulberry32(141);
    for (let i = 0; i < 24; i++) {
      sydSparks.push({
        phase: r3() * 2.0,
        dx: (r3() - 0.5) * 140,
        vy: -25 - r3() * 55,
        sz: 2.0 + r3() * 2.6,
      });
    }

    SIM = {
      cfg,
      tr,
      slabs: cfg.slabs,
      subtitles: cfg.subtitles,
      stars,
      shards: [...shards9x, ...shardsSgp],
      sydSparks,
    };
  }

  function slabColors(colIdx, cumAfter) {
    if (colIdx === 2) {
      // Singapore = 24K Gold
      return { top: COL.goldHi, face: COL.gold, edge: COL.goldLo, glow: "rgba(255,214,62,0.45)" };
    }
    if (cumAfter > 9.0) {
      return { top: COL.crimHi, face: COL.crim, edge: COL.crimLo, glow: "rgba(255,59,92,0.45)" };
    }
    if (cumAfter > 5.0) {
      return { top: "#ffbe76", face: "#ff7f3f", edge: "#963315", glow: "rgba(255,127,63,0.35)" };
    }
    return { top: "#ffeaa7", face: "#f5b727", edge: "#8e6208", glow: "rgba(245,183,39,0.30)" };
  }

  function drawTopHeader(g, t) {
    const tr = SIM.tr;
    // Top 3-color brand bar
    g.fillStyle = COL.gold; g.fillRect(0, 0, W / 3, 8);
    g.fillStyle = COL.cyan; g.fillRect(W / 3, 0, W / 3, 8);
    g.fillStyle = COL.crim; g.fillRect((2 * W) / 3, 0, W / 3, 8);

    const cx = SPINE.cx;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.soft;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("MOVINGDATA  ·  YEARS OF SALARY TO BUY 1 HOME", cx, 44);

    // Kicker Pill
    fillStrokeRRect(g, cx - 235, 72, 470, 38, 19, "#0c142a", "#2e4472", 1.8);
    g.fillStyle = COL.cyan;
    g.font = `700 19px ${FONT_MONO}`;
    g.fillText("DEMOGRAPHIA 2026 · 96 MAJOR CITIES", cx, 91);

    // Giant 2-Tier Stat: 3 YRS vs 14 YRS
    const yStat = 166;
    const s1 = "3 YRS", s2 = " vs ", s3 = "14 YRS";
    g.font = `700 84px ${FONT_SANS}`;
    const w1 = g.measureText(s1).width;
    g.font = `700 54px ${FONT_SANS}`;
    const w2 = g.measureText(s2).width;
    g.font = `700 84px ${FONT_SANS}`;
    const w3 = g.measureText(s3).width;
    const tot = w1 + w2 + w3;
    let xCur = cx - tot / 2;

    g.textAlign = "left";
    g.fillStyle = COL.gold;
    g.font = `700 84px ${FONT_SANS}`;
    g.fillText(s1, xCur, yStat);
    xCur += w1;

    g.fillStyle = "#94a3b8";
    g.font = `700 54px ${FONT_SANS}`;
    g.fillText(s2, xCur, yStat + 6);
    xCur += w2;

    g.fillStyle = COL.crim;
    g.font = `700 84px ${FONT_SANS}`;
    g.fillText(s3, xCur, yStat);

    // Dynamic Status Sub-Line Pill (y = 228..284)
    let subTxt = "0 OF 96 CITIES ARE AFFORDABLE";
    let subCol = COL.white;
    let subBg = "#271022";
    let subBorder = COL.crim;

    if (t >= tr.t_cta) {
      subTxt = "HOW MANY YEARS WHERE YOU LIVE?";
      subCol = COL.gold; subBg = "#0c1c36"; subBorder = COL.gold;
    } else if (t >= tr.t_sgp_shatter) {
      subTxt = "SINGAPORE: 4.3x · 90%+ OWN (HDB)";
      subCol = COL.gold; subBg = "#261d0a"; subBorder = COL.gold;
    } else if (t >= tr.t_syd_start) {
      subTxt = "AUSTRALIA: 4 OF 5 CITIES 9x+ (SYDNEY 14.0x)";
      subCol = COL.crimHi; subBg = "#2a0e1b"; subBorder = COL.crim;
    } else if (t >= tr.t_van_start) {
      subTxt = "SAN JOSE 11.3x · VANCOUVER 10.8x · LA 10.7x";
      subCol = COL.cyan; subBg = "#0b1c2d"; subBorder = COL.cyan;
    } else if (t >= tr.t_nyc_start) {
      subTxt = "US AVG 4.5x (NYC 7.5x) · UK AVG 5.2x (LON 8.5x)";
      subCol = COL.amber; subBg = "#22160c"; subBorder = COL.amber;
    } else if (t >= tr.t_zero_pass) {
      subTxt = "0 / 96 PASS 3x NORM · BEST: CLEVELAND 3.1x";
      subCol = COL.crimHi; subBg = "#2c0f1d"; subBorder = COL.crim;
    }

    fillStrokeRRect(g, SPINE.x, 228, SPINE.w, 54, 16, subBg, subBorder, 2.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = subCol;
    g.font = `700 ${fitTextSize(g, subTxt, FONT_MONO, SPINE.w - 36, 25, 16)}px ${FONT_MONO}`;
    g.fillText(subTxt, cx, 255);
  }

  function drawArena(g, t) {
    const tr = SIM.tr;

    // Unified dark obsidian arena card
    fillStrokeRRect(g, ARENA.x, ARENA.y, ARENA.w, ARENA.h, 24, "#080e1f", "#24355a", 2.2);

    // Subtle horizontal scale guides inside arena (3x, 6x, 9x, 12x, 14.1x)
    for (const m of [3, 6, 9, 12]) {
      const yy = yForX(m);
      g.strokeStyle = "rgba(100,130,190,0.12)";
      g.lineWidth = 1.2;
      g.beginPath(); g.moveTo(ARENA.x + 12, yy); g.lineTo(ARENA.r - 12, yy); g.stroke();
    }

    // 5 vertical glass shafts
    for (let ci = 0; ci < 5; ci++) {
      const sm = SHAFTS_META[ci];
      const isHeroSgp = ci === 2 && t >= tr.t_sgp_shatter;
      const isActive =
        (ci === 0 && t >= tr.t_nyc_start && t < tr.t_van_start) ||
        (ci === 1 && t >= tr.t_nyc_lock && t < tr.t_van_start) ||
        (ci === 2 && t >= tr.t_sgp_shatter) ||
        (ci === 3 && t >= tr.t_van_start && t < tr.t_syd_start) ||
        (ci === 4 && t >= tr.t_syd_start && t < tr.t_sgp_pre);

      const strokeCol = isHeroSgp ? COL.gold : (isActive ? COL.cyan : "#1e2e52");
      const lw = (isHeroSgp || isActive) ? 2.6 : 1.5;
      fillStrokeRRect(g, sm.x, CEIL_Y, sm.w, FLOOR_Y - CEIL_Y, 12, "rgba(11,18,38,0.68)", strokeCol, lw);

      // Subtle inner glass reflection streak
      g.fillStyle = "rgba(255,255,255,0.03)";
      g.fillRect(sm.x + 8, CEIL_Y + 8, 12, FLOOR_Y - CEIL_Y - 16);
    }

    // Singapore Holographic "EXP ~14x?" Ghost Skyline (Frame 0 -> Beat 5 shatter)
    if (t < tr.t_sgp_shatter) {
      const sm = SHAFTS_META[2];
      const yTopH = yForX(14.0);
      const pulse = 0.45 + 0.35 * Math.sin(t * 5.2);
      g.save();
      // Sweep up smoothly in 0.0..0.4s so Frame 0 already shows holographic structure
      const sweepU = t === 0 ? 0.65 : clamp(0.65 + 0.35 * easeOutCubic(t / 0.40));
      const yCur = lerp(FLOOR_Y, yTopH, sweepU);

      g.fillStyle = `rgba(56,239,240,${(0.08 + 0.05 * pulse).toFixed(2)})`;
      g.fillRect(sm.x + 8, yCur, sm.w - 16, FLOOR_Y - yCur);
      g.setLineDash([10, 7]);
      g.strokeStyle = `rgba(56,239,240,${(0.65 + 0.30 * pulse).toFixed(2)})`;
      g.lineWidth = 2.6;
      g.strokeRect(sm.x + 8, yCur, sm.w - 16, FLOOR_Y - yCur);
      g.setLineDash([]);

      // Holographic "EXP ~14x?" tag near top of Singapore ghost shaft
      fillStrokeRRect(g, sm.cx - 68, yCur + 14, 136, 54, 10, "rgba(8,22,40,0.92)", COL.cyan, 1.8);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyan;
      g.font = `700 22px ${FONT_MONO}`;
      g.fillText("EXP ~14x?", sm.cx, yCur + 32);
      g.fillStyle = COL.soft;
      g.font = `700 13px ${FONT_MONO}`;
      g.fillText("TINY ISLAND", sm.cx, yCur + 54);
      g.restore();
    }

    // Render all 91 discrete falling/bouncing slabs & track landed top per shaft
    const landedTop = [0.0, 0.0, 0.0, 0.0, 0.0];
    for (const sl of SIM.slabs) {
      if (t < sl.drop_t) continue;
      const sm = SHAFTS_META[sl.col];
      const hPx = sl.unit_h * PX_PER_X - 3.0;
      const yFinal = yForX(sl.cum_after) + 1.5;

      let yDraw = yFinal;
      let squashY = 1.0;
      let isLanded = false;
      if (t >= sl.land_t) {
        isLanded = true;
        landedTop[sl.col] = Math.max(landedTop[sl.col], sl.cum_after);
        const dt = t - sl.land_t;
        if (dt < 0.14) {
          const bounce = Math.sin((dt / 0.14) * Math.PI) * Math.exp(-dt * 12);
          squashY = 1.0 - 0.12 * bounce;
          yDraw = yFinal + (1.0 - squashY) * hPx;
        }
      } else {
        const u = clamp((t - sl.drop_t) / Math.max(0.05, sl.land_t - sl.drop_t));
        const ySpawn = Math.max(CEIL_Y + 6, yFinal - 240);
        yDraw = lerp(ySpawn, yFinal, easeInCubic(u));
      }

      const pal = slabColors(sl.col, sl.cum_after);
      const bx = sm.x + 9;
      const bw = sm.w - 18;
      const bh = Math.max(8, hPx * squashY);

      // Motion trail on falling slabs
      if (!isLanded) {
        const tg = g.createLinearGradient(0, yDraw - 42, 0, yDraw);
        tg.addColorStop(0, "rgba(255,255,255,0)");
        tg.addColorStop(1, pal.glow);
        g.fillStyle = tg;
        g.fillRect(bx + 6, yDraw - 42, bw - 12, 42);
      }

      // Metallic 3D slab body
      const sg = g.createLinearGradient(bx, yDraw, bx, yDraw + bh);
      sg.addColorStop(0, pal.top);
      sg.addColorStop(0.28, pal.face);
      sg.addColorStop(1, pal.edge);
      fillStrokeRRect(g, bx, yDraw, bw, bh, 5, sg, "rgba(255,255,255,0.22)", 1.0);
    }

    // --- Horizontal Reference Gates (Pills strictly >=23px Bold cleanly ABOVE lines!) ---
    // 1. 3.0x AFFORDABLE (1990s NORM) line at y = 1154
    const y3 = yForX(3.0);
    g.save();
    g.setLineDash([12, 8]);
    g.strokeStyle = t >= tr.t_zero_pass ? COL.crim : COL.mint;
    g.lineWidth = 3.0;
    g.beginPath(); g.moveTo(ARENA.x + 8, y3); g.lineTo(ARENA.r - 8, y3); g.stroke();
    g.setLineDash([]);
    // Solid pill cleanly ABOVE y=1154 (centered over middle spine)
    const gate3Col = t >= tr.t_zero_pass ? COL.crim : COL.mint;
    const gate3Txt = t >= tr.t_zero_pass ? "3.0x AFFORDABLE · 0 / 96 PASS" : "3.0x AFFORDABLE (1990s NORM)";
    fillStrokeRRect(g, SPINE.cx - 216, y3 - 38, 432, 33, 10, "#070b18", gate3Col, 2.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = gate3Col;
    g.font = `700 23px ${FONT_SANS}`;
    g.fillText(gate3Txt, SPINE.cx, y3 - 21);
    g.restore();

    // 2. 9.0x IMPOSSIBLE Glass Barrier at y = 746 (shatters on Vancouver!)
    const y9 = yForX(9.0);
    const shattered9 = t >= tr.t_shatter_9x;
    g.save();
    if (!shattered9) {
      g.strokeStyle = COL.cyan;
      g.lineWidth = 3.5;
      g.beginPath(); g.moveTo(ARENA.x + 8, y9); g.lineTo(ARENA.r - 8, y9); g.stroke();
      g.fillStyle = "rgba(56,239,240,0.14)";
      g.fillRect(ARENA.x + 8, y9 - 6, ARENA.w - 16, 12);
    } else {
      // Broken dashed remnant left of Vancouver + shattered gap on Vancouver/Sydney
      g.setLineDash([8, 8]);
      g.strokeStyle = "rgba(255,59,92,0.55)";
      g.lineWidth = 2.4;
      g.beginPath(); g.moveTo(ARENA.x + 8, y9); g.lineTo(564, y9); g.stroke();
      g.setLineDash([]);
    }
    // Pill cleanly ABOVE y=746 on left (x=54..314 -> avoids LON 8.5x badge & VAN)
    const p9Col = shattered9 ? COL.crim : COL.cyan;
    fillStrokeRRect(g, 56, y9 - 39, 250, 34, 10, "#070b18", p9Col, 2.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = p9Col;
    g.font = `700 23px ${FONT_SANS}`;
    g.fillText("9.0x IMPOSSIBLE", 181, y9 - 22);
    g.restore();

    // 3. HONG KONG #1 · 14.1x Ceiling Laser at y = 399
    const yHK = yForX(14.1);
    g.save();
    const hkPulse = 0.65 + 0.35 * Math.sin(t * 7.5);
    g.strokeStyle = `rgba(255,59,92,${hkPulse.toFixed(2)})`;
    g.lineWidth = 3.2;
    g.beginPath(); g.moveTo(ARENA.x + 8, yHK); g.lineTo(ARENA.r - 8, yHK); g.stroke();
    // HK pill cleanly ABOVE y=399 on left sky (x=56..384)
    fillStrokeRRect(g, 56, yHK - 40, 324, 34, 10, "#1c0814", COL.crim, 2.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.crimHi;
    g.font = `700 23px ${FONT_SANS}`;
    g.fillText("HONG KONG #1 · 14.1x", 218, yHK - 23);
    g.restore();

    // Shockwaves on shatter events
    for (const [ts, sx, sy, scol] of [
      [tr.t_shatter_9x, 652, y9, COL.cyan],
      [tr.t_sgp_shatter, 476, yForX(8.0), COL.gold],
    ]) {
      const dt = t - ts;
      if (dt >= 0 && dt < 0.45) {
        const u = dt / 0.45;
        g.save();
        g.globalAlpha = 1 - u;
        g.strokeStyle = scol;
        g.lineWidth = 4 * (1 - u);
        g.beginPath();
        g.arc(sx, sy, 25 + 220 * easeOutCubic(u), 0, Math.PI * 2);
        g.stroke();
        g.restore();
      }
    }

    // Sydney 14.0x laser spark embers near y=406
    if (t >= tr.t_syd_14x) {
      const ySydTop = yForX(landedTop[4]);
      for (const sp of SIM.sydSparks) {
        const cyc = ((t * 1.4 + sp.phase) % 1.0);
        const a = Math.sin(cyc * Math.PI) * 0.9;
        g.fillStyle = cyc < 0.5 ? `rgba(255,214,62,${a.toFixed(2)})` : `rgba(255,59,92,${a.toFixed(2)})`;
        g.beginPath();
        g.arc(828 + sp.dx, ySydTop + sp.vy * cyc, sp.sz, 0, Math.PI * 2);
        g.fill();
      }
    }

    // Floating Value Badges anchored strictly to LANDED slab tops!
    for (let ci = 0; ci < 5; ci++) {
      const val = landedTop[ci];
      if (val < 0.4) continue;
      const sm = SHAFTS_META[ci];
      const yTop = yForX(val);
      // Place badge neatly inside/above landed top while dodging HK laser at y=399 for Sydney 14.0x
      let badgeY = yTop - 24;
      if (ci === 4 && val >= 13.0) {
        // Put Sydney's badge right inside its top cap below the 14.1x laser so it stays crisp and clear!
        badgeY = yTop + 26;
      } else if (Math.abs(badgeY - (y3 - 21)) < 26) {
        badgeY = yTop + 24;
      } else if (Math.abs(badgeY - (y9 - 22)) < 26) {
        badgeY = yTop + 24;
      }

      const txt = `${val.toFixed(1)}x`;
      const isSgp = ci === 2;
      const bCol = isSgp ? COL.gold : (val >= 9.0 ? COL.crim : COL.amber);
      const bBg = isSgp ? "#231906" : "#0a1122";
      fillStrokeRRect(g, sm.cx - 52, badgeY - 19, 104, 38, 11, bBg, bCol, 2.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = isSgp ? COL.goldHi : COL.white;
      g.font = `700 25px ${FONT_MONO}`;
      g.fillText(txt, sm.cx, badgeY);
    }

    // Render 240 Hz shatter shards
    for (const sh of SIM.shards) {
      const dt = t - sh.tStart;
      if (dt < 0 || dt > 1.05) continue;
      const alpha = clamp(1 - dt / 1.05);
      const x = sh.cx + sh.vx * dt;
      const y = sh.cy + sh.vy * dt + 480 * dt * dt;
      const rot = sh.rot0 + sh.vrot * dt;
      g.save();
      g.globalAlpha = alpha;
      g.translate(x, y);
      g.rotate(rot);
      g.fillStyle = sh.col;
      g.beginPath();
      g.moveTo(0, -sh.sz);
      g.lineTo(sh.sz * 0.85, sh.sz * 0.65);
      g.lineTo(-sh.sz * 0.7, sh.sz * 0.45);
      g.closePath();
      g.fill();
      g.restore();
    }

    // Upper-Left Open Sky Contextual Callout Card (x = 58..384, y = 420..688 — 100% clear of NYC 7.5x @ y=848, LON 8.5x @ y=780, and SGP x>=398!)
    drawSkyCalloutOrCta(g, t);

    // Bottom Column Headers (y = 1368..1436): Vector flag + City + Country
    for (let ci = 0; ci < 5; ci++) {
      const sm = SHAFTS_META[ci];
      drawVectorFlag(g, sm.country, sm.cx, 1384, 32, 20);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = (ci === 2 && t >= tr.t_sgp_shatter) ? COL.gold : COL.white;
      g.font = `700 ${fitTextSize(g, sm.city, FONT_SANS, 148, 21, 15)}px ${FONT_SANS}`;
      g.fillText(sm.city, sm.cx, 1416);
    }
  }

  function drawSkyCalloutOrCta(g, t) {
    const tr = SIM.tr;

    // Beat 6 Final CTA Card spans x = 58..556, y = 428..684 (Cols 1-3 all stay <= 8.5x / y>=780 after SGP shatter!)
    if (t >= tr.t_cta - 0.12) {
      const u = easeOutCubic((t - (tr.t_cta - 0.12)) / 0.30);
      const pulse = 0.5 + 0.5 * Math.sin(t * 6.0);
      g.save();
      g.globalAlpha = u;
      const bx = 58, by = 426, bw = 496, bh = 256;
      fillStrokeRRect(g, bx, by, bw, bh, 22, "rgba(10,18,40,0.96)", COL.gold, 3.0);

      // Vector house roof icon
      const hx = bx + bw / 2, hy = by + 40;
      g.strokeStyle = COL.gold; g.lineWidth = 3.2;
      g.beginPath();
      g.moveTo(hx - 24, hy + 4); g.lineTo(hx, hy - 14); g.lineTo(hx + 24, hy + 4);
      g.stroke();
      g.fillStyle = COL.gold;
      g.fillRect(hx - 14, hy + 4, 28, 16);
      g.fillStyle = "#0a1228";
      g.fillRect(hx - 4, hy + 10, 8, 10);

      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      g.font = `700 30px ${FONT_SANS}`;
      g.fillText("HOW MANY YEARS WHERE", bx + bw / 2, by + 98);
      g.fillText("YOU LIVE?", bx + bw / 2, by + 134);

      fillStrokeRRect(g, bx + 32, by + 160, bw - 64, 42, 12, "#241b07", COL.gold, 1.8);
      g.fillStyle = COL.goldHi;
      g.font = `700 22px ${FONT_MONO}`;
      g.fillText("DROP YOUR CITY + NUMBER", bx + bw / 2, by + 181);

      // Vector paper-plane send prompt
      const sendTxt = "SEND TO A FRIEND HOUSE-HUNTING";
      g.font = `700 18px ${FONT_SANS}`;
      const sw = g.measureText(sendTxt).width;
      const ix = bx + bw / 2 - sw / 2 - 20, iy = by + 226;
      g.fillStyle = pulse > 0.5 ? COL.cyan : COL.mint;
      g.beginPath();
      g.moveTo(ix - 12, iy - 7);
      g.lineTo(ix + 12, iy);
      g.lineTo(ix - 12, iy + 7);
      g.lineTo(ix - 6, iy);
      g.closePath();
      g.fill();
      g.fillText(sendTxt, bx + bw / 2 + 12, by + 227);
      g.restore();
      return;
    }

    // Dynamic upper-left context card during Beats 1-5 (fits cleanly in x=58..384, y=428..678)
    let title = "1990s NORM: 3.0x OR LESS";
    let line1 = "2026: 0 OF 96 PASS";
    let line2 = "BEST: CLEVELAND 3.1x";
    let line3 = "PITTSBURGH 3.2x · EDM 3.6x";
    let col = COL.mint;
    let border = COL.mint;

    if (t >= tr.t_sgp_shatter) {
      title = "SINGAPORE TWIST";
      line1 = "ONLY 4.3x SALARY";
      line2 = "90%+ OWN HOMES";
      line3 = "~78% PUBLIC HDB FLATS";
      col = COL.gold; border = COL.gold;
    } else if (t >= tr.t_syd_start) {
      title = "AUSTRALIA SHOCK";
      line1 = "SYDNEY: 14.0x (#2)";
      line2 = "ADELAIDE 11.2x · BNE 9.9x";
      line3 = "MELBOURNE 9.5x · AUS 9.9x";
      col = COL.crimHi; border = COL.crim;
    } else if (t >= tr.t_van_start) {
      title = "IMPOSSIBLE TIER 9x+";
      line1 = "SAN JOSE: 11.3x (#3)";
      line2 = "VANCOUVER: 10.8x (#5)";
      line3 = "LA 10.7x · SF 9.4x";
      col = COL.cyan; border = COL.cyan;
    } else if (t >= tr.t_nyc_start) {
      title = "US & UK BENCHMARKS";
      line1 = "US MEDIAN: 4.5x (58 MKTS)";
      line2 = "UK MEDIAN: 5.2x (23 MKTS)";
      line3 = "NYC 7.5x  ·  LONDON 8.5x";
      col = COL.amber; border = COL.amber;
    } else if (t >= tr.t_zero_pass) {
      col = COL.crimHi; border = COL.crim;
    }

    const bx = 58, by = 432, bw = 322, bh = 216;
    fillStrokeRRect(g, bx, by, bw, bh, 16, "rgba(8,14,32,0.92)", border, 2.0);
    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = col;
    g.font = `700 20px ${FONT_MONO}`;
    g.fillText(title, bx + 18, by + 34);

    g.fillStyle = COL.white;
    g.font = `700 ${fitTextSize(g, line1, FONT_SANS, bw - 34, 24, 17)}px ${FONT_SANS}`;
    g.fillText(line1, bx + 18, by + 84);

    g.fillStyle = COL.soft;
    g.font = `700 ${fitTextSize(g, line2, FONT_MONO, bw - 34, 17, 13)}px ${FONT_MONO}`;
    g.fillText(line2, bx + 18, by + 132);

    g.fillStyle = COL.dim;
    g.font = `700 ${fitTextSize(g, line3, FONT_MONO, bw - 34, 16, 12)}px ${FONT_MONO}`;
    g.fillText(line3, bx + 18, by + 174);

    // Point a subtle vector line toward Singapore when Singapore twist triggers
    if (t >= tr.t_sgp_shatter) {
      g.strokeStyle = COL.gold; g.lineWidth = 2.6;
      g.beginPath(); g.moveTo(bx + bw, by + 108); g.lineTo(398, yForX(4.3) - 36); g.stroke();
    }
  }

  // Burned-in Muted-Viewer Subtitles (y = 1465..1560, x = 46..906)
  function activeSubtitle(t) {
    const subs = SIM.subtitles;
    for (let i = 0; i < subs.length; i++) {
      if (t >= subs[i].t0 && t < subs[i].t1) return subs[i];
    }
    return subs[subs.length - 1];
  }

  function drawSubtitlePill(g, t, sub) {
    const bx = SPINE.x, by = 1465, bw = SPINE.w, bh = 95;
    fillStrokeRRect(g, bx, by, bw, bh, 20, "#0b1228", "#2d406b", 2.0);
    if (!sub || !sub.text) return;

    const goldKW = new Set(["three", "thirty", "singapore", "ninety", "four", "own", "city", "number"]);
    const crimKW = new Set(["not", "one", "seven", "eight", "breaks", "smashes", "ten", "fourteen", "shock", "doomed"]);
    const cyanKW = new Set(["home", "normal", "vancouver", "sydney", "australia", "kong", "live"]);

    const words = sub.words || [];
    const tokens = sub.text.split(" ").filter(Boolean);
    let fSize = 31;
    let widths = [];
    let spaceW = 10;
    while (fSize >= 20) {
      g.font = `700 ${fSize}px ${FONT_SANS}`;
      spaceW = g.measureText(" ").width;
      widths = tokens.map((tk) => g.measureText(tk).width);
      const totW = widths.reduce((a, b) => a + b, 0) + spaceW * Math.max(0, tokens.length - 1);
      if (totW <= bw - 44) break;
      fSize -= 2;
    }

    const totalW = widths.reduce((a, b) => a + b, 0) + spaceW * Math.max(0, tokens.length - 1);
    let cx = bx + (bw - totalW) / 2;
    const cy = by + bh / 2;

    g.textAlign = "left";
    g.textBaseline = "middle";
    for (let i = 0; i < tokens.length; i++) {
      const tk = tokens[i];
      const cw = tk.toLowerCase().replace(/[’]/g, "'").replace(/[.,:?!"'\-]/g, "");
      let col = COL.white;
      if (goldKW.has(cw)) col = COL.gold;
      else if (crimKW.has(cw)) col = COL.crim;
      else if (cyanKW.has(cw)) col = COL.cyan;

      g.fillStyle = col;
      g.font = `700 ${fSize}px ${FONT_SANS}`;
      g.fillText(tk, cx, cy);

      if (i < words.length && words[i].t0 <= t && t <= words[i].t1 + 0.05) {
        g.strokeStyle = col === COL.white ? COL.gold : col;
        g.lineWidth = 3.5;
        g.beginPath();
        g.moveTo(cx, cy + fSize * 0.62);
        g.lineTo(cx + widths[i], cy + fSize * 0.62);
        g.stroke();
      }
      cx += widths[i] + spaceW;
    }
  }

  function renderAtTime(t, g, isLoopCapture = false) {
    const tr = SIM.tr;

    // Deep obsidian vertical gradient
    const bg = g.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, COL.bgTop);
    bg.addColorStop(1, COL.bgBot);
    g.fillStyle = bg;
    g.fillRect(0, 0, W, H);

    // Subtle rising ambient particles
    for (const st of SIM.stars) {
      const sy = ((st.y - t * st.sp) % H + H) % H;
      const b = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(t * 2.1 + st.ph));
      g.fillStyle = `rgba(170, 200, 255, ${(b * 0.40).toFixed(2)})`;
      g.beginPath();
      g.arc(st.x, sy, st.r, 0, Math.PI * 2);
      g.fill();
    }

    // Damped shake on 9.0x barrier break & Singapore ghost shatter
    let shakeX = 0, shakeY = 0;
    for (const ts of [tr.t_shatter_9x, tr.t_sgp_shatter]) {
      const dt = t - ts;
      if (dt >= 0 && dt < 0.34) {
        const mag = 9.0 * Math.exp(-dt * 11.0);
        shakeX += Math.round(Math.sin(dt * 95) * mag);
        shakeY += Math.round(Math.cos(dt * 120) * mag * 0.7);
      }
    }

    g.save();
    g.translate(shakeX, shakeY);
    drawArena(g, t);
    g.restore();

    drawTopHeader(g, t);
    drawSubtitlePill(g, t, activeSubtitle(t));

    // Source Footer (y = 1595, strictly clear of bottom UI y > 1710)
    g.fillStyle = COL.dim;
    g.font = `700 15px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("Source: Demographia International Housing Affordability (2026) · Q3 2025", SPINE.cx, 1595);

    const loopFade = SIM.cfg.loopFade || 0.0;
    if (!isLoopCapture && loopFade > 0.01 && frame0Canvas && t > SIM.cfg.totalDur - loopFade) {
      const u = easeInOutCubic((t - (SIM.cfg.totalDur - loopFade)) / loopFade);
      g.save();
      g.globalAlpha = u;
      g.drawImage(frame0Canvas, 0, 0);
      g.restore();
    }
  }

  window.initSim = function (cfg) { buildSimData(cfg); };

  window.captureFrame0 = function () {
    frame0Canvas = document.createElement("canvas");
    frame0Canvas.width = W;
    frame0Canvas.height = H;
    const f0 = frame0Canvas.getContext("2d");
    renderAtTime(0, f0, true);
  };

  window.renderFrameDataURL = function (fi, mime = "image/jpeg", q = 0.94) {
    renderAtTime(fi / SIM.cfg.fps, ctx, false);
    return c.toDataURL(mime, q);
  };
})();
</script>
</body>
</html>
"""


def data_url_to_bytes(du: str) -> bytes:
    return base64.b64decode(du.split(",", 1)[1])


def data_url_to_rgb(du: str) -> np.ndarray:
    img = Image.open(io.BytesIO(data_url_to_bytes(du))).convert("RGB")
    return np.asarray(img)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(description="Render 2026 Global Housing Shock Reel.")
    parser.add_argument("--qa", default="", help="'auto' for keyframe PNGs or comma timestamps")
    args = parser.parse_args()

    dataset = load_housing_dataset()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    print("[exp21] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    for bi in range(len(NARRATION_BEATS)):
        b0, b1 = beat_windows[bi]
        wc = sum(1 for w in NARRATION_BEATS[bi].split() if any(ch.isalnum() for ch in w))
        print(f"  Beat {bi} [{b0:.2f}s->{b1:.2f}s] ({wc / max(0.2, b1 - b0) * 60:.0f} wpm)")

    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside strict 35.0-42.5s window!"

    tr = build_triggers(beat_windows, beat_words, total_dur)
    slabs = build_slab_schedule(tr)
    print(f"[exp21] Scheduled {len(slabs)} discrete salary slabs ({len(slabs) / total_dur:.2f}/sec)")

    total_frames = int(round(total_dur * FPS))
    print(f"[exp21] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    qa_targets = {
        min(total_frames - 1, int(round(0.10 * FPS))): "qa_01_frame0.png",
        min(total_frames - 1, int(round(4.80 * FPS))): "qa_02_early_drop.png",
        min(total_frames - 1, int(round((tr["t_shatter_9x"] + 0.16) * FPS))): "qa_03_shatter.png",
        min(total_frames - 1, int(round((tr["t_syd_14x"] + 0.35) * FPS))): "qa_04_sydney_hk.png",
        min(total_frames - 1, int(round((tr["t_drop_cta"] + 0.30) * FPS))): "qa_05_singapore_cta.png",
    }

    sim_cfg = {
        "fps": FPS,
        "totalDur": total_dur,
        "loopFade": LOOP_FADE_S,
        "shafts": dataset["shafts"],
        "slabs": slabs,
        "subtitles": subtitles,
        "triggers": {k: v for k, v in tr.items() if k != "bw"},
    }

    print(f"[exp21] Launching headless Chromium ({CHROME_PATH or 'playwright'})...")
    with sync_playwright() as p:
        browser = p.chromium.launch(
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

        print("[exp21] Mixing 48 kHz stereo audio...")
        master_audio = synthesize_mix(voice, tr, slabs)
        pad = (-master_audio.shape[1]) % 1024
        if pad:
            master_audio = np.pad(master_audio, ((0, 0), (0, pad)))
        master_audio = np.nan_to_num(master_audio).astype(np.float32)

        peak = float(np.max(np.abs(master_audio)))
        rms_db = 20.0 * math.log10(max(1e-8, float(np.sqrt(np.mean(master_audio ** 2)))))
        print(f"[exp21] Audio stats: peak={peak:.3f}, RMS={rms_db:.1f} dBFS, samples={master_audio.shape[1]}")

        print(f"[exp21] Encoding 1080x1920 H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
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
    print(f"[exp21] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
