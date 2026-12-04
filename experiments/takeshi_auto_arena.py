#!/usr/bin/env python3
"""
EXPERIMENTAL #11 — "Takeshi's Traffic Arena" 4-Language Regional Reels Prototype
(1080x1920 @ 30fps, 48 kHz stereo AAC)
Lives strictly in `experiments/` for Google Drive preview before publishing.

Validates the regional auto/cab driver Reels format across 4 Indian dialects:
  - bhojpuri   (Devanagari, hi-IN-MadhurNeural, Fiery Saffron-Gold channel theme)
  - hyderabadi (Devanagari Dakhini, hi-IN-MadhurNeural, Royal Emerald-Cyan theme)
  - telugu     (Telugu script, te-IN-MohanNeural, Electric Crimson-Gold theme)
  - kannada    (Kannada script, kn-IN-GaganNeural, Mysuru Gold & Red theme)

Enforces all LEARNINGS.md laws:
  - Motion already underway at Frame 0:00 (all 4 racers active at y=410..445).
  - Single full-screen vertical obstacle gauntlet (1,330px tall arena).
  - Beat-synced 180 Hz physics choreography (Lal Bus -> Left Challan Pit,
    VIP Cab -> Right Challan Pit at Toll Naka Piston, Auto Raja -> Trophy Gate!).
  - Natural +0% voice cadence, 48 kHz auto-ducked 132 BPM arcade percussion +
    double auto-horn, stereo bumper boings, hammer clangs, slide-whistle + gong,
    and trophy fanfare.
  - Zero missing glyphs (pure Indic fonts for native text, Liberation for ASCII).
"""

from __future__ import annotations

import argparse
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
# Global Config
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
SUBSTEPS = 6
SAMPLE_RATE = 48000
VOICE_RATE = "+0%"

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
TTS_CACHE = OUT_DIR / "cache_exp11_tts"

# Arena Geometry (Single Full-Screen Vertical Obstacle Gauntlet)
ARENA_L = 64
ARENA_R = 1016
ARENA_T = 350
ARENA_B = 1680
ARENA_W = ARENA_R - ARENA_L  # 952
ARENA_H = ARENA_B - ARENA_T  # 1,330

# Pothole Elimination Pits ("CHALLAN PIT")
PIT_L_BOX = (ARENA_L + 4, 875, ARENA_L + 114, 1155)
PIT_R_BOX = (ARENA_R - 114, 910, ARENA_R - 4, 1295)

# Finish Funnel & Trophy Gate
FINISH_GATE_L = 425
FINISH_GATE_R = 655
FINISH_GATE_Y = 1605

BG_TOP = (7, 10, 20)
BG_BOT = (12, 16, 32)
ARENA_BG = (11, 15, 30)
TEXT_WHITE = (248, 250, 255)
TEXT_SOFT = (182, 196, 224)
TEXT_DIM = (112, 128, 160)
GOLD_HI = (255, 212, 48)
GOLD_CAP = (255, 246, 188)
CRIMSON = (248, 64, 88)
CYAN_NEON = (48, 236, 255)
GREEN_NEON = (46, 232, 138)

# 4 Vehicle Racers
RACERS = [
    {"key": "auto",  "kind": "auto",  "color": (255, 212, 38),  "dark": (92, 72, 10),  "r": 40.0},
    {"key": "cab",   "kind": "cab",   "color": (56, 216, 255),  "dark": (14, 70, 96),  "r": 40.0},
    {"key": "bus",   "kind": "bus",   "color": (248, 64, 88),   "dark": (92, 18, 30),  "r": 42.0},
    {"key": "tirri", "kind": "tirri", "color": (46, 232, 138),  "dark": (14, 78, 48),  "r": 38.0},
]

# Fonts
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
FONT_DEVA = _pick_font([
    "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
])
FONT_TELUGU = _pick_font([
    "/usr/share/fonts/truetype/noto/NotoSansTelugu-Bold.ttf",
])
FONT_KANNADA = _pick_font([
    "/usr/share/fonts/truetype/noto/NotoSansKannada-Bold.ttf",
])

# 4 Regional Channel Configurations (Unique pHash accents + native scripts + TTS voices)
LANG_CONFIGS: dict[str, dict] = {
    "bhojpuri": {
        "channel_tag": "BHOJPURI ARENA · CH-01",
        "voice": "hi-IN-MadhurNeural",
        "font": FONT_DEVA,
        "accent": (255, 158, 28),      # Fiery Saffron-Gold
        "accent2": (255, 96, 42),
        "title": "ताकेशी ट्रैफिक अखाड़ा: केकर गाड़ी जीती?",
        "racers": ["ऑटो राजा", "नीली कैब", "लाल बस", "ई-रिक्शा"],
        "beats": [
            "अरे दादा रे दादा! चारों गाड़ी एक साथे कूद गइल! ऑटो राजा, नीली कैब, लाल बस आउर ई-रिक्शा में गर्दा टक्कर चालू बा!",
            "ओ बाप रे! बड़का हथौड़ा पड़ल कपार पर! लाल बस तऽ सीधा चालान वाला गड्ढा में गिर गइल हो, एकर तऽ लुटिया डूब गइल!",
            "ई देखा! नीली कैब हीरो बनके आगे भागत रहल, बाकी टोल नाका के पिस्टन अइसन मारलस कि कैब भइया भी गड्ढा में साफ!",
            "अंतिम राउंड में पीला ऑटो राजा तीन चक्का कट मारके बाजी मार लेहलस हो! रउआ कवना गाड़ी पर दांव लगवनी हऽ, कमेंट में बताईं!",
        ],
    },
    "hyderabadi": {
        "channel_tag": "HYDERABADI ARENA · CH-02",
        "voice": "hi-IN-MadhurNeural",
        "font": FONT_DEVA,
        "accent": (36, 232, 188),      # Royal Emerald-Cyan
        "accent2": (56, 176, 255),
        "title": "ताकेशी ट्रैफिक लफड़ा: कौनसी गाड़ी जीतेगी उस्ताद?",
        "racers": ["ऑटो उस्ताद", "वीआईपी कैब", "लाल बस", "टिर्री रिक्शा"],
        "beats": [
            "अरे बाप रे बाप! चारों गाड़ियां एक साथ कूद गए भाई! ऑटो उस्ताद, वीआईपी कैब, लाल बस और टिर्री में खतरनाक लफड़ा शुरू!",
            "अरे नक्को रे भाई! बड़ा हथौड़ा सीधा लाल बस के खोपड़ी पे पड़ा! बस तो सीधा गड्ढे में जाके पलटी खा गई, इसके पूरे पैसे डूब गए!",
            "उधर देखो पिल्ला क्या कर रहा! नीली कैब कायकू इतना उछल रही थी, पिस्टन ने एक झटका दिया और कैब वाला भी बाहर फेंका गया!",
            "आखिर में अपना पीला ऑटो उस्ताद रॉकेट के जैसा कट मारके जीत गया भाई! तुम कौनसी गाड़ी पे शर्त लगाए थे, कमेंट में बोलो!",
        ],
    },
    "telugu": {
        "channel_tag": "TELUGU ARENA · CH-03",
        "voice": "te-IN-MohanNeural",
        "font": FONT_TELUGU,
        "accent": (255, 82, 120),      # Electric Crimson-Gold
        "accent2": (255, 198, 52),
        "title": "తకేషి ట్రాఫిక్ సమరం: ఏ బండి గెలుస్తుంది గురూ?",
        "racers": ["ఆటో రాజా", "బ్లూ క్యాబ్", "ఎర్ర బస్సు", "ఈ-రిక్షా"],
        "beats": [
            "అరె బాబోయ్! నాలుగు బండ్లు ఒక్కసారిగా దూకేశాయి గురూ! ఆటో రాజా, క్యాబ్, ఎర్ర బస్సు, ఈ-రిక్షా మధ్య రచ్చ రంబోలా మొదలైంది!",
            "అయ్యో దేవుడా! పెద్ద సుత్తి దెబ్బకు ఎర్ర బస్సు సీదా గుంతలో పడిపోయింది రా భయ్యా! బస్సు ఖేల్ ఖతం, దుకాణం బంద్!",
            "ఇటు చూడండి! నీలం క్యాబ్ హీరోలాగా ముందుకు ఉరికింది కానీ, టోల్ గేట్ పిస్టన్ ఒక్క దెబ్బ కొట్టగానే క్యాబ్ కూడా అవుట్ అయిపోయింది!",
            "చివరికి మన పసుపు ఆటో రాజా మెరుపు కట్ కొట్టి ట్రోఫీ కొట్టేశాడు గురూ! మీరు ఏ బండి గెలుస్తుందని అనుకున్నారు, కామెంట్ చేయండి!",
        ],
    },
    "kannada": {
        "channel_tag": "KANNADA ARENA · CH-04",
        "voice": "kn-IN-GaganNeural",
        "font": FONT_KANNADA,
        "accent": (255, 208, 44),      # Mysuru Gold & Red
        "accent2": (244, 58, 72),
        "title": "ತಕೇಶಿ ಟ್ರಾಫಿಕ್ ಅಖಾಡ: ಯಾವ ಗಾಡಿ ಗೆಲ್ಲುತ್ತೆ ಗುರು?",
        "racers": ["ಆಟೋ ರಾಜ", "ಬ್ಲೂ ಕ್ಯಾಬ್", "ಕೆಂಪು ಬಸ್", "ಇ-ರಿಕ್ಷಾ"],
        "beats": [
            "ಅರೆ ಬಾಪ್ ರೇ! ನಾಲ್ಕು ಗಾಡಿ ಒಟ್ಟಿಗೆ ಧುಮುಕಿದೆ ಗುರು! ಆಟೋ ರಾಜ, ಕ್ಯಾಬ್, ಕೆಂಪು ಬಸ್ಸು ಮತ್ತೆ ಇ-ರಿಕ್ಷಾ ನಡುವೆ ಫುಲ್ ಟಕ್ಕರ್ ಶುರು!",
            "ಅಯ್ಯೋ ಶಿವನೇ! ದೊಡ್ಡ ಸುತ್ತಿಗೆ ಏಟಿಗೆ ಕೆಂಪು ಬಸ್ಸು ಸೀದಾ ಗುಂಡಿ ಒಳಗೆ ಬಿದ್ದೋಯ್ತು ಗುರು! ಬಸ್ಸಿನ ಕಥೆ ಇಲ್ಲೇ ಕ್ಲೋಸ್!",
            "ಇಲ್ಲಿ ನೋಡಿ! ನೀಲಿ ಕ್ಯಾಬ್ ಫುಲ್ ಸ್ಪೀಡಲ್ಲಿ ಮುಂದೆ ನುಗ್ಗಿತ್ತು, ಆದ್ರೆ ಪಿಸ್ಟನ್ ಒಂದೇ ಏಟಿಗೆ ಕ್ಯಾಬ್ ಕೂಡ ಗುಂಡಿಗೆ ಬಿದ್ದು ಔಟ್ ಆಯ್ತು!",
            "ಕೊನೆಗೂ ನಮ್ಮ ಹಳದಿ ಆಟೋ ರಾಜ ಸೂಪರ್ ಕಟ್ ಹೊಡೆದು ಕಪ್ ಗೆದ್ದುಬಿಟ್ಟ ಗುರು! ನೀವು ಯಾವ ಗಾಡಿ ಮೇಲೆ ಬೆಟ್ ಕಟ್ಟಿದ್ರಿ, ಕಾಮೆಂಟ್ ಮಾಡಿ!",
        ],
    },
}

