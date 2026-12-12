#!/usr/bin/env python3
"""
EXPERIMENT #22 — "The 40 Push-Up Heart Test" [ep17, YouTube Track R&D]
1080x1920 @ 30fps | 48 kHz Stereo AAC | HTML5 Canvas 2D + Playwright + PyAV

Verified Primary Data (experiments/data/pushup_heart_jama_2019.csv):
  - Yang et al., JAMA Network Open 2019;2(2):e188341 (1,104 active men, mean age 39.6, 10 yrs, 8,601 person-years, 37 CVD events):
      * 0-10 push-ups:  8 events, 1,757 per 100k person-years (IRR 1.00 reference, ~15% 10-yr cumulative risk)
      * 11-20 push-ups: 9 events,   625 per 100k py (IRR 0.36, -64%)
      * 21-30 push-ups: 9 events,   288 per 100k py (IRR 0.16, -84%; HR 0.25 age+BMI adjusted)
      * 31-40 push-ups: 10 events,  433 per 100k py (IRR 0.25, -75%)
      * 41+ push-ups:   1 event,     79 per 100k py (IRR 0.04, -96%; only 1 of 37 CVD events!)
      * Submaximal Treadmill VO2max >=57: 1 event, 273 per 100k py (IRR 0.30, CI 0.03-2.91 NS)
  - Mayo Clinic Good Fitness Targets (Men):
      * Age 25: 28 | Age 35: 21 | Age 45: 16 | Age 55: 12 | Age 65: 10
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
DATA_CSV = ROOT / "experiments" / "data" / "pushup_heart_jama_2019.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_pushup_heart_test"
TTS_CACHE = OUT_DIR / "cache_pushup_heart_test_tts"
OUT_VIDEO = OUT_DIR / "exp_pushup_heart_test_v1.mp4"
LOOP_FADE_S = 0.0  # Hard seamless loop into Frame 0

NARRATION_BEATS = [
    "Can a two-minute push-up test predict your heart risk?",
    "Harvard tracked over a thousand men for ten years. Under ten push-ups had the highest heart danger.",
    "Just hitting eleven to twenty reps? Heart events dropped sixty-four percent.",
    "Clear twenty reps and risk plunges over eighty percent, beating Mayo Clinic targets for men in their thirties and forties.",
    "Doctors also ran expensive treadmill stress tests. Even the fittest treadmill group still saw over three times higher rates.",
    "Did forty push-ups tie the treadmill? Nope. It crushed it. Just one heart event in ten years, ninety-six percent lower risk.",
    "Be honest. How many strict push-ups can you do right now? Drop your number below.",
]
BEAT_GAPS = [0.24, 0.24, 0.24, 0.26, 0.26, 0.26]
LEAD_IN_S = 0.08
TAIL_PAD_S = 0.65

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "two-minute": ("two", "minute"),
    "ten": ("ten", "10"),
    "eleven": ("eleven", "11"),
    "twenty": ("twenty", "20"),
    "sixty-four": ("sixty", "four", "64"),
    "eighty": ("eighty", "80"),
    "three": ("three", "3"),
    "forty": ("forty", "40"),
    "one": ("one", "1"),
    "ninety-six": ("ninety", "six", "96"),
}


# ---------------------------------------------------------------------------
# Data Loading & Strict CSV Verification
# ---------------------------------------------------------------------------
def load_pushup_dataset() -> dict:
    tiers: list[dict] = []
    vo2: dict[str, dict] = {}
    mayo: list[dict] = []
    summary: dict[str, int] = {}

    with DATA_CSV.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rtype = row["record_type"].strip()
            key = row["key"].strip()
            if rtype == "pushup_tier":
                tiers.append({
                    "key": key,
                    "label": row["label"].strip(),
                    "participants": int(row["participants"]),
                    "events": int(row["events"]),
                    "rate": int(row["rate_per_100k_py"]),
                    "irr": float(row["irr"]),
                    "red_pct": int(row["risk_reduction_pct"]),
                    "note": row["note"].strip(),
                })
            elif rtype == "vo2_tier":
                vo2[key] = {
                    "label": row["label"].strip(),
                    "events": int(row["events"]),
                    "rate": int(row["rate_per_100k_py"]),
                    "irr": float(row["irr"]),
                }
            elif rtype == "mayo_age_men":
                mayo.append({
                    "key": key,
                    "label": row["label"].strip(),
                    "target": int(row["participants"]),
                })
            elif rtype == "summary":
                p_val = int(row["participants"] or 0)
                e_val = int(row["events"] or 0)
                summary[key] = p_val if p_val > 0 else e_val

    assert len(tiers) == 5
    by_key = {t["key"]: t for t in tiers}
    assert by_key["0_10"]["rate"] == 1757 and by_key["0_10"]["events"] == 8
    assert by_key["11_20"]["rate"] == 625 and by_key["11_20"]["red_pct"] == 64
    assert by_key["21_30"]["rate"] == 288 and by_key["21_30"]["red_pct"] == 84
    assert by_key["31_40"]["rate"] == 433 and by_key["31_40"]["red_pct"] == 75
    assert by_key["41_plus"]["rate"] == 79 and by_key["41_plus"]["red_pct"] == 96
    assert by_key["41_plus"]["events"] == 1
    assert vo2["vo2_ge57"]["rate"] == 273
    assert summary["total_men"] == 1104 and summary["total_events"] == 37

    return {
        "tiers": tiers,
        "vo2": vo2,
        "mayo": mayo,
        "summary": summary,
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


def decode_audio_48k_stereo(path: Path, evs: list[dict], max_pause_s: float = 0.25) -> tuple[np.ndarray, list[dict]]:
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
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|pushup_heart_v1|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"phbeat_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"phbeat_{idx}_{h}.json"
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

    # Beat 0: Hook
    t_hook_push = word_time(b0, ("push", "predict"), bw[0][0] + 1.0)

    # Beat 1: 0-10 baseline (1,757 rate, 15% 10-yr risk)
    t_base_peak = word_time(b1, ("under", "highest", "danger"), bw[1][0] + 3.0, min_t=bw[1][0] + 1.8)

    # Beat 2: 11-20 reps (-64% -> 625)
    t_tier2_start = bw[2][0] - 0.15
    t_tier2_lock = word_time(b2, ("sixty", "percent"), bw[2][1] - 0.5, min_t=bw[2][0] + 1.4) + 0.15

    # Beat 3: 21-30 (-84% -> 288), 31-40 (-75% -> 433) + Mayo Clinic age targets
    t_tier3_start = bw[3][0] - 0.12
    t_mayo_show = word_time(b3, ("mayo", "targets", "thirties"), bw[3][0] + 2.8, min_t=bw[3][0] + 1.8)
    t_tier4_lock = bw[3][1] + 0.05

    # Beat 4: Treadmill VO2max 273 comparison laser
    t_treadmill = bw[4][0] - 0.10
    t_tread_laser = word_time(b4, ("fittest", "three", "times"), bw[4][0] + 2.8, min_t=bw[4][0] + 1.6)

    # Beat 5: 41+ holographic mystery shatters on "Nope." -> 79 (-96%, 1 of 37 events)
    t_41_shatter = word_time(b5, ("nope", "crushed"), bw[5][0] + 1.8, min_t=bw[5][0] + 1.0)
    t_41_lock = min(bw[5][1] + 0.12, bw[6][0] - 0.05)

    # Beat 6: Personal 1-number CTA ("Drop your number below")
    t_cta = bw[6][0] + 0.12
    t_drop_cta = word_time(b6, ("drop", "number", "below"), bw[6][1] - 1.2, min_t=t_cta + 0.8)

    tr = {
        "t_hook_push": t_hook_push,
        "t_base_peak": t_base_peak,
        "t_tier2_start": t_tier2_start,
        "t_tier2_lock": t_tier2_lock,
        "t_tier3_start": t_tier3_start,
        "t_mayo_show": t_mayo_show,
        "t_tier4_lock": t_tier4_lock,
        "t_treadmill": t_treadmill,
        "t_tread_laser": t_tread_laser,
        "t_41_shatter": t_41_shatter,
        "t_41_lock": t_41_lock,
        "t_cta": t_cta,
        "t_drop_cta": t_drop_cta,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp22] Beat windows & WordBoundary events:")
    for idx, ((b0s, b1s), ws) in enumerate(zip(bw, beat_words)):
        wc = sum(1 for w in NARRATION_BEATS[idx].split() if any(ch.isalnum() for ch in w))
        wpm = wc / max(0.2, b1s - b0s) * 60.0
        sample_w = ", ".join(f"{w['text']}@{w['t0']:.2f}" for w in ws[:12])
        print(f"  Beat {idx} [{b0s:.2f}s -> {b1s:.2f}s] ({b1s-b0s:.2f}s, {wpm:.0f} wpm): {sample_w}")
    print("[exp22] Key triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:16s} = {v:.2f}s")
    print(f"[exp22] Final hold after t_drop_cta = {total_dur - t_drop_cta:.2f}s (must be <= 3.50s)")
    return tr


# ---------------------------------------------------------------------------
# Discrete Cardiac Risk Block Schedule (94 blocks -> >2.3/sec micro-events)
# ---------------------------------------------------------------------------
def build_block_schedule(tr: dict) -> list[dict]:
    """
    94 discrete physical Cardiac Risk Blocks (1 block = 35 rate per 100k py):
      Col 0 (0-10,  rate=1757): 51 blocks (50 x 35 + 1 x 7)
      Col 1 (11-20, rate=625):  18 blocks (17 x 35 + 1 x 30)
      Col 2 (21-30, rate=288):   9 blocks (8 x 35 + 1 x 8)
      Col 3 (31-40, rate=433):  13 blocks (12 x 35 + 1 x 13)
      Col 4 (41+,   rate=79):    3 blocks (2 x 35 + 1 x 9) — drops after holographic shatter!
    Frame 0 (t=0.00s) is alive: 12 base blocks settled + 6 mid-air falling blocks!
    """
    bw = tr["bw"]
    specs = [
        # (col, count, top_unit, pre_settled, pre_mid, t_start, t_end)
        (0, 51, 7.0,  6, [0.12, 0.24], 0.35, tr["t_base_peak"] + 0.45),
        (1, 18, 30.0, 3, [0.18],       tr["t_tier2_start"], tr["t_tier2_lock"]),
        (2,  9, 8.0,  2, [0.22],       tr["t_tier3_start"], tr["t_mayo_show"] - 0.15),
        (3, 13, 13.0, 1, [0.16, 0.28], tr["t_mayo_show"] - 0.10, tr["t_tier4_lock"]),
        (4,  3, 9.0,  0, [],           tr["t_41_shatter"] + 0.16, tr["t_41_lock"] - 0.25),
    ]

    blocks: list[dict] = []
    for col_idx, count, top_u, pre_settled, pre_mid, t_start, t_end in specs:
        for idx in range(count):
            unit_val = top_u if idx == count - 1 else 35.0
            cum_before = idx * 35.0
            cum_after = cum_before + unit_val
            drop_dur = 0.25 if col_idx == 4 else 0.32

            if idx < pre_settled:
                land_t = -0.25 - (pre_settled - 1 - idx) * 0.12
                drop_t = land_t - drop_dur
            elif idx - pre_settled < len(pre_mid):
                land_t = pre_mid[idx - pre_settled]
                drop_t = land_t - drop_dur
            else:
                rem_idx = idx - pre_settled - len(pre_mid)
                rem_tot = max(1, count - pre_settled - len(pre_mid))
                frac = (rem_idx + 1) / rem_tot
                land_t = t_start + frac * max(0.30, t_end - t_start)
                drop_t = land_t - drop_dur

            blocks.append({
                "col": col_idx,
                "idx": idx,
                "unit_val": unit_val,
                "cum_before": round(cum_before, 1),
                "cum_after": round(cum_after, 1),
                "drop_t": round(drop_t, 4),
                "land_t": round(land_t, 4),
            })
    return blocks


# ---------------------------------------------------------------------------
# 48 kHz Stereo Audio Mix (Original Biometric Pulse Bed + Wide Ducking + SFX)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict, blocks: list[dict]) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Driving sports-science minor pulse (Dm -> Bb -> F -> C)
    bar = (t % 8.0)
    root_f = np.select(
        [bar < 2.0, bar < 4.0, bar < 6.0],
        [73.42, 58.27, 87.31],
        default=65.41,
    )
    mid_f = np.select(
        [bar < 2.0, bar < 4.0, bar < 6.0],
        [220.00, 174.61, 220.00],
        default=196.00,
    )
    hi_f = np.select(
        [bar < 2.0, bar < 4.0, bar < 6.0],
        [293.66, 233.08, 261.63],
        default=261.63,
    )

    ph_bass = 2.0 * math.pi * np.cumsum(root_f) / SAMPLE_RATE
    bass = 0.27 * np.sin(ph_bass) + 0.08 * np.sin(2.0 * ph_bass)
    # 118 BPM energetic pulse
    pulse = 0.58 + 0.42 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (118.0 / 60.0) * t))

    ph_mid = 2.0 * math.pi * np.cumsum(mid_f) / SAMPLE_RATE
    ph_hi = 2.0 * math.pi * np.cumsum(hi_f) / SAMPLE_RATE
    pad_l = 0.082 * np.sin(ph_mid + 0.16 * np.sin(2.0 * math.pi * 0.35 * t)) + 0.050 * np.sin(ph_hi)
    pad_r = 0.082 * np.sin(ph_hi - 0.16 * np.sin(2.0 * math.pi * 0.35 * t)) + 0.050 * np.sin(ph_mid)

    lift = np.where(t >= tr["t_41_shatter"], 1.12, 0.96).astype(np.float32)
    music = np.vstack([
        (bass * pulse * lift + pad_l).astype(np.float32),
        (bass * pulse * lift + pad_r).astype(np.float32),
    ])

    # Wide 0.75s anti-pumping ducking envelope
    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    ker = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, ker, mode="same")
    duck = np.where(smooth_v > 0.012, 0.082, 0.192).astype(np.float32)
    music *= np.convolve(duck, ker, mode="same")

    sfx = np.zeros_like(voice)

    def put(i0: int, w: np.ndarray, pan: float = 0.5):
        ln = len(w)
        if i0 < 0 or i0 + ln >= n:
            return
        sfx[0, i0 : i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (w * pan).astype(np.float32)

    def tone(ts: float, f: float, amp: float, pan: float = 0.5, dur: float = 0.11, decay: float = 28.0):
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.25 * amp * np.sin(3.0 * math.pi * f * lt)) * np.exp(-lt * decay)
        put(int(ts * SAMPLE_RATE), w.astype(np.float32), pan)

    def shatter(ts: float, seed: int = 41, amp: float = 1.0, pan: float = 0.80):
        dur = 0.36
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 118.0 * ((34.0 / 118.0) ** (lt / dur))
        sub = 0.24 * amp * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 10.5)
        nz = np.random.RandomState(seed).normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(nz, prepend=nz[0])
        glass = (
            0.092 * hp
            + 0.058 * np.sin(2.0 * math.pi * 2460.0 * lt)
            + 0.048 * np.sin(2.0 * math.pi * 3360.0 * lt)
            + 0.036 * np.sin(2.0 * math.pi * 4240.0 * lt)
        ) * amp * np.exp(-lt * 13.0)
        put(int(ts * SAMPLE_RATE), (sub + glass).astype(np.float32), pan)

    # Stereo-panned discrete block impacts
    col_pans = [0.20, 0.35, 0.50, 0.65, 0.80]
    scale = [293.66, 329.63, 392.00, 440.00, 523.25, 587.33, 659.25]
    for bl in blocks:
        lt = bl["land_t"]
        if lt <= 0.02 or lt >= tr["total_dur"] - 0.15:
            continue
        c = bl["col"]
        f_n = scale[(bl["idx"] + c) % len(scale)] * (1.35 if c == 4 else 1.0)
        amp = 0.030 if c == 4 else 0.017
        tone(lt, f_n, amp=amp, pan=col_pans[c], dur=0.075, decay=38.0)

    # Treadmill laser alert & 41+ shatter + emerald chord
    tone(tr["t_tread_laser"], 523.25, 0.048, 0.55, dur=0.22, decay=13.0)
    shatter(tr["t_41_shatter"], seed=41, amp=1.05, pan=0.80)
    tone(tr["t_41_lock"] - 0.25, 783.99, 0.056, 0.80, dur=0.30, decay=8.5)
    tone(tr["t_41_lock"] - 0.20, 1046.50, 0.052, 0.80, dur=0.32, decay=8.0)

    # Finale CTA chime
    tone(tr["t_drop_cta"], 880.00, 0.048, 0.50, dur=0.28, decay=9.5)

    fo = min(int(0.40 * SAMPLE_RATE), n)
    music[:, -fo:] *= np.linspace(1.0, 0.30, fo, dtype=np.float32)

    mixed = np.nan_to_num(np.tanh((voice * 1.32 + music + sfx) * 1.56)).astype(np.float32)
    return mixed


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D — Biometric Cardiac-Risk Arena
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
    white: "#f8faff",
    soft: "#bccae6",
    dim: "#7a8db5",
    mint: "#22e584",
    mintHi: "#94ffc8",
    mintLo: "#0c5c38",
    gold: "#ffd63e",
    goldHi: "#fff3b0",
    goldLo: "#966506",
    amber: "#ff8c3a",
    amberLo: "#8e390e",
    crim: "#ff3b5c",
    crimHi: "#ff99ab",
    crimLo: "#801028",
    cyan: "#38eff0",
  };

  // Strict safe spine: x = 46..906 (<920), y <= 1620 (<1710)
  const SPINE = { x: 46, w: 860, r: 906, cx: 476 };
  const ARENA = { x: 46, y: 312, w: 860, h: 1134, r: 906, b: 1446 };
  const FLOOR_Y = 1358;
  const CEIL_Y = 408;
  const PX_PER_RATE = 0.50; // 950px / 1900 = 0.50 px per 1 rate unit

  const SHAFTS_META = [
    { key: "0_10",    label: "0-10",  sub: "8 EVENTS", rate: 1757, x: 46,  w: 156, cx: 124 },
    { key: "11_20",   label: "11-20", sub: "-64% RISK", rate: 625,  x: 222, w: 156, cx: 300 },
    { key: "21_30",   label: "21-30", sub: "-84% RISK", rate: 288,  x: 398, w: 156, cx: 476 },
    { key: "31_40",   label: "31-40", sub: "-75% RISK", rate: 433,  x: 574, w: 156, cx: 652 },
    { key: "41_plus", label: "41+",   sub: "-96% RISK", rate: 79,   x: 750, w: 156, cx: 828 },
  ];

  function yForRate(r) {
    return FLOOR_Y - r * PX_PER_RATE;
  }

  function clamp(v, a = 0, b = 1) { return v < a ? a : (v > b ? b : v); }
  function lerp(a, b, t) { return a + (b - a) * clamp(t); }
  function easeOutCubic(u) { u = clamp(u); return 1 - Math.pow(1 - u, 3); }
  function easeInCubic(u) { u = clamp(u); return u * u * u; }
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

  function drawVectorHeart(g, cx, cy, s, fillCol, strokeCol = null) {
    g.save();
    g.translate(cx, cy);
    g.beginPath();
    g.moveTo(0, s * 0.72);
    g.bezierCurveTo(-s * 1.15, s * 0.05, -s * 1.05, -s * 0.85, 0, -s * 0.30);
    g.bezierCurveTo(s * 1.05, -s * 0.85, s * 1.15, s * 0.05, 0, s * 0.72);
    g.closePath();
    g.fillStyle = fillCol;
    g.fill();
    if (strokeCol) { g.strokeStyle = strokeCol; g.lineWidth = 2; g.stroke(); }
    g.restore();
  }

  let SIM = null;
  let frame0Canvas = null;

  function buildSimData(cfg) {
    const rng = mulberry32(20261212);
    const stars = [];
    for (let i = 0; i < 80; i++) {
      stars.push({ x: rng() * W, y: rng() * H, r: 0.9 + rng() * 1.8, ph: rng() * 6.28, sp: 9 + rng() * 14 });
    }

    const tr = cfg.triggers;
    const r2 = mulberry32(4100);
    const shards = [];
    const yLaser = yForRate(273);
    for (let i = 0; i < 48; i++) {
      const cx = lerp(756, 900, r2());
      const cy = lerp(yForRate(600), yLaser + 20, r2());
      const ang = (i / 48) * Math.PI * 2 + (r2() - 0.5) * 0.45;
      const spd = 170 + r2() * 340;
      shards.push({
        tStart: tr.t_41_shatter,
        cx, cy,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd - 110,
        rot0: r2() * 6.28,
        vrot: (r2() - 0.5) * 15,
        sz: 5.5 + r2() * 7.5,
        col: [COL.mint, COL.cyan, COL.gold, COL.white][i % 4],
      });
    }

    SIM = {
      cfg,
      tr,
      blocks: cfg.blocks,
      subtitles: cfg.subtitles,
      stars,
      shards,
    };
  }

  function blockPalette(colIdx) {
    if (colIdx === 0) return { top: COL.crimHi, face: COL.crim, edge: COL.crimLo, glow: "rgba(255,59,92,0.45)" };
    if (colIdx === 1) return { top: "#ffd0a0", face: COL.amber, edge: COL.amberLo, glow: "rgba(255,140,58,0.40)" };
    if (colIdx === 2) return { top: COL.goldHi, face: COL.gold, edge: COL.goldLo, glow: "rgba(255,214,62,0.40)" };
    if (colIdx === 3) return { top: "#ffbe76", face: "#f59e0b", edge: "#92400e", glow: "rgba(245,158,11,0.38)" };
    return { top: COL.mintHi, face: COL.mint, edge: COL.mintLo, glow: "rgba(34,229,132,0.50)" };
  }

  function drawTopHeader(g, t) {
    const tr = SIM.tr;
    g.fillStyle = COL.crim; g.fillRect(0, 0, W / 3, 8);
    g.fillStyle = COL.cyan; g.fillRect(W / 3, 0, W / 3, 8);
    g.fillStyle = COL.mint; g.fillRect((2 * W) / 3, 0, W / 3, 8);

    const cx = SPINE.cx;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.soft;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("MOVINGDATA  ·  10-YEAR HEART RISK BY PUSH-UPS", cx, 44);

    fillStrokeRRect(g, cx - 255, 72, 510, 38, 19, "#0c142a", "#2e4472", 1.8);
    g.fillStyle = COL.cyan;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("HARVARD JAMA STUDY · 1,104 MEN · 10 YRS", cx, 91);

    // Giant 2-Tier Contrast: 10 vs 40+
    const yStat = 166;
    const s1 = "10", s2 = " vs ", s3 = "40+";
    g.font = `700 88px ${FONT_SANS}`;
    const w1 = g.measureText(s1).width;
    g.font = `700 54px ${FONT_SANS}`;
    const w2 = g.measureText(s2).width;
    g.font = `700 88px ${FONT_SANS}`;
    const w3 = g.measureText(s3).width;
    let xCur = cx - (w1 + w2 + w3) / 2;

    g.textAlign = "left";
    g.fillStyle = COL.crim;
    g.font = `700 88px ${FONT_SANS}`;
    g.fillText(s1, xCur, yStat);
    xCur += w1;

    g.fillStyle = "#94a3b8";
    g.font = `700 54px ${FONT_SANS}`;
    g.fillText(s2, xCur, yStat + 6);
    xCur += w2;

    g.fillStyle = COL.mint;
    g.font = `700 88px ${FONT_SANS}`;
    g.fillText(s3, xCur, yStat);

    let subTxt = "40+ PUSH-UPS = -96% HEART RISK";
    let subCol = COL.mintHi;
    let subBg = "#0a2219";
    let subBorder = COL.mint;

    if (t >= tr.t_cta) {
      subTxt = "HOW MANY STRICT PUSH-UPS CAN YOU DO?";
      subCol = COL.gold; subBg = "#1e1908"; subBorder = COL.gold;
    } else if (t >= tr.t_41_shatter) {
      subTxt = "41+ PUSH-UPS: RATE 79 (-96%) · 1 OF 37 EVENTS";
      subCol = COL.mintHi; subBg = "#0a261a"; subBorder = COL.mint;
    } else if (t >= tr.t_treadmill) {
      subTxt = "FITTEST TREADMILL GROUP: 273 RATE (3.5x HIGHER)";
      subCol = COL.cyan; subBg = "#0a1c2d"; subBorder = COL.cyan;
    } else if (t >= tr.t_mayo_show) {
      subTxt = "MAYO CLINIC GOOD: AGE 25: 28 · 35: 21 · 45: 16";
      subCol = COL.gold; subBg = "#221a0a"; subBorder = COL.gold;
    } else if (t >= tr.t_tier2_start) {
      subTxt = "11-20 REPS: -64% RISK  ·  21-30 REPS: -84% RISK";
      subCol = COL.amber; subBg = "#24140b"; subBorder = COL.amber;
    } else if (t >= tr.t_base_peak) {
      subTxt = "0-10 REPS: 1,757 RATE · 15% 10-YR CARDIAC RISK";
      subCol = COL.crimHi; subBg = "#2b0f1c"; subBorder = COL.crim;
    }

    fillStrokeRRect(g, SPINE.x, 228, SPINE.w, 54, 16, subBg, subBorder, 2.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = subCol;
    g.font = `700 ${fitTextSize(g, subTxt, FONT_MONO, SPINE.w - 36, 24, 15)}px ${FONT_MONO}`;
    g.fillText(subTxt, cx, 255);
  }

  function drawEcgBar(g, t) {
    const tr = SIM.tr;
    const isCalm = t >= tr.t_41_shatter;
    const ecgCol = isCalm ? COL.mint : COL.crim;
    const bx = ARENA.x + 18, by = 324, bw = ARENA.w - 36, bh = 52;
    fillStrokeRRect(g, bx, by, bw, bh, 12, "#060b18", isCalm ? "#185a3d" : "#4a1b2c", 1.6);

    drawVectorHeart(g, bx + 28, by + 26 + Math.sin(t * (isCalm ? 6 : 11)) * 1.5, 11, ecgCol);

    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = ecgCol;
    g.font = `700 15px ${FONT_MONO}`;
    g.fillText(isCalm ? "41+ PUSH-UPS: 79 / 100K PY" : "HEART EVENT RATE / 100K PY", bx + 50, by + 26);

    // Live scrolling ECG waveform on right half of bar (x: 420..880)
    const wx0 = 430, wx1 = bx + bw - 18, ww = wx1 - wx0, wy = by + 28;
    const bpm = isCalm ? 62 : 104;
    const freq = bpm / 60.0;
    g.save();
    g.beginPath();
    for (let px = 0; px <= ww; px += 3) {
      const ph = ((t * freq - px / 140.0) % 1.0 + 1.0) % 1.0;
      let dy = 0;
      if (ph > 0.12 && ph < 0.18) dy = -5 * Math.sin(((ph - 0.12) / 0.06) * Math.PI);
      else if (ph >= 0.24 && ph < 0.28) dy = 6;
      else if (ph >= 0.28 && ph < 0.34) dy = -18 * Math.sin(((ph - 0.28) / 0.06) * Math.PI);
      else if (ph >= 0.34 && ph < 0.39) dy = 9 * Math.sin(((ph - 0.34) / 0.05) * Math.PI);
      else if (ph >= 0.50 && ph < 0.62) dy = -6 * Math.sin(((ph - 0.50) / 0.12) * Math.PI);
      const yy = wy + dy;
      if (px === 0) g.moveTo(wx0 + px, yy);
      else g.lineTo(wx0 + px, yy);
    }
    g.strokeStyle = ecgCol;
    g.lineWidth = 2.6;
    g.stroke();
    g.restore();
  }

  function drawArena(g, t) {
    const tr = SIM.tr;
    fillStrokeRRect(g, ARENA.x, ARENA.y, ARENA.w, ARENA.h, 24, "#080e1f", "#24355a", 2.2);
    drawEcgBar(g, t);

    // Subtle mid-scale reference line (1,000 / 100k py)
    const y1k = yForRate(1000);
    g.strokeStyle = "rgba(100,130,190,0.14)";
    g.lineWidth = 1.3;
    g.beginPath(); g.moveTo(ARENA.x + 14, y1k); g.lineTo(ARENA.r - 14, y1k); g.stroke();
    g.fillStyle = "rgba(148,163,184,0.45)";
    g.font = `700 14px ${FONT_MONO}`;
    g.textAlign = "left"; g.textBaseline = "bottom";
    g.fillText("1,000 / 100K PY", SHAFTS_META[1].x + 12, y1k - 4);

    // 5 vertical glass shafts
    for (let ci = 0; ci < 5; ci++) {
      const sm = SHAFTS_META[ci];
      const isHero = ci === 4 && t >= tr.t_41_shatter;
      const isActive =
        (ci === 0 && t < tr.t_tier2_start) ||
        (ci === 1 && t >= tr.t_tier2_start && t < tr.t_tier3_start) ||
        (ci === 2 && t >= tr.t_tier3_start && t < tr.t_mayo_show) ||
        (ci === 3 && t >= tr.t_mayo_show && t < tr.t_treadmill) ||
        (ci === 4 && t >= tr.t_41_shatter);

      const strokeCol = isHero ? COL.mint : (isActive ? COL.cyan : "#1e2e52");
      const lw = (isHero || isActive) ? 2.6 : 1.5;
      fillStrokeRRect(g, sm.x, CEIL_Y, sm.w, FLOOR_Y - CEIL_Y, 12, "rgba(11,18,38,0.68)", strokeCol, lw);
      g.fillStyle = "rgba(255,255,255,0.03)";
      g.fillRect(sm.x + 8, CEIL_Y + 8, 12, FLOOR_Y - CEIL_Y - 16);
    }

    // Col 4 (41+) Holographic Mystery Shield ("EXP ~?" -> Beat 4 "BEAT 273?") until Beat 5 shatter
    if (t < tr.t_41_shatter) {
      const sm = SHAFTS_META[4];
      const yGhostTop = yForRate(760);
      const pulse = 0.45 + 0.35 * Math.sin(t * 5.4);
      const sweepU = t === 0 ? 0.65 : clamp(0.65 + 0.35 * easeOutCubic(t / 0.40));
      const yCur = lerp(FLOOR_Y, yGhostTop, sweepU);

      g.save();
      g.fillStyle = `rgba(56,239,240,${(0.08 + 0.05 * pulse).toFixed(2)})`;
      g.fillRect(sm.x + 8, yCur, sm.w - 16, FLOOR_Y - yCur);
      g.setLineDash([10, 7]);
      g.strokeStyle = `rgba(56,239,240,${(0.68 + 0.28 * pulse).toFixed(2)})`;
      g.lineWidth = 2.6;
      g.strokeRect(sm.x + 8, yCur, sm.w - 16, FLOOR_Y - yCur);
      g.setLineDash([]);

      const showTreadPrompt = t >= tr.t_treadmill;
      fillStrokeRRect(g, sm.cx - 68, yCur + 16, 136, 56, 10, "rgba(8,22,40,0.94)", COL.cyan, 1.8);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyan;
      g.font = `700 21px ${FONT_MONO}`;
      g.fillText(showTreadPrompt ? "EXP ~273?" : "EXP ~?", sm.cx, yCur + 34);
      g.fillStyle = COL.soft;
      g.font = `700 13px ${FONT_MONO}`;
      g.fillText(showTreadPrompt ? "BEAT TREADMILL?" : "HEART RISK?", sm.cx, yCur + 56);
      g.restore();
    }

    // Discrete falling/bouncing blocks
    const landedTop = [0.0, 0.0, 0.0, 0.0, 0.0];
    for (const bl of SIM.blocks) {
      if (t < bl.drop_t) continue;
      const sm = SHAFTS_META[bl.col];
      const hPx = Math.max(8, bl.unit_val * PX_PER_RATE - 2.6);
      const yFinal = yForRate(bl.cum_after) + 1.3;

      let yDraw = yFinal;
      let squashY = 1.0;
      let isLanded = false;
      if (t >= bl.land_t) {
        isLanded = true;
        landedTop[bl.col] = Math.max(landedTop[bl.col], bl.cum_after);
        const dt = t - bl.land_t;
        if (dt < 0.13) {
          const bounce = Math.sin((dt / 0.13) * Math.PI) * Math.exp(-dt * 12);
          squashY = 1.0 - 0.12 * bounce;
          yDraw = yFinal + (1.0 - squashY) * hPx;
        }
      } else {
        const u = clamp((t - bl.drop_t) / Math.max(0.05, bl.land_t - bl.drop_t));
        const ySpawn = Math.max(CEIL_Y + 6, yFinal - 230);
        yDraw = lerp(ySpawn, yFinal, easeInCubic(u));
      }

      const pal = blockPalette(bl.col);
      const bx = sm.x + 9;
      const bw = sm.w - 18;
      const bh = Math.max(6, hPx * squashY);

      if (!isLanded) {
        const tg = g.createLinearGradient(0, yDraw - 36, 0, yDraw);
        tg.addColorStop(0, "rgba(255,255,255,0)");
        tg.addColorStop(1, pal.glow);
        g.fillStyle = tg;
        g.fillRect(bx + 6, yDraw - 36, bw - 12, 36);
      }

      const sg = g.createLinearGradient(bx, yDraw, bx, yDraw + bh);
      sg.addColorStop(0, pal.top);
      sg.addColorStop(0.32, pal.face);
      sg.addColorStop(1, pal.edge);
      fillStrokeRRect(g, bx, yDraw, bw, bh, 4, sg, "rgba(255,255,255,0.20)", 0.9);
    }

    // Horizontal Reference Gate: TREADMILL BEST (VO2MAX 57+) · 273 (reveals on Beat 4!)
    const yTread = yForRate(273);
    const shattered = t >= tr.t_41_shatter;
    if (t >= tr.t_treadmill) {
      const treadAlpha = easeOutCubic((t - tr.t_treadmill) / 0.35);
      const sweepX = shattered ? 740 : lerp(ARENA.x + 8, ARENA.r - 8, treadAlpha);
      g.save();
      g.globalAlpha = treadAlpha;
      g.setLineDash([10, 7]);
      g.strokeStyle = shattered ? COL.mint : COL.cyan;
      g.lineWidth = 3.0;
      g.beginPath(); g.moveTo(ARENA.x + 8, yTread); g.lineTo(sweepX, yTread); g.stroke();
      g.setLineDash([]);
      // Gate pill strictly >=23px Bold cleanly ABOVE line on right (x=554..900, y=1182..1216)
      const pCol = shattered ? COL.mint : COL.cyan;
      fillStrokeRRect(g, 554, yTread - 40, 346, 34, 10, "#070b18", pCol, 2.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = pCol;
      g.font = `700 23px ${FONT_SANS}`;
      g.fillText("TREADMILL BEST · 273", 727, yTread - 23);
      g.restore();
    }

    // Shockwave on 41+ shatter
    const dtS = t - tr.t_41_shatter;
    if (dtS >= 0 && dtS < 0.45) {
      const u = dtS / 0.45;
      g.save();
      g.globalAlpha = 1 - u;
      g.strokeStyle = COL.mint;
      g.lineWidth = 4 * (1 - u);
      g.beginPath();
      g.arc(828, yTread, 25 + 220 * easeOutCubic(u), 0, Math.PI * 2);
      g.stroke();
      g.restore();
    }

    // Floating Rate + Risk Reduction Badges anchored strictly to LANDED tops
    const riskTxt = ["BASELINE", "-64%", "-84%", "-75%", "-96%"];
    for (let ci = 0; ci < 5; ci++) {
      const val = landedTop[ci];
      if (val < 30) continue;
      const sm = SHAFTS_META[ci];
      const yTop = yForRate(val);
      let badgeY = yTop - 26;
      if (ci === 0 && val >= 1650) badgeY = yTop - 24;
      if (ci === 2 && Math.abs(badgeY - (yTread - 23)) < 32) badgeY = yTop - 32;
      if (ci === 3 && Math.abs(badgeY - (yTread - 23)) < 36) badgeY = yTop - 30;
      if (ci === 4) badgeY = yTop - 36;

      const pal = blockPalette(ci);
      const isHero = ci === 4;
      const bBg = isHero ? "#082418" : "#0a1122";
      const bW = isHero ? 140 : 122;
      fillStrokeRRect(g, sm.cx - bW / 2, badgeY - 24, bW, 48, 11, bBg, pal.face, 2.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      g.font = `700 22px ${FONT_MONO}`;
      g.fillText(`${Math.round(val)}`, sm.cx, badgeY - 7);
      g.fillStyle = isHero ? COL.mintHi : pal.top;
      g.font = `700 15px ${FONT_MONO}`;
      g.fillText(riskTxt[ci], sm.cx, badgeY + 13);
    }

    // 240 Hz Shards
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

    // Open Upper-Right Sky Context Card / Final CTA (x = 228..896, y = 412..680)
    // Completely clear of Col 0 (x <= 202) and Cols 1-4 (y >= 1045)!
    drawSkyCardOrCta(g, t);

    // Bottom Column Headers (y = 1368..1438)
    for (let ci = 0; ci < 5; ci++) {
      const sm = SHAFTS_META[ci];
      const isHero = ci === 4 && t >= tr.t_41_shatter;
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = isHero ? COL.mint : COL.white;
      g.font = `700 23px ${FONT_MONO}`;
      g.fillText(sm.label, sm.cx, 1384);
      g.fillStyle = isHero ? COL.mintHi : COL.dim;
      g.font = `700 15px ${FONT_MONO}`;
      g.fillText(ci === 4 ? "PUSH-UPS" : "REPS", sm.cx, 1412);
    }
  }

  function drawSkyCardOrCta(g, t) {
    const tr = SIM.tr;
    const bx = 224, by = 404, bw = 678, bh = 272;

    if (t >= tr.t_cta - 0.12) {
      const u = easeOutCubic((t - (tr.t_cta - 0.12)) / 0.30);
      const pulse = 0.5 + 0.5 * Math.sin(t * 6.0);
      g.save();
      g.globalAlpha = u;
      fillStrokeRRect(g, bx, by, bw, bh, 22, "#0a1228", COL.mint, 3.0);

      drawVectorHeart(g, bx + bw / 2, by + 34, 17, COL.mint, COL.gold);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      const line1 = "HOW MANY STRICT PUSH-UPS";
      const line2 = "CAN YOU DO RIGHT NOW?";
      g.font = `700 ${fitTextSize(g, line1, FONT_SANS, bw - 56, 31, 20)}px ${FONT_SANS}`;
      g.fillText(line1, bx + bw / 2, by + 80);
      g.font = `700 ${fitTextSize(g, line2, FONT_SANS, bw - 56, 31, 20)}px ${FONT_SANS}`;
      g.fillText(line2, bx + bw / 2, by + 118);

      fillStrokeRRect(g, bx + 110, by + 148, bw - 220, 48, 12, "#0b2419", COL.gold, 2.0);
      g.fillStyle = COL.goldHi;
      g.font = `700 24px ${FONT_MONO}`;
      g.fillText("DROP YOUR NUMBER BELOW", bx + bw / 2, by + 172);

      // Vector paper-plane send prompt
      const sendTxt = "SEND TO A FRIEND WHO ONLY DOES CARDIO";
      g.font = `700 20px ${FONT_SANS}`;
      const sw = g.measureText(sendTxt).width;
      const ix = bx + bw / 2 - sw / 2 - 22, iy = by + 232;
      g.fillStyle = pulse > 0.5 ? COL.cyan : COL.mint;
      g.beginPath();
      g.moveTo(ix - 13, iy - 7);
      g.lineTo(ix + 13, iy);
      g.lineTo(ix - 13, iy + 7);
      g.lineTo(ix - 6, iy);
      g.closePath();
      g.fill();
      g.fillText(sendTxt, bx + bw / 2 + 12, by + 233);
      g.restore();
      return;
    }

    // Dynamic upper-right context card during Beats 0-5
    let title = "BASELINE: 0-10 PUSH-UPS";
    let mainLine = "RATE: 1,757 / 100K PY (15% RISK)";
    let sub1 = "1,104 ACTIVE MEN · 10-YEAR FOLLOW-UP";
    let sub2 = "37 TOTAL HEART EVENTS RECORDED";
    let col = COL.crimHi;
    let border = COL.crim;

    if (t >= tr.t_41_shatter) {
      title = "41+ PUSH-UPS CRUSHED IT";
      mainLine = "RATE: 79 (-96% RISK)";
      sub1 = "ONLY 1 OF 37 EVENTS IN 10 YEARS";
      sub2 = "BEAT TREADMILL BEST (273) BY 3.5x";
      col = COL.mintHi; border = COL.mint;
    } else if (t >= tr.t_treadmill) {
      title = "VS. HOSPITAL TREADMILL";
      mainLine = "TOP VO2MAX RATE: 273 / 100K";
      sub1 = "EXPENSIVE SUBMAXIMAL STRESS TEST";
      sub2 = "NOT STATISTICALLY SIGNIFICANT (NS)";
      col = COL.cyan; border = COL.cyan;
    } else if (t >= tr.t_mayo_show) {
      title = "MAYO CLINIC GOOD TARGETS (MEN)";
      mainLine = "AGE 25: 28  ·  AGE 35: 21";
      sub1 = "AGE 45: 16  ·  AGE 55: 12  ·  AGE 65: 10";
      sub2 = "21-30 REPS ALREADY CUTS RISK 84%";
      col = COL.gold; border = COL.gold;
    } else if (t >= tr.t_tier2_start) {
      title = "BIGGEST EARLY DROP";
      mainLine = "11-20 REPS: -64% RISK (RATE 625)";
      sub1 = "CLEAR 20 REPS -> RISK DROPS 84%";
      sub2 = "10-YR HEART EVENTS PLUNGE IMMEDIATELY";
      col = COL.amber; border = COL.amber;
    }

    fillStrokeRRect(g, bx, by, bw, bh, 18, "#080e20", border, 2.2);
    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = col;
    g.font = `700 22px ${FONT_MONO}`;
    g.fillText(title, bx + 26, by + 40);

    g.fillStyle = COL.white;
    g.font = `700 ${fitTextSize(g, mainLine, FONT_SANS, bw - 52, 31, 20)}px ${FONT_SANS}`;
    g.fillText(mainLine, bx + 26, by + 102);

    g.fillStyle = COL.soft;
    g.font = `700 ${fitTextSize(g, sub1, FONT_MONO, bw - 52, 20, 15)}px ${FONT_MONO}`;
    g.fillText(sub1, bx + 26, by + 164);

    g.fillStyle = COL.dim;
    g.font = `700 ${fitTextSize(g, sub2, FONT_MONO, bw - 52, 19, 14)}px ${FONT_MONO}`;
    g.fillText(sub2, bx + 26, by + 216);

    // Clean pointer down toward Col 4 (79) when 41+ shatters
    if (t >= tr.t_41_shatter) {
      g.strokeStyle = COL.mint; g.lineWidth = 2.8;
      g.beginPath(); g.moveTo(828, by + bh); g.lineTo(828, yForRate(79) - 70); g.stroke();
    }
  }

  // Subtitles (y = 1465..1560, populated from t=0.00s)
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

    const mintKW = new Set(["forty", "one", "ninety-six", "ninetysix", "crushed", "nope", "eighty", "number"]);
    const crimKW = new Set(["ten", "highest", "danger", "risk", "heart", "three", "treadmill"]);
    const goldKW = new Set(["push-up", "push-ups", "pushup", "pushups", "mayo", "clinic", "sixty-four", "sixtyfour", "honest"]);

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
      const cw = tk.toLowerCase().replace(/[’]/g, "'").replace(/[.,:?!"']/g, "");
      let col = COL.white;
      if (mintKW.has(cw)) col = COL.mint;
      else if (crimKW.has(cw)) col = COL.crim;
      else if (goldKW.has(cw)) col = COL.gold;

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

    const bg = g.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, COL.bgTop);
    bg.addColorStop(1, COL.bgBot);
    g.fillStyle = bg;
    g.fillRect(0, 0, W, H);

    for (const st of SIM.stars) {
      const sy = ((st.y - t * st.sp) % H + H) % H;
      const b = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(t * 2.1 + st.ph));
      g.fillStyle = `rgba(170, 200, 255, ${(b * 0.38).toFixed(2)})`;
      g.beginPath();
      g.arc(st.x, sy, st.r, 0, Math.PI * 2);
      g.fill();
    }

    let shakeX = 0, shakeY = 0;
    const dtS = t - tr.t_41_shatter;
    if (dtS >= 0 && dtS < 0.34) {
      const mag = 9.0 * Math.exp(-dtS * 11.0);
      shakeX = Math.round(Math.sin(dtS * 95) * mag);
      shakeY = Math.round(Math.cos(dtS * 120) * mag * 0.7);
    }

    g.save();
    g.translate(shakeX, shakeY);
    drawArena(g, t);
    g.restore();

    drawTopHeader(g, t);
    drawSubtitlePill(g, t, activeSubtitle(t));

    g.fillStyle = COL.dim;
    g.font = `700 15px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("Source: Yang et al., JAMA Network Open (2019) · Mayo Clinic", SPINE.cx, 1595);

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
    parser = argparse.ArgumentParser(description="Render 40 Push-Up Heart Test Short.")
    parser.add_argument("--qa", default="", help="'auto' for keyframe PNGs or comma timestamps")
    args = parser.parse_args()

    dataset = load_pushup_dataset()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    print("[exp22] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    for bi in range(len(NARRATION_BEATS)):
        b0, b1 = beat_windows[bi]
        wc = sum(1 for w in NARRATION_BEATS[bi].split() if any(ch.isalnum() for ch in w))
        print(f"  Beat {bi} [{b0:.2f}s->{b1:.2f}s] ({wc / max(0.2, b1 - b0) * 60:.0f} wpm)")

    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside strict 35.0-42.5s window!"

    tr = build_triggers(beat_windows, beat_words, total_dur)
    blocks = build_block_schedule(tr)
    print(f"[exp22] Scheduled {len(blocks)} discrete risk blocks ({len(blocks) / total_dur:.2f}/sec)")

    total_frames = int(round(total_dur * FPS))
    print(f"[exp22] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    qa_targets = {
        min(total_frames - 1, int(round(0.10 * FPS))): "qa_01_frame0.png",
        min(total_frames - 1, int(round(5.00 * FPS))): "qa_02_early_drop.png",
        min(total_frames - 1, int(round((tr["t_mayo_show"] + 1.10) * FPS))): "qa_03_mayo_ages.png",
        min(total_frames - 1, int(round((tr["t_41_shatter"] + 0.22) * FPS))): "qa_04_shatter_41.png",
        min(total_frames - 1, int(round((tr["t_drop_cta"] + 0.25) * FPS))): "qa_05_finale_cta.png",
    }

    sim_cfg = {
        "fps": FPS,
        "totalDur": total_dur,
        "loopFade": LOOP_FADE_S,
        "tiers": dataset["tiers"],
        "blocks": blocks,
        "subtitles": subtitles,
        "triggers": {k: v for k, v in tr.items() if k != "bw"},
    }

    print(f"[exp22] Launching headless Chromium ({CHROME_PATH or 'playwright'})...")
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

        print("[exp22] Mixing 48 kHz stereo audio...")
        master_audio = synthesize_mix(voice, tr, blocks)
        pad = (-master_audio.shape[1]) % 1024
        if pad:
            master_audio = np.pad(master_audio, ((0, 0), (0, pad)))
        master_audio = np.nan_to_num(master_audio).astype(np.float32)

        peak = float(np.max(np.abs(master_audio)))
        rms_db = 20.0 * math.log10(max(1e-8, float(np.sqrt(np.mean(master_audio ** 2)))))
        print(f"[exp22] Audio stats: peak={peak:.3f}, RMS={rms_db:.1f} dBFS, samples={master_audio.shape[1]}")

        print(f"[exp22] Encoding 1080x1920 H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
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
    print(f"[exp22] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
