#!/usr/bin/env python3
"""
EXPERIMENT #20 — "The 10,000-Step Lie" [ep15, Instagram Track R&D]
1080x1920 @ 30fps | 48 kHz Stereo AAC | HTML5 Canvas 2D + Playwright + PyAV

Verified Primary Data (experiments/data/daily_steps_lancet_global.csv):
  - Ding et al., The Lancet Public Health (Aug 2025; 57 studies, 161,176 adults):
      * All-cause mortality risk vs 2,000 steps/day:
          3,000 -> -23% (HR 0.77)
          4,000 -> -36% (HR 0.64) — 36x return per step vs 7k->10k!
          ~5,391 -> curve inflection point
          7,000 -> -47% (HR 0.53) — 98% of the 10k mortality reduction!
          8,000 -> -48% (HR 0.52)
          10,000 -> -48% (HR 0.52) — only +1 pct pt over 7k (~1,095,000 extra steps/yr)
      * Outcomes at 7,000 vs 2,000:
          All-cause death -47%, Heart disease death -47%, Dementia -38%,
          Cancer death -37%, Falls -28%, Depressive symptoms -22%, Diabetes -14%
  - Althoff et al., Nature (Stanford smartphone step dataset, 717,527 users, 111 countries):
      * IND 4,297 · AUS 4,491 · USA 4,774 · CAN 4,819 · GLB 4,961 · DEU 5,205 · JPN 6,010 · HKG 6,880 (#1)
      * ZERO major countries average 7,000 steps/day.
  - Origin (1965): Yamasa Clock Co. (Japan) pedometer trademark "Manpo-kei" ("10,000-steps meter").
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
DATA_CSV = ROOT / "experiments" / "data" / "daily_steps_lancet_global.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_ten_thousand_step_lie_v3"
TTS_CACHE = OUT_DIR / "cache_ten_thousand_step_lie_tts"
OUT_VIDEO = OUT_DIR / "exp_ten_thousand_step_lie_v3.mp4"
LOOP_FADE_S = 0.0  # Hard seamless loop — zero outro fade

# v2 narrative thread: "The finish line is in the wrong place."
# hook (personal stake) -> origin (no science) -> real curve -> cost of the last 3K
# -> where YOU sit -> good-news twist (steepest gains are at the bottom) -> CTA loops to hook
NARRATION_BEATS = [
    "You've been chasing ten thousand steps. That number was an ad.",
    "In 1965, a Japanese company picked it to sell a step counter. No science.",
    "Then scientists finally checked. The big win comes at seven thousand. Death risk drops almost half.",
    "Those last three thousand steps? They buy you one percent. That's a million extra steps a year.",
    "So where are you? India, Australia, and America all average under five thousand steps.",
    "That's good news. The biggest drop comes first. Two thousand to four thousand already cuts risk by a third.",
    "Check your phone. Drop your daily average below. Then send this to someone chasing ten thousand.",
]
BEAT_GAPS = [0.26, 0.28, 0.28, 0.30, 0.30, 0.30]
LEAD_IN_S = 0.08
TAIL_PAD_S = 0.75

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "1965": ("1965", "nineteen", "sixty", "sixty-five", "five"),
    "10,000": ("10,000", "ten", "thousand"),
    "7,000": ("7,000", "seven", "thousand"),
    "5,000": ("5,000", "five", "thousand"),
    "4,000": ("4,000", "four", "thousand"),
    "2,000": ("2,000", "two", "thousand"),
    "3,000": ("3,000", "three", "thousand"),
    "1%": ("1%", "one", "percent"),
}


# ---------------------------------------------------------------------------
# Data Loading (Verified CSV)
# ---------------------------------------------------------------------------
def load_step_dataset() -> dict:
    curve: list[dict] = []
    outcomes_7k: list[dict] = []
    countries: list[dict] = []
    meta: list[dict] = []

    with DATA_CSV.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rtype = row["record_type"].strip()
            if rtype == "curve":
                curve.append({
                    "steps": int(row["steps_or_value"]),
                    "red": abs(int(row["effect_pct"])),  # risk reduction % >= 0
                    "hr": float(row["hr_value"]),
                    "label": row["label"].strip(),
                })
            elif rtype == "outcome_7k":
                outcomes_7k.append({
                    "key": row["key"].strip(),
                    "label": row["label"].strip(),
                    "red": abs(int(row["effect_pct"])),
                    "hr": float(row["hr_value"]),
                })
            elif rtype == "country":
                countries.append({
                    "code": row["key"].strip(),
                    "name": row["label"].strip(),
                    "steps": int(row["steps_or_value"]),
                })
            elif rtype == "meta":
                meta.append({
                    "key": row["key"].strip(),
                    "label": row["label"].strip(),
                    "value": int(row["steps_or_value"]),
                    "note": row["source_note"].strip(),
                })

    curve.sort(key=lambda r: r["steps"])
    assert len(curve) == 7, f"Expected 7 curve rows, got {len(curve)}"
    assert any(r["steps"] == 7000 and r["red"] == 47 for r in curve)
    assert any(r["steps"] == 10000 and r["red"] == 48 for r in curve)
    assert all(c["steps"] < 7000 for c in countries)

    featured_codes = ["IND", "AUS", "USA", "CAN", "DEU", "JPN", "HKG"]
    by_code = {c["code"]: c for c in countries}
    featured_countries = [by_code[cd] for cd in featured_codes]
    return {
        "curve": curve,
        "outcomes_7k": outcomes_7k,
        "countries": featured_countries,
        "global_avg": by_code["GLB"]["steps"],
        "meta": meta,
    }


# ---------------------------------------------------------------------------
# Edge-TTS WordBoundary Streaming & Silence Tightening (+0% Natural Speed)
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
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|step_lie_v2|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"stbeat_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"stbeat_{idx}_{h}.json"
        if not (mp3_path.exists() and mp3_path.stat().st_size > 500 and json_path.exists()):
            asyncio.run(_tts_save_with_words(txt, mp3_path, json_path))
        raw_evs = json.loads(json_path.read_text(encoding="utf-8"))
        arr, mapped_evs = decode_audio_48k_stereo(mp3_path, raw_evs)
        clips.append(arr)
        raw_words_per_beat.append(mapped_evs)

    # Ensure total_dur sits cleanly inside [35.0, 42.0]s using BEAT_GAPS / TAIL_PAD_S only
    gaps = list(BEAT_GAPS)
    tail_pad = TAIL_PAD_S
    speech_sum = sum(c.shape[1] / SAMPLE_RATE for c in clips)
    raw_total = LEAD_IN_S + speech_sum + sum(gaps) + tail_pad
    if raw_total > 41.8:
        scale_g = max(0.78, (41.5 - LEAD_IN_S - speech_sum - 0.45) / max(0.1, sum(gaps)))
        gaps = [max(0.24, min(0.36, g * scale_g)) for g in gaps]
        tail_pad = max(0.45, min(1.60, 41.5 - LEAD_IN_S - speech_sum - sum(gaps)))
    elif raw_total < 35.2:
        need = 35.4 - raw_total
        add_g = min(0.06, need / len(gaps))
        gaps = [min(0.36, g + add_g) for g in gaps]
        tail_pad = min(1.60, max(0.45, 35.4 - (LEAD_IN_S + speech_sum + sum(gaps))))

    beat_windows: list[tuple[float, float]] = []
    cursor = LEAD_IN_S
    for idx, clip in enumerate(clips):
        dur = clip.shape[1] / SAMPLE_RATE
        beat_windows.append((cursor, cursor + dur))
        gap = gaps[idx] if idx < len(gaps) else 0.0
        cursor += dur + gap
    total_dur = beat_windows[-1][1] + tail_pad
    assert 35.0 <= total_dur <= 42.0, f"Runtime {total_dur:.2f}s out of 35-42s spec!"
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
        dangling = {"a", "an", "the", "on", "in", "at", "to", "of", "for", "and", "or", "by", "from", "is", "it"}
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

    t_ad_hook = word_time(b0, ("ad",), bw[0][1] - 0.35)
    t_1965 = bw[1][0]
    t_counter = word_time(b1, ("counter", "step"), bw[1][1] - 1.35, min_t=bw[1][0] + 2.50)
    t_shatter = word_time(b1, ("no", "science"), bw[1][1] - 0.75, min_t=bw[1][0] + 3.40)

    # Beat 2: Lancet curve ascent 2K -> 7K (-47%)
    t_lancet = bw[2][0] - 0.12
    t_curve_start = word_time(b2, ("checked", "big", "win"), bw[2][0] + 1.25, min_t=bw[2][0] + 0.45)
    t_7k_hit = word_time(b2, ("seven", "7,000", "half"), bw[2][0] + 2.80, min_t=t_curve_start + 0.40)
    t_half_drop = word_time(b2, ("half", "drops"), bw[2][1] - 0.65, min_t=t_7k_hit + 0.25)

    # Beat 3: Grind 7K -> 10K (+1% only, +1.1M extra steps/yr)
    t_plateau = bw[3][0] - 0.12
    t_one_pct = word_time(b3, ("one", "percent", "1%"), bw[3][0] + 1.65, min_t=bw[3][0] + 0.70)
    t_million = word_time(b3, ("million",), bw[3][1] - 1.15, min_t=t_one_pct + 0.30)

    # Beat 4: Self-location countries (all 7 < 7,000)
    t_countries = bw[4][0] - 0.12
    t_ind = word_time(b4, ("india",), bw[4][0] + 1.25, min_t=bw[4][0] + 0.60)
    t_aus = word_time(b4, ("australia",), t_ind + 0.55, min_t=t_ind + 0.25)
    t_usa = word_time(b4, ("america",), t_aus + 0.65, min_t=t_aus + 0.30)
    t_can = min(t_usa + 0.42, word_time(b4, ("under", "five"), t_usa + 0.45, min_t=t_usa + 0.15))
    t_deu = min(t_can + 0.48, word_time(b4, ("not", "one"), bw[4][1] - 1.90, min_t=t_can + 0.20))
    t_jpn = t_deu + 0.44
    t_hkg = t_jpn + 0.44

    # Beat 5: 2K -> 4K = -36% vs 7K -> 10K = -1% (sharpest twist saved for final ~6-9s)
    t_twist = bw[5][0] - 0.12
    t_4k_jump = word_time(b5, ("four", "4,000"), bw[5][0] + 2.25, min_t=bw[5][0] + 1.10)
    t_third = word_time(b5, ("third",), bw[5][1] - 0.65, min_t=t_4k_jump + 0.35)

    # Beat 6: Personal phone CTA + send nudge (keep orbs climbing until final frame!)
    t_cta = bw[6][0] - 0.08
    t_phone = word_time(b6, ("phone",), bw[6][0] + 0.45)
    t_send = word_time(b6, ("send", "friend"), bw[6][1] - 1.05, min_t=t_cta + 1.40)

    tr = {
        "t_ad_hook": t_ad_hook,
        "t_1965": t_1965,
        "t_counter": t_counter,
        "t_shatter": t_shatter,
        "t_lancet": t_lancet,
        "t_curve_start": t_curve_start,
        "t_7k_hit": t_7k_hit,
        "t_half_drop": t_half_drop,
        "t_plateau": t_plateau,
        "t_one_pct": t_one_pct,
        "t_million": t_million,
        "t_countries": t_countries,
        "t_ind": t_ind,
        "t_aus": t_aus,
        "t_usa": t_usa,
        "t_can": t_can,
        "t_deu": t_deu,
        "t_jpn": t_jpn,
        "t_hkg": t_hkg,
        "t_twist": t_twist,
        "t_4k_jump": t_4k_jump,
        "t_third": t_third,
        "t_cta": t_cta,
        "t_phone": t_phone,
        "t_send": t_send,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp20] Beat windows & WordBoundary events:")
    for idx, ((b0s, b1s), ws) in enumerate(zip(bw, beat_words)):
        wc = sum(1 for w in NARRATION_BEATS[idx].split() if any(ch.isalnum() for ch in w))
        wpm = wc / max(0.2, b1s - b0s) * 60.0
        sample_w = ", ".join(f"{w['text']}@{w['t0']:.2f}" for w in ws[:12])
        print(f"  Beat {idx} [{b0s:.2f}s -> {b1s:.2f}s] ({b1s-b0s:.2f}s, {wpm:.0f} wpm): {sample_w}")
    print("[exp20] Key triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:16s} = {v:.2f}s")
    print(f"[exp20] Final hold after t_send = {total_dur - t_send:.2f}s (must be <= 3.50s)")
    return tr


# ---------------------------------------------------------------------------
# 48 kHz Stereo Audio Mix (Original 114 BPM Pulse Synth + Wide Ducking + SFX)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Crisp kinetic progression: Em -> C -> G -> D @ 114 BPM (1.90 Hz beat, 8.42s loop)
    beat_hz = 114.0 / 60.0
    bar_s = 8.0 / beat_hz
    pos = np.mod(t, bar_s) / bar_s

    root_f = np.select(
        [pos < 0.25, pos < 0.50, pos < 0.75],
        [82.41, 65.41, 98.00],
        default=73.42,
    )
    mid_f = np.select(
        [pos < 0.25, pos < 0.50, pos < 0.75],
        [246.94, 261.63, 293.66],
        default=293.66,
    )
    hi_f = np.select(
        [pos < 0.25, pos < 0.50, pos < 0.75],
        [329.63, 329.63, 392.00],
        default=369.99,
    )

    ph_bass = 2.0 * math.pi * np.cumsum(root_f) / SAMPLE_RATE
    bass = 0.26 * np.sin(ph_bass) + 0.08 * np.sin(2.0 * ph_bass)

    # Upbeat kinetic pulse-marimba envelope synchronized to 114 BPM
    beat_phase = np.mod(t * beat_hz, 1.0)
    pulse = 0.52 + 0.48 * np.exp(-beat_phase * 3.8)
    marimba_env = np.exp(-np.mod(t * beat_hz * 2.0, 1.0) * 9.5)

    ph_mid = 2.0 * math.pi * np.cumsum(mid_f) / SAMPLE_RATE
    ph_hi = 2.0 * math.pi * np.cumsum(hi_f) / SAMPLE_RATE
    pad_l = (0.075 * np.sin(ph_mid) + 0.055 * marimba_env * np.sin(ph_hi * 2.0))
    pad_r = (0.075 * np.sin(ph_hi) + 0.055 * marimba_env * np.sin(ph_mid * 2.0))

    tension = np.where(t >= tr["t_twist"], 1.12, 0.96).astype(np.float32)
    music = np.vstack([
        (bass * pulse * tension + pad_l).astype(np.float32),
        (bass * pulse * tension + pad_r).astype(np.float32),
    ])

    # Wide 0.75s anti-pumping ducking envelope (~0.085 under voice, ~0.19 in gaps)
    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    ker = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, ker, mode="same")
    duck = np.where(smooth_v > 0.012, 0.085, 0.19).astype(np.float32)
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
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.30 * amp * np.sin(4.0 * math.pi * f * lt)) * np.exp(-lt * decay)
        put(int(ts * SAMPLE_RATE), w.astype(np.float32), pan)

    def shatter(ts: float, seed: int = 65, amp: float = 1.0, pan: float = 0.76):
        dur = 0.38
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 118.0 * ((36.0 / 118.0) ** (lt / dur))
        sub = 0.22 * amp * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 10.0)
        nz = np.random.RandomState(seed).normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(nz, prepend=nz[0])
        glass = (
            0.095 * hp
            + 0.062 * np.sin(2.0 * math.pi * 2460.0 * lt)
            + 0.052 * np.sin(2.0 * math.pi * 3320.0 * lt)
            + 0.038 * np.sin(2.0 * math.pi * 4240.0 * lt)
        ) * amp * np.exp(-lt * 12.5)
        put(int(ts * SAMPLE_RATE), (sub + glass).astype(np.float32), pan)

    # Act 1: Smartwatch step-ticks + stamp thump + 1965 flip + stress crack + glass shatter
    ts_tick = 0.05
    while ts_tick < tr["t_ad_hook"] - 0.08:
        tone(ts_tick, 860.0, 0.015, 0.48, dur=0.035, decay=60.0)
        ts_tick += 0.25
    tone(tr["t_ad_hook"], 145.0, 0.075, 0.62, dur=0.14, decay=18.0)
    tone(tr["t_1965"], 520.0, 0.042, 0.50, dur=0.06, decay=45.0)
    tone(tr["t_counter"], 1860.0, 0.035, 0.50, dur=0.09, decay=32.0)
    shatter(tr["t_shatter"], seed=1965, amp=1.02, pan=0.50)

    # Act 2: Lancet staircase rising slab clinks (2K -> 7K) + milestone chord at 7K (-47%)
    rise_span = max(0.6, tr["t_7k_hit"] - tr["t_lancet"])
    for k in range(18):
        tk = tr["t_lancet"] + (k / 18.0) * rise_span
        tone(tk, 392.0 + k * 42.0, 0.022, 0.24 + 0.42 * (k / 18.0), dur=0.055, decay=44.0)
    tone(tr["t_7k_hit"], 783.99, 0.055, 0.56, dur=0.28, decay=10.0)
    tone(tr["t_half_drop"], 1046.50, 0.052, 0.58, dur=0.28, decay=9.5)

    # Plateau thud + rapid mechanical odometer ticks on million-step conveyor
    tone(tr["t_one_pct"], 138.0, 0.085, 0.72, dur=0.24, decay=11.0)
    tone(tr["t_million"], 164.81, 0.065, 0.74, dur=0.20, decay=13.0)
    for k in range(10):
        tone(tr["t_million"] + k * 0.11, 740.0 + (k % 3) * 80.0, 0.020, 0.42, dur=0.045, decay=55.0)

    # Act 3: 7 radar-ping country lane drops
    pins = [
        (tr["t_ind"], 440.0, 0.34),
        (tr["t_aus"], 466.2, 0.36),
        (tr["t_usa"], 493.9, 0.38),
        (tr["t_can"], 523.3, 0.40),
        (tr["t_deu"], 587.3, 0.44),
        (tr["t_jpn"], 659.3, 0.50),
        (tr["t_hkg"], 740.0, 0.54),
    ]
    for ts, f, pan in pins:
        tone(ts, f, 0.036, pan=pan, dur=0.13, decay=22.0)

    # Act 4: Ascending cyan slab-stack ticks on 2K->4K + triumphant verdict chord on t_third
    for k in range(12):
        tone(tr["t_4k_jump"] + k * 0.09, 523.25 + k * 48.0, 0.024, 0.32, dur=0.055, decay=42.0)
    tone(tr["t_third"], 987.77, 0.060, 0.50, dur=0.30, decay=9.0)
    tone(tr["t_third"] + 0.04, 1318.51, 0.045, 0.50, dur=0.28, decay=10.0)

    # Clean phone notification tap + send chime
    tone(tr["t_phone"], 880.0, 0.048, 0.30, dur=0.18, decay=15.0)
    tone(tr["t_phone"] + 0.06, 1174.66, 0.044, 0.32, dur=0.20, decay=14.0)
    tone(tr["t_send"], 1046.50, 0.048, 0.68, dur=0.26, decay=10.0)

    # Note: zero abrupt music fade-out at end so hard loop stays rich & continuous
    mixed = np.nan_to_num(np.tanh((voice * 1.32 + music + sfx) * 1.54)).astype(np.float32)
    return mixed


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D — 4-Act Kinetic Motion Graphics ("The Step Tracker Lie")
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
    bgBot: "#0b1124",
    panel: "#0a1022",
    stroke: "#24355a",
    white: "#f8faff",
    soft: "#bccae6",
    slate: "#94a3b8",
    dim: "#6c7fa6",
    gold: "#ffd63e",
    goldAmber: "#f59e0b",
    goldCap: "#fff7c8",
    crim: "#ff3b5c",
    crimHi: "#ff90a3",
    crimLo: "#6d1127",
    cyan: "#22d3ee",
    cyanHi: "#a5f3fc",
  };

  // Strict UI safe zones: ALL HUD, arena, cards, captions & footer inside x=56..906, y=95..1695
  const SPINE = { x: 56, w: 850, r: 906, cx: 481 };
  const ARENA = { x: 56, y: 310, w: 850, h: 1214, r: 906, b: 1524 };

  function clamp(v, a = 0, b = 1) { return v < a ? a : (v > b ? b : v); }
  function lerp(a, b, t) { return a + (b - a) * clamp(t); }
  function easeOutCubic(u) { u = clamp(u); return 1 - Math.pow(1 - u, 3); }
  function easeOutBack(u) {
    u = clamp(u);
    const c1 = 1.70158, c3 = c1 + 1;
    return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
  }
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

  function buildCurveLookup(pts) {
    const n = pts.length;
    const xs = pts.map(p => p.steps);
    const ys = pts.map(p => p.red);
    const d = [];
    for (let i = 0; i < n - 1; i++) {
      d.push((ys[i + 1] - ys[i]) / (xs[i + 1] - xs[i]));
    }
    const m = new Array(n).fill(0);
    m[0] = d[0];
    m[n - 1] = d[n - 2];
    for (let i = 1; i < n - 1; i++) {
      m[i] = (d[i - 1] * d[i] <= 0) ? 0 : 0.5 * (d[i - 1] + d[i]);
    }
    for (let i = 0; i < n - 1; i++) {
      if (d[i] === 0) { m[i] = 0; m[i + 1] = 0; }
      else {
        const a = m[i] / d[i], b = m[i + 1] / d[i];
        const sq = a * a + b * b;
        if (sq > 9) {
          const tau = 3 / Math.sqrt(sq);
          m[i] = tau * a * d[i];
          m[i + 1] = tau * b * d[i];
        }
      }
    }
    return function evalRed(steps) {
      if (steps <= xs[0]) return ys[0];
      if (steps >= xs[n - 1]) return ys[n - 1];
      let idx = 0;
      for (let i = 0; i < n - 1; i++) {
        if (steps >= xs[i] && steps <= xs[i + 1]) { idx = i; break; }
      }
      const h = xs[idx + 1] - xs[idx];
      const u = (steps - xs[idx]) / h;
      const u2 = u * u, u3 = u2 * u;
      const h00 = 2 * u3 - 3 * u2 + 1;
      const h10 = u3 - 2 * u2 + u;
      const h01 = -2 * u3 + 3 * u2;
      const h11 = u3 - u2;
      return clamp(h00 * ys[idx] + h10 * h * m[idx] + h01 * ys[idx + 1] + h11 * h * m[idx + 1], 0, 50);
    };
  }

  function buildSimData(cfg) {
    const tr = cfg.triggers;
    const rng = mulberry32(700010000);
    const stars = [];
    for (let i = 0; i < 80; i++) {
      stars.push({
        x: rng() * W,
        y: rng() * H,
        r: 0.9 + rng() * 1.8,
        ph: rng() * 6.28,
        sp: 10 + rng() * 16,
      });
    }

    const evalRed = buildCurveLookup(cfg.curve);

    // 64 pre-seeded 240Hz crystal/chrome shards exploding from pedometer center (481, 835)
    const rSh = mulberry32(196501);
    const shards = [];
    for (let i = 0; i < 64; i++) {
      const ang = (i / 64.0) * Math.PI * 2 + (rSh() - 0.5) * 0.28;
      const rad = 20 + rSh() * 185;
      const spd = 210 + rSh() * 480;
      shards.push({
        tStart: tr.t_shatter,
        cx: SPINE.cx + Math.cos(ang) * rad,
        cy: 835 + Math.sin(ang) * rad,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd - 90,
        rot0: rSh() * 6.28,
        vrot: (rSh() - 0.5) * 18,
        sz: 7 + rSh() * 12,
        col: i % 4 === 0 ? COL.white : (i % 3 === 0 ? COL.slate : (i % 2 === 0 ? COL.crimHi : COL.crim)),
      });
    }

    // Spider-web radial cracks for 1965 pedometer redline
    const rCr = mulberry32(196599);
    const cracks = [];
    for (let i = 0; i < 14; i++) {
      const a0 = (i / 14.0) * Math.PI * 2 + (rCr() - 0.5) * 0.22;
      const a1 = a0 + (rCr() - 0.5) * 0.35;
      const a2 = a1 + (rCr() - 0.5) * 0.40;
      cracks.push({
        a0, a1, a2,
        r1: 75 + rCr() * 40,
        r2: 165 + rCr() * 60,
        delay: rCr() * 0.18,
      });
    }

    // 8 step towers for Act 2 staircase (3K..10K)
    const towerSteps = [3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000];
    const towers = towerSteps.map((s, idx) => ({
      steps: s,
      red: evalRed(s),
      isPlateau: s > 7000,
      idx,
    }));

    // Upward gold energy sparks for Act 2 staircase
    const rSp = mulberry32(4748);
    const sparks = [];
    for (let i = 0; i < 28; i++) {
      sparks.push({
        phase: i / 28.0,
        steps: lerp(2800, 7100, rSp()),
        dx: (rSp() - 0.5) * 32,
        r: 2.5 + rSp() * 2.5,
      });
    }

    const pinTrigMap = {
      IND: tr.t_ind,
      AUS: tr.t_aus,
      USA: tr.t_usa,
      CAN: tr.t_can,
      DEU: tr.t_deu,
      JPN: tr.t_jpn,
      HKG: tr.t_hkg,
    };
    const countries = cfg.countries.map((ct, idx) => ({
      ...ct,
      tDrop: pinTrigMap[ct.code],
      rowY: 482 + idx * 96,
      sedentary: ct.steps < 5000,
    }));

    SIM = {
      cfg,
      tr,
      stars,
      evalRed,
      shards,
      cracks,
      towers,
      sparks,
      countries,
    };
  }

  // -------------------------------------------------------------------------
  // Pure Canvas2D Vector Icons (Zero Emojis / Zero Unicode Symbols)
  // -------------------------------------------------------------------------
  function drawFootprintIcon(g, cx, cy, scale, angle, col, alpha = 1.0) {
    g.save();
    g.globalAlpha *= alpha;
    g.translate(cx, cy);
    g.rotate(angle);
    g.scale(scale, scale);
    g.fillStyle = col;
    // Forefoot sole
    g.beginPath();
    g.ellipse(0, -6, 6.5, 9.5, 0, 0, Math.PI * 2);
    g.fill();
    // Heel pad
    g.beginPath();
    g.ellipse(0, 9, 5.0, 6.0, 0, 0, Math.PI * 2);
    g.fill();
    g.restore();
  }

  function drawHeartEcgIcon(g, cx, cy, col) {
    g.save();
    g.translate(cx, cy);
    g.fillStyle = col;
    g.beginPath();
    g.moveTo(0, 14);
    g.bezierCurveTo(-18, 2, -22, -13, -10, -15);
    g.bezierCurveTo(-4, -16, 0, -10, 0, -7);
    g.bezierCurveTo(0, -10, 4, -16, 10, -15);
    g.bezierCurveTo(22, -13, 18, 2, 0, 14);
    g.closePath();
    g.fill();

    // Crisp white ECG pulse across heart
    g.strokeStyle = "#0b1228";
    g.lineWidth = 2.6;
    g.lineCap = "round";
    g.lineJoin = "round";
    g.beginPath();
    g.moveTo(-14, -1);
    g.lineTo(-6, -1);
    g.lineTo(-2, -9);
    g.lineTo(3, 7);
    g.lineTo(7, -3);
    g.lineTo(14, -3);
    g.stroke();
    g.restore();
  }

  function drawBrainIcon(g, cx, cy, col) {
    g.save();
    g.translate(cx, cy);
    g.strokeStyle = col;
    g.lineWidth = 2.6;
    g.fillStyle = "rgba(34, 211, 238, 0.16)";
    // Left hemisphere
    g.beginPath();
    g.arc(-7, -3, 11, Math.PI * 0.45, Math.PI * 1.6);
    g.arc(-4, -9, 8, Math.PI * 1.1, Math.PI * 2.0);
    g.lineTo(0, 12);
    g.closePath();
    g.fill();
    g.stroke();
    // Right hemisphere
    g.beginPath();
    g.arc(7, -3, 11, -Math.PI * 0.6, Math.PI * 0.55);
    g.arc(4, -9, 8, -Math.PI * 1.0, 0);
    g.lineTo(0, 12);
    g.closePath();
    g.fill();
    g.stroke();
    // Neural synapse nodes
    g.fillStyle = COL.white;
    for (const [nx, ny] of [[-7, -4], [7, -4], [-5, 4], [5, 4]]) {
      g.beginPath();
      g.arc(nx, ny, 2.0, 0, Math.PI * 2);
      g.fill();
    }
    g.restore();
  }

  function drawShieldIcon(g, cx, cy, col) {
    g.save();
    g.translate(cx, cy);
    g.fillStyle = "rgba(255, 214, 62, 0.16)";
    g.strokeStyle = col;
    g.lineWidth = 2.6;
    g.beginPath();
    g.moveTo(0, -16);
    g.lineTo(14, -11);
    g.quadraticCurveTo(15, 6, 0, 17);
    g.quadraticCurveTo(-15, 6, -14, -11);
    g.closePath();
    g.fill();
    g.stroke();

    // Inner checkmark
    g.strokeStyle = COL.white;
    g.lineWidth = 2.8;
    g.lineCap = "round";
    g.lineJoin = "round";
    g.beginPath();
    g.moveTo(-6, 0);
    g.lineTo(-1, 5);
    g.lineTo(7, -5);
    g.stroke();
    g.restore();
  }

  function drawCountryFlag(g, code, x, y, w, h) {
    g.save();
    rrectPath(g, x, y, w, h, 4);
    g.clip();

    if (code === "IND") {
      g.fillStyle = "#ff9933"; g.fillRect(x, y, w, h / 3);
      g.fillStyle = "#ffffff"; g.fillRect(x, y + h / 3, w, h / 3);
      g.fillStyle = "#138808"; g.fillRect(x, y + (2 * h) / 3, w, h / 3);
      g.strokeStyle = "#000080"; g.lineWidth = 1.6;
      g.beginPath(); g.arc(x + w / 2, y + h / 2, h / 7.5, 0, Math.PI * 2); g.stroke();
    } else if (code === "AUS") {
      g.fillStyle = "#00247d"; g.fillRect(x, y, w, h);
      // Union Jack mini canton
      const cw = w * 0.48, ch = h * 0.52;
      g.fillStyle = "#ffffff";
      g.fillRect(x, y + ch * 0.36, cw, ch * 0.28);
      g.fillRect(x + cw * 0.38, y, cw * 0.24, ch);
      g.fillStyle = "#cf142b";
      g.fillRect(x, y + ch * 0.42, cw, ch * 0.16);
      g.fillRect(x + cw * 0.43, y, cw * 0.14, ch);
      // Southern Cross stars
      g.fillStyle = "#ffffff";
      for (const [sx, sy, sr] of [[0.24, 0.76, 2.6], [0.76, 0.26, 2.0], [0.68, 0.50, 2.0], [0.84, 0.46, 1.8], [0.75, 0.76, 2.2]]) {
        g.beginPath(); g.arc(x + w * sx, y + h * sy, sr, 0, Math.PI * 2); g.fill();
      }
    } else if (code === "USA") {
      const sh = h / 7;
      for (let i = 0; i < 7; i++) {
        g.fillStyle = i % 2 === 0 ? "#cf142b" : "#ffffff";
        g.fillRect(x, y + i * sh, w, sh + 0.6);
      }
      g.fillStyle = "#0a3161";
      g.fillRect(x, y, w * 0.46, sh * 4);
      g.fillStyle = "#ffffff";
      for (let ry = 0; ry < 3; ry++) {
        for (let rx = 0; rx < 4; rx++) {
          g.beginPath();
          g.arc(x + 4.5 + rx * 4.8, y + 4 + ry * 5.2, 1.0, 0, Math.PI * 2);
          g.fill();
        }
      }
    } else if (code === "CAN") {
      g.fillStyle = "#d80621"; g.fillRect(x, y, w * 0.26, h);
      g.fillStyle = "#ffffff"; g.fillRect(x + w * 0.26, y, w * 0.48, h);
      g.fillStyle = "#d80621"; g.fillRect(x + w * 0.74, y, w * 0.26, h);
      // Stylized geometric maple center
      const mx = x + w / 2, my = y + h / 2;
      g.beginPath();
      g.moveTo(mx, my - 8);
      g.lineTo(mx + 3, my - 3);
      g.lineTo(mx + 8, my - 3);
      g.lineTo(mx + 4, my + 2);
      g.lineTo(mx + 5, my + 6);
      g.lineTo(mx + 1, my + 5);
      g.lineTo(mx + 1, my + 9);
      g.lineTo(mx - 1, my + 9);
      g.lineTo(mx - 1, my + 5);
      g.lineTo(mx - 5, my + 6);
      g.lineTo(mx - 4, my + 2);
      g.lineTo(mx - 8, my - 3);
      g.lineTo(mx - 3, my - 3);
      g.closePath();
      g.fill();
    } else if (code === "DEU") {
      g.fillStyle = "#111319"; g.fillRect(x, y, w, h / 3);
      g.fillStyle = "#dd0000"; g.fillRect(x, y + h / 3, w, h / 3);
      g.fillStyle = "#ffce00"; g.fillRect(x, y + (2 * h) / 3, w, h / 3);
    } else if (code === "JPN") {
      g.fillStyle = "#ffffff"; g.fillRect(x, y, w, h);
      g.fillStyle = "#bc002d";
      g.beginPath(); g.arc(x + w / 2, y + h / 2, h * 0.29, 0, Math.PI * 2); g.fill();
    } else if (code === "HKG") {
      g.fillStyle = "#de2910"; g.fillRect(x, y, w, h);
      g.fillStyle = "#ffffff";
      const cx = x + w / 2, cy = y + h / 2;
      for (let p = 0; p < 5; p++) {
        const a = (p * Math.PI * 2) / 5 - Math.PI / 2;
        g.beginPath();
        g.ellipse(cx + Math.cos(a) * 5.2, cy + Math.sin(a) * 5.2, 3.8, 2.0, a + 0.4, 0, Math.PI * 2);
        g.fill();
      }
    }
    g.restore();

    // Subtle frame outline
    rrectPath(g, x, y, w, h, 4);
    g.strokeStyle = "#3a4f7c";
    g.lineWidth = 1.5;
    g.stroke();
  }

  function drawPaperPlaneIcon(g, cx, cy, col, scale = 1.0, trail = 0.0) {
    g.save();
    g.translate(cx, cy);
    g.scale(scale, scale);

    if (trail > 0.05) {
      g.strokeStyle = COL.cyan;
      g.lineWidth = 2.6;
      g.lineCap = "round";
      g.globalAlpha *= clamp(trail);
      for (const [yOff, xLen] of [[-8, 34], [0, 44], [8, 28]]) {
        g.beginPath();
        g.moveTo(-24 - xLen * trail, yOff);
        g.lineTo(-22, yOff);
        g.stroke();
      }
      g.globalAlpha /= clamp(trail);
    }

    g.fillStyle = col;
    g.beginPath();
    g.moveTo(-18, -14);
    g.lineTo(20, 0);
    g.lineTo(-18, 14);
    g.lineTo(-10, 0);
    g.closePath();
    g.fill();
    g.strokeStyle = COL.white;
    g.lineWidth = 1.6;
    g.beginPath();
    g.moveTo(-10, 0);
    g.lineTo(20, 0);
    g.stroke();
    g.restore();
  }

  function drawCheckCircleIcon(g, cx, cy, r, col) {
    g.save();
    g.translate(cx, cy);
    g.fillStyle = col;
    g.beginPath();
    g.arc(0, 0, r, 0, Math.PI * 2);
    g.fill();
    g.strokeStyle = "#080e1f";
    g.lineWidth = 3.0;
    g.lineCap = "round";
    g.lineJoin = "round";
    g.beginPath();
    g.moveTo(-r * 0.42, 0);
    g.lineTo(-r * 0.10, r * 0.36);
    g.lineTo(r * 0.45, -r * 0.34);
    g.stroke();
    g.restore();
  }

  function drawCommentIcon(g, cx, cy, col) {
    g.save();
    g.translate(cx, cy);
    g.strokeStyle = col;
    g.fillStyle = "#0a1730";
    g.lineWidth = 2.8;
    g.beginPath();
    g.moveTo(-22, -18);
    g.lineTo(22, -18);
    g.quadraticCurveTo(28, -18, 28, -12);
    g.lineTo(28, 10);
    g.quadraticCurveTo(28, 16, 22, 16);
    g.lineTo(-6, 16);
    g.lineTo(-18, 26);
    g.lineTo(-16, 16);
    g.lineTo(-22, 16);
    g.quadraticCurveTo(-28, 16, -28, 10);
    g.lineTo(-28, -12);
    g.quadraticCurveTo(-28, -18, -22, -18);
    g.closePath();
    g.fill();
    g.stroke();
    // "#" step number symbol inside bubble
    g.fillStyle = COL.gold;
    g.font = `700 24px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("#", 0, -1);
    g.restore();
  }

  // -------------------------------------------------------------------------
  // Header Hook (y = 0..296)
  // -------------------------------------------------------------------------
  function drawHeaderHook(g, t) {
    const tr = SIM.tr;

    // Top 3-color brand stripe
    g.fillStyle = COL.gold; g.fillRect(0, 0, W / 3, 8);
    g.fillStyle = COL.cyan; g.fillRect(W / 3, 0, W / 3, 8);
    g.fillStyle = COL.crim; g.fillRect(2 * W / 3, 0, W / 3, 8);

    // Kicker pill (y = 95..133)
    fillStrokeRRect(g, 96, 95, 770, 38, 19, "#0c142a", "#2b3e6b", 1.8);
    g.fillStyle = COL.soft;
    g.font = `700 22px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("THE LANCET PUBLIC HEALTH · 57 STUDIES · 161K ADULTS", SPINE.cx, 114);

    // Tier 1 Giant Contrast Stat: -47% AT 7,000 STEPS vs -48% AT 10,000 STEPS
    const cxL = SPINE.cx - 178;
    const cxR = SPINE.cx + 178;
    const yStat = 176;
    const ySub = 222;

    // Reactive radial bloom pulses when 7K (-47%) and 10K (-48%) are spoken/revealed
    const dt7k = t - tr.t_7k_hit;
    const glow7 = (dt7k >= 0 && dt7k < 1.8) ? Math.exp(-dt7k * 1.8) * 0.28 : 0.0;
    const dt10k = t - tr.t_one_pct;
    const glow10 = (dt10k >= 0 && dt10k < 1.8) ? Math.exp(-dt10k * 1.8) * 0.28 : 0.0;

    const gL = g.createRadialGradient(cxL, yStat, 8, cxL, yStat, 145);
    gL.addColorStop(0, `rgba(255, 214, 62, ${(0.20 + glow7).toFixed(2)})`);
    gL.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = gL;
    g.fillRect(cxL - 150, 134, 300, 108);

    const gR = g.createRadialGradient(cxR, yStat, 8, cxR, yStat, 145);
    gR.addColorStop(0, `rgba(255, 59, 92, ${(0.18 + glow10).toFixed(2)})`);
    gR.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = gR;
    g.fillRect(cxR - 150, 134, 300, 108);

    g.textAlign = "center"; g.textBaseline = "middle";
    g.font = `700 80px ${FONT_SANS}`;
    g.fillStyle = COL.gold;
    g.fillText("-47%", cxL, yStat);

    g.font = `700 16px ${FONT_MONO}`;
    g.fillStyle = COL.goldCap;
    g.fillText("AT 7,000 STEPS", cxL, ySub);

    g.font = `700 44px ${FONT_SANS}`;
    g.fillStyle = COL.slate;
    g.fillText("vs", SPINE.cx, yStat + 6);

    g.font = `700 80px ${FONT_SANS}`;
    g.fillStyle = COL.crim;
    g.fillText("-48%", cxR, yStat);

    g.font = `700 16px ${FONT_MONO}`;
    g.fillStyle = COL.crimHi;
    g.fillText("AT 10,000 STEPS", cxR, ySub);

    // Tier 2 Contradiction Banner with smooth clipped vertical slide transitions (y = 242..294)
    const stages = [
      [0.00, "7,000 STEPS = 98% OF THE 10,000-STEP GAIN", COL.gold],
      [tr.t_lancet, "THE LANCET CURVE: DEATH RISK VS. DAILY STEPS", COL.gold],
      [tr.t_plateau, "LAST 3,000 STEPS: -1% ONLY · +1.1M STEPS / YR", COL.crim],
      [tr.t_countries, "WHERE DO YOU SIT? MOST ARE ON THE STEEP PART", COL.cyan],
      [tr.t_twist, "FIRST 2,000 STEPS: -36% · LAST 3,000: -1%", COL.gold],
      [tr.t_cta, "CHECK YOUR PHONE · DROP YOUR DAILY AVERAGE", COL.cyan],
    ];
    let stIdx = 0;
    for (let i = 0; i < stages.length; i++) {
      if (t >= stages[i][0]) stIdx = i;
    }
    const curStage = stages[stIdx];
    const prevStage = stIdx > 0 ? stages[stIdx - 1] : curStage;
    const transDur = 0.28;
    const dtSt = t - curStage[0];
    const isTrans = stIdx > 0 && dtSt >= 0 && dtSt < transDur;
    const uTrans = isTrans ? easeOutCubic(dtSt / transDur) : 1.0;

    const bx = SPINE.x, by = 242, bw = SPINE.w, bh = 52;
    fillStrokeRRect(g, bx, by, bw, bh, 16, "#0d152b", curStage[2], 2.2);

    g.save();
    rrectPath(g, bx + 2, by + 2, bw - 4, bh - 4, 14);
    g.clip();
    g.textAlign = "center"; g.textBaseline = "middle";
    if (isTrans) {
      const szPrev = fitTextSize(g, prevStage[1], FONT_SANS, bw - 36, 29, 19);
      g.globalAlpha = 1.0 - uTrans;
      g.fillStyle = COL.white;
      g.font = `700 ${szPrev}px ${FONT_SANS}`;
      g.fillText(prevStage[1], SPINE.cx, by + bh / 2 - 48 * uTrans);

      const szCur = fitTextSize(g, curStage[1], FONT_SANS, bw - 36, 29, 19);
      g.globalAlpha = uTrans;
      g.fillStyle = COL.white;
      g.font = `700 ${szCur}px ${FONT_SANS}`;
      g.fillText(curStage[1], SPINE.cx, by + bh / 2 + 48 * (1 - uTrans));
    } else {
      const szCur = fitTextSize(g, curStage[1], FONT_SANS, bw - 36, 29, 19);
      g.fillStyle = COL.white;
      g.font = `700 ${szCur}px ${FONT_SANS}`;
      g.fillText(curStage[1], SPINE.cx, by + bh / 2 + 1);
    }
    g.restore();
  }

  // -------------------------------------------------------------------------
  // ACT 1: Smartwatch Chasing 10K -> Morph to 1965 Pedometer -> Glass Shatter
  // Active: t = 0.00s .. t_lancet + 0.35s
  // -------------------------------------------------------------------------
  function drawAct1WatchAndPedometer(g, t) {
    const tr = SIM.tr;
    if (t > tr.t_lancet + 0.38) return;

    const act1FadeOut = 1 - smoothstep(tr.t_lancet - 0.12, tr.t_lancet + 0.34, t);
    if (act1FadeOut <= 0.01) return;

    g.save();
    g.globalAlpha = act1FadeOut;

    const flipU = smoothstep(tr.t_1965, tr.t_1965 + 0.36, t);
    const isPedometer = flipU >= 0.5;
    const isShattered = t >= tr.t_shatter;

    // Top 2 HUD cards (y = 344..444)
    const hudLeftFill = "#0d162e";
    const hudLeftStroke = isPedometer ? COL.crim : COL.stroke;
    fillStrokeRRect(g, 88, 344, 378, 100, 18, hudLeftFill, hudLeftStroke, 2.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.font = `700 18px ${FONT_MONO}`;
    g.fillStyle = COL.soft;
    g.fillText(isPedometer ? "ORIGIN" : "DAILY TARGET", 277, 372);
    g.font = `700 32px ${FONT_SANS}`;
    g.fillStyle = isPedometer ? COL.gold : COL.crim;
    g.fillText(isPedometer ? "1965 · JAPAN" : "10,000 STEPS", 277, 412);

    const statusAd = t >= tr.t_ad_hook;
    const rightStroke = isPedometer ? COL.crim : (statusAd ? COL.crim : "#4c1d2c");
    const rightFill = (isPedometer || statusAd) ? "#230b16" : "#150e20";
    fillStrokeRRect(g, 496, 344, 378, 100, 18, rightFill, rightStroke, 2.4);
    g.font = `700 18px ${FONT_MONO}`;
    g.fillStyle = COL.soft;
    g.fillText(isPedometer ? "CLINICAL TRIALS" : "STATUS", 685, 372);
    g.font = `700 32px ${FONT_SANS}`;
    if (isPedometer) {
      g.fillStyle = COL.crim;
      g.fillText("ZERO", 685, 412);
    } else if (statusAd) {
      g.fillStyle = COL.gold;
      g.fillText("MARKETING AD", 685, 412);
    } else {
      const pulse = 0.72 + 0.28 * Math.sin(t * 9.0);
      g.fillStyle = `rgba(255, 59, 92, ${pulse.toFixed(2)})`;
      g.fillText("INCOMPLETE", 685, 412);
    }

    // Center Dial: Smartwatch -> Coin Flip -> 1965 Manpo-kei Pedometer -> Shatter!
    const cx = SPINE.cx, cy = 835, R = 245;

    if (!isShattered) {
      const flipScaleX = Math.max(0.05, Math.abs(Math.cos(flipU * Math.PI)));
      const flipPop = 1.0 + 0.05 * Math.sin(flipU * Math.PI);

      g.save();
      g.translate(cx, cy);
      g.scale(flipScaleX * flipPop, flipPop);

      if (!isPedometer) {
        // --- SMARTWATCH CHASING 10,000 ---
        // Band lugs
        fillStrokeRRect(g, -84, -R - 42, 168, 56, 14, "#121b33", "#2b3e6b", 2);
        fillStrokeRRect(g, -84, R - 14, 168, 56, 14, "#121b33", "#2b3e6b", 2);
        // Side rotary crown
        fillStrokeRRect(g, R - 4, -26, 22, 52, 7, "#283960", COL.slate, 2);

        // Outer metallic casing
        const bezelGrad = g.createLinearGradient(-R, -R, R, R);
        bezelGrad.addColorStop(0, "#243458");
        bezelGrad.addColorStop(0.5, "#11192e");
        bezelGrad.addColorStop(1, "#2a3c66");
        g.fillStyle = bezelGrad;
        g.beginPath(); g.arc(0, 0, R + 12, 0, Math.PI * 2); g.fill();
        g.strokeStyle = "#486196"; g.lineWidth = 3; g.stroke();

        // Dark OLED face
        g.fillStyle = "#060b18";
        g.beginPath(); g.arc(0, 0, R - 4, 0, Math.PI * 2); g.fill();

        // Continuous active climb on Frame 0: sweeps 7,350 -> 9,998 over 0..t_ad_hook
        const sweepU = clamp(t / Math.max(0.5, tr.t_ad_hook));
        const curSteps = t < tr.t_ad_hook
          ? Math.round(lerp(7350, 9998, easeOutCubic(sweepU)))
          : 9998 - Math.round(2 * (0.5 + 0.5 * Math.sin(t * 14)));
        const frac = curSteps / 10000.0;

        // 60 radial telemetry ticks
        for (let i = 0; i < 60; i++) {
          const ang = -Math.PI * 0.5 + (i / 60.0) * Math.PI * 2;
          const lit = (i / 60.0) <= frac;
          const rIn = (i % 5 === 0) ? R - 30 : R - 22;
          g.strokeStyle = lit ? (statusAd ? COL.crim : COL.gold) : "rgba(108, 127, 166, 0.25)";
          g.lineWidth = (i % 5 === 0) ? 3.2 : 1.6;
          g.beginPath();
          g.moveTo(Math.cos(ang) * rIn, Math.sin(ang) * rIn);
          g.lineTo(Math.cos(ang) * (R - 10), Math.sin(ang) * (R - 10));
          g.stroke();
        }

        // Background track ring
        const rRing = R - 52;
        g.strokeStyle = "#172342";
        g.lineWidth = 22;
        g.lineCap = "round";
        g.beginPath(); g.arc(0, 0, rRing, 0, Math.PI * 2); g.stroke();

        // Active glowing step ring arc
        const endAng = -Math.PI * 0.5 + frac * Math.PI * 2;
        const arcCol = statusAd ? COL.crim : COL.gold;
        g.strokeStyle = arcCol;
        g.lineWidth = 22;
        g.beginPath(); g.arc(0, 0, rRing, -Math.PI * 0.5, endAng); g.stroke();

        // Bright orbiting energy tip + sparks
        const tx = Math.cos(endAng) * rRing;
        const ty = Math.sin(endAng) * rRing;
        g.fillStyle = COL.white;
        g.beginPath(); g.arc(tx, ty, 11, 0, Math.PI * 2); g.fill();
        for (let k = 0; k < 4; k++) {
          const spA = endAng - 0.08 - k * 0.11 + Math.sin(t * 15 + k) * 0.03;
          const spR = rRing + Math.sin(t * 18 + k * 2) * 8;
          g.fillStyle = k % 2 === 0 ? COL.cyan : COL.goldCap;
          g.beginPath(); g.arc(Math.cos(spA) * spR, Math.sin(spA) * spR, 4.2 - k * 0.7, 0, Math.PI * 2); g.fill();
        }

        // Center numerical readout
        g.textAlign = "center"; g.textBaseline = "middle";
        g.fillStyle = COL.white;
        g.font = `700 68px ${FONT_MONO}`;
        g.fillText(curSteps.toLocaleString("en-US"), 0, -24);

        g.fillStyle = COL.crimHi;
        g.font = `700 22px ${FONT_MONO}`;
        g.fillText("/ 10,000 GOAL", 0, 28);

        // Alternating animated footprints below readout
        const cadence = Math.sin(t * 10.5);
        drawFootprintIcon(g, -22, 92 + cadence * 5, 1.25, -0.15, COL.gold, 0.70 + 0.30 * Math.max(0, cadence));
        drawFootprintIcon(g, 22, 92 - cadence * 5, 1.25, 0.15, COL.cyan, 0.70 + 0.30 * Math.max(0, -cadence));

      } else {
        // --- RETRO 1965 YAMASA "MANPO-KEI" MECHANICAL PEDOMETER ---
        // Top vintage belt clip loop
        g.strokeStyle = "#cbd5e1";
        g.lineWidth = 10;
        g.beginPath(); g.arc(0, -R - 14, 34, Math.PI * 0.9, Math.PI * 2.1); g.stroke();

        // Brushed chrome/silver vintage body
        const chGrad = g.createLinearGradient(-R, -R, R, R);
        chGrad.addColorStop(0, "#d9e2f2");
        chGrad.addColorStop(0.5, "#64748b");
        chGrad.addColorStop(1, "#cbd5e1");
        g.fillStyle = chGrad;
        g.beginPath(); g.arc(0, 0, R + 12, 0, Math.PI * 2); g.fill();
        g.strokeStyle = COL.crim; g.lineWidth = 5;
        g.beginPath(); g.arc(0, 0, R + 2, 0, Math.PI * 2); g.stroke();

        // Retro dark crimson/cream dial face
        g.fillStyle = "#160c1a";
        g.beginPath(); g.arc(0, 0, R - 10, 0, Math.PI * 2); g.fill();
        g.strokeStyle = "rgba(255, 144, 163, 0.35)";
        g.lineWidth = 2;
        g.beginPath(); g.arc(0, 0, R - 20, 0, Math.PI * 2); g.stroke();

        // Speedometer analog dial across upper arc (165 deg -> 375 deg) so needle stays above odometer!
        const ang0 = Math.PI * 0.92, angSpan = Math.PI * 1.16;
        const dialSweep = easeOutCubic(clamp((t - (tr.t_1965 + 0.25)) / Math.max(0.6, tr.t_counter - (tr.t_1965 + 0.25))));
        const odoSteps = Math.round(dialSweep * 10000);

        for (let i = 0; i <= 20; i++) {
          const u = i / 20.0;
          const a = ang0 + u * angSpan;
          const maj = i % 4 === 0;
          g.strokeStyle = u >= 0.8 ? COL.crim : COL.soft;
          g.lineWidth = maj ? 3.6 : 1.8;
          g.beginPath();
          g.moveTo(Math.cos(a) * (R - (maj ? 48 : 36)), Math.sin(a) * (R - (maj ? 48 : 36)));
          g.lineTo(Math.cos(a) * (R - 22), Math.sin(a) * (R - 22));
          g.stroke();

          if (maj) {
            const lbl = i === 0 ? "0" : `${i / 2}K`;
            g.fillStyle = u >= 0.8 ? COL.crimHi : COL.white;
            g.font = `700 18px ${FONT_MONO}`;
            g.textAlign = "center"; g.textBaseline = "middle";
            g.fillText(lbl, Math.cos(a) * (R - 72), Math.sin(a) * (R - 72));
          }
        }

        // Top plate label
        g.textAlign = "center"; g.textBaseline = "middle";
        g.fillStyle = COL.crimHi;
        g.font = `700 20px ${FONT_MONO}`;
        g.fillText("1965 · JAPAN", 0, -104);
        g.fillStyle = COL.gold;
        g.font = `700 32px ${FONT_SANS}`;
        g.fillText('"MANPO-KEI"', 0, -68);

        // Mechanical 5-drum odometer box (digits rolling up to 1 0 0 0 0 cleanly below needle arc)
        const str5 = String(odoSteps).padStart(5, "0");
        fillStrokeRRect(g, -92, 56, 184, 50, 8, "#070910", "#94a3b8", 2.2);
        for (let d = 0; d < 5; d++) {
          const dx = -92 + d * 36.8;
          if (d > 0) {
            g.strokeStyle = "#334155"; g.lineWidth = 1.5;
            g.beginPath(); g.moveTo(dx, 58); g.lineTo(dx, 104); g.stroke();
          }
          g.fillStyle = odoSteps >= 10000 ? COL.crim : COL.white;
          g.font = `700 28px ${FONT_MONO}`;
          g.fillText(str5[d], dx + 18.4, 82);
        }
        g.fillStyle = COL.soft;
        g.font = `700 16px ${FONT_MONO}`;
        g.fillText("10,000-STEPS METER", 0, 128);

        // Mechanical red needle driving cleanly to 10,000 then quivering on redline
        let nAng = ang0 + dialSweep * angSpan;
        if (t >= tr.t_counter) {
          nAng += Math.sin((t - tr.t_counter) * 75) * 0.045;
        }
        g.strokeStyle = COL.crim;
        g.lineWidth = 6.5;
        g.lineCap = "round";
        g.beginPath();
        g.moveTo(0, 0);
        g.lineTo(Math.cos(nAng) * (R - 64), Math.sin(nAng) * (R - 64));
        g.stroke();
        g.fillStyle = COL.white;
        g.beginPath(); g.arc(0, 0, 14, 0, Math.PI * 2); g.fill();
        g.strokeStyle = COL.crim; g.lineWidth = 4; g.stroke();

        // Spider-web glass cracks propagating at t_counter..t_shatter
        if (t >= tr.t_counter) {
          const dtCr = t - tr.t_counter;
          // Subtle red alarm tint
          g.fillStyle = `rgba(255, 59, 92, ${(0.14 + 0.08 * Math.sin(dtCr * 22)).toFixed(2)})`;
          g.beginPath(); g.arc(0, 0, R - 10, 0, Math.PI * 2); g.fill();

          for (const ck of SIM.cracks) {
            const prog = clamp((dtCr - ck.delay) / 0.22);
            if (prog <= 0) continue;
            g.strokeStyle = COL.white;
            g.lineWidth = 2.4;
            g.beginPath();
            g.moveTo(0, 0);
            const x1 = Math.cos(ck.a0) * ck.r1 * Math.min(1, prog * 1.8);
            const y1 = Math.sin(ck.a0) * ck.r1 * Math.min(1, prog * 1.8);
            g.lineTo(x1, y1);
            if (prog > 0.45) {
              const p2 = (prog - 0.45) / 0.55;
              const x2 = lerp(x1, Math.cos(ck.a1) * ck.r2, p2);
              const y2 = lerp(y1, Math.sin(ck.a1) * ck.r2, p2);
              g.lineTo(x2, y2);
            }
            g.stroke();
          }
        }
      }
      g.restore();

      // Tilted crimson stamp "MARKETING AD" on Beat 0 after t_ad_hook
      if (t >= tr.t_ad_hook && flipU < 0.45) {
        const dtAd = t - tr.t_ad_hook;
        const sPop = easeOutBack(clamp(dtAd / 0.24));
        const stFade = 1 - smoothstep(tr.t_1965 - 0.05, tr.t_1965 + 0.16, t);
        g.save();
        g.globalAlpha *= stFade;
        g.translate(656, 610);
        g.rotate(-0.18);
        g.scale(1.15 - 0.15 * sPop, 1.15 - 0.15 * sPop);
        fillStrokeRRect(g, -172, -38, 344, 76, 14, "#310a16", COL.crim, 4.0);
        g.fillStyle = COL.crimHi;
        g.font = `700 34px ${FONT_SANS}`;
        g.textAlign = "center"; g.textBaseline = "middle";
        g.fillText("MARKETING AD", 0, 2);
        g.restore();
      }
    }

    // Glass Shatter Shockwave + 64 240Hz Crystal Shards + "NO SCIENCE" Impact Pill
    if (t >= tr.t_shatter) {
      const dtSh = t - tr.t_shatter;
      const ringR = 40 + dtSh * 720;
      const ringAl = clamp(1 - dtSh / 0.65);
      if (ringAl > 0.01) {
        g.save();
        g.globalAlpha *= ringAl;
        g.strokeStyle = COL.crim;
        g.lineWidth = 6 * ringAl;
        g.beginPath(); g.arc(cx, cy, ringR, 0, Math.PI * 2); g.stroke();
        g.restore();
      }
      for (const sh of SIM.shards) {
        const dt = t - sh.tStart;
        if (dt < 0 || dt > 1.35) continue;
        const al = clamp(1 - dt / 1.35);
        const sx = sh.cx + sh.vx * dt;
        const sy = sh.cy + sh.vy * dt + 520 * dt * dt;
        const rot = sh.rot0 + sh.vrot * dt;
        g.save();
        g.globalAlpha *= al;
        g.translate(sx, sy);
        g.rotate(rot);
        g.fillStyle = sh.col;
        g.beginPath();
        g.moveTo(0, -sh.sz);
        g.lineTo(sh.sz * 0.85, sh.sz * 0.72);
        g.lineTo(-sh.sz * 0.72, sh.sz * 0.45);
        g.closePath();
        g.fill();
        g.restore();
      }

      const popNo = easeOutBack(clamp(dtSh / 0.25));
      g.save();
      g.translate(cx, cy);
      g.scale(0.84 + 0.16 * popNo, 0.84 + 0.16 * popNo);
      fillStrokeRRect(g, -245, -56, 490, 112, 20, "#290b16", COL.crim, 3.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.crimHi;
      g.font = `700 22px ${FONT_MONO}`;
      g.fillText("YAMASA 1965 SLOGAN", 0, -24);
      g.fillStyle = COL.white;
      g.font = `700 36px ${FONT_SANS}`;
      g.fillText("NO SCIENCE · 0 TRIALS", 0, 18);
      g.restore();
    }

    // Bottom Track / Banner Card (y = 1215..1475, x = 92..870)
    fillStrokeRRect(g, 92, 1215, 778, 260, 22, "#0c1329", isPedometer ? COL.crim : "#283a66", 2.4);
    g.textAlign = "center"; g.textBaseline = "middle";

    if (!isPedometer) {
      g.fillStyle = COL.soft;
      g.font = `700 22px ${FONT_MONO}`;
      g.fillText("MODERN WRIST TARGET · CHASES EVERY DAY", SPINE.cx, 1260);

      // 20-segment glowing track 0 -> 10,000
      const tx0 = 132, tx1 = 830, segN = 20;
      const segW = (tx1 - tx0 - (segN - 1) * 6) / segN;
      const fillRatio = t < tr.t_ad_hook ? lerp(0.73, 0.999, easeOutCubic(clamp(t / Math.max(0.5, tr.t_ad_hook)))) : 0.999;
      for (let i = 0; i < segN; i++) {
        const sx = tx0 + i * (segW + 6);
        const lit = (i + 0.5) / segN <= fillRatio;
        const segCol = !lit ? "#131e3b" : (i >= 14 ? COL.crim : COL.gold);
        fillStrokeRRect(g, sx, 1304, segW, 52, 6, segCol, lit ? segCol : "#1f3059", 1.2);
      }
      g.font = `700 20px ${FONT_MONO}`;
      g.textAlign = "left"; g.fillStyle = COL.soft; g.fillText("0 STEPS", tx0, 1388);
      g.textAlign = "center"; g.fillStyle = COL.gold; g.fillText("7,000", lerp(tx0, tx1, 0.70), 1388);
      g.textAlign = "right"; g.fillStyle = COL.crim; g.fillText("10,000 GATE", tx1, 1388);

      g.textAlign = "center";
      g.fillStyle = statusAd ? COL.crimHi : COL.white;
      g.font = `700 28px ${FONT_SANS}`;
      g.fillText(statusAd ? "CREATED TO SELL A PRODUCT · NOT HEALTH" : "DO YOU REALLY NEED ALL 10,000?", SPINE.cx, 1438);
    } else {
      g.fillStyle = COL.crimHi;
      g.font = `700 22px ${FONT_MONO}`;
      g.fillText("ORIGIN STORY · 1965 TOKYO MARKETING", SPINE.cx, 1268);

      g.fillStyle = COL.white;
      g.font = `700 32px ${FONT_SANS}`;
      g.fillText("SOLD TO MARKET A STEP COUNTER", SPINE.cx, 1338);

      fillStrokeRRect(g, 206, 1384, 550, 56, 14, "#290b16", COL.crim, 2.2);
      g.fillStyle = COL.gold;
      g.font = `700 25px ${FONT_MONO}`;
      g.fillText("NOT SCIENTIFIC · ARBITRARY NUMBER", SPINE.cx, 1412);
    }

    g.restore();
  }

  // -------------------------------------------------------------------------
  // ACT 2: Discrete Step-Staircase (3K->7K) & Effort Conveyor (+1.1M = -1%)
  // Active: t = t_lancet - 0.12 .. t_countries + 0.28
  // -------------------------------------------------------------------------
  function drawAct2StepStaircase(g, t) {
    const tr = SIM.tr;
    if (t < tr.t_lancet - 0.15 || t > tr.t_countries + 0.30) return;

    const act2Alpha = smoothstep(tr.t_lancet - 0.12, tr.t_lancet + 0.25, t) * (1 - smoothstep(tr.t_countries - 0.15, tr.t_countries + 0.25, t));
    if (act2Alpha <= 0.01) return;

    const PLOT2 = { x0: 146, x1: 866, yTop: 430, yBot: 1230 };
    const pxPerPct = 14.5; // 48% = 696px -> y48 = 534
    const stepX = (s) => PLOT2.x0 + ((s - 2000) / 8500.0) * (PLOT2.x1 - PLOT2.x0);
    const redY = (r) => PLOT2.yBot - r * pxPerPct;

    g.save();
    g.globalAlpha = act2Alpha;

    // Telemetry horizontal grid
    g.strokeStyle = "rgba(108, 127, 166, 0.15)";
    g.lineWidth = 1.2;
    for (const p of [20, 36, 47]) {
      const gy = redY(p);
      g.beginPath(); g.moveTo(PLOT2.x0, gy); g.lineTo(PLOT2.x1, gy); g.stroke();
    }
    g.strokeStyle = "rgba(148, 163, 184, 0.35)";
    g.lineWidth = 2;
    g.beginPath(); g.moveTo(PLOT2.x0, PLOT2.yTop); g.lineTo(PLOT2.x0, PLOT2.yBot); g.lineTo(PLOT2.x1, PLOT2.yBot); g.stroke();

    // Left Y-axis ticks & title
    g.fillStyle = COL.slate;
    g.font = `700 18px ${FONT_MONO}`;
    g.textAlign = "right"; g.textBaseline = "middle";
    for (const [p, lbl] of [[0, "0%"], [20, "-20%"], [36, "-36%"], [47, "-47%"], [55, "-55%"]]) {
      g.fillText(lbl, PLOT2.x0 - 10, redY(p));
    }
    g.textAlign = "left";
    g.fillStyle = COL.gold;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("DEATH RISK DROP (VS 2,000 STEPS)", PLOT2.x0 + 6, 356);

    // X-axis labels (2K..10K)
    g.textAlign = "center";
    for (const st of [2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 10000]) {
      const tx = stepX(st);
      g.strokeStyle = st === 7000 ? COL.gold : "rgba(148, 163, 184, 0.35)";
      g.lineWidth = st === 7000 ? 2.5 : 1.5;
      g.beginPath(); g.moveTo(tx, PLOT2.yBot); g.lineTo(tx, PLOT2.yBot + 7); g.stroke();
      g.fillStyle = st === 7000 ? COL.gold : (st > 7000 ? COL.crim : COL.soft);
      g.font = `700 18px ${FONT_MONO}`;
      g.fillText(`${st / 1000}K`, tx, PLOT2.yBot + 24);
    }

    // Active climb progress: 2K -> 7K (t_lancet..t_7k_hit), 7K -> 10K (t_plateau..t_one_pct + 0.35)
    let activeSteps = 2000;
    if (t < tr.t_plateau) {
      const u7 = clamp((t - tr.t_lancet) / Math.max(0.5, tr.t_7k_hit - tr.t_lancet));
      activeSteps = lerp(2200, 7000, easeOutCubic(u7));
    } else {
      const u10 = clamp((t - tr.t_plateau) / Math.max(0.5, tr.t_one_pct - tr.t_plateau + 0.40));
      activeSteps = lerp(7000, 10000, easeOutCubic(u10));
    }

    // Subtle dashed holographic full Lancet spline guide
    g.strokeStyle = "rgba(255, 214, 62, 0.16)";
    g.lineWidth = 2.5;
    g.setLineDash([6, 7]);
    g.beginPath();
    for (let s = 2000; s <= 10000; s += 100) {
      if (s === 2000) g.moveTo(stepX(s), redY(SIM.evalRed(s)));
      else g.lineTo(stepX(s), redY(SIM.evalRed(s)));
    }
    g.stroke();
    g.setLineDash([]);

    // Draw Discrete Stacked Slabs in each of the 8 columns (3K..10K)
    const slabH = 22, slabGap = 5, pitch = slabH + slabGap;
    const colW = 60;
    for (const tw of SIM.towers) {
      let colU = 0;
      if (!tw.isPlateau) {
        const tStart = tr.t_lancet + (tw.idx / 5.0) * Math.max(0.5, tr.t_7k_hit - tr.t_lancet - 0.55);
        colU = easeOutCubic(clamp((t - tStart) / 0.55));
      } else {
        const pIdx = tw.idx - 5; // 0, 1, 2
        const tStart = tr.t_plateau + pIdx * 0.42;
        colU = easeOutCubic(clamp((t - tStart) / 0.50));
      }
      if (colU <= 0.01) continue;

      const cx = stepX(tw.steps);
      const topYFull = redY(tw.red);
      const curTopY = lerp(PLOT2.yBot, topYFull, colU);
      const totalPx = PLOT2.yBot - curTopY;

      // Clip inside column height so top slab settles cleanly on exact Lancet curve
      g.save();
      g.beginPath();
      g.rect(cx - colW / 2 - 4, curTopY, colW + 8, totalPx);
      g.clip();

      const maxSlabs = Math.ceil((PLOT2.yBot - topYFull) / pitch) + 1;
      for (let k = 0; k < maxSlabs; k++) {
        const syBot = PLOT2.yBot - k * pitch;
        const syTop = syBot - slabH;
        if (syBot <= curTopY) break;
        const isTop = syTop <= curTopY + pitch * 0.5;
        const fillC = tw.isPlateau ? (isTop ? COL.crimHi : "#8b1634") : (isTop ? COL.goldCap : "#6e5312");
        const strC = tw.isPlateau ? COL.crim : COL.gold;
        fillStrokeRRect(g, cx - colW / 2, syTop, colW, slabH, 6, fillC, strC, 1.8);
      }
      g.restore();

      // Exact % value pill tucked cleanly inside top of highlighted column (never touches spline!)
      if (colU > 0.85 && (tw.steps === 3000 || tw.steps === 4000 || tw.steps === 10000)) {
        const bCol = tw.isPlateau ? COL.crim : COL.gold;
        fillStrokeRRect(g, cx - 26, curTopY + 12, 52, 24, 6, "#080e1f", bCol, 1.5);
        g.textAlign = "center"; g.textBaseline = "middle";
        g.fillStyle = tw.isPlateau ? COL.crimHi : COL.goldCap;
        g.font = `700 15px ${FONT_MONO}`;
        g.fillText(`-${Math.round(tw.red)}%`, cx, curTopY + 25);
      }
    }

    // Glowing Lancet Spline crowning the towers
    const goldMax = Math.min(activeSteps, 7000);
    g.strokeStyle = COL.gold;
    g.lineWidth = 6.0;
    g.lineCap = "round";
    g.beginPath();
    for (let s = 2000; s <= goldMax; s += 80) {
      if (s === 2000) g.moveTo(stepX(s), redY(SIM.evalRed(s)));
      else g.lineTo(stepX(s), redY(SIM.evalRed(s)));
    }
    g.lineTo(stepX(goldMax), redY(SIM.evalRed(goldMax)));
    g.stroke();

    if (activeSteps > 7000) {
      g.strokeStyle = COL.crim;
      g.lineWidth = 6.5;
      g.beginPath();
      g.moveTo(stepX(7000), redY(SIM.evalRed(7000)));
      for (let s = 7080; s <= activeSteps; s += 80) {
        g.lineTo(stepX(s), redY(SIM.evalRed(s)));
      }
      g.lineTo(stepX(activeSteps), redY(SIM.evalRed(activeSteps)));
      g.stroke();

      // Horizontal crimson flatline laser showing almost ZERO gain above 7K roof
      if (activeSteps > 7600) {
        const yFlat = redY(48);
        g.strokeStyle = "rgba(255, 59, 92, 0.55)";
        g.lineWidth = 2.0;
        g.setLineDash([8, 6]);
        g.beginPath(); g.moveTo(stepX(7000), yFlat); g.lineTo(stepX(10000), yFlat); g.stroke();
        g.setLineDash([]);
      }
    }

    // Subtle rising sparks along 3K->7K zone
    for (const sp of SIM.sparks) {
      if (sp.steps > goldMax) continue;
      const u = ((t * 0.6 + sp.phase) % 1.0);
      const sx = stepX(sp.steps) + sp.dx * 0.4;
      const sy = lerp(PLOT2.yBot - 20, redY(SIM.evalRed(sp.steps)), u);
      g.fillStyle = COL.goldCap;
      g.globalAlpha = act2Alpha * Math.sin(u * Math.PI) * 0.65;
      g.beginPath(); g.arc(sx, sy, sp.r, 0, Math.PI * 2); g.fill();
    }
    g.globalAlpha = act2Alpha;

    // 7,000 Gold Finish-Line Laser + Shockwave + Left Pill (y=462..508)
    if (t >= tr.t_7k_hit - 0.15) {
      const b7Al = smoothstep(tr.t_7k_hit - 0.15, tr.t_7k_hit + 0.25, t);
      const x7 = stepX(7000);
      const y7 = redY(47);
      g.save();
      g.globalAlpha *= b7Al;
      g.strokeStyle = COL.gold;
      g.lineWidth = 3.2;
      g.setLineDash([10, 7]);
      g.beginPath(); g.moveTo(x7, 442); g.lineTo(x7, PLOT2.yBot); g.stroke();
      g.setLineDash([]);

      // Pulse shockwave ring on 7K dot
      const dtSw = t - tr.t_7k_hit;
      if (dtSw >= 0 && dtSw < 0.75) {
        const rr = 10 + dtSw * 90;
        g.strokeStyle = COL.goldCap;
        g.lineWidth = 4 * (1 - dtSw / 0.75);
        g.beginPath(); g.arc(x7, y7, rr, 0, Math.PI * 2); g.stroke();
      }
      g.fillStyle = COL.goldCap;
      g.beginPath(); g.arc(x7, y7, 8, 0, Math.PI * 2); g.fill();

      fillStrokeRRect(g, 336, 462, 212, 46, 13, "#1b1407", COL.gold, 2.4);
      g.fillStyle = COL.gold;
      g.font = `700 22px ${FONT_MONO}`;
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText("7,000 · -47%", 442, 485);
      g.restore();
    }

    // "+1% ONLY" Crimson Plateau Box cleanly right of 7K (x=602..874, y=386..498)
    if (t >= tr.t_one_pct - 0.15) {
      const cAl = smoothstep(tr.t_one_pct - 0.15, tr.t_one_pct + 0.20, t);
      g.save();
      g.globalAlpha *= cAl;
      fillStrokeRRect(g, 602, 386, 272, 112, 16, "#2c0b17", COL.crim, 2.5);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.crim;
      g.font = `700 38px ${FONT_MONO}`;
      g.fillText("+1% ONLY", 738, 422);
      g.fillStyle = COL.white;
      g.font = `700 18px ${FONT_MONO}`;
      g.fillText("-47% -> -48% AT 10K", 738, 458);
      g.fillStyle = COL.crimHi;
      g.font = `700 17px ${FONT_MONO}`;
      g.fillText("LAST 3,000 STEPS/DAY", 738, 482);
      g.restore();
    }

    // Bottom Strip Beat 2 (y = 1306..1486): 3 Vector Medical Shield Cards
    if (t >= tr.t_7k_hit && t < tr.t_plateau + 0.25) {
      const cardFade = 1 - smoothstep(tr.t_plateau - 0.12, tr.t_plateau + 0.25, t);
      const cards = [
        { title: "HEART DEATH", val: "-47%", dt: 0.08, col: COL.gold, icon: drawHeartEcgIcon },
        { title: "DEMENTIA", val: "-38%", dt: 0.50, col: COL.cyan, icon: drawBrainIcon },
        { title: "CANCER DEATH", val: "-37%", dt: 0.92, col: COL.gold, icon: drawShieldIcon },
      ];
      g.save();
      g.globalAlpha *= cardFade;
      for (let i = 0; i < cards.length; i++) {
        const ch = cards[i];
        const popU = clamp((t - (tr.t_7k_hit + ch.dt)) / 0.28);
        if (popU <= 0.01) continue;
        const sc = 0.85 + 0.15 * easeOutBack(popU);
        const cx = 88 + i * 268 + 125;
        const cy = 1394;
        g.save();
        g.globalAlpha *= smoothstep(0, 0.35, popU);
        g.translate(cx, cy);
        g.scale(sc, sc);
        fillStrokeRRect(g, -125, -88, 250, 176, 18, "#0d152b", ch.col, 2.3);
        ch.icon(g, 0, -44, ch.col);
        g.textAlign = "center"; g.textBaseline = "middle";
        g.fillStyle = COL.soft;
        g.font = `700 18px ${FONT_MONO}`;
        g.fillText(ch.title, 0, 4);
        g.fillStyle = ch.col;
        g.font = `700 40px ${FONT_MONO}`;
        g.fillText(ch.val, 0, 48);
        g.restore();
      }
      g.restore();
    }

    // Bottom Strip Beat 3 (y = 1306..1486): The Million-Step Effort Conveyor -> Tiny -1% Box!
    if (t >= tr.t_plateau - 0.10) {
      const convAl = smoothstep(tr.t_plateau - 0.10, tr.t_plateau + 0.25, t);
      g.save();
      g.globalAlpha *= convAl;
      fillStrokeRRect(g, 88, 1308, 786, 178, 20, "#100c1e", COL.crim, 2.4);

      // Left odometer rolling from 0 -> +1,095,000 STEPS / YR
      const countU = easeOutCubic(clamp((t - tr.t_one_pct) / Math.max(0.55, tr.t_million - tr.t_one_pct + 0.45)));
      const milVal = Math.round(countU * 1095000);
      g.textAlign = "left"; g.textBaseline = "middle";
      g.fillStyle = COL.crimHi;
      g.font = `700 17px ${FONT_MONO}`;
      g.fillText("ANNUAL EXTRA EFFORT (7K -> 10K):", 112, 1336);
      g.fillStyle = COL.white;
      g.font = `700 32px ${FONT_MONO}`;
      g.fillText(`+${milVal.toLocaleString("en-US")} STEPS / YR`, 112, 1372);

      // Animated conveyor track of crimson step blocks streaming left->right into tiny -1% output
      const trkX = 112, trkY = 1404, trkW = 490, trkH = 58;
      fillStrokeRRect(g, trkX, trkY, trkW, trkH, 12, "#070b18", "#3a1b2e", 1.8);
      g.save();
      rrectPath(g, trkX + 2, trkY + 2, trkW - 4, trkH - 4, 10);
      g.clip();
      const pitchC = 44;
      const shift = (t * 175) % pitchC;
      for (let bx = trkX - pitchC; bx < trkX + trkW + pitchC; bx += pitchC) {
        fillStrokeRRect(g, bx + shift, trkY + 10, 30, 38, 6, "#8c1532", COL.crim, 1.5);
      }
      g.restore();

      // Chrome funnel lines into right "-1%" output box
      g.fillStyle = "#2b1322";
      g.strokeStyle = COL.crim;
      g.lineWidth = 2.2;
      g.beginPath();
      g.moveTo(604, 1404);
      g.lineTo(662, 1422);
      g.lineTo(662, 1444);
      g.lineTo(604, 1462);
      g.closePath();
      g.fill();
      g.stroke();

      // Right Output Box showing comically small -1% reward
      fillStrokeRRect(g, 666, 1326, 186, 142, 16, "#2c0b17", COL.crim, 2.5);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.crimHi;
      g.font = `700 17px ${FONT_MONO}`;
      g.fillText("EXTRA GAIN", 759, 1354);
      g.fillStyle = COL.crim;
      g.font = `700 46px ${FONT_MONO}`;
      g.fillText("-1%", 759, 1402);
      g.fillStyle = COL.white;
      g.font = `700 16px ${FONT_MONO}`;
      g.fillText("ONLY +1 PT", 759, 1446);

      g.restore();
    }

    g.restore();
  }

  // -------------------------------------------------------------------------
  // ACT 3: Vector-Flag Country Race & "WHERE DO YOU LAND?" Personal Scanner
  // Active: t = t_countries - 0.15 .. t_twist + 0.28
  // -------------------------------------------------------------------------
  function drawAct3CountryRace(g, t) {
    const tr = SIM.tr;
    if (t < tr.t_countries - 0.18 || t > tr.t_twist + 0.30) return;

    const countryFade = smoothstep(tr.t_countries - 0.15, tr.t_countries + 0.25, t) * (1 - smoothstep(tr.t_twist - 0.15, tr.t_twist + 0.25, t));
    if (countryFade <= 0.01) return;

    const trackX0 = 186, trackX1 = 870, span = trackX1 - trackX0;
    const sToX = (s) => trackX0 + (clamp(s, 0, 10000) / 10000.0) * span;
    const x5k = sToX(5000), x7k = sToX(7000), x10k = sToX(10000);

    g.save();
    g.globalAlpha = countryFade;

    // Subtle 12% Lancet curve echo across race arena background
    g.save();
    g.globalAlpha *= 0.13;
    g.strokeStyle = COL.gold;
    g.lineWidth = 4;
    g.beginPath();
    for (let s = 2000; s <= 10000; s += 200) {
      const gx = sToX(s);
      const gy = 1170 - (SIM.evalRed(s) / 50.0) * 690;
      if (s === 2000) g.moveTo(gx, gy); else g.lineTo(gx, gy);
    }
    g.stroke();
    g.restore();

    // Top Arena World Average Banner (y = 342..402)
    fillStrokeRRect(g, 128, 342, 706, 60, 16, "#0c1a33", COL.cyan, 2.4);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.white;
    g.font = `700 28px ${FONT_SANS}`;
    g.fillText("WORLD AVERAGE: 4,961 STEPS A DAY", SPINE.cx, 372);

    // Sedentary <5K zone backdrop & reference gates
    g.fillStyle = "rgba(255, 59, 92, 0.09)";
    g.fillRect(trackX0, 462, x5k - trackX0, 706);

    // Gate lines
    for (const [gx, col, dash] of [[x5k, COL.crim, [7, 7]], [x7k, COL.gold, [10, 6]], [x10k, COL.crim, [4, 7]]]) {
      g.strokeStyle = col;
      g.lineWidth = gx === x7k ? 3.2 : 2.2;
      g.setLineDash(dash);
      g.beginPath(); g.moveTo(gx, 462); g.lineTo(gx, 1170); g.stroke();
    }
    g.setLineDash([]);

    // Top Gate Pills (zero collisions!)
    fillStrokeRRect(g, 336, 422, 184, 34, 10, "#310b17", COL.crim, 1.8);
    g.fillStyle = COL.crimHi; g.font = `700 16px ${FONT_MONO}`;
    g.fillText("< 5K SEDENTARY", 428, 439);

    fillStrokeRRect(g, x7k - 80, 422, 160, 34, 10, "#1b1407", COL.gold, 2.0);
    g.fillStyle = COL.gold; g.font = `700 16px ${FONT_MONO}`;
    g.fillText("7K SWEET SPOT", x7k, 439);

    fillStrokeRRect(g, 766, 422, 104, 34, 10, "#240915", COL.crim, 1.8);
    g.fillStyle = COL.crimHi; g.font = `700 16px ${FONT_MONO}`;
    g.fillText("10K MYTH", 818, 439);

    // Bottom axis step ticks (0, 2K, 5K, 7K, 10K)
    for (const st of [0, 2000, 5000, 7000, 10000]) {
      const tx = sToX(st);
      g.fillStyle = st === 7000 ? COL.gold : COL.slate;
      g.font = `700 16px ${FONT_MONO}`;
      g.fillText(st === 0 ? "0" : `${st / 1000}K`, tx, 1190);
    }

    // 7 Animated Segmented Country Bars + Crisp Vector Flags
    for (const ct of SIM.countries) {
      const u = easeOutCubic(clamp((t - (ct.tDrop - 0.15)) / 0.50));
      const curSteps = ct.steps * u;
      const curX = sToX(curSteps);
      const barW = Math.max(16, curX - trackX0);

      // Left flag + 3-letter mono code (strictly inside x=72..176)
      drawCountryFlag(g, ct.code, 74, ct.rowY + 19, 48, 32);
      g.textAlign = "left"; g.textBaseline = "middle";
      g.fillStyle = ct.sedentary ? COL.crimHi : (ct.code === "HKG" ? COL.gold : COL.cyanHi);
      g.font = `700 20px ${FONT_MONO}`;
      g.fillText(ct.code, 130, ct.rowY + 36);

      if (u <= 0.02) continue;

      const col = ct.sedentary ? COL.crim : (ct.code === "HKG" ? COL.gold : COL.cyan);
      const fillBg = ct.sedentary ? "rgba(255, 59, 92, 0.22)" : (ct.code === "HKG" ? "rgba(255, 214, 62, 0.20)" : "rgba(34, 211, 238, 0.20)");
      fillStrokeRRect(g, trackX0, ct.rowY + 4, barW, 62, 13, fillBg, col, 2.4);

      // Discrete 500-step glowing bricks inside bar
      g.save();
      rrectPath(g, trackX0 + 3, ct.rowY + 7, Math.max(4, barW - 6), 56, 10);
      g.clip();
      const segStepPx = span * (500 / 10000.0); // 34.2px
      for (let bx = trackX0 + 4; bx < curX - 4; bx += segStepPx) {
        g.fillStyle = ct.sedentary ? "rgba(255, 59, 92, 0.30)" : (ct.code === "HKG" ? "rgba(255, 214, 62, 0.28)" : "rgba(34, 211, 238, 0.28)");
        g.fillRect(bx, ct.rowY + 8, segStepPx - 4, 54);
      }
      g.restore();

      // Terminal tip spark dot
      g.fillStyle = ct.code === "HKG" ? COL.goldCap : col;
      g.beginPath(); g.arc(curX, ct.rowY + 35, 6.5, 0, Math.PI * 2); g.fill();

      // Country name left + Exact step count inside dark badge right (never collides with 5K/7K lines!)
      if (barW > 180) {
        const displayName = ct.code === "USA" ? "USA" : (ct.code === "HKG" ? "HONG KONG" : ct.name.toUpperCase());
        const nmSz = fitTextSize(g, displayName, FONT_SANS, barW - 115, 22, 16);
        g.fillStyle = COL.white;
        g.font = `700 ${nmSz}px ${FONT_SANS}`;
        g.textAlign = "left";
        g.fillText(displayName, trackX0 + 14, ct.rowY + 36);
      }
      if (barW > 105) {
        const numTxt = Math.round(curSteps).toLocaleString("en-US");
        fillStrokeRRect(g, curX - 88, ct.rowY + 15, 76, 40, 9, "#080e1f", col, 1.8);
        g.fillStyle = col;
        g.font = `700 19px ${FONT_MONO}`;
        g.textAlign = "center";
        g.fillText(numTxt, curX - 50, ct.rowY + 36);
      }
    }

    // Right-Side Honest 7K->10K Zone Card (x=684..870, y=545..955 — open dark space)
    fillStrokeRRect(g, 684, 548, 186, 406, 18, "#160a16", COL.crim, 2.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.crimHi;
    g.font = `700 20px ${FONT_MONO}`;
    g.fillText("7K -> 10K", 777, 594);
    g.fillStyle = COL.crim;
    g.font = `700 42px ${FONT_MONO}`;
    g.fillText("-1%", 777, 650);
    g.fillStyle = COL.white;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("ONLY GAIN", 777, 692);

    g.strokeStyle = "#3a1b2e"; g.lineWidth = 2;
    g.beginPath(); g.moveTo(706, 742); g.lineTo(848, 742); g.stroke();

    g.fillStyle = COL.gold;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("#1 WORLDWIDE", 777, 790);
    g.fillStyle = COL.white;
    g.font = `700 24px ${FONT_SANS}`;
    g.fillText("HONG KONG", 777, 830);
    g.fillStyle = COL.goldCap;
    g.font = `700 22px ${FONT_MONO}`;
    g.fillText("6,880 STEPS", 777, 868);
    g.fillStyle = COL.soft;
    g.font = `700 16px ${FONT_MONO}`;
    g.fillText("STILL < 7,000", 777, 912);

    // Bottom Strip: Personal Self-Location Scanner "WHERE DO YOU LAND?" (y = 1218..1486)
    fillStrokeRRect(g, 88, 1218, 786, 268, 22, "#0b142c", COL.cyan, 2.4);
    g.fillStyle = COL.white;
    g.font = `700 30px ${FONT_SANS}`;
    g.fillText("WHERE DO YOU LAND?", SPINE.cx, 1254);
    g.fillStyle = COL.soft;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("MOST PEOPLE SIT ON THE STEEP PART OF THE CURVE", SPINE.cx, 1288);

    const sx0 = 132, sx1 = 830;
    const scX = (st) => sx0 + ((clamp(st, 2000, 10000) - 2000) / 8000.0) * (sx1 - sx0);

    // Zone labels cleanly ABOVE the scanner bar (never cut by needle!)
    g.fillStyle = COL.cyanHi;
    g.font = `700 19px ${FONT_MONO}`;
    g.fillText("STEEP GAIN ZONE (2K -> 7K)", (sx0 + scX(7000)) / 2, 1326);
    g.fillStyle = COL.crimHi;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("PLATEAU (+1%)", (scX(7000) + sx1) / 2, 1326);

    // Clean uncluttered colored track bar at y = 1344..1380
    fillStrokeRRect(g, sx0, 1344, scX(7000) - sx0, 36, 10, "rgba(34, 211, 238, 0.28)", COL.cyan, 2.2);
    fillStrokeRRect(g, scX(7000) + 6, 1344, sx1 - scX(7000) - 6, 36, 10, "rgba(255, 59, 92, 0.22)", COL.crim, 2.0);

    // Scale tick marks
    for (const st of [2000, 4000, 5000, 7000, 10000]) {
      g.fillStyle = st === 7000 ? COL.gold : COL.soft;
      g.font = `700 18px ${FONT_MONO}`;
      g.fillText(`${st / 1000}K`, scX(st), 1460);
    }

    // Sweeping "?" scanner needle across 3,200 <-> 7,400 cleanly across track -> ? YOU ? badge
    const scanSteps = 5300 + 2100 * Math.sin((t - tr.t_countries) * 2.2 - 0.5);
    const pinX = scX(scanSteps);
    g.strokeStyle = COL.white; g.lineWidth = 3.2;
    g.beginPath(); g.moveTo(pinX, 1340); g.lineTo(pinX, 1396); g.stroke();
    fillStrokeRRect(g, pinX - 46, 1396, 92, 34, 10, "#091b2e", COL.cyan, 2.2);
    g.fillStyle = COL.gold;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("? YOU ?", pinX, 1413);

    g.restore();
  }

  // -------------------------------------------------------------------------
  // ACT 4: Phase 4A (Steep Cliff + 18 vs 1 Slab Duel) -> Phase 4B (3D Phone CTA Loop)
  // Active: t = t_twist - 0.15 .. totalDur
  // -------------------------------------------------------------------------
  function drawSmartphone3D(g, cx, cy, w, h, t, tr) {
    const x0 = cx - w / 2, y0 = cy - h / 2;

    // Expanding concentric radar rings behind smartphone
    g.save();
    for (let rIdx = 0; rIdx < 3; rIdx++) {
      const rp = ((t * 0.55) + rIdx / 3.0) % 1.0;
      const rad = 210 + rp * 205;
      const rAl = (1 - rp) * 0.22;
      g.strokeStyle = rIdx === 1 ? COL.gold : COL.cyan;
      g.globalAlpha *= rAl;
      g.lineWidth = 2.5;
      g.beginPath(); g.arc(cx, cy - 30, rad, 0, Math.PI * 2); g.stroke();
      g.globalAlpha /= rAl;
    }
    g.restore();

    // Titanium body shadow + frame
    fillStrokeRRect(g, x0 - 6, y0 - 6, w + 12, h + 12, 50, "#040710", "#3a4f7c", 2.5);
    fillStrokeRRect(g, x0, y0, w, h, 44, "#0d1630", COL.cyan, 3.0);

    // Side power & volume keys
    fillStrokeRRect(g, x0 + w + 2, y0 + 160, 7, 74, 3, "#64748b", null, 0);
    fillStrokeRRect(g, x0 - 9, y0 + 140, 7, 48, 3, "#64748b", null, 0);
    fillStrokeRRect(g, x0 - 9, y0 + 204, 7, 48, 3, "#64748b", null, 0);

    // Inner OLED glass screen
    const sx = x0 + 16, sy = y0 + 16, sw = w - 32, sh = h - 32;
    fillStrokeRRect(g, sx, sy, sw, sh, 32, "#060a16", "#1e325c", 1.8);

    // Dynamic Island notch + subtle status bar
    fillStrokeRRect(g, cx - 54, sy + 14, 108, 24, 12, "#020409", "#1e293b", 1.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.soft;
    g.font = `700 15px ${FONT_MONO}`;
    g.fillText("DAILY HEALTH TRACKER", cx, sy + 58);

    // Animate Phone Step Count smoothly across t_cta -> totalDur so final frame echoes Frame 0's watch!
    const ctaSpan = Math.max(2.0, tr.total_dur - tr.t_cta);
    const uC = clamp((t - tr.t_cta) / ctaSpan);
    let pSteps = 4774;
    let ringCol = COL.cyan;
    let statusLbl = "STEEP GAIN ZONE";
    let is7kChecked = false;
    if (uC < 0.34) {
      pSteps = Math.round(lerp(2400, 4774, easeOutCubic(uC / 0.34)));
      ringCol = COL.cyan;
      statusLbl = "US AVG · -40% RISK";
    } else if (uC < 0.72) {
      pSteps = Math.round(lerp(4774, 7000, easeOutCubic((uC - 0.34) / 0.38)));
      ringCol = pSteps >= 6800 ? COL.gold : COL.cyan;
      statusLbl = pSteps >= 6800 ? "7K SWEET SPOT · -47%" : "CLIMBING TO 7,000";
      is7kChecked = pSteps >= 6800;
    } else {
      // Smooth climb past 7K toward 8,600+ echoing Frame 0's active ring!
      pSteps = Math.round(lerp(7000, 8650, easeOutCubic((uC - 0.72) / 0.28)));
      ringCol = COL.gold;
      statusLbl = "7K HIT · GAIN LOCKED";
      is7kChecked = true;
    }

    // Center Circular Step Ring inside phone (cyRing = y0 + 250)
    const rCx = cx, rCy = sy + 210, rR = 110;
    const pFrac = clamp(pSteps / 10000.0);
    const endA = -Math.PI * 0.5 + pFrac * Math.PI * 2;

    g.strokeStyle = "#162242";
    g.lineWidth = 20;
    g.beginPath(); g.arc(rCx, rCy, rR, 0, Math.PI * 2); g.stroke();

    // Goal tick mark on ring at 7,000 (0.70 of circle)
    const a7k = -Math.PI * 0.5 + 0.70 * Math.PI * 2;
    g.strokeStyle = COL.gold;
    g.lineWidth = 4;
    g.beginPath();
    g.moveTo(rCx + Math.cos(a7k) * (rR - 14), rCy + Math.sin(a7k) * (rR - 14));
    g.lineTo(rCx + Math.cos(a7k) * (rR + 14), rCy + Math.sin(a7k) * (rR + 14));
    g.stroke();

    g.strokeStyle = ringCol;
    g.lineWidth = 20;
    g.lineCap = "round";
    g.beginPath(); g.arc(rCx, rCy, rR, -Math.PI * 0.5, endA); g.stroke();

    // Glowing orb tip on ring
    g.fillStyle = COL.white;
    g.beginPath(); g.arc(rCx + Math.cos(endA) * rR, rCy + Math.sin(endA) * rR, 9, 0, Math.PI * 2); g.fill();

    // Digital readout inside phone ring
    g.fillStyle = COL.white;
    g.font = `700 48px ${FONT_MONO}`;
    g.fillText(pSteps.toLocaleString("en-US"), rCx, rCy - 14);
    g.fillStyle = ringCol;
    g.font = `700 17px ${FONT_MONO}`;
    g.fillText("DAILY STEPS", rCx, rCy + 26);

    if (is7kChecked) {
      drawCheckCircleIcon(g, rCx, rCy + 64, 15, COL.gold);
    } else {
      drawFootprintIcon(g, rCx - 12, rCy + 64, 0.85, -0.1, COL.cyan, 0.9);
      drawFootprintIcon(g, rCx + 12, rCy + 64, 0.85, 0.1, COL.gold, 0.9);
    }

    // Status pill inside phone
    fillStrokeRRect(g, cx - 144, rCy + 132, 288, 42, 12, "#0d1a34", ringCol, 2.0);
    g.fillStyle = ringCol;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText(statusLbl, cx, rCy + 153);

    // 7-day mini step bars inside lower screen (y = sy + 425 .. sy + 600)
    const boxX = sx + 22, boxY = sy + 426, boxW = sw - 44, boxH = 178;
    fillStrokeRRect(g, boxX, boxY, boxW, boxH, 16, "#0a1228", "#233661", 1.8);
    g.textAlign = "left";
    g.fillStyle = COL.soft;
    g.font = `700 15px ${FONT_MONO}`;
    g.fillText("7-DAY AVERAGE CHECK", boxX + 16, boxY + 24);

    // 7K dashed line inside mini chart
    const bBot = boxY + 144, bTop = boxY + 48;
    const b7Y = lerp(bBot, bTop, 0.70);
    g.strokeStyle = "rgba(255, 214, 62, 0.55)";
    g.lineWidth = 1.8;
    g.setLineDash([5, 4]);
    g.beginPath(); g.moveTo(boxX + 14, b7Y); g.lineTo(boxX + boxW - 14, b7Y); g.stroke();
    g.setLineDash([]);

    const days = ["M", "T", "W", "T", "F", "S", "S"];
    const baseBars = [0.46, 0.52, 0.73, 0.44, 0.76, 0.65, 0.50];
    const barW = 28, barStep = (boxW - 36) / 7;
    g.textAlign = "center";
    for (let i = 0; i < 7; i++) {
      const val = clamp(baseBars[i] + 0.08 * Math.sin(t * 3.0 + i * 0.9), 0.25, 0.96);
      const bh = (bBot - bTop) * val;
      const bx = boxX + 18 + i * barStep + (barStep - barW) / 2;
      const bCol = val >= 0.70 ? COL.gold : COL.cyan;
      fillStrokeRRect(g, bx, bBot - bh, barW, bh, 6, bCol, bCol, 0);
      g.fillStyle = COL.slate;
      g.font = `700 14px ${FONT_MONO}`;
      g.fillText(days[i], bx + barW / 2, boxY + 162);
    }

    // Bottom home indicator
    fillStrokeRRect(g, cx - 54, sy + sh - 18, 108, 6, 3, "#475569", null, 0);
  }

  function drawAct4TwistAndPhoneFinale(g, t) {
    const tr = SIM.tr;
    if (t < tr.t_twist - 0.18) return;

    // --- PHASE 4A: Beat 5 (Steep Cliff Ignition + 18 vs 1 Slab Duel) ---
    const fade4A = smoothstep(tr.t_twist - 0.15, tr.t_twist + 0.25, t) * (1 - smoothstep(tr.t_cta - 0.12, tr.t_cta + 0.30, t));
    if (fade4A > 0.01) {
      const PLOT4 = { x0: 146, x1: 866, yTop: 388, yBot: 744 };
      const pxPerPct = 6.5;
      const s4X = (s) => PLOT4.x0 + ((s - 2000) / 8500.0) * (PLOT4.x1 - PLOT4.x0);
      const r4Y = (r) => PLOT4.yBot - r * pxPerPct;

      const x2k = s4X(2000), y2k = r4Y(0);
      const x4k = s4X(4000), y4k = r4Y(36);
      const x7k = s4X(7000), y7k = r4Y(47);

      g.save();
      g.globalAlpha = fade4A;

      // Upper Compact Lancet Curve Panel (y = 334..794)
      fillStrokeRRect(g, 88, 334, 786, 462, 20, "#070c1c", "#223359", 2.0);
      g.textAlign = "left"; g.textBaseline = "middle";
      g.fillStyle = COL.cyan;
      g.font = `700 17px ${FONT_MONO}`;
      g.fillText("THE STEEPEST DROP HAPPENS FIRST (2K -> 4K)", 114, 360);

      // Grid lines + axis ticks
      g.strokeStyle = "rgba(108, 127, 166, 0.16)";
      g.lineWidth = 1.2;
      for (const p of [36, 47]) {
        g.beginPath(); g.moveTo(PLOT4.x0, r4Y(p)); g.lineTo(PLOT4.x1, r4Y(p)); g.stroke();
      }
      g.strokeStyle = "rgba(148, 163, 184, 0.35)";
      g.lineWidth = 2;
      g.beginPath(); g.moveTo(PLOT4.x0, PLOT4.yTop); g.lineTo(PLOT4.x0, PLOT4.yBot); g.lineTo(PLOT4.x1, PLOT4.yBot); g.stroke();

      g.textAlign = "right"; g.fillStyle = COL.slate; g.font = `700 16px ${FONT_MONO}`;
      for (const [p, lbl] of [[0, "0%"], [36, "-36%"], [47, "-47%"]]) {
        g.fillText(lbl, PLOT4.x0 - 8, r4Y(p));
      }
      g.textAlign = "center";
      for (const st of [2000, 4000, 7000, 10000]) {
        g.fillStyle = st === 4000 ? COL.cyan : (st === 7000 ? COL.gold : COL.soft);
        g.fillText(`${st / 1000}K`, s4X(st), PLOT4.yBot + 22);
      }

      // Spotlight column behind blazing 2K -> 4K steep cliff
      g.fillStyle = "rgba(34, 211, 238, 0.16)";
      g.fillRect(x2k, y4k, x4k - x2k, y2k - y4k);

      // Gold 4K->7K and Crimson 7K->10K curves
      g.strokeStyle = COL.gold; g.lineWidth = 5.5; g.lineCap = "round";
      g.beginPath();
      for (let s = 4000; s <= 7000; s += 100) {
        if (s === 4000) g.moveTo(s4X(s), r4Y(SIM.evalRed(s)));
        else g.lineTo(s4X(s), r4Y(SIM.evalRed(s)));
      }
      g.stroke();

      g.strokeStyle = COL.crim; g.lineWidth = 5.5;
      g.beginPath();
      for (let s = 7000; s <= 10000; s += 100) {
        if (s === 7000) g.moveTo(s4X(s), r4Y(SIM.evalRed(s)));
        else g.lineTo(s4X(s), r4Y(SIM.evalRed(s)));
      }
      g.stroke();

      // Blazing Electric Cyan 2K -> 4K cliff
      g.strokeStyle = COL.cyan; g.lineWidth = 8.5;
      g.beginPath();
      for (let s = 2000; s <= 4000; s += 80) {
        if (s === 2000) g.moveTo(s4X(s), r4Y(SIM.evalRed(s)));
        else g.lineTo(s4X(s), r4Y(SIM.evalRed(s)));
      }
      g.stroke();

      // Glowing rising energy orbs strictly in 2K..4K cliff
      for (let i = 0; i < 10; i++) {
        const u = ((t * 0.85) + i / 10.0) % 1.0;
        const orbS = lerp(2000, 4000, u);
        g.fillStyle = i % 3 === 0 ? COL.white : COL.cyan;
        g.globalAlpha = fade4A * Math.sin(u * Math.PI) * 0.90;
        g.beginPath(); g.arc(s4X(orbS), r4Y(SIM.evalRed(orbS)), 4.5, 0, Math.PI * 2); g.fill();
      }
      g.globalAlpha = fade4A;

      // 4K Dot + "4K · -36%" Badge cleanly below curve in open right area (x=332..460, y=490..530)
      g.fillStyle = COL.cyan;
      g.beginPath(); g.arc(x4k, y4k, 9.5, 0, Math.PI * 2); g.fill();
      g.strokeStyle = COL.white; g.lineWidth = 2.5; g.stroke();
      fillStrokeRRect(g, 332, 490, 128, 40, 11, "#092130", COL.cyan, 2.2);
      g.fillStyle = COL.cyanHi; g.font = `700 19px ${FONT_MONO}`;
      g.textAlign = "center";
      g.fillText("4K · -36%", 396, 510);

      // 7K line + badge & 7K->10K -1% badge (well separated)
      g.strokeStyle = COL.gold; g.lineWidth = 2.5; g.setLineDash([7, 6]);
      g.beginPath(); g.moveTo(x7k, 434); g.lineTo(x7k, PLOT4.yBot); g.stroke();
      g.setLineDash([]);
      fillStrokeRRect(g, 396, 390, 158, 38, 10, "#1b1407", COL.gold, 2.0);
      g.fillStyle = COL.gold; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("7,000 · -47%", 475, 409);

      fillStrokeRRect(g, 606, 384, 246, 40, 11, "#2c0b17", COL.crim, 2.0);
      g.fillStyle = COL.crimHi; g.font = `700 19px ${FONT_MONO}`;
      g.fillText("7K -> 10K: -1%", 729, 404);

      // Lower Physical Head-to-Head Duel Chambers (y = 816..1360)
      fillStrokeRRect(g, 92, 816, 376, 544, 20, "#081426", COL.cyan, 2.4);
      fillStrokeRRect(g, 494, 816, 376, 544, 20, "#1a0a16", COL.crim, 2.4);

      const duelU = easeOutCubic(clamp((t - (tr.t_4k_jump - 0.25)) / 1.15));
      const leftDrop = Math.round(duelU * 36);
      const rightDrop = duelU > 0.45 ? 1 : 0;

      // Left chamber header & footer
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyanHi; g.font = `700 19px ${FONT_MONO}`;
      g.fillText("FIRST +2,000 STEPS", 280, 846);
      g.fillStyle = COL.soft; g.font = `700 16px ${FONT_MONO}`;
      g.fillText("(2,000 -> 4,000)", 280, 872);
      g.fillStyle = COL.cyan; g.font = `700 50px ${FONT_MONO}`;
      g.fillText(`-${leftDrop}%`, 280, 920);

      // Right chamber header & footer
      g.fillStyle = COL.crimHi; g.font = `700 19px ${FONT_MONO}`;
      g.fillText("LAST +3,000 STEPS", 682, 846);
      g.fillStyle = COL.soft; g.font = `700 16px ${FONT_MONO}`;
      g.fillText("(7,000 -> 10,000)", 682, 872);
      g.fillStyle = COL.crim; g.font = `700 50px ${FONT_MONO}`;
      g.fillText(`-${rightDrop}%`, 682, 920);

      // Floor lines (yFloor = 1300)
      g.strokeStyle = "#334770"; g.lineWidth = 2.5;
      g.beginPath(); g.moveTo(124, 1300); g.lineTo(436, 1300); g.stroke();
      g.beginPath(); g.moveTo(526, 1300); g.lineTo(838, 1300); g.stroke();

      // 18 Discrete Cyan/Gold Slabs (2% each -> 36%!) stacking smoothly from floor on Left
      const exactSlabs = duelU * 18.0;
      for (let s = 0; s < 18; s++) {
        const slU = clamp(exactSlabs - s);
        if (slU <= 0.01) continue;
        const dropY = lerp(-40, 0, easeOutCubic(slU));
        const sy = 1285 - s * 16 + dropY;
        const isGold = s >= 14;
        fillStrokeRRect(g, 146, sy, 268, 12, 4, isGold ? COL.gold : COL.cyan, isGold ? COL.goldCap : COL.cyanHi, 1.2);
      }

      // Preview prompt inside left chamber while waiting before 4K is spoken
      if (duelU < 0.05) {
        const pAlpha = 0.55 + 0.45 * Math.sin(t * 6);
        g.save();
        g.globalAlpha *= pAlpha;
        g.fillStyle = COL.cyanHi; g.font = `700 20px ${FONT_MONO}`;
        g.fillText("BIGGEST DROP COMES FIRST", 280, 1135);
        g.restore();
      }

      // 1 Single Tiny Crimson Sliver Slab on Right
      if (duelU > 0.35) {
        const rSlU = easeOutCubic(clamp((duelU - 0.35) / 0.25));
        const ry = lerp(1240, 1287, rSlU);
        fillStrokeRRect(g, 548, ry, 268, 11, 4, COL.crim, COL.crimHi, 1.2);
        g.fillStyle = COL.crimHi; g.font = `700 17px ${FONT_MONO}`;
        g.fillText("JUST ONE TINY SLIVER", 682, 1265);
      }

      // Chamber Footers
      g.fillStyle = COL.cyanHi; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("~15-20 MIN WALK A DAY", 280, 1330);
      g.fillStyle = COL.crimHi; g.font = `700 18px ${FONT_MONO}`;
      g.fillText("+1.1M EXTRA STEPS / YR", 682, 1330);

      // Bottom Gold Slam Verdict Card (pops at t_third)
      if (t >= tr.t_third - 0.14) {
        const vU = easeOutBack(clamp((t - (tr.t_third - 0.14)) / 0.32));
        g.save();
        g.translate(SPINE.cx, 1431);
        g.scale(0.88 + 0.12 * vU, 0.88 + 0.12 * vU);
        fillStrokeRRect(g, -389, -53, 778, 106, 20, "#211706", COL.gold, 2.8);
        g.fillStyle = COL.gold; g.font = `700 34px ${FONT_SANS}`;
        g.fillText("36x MORE GAIN IN FEWER STEPS", 0, -14);
        g.fillStyle = COL.white; g.font = `700 20px ${FONT_MONO}`;
        g.fillText("ONE SHORT WALK BEATS CHASING 10,000", 0, 24);
        g.restore();
      }

      g.restore();
    }

    // --- PHASE 4B: Beat 6 (Top 3 Summary Cards + Live 3D Smartphone + Vector CTA) ---
    const fade4B = smoothstep(tr.t_cta - 0.15, tr.t_cta + 0.30, t);
    if (fade4B > 0.01) {
      g.save();
      g.globalAlpha = fade4B;

      // Top 3 Compact Summary Cards (y = 342..498)
      const sumCards = [
        { x: 88, title: "2K -> 4K", val: "-36%", sub: "STEEPEST DROP", col: COL.cyan, fill: "#071a26" },
        { x: 357, title: "7,000 GOAL", val: "-47%", sub: "SWEET SPOT", col: COL.gold, fill: "#1b1407" },
        { x: 626, title: "7K -> 10K", val: "-1%", sub: "DIMINISHING", col: COL.crim, fill: "#240915" },
      ];
      g.textAlign = "center"; g.textBaseline = "middle";
      for (const sc of sumCards) {
        fillStrokeRRect(g, sc.x, 342, 248, 156, 18, sc.fill, sc.col, 2.4);
        g.fillStyle = COL.soft; g.font = `700 18px ${FONT_MONO}`;
        g.fillText(sc.title, sc.x + 124, 372);
        g.fillStyle = sc.col; g.font = `700 46px ${FONT_MONO}`;
        g.fillText(sc.val, sc.x + 124, 422);
        g.fillStyle = COL.white; g.font = `700 16px ${FONT_MONO}`;
        g.fillText(sc.sub, sc.x + 124, 468);
      }

      // Live Animated 3D Smartphone centered in Arena (y = 524..1250)
      drawSmartphone3D(g, SPINE.cx, 886, 384, 720, t, tr);

      // Bottom Spoken + On-Screen 1-Number CTA Card (y = 1280..1484)
      const pulse = 0.5 + 0.5 * Math.sin(t * 6.0);
      const borderCol = pulse > 0.5 ? COL.cyan : COL.gold;
      fillStrokeRRect(g, 88, 1280, 786, 204, 22, "#0d1a38", borderCol, 3.0);

      drawCommentIcon(g, 160, 1382, COL.cyan);

      // Animated paper plane surging cleanly when t >= t_send
      const dtSend = Math.max(0, t - tr.t_send);
      const planeFly = dtSend > 0 ? Math.sin(Math.min(1, dtSend * 2.4) * Math.PI * 0.5) * 14 + Math.sin(dtSend * 4) * 4 : 0;
      const trailAmt = dtSend > 0 ? 0.55 + 0.45 * Math.sin(dtSend * 6) : 0.0;
      drawPaperPlaneIcon(g, 804 + planeFly, 1382 - planeFly * 0.35, pulse > 0.5 ? COL.gold : COL.cyan, 1.15, trailAmt);

      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyan;
      g.font = `700 32px ${FONT_SANS}`;
      g.fillText("DROP YOUR DAILY STEPS BELOW", SPINE.cx, 1344);

      fillStrokeRRect(g, 240, 1378, 482, 42, 12, "#071022", "#2d4475", 1.6);
      g.fillStyle = COL.gold;
      g.font = `700 19px ${FONT_MONO}`;
      g.fillText("CHECK YOUR HEALTH APP RIGHT NOW", SPINE.cx, 1399);

      g.fillStyle = COL.white;
      g.font = `700 24px ${FONT_SANS}`;
      g.fillText("Send this to someone chasing 10,000", SPINE.cx, 1448);

      g.restore();
    }
  }

  function drawArena(g, t) {
    const tr = SIM.tr;

    // Damped shake on 1965 glass pedometer shatter (+ subtle thump on AD stamp)
    let shakeX = 0, shakeY = 0;
    const dtSh = t - tr.t_shatter;
    if (dtSh >= 0 && dtSh < 0.40) {
      const mag = 9.0 * Math.exp(-dtSh * 10.5);
      shakeX = Math.round(Math.sin(dtSh * 98) * mag);
      shakeY = Math.round(Math.cos(dtSh * 120) * mag * 0.7);
    } else {
      const dtAd = t - tr.t_ad_hook;
      if (dtAd >= 0 && dtAd < 0.25) {
        const mag = 5.5 * Math.exp(-dtAd * 14.0);
        shakeX = Math.round(Math.sin(dtAd * 88) * mag);
        shakeY = Math.round(Math.cos(dtAd * 104) * mag * 0.6);
      }
    }

    g.save();
    g.translate(shakeX, shakeY);

    // Unified Physical Arena Panel (x = 56..906, y = 310..1524)
    fillStrokeRRect(g, ARENA.x, ARENA.y, ARENA.w, ARENA.h, 24, "#080e1f", "#23345a", 2.2);

    // Clip all arena scenes neatly inside rounded arena bounds
    g.save();
    rrectPath(g, ARENA.x + 2, ARENA.y + 2, ARENA.w - 4, ARENA.h - 4, 22);
    g.clip();

    drawAct1WatchAndPedometer(g, t);
    drawAct2StepStaircase(g, t);
    drawAct3CountryRace(g, t);
    drawAct4TwistAndPhoneFinale(g, t);

    g.restore();
    g.restore();
  }

  // Lower-third Subtitles directly below Arena (y = 1544..1648, x = 56..906)
  function drawSubtitlePill(g, t, sub) {
    const bx = SPINE.x, by = 1544, bw = SPINE.w, bh = 104;
    fillStrokeRRect(g, bx, by, bw, bh, 20, "#0b1228", "#2d406b", 2);
    if (!sub || !sub.text) return;

    // Exact token sets only (no substring matching bugs!)
    const goldKW = new Set(["7,000", "seven", "4,000", "four", "36x", "half", "third", "win", "good", "first"]);
    const crimKW = new Set(["10,000", "ten", "1965", "ad", "counter", "one", "percent", "million", "five", "5,000", "science", "three", "3,000"]);
    const cyanKW = new Set(["country", "india", "australia", "america", "you", "phone", "average", "drop", "send", "someone", "steps"]);

    const words = sub.words || [];
    const tokens = sub.text.split(" ").filter(Boolean);

    const maxLineW = bw - 56;
    let fSize = 31;

    function buildLines(sz) {
      g.font = `700 ${sz}px ${FONT_SANS}`;
      const spW = g.measureText(" ").width;
      const wArr = tokens.map(tk => g.measureText(tk).width);
      const singleW = wArr.reduce((a, b) => a + b, 0) + spW * Math.max(0, tokens.length - 1);
      if (singleW <= maxLineW) {
        return { spW, rows: [tokens.map((tk, i) => ({ tk, w: wArr[i], idx: i }))] };
      }
      let bestSplit = Math.ceil(tokens.length / 2);
      let bestDiff = 1e9;
      for (let sp = 1; sp < tokens.length; sp++) {
        const w1 = wArr.slice(0, sp).reduce((a, b) => a + b, 0) + spW * (sp - 1);
        const w2 = wArr.slice(sp).reduce((a, b) => a + b, 0) + spW * (tokens.length - sp - 1);
        if (w1 <= maxLineW && w2 <= maxLineW && Math.abs(w1 - w2) < bestDiff) {
          bestDiff = Math.abs(w1 - w2);
          bestSplit = sp;
        }
      }
      return {
        spW,
        rows: [
          tokens.slice(0, bestSplit).map((tk, i) => ({ tk, w: wArr[i], idx: i })),
          tokens.slice(bestSplit).map((tk, i) => ({ tk, w: wArr[bestSplit + i], idx: bestSplit + i })),
        ],
      };
    }

    let layout = null;
    while (fSize >= 22) {
      layout = buildLines(fSize);
      const ok = layout.rows.length <= 2 && layout.rows.every(r =>
        r.reduce((a, x) => a + x.w, 0) + layout.spW * Math.max(0, r.length - 1) <= maxLineW
      );
      if (ok) break;
      fSize -= 2;
    }

    g.textAlign = "left";
    g.textBaseline = "middle";
    const rowCount = layout.rows.length;
    const rowStep = fSize + 10;
    const startY = by + bh / 2 - ((rowCount - 1) * rowStep) / 2;

    for (let rIdx = 0; rIdx < rowCount; rIdx++) {
      const row = layout.rows[rIdx];
      const rowW = row.reduce((a, x) => a + x.w, 0) + layout.spW * Math.max(0, row.length - 1);
      let cx = bx + (bw - rowW) / 2;
      const cy = startY + rIdx * rowStep;

      for (const item of row) {
        const cw = item.tk.toLowerCase().replace(/[’]/g, "'").replace(/[.,:?!"'\-]/g, "");
        let col = COL.white;
        if (goldKW.has(cw)) col = COL.gold;
        else if (crimKW.has(cw)) col = COL.crimHi;
        else if (cyanKW.has(cw)) col = COL.cyan;

        g.fillStyle = col;
        g.font = `700 ${fSize}px ${FONT_SANS}`;
        g.fillText(item.tk, cx, cy);

        if (item.idx < words.length && words[item.idx].t0 <= t && t <= words[item.idx].t1 + 0.05) {
          g.strokeStyle = col === COL.white ? COL.gold : col;
          g.lineWidth = 3.5;
          g.beginPath();
          g.moveTo(cx, cy + fSize * 0.56);
          g.lineTo(cx + item.w, cy + fSize * 0.56);
          g.stroke();
        }
        cx += item.w + layout.spW;
      }
    }
  }

  function activeSubtitle(t) {
    const subs = SIM.cfg.subtitles;
    for (let i = 0; i < subs.length; i++) {
      if (t >= subs[i].t0 && t < subs[i].t1) return subs[i];
    }
    return subs[subs.length - 1];
  }

  function renderAtTime(t, g) {
    // Deep navy-obsidian gradient background
    const bg = g.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, COL.bgTop);
    bg.addColorStop(1, COL.bgBot);
    g.fillStyle = bg;
    g.fillRect(0, 0, W, H);

    // Subtle rising ambient particles across viewport
    for (const st of SIM.stars) {
      const sy = ((st.y - t * st.sp) % H + H) % H;
      const b = 0.22 + 0.45 * (0.5 + 0.5 * Math.sin(t * 2.0 + st.ph));
      g.fillStyle = `rgba(170, 200, 255, ${(b * 0.38).toFixed(2)})`;
      g.beginPath();
      g.arc(st.x, sy, st.r, 0, Math.PI * 2);
      g.fill();
    }

    drawHeaderHook(g, t);
    drawArena(g, t);
    drawSubtitlePill(g, t, activeSubtitle(t));

    // Verified source footer inside safe y <= 1695 & x <= 906
    g.fillStyle = COL.dim;
    g.font = `700 18px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("Source: Ding et al., The Lancet Public Health (2025) · Althoff et al., Nature", SPINE.cx, 1676);
  }

  window.initSim = function (cfg) { buildSimData(cfg); };
  window.renderFrameDataURL = function (fi, mime = "image/jpeg", q = 0.94) {
    renderAtTime(fi / SIM.cfg.fps, ctx);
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
    parser = argparse.ArgumentParser(description="Render The 10,000-Step Lie Reel.")
    parser.add_argument("--qa", default="", help="'auto' for keyframe PNGs or comma timestamps")
    args = parser.parse_args()

    dataset = load_step_dataset()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    print("[exp20] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    tr = build_triggers(beat_windows, beat_words, total_dur)
    total_frames = int(round(total_dur * FPS))
    print(f"[exp20] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    qa_targets = {
        0: "01_frame0_watch.png",
        min(total_frames - 1, int(round((tr["t_ad_hook"] + 0.30) * FPS))): "02_ad_stamp.png",
        min(total_frames - 1, int(round((tr["t_counter"] + 0.38) * FPS))): "03_pedometer_1965.png",
        min(total_frames - 1, int(round((tr["t_shatter"] + 0.25) * FPS))): "04_shatter_no_science.png",
        min(total_frames - 1, int(round((tr["t_half_drop"] + 0.35) * FPS))): "05_lancet_staircase_7k.png",
        min(total_frames - 1, int(round((tr["t_million"] + 0.70) * FPS))): "06_plateau_million.png",
        min(total_frames - 1, int(round((tr["t_hkg"] + 0.55) * FPS))): "07_countries_race.png",
        min(total_frames - 1, int(round((tr["t_third"] + 0.35) * FPS))): "08_twist_duel.png",
        min(total_frames - 1, int(round((tr["t_send"] + 0.45) * FPS))): "09_finale_phone_cta.png",
        max(0, total_frames - 1): "10_last_frame.png",
    }

    sim_cfg = {
        "fps": FPS,
        "totalDur": total_dur,
        "loopFade": LOOP_FADE_S,
        "curve": dataset["curve"],
        "outcomes_7k": dataset["outcomes_7k"],
        "countries": dataset["countries"],
        "subtitles": subtitles,
        "triggers": {k: v for k, v in tr.items() if k != "bw"},
    }

    print(f"[exp20] Launching headless Chromium ({CHROME_PATH or 'playwright'})...")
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

        print("[exp20] Mixing 48 kHz stereo audio...")
        master_audio = synthesize_mix(voice, tr)
        pad = (-master_audio.shape[1]) % 1024
        if pad:
            master_audio = np.pad(master_audio, ((0, 0), (0, pad)))
        master_audio = np.nan_to_num(master_audio).astype(np.float32)

        peak = float(np.max(np.abs(master_audio)))
        rms_db = 20.0 * math.log10(max(1e-8, float(np.sqrt(np.mean(master_audio ** 2)))))
        print(f"[exp20] Audio stats: peak={peak:.4f}, RMS={rms_db:.2f} dBFS, samples={master_audio.shape[1]}")

        print(f"[exp20] Encoding 1080x1920 H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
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
    print(f"[exp20] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
