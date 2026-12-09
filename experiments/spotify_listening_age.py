#!/usr/bin/env python3
"""
EXPERIMENT #19 — "Why Your Spotify Listening Age Is 70" [ep14, Instagram Track R&D]
1080x1920 @ 30fps | 48 kHz Stereo AAC | HTML5 Canvas 2D + Playwright + PyAV

Data sources (verified locally & from primary reports Dec 2026):
  - experiments/data/spotify_wrapped_2026_top10.csv
      * Official Spotify Wrapped 2026 Global Top 10 Songs (Dec 2, 2026; 788M listeners)
      * Release years: #1 Djo (2022), #2 Dominic Fike (2018), #3 sombr (Dec 2024),
        #4 Justin Bieber (2012), #5 BTS (2026 — ONLY 2026 track), #6-#8 (2025),
        #9 Michael Jackson "Billie Jean" (1982, 44 yrs old), #10 Goo Goo Dolls "Iris" (1998, 28 yrs)
      * Bonus verified Wrapped 2026 fact: Michael Jackson ranked #10 Global Artist;
        Thriller (1982) ranked #6 Global Album (ahead of Taylor Swift at #8).
  - Music Business Worldwide (Oct 2026, 234 Spotify Global Top 200 charts):
      * Back-catalog (>3 yrs old) share of Spotify Global Top 10 jumped 0.8% (2025) -> 30.9% (2026) (~38x)
  - Luminate Year-End 2025 Music Report (Jan 2026) & Midyear 2026:
      * 106,000 unique new tracks uploaded per day (253M total); 88% received <1,000 plays
      * Deep catalog (5+ years old) accounts for ~56% of total audio streams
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
DATA_CSV = ROOT / "experiments" / "data" / "spotify_wrapped_2026_top10.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_spotify_listening_age"
TTS_CACHE = OUT_DIR / "cache_spotify_listening_age_tts"
OUT_VIDEO = OUT_DIR / "exp_spotify_listening_age_v1.mp4"
LOOP_FADE_S = 0.45

NARRATION_BEATS = [
    "Spotify just told half the internet their listening age is 70.",
    "Check the global top 10 of 2026. The number one song? Four years old.",
    "Number two is eight years old. Number four dropped back in 2012.",
    "Out of all ten hits, only one song actually came out this year.",
    "Number ten is from 1998. And Billie Jean, 44 years old, cracked the top 10.",
    "Last year, old songs were under one percent of the top 10. This year, nearly a third.",
    "Over a hundred thousand new songs drop every day. Yet over half of all streams still go to older tracks.",
    "So what listening age did you get? Send this to your oldest-sounding friend.",
]
BEAT_GAPS = [0.28, 0.28, 0.28, 0.30, 0.32, 0.30, 0.34]
LEAD_IN_S = 0.08
TAIL_PAD_S = 0.75

# Digit <-> spoken word aliases so edge-tts WordBoundary maps cleanly to display text
NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "70": ("70", "seventy"),
    "10": ("10", "ten"),
    "2026": ("2026", "twenty", "twenty-six", "six"),
    "2012": ("2012", "twenty", "twelve"),
    "1998": ("1998", "nineteen", "ninety", "ninety-eight", "eight"),
    "44": ("44", "forty", "forty-four", "four"),
}


# ---------------------------------------------------------------------------
# Data Loading
# ---------------------------------------------------------------------------
def load_top10_rows() -> list[dict]:
    rows: list[dict] = []
    with DATA_CSV.open("r", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append({
                "rank": int(r["rank"]),
                "song": r["song"].strip(),
                "artist": r["artist"].strip(),
                "year": int(r["release_year"]),
                "age": int(r["age_in_2026"]),
                "bucket": r["bucket"].strip(),
                "note": r["note"].strip(),
            })
    assert len(rows) == 10, f"Expected 10 songs in {DATA_CSV}, got {len(rows)}"
    assert sum(1 for r in rows if r["year"] == 2026) == 1
    return rows


# ---------------------------------------------------------------------------
# Edge-TTS WordBoundary Streaming & Silence Tightening (+0% natural pace)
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
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|spotify_age_v1|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"spbeat_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"spbeat_{idx}_{h}.json"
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
                    # Consume trailing spoken fragments for hyphenated words or spelled-out numbers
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
    b0, b1, b2, b3, b4, b5, b6, b7 = beat_words

    # Beat 0: Wrapped Listening Age 70
    t_70 = word_time(b0, ("70", "seventy"), bw[0][1] - 0.55)

    # Beat 1: Act 1 transition + #1 End of Beginning (2022)
    t_act1 = bw[1][0] - 0.20
    t_s1 = word_time(b1, ("one", "four"), bw[1][0] + 1.35, min_t=bw[1][0] + 0.60)

    # Beat 2: #2 (2018), #3 (2024), #4 (2012)
    t_s2 = word_time(b2, ("two", "eight"), bw[2][0] + 0.30)
    t_s4 = word_time(b2, ("2012", "twelve", "four", "twenty"), bw[2][0] + 1.85, min_t=t_s2 + 0.65)
    t_s3 = 0.5 * (t_s2 + t_s4)

    # Beat 3: #5 SWIM (ONLY 2026 hit!) + #6, #7, #8 (all 2025)
    t_only2026 = word_time(b3, ("only", "one"), bw[3][0] + 1.05, min_t=bw[3][0] + 0.55)
    t_s5 = t_only2026
    t_s6 = min(bw[3][1] - 0.45, t_s5 + 0.48)
    t_s7 = min(bw[3][1] - 0.25, t_s6 + 0.24)
    t_s8 = min(bw[3][1] - 0.05, t_s7 + 0.24)

    # Beat 4: #10 Iris (1998) -> #9 Billie Jean (1982, 44 yrs old!)
    t_s10 = word_time(b4, ("1998", "nineteen", "ten"), bw[4][0] + 0.70, min_t=bw[4][0] + 0.35)
    t_s9 = word_time(b4, ("billie", "44", "forty"), bw[4][0] + 2.15, min_t=t_s10 + 0.45)

    # Beat 5: Act 2 Upper Stage (0.8% -> 30.9%)
    t_act2 = bw[5][0] - 0.20
    t_top10_rise = word_time(b5, ("one", "percent", "this"), bw[5][0] + 1.30, min_t=bw[5][0] + 0.80)
    t_third_shatter = word_time(b5, ("third", "nearly"), bw[5][1] - 0.45, min_t=t_top10_rise + 0.50)

    # Beat 6: Lower Stage (106K/day -> 88% sink, and Deep Catalog -> 56% past 50%)
    t_firehose = bw[6][0] - 0.12
    t_half_cross = word_time(b6, ("half", "all"), bw[6][0] + 2.40, min_t=bw[6][0] + 1.60)
    # Continue landing the final 56% / sink orbs into early Beat 7 so late freeze stays <= 3.2s
    t_56_lock = min(bw[7][0] + 1.25, word_time(b7, ("send", "oldest"), bw[7][0] + 1.55) - 0.15)

    # Beat 7: Finale CTA & Share Prompt
    t_cta = bw[7][0] + 0.15
    t_send = word_time(b7, ("send", "oldest", "friend"), bw[7][0] + 1.80, min_t=t_cta + 0.60)

    tr = {
        "t_70": t_70,
        "t_act1": t_act1,
        "t_s1": t_s1,
        "t_s2": t_s2,
        "t_s3": t_s3,
        "t_s4": t_s4,
        "t_s5": t_s5,
        "t_s6": t_s6,
        "t_s7": t_s7,
        "t_s8": t_s8,
        "t_s10": t_s10,
        "t_s9": t_s9,
        "t_act2": t_act2,
        "t_top10_rise": t_top10_rise,
        "t_third_shatter": t_third_shatter,
        "t_firehose": t_firehose,
        "t_half_cross": t_half_cross,
        "t_56_lock": t_56_lock,
        "t_cta": t_cta,
        "t_send": t_send,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp19] Beat windows & WordBoundary events:")
    for idx, ((b0s, b1s), ws) in enumerate(zip(bw, beat_words)):
        wc = sum(1 for w in NARRATION_BEATS[idx].split() if any(ch.isalnum() for ch in w))
        wpm = wc / max(0.2, b1s - b0s) * 60.0
        sample_w = ", ".join(f"{w['text']}@{w['t0']:.2f}" for w in ws[:12])
        print(f"  Beat {idx} [{b0s:.2f}s -> {b1s:.2f}s] ({b1s-b0s:.2f}s, {wpm:.0f} wpm): {sample_w}")
    print("[exp19] Key triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:16s} = {v:.2f}s")
    print(f"[exp19] Final hold after t_56_lock = {total_dur - t_56_lock:.2f}s (must be <= 3.50s)")
    return tr


# ---------------------------------------------------------------------------
# 48 kHz Stereo Audio Mix (Original Lo-Fi Vinyl Synth Bed + Wide Ducking + SFX)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Warm original Rhodes/analog synth chord progression (Am7 -> Fmaj7 -> Dm9 -> Em7)
    bar = (t % 8.0)
    root_f = np.select(
        [bar < 2.0, bar < 4.0, bar < 6.0],
        [110.00, 87.31, 73.42],
        default=82.41,
    )
    mid_f = np.select(
        [bar < 2.0, bar < 4.0, bar < 6.0],
        [261.63, 220.00, 220.00],
        default=246.94,
    )
    hi_f = np.select(
        [bar < 2.0, bar < 4.0, bar < 6.0],
        [329.63, 261.63, 293.66],
        default=293.66,
    )

    ph_bass = 2.0 * math.pi * np.cumsum(root_f) / SAMPLE_RATE
    bass = 0.29 * np.sin(ph_bass) + 0.09 * np.sin(2.0 * ph_bass)
    # 92 BPM soft lo-fi sidechain pulse
    pulse = 0.62 + 0.38 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (92.0 / 60.0) * t))

    ph_mid = 2.0 * math.pi * np.cumsum(mid_f) / SAMPLE_RATE
    ph_hi = 2.0 * math.pi * np.cumsum(hi_f) / SAMPLE_RATE
    pad_l = 0.088 * np.sin(ph_mid + 0.22 * np.sin(2.0 * math.pi * 0.25 * t)) + 0.055 * np.sin(ph_hi)
    pad_r = 0.088 * np.sin(ph_hi - 0.22 * np.sin(2.0 * math.pi * 0.25 * t)) + 0.055 * np.sin(ph_mid)

    # Subtle warm vinyl crackle texture (filtered deterministic crackle spikes)
    rng_v = np.random.RandomState(2026)
    crackle = np.zeros(n, dtype=np.float32)
    c_idx = rng_v.randint(0, n - 64, size=int(tr["total_dur"] * 9))
    for ci in c_idx:
        crackle[ci : ci + 18] += rng_v.uniform(0.006, 0.016) * np.exp(-np.arange(18) * 0.35)

    tension = np.where(t >= tr["t_act2"], 1.12, 0.94).astype(np.float32)
    music = np.vstack([
        (bass * pulse * tension + pad_l + crackle * 0.45).astype(np.float32),
        (bass * pulse * tension + pad_r + crackle * 0.45).astype(np.float32),
    ])

    # Wide 0.75s anti-pumping ducking envelope
    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    ker = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, ker, mode="same")
    duck = np.where(smooth_v > 0.012, 0.085, 0.195).astype(np.float32)
    music *= np.convolve(duck, ker, mode="same")

    sfx = np.zeros_like(voice)

    def put(i0: int, w: np.ndarray, pan: float = 0.5):
        ln = len(w)
        if i0 < 0 or i0 + ln >= n:
            return
        sfx[0, i0 : i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (w * pan).astype(np.float32)

    def tone(ts: float, f: float, amp: float, pan: float = 0.5, dur: float = 0.18, decay: float = 15.0):
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.32 * amp * np.sin(4.0 * math.pi * f * lt)) * np.exp(-lt * decay)
        put(int(ts * SAMPLE_RATE), w.astype(np.float32), pan)

    def vinyl_whoosh(ts: float, pan: float = 0.38, freq_drop: float = 520.0):
        dur = 0.18
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = freq_drop * ((140.0 / freq_drop) ** (lt / dur))
        sine_body = 0.048 * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 16.0)
        put(int(ts * SAMPLE_RATE), sine_body.astype(np.float32), pan)
        tone(ts + 0.08, freq_drop * 1.15, 0.052, pan, dur=0.14, decay=18.0)

    def shatter(ts: float, seed: int = 71, amp: float = 1.0, pan: float = 0.35):
        dur = 0.36
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 112.0 * ((34.0 / 112.0) ** (lt / dur))
        sub = 0.24 * amp * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 10.5)
        nz = np.random.RandomState(seed).normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(nz, prepend=nz[0])
        glass = (
            0.095 * hp
            + 0.062 * np.sin(2.0 * math.pi * 2420.0 * lt)
            + 0.052 * np.sin(2.0 * math.pi * 3290.0 * lt)
            + 0.040 * np.sin(2.0 * math.pi * 4180.0 * lt)
        ) * amp * np.exp(-lt * 13.0)
        put(int(ts * SAMPLE_RATE), (sub + glass).astype(np.float32), pan)

    # Opening needle drop & odometer ticks + "70" pop
    tone(0.02, 330.0, 0.048, 0.5, dur=0.18, decay=16.0)
    for k in range(10):
        tk = 0.22 + k / 10.0 * max(0.4, tr["t_70"] - 0.30)
        tone(tk, 520.0 + k * 42.0, 0.020, 0.5, dur=0.06, decay=42.0)
    tone(tr["t_70"], 783.99, 0.065, 0.5, dur=0.28, decay=10.5)
    tone(tr["t_70"] + 0.05, 1046.50, 0.052, 0.5, dur=0.26, decay=11.0)

    # 10 song vinyl drops panned by release-year distance
    drops = [
        (tr["t_s1"], 523.25, 0.58),
        (tr["t_s2"], 466.16, 0.48),
        (tr["t_s3"], 587.33, 0.65),
        (tr["t_s4"], 415.30, 0.38),
        (tr["t_s5"], 880.00, 0.80),   # #5 SWIM (ONLY 2026 hit - bright Mint chord!)
        (tr["t_s6"], 659.25, 0.72),
        (tr["t_s7"], 698.46, 0.72),
        (tr["t_s8"], 739.99, 0.72),
        (tr["t_s10"], 349.23, 0.26),
    ]
    for ts, f, pan in drops:
        vinyl_whoosh(ts, pan=pan, freq_drop=f)
    # Extra Mint chime on #5 SWIM
    tone(tr["t_s5"] + 0.04, 1046.50, 0.058, 0.80, dur=0.30, decay=9.0)
    tone(tr["t_s5"] + 0.09, 1318.51, 0.045, 0.80, dur=0.30, decay=9.0)

    # #9 Billie Jean 1982 left-wall smash + shatter
    shatter(tr["t_s9"], seed=82, amp=1.05, pan=0.24)

    # Act 2: Top 10 old hits surge ticks + barrier break (0.8% -> 30.9%)
    for k in range(12):
        ts = tr["t_top10_rise"] + k / 12.0 * max(0.3, tr["t_third_shatter"] - tr["t_top10_rise"])
        tone(ts, 440.0 + k * 48.0, 0.022, 0.62, dur=0.07, decay=38.0)
    shatter(tr["t_third_shatter"], seed=38, amp=1.0, pan=0.58)

    # Lower stage 106K orb cascade ticks + 50% crossing golden chime
    rng_m = np.random.RandomState(404)
    span_len = max(0.5, tr["t_56_lock"] - tr["t_firehose"])
    for k in range(24):
        ts = tr["t_firehose"] + (k + 0.3) / 24.0 * span_len
        pan_o = 0.30 if (k % 2 == 0) else 0.70
        tone(ts, float(rng_m.uniform(520.0, 960.0)), 0.018, pan_o, dur=0.055, decay=48.0)
    tone(tr["t_half_cross"], 783.99, 0.058, 0.72, dur=0.30, decay=9.0)
    tone(tr["t_half_cross"] + 0.06, 1046.50, 0.052, 0.72, dur=0.32, decay=8.5)

    # Finale CTA chime
    tone(tr["t_cta"], 783.99, 0.048, 0.45, dur=0.28, decay=9.5)
    tone(tr["t_send"], 1046.50, 0.052, 0.60, dur=0.30, decay=8.5)

    fo = min(int(0.40 * SAMPLE_RATE), n)
    music[:, -fo:] *= np.linspace(1.0, 0.30, fo, dtype=np.float32)

    mixed = np.nan_to_num(np.tanh((voice * 1.32 + music + sfx) * 1.56)).astype(np.float32)
    return mixed


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D — Time-Machine Vinyl Deck + Decade Rails + Catalog Arena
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
    panelHi: "#111b36",
    stroke: "#26375d",
    white: "#f8faff",
    soft: "#bccae6",
    dim: "#7184ad",
    mintLo: "#0e6f44",
    mint: "#22e584",
    mintHi: "#7effbe",
    goldLo: "#b87a0c",
    gold: "#ffd63e",
    goldCap: "#fff6bf",
    crimLo: "#8f132d",
    crim: "#ff4d6d",
    crimHi: "#ff99ac",
    cyan: "#38eff0",
  };

  // Strict IG/YT right-rail safe vertical spine for Arena, Captions, Scoreboard & Footer
  const SPINE = { x: 44, w: 860, r: 904, cx: 474 };
  const ARENA = { x: 44, y: 242, w: 860, h: 1076, r: 904, b: 1318 };

  function clamp(v, a = 0, b = 1) { return v < a ? a : (v > b ? b : v); }
  function lerp(a, b, t) { return a + (b - a) * clamp(t); }
  function easeOutCubic(u) { u = clamp(u); return 1 - Math.pow(1 - u, 3); }
  function easeOutBack(u) {
    u = clamp(u);
    const c1 = 1.70158, c3 = c1 + 1;
    return 1 + c3 * Math.pow(u - 1, 3) + c1 * Math.pow(u - 1, 2);
  }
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

  // Song color classification by release era
  function songPalette(song) {
    if (song.year === 2026) return { main: COL.mint, hi: COL.mintHi, lo: COL.mintLo, tag: "2026 · ONLY NEW" };
    if (song.year >= 2024) return { main: COL.gold, hi: COL.goldCap, lo: COL.goldLo, tag: `${song.year} · ${song.age}Y` };
    return { main: COL.crim, hi: COL.crimHi, lo: COL.crimLo, tag: `${song.year} · ${song.age} YRS` };
  }

  // Non-linear year -> X inside Act 1 rail (1982 left wall -> 2026 Launch Gate on right)
  const RAIL_X0 = 132;
  const RAIL_X1 = 830;
  function yearToX(year) {
    const frac = clamp((2026 - year) / 44.0, 0, 1);
    return RAIL_X1 - (RAIL_X1 - RAIL_X0) * Math.pow(frac, 0.55);
  }

  function buildSimData(cfg) {
    const rng = mulberry32(20261209);
    const stars = [];
    for (let i = 0; i < 85; i++) {
      stars.push({
        x: rng() * W,
        y: rng() * H,
        r: 0.9 + rng() * 1.9,
        ph: rng() * 6.28,
        sp: 8 + rng() * 14,
      });
    }

    const tr = cfg.triggers;
    const dropMap = {
      1: tr.t_s1,
      2: tr.t_s2,
      3: tr.t_s3,
      4: tr.t_s4,
      5: tr.t_s5,
      6: tr.t_s6,
      7: tr.t_s7,
      8: tr.t_s8,
      9: tr.t_s9,
      10: tr.t_s10,
    };

    const songs = cfg.songs.map((s) => ({
      ...s,
      tDrop: dropMap[s.rank],
      tLand: dropMap[s.rank] + (s.year === 2026 ? 0.16 : 0.42),
      targetX: yearToX(s.year),
      pal: songPalette(s),
    }));

    // Deterministic shard bursts (240 Hz sub-stepped feel)
    function makeShards(tStart, cx, cy, count, seedBase, palette) {
      const r2 = mulberry32(seedBase);
      const out = [];
      for (let i = 0; i < count; i++) {
        const ang = (i / count) * Math.PI * 2 + (r2() - 0.5) * 0.35;
        const spd = 170 + r2() * 340;
        out.push({
          tStart,
          cx,
          cy,
          vx: Math.cos(ang) * spd,
          vy: Math.sin(ang) * spd - 90,
          rot0: r2() * 6.28,
          vrot: (r2() - 0.5) * 14,
          sz: 5 + r2() * 7,
          col: palette[i % palette.length],
        });
      }
      return out;
    }

    // Row 9 center for Billie Jean 1982 smash (idx = 8)
    const bjY = 334 + 8 * 96 + 62;
    const bjX = yearToX(1982);
    const shardsBJ = makeShards(tr.t_s9 + 0.40, bjX, bjY, 28, 1982, [COL.crim, COL.gold, COL.white]).map((sh) => ({
      ...sh,
      kind: "bj",
      sz: sh.sz * 0.65,
      vx: Math.abs(sh.vx) * 0.65 + 40,
      vy: sh.vy * 0.45,
    }));
    const shardsTop10 = makeShards(tr.t_third_shatter, 663, 470, 34, 309, [COL.gold, COL.crim, COL.cyan, COL.white]).map((sh) => ({
      ...sh,
      kind: "top10",
    }));

    // Pre-generate 106K firehose orb trajectories (continuous spawn from t_firehose -> total_dur)
    const firehoseOrbs = [];
    const r3 = mulberry32(106000);
    for (let i = 0; i < 150; i++) {
      const start = tr.t_firehose + (i / 145) * (cfg.totalDur - tr.t_firehose);
      const isWinner = (i % 8 === 0); // ~12% survive; ~88% drain to <1K plays
      firehoseOrbs.push({
        t0: start,
        dur: 1.05 + r3() * 0.45,
        dx: (r3() - 0.5) * 240,
        spin: (r3() - 0.5) * 3,
        sz: 4.5 + r3() * 3.0,
        winner: isWinner,
      });
    }

    // Pre-generate 56% Deep Catalog landed vinyl orbs inside left 8 cols (x=524..740, floor=1262, top edge=1027 -> full row above 50% line @1063!)
    const vaultOrbs = [];
    const r4 = mulberry32(56000);
    const totalVault = 96;
    const cols = 8;
    for (let i = 0; i < totalVault; i++) {
      const colIdx = i % cols;
      const rowIdx = Math.floor(i / cols);
      const tx = 524 + colIdx * 30 + (rowIdx % 2 === 1 ? 6 : 0) + (r4() - 0.5) * 4;
      const ty = 1249 - rowIdx * 19.2 + (r4() - 0.5) * 2.5;
      const landT = tr.t_firehose + 0.18 + (i / (totalVault - 1)) * Math.max(1.2, tr.t_56_lock - tr.t_firehose - 0.18);
      vaultOrbs.push({
        tx,
        ty,
        dropT: landT - 0.34,
        landT,
        col: i % 3 === 0 ? COL.gold : COL.crim,
        r: 10.5,
      });
    }

    SIM = {
      cfg,
      tr,
      songs,
      stars,
      shards: [...shardsBJ, ...shardsTop10],
      firehoseOrbs,
      vaultOrbs,
    };
  }

  function renderShards(g, t, kindFilter = null) {
    for (const sh of SIM.shards) {
      if (kindFilter && sh.kind !== kindFilter) continue;
      const dt = t - sh.tStart;
      if (dt < 0 || dt > 1.15) continue;
      const alpha = clamp(1 - dt / 1.15);
      const x = sh.cx + sh.vx * dt;
      const y = sh.cy + sh.vy * dt + 420 * dt * dt;
      const rot = sh.rot0 + sh.vrot * dt;
      g.save();
      g.globalAlpha = alpha;
      g.translate(x, y);
      g.rotate(rot);
      g.fillStyle = sh.col;
      g.beginPath();
      g.moveTo(0, -sh.sz);
      g.lineTo(sh.sz * 0.85, sh.sz * 0.7);
      g.lineTo(-sh.sz * 0.7, sh.sz * 0.45);
      g.closePath();
      g.fill();
      g.restore();
    }
  }

  function drawVinylDisc(g, cx, cy, r, angle, labelCol, centerText, glowAlpha = 0.35) {
    g.save();
    g.translate(cx, cy);
    // Outer soft halo
    if (glowAlpha > 0.01) {
      const grad = g.createRadialGradient(0, 0, r * 0.55, 0, 0, r * 1.38);
      grad.addColorStop(0, labelCol + "55");
      grad.addColorStop(1, "rgba(0,0,0,0)");
      g.fillStyle = grad;
      g.beginPath();
      g.arc(0, 0, r * 1.38, 0, Math.PI * 2);
      g.fill();
    }
    g.rotate(angle);
    // Vinyl shell
    g.fillStyle = "#101626";
    g.beginPath();
    g.arc(0, 0, r, 0, Math.PI * 2);
    g.fill();
    g.strokeStyle = labelCol;
    g.lineWidth = r > 60 ? 3.5 : 2.0;
    g.stroke();

    // Grooves + rotating specular glint arcs
    const grooveCount = r > 60 ? 6 : 2;
    for (let k = 1; k <= grooveCount; k++) {
      const gr = r * (0.44 + 0.48 * k / (grooveCount + 1));
      g.strokeStyle = "rgba(170, 195, 245, 0.16)";
      g.lineWidth = 1.2;
      g.beginPath();
      g.arc(0, 0, gr, 0, Math.PI * 2);
      g.stroke();

      g.strokeStyle = "rgba(255, 255, 255, 0.28)";
      g.lineWidth = r > 60 ? 2.5 : 1.4;
      g.beginPath();
      g.arc(0, 0, gr, -0.45, 0.35);
      g.stroke();
      g.beginPath();
      g.arc(0, 0, gr, Math.PI - 0.45, Math.PI + 0.35);
      g.stroke();
    }

    // Center label
    const lr = r * 0.42;
    g.fillStyle = labelCol;
    g.beginPath();
    g.arc(0, 0, lr, 0, Math.PI * 2);
    g.fill();

    // Inner spindle hole
    if (!centerText) {
      g.fillStyle = "#080c18";
      g.beginPath();
      g.arc(0, 0, Math.max(2.5, r * 0.08), 0, Math.PI * 2);
      g.fill();
    }
    g.restore();

    if (centerText) {
      g.save();
      g.fillStyle = "#060914";
      g.font = `700 ${Math.round(r * 0.62)}px ${FONT_MONO}`;
      g.textAlign = "center";
      g.textBaseline = "middle";
      g.fillText(centerText, cx, cy + 1);
      g.restore();
    }
  }

  function drawAct0VinylDeck(g, t, alpha) {
    if (alpha <= 0.01) return;
    const tr = SIM.tr;
    g.save();
    g.globalAlpha = alpha;

    const cx = SPINE.cx, cy = 768, R = 248;

    // Top comparison pills inside Arena
    fillStrokeRRect(g, 84, 286, 360, 108, 20, "#0d1730", COL.mint, 2.5);
    g.fillStyle = COL.soft;
    g.font = `700 18px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("YOUR REAL AGE", 264, 316);
    g.fillStyle = COL.mint;
    g.font = `700 46px ${FONT_MONO}`;
    g.fillText("25 YRS", 264, 360);

    const ageU = clamp(t / Math.max(0.4, tr.t_70));
    const shownAge = Math.round(lerp(25, 70, easeOutCubic(ageU)));
    const pop70 = t >= tr.t_70 ? easeOutBack(clamp((t - tr.t_70) / 0.25)) : 0;
    const rightCol = t >= tr.t_70 ? COL.crim : COL.gold;
    fillStrokeRRect(g, 504, 286, 360, 108, 20, "#151229", rightCol, 2.5 + pop70);
    g.fillStyle = COL.soft;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("SPOTIFY LISTENING AGE", 684, 316);
    g.fillStyle = rightCol;
    g.font = `700 46px ${FONT_MONO}`;
    g.fillText(`${shownAge} YRS`, 684, 360);

    // 48 pulsing radial spectrum bars around the vinyl platter (Frame-0 motion!)
    const bars = 48;
    for (let i = 0; i < bars; i++) {
      const a = (i / bars) * Math.PI * 2 + t * 0.45;
      const amp = 26 + 38 * (0.5 + 0.5 * Math.sin(t * 7.2 + i * 0.65)) * (0.55 + 0.45 * Math.cos(t * 3.1 - i * 0.4));
      const r0 = R + 16;
      const r1 = r0 + amp;
      const barCol = i % 3 === 0 ? COL.mint : (i % 3 === 1 ? COL.gold : COL.crim);
      g.strokeStyle = barCol;
      g.lineWidth = 6;
      g.lineCap = "round";
      g.beginPath();
      g.moveTo(cx + Math.cos(a) * r0, cy + Math.sin(a) * r0);
      g.lineTo(cx + Math.cos(a) * r1, cy + Math.sin(a) * r1);
      g.stroke();
    }

    // Spinning volumetric vinyl record (already rotating at Frame 0!)
    const spin = 0.65 + t * 2.1;
    drawVinylDisc(g, cx, cy, R, spin, rightCol, null, 0.55);

    // Big crisp center age inside platter
    g.fillStyle = "#080c18";
    g.beginPath();
    g.arc(cx, cy, R * 0.36, 0, Math.PI * 2);
    g.fill();
    g.strokeStyle = rightCol;
    g.lineWidth = 3;
    g.stroke();

    g.fillStyle = COL.white;
    g.font = `700 84px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText(`${shownAge}`, cx, cy - 8);
    g.fillStyle = rightCol;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("WRAPPED AGE", cx, cy + 48);

    // Turntable Tonearm gently tracking groove
    const pivotX = cx + 265, pivotY = cy - 220;
    const tipX = cx + 128 + Math.sin(t * 2.4) * 2.5, tipY = cy + 62;
    g.strokeStyle = "#3c4c76";
    g.lineWidth = 10;
    g.lineCap = "round";
    g.beginPath();
    g.moveTo(pivotX, pivotY);
    g.lineTo(pivotX - 38, cy - 30);
    g.lineTo(tipX, tipY);
    g.stroke();
    g.fillStyle = COL.gold;
    g.beginPath();
    g.arc(pivotX, pivotY, 22, 0, Math.PI * 2);
    g.fill();
    fillStrokeRRect(g, tipX - 18, tipY - 8, 30, 18, 5, COL.gold, COL.white, 1.5);

    // Bottom prompt pill inside Arena
    fillStrokeRRect(g, 130, 1144, 688, 72, 22, "#101a36", rightCol, 2.5);
    g.fillStyle = COL.white;
    g.font = `700 26px ${FONT_SANS}`;
    g.fillText(
      t >= tr.t_70 ? "WHY? CHECK SPOTIFY'S OWN TOP 10..." : "PLAYING GLOBAL HIT CHARTS...",
      cx,
      1181
    );

    g.restore();
  }

  function drawAct1TimeRails(g, t, alpha) {
    if (alpha <= 0.01) return;
    const tr = SIM.tr;
    g.save();
    g.globalAlpha = alpha;

    // Header bar for release timeline
    g.fillStyle = COL.soft;
    g.font = `700 18px ${FONT_MONO}`;
    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillText("GLOBAL TOP 10 OF 2026  ·  SHOT BACK TO RELEASE YEAR", 66, 268);

    // Year gridlines & ticks
    const ticks = [
      { y: 1982, label: "1982" },
      { y: 1998, label: "1998" },
      { y: 2012, label: "2012" },
      { y: 2018, label: "2018" },
      { y: 2022, label: "2022" },
      { y: 2026, label: "2026" },
    ];
    for (const tk of ticks) {
      const gx = yearToX(tk.y);
      const is26 = tk.y === 2026;
      g.strokeStyle = is26 ? "rgba(34, 229, 132, 0.55)" : "rgba(113, 132, 173, 0.22)";
      g.lineWidth = is26 ? 3 : 1.5;
      g.setLineDash(is26 ? [] : [5, 7]);
      g.beginPath();
      g.moveTo(gx, 316);
      g.lineTo(gx, 1296);
      g.stroke();
      g.setLineDash([]);

      g.fillStyle = is26 ? COL.mint : COL.dim;
      g.font = `700 17px ${FONT_MONO}`;
      g.textAlign = "center";
      g.fillText(tk.label, gx, 304);
    }

    // Pass 1: Row cards, rail tracks & spinning vinyl discs
    for (let i = 0; i < SIM.songs.length; i++) {
      const s = SIM.songs[i];
      const ry = 334 + i * 96;
      const dropped = t >= s.tDrop;
      const uMove = dropped ? clamp((t - s.tDrop) / (s.tLand - s.tDrop)) : 0;
      const landed = t >= s.tLand;
      const isSpotlight = dropped && (t < s.tLand + 1.15 || (s.year === 2026 && t >= tr.t_s5 && t < tr.t_s10) || (s.rank === 9 && t >= tr.t_s9));

      const rowFill = isSpotlight ? "#131d3b" : "#0b1227";
      const rowEdge = landed ? (s.year === 2026 ? COL.mint : (isSpotlight ? s.pal.main : "#23345b")) : "#182444";
      fillStrokeRRect(g, 58, ry + 4, 832, 86, 14, rowFill, rowEdge, (s.year === 2026 && landed) || isSpotlight ? 2.5 : 1.3);

      const trackY = ry + 62;
      g.strokeStyle = "#192647";
      g.lineWidth = 6;
      g.lineCap = "round";
      g.beginPath();
      g.moveTo(RAIL_X0, trackY);
      g.lineTo(RAIL_X1, trackY);
      g.stroke();

      const curX = lerp(RAIL_X1, s.targetX, s.year === 2026 ? 0 : easeOutCubic(uMove));
      if (dropped) {
        if (s.year < 2026) {
          g.strokeStyle = s.pal.main;
          g.lineWidth = 7;
          g.beginPath();
          g.moveTo(curX, trackY);
          g.lineTo(RAIL_X1, trackY);
          g.stroke();
        }
        if (landed && t - s.tLand < 0.75) {
          const ru = (t - s.tLand) / 0.75;
          g.save();
          g.globalAlpha *= (1 - ru) * 0.85;
          g.strokeStyle = s.pal.hi;
          g.lineWidth = 3;
          g.beginPath();
          g.arc(curX, trackY, 18 + ru * (s.rank === 9 || s.year === 2026 ? 56 : 30), 0, Math.PI * 2);
          g.stroke();
          g.restore();
        }
        const yrShort = String(s.year).slice(-2);
        const discR = (s.year === 2026 || s.rank === 9) ? 21 : 18;
        drawVinylDisc(g, curX, trackY, discR, t * 3.8 + i, s.pal.main, yrShort, 0.45);
      } else {
        g.fillStyle = "#2b3d68";
        g.beginPath();
        g.arc(RAIL_X1, trackY, 8, 0, Math.PI * 2);
        g.fill();
      }
    }

    // Impact shards behind row text so '#9 Billie Jean' & '#10 Iris' stay razor sharp
    renderShards(g, t, "bj");

    // Pass 2: Row song titles & release-year pills cleanly above shards
    for (let i = 0; i < SIM.songs.length; i++) {
      const s = SIM.songs[i];
      const ry = 334 + i * 96;
      const dropped = t >= s.tDrop;
      const landed = t >= s.tLand;
      const labelAlpha = dropped ? 1.0 : 0.34;
      g.save();
      g.globalAlpha *= labelAlpha;
      g.fillStyle = dropped ? s.pal.main : COL.dim;
      g.font = `700 19px ${FONT_MONO}`;
      g.textAlign = "left"; g.textBaseline = "middle";
      g.fillText(`#${s.rank}`, 74, ry + 25);

      g.fillStyle = COL.white;
      g.font = `700 20px ${FONT_SANS}`;
      const songTitle = s.song;
      g.fillText(songTitle, 122, ry + 25);
      const sw = g.measureText(songTitle).width;

      g.fillStyle = COL.soft;
      g.font = `700 17px ${FONT_SANS}`;
      g.fillText(` · ${s.artist}`, 124 + sw, ry + 25);

      const pillTxt = landed ? s.pal.tag : "WAITING";
      const pillCol = landed ? s.pal.main : COL.dim;
      const pillW = landed ? 168 : 112;
      fillStrokeRRect(g, 876 - pillW, ry + 11, pillW, 28, 10, "#080e1f", pillCol, 1.8);
      g.fillStyle = pillCol;
      g.font = `700 15px ${FONT_MONO}`;
      g.textAlign = "center";
      g.fillText(pillTxt, 876 - pillW / 2, ry + 26);
      g.restore();
    }

    // Bonus Billie Jean + Thriller 1982 callout neatly in open right zone of row 9 (ry + 44..82)
    if (t >= tr.t_s9 + 0.35) {
      const bu = easeOutCubic((t - (tr.t_s9 + 0.35)) / 0.25);
      const bjRowY = 334 + 8 * 96;
      g.save();
      g.globalAlpha *= bu;
      fillStrokeRRect(g, 330, bjRowY + 46, 470, 32, 10, "#1c0e1e", COL.crim, 2);
      g.fillStyle = COL.goldCap;
      g.font = `700 15px ${FONT_MONO}`;
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillText("THRILLER (1982) · #6 ALBUM OF 2026!", 565, bjRowY + 62);
      g.restore();
    }

    g.restore();
  }

  function drawAct2Takeover(g, t, alpha) {
    if (alpha <= 0.01) return;
    const tr = SIM.tr;
    g.save();
    g.globalAlpha = alpha;

    // -----------------------------------------------------------------------
    // UPPER STAGE (y = 258..730): Old Hits (>3 yrs) in Global Top 10: 0.8% -> 30.9%
    // -----------------------------------------------------------------------
    fillStrokeRRect(g, 60, 258, 828, 472, 18, "#0a1124", "#223259", 1.8);
    g.fillStyle = COL.gold;
    g.font = `700 20px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("BACK CATALOG (>3 YRS OLD) SHARE OF GLOBAL TOP 10", 474, 290);

    const floorY = 692;
    const maxColH = 290; // represents 45% ceiling so 30.9% sits well inside tube border
    const colScale = 45.0;
    const uSurge = clamp((t - tr.t_top10_rise) / Math.max(0.4, tr.t_third_shatter - tr.t_top10_rise + 0.15));
    const pct2026 = lerp(0.8, 30.9, easeOutCubic(uSurge));
    const h2025 = Math.max(8, (0.8 / colScale) * maxColH);
    const h2026 = Math.max(8, (pct2026 / colScale) * maxColH);

    // Left glass column: 2025 (0.8%)
    const lx = 176, colW = 190;
    fillStrokeRRect(g, lx, floorY - maxColH, colW, maxColH, 14, "#070c1a", "#26375f", 1.8);
    fillStrokeRRect(g, lx + 4, floorY - h2025, colW - 8, h2025, 4, COL.crim, COL.crimHi, 1.5);
    g.fillStyle = COL.white;
    g.font = `700 32px ${FONT_MONO}`;
    g.fillText("0.8%", lx + colW / 2, floorY - h2025 - 26);
    g.fillStyle = COL.soft;
    g.font = `700 21px ${FONT_MONO}`;
    g.fillText("2025", lx + colW / 2, floorY + 26);

    // Right glass column: 2026 (30.9% stacked vinyl slices)
    const rx = 582;
    fillStrokeRRect(g, rx, floorY - maxColH, colW, maxColH, 14, "#070c1a", t >= tr.t_third_shatter ? COL.gold : "#26375f", 2.2);
    const nSlices = 16;
    const fillSlices = Math.ceil((pct2026 / 30.9) * nSlices);
    const fullH = (30.9 / colScale) * maxColH;
    for (let s = 0; s < fillSlices; s++) {
      const sh = fullH / nSlices - 3;
      const sy = floorY - (s + 1) * (fullH / nSlices) + 1.5;
      const sc = s % 3 === 0 ? COL.gold : COL.crim;
      fillStrokeRRect(g, rx + 8, sy, colW - 16, sh, 5, sc, COL.goldCap, 1);
    }
    g.fillStyle = COL.gold;
    g.font = `700 36px ${FONT_MONO}`;
    g.fillText(`${pct2026.toFixed(1)}%`, rx + colW / 2, floorY - h2026 - 24);
    g.fillStyle = COL.gold;
    g.font = `700 21px ${FONT_MONO}`;
    g.fillText("2026", rx + colW / 2, floorY + 26);

    // 2025 threshold line across both columns + 38x badge cleanly above & sweeping arrow
    const gateY = floorY - h2025;
    if (t < tr.t_third_shatter) {
      g.strokeStyle = COL.cyan;
      g.lineWidth = 2.5;
      g.setLineDash([8, 6]);
      g.beginPath();
      g.moveTo(110, gateY);
      g.lineTo(830, gateY);
      g.stroke();
      g.setLineDash([]);
    }
    if (t >= tr.t_third_shatter) {
      const bu = easeOutCubic((t - tr.t_third_shatter) / 0.25);
      // Sweeping gold jump arc in center negative space between columns
      g.save();
      g.globalAlpha *= bu;
      g.strokeStyle = COL.gold;
      g.lineWidth = 3.5;
      g.beginPath();
      g.moveTo(lx + colW + 12, floorY - 38);
      g.quadraticCurveTo(474, floorY - 120, rx - 14, floorY - fullH * 0.72);
      g.stroke();
      // Vector arrowhead
      g.fillStyle = COL.gold;
      g.beginPath();
      g.moveTo(rx - 10, floorY - fullH * 0.72 - 3);
      g.lineTo(rx - 26, floorY - fullH * 0.72 - 12);
      g.lineTo(rx - 22, floorY - fullH * 0.72 + 10);
      g.closePath();
      g.fill();
      // Badge cleanly centered 50+ px above 30.9% column top
      fillStrokeRRect(g, 304, 330, 340, 46, 14, "#1f1224", COL.gold, 2.5);
      g.fillStyle = COL.gold;
      g.font = `700 22px ${FONT_MONO}`;
      g.fillText("38x JUMP IN ONE YEAR", 474, 354);
      g.restore();
    }

    // -----------------------------------------------------------------------
    // LOWER STAGE (y = 754..1298): 106,000 New/Day Funnel vs. 56% Deep Catalog Vault
    // -----------------------------------------------------------------------
    const lowAlpha = clamp((t - (tr.t_firehose - 0.15)) / 0.35);
    g.save();
    g.globalAlpha *= (0.45 + 0.55 * lowAlpha);

    // Lower Left: 106K New Songs / Day -> 88% < 1K plays
    fillStrokeRRect(g, 60, 754, 402, 544, 18, "#0a1124", "#223259", 1.8);
    g.fillStyle = COL.mint;
    g.font = `700 22px ${FONT_MONO}`;
    g.fillText("106,000 NEW / DAY", 261, 788);
    g.fillStyle = COL.soft;
    g.font = `700 16px ${FONT_MONO}`;
    g.fillText("SPOTIFY + STREAMING UPLOADS", 261, 814);

    // Nozzle portal at y=844
    fillStrokeRRect(g, 206, 836, 110, 24, 8, "#132933", COL.mint, 2);

    // Lower sink bin y=1020..1264 (88% < 1,000 plays)
    fillStrokeRRect(g, 94, 1020, 334, 244, 16, "#070c1a", COL.crimLo, 2);
    if (t >= tr.t_firehose) {
      const sinkFillU = clamp((t - tr.t_firehose) / Math.max(0.5, tr.t_56_lock - tr.t_firehose));
      const sinkH = lerp(16, 204, easeOutCubic(sinkFillU));
      fillStrokeRRect(g, 102, 1258 - sinkH, 318, sinkH, 10, "#4a1123", COL.crim, 1.5);

      for (const orb of SIM.firehoseOrbs) {
        const dt = t - orb.t0;
        if (dt < 0 || dt > orb.dur) continue;
        const u = dt / orb.dur;
        const ox = 261 + orb.dx * (0.2 + 0.8 * easeOutCubic(u)) + Math.sin(dt * 12 + orb.spin) * 5;
        const oy = 860 + u * 370;
        g.fillStyle = orb.winner ? COL.gold : COL.mint;
        g.beginPath();
        g.arc(ox, oy, orb.sz, 0, Math.PI * 2);
        g.fill();
      }
      // Crisp dark pill behind 88% badge so pouring orbs never obscure numbers
      fillStrokeRRect(g, 134, 1106, 254, 96, 14, "rgba(18, 8, 22, 0.90)", COL.crim, 2);
      g.fillStyle = COL.crimHi;
      g.font = `700 36px ${FONT_MONO}`;
      g.fillText("88%", 261, 1138);
      g.fillStyle = COL.white;
      g.font = `700 18px ${FONT_MONO}`;
      g.fillText("GET < 1,000 PLAYS", 261, 1176);
    }

    // Lower Right: Deep Catalog (5+ YRS OLD) 56% of All Streams
    fillStrokeRRect(g, 486, 754, 402, 544, 18, "#0a1124", t >= tr.t_half_cross ? COL.gold : "#223259", 2.0);
    g.fillStyle = COL.gold;
    g.font = `700 22px ${FONT_MONO}`;
    g.fillText("OLD MUSIC (5+ YRS)", 687, 788);
    g.fillStyle = COL.soft;
    g.font = `700 16px ${FONT_MONO}`;
    g.fillText("SHARE OF ALL STREAMS", 687, 814);

    // Vault container left 8 cols (x=504..760, y=864..1262), leaving right margin (768..870) for 100%/50%/0% scale ticks!
    const vTop = 864, vH = 398, vRight = 762;
    fillStrokeRRect(g, 504, vTop, vRight - 504, vH, 16, "#070c1a", "#26375f", 1.8);

    // Right scale ticks (100%, 50% GATE, 0%) cleanly outside vault orbs
    g.fillStyle = COL.dim;
    g.font = `700 15px ${FONT_MONO}`;
    g.textAlign = "left";
    g.fillText("100%", 774, vTop + 10);
    g.fillText("0%", 774, vTop + vH - 8);

    // Landed & falling orbs filling cleanly to 56% (top edge = 1039.5, above 50% line @1063!)
    for (const vo of SIM.vaultOrbs) {
      if (t < vo.dropT) continue;
      const u = clamp((t - vo.dropT) / (vo.landT - vo.dropT));
      const yPos = lerp(vTop + 14, vo.ty, u * u);
      g.fillStyle = vo.col;
      g.beginPath();
      g.arc(vo.tx, yPos, vo.r, 0, Math.PI * 2);
      g.fill();
      g.fillStyle = "#080c18";
      g.beginPath();
      g.arc(vo.tx, yPos, 3, 0, Math.PI * 2);
      g.fill();
    }

    // 50% threshold dashed line + right-margin pill (zero orbs/dashes crossing pill)
    const line50Y = vTop + vH * (1 - 0.50);
    const crossed50 = t >= tr.t_half_cross;
    g.strokeStyle = crossed50 ? COL.gold : COL.cyan;
    g.lineWidth = 2.5;
    g.setLineDash([8, 6]);
    g.beginPath();
    g.moveTo(506, line50Y);
    g.lineTo(vRight + 8, line50Y);
    g.stroke();
    g.setLineDash([]);

    fillStrokeRRect(g, 770, line50Y - 34, 102, 54, 10, "#080e1f", crossed50 ? COL.gold : COL.cyan, 2);
    g.textAlign = "center";
    g.fillStyle = crossed50 ? COL.gold : COL.cyan;
    g.font = `700 19px ${FONT_MONO}`;
    g.fillText("50%", 821, line50Y - 14);
    g.font = `700 13px ${FONT_MONO}`;
    g.fillText("HALF", 821, line50Y + 7);

    // Hero 56% pill cleanly above orb top (y = 880..966, >70px clear of y=1039 orbs)
    const catU = clamp((t - tr.t_firehose) / Math.max(0.5, tr.t_56_lock - tr.t_firehose));
    const catPct = Math.round(lerp(0, 56, easeOutCubic(catU)));
    if (t >= tr.t_firehose) {
      fillStrokeRRect(g, 524, 880, 218, 86, 16, "#141022", crossed50 ? COL.gold : COL.crim, 2.5);
      g.fillStyle = COL.gold;
      g.font = `700 44px ${FONT_MONO}`;
      g.fillText(`${catPct}%`, 633, 916);
      g.fillStyle = COL.white;
      g.font = `700 15px ${FONT_MONO}`;
      g.fillText("OF ALL STREAMS", 633, 948);
    }

    g.restore();
    g.restore();
  }

  // Lower-third Subtitles directly below Arena (y = 1338..1428, x = 44..904)
  function drawSubtitlePill(g, t, sub) {
    const bx = SPINE.x, by = 1338, bw = SPINE.w, bh = 90;
    fillStrokeRRect(g, bx, by, bw, bh, 20, "#0b1228", "#2d406b", 2);
    if (!sub || !sub.text) return;

    const mintKW = new Set(["2026", "one", "only", "new", "spotify"]);
    const goldKW = new Set(["70", "listening", "age", "half", "third", "send", "friend", "streams"]);
    const crimKW = new Set(["old", "older", "oldest", "oldestsounding", "44", "1998", "2012", "eight", "four", "billie", "jean", "hundred", "thousand"]);

    const words = sub.words || [];
    const tokens = sub.text.split(" ").filter(Boolean);
    let fSize = 31;
    let widths = [];
    let spaceW = 10;
    while (fSize >= 21) {
      g.font = `700 ${fSize}px ${FONT_SANS}`;
      spaceW = g.measureText(" ").width;
      widths = tokens.map((tk) => g.measureText(tk).width);
      const totW = widths.reduce((a, b) => a + b, 0) + spaceW * Math.max(0, tokens.length - 1);
      if (totW <= bw - 48) break;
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
      if (mintKW.has(cw) || cw.includes("2026")) col = COL.mint;
      else if (goldKW.has(cw) || cw.includes("70")) col = COL.gold;
      else if (crimKW.has(cw) || cw.includes("1998") || cw.includes("2012") || cw.includes("44")) col = COL.crim;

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

  // Bottom Live Scoreboard -> Finale Share + Comment CTA (x = 44..904, y = 1446..1612)
  function drawScoreboardOrCta(g, t) {
    const tr = SIM.tr;
    const bx = SPINE.x, by = 1446, bw = SPINE.w, bh = 166;
    const uCta = t >= tr.t_cta - 0.15 ? easeOutCubic((t - (tr.t_cta - 0.15)) / 0.35) : 0;

    if (uCta < 0.99) {
      g.save();
      g.globalAlpha = 1 - uCta;
      fillStrokeRRect(g, bx, by, bw, bh, 18, "#0b1124", "#28385c", 2);

      if (t < tr.t_act2) {
        // Count launched songs by era
        let cNew = 0, cRec = 0, cOld = 0;
        for (const s of SIM.songs) {
          if (t >= s.tLand) {
            if (s.year === 2026) cNew++;
            else if (s.year >= 2024) cRec++;
            else cOld++;
          }
        }
        const cells = [
          { lbl: "FROM 2026", val: `${cNew} / 10`, col: COL.mint },
          { lbl: "2024 - 2025", val: `${cRec} / 10`, col: COL.gold },
          { lbl: "4 TO 44 YRS OLD", val: `${cOld} / 10`, col: COL.crim },
        ];
        for (let k = 0; k < 3; k++) {
          const cx = bx + 18 + k * 278;
          fillStrokeRRect(g, cx, by + 16, 268, 76, 12, "#070c1a", "#203054", 1.5);
          g.fillStyle = COL.soft;
          g.font = `700 15px ${FONT_MONO}`;
          g.textAlign = "center"; g.textBaseline = "middle";
          g.fillText(cells[k].lbl, cx + 134, by + 35);
          g.fillStyle = cells[k].col;
          g.font = `700 30px ${FONT_MONO}`;
          g.fillText(cells[k].val, cx + 134, by + 68);
        }

        // 10-rank slot tracker strip at bottom
        for (let i = 0; i < 10; i++) {
          const s = SIM.songs[i];
          const sx = bx + 20 + i * 82.4;
          const on = t >= s.tDrop;
          const col = on ? s.pal.main : "#15203b";
          fillStrokeRRect(g, sx, by + 108, 74, 42, 9, on ? "#0e1730" : "#080e1e", col, on ? 2.2 : 1.2);
          g.fillStyle = on ? col : COL.dim;
          g.font = `700 16px ${FONT_MONO}`;
          g.textAlign = "center";
          g.fillText(on ? String(s.year) : `#${s.rank}`, sx + 37, by + 130);
        }
      } else {
        // Act 2 summary KPI strip
        const kpis = [
          { lbl: "TOP 10 OLD SHARE", val: "0.8% -> 30.9%", col: COL.gold },
          { lbl: "DAILY NEW TRACKS", val: "106,000 / DAY", col: COL.mint },
          { lbl: "5+ YR STREAMS", val: "56% OF ALL", col: COL.crim },
        ];
        for (let k = 0; k < 3; k++) {
          const cx = bx + 18 + k * 278;
          fillStrokeRRect(g, cx, by + 24, 268, 118, 14, "#070c1a", kpis[k].col, 1.8);
          g.fillStyle = COL.soft;
          g.font = `700 16px ${FONT_MONO}`;
          g.textAlign = "center"; g.textBaseline = "middle";
          g.fillText(kpis[k].lbl, cx + 134, by + 56);
          g.fillStyle = kpis[k].col;
          g.font = `700 25px ${FONT_MONO}`;
          g.fillText(kpis[k].val, cx + 134, by + 102);
        }
      }
      g.restore();
    }

    if (uCta > 0.01) {
      g.save();
      g.globalAlpha = uCta;
      const cy = by + bh / 2 + Math.round(16 * (1 - uCta));
      const pulse = 0.5 + 0.5 * Math.sin(t * 6.0);
      fillStrokeRRect(g, bx, cy - 72, bw, 144, 26, "#0d1630", COL.mint, 3);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      g.font = `700 32px ${FONT_SANS}`;
      g.fillText("WHAT LISTENING AGE DID YOU GET?", bx + bw / 2, cy - 24);

      const ctaTxt = "COMMENT IT  ·  SEND TO AN OLD SOUL";
      g.font = `700 26px ${FONT_SANS}`;
      const sw = g.measureText(ctaTxt).width;
      const ix = bx + bw / 2 - sw / 2 - 28, iy = cy + 28;
      const ctaCol = pulse > 0.5 ? COL.gold : COL.mint;
      // Vector paper-plane icon (zero Unicode/emoji)
      g.fillStyle = ctaCol;
      g.beginPath();
      g.moveTo(ix - 15, iy - 9);
      g.lineTo(ix + 15, iy);
      g.lineTo(ix - 15, iy + 9);
      g.lineTo(ix - 8, iy);
      g.closePath();
      g.fill();
      g.fillText(ctaTxt, bx + bw / 2 + 12, cy + 29);
      g.restore();
    }
  }

  function drawHeaderAndHud(g, t) {
    const tr = SIM.tr;

    // Top 3-color brand accent bar
    g.fillStyle = COL.mint; g.fillRect(0, 0, W / 3, 8);
    g.fillStyle = COL.gold; g.fillRect(W / 3, 0, W / 3, 8);
    g.fillStyle = COL.crim; g.fillRect(2 * W / 3, 0, W / 3, 8);

    // Header
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.gold;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("MOVINGDATA  ·  SPOTIFY WRAPPED 2026 + LUMINATE", 540, 34);

    g.fillStyle = COL.white;
    g.font = `700 44px ${FONT_SANS}`;
    g.fillText("WHY YOUR LISTENING AGE IS 70", 540, 74);

    g.fillStyle = COL.soft;
    g.font = `700 20px ${FONT_MONO}`;
    g.fillText("SPOTIFY'S GLOBAL TOP 10 OF 2026 · BY RELEASE YEAR", 540, 112);

    // Top Telemetry Strip (y = 138..224, above right-rail)
    fillStrokeRRect(g, 44, 138, 292, 86, 16, "#0b1228", "#2a3b64", 2);
    fillStrokeRRect(g, 352, 138, 684, 86, 16, "#0b1228", "#2a3b64", 2);

    let leftLbl = "WRAPPED AGE";
    let leftVal = "70";
    let leftCol = COL.gold;
    let rTitle = "REAL AGE: 25  VS.  WRAPPED: 70";
    let rSub = "WHY DOES EVERYONE'S PLAYLIST SOUND DECADES OLDER?";
    let rCol = COL.gold;

    if (t < tr.t_act1) {
      const ageU = clamp(t / Math.max(0.4, tr.t_70));
      leftVal = `${Math.round(lerp(25, 70, easeOutCubic(ageU)))}`;
      leftCol = t >= tr.t_70 ? COL.crim : COL.gold;
      rCol = leftCol;
      rTitle = t >= tr.t_70 ? "WRAPPED LISTENING AGE: 70 YRS" : "SCANNING SPOTIFY WRAPPED 2026...";
    } else if (t < tr.t_act2) {
      const count26 = t >= tr.t_s5 ? 1 : 0;
      leftLbl = "FROM 2026";
      leftVal = `${count26} / 10`;
      leftCol = count26 ? COL.mint : COL.crim;

      if (t >= tr.t_s9) {
        rCol = COL.crim;
        rTitle = "#9 BILLIE JEAN  ·  1982 (44 YRS OLD)";
        rSub = "THRILLER (#6 ALBUM OF 2026) OUTSTREAMED NEW RELEASES";
      } else if (t >= tr.t_s10) {
        rCol = COL.crim;
        rTitle = "#10 IRIS  ·  GOO GOO DOLLS (1998 · 28 YRS)";
        rSub = "1990s ALTERNATIVE ROCK CRACKED 2026'S TOP 10";
      } else if (t >= tr.t_s5) {
        rCol = COL.mint;
        rTitle = "#5 SWIM  ·  BTS (2026)  ·  ONLY 2026 HIT";
        rSub = "#6-#8 WERE ALL 2025 RELEASES (DEAN · SWIFT · BAD BUNNY)";
      } else if (t >= tr.t_s4) {
        rCol = COL.crim;
        rTitle = "#4 BEAUTY AND A BEAT  ·  2012 (14 YRS)";
        rSub = "#2 BABYDOLL (2018 · 8 YRS)  ·  #3 BACK TO FRIENDS (DEC 2024)";
      } else if (t >= tr.t_s2) {
        rCol = COL.crim;
        rTitle = "#2 BABYDOLL  ·  DOMINIC FIKE (2018 · 8 YRS)";
        rSub = "ONLY ONE TOP-5 SONG RELEASED IN 2026";
      } else {
        rCol = COL.crim;
        rTitle = "#1 END OF BEGINNING  ·  DJO (2022 · 4 YRS)";
        rSub = "2026'S #1 GLOBAL SONG CAME OUT FOUR YEARS AGO";
      }
    } else if (t < tr.t_firehose) {
      leftLbl = "OLD TOP 10";
      leftCol = COL.gold;
      const pct = t >= tr.t_top10_rise ? lerp(0.8, 30.9, easeOutCubic((t - tr.t_top10_rise) / Math.max(0.4, tr.t_third_shatter - tr.t_top10_rise))) : 0.8;
      leftVal = `${pct.toFixed(1)}%`;
      rCol = COL.gold;
      rTitle = "OLD SONGS IN GLOBAL TOP 10: 0.8% -> 30.9%";
      rSub = "NEARLY 1 IN 3 TOP-10 STREAMS CAME FROM >3 YR OLD TRACKS";
    } else {
      leftLbl = "5+ YR OLD";
      leftCol = t >= tr.t_half_cross ? COL.gold : COL.mint;
      const u56 = clamp((t - tr.t_firehose) / Math.max(0.5, tr.t_56_lock - tr.t_firehose));
      leftVal = `${Math.round(lerp(0, 56, easeOutCubic(u56)))}%`;
      rCol = COL.mint;
      rTitle = "106,000 NEW SONGS / DAY  ·  88% < 1,000 PLAYS";
      rSub = "56% OF ALL AUDIO STREAMS GO TO MUSIC 5+ YEARS OLD";
    }

    g.fillStyle = COL.soft;
    g.font = `700 15px ${FONT_MONO}`;
    g.fillText(leftLbl, 190, 160);
    g.fillStyle = leftCol;
    g.font = `700 38px ${FONT_MONO}`;
    g.fillText(leftVal, 190, 198);

    g.textAlign = "left";
    g.fillStyle = rCol;
    g.font = `700 ${fitTextSize(g, rTitle, FONT_SANS, 646, 25, 17)}px ${FONT_SANS}`;
    g.fillText(rTitle, 376, 167);
    g.fillStyle = COL.soft;
    g.font = `700 ${fitTextSize(g, rSub, FONT_MONO, 646, 16, 13)}px ${FONT_MONO}`;
    g.fillText(rSub, 376, 200);
  }

  function activeSubtitle(t) {
    const subs = SIM.cfg.subtitles;
    for (let i = 0; i < subs.length; i++) {
      if (t >= subs[i].t0 && t < subs[i].t1) return subs[i];
    }
    return subs[subs.length - 1];
  }

  function renderAtTime(t, g, isLoopCapture = false) {
    const tr = SIM.tr;

    // Deep obsidian vertical gradient
    const bg = g.createLinearGradient(0, 0, 0, H);
    bg.addColorStop(0, COL.bgTop);
    bg.addColorStop(1, COL.bgBot);
    g.fillStyle = bg;
    g.fillRect(0, 0, W, H);

    // Subtle rising ambient stardust across whole viewport (continuous motion)
    for (const st of SIM.stars) {
      const sy = ((st.y - t * st.sp) % H + H) % H;
      const b = 0.25 + 0.55 * (0.5 + 0.5 * Math.sin(t * 2.1 + st.ph));
      g.fillStyle = `rgba(170, 200, 255, ${(b * 0.45).toFixed(2)})`;
      g.beginPath();
      g.arc(st.x, sy, st.r, 0, Math.PI * 2);
      g.fill();
    }

    // Damped shake on Billie Jean 1982 smash & 38x Top-10 barrier break
    let shakeX = 0, shakeY = 0;
    for (const ts of [tr.t_s9 + 0.40, tr.t_third_shatter]) {
      const dt = t - ts;
      if (dt >= 0 && dt < 0.35) {
        const mag = 9.0 * Math.exp(-dt * 11.0);
        shakeX += Math.round(Math.sin(dt * 95) * mag);
        shakeY += Math.round(Math.cos(dt * 120) * mag * 0.7);
      }
    }

    g.save();
    g.translate(shakeX, shakeY);

    // Unified Physical Arena container
    fillStrokeRRect(g, ARENA.x, ARENA.y, ARENA.w, ARENA.h, 24, "#080e1e", "#24355a", 2.2);

    // Smooth Act cross-fades inside Arena
    const uA1 = smoothstep(tr.t_act1 - 0.15, tr.t_act1 + 0.25, t);
    const uA2 = smoothstep(tr.t_act2 - 0.15, tr.t_act2 + 0.30, t);

    drawAct0VinylDeck(g, t, 1 - uA1);
    drawAct1TimeRails(g, t, uA1 * (1 - uA2));
    drawAct2Takeover(g, t, uA2);
    renderShards(g, t, "top10");

    g.restore();

    // Fixed Header, HUD, Lower-Third Captions, Bottom Strip & Footer
    drawHeaderAndHud(g, t);
    drawSubtitlePill(g, t, activeSubtitle(t));
    drawScoreboardOrCta(g, t);

    g.fillStyle = COL.dim;
    g.font = `700 16px ${FONT_MONO}`;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillText("Source: Spotify Wrapped 2026 · MBW (2026) · Luminate (2025/26)", SPINE.cx, 1644);

    // 0.45s seamless loop crossfade back to Frame 0
    const loopFade = SIM.cfg.loopFade || 0.45;
    if (!isLoopCapture && frame0Canvas && t > SIM.cfg.totalDur - loopFade) {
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
    parser = argparse.ArgumentParser(description="Render Spotify Listening Age 70 Reel.")
    parser.add_argument("--qa", default="", help="'auto' for keyframe PNGs or comma timestamps")
    args = parser.parse_args()

    songs = load_top10_rows()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    print("[exp19] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    for bi in range(len(NARRATION_BEATS)):
        b0, b1 = beat_windows[bi]
        wc = sum(1 for w in NARRATION_BEATS[bi].split() if any(ch.isalnum() for ch in w))
        print(f"  Beat {bi} [{b0:.2f}s->{b1:.2f}s] ({wc / max(0.2, b1 - b0) * 60:.0f} wpm)")

    tr = build_triggers(beat_windows, beat_words, total_dur)
    total_frames = int(round(total_dur * FPS))
    print(f"[exp19] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    qa_targets = {
        0: "01_frame0.png",
        min(total_frames - 1, int(round((tr["t_70"] + 0.30) * FPS))): "02_age70.png",
        min(total_frames - 1, int(round((tr["t_s4"] + 0.55) * FPS))): "03_top4_drops.png",
        min(total_frames - 1, int(round((tr["t_s8"] + 0.35) * FPS))): "04_only_2026_bts.png",
        min(total_frames - 1, int(round((tr["t_s9"] + 0.55) * FPS))): "05_billie_jean_1982.png",
        min(total_frames - 1, int(round((tr["t_third_shatter"] + 0.35) * FPS))): "06_top10_surge.png",
        min(total_frames - 1, int(round((tr["t_half_cross"] + 0.50) * FPS))): "07_firehose_56pct.png",
        min(total_frames - 1, int(round((tr["t_send"] + 0.25) * FPS))): "08_finale_cta.png",
        max(0, total_frames - 2): "09_loop_fade.png",
    }

    sim_cfg = {
        "fps": FPS,
        "totalDur": total_dur,
        "loopFade": LOOP_FADE_S,
        "songs": songs,
        "subtitles": subtitles,
        "triggers": {k: v for k, v in tr.items() if k != "bw"},
    }

    print(f"[exp19] Launching headless Chromium ({CHROME_PATH or 'playwright'})...")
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

        print("[exp19] Mixing 48 kHz stereo audio...")
        master_audio = synthesize_mix(voice, tr)
        pad = (-master_audio.shape[1]) % 1024
        if pad:
            master_audio = np.pad(master_audio, ((0, 0), (0, pad)))
        master_audio = np.nan_to_num(master_audio).astype(np.float32)

        peak = float(np.max(np.abs(master_audio)))
        rms_db = 20.0 * math.log10(max(1e-8, float(np.sqrt(np.mean(master_audio ** 2)))))
        print(f"[exp19] Audio stats: peak={peak:.3f}, RMS={rms_db:.1f} dBFS, samples={master_audio.shape[1]}")

        print(f"[exp19] Encoding 1080x1920 H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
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
    print(f"[exp19] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