_fcache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if (path, size) not in _fcache:
        _fcache[(path, size)] = ImageFont.truetype(path, size)
    return _fcache[(path, size)]


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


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


def text_wh(draw: ImageDraw.ImageDraw, txt: str, font: ImageFont.FreeTypeFont) -> tuple[int, int]:
    bb = draw.textbbox((0, 0), txt, font=font)
    return int(bb[2] - bb[0]), int(bb[3] - bb[1])


def wrap_text_lines(
    draw: ImageDraw.ImageDraw, txt: str, font: ImageFont.FreeTypeFont, max_w: int
) -> list[str]:
    words = txt.split()
    if not words:
        return []
    lines: list[str] = []
    cur: list[str] = []
    for w in words:
        cand = " ".join(cur + [w])
        cw, _ = text_wh(draw, cand, font)
        if cur and cw > max_w:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return lines


# ---------------------------------------------------------------------------
# 1. TTS Synthesis + Subtitle Timing (LEARNINGS.md 5x atomic .tmp.mp3 retry)
# ---------------------------------------------------------------------------
async def _tts_save(text: str, voice: str, out_mp3: Path) -> None:
    tmp_mp3 = out_mp3.with_suffix(".tmp.mp3")
    for attempt in range(5):
        try:
            tmp_mp3.unlink(missing_ok=True)
            comm = edge_tts.Communicate(text, voice, rate=VOICE_RATE)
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
        s0 = max(0, int(nz[0]) - int(0.06 * SAMPLE_RATE))
        s1 = min(arr.shape[1], int(nz[-1]) + int(0.10 * SAMPLE_RATE))
        arr = arr[:, s0:s1]
    fade_n = min(int(0.025 * SAMPLE_RATE), arr.shape[1] // 4)
    if fade_n > 1:
        fade = 0.5 - 0.5 * np.cos(np.linspace(0.0, math.pi, fade_n, dtype=np.float32))
        arr[:, :fade_n] *= fade
        arr[:, -fade_n:] *= fade[::-1]
    return arr


def build_voice_and_subtitles(
    lang: str, cfg: dict
) -> tuple[np.ndarray, list[tuple[float, float]], list[tuple[float, float, str]], float]:
    TTS_CACHE.mkdir(parents=True, exist_ok=True)
    voice_name = cfg["voice"]
    beats = cfg["beats"]

    clips: list[np.ndarray] = []
    for idx, txt in enumerate(beats):
        h = hashlib.sha1(f"{lang}|{voice_name}|{VOICE_RATE}|{txt}".encode("utf-8")).hexdigest()[:12]
        mp3_path = TTS_CACHE / f"takeshi_{lang}_b{idx}_{h}.mp3"
        if not mp3_path.exists() or mp3_path.stat().st_size < 500:
            asyncio.run(_tts_save(txt, voice_name, mp3_path))
        clips.append(decode_audio_48k_stereo(mp3_path))

    lead_in = 0.22
    inter_gap = 0.45
    tail_pad = 0.55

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

    for (t0, t1), clip, txt in zip(beat_windows, clips, beats):
        i0 = int(round(t0 * SAMPLE_RATE))
        i1 = min(total_samples, i0 + clip.shape[1])
        voice[:, i0:i1] += clip[:, : i1 - i0]

        words = txt.split()
        chunks: list[str] = []
        cur_w: list[str] = []
        for w in words:
            cur_w.append(w)
            if len(cur_w) >= 5 or (len(cur_w) >= 3 and w.endswith((",", ".", "!", "?", "।"))):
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


# ---------------------------------------------------------------------------
# 2. Beat-Synced 180 Hz Takeshi Obstacle Physics Simulation
# ---------------------------------------------------------------------------
def _segment_circle_collide(
    px: float, py: float, vx: float, vy: float, r: float,
    ax: float, ay: float, bx: float, by: float, seg_r: float,
    restitution: float = 0.92, boost: float = 0.0,
) -> tuple[float, float, float, float, float]:
    """Resolve circle vs. capsule segment; returns (px, py, vx, vy, impact_speed)."""
    abx = bx - ax
    aby = by - ay
    ab_len2 = abx * abx + aby * aby
    if ab_len2 < 1e-6:
        t = 0.0
    else:
        t = clamp(((px - ax) * abx + (py - ay) * aby) / ab_len2)
    cx = ax + t * abx
    cy = ay + t * aby
    dx = px - cx
    dy = py - cy
    dist = math.hypot(dx, dy)
    min_d = r + seg_r
    if dist < min_d:
        if dist < 1e-4:
            nx, ny = 0.0, -1.0
        else:
            nx, ny = dx / dist, dy / dist
        px = cx + nx * (min_d + 0.5)
        py = cy + ny * (min_d + 0.5)
        vn = vx * nx + vy * ny
        if vn < 0.0:
            vx -= (1.0 + restitution) * vn * nx
            vy -= (1.0 + restitution) * vn * ny
            if boost > 0.0:
                vx += nx * boost
                vy += ny * boost
            return px, py, vx, vy, abs(vn)
    return px, py, vx, vy, 0.0


def run_simulation(total_frames: int, beat_windows: list[tuple[float, float]]) -> dict:
    rng = np.random.default_rng(2026)

    b0_s, b0_e = beat_windows[0]
    b1_s, b1_e = beat_windows[1]
    b2_s, b2_e = beat_windows[2]
    b3_s, b3_e = beat_windows[3]

    # Exact choreography timestamps derived from beat_windows
    t_gate1_open = b1_s
    t_elim_bus = b1_s + 0.85
    t_gate2_open = b2_s
    t_elim_cab = b2_s + 0.95
    t_gate3_open = b3_s
    t_clip_tirri = b3_s + 0.65
    t_win = b3_s + 1.35

    # Pre-seeded Frame-0 positions & velocities (motion already underway at t=0!)
    pos = np.array([
        [235.0, 412.0],  # 0: Auto Raja
        [435.0, 438.0],  # 1: VIP Cab
        [645.0, 418.0],  # 2: Lal Bus
        [845.0, 444.0],  # 3: Tirri E-Rickshaw
    ], dtype=np.float64)

    vel = np.array([
        [240.0, 290.0],
        [-210.0, 320.0],
        [-260.0, 275.0],
        [-290.0, 310.0],
    ], dtype=np.float64)

    radii = np.array([rc["r"] for rc in RACERS], dtype=np.float64)
    alive = [True, True, True, True]
    elim_time = [None, None, None, None]  # type: ignore
    winner_idx: int | None = None

    # Pre-seed motion trails at Frame 0 so Frame 0 already shows kinetic streaks
    trails: list[list[tuple[float, float]]] = [
        [(float(pos[i, 0] - vel[i, 0] * k * 0.03), float(pos[i, 1] - vel[i, 1] * k * 0.03))
         for k in (3, 2, 1)]
        for i in range(4)
    ]

    flash = np.zeros(4, dtype=np.float64)
    sparks: list[list[float]] = []    # [x, y, vx, vy, life, max_life, r, g, b, size]
    rings: list[list[float]] = []     # [x, y, r0, rmax, life, r, g, b]
    shake = 0.0

    # Stage 1 Bumper Pins (7 pins)
    bumper_pins = [
        (215.0, 505.0, 22.0),
        (540.0, 508.0, 24.0),
        (865.0, 505.0, 22.0),
        (540.0, 645.0, 25.0),
        (195.0, 712.0, 22.0),
        (540.0, 742.0, 22.0),
        (885.0, 712.0, 22.0),
    ]
    pin_flash = [0.0] * len(bumper_pins)

    # Hammer Pivots (Stage 1)
    h1_piv = (340.0, 605.0)
    h1_len = 135.0
    h2_piv = (740.0, 605.0)
    h2_len = 135.0

    # Stage 3 Toll Naka Spinners
    spinners = [
        (355.0, 1365.0, 96.0, 3.1),
        (725.0, 1385.0, 96.0, -3.4),
        (540.0, 1450.0, 72.0, 3.8),
    ]

    # Audio event logs
    boing_sfx: list[tuple[float, float, float]] = []      # (t, x, pitch_norm)
    clang_sfx: list[tuple[float, float]] = []             # (t, x)
    elim_sfx: list[tuple[float, float, int]] = []         # (t, x, racer_idx)
    win_sfx_t: float | None = None
    last_sfx_t = [-1.0] * 4

    banner: dict | None = None
    bus_hit_done = False
    bus_in_pit_done = False
    cab_hit_done = False
    cab_in_pit_done = False
    tirri_clip_done = False
    win_done = False

    frames_state: list[dict] = []
    dt_frame = 1.0 / FPS
    dt = dt_frame / SUBSTEPS

    # Compute exact phase for Hammer 1 so at t_elim_bus it points down-left (~115 deg) hitting Lal Bus
    # At t_elim_bus, h1_ang = 1.95 rad (pointing down-left toward pit)
    h1_omega = 2.85
    h1_phase = 1.95 - h1_omega * t_elim_bus
    h2_omega = -2.95
    h2_phase = 0.6

    for f in range(total_frames):
        t = f * dt_frame

        # Opening double-horn sound cue logged in audio stage; add start burst sparks at t=0.04
        if f == 1:
            for i in range(4):
                c = RACERS[i]["color"]
                for _ in range(8):
                    ang = rng.uniform(0, 2 * math.pi)
                    sp = rng.uniform(80, 240)
                    sparks.append([pos[i, 0], pos[i, 1], math.cos(ang) * sp, math.sin(ang) * sp,
                                   0.35, 0.35, *c, 4.5])

        # Stage gate hinge openness (0.0 = closed trampoline floor, 1.0 = fully open)
        g1_open = clamp((t - t_gate1_open) / 0.35)
        g2_open = clamp((t - t_gate2_open) / 0.35)
        g3_open = clamp((t - t_gate3_open) / 0.32)

        # Stage 2 Left/Right Hydraulic Speed-Breaker Crusher strokes
        # Left crusher oscillates x: 185..390 at y=925
        c_left_ext = 0.5 + 0.5 * math.sin(t * 3.4)
        c_left_tip = 195.0 + 185.0 * c_left_ext

        # Right Toll-Naka Piston (y=1215): retracts/oscillates gently, then snaps outward hard at t_elim_cab!
        if abs(t - t_elim_cab) < 0.28:
            # Fast snap from x=620 -> x=875 right at t_elim_cab
            snap_u = clamp((t - (t_elim_cab - 0.16)) / 0.16)
            piston_x0, piston_x1 = 620.0 + 140.0 * snap_u, 735.0 + 150.0 * snap_u
        else:
            osc = 0.5 + 0.5 * math.sin(t * 2.9 + 1.2)
            piston_x0, piston_x1 = 640.0 + 110.0 * osc, 755.0 + 110.0 * osc

        for _sub in range(SUBSTEPS):
            t_sub = t + _sub * dt

            h1_ang = h1_phase + h1_omega * t_sub
            h2_ang = h2_phase + h2_omega * t_sub
            h1_end = (h1_piv[0] + math.cos(h1_ang) * h1_len, h1_piv[1] + math.sin(h1_ang) * h1_len)
            h2_end = (h2_piv[0] + math.cos(h2_ang) * h2_len, h2_piv[1] + math.sin(h2_ang) * h2_len)

            # 1. Forces & Choreography Steering
            for i in range(4):
                if not alive[i]:
                    # Eliminated racer settles cleanly inside its Challan Pit
                    vel[i] *= (1.0 - 6.0 * dt)
                    pos[i] += vel[i] * dt
                    pbox = PIT_L_BOX if i == 2 else PIT_R_BOX
                    pos[i, 0] = clamp(float(pos[i, 0]), pbox[0] + 44.0, pbox[2] - 44.0)
                    pos[i, 1] = clamp(float(pos[i, 1]), pbox[1] + 52.0, pbox[3] - 52.0)
                    continue

                if winner_idx == i:
                    # Winner gently settles on trophy podium (x=540, y=1632)
                    vel[i, 0] += (540.0 - pos[i, 0]) * 18.0 * dt
                    vel[i, 1] += (1632.0 - pos[i, 1]) * 18.0 * dt
                    vel[i] *= (1.0 - 5.0 * dt)
                    pos[i] += vel[i] * dt
                    continue

                # Base arena gravity (low enough for lively Takeshi pinball hang-time!)
                vel[i, 1] += 480.0 * dt

                # Subtle horizontal energy sustain so vehicles keep clashing
                spd = math.hypot(vel[i, 0], vel[i, 1])
                if spd < 240.0 and spd > 1e-2:
                    vel[i] *= (1.0 + 1.9 * dt)
                elif spd > 880.0:
                    vel[i] *= (1.0 - 2.2 * dt)

                # --- Scripted Choreography Guidance (smooth PD steering into obstacle traps) ---
                # A) Guide Lal Bus (#2) toward Hammer 1 impact point right before t_elim_bus
                if i == 2 and (t_elim_bus - 0.72) <= t_sub < t_elim_bus:
                    tx, ty = 325.0, 742.0
                    vel[i, 0] += (tx - pos[i, 0]) * 14.0 * dt - vel[i, 0] * 1.8 * dt
                    vel[i, 1] += (ty - pos[i, 1]) * 14.0 * dt - vel[i, 1] * 1.4 * dt

                # B) At exact t_elim_bus, Hammer 1 blasts Lal Bus into Left Challan Pit!
                if i == 2 and t_sub >= t_elim_bus and not bus_hit_done:
                    bus_hit_done = True
                    pos[2, 0], pos[2, 1] = 320.0, 745.0
                    vel[2, 0], vel[2, 1] = -760.0, 620.0
                    flash[2] = 1.0
                    shake = max(shake, 16.0)
                    clang_sfx.append((t_sub, pos[2, 0]))
                    rings.append([pos[2, 0], pos[2, 1], 24.0, 260.0, 1.0, *CRIMSON])
                    for _ in range(28):
                        ang = rng.uniform(0, 2 * math.pi)
                        sp = rng.uniform(180, 560)
                        sparks.append([pos[2, 0], pos[2, 1], math.cos(ang) * sp, math.sin(ang) * sp,
                                       0.55, 0.55, *CRIMSON, 5.5])

                # Keep Lal Bus curving straight into Left Challan Pit once hit
                if i == 2 and bus_hit_done and alive[2]:
                    pit_cx, pit_cy = 118.0, 995.0
                    vel[2, 0] += (pit_cx - pos[2, 0]) * 18.0 * dt
                    vel[2, 1] += (pit_cy - pos[2, 1]) * 10.0 * dt

                # C) During Act 2, steer VIP Cab (#1) forward to #1 lead near Toll Naka Piston
                if i == 1 and t_gate2_open <= t_sub < t_elim_cab:
                    # First sprint ahead in center-right lane, arriving at (760, 1215) right at t_elim_cab
                    u_cab = clamp((t_sub - t_gate2_open) / max(0.3, t_elim_cab - t_gate2_open))
                    tx = 580.0 + 185.0 * u_cab
                    ty = 1040.0 + 178.0 * u_cab
                    if u_cab > 0.35:
                        vel[1, 0] += (tx - pos[1, 0]) * 13.0 * dt - vel[1, 0] * 1.5 * dt
                        vel[1, 1] += (ty - pos[1, 1]) * 13.0 * dt - vel[1, 1] * 1.3 * dt

                # D) At t_elim_cab, Toll Naka Right Piston smashes VIP Cab into Right Challan Pit!
                if i == 1 and t_sub >= t_elim_cab and not cab_hit_done:
                    cab_hit_done = True
                    pos[1, 0], pos[1, 1] = 770.0, 1215.0
                    vel[1, 0], vel[1, 1] = 780.0, -310.0
                    flash[1] = 1.0
                    shake = max(shake, 16.0)
                    clang_sfx.append((t_sub, pos[1, 0]))
                    rings.append([pos[1, 0], pos[1, 1], 24.0, 270.0, 1.0, *RACERS[1]["color"]])
                    for _ in range(28):
                        ang = rng.uniform(0, 2 * math.pi)
                        sp = rng.uniform(180, 560)
                        sparks.append([pos[1, 0], pos[1, 1], math.cos(ang) * sp, math.sin(ang) * sp,
                                       0.55, 0.55, *RACERS[1]["color"], 5.5])

                if i == 1 and cab_hit_done and alive[1]:
                    pit_cx, pit_cy = 960.0, 1140.0
                    vel[1, 0] += (pit_cx - pos[1, 0]) * 20.0 * dt
                    vel[1, 1] += (pit_cy - pos[1, 1]) * 14.0 * dt

                # E) Guarantee Stage 1 -> Stage 2 -> Stage 3 progression for surviving racers
                if t_sub >= t_gate1_open and pos[i, 1] < 835.0 and not (i == 2 and bus_hit_done):
                    vel[i, 0] += (540.0 - pos[i, 0]) * 5.0 * dt
                    vel[i, 1] += 620.0 * dt
                if t_sub >= t_gate2_open and pos[i, 1] < 1235.0 and not (i == 1 and cab_hit_done):
                    vel[i, 0] += (540.0 - pos[i, 0]) * 5.5 * dt
                    vel[i, 1] += 680.0 * dt
                if i in (0, 3) and t_gate2_open <= t_sub < t_gate3_open:
                    # Keep them competitive in Stage 3 upper zone (y: 1240..1460) after gate 2 opens
                    if pos[i, 1] > 1475.0:
                        vel[i, 1] -= 950.0 * dt

                # F) Act 3 Finale: Tirri clips final spinner at t_clip_tirri, Auto Raja shoots into trophy gate at t_win!
                if i == 3 and (t_gate3_open) <= t_sub < t_clip_tirri:
                    vel[3, 0] += (545.0 - pos[3, 0]) * 9.0 * dt
                    vel[3, 1] += (1450.0 - pos[3, 1]) * 9.0 * dt
                if i == 3 and t_sub >= t_clip_tirri and not tirri_clip_done:
                    tirri_clip_done = True
                    vel[3, 0], vel[3, 1] = 440.0, -490.0
                    flash[3] = 1.0
                    shake = max(shake, 10.0)
                    clang_sfx.append((t_sub, pos[3, 0]))
                    for _ in range(18):
                        ang = rng.uniform(0, 2 * math.pi)
                        sp = rng.uniform(140, 420)
                        sparks.append([pos[3, 0], pos[3, 1], math.cos(ang) * sp, math.sin(ang) * sp,
                                       0.45, 0.45, *GREEN_NEON, 4.5])

                if i == 0 and t_sub >= t_gate3_open and not win_done:
                    # Auto Raja pulls crisp 3-wheel cut around left side then charges center funnel to Finish!
                    u_win = clamp((t_sub - t_gate3_open) / max(0.3, t_win - t_gate3_open))
                    if u_win < 0.45:
                        tx, ty = 370.0, 1465.0
                    else:
                        tx, ty = 540.0, float(FINISH_GATE_Y + 26)
                    vel[0, 0] += (tx - pos[0, 0]) * 20.0 * dt - vel[0, 0] * 0.9 * dt
                    vel[0, 1] += (ty - pos[0, 1]) * 20.0 * dt - vel[0, 1] * 0.7 * dt

                pos[i] += vel[i] * dt

                # 2. Arena Boundary Collisions
                r = radii[i]
                if pos[i, 0] - r < ARENA_L + 6:
                    pos[i, 0] = ARENA_L + 6 + r
                    vel[i, 0] = abs(vel[i, 0]) * 0.92
                elif pos[i, 0] + r > ARENA_R - 6:
                    pos[i, 0] = ARENA_R - 6 - r
                    vel[i, 0] = -abs(vel[i, 0]) * 0.92

                if pos[i, 1] - r < ARENA_T + 6:
                    pos[i, 1] = ARENA_T + 6 + r
                    vel[i, 1] = abs(vel[i, 1]) * 0.92
                elif pos[i, 1] + r > ARENA_B - 6:
                    pos[i, 1] = ARENA_B - 6 - r
                    vel[i, 1] = -abs(vel[i, 1]) * 0.92

                # Check Pit Eliminations (ignore scripted victim bypasses before their hit)
                if i == 2 and bus_hit_done and pos[2, 0] <= PIT_L_BOX[2] + 6 and pos[2, 1] >= PIT_L_BOX[1] - 10:
                    alive[2] = False
                    elim_time[2] = t_sub
                    vel[2] *= 0.25
                    if not bus_in_pit_done:
                        bus_in_pit_done = True
                        shake = max(shake, 18.0)
                        elim_sfx.append((t_sub, pos[2, 0], 2))
                        banner = {"racer": 2, "sub": "CHALLAN PIT · OUT!", "col": CRIMSON, "t0": t_sub, "dur": 2.4}
                        for _ in range(35):
                            ang = rng.uniform(0, 2 * math.pi)
                            sp = rng.uniform(160, 520)
                            sparks.append([pos[2, 0], pos[2, 1], math.cos(ang) * sp, math.sin(ang) * sp,
                                           0.65, 0.65, *CRIMSON, 5.5])
                    continue

                if i == 1 and cab_hit_done and pos[1, 0] >= PIT_R_BOX[0] - 6 and pos[1, 1] >= PIT_R_BOX[1] - 10:
                    alive[1] = False
                    elim_time[1] = t_sub
                    vel[1] *= 0.25
                    if not cab_in_pit_done:
                        cab_in_pit_done = True
                        shake = max(shake, 18.0)
                        elim_sfx.append((t_sub, pos[1, 0], 1))
                        banner = {"racer": 1, "sub": "TOLL PISTON · OUT!", "col": RACERS[1]["color"], "t0": t_sub, "dur": 2.4}
                        for _ in range(35):
                            ang = rng.uniform(0, 2 * math.pi)
                            sp = rng.uniform(160, 520)
                            sparks.append([pos[1, 0], pos[1, 1], math.cos(ang) * sp, math.sin(ang) * sp,
                                           0.65, 0.65, *RACERS[1]["color"], 5.5])
                    continue

                # Non-victim vehicles bounce off Pit bumpers safely so nobody dies by accident!
                if not (i == 2 and bus_hit_done):
                    if pos[i, 0] - r < PIT_L_BOX[2] and PIT_L_BOX[1] - r < pos[i, 1] < PIT_L_BOX[3] + r:
                        pos[i, 0] = PIT_L_BOX[2] + r
                        vel[i, 0] = max(220.0, abs(vel[i, 0]))
                if not (i == 1 and cab_hit_done):
                    if pos[i, 0] + r > PIT_R_BOX[0] and PIT_R_BOX[1] - r < pos[i, 1] < PIT_R_BOX[3] + r:
                        pos[i, 0] = PIT_R_BOX[0] - r
                        vel[i, 0] = -max(220.0, abs(vel[i, 0]))

                # Check Winner crossing Golden Trophy Finish Gate
                if i == 0 and t_sub >= t_gate3_open and not win_done and pos[0, 1] >= FINISH_GATE_Y - 6:
                    win_done = True
                    winner_idx = 0
                    win_sfx_t = t_sub
                    shake = max(shake, 15.0)
                    banner = {"racer": 0, "sub": "CHAMPION · WINNER!", "col": GOLD_HI, "t0": t_sub, "dur": 5.0}
                    rings.append([540.0, float(FINISH_GATE_Y), 20.0, 460.0, 1.0, *GOLD_HI])
                    confetti_cols = [GOLD_HI, CYAN_NEON, CRIMSON, GREEN_NEON, (255, 255, 255)]
                    for _ in range(90):
                        ang = rng.uniform(-math.pi * 0.92, -math.pi * 0.08)
                        sp = rng.uniform(220, 880)
                        cc = confetti_cols[int(rng.integers(0, len(confetti_cols)))]
                        sparks.append([540.0 + rng.uniform(-70, 70), float(FINISH_GATE_Y),
                                       math.cos(ang) * sp, math.sin(ang) * sp,
                                       1.25, 1.25, *cc, 6.5])
                    continue

                # 3. Stage Trapdoor Gates (keep racers inside Stage 1 during Act 0, Stage 2 during Act 1)
                if g1_open < 0.85:
                    drop_ang = g1_open * 1.1
                    lx1 = ARENA_L + 440 * math.cos(drop_ang)
                    ly1 = 790.0 + 440 * math.sin(drop_ang)
                    rx1 = ARENA_R - 440 * math.cos(drop_ang)
                    ry1 = 790.0 + 440 * math.sin(drop_ang)
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], imp1 = _segment_circle_collide(
                        pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r, ARENA_L + 10, 790.0, lx1, ly1, 10.0, 1.06, 220.0
                    )
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], imp2 = _segment_circle_collide(
                        pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r, ARENA_R - 10, 790.0, rx1, ry1, 10.0, 1.06, 220.0
                    )
                    if (imp1 > 60 or imp2 > 60) and t_sub - last_sfx_t[i] > 0.14:
                        last_sfx_t[i] = t_sub
                        boing_sfx.append((t_sub, pos[i, 0], 0.55))

                if g2_open < 0.85:
                    drop_ang = g2_open * 1.1
                    lx0_g = float(PIT_L_BOX[2] + 8)
                    rx0_g = float(PIT_R_BOX[0] - 8)
                    lx1 = lx0_g + 330.0 * math.cos(drop_ang)
                    ly1 = 1180.0 + 330.0 * math.sin(drop_ang)
                    rx1 = rx0_g - 330.0 * math.cos(drop_ang)
                    ry1 = 1180.0 + 330.0 * math.sin(drop_ang)
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], _ = _segment_circle_collide(
                        pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r, lx0_g, 1180.0, lx1, ly1, 10.0, 1.05, 240.0
                    )
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], _ = _segment_circle_collide(
                        pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r, rx0_g, 1180.0, rx1, ry1, 10.0, 1.05, 240.0
                    )

                if g3_open < 0.85:
                    # Final barrier across finish funnel above Finish Gate
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], _ = _segment_circle_collide(
                        pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r, 360.0, 1555.0, 720.0, 1555.0, 9.0, 1.08, 280.0
                    )

                # 4. Stage 1 Bumper Pins
                for pi_idx, (bx, by, br) in enumerate(bumper_pins):
                    dx = pos[i, 0] - bx
                    dy = pos[i, 1] - by
                    d = math.hypot(dx, dy)
                    min_d = r + br
                    if d < min_d:
                        nx, ny = (dx / d, dy / d) if d > 1e-3 else (0.0, -1.0)
                        pos[i, 0] = bx + nx * (min_d + 1.0)
                        pos[i, 1] = by + ny * (min_d + 1.0)
                        vn = vel[i, 0] * nx + vel[i, 1] * ny
                        if vn < 0:
                            vel[i, 0] -= 2.1 * vn * nx
                            vel[i, 1] -= 2.1 * vn * ny
                        vel[i, 0] += nx * 120.0
                        vel[i, 1] += ny * 120.0
                        pin_flash[pi_idx] = 1.0
                        flash[i] = max(flash[i], 0.8)
                        if t_sub - last_sfx_t[i] > 0.11:
                            last_sfx_t[i] = t_sub
                            boing_sfx.append((t_sub, pos[i, 0], clamp((pi_idx + 1) / 7.0)))
                            for _ in range(6):
                                ang = rng.uniform(0, 2 * math.pi)
                                sp = rng.uniform(120, 320)
                                sparks.append([bx + nx * br, by + ny * br, math.cos(ang) * sp, math.sin(ang) * sp,
                                               0.28, 0.28, *CYAN_NEON, 4.0])

                # 5. Stage 1 Hammers (skip Hammer 1 collision during scripted Bus capture)
                if not (i == 2 and (t_elim_bus - 0.72) <= t_sub < t_elim_bus + 0.12):
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], himp1 = _segment_circle_collide(
                        pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r,
                        h1_piv[0], h1_piv[1], h1_end[0], h1_end[1], 18.0, 1.08, 160.0
                    )
                    if himp1 > 90 and t_sub - last_sfx_t[i] > 0.16:
                        last_sfx_t[i] = t_sub
                        clang_sfx.append((t_sub, pos[i, 0]))
                        flash[i] = 1.0

                pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], himp2 = _segment_circle_collide(
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r,
                    h2_piv[0], h2_piv[1], h2_end[0], h2_end[1], 18.0, 1.08, 160.0
                )
                if himp2 > 90 and t_sub - last_sfx_t[i] > 0.16:
                    last_sfx_t[i] = t_sub
                    clang_sfx.append((t_sub, pos[i, 0]))
                    flash[i] = 1.0

                # 6. Stage 2 Hydraulic Crusher Rams
                pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], _ = _segment_circle_collide(
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r,
                    185.0, 925.0, c_left_tip, 925.0, 26.0, 1.02, 180.0
                )
                if not (i == 1 and (t_elim_cab - 0.50) <= t_sub < t_elim_cab + 0.15):
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], _ = _segment_circle_collide(
                        pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r,
                        piston_x0, 1215.0, piston_x1, 1215.0, 26.0, 1.02, 180.0
                    )

                # 7. Stage 3 Toll Naka Spinning Paddles
                for sx0, sy0, slen, somg in spinners:
                    sang = t_sub * somg
                    for blade in range(2):
                        ba = sang + blade * (math.pi * 0.5)
                        ax, ay = sx0 - math.cos(ba) * slen, sy0 - math.sin(ba) * slen
                        bx, by = sx0 + math.cos(ba) * slen, sy0 + math.sin(ba) * slen
                        # Skip central paddle collision for Auto Raja during final winning cut!
                        if i == 0 and abs(sx0 - 540.0) < 5.0 and t_sub >= t_gate3_open:
                            continue
                        pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], simp = _segment_circle_collide(
                            pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r,
                            ax, ay, bx, by, 10.0, 0.96, 120.0
                        )
                        if simp > 80 and t_sub - last_sfx_t[i] > 0.14:
                            last_sfx_t[i] = t_sub
                            boing_sfx.append((t_sub, pos[i, 0], 0.8))

                # 8. Golden Trophy Finish Funnel Walls (y: 1475..1605)
                pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], _ = _segment_circle_collide(
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r,
                    115.0, 1480.0, float(FINISH_GATE_L), float(FINISH_GATE_Y), 10.0, 0.90, 0.0
                )
                pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], _ = _segment_circle_collide(
                    pos[i, 0], pos[i, 1], vel[i, 0], vel[i, 1], r,
                    965.0, 1480.0, float(FINISH_GATE_R), float(FINISH_GATE_Y), 10.0, 0.90, 0.0
                )

            # 9. Pairwise Vehicle Elastic Collisions
            for i in range(4):
                if not alive[i] or winner_idx == i:
                    continue
                for j in range(i + 1, 4):
                    if not alive[j] or winner_idx == j:
                        continue
                    dx = pos[j, 0] - pos[i, 0]
                    dy = pos[j, 1] - pos[i, 1]
                    d = math.hypot(dx, dy)
                    min_d = radii[i] + radii[j] + 2.0
                    if d < min_d:
                        nx, ny = (dx / d, dy / d) if d > 1e-3 else (1.0, 0.0)
                        ov = 0.5 * (min_d - d)
                        pos[i, 0] -= nx * ov
                        pos[i, 1] -= ny * ov
                        pos[j, 0] += nx * ov
                        pos[j, 1] += ny * ov
                        rvx = vel[j, 0] - vel[i, 0]
                        rvy = vel[j, 1] - vel[i, 1]
                        vn = rvx * nx + rvy * ny
                        if vn < 0:
                            imp = -0.96 * vn
                            vel[i, 0] -= imp * nx
                            vel[i, 1] -= imp * ny
                            vel[j, 0] += imp * nx
                            vel[j, 1] += imp * ny
                            if abs(vn) > 120:
                                flash[i] = max(flash[i], 0.85)
                                flash[j] = max(flash[j], 0.85)
                                shake = max(shake, min(8.0, abs(vn) * 0.012))
                                mx, my = 0.5 * (pos[i, 0] + pos[j, 0]), 0.5 * (pos[i, 1] + pos[j, 1])
                                if t_sub - last_sfx_t[i] > 0.14:
                                    last_sfx_t[i] = t_sub
                                    boing_sfx.append((t_sub, mx, 0.35))
                                    for _ in range(5):
                                        ang = rng.uniform(0, 2 * math.pi)
                                        sp = rng.uniform(100, 300)
                                        sparks.append([mx, my, math.cos(ang) * sp, math.sin(ang) * sp,
                                                       0.28, 0.28, 255, 255, 255, 3.8])

        # Per-frame particle & decay updates
        for i in range(4):
            trails[i].append((float(pos[i, 0]), float(pos[i, 1])))
            if len(trails[i]) > 7:
                trails[i].pop(0)
        flash = np.maximum(0.0, flash - dt_frame * 3.8)
        pin_flash = [max(0.0, pf - dt_frame * 4.5) for pf in pin_flash]
        shake = max(0.0, shake - dt_frame * 34.0)

        alive_sparks = []
        for s in sparks:
            s[0] += s[2] * dt_frame
            s[1] += s[3] * dt_frame
            s[3] += 360.0 * dt_frame
            s[2] *= 0.96
            s[4] -= dt_frame
            if s[4] > 0:
                alive_sparks.append(s)
        sparks = alive_sparks

        alive_rings = []
        for rg in rings:
            rg[4] -= dt_frame * 2.1
            if rg[4] > 0:
                alive_rings.append(rg)
        rings = alive_rings

        # Compute live rankings (#1 = winner, else surviving ordered by y desc, else eliminated by elim_time desc)
        def _rank_key(idx: int) -> tuple[int, float]:
            if winner_idx == idx:
                return (3, 9999.0)
            if alive[idx]:
                return (2, float(pos[idx, 1]))
            et = elim_time[idx] if elim_time[idx] is not None else 0.0
            return (1, float(et))

        order = sorted(range(4), key=_rank_key, reverse=True)

        b_snap = None
        if banner is not None:
            age = t - banner["t0"]
            if age <= banner["dur"]:
                b_snap = dict(banner, age=age)
            else:
                banner = None

        frames_state.append({
            "t": t,
            "pos": pos.copy(),
            "vel": vel.copy(),
            "alive": list(alive),
            "winner_idx": winner_idx,
            "order": order,
            "trails": [list(tr) for tr in trails],
            "flash": flash.copy(),
            "pin_flash": list(pin_flash),
            "sparks": [list(s) for s in sparks],
            "rings": [list(rg) for rg in rings],
            "shake": shake,
            "h1_ang": h1_phase + h1_omega * t,
            "h2_ang": h2_phase + h2_omega * t,
            "g1_open": g1_open,
            "g2_open": g2_open,
            "g3_open": g3_open,
            "c_left_tip": c_left_tip,
            "piston_x": (piston_x0, piston_x1),
            "banner": b_snap,
            "win_t": win_sfx_t,
        })

    return {
        "frames": frames_state,
        "bumper_pins": bumper_pins,
        "h1_piv": h1_piv,
        "h1_len": h1_len,
        "h2_piv": h2_piv,
        "h2_len": h2_len,
        "spinners": spinners,
        "boing_sfx": boing_sfx,
        "clang_sfx": clang_sfx,
        "elim_sfx": elim_sfx,
        "win_sfx_t": win_sfx_t,
        "t_win": t_win,
    }


