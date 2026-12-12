#!/usr/bin/env python3
"""
EXPERIMENT #23 — "The Compounding Trap: How $36K Beats $108K by Age 65" [ep18, Instagram Track R&D]
1080x1920 @ 30fps | 48 kHz Stereo AAC | HTML5 Canvas 2D + Playwright + PyAV

Verified Primary Data (experiments/data/compounding_trap_sp500.csv):
  NYU Stern / Damodaran (1928-2025) S&P 500 ~10% nominal (~7% real).
  $300/month ($3,600/yr) compounded monthly to Age 65:
    - START 55 (55-65, 10 yrs):    $36,000 in  ->   $61,453 (1.7x; 8% = $54,884)
    - START 45 (45-65, 20 yrs):    $72,000 in  ->  $227,811 (3.2x; 8% = $176,706)
    - 25-35 ONLY (10 yrs + STOP):  $36,000 in  -> $1,219,077 (33.9x; 8% = $600,195)
    - START 35 (35-65, 30 yrs):   $108,000 in  ->  $678,146 (6.3x; 8% = $447,108)
    - START 25 (25-65, 40 yrs):   $144,000 in  -> $1,897,224 (13.2x; 8% = $1,047,302)
  Notice: 64% of $1,897,224 ($1.22M / $1.90M) came from investing Age 25-35 alone!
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
DATA_CSV = ROOT / "experiments" / "data" / "compounding_trap_sp500.csv"
OUT_DIR = ROOT / "output"
QA_DIR = OUT_DIR / "qa_compounding_trap"
TTS_CACHE = OUT_DIR / "cache_compounding_trap_tts"
OUT_VIDEO = OUT_DIR / "exp_compounding_trap_v1.mp4"
LOOP_FADE_S = 0.0  # Hard seamless loop into Frame 0

NARRATION_BEATS = [
    "Can investing three times less money make you nearly twice as rich?",
    "Put three hundred bucks a month into the S and P five hundred. Start at fifty-five, and you finish near sixty grand.",
    "Start at forty-five and put in twice as much. You still end up near two hundred grand.",
    "Wait until thirty-five and grind for thirty straight years. Over a hundred grand in, under seven hundred grand out.",
    "Now watch age twenty-five. They invest for ten years, then stop forever. Three times less cash, yet it smashes past one point two million.",
    "And if they never stopped? Nearly two million, meaning two-thirds of the fortune came from their twenties alone.",
    "What age did you start investing? Drop the number, or zero, and send this to someone in their twenties.",
]
BEAT_GAPS = [0.22, 0.22, 0.22, 0.22, 0.24, 0.24]
LEAD_IN_S = 0.08
TAIL_PAD_S = 0.50

NUM_ALIASES: dict[str, tuple[str, ...]] = {
    "three": ("three", "3"),
    "twice": ("twice", "2"),
    "hundred": ("hundred", "100"),
    "five": ("five", "5"),
    "fifty-five": ("fifty", "five", "55"),
    "sixty": ("sixty", "60"),
    "forty-five": ("forty", "five", "45"),
    "two": ("two", "2"),
    "thirty-five": ("thirty", "five", "35"),
    "thirty": ("thirty", "30"),
    "seven": ("seven", "7"),
    "twenty-five": ("twenty", "five", "25"),
    "ten": ("ten", "10"),
    "one": ("one", "1"),
    "two-thirds": ("two", "thirds"),
    "zero": ("zero", "0"),
}


# ---------------------------------------------------------------------------
# Data Loading & Strict CSV Verification
# ---------------------------------------------------------------------------
def load_compounding_dataset() -> dict:
    vaults: list[dict] = []
    meta: dict[str, int] = {}

    with DATA_CSV.open("r", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rtype = row["record_type"].strip()
            key = row["key"].strip()
            if rtype == "vault":
                vaults.append({
                    "key": key,
                    "label": row["label"].strip(),
                    "start_age": int(row["start_age"]),
                    "stop_age": int(row["stop_age"]),
                    "contrib_years": int(row["contrib_years"]),
                    "cash_in_usd": int(row["cash_in_usd"]),
                    "fv_10pct_usd": int(row["fv_10pct_usd"]),
                    "fv_8pct_usd": int(row["fv_8pct_usd"]),
                    "mult_10pct": float(row["mult_10pct"]),
                    "note": row["note"].strip(),
                })
            elif rtype == "meta":
                meta[key] = int(row["cash_in_usd"])

    assert len(vaults) == 5
    by_key = {v["key"]: v for v in vaults}
    assert by_key["age_55_65"]["cash_in_usd"] == 36000 and by_key["age_55_65"]["fv_10pct_usd"] == 61453
    assert by_key["age_45_65"]["cash_in_usd"] == 72000 and by_key["age_45_65"]["fv_10pct_usd"] == 227811
    assert by_key["age_25_35_only"]["cash_in_usd"] == 36000 and by_key["age_25_35_only"]["fv_10pct_usd"] == 1219077
    assert by_key["age_35_65"]["cash_in_usd"] == 108000 and by_key["age_35_65"]["fv_10pct_usd"] == 678146
    assert by_key["age_25_65"]["cash_in_usd"] == 144000 and by_key["age_25_65"]["fv_10pct_usd"] == 1897224
    assert by_key["age_25_35_only"]["fv_8pct_usd"] == 600195
    assert by_key["age_35_65"]["fv_8pct_usd"] == 447108
    assert meta["monthly_deposit"] == 300
    assert meta["sp500_nominal_pct"] == 10 and meta["sp500_real_pct"] == 7
    assert meta["first_decade_share_pct"] == 64

    return {"vaults": vaults, "meta": meta}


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


def decode_audio_48k_stereo(path: Path, evs: list[dict], max_pause_s: float = 0.24) -> tuple[np.ndarray, list[dict]]:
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
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|comp_trap_v1|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"ctbeat_{idx}_{h}.mp3"
        json_path = TTS_CACHE / f"ctbeat_{idx}_{h}.json"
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

    for ((t0, t1), clip, txt, evs) in zip(beat_windows, clips, NARRATION_BEATS, raw_words_per_beat):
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
    t_hook_rich = word_time(b0, ("twice", "rich"), bw[0][0] + 1.8)

    # Beat 1: START 55 ($36K -> $61,453)
    t_v55_start = word_time(b1, ("fifty", "start", "finish"), bw[1][0] + 2.2, min_t=bw[1][0] + 1.4)
    t_v55_lock = min(bw[1][1] + 0.05, bw[2][0] - 0.05)

    # Beat 2: START 45 ($72K -> $227,811)
    t_v45_start = bw[2][0] - 0.12
    t_v45_lock = min(bw[2][1] + 0.05, bw[3][0] - 0.05)

    # Beat 3: START 35 ($108K -> $678,146) + 3x MORE CASH barrier glass
    t_v35_start = bw[3][0] - 0.12
    t_v35_barrier = word_time(b3, ("seven", "hundred", "under"), bw[3][1] - 1.2, min_t=bw[3][0] + 2.5)
    t_v35_lock = min(bw[3][1] + 0.06, bw[4][0] - 0.04)

    # Beat 4: 25-35 ONLY ($36K -> $1,219,077): shatter $678K barrier on "smashes"
    t_25only_focus = bw[4][0] - 0.08
    t_25_shatter = word_time(b4, ("smashes", "past", "million"), bw[4][1] - 2.1, min_t=bw[4][0] + 3.0)
    t_25_lock = min(bw[4][1] + 0.06, bw[5][0] - 0.04)

    # Beat 5: START 25 ($144K -> $1,897,224) + 64% twenties bracket
    t_v25_start = bw[5][0] - 0.10
    t_twenties_share = word_time(b5, ("two", "thirds", "fortune", "twenties"), bw[5][0] + 2.5, min_t=bw[5][0] + 1.4)
    t_v25_lock = min(bw[5][1] + 0.08, bw[6][0] - 0.05)

    # Beat 6: Personal 1-number CTA
    t_cta = bw[6][0] + 0.10
    t_drop_cta = word_time(b6, ("send", "twenties", "someone"), bw[6][1] - 1.5, min_t=t_cta + 2.2)

    tr = {
        "t_hook_rich": t_hook_rich,
        "t_v55_start": t_v55_start,
        "t_v55_lock": t_v55_lock,
        "t_v45_start": t_v45_start,
        "t_v45_lock": t_v45_lock,
        "t_v35_start": t_v35_start,
        "t_v35_barrier": t_v35_barrier,
        "t_v35_lock": t_v35_lock,
        "t_25only_focus": t_25only_focus,
        "t_25_shatter": t_25_shatter,
        "t_25_lock": t_25_lock,
        "t_v25_start": t_v25_start,
        "t_twenties_share": t_twenties_share,
        "t_v25_lock": t_v25_lock,
        "t_cta": t_cta,
        "t_drop_cta": t_drop_cta,
        "bw": bw,
        "total_dur": total_dur,
    }
    print("[exp23] Beat windows & WordBoundary events:")
    for idx, ((b0s, b1s), ws) in enumerate(zip(bw, beat_words)):
        wc = sum(1 for w in NARRATION_BEATS[idx].split() if any(ch.isalnum() for ch in w))
        wpm = wc / max(0.2, b1s - b0s) * 60.0
        sample_w = ", ".join(f"{w['text']}@{w['t0']:.2f}" for w in ws[:12])
        print(f"  Beat {idx} [{b0s:.2f}s -> {b1s:.2f}s] ({b1s-b0s:.2f}s, {wpm:.0f} wpm): {sample_w}")
    print("[exp23] Key triggers:")
    for k, v in tr.items():
        if k != "bw":
            print(f"  {k:18s} = {v:.2f}s")
    print(f"[exp23] Final hold after t_drop_cta = {total_dur - t_drop_cta:.2f}s (must be <= 3.50s)")
    return tr


# ---------------------------------------------------------------------------
# Discrete Cash vs 24K Compounding Bullion Slab Schedule (>2.8/sec micro-events)
# ---------------------------------------------------------------------------
def build_slab_schedule(tr: dict, vaults: list[dict]) -> list[dict]:
    """
    Physical USD Vault Slabs (exact cumulative CSV values):
      Crimson 'YOUR CASH' bricks = $18,000 (5 yrs of $300/mo deposits)
      24K Gold 'COMPOUNDING' ingots = $36,000 ($25,453 .. partial top)
    Order of vaults across Arena:
      0: START 55   ($36K cash + $25,453 comp = $61,453 -> 3 slabs)
      1: START 45   ($72K cash + $155,811 comp = $227,811 -> 9 slabs)
      2: 25-35 ONLY ($36K cash settled early at Frame 0! Then + $1,183,077 comp after Beat 4 shatter -> 35 slabs)
      3: START 35   ($108K cash + $570,146 comp = $678,146 -> 22 slabs)
      4: START 25   ($144K cash + $1,753,224 comp = $1,897,224 -> 57 slabs)
    Total = 126 physical slabs across ~38-41s (> 3.0 micro-events/sec).
    """
    slabs: list[dict] = []

    def make_vault_bricks(v: dict) -> list[tuple[bool, float]]:
        cash = v["cash_in_usd"]
        fv = v["fv_10pct_usd"]
        comp = fv - cash
        out: list[tuple[bool, float]] = []
        # Split cash into $18K crimson bricks
        c_left = cash
        while c_left > 0:
            step = min(18000, c_left)
            out.append((True, float(step)))
            c_left -= step
        # Split compounding wealth into $36K gold ingots
        g_left = comp
        while g_left > 0:
            step = min(36000, g_left)
            out.append((False, float(step)))
            g_left -= step
        return out

    # Vault 0: START 55 — 2 settled bricks on Frame 0 + 1 mid-air landing early Beat 1
    bricks_0 = make_vault_bricks(vaults[0])
    cum = 0.0
    for idx, (is_cash, uval) in enumerate(bricks_0):
        cb = cum
        cum += uval
        land_t = [-0.20, 0.14, tr["t_v55_start"] + 0.35][idx]
        slabs.append({
            "col": 0, "idx": idx, "is_cash": is_cash, "unit_usd": uval,
            "cum_before": cb, "cum_after": cum, "drop_t": land_t - 0.30, "land_t": land_t,
        })

    # Vault 1: START 45 — 1 settled cash brick on Frame 0 + 1 mid-air on Beat 1, rest during Beat 2
    bricks_1 = make_vault_bricks(vaults[1])
    cum = 0.0
    t1_s = tr["t_v45_start"]
    t1_e = tr["t_v45_lock"] - 0.18
    for idx, (is_cash, uval) in enumerate(bricks_1):
        cb = cum
        cum += uval
        if idx == 0:
            land_t = -0.15
        elif idx == 1:
            land_t = 0.22
        else:
            frac = (idx - 1) / max(1, len(bricks_1) - 2)
            land_t = t1_s + frac * max(0.4, t1_e - t1_s)
        slabs.append({
            "col": 1, "idx": idx, "is_cash": is_cash, "unit_usd": uval,
            "cum_before": cb, "cum_after": cum, "drop_t": land_t - 0.30, "land_t": land_t,
        })

    # Vault 2: 25-35 ONLY — 2 crimson cash bricks ($36K total) anchored at bottom from Frame 0!
    # Then 33 gold compounding ingots erupt cleanly from t_25_shatter -> t_25_lock
    bricks_2 = make_vault_bricks(vaults[2])
    cum = 0.0
    t2_s = tr["t_25_shatter"] + 0.08
    t2_e = tr["t_25_lock"] - 0.16
    gold_2_idx = 0
    gold_2_tot = sum(1 for c, _ in bricks_2 if not c)
    for idx, (is_cash, uval) in enumerate(bricks_2):
        cb = cum
        cum += uval
        if is_cash:
            land_t = -0.25 if idx == 0 else -0.10
            drop_d = 0.30
        else:
            gold_2_idx += 1
            frac = gold_2_idx / max(1, gold_2_tot)
            land_t = t2_s + frac * max(0.5, t2_e - t2_s)
            drop_d = 0.22
        slabs.append({
            "col": 2, "idx": idx, "is_cash": is_cash, "unit_usd": uval,
            "cum_before": cb, "cum_after": cum, "drop_t": land_t - drop_d, "land_t": land_t,
        })

    # Vault 3: START 35 — 1 settled cash brick on Frame 0, rest drop across Beat 3
    bricks_3 = make_vault_bricks(vaults[3])
    cum = 0.0
    t3_s = tr["t_v35_start"]
    t3_e = tr["t_v35_lock"] - 0.15
    for idx, (is_cash, uval) in enumerate(bricks_3):
        cb = cum
        cum += uval
        if idx == 0:
            land_t = -0.18
        elif idx == 1:
            land_t = 0.26
        else:
            frac = (idx - 1) / max(1, len(bricks_3) - 2)
            land_t = t3_s + frac * max(0.5, t3_e - t3_s)
        slabs.append({
            "col": 3, "idx": idx, "is_cash": is_cash, "unit_usd": uval,
            "cum_before": cb, "cum_after": cum, "drop_t": land_t - 0.26, "land_t": land_t,
        })

    # Vault 4: START 25 — 1 crimson cash brick at Beat 0 start, rest climb to $1.90M across Beat 5
    bricks_4 = make_vault_bricks(vaults[4])
    cum = 0.0
    t4_s = tr["t_v25_start"]
    t4_e = tr["t_v25_lock"] - 0.16
    for idx, (is_cash, uval) in enumerate(bricks_4):
        cb = cum
        cum += uval
        if idx == 0:
            land_t = 0.16
        else:
            frac = idx / max(1, len(bricks_4) - 1)
            land_t = t4_s + frac * max(0.6, t4_e - t4_s)
        slabs.append({
            "col": 4, "idx": idx, "is_cash": is_cash, "unit_usd": uval,
            "cum_before": cb, "cum_after": cum, "drop_t": land_t - 0.21, "land_t": land_t,
        })

    return slabs


# ---------------------------------------------------------------------------
# 48 kHz Stereo Audio Mix (Warm Compounding Groove + Wide Ducking + Bullion SFX)
# ---------------------------------------------------------------------------
def synthesize_mix(voice: np.ndarray, tr: dict, slabs: list[dict]) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Uplifting financial progression (C -> G -> Am -> F at 114 BPM)
    bar = (t % 8.0)
    root_f = np.select([bar < 2.0, bar < 4.0, bar < 6.0], [65.41, 49.00, 55.00], default=43.65)
    mid_f = np.select([bar < 2.0, bar < 4.0, bar < 6.0], [196.00, 196.00, 220.00], default=174.61)
    hi_f = np.select([bar < 2.0, bar < 4.0, bar < 6.0], [261.63, 246.94, 261.63], default=261.63)

    ph_bass = 2.0 * math.pi * np.cumsum(root_f) / SAMPLE_RATE
    bass = 0.26 * np.sin(ph_bass) + 0.07 * np.sin(2.0 * ph_bass)
    pulse = 0.60 + 0.40 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (114.0 / 60.0) * t))

    ph_mid = 2.0 * math.pi * np.cumsum(mid_f) / SAMPLE_RATE
    ph_hi = 2.0 * math.pi * np.cumsum(hi_f) / SAMPLE_RATE
    pad_l = 0.080 * np.sin(ph_mid + 0.14 * np.sin(2.0 * math.pi * 0.30 * t)) + 0.048 * np.sin(ph_hi)
    pad_r = 0.080 * np.sin(ph_hi - 0.14 * np.sin(2.0 * math.pi * 0.30 * t)) + 0.048 * np.sin(ph_mid)

    lift = np.where(t >= tr["t_25_shatter"], 1.12, 0.96).astype(np.float32)
    music = np.vstack([
        (bass * pulse * lift + pad_l).astype(np.float32),
        (bass * pulse * lift + pad_r).astype(np.float32),
    ])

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

    def chime(ts: float, f: float, amp: float, pan: float = 0.5, dur: float = 0.085, decay: float = 34.0):
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2.0 * math.pi * f * lt) + 0.25 * amp * np.sin(3.0 * math.pi * f * lt)) * np.exp(-lt * decay)
        put(int(ts * SAMPLE_RATE), w.astype(np.float32), pan)

    def shatter(ts: float, seed: int = 122, amp: float = 1.0, pan: float = 0.50):
        dur = 0.36
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        f_sw = 114.0 * ((34.0 / 114.0) ** (lt / dur))
        sub = 0.24 * amp * np.sin(2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE) * np.exp(-lt * 10.0)
        nz = np.random.RandomState(seed).normal(0.0, 1.0, ln).astype(np.float32)
        hp = np.diff(nz, prepend=nz[0])
        glass = (
            0.090 * hp
            + 0.056 * np.sin(2.0 * math.pi * 2420.0 * lt)
            + 0.048 * np.sin(2.0 * math.pi * 3320.0 * lt)
            + 0.036 * np.sin(2.0 * math.pi * 4280.0 * lt)
        ) * amp * np.exp(-lt * 13.0)
        put(int(ts * SAMPLE_RATE), (sub + glass).astype(np.float32), pan)

    col_pans = [0.20, 0.35, 0.50, 0.65, 0.80]
    scale = [261.63, 293.66, 329.63, 392.00, 440.00, 523.25, 587.33, 659.25]
    for sl in slabs:
        lt = sl["land_t"]
        if lt <= 0.02 or lt >= tr["total_dur"] - 0.15:
            continue
        c = sl["col"]
        is_cash = sl["is_cash"]
        base_f = 196.0 if is_cash else scale[(sl["idx"] + c) % len(scale)] * (1.25 if c in (2, 4) else 1.0)
        amp = 0.015 if is_cash else (0.024 if c == 2 else 0.016)
        chime(lt, base_f, amp=amp, pan=col_pans[c], dur=0.075, decay=38.0)

    # Glass barrier shatter on 25-35 ONLY smashing $678K!
    shatter(tr["t_25_shatter"], seed=678, amp=1.08, pan=0.50)
    chime(tr["t_25_lock"] - 0.22, 659.25, 0.052, 0.50, dur=0.28, decay=9.0)
    chime(tr["t_v25_lock"] - 0.22, 783.99, 0.056, 0.80, dur=0.30, decay=8.5)
    chime(tr["t_v25_lock"] - 0.17, 1046.50, 0.052, 0.80, dur=0.32, decay=8.0)
    chime(tr["t_drop_cta"], 880.00, 0.048, 0.50, dur=0.28, decay=9.5)

    fo = min(int(0.40 * SAMPLE_RATE), n)
    music[:, -fo:] *= np.linspace(1.0, 0.30, fo, dtype=np.float32)

    mixed = np.nan_to_num(np.tanh((voice * 1.32 + music + sfx) * 1.56)).astype(np.float32)
    return mixed


# ---------------------------------------------------------------------------
# HTML5 Canvas 2D — 5-Shaft Gold Vault Compounding Arena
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
    gold: "#ffd63e",
    goldHi: "#fff3b0",
    goldLo: "#8a5a04",
    amber: "#ff9b3d",
    amberLo: "#8e390e",
    crim: "#ff3b5c",
    crimHi: "#ff99ab",
    crimLo: "#7a0e24",
    cyan: "#38eff0",
  };

  // Strict safe spine: x = 46..906 (<920), y <= 1620 (<1710)
  const SPINE = { x: 46, w: 860, r: 906, cx: 476 };
  const ARENA = { x: 46, y: 312, w: 860, h: 1134, r: 906, b: 1446 };
  const FLOOR_Y = 1358;
  const CEIL_Y = 396;
  const PX_PER_USD = 0.00044; // 440 px per $1,000,000 -> $1.90M leaves crisp 127px top headroom below CEIL_Y

  const SHAFTS_META = [
    { key: "age_55_65",     label: "START 55",   sub: "$36K CASH IN",  fv: 61453,   cash: 36000,  mult: "1.7x",  x: 46,  w: 156, cx: 124 },
    { key: "age_45_65",     label: "START 45",   sub: "$72K CASH IN",  fv: 227811,  cash: 72000,  mult: "3.2x",  x: 222, w: 156, cx: 300 },
    { key: "age_25_35_only",label: "25-35 ONLY", sub: "$36K CASH IN",  fv: 1219077, cash: 36000,  mult: "33.9x", x: 398, w: 156, cx: 476 },
    { key: "age_35_65",     label: "START 35",   sub: "$108K CASH IN", fv: 678146,  cash: 108000, mult: "6.3x",  x: 574, w: 156, cx: 652 },
    { key: "age_25_65",     label: "START 25",   sub: "$144K CASH IN", fv: 1897224, cash: 144000, mult: "13.2x", x: 750, w: 156, cx: 828 },
  ];

  function yForUsd(u) {
    return FLOOR_Y - u * PX_PER_USD;
  }

  function fmtShortUsd(u) {
    if (u >= 999500) return `$${(u / 1e6).toFixed(2)}M`;
    if (u >= 1000) return `$${Math.round(u / 1000)}K`;
    return `$${Math.round(u)}`;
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

  let SIM = null;
  let frame0Canvas = null;

  function buildSimData(cfg) {
    const rng = mulberry32(20261218);
    const stars = [];
    for (let i = 0; i < 80; i++) {
      stars.push({ x: rng() * W, y: rng() * H, r: 0.9 + rng() * 1.8, ph: rng() * 6.28, sp: 9 + rng() * 14 });
    }

    const tr = cfg.triggers;
    const r2 = mulberry32(6780);
    const shards = [];
    const yBarrier = yForUsd(678146);
    for (let i = 0; i < 48; i++) {
      const cx = lerp(404, 548, r2());
      const cy = lerp(yBarrier - 30, yBarrier + 30, r2());
      const ang = (i / 48) * Math.PI * 2 + (r2() - 0.5) * 0.45;
      const spd = 175 + r2() * 350;
      shards.push({
        tStart: tr.t_25_shatter,
        cx, cy,
        vx: Math.cos(ang) * spd,
        vy: Math.sin(ang) * spd - 125,
        rot0: r2() * 6.28,
        vrot: (r2() - 0.5) * 16,
        sz: 5.5 + r2() * 7.5,
        col: [COL.gold, COL.cyan, COL.mint, COL.white][i % 4],
      });
    }

    SIM = {
      cfg,
      tr,
      slabs: cfg.slabs,
      subtitles: cfg.subtitles,
      stars,
      shards,
    };
  }

  function slabPalette(isCash, colIdx) {
    if (isCash) {
      return { top: COL.crimHi, face: COL.crim, edge: COL.crimLo, glow: "rgba(255,59,92,0.45)" };
    }
    if (colIdx === 2 || colIdx === 4) {
      return { top: COL.goldHi, face: COL.gold, edge: COL.goldLo, glow: "rgba(255,214,62,0.52)" };
    }
    return { top: "#ffd498", face: COL.amber, edge: COL.amberLo, glow: "rgba(255,155,61,0.40)" };
  }

  function drawTopHeader(g, t) {
    const tr = SIM.tr;
    g.fillStyle = COL.crim; g.fillRect(0, 0, W / 3, 8);
    g.fillStyle = COL.gold; g.fillRect(W / 3, 0, W / 3, 8);
    g.fillStyle = COL.mint; g.fillRect((2 * W) / 3, 0, W / 3, 8);

    const cx = SPINE.cx;
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = COL.soft;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("MOVINGDATA  ·  $300/MO TO AGE 65", cx, 44);

    fillStrokeRRect(g, cx - 255, 72, 510, 38, 19, "#0c142a", "#3b4e7a", 1.8);
    g.fillStyle = COL.cyan;
    g.font = `700 18px ${FONT_MONO}`;
    g.fillText("S&P 500 ~10% HIST.  ·  $300/MO TO 65", cx, 91);

    // Giant 2-Tier Contrast: $36K beats $108K
    const yStat = 166;
    const s1 = "$36K", s2 = " beats ", s3 = "$108K";
    g.font = `700 84px ${FONT_SANS}`;
    const w1 = g.measureText(s1).width;
    g.font = `700 46px ${FONT_SANS}`;
    const w2 = g.measureText(s2).width;
    g.font = `700 84px ${FONT_SANS}`;
    const w3 = g.measureText(s3).width;
    let xCur = cx - (w1 + w2 + w3) / 2;

    g.textAlign = "left";
    g.fillStyle = COL.gold;
    g.font = `700 84px ${FONT_SANS}`;
    g.fillText(s1, xCur, yStat);
    xCur += w1;

    g.fillStyle = "#94a3b8";
    g.font = `700 46px ${FONT_SANS}`;
    g.fillText(s2, xCur, yStat + 6);
    xCur += w2;

    g.fillStyle = COL.crim;
    g.font = `700 84px ${FONT_SANS}`;
    g.fillText(s3, xCur, yStat);

    let subTxt = "3x LESS CASH  ·  NEARLY 2x WEALTH";
    let subCol = COL.goldHi;
    let subBg = "#1e1706";
    let subBorder = COL.gold;

    if (t >= tr.t_cta) {
      subTxt = "WHAT AGE DID YOU START INVESTING?";
      subCol = COL.mintHi; subBg = "#0a2219"; subBorder = COL.mint;
    } else if (t >= tr.t_twenties_share) {
      subTxt = "64% OF $1.90M CAME FROM AGE 25-35 ALONE";
      subCol = COL.mintHi; subBg = "#0a261a"; subBorder = COL.mint;
    } else if (t >= tr.t_v25_start) {
      subTxt = "40 YRS NEVER STOPPING -> $1.90 MILLION";
      subCol = COL.goldHi; subBg = "#1e1706"; subBorder = COL.gold;
    } else if (t >= tr.t_25_shatter) {
      subTxt = "25-35 ONLY: $36K IN -> $1.22M OUT (33.9x!)";
      subCol = COL.goldHi; subBg = "#241b07"; subBorder = COL.gold;
    } else if (t >= tr.t_25only_focus) {
      subTxt = "10 YRS INVESTING -> THEN STOP FOREVER...";
      subCol = COL.cyan; subBg = "#0a1c2d"; subBorder = COL.cyan;
    } else if (t >= tr.t_v35_start) {
      subTxt = "START AT 35: $108K CASH IN -> ONLY $678K";
      subCol = COL.amber; subBg = "#24140b"; subBorder = COL.amber;
    } else if (t >= tr.t_v45_start) {
      subTxt = "START AT 45: $72K CASH IN -> $228K OUT";
      subCol = COL.amber; subBg = "#24140b"; subBorder = COL.amber;
    }

    g.textAlign = "center";
    fillStrokeRRect(g, SPINE.x, 232, SPINE.w, 56, 16, subBg, subBorder, 2.0);
    g.fillStyle = subCol;
    g.font = `700 ${fitTextSize(g, subTxt, FONT_MONO, SPINE.w - 36, 26, 16)}px ${FONT_MONO}`;
    g.fillText(subTxt, cx, 260);
  }

  function drawVaultBar(g, t) {
    const tr = SIM.tr;
    fillStrokeRRect(g, ARENA.x + 14, ARENA.y + 12, ARENA.w - 28, 56, 14, "#0b1328", "#22345e", 1.5);

    // Legend swatches: Crimson = YOUR CASH, Gold = COMPOUNDING
    fillStrokeRRect(g, ARENA.x + 30, ARENA.y + 30, 18, 18, 4, COL.crim, COL.crimHi, 1.2);
    g.textAlign = "left"; g.textBaseline = "middle";
    g.fillStyle = COL.crimHi;
    g.font = `700 17px ${FONT_MONO}`;
    g.fillText("YOUR CASH", ARENA.x + 56, ARENA.y + 40);

    fillStrokeRRect(g, ARENA.x + 188, ARENA.y + 30, 18, 18, 4, COL.gold, COL.goldHi, 1.2);
    g.fillStyle = COL.goldHi;
    g.fillText("COMPOUNDING", ARENA.x + 214, ARENA.y + 40);

    // Right ticker
    g.textAlign = "right";
    let statusTxt = "MONTHLY · 10% NOM. (~7% REAL)";
    let stCol = COL.cyan;
    if (t >= tr.t_v25_start) {
      statusTxt = "MAX VAULT: $1,897,224 (13.2x)";
      stCol = COL.goldHi;
    } else if (t >= tr.t_25_shatter) {
      statusTxt = "25-35 ONLY: $1,219,077 (33.9x!)";
      stCol = COL.mintHi;
    }
    g.fillStyle = stCol;
    g.font = `700 16px ${FONT_MONO}`;
    g.fillText(statusTxt, ARENA.r - 30, ARENA.y + 40);
  }

  function drawArena(g, t) {
    const tr = SIM.tr;
    fillStrokeRRect(g, ARENA.x, ARENA.y, ARENA.w, ARENA.h, 24, "#080e1f", "#24355a", 2.2);
    drawVaultBar(g, t);

    // Subtle $500K / $1.5M scale lines
    for (const refUsd of [500000, 1500000]) {
      const ry = yForUsd(refUsd);
      g.strokeStyle = "rgba(100,130,190,0.13)";
      g.lineWidth = 1.2;
      g.beginPath(); g.moveTo(ARENA.x + 14, ry); g.lineTo(ARENA.r - 14, ry); g.stroke();
    }

    // 5 vertical vault shafts
    for (let ci = 0; ci < 5; ci++) {
      const sm = SHAFTS_META[ci];
      const isHero = (ci === 2 && t >= tr.t_25_shatter) || (ci === 4 && t >= tr.t_v25_lock - 0.35);
      const isActive =
        (ci === 0 && t < tr.t_v45_start) ||
        (ci === 1 && t >= tr.t_v45_start && t < tr.t_v35_start) ||
        (ci === 3 && t >= tr.t_v35_start && t < tr.t_25only_focus) ||
        (ci === 2 && t >= tr.t_25only_focus && t < tr.t_v25_start) ||
        (ci === 4 && t >= tr.t_v25_start);

      const strokeCol = isHero ? COL.gold : (isActive ? COL.cyan : "#1e2e52");
      const lw = (isHero || isActive) ? 2.6 : 1.5;
      fillStrokeRRect(g, sm.x, CEIL_Y, sm.w, FLOOR_Y - CEIL_Y, 12, "rgba(11,18,38,0.68)", strokeCol, lw);
      g.fillStyle = "rgba(255,255,255,0.03)";
      g.fillRect(sm.x + 8, CEIL_Y + 8, 12, FLOOR_Y - CEIL_Y - 16);
    }

    // Col 2 (25-35 ONLY) Holographic Mystery Vault above its $36K crimson cash base until Beat 4 shatter!
    if (t < tr.t_25_shatter) {
      const sm = SHAFTS_META[2];
      const yCashTop = yForUsd(36000);
      const yGhostTop = yForUsd(540000);
      const pulse = 0.45 + 0.35 * Math.sin(t * 5.4);
      const sweepU = t === 0 ? 0.68 : clamp(0.68 + 0.32 * easeOutCubic(t / 0.45));
      const yCur = lerp(yCashTop, yGhostTop, sweepU);

      g.save();
      g.fillStyle = `rgba(56,239,240,${(0.08 + 0.05 * pulse).toFixed(2)})`;
      g.fillRect(sm.x + 8, yCur, sm.w - 16, yCashTop - yCur);
      g.setLineDash([10, 7]);
      g.strokeStyle = `rgba(56,239,240,${(0.70 + 0.28 * pulse).toFixed(2)})`;
      g.lineWidth = 2.6;
      g.strokeRect(sm.x + 8, yCur, sm.w - 16, yCashTop - yCur);
      g.setLineDash([]);

      fillStrokeRRect(g, sm.cx - 66, yCur + 14, 132, 56, 10, "#081628", COL.cyan, 1.8);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.cyan;
      g.font = `700 ${fitTextSize(g, "EXP: SMALLEST?", FONT_MONO, 118, 16, 11)}px ${FONT_MONO}`;
      g.fillText("EXP: SMALLEST?", sm.cx, yCur + 32);
      g.fillStyle = COL.crimHi;
      g.font = `700 ${fitTextSize(g, "$36K · STOP @35", FONT_MONO, 118, 12, 10)}px ${FONT_MONO}`;
      g.fillText("$36K · STOP @35", sm.cx, yCur + 53);
      g.restore();
    }

    // Horizontal Gate 1: $1.0 MILLION (pill cleanly on OPEN LEFT above Cols 0-1!)
    const y1M = yForUsd(1000000);
    const beat1M = t >= tr.t_25_shatter + 0.45;
    g.save();
    g.setLineDash([10, 7]);
    g.strokeStyle = beat1M ? COL.gold : "rgba(56,239,240,0.75)";
    g.lineWidth = 2.8;
    g.beginPath(); g.moveTo(ARENA.x + 8, y1M); g.lineTo(ARENA.r - 8, y1M); g.stroke();
    g.setLineDash([]);
    fillStrokeRRect(g, ARENA.x + 12, y1M - 40, 214, 34, 10, "#070b18", beat1M ? COL.gold : COL.cyan, 2.2);
    g.textAlign = "center"; g.textBaseline = "middle";
    g.fillStyle = beat1M ? COL.goldHi : COL.cyan;
    g.font = `700 23px ${FONT_SANS}`;
    g.fillText("$1.0 MILLION", ARENA.x + 119, y1M - 23);
    g.restore();

    // Horizontal Gate 2: 3x MORE CASH · $678K (reveals during Beat 3 -> shattered across Col 2 on Beat 4!)
    const y678 = yForUsd(678146);
    if (t >= tr.t_v35_barrier) {
      const bAlpha = easeOutCubic((t - tr.t_v35_barrier) / 0.35);
      const shattered = t >= tr.t_25_shatter;
      g.save();
      g.globalAlpha = bAlpha;
      g.setLineDash([10, 7]);
      g.strokeStyle = shattered ? COL.mint : COL.amber;
      g.lineWidth = 3.0;
      if (!shattered) {
        g.beginPath(); g.moveTo(ARENA.x + 8, y678); g.lineTo(ARENA.r - 8, y678); g.stroke();
      } else {
        g.beginPath(); g.moveTo(ARENA.x + 8, y678); g.lineTo(394, y678); g.stroke();
        g.beginPath(); g.moveTo(558, y678); g.lineTo(ARENA.r - 8, y678); g.stroke();
      }
      g.setLineDash([]);
      const pCol = shattered ? COL.mint : COL.amber;
      fillStrokeRRect(g, ARENA.x + 12, y678 - 40, 324, 34, 10, "#070b18", pCol, 2.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = pCol;
      g.font = `700 23px ${FONT_SANS}`;
      g.fillText("3x MORE CASH · $678K", ARENA.x + 174, y678 - 23);
      g.restore();
    }

    // Physical Cash Bricks + Gold Compounding Ingots
    const landedTop = [0.0, 0.0, 0.0, 0.0, 0.0];
    for (const sl of SIM.slabs) {
      if (t < sl.drop_t) continue;
      const sm = SHAFTS_META[sl.col];
      const hPx = Math.max(5.5, sl.unit_usd * PX_PER_USD - 2.3);
      const yFinal = yForUsd(sl.cum_after) + 1.15;

      let yDraw = yFinal;
      let squashY = 1.0;
      let isLanded = false;
      if (t >= sl.land_t) {
        isLanded = true;
        landedTop[sl.col] = Math.max(landedTop[sl.col], sl.cum_after);
        const dt = t - sl.land_t;
        if (dt < 0.13) {
          const bounce = Math.sin((dt / 0.13) * Math.PI) * Math.exp(-dt * 12);
          squashY = 1.0 - 0.12 * bounce;
          yDraw = yFinal + (1.0 - squashY) * hPx;
        }
      } else {
        const u = clamp((t - sl.drop_t) / Math.max(0.05, sl.land_t - sl.drop_t));
        const ySpawn = Math.max(CEIL_Y + 6, yFinal - 230);
        yDraw = lerp(ySpawn, yFinal, easeInCubic(u));
      }

      const pal = slabPalette(sl.is_cash, sl.col);
      const bx = sm.x + 9;
      const bw = sm.w - 18;
      const bh = Math.max(5.0, hPx * squashY);

      if (!isLanded) {
        const tg = g.createLinearGradient(0, yDraw - 36, 0, yDraw);
        tg.addColorStop(0, "rgba(255,255,255,0)");
        tg.addColorStop(1, pal.glow);
        g.fillStyle = tg;
        g.fillRect(bx + 6, yDraw - 36, bw - 12, 36);
      }

      const sg = g.createLinearGradient(bx, yDraw, bx, yDraw + bh);
      sg.addColorStop(0, pal.top);
      sg.addColorStop(0.35, pal.face);
      sg.addColorStop(1, pal.edge);
      fillStrokeRRect(g, bx, yDraw, bw, bh, 3.5, sg, "rgba(255,255,255,0.22)", 0.85);
    }

    // Shockwave + 240Hz Shatter Shards on Beat 4 Col 2 explosion
    const dtS = t - tr.t_25_shatter;
    if (dtS >= 0 && dtS < 0.48) {
      const u = dtS / 0.48;
      g.save();
      g.globalAlpha = 1 - u;
      g.strokeStyle = COL.gold;
      g.lineWidth = 4.5 * (1 - u);
      g.beginPath();
      g.arc(476, y678, 25 + 240 * easeOutCubic(u), 0, Math.PI * 2);
      g.stroke();
      g.restore();
    }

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

    // Beat 5: "64% FROM AGE 25-35" bracket pill anchored cleanly in Col 3's empty sky
    if (t >= tr.t_twenties_share) {
      const bu = easeOutCubic((t - tr.t_twenties_share) / 0.35);
      const yFirstDecade = yForUsd(1219077);
      g.save();
      g.globalAlpha = bu;
      g.strokeStyle = COL.mint;
      g.lineWidth = 3.2;
      g.beginPath(); g.moveTo(754, yFirstDecade); g.lineTo(902, yFirstDecade); g.stroke();
      g.beginPath(); g.moveTo(742, yFirstDecade); g.lineTo(754, yFirstDecade); g.stroke();
      fillStrokeRRect(g, 574, yFirstDecade - 28, 168, 56, 12, "#072017", COL.mint, 2.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.mintHi;
      g.font = `700 18px ${FONT_MONO}`;
      g.fillText("64% FROM", 658, yFirstDecade - 10);
      g.fillStyle = COL.goldHi;
      g.font = `700 16px ${FONT_MONO}`;
      g.fillText("AGE 25-35", 658, yFirstDecade + 12);
      g.restore();
    }

    // Floating USD Value + Return Multiple Badges anchored strictly to LANDED tops
    const mults = ["1.7x", "3.2x", "33.9x", "6.3x", "13.2x"];
    const cashShort = ["$36K", "$72K", "$36K", "$108K", "$144K"];
    const cashNotes = ["$36K IN", "$72K IN", "$36K IN", "$108K IN", "$144K IN"];
    for (let ci = 0; ci < 5; ci++) {
      const val = landedTop[ci];
      if (val < 1000) continue;
      if (ci === 2 && t < tr.t_25_shatter) continue;

      const sm = SHAFTS_META[ci];
      const yTop = yForUsd(val);
      const badgeY = yTop - 30;

      const isHero2 = ci === 2 && t >= tr.t_25_shatter;
      const isHero4 = ci === 4 && val > 1500000;
      const bCol = isHero2 ? COL.mint : (isHero4 ? COL.gold : (ci === 2 ? COL.crim : COL.amber));
      const bBg = isHero2 ? "#082418" : (isHero4 ? "#211906" : "#0a1122");
      const bW = 144;

      fillStrokeRRect(g, sm.cx - bW / 2, badgeY - 24, bW, 48, 11, bBg, bCol, 2.2);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = COL.white;
      g.font = `700 22px ${FONT_MONO}`;
      g.fillText(fmtShortUsd(val), sm.cx, badgeY - 7);
      g.fillStyle = isHero2 ? COL.mintHi : (isHero4 ? COL.goldHi : COL.soft);
      const subStr = (val >= sm.fv * 0.96) ? `${mults[ci]} · ${cashShort[ci]}` : cashNotes[ci];
      g.font = `700 ${fitTextSize(g, subStr, FONT_MONO, bW - 14, 14, 10)}px ${FONT_MONO}`;
      g.fillText(subStr, sm.cx, badgeY + 13);
    }

    // Open Upper-Left Sky Card / Beat 6 Personal CTA (x=56..724, y=394..670)
    // Totally clear of Col 0 (y>=1270), Col 1 (y>=1190), Col 2 (y>=770), Col 3 (y>=1000), AND Col 4 (x>=750)!
    drawSkyCardOrCta(g, t);

    // Bottom Column Headers (y = 1368..1438)
    for (let ci = 0; ci < 5; ci++) {
      const sm = SHAFTS_META[ci];
      const isHero = (ci === 2 && t >= tr.t_25_shatter) || (ci === 4 && t >= tr.t_v25_lock - 0.35);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = isHero ? COL.gold : COL.white;
      g.font = `700 20px ${FONT_MONO}`;
      g.fillText(sm.label, sm.cx, 1384);
      g.fillStyle = (ci === 2 || ci === 0) ? COL.mintHi : COL.dim;
      g.font = `700 14px ${FONT_MONO}`;
      g.fillText(sm.sub, sm.cx, 1412);
    }
  }

  function drawSkyCardOrCta(g, t) {
    const tr = SIM.tr;
    const bx = 56, by = 394, bw = 668, bh = 276;

    if (t >= tr.t_cta - 0.12) {
      const u = easeOutCubic((t - (tr.t_cta - 0.12)) / 0.30);
      const pulse = 0.5 + 0.5 * Math.sin(t * 6.0);
      g.save();
      g.globalAlpha = u;
      fillStrokeRRect(g, bx, by, bw, bh, 22, "#0a1228", COL.mint, 3.0);

      // Gold bar vector icon above CTA
      fillStrokeRRect(g, bx + bw / 2 - 24, by + 22, 48, 22, 6, COL.gold, COL.goldHi, 1.8);
      g.textAlign = "center"; g.textBaseline = "middle";
      g.fillStyle = "#081222";
      g.font = `700 14px ${FONT_MONO}`;
      g.fillText("$300", bx + bw / 2, by + 33);

      g.fillStyle = COL.white;
      const l1 = "WHAT AGE DID YOU START";
      const l2 = "INVESTING IN THE MARKET?";
      g.font = `700 ${fitTextSize(g, l1, FONT_SANS, bw - 56, 31, 20)}px ${FONT_SANS}`;
      g.fillText(l1, bx + bw / 2, by + 80);
      g.font = `700 ${fitTextSize(g, l2, FONT_SANS, bw - 56, 31, 20)}px ${FONT_SANS}`;
      g.fillText(l2, bx + bw / 2, by + 118);

      fillStrokeRRect(g, bx + 95, by + 148, bw - 190, 48, 12, "#0b2419", COL.gold, 2.0);
      g.fillStyle = COL.goldHi;
      g.font = `700 23px ${FONT_MONO}`;
      g.fillText("DROP YOUR AGE (OR 0) BELOW", bx + bw / 2, by + 172);

      // Vector paper-plane send prompt
      const sendTxt = "SEND THIS TO SOMEONE IN THEIR 20s";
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

    let title = "THE COMPOUNDING TRAP";
    let mainLine = "$300/MO TO AGE 65 AT ~10% AVG";
    let sub1 = "NYU STERN S&P 500 (1928-2025): ~10% NOM.";
    let sub2 = "~7% INFLATION-ADJUSTED REAL RETURN";
    let col = COL.cyan;
    let border = COL.cyan;

    if (t >= tr.t_v25_start) {
      title = "IF AGE 25 NEVER STOPPED (40 YRS)";
      mainLine = "$144K IN -> $1,897,224 OUT (13.2x)";
      sub1 = "64% ($1.22M) CAME FROM AGE 25-35 ALONE";
      sub2 = "AT 8% CONSERVATIVE: $1,047,302 TOTAL";
      col = COL.mintHi; border = COL.mint;
    } else if (t >= tr.t_25_shatter) {
      title = "25-35 ONLY BEAT 35-65 BY 1.8x!";
      mainLine = "$36K CASH IN -> $1,219,077 (33.9x)";
      sub1 = "30 EXTRA YEARS OF $0 DEPOSITS COMPOUNDED";
      sub2 = "AT 8% CONSERVATIVE: $600K VS $447K";
      col = COL.goldHi; border = COL.gold;
    } else if (t >= tr.t_25only_focus) {
      title = "WATCH AGE 25 STOP AT 35";
      mainLine = "ONLY $36K IN · $0 AFTER AGE 35";
      sub1 = "10 YRS VS 30 YRS · 3x LESS CASH THAN START 35";
      sub2 = "CAN TIME ALONE BEAT $108K CASH?";
      col = COL.cyan; border = COL.cyan;
    } else if (t >= tr.t_v35_start) {
      title = "START AT 35 (30 STRAIGHT YEARS)";
      mainLine = "$108K CASH IN -> $678,146 OUT (6.3x)";
      sub1 = "GRINDED 3x HARDER THAN AGE 55";
      sub2 = "MISSED THE FIRST COMPOUNDING DECADE";
      col = COL.amber; border = COL.amber;
    } else if (t >= tr.t_v45_start) {
      title = "START AT 45 (20 YEARS IN)";
      mainLine = "$72K CASH IN -> $227,811 OUT (3.2x)";
      sub1 = "TWICE THE CASH OF START 55";
      sub2 = "+$155,811 IN MARKET GAINS OVER 20 YEARS";
      col = COL.amber; border = COL.amber;
    } else if (t >= tr.t_v55_start) {
      title = "START AT 55 (10 YEARS LEFT)";
      mainLine = "$36K CASH IN -> $61,453 OUT (1.7x)";
      sub1 = "COMPOUNDING BARELY HAS TIME TO FIRE";
      sub2 = "ONLY $25,453 IN TOTAL MARKET GAINS";
      col = COL.crimHi; border = COL.crim;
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
    g.font = `700 ${fitTextSize(g, sub1, FONT_MONO, bw - 52, 20, 14)}px ${FONT_MONO}`;
    g.fillText(sub1, bx + 26, by + 164);

    g.fillStyle = COL.dim;
    g.font = `700 ${fitTextSize(g, sub2, FONT_MONO, bw - 52, 19, 14)}px ${FONT_MONO}`;
    g.fillText(sub2, bx + 26, by + 216);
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

    const mintKW = new Set(["rich", "twice", "twenties", "million", "smashes", "number", "fortune"]);
    const crimKW = new Set(["less", "stop", "stopped", "zero", "wait", "grind", "under"]);
    const goldKW = new Set(["three", "hundred", "sixty", "twenty-five", "thirty-five", "ten", "years", "age"]);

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
    const dtS = t - tr.t_25_shatter;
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
    g.fillText("Source: NYU Stern / Damodaran (1928-2025) · S&P 500", SPINE.cx, 1595);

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
    renderAtTime(0.0, frame0Canvas.getContext("2d"), true);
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
    parser = argparse.ArgumentParser(description="Render Compounding Trap Short.")
    parser.add_argument("--qa", default="", help="'auto' for keyframe PNGs or comma timestamps")
    args = parser.parse_args()

    dataset = load_compounding_dataset()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    QA_DIR.mkdir(parents=True, exist_ok=True)

    print("[exp23] Synthesizing +0% en-US-AndrewNeural voiceover + WordBoundary cues...")
    voice, beat_windows, beat_words, subtitles, total_dur = build_voice_and_subtitles()
    for bi in range(len(NARRATION_BEATS)):
        b0, b1 = beat_windows[bi]
        wc = sum(1 for w in NARRATION_BEATS[bi].split() if any(ch.isalnum() for ch in w))
        print(f"  Beat {bi} [{b0:.2f}s->{b1:.2f}s] ({wc / max(0.2, b1 - b0) * 60:.0f} wpm)")

    assert 35.0 <= total_dur <= 42.5, f"Runtime {total_dur:.2f}s outside strict 35.0-42.5s window!"

    tr = build_triggers(beat_windows, beat_words, total_dur)
    slabs = build_slab_schedule(tr, dataset["vaults"])
    print(f"[exp23] Scheduled {len(slabs)} discrete vault slabs ({len(slabs) / total_dur:.2f}/sec)")

    total_frames = int(round(total_dur * FPS))
    print(f"[exp23] Total duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    qa_targets = {
        min(total_frames - 1, int(round(0.10 * FPS))): "qa_01_frame0.png",
        min(total_frames - 1, int(round((tr["t_v45_start"] + 1.20) * FPS))): "qa_02_early_drop.png",
        min(total_frames - 1, int(round((tr["t_v35_lock"] - 0.10) * FPS))): "qa_03_barrier_678k.png",
        min(total_frames - 1, int(round((tr["t_25_shatter"] + 0.25) * FPS))): "qa_04_shatter_122m.png",
        min(total_frames - 1, int(round((tr["t_drop_cta"] + 0.25) * FPS))): "qa_05_finale_cta.png",
    }

    sim_cfg = {
        "fps": FPS,
        "totalDur": total_dur,
        "loopFade": LOOP_FADE_S,
        "slabs": slabs,
        "subtitles": subtitles,
        "triggers": {k: v for k, v in tr.items() if k != "bw"},
    }

    print(f"[exp23] Launching headless Chromium ({CHROME_PATH or 'playwright'})...")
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

        print("[exp23] Mixing 48 kHz stereo audio...")
        master_audio = synthesize_mix(voice, tr, slabs)
        pad = (-master_audio.shape[1]) % 1024
        if pad:
            master_audio = np.pad(master_audio, ((0, 0), (0, pad)))
        master_audio = np.nan_to_num(master_audio).astype(np.float32)

        peak = float(np.max(np.abs(master_audio)))
        rms_db = 20.0 * math.log10(max(1e-8, float(np.sqrt(np.mean(master_audio ** 2)))))
        print(f"[exp23] Audio stats: peak={peak:.3f}, RMS={rms_db:.1f} dBFS, samples={master_audio.shape[1]}")

        print(f"[exp23] Encoding 1080x1920 H.264 + 48 kHz stereo AAC -> {OUT_VIDEO} ...")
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
    print(f"[exp23] DONE -> {OUT_VIDEO} ({mb:.2f} MB)")


if __name__ == "__main__":
    main()
