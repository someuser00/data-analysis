#!/usr/bin/env python3
"""
EXPERIMENTAL #17 — "The World's Tallest Building Race (1908 -> 2028)"  [YouTube track, ep12]
(1080x1920 @ 30fps, 48 kHz stereo AAC)

One full-screen night skyline (linear 0-1,050 m scale). Every record-holder rises slab-by-slab in the
centre lane, steals the gold WORLD'S TALLEST crown line, then slides aside as a dim silhouette so the
skyline itself becomes the chart.

Story beats (WordBoundary-locked), v2 "cold open" arc:
  * Frame 0: Jeddah Tower frozen at floor 63 under frost, STALLED counter ticking, faint dashed 1,008 m
    ghost + gold 1 KM line overhead (the promise). Thaws at "racing" and climbs to 500+ m.
  * "rewind": everything spools back to 1908.
  * New York steals the crown from itself -> Empire State (39-year reign tally).
  * "each new champion was just a bit taller" -> trend-derived "TREND SAYS NEXT ~565 m" barrier
    (avg +11% jump 1908-2004) shattered by Burj Khalifa at "broke" (+62%).
  * Callback: Jeddah regrows, freezes at floor 63, thaws ("back"), TODAY 500+ m, ghost pierces 1 KM.
  * YouTube-only ending: "Will it actually finish this time?" yes/no comment question, then a
    crossfade to Frame 0 (frozen tower) so the loop restarts the story.

Data: experiments/data/tallest_buildings_1908_2028.csv (CTBUH architectural heights via Wikipedia, rev. 7 Dec 2026).
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import math
import zlib
from pathlib import Path

import av
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
SAMPLE_RATE = 48000
VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+0%"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
TTS_CACHE = OUT_DIR / "cache_tallest_race_tts"
OUT_VIDEO = OUT_DIR / "exp_tallest_building_race_v2.mp4"
DATA_CSV = ROOT / "experiments" / "data" / "tallest_buildings_1908_2028.csv"

GROUND_Y = 1700
PXM = 1.20                       # px per metre -> 1,008 m = 1,210 px
ARENA_TOP = 430
CENTER_X = 540
LOOP_FADE_S = 0.45

BG_TOP = (5, 8, 18)
BG_BOT = (12, 18, 38)
TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (182, 196, 224)
TEXT_DIM = (104, 120, 156)
GOLD_LO = (214, 148, 20)
GOLD_HI = (255, 212, 60)
GOLD_CAP = (255, 246, 188)
CRIMSON_LO = (120, 18, 40)
CRIMSON_MID = (186, 24, 52)
CRIMSON_HI = (252, 56, 90)
CYAN_LO = (12, 96, 118)
CYAN_HI = (52, 242, 222)
CYAN_CAP = (218, 255, 250)
SIL_FILL = (26, 34, 58)
SIL_EDGE = (56, 72, 108)
FROST = (176, 226, 255)

NARRATION_BEATS = [
    "This tower froze for seven years.",                                   # 0  cold open: frozen stub
    "Now it's racing to one kilometer.",                                   # 1  thaw -> 500 m, 1 KM flash
    "To see why that's wild, rewind.",                                     # 2  everything rewinds to 1908
    "New York kept stealing the crown from itself.",                       # 3  Singer -> Chrysler steals
    "Then the Empire State held it for thirty-nine years.",                # 4  reign counter
    "After that, each new champion was just a bit taller.",                # 5  WTC, Sears, Petronas, Taipei
    "Until Dubai broke the pattern.",                                      # 6  Burj shatters trend barrier
    "The Burj beat the record by more than half.",                         # 7  +62%
    "Jeddah was built to beat it. Then it froze at floor sixty-three.",    # 8  callback: regrow + freeze
    "Now it's back. Past five hundred meters.",                            # 9  thaw -> TODAY 500+ m
    "By 2028, a full kilometer. A world first.",                           # 10 ghost pierces 1 KM
    "Will it actually finish this time?",                                  # 11 comment question -> loop
]

# Vector silhouettes: (start height fraction, width fraction). Thin last tiers = spires.
PROFILES = {
    "singer":    [(0.0, 1.0), (0.30, 0.56), (0.86, 0.40), (0.95, 0.07)],
    "metlife":   [(0.0, 1.0), (0.78, 0.84), (0.90, 0.46), (0.97, 0.07)],
    "woolworth": [(0.0, 1.0), (0.42, 0.62), (0.78, 0.42), (0.92, 0.08)],
    "wall40":    [(0.0, 1.0), (0.55, 0.66), (0.80, 0.40), (0.90, 0.06)],
    "chrysler":  [(0.0, 1.0), (0.48, 0.64), (0.70, 0.40), (0.78, 0.22), (0.86, 0.05)],
    "empire":    [(0.0, 1.0), (0.10, 0.76), (0.72, 0.52), (0.84, 0.30), (0.88, 0.07)],
    "wtc":       [(0.0, 1.0)],
    "sears":     [(0.0, 1.0), (0.45, 0.74), (0.66, 0.52), (0.84, 0.30)],
    "petronas":  [(0.0, 1.0), (0.55, 0.78), (0.72, 0.56), (0.82, 0.30), (0.86, 0.06)],
    "taipei":    [(0.0, 1.0), (0.14, 0.86), (0.30, 0.80), (0.46, 0.74), (0.62, 0.68), (0.78, 0.50), (0.88, 0.07)],
    "burj":      [(0.0, 1.0), (0.18, 0.80), (0.34, 0.62), (0.50, 0.46), (0.62, 0.32), (0.71, 0.08)],
    "jeddah":    [(0.0, 1.0), (0.30, 0.74), (0.55, 0.48), (0.76, 0.26), (0.88, 0.07)],
}
BASE_W = {"burj": 150, "jeddah": 160, "wtc": 118, "sears": 132}
SIL_W = 52
# Silhouette slots (alternating outer -> inner so taller champions sit nearer the centre).
SLOTS = {
    "singer": 126, "metlife": 896, "woolworth": 184, "wall40": 838, "chrysler": 242,
    "empire": 780, "wtc": 300, "sears": 722, "petronas": 358, "taipei": 664, "burj": 416,
}


def load_buildings() -> list[dict]:
    rows = []
    with DATA_CSV.open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append({
                "key": r["key"], "name": r["name"], "short": r["short"], "city": r["city"],
                "country": r["country"], "crown_year": int(r["crown_year"]),
                "H": float(r["height_m"]), "floors": int(r["floors"]),
            })
    return rows


BUILDINGS = load_buildings()
BIDX = {b["key"]: i for i, b in enumerate(BUILDINGS)}

# Trend-derived expectation: average jump 1908 -> 2004 applied to Taipei 101.
_jumps = [BUILDINGS[i + 1]["H"] / BUILDINGS[i]["H"] for i in range(BIDX["taipei"])]
AVG_JUMP = float(np.mean(_jumps))
EXPECTED_NEXT = round(BUILDINGS[BIDX["taipei"]]["H"] * AVG_JUMP / 5.0) * 5.0


# ---------------------------------------------------------------------------
# Fonts & helpers
# ---------------------------------------------------------------------------
def _pick_font(cands: list[str]) -> str:
    for c in cands:
        if Path(c).exists():
            return c
    raise FileNotFoundError(cands)


FONT_BOLD = _pick_font(["/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"])
FONT_MONO = _pick_font(["/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
                        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"])
_FC: dict = {}


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    k = (path, size)
    if k not in _FC:
        _FC[k] = ImageFont.truetype(path, size)
    return _FC[k]


def fit_font(draw, text, path, max_w, size, min_size=14):
    while size > min_size and draw.textbbox((0, 0), text, font=get_font(path, size))[2] > max_w:
        size -= 1
    return get_font(path, size)


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease_out_cubic(u):
    u = clamp(u)
    return 1.0 - (1.0 - u) ** 3


def ease_in_out(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def blend(c1, c2, a):
    a = clamp(a)
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * a)) for i in range(3))


def draw_rrect(draw, box, r, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=width)


def y_of(m: float) -> float:
    return GROUND_Y - m * PXM


def interp_keys(keys: list[tuple[float, float]], t: float) -> float:
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t <= t1:
            u = (t - t0) / max(1e-6, t1 - t0)
            return v0 + (v1 - v0) * u
    return keys[-1][1]


# ---------------------------------------------------------------------------
# Edge-TTS WordBoundary + silence tightening (shared MovingData pipeline)
# ---------------------------------------------------------------------------
async def _tts_save_with_words(text: str, out_mp3: Path, out_json: Path) -> None:
    tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
    tmp_json = out_json.with_suffix(".tmp.json")
    last_err: Exception | None = None
    for attempt in range(5):
        try:
            tmp_mp3.unlink(missing_ok=True)
            comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE, boundary="WordBoundary")
            buf = bytearray()
            words: list[dict] = []
            async for chunk in comm.stream():
                if chunk.get("type") == "audio":
                    buf.extend(chunk["data"])
                elif chunk.get("type") == "WordBoundary":
                    words.append({"offset_s": chunk["offset"] / 1e7, "dur_s": chunk["duration"] / 1e7, "text": chunk["text"]})
            if len(buf) > 500 and words:
                tmp_mp3.write_bytes(bytes(buf))
                tmp_json.write_text(json.dumps(words, indent=2), encoding="utf-8")
                if tmp_mp3.stat().st_size > 500:
                    tmp_mp3.replace(out_mp3)
                    tmp_json.replace(out_json)
                    return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        await asyncio.sleep(0.8 * (2 ** attempt) / 2)
    raise RuntimeError(f"edge-tts failed for {out_mp3.name}: {last_err}")


def decode_audio_48k_stereo(path: Path, evs: list[dict], max_pause_s: float = 0.26):
    container = av.open(str(path))
    resampler = av.AudioResampler(format="fltp", layout="stereo", rate=SAMPLE_RATE)
    chunks = []
    for packet in container.demux():
        if packet.stream.type != "audio":
            continue
        for raw in packet.decode():
            for fr in resampler.resample(raw):
                chunks.append(fr.to_ndarray())
    for fr in resampler.resample(None):
        chunks.append(fr.to_ndarray())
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
    i, n = 0, len(silent)
    while i < n:
        if silent[i]:
            j = i
            while j < n and silent[j]:
                j += 1
            if i > 0 and j < n and (j - i) > max_sil:
                keep[i + max_sil: j] = False
            i = j
        else:
            i += 1
    idx_map = np.cumsum(keep) - 1
    arr = arr[:, keep]

    def map_t(t_raw):
        oi = int(round(t_raw * SAMPLE_RATE)) - s0
        oi = max(0, min(len(idx_map) - 1, oi))
        return max(0.0, float(idx_map[oi]) / SAMPLE_RATE)

    out = []
    for ev in evs:
        ws = map_t(ev["offset_s"])
        we = max(ws + 0.05, map_t(ev["offset_s"] + ev["dur_s"]))
        out.append({"offset_s": ws, "dur_s": we - ws, "text": ev["text"]})
    fade = min(int(0.025 * SAMPLE_RATE), arr.shape[1] // 4)
    if fade > 8:
        ramp = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade, dtype=np.float32))
        arr[:, :fade] *= ramp
        arr[:, -fade:] *= ramp[::-1]
    return arr, out


def build_voice_and_subtitles():
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips, words_per_beat = [], []
    for idx, txt in enumerate(NARRATION_BEATS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|wb|{txt}".encode()).hexdigest()[:12]
        mp3 = TTS_CACHE / f"beat_{idx}_{h}.mp3"
        js = TTS_CACHE / f"beat_{idx}_{h}.json"
        if not (mp3.exists() and mp3.stat().st_size > 500 and js.exists()):
            asyncio.run(_tts_save_with_words(txt, mp3, js))
        arr, evs = decode_audio_48k_stereo(mp3, json.loads(js.read_text(encoding="utf-8")))
        clips.append(arr)
        words_per_beat.append(evs)

    lead_in, tail_pad = 0.10, 0.90
    gaps = [0.30, 0.32, 0.62, 0.30, 0.32, 0.26, 0.30, 0.40, 0.32, 0.34, 0.46]
    beat_windows = []
    cur = lead_in
    for i, clip in enumerate(clips):
        d = clip.shape[1] / SAMPLE_RATE
        beat_windows.append((cur, cur + d))
        cur += d + (gaps[i] if i < len(gaps) else 0.3)
    total_dur = beat_windows[-1][1] + tail_pad
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))
    voice = np.zeros((2, total_samples), dtype=np.float32)
    beat_words, subtitles = [], []
    for (t0, t1), clip, txt, evs in zip(beat_windows, clips, NARRATION_BEATS, words_per_beat):
        i0 = int(round(t0 * SAMPLE_RATE))
        i1 = min(total_samples, i0 + clip.shape[1])
        voice[:, i0:i1] += clip[:, : i1 - i0]
        aw = [{"t0": t0 + e["offset_s"], "t1": t0 + e["offset_s"] + e["dur_s"], "text": e["text"]} for e in evs]
        beat_words.append(aw)
        toks = txt.split()
        mapped = []
        ei = 0
        for tok in toks:
            ct = tok.lower().replace("’", "'").strip(".,:?!")
            hit = False
            for j in range(ei, len(aw)):
                et = aw[j]["text"].lower().replace("’", "'")
                if ct and (ct in et or et in ct):
                    mapped.append((tok, aw[j]["t0"], aw[j]["t1"]))
                    if len(et.split()) == 1 or ct == et.split()[-1].strip(".,"):
                        ei = j + 1
                    hit = True
                    break
            if not hit:
                pt = mapped[-1][2] if mapped else t0
                mapped.append((tok, pt, min(t1, pt + 0.2)))
        chunks, cur_c = [], []
        for item in mapped:
            cur_c.append(item)
            if len(cur_c) >= 5 or (len(cur_c) >= 2 and item[0].endswith((".", "?", ","))):
                chunks.append(cur_c)
                cur_c = []
        if cur_c:
            if chunks and len(cur_c) <= 1:
                chunks[-1].extend(cur_c)
            else:
                chunks.append(cur_c)
        for ch in chunks:
            subtitles.append((ch[0][1], max(ch[0][1] + 0.08, ch[-1][2]), " ".join(x[0] for x in ch),
                              [{"t0": x[1], "t1": x[2], "word": x[0]} for x in ch]))
    bridged = []
    for i, (s0, _s1, txt, wl) in enumerate(subtitles):
        st = 0.0 if i == 0 else s0
        et = subtitles[i + 1][0] if i + 1 < len(subtitles) else total_dur
        bridged.append((st, et, txt, wl))
    return voice, beat_windows, beat_words, bridged, total_dur


def word_time(words, needle, fallback):
    nl = needle.lower()
    for w in words:
        if nl in w["text"].lower().replace("’", "'"):
            return float(w["t0"])
    return fallback


# ---------------------------------------------------------------------------
# Timeline (WordBoundary-anchored)
# ---------------------------------------------------------------------------
def build_timeline(bw, bwords, total_dur) -> dict:
    B = bwords
    tr = {"bw": bw, "total_dur": total_dur}
    # Cold open (beats 0-2)
    tr["t_seven0"] = word_time(B[0], "seven", bw[0][1] - 0.7)
    tr["t_racing"] = word_time(B[1], "racing", bw[1][0] + 0.4)
    tr["t_km1"] = word_time(B[1], "kilometer", bw[1][1] - 0.5)
    tr["t_open500"] = bw[1][1] - 0.05
    tr["t_rew"] = word_time(B[2], "rewind", bw[2][1] - 0.5)
    tr["t_rew_end"] = bw[2][1] + 0.50
    # History (beats 3-7)
    tr["t_empire"] = word_time(B[4], "empire", bw[4][0] + 0.4)
    tr["t_taller"] = word_time(B[5], "taller", bw[5][1] - 0.4)
    tr["t_broke"] = word_time(B[6], "broke", bw[6][1] - 0.7)
    tr["t_half"] = word_time(B[7], "half", bw[7][1] - 0.4)
    # Callback (beats 8-11)
    tr["t_j0"] = word_time(B[8], "jeddah", bw[8][0])
    tr["t_froze"] = word_time(B[8], "froze", bw[8][0] + 1.6)
    tr["t_back"] = word_time(B[9], "back", bw[9][0] + 0.4)
    tr["t_500"] = word_time(B[9], "meters", bw[9][1] - 0.4)
    tr["t_2028"] = word_time(B[10], "2028", bw[10][0] + 0.1)
    tr["t_km"] = word_time(B[10], "kilometer", bw[10][0] + 1.2)
    tr["t_first"] = word_time(B[10], "first", bw[10][1] - 0.3)
    tr["t_question"] = bw[11][0]
    # Compatibility aliases used by the renderer / mixer
    tr["t_63"] = tr["t_froze"]
    tr["t_woke"] = tr["t_back"]
    tr["t_today"] = tr["t_500"]
    tr["t_jeddah"] = tr["t_j0"]
    tr["t_shatter"] = tr["t_broke"]

    H = {b["key"]: b["H"] for b in BUILDINGS}
    keys: dict[str, list[tuple[float, float]]] = {}
    slide: dict[str, float] = {}

    # Beat 3: New York steals the crown from itself (Singer -> MetLife -> Woolworth -> 40 Wall -> Chrysler)
    s3 = tr["t_rew_end"]
    e0 = bw[3][0] + 0.25
    span = max(1.6, bw[3][1] - e0)
    e = [e0] + [e0 + span * k / 4.0 for k in range(1, 5)]
    keys["singer"] = [(s3, 0.0), (e[0], H["singer"])]
    prev = "singer"
    for k, key in enumerate(["metlife", "woolworth", "wall40", "chrysler"], start=1):
        keys[key] = [(e[k - 1] + 0.08, 0.0), (e[k], H[key])]
        slide[prev] = e[k - 1] + 0.02
        prev = key
    # Beat 4: Empire State + 39-year reign
    te = tr["t_empire"]
    emp0 = max(e[4] + 0.10, te - 0.55)
    keys["empire"] = [(emp0, 0.0), (max(emp0 + 0.5, te + 0.40), H["empire"])]
    slide["chrysler"] = emp0 - 0.06
    # Beat 5: four modest steps (WTC, Sears, Petronas, Taipei)
    c1 = bw[5][0] + 0.35
    c4 = max(c1 + 1.5, tr["t_taller"] + 0.10)
    cs = [c1 + (c4 - c1) * k / 3.0 for k in range(4)]
    prev = "empire"
    for key, ci in zip(["wtc", "sears", "petronas", "taipei"], cs):
        st = ci - 0.50
        keys[key] = [(st, 0.0), (ci, H[key])]
        slide[prev] = st - 0.06
        prev = key
    # Beats 6-7: Burj breaks the pattern
    b0 = cs[3] + 0.22
    b1 = max(b0 + 0.25, bw[6][0] + 0.15)
    b2 = max(b1 + 0.25, tr["t_broke"])
    b3 = max(b2 + 0.6, tr["t_half"] + 0.10)
    keys["burj"] = [(b0, 0.0), (b1, 470.0), (b2, EXPECTED_NEXT), (b3, H["burj"])]
    slide["taipei"] = b0 - 0.20
    # Beats 8-9: Jeddah callback (regrow -> freeze at 63 -> thaw -> 500 m)
    j0 = tr["t_j0"]
    jf = max(j0 + 0.6, tr["t_froze"])
    keys["jeddah"] = [(j0, 0.0), (jf, 252.0), (tr["t_back"], 252.0), (max(tr["t_back"] + 0.5, tr["t_500"]), 500.0)]
    slide["burj"] = j0 - 0.42
    # Cold-open Jeddah (frozen stub -> thaw -> 500 m -> rewinds to nothing)
    tr["keys_open"] = [(0.0, 252.0), (tr["t_racing"], 252.0), (tr["t_open500"], 500.0),
                       (tr["t_rew"], 500.0), (tr["t_rew_end"] - 0.10, 0.0)]
    tr["keys"] = keys
    tr["slide"] = slide

    tr["year_keys"] = [
        (0.0, 2019.0), (tr["t_seven0"] + 0.25, 2025.0), (tr["t_racing"], 2025.0), (tr["t_open500"], 2026.95),
        (tr["t_rew"], 2026.95), (tr["t_rew_end"] - 0.05, 1907.5),
        (e[0], 1908.0), (e[1], 1909.0), (e[2], 1913.0), (e[2] + 0.15, 1928.5), (e[3], 1930.0), (e[4], 1930.5),
        (keys["empire"][1][0], 1931.0), (bw[4][1], 1970.0), (cs[0], 1970.2), (cs[1], 1973.0),
        (cs[2], 1998.0), (cs[3], 2004.0), (b2, 2008.6), (b3, 2010.0),
        (j0, 2013.0), (jf, 2018.0), (tr["t_back"] - 0.05, 2025.0), (keys["jeddah"][3][0], 2026.95),
        (tr["t_2028"], 2026.95), (tr["t_km"], 2028.0), (total_dur, 2028.0),
    ]
    tr["ghost_keys"] = [(tr["t_2028"] - 0.10, 500.0), (tr["t_km"], 1008.0)]
    print("[exp17] Timeline triggers:")
    for k, v in tr.items():
        if isinstance(v, float):
            print(f"  {k:12s} = {v:6.2f}s")
    print(f"  expected-next barrier = {EXPECTED_NEXT:.0f} m (avg jump {AVG_JUMP:.3f})")
    return tr


def year_at(t, tr):
    return interp_keys(tr["year_keys"], t)


def in_open(t, tr):
    return t < tr["t_rew_end"]


def height_at(key, t, tr):
    if key == "jeddah" and in_open(t, tr):
        h = interp_keys(tr["keys_open"], t)
        if h <= 0.5:
            return None
        return math.floor(h / 4.0 + 1e-6) * 4.0
    ks = tr["keys"][key]
    if t < ks[0][0]:
        return None
    h = interp_keys(ks, t)
    b = BUILDINGS[BIDX[key]]
    slab = b["H"] / b["floors"] if key != "jeddah" else 4.0
    return min(b["H"], math.floor(h / slab + 1e-6) * slab) if h < b["H"] - 1e-6 else b["H"]


def x_at(key, t, tr):
    s = tr["slide"].get(key)
    if s is None or t < s:
        return float(CENTER_X), 0.0
    u = ease_in_out((t - s) / 0.40)
    return CENTER_X + (SLOTS[key] - CENTER_X) * u, u


def floors_at(key, h):
    b = BUILDINGS[BIDX[key]]
    if key == "jeddah":
        return int(round(h / 4.0))
    return int(round(b["floors"] * h / b["H"]))


# ---------------------------------------------------------------------------
# Pre-pass: crown steals, slab events, particles, shake
# ---------------------------------------------------------------------------
def simulate(total_frames, tr):
    rng = np.random.RandomState(17)
    particles: list[dict] = []
    frame_parts, frame_shake, frame_record = [], [], []
    slab_events, steal_events = [], []
    last_floor = {b["key"]: 0 for b in BUILDINGS}
    last_slab_sfx = -1.0
    holder, record = None, 0.0
    shake_events = [(tr["t_shatter"], 11.0), (tr["t_km"], 6.0)]
    fired = set()

    def burst(x, y, n, cols, spd, life, kind="spark", grav=380.0):
        for _ in range(n):
            a = rng.uniform(0, 2 * math.pi)
            v = rng.uniform(0.35, 1.0) * spd
            particles.append({"x": x, "y": y, "vx": math.cos(a) * v, "vy": math.sin(a) * v - spd * 0.25,
                              "life": life * rng.uniform(0.6, 1.0), "age": 0.0, "col": cols[rng.randint(len(cols))],
                              "kind": kind, "rot": rng.uniform(0, 6.28), "vr": rng.uniform(-9, 9),
                              "sz": rng.uniform(3, 8), "g": grav})

    for fi in range(total_frames):
        t = fi / FPS
        # Slab events & dust for buildings in the centre lane
        for b in BUILDINGS:
            k = b["key"]
            h = height_at(k, t, tr)
            if h is None:
                last_floor[k] = 0
                continue
            fl = floors_at(k, h)
            if fl < last_floor[k]:
                last_floor[k] = fl
            if fl > last_floor[k]:
                xc, _ = x_at(k, t, tr)
                if t - last_slab_sfx > 0.11 and t > 0.0:
                    slab_events.append((t, clamp(xc / WIDTH)))
                    last_slab_sfx = t
                if rng.rand() < 0.55:
                    w = BASE_W.get(k, 128)
                    particles.append({"x": xc + rng.uniform(-w / 2, w / 2), "y": y_of(h), "vx": rng.uniform(-40, 40),
                                      "vy": rng.uniform(-60, -10), "life": 0.5, "age": 0.0, "col": (120, 128, 150),
                                      "kind": "dust", "rot": 0, "vr": 0, "sz": rng.uniform(2, 4), "g": 120.0})
                last_floor[k] = fl
            # record holder
            if k != "jeddah" and h > record + 1e-6:
                if holder is not None and holder != k and h > record:
                    pass
                record = h
                if holder != k:
                    if holder is not None:
                        steal_events.append((t, k))
                        xc, _ = x_at(k, t, tr)
                        burst(xc, y_of(h), 26, [GOLD_HI, GOLD_CAP, GOLD_LO], 420, 0.8)
                    holder = k
        frame_record.append((holder, record))

        # Scripted bursts
        for name, ts in (("shatter", tr["t_shatter"]), ("km", tr["t_km"]), ("thaw", tr["t_woke"]), ("today", tr["t_today"]),
                         ("thaw0", tr["t_racing"]), ("today0", tr["t_open500"]), ("km1", tr["t_km1"]), ("rew", tr["t_rew"])):
            if name not in fired and t >= ts:
                fired.add(name)
                if name == "shatter":
                    burst(CENTER_X, y_of(EXPECTED_NEXT), 46, [CYAN_CAP, CYAN_HI, (255, 255, 255)], 620, 1.1, kind="shard", grav=520)
                elif name == "km":
                    burst(CENTER_X, y_of(1000), 54, [GOLD_HI, GOLD_CAP, CYAN_CAP], 560, 1.2)
                elif name in ("thaw", "thaw0"):
                    burst(CENTER_X, y_of(252), 30, [FROST, CYAN_CAP], 360, 0.9, kind="shard", grav=300)
                elif name in ("today", "today0"):
                    burst(CENTER_X, y_of(500), 22, [CYAN_HI, CYAN_CAP], 300, 0.7)
                elif name == "km1":
                    burst(CENTER_X, y_of(1000), 24, [GOLD_HI, GOLD_CAP], 320, 0.7)
                elif name == "rew":
                    burst(CENTER_X, y_of(500), 30, [(150, 170, 220), CYAN_CAP], 380, 0.8, grav=-120)

        dt = 1.0 / FPS / 4
        for _ in range(4):
            for p in particles:
                p["vy"] += p["g"] * dt
                p["x"] += p["vx"] * dt
                p["y"] += p["vy"] * dt
                p["rot"] += p["vr"] * dt
                p["age"] += dt
        particles = [p for p in particles if p["age"] < p["life"] and p["y"] < GROUND_Y + 5]
        frame_parts.append([(p["x"], p["y"], p["col"], p["kind"], p["rot"], p["sz"], 1.0 - p["age"] / p["life"]) for p in particles])

        sx = sy = 0.0
        for ts, amp in shake_events:
            if ts <= t < ts + 0.35:
                a = amp * (1.0 - (t - ts) / 0.35)
                sx += a * math.sin(t * 91.0)
                sy += a * math.cos(t * 77.0)
        frame_shake.append((int(sx), int(sy)))
    return frame_parts, frame_shake, frame_record, slab_events, steal_events


# ---------------------------------------------------------------------------
# Audio
# ---------------------------------------------------------------------------
def synthesize_mix(voice, tr, slab_events, steal_events):
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    freqs = np.select([(t % 8.0) < 2.0, (t % 8.0) < 4.0, (t % 8.0) < 6.0], [73.42, 61.74, 82.41], default=55.0)
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.32 * np.sin(phase) + 0.11 * np.sin(2.0 * phase)
    pulse = 0.58 + 0.42 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (100.0 / 60.0) * t))
    pad_l = 0.10 * np.sin(2.0 * math.pi * 293.66 * t + 0.3 * np.sin(2.0 * math.pi * 0.2 * t))
    pad_r = 0.10 * np.sin(2.0 * math.pi * 369.99 * t - 0.3 * np.sin(2.0 * math.pi * 0.2 * t))
    music = np.vstack([(bass * pulse + pad_l), (bass * pulse + pad_r)]).astype(np.float32)
    v_env = np.abs(voice).max(axis=0)
    win = int(0.75 * SAMPLE_RATE)
    ker = np.ones(win, dtype=np.float32) / win
    duck = np.where(np.convolve(v_env, ker, mode="same") > 0.012, 0.085, 0.19).astype(np.float32)
    music *= np.convolve(duck, ker, mode="same")
    sfx = np.zeros_like(voice)

    def put(i0, w, pan):
        ln = len(w)
        if i0 < 0 or i0 + ln >= n:
            return
        sfx[0, i0:i0 + ln] += w * (1.0 - pan)
        sfx[1, i0:i0 + ln] += w * pan

    def tone(ts, f, amp, pan, dur=0.1, decay=36.0):
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2 * math.pi * f * lt) + 0.4 * amp * np.sin(4 * math.pi * f * lt)) * np.exp(-lt * decay)
        put(int(ts * SAMPLE_RATE), w.astype(np.float32), pan)

    def thunk(ts, pan, seed):
        dur = 0.09
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0, dur, ln, dtype=np.float32)
        rng = np.random.RandomState(seed & 0xFFFF)
        nz = rng.normal(0, 1, ln).astype(np.float32)
        lp = np.convolve(nz, np.ones(24) / 24, mode="same")
        w = (0.05 * np.sin(2 * math.pi * 92 * lt) + 0.09 * lp) * np.exp(-lt * 48)
        put(int(ts * SAMPLE_RATE), w.astype(np.float32), pan)

    def noise_burst(ts, dur, amp, decay, hp=True, seed=1, pan=0.5):
        ln = int(dur * SAMPLE_RATE)
        lt = np.linspace(0, dur, ln, dtype=np.float32)
        nz = np.random.RandomState(seed).normal(0, 1, ln).astype(np.float32)
        if hp:
            nz = np.diff(nz, prepend=nz[0])
        put(int(ts * SAMPLE_RATE), (amp * nz * np.exp(-lt * decay)).astype(np.float32), pan)

    for i, (ts, pan) in enumerate(slab_events):
        thunk(ts, 0.25 + 0.5 * pan, i * 131 + 7)
    for ts, _k in steal_events:
        tone(ts, 783.99, 0.05, 0.5, 0.25, 12)
        tone(ts + 0.06, 1046.5, 0.05, 0.5, 0.30, 10)
    # Glass shatter at the trend barrier
    ts = tr["t_shatter"]
    noise_burst(ts, 0.32, 0.10, 14, seed=5)
    for f in (2310, 3140, 3920):
        tone(ts, f, 0.03, 0.5, 0.3, 14)
    tone(ts, 70, 0.22, 0.5, 0.35, 9)
    # Frost crackle + thaw whoosh (cold open and callback)
    for t_fr in (0.05, tr["t_63"]):
        for k in range(6):
            noise_burst(t_fr + 0.12 + k * 0.07, 0.05, 0.05, 60, seed=40 + k, pan=0.4 + 0.04 * k)
    ln = int(0.6 * SAMPLE_RATE)
    lt = np.linspace(0, 0.6, ln, dtype=np.float32)
    wh = np.random.RandomState(9).normal(0, 1, ln).astype(np.float32)
    wh = np.convolve(wh, np.ones(40) / 40, mode="same") * np.sin(np.pi * lt / 0.6) * 0.18
    put(int(tr["t_woke"] * SAMPLE_RATE), wh.astype(np.float32), 0.5)
    put(int(tr["t_racing"] * SAMPLE_RATE), wh.astype(np.float32), 0.5)
    tone(tr["t_today"], 1318.5, 0.04, 0.5, 0.3, 10)
    tone(tr["t_open500"], 1318.5, 0.04, 0.5, 0.3, 10)
    tone(tr["t_km1"], 783.99, 0.035, 0.5, 0.35, 8)
    tone(tr["t_km1"] + 0.05, 1046.5, 0.035, 0.5, 0.35, 8)
    # Tape-rewind sweep (falling chirp + filtered noise)
    rd = max(0.4, tr["t_rew_end"] - tr["t_rew"])
    ln = int(rd * SAMPLE_RATE)
    lt = np.linspace(0, rd, ln, dtype=np.float32)
    f_inst = 1400.0 * np.exp(-lt / rd * 2.4) + 120.0
    ph = 2 * np.pi * np.cumsum(f_inst) / SAMPLE_RATE
    env = np.clip(np.sin(np.pi * lt / rd), 0.0, 1.0) ** 0.6
    nz = np.convolve(np.random.RandomState(21).normal(0, 1, ln).astype(np.float32), np.ones(10) / 10, mode="same")
    put(int(tr["t_rew"] * SAMPLE_RATE), ((0.035 * np.sin(ph) * (0.6 + 0.4 * np.sin(2 * np.pi * 18 * lt)) + 0.05 * nz) * env).astype(np.float32), 0.5)
    for q, f in enumerate([523.25, 659.25, 783.99, 1046.5]):
        tone(tr["t_km"] + q * 0.05, f, 0.055, 0.5, 0.5, 6)
    fo = min(int(0.4 * SAMPLE_RATE), n)
    music[:, -fo:] *= np.linspace(1.0, 0.35, fo, dtype=np.float32)
    return np.nan_to_num(np.tanh((voice * 1.10 + music + sfx) * 0.94)).astype(np.float32)


# ---------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------
def build_static_bg():
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    d = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        d.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    d.rectangle((0, 0, WIDTH, 8), fill=GOLD_HI)
    d.text((WIDTH // 2, 20), "MOVINGDATA · CTBUH HEIGHTS · 1908 TO 2028", font=get_font(FONT_MONO, 20), fill=GOLD_HI, anchor="ma")
    f = fit_font(d, "THE WORLD'S TALLEST BUILDING RACE", FONT_BOLD, WIDTH - 70, 52, 34)
    d.text((WIDTH // 2, 52), "THE WORLD'S TALLEST BUILDING RACE", font=f, fill=TEXT_WHITE, anchor="ma")
    d.text((WIDTH // 2, 118), "EVERY RECORD HOLDER · ONE SKYLINE · TO SCALE", font=get_font(FONT_BOLD, 22), fill=TEXT_SOFT, anchor="ma")
    # Scale axis (left edge)
    f_ax = get_font(FONT_MONO, 15)
    for m in range(100, 1001, 100):
        y = int(y_of(m))
        for x in range(96, 1060, 14):
            d.line((x, y, x + 5, y), fill=(22, 30, 54))
        d.text((14, y - 8), f"{m}m" if m < 1000 else "1KM", font=f_ax, fill=TEXT_DIM)
    # Ground
    d.rectangle((0, GROUND_Y, WIDTH, GROUND_Y + 6), fill=(40, 56, 92))
    d.rectangle((0, GROUND_Y + 6, WIDTH, HEIGHT), fill=(7, 10, 20))
    d.text((WIDTH // 2, 1728), "SOURCE: CTBUH ARCHITECTURAL HEIGHT (VIA WIKIPEDIA) · JEDDAH PROGRESS AS OF 7 DEC 2026",
           font=get_font(FONT_MONO, 15), fill=TEXT_DIM, anchor="ma")
    return img


STATIC_BG = build_static_bg()
_rs = np.random.RandomState(3)
STARS = [(int(_rs.uniform(90, 1070)), int(_rs.uniform(ARENA_TOP - 10, 1300)), _rs.uniform(0, 6.28), int(_rs.choice([1, 1, 2]))) for _ in range(120)]
CLOUDS = [(_rs.uniform(0, WIDTH), _rs.uniform(560, 1250), _rs.uniform(18, 34), _rs.uniform(0.6, 1.3)) for _ in range(6)]


def draw_tower(d, key, cx, base_w, built_m, H, fill, edge, lit, t, windows=True, edge_w=2):
    tiers = PROFILES[key]
    for i, (f0, wf) in enumerate(tiers):
        f1 = tiers[i + 1][0] if i + 1 < len(tiers) else 1.0
        lo, hi = f0 * H, min(f1 * H, built_m)
        if hi <= lo:
            break
        w = max(3.0, base_w * wf)
        x0, x1 = cx - w / 2, cx + w / 2
        y0, y1 = y_of(hi), y_of(lo)
        if wf < 0.10 and i == len(tiers) - 1:
            frac = (hi - lo) / max(1e-6, (f1 - f0) * H)
            d.polygon([(x0, y1), (x1, y1), (cx, y1 - (y1 - y_of(f1 * H)) * frac)], fill=edge)
            continue
        d.rectangle((x0, y0, x1, y1), fill=fill, outline=edge, width=edge_w)
        if windows and w > 26:
            cols = max(2, int((w - 10) // 11))
            sp = (w - 10) / cols
            yy = y1 - 7
            r = 0
            while yy > y0 + 4:
                for c in range(cols):
                    hsh = (zlib.crc32(f"{key}:{r}:{c}".encode()) & 0xFF)
                    if hsh < 150:
                        on = (hsh + int(t * 2)) % 9 != 0
                        col = lit if on else blend(fill, lit, 0.25)
                        xx = x0 + 6 + c * sp
                        d.rectangle((xx, yy - 3, xx + max(2, sp * 0.45), yy), fill=col)
                yy -= 9
                r += 1


def draw_crane(d, cx, top_y, t):
    d.line((cx + 18, top_y, cx + 18, top_y - 46), fill=GOLD_LO, width=3)
    sw = 6 * math.sin(t * 3.1)
    d.line((cx - 40, top_y - 44 + sw * 0.1, cx + 70, top_y - 44 - sw * 0.1), fill=GOLD_LO, width=3)
    hx = cx - 20 + sw
    d.line((hx, top_y - 44, hx, top_y - 18), fill=(150, 150, 170), width=1)
    d.rectangle((hx - 6, top_y - 18, hx + 6, top_y - 13), fill=(160, 166, 190))
    if int(t * 3) % 2 == 0:
        d.ellipse((cx + 66, top_y - 50, cx + 74, top_y - 42), fill=CRIMSON_HI)


def draw_pill(d, cx, cy, text, col, size=24, bg=(10, 15, 30), anchor_left=False):
    f = get_font(FONT_BOLD, size)
    w = d.textbbox((0, 0), text, font=f)[2]
    x0 = cx if anchor_left else cx - w / 2 - 14
    box = (x0, cy - size * 0.75, x0 + w + 28, cy + size * 0.75)
    draw_rrect(d, box, r=int(size * 0.7), fill=bg, outline=col, width=2)
    d.text((x0 + 14, cy), text, font=f, fill=col, anchor="lm")
    return box


def draw_subtitle(d, t, text, words):
    box = (44, 190, WIDTH - 44, 256)
    draw_rrect(d, box, r=18, fill=(15, 22, 42), outline=(54, 74, 118), width=2)
    gold_kw = {"empire", "state", "crown", "burj", "kilometer", "record", "champion", "first", "full", "thirty-nine"}
    red_kw = {"froze", "seven", "broke", "rewind", "wild", "half"}
    cyan_kw = {"jeddah", "racing", "back", "2028", "finish", "five", "hundred"}
    f = get_font(FONT_BOLD, 31)
    toks = text.split()
    ws = [d.textbbox((0, 0), w + " ", font=f)[2] for w in toks]
    tot = sum(ws) - d.textbbox((0, 0), " ", font=f)[2]
    if tot > WIDTH - 120:
        f = get_font(FONT_BOLD, 25)
        ws = [d.textbbox((0, 0), w + " ", font=f)[2] for w in toks]
        tot = sum(ws) - d.textbbox((0, 0), " ", font=f)[2]
    cx = (WIDTH - tot) // 2
    cy = 205 if f.size >= 30 else 209
    for i, (w, ww) in enumerate(zip(toks, ws)):
        cw = w.lower().replace("’", "'").strip(".,:?!")
        col = GOLD_HI if cw in gold_kw else CRIMSON_HI if cw in red_kw else CYAN_HI if cw in cyan_kw else TEXT_WHITE
        d.text((cx, cy), w, font=f, fill=col)
        if i < len(words) and words[i]["t0"] <= t <= words[i]["t1"] + 0.04:
            rw = d.textbbox((0, 0), w, font=f)[2]
            d.line((cx, cy + f.size + 4, cx + rw, cy + f.size + 4), fill=GOLD_HI if col == TEXT_WHITE else col, width=3)
        cx += ww


def render_frame(t, tr, parts, shake, rec, sub_txt, sub_w):
    img = STATIC_BG.copy()
    d = ImageDraw.Draw(img)
    year = year_at(t, tr)
    speed = 1.0 + 3.0 * clamp((year_at(t + 0.2, tr) - year) / 4.0)

    # Stars, clouds, planes (always moving -> zero freeze)
    for (sx, sy, ph, sz) in STARS:
        b = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 2.3 + ph))
        c = blend((20, 28, 50), (190, 205, 240), b * 0.6)
        d.rectangle((sx, sy, sx + sz - 1, sy + sz - 1), fill=c)
    for (cx0, cy, r, sp) in CLOUDS:
        x = (cx0 + t * 22 * sp * speed) % (WIDTH + 260) - 130
        col = (17, 25, 47)
        for dx, rr in ((-r, r * 0.8), (0, r * 1.1), (r * 1.1, r * 0.75)):
            d.ellipse((x + dx - rr * 1.6, cy - rr * 0.6, x + dx + rr * 1.6, cy + rr * 0.6), fill=col)
    for k in range(2):
        px = ((t * (70 + 25 * k) * speed) + 400 * k) % (WIDTH + 100) - 50
        py = 600 + 180 * k
        d.rectangle((px, py, px + 7, py + 2), fill=(140, 150, 180))
        if int(t * 4 + k) % 2 == 0:
            d.ellipse((px - 2, py - 1, px + 2, py + 3), fill=CRIMSON_HI)

    holder, record = rec
    opening = in_open(t, tr)
    started = [b for b in BUILDINGS if height_at(b["key"], t, tr) is not None]
    focus = BUILDINGS[BIDX["jeddah"]] if opening else (started[-1] if started else BUILDINGS[0])
    # Cold-open fade: full until "rewind", gone halfway through the rewind
    t_rw, t_rwe = tr["t_rew"], tr["t_rew_end"]
    oa = 1.0 - clamp((t - t_rw) / max(0.2, 0.55 * (t_rwe - t_rw)))
    km_flash = clamp((t - tr["t_km1"] + 0.1) / 0.25)

    # 1 KM gold barrier: faint promise in the cold open, returns with "2028"
    t28 = tr["t_2028"]
    yk = int(y_of(1000))
    if opening and oa > 0:
        a = oa * (0.45 + 0.55 * km_flash)
        col = blend(BG_BOT, GOLD_HI, a)
        for x in range(96, 1000, 18):
            d.line((x, yk, x + 10, yk), fill=col, width=3)
        draw_pill(d, 250, yk - 26, "1 KM", col, 24)
    elif t >= t28 - 0.25:
        a = clamp((t - (t28 - 0.25)) / 0.3)
        col = blend(BG_BOT, GOLD_HI, a)
        for x in range(96, 1000, 18):
            d.line((x, yk, x + 10, yk), fill=col, width=3)
        if t < tr["t_km"]:
            draw_pill(d, 250, yk - 26, "1 KM", col, 24)
        else:
            draw_pill(d, 250, yk - 26, "1 KM · FIRST EVER", GOLD_HI, 24)

    # Cold-open: faint current-record line (the Burj, not yet revealed)
    if opening and oa > 0:
        yr0 = int(y_of(828))
        cc = blend(BG_BOT, GOLD_LO, 0.75 * oa)
        for x in range(96, 1040, 20):
            d.line((x, yr0, x + 12, yr0), fill=cc, width=2)
        draw_pill(d, 104, yr0 - 24, "WORLD'S TALLEST · 828 m", blend(BG_BOT, GOLD_HI, 0.85 * oa), 22, anchor_left=True)

    # Trend expectation barrier ("just a bit taller" -> shatter at "broke")
    if tr["t_taller"] - 0.1 <= t < tr["t_shatter"]:
        a = clamp((t - (tr["t_taller"] - 0.1)) / 0.35)
        ye = int(y_of(EXPECTED_NEXT))
        col = blend(BG_BOT, CYAN_HI, a * (0.75 + 0.25 * math.sin(t * 10)))
        d.rectangle((CENTER_X - 150, ye - 3, CENTER_X + 150, ye + 3), fill=blend(BG_BOT, CYAN_LO, a))
        for x in range(CENTER_X - 160, CENTER_X + 160, 16):
            d.line((x, ye, x + 9, ye), fill=col, width=3)
        draw_pill(d, CENTER_X, ye - 34, f"TREND SAYS NEXT ~ {EXPECTED_NEXT:.0f} m", col, 24)

    # Silhouettes first (dimmed champions), then centre-lane challenger
    centre_draws = []
    for b in started:
        k = b["key"]
        h = height_at(k, t, tr)
        xc, u = (float(CENTER_X), 0.0) if (opening and k == "jeddah") else x_at(k, t, tr)
        bw_full = BASE_W.get(k, 128)
        if u > 0.0:
            w = bw_full + (SIL_W - bw_full) * u
            fill = blend(CRIMSON_LO, SIL_FILL, u)
            edge = blend(GOLD_HI if holder == k else CRIMSON_HI, SIL_EDGE if holder != k else GOLD_LO, u)
            draw_tower(d, k, xc, w, h, b["H"], fill, edge, blend(GOLD_CAP, (60, 70, 100), u), t, windows=u < 0.6, edge_w=2 if holder == k else 1)
            if u > 0.8 and holder != k:
                d.text((xc, y_of(b["H"]) - 20), f"{int(b['H'])}", font=get_font(FONT_MONO, 15),
                       fill=TEXT_DIM, anchor="mm")
        else:
            centre_draws.append((b, h, xc))

    frozen_open = opening and t < tr["t_racing"]
    frozen_main = tr["t_63"] + 0.1 <= t < tr["t_woke"]
    for b, h, xc in centre_draws:
        k = b["key"]
        is_j = k == "jeddah"
        fill = CYAN_LO if is_j else CRIMSON_LO
        edge = (GOLD_HI if holder == k else (CYAN_HI if is_j else CRIMSON_HI))
        lit = CYAN_CAP if is_j else GOLD_CAP
        draw_tower(d, k, xc, BASE_W.get(k, 128), h, b["H"], fill, edge, lit, t, windows=True, edge_w=3)
        rewinding = opening and t >= t_rw
        if h < b["H"] - 1e-6 and not (is_j and (frozen_open or frozen_main or rewinding)):
            draw_crane(d, xc, y_of(h), t)

    def draw_frost(a, stalled):
        y63 = y_of(252)
        fb = blend(CYAN_LO, FROST, 0.55 * a)
        d.rectangle((CENTER_X - 92, y63 - 26, CENTER_X + 92, y63 + 70), outline=blend(BG_BOT, FROST, a), width=3)
        for k in range(14):
            ang = k * 0.45 + 0.3 + 0.15 * math.sin(t * 3 + k)
            x = CENTER_X - 86 + (k * 13) % 172
            d.line((x, y63 - 22, x + 8 * math.cos(ang), y63 - 6), fill=fb, width=2)
        draw_pill(d, CENTER_X, y63 - 60, f"STALLED {stalled} {'YR' if stalled == 1 else 'YRS'} · FLOOR 63", blend(BG_BOT, FROST, a), 26)

    def draw_ghost(top_m, base_m, alpha, label, label_col):
        gy0, gy1 = int(y_of(top_m)), int(y_of(base_m))
        col = blend(BG_BOT, CYAN_HI, alpha)
        dash_on = True
        for y in range(gy1, gy0, -12):
            if dash_on:
                prof_w = 150 * (1.0 - 0.75 * clamp((y_of(500) - y) / (1008 * PXM - 500 * PXM)))
                prof_w = max(prof_w, 36)
                d.line((CENTER_X - prof_w / 2, y, CENTER_X - prof_w / 2, y - 7), fill=col, width=3)
                d.line((CENTER_X + prof_w / 2, y, CENTER_X + prof_w / 2, y - 7), fill=col, width=3)
            dash_on = not dash_on
        d.line((CENTER_X - 8, gy0, CENTER_X + 8, gy0), fill=blend(BG_BOT, CYAN_CAP, alpha), width=3)
        if label:
            draw_pill(d, CENTER_X + 104, gy0 + 6, label, blend(BG_BOT, label_col, alpha), 24, anchor_left=True)

    # ---- Cold open: frozen stub, thaw, TODAY 500+ m, 1,008 m promise, rewind ----
    if opening:
        h_j = height_at("jeddah", t, tr) or 0.0
        if oa > 0:
            draw_ghost(1008, max(h_j, 260.0), oa * (0.40 + 0.60 * km_flash), "2028 · 1,008 m", CYAN_HI if km_flash < 1 else GOLD_HI)
        if t < tr["t_racing"] + 0.15:
            a = clamp(t / 0.12 + 0.6) * (1.0 - clamp((t - tr["t_racing"]) / 0.15))
            draw_frost(a, int(clamp(year - 2018, 0, 7)))
        elif t < t_rw:
            fl = floors_at("jeddah", h_j)
            if t >= tr["t_open500"]:
                pr = (t - tr["t_open500"]) % 1.0
                rr = 14 + 40 * pr
                d.ellipse((CENTER_X - rr, y_of(500) - rr * 0.5, CENTER_X + rr, y_of(500) + rr * 0.5),
                          outline=blend(CYAN_HI, BG_BOT, pr), width=3)
                draw_pill(d, CENTER_X + 98, y_of(500) + 30, "TODAY · 500+ m", CYAN_HI, 22, anchor_left=True)
            elif fl > 63:
                draw_pill(d, CENTER_X + 98, y_of(h_j), f"FLOOR {fl}", CYAN_HI, 22, anchor_left=True)
        else:
            # REWIND overlay: twin left-pointing triangles + scanlines
            ra = 1.0 - clamp((t - (t_rwe - 0.15)) / 0.15)
            col = blend(BG_BOT, TEXT_WHITE, ra)
            cyr = 880
            for i in range(2):
                x0 = CENTER_X - 70 + i * 44
                d.polygon([(x0, cyr), (x0 + 40, cyr - 26), (x0 + 40, cyr + 26)], fill=col)
            d.text((CENTER_X + 64, cyr), "REWIND", font=get_font(FONT_BOLD, 34), fill=col, anchor="lm")
            for i in range(6):
                yy = int(ARENA_TOP + ((t * 900 + i * 230) % (GROUND_Y - ARENA_TOP)))
                d.line((0, yy, WIDTH, yy), fill=blend(BG_BOT, (70, 90, 140), 0.6 * ra), width=2)

    # ---- Callback: Jeddah frost stall, TODAY pulse, 2028 ghost ----
    if not opening and t >= tr["t_jeddah"] - 0.05:
        if tr["t_63"] + 0.1 <= t < tr["t_woke"] + 0.15:
            a = clamp((t - tr["t_63"] - 0.1) / 0.3) * (1.0 - clamp((t - tr["t_woke"]) / 0.15))
            draw_frost(a, int(clamp(year - 2018, 0, 7)))
        h_j = height_at("jeddah", t, tr) or 0.0
        if t >= tr["t_woke"]:
            fl = floors_at("jeddah", h_j)
            if t >= tr["t_today"]:
                pr = (t - tr["t_today"]) % 1.0
                rr = 14 + 40 * pr
                d.ellipse((CENTER_X - rr, y_of(500) - rr * 0.5, CENTER_X + rr, y_of(500) + rr * 0.5),
                          outline=blend(CYAN_HI, BG_BOT, pr), width=3)
                if t < tr["t_2028"]:
                    draw_pill(d, CENTER_X + 98, y_of(500) + 30, "TODAY · 500+ m · 125 FLOORS", CYAN_HI, 22, anchor_left=True)
            elif fl > 63:
                draw_pill(d, CENTER_X + 98, y_of(h_j), f"FLOOR {fl}", CYAN_HI, 22, anchor_left=True)
        if t >= tr["ghost_keys"][0][0]:
            gh = interp_keys(tr["ghost_keys"], t)
            draw_ghost(gh, 500, 1.0, f"2028 · {int(gh):,} m" if t >= tr["t_km"] else f"{int(gh):,} m",
                       CYAN_HI if t < tr["t_km"] else GOLD_HI)

    # Crown line (record height)
    if holder is not None:
        yr = int(y_of(record))
        for x in range(96, 1040, 20):
            d.line((x, yr, x + 12, yr), fill=GOLD_LO, width=2)
        crown_txt = f"WORLD'S TALLEST · {int(record)} m"
        draw_pill(d, 104, yr - 24, crown_txt, GOLD_HI, 22, anchor_left=True)
        # small vector crown
        cx0 = 112 + d.textbbox((0, 0), crown_txt, font=get_font(FONT_BOLD, 22))[2] + 38
        d.polygon([(cx0, yr - 14), (cx0 + 6, yr - 32), (cx0 + 12, yr - 20), (cx0 + 18, yr - 34), (cx0 + 24, yr - 20),
                   (cx0 + 30, yr - 32), (cx0 + 36, yr - 14)], fill=GOLD_HI)
        if holder == "burj" and t >= tr["t_half"] - 0.05 and t < tr["t_jeddah"] + 0.3:
            draw_pill(d, CENTER_X + 28, yr + 40, "+62% · BIGGEST JUMP EVER", CRIMSON_HI, 24, anchor_left=True)

    # Scoreboard card
    draw_rrect(d, (44, 270, WIDTH - 44, 404), r=18, fill=(11, 16, 32), outline=(40, 56, 92), width=2)
    planned = year >= 2027.0
    yr_txt = f"{int(year)}"
    d.text((70, 280), "YEAR", font=get_font(FONT_MONO, 18), fill=TEXT_DIM)
    d.text((66, 298), yr_txt, font=get_font(FONT_BOLD, 80), fill=CYAN_HI if planned else GOLD_HI)
    if planned:
        d.text((72, 382), "PLANNED", font=get_font(FONT_MONO, 16), fill=CYAN_HI, anchor="lm")
    d.line((300, 288, 300, 388), fill=(40, 56, 92), width=2)
    fh = height_at(focus["key"], t, tr) or 0.0
    nm = focus["name"].upper()
    f_nm = fit_font(d, nm, FONT_BOLD, WIDTH - 44 - 330, 36, 22)
    d.text((324, 290), nm, font=f_nm, fill=CYAN_HI if focus["key"] == "jeddah" else TEXT_WHITE)
    fl = floors_at(focus["key"], fh)
    if focus["key"] == "jeddah" and t >= tr["t_2028"] - 0.10:
        gh = interp_keys(tr["ghost_keys"], t)
        stats = f"JEDDAH · TARGET {int(gh):,} m"
    else:
        stats = f"{focus['city'].upper()} · {int(fh)} m · {fl} FLOORS"
    d.text((324, 336), stats, font=get_font(FONT_BOLD, 24), fill=TEXT_SOFT)
    if holder is not None:
        hb = BUILDINGS[BIDX[holder]]
        reign = max(0, int(min(year, 2026.95)) - hb["crown_year"])
        held = "NEW RECORD" if reign == 0 else f"HELD {reign} YRS"
        if planned:
            held = f"SINCE {hb['crown_year']}"
        d.text((324, 370), f"CROWN: {hb['short']} · {held}", font=get_font(FONT_BOLD, 22), fill=GOLD_HI)
    elif opening:
        if t < tr["t_racing"]:
            st_txt, st_col = "STATUS: STALLED SINCE 2018", FROST
        elif t < tr["t_rew"]:
            st_txt, st_col = "STATUS: BUILDING AGAIN", CYAN_HI
        else:
            st_txt, st_col = "REWINDING TO 1908", TEXT_SOFT
        d.text((324, 370), st_txt, font=get_font(FONT_BOLD, 22), fill=st_col)

    # Particles
    for (x, y, col, kind, rot, sz, a) in parts:
        if y < 418:
            continue
        c = blend(BG_BOT, col, a)
        if kind == "shard":
            pts = [(x + sz * 1.6 * math.cos(rot + q * 2.1), y + sz * 1.6 * math.sin(rot + q * 2.1)) for q in range(3)]
            d.polygon(pts, fill=c)
        else:
            r = sz * (0.5 + 0.5 * a)
            d.ellipse((x - r, y - r, x + r, y + r), fill=c)

    # Comment question (YouTube-only ending)
    if t >= tr["t_question"] - 0.2:
        a = ease_out_cubic((t - tr["t_question"] + 0.2) / 0.35)
        cy = 1590 + int(30 * (1 - a))
        draw_rrect(d, (110, cy - 64, 910, cy + 64), r=32, fill=(12, 18, 36), outline=blend(BG_BOT, GOLD_HI, a), width=3)
        f_q = get_font(FONT_BOLD, 36)
        d.text((510, cy - 22), "WILL IT FINISH BY 2028?", font=f_q, fill=blend(BG_BOT, TEXT_WHITE, a), anchor="mm")
        pulse = 0.5 + 0.5 * math.sin(t * 6)
        d.text((510, cy + 30), "YES or NO · COMMENT", font=get_font(FONT_BOLD, 28), fill=blend(BG_BOT, blend(GOLD_HI, CYAN_HI, pulse), a), anchor="mm")

    draw_subtitle(d, t, sub_txt, sub_w)

    arr = np.asarray(img)
    sx, sy = shake
    if sx or sy:
        arr = np.roll(arr, (sy, sx), axis=(0, 1))
    return np.ascontiguousarray(arr)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default="", help="'auto' or comma-separated seconds for PNG keyframes")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("[exp17] Synthesizing +0% AndrewNeural voiceover...")
    voice, bw, bwords, subs, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp17] Duration {total_dur:.2f}s ({total_frames} frames)")
    tr = build_timeline(bw, bwords, total_dur)

    print("[exp17] Simulating slabs, crown steals, shards...")
    parts, shakes, records, slab_events, steal_events = simulate(total_frames, tr)
    print(f"[exp17] {len(slab_events)} slab SFX events ({len(slab_events) / total_dur:.2f}/s), {len(steal_events)} crown steals")
    print(f"[exp17] Last new element at {tr['t_question']:.2f}s -> final hold {total_dur - tr['t_question']:.2f}s (ambient motion + loop fade continue)")

    def sub_at(t):
        for s0, s1, txt, wl in subs:
            if s0 <= t <= s1:
                return txt, wl
        return subs[-1][2], subs[-1][3]

    def frame(fi):
        t = fi / FPS
        st, sw = sub_at(t)
        return render_frame(t, tr, parts[fi], shakes[fi], records[fi], st, sw)

    frame0 = frame(0)

    def final_frame(fi):
        rgb = frame(fi)
        t = fi / FPS
        a = clamp((t - (total_dur - LOOP_FADE_S)) / LOOP_FADE_S)
        if a > 0:
            rgb = (rgb.astype(np.float32) * (1 - a) + frame0.astype(np.float32) * a).astype(np.uint8)
        return rgb

    if args.qa:
        if args.qa.strip() == "auto":
            targets = [("01_t0", 0.03), ("02_frozen", tr["t_seven0"] + 0.3), ("03_open500", tr["t_km1"] + 0.25),
                       ("04_rewind", 0.5 * (tr["t_rew"] + tr["t_rew_end"])), ("05_newyork", tr["bw"][3][0] + 1.2),
                       ("06_empire", tr["bw"][4][1] - 0.2), ("07_taller", tr["t_taller"] + 0.2),
                       ("08_shatter", tr["t_shatter"] + 0.12), ("09_burj", tr["t_half"] + 0.4),
                       ("10_frost", tr["t_froze"] + 0.6), ("11_today", tr["t_today"] + 0.4), ("12_km", tr["t_first"] + 0.2),
                       ("13_question", total_dur - 0.6), ("14_last", total_dur - 1.0 / FPS)]
        else:
            targets = [(f"t{float(x):05.2f}", float(x)) for x in args.qa.split(",") if x.strip()]
        for lbl, tt in targets:
            fi = min(total_frames - 1, max(0, int(round(tt * FPS))))
            out = OUT_DIR / f"exp_tallest_qa_{lbl}.png"
            Image.fromarray(final_frame(fi)).save(out)
            print(f"  QA -> {out} (t={fi / FPS:.2f}s)")
        return

    print("[exp17] Mixing 48 kHz stereo audio...")
    audio = synthesize_mix(voice, tr, slab_events, steal_events)
    print(f"[exp17] Encoding -> {OUT_VIDEO}")
    cont = av.open(str(OUT_VIDEO), mode="w")
    vs = cont.add_stream("libx264", rate=FPS)
    vs.width, vs.height, vs.pix_fmt = WIDTH, HEIGHT, "yuv420p"
    vs.options = {"crf": "18", "preset": "medium", "profile": "high"}
    as_ = cont.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    as_.bit_rate = 192000
    for fi in range(total_frames):
        vf = av.VideoFrame.from_ndarray(final_frame(fi), format="rgb24")
        for p in vs.encode(vf):
            cont.mux(p)
        if (fi + 1) % 150 == 0:
            print(f"  {fi + 1}/{total_frames}")
    for p in vs.encode(None):
        cont.mux(p)
    pad = (-audio.shape[1]) % 1024
    if pad:
        audio = np.pad(audio, ((0, 0), (0, pad)))
    audio = audio.astype(np.float32)
    for s0 in range(0, audio.shape[1], 1024):
        af = av.AudioFrame.from_ndarray(np.ascontiguousarray(audio[:, s0:s0 + 1024]), format="fltp", layout="stereo")
        af.sample_rate = SAMPLE_RATE
        af.pts = s0
        for p in as_.encode(af):
            cont.mux(p)
    for p in as_.encode(None):
        cont.mux(p)
    cont.close()
    print(f"[exp17] DONE -> {OUT_VIDEO} ({OUT_VIDEO.stat().st_size / 1e6:.1f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