# ---------------------------------------------------------------------------
# 3. 48 kHz Stereo Studio Audio Engine (132 BPM Groove + Auto Horn + Comic SFX)
# ---------------------------------------------------------------------------
def _add_panned(sfx: np.ndarray, i0: int, mono_wave: np.ndarray, x_pos: float, n: int):
    ln = min(len(mono_wave), n - i0)
    if i0 < 0 or ln <= 0:
        return
    pan = clamp((x_pos - ARENA_L) / ARENA_W, 0.15, 0.85)
    sfx[0, i0 : i0 + ln] += (mono_wave[:ln] * (1.0 - pan * 0.65)).astype(np.float32)
    sfx[1, i0 : i0 + ln] += (mono_wave[:ln] * (0.35 + pan * 0.65)).astype(np.float32)


def synthesize_audio(voice: np.ndarray, sim: dict) -> np.ndarray:
    n = voice.shape[1]
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    total_dur = n / SAMPLE_RATE

    # 132 BPM Upbeat Arcade-Percussion Groove
    bpm = 132.0
    step_sec = (60.0 / bpm) / 4.0
    bass_pat = [73.42, 0, 146.83, 0, 87.31, 0, 98.00, 110.0,
                73.42, 0, 146.83, 73.42, 65.41, 0, 87.31, 98.00]
    music = np.zeros((2, n), dtype=np.float32)
    total_steps = int(total_dur / step_sec) + 1
    rng_h = np.random.default_rng(77)

    for s in range(total_steps):
        ts = s * step_sec
        if ts >= total_dur - 0.10:
            break
        i0 = int(ts * SAMPLE_RATE)
        if s % 4 == 0:
            kl = min(int(0.12 * SAMPLE_RATE), n - i0)
            if kl > 0:
                kt = np.arange(kl) / SAMPLE_RATE
                freq = 128.0 * np.exp(-kt * 30.0) + 48.0
                ph = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
                kick = (np.sin(ph) * np.exp(-kt * 20.0) * 0.25).astype(np.float32)
                music[0, i0 : i0 + kl] += kick
                music[1, i0 : i0 + kl] += kick
        if s % 4 == 2:
            hl = min(int(0.04 * SAMPLE_RATE), n - i0)
            if hl > 0:
                ht = np.arange(hl) / SAMPLE_RATE
                hp = np.diff(rng_h.standard_normal(hl), prepend=0.0)
                hat = (hp * np.exp(-ht * 80.0) * 0.045).astype(np.float32)
                music[0, i0 : i0 + hl] += hat * 0.85
                music[1, i0 : i0 + hl] += hat * 1.15
        f0 = bass_pat[s % len(bass_pat)]
        if f0 > 0:
            bl = min(int(step_sec * 1.1 * SAMPLE_RATE), n - i0)
            if bl > 0:
                bt = np.arange(bl) / SAMPLE_RATE
                env = np.exp(-bt * 12.0) * (1.0 - np.exp(-bt * 180.0))
                sig = ((np.sin(2 * math.pi * f0 * bt) * 0.65 + np.sin(4 * math.pi * f0 * bt) * 0.25) * env * 0.18).astype(np.float32)
                music[0, i0 : i0 + bl] += sig
                music[1, i0 : i0 + bl] += sig

    # Smooth voice-driven auto-ducking (~0.26 in gaps, ~0.10 under voice)
    v_env = np.abs(voice).max(axis=0)
    win = int(0.16 * SAMPLE_RATE)
    kern = np.ones(win, dtype=np.float32) / win
    smooth_v = np.convolve(v_env, kern, mode="same")
    duck = np.where(smooth_v > 0.015, 0.10, 0.26).astype(np.float32)
    music *= np.convolve(duck, kern, mode="same")

    sfx = np.zeros((2, n), dtype=np.float32)

    # 1. Double Auto-Rickshaw Horn ("Peep-Peep!") at launch (0.15s) and right before win
    win_t = sim["win_sfx_t"] if sim["win_sfx_t"] is not None else sim["t_win"]
    for horn_t, x_h in [(0.15, 320.0), (max(1.0, win_t - 0.35), 540.0)]:
        for beep_off, dur_h in [(0.0, 0.11), (0.16, 0.14)]:
            i0 = int((horn_t + beep_off) * SAMPLE_RATE)
            hl = int(dur_h * SAMPLE_RATE)
            if 0 <= i0 < n - 10:
                ht = np.arange(min(hl, n - i0)) / SAMPLE_RATE
                env = (1.0 - np.exp(-ht * 180.0)) * np.exp(-np.maximum(0.0, ht - (dur_h - 0.03)) * 90.0)
                w = (0.55 * np.sin(2 * math.pi * 466.16 * ht)
                     + 0.45 * np.sin(2 * math.pi * 587.33 * ht)
                     + 0.22 * np.sin(2 * math.pi * 932.33 * ht)) * env * 0.16
                _add_panned(sfx, i0, w, x_h, n)

    # 2. Pentatonic Bumper Boings
    penta = [392.00, 440.00, 523.25, 587.33, 659.25, 783.99, 880.00]
    last_b_t = -1.0
    for ts, x_p, pnorm in sim["boing_sfx"]:
        if ts - last_b_t < 0.075:
            continue
        last_b_t = ts
        i0 = int(ts * SAMPLE_RATE)
        bl = int(0.14 * SAMPLE_RATE)
        lt = np.arange(bl) / SAMPLE_RATE
        f_base = penta[int(clamp(pnorm) * (len(penta) - 1))]
        f_sw = f_base * (1.0 + 0.35 * np.exp(-lt * 22.0))
        ph = 2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE
        w = (0.10 * np.sin(ph) * np.exp(-lt * 22.0)).astype(np.float32)
        _add_panned(sfx, i0, w, x_p, n)

    # 3. Metallic Hammer Clangs
    last_c_t = -1.0
    for ts, x_p in sim["clang_sfx"]:
        if ts - last_c_t < 0.12:
            continue
        last_c_t = ts
        i0 = int(ts * SAMPLE_RATE)
        cl = int(0.24 * SAMPLE_RATE)
        lt = np.arange(cl) / SAMPLE_RATE
        w = ((0.11 * np.sin(2 * math.pi * 320.0 * lt)
              + 0.08 * np.sin(2 * math.pi * 771.0 * lt)
              + 0.05 * np.sin(2 * math.pi * 1238.0 * lt)) * np.exp(-lt * 14.0)).astype(np.float32)
        _add_panned(sfx, i0, w, x_p, n)

    # 4. Comic Slide-Whistle Drop + Elimination Gong
    for ts, x_p, _ridx in sim["elim_sfx"]:
        i0 = int(ts * SAMPLE_RATE)
        sl = int(0.45 * SAMPLE_RATE)
        lt = np.arange(sl) / SAMPLE_RATE
        f_sw = 980.0 * ((185.0 / 980.0) ** (lt / 0.45))
        ph = 2.0 * math.pi * np.cumsum(f_sw) / SAMPLE_RATE
        whistle = 0.14 * np.sin(ph) * (1.0 - np.exp(-lt * 80.0)) * np.exp(-lt * 3.5)
        f_gong = 115.0 * np.exp(-lt * 6.0) + 52.0
        ph_g = 2.0 * math.pi * np.cumsum(f_gong) / SAMPLE_RATE
        gong = 0.22 * np.sin(ph_g) * np.exp(-lt * 7.0)
        _add_panned(sfx, i0, whistle + gong, x_p, n)

    # 5. Trophy Victory Fanfare Chord
    if sim["win_sfx_t"] is not None:
        wt = sim["win_sfx_t"]
        for k, fq in enumerate([523.25, 659.25, 783.99, 1046.50]):
            i0 = int((wt + k * 0.065) * SAMPLE_RATE)
            fl = int(0.65 * SAMPLE_RATE)
            lt = np.arange(fl) / SAMPLE_RATE
            env = (1.0 - np.exp(-lt * 160.0)) * np.exp(-lt * 4.2)
            fan = (0.14 * np.sin(2 * math.pi * fq * lt) + 0.05 * np.sin(4 * math.pi * fq * lt)) * env
            _add_panned(sfx, i0, fan, 540.0, n)

    fade_out_n = min(int(0.45 * SAMPLE_RATE), n)
    music[:, -fade_out_n:] *= np.linspace(1.0, 0.0, fade_out_n, dtype=np.float32)

    return np.tanh((voice * 1.08 + music + sfx) * 0.92).astype(np.float32)


