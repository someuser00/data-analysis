#!/usr/bin/env python3
"""
EXPERIMENTAL #10 — "The Grind Paradox: Hydraulic Work Press vs. Gold Wealth Vault (1980–2023)"
(1080x1920 @ 30fps, 48 kHz stereo AAC)
Lives strictly in `experiments/` for Google Drive preview before publishing.

Visual Architecture (Built on ep05's proven 5-column full-screen physics laws — ZERO bubbles,
ZERO split dashboards, ZERO scatter plots):
  - 5 full-height glass-and-steel vertical country shafts (y: 456..1756, 1,300px tall!):
      INDIA · S. KOREA · JAPAN · USA · GERMANY
  - Dataset A (From Ceiling Crushing DOWN): Heavy Molten-Crimson Hydraulic Press = Annual Hours Worked.
    Retracts upward (venting cyan-white steam puffs) as countries buy back free time!
  - Dataset B (From Floor Stacking UP): Discrete beveled Emerald-Gold Wealth Ingots ($4/hr per brick)
    spawning, falling under gravity, bouncing with golden sparks, and clinking onto the vault stack!
  - Natural +0% documentary voice cadence with 0.55s breath pauses and active shaft spotlighting.
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import os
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
TTS_CACHE = OUT_DIR / "cache_exp9_tts"   # Reuses cached +0% natural voiceover clips!
OUT_VIDEO = OUT_DIR / "exp_grind_press.mp4"

# 5 Full-Screen Vertical Shafts Geometry
SHAFT_T = 462
SHAFT_B = 1756
SHAFT_H = SHAFT_B - SHAFT_T              # 1,294px tall single-focus arena!
COL_W = 186
COL_GAP = 14
COL_LEFT0 = (WIDTH - (5 * COL_W + 4 * COL_GAP)) // 2

MAX_HOURS = 3000.0
MAX_PRESS_PX = 748.0                     # 3,000h crushes ~58% down the shaft
BRICK_USD = 2.5                          # 1 Gold Bullion Bar = $2.50/hr (~108 physical drops!)
BRICK_STEP = 18                          # 15px sleek bullion bar + 3px gap (33 bars = 594px @ $83.5/hr)

BG_TOP = (7, 10, 20)
BG_BOT = (12, 16, 32)
TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (176, 190, 218)
TEXT_DIM = (106, 122, 154)

PRESS_RED = (198, 30, 58)    # Deep industrial crimson
PRESS_AMBER = (248, 68, 88)  # Hot crimson-coral
GOLD_LO = (214, 148, 20)     # Deep 24k bullion gold
GOLD_HI = (255, 212, 60)     # Bright gleaming gold bar
GOLD_CAP = (255, 246, 188)   # White-gold specular flash
CYAN_FREE = (56, 242, 222)   # Electric cyan for free-time gap & spotlights

COUNTRIES = [
    {"key": "India",         "label": "INDIA",    "accent": (255, 156, 64)},
    {"key": "South Korea",   "label": "S. KOREA", "accent": (255, 92, 184)},
    {"key": "Japan",         "label": "JAPAN",    "accent": (110, 224, 255)},
    {"key": "United States", "label": "USA",      "accent": (98, 168, 255)},
    {"key": "Germany",       "label": "GERMANY",  "accent": (56, 242, 222)},
]

# Verified Our World in Data / Penn World Table 10.01 (1980..2023): (year, annual_hours, output_per_hr_ppp)
OWID_SERIES: dict[str, list[tuple[int, float, float]]] = {
    'India': [(1980, 2418.7, 1.59), (1981, 2418.2, 1.53), (1982, 2418.9, 1.46), (1983, 2420.1, 1.46), (1984, 2422.0, 1.42), (1985, 2424.2, 1.41), (1986, 2426.6, 1.42), (1987, 2428.6, 1.46), (1988, 2432.0, 1.53), (1989, 2435.6, 1.59), (1990, 2436.0, 1.64), (1991, 2437.0, 1.65), (1992, 2434.2, 1.7), (1993, 2433.0, 1.74), (1994, 2432.8, 1.82), (1995, 2434.4, 1.95), (1996, 2437.6, 2.08), (1997, 2437.1, 2.15), (1998, 2438.7, 2.31), (1999, 2440.9, 2.44), (2000, 2445.7, 2.49), (2001, 2445.9, 2.56), (2002, 2448.3, 2.63), (2003, 2451.9, 2.79), (2004, 2456.2, 2.96), (2005, 2457.6, 3.36), (2006, 2455.2, 3.76), (2007, 2459.8, 4.2), (2008, 2481.0, 4.39), (2009, 2502.1, 4.63), (2010, 2506.4, 5.31), (2011, 2521.0, 5.69), (2012, 2543.6, 6.12), (2013, 2549.4, 5.98), (2014, 2569.8, 6.22), (2015, 2573.3, 6.55), (2016, 2570.5, 6.95), (2017, 2579.5, 7.25), (2018, 2593.8, 7.78), (2019, 2605.4, 7.46), (2020, 2527.6, 7.24), (2021, 2480.0, 8.12), (2022, 2430.4, 8.08), (2023, 2382.6, 8.06)],
    'South Korea': [(1980, 2860.9, 5.87), (1981, 2876.9, 6.09), (1982, 2889.9, 6.36), (1983, 2907.9, 7.06), (1984, 2903.9, 7.82), (1985, 2878.9, 8.0), (1986, 2907.9, 9.02), (1987, 2876.9, 10.04), (1988, 2831.0, 11.27), (1989, 2728.1, 12.47), (1990, 2674.1, 13.93), (1991, 2658.2, 15.49), (1992, 2636.2, 16.6), (1993, 2653.2, 17.9), (1994, 2637.2, 19.65), (1995, 2645.2, 21.4), (1996, 2634.2, 23.49), (1997, 2579.2, 23.13), (1998, 2485.3, 22.51), (1999, 2492.3, 24.5), (2000, 2509.3, 25.21), (2001, 2496.3, 25.65), (2002, 2461.4, 27.43), (2003, 2421.4, 29.01), (2004, 2389.4, 30.69), (2005, 2348.5, 33.51), (2006, 2343.5, 34.29), (2007, 2303.5, 36.38), (2008, 2216.6, 37.67), (2009, 2167.5, 37.4), (2010, 2153.4, 39.9), (2011, 2126.3, 39.71), (2012, 2110.3, 39.59), (2013, 2100.2, 38.42), (2014, 2070.3, 40.03), (2015, 2077.3, 41.85), (2016, 2062.3, 43.28), (2017, 2012.5, 45.42), (2018, 1987.5, 47.58), (2019, 1963.2, 49.54), (2020, 1904.3, 51.98), (2021, 1911.7, 53.58), (2022, 1881.0, 54.24), (2023, 1910.2, 53.61)],
    'Japan': [(1980, 2120.5, 21.56), (1981, 2110.8, 21.44), (1982, 2105.6, 21.06), (1983, 2102.1, 20.64), (1984, 2114.7, 20.64), (1985, 2097.4, 21.4), (1986, 2095.3, 23.33), (1987, 2100.7, 24.89), (1988, 2102.8, 27.1), (1989, 2076.7, 29.24), (1990, 2049.1, 31.66), (1991, 2003.0, 33.83), (1992, 1960.3, 35.49), (1993, 1906.0, 37.55), (1994, 1897.0, 38.22), (1995, 1899.5, 40.2), (1996, 1902.7, 42.3), (1997, 1875.1, 42.64), (1998, 1854.7, 42.91), (1999, 1839.2, 43.71), (2000, 1846.7, 45.02), (2001, 1831.4, 45.43), (2002, 1819.0, 46.57), (2003, 1822.6, 47.32), (2004, 1831.0, 48.13), (2005, 1818.7, 49.44), (2006, 1827.1, 49.53), (2007, 1818.5, 50.44), (2008, 1798.4, 50.23), (2009, 1754.0, 49.36), (2010, 1773.4, 51.38), (2011, 1769.3, 51.01), (2012, 1781.3, 50.72), (2013, 1762.9, 50.89), (2014, 1759.6, 49.73), (2015, 1752.2, 51.1), (2016, 1745.5, 50.02), (2017, 1745.3, 49.26), (2018, 1724.6, 48.39), (2019, 1687.8, 48.81), (2020, 1646.4, 48.22), (2021, 1650.9, 48.56), (2022, 1652.1, 48.2), (2023, 1653.9, 49.0)],
    'United States': [(1980, 1840.5, 42.21), (1981, 1828.6, 43.04), (1982, 1809.9, 42.84), (1983, 1819.5, 43.92), (1984, 1835.5, 44.87), (1985, 1840.8, 45.43), (1986, 1821.1, 46.38), (1987, 1828.6, 46.6), (1988, 1839.1, 47.21), (1989, 1852.1, 47.6), (1990, 1836.2, 48.25), (1991, 1827.7, 48.75), (1992, 1815.5, 50.64), (1993, 1831.5, 51.02), (1994, 1850.2, 51.54), (1995, 1860.4, 52.0), (1996, 1865.9, 53.23), (1997, 1872.5, 54.38), (1998, 1883.1, 55.81), (1999, 1886.0, 57.53), (2000, 1887.6, 59.15), (2001, 1866.7, 60.27), (2002, 1848.0, 61.88), (2003, 1832.5, 63.8), (2004, 1831.5, 65.51), (2005, 1829.1, 66.79), (2006, 1831.3, 67.34), (2007, 1828.8, 68.14), (2008, 1809.0, 68.96), (2009, 1764.9, 71.02), (2010, 1773.4, 72.94), (2011, 1782.5, 72.99), (2012, 1784.7, 73.44), (2013, 1791.3, 74.14), (2014, 1797.1, 74.59), (2015, 1808.7, 74.99), (2016, 1802.6, 75.29), (2017, 1795.6, 76.11), (2018, 1804.2, 76.83), (2019, 1796.7, 77.74), (2020, 1777.9, 81.08), (2021, 1788.7, 82.3), (2022, 1789.6, 81.95), (2023, 1788.9, 83.53)],
    'Germany': [(1980, 1756.1, 28.48), (1981, 1734.0, 28.2), (1982, 1723.0, 27.92), (1983, 1710.0, 28.31), (1984, 1698.9, 28.65), (1985, 1675.8, 28.88), (1986, 1656.8, 31.19), (1987, 1633.7, 32.79), (1988, 1628.7, 34.41), (1989, 1605.7, 36.07), (1990, 1582.6, 39.5), (1991, 1553.5, 43.38), (1992, 1564.9, 45.19), (1993, 1538.7, 47.03), (1994, 1534.2, 49.05), (1995, 1528.9, 50.69), (1996, 1515.5, 51.82), (1997, 1506.2, 53.6), (1998, 1503.0, 54.96), (1999, 1490.3, 57.0), (2000, 1464.5, 58.08), (2001, 1457.3, 59.58), (2002, 1448.3, 60.35), (2003, 1443.1, 62.54), (2004, 1442.7, 63.89), (2005, 1431.9, 67.48), (2006, 1452.4, 67.92), (2007, 1453.9, 70.65), (2008, 1446.9, 71.67), (2009, 1406.8, 68.89), (2010, 1425.4, 71.0), (2011, 1427.2, 74.04), (2012, 1406.0, 73.76), (2013, 1395.7, 73.89), (2014, 1400.0, 75.67), (2015, 1401.6, 74.1), (2016, 1395.8, 76.03), (2017, 1388.2, 78.2), (2018, 1380.7, 78.6), (2019, 1372.0, 81.12), (2020, 1313.6, 82.04), (2021, 1341.9, 82.91), (2022, 1340.1, 82.75), (2023, 1335.3, 82.5)],
}

# Grade 4–5 readability, zero UI meta-talk, instant muted numeral scanning, +0% natural cadence!
NARRATION_BEATS = [
    "Does working longer hours make us richer? In 1980, South Koreans worked 55 hours a week for just $6 an hour.",
    "Watch what happens next. South Korea cuts nearly 1,000 work hours — yet earns 9 times more per hour.",
    "But soon, India takes on the heaviest grind. And Japan cuts 460 hours — now working less than Americans.",
    "By 2023, Indians work 1,000 more hours than Germans for one-tenth the pay. Yet Germans match America's $83 an hour in 11 fewer weeks.",
    "Getting rich is how countries buy their time back. Send this to an overworked friend — would you take extra pay, or 11 free weeks?",
]

YEARS = np.arange(1980, 2024, dtype=np.float64)


def build_smoothed_arrays() -> tuple[dict[str, np.ndarray], dict[str, np.ndarray]]:
    hrs_map: dict[str, np.ndarray] = {}
    prd_map: dict[str, np.ndarray] = {}
    kernel = np.array([0.2, 0.6, 0.2], dtype=np.float64)
    for c in COUNTRIES:
        k = c["key"]
        raw_h = np.array([row[1] for row in OWID_SERIES[k]], dtype=np.float64)
        raw_p = np.array([row[2] for row in OWID_SERIES[k]], dtype=np.float64)
        sm_h = np.convolve(np.pad(raw_h, (1, 1), mode="edge"), kernel, mode="valid")
        sm_p = np.convolve(np.pad(raw_p, (1, 1), mode="edge"), kernel, mode="valid")
        sm_h[0], sm_h[-1] = raw_h[0], raw_h[-1]
        sm_p[0], sm_p[-1] = raw_p[0], raw_p[-1]
        hrs_map[k] = sm_h
        prd_map[k] = sm_p
    return hrs_map, prd_map


HRS_MAP, PRD_MAP = build_smoothed_arrays()


def interp_year(year_f: float) -> dict[str, tuple[float, float]]:
    yf = max(1980.0, min(2023.0, year_f))
    idx = int(math.floor(yf - 1980.0))
    idx = max(0, min(len(YEARS) - 2, idx))
    u = yf - (1980.0 + idx)
    out: dict[str, tuple[float, float]] = {}
    for c in COUNTRIES:
        k = c["key"]
        h = float(HRS_MAP[k][idx] * (1.0 - u) + HRS_MAP[k][idx + 1] * u)
        p = float(PRD_MAP[k][idx] * (1.0 - u) + PRD_MAP[k][idx + 1] * u)
        out[k] = (h, p)
    return out


# ---------------------------------------------------------------------------
# Fonts & Drawing Helpers
# ---------------------------------------------------------------------------
def _pick_font(candidates: list[str]) -> str:
    for p in candidates:
        if os.path.exists(p):
            return p
    return candidates[0]


FONT_BOLD = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
])
FONT_MONO = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
])
_fcache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if (path, size) not in _fcache:
        _fcache[(path, size)] = ImageFont.truetype(path, size)
    return _fcache[(path, size)]


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_out_cubic(u: float) -> float:
    u = clamp(u)
    return 1.0 - (1.0 - u) ** 3


def ease_in_out_cubic(u: float) -> float:
    u = clamp(u)
    return 4 * u * u * u if u < 0.5 else 1.0 - ((-2 * u + 2) ** 3) / 2.0


def blend(c1: tuple[int, int, int], c2: tuple[int, int, int], a: float) -> tuple[int, int, int]:
    a = clamp(a)
    return (
        int(c1[0] + (c2[0] - c1[0]) * a),
        int(c1[1] + (c2[1] - c1[1]) * a),
        int(c1[2] + (c2[2] - c1[2]) * a),
    )


def draw_rrect(draw: ImageDraw.ImageDraw, box, r: int, fill=None, outline=None, width: int = 1):
    x0, y0, x1, y1 = int(box[0]), int(box[1]), int(box[2]), int(box[3])
    if x1 <= x0 or y1 <= y0:
        return
    r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
    draw.rounded_rectangle((x0, y0, x1, y1), radius=max(1, r), fill=fill, outline=outline, width=width)


def col_x(ci: int) -> tuple[int, int]:
    x0 = COL_LEFT0 + ci * (COL_W + COL_GAP)
    return x0, x0 + COL_W


def draw_flag(draw: ImageDraw.ImageDraw, country_key: str, x0: int, y0: int, w: int = 60, h: int = 38):
    x1, y1 = x0 + w, y0 + h
    if country_key == "India":
        sh = h // 3
        draw.rectangle((x0, y0, x1, y0 + sh), fill=(255, 153, 51))
        draw.rectangle((x0, y0 + sh, x1, y0 + 2 * sh), fill=(245, 248, 255))
        draw.rectangle((x0, y0 + 2 * sh, x1, y1), fill=(19, 136, 8))
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), outline=(24, 48, 160), width=2)
    elif country_key == "Germany":
        sh = h // 3
        draw.rectangle((x0, y0, x1, y0 + sh), fill=(26, 28, 34))
        draw.rectangle((x0, y0 + sh, x1, y0 + 2 * sh), fill=(221, 32, 38))
        draw.rectangle((x0, y0 + 2 * sh, x1, y1), fill=(255, 204, 0))
    elif country_key == "Japan":
        draw.rectangle((x0, y0, x1, y1), fill=(246, 248, 255))
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        draw.ellipse((cx - 10, cy - 10, cx + 10, cy + 10), fill=(196, 18, 48))
    elif country_key == "South Korea":
        draw.rectangle((x0, y0, x1, y1), fill=(246, 248, 255))
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        draw.pieslice((cx - 10, cy - 10, cx + 10, cy + 10), 180, 360, fill=(205, 46, 58))
        draw.pieslice((cx - 10, cy - 10, cx + 10, cy + 10), 0, 180, fill=(18, 74, 168))
        for dx, dy in [(-17, -10), (12, -10), (-17, 7), (12, 7)]:
            draw.line((cx + dx, cy + dy, cx + dx + 5, cy + dy + 3), fill=(22, 26, 34), width=2)
    elif country_key == "United States":
        draw.rectangle((x0, y0, x1, y1), fill=(242, 245, 252))
        stripe_h = max(3, h // 7)
        for s in range(0, 7, 2):
            sy0 = y0 + s * stripe_h
            draw.rectangle((x0, sy0, x1, min(y1, sy0 + stripe_h)), fill=(198, 33, 52))
        draw.rectangle((x0, y0, x0 + int(w * 0.44), y0 + int(h * 0.54)), fill=(22, 54, 132))
        for sx in range(x0 + 4, x0 + int(w * 0.40), 6):
            for sy in range(y0 + 4, y0 + int(h * 0.48), 6):
                draw.rectangle((sx, sy, sx + 2, sy + 2), fill=(250, 252, 255))
    draw.rectangle((x0, y0, x1, y1), outline=(74, 92, 128), width=1)


# ---------------------------------------------------------------------------
# TTS + Studio Audio Mix (Natural +0% Voice + Stereo Ingot Clinks + Steam SFX)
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
    chunks: list[np.ndarray] = []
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
        fade = (0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32)))
        arr[:, :fade_n] *= fade
        arr[:, -fade_n:] *= fade[::-1]
    return arr


def build_voice_and_subtitles() -> tuple[np.ndarray, list[tuple[float, float]], list[tuple[float, float, str]], float]:
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    clips: list[np.ndarray] = []
    for idx, txt in enumerate(NARRATION_BEATS):
        h = hashlib.sha1(f"{VOICE}|{VOICE_RATE}|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"pbeat_{idx}_{h}.mp3"
        if not mp3_path.exists() or mp3_path.stat().st_size < 500:
            asyncio.run(_tts_save(txt, mp3_path))
        clips.append(decode_audio_48k_stereo(mp3_path))

    lead_in = 0.24
    inter_gap = 0.55
    tail_pad = 0.50

    beat_windows: list[tuple[float, float]] = []
    cursor = lead_in
    for clip in clips:
        dur = clip.shape[1] / SAMPLE_RATE
        beat_windows.append((cursor, cursor + dur))
        cursor += dur + inter_gap
    total_dur = beat_windows[-1][1] + tail_pad
    total_samples = int(math.ceil(total_dur * SAMPLE_RATE))

    voice = np.zeros((2, total_samples), dtype=np.float32)
    subtitles: list[tuple[float, float, str]] = []

    for (t0, t1), clip, txt in zip(beat_windows, clips, NARRATION_BEATS):
        i0 = int(round(t0 * SAMPLE_RATE))
        i1 = min(total_samples, i0 + clip.shape[1])
        voice[:, i0:i1] += clip[:, : i1 - i0]

        words = txt.split()
        chunks: list[str] = []
        cur_w: list[str] = []
        for w in words:
            cur_w.append(w)
            if len(cur_w) >= 5 or (len(cur_w) >= 3 and w.endswith((",", ".", ":", "—", "?"))):
                chunks.append(" ".join(cur_w))
                cur_w = []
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

    # Pin first caption to Frame 0 (t=0.00s) & bridge 0.55s breath pauses so muted viewers never see an empty box!
    if subtitles:
        bridged: list[tuple[float, float, str]] = []
        for idx, (s0, _s1, txt) in enumerate(subtitles):
            start_t = 0.0 if idx == 0 else s0
            end_t = subtitles[idx + 1][0] if idx + 1 < len(subtitles) else total_dur
            bridged.append((start_t, end_t, txt))
        subtitles = bridged

    return voice, beat_windows, subtitles, total_dur


# ---------------------------------------------------------------------------
# Timeline + Discrete Falling Brick Physics Simulation
# ---------------------------------------------------------------------------
def year_at_time(t: float, beat_windows: list[tuple[float, float]]) -> tuple[float, str]:
    """
    Continuous motion from t=0.45s all the way into Beat 4 (<= ~3.2s final hold — zero 9.5s freeze!):
      - Beat 0 (0.45s -> b0_e): 1980 -> 1988 (Korea's 55h/wk press already starting to lift as gold rains in!)
      - Beat 1 (b0_e  -> b1_e): 1988 -> 2001 (Korea plunges hours & surges wealth)
      - Beat 2 (b1_e  -> b2_e): 2001 -> 2012 (India takes #1 heaviest press; Japan cuts below USA!)
      - Beat 3 (b2_e  -> b3_e): 2012 -> 2020 (India vs Germany gap widens; Korea passes Japan $/hr)
      - Early Beat 4 (b3_e -> b4_s + 3.2s): 2020 -> 2023 (final gold bars keep dropping into the payoff!)
    """
    b0_s, b0_e = beat_windows[0]
    b1_s, b1_e = beat_windows[1]
    b2_s, b2_e = beat_windows[2]
    b3_s, b3_e = beat_windows[3]
    b4_s, b4_e = beat_windows[4]

    if t <= 0.45:
        return 1980.0, "SLAM_1980"

    if t <= b0_e:
        u = clamp((t - 0.45) / max(0.5, b0_e - 0.45))
        return 1980.0 + u * (1988.0 - 1980.0), "RACE"

    if t <= b1_e:
        u = clamp((t - b0_e) / max(0.5, b1_e - b0_e))
        return 1988.0 + u * (2001.0 - 1988.0), "RACE"

    if t <= b2_e:
        u = clamp((t - b1_e) / max(0.5, b2_e - b1_e))
        return 2001.0 + u * (2012.0 - 2001.0), "RACE"

    if t <= b3_e:
        u = clamp((t - b2_e) / max(0.5, b3_e - b2_e))
        return 2012.0 + u * (2020.0 - 2012.0), "RACE"

    arrive_2023 = min(b4_e - 2.6, b4_s + 3.2)
    if t < arrive_2023:
        u = ease_out_cubic((t - b3_e) / max(0.5, arrive_2023 - b3_e))
        return 2020.0 + u * (2023.0 - 2020.0), "RACE"

    return 2023.0, "FINAL_2023"


def spotlight_countries(t: float, beat_windows: list[tuple[float, float]]) -> set[str]:
    b0_s, b0_e = beat_windows[0]
    b1_s, b1_e = beat_windows[1]
    b2_s, b2_e = beat_windows[2]
    b3_s, b3_e = beat_windows[3]
    b4_s, b4_e = beat_windows[4]
    b2_mid = b2_s + (b2_e - b2_s) * 0.44
    b3_mid = b3_s + (b3_e - b3_s) * 0.48

    if b0_s + 2.0 <= t <= b1_e + 0.2:
        return {"South Korea"}
    if b2_s - 0.1 <= t <= b2_mid:
        return {"India", "South Korea"}
    if b2_mid < t <= b2_e + 0.2:
        return {"Japan", "United States"}
    if b3_s - 0.1 <= t <= b3_mid:
        return {"India", "Germany"}
    if b3_mid < t <= b4_e + 0.5:
        return {"Germany", "United States"}
    return set()


def simulate_bricks_and_steam(
    total_frames: int,
    beat_windows: list[tuple[float, float]],
) -> tuple[list[dict[str, list[tuple[float, float, bool]]]], list[list[tuple[float, float, float, str]]], list[tuple[float, int]]]:
    """
    Pre-simulate 240 Hz falling & bouncing $2.50/hr Gold Bullion Bars + upward steam puffs!
    Pre-seeds mid-air bricks at Frame 0 so the very first frame is visibly in motion.
    """
    substeps = 8
    dt_sub = 1.0 / (FPS * substeps)
    gravity = 3200.0

    bricks: dict[str, list[dict]] = {c["key"]: [] for c in COUNTRIES}
    spawned_count: dict[str, int] = {c["key"]: 0 for c in COUNTRIES}
    prev_press_y: dict[str, float] = {}
    sparks: list[dict] = []
    clinks: list[tuple[float, int]] = []

    frame_bricks: list[dict[str, list[tuple[float, float, bool]]]] = []
    frame_sparks: list[list[tuple[float, float, float, str]]] = []

    for fi in range(total_frames):
        t = fi / FPS
        yf, mode = year_at_time(t, beat_windows)
        vals = interp_year(yf)

        # Continuous staggered opening gold waterfall across 0.00s .. 2.10s (starting with 3 mid-air bars on Frame 0!)
        intro_cap = int(3 + (t / 2.10) * 20) if t < 2.10 else 999

        for ci, c in enumerate(COUNTRIES):
            k = c["key"]
            hrs, prd = vals[k]
            press_y = SHAFT_T + (hrs / MAX_HOURS) * MAX_PRESS_PX
            x0, x1 = col_x(ci)
            cx = 0.5 * (x0 + x1)

            # Emit upward cyan-white release steam puff whenever press lifts
            if k in prev_press_y and (prev_press_y[k] - press_y) > 0.22 and (fi % 3 == 0):
                sparks.append({
                    "x": cx + np.random.uniform(-44, 44),
                    "y": press_y - 78,
                    "vx": np.random.uniform(-18, 18),
                    "vy": np.random.uniform(-105, -60),
                    "life": 0.48,
                    "max_life": 0.48,
                    "kind": "steam",
                })
            # Keep subtle golden vault shimmer rising off top wealth stacks during FINAL_2023 so screen never freezes!
            if mode == "FINAL_2023" and k in ("United States", "Germany", "South Korea") and (fi % 4 == ci % 4):
                top_bar_y = float(SHAFT_B - 8 - max(1, len(bricks[k])) * BRICK_STEP)
                sparks.append({
                    "x": cx + np.random.uniform(-56, 56),
                    "y": top_bar_y - 6,
                    "vx": np.random.uniform(-22, 22),
                    "vy": np.random.uniform(-95, -45),
                    "life": 0.55,
                    "max_life": 0.55,
                    "kind": "gold",
                })
            prev_press_y[k] = press_y

            target_n = min(intro_cap, max(0, int(math.floor(prd / BRICK_USD))))
            while spawned_count[k] < target_n:
                b_idx = spawned_count[k]
                rest_y = float(SHAFT_B - 8 - b_idx * BRICK_STEP)
                if fi == 0 and b_idx == 0:
                    # Anchor base bar on floor at Frame 0 so $/hr badge sits cleanly above floor
                    bricks[k].append({
                        "y": rest_y,
                        "vy": 0.0,
                        "idx": b_idx,
                        "flash": 0.85,
                        "landed": True,
                    })
                elif fi == 0:
                    # Stagger bars 1..2 visibly mid-air well above the $/hr badge on Frame 0!
                    spawn_y = max(press_y + 52.0, rest_y - 115.0 - (b_idx - 1) * 76.0)
                    bricks[k].append({
                        "y": spawn_y,
                        "vy": 280.0,
                        "idx": b_idx,
                        "flash": 0.0,
                        "landed": False,
                    })
                else:
                    spawn_y = max(press_y + 42.0, rest_y - 250.0 - (b_idx % 3) * 32.0)
                    bricks[k].append({
                        "y": spawn_y,
                        "vy": 140.0,
                        "idx": b_idx,
                        "flash": 0.0,
                        "landed": False,
                    })
                spawned_count[k] += 1

            raw_target = int(math.floor((prd + 0.30) / BRICK_USD))
            if t >= 2.2 and len(bricks[k]) > raw_target:
                bricks[k] = bricks[k][:raw_target]
                spawned_count[k] = raw_target

        # Sub-step gravity & bounce
        for _ in range(substeps):
            for ci, c in enumerate(COUNTRIES):
                k = c["key"]
                x0, x1 = col_x(ci)
                cx = 0.5 * (x0 + x1)
                for b in bricks[k]:
                    rest_y = float(SHAFT_B - 8 - b["idx"] * BRICK_STEP)
                    if b["y"] < rest_y or abs(b["vy"]) > 5.0:
                        b["vy"] += gravity * dt_sub
                        b["y"] += b["vy"] * dt_sub
                        if b["y"] >= rest_y:
                            b["y"] = rest_y
                            if not b["landed"]:
                                b["landed"] = True
                                b["flash"] = 1.0
                                clinks.append((t, ci))
                                for _sp in range(4):
                                    ang = np.random.uniform(-2.7, -0.4)
                                    spd = np.random.uniform(70, 175)
                                    sparks.append({
                                        "x": cx + np.random.uniform(-48, 48),
                                        "y": rest_y - BRICK_STEP + 4,
                                        "vx": math.cos(ang) * spd,
                                        "vy": math.sin(ang) * spd,
                                        "life": 0.34,
                                        "max_life": 0.34,
                                        "kind": "gold",
                                    })
                            if abs(b["vy"]) > 95.0:
                                b["vy"] = -b["vy"] * 0.26
                            else:
                                b["vy"] = 0.0
                    b["flash"] = max(0.0, b["flash"] - dt_sub * 2.8)

            # Step sparks & steam
            alive = []
            for sp in sparks:
                sp["x"] += sp["vx"] * dt_sub
                sp["y"] += sp["vy"] * dt_sub
                if sp["kind"] == "gold":
                    sp["vy"] += 480.0 * dt_sub
                sp["life"] -= dt_sub
                if sp["life"] > 0:
                    alive.append(sp)
            sparks = alive

        frame_bricks.append({
            c["key"]: [(b["y"], b["flash"], b["landed"]) for b in bricks[c["key"]]]
            for c in COUNTRIES
        })
        frame_sparks.append([
            (sp["x"], sp["y"], clamp(sp["life"] / sp["max_life"]), sp["kind"])
            for sp in sparks
        ])

    return frame_bricks, frame_sparks, clinks


def synthesize_music_and_sfx(
    voice: np.ndarray,
    clinks: list[tuple[float, int]],
) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Warm, driving 112 BPM synth groove (ep05-inspired energy, tucked gently under +0% voice)
    freqs = np.select(
        [(t % 8.0) < 2.0, (t % 8.0) < 4.0, (t % 8.0) < 6.0],
        [73.42, 58.27, 87.31],
        default=65.41,
    )
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.48 * np.sin(phase) + 0.20 * np.sin(2.0 * phase)
    pulse_env = 0.36 + 0.64 * (0.5 + 0.5 * np.sin(2.0 * math.pi * (112.0 / 60.0) * t)) ** 2
    pad_l = 0.13 * np.sin(2.0 * math.pi * 293.66 * t + 0.35 * np.sin(2.0 * math.pi * 0.25 * t))
    pad_r = 0.13 * np.sin(2.0 * math.pi * 440.00 * t - 0.35 * np.sin(2.0 * math.pi * 0.25 * t))

    music = np.vstack([
        (bass * pulse_env + pad_l).astype(np.float32),
        (bass * pulse_env + pad_r).astype(np.float32),
    ])

    v_env = np.abs(voice).max(axis=0)
    win = int(0.18 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, kernel, mode="same")
    duck = np.where(smooth_v > 0.015, 0.10, 0.25).astype(np.float32)
    music *= np.convolve(duck, kernel, mode="same")

    sfx = np.zeros_like(voice)

    # Opening hydraulic press slam at t = 0.06s
    s_len = min(int(0.36 * SAMPLE_RATE), n - int(0.06 * SAMPLE_RATE))
    if s_len > 0:
        lt = np.linspace(0.0, 0.36, s_len, dtype=np.float32)
        f_sw = 128.0 * ((38.0 / 128.0) ** (lt / 0.36))
        ph = 2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE
        slam_w = (0.24 * np.sin(ph) * np.exp(-lt * 13.0)).astype(np.float32)
        i0 = int(0.06 * SAMPLE_RATE)
        sfx[0, i0 : i0 + s_len] += slam_w
        sfx[1, i0 : i0 + s_len] += slam_w

    # Stereo-panned crystalline ingot clinks (rate-limited so intro cascade sounds musical, not noisy)
    last_clink_t = -1.0
    pentatonic = [587.33, 659.25, 783.99, 880.00, 1046.50]
    for ts, ci in clinks:
        if ts - last_clink_t < 0.065:
            continue
        last_clink_t = ts
        i0 = int(ts * SAMPLE_RATE)
        ln = int(0.11 * SAMPLE_RATE)
        if i0 < 0 or i0 + ln >= n:
            continue
        lt = np.linspace(0.0, 0.11, ln, dtype=np.float32)
        f_note = pentatonic[ci % len(pentatonic)]
        chime = (
            0.065 * np.sin(2.0 * math.pi * f_note * lt)
            + 0.032 * np.sin(2.0 * math.pi * (f_note * 2.0) * lt)
        ) * np.exp(-lt * 34.0)
        pan = 0.2 + 0.15 * ci  # 0.20 (left India) .. 0.80 (right Germany)
        sfx[0, i0 : i0 + ln] += (chime * (1.0 - pan)).astype(np.float32)
        sfx[1, i0 : i0 + ln] += (chime * pan).astype(np.float32)

    fade_out_n = min(int(0.40 * SAMPLE_RATE), n)
    music[:, -fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)

    return np.tanh((voice * 1.06 + music + sfx) * 0.95).astype(np.float32)


# ---------------------------------------------------------------------------
# Frame Renderer (Single Full-Screen 5-Shaft Physics Machine)
# ---------------------------------------------------------------------------
def build_static_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    for y in range(32, HEIGHT, 46):
        for x in range(32, WIDTH, 46):
            draw.point((x, y), fill=(22, 32, 54))
    draw.rectangle((0, 0, WIDTH // 2, 12), fill=PRESS_RED)
    draw.rectangle((WIDTH // 2, 0, WIDTH, 12), fill=GOLD_HI)
    draw.rectangle((0, HEIGHT - 10, WIDTH // 2, HEIGHT), fill=PRESS_RED)
    draw.rectangle((WIDTH // 2, HEIGHT - 10, WIDTH, HEIGHT), fill=GOLD_HI)
    return img


STATIC_BG = build_static_bg()


def milestone_text(yf: float) -> tuple[str, tuple[int, int, int]]:
    if yf < 1986:
        return "1980: S. KOREA GRINDS 55 HRS/WK FOR $6/HR", (255, 110, 178)
    if yf < 2001.5:
        return "S. KOREA CUTS HOURS & SURGES 9x RICHER!", (255, 214, 68)
    if yf < 2012.5:
        return "TWIST: JAPAN NOW WORKS LESS THAN USA!", CYAN_FREE
    if yf < 2021.8:
        return "INDIA +1,050 HRS vs GERMANY · 1/10th PAY", PRESS_AMBER
    return "2023: GERMANY TIES US PAY IN 11 FEWER WKS!", GOLD_HI


def draw_subtitle_pill(draw: ImageDraw.ImageDraw, text: str):
    box = (44, 250, WIDTH - 44, 318)
    draw_rrect(draw, box, r=18, fill=(16, 24, 44), outline=(54, 74, 118), width=2)
    f_sub = get_font(FONT_BOLD, 30)

    words = text.split()
    orange_kw = {"longer", "hours", "55", "1,000", "heaviest", "grind", "460", "overworked"}
    green_kw = {"richer", "richer?", "9", "less", "time", "back", "11", "free", "weeks", "friend"}

    word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in words]
    space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
    total_w = sum(word_widths) - space_trim
    if total_w > (WIDTH - 124):
        f_sub = get_font(FONT_BOLD, 25)
        word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in words]
        space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
        total_w = sum(word_widths) - space_trim

    cx = (WIDTH - total_w) // 2
    cy = 267
    for w, ww in zip(words, word_widths):
        clean_w = w.lower().strip(".,:—?!")
        if clean_w in green_kw or "$" in w:
            col = GOLD_HI
        elif clean_w in orange_kw:
            col = PRESS_AMBER
        else:
            col = TEXT_WHITE
        draw.text((cx, cy), w, font=f_sub, fill=col)
        cx += ww


def render_frame(
    t: float,
    yf: float,
    mode: str,
    cur_vals: dict[str, tuple[float, float]],
    bricks_now: dict[str, list[tuple[float, float]]],
    sparks_now: list[tuple[float, float, float, str]],
    spotlights: set[str],
    active_sub: str,
) -> np.ndarray:
    img = STATIC_BG.copy()
    draw = ImageDraw.Draw(img)

    f_kicker = get_font(FONT_MONO, 21)
    f_head = get_font(FONT_BOLD, 60)
    f_year = get_font(FONT_MONO, 62)
    f_mile = get_font(FONT_MONO, 21)
    f_tiny = get_font(FONT_MONO, 17)

    # 1. Top Kicker & Headline
    draw.text((46, 26), "MOVINGDATA · TWIN PHYSICS DUEL", font=f_kicker, fill=GOLD_HI)
    unit_lbl = "1 GOLD BAR = $2.5/HR"
    ulw = draw.textbbox((0, 0), unit_lbl, font=f_kicker)[2]
    draw.text((WIDTH - 46 - ulw, 26), unit_lbl, font=f_kicker, fill=GOLD_CAP)
    draw.line((46, 58, WIDTH - 46, 58), fill=(34, 48, 78), width=2)

    headline = "WORK MORE, EARN LESS?"
    hw = draw.textbbox((0, 0), headline, font=f_head)[2]
    draw.text(((WIDTH - hw) // 2, 68), headline, font=f_head, fill=TEXT_WHITE)

    # 2. Year Counter + Milestone Pill + Scrubber (y: 146..238)
    draw_rrect(draw, (46, 146, 268, 236), r=16, fill=(18, 26, 46), outline=(72, 96, 148), width=2)
    yr_str = f"{int(round(yf))}"
    yw = draw.textbbox((0, 0), yr_str, font=f_year)[2]
    draw.text((46 + (222 - yw) // 2, 157), yr_str, font=f_year, fill=TEXT_WHITE)

    m_txt, m_col = milestone_text(yf)
    draw_rrect(draw, (284, 146, WIDTH - 46, 198), r=14, fill=(18, 26, 48), outline=m_col, width=2)
    mw = draw.textbbox((0, 0), m_txt, font=f_mile)[2]
    draw.text((284 + (WIDTH - 330 - mw) // 2, 159), m_txt, font=f_mile, fill=m_col)

    tx0, tx1, ty = 298, WIDTH - 62, 221
    draw.line((tx0, ty, tx1, ty), fill=(40, 56, 88), width=6)
    prog = clamp((yf - 1980.0) / 43.0)
    px = int(tx0 + prog * (tx1 - tx0))
    draw.line((tx0, ty, px, ty), fill=GOLD_HI, width=6)
    for my in (1980, 1990, 2000, 2010, 2023):
        mx = int(tx0 + ((my - 1980) / 43.0) * (tx1 - tx0))
        draw.ellipse((mx - 4, ty - 4, mx + 4, ty + 4), fill=GOLD_HI if yf >= my - 0.2 else (68, 86, 124))
        lbl = str(my)
        lw = draw.textbbox((0, 0), lbl, font=f_tiny)[2]
        draw.text((mx - lw // 2, ty + 7), lbl, font=f_tiny, fill=TEXT_DIM)
    draw.ellipse((px - 8, ty - 8, px + 8, ty + 8), fill=TEXT_WHITE, outline=GOLD_HI, width=3)

    # 3. Steady Subtitle Pill (y: 250..318)
    sub_display = active_sub if active_sub else ("Would you trade extra pay for 11 free weeks?" if yf >= 2022.5 and mode == "FINAL_2023" else "")
    if sub_display:
        draw_subtitle_pill(draw, sub_display)
    else:
        draw_rrect(draw, (44, 250, WIDTH - 44, 318), r=18, fill=(12, 18, 34), outline=(34, 48, 78), width=1)

    # 4. Crisp Legend Bar (y: 330..374) — 0.2s instant visual key
    draw_rrect(draw, (44, 330, WIDTH - 44, 374), r=12, fill=(14, 20, 36), outline=(38, 52, 84), width=1)
    f_leg = get_font(FONT_BOLD, 21)
    draw.polygon([(64, 345), (80, 345), (72, 360)], fill=PRESS_AMBER)
    draw.text((90, 339), "TOP PRESS = HOURS WORKED / YR", font=f_leg, fill=PRESS_AMBER)

    r_leg = "FLOOR STACK = WEALTH / HR ($)"
    rlw = draw.textbbox((0, 0), r_leg, font=f_leg)[2]
    draw.text((WIDTH - 90 - rlw, 339), r_leg, font=f_leg, fill=GOLD_HI)
    draw.polygon([(WIDTH - 80, 359), (WIDTH - 64, 359), (WIDTH - 72, 344)], fill=GOLD_HI)

    # Opening 0.0..0.42s press slam factor (starts at 55% depth on Frame 0 so Frame 0 is bold & mid-slam!)
    press_slam = (0.55 + 0.45 * ease_out_cubic(t / 0.42)) if t < 0.42 else 1.0

    # 5. FIVE FULL-SCREEN VERTICAL SHAFTS (Headers y: 386..456, Shafts y: 462..1756)
    f_cname = get_font(FONT_BOLD, 23)
    f_num = get_font(FONT_BOLD, 30)
    f_wk = get_font(FONT_MONO, 18)

    for ci, c in enumerate(COUNTRIES):
        k = c["key"]
        x0, x1 = col_x(ci)
        cx = (x0 + x1) // 2
        hrs, prd = cur_vals[k]
        is_spot = k in spotlights

        # Country Flag + Name Header right above shaft
        draw_flag(draw, k, cx - 30, 386, w=60, h=38)
        cnw = draw.textbbox((0, 0), c["label"], font=f_cname)[2]
        draw.text((cx - cnw // 2, 429), c["label"], font=f_cname, fill=c["accent"] if is_spot else TEXT_WHITE)

        # Glass Shaft Chamber
        shaft_fill = (18, 28, 50) if is_spot else (12, 18, 34)
        shaft_out = c["accent"] if is_spot else (40, 56, 90)
        draw_rrect(draw, (x0, SHAFT_T, x1, SHAFT_B), r=16, fill=shaft_fill, outline=shaft_out, width=3 if is_spot else 2)

        # Subtle calibrated hour scale ticks on shaft glass (1,000h & 2,000h from top)
        for h_tick in (1000, 2000, 2500):
            ty_h = int(SHAFT_T + (h_tick / MAX_HOURS) * MAX_PRESS_PX)
            draw.line((x0 + 8, ty_h, x1 - 8, ty_h), fill=(26, 38, 64), width=1)

        # --- A) TOP CRUSHING HYDRAULIC PRESS (HOURS WORKED) ---
        press_depth = (hrs / MAX_HOURS) * MAX_PRESS_PX * press_slam
        press_bot = int(round(SHAFT_T + max(94.0, press_depth)))
        head_top = press_bot - 84

        # Dark crimson-tinted crushed zone above press head
        if head_top > SHAFT_T + 6:
            draw_rrect(draw, (x0 + 6, SHAFT_T + 6, x1 - 6, head_top + 6), r=10, fill=(32, 16, 26))
            # Twin chrome-steel hydraulic piston rods
            for rod_x in (cx - 44, cx + 24):
                draw.rectangle((rod_x, SHAFT_T + 4, rod_x + 20, head_top), fill=(86, 98, 126), outline=(130, 146, 182), width=1)
                # Horizontal piston rings
                for ry in range(SHAFT_T + 26, head_top - 10, 32):
                    draw.line((rod_x + 2, ry, rod_x + 18, ry), fill=(48, 58, 82), width=2)

        # Heavy Molten Press Head Block (84px tall)
        p_col = blend(PRESS_RED, PRESS_AMBER, clamp((hrs - 1300.0) / 1550.0))
        draw_rrect(draw, (x0 + 7, head_top, x1 - 7, press_bot), r=12, fill=p_col, outline=(255, 218, 168), width=2)
        # Industrial hazard stripe band at bottom lip of press
        draw.rectangle((x0 + 11, press_bot - 10, x1 - 11, press_bot - 4), fill=(52, 18, 18))
        for hx in range(x0 + 16, x1 - 20, 22):
            draw.line((hx, press_bot - 10, hx + 10, press_bot - 4), fill=PRESS_AMBER, width=3)

        # Crisp Hours Number stamped on Press Face (1 number + weekly sub-tag)
        h_str = f"{int(round(hrs)):,}h"
        hsw = draw.textbbox((0, 0), h_str, font=f_num)[2]
        draw.text((cx - hsw // 2, head_top + 10), h_str, font=f_num, fill=TEXT_WHITE)

        wk_str = f"{hrs / 52.0:.0f}h / wk"
        wkw = draw.textbbox((0, 0), wk_str, font=f_wk)[2]
        draw.text((cx - wkw // 2, head_top + 46), wk_str, font=f_wk, fill=(255, 236, 204))

        # --- B) BOTTOM STACKING 24K GOLD BULLION INGOTS ($4/hr per brick) ---
        b_list = bricks_now[k]
        landed_count = sum(1 for _, _, is_l in b_list if is_l)
        settled_top = SHAFT_B - 8 - landed_count * BRICK_STEP

        # Partial smooth glowing bullion cap ONLY when no brick is currently falling mid-air
        has_falling = landed_count < len(b_list)
        rem_usd = max(0.0, prd - len(b_list) * BRICK_USD)
        if not has_falling and rem_usd > 0.15 and t >= 0.4:
            cap_h = max(4, int(round((rem_usd / BRICK_USD) * (BRICK_STEP - 4))))
            cy1 = settled_top
            cy0 = cy1 - cap_h
            draw_rrect(draw, (x0 + 14, cy0, x1 - 14, cy1), r=5, fill=(148, 102, 16), outline=GOLD_HI, width=1)
            settled_top = cy0

        # Draw settled + falling 24K Gold Ingots ($2.50/hr per bar -> up to 33 sleek bullion bars)
        for b_idx_i, (by_bot_f, flash_a, _is_l) in enumerate(b_list):
            by1 = int(round(by_bot_f))
            by0 = by1 - (BRICK_STEP - 3)

            u_stack = clamp(b_idx_i / 33.0)
            base_c = blend(GOLD_LO, GOLD_HI, u_stack)
            brick_c = blend(base_c, GOLD_CAP, flash_a * 0.85)
            rim_c = GOLD_CAP if flash_a > 0.2 else blend(base_c, (255, 244, 186), 0.50)

            draw_rrect(draw, (x0 + 10, by0, x1 - 10, by1), r=5, fill=brick_c, outline=rim_c, width=1)
            draw.line((x0 + 16, by0 + 3, x1 - 16, by0 + 3), fill=GOLD_CAP, width=1)

        # Crisp $/hr Floating Badge smoothly anchored to settled_top (never teleports mid-air!)
        p_str = f"${prd:.1f}/hr" if prd < 10.0 else f"${prd:.0f}/hr"
        psw = draw.textbbox((0, 0), p_str, font=f_num)[2]
        badge_y1 = min(SHAFT_B - 14, settled_top - 8)
        badge_y0 = badge_y1 - 44
        if badge_y0 < press_bot + 10:
            badge_y0 = press_bot + 10
            badge_y1 = badge_y0 + 44
        draw_rrect(draw, (cx - psw // 2 - 14, badge_y0, cx + psw // 2 + 14, badge_y1), r=10, fill=(42, 28, 8), outline=GOLD_HI, width=2)
        draw.text((cx - psw // 2, badge_y0 + 5), p_str, font=f_num, fill=GOLD_HI)

        # Muted-friendly shareable rivalry callouts inside open shaft centers!
        pulse_pad = int(round(3.0 * math.sin(t * 5.2))) if mode == "FINAL_2023" else 0
        if k == "Japan" and 2005.0 <= yf <= 2013.5:
            gap_mid_y = (press_bot + badge_y0) // 2
            if badge_y0 - press_bot > 120:
                draw_rrect(draw, (x0 + 11, gap_mid_y - 34, x1 - 11, gap_mid_y + 34), r=12, fill=(10, 38, 52), outline=CYAN_FREE, width=2)
                t1, t2 = "LESS HRS", "than USA!"
                t1w = draw.textbbox((0, 0), t1, font=f_wk)[2]
                t2w = draw.textbbox((0, 0), t2, font=f_wk)[2]
                draw.text((cx - t1w // 2, gap_mid_y - 24), t1, font=f_wk, fill=CYAN_FREE)
                draw.text((cx - t2w // 2, gap_mid_y + 4), t2, font=f_wk, fill=TEXT_WHITE)

        if k == "India" and yf >= 2014.5:
            gap_mid_y = (press_bot + badge_y0) // 2
            if badge_y0 - press_bot > 120:
                draw_rrect(draw, (x0 + 11, gap_mid_y - 34, x1 - 11, gap_mid_y + 34), r=12, fill=(42, 16, 26), outline=PRESS_AMBER, width=2)
                t1, t2 = "+1,050h", "vs GER"
                t1w = draw.textbbox((0, 0), t1, font=f_cname)[2]
                t2w = draw.textbbox((0, 0), t2, font=f_wk)[2]
                draw.text((cx - t1w // 2, gap_mid_y - 26), t1, font=f_cname, fill=PRESS_AMBER)
                draw.text((cx - t2w // 2, gap_mid_y + 4), t2, font=f_wk, fill=TEXT_WHITE)

        if k == "Germany" and yf >= 2018.0:
            gap_mid_y = (press_bot + badge_y0) // 2
            if badge_y0 - press_bot > 110:
                draw_rrect(
                    draw,
                    (x0 + 12 - pulse_pad, gap_mid_y - 34 - pulse_pad, x1 - 12 + pulse_pad, gap_mid_y + 34 + pulse_pad),
                    r=12,
                    fill=(10, 42, 54),
                    outline=CYAN_FREE,
                    width=3 if mode == "FINAL_2023" else 2,
                )
                t1 = "-11 WKS"
                t2 = "vs USA!"
                t1w = draw.textbbox((0, 0), t1, font=f_cname)[2]
                t2w = draw.textbbox((0, 0), t2, font=f_wk)[2]
                draw.text((cx - t1w // 2, gap_mid_y - 26), t1, font=f_cname, fill=CYAN_FREE)
                draw.text((cx - t2w // 2, gap_mid_y + 4), t2, font=f_wk, fill=TEXT_WHITE)

    # 6. Golden Landing Sparks & Upward Cyan Release Steam
    for sx, sy, sa, skind in sparks_now:
        if skind == "gold":
            r = max(2, int(4 * sa))
            col = blend((180, 120, 20), GOLD_CAP, sa)
            draw.ellipse((int(sx) - r, int(sy) - r, int(sx) + r, int(sy) + r), fill=col)
        else:
            r = max(3, int(7 * (1.0 - 0.3 * sa)))
            col = blend((24, 38, 66), (170, 235, 255), sa * 0.75)
            draw.ellipse((int(sx) - r, int(sy) - r, int(sx) + r, int(sy) + r), fill=col)

    # 7. Clean Source Footer (y: 1784)
    foot = "SOURCE: OUR WORLD IN DATA · PENN WORLD TABLE 10.01 (1980–2023, PPP INT-$)"
    fw = draw.textbbox((0, 0), foot, font=f_tiny)[2]
    draw.text(((WIDTH - fw) // 2, 1784), foot, font=f_tiny, fill=TEXT_DIM)

    return np.asarray(img, dtype=np.uint8)


# ---------------------------------------------------------------------------
# Main Render Pipeline
# ---------------------------------------------------------------------------
def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    np.random.seed(42)

    print("[exp10] Building natural +0% voiceover & subtitle clauses...")
    voice, beat_windows, subtitles, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp10] Synced duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    print("[exp10] Simulating 240 Hz falling $2.5/hr Gold Bullion Bars & rising press steam...")
    frame_bricks, frame_sparks, clinks = simulate_bricks_and_steam(total_frames, beat_windows)
    print(f"[exp10] Simulated {len(clinks)} physical gold bar landings across 5 country vaults")

    print("[exp10] Mixing studio audio (voice + 112 BPM groove + stereo pentatonic ingot clinks)...")
    master_audio = synthesize_music_and_sfx(voice, clinks)

    print(f"[exp10] Encoding 1080x1920 H.264 + 48kHz AAC -> {OUT_VIDEO} ...")
    container = av.open(str(OUT_VIDEO), mode="w")
    v_stream = container.add_stream("libx264", rate=FPS)
    v_stream.width = WIDTH
    v_stream.height = HEIGHT
    v_stream.pix_fmt = "yuv420p"
    v_stream.options = {"crf": "18", "preset": "medium", "profile": "high"}

    a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    a_stream.bit_rate = 192000

    qa_targets = {
        0: "exp_press_1_1980.png",
        int(10.0 * FPS): "exp_press_2_1996.png",
        int(20.0 * FPS): "exp_press_3_2010.png",
        max(0, total_frames - 12): "exp_press_4_2023.png",
    }

    sub_idx = 0
    for fi in range(total_frames):
        t = fi / FPS
        yf, mode = year_at_time(t, beat_windows)
        vals = interp_year(yf)

        while sub_idx < len(subtitles) and subtitles[sub_idx][1] < t:
            sub_idx += 1
        active_sub = ""
        if sub_idx < len(subtitles) and subtitles[sub_idx][0] <= t <= subtitles[sub_idx][1]:
            active_sub = subtitles[sub_idx][2]

        rgb = render_frame(
            t=t,
            yf=yf,
            mode=mode,
            cur_vals=vals,
            bricks_now=frame_bricks[fi],
            sparks_now=frame_sparks[fi],
            spotlights=spotlight_countries(t, beat_windows),
            active_sub=active_sub,
        )
        if fi in qa_targets:
            Image.fromarray(rgb).save(OUT_DIR / qa_targets[fi])

        vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
        for pkt in v_stream.encode(vf):
            container.mux(pkt)

        if (fi + 1) % 210 == 0 or fi == total_frames - 1:
            print(f"  rendered {fi + 1}/{total_frames} frames (year {int(round(yf))})")

    for pkt in v_stream.encode(None):
        container.mux(pkt)

    chunk_sz = 1024
    total_samples = master_audio.shape[1]
    for s0 in range(0, total_samples, chunk_sz):
        chunk = np.ascontiguousarray(master_audio[:, s0 : s0 + chunk_sz])
        af = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
        af.sample_rate = SAMPLE_RATE
        af.pts = s0
        for pkt in a_stream.encode(af):
            container.mux(pkt)
    for pkt in a_stream.encode(None):
        container.mux(pkt)

    container.close()
    mb = OUT_VIDEO.stat().st_size / (1024 * 1024)
    print(f"[exp10] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
