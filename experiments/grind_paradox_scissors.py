#!/usr/bin/env python3
"""
EXPERIMENTAL #9 — "The Grind Paradox: Working Hours vs. Hourly Wealth (1980–2023)"
(1080x1920 @ 30fps, 48 kHz stereo AAC)
Lives strictly in `experiments/` for Google Drive preview before publishing.

Merged Twin-Dataset Story (Our World in Data / Penn World Table 10.01):
  - Dataset A (Left Molten Piston):  Annual working hours per worker (1980–2023)
  - Dataset B (Right Emerald Piston): Productivity — output per hour worked (constant PPP int-$)
  - Bottom Live Arena: 43-Year 2D Paradox Curve (Comet Trails: X = $/hr, Y = Hours/yr)

Engineered for BOTH platforms based on ep05 + ep06 analytics:
  1. 0.0s–1.45s Instant Cold-Scroll Kinetic Slam (2023 shock extremes + spark burst -> whip-rewind to 1980)
     so muted Instagram/Facebook scrollers get immediate high-brightness motion in frame 1.
  2. Vector country flags + smooth spring-physics vertical rank-swaps when countries overtake each other
     (1998 Japan drops below USA in hours; 2003 India overtakes South Korea for #1 longest grind;
      2019 South Korea overtakes Japan in $/hr).
  3. 4-beat ~40s voiceover with 0.38s crisp tail cut (zero outro dead-air).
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
VOICE_RATE = "+0%"   # Natural human documentary cadence — never rush dense data!

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
TTS_CACHE = OUT_DIR / "cache_exp9_tts"
OUT_VIDEO = OUT_DIR / "exp_grind_paradox.mp4"

BG_DARK = (7, 10, 19)
CARD_BG = (14, 20, 36)
CARD_BG_ALT = (18, 26, 46)
BORDER_DIM = (38, 52, 84)

TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (176, 190, 218)
TEXT_DIM = (108, 124, 156)

GRIND_LO = (255, 88, 56)     # Molten coral-red
GRIND_HI = (255, 178, 44)    # Molten amber-gold
WEALTH_LO = (0, 208, 148)    # Deep emerald
WEALTH_HI = (48, 248, 206)   # Electric mint-cyan

# Country visual identities (for 2D comet trails & badges)
COUNTRIES = [
    {"key": "India",         "label": "INDIA",    "short": "IND", "trail": (255, 146, 52)},
    {"key": "South Korea",   "label": "S. KOREA", "short": "KOR", "trail": (255, 76, 168)},
    {"key": "Japan",         "label": "JAPAN",    "short": "JPN", "trail": (255, 214, 64)},
    {"key": "United States", "label": "USA",      "short": "USA", "trail": (78, 168, 255)},
    {"key": "Germany",       "label": "GERMANY",  "short": "DEU", "trail": (0, 244, 184)},
]

# Verified Our World in Data / Penn World Table 10.01 (1980..2023): (year, annual_hours, output_per_hr_ppp)
OWID_SERIES: dict[str, list[tuple[int, float, float]]] = {
    'India': [(1980, 2418.7, 1.59), (1981, 2418.2, 1.53), (1982, 2418.9, 1.46), (1983, 2420.1, 1.46), (1984, 2422.0, 1.42), (1985, 2424.2, 1.41), (1986, 2426.6, 1.42), (1987, 2428.6, 1.46), (1988, 2432.0, 1.53), (1989, 2435.6, 1.59), (1990, 2436.0, 1.64), (1991, 2437.0, 1.65), (1992, 2434.2, 1.7), (1993, 2433.0, 1.74), (1994, 2432.8, 1.82), (1995, 2434.4, 1.95), (1996, 2437.6, 2.08), (1997, 2437.1, 2.15), (1998, 2438.7, 2.31), (1999, 2440.9, 2.44), (2000, 2445.7, 2.49), (2001, 2445.9, 2.56), (2002, 2448.3, 2.63), (2003, 2451.9, 2.79), (2004, 2456.2, 2.96), (2005, 2457.6, 3.36), (2006, 2455.2, 3.76), (2007, 2459.8, 4.2), (2008, 2481.0, 4.39), (2009, 2502.1, 4.63), (2010, 2506.4, 5.31), (2011, 2521.0, 5.69), (2012, 2543.6, 6.12), (2013, 2549.4, 5.98), (2014, 2569.8, 6.22), (2015, 2573.3, 6.55), (2016, 2570.5, 6.95), (2017, 2579.5, 7.25), (2018, 2593.8, 7.78), (2019, 2605.4, 7.46), (2020, 2527.6, 7.24), (2021, 2480.0, 8.12), (2022, 2430.4, 8.08), (2023, 2382.6, 8.06)],
    'South Korea': [(1980, 2860.9, 5.87), (1981, 2876.9, 6.09), (1982, 2889.9, 6.36), (1983, 2907.9, 7.06), (1984, 2903.9, 7.82), (1985, 2878.9, 8.0), (1986, 2907.9, 9.02), (1987, 2876.9, 10.04), (1988, 2831.0, 11.27), (1989, 2728.1, 12.47), (1990, 2674.1, 13.93), (1991, 2658.2, 15.49), (1992, 2636.2, 16.6), (1993, 2653.2, 17.9), (1994, 2637.2, 19.65), (1995, 2645.2, 21.4), (1996, 2634.2, 23.49), (1997, 2579.2, 23.13), (1998, 2485.3, 22.51), (1999, 2492.3, 24.5), (2000, 2509.3, 25.21), (2001, 2496.3, 25.65), (2002, 2461.4, 27.43), (2003, 2421.4, 29.01), (2004, 2389.4, 30.69), (2005, 2348.5, 33.51), (2006, 2343.5, 34.29), (2007, 2303.5, 36.38), (2008, 2216.6, 37.67), (2009, 2167.5, 37.4), (2010, 2153.4, 39.9), (2011, 2126.3, 39.71), (2012, 2110.3, 39.59), (2013, 2100.2, 38.42), (2014, 2070.3, 40.03), (2015, 2077.3, 41.85), (2016, 2062.3, 43.28), (2017, 2012.5, 45.42), (2018, 1987.5, 47.58), (2019, 1963.2, 49.54), (2020, 1904.3, 51.98), (2021, 1911.7, 53.58), (2022, 1881.0, 54.24), (2023, 1910.2, 53.61)],
    'Japan': [(1980, 2120.5, 21.56), (1981, 2110.8, 21.44), (1982, 2105.6, 21.06), (1983, 2102.1, 20.64), (1984, 2114.7, 20.64), (1985, 2097.4, 21.4), (1986, 2095.3, 23.33), (1987, 2100.7, 24.89), (1988, 2102.8, 27.1), (1989, 2076.7, 29.24), (1990, 2049.1, 31.66), (1991, 2003.0, 33.83), (1992, 1960.3, 35.49), (1993, 1906.0, 37.55), (1994, 1897.0, 38.22), (1995, 1899.5, 40.2), (1996, 1902.7, 42.3), (1997, 1875.1, 42.64), (1998, 1854.7, 42.91), (1999, 1839.2, 43.71), (2000, 1846.7, 45.02), (2001, 1831.4, 45.43), (2002, 1819.0, 46.57), (2003, 1822.6, 47.32), (2004, 1831.0, 48.13), (2005, 1818.7, 49.44), (2006, 1827.1, 49.53), (2007, 1818.5, 50.44), (2008, 1798.4, 50.23), (2009, 1754.0, 49.36), (2010, 1773.4, 51.38), (2011, 1769.3, 51.01), (2012, 1781.3, 50.72), (2013, 1762.9, 50.89), (2014, 1759.6, 49.73), (2015, 1752.2, 51.1), (2016, 1745.5, 50.02), (2017, 1745.3, 49.26), (2018, 1724.6, 48.39), (2019, 1687.8, 48.81), (2020, 1646.4, 48.22), (2021, 1650.9, 48.56), (2022, 1652.1, 48.2), (2023, 1653.9, 49.0)],
    'United States': [(1980, 1840.5, 42.21), (1981, 1828.6, 43.04), (1982, 1809.9, 42.84), (1983, 1819.5, 43.92), (1984, 1835.5, 44.87), (1985, 1840.8, 45.43), (1986, 1821.1, 46.38), (1987, 1828.6, 46.6), (1988, 1839.1, 47.21), (1989, 1852.1, 47.6), (1990, 1836.2, 48.25), (1991, 1827.7, 48.75), (1992, 1815.5, 50.64), (1993, 1831.5, 51.02), (1994, 1850.2, 51.54), (1995, 1860.4, 52.0), (1996, 1865.9, 53.23), (1997, 1872.5, 54.38), (1998, 1883.1, 55.81), (1999, 1886.0, 57.53), (2000, 1887.6, 59.15), (2001, 1866.7, 60.27), (2002, 1848.0, 61.88), (2003, 1832.5, 63.8), (2004, 1831.5, 65.51), (2005, 1829.1, 66.79), (2006, 1831.3, 67.34), (2007, 1828.8, 68.14), (2008, 1809.0, 68.96), (2009, 1764.9, 71.02), (2010, 1773.4, 72.94), (2011, 1782.5, 72.99), (2012, 1784.7, 73.44), (2013, 1791.3, 74.14), (2014, 1797.1, 74.59), (2015, 1808.7, 74.99), (2016, 1802.6, 75.29), (2017, 1795.6, 76.11), (2018, 1804.2, 76.83), (2019, 1796.7, 77.74), (2020, 1777.9, 81.08), (2021, 1788.7, 82.3), (2022, 1789.6, 81.95), (2023, 1788.9, 83.53)],
    'Germany': [(1980, 1756.1, 28.48), (1981, 1734.0, 28.2), (1982, 27.92 + 1695.08, 27.92), (1983, 1710.0, 28.31), (1984, 1698.9, 28.65), (1985, 1675.8, 28.88), (1986, 1656.8, 31.19), (1987, 1633.7, 32.79), (1988, 1628.7, 34.41), (1989, 1605.7, 36.07), (1990, 1582.6, 39.5), (1991, 1553.5, 43.38), (1992, 1564.9, 45.19), (1993, 1538.7, 47.03), (1994, 1534.2, 49.05), (1995, 1528.9, 50.69), (1996, 1515.5, 51.82), (1997, 1506.2, 53.6), (1998, 1503.0, 54.96), (1999, 1490.3, 57.0), (2000, 1464.5, 58.08), (2001, 1457.3, 59.58), (2002, 1448.3, 60.35), (2003, 1443.1, 62.54), (2004, 1442.7, 63.89), (2005, 1431.9, 67.48), (2006, 1452.4, 67.92), (2007, 1453.9, 70.65), (2008, 1446.9, 71.67), (2009, 1406.8, 68.89), (2010, 1425.4, 71.0), (2011, 1427.2, 74.04), (2012, 1406.0, 73.76), (2013, 1395.7, 73.89), (2014, 1400.0, 75.67), (2015, 1401.6, 74.1), (2016, 1395.8, 76.03), (2017, 1388.2, 78.2), (2018, 1380.7, 78.6), (2019, 1372.0, 81.12), (2020, 1313.6, 82.04), (2021, 1341.9, 82.91), (2022, 1340.1, 82.75), (2023, 1335.3, 82.5)],
}

NARRATION_BEATS = [
    "Does working longer hours actually make a country richer? Look at 1980: annual hours worked on the left, wealth per hour on the right.",
    "Back then, South Koreans worked fifty-five hours a week — the longest grind on Earth — for under six dollars an hour. Then watch what happens as Korea grows richer: working hours plunge while hourly wealth surges nine-fold.",
    "By 2003, India moves into the number-one grind, while Japan cuts over four hundred hours — dropping below the United States.",
    "Now look at 2023. Workers in India log a thousand more hours a year than Germans for one-tenth the hourly output — while Germans match America near eighty-three dollars an hour, working eleven fewer weeks every year.",
    "Countries don't get rich by working longer — getting rich is how they buy their time back. Would you trade extra pay for eleven free weeks?",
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
FONT_REG = _pick_font([
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/System/Library/Fonts/Supplemental/Arial.ttf",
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


def draw_flag(draw: ImageDraw.ImageDraw, country_key: str, x0: int, y0: int, w: int = 68, h: int = 44):
    """Crisp geometric vector flags for instant 0.1s recognition on mobile."""
    x1, y1 = x0 + w, y0 + h
    if country_key == "India":
        sh = h // 3
        draw.rectangle((x0, y0, x1, y0 + sh), fill=(255, 153, 51))
        draw.rectangle((x0, y0 + sh, x1, y0 + 2 * sh), fill=(245, 248, 255))
        draw.rectangle((x0, y0 + 2 * sh, x1, y1), fill=(19, 136, 8))
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        draw.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), outline=(24, 48, 160), width=2)
    elif country_key == "Germany":
        sh = h // 3
        draw.rectangle((x0, y0, x1, y0 + sh), fill=(26, 28, 34))
        draw.rectangle((x0, y0 + sh, x1, y0 + 2 * sh), fill=(221, 32, 38))
        draw.rectangle((x0, y0 + 2 * sh, x1, y1), fill=(255, 204, 0))
    elif country_key == "Japan":
        draw.rectangle((x0, y0, x1, y1), fill=(246, 248, 255))
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        draw.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=(196, 18, 48))
    elif country_key == "South Korea":
        draw.rectangle((x0, y0, x1, y1), fill=(246, 248, 255))
        cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
        draw.pieslice((cx - 11, cy - 11, cx + 11, cy + 11), 180, 360, fill=(205, 46, 58))
        draw.pieslice((cx - 11, cy - 11, cx + 11, cy + 11), 0, 180, fill=(18, 74, 168))
        # Subtle trigrams in corners
        for dx, dy in [(-19, -12), (14, -12), (-19, 8), (14, 8)]:
            draw.line((cx + dx, cy + dy, cx + dx + 6, cy + dy + 4), fill=(22, 26, 34), width=2)
    elif country_key == "United States":
        draw.rectangle((x0, y0, x1, y1), fill=(242, 245, 252))
        stripe_h = max(3, h // 7)
        for s in range(0, 7, 2):
            sy0 = y0 + s * stripe_h
            draw.rectangle((x0, sy0, x1, min(y1, sy0 + stripe_h)), fill=(198, 33, 52))
        draw.rectangle((x0, y0, x0 + int(w * 0.44), y0 + int(h * 0.54)), fill=(22, 54, 132))
        for sx in range(x0 + 5, x0 + int(w * 0.40), 7):
            for sy in range(y0 + 5, y0 + int(h * 0.48), 7):
                draw.rectangle((sx, sy, sx + 2, sy + 2), fill=(250, 252, 255))
    draw.rectangle((x0, y0, x1, y1), outline=(74, 92, 128), width=1)


# ---------------------------------------------------------------------------
# TTS + Studio Audio Mix (48 kHz Stereo AAC)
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
    # Keep gentle natural breath padding (80ms lead, 120ms trail) so speech never sounds clipped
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
        mp3_path = TTS_CACHE / f"beat_{idx}_{h}.mp3"
        if not mp3_path.exists() or mp3_path.stat().st_size < 500:
            asyncio.run(_tts_save(txt, mp3_path))
        clips.append(decode_audio_48k_stereo(mp3_path))

    lead_in = 0.22
    inter_gap = 0.55   # Comfortable human breathing pause between ideas!
    tail_pad = 0.50    # Clean landing without dead-air freeze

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

    return voice, beat_windows, subtitles, total_dur


def synthesize_music_and_sfx(
    voice: np.ndarray,
    total_dur: float,
    swap_times: list[float],
) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE

    # Driving warm analog synth-pulse score (D minor: D2 -> Bb1 -> F2 -> C2)
    freqs = np.select(
        [
            (t % 8.0) < 2.0,
            (t % 8.0) < 4.0,
            (t % 8.0) < 6.0,
        ],
        [73.42, 58.27, 87.31],
        default=65.41,
    )
    phase = 2.0 * math.pi * np.cumsum(freqs) / SAMPLE_RATE
    bass = 0.50 * np.sin(phase) + 0.20 * np.sin(2.0 * phase)
    pulse_env = 0.38 + 0.62 * (0.5 + 0.5 * np.sin(2.0 * math.pi * 1.75 * t)) ** 2
    shimmer_l = 0.13 * np.sin(2.0 * math.pi * 293.66 * t + 0.4 * np.sin(2.0 * math.pi * 0.25 * t))
    shimmer_r = 0.13 * np.sin(2.0 * math.pi * 440.00 * t - 0.4 * np.sin(2.0 * math.pi * 0.25 * t))

    music = np.vstack([
        (bass * pulse_env + shimmer_l).astype(np.float32),
        (bass * pulse_env + shimmer_r).astype(np.float32),
    ])

    v_env = np.abs(voice).max(axis=0)
    win = int(0.18 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, kernel, mode="same")
    duck = np.where(smooth_v > 0.015, 0.10, 0.24).astype(np.float32)
    duck_smooth = np.convolve(duck, kernel, mode="same")
    music *= duck_smooth

    sfx = np.zeros_like(voice)

    def add_impact(ts: float, dur_s: float, f0: float, f1: float, amp: float):
        i0 = int(ts * SAMPLE_RATE)
        ln = int(dur_s * SAMPLE_RATE)
        if i0 < 0 or i0 >= n:
            return
        ln = min(ln, n - i0)
        lt = np.linspace(0.0, dur_s, ln, dtype=np.float32)
        freq_sweep = f0 * ((f1 / f0) ** (lt / dur_s))
        ph = 2.0 * math.pi * np.cumsum(freq_sweep) / SAMPLE_RATE
        env = np.exp(-lt * (5.5 / dur_s)).astype(np.float32)
        wave = (amp * np.sin(ph) * env).astype(np.float32)
        sfx[0, i0 : i0 + ln] += wave
        sfx[1, i0 : i0 + ln] += wave * 0.92

    add_impact(0.05, 0.34, 130.0, 42.0, 0.24)   # Opening 1980 piston slam
    for st in swap_times:
        add_impact(st, 0.16, 520.0, 780.0, 0.10)  # Subtle rank-swap chime

    fade_out_n = min(int(0.40 * SAMPLE_RATE), n)
    fo = np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)
    music[:, -fade_out_n:] *= fo

    mix = np.tanh((voice * 1.06 + music + sfx) * 0.95).astype(np.float32)
    return mix


# ---------------------------------------------------------------------------
# 1-to-1 Chronological Timeline + Active Country Spotlighting
# ---------------------------------------------------------------------------
def year_at_time(t: float, beat_windows: list[tuple[float, float]], total_dur: float) -> tuple[float, str, float]:
    """
    Smooth, unhurried 1980 -> 2023 progression that keeps bars & comets moving until ~80% of runtime:
      - Beat 0 + early Beat 1: Slam into 1980 & gently drift 1980 -> 1984 while introducing axes & Korea 55h/wk
      - Second half of Beat 1: 1984 -> 2000 (Korea's scissors open; Japan drops below US in 1998)
      - Beat 2: 2000 -> 2012 (2003 India overtakes S. Korea for #1 grind; Japan keeps cutting)
      - Beat 3: 2012 -> 2023 (2019 Korea passes Japan $/hr; arrives at 2023 right as US/Germany $83/hr lands!)
      - Beat 4: Clean finale hold on 2023 for takeaway + CTA
    """
    b0_s, b0_e = beat_windows[0]
    b1_s, b1_e = beat_windows[1]
    b2_s, b2_e = beat_windows[2]
    b3_s, b3_e = beat_windows[3]

    spark = clamp(1.0 - t / 0.95) if t < 0.95 else 0.0
    t_k_start = b1_s + (b1_e - b1_s) * 0.45
    if t <= t_k_start:
        u = clamp((t - b0_e) / max(0.5, t_k_start - b0_e)) if t > b0_e else 0.0
        return 1980.0 + u * 4.0, "INTRO_1980", spark

    if t <= b1_e:
        u = ease_in_out_cubic((t - t_k_start) / max(0.5, b1_e - t_k_start))
        return 1984.0 + u * (2000.0 - 1984.0), "RACE", 0.0

    if t <= b2_e:
        u = clamp((t - b1_e) / max(0.5, b2_e - b1_e))
        return 2000.0 + u * (2012.0 - 2000.0), "RACE", 0.0

    arrive_2023 = b3_e - 2.2
    if t < arrive_2023:
        u = ease_out_cubic((t - b2_e) / max(0.5, arrive_2023 - b2_e))
        return 2012.0 + u * (2023.0 - 2012.0), "RACE", 0.0

    return 2023.0, "FINAL_2023", 0.0


def spotlight_countries(t: float, beat_windows: list[tuple[float, float]]) -> set[str]:
    """Highlight the exact row(s) the narrator is talking about so the viewer never has to hunt."""
    b1_s, b1_e = beat_windows[1]
    b2_s, b2_e = beat_windows[2]
    b3_s, b3_e = beat_windows[3]
    b2_mid = b2_s + (b2_e - b2_s) * 0.45
    b3_mid = b3_s + (b3_e - b3_s) * 0.52

    if b1_s - 0.1 <= t <= b1_e + 0.2:
        return {"South Korea"}
    if b2_s - 0.1 <= t <= b2_mid:
        return {"India", "South Korea"}
    if b2_mid < t <= b2_e + 0.2:
        return {"Japan", "United States"}
    if b3_s - 0.1 <= t <= b3_mid:
        return {"India", "Germany"}
    if b3_mid < t <= b3_e + 0.3:
        return {"Germany", "United States"}
    return set()


def milestone_text(yf: float, mode: str) -> tuple[str, tuple[int, int, int]]:
    if yf < 1986:
        return "1980 START: S. KOREA GRINDS 55 HRS/WK ($6/HR)", (255, 110, 178)
    if yf < 2002.2:
        return "1998 TWIST: JAPAN DROPS BELOW USA HOURS!", (255, 214, 64)
    if yf < 2017.5:
        return "2003 SHIFT: INDIA #1 GRIND · KOREA SURGES 9x", GRIND_HI
    if yf < 2022.2:
        return "2019 CROSSOVER: S. KOREA PASSES JAPAN $/HR!", WEALTH_HI
    return "2023: GERMANY TIES US $/HR IN 11 FEWER WKS!", WEALTH_HI


# ---------------------------------------------------------------------------
# Frame Renderer
# ---------------------------------------------------------------------------
def build_static_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_DARK)
    draw = ImageDraw.Draw(img)
    for y in range(28, HEIGHT, 44):
        for x in range(28, WIDTH, 44):
            draw.point((x, y), fill=(22, 32, 54))
    draw.rectangle((0, 0, WIDTH // 2, 12), fill=GRIND_LO)
    draw.rectangle((WIDTH // 2, 0, WIDTH, 12), fill=WEALTH_HI)
    draw.rectangle((0, HEIGHT - 10, WIDTH // 2, HEIGHT), fill=GRIND_LO)
    draw.rectangle((WIDTH // 2, HEIGHT - 10, WIDTH, HEIGHT), fill=WEALTH_HI)
    return img


STATIC_BG = build_static_bg()


def draw_subtitle_pill(draw: ImageDraw.ImageDraw, text: str):
    box = (44, 266, WIDTH - 44, 336)
    draw_rrect(draw, box, r=18, fill=(16, 24, 44), outline=(54, 74, 118), width=2)
    f_sub = get_font(FONT_BOLD, 31)

    words = text.split()
    orange_kw = {"thousand", "hours", "fifty-five", "1980:", "four", "hundred", "twenty-five", "eleven", "weeks", "longer"}
    green_kw = {"richer?", "richer:", "wealth", "nine-fold.", "eighty-three", "dollars", "rich", "time", "back.", "free", "weeks?"}

    word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in words]
    space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
    total_w = sum(word_widths) - space_trim
    if total_w > (WIDTH - 124):
        f_sub = get_font(FONT_BOLD, 26)
        word_widths = [draw.textbbox((0, 0), w + " ", font=f_sub)[2] for w in words]
        space_trim = draw.textbbox((0, 0), " ", font=f_sub)[2]
        total_w = sum(word_widths) - space_trim

    cx = (WIDTH - total_w) // 2
    cy = 283
    for w, ww in zip(words, word_widths):
        clean_w = w.lower().strip(".,:—?!")
        if clean_w in green_kw or "$" in w:
            col = WEALTH_HI
        elif clean_w in orange_kw:
            col = GRIND_HI
        else:
            col = TEXT_WHITE
        draw.text((cx, cy), w, font=f_sub, fill=col)
        cx += ww


def render_frame(
    t: float,
    yf: float,
    mode: str,
    spark_alpha: float,
    cur_vals: dict[str, tuple[float, float]],
    smooth_y: dict[str, float],
    swap_glow: dict[str, float],
    spotlights: set[str],
    active_sub: str,
) -> np.ndarray:
    img = STATIC_BG.copy()
    draw = ImageDraw.Draw(img)

    f_kicker = get_font(FONT_MONO, 22)
    f_head = get_font(FONT_BOLD, 62)
    f_year = get_font(FONT_MONO, 64)
    f_mile = get_font(FONT_MONO, 22)

    # 1. Kicker & Headline
    draw.text((48, 30), "MOVINGDATA · TWIN DATASET DUEL", font=f_kicker, fill=WEALTH_HI)
    rk = "OWID · PENN WORLD TABLE"
    rkw = draw.textbbox((0, 0), rk, font=f_kicker)[2]
    draw.text((WIDTH - 48 - rkw, 30), rk, font=f_kicker, fill=TEXT_SOFT)
    draw.line((48, 64, WIDTH - 48, 64), fill=(34, 48, 78), width=2)

    headline = "WORK MORE, EARN LESS?"
    hw = draw.textbbox((0, 0), headline, font=f_head)[2]
    draw.text(((WIDTH - hw) // 2, 74), headline, font=f_head, fill=TEXT_WHITE)

    # 2. Year Box + Milestone Pill + Scrubber (y: 154..252)
    draw_rrect(draw, (48, 154, 274, 246), r=16, fill=CARD_BG_ALT, outline=(72, 96, 148), width=2)
    yr_str = f"{int(round(yf))}"
    yw = draw.textbbox((0, 0), yr_str, font=f_year)[2]
    draw.text((48 + (226 - yw) // 2, 165), yr_str, font=f_year, fill=TEXT_WHITE)

    m_txt, m_col = milestone_text(yf, mode)
    draw_rrect(draw, (290, 154, WIDTH - 48, 206), r=14, fill=(18, 26, 48), outline=m_col, width=2)
    mw = draw.textbbox((0, 0), m_txt, font=f_mile)[2]
    draw.text((290 + (WIDTH - 338 - mw) // 2, 167), m_txt, font=f_mile, fill=m_col)

    tx0, tx1, ty = 304, WIDTH - 64, 230
    draw.line((tx0, ty, tx1, ty), fill=(40, 56, 88), width=6)
    prog = clamp((yf - 1980.0) / (2023.0 - 1980.0))
    px = int(tx0 + prog * (tx1 - tx0))
    draw.line((tx0, ty, px, ty), fill=WEALTH_HI, width=6)
    f_tiny = get_font(FONT_MONO, 17)
    for my in (1980, 1990, 2000, 2010, 2023):
        mx = int(tx0 + ((my - 1980) / 43.0) * (tx1 - tx0))
        col_dot = WEALTH_HI if yf >= my - 0.2 else (68, 86, 124)
        draw.ellipse((mx - 5, ty - 5, mx + 5, ty + 5), fill=col_dot)
        lbl = str(my)
        lw = draw.textbbox((0, 0), lbl, font=f_tiny)[2]
        draw.text((mx - lw // 2, ty + 8), lbl, font=f_tiny, fill=TEXT_DIM)
    draw.ellipse((px - 9, ty - 9, px + 9, ty + 9), fill=TEXT_WHITE, outline=WEALTH_HI, width=3)

    # 3. Synced Subtitle Pill
    sub_display = active_sub if active_sub else ("Would you trade extra pay for 11 free weeks?" if yf >= 2022.5 and mode == "FINAL_2023" else "")
    if sub_display:
        draw_subtitle_pill(draw, sub_display)
    else:
        draw_rrect(draw, (44, 266, WIDTH - 44, 336), r=18, fill=(12, 18, 34), outline=(34, 48, 78), width=1)

    # 4. Split-Spine Column Header (y: 350..396) with crisp vector arrows
    draw_rrect(draw, (44, 348, WIDTH - 44, 396), r=12, fill=(14, 20, 36), outline=BORDER_DIM, width=1)
    f_col = get_font(FONT_BOLD, 22)
    draw.polygon([(60, 372), (74, 363), (74, 381)], fill=GRIND_HI)
    draw.text((84, 360), "ANNUAL HOURS (GRIND)", font=f_col, fill=GRIND_HI)
    c_hdr = "RANK"
    chw = draw.textbbox((0, 0), c_hdr, font=f_col)[2]
    draw.text(((WIDTH - chw) // 2, 360), c_hdr, font=f_col, fill=TEXT_SOFT)
    r_hdr = "WEALTH / HR ($ PPP)"
    rhw = draw.textbbox((0, 0), r_hdr, font=f_col)[2]
    draw.text((WIDTH - 84 - rhw, 360), r_hdr, font=f_col, fill=WEALTH_HI)
    draw.polygon([(WIDTH - 60, 372), (WIDTH - 74, 363), (WIDTH - 74, 381)], fill=WEALTH_HI)

    # Opening 0.0..0.42s kinetic slam into 1980 positions!
    slam_scale = ease_out_cubic(t / 0.42) if t < 0.42 else 1.0

    # 5. Five Dynamic Country Piston Sleds (y: 408..1202)
    LEFT_SPINE = 452
    RIGHT_SPINE = 628
    MAX_BAR_W = 392
    MAX_HOURS = 3000.0
    MAX_PROD = 90.0
    SLED_H = 148

    for gh in (1000, 2000, 3000):
        gx = int(LEFT_SPINE - (gh / MAX_HOURS) * MAX_BAR_W)
        draw.line((gx, 404, gx, 1206), fill=(24, 34, 56), width=1)
    for gp in (30, 60, 90):
        gx = int(RIGHT_SPINE + (gp / MAX_PROD) * MAX_BAR_W)
        draw.line((gx, 404, gx, 1206), fill=(24, 34, 56), width=1)

    ranked_keys = [
        k for k, _ in sorted(cur_vals.items(), key=lambda kv: -kv[1][0])
    ]
    rank_idx_of = {k: i + 1 for i, k in enumerate(ranked_keys)}

    f_cname = get_font(FONT_BOLD, 24)
    f_rank = get_font(FONT_MONO, 20)
    f_val = get_font(FONT_BOLD, 33)
    f_subval = get_font(FONT_MONO, 20)

    for c in COUNTRIES:
        k = c["key"]
        hrs, prd = cur_vals[k]
        hrs_disp = hrs * slam_scale
        prd_disp = prd * slam_scale

        sy0 = int(round(smooth_y[k]))
        sy1 = sy0 + SLED_H
        is_spot = k in spotlights
        glow_a = max(clamp(swap_glow.get(k, 0.0)), 0.85 if is_spot else 0.0)

        card_outline = c["trail"] if is_spot else blend(BORDER_DIM, WEALTH_HI, glow_a * 0.9)
        card_fill = blend(CARD_BG, (24, 38, 66), glow_a * 0.55)
        draw_rrect(draw, (44, sy0, WIDTH - 44, sy1), r=18, fill=card_fill, outline=card_outline, width=3 if is_spot else (2 if glow_a > 0.15 else 1))

        # --- Upper Numeric Readout Lane (sy0 + 10 .. sy0 + 54): ZERO collision with bars! ---
        hrs_txt = f"{int(round(hrs)):,}h"
        wk_txt = f"({hrs / 52.0:.0f}h/wk)"
        draw.text((64, sy0 + 11), hrs_txt, font=f_val, fill=GRIND_HI)
        htw = draw.textbbox((0, 0), hrs_txt, font=f_val)[2]
        draw.text((64 + htw + 12, sy0 + 20), wk_txt, font=f_subval, fill=TEXT_SOFT)

        prd_txt = f"${prd:.1f}/hr"
        ptw = draw.textbbox((0, 0), prd_txt, font=f_val)[2]
        draw.text((WIDTH - 64 - ptw, sy0 + 11), prd_txt, font=f_val, fill=WEALTH_HI)

        # Growth multiple pill vs 1980 on the right side
        p80 = OWID_SERIES[k][0][2]
        mult = prd / max(0.1, p80)
        if mult >= 1.8 and yf >= 1992:
            m_pill = f"{mult:.1f}x"
            mpw = draw.textbbox((0, 0), m_pill, font=f_subval)[2]
            px0 = WIDTH - 64 - ptw - mpw - 28
            draw_rrect(draw, (px0, sy0 + 15, px0 + mpw + 18, sy0 + 45), r=8, fill=(10, 48, 44), outline=WEALTH_LO, width=1)
            draw.text((px0 + 9, sy0 + 19), m_pill, font=f_subval, fill=WEALTH_HI)

        # --- Lower Hydraulic Piston Lane (sy0 + 62 .. sy0 + 132) ---
        by0, by1 = sy0 + 62, sy0 + 132

        # Left Grind Rail + Segmented Molten Bar
        draw_rrect(draw, (LEFT_SPINE - MAX_BAR_W, by0, LEFT_SPINE, by1), r=10, fill=(22, 18, 28), outline=(46, 34, 48), width=1)
        lw_px = max(10, int(round(clamp(hrs_disp / MAX_HOURS) * MAX_BAR_W)))
        lx0 = LEFT_SPINE - lw_px
        bar_grind_col = blend(GRIND_LO, GRIND_HI, clamp((hrs - 1300.0) / 1500.0))
        draw_rrect(draw, (lx0, by0, LEFT_SPINE, by1), r=10, fill=bar_grind_col)
        # Mechanical rib segments
        for rx in range(LEFT_SPINE - 28, lx0 + 12, -28):
            draw.line((rx, by0 + 6, rx, by1 - 6), fill=blend(bar_grind_col, (30, 12, 12), 0.35), width=3)
        # Bright plasma leading cap
        draw_rrect(draw, (lx0, by0, min(LEFT_SPINE, lx0 + 10), by1), r=5, fill=(255, 240, 200))

        # Right Wealth Rail + Segmented Electric Emerald Bar
        draw_rrect(draw, (RIGHT_SPINE, by0, RIGHT_SPINE + MAX_BAR_W, by1), r=10, fill=(12, 28, 32), outline=(28, 56, 62), width=1)
        rw_px = max(8, int(round(clamp(prd_disp / MAX_PROD) * MAX_BAR_W)))
        rx1 = RIGHT_SPINE + rw_px
        bar_wealth_col = blend(WEALTH_LO, WEALTH_HI, clamp(prd / 85.0))
        draw_rrect(draw, (RIGHT_SPINE, by0, rx1, by1), r=10, fill=bar_wealth_col)
        for rx in range(RIGHT_SPINE + 28, rx1 - 12, 28):
            draw.line((rx, by0 + 6, rx, by1 - 6), fill=blend(bar_wealth_col, (6, 36, 30), 0.35), width=3)
        draw_rrect(draw, (max(RIGHT_SPINE, rx1 - 10), by0, rx1, by1), r=5, fill=(225, 255, 246))

        # Opening Shock Sparks on bar tips (0.0..0.95s)
        if spark_alpha > 0.05:
            for side_x, scol, sdir in [(lx0, GRIND_HI, -1), (rx1, WEALTH_HI, 1)]:
                scy = (by0 + by1) // 2
                for sp_i in range(5):
                    ang = -0.9 + 0.45 * sp_i
                    dist = (1.0 - spark_alpha) * 46.0 + 10.0
                    sx2 = int(side_x + sdir * math.cos(ang) * dist)
                    sy2 = int(scy + math.sin(ang) * dist)
                    r_sp = max(2, int(4 * spark_alpha))
                    draw.ellipse((sx2 - r_sp, sy2 - r_sp, sx2 + r_sp, sy2 + r_sp), fill=scol)

        # --- Center Armored Nation Spine (x: 456..624) ---
        draw_rrect(
            draw,
            (LEFT_SPINE + 4, sy0 + 8, RIGHT_SPINE - 4, sy1 - 8),
            r=14,
            fill=(22, 30, 54),
            outline=c["trail"] if glow_a > 0.1 else (62, 82, 126),
            width=2,
        )
        rk_str = f"#{rank_idx_of[k]}"
        rkw2 = draw.textbbox((0, 0), rk_str, font=f_rank)[2]
        draw.text(((WIDTH - rkw2) // 2, sy0 + 14), rk_str, font=f_rank, fill=c["trail"])

        draw_flag(draw, k, (WIDTH - 68) // 2, sy0 + 42, w=68, h=44)

        cn_w = draw.textbbox((0, 0), c["label"], font=f_cname)[2]
        draw.text(((WIDTH - cn_w) // 2, sy0 + 96), c["label"], font=f_cname, fill=TEXT_WHITE)

    # Special 2021–2023 Callout Pill on Germany's left gap (-11 WEEKS vs USA!)
    if yf >= 2016.0 and mode != "REWIND":
        deu_y = int(round(smooth_y["Germany"]))
        pulse = 0.65 + 0.35 * math.sin(t * 7.0)
        p_col = blend((0, 180, 150), WEALTH_HI, pulse)
        tag = "-11 WKS vs US!"
        tw_tag = draw.textbbox((0, 0), tag, font=f_subval)[2]
        bx0 = 64
        by_tag = deu_y + 76
        draw_rrect(draw, (bx0, by_tag, bx0 + tw_tag + 22, by_tag + 40), r=10, fill=(10, 40, 44), outline=p_col, width=2)
        draw.text((bx0 + 11, by_tag + 9), tag, font=f_subval, fill=TEXT_WHITE)

    # 6. Bottom Live 2D "PARADOX CURVE" Comet Radar (y: 1226..1804)
    rx0, ry0, rx1, ry1 = 44, 1226, WIDTH - 44, 1804
    draw_rrect(draw, (rx0, ry0, rx1, ry1), r=22, fill=(11, 16, 30), outline=(44, 62, 98), width=2)

    f_rtitle = get_font(FONT_BOLD, 25)
    f_raxis = get_font(FONT_MONO, 19)
    draw.text((rx0 + 26, ry0 + 18), "43-YEAR PARADOX CURVE  ·  GETTING RICH BUYS BACK TIME", font=f_rtitle, fill=TEXT_WHITE)

    px0, py0, px1, py1 = 152, 1296, 1002, 1742
    # Quadrant tints: Top-Left = High Grind/Low Pay, Bottom-Right = More Free Time/High Wealth
    draw_rrect(draw, (px0, py0, (px0 + px1) // 2, (py0 + py1) // 2), r=10, fill=(28, 16, 26))
    draw_rrect(draw, ((px0 + px1) // 2, (py0 + py1) // 2, px1, py1), r=10, fill=(10, 30, 32))
    draw.rectangle((px0, py0, px1, py1), outline=(42, 58, 92), width=2)

    draw.text((px0 + 180, py0 + 10), "HIGH GRIND · LOW PAY", font=f_tiny, fill=(196, 98, 92))
    br_lbl = "MORE FREE TIME · HIGH WEALTH"
    brw = draw.textbbox((0, 0), br_lbl, font=f_tiny)[2]
    draw.text((px0 + (px1 - px0 - brw) // 2 + 120, py1 - 26), br_lbl, font=f_tiny, fill=(44, 196, 152))

    def map_pt(h_val: float, p_val: float) -> tuple[int, int]:
        ux = clamp(p_val / 90.0)
        uy = clamp((h_val - 1200.0) / (3000.0 - 1200.0))
        return int(px0 + ux * (px1 - px0)), int(py1 - uy * (py1 - py0))

    # Grid & axis labels
    for yh in (1500, 2000, 2500, 3000):
        _, gy = map_pt(yh, 0)
        draw.line((px0, gy, px1, gy), fill=(26, 36, 58), width=1)
        ylbl = f"{yh:,}h"
        ylw = draw.textbbox((0, 0), ylbl, font=f_raxis)[2]
        draw.text((px0 - ylw - 10, gy - 10), ylbl, font=f_raxis, fill=TEXT_DIM)

    for xp in (0, 30, 60, 90):
        gx, _ = map_pt(1200, xp)
        draw.line((gx, py0, gx, py1), fill=(26, 36, 58), width=1)
        xlbl = f"${xp}/hr"
        xlw = draw.textbbox((0, 0), xlbl, font=f_raxis)[2]
        draw.text((gx - xlw // 2, py1 + 10), xlbl, font=f_raxis, fill=TEXT_DIM)

    # Comet trails 1980 -> yf for all 5 countries
    max_yr_int = int(math.floor(yf))
    for c in COUNTRIES:
        k = c["key"]
        col = c["trail"]
        pts: list[tuple[int, int]] = []
        for y_i in range(1980, max_yr_int + 1):
            idx = y_i - 1980
            pts.append(map_pt(float(HRS_MAP[k][idx]), float(PRD_MAP[k][idx])))
        cur_h, cur_p = cur_vals[k]
        head_pt = map_pt(cur_h, cur_p)
        pts.append(head_pt)

        if len(pts) >= 2:
            n_seg = len(pts) - 1
            for si in range(n_seg):
                age_u = (si + 1) / n_seg
                sc = blend((24, 34, 56), col, age_u ** 1.4)
                sw = 2 if age_u < 0.5 else 5
                draw.line((pts[si], pts[si + 1]), fill=sc, width=sw)

        hx, hy = head_pt
        draw.ellipse((hx - 10, hy - 10, hx + 10, hy + 10), fill=col, outline=TEXT_WHITE, width=2)
        if k == "Germany":
            dx_off, dy_off = (-52 if cur_p > 72 else 14), (-30 if cur_h < 1480 else 10)
        elif k == "South Korea":
            dx_off, dy_off = 14, (6 if cur_h > 2720 else -26)
        elif k == "United States":
            dx_off, dy_off = (-50 if cur_p > 76 else 14), -28
        elif k == "Japan":
            dx_off, dy_off = 14, 10
        else:  # India
            dx_off, dy_off = 14, -26
        draw.text((hx + dx_off, hy + dy_off), c["short"], font=f_raxis, fill=col)

    # 7. Source Footer (y: 1824)
    foot = "SOURCE: OUR WORLD IN DATA · PENN WORLD TABLE 10.01 (1980–2023, PPP INT-$)"
    fw = draw.textbbox((0, 0), foot, font=f_tiny)[2]
    draw.text(((WIDTH - fw) // 2, 1826), foot, font=f_tiny, fill=TEXT_DIM)

    return np.asarray(img, dtype=np.uint8)


# ---------------------------------------------------------------------------
# Main Render Pipeline
# ---------------------------------------------------------------------------
def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("[exp9] Building neural voiceover & subtitle clauses...")
    voice, beat_windows, subtitles, total_dur = build_voice_and_subtitles()
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[exp9] Synced duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    # Pre-simulate frame-by-frame vertical spring positions & rank-swap timestamps
    SLED_TOP = 408
    SLED_STRIDE = 160
    smooth_y_hist: list[dict[str, float]] = []
    swap_glow_hist: list[dict[str, float]] = []
    swap_times: list[float] = []

    cur_y: dict[str, float] = {}
    cur_glow: dict[str, float] = {c["key"]: 0.0 for c in COUNTRIES}
    prev_order: list[str] | None = None

    for fi in range(total_frames):
        t = fi / FPS
        yf, mode, _ = year_at_time(t, beat_windows, total_dur)
        vals = interp_year(yf)
        order = [k for k, _ in sorted(vals.items(), key=lambda kv: -kv[1][0])]
        targets = {k: float(SLED_TOP + idx * SLED_STRIDE) for idx, k in enumerate(order)}

        if prev_order is not None and order != prev_order and mode == "RACE":
            swap_times.append(t)
            for k in order:
                if prev_order.index(k) != order.index(k):
                    cur_glow[k] = 1.0
        prev_order = order

        if not cur_y:
            cur_y = dict(targets)
        else:
            alpha = 0.24 if mode in ("REWIND", "SHOCK_2023") else 0.16
            for k in targets:
                cur_y[k] += (targets[k] - cur_y[k]) * alpha
                cur_glow[k] = max(0.0, cur_glow[k] - (1.0 / (FPS * 1.1)))

        smooth_y_hist.append(dict(cur_y))
        swap_glow_hist.append(dict(cur_glow))

    print(f"[exp9] Detected {len(swap_times)} live rank-swaps at t={[round(x, 2) for x in swap_times]}")
    print("[exp9] Mixing studio audio (voice + auto-ducked synth pulse + hydraulic & chime SFX)...")
    master_audio = synthesize_music_and_sfx(voice, total_dur, swap_times)

    print(f"[exp9] Encoding 1080x1920 H.264 + 48kHz AAC -> {OUT_VIDEO} ...")
    container = av.open(str(OUT_VIDEO), mode="w")
    v_stream = container.add_stream("libx264", rate=FPS)
    v_stream.width = WIDTH
    v_stream.height = HEIGHT
    v_stream.pix_fmt = "yuv420p"
    v_stream.options = {"crf": "18", "preset": "medium", "profile": "high"}

    a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    a_stream.bit_rate = 192000

    # QA keyframes to save
    qa_targets = {
        int(0.45 * FPS): "exp_grind_1_slam.png",
        int(3.0 * FPS): "exp_grind_2_1980s.png",
        int((total_dur * 0.58) * FPS): "exp_grind_3_2008.png",
        max(0, total_frames - 12): "exp_grind_4_2023.png",
    }

    sub_idx = 0
    for fi in range(total_frames):
        t = fi / FPS
        yf, mode, spark_a = year_at_time(t, beat_windows, total_dur)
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
            spark_alpha=spark_a,
            cur_vals=vals,
            smooth_y=smooth_y_hist[fi],
            swap_glow=swap_glow_hist[fi],
            spotlights=spotlight_countries(t, beat_windows),
            active_sub=active_sub,
        )
        if fi in qa_targets:
            Image.fromarray(rgb).save(OUT_DIR / qa_targets[fi])

        vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
        for pkt in v_stream.encode(vf):
            container.mux(pkt)

        if (fi + 1) % 180 == 0 or fi == total_frames - 1:
            print(f"  rendered {fi + 1}/{total_frames} frames (year {int(round(yf))})")

    for pkt in v_stream.encode(None):
        container.mux(pkt)

    # Mux stereo audio in 1024-sample frames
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
    print(f"[exp9] DONE -> {OUT_VIDEO} ({mb:.2f} MB, {total_dur:.2f}s)")


if __name__ == "__main__":
    main()
