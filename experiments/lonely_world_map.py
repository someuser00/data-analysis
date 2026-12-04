#!/usr/bin/env python3
"""
EXPERIMENTAL #11 — "Are Richer Countries Less Lonely?" (Loneliness vs. GDP world map)
(1080x1920 @ 30fps, 48 kHz stereo AAC)
Lives strictly in `experiments/` for Google Drive preview before promotion.

Data (verified, see experiments/data/loneliness_gdp_2023.csv):
  - Gallup World Poll 2023, 142 countries: % of adults who felt lonely "a lot of the day yesterday".
  - GDP per person, PPP (World Bank via Our World in Data).
Geometry: Natural Earth countries (datasets/geo-countries GeoJSON), rasterised once into id-maps and
re-projected per frame by a moving camera (Miller projection) -> one single full-screen map arena.

Story (Frame-0 motion, discrete micro-events, 1 arena, 3 semantic colours):
  Act 1  Countries ignite west->east at ~28/s (cyan = rarely lonely ... crimson = often lonely), camera sweeping.
  Act 2  Income brackets pulse on the map, bars grow: poorer = lonelier (30% -> 18%).
  Act 3  Exceptions shine GOLD and are posed as QUESTIONS (never as claims):
         Gulf (rich, lonely - migrant workers?), India + Philippines (family-first, still lonely?),
         Vietnam (least lonely on Earth), Somalia (poor, yet connected).
  Outro  Share cue "Send this to someone far from home. Who do you miss?"
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import hashlib
import json
import math
import os
import sys
import urllib.request
from pathlib import Path

import av
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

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
TTS_CACHE = OUT_DIR / "cache_lonely_tts"
GEO_CACHE = OUT_DIR / "cache_world" / "countries.geojson"
GEO_URL = "https://raw.githubusercontent.com/datasets/geo-countries/master/data/countries.geojson"
DATA_CSV = Path(__file__).resolve().parent / "data" / "loneliness_gdp_2023.csv"
OUT_VIDEO = OUT_DIR / "exp_lonely_map.mp4"

# Arena (single full-screen map window)
AX, AY, AW, AH = 0, 580, 1080, 1160

BG_TOP = (7, 10, 20)
BG_BOT = (12, 16, 32)
OCEAN = (10, 16, 34)
UNLIT = (36, 46, 74)
TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (176, 190, 218)
TEXT_DIM = (106, 122, 154)
CYAN = (40, 232, 214)
VIOLET = (126, 112, 236)
CRIMSON = (252, 52, 92)
GOLD_LO = (222, 150, 20)
GOLD_HI = (255, 214, 64)
GOLD_CAP = (255, 246, 190)

NARRATION_BEATS = [
    "Are richer countries less lonely? Gallup asked 142 countries.",
    "Mostly, yes. Poor countries: thirty percent feel lonely. Rich ones: eighteen.",
    "But Kuwait is rich, and thirty-six percent feel lonely. Maybe because so many workers live far from home?",
    "India and the Philippines are family-first. Yet twenty-five and thirty-three percent feel lonely. Why?",
    "Vietnam: just six percent. The least lonely country.",
    "Somalia is one of the poorest, yet only twelve percent. How?",
    "Send this to someone far from home. Who do you miss?",
]

# Exception groups: key -> (isos, gold start beat index, start offset, tag, label offsets (dx, dy) in px, lines)
LABELS = {  # iso: (short label, dx, dy, anchor)
    "KWT": ("KUWAIT", -34, -58, "r"),
    "BHR": ("BAHRAIN", 38, -6, "l"),
    "ARE": ("UAE", 58, 34, "l"),
    "SAU": ("SAUDI", -70, 30, "r"),
    "IND": ("INDIA", 0, 52, "c"),
    "PHL": ("PHILIPPINES", -26, 62, "r"),
    "VNM": ("VIETNAM", -40, -4, "r"),
    "SOM": ("SOMALIA", 44, 18, "l"),
}
GROUPS = [
    {"key": "gulf", "isos": ["KWT", "BHR", "ARE", "SAU"], "beat": 2, "off": 0.55,
     "tag": "TWIST 1 · RICH, YET LONELY", "note": "A MIGRANT-WORKER EFFECT?"},
    {"key": "fam", "isos": ["IND", "PHL"], "beat": 3, "off": 0.85,
     "tag": "TWIST 2 · FAMILY-FIRST, STILL LONELY", "note": "BIG FAMILIES. SO WHY?"},
    {"key": "vn", "isos": ["VNM"], "beat": 4, "off": 0.30,
     "tag": "TWIST 3 · LEAST LONELY ON EARTH", "note": None},
    {"key": "som", "isos": ["SOM"], "beat": 5, "off": 0.35,
     "tag": "TWIST 4 · POOR, YET CONNECTED", "note": None},
]
CENTER_OVERRIDE = {  # lon, lat for tidy ring / label anchors
    "KWT": (47.6, 29.3), "BHR": (50.55, 26.05), "ARE": (54.2, 23.9), "SAU": (44.0, 24.0),
    "IND": (79.0, 22.0), "PHL": (122.3, 12.6), "VNM": (106.2, 16.3), "SOM": (46.5, 5.5),
}
ISO_BY_NAME = {"Kosovo": "XKX", "Northern Cyprus": "NCY"}
THRESH = [5000.0, 15000.0, 40000.0]
BRACKET_NAMES = ["UNDER $5K", "$5K – $15K", "$15K – $40K", "OVER $40K"]
BRACKET_SHORT = ["<$5K", "$5–15K", "$15–40K", ">$40K"]

# ---------------------------------------------------------------------------
# Fonts + tiny helpers
# ---------------------------------------------------------------------------
def _pick_font(cands):
    for p in cands:
        if os.path.exists(p):
            return p
    return cands[0]


FONT_BOLD = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
])
_fcache: dict = {}


def get_font(path, size):
    if (path, size) not in _fcache:
        _fcache[(path, size)] = ImageFont.truetype(path, size)
    return _fcache[(path, size)]


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def smooth(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def ease_out_cubic(u):
    u = clamp(u)
    return 1.0 - (1.0 - u) ** 3


def blend(c1, c2, a):
    a = clamp(a)
    return tuple(int(c1[i] + (c2[i] - c1[i]) * a) for i in range(3))


def draw_rrect(draw, box, r, fill=None, outline=None, width=1):
    x0, y0, x1, y1 = [int(v) for v in box]
    if x1 <= x0 or y1 <= y0:
        return
    r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=max(1, r), fill=fill, outline=outline, width=width)


def text_w(draw, text, font):
    b = draw.textbbox((0, 0), text, font=font)
    return b[2] - b[0]


def fit_font(draw, text, max_w, size, min_size=22):
    while size > min_size and text_w(draw, text, get_font(FONT_BOLD, size)) > max_w:
        size -= 2
    return get_font(FONT_BOLD, size)


def outline_text(draw, xy, text, font, fill, stroke=4, anchor="la"):
    draw.text(xy, text, font=font, fill=fill, stroke_width=stroke, stroke_fill=(6, 9, 18), anchor=anchor)


LONELY_MIN, LONELY_MAX = 6.0, 45.0


def lonely_color_arr(v):
    """Vectorised cyan -> violet -> crimson gradient for loneliness %."""
    tt = np.clip((np.asarray(v, dtype=np.float64) - LONELY_MIN) / (LONELY_MAX - LONELY_MIN), 0, 1)
    stops = [0.0, 0.42, 1.0]
    out = np.zeros(tt.shape + (3,), dtype=np.float64)
    for ch in range(3):
        out[..., ch] = np.interp(tt, stops, [CYAN[ch], VIOLET[ch], CRIMSON[ch]])
    return out


def lonely_color(v):
    c = lonely_color_arr(np.array([v]))[0]
    return (int(c[0]), int(c[1]), int(c[2]))


# ---------------------------------------------------------------------------
# Data + geometry
# ---------------------------------------------------------------------------
def load_data():
    rows = {}
    with open(DATA_CSV, newline="", encoding="utf-8") as f:
        lines = [ln for ln in f if not ln.startswith("#")]
    for r in csv.DictReader(lines):
        gdp = float(r["gdp_ppp"]) if r["gdp_ppp"].strip() else float("nan")
        rows[r["iso3"]] = {"country": r["country"], "lonely": float(r["lonely_pct"]), "gdp": gdp}
    return rows


def fit_trend(rows):
    xs = np.array([math.log10(r["gdp"]) for r in rows.values() if not math.isnan(r["gdp"])])
    ys = np.array([r["lonely"] for r in rows.values() if not math.isnan(r["gdp"])])
    slope, icpt = np.polyfit(xs, ys, 1)
    return slope, icpt


def my_proj(lat_deg):
    """Miller cylindrical y (units of radians-equivalent)."""
    return 1.25 * np.log(np.tan(np.pi / 4 + 0.4 * np.radians(lat_deg)))


Y_TOP = float(my_proj(80.0))
Y_BOT = float(my_proj(-56.0))
MIPS = [290.0, 575.0, 1150.0]  # px per Miller unit


def load_geo():
    if not GEO_CACHE.exists() or GEO_CACHE.stat().st_size < 1_000_000:
        GEO_CACHE.parent.mkdir(parents=True, exist_ok=True)
        print("[geo] downloading countries.geojson ...")
        urllib.request.urlretrieve(GEO_URL, GEO_CACHE)
    return json.loads(GEO_CACHE.read_text(encoding="utf-8"))["features"]


def ring_area(ring):
    x, y = ring[:, 0], ring[:, 1]
    return 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def ring_centroid(ring):
    x, y = ring[:, 0], ring[:, 1]
    cr = x * np.roll(y, -1) - np.roll(x, -1) * y
    a = cr.sum() / 2.0
    if abs(a) < 1e-9:
        return float(x.mean()), float(y.mean())
    return float(((x + np.roll(x, -1)) * cr).sum() / (6 * a)), float(((y + np.roll(y, -1)) * cr).sum() / (6 * a))


class World:
    def __init__(self, data):
        feats = load_geo()
        self.names, self.isos, self.cent = [None], [None], [None]
        polys = []
        for fi, f in enumerate(feats):
            p = f["properties"]
            iso = p.get("ISO3166-1-Alpha-3", "-99")
            if iso in ("-99", "", None):
                iso = ISO_BY_NAME.get(p["name"], "-99")
            if iso == "ATA":
                self.names.append(p["name"]); self.isos.append(iso); self.cent.append(None)
                continue
            geo = f["geometry"]
            rings = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
            idx = len(self.names)
            self.names.append(p["name"]); self.isos.append(iso)
            best, best_a = None, -1.0
            for poly in rings:
                ext = np.asarray(poly[0], dtype=np.float64)[:, :2]
                a = ring_area(ext)
                polys.append((a, idx, ext))
                if a > best_a:
                    best_a, best = a, ext
            self.cent.append(ring_centroid(best))
        for iso, (lo, la) in CENTER_OVERRIDE.items():
            if iso in self.isos:
                self.cent[self.isos.index(iso)] = (lo, la)
        self.n = len(self.names)
        self.iso_id = {iso: i for i, iso in enumerate(self.isos) if iso and iso != "-99"}
        polys.sort(key=lambda z: -z[0])
        self.rasters = {}
        for S in MIPS:
            W_, H_ = int(2 * math.pi * S), int((Y_TOP - Y_BOT) * S)
            img = Image.new("I", (W_, H_), 0)
            dr = ImageDraw.Draw(img)
            for _a, idx, ring in polys:
                px = (np.radians(ring[:, 0]) + math.pi) * S
                py = (Y_TOP - my_proj(ring[:, 1])) * S
                pts = list(zip(px.tolist(), py.tolist()))
                if len(pts) >= 3:
                    dr.polygon(pts, fill=idx)
            self.rasters[S] = np.asarray(img).astype(np.int16)
            print(f"[geo] raster S={S:.0f} {W_}x{H_}")
        # per-id data arrays
        self.lonely = np.full(self.n, np.nan)
        self.gdp = np.full(self.n, np.nan)
        for iso, r in data.items():
            if iso in self.iso_id:
                i = self.iso_id[iso]
                self.lonely[i] = r["lonely"]
                self.gdp[i] = r["gdp"]
            else:
                print(f"  [warn] no geometry for {iso} {r['country']}")
        self.has = ~np.isnan(self.lonely)
        self.bucket = np.full(self.n, -1)
        for i in range(self.n):
            if self.has[i] and not np.isnan(self.gdp[i]):
                self.bucket[i] = int(np.searchsorted(THRESH, self.gdp[i], side="right"))
        self.base_col = np.zeros((self.n, 3))
        self.base_col[self.has] = lonely_color_arr(self.lonely[self.has])


# ---------------------------------------------------------------------------
# TTS + voice track
# ---------------------------------------------------------------------------
async def _tts_save(text: str, out_mp3: Path) -> None:
    tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
    for attempt in range(5):
        try:
            tmp_mp3.unlink(missing_ok=True)
            comm = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE)
            await comm.save(str(tmp_mp3))
            if tmp_mp3.exists() and tmp_mp3.stat().st_size > 500:
                tmp_mp3.replace(out_mp3)
                return
        except Exception as exc:
            if attempt == 4:
                raise
            print(f"  [tts retry {attempt + 1}/4] {exc}")
            await asyncio.sleep(1.2 * (attempt + 1))


def decode_audio_48k_stereo(path: Path) -> np.ndarray:
    container = av.open(str(path))
    resampler = av.AudioResampler(format="fltp", layout="stereo", rate=SAMPLE_RATE)
    chunks = []
    for frame in container.decode(audio=0):
        for rf in resampler.resample(frame):
            chunks.append(rf.to_ndarray())
    for rf in resampler.resample(None):
        chunks.append(rf.to_ndarray())
    container.close()
    if not chunks:
        return np.zeros((2, 0), dtype=np.float32)
    arr = np.concatenate(chunks, axis=1).astype(np.float32)
    mono = np.abs(arr).max(axis=0)
    nz = np.where(mono > 0.008)[0]
    if len(nz) > 0:
        s0 = max(0, int(nz[0]) - int(0.08 * SAMPLE_RATE))
        s1 = min(arr.shape[1], int(nz[-1]) + int(0.12 * SAMPLE_RATE))
        arr = arr[:, s0:s1]
    fade_n = min(int(0.025 * SAMPLE_RATE), arr.shape[1] // 4)
    if fade_n > 1:
        fade = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32))
        arr[:, :fade_n] *= fade
        arr[:, -fade_n:] *= fade[::-1]
    return arr


def build_voice_and_subtitles():
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips = []
    for idx, txt in enumerate(NARRATION_BEATS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"lbeat_{idx}_{h}.mp3"
        if not mp3_path.exists() or mp3_path.stat().st_size < 500:
            asyncio.run(_tts_save(txt, mp3_path))
        clips.append(decode_audio_48k_stereo(mp3_path))

    lead_in, inter_gap, tail_pad = 0.24, 0.50, 0.55
    beat_windows = []
    cursor = lead_in
    for clip in clips:
        dur = clip.shape[1] / SAMPLE_RATE
        beat_windows.append((cursor, cursor + dur))
        cursor += dur + inter_gap
    total_dur = beat_windows[-1][1] + tail_pad
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))
    voice = np.zeros((2, total_samples), dtype=np.float32)
    subtitles = []
    for (t0, t1), clip, txt in zip(beat_windows, clips, NARRATION_BEATS):
        i0 = int(round(t0 * SAMPLE_RATE))
        i1 = min(total_samples, i0 + clip.shape[1])
        voice[:, i0:i1] += clip[:, : i1 - i0]
        words = txt.split()
        chunks, cur_w = [], []
        for w in words:
            cur_w.append(w)
            if len(cur_w) >= 5 or (len(cur_w) >= 3 and w.endswith((",", ".", ":", "—", "?"))):
                chunks.append(" ".join(cur_w)); cur_w = []
        if cur_w:
            if chunks and len(cur_w) <= 2:
                chunks[-1] = chunks[-1] + " " + " ".join(cur_w)
            else:
                chunks.append(" ".join(cur_w))
        total_chars = max(1, sum(len(c) for c in chunks))
        sc = t0
        for ch in chunks:
            cdur = (t1 - t0) * (len(ch) / total_chars)
            subtitles.append((sc, sc + cdur, ch))
            sc += cdur
    bridged = []
    for idx, (s0, _s1, txt) in enumerate(subtitles):
        start_t = 0.0 if idx == 0 else s0
        end_t = subtitles[idx + 1][0] if idx + 1 < len(subtitles) else total_dur
        bridged.append((start_t, end_t, txt))
    return voice, beat_windows, bridged, total_dur


# ---------------------------------------------------------------------------
# Timeline (everything keyed to the narration beats)
# ---------------------------------------------------------------------------
class Timeline:
    def __init__(self, world: World, bw, total_dur):
        self.w = world
        b = bw
        self.bw = bw
        self.total = total_dur
        self.T_s = b[1][0] + 1.0                       # sweep ends as "Poor countries" begins
        self.step_t = [b[1][0] + 1.05, b[1][0] + 2.35, b[1][0] + 3.15, max(b[1][0] + 4.0, b[1][1] - 1.15)]
        self.income_end = b[1][1] + 0.55
        self.gstart = {g["key"]: b[g["beat"]][0] + g["off"] for g in GROUPS}
        # ignition schedule: west -> east, uniform pop rate
        ids = [i for i in range(world.n) if world.has[i] and world.cent[i] is not None]
        ids.sort(key=lambda i: world.cent[i][0])
        self.order = ids
        n = len(ids)
        self.ign = np.full(world.n, 1e9)
        ts = np.linspace(-1.0, self.T_s, n)
        for r, i in enumerate(ids):
            self.ign[i] = ts[r]
        self.n_data = n
        lon_sorted = np.array([world.cent[i][0] for i in ids])
        # lit-front camera path (smoothed)
        grid = np.arange(0.0, self.T_s + 1.0, 1.0 / FPS)
        front = np.interp(grid, ts, lon_sorted)
        k = int(0.5 * FPS)
        ker = np.exp(-0.5 * (np.arange(-3 * k, 3 * k + 1) / k) ** 2)
        ker /= ker.sum()
        pad = np.concatenate([np.full(3 * k, front[0]), front, np.full(3 * k, front[-1])])
        self.front = np.convolve(pad, ker, mode="valid")[: len(grid)]
        self.front_grid = grid
        # camera keyframes after the sweep: (t, lon, y, s)
        def kf(lon, lat, width):
            return (lon, float(my_proj(lat)), AW / math.radians(width))
        W = (8.0, -0.93, 178.0)
        G = kf(52.0, 19.5, 62.0)
        S = kf(94.0, 18.0, 70.0)
        V1 = kf(82.0, 17.0, 100.0)
        V2 = kf(72.0, 17.0, 100.0)
        O = (24.0, float(my_proj(28.0)), 300.0)
        self.start_cam = (self._front_lon(self.T_s), 0.30, AW / math.radians(118.0))
        self.keys = [
            (self.T_s, *self.start_cam),
            (self.T_s + 1.1, *W),
            (b[1][1] - 0.15, *W),
            (b[2][0] + 0.95, *G),
            (b[3][0] - 0.75, *G),
            (b[3][0] + 0.55, *S),
            (b[4][0] - 0.70, *S),
            (b[4][0] + 0.60, *V1),
            (b[5][0] - 0.50, *V1),
            (b[5][0] + 0.90, *V2),
            (b[6][0] - 0.35, *V2),
            (b[6][0] + 1.45, *O),
            (total_dur + 1.0, *O),
        ]

    def _front_lon(self, t):
        return float(np.interp(t, self.front_grid, self.front))

    def camera(self, t):
        """Return (lon_deg, y_units, scale px/unit)."""
        if t <= self.T_s:
            lon = self._front_lon(t)
            base = (lon, 0.30, AW / math.radians(118.0))
        else:
            base = None
            ks = self.keys
            for (t0, *p0), (t1, *p1) in zip(ks[:-1], ks[1:]):
                if t0 <= t <= t1:
                    u = smooth((t - t0) / max(1e-6, t1 - t0)) if t1 > t0 else 1.0
                    lon = p0[0] + (p1[0] - p0[0]) * u
                    y = p0[1] + (p1[1] - p0[1]) * u
                    s = math.exp(math.log(p0[2]) + (math.log(p1[2]) - math.log(p0[2])) * u)
                    base = (lon, y, s)
                    break
            if base is None:
                base = tuple(ks[-1][1:])
        lon, y, s = base
        s *= 1.0 + 0.012 * math.sin(t * 1.3)          # gentle breathing zoom so the map never feels frozen
        lon += 0.6 * math.sin(t * 0.7) * (180.0 / (math.pi * s)) * 12
        return lon, y, s

    # ---- state helpers
    def card_mode(self, t):
        b = self.bw
        if t < self.T_s + 0.15:
            return "count"
        if t < self.gstart["gulf"] - 0.35:
            return "income"
        for g in GROUPS:
            pass
        if t >= b[6][0] - 0.1:
            return "share"
        cur = None
        for g in GROUPS:
            if t >= self.gstart[g["key"]] - 0.35:
                cur = g
        return ("twist", cur)

    def current_group(self, t):
        cur = None
        for g in GROUPS:
            if t >= self.gstart[g["key"]]:
                cur = g
        return cur

    def income_step(self, t):
        """Index of active bracket (0..3) or -1."""
        if t < self.step_t[0] or t > self.income_end:
            return -1
        st = -1
        for i, ts in enumerate(self.step_t):
            if t >= ts:
                st = i
        return st


# ---------------------------------------------------------------------------
# Map renderer
# ---------------------------------------------------------------------------
UU = np.arange(AW, dtype=np.float64)[None, :]
VV = np.arange(AH, dtype=np.float64)[:, None]


def sample_ids(world: World, cam):
    lon, cy, s = cam
    S = next((m for m in MIPS if m >= s), MIPS[-1])
    ras = world.rasters[S]
    cxr = math.radians(lon)
    xu = cxr + (UU - AW / 2) / s
    yu = cy - (VV - AH / 2) / s
    px = ((xu + math.pi) * S).astype(np.int32)
    py = ((Y_TOP - yu) * S).astype(np.int32)
    ok = (px >= 0) & (px < ras.shape[1]) & (py >= 0) & (py < ras.shape[0])
    px = np.clip(px, 0, ras.shape[1] - 1)
    py = np.clip(py, 0, ras.shape[0] - 1)
    ids = ras[py, px]
    ids = np.where(ok, ids, 0).astype(np.int16)
    return ids


def to_screen(cam, lon, lat):
    clon, cy, s = cam
    sx = AW / 2 + (math.radians(lon) - math.radians(clon)) * s
    sy = AH / 2 - (float(my_proj(lat)) - cy) * s
    return sx, sy


def edge_masks(ids):
    d_l = np.zeros(ids.shape, dtype=bool)
    d_u = np.zeros(ids.shape, dtype=bool)
    d_r = np.zeros(ids.shape, dtype=bool)
    d_d = np.zeros(ids.shape, dtype=bool)
    d_l[:, 1:] = ids[:, 1:] != ids[:, :-1]
    d_u[1:, :] = ids[1:, :] != ids[:-1, :]
    d_r[:, :-1] = ids[:, :-1] != ids[:, 1:]
    d_d[:-1, :] = ids[:-1, :] != ids[1:, :]
    return d_l | d_u, d_l | d_u | d_r | d_d


def country_state(world: World, tl: Timeline, t: float, trend):
    """Return (colors[N,3] float, hl_white[N] bool, hl_gold[N] bool)."""
    n = world.n
    lit = t >= tl.ign
    a_flash = np.clip(1.0 - (t - tl.ign) / 0.42, 0, 1) ** 1.6
    a_flash = np.where(lit & world.has, a_flash, 0.0)
    col = np.where((lit & world.has)[:, None], world.base_col, np.array(UNLIT, dtype=np.float64)[None, :])
    col = col * (1 - 0.82 * a_flash[:, None]) + 255.0 * 0.82 * a_flash[:, None]

    dim = np.ones(n)
    hl_white = np.zeros(n, dtype=bool)
    hl_gold = np.zeros(n, dtype=bool)

    # Act 2: income bracket spotlight
    st = tl.income_step(t)
    if st >= 0:
        in_br = world.bucket == st
        fade_in = smooth((t - tl.step_t[st]) / 0.30)
        dim = np.where(in_br, 1.0, 1.0 - 0.50 * fade_in)
        hl_white = in_br
        # fade the whole dimming out as the income act ends
        end_f = smooth((t - (tl.income_end - 0.45)) / 0.45)
        dim = dim + (1.0 - dim) * end_f
        hl_white = hl_white & (end_f < 0.5)

    # Act 3: gold exceptions
    cur = tl.current_group(t)
    if cur is not None:
        gate = smooth((t - tl.gstart["gulf"]) / 0.6)
        dim_act3 = np.where(world.has, 1.0 - 0.60 * gate, 1.0 - 0.45 * gate)
        dim = np.minimum(dim, dim_act3) if st < 0 else dim * 1.0
        if st >= 0:
            dim = dim_act3
        for g in GROUPS:
            gs = tl.gstart[g["key"]]
            if t < gs:
                continue
            u = smooth((t - gs) / 0.45)
            for iso in g["isos"]:
                i = world.iso_id.get(iso)
                if i is None:
                    continue
                shimmer = 0.5 + 0.5 * math.sin(6.0 * t + i * 1.7)
                gold = np.array(blend(GOLD_LO, GOLD_HI, shimmer), dtype=np.float64)
                glow_flash = max(0.0, 1.0 - (t - gs) / 0.5)
                gold = gold * (1 - 0.7 * glow_flash) + 255.0 * 0.7 * glow_flash
                col[i] = col[i] * (1 - u) + gold * u
                is_cur = g["key"] == cur["key"]
                dim[i] = (1.0 if is_cur else 0.82)
                if is_cur:
                    hl_gold[i] = True
    out = col * dim[:, None]
    out[0] = OCEAN
    return np.clip(out, 0, 255).astype(np.uint8), hl_white, hl_gold


def render_arena(world, tl, t, trend):
    cam = tl.camera(t)
    ids = sample_ids(world, cam)
    cols, hl_w, hl_g = country_state(world, tl, t, trend)
    rgb = cols[ids]
    b1, b4 = edge_masks(ids)
    land = ids != 0
    rgb[b1 & land] = (rgb[b1 & land] * 0.42).astype(np.uint8)
    if hl_w.any():
        hp = hl_w[ids]
        rim = b4 & hp
        rim = rim | np.roll(rim, 1, axis=1) & hp
        rgb[rim] = (245, 250, 255)
    if hl_g.any():
        hp = hl_g[ids]
        rim = b4 & hp
        rim = rim | np.roll(rim, 1, axis=0) & hp
        rgb[rim] = GOLD_CAP
    img = Image.fromarray(rgb, "RGB").filter(ImageFilter.GaussianBlur(0.55))
    return img, cam


# ---------------------------------------------------------------------------
# Overlays (rings, sparkles, labels), card, bars, subtitles
# ---------------------------------------------------------------------------
def hash01(*vals):
    h = hashlib.md5("|".join(str(v) for v in vals).encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


def draw_overlays(arena: Image.Image, world, tl, t, cam):
    ov = Image.new("RGBA", arena.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # ignition pop rings (Act 1)
    if t < tl.T_s + 0.6:
        for i in tl.order:
            dt = t - tl.ign[i]
            if 0 <= dt < 0.38:
                u = dt / 0.38
                sx, sy = to_screen(cam, *world.cent[i])
                if -40 < sx < AW + 40 and -40 < sy < AH + 40:
                    r = 5 + 30 * ease_out_cubic(u)
                    col = tuple(int(c) for c in world.base_col[i])
                    d.ellipse((sx - r, sy - r, sx + r, sy + r), outline=col + (int(190 * (1 - u)),), width=3)
    # gold exception rings + twinkles
    for g in GROUPS:
        gs = tl.gstart[g["key"]]
        if t < gs:
            continue
        cur = tl.current_group(t)
        is_cur = cur is not None and cur["key"] == g["key"]
        for iso in g["isos"]:
            i = world.iso_id.get(iso)
            if i is None:
                continue
            sx, sy = to_screen(cam, *world.cent[i])
            if not (-60 < sx < AW + 60 and -60 < sy < AH + 60):
                continue
            span = 0.85
            for k in range(2 if is_cur else 1):
                ph = ((t - gs) / span + k * 0.5 + hash01(iso) * 0.2) % 1.0
                r = 14 + 74 * ease_out_cubic(ph)
                a = int((230 if is_cur else 120) * (1 - ph))
                d.ellipse((sx - r, sy - r, sx + r, sy + r), outline=(255, 214, 64, a), width=4 if is_cur else 2)
            # core marker
            core = 8 + 2.5 * math.sin(t * 9 + i)
            d.ellipse((sx - core, sy - core, sx + core, sy + core), fill=(255, 246, 190, 235 if is_cur else 150))
            for k in range(4 if is_cur else 1):
                ph = (t * 1.7 + hash01(iso, k)) % 1.0
                ang = hash01(iso, k, "a") * math.tau
                rr = 22 + 52 * hash01(iso, k, "r")
                tx, ty = sx + math.cos(ang) * rr, sy + math.sin(ang) * rr
                sz = 3 + 7 * math.sin(math.pi * ph)
                a = int(255 * math.sin(math.pi * ph))
                d.line((tx - sz, ty, tx + sz, ty), fill=(255, 246, 200, a), width=2)
                d.line((tx, ty - sz, tx, ty + sz), fill=(255, 246, 200, a), width=2)
    arena = Image.alpha_composite(arena.convert("RGBA"), ov).convert("RGB")
    return arena


def draw_map_labels(img: Image.Image, world, tl, t, cam):
    cur = tl.current_group(t)
    if cur is None:
        return
    gs = tl.gstart[cur["key"]]
    fade = clamp((t - gs - 0.2) / 0.3)
    if fade <= 0:
        return
    d = ImageDraw.Draw(img)
    f = get_font(FONT_BOLD, 28)
    for iso in cur["isos"]:
        i = world.iso_id.get(iso)
        if i is None or iso not in LABELS:
            continue
        name, dx, dy, anchor = LABELS[iso]
        sx, sy = to_screen(cam, *world.cent[i])
        txt = f"{name} {int(world.lonely[i])}%"
        a = {"r": "rm", "l": "lm", "c": "mm"}[anchor]
        col = blend((20, 28, 48), GOLD_CAP, fade)
        outline_text(d, (AX + sx + dx, AY + sy + dy), txt, f, col, stroke=4, anchor=a)


def lonely_expected(trend, gdp):
    slope, icpt = trend
    return icpt + slope * math.log10(gdp)


def draw_header(draw):
    f1 = get_font(FONT_BOLD, 60)
    draw.text((WIDTH // 2, 42), "LONELINESS vs WEALTH", font=f1, fill=TEXT_WHITE, anchor="ma")
    f2 = get_font(FONT_BOLD, 26)
    draw.text((WIDTH // 2, 116), "% of adults who felt lonely a lot yesterday · Gallup 2023", font=f2, fill=TEXT_SOFT, anchor="ma")
    # gradient legend
    x0, x1, y0, y1 = 200, 880, 166, 188
    for x in range(x0, x1):
        v = LONELY_MIN + (LONELY_MAX - LONELY_MIN) * (x - x0) / (x1 - x0)
        draw.line((x, y0, x, y1), fill=lonely_color(v))
    draw_rrect(draw, (x0 - 1, y0 - 1, x1 + 1, y1 + 1), 6, outline=(70, 90, 132), width=2)
    fl = get_font(FONT_BOLD, 22)
    draw.text((x0, y1 + 8), "LESS LONELY", font=fl, fill=CYAN, anchor="la")
    draw.text((x1, y1 + 8), "MORE LONELY", font=fl, fill=(255, 110, 140), anchor="ra")


def draw_subtitle_pill(draw, text):
    box = (44, 262, WIDTH - 44, 330)
    draw_rrect(draw, box, r=18, fill=(16, 24, 44), outline=(54, 74, 118), width=2)
    f_sub = get_font(FONT_BOLD, 30)
    words = text.split()
    gold_kw = {"percent", "thirty", "eighteen", "six", "twelve", "thirty-six", "twenty-five", "thirty-three", "why?", "how?", "142", "mostly,"}
    red_kw = {"lonely", "lonely?", "far", "miss?", "miss", "poor", "poorest,"}
    cyan_kw = {"least", "rich", "richer"}
    ww = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in words]
    trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
    total = sum(ww) - trim
    if total > WIDTH - 124:
        f_sub = get_font(FONT_BOLD, 25)
        ww = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in words]
        trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
        total = sum(ww) - trim
    cx, cy = (WIDTH - total) // 2, 281
    for w, wd in zip(words, ww):
        c = w.lower().strip(".:—!")
        col = TEXT_WHITE
        if c in gold_kw:
            col = GOLD_HI
        elif c in red_kw:
            col = (255, 110, 140)
        elif c in cyan_kw:
            col = CYAN
        draw.text((cx, cy), w, font=f_sub, fill=col)
        cx += wd


CARD = (44, 346, WIDTH - 44, 566)


def draw_card(base: Image.Image, world, tl, t, trend, data):
    d = ImageDraw.Draw(base)
    x0, y0, x1, y1 = CARD
    mode = tl.card_mode(t)
    border = (58, 80, 128)
    if isinstance(mode, tuple):
        border = (255, 200, 60)
    elif mode == "share":
        border = CYAN
    draw_rrect(d, CARD, 22, fill=(14, 20, 38), outline=border, width=3)
    fs = lambda s: get_font(FONT_BOLD, s)

    if mode == "count":
        n_lit = int(np.sum((t >= tl.ign) & world.has))
        d.text((x0 + 28, y0 + 22), "COUNTRIES MAPPED", font=fs(26), fill=TEXT_SOFT)
        d.text((x0 + 28, y0 + 56), f"{n_lit}", font=fs(124), fill=TEXT_WHITE)
        wnum = text_w(d, f"{n_lit}", fs(124))
        d.text((x0 + 40 + wnum, y0 + 128), f"/ {tl.n_data}", font=fs(52), fill=TEXT_DIM)
        q = ["“Did you feel lonely", "a lot of the day", "yesterday?”"]
        for k, ln in enumerate(q):
            d.text((x0 + 540, y0 + 40 + k * 44), ln, font=fs(36), fill=GOLD_HI if k == 2 else TEXT_WHITE)
        return

    if mode == "income":
        st = tl.income_step(t)
        if st < 0:
            d.text((x0 + 28, y0 + 24), "DOES INCOME FIX LONELINESS?", font=fs(34), fill=TEXT_SOFT)
            d.text((x0 + 28, y0 + 80), "RICHER = LESS", font=fs(82), fill=TEXT_WHITE)
            d.text((x0 + 28, y0 + 150), "LONELY?", font=fs(56), fill=GOLD_HI)
        else:
            avg = float(np.mean(world.lonely[world.bucket == st]))
            cnt = int(np.sum(world.bucket == st))
            d.text((x0 + 28, y0 + 20), "INCOME PER PERSON", font=fs(26), fill=TEXT_SOFT)
            d.text((x0 + 28, y0 + 56), BRACKET_NAMES[st], font=fit_font(d, BRACKET_NAMES[st], 520, 72), fill=TEXT_WHITE)
            d.text((x0 + 28, y0 + 150), f"{cnt} COUNTRIES", font=fs(30), fill=TEXT_DIM)
            c = lonely_color(avg)
            d.text((x1 - 28, y0 + 14), f"{round(avg)}%", font=fs(128), fill=c, anchor="ra")
            d.text((x1 - 28, y0 + 150), "FELT LONELY", font=fs(32), fill=TEXT_SOFT, anchor="ra")
        return

    if mode == "share":
        u = smooth((t - (tl.bw[6][0] - 0.1)) / 0.35)
        d.text((WIDTH // 2, y0 + 26), "WHO DO YOU MISS?", font=fs(78), fill=blend(border, TEXT_WHITE, 0.4 + 0.2 * math.sin(t * 5)), anchor="ma")
        d.text((WIDTH // 2, y0 + 128), "SEND THIS TO SOMEONE FAR FROM HOME", font=fit_font(d, "SEND THIS TO SOMEONE FAR FROM HOME", 940, 40), fill=GOLD_HI, anchor="ma")
        d.text((WIDTH // 2, y0 + 178), "Twists: Gulf · India · Philippines · Vietnam · Somalia", font=fs(24), fill=TEXT_DIM, anchor="ma")
        return

    # twist card
    g = mode[1]
    if g is None:
        return
    chip = g["tag"]
    fc = fs(26)
    cw = text_w(d, chip, fc) + 36
    draw_rrect(d, (x0 + 24, y0 + 18, x0 + 24 + cw, y0 + 58), 12, fill=GOLD_HI)
    d.text((x0 + 42, y0 + 24), chip, font=fc, fill=(24, 18, 6))
    names = []
    for iso in g["isos"]:
        i = world.iso_id.get(iso)
        names.append((LABELS[iso][0], int(world.lonely[i]), world.gdp[i]))
    if g["key"] == "gulf":
        l1 = f"{names[0][0]} {names[0][1]}% · {names[1][0]} {names[1][1]}%"
        l2 = f"{names[2][0]} {names[2][1]}% · {names[3][0]} {names[3][1]}%"
        exp_avg = np.mean([lonely_expected(trend, n[2]) for n in names])
        l3 = f"EXPECTED AT THEIR INCOME: ~{round(exp_avg)}%"
        d.text((x0 + 28, y0 + 68), l1, font=fit_font(d, l1, 800, 48), fill=TEXT_WHITE)
        d.text((x0 + 28, y0 + 120), l2, font=fit_font(d, l2, 800, 48), fill=TEXT_WHITE)
        d.text((x0 + 28, y0 + 178), l3, font=fs(26), fill=TEXT_SOFT)
    elif g["key"] == "fam":
        d.text((x0 + 28, y0 + 72), f"{names[0][0]} {names[0][1]}%", font=fs(52), fill=TEXT_WHITE)
        d.text((x0 + 28, y0 + 132), f"{names[1][0]} {names[1][1]}%", font=fs(52), fill=TEXT_WHITE)
        d.text((x0 + 560, y0 + 88), "BIG FAMILIES.", font=fs(38), fill=GOLD_HI)
        d.text((x0 + 560, y0 + 138), "SO WHY?", font=fs(52), fill=TEXT_WHITE)
    else:
        nm, v, gdp = names[0]
        d.text((x0 + 28, y0 + 66), f"{nm} {v}%", font=fs(84), fill=TEXT_WHITE)
        exp = lonely_expected(trend, gdp)
        l3 = f"EXPECTED AT ${gdp/1000:.1f}K INCOME: ~{round(exp)}%"
        d.text((x0 + 28, y0 + 168), l3, font=fs(28), fill=TEXT_SOFT)
    # pulsing "?" (right side, clear of Reels icons)
    pulse = 0.5 + 0.5 * math.sin(t * 6.5)
    r = 44 + 4 * pulse
    cx, cy = x1 - 96, y0 + 112
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=blend((60, 44, 6), GOLD_HI, 0.7 + 0.3 * pulse))
    d.text((cx, cy - 2), "?", font=fs(70), fill=(24, 18, 6), anchor="mm")


def draw_income_bars(base: Image.Image, world, tl, t):
    """Four bars under the world map (Act 2). Shrinks away as the Gulf camera move begins."""
    if t < tl.step_t[0] - 0.2:
        return
    d = ImageDraw.Draw(base)
    vanish = 1.0 - smooth((t - (tl.income_end - 0.05)) / 0.5)
    if vanish <= 0:
        return
    bar_w, gap = 200, 40
    x0 = (WIDTH - (4 * bar_w + 3 * gap)) // 2
    base_y = 1690
    px_per = 11.0
    fs = lambda s: get_font(FONT_BOLD, s)
    d.line((x0 - 10, base_y, x0 + 4 * bar_w + 3 * gap + 10, base_y), fill=(70, 90, 132), width=3)
    st = tl.income_step(t)
    for k in range(4):
        grow = ease_out_cubic((t - tl.step_t[k]) / 0.55)
        if grow <= 0:
            d.text((x0 + k * (bar_w + gap) + bar_w // 2, base_y + 10), BRACKET_SHORT[k], font=fs(30), fill=TEXT_DIM, anchor="ma")
            continue
        avg = float(np.mean(world.lonely[world.bucket == k]))
        h = avg * px_per * grow * vanish
        bx0 = x0 + k * (bar_w + gap)
        col = lonely_color(avg)
        active = k == st
        draw_rrect(d, (bx0, base_y - h, bx0 + bar_w, base_y), 10, fill=col, outline=(255, 255, 255) if active else None, width=3)
        if h > 40:
            d.text((bx0 + bar_w // 2, base_y - h - 12), f"{round(avg)}%", font=fs(56), fill=TEXT_WHITE, anchor="ms")
        d.text((bx0 + bar_w // 2, base_y + 10), BRACKET_SHORT[k], font=fs(30), fill=TEXT_WHITE if active else TEXT_SOFT, anchor="ma")


def build_static_bg():
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    for y in range(32, HEIGHT, 46):
        for x in range(32, WIDTH, 46):
            draw.point((x, y), fill=(22, 32, 54))
    draw.rectangle((0, 0, WIDTH // 3, 12), fill=CYAN)
    draw.rectangle((WIDTH // 3, 0, 2 * WIDTH // 3, 12), fill=VIOLET)
    draw.rectangle((2 * WIDTH // 3, 0, WIDTH, 12), fill=CRIMSON)
    draw.rectangle((0, HEIGHT - 10, WIDTH // 3, HEIGHT), fill=CYAN)
    draw.rectangle((WIDTH // 3, HEIGHT - 10, 2 * WIDTH // 3, HEIGHT), fill=VIOLET)
    draw.rectangle((2 * WIDTH // 3, HEIGHT - 10, WIDTH, HEIGHT), fill=CRIMSON)
    draw_header(draw)
    f = get_font(FONT_BOLD, 22)
    draw.text((WIDTH // 2, 1776), "Sources: Gallup World Poll 2023 · World Bank GDP/person (PPP) via Our World in Data", font=f, fill=TEXT_DIM, anchor="ma")
    draw.text((WIDTH // 2, 1806), "Survey answers show how people report feeling, not why.", font=f, fill=TEXT_DIM, anchor="ma")
    return img


STATIC_BG = build_static_bg()


def render_frame(world, tl, t, trend, data, active_sub):
    base = STATIC_BG.copy()
    arena, cam = render_arena(world, tl, t, trend)
    arena = draw_overlays(arena, world, tl, t, cam)
    base.paste(arena, (AX, AY))
    d = ImageDraw.Draw(base)
    d.rectangle((AX, AY, AX + AW - 1, AY + AH - 1), outline=(46, 64, 104), width=2)
    draw_map_labels(base, world, tl, t, cam)
    draw_income_bars(base, world, tl, t)
    draw_card(base, world, tl, t, trend, data)
    draw_subtitle_pill(d, active_sub or "")
    return np.asarray(base)


# ---------------------------------------------------------------------------
# Audio (voice + groove + ignition chimes + gold shine)
# ---------------------------------------------------------------------------
def synthesize_audio(voice, tl: Timeline):
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    freqs = np.select([(t % 8.0) < 2.0, (t % 8.0) < 4.0, (t % 8.0) < 6.0], [73.42, 58.27, 87.31], default=65.41)
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.46 * np.sin(phase) + 0.20 * np.sin(2.0 * phase)
    pulse_env = 0.36 + 0.64 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (112.0 / 60.0) * t)) ** 2
    pad_l = 0.13 * np.sin(2.0 * math.pi * 293.66 * t + 0.35 * np.sin(2.0 * math.pi * 0.25 * t))
    pad_r = 0.13 * np.sin(2.0 * math.pi * 440.00 * t - 0.35 * np.sin(2.0 * math.pi * 0.25 * t))
    music = np.vstack([(bass * pulse_env + pad_l).astype(np.float32), (bass * pulse_env + pad_r).astype(np.float32)])
    v_env = np.abs(voice).max(axis=0)
    win = int(0.18 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, kernel, mode="same")
    duck = np.where(smooth_v > 0.015, 0.10, 0.25).astype(np.float32)
    music *= np.convolve(duck, kernel, mode="same")

    sfx = np.zeros_like(voice)
    penta = [523.25, 587.33, 659.25, 783.99, 880.00, 1046.50]

    def add_note(ts, f, amp, pan, dur=0.11, decay=34.0):
        i0 = int(ts * SAMPLE_RATE)
        ln = int(dur * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            return
        lt = np.linspace(0.0, dur, ln, dtype=np.float32)
        w = (amp * np.sin(2 * math.pi * f * lt) + 0.5 * amp * np.sin(2 * math.pi * 2 * f * lt)) * np.exp(-lt * decay)
        sfx[0, i0:i0 + ln] += (w * (1.0 - pan)).astype(np.float32)
        sfx[1, i0:i0 + ln] += (w * pan).astype(np.float32)

    last = -1.0
    for r, i in enumerate(tl.order):
        ts = max(0.02, float(tl.ign[i]))
        if ts - last < 0.085:
            continue
        last = ts
        lon = tl.w.cent[i][0]
        add_note(ts, penta[(r * 3) % len(penta)], 0.05, 0.15 + 0.7 * (lon + 180) / 360)
    for k in range(4):                                   # income step ticks
        add_note(tl.step_t[k], 330.0 + 80 * k, 0.12, 0.5, dur=0.18, decay=18.0)
    for g in GROUPS:                                     # gold shine arpeggio
        gs = tl.gstart[g["key"]]
        for q, f in enumerate([1046.5, 1318.5, 1568.0, 2093.0]):
            add_note(gs + 0.07 * q, f, 0.07, 0.35 + 0.1 * q, dur=0.4, decay=9.0)
    fade_out_n = min(int(0.40 * SAMPLE_RATE), n)
    music[:, -fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)
    return np.tanh((voice * 1.06 + music + sfx) * 0.95).astype(np.float32)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--qa", default="", help="comma-separated seconds: render only these PNG keyframes (no video)")
    args = ap.parse_args()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    np.random.seed(7)

    data = load_data()
    trend = fit_trend(data)
    print(f"[exp11] {len(data)} countries; trend slope {trend[0]:.2f} per 10x GDP")
    world = World(data)
    voice, bw, subtitles, total_dur = build_voice_and_subtitles()
    tl = Timeline(world, bw, total_dur)
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp11] duration {total_dur:.2f}s ({total_frames} frames); beats: " + ", ".join(f"{a:.1f}-{b:.1f}" for a, b in bw))
    print(f"[exp11] sweep end {tl.T_s:.2f}s, steps {[round(x, 2) for x in tl.step_t]}, gold {[(k, round(v, 2)) for k, v in tl.gstart.items()]}")

    def sub_at(t):
        for s0, s1, txt in subtitles:
            if s0 <= t <= s1:
                return txt
        return ""

    if args.qa:
        for tt in [float(x) for x in args.qa.split(",")]:
            rgb = render_frame(world, tl, tt, trend, data, sub_at(tt))
            p = OUT_DIR / f"lonely_qa_{tt:05.2f}.png"
            Image.fromarray(rgb).save(p)
            print("  saved", p)
        return

    master = synthesize_audio(voice, tl)
    print(f"[exp11] encoding {OUT_VIDEO} ...")
    container = av.open(str(OUT_VIDEO), mode="w")
    v_stream = container.add_stream("libx264", rate=FPS)
    v_stream.width, v_stream.height = WIDTH, HEIGHT
    v_stream.pix_fmt = "yuv420p"
    v_stream.options = {"crf": "18", "preset": "medium", "profile": "high"}
    a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    a_stream.bit_rate = 192000

    qa_times = [0.0, 2.5, tl.T_s + 0.8, tl.step_t[3] + 0.3, tl.gstart["gulf"] + 1.4, tl.gstart["fam"] + 1.4,
                tl.gstart["vn"] + 1.2, tl.gstart["som"] + 1.2, total_dur - 0.4]
    qa_frames = {min(total_frames - 1, int(round(x * FPS))): f"exp_lonely_qa_{k}.png" for k, x in enumerate(qa_times)}

    for fi in range(total_frames):
        t = fi / FPS
        rgb = render_frame(world, tl, t, trend, data, sub_at(t))
        if fi in qa_frames:
            Image.fromarray(rgb).save(OUT_DIR / qa_frames[fi])
        vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
        for pkt in v_stream.encode(vf):
            container.mux(pkt)
        if (fi + 1) % 120 == 0 or fi == total_frames - 1:
            print(f"  rendered {fi + 1}/{total_frames}")
    for pkt in v_stream.encode(None):
        container.mux(pkt)
    chunk = 1024
    for s0 in range(0, master.shape[1], chunk):
        c = np.ascontiguousarray(master[:, s0:s0 + chunk])
        af = av.AudioFrame.from_ndarray(c, format="fltp", layout="stereo")
        af.sample_rate = SAMPLE_RATE
        af.pts = s0
        for pkt in a_stream.encode(af):
            container.mux(pkt)
    for pkt in a_stream.encode(None):
        container.mux(pkt)
    container.close()
    print(f"[exp11] DONE -> {OUT_VIDEO} ({OUT_VIDEO.stat().st_size / 1048576:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