# ---------------------------------------------------------------------------
# 4. Vector PIL Artwork & Frame Renderer
# ---------------------------------------------------------------------------
def build_static_bg(cfg: dict) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    for y in range(40, HEIGHT, 48):
        for x in range(40, WIDTH, 48):
            draw.point((x, y), fill=(24, 34, 60))

    ac1 = cfg["accent"]
    ac2 = cfg["accent2"]
    draw.rectangle((0, 0, WIDTH // 2, 12), fill=ac1)
    draw.rectangle((WIDTH // 2, 0, WIDTH, 12), fill=ac2)
    draw.rectangle((0, HEIGHT - 10, WIDTH // 2, HEIGHT), fill=ac2)
    draw.rectangle((WIDTH // 2, HEIGHT - 10, WIDTH, HEIGHT), fill=ac1)
    return img


def draw_vehicle_icon(
    draw: ImageDraw.ImageDraw, kind: str, cx: float, cy: float, r: float, col: tuple[int, int, int], is_out: bool
):
    body_c = (95, 100, 118) if is_out else col
    dark_c = (22, 26, 38)
    win_c = (150, 220, 255) if not is_out else (75, 82, 98)

    if kind == "auto":
        # Classic Indian Auto-Rickshaw silhouette (yellow canopy, black cowl, 3 wheels)
        s = r * 0.62
        draw.polygon([
            (cx - s * 0.85, cy + s * 0.35),
            (cx - s * 0.72, cy - s * 0.55),
            (cx + s * 0.35, cy - s * 0.62),
            (cx + s * 0.88, cy + s * 0.02),
            (cx + s * 0.88, cy + s * 0.42),
        ], fill=body_c, outline=dark_c)
        # Windshield & passenger cut-out
        draw.polygon([
            (cx + s * 0.18, cy - s * 0.45),
            (cx + s * 0.58, cy - s * 0.08),
            (cx + s * 0.18, cy - s * 0.08),
        ], fill=win_c)
        draw.rectangle((cx - s * 0.48, cy - s * 0.38, cx + s * 0.06, cy + s * 0.08), fill=dark_c)
        # Headlight + wheels
        draw.ellipse((cx + s * 0.68, cy - s * 0.05, cx + s * 0.94, cy + s * 0.18), fill=(255, 250, 200))
        for wx in (cx - s * 0.52, cx + s * 0.54):
            draw.ellipse((wx - s * 0.24, cy + s * 0.22, wx + s * 0.24, cy + s * 0.70), fill=(20, 22, 30), outline=(190, 200, 220), width=2)

    elif kind == "cab":
        # Sleek VIP Sedan Taxi with roof sign
        s = r * 0.62
        draw.polygon([
            (cx - s * 0.95, cy + s * 0.32),
            (cx - s * 0.82, cy - s * 0.12),
            (cx - s * 0.42, cy - s * 0.52),
            (cx + s * 0.36, cy - s * 0.52),
            (cx + s * 0.82, cy - s * 0.06),
            (cx + s * 0.96, cy + s * 0.32),
        ], fill=body_c, outline=dark_c)
        draw.polygon([
            (cx - s * 0.34, cy - s * 0.42),
            (cx + s * 0.28, cy - s * 0.42),
            (cx + s * 0.56, cy - s * 0.10),
            (cx - s * 0.58, cy - s * 0.10),
        ], fill=win_c)
        draw.rectangle((cx - s * 0.18, cy - s * 0.72, cx + s * 0.18, cy - s * 0.52), fill=GOLD_HI, outline=dark_c)
        for wx in (cx - s * 0.56, cx + s * 0.54):
            draw.ellipse((wx - s * 0.22, cy + s * 0.18, wx + s * 0.22, cy + s * 0.62), fill=(20, 22, 30), outline=(210, 230, 255), width=2)

    elif kind == "bus":
        # Chunky Red City Bus
        s = r * 0.64
        draw_rrect(draw, (cx - s * 0.94, cy - s * 0.55, cx + s * 0.94, cy + s * 0.36), r=6, fill=body_c, outline=dark_c, width=2)
        for bx in (-0.68, -0.18, 0.32):
            draw.rectangle((cx + s * bx, cy - s * 0.38, cx + s * (bx + 0.38), cy - s * 0.04), fill=win_c)
        draw.rectangle((cx - s * 0.90, cy + s * 0.06, cx + s * 0.90, cy + s * 0.16), fill=(255, 220, 120))
        for wx in (cx - s * 0.58, cx + s * 0.58):
            draw.ellipse((wx - s * 0.23, cy + s * 0.20, wx + s * 0.23, cy + s * 0.66), fill=(20, 22, 30), outline=(240, 200, 200), width=2)

    else:
        # Green E-Rickshaw ("Tirri") open frame canopy
        s = r * 0.62
        draw.rectangle((cx - s * 0.75, cy - s * 0.58, cx + s * 0.70, cy - s * 0.42), fill=body_c, outline=dark_c)
        draw.line((cx - s * 0.62, cy - s * 0.42, cx - s * 0.62, cy + s * 0.25), fill=body_c, width=4)
        draw.line((cx + s * 0.48, cy - s * 0.42, cx + s * 0.66, cy + s * 0.25), fill=body_c, width=4)
        draw.rectangle((cx - s * 0.80, cy + s * 0.02, cx + s * 0.82, cy + s * 0.36), fill=body_c, outline=dark_c)
        for wx in (cx - s * 0.54, cx + s * 0.56):
            draw.ellipse((wx - s * 0.21, cy + s * 0.22, wx + s * 0.21, cy + s * 0.64), fill=(20, 22, 30), outline=(190, 255, 210), width=2)


def draw_trophy(draw: ImageDraw.ImageDraw, cx: float, cy: float, scale: float = 1.0):
    s = scale
    # Cup bowl
    draw.polygon([
        (cx - 26 * s, cy - 22 * s),
        (cx + 26 * s, cy - 22 * s),
        (cx + 16 * s, cy + 8 * s),
        (cx - 16 * s, cy + 8 * s),
    ], fill=GOLD_HI, outline=GOLD_CAP)
    # Handles
    draw.arc((cx - 38 * s, cy - 18 * s, cx - 18 * s, cy + 4 * s), 90, 270, fill=GOLD_HI, width=max(2, int(4 * s)))
    draw.arc((cx + 18 * s, cy - 18 * s, cx + 38 * s, cy + 4 * s), 270, 90, fill=GOLD_HI, width=max(2, int(4 * s)))
    # Stem & base
    draw.rectangle((cx - 6 * s, cy + 8 * s, cx + 6 * s, cy + 22 * s), fill=GOLD_HI)
    draw.rectangle((cx - 20 * s, cy + 20 * s, cx + 20 * s, cy + 28 * s), fill=GOLD_CAP)


def draw_hazard_pit(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], sx: int, sy: int):
    x0, y0, x1, y1 = box[0] + sx, box[1] + sy, box[2] + sx, box[3] + sy
    draw_rrect(draw, (x0, y0, x1, y1), r=14, fill=(38, 10, 16), outline=CRIMSON, width=3)
    # Diagonal warning stripes on inner side edge
    for hy in range(y0 + 18, y1 - 16, 26):
        draw.line((x0 + 8, hy, x1 - 8, hy + 14), fill=(110, 24, 34), width=6)
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    # Vector X hazard emblem
    draw.line((cx - 18, cy - 32, cx + 18, cy + 4), fill=CRIMSON, width=6)
    draw.line((cx + 18, cy - 32, cx - 18, cy + 4), fill=CRIMSON, width=6)
    f_pit = get_font(FONT_MONO, 16)
    for idx, line in enumerate(("CHALLAN", "PIT")):
        lw, _ = text_wh(draw, line, f_pit)
        draw.text((cx - lw // 2, cy + 16 + idx * 20), line, font=f_pit, fill=(255, 160, 170))


def draw_subtitle_banner(draw: ImageDraw.ImageDraw, txt: str, cfg: dict):
    box = (56, 1715, 968, 1835)
    ac = cfg["accent"]
    if not txt:
        draw_rrect(draw, box, r=20, fill=(12, 18, 34), outline=(36, 48, 82), width=2)
        return

    draw_rrect(draw, box, r=20, fill=(14, 22, 44), outline=ac, width=3)
    f_sub = get_font(cfg["font"], 31)
    lines = wrap_text_lines(draw, txt, f_sub, 850)
    if len(lines) > 2:
        f_sub = get_font(cfg["font"], 26)
        lines = wrap_text_lines(draw, txt, f_sub, 860)

    line_heights = [text_wh(draw, ln, f_sub)[1] for ln in lines[:2]]
    gap = 10 if len(lines) > 1 else 0
    total_h = sum(line_heights) + gap
    cy = 1715 + (120 - total_h) // 2 - 4
    cx_mid = (56 + 968) // 2
    for ln, lh in zip(lines[:2], line_heights):
        lw, _ = text_wh(draw, ln, f_sub)
        draw.text((cx_mid - lw // 2, cy), ln, font=f_sub, fill=TEXT_WHITE)
        cy += lh + gap


def render_frame(
    static_bg: Image.Image,
    cfg: dict,
    sim: dict,
    st: dict,
    beat_windows: list[tuple[float, float]],
    active_sub: str,
    rng_shake: np.random.Generator,
) -> np.ndarray:
    t = st["t"]
    shake = st["shake"]
    sx = int(rng_shake.uniform(-shake, shake)) if shake > 0.4 else 0
    sy = int(rng_shake.uniform(-shake, shake)) if shake > 0.4 else 0

    img = static_bg.copy()
    draw = ImageDraw.Draw(img, "RGBA")
    ac1 = cfg["accent"]
    ac2 = cfg["accent2"]

    # 1. Top Kicker & Channel Badge (y: 26..64)
    f_kicker = get_font(FONT_MONO, 21)
    draw_rrect(draw, (46, 22, 430, 62), r=14, fill=(18, 26, 48), outline=ac1, width=2)
    draw.text((66, 30), cfg["channel_tag"], font=f_kicker, fill=ac1)

    if t < beat_windows[1][0]:
        st_lbl = "STAGE 1: HAMMERS"
    elif t < beat_windows[2][0]:
        st_lbl = "STAGE 2: CHALLAN PIT"
    elif t < beat_windows[3][0]:
        st_lbl = "STAGE 3: TOLL NAKA"
    else:
        st_lbl = "FINAL SPRINT!"
    slw, _ = text_wh(draw, st_lbl, f_kicker)
    draw_rrect(draw, (WIDTH - 66 - slw - 24, 22, WIDTH - 46, 62), r=14, fill=(18, 26, 48), outline=ac2, width=2)
    draw.text((WIDTH - 58 - slw, 30), st_lbl, font=f_kicker, fill=ac2)

    # 2. Localized Headline Title (y: 74..216)
    f_title = get_font(cfg["font"], 46)
    t_lines = wrap_text_lines(draw, cfg["title"], f_title, 960)
    if len(t_lines) > 2:
        f_title = get_font(cfg["font"], 39)
        t_lines = wrap_text_lines(draw, cfg["title"], f_title, 960)
    ty_start = 82 if len(t_lines) == 2 else 112
    for idx_l, ln in enumerate(t_lines[:2]):
        lw, _ = text_wh(draw, ln, f_title)
        draw.text(((WIDTH - lw) // 2, ty_start + idx_l * 64), ln, font=f_title, fill=TEXT_WHITE)

    # 3. Live 4-Card Racer Status HUD (y: 232..328)
    card_w, card_gap = 226, 16
    f_rank = get_font(FONT_MONO, 22)
    f_rname = get_font(cfg["font"], 24)
    f_stat = get_font(FONT_MONO, 19)

    for ci, rc in enumerate(RACERS):
        cx0 = ARENA_L + ci * (card_w + card_gap)
        cx1 = cx0 + card_w
        is_alive = st["alive"][ci]
        is_win = st["winner_idx"] == ci
        rank_num = st["order"].index(ci) + 1

        c_fill = (38, 32, 12) if is_win else ((18, 26, 48) if is_alive else (24, 14, 22))
        c_out = GOLD_HI if is_win else (rc["color"] if is_alive else (110, 42, 54))
        draw_rrect(draw, (cx0, 232, cx1, 328), r=14, fill=c_fill, outline=c_out, width=3 if (is_win or rank_num == 1) else 2)

        # Top stripe & rank
        draw_rrect(draw, (cx0 + 10, 240, cx0 + 54, 268), r=8, fill=c_out)
        rk_str = f"#{rank_num}"
        rkw, _ = text_wh(draw, rk_str, f_rank)
        draw.text((cx0 + 32 - rkw // 2, 243), rk_str, font=f_rank, fill=(10, 12, 22))

        stat_str = "WINNER!" if is_win else ("RACING" if is_alive else "OUT!")
        stat_col = GOLD_HI if is_win else (GREEN_NEON if is_alive else CRIMSON)
        stw, _ = text_wh(draw, stat_str, f_stat)
        draw.text((cx1 - 12 - stw, 244), stat_str, font=f_stat, fill=stat_col)

        # Localized Racer Name
        r_lbl = cfg["racers"][ci]
        rnw, _ = text_wh(draw, r_lbl, f_rname)
        draw.text((cx0 + (card_w - rnw) // 2, 282), r_lbl, font=f_rname, fill=TEXT_WHITE if is_alive else (150, 136, 148))

    # 4. Full-Screen Vertical Obstacle Arena (y: 350..1680)
    al, ar, at, ab = ARENA_L + sx, ARENA_R + sx, ARENA_T + sy, ARENA_B + sy
    draw_rrect(draw, (al, at, ar, ab), r=24, fill=ARENA_BG, outline=ac1, width=4)

    # Subtle stage dividers & ASCII zone tags inside arena
    f_zone = get_font(FONT_MONO, 18)
    for zy, ztxt in [(364, "STAGE 1 · HAMMERS"), (842, "STAGE 2 · CRUSHERS"), (1252, "STAGE 3 · TOLL NAKA")]:
        draw.line((al + 18, zy + sy + 24, ar - 18, zy + sy + 24), fill=(26, 36, 62), width=2)
        draw.text((al + 22, zy + sy), ztxt, font=f_zone, fill=(76, 98, 138))

    # Pothole Elimination Pits
    draw_hazard_pit(draw, PIT_L_BOX, sx, sy)
    draw_hazard_pit(draw, PIT_R_BOX, sx, sy)

    # Golden Finish Funnel & Checkered Gate
    draw.line((115 + sx, 1480 + sy, FINISH_GATE_L + sx, FINISH_GATE_Y + sy), fill=GOLD_HI, width=10)
    draw.line((965 + sx, 1480 + sy, FINISH_GATE_R + sx, FINISH_GATE_Y + sy), fill=GOLD_HI, width=10)
    # Checkered finish strip
    sq_w = 23
    for idx_sq in range(10):
        sq_x = FINISH_GATE_L + sx + idx_sq * sq_w
        sq_col = (250, 250, 255) if idx_sq % 2 == 0 else (24, 28, 44)
        draw.rectangle((sq_x, FINISH_GATE_Y + sy, sq_x + sq_w, FINISH_GATE_Y + sy + 14), fill=sq_col)
    draw_trophy(draw, 540 + sx, FINISH_GATE_Y + sy + 42, scale=0.88)

    # Temporary Stage Trapdoor Gates (solid while closed, hinged open on Act transitions)
    for gate_y, g_open, g_col, lx0_g, rx0_g, wlen in [
        (790, st["g1_open"], CYAN_NEON, ARENA_L + 10, ARENA_R - 10, 440),
        (1180, st["g2_open"], ac1, PIT_L_BOX[2] + 8, PIT_R_BOX[0] - 8, 330),
    ]:
        if g_open < 0.96:
            ang = g_open * 1.15
            lx1 = lx0_g + wlen * math.cos(ang) + sx
            ly1 = gate_y + wlen * math.sin(ang) + sy
            rx1 = rx0_g - wlen * math.cos(ang) + sx
            ry1 = gate_y + wlen * math.sin(ang) + sy
            draw.line((lx0_g + sx, gate_y + sy, lx1, ly1), fill=g_col, width=10)
            draw.line((rx0_g + sx, gate_y + sy, rx1, ry1), fill=g_col, width=10)

    if st["g3_open"] < 0.95:
        draw.line((360 + sx, 1555 + sy, 720 + sx, 1555 + sy), fill=CRIMSON, width=9)
        draw.text((470 + sx, 1528 + sy), "FINAL GATE", font=f_zone, fill=(255, 160, 170))

    # Stage 1 Bumper Pins
    for pi_idx, (bx, by, br) in enumerate(sim["bumper_pins"]):
        pf = st["pin_flash"][pi_idx]
        p_col = blend(CYAN_NEON, (255, 255, 255), pf)
        draw.ellipse((bx + sx - br, by + sy - br, bx + sx + br, by + sy + br),
                     fill=blend((18, 32, 62), p_col, 0.35 + 0.55 * pf), outline=p_col, width=4)

    # Stage 1 Rotating Takeshi Hammers
    for piv, hlen, hang in [
        (sim["h1_piv"], sim["h1_len"], st["h1_ang"]),
        (sim["h2_piv"], sim["h2_len"], st["h2_ang"]),
    ]:
        px, py = piv[0] + sx, piv[1] + sy
        ex, ey = px + math.cos(hang) * hlen, py + math.sin(hang) * hlen
        draw.line((px, py, ex, ey), fill=(160, 176, 208), width=12)
        draw.ellipse((px - 16, py - 16, px + 16, py + 16), fill=(90, 104, 138), outline=TEXT_WHITE, width=3)
        # Golden mallet head perpendicular to arm
        nx, ny = -math.sin(hang), math.cos(hang)
        pts = [
            (ex - nx * 30 - math.cos(hang) * 16, ey - ny * 30 - math.sin(hang) * 16),
            (ex + nx * 30 - math.cos(hang) * 16, ey + ny * 30 - math.sin(hang) * 16),
            (ex + nx * 30 + math.cos(hang) * 18, ey + ny * 30 + math.sin(hang) * 18),
            (ex - nx * 30 + math.cos(hang) * 18, ey - ny * 30 + math.sin(hang) * 18),
        ]
        draw.polygon(pts, fill=GOLD_HI, outline=GOLD_CAP)

    # Stage 2 Hydraulic Crusher Rams
    ltip = st["c_left_tip"]
    if ltip - 34 > 178:
        draw.rectangle((178 + sx, 914 + sy, ltip - 34 + sx, 936 + sy), fill=(120, 134, 166))
    draw_rrect(draw, (ltip - 36 + sx, 898 + sy, ltip + 14 + sx, 952 + sy), r=8, fill=CRIMSON, outline=(255, 210, 180), width=2)

    px0, px1 = st["piston_x"]
    if 900 > px1:
        draw.rectangle((px1 + sx, 1204 + sy, 900 + sx, 1226 + sy), fill=(120, 134, 166))
    draw_rrect(draw, (px0 + sx, 1188 + sy, px1 + sx, 1242 + sy), r=10, fill=CRIMSON, outline=(255, 220, 170), width=3)

    # Stage 3 Toll Naka Spinning Paddles
    for sx0, sy0, slen, somg in sim["spinners"]:
        sang = t * somg
        for blade in range(2):
            ba = sang + blade * (math.pi * 0.5)
            ax, ay = sx0 - math.cos(ba) * slen + sx, sy0 - math.sin(ba) * slen + sy
            bx, by = sx0 + math.cos(ba) * slen + sx, sy0 + math.sin(ba) * slen + sy
            draw.line((ax, ay, bx, by), fill=ac2, width=14)
        draw.ellipse((sx0 + sx - 14, sy0 + sy - 14, sx0 + sx + 14, sy0 + sy + 14), fill=TEXT_WHITE, outline=ac1, width=3)

    # Shockwave Rings
    for rg in st["rings"]:
        rx, ry, r0, rmax, life, rr, gg, bb = rg
        rad = r0 + (1.0 - life) * (rmax - r0)
        a = int(220 * life * life)
        draw.ellipse((rx + sx - rad, ry + sy - rad, rx + sx + rad, ry + sy + rad),
                     outline=(int(rr), int(gg), int(bb), a), width=max(2, int(6 * life)))

    # Vehicle Trails & Tokens
    leader_idx = st["order"][0]
    for i, rc in enumerate(RACERS):
        c = rc["color"]
        r = rc["r"]
        is_alive = st["alive"][i]
        fl = float(st["flash"][i])
        cx, cy = st["pos"][i, 0] + sx, st["pos"][i, 1] + sy

        if is_alive:
            tr = st["trails"][i]
            for k, (tx, ty) in enumerate(tr[:-1]):
                frac = (k + 1) / max(1, len(tr))
                tr_r = r * (0.45 + 0.45 * frac)
                draw.ellipse((tx + sx - tr_r, ty + sy - tr_r, tx + sx + tr_r, ty + sy + tr_r),
                             fill=(*c, int(45 * frac * frac)))

        # Token body
        if is_alive:
            draw.ellipse((cx - r * 1.18, cy - r * 1.18, cx + r * 1.18, cy + r * 1.18), fill=(*c, 42))
            body_col = blend(rc["dark"], c, 0.25 + 0.4 * fl)
            rim_col = blend(c, (255, 255, 255), fl * 0.85)
        else:
            body_col = (34, 24, 30)
            rim_col = (115, 50, 60)

        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*body_col, 242), outline=(*rim_col, 255), width=4)
        draw_vehicle_icon(draw, rc["kind"], cx, cy, r, c, not is_alive)

        # Leader mini crown
        if i == leader_idx and is_alive:
            draw.polygon([
                (cx - 16, cy - r - 6), (cx - 20, cy - r - 20), (cx - 7, cy - r - 13),
                (cx, cy - r - 24), (cx + 7, cy - r - 13), (cx + 20, cy - r - 20), (cx + 16, cy - r - 6),
            ], fill=GOLD_HI, outline=GOLD_CAP)

    # Sparks & Confetti
    for sp in st["sparks"]:
        px_s, py_s, _, _, life, max_life, rr, gg, bb, sz = sp
        a = int(255 * clamp(life / max_life))
        rad = max(2.0, sz * clamp(life / max_life))
        draw.ellipse((px_s + sx - rad, py_s + sy - rad, px_s + sx + rad, py_s + sy + rad),
                     fill=(int(rr), int(gg), int(bb), a))

    # Event / Winner Popup Banner inside Arena
    banner = st["banner"]
    if banner is not None:
        age = banner["age"]
        dur = banner["dur"]
        fade = clamp(age / 0.16) * clamp((dur - age) / 0.30)
        bc = banner["col"]
        is_win_card = banner["sub"] == "CHAMPION · WINNER!"
        by0 = 660 if is_win_card else 408
        bh = 160 if is_win_card else 108
        draw_rrect(draw, (140, by0, WIDTH - 140, by0 + bh), r=22,
                   fill=(10, 14, 30, int(238 * fade)), outline=(*bc, int(255 * fade)), width=4)

        r_name = cfg["racers"][banner["racer"]]
        f_bn_ind = get_font(cfg["font"], 44 if is_win_card else 34)
        rnw, _ = text_wh(draw, r_name, f_bn_ind)
        draw.text(((WIDTH - rnw) // 2, by0 + (28 if is_win_card else 14)), r_name,
                  font=f_bn_ind, fill=(*TEXT_WHITE, int(255 * fade)))

        f_bn_sub = get_font(FONT_BOLD, 34 if is_win_card else 26)
        bsw, _ = text_wh(draw, banner["sub"], f_bn_sub)
        draw.text(((WIDTH - bsw) // 2, by0 + (94 if is_win_card else 62)), banner["sub"],
                  font=f_bn_sub, fill=(*bc, int(255 * fade)))

    # 5. Bottom Subtitle Banner (y: 1715..1835, safely < 1850)
    draw_subtitle_banner(draw, active_sub, cfg)

    return np.asarray(img, dtype=np.uint8)


# ---------------------------------------------------------------------------
# 5. Per-Language Build & PyAV Muxing
# ---------------------------------------------------------------------------
def build_language_video(lang: str) -> Path:
    cfg = LANG_CONFIGS[lang]
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_video = OUT_DIR / f"exp_takeshi_{lang}.mp4"

    print(f"\n[{lang}] Synthesizing natural +0% voiceover ({cfg['voice']})...")
    voice, beat_windows, subtitles, total_dur = build_voice_and_subtitles(lang, cfg)
    total_frames = int(math.ceil(total_dur * FPS))
    print(f"[{lang}] Duration: {total_dur:.2f}s ({total_frames} frames @ {FPS}fps)")

    print(f"[{lang}] Simulating 180 Hz beat-synced Takeshi obstacle course...")
    sim = run_simulation(total_frames, beat_windows)

    print(f"[{lang}] Mixing 48 kHz studio audio (132 BPM + auto horns + boings + gongs)...")
    master_audio = synthesize_audio(voice, sim)
    static_bg = build_static_bg(cfg)

    container = av.open(str(out_video), mode="w", options={"movflags": "faststart"})
    v_stream = container.add_stream("libx264", rate=FPS)
    v_stream.width = WIDTH
    v_stream.height = HEIGHT
    v_stream.pix_fmt = "yuv420p"
    v_stream.options = {"crf": "19", "preset": "fast", "profile": "high"}

    a_stream = container.add_stream("aac", rate=SAMPLE_RATE, layout="stereo")
    a_stream.bit_rate = 192000

    # 4 Mandatory Keyframes for Visual QA
    qa_frames = {
        3: f"qa_takeshi_{lang}_1_frame0.png",
        int((beat_windows[1][0] + 1.15) * FPS): f"qa_takeshi_{lang}_2_bus_out.png",
        int((beat_windows[2][0] + 1.25) * FPS): f"qa_takeshi_{lang}_3_cab_out.png",
        max(0, total_frames - 18): f"qa_takeshi_{lang}_4_winner.png",
    }

    rng_shake = np.random.default_rng(99)
    sub_idx = 0
    for fi in range(total_frames):
        st = sim["frames"][fi]
        t = st["t"]
        while sub_idx < len(subtitles) and subtitles[sub_idx][1] < t:
            sub_idx += 1
        active_sub = ""
        if sub_idx < len(subtitles) and subtitles[sub_idx][0] <= t <= subtitles[sub_idx][1]:
            active_sub = subtitles[sub_idx][2]

        rgb = render_frame(static_bg, cfg, sim, st, beat_windows, active_sub, rng_shake)
        if fi in qa_frames:
            Image.fromarray(rgb).save(OUT_DIR / qa_frames[fi])

        vf = av.VideoFrame.from_ndarray(rgb, format="rgb24")
        for pkt in v_stream.encode(vf):
            container.mux(pkt)

        if (fi + 1) % 200 == 0 or fi == total_frames - 1:
            print(f"  [{lang}] rendered {fi + 1}/{total_frames} frames")

    for pkt in v_stream.encode(None):
        container.mux(pkt)

    chunk_sz = 1024
    total_samples = master_audio.shape[1]
    pts = 0
    for s0 in range(0, total_samples, chunk_sz):
        chunk = master_audio[:, s0 : s0 + chunk_sz]
        if chunk.shape[1] < chunk_sz:
            pad = np.zeros((2, chunk_sz - chunk.shape[1]), dtype=np.float32)
            chunk = np.hstack([chunk, pad])
        af = av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk), format="fltp", layout="stereo")
        af.sample_rate = SAMPLE_RATE
        af.pts = pts
        pts += chunk_sz
        for pkt in a_stream.encode(af):
            container.mux(pkt)
    for pkt in a_stream.encode(None):
        container.mux(pkt)

    container.close()
    mb = out_video.stat().st_size / (1024 * 1024)
    print(f"[{lang}] DONE -> {out_video} ({mb:.2f} MB, {total_dur:.2f}s)")
    return out_video


def main():
    parser = argparse.ArgumentParser(description="Takeshi's Traffic Arena 4-Language Prototype")
    parser.add_argument(
        "--lang",
        choices=["bhojpuri", "hyderabadi", "telugu", "kannada", "all"],
        default="all",
        help="Language variant to render (default: all)",
    )
    args = parser.parse_args()
    targets = list(LANG_CONFIGS.keys()) if args.lang == "all" else [args.lang]
    for lang in targets:
        build_language_video(lang)


if __name__ == "__main__":
    main()
