#!/usr/bin/env python3
"""
EXPERIMENTAL #3 — Living Population Colony ("Animos Multiplication Engine", 1080x1920 @ 30fps)
Lives strictly in `experiments/` (not wired into daily auto-publishing).

Data: World Population by Region, 1950 -> 2050 (UN WPP / Our World in Data)
Core Story-Driven Interaction:
  - 1 cute hopping neon "Animo" = 20 Million Humans (125 Animos in 1950 -> 485 in 2050).
  - Every single interaction IS population growth:
      * When a continent adds +20M people, an existing Animo jumps, flashes white,
        and physically SPLITS (mitosis!) into two bouncing Animos with a neon ring
        and a bubbly musical pop!
      * Each continent's habitat chamber physically EXPANDS or SQUEEZES in real time
        as its share of humanity shifts — watch Africa's chamber grow 11x (11 -> 124 Animos)
        and physically squeeze Europe's chamber as Europe peaks in 2025 and begins
        gently dissolving Animos into stardust!
      * Every continent has its own musical pitch so you literally HEAR Asia's boom
        followed by Africa's accelerating popcorn-like birth rhythm through 2050.
"""

from __future__ import annotations

import math
import os
from pathlib import Path

import av
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1080, 1920
FPS = 30
DURATION = 18.0
TOTAL_FRAMES = int(DURATION * FPS)
SAMPLE_RATE = 48000
HUMANS_PER_ANIMO_B = 0.020  # 1 Animo = 20 Million Humans

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
OUT_VIDEO = OUT_DIR / "exp_living_colony.mp4"

# Board bounds
BOARD_L, BOARD_R = 54, 1026
BOARD_T, BOARD_B = 376, 1692
GAP = 14

BG_TOP = (9, 10, 22)
BG_BOT = (18, 14, 36)
TEXT_WHITE = (250, 250, 255)
TEXT_MUTED = (164, 170, 206)

REGIONS = [
    {"name": "ASIA",     "color": (255, 54, 140),  "floor": (34, 12, 28)},  # Magenta
    {"name": "AFRICA",   "color": (0, 245, 212),   "floor": (10, 32, 34)},  # Electric Cyan
    {"name": "EUROPE",   "color": (255, 212, 38),  "floor": (34, 28, 12)},  # Arcade Gold
    {"name": "AMERICAS", "color": (166, 98, 255),  "floor": (26, 16, 40)},  # Hyper Violet
    {"name": "OCEANIA",  "color": (116, 240, 134), "floor": (14, 32, 20)},  # Acid Mint
]

# Same verified UN WPP / Our World in Data dataset (Year, World Pop Billions, [Asia, Africa, Europe, Americas, Oceania] %)
KEYFRAMES = [
    (1950, 2.5, [55.4,  9.0, 21.7, 13.4, 0.5]),
    (1975, 4.1, [58.1, 10.7, 16.6, 14.1, 0.5]),
    (2000, 6.1, [60.5, 13.4, 11.9, 13.7, 0.5]),
    (2025, 8.2, [58.8, 18.8,  9.0, 12.8, 0.6]),
    (2050, 9.7, [54.5, 25.5,  7.3, 12.1, 0.6]),
]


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


def blend(c1, c2, a: float):
    a = clamp(a)
    return (
        int(c1[0] + (c2[0] - c1[0]) * a),
        int(c1[1] + (c2[1] - c1[1]) * a),
        int(c1[2] + (c2[2] - c1[2]) * a),
    )


def interp_data(year: float) -> tuple[float, list[float]]:
    if year <= KEYFRAMES[0][0]:
        return KEYFRAMES[0][1], list(KEYFRAMES[0][2])
    if year >= KEYFRAMES[-1][0]:
        return KEYFRAMES[-1][1], list(KEYFRAMES[-1][2])
    for i in range(len(KEYFRAMES) - 1):
        y0, p0, s0 = KEYFRAMES[i]
        y1, p1, s1 = KEYFRAMES[i + 1]
        if y0 <= year <= y1:
            t = (year - y0) / (y1 - y0)
            t = t * t * (3.0 - 2.0 * t)
            pop = p0 + (p1 - p0) * t
            shares = [s0[j] + (s1[j] - s0[j]) * t for j in range(5)]
            return pop, shares
    return KEYFRAMES[-1][1], list(KEYFRAMES[-1][2])


def year_for_time(t: float) -> float:
    if t <= 1.0:
        return 1950.0
    if t >= 15.3:
        return 2050.0
    p = (t - 1.0) / (15.3 - 1.0)
    return 1950.0 + p * 100.0


def compute_chambers(shares: list[float]) -> list[tuple[float, float, float, float]]:
    """
    Living Treemap Chambers!
    Each habitat box physically grows or squeezes in real time with its share of humanity:
      - Top full-width: ASIA (idx 0)
      - Bottom-left column: AFRICA (idx 1) stacked over EUROPE (idx 2)
      - Bottom-right column: AMERICAS (idx 3) stacked over OCEANIA (idx 4)
    """
    total = sum(shares)
    s = [v / total for v in shares]

    board_w = BOARD_R - BOARD_L
    board_h = BOARD_B - BOARD_T

    # Top row: Asia (clamped gently so bottom chambers always stay generous & readable)
    asia_h = clamp(s[0], 0.44, 0.56) * (board_h - GAP)
    asia_box = (BOARD_L, BOARD_T, BOARD_R, BOARD_T + asia_h)

    bot_t = BOARD_T + asia_h + GAP
    bot_h = BOARD_B - bot_t

    # Left vs Right column split based on (Africa + Europe) vs (Americas + Oceania)
    left_share = s[1] + s[2]
    right_share = s[3] + s[4]
    left_frac = clamp(left_share / max(1e-4, left_share + right_share), 0.52, 0.72)
    left_w = left_frac * (board_w - GAP)
    right_l = BOARD_L + left_w + GAP

    # Left column: Africa (top) vs Europe (bottom) — you literally watch Africa push Europe down!
    afr_frac = clamp(s[1] / max(1e-4, s[1] + s[2]), 0.27, 0.76)
    afr_h = afr_frac * (bot_h - GAP)
    afr_box = (BOARD_L, bot_t, BOARD_L + left_w, bot_t + afr_h)
    eur_box = (BOARD_L, bot_t + afr_h + GAP, BOARD_L + left_w, BOARD_B)

    # Right column: Americas (top) vs Oceania (bottom)
    oce_h = max(122.0, clamp(s[4] / max(1e-4, s[3] + s[4]), 0.16, 0.24) * (bot_h - GAP))
    ame_box = (right_l, bot_t, BOARD_R, BOARD_B - oce_h - GAP)
    oce_box = (right_l, BOARD_B - oce_h, BOARD_R, BOARD_B)

    return [asia_box, afr_box, eur_box, ame_box, oce_box]


def build_base_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    return img


# ---------------------------------------------------------------------------
# Living Animo Colony Simulation
# ---------------------------------------------------------------------------
def run_simulation():
    rng = np.random.default_rng(2050)

    # Animos stored per region as list of dicts:
    # {x, y, vx, vy, phase, birth_t, age_pop}
    init_pop, init_shares = interp_data(1950.0)
    init_boxes = compute_chambers(init_shares)
    init_pops_b = [init_pop * (s / 100.0) for s in init_shares]

    animos: list[list[dict]] = [[] for _ in range(5)]
    for r in range(5):
        target_n = max(1, int(round(init_pops_b[r] / HUMANS_PER_ANIMO_B)))
        x0, y0, x1, y1 = init_boxes[r]
        pad_t = 62
        for _ in range(target_n):
            animos[r].append({
                "x": float(rng.uniform(x0 + 24, x1 - 24)),
                "y": float(rng.uniform(y0 + pad_t, y1 - 24)),
                "vx": float(rng.uniform(-45, 45)),
                "vy": float(rng.uniform(-45, 45)),
                "phase": float(rng.uniform(0, 2 * math.pi)),
                "pop_anim": 0.0,  # >0 right after birth!
            })

    pop_rings: list[list[float]] = []    # [x, y, life, max_r, r, g, b]
    ghosts: list[list[float]] = []       # [x, y, life, r, g, b] for Europe decline!
    birth_events: list[tuple[float, int]] = []    # (t, region_idx)
    fade_events: list[tuple[float, int]] = []     # (t, region_idx)
    overtake_events: list[tuple[float, str]] = []

    overtook_eu = False
    overtook_am = False
    passed_2025 = False
    active_banner: dict | None = None
    chamber_flash = np.zeros(5, dtype=np.float64)

    frames_state = []
    dt = 1.0 / FPS

    for f in range(TOTAL_FRAMES):
        t = f * dt
        year = year_for_time(t)
        world_pop, shares = interp_data(year)
        boxes = compute_chambers(shares)
        pops_b = [world_pop * (s / 100.0) for s in shares]

        # Story beat detections
        if not overtook_eu and shares[1] > shares[2]:
            overtook_eu = True
            active_banner = {
                "text": f"{int(year)} · AFRICA SURPASSES EUROPE!",
                "color": REGIONS[1]["color"],
                "t0": t,
                "dur": 2.3,
            }
            chamber_flash[1] = 1.0
            overtake_events.append((t, "overtake1"))

        if not overtook_am and shares[1] > shares[3]:
            overtook_am = True
            active_banner = {
                "text": f"{int(year)} · AFRICA BECOMES #2 ON EARTH!",
                "color": REGIONS[1]["color"],
                "t0": t,
                "dur": 2.4,
            }
            chamber_flash[1] = 1.0
            overtake_events.append((t, "overtake2"))

        if not passed_2025 and year >= 2025.0:
            passed_2025 = True
            active_banner = {
                "text": "2025 · EUROPE PEAKS & SHRINKS — AFRICA SURGES!",
                "color": REGIONS[2]["color"],
                "t0": t,
                "dur": 2.2,
            }
            chamber_flash[2] = 0.8
            overtake_events.append((t, "peak"))

        # Spawn (mitosis!) or fade Animos to match exact real population (1 Animo = 20M)
        for r in range(5):
            target_n = max(1, int(round(pops_b[r] / HUMANS_PER_ANIMO_B)))
            x0, y0, x1, y1 = boxes[r]
            pad_t = 62

            while len(animos[r]) < target_n:
                # Pick a random parent Animo to SPLIT from!
                parent = animos[r][int(rng.integers(0, len(animos[r])))]
                parent["pop_anim"] = 1.0
                ang = float(rng.uniform(0, 2 * math.pi))
                bx = clamp(parent["x"] + math.cos(ang) * 16.0, x0 + 22, x1 - 22)
                by = clamp(parent["y"] + math.sin(ang) * 16.0, y0 + pad_t, y1 - 22)
                animos[r].append({
                    "x": bx,
                    "y": by,
                    "vx": math.cos(ang) * 120.0,
                    "vy": math.sin(ang) * 120.0,
                    "phase": float(rng.uniform(0, 2 * math.pi)),
                    "pop_anim": 1.0,
                })
                pop_rings.append([bx, by, 1.0, 38.0, *REGIONS[r]["color"]])
                chamber_flash[r] = max(chamber_flash[r], 0.35)
                birth_events.append((t, r))

            while len(animos[r]) > target_n:
                # Europe declining post-2025: gentle stardust dissolve!
                gone = animos[r].pop()
                ghosts.append([gone["x"], gone["y"], 1.0, *REGIONS[r]["color"]])
                fade_events.append((t, r))

        # Update Animo hopping & vectorized soft crowd-spacing inside each chamber
        for r in range(5):
            lst = animos[r]
            n_r = len(lst)
            x0, y0, x1, y1 = boxes[r]
            xmin, xmax = x0 + 22.0, x1 - 22.0
            ymin, ymax = y0 + 60.0, y1 - 22.0

            xs = np.array([a["x"] for a in lst], dtype=np.float64)
            ys = np.array([a["y"] for a in lst], dtype=np.float64)
            vxs = np.array([a["vx"] for a in lst], dtype=np.float64)
            vys = np.array([a["vy"] for a in lst], dtype=np.float64)

            # Vectorized soft personal-space repulsion so Animos fill their chamber organically
            if n_r > 1:
                dx = xs[:, None] - xs[None, :]
                dy = ys[:, None] - ys[None, :]
                dist2 = dx * dx + dy * dy + 1e-4
                # Ideal spacing shrinks slightly as chamber gets denser (showing real crowding!)
                area = max(1000.0, (xmax - xmin) * (ymax - ymin))
                ideal = clamp(math.sqrt(area / n_r) * 0.68, 20.0, 46.0)
                mask = (dist2 < ideal * ideal) & (dist2 > 1e-3)
                if np.any(mask):
                    dist = np.sqrt(dist2)
                    push = np.where(mask, (ideal - dist) / ideal, 0.0)
                    fx = np.sum((dx / dist) * push, axis=1)
                    fy = np.sum((dy / dist) * push, axis=1)
                    vxs += fx * 260.0 * dt
                    vys += fy * 260.0 * dt

            # Gentle playful wander + soft drift toward chamber center so expanding chambers fill naturally
            cx_mid = (xmin + xmax) * 0.5
            cy_mid = (ymin + ymax) * 0.5
            vxs += (rng.uniform(-145, 145, size=n_r) + (cx_mid - xs) * 0.35) * dt
            vys += (rng.uniform(-145, 145, size=n_r) + (cy_mid - ys) * 0.65) * dt
            vxs *= 0.90
            vys *= 0.90

            xs += vxs * dt
            ys += vys * dt

            # Bounce softly inside expanding/shrinking chamber walls
            hit_l = xs < xmin
            hit_r = xs > xmax
            hit_t = ys < ymin
            hit_b = ys > ymax
            xs = np.clip(xs, xmin, xmax)
            ys = np.clip(ys, ymin, ymax)
            vxs = np.where(hit_l, np.abs(vxs) * 0.7 + 15.0, vxs)
            vxs = np.where(hit_r, -np.abs(vxs) * 0.7 - 15.0, vxs)
            vys = np.where(hit_t, np.abs(vys) * 0.7 + 15.0, vys)
            vys = np.where(hit_b, -np.abs(vys) * 0.7 - 15.0, vys)

            for idx_a, a in enumerate(lst):
                a["x"] = float(xs[idx_a])
                a["y"] = float(ys[idx_a])
                a["vx"] = float(vxs[idx_a])
                a["vy"] = float(vys[idx_a])
                a["phase"] += dt * 7.5
                if a["pop_anim"] > 0:
                    a["pop_anim"] = max(0.0, a["pop_anim"] - dt * 2.6)

        # Update rings, ghosts, flashes
        chamber_flash = np.maximum(0.0, chamber_flash - dt * 2.2)
        pop_rings = [[x, y, lf - dt * 2.6, mr, rr, gg, bb] for x, y, lf, mr, rr, gg, bb in pop_rings if lf - dt * 2.6 > 0]
        ghosts = [[x, y - 48.0 * dt, lf - dt * 1.4, rr, gg, bb] for x, y, lf, rr, gg, bb in ghosts if lf - dt * 1.4 > 0]

        banner_snap = None
        if active_banner is not None:
            age = t - active_banner["t0"]
            if age <= active_banner["dur"]:
                banner_snap = dict(active_banner, age=age)
            else:
                active_banner = None

        frames_state.append({
            "t": t,
            "year": year,
            "world_pop": world_pop,
            "shares": list(shares),
            "pops_b": list(pops_b),
            "init_pops_b": list(init_pops_b),
            "boxes": list(boxes),
            "animos": [[(a["x"], a["y"], a["vx"], a["phase"], a["pop_anim"]) for a in animos[r]] for r in range(5)],
            "pop_rings": [list(p) for p in pop_rings],
            "ghosts": [list(g) for g in ghosts],
            "chamber_flash": chamber_flash.copy(),
            "banner": banner_snap,
        })

    return frames_state, birth_events, fade_events, overtake_events


# ---------------------------------------------------------------------------
# Cute Expressive Neon "Animo" Renderer
# ---------------------------------------------------------------------------
def draw_animo(draw: ImageDraw.ImageDraw, x: float, y: float, vx: float, phase: float,
               pop_anim: float, color: tuple[int, int, int], base_r: float):
    # Cute hopping bounce + squash & stretch
    hop = abs(math.sin(phase))
    y_off = -hop * (base_r * 0.55)
    # Birth pop scale overshoot (0.3 -> 1.38 -> 1.0)
    if pop_anim > 0.0:
        s = 1.0 + 0.42 * math.sin(pop_anim * math.pi)
    else:
        s = 1.0

    rx = base_r * s * (1.08 - 0.14 * hop)
    ry = base_r * s * (0.92 + 0.14 * hop)
    cy = y + y_off

    # Soft ground shadow
    sh_r = base_r * (0.85 - 0.25 * hop)
    draw.ellipse([x - sh_r, y + base_r * 0.65 - 2.5, x + sh_r, y + base_r * 0.65 + 2.5],
                 fill=(4, 5, 12, 130))

    # Glow halo on birth pop
    if pop_anim > 0.05:
        gr = base_r * (1.8 + 0.5 * pop_anim)
        draw.ellipse([x - gr, cy - gr, x + gr, cy + gr], fill=(*color, int(115 * pop_anim)))

    # Body fill (flashes white right on mitosis!)
    body_c = blend(color, (255, 255, 255), pop_anim * 0.72)
    draw.ellipse([x - rx, cy - ry, x + rx, cy + ry], fill=(*body_c, 255))

    # Top highlight dot
    hr = rx * 0.32
    draw.ellipse([x - rx * 0.45 - hr * 0.5, cy - ry * 0.52 - hr * 0.5,
                  x - rx * 0.45 + hr, cy - ry * 0.52 + hr * 0.7],
                 fill=(255, 255, 255, 115))

    # Two cute expressive eyes looking slightly in movement direction!
    look = clamp(vx / 90.0, -1.0, 1.0) * (rx * 0.16)
    eye_r = max(1.6, base_r * 0.19)
    ex_off = rx * 0.30
    ey = cy - ry * 0.08
    draw.ellipse([x - ex_off + look - eye_r, ey - eye_r, x - ex_off + look + eye_r, ey + eye_r], fill=(12, 14, 28, 245))
    draw.ellipse([x + ex_off + look - eye_r, ey - eye_r, x + ex_off + look + eye_r, ey + eye_r], fill=(12, 14, 28, 245))


def render_frame(base_bg: Image.Image, st: dict) -> Image.Image:
    t = st["t"]
    year = st["year"]
    world_pop = st["world_pop"]
    shares = st["shares"]
    pops_b = st["pops_b"]
    init_pops_b = st["init_pops_b"]
    boxes = st["boxes"]

    img = base_bg.copy()
    draw = ImageDraw.Draw(img, "RGBA")

    # --- 1. TOP HUD ---
    pill_w = 570
    px0 = (WIDTH - pill_w) // 2
    draw.rounded_rectangle([px0, 48, px0 + pill_w, 90], radius=21,
                           fill=(22, 22, 46, 230), outline=(0, 245, 212, 175), width=2)
    draw.text((WIDTH // 2, 69), "1 ANIMO = 20 MILLION HUMANS", font=get_font(FONT_MONO, 24),
              fill=(0, 245, 212), anchor="mm")

    draw.text((WIDTH // 2, 134), "WATCH HUMANITY MULTIPLY", font=get_font(FONT_BOLD, 56),
              fill=TEXT_WHITE, anchor="mm")

    yr_col = (0, 245, 212) if year >= 2025.0 else TEXT_WHITE
    draw.text((62, 242), f"{int(round(year))}", font=get_font(FONT_MONO, 94), fill=yr_col, anchor="lm")
    if year >= 2025.0:
        draw.rounded_rectangle([314, 218, 464, 258], radius=14,
                               fill=(0, 245, 212, 42), outline=(0, 245, 212, 210), width=2)
        draw.text((389, 238), "FORECAST", font=get_font(FONT_MONO, 21), fill=(0, 245, 212), anchor="mm")

    total_animos = sum(len(st["animos"][r]) for r in range(5))
    draw.text((1020, 224), f"{world_pop:.1f}B", font=get_font(FONT_BOLD, 54), fill=TEXT_WHITE, anchor="rm")
    draw.text((1020, 272), f"{total_animos} LIVING ANIMOS", font=get_font(FONT_MONO, 23), fill=(0, 245, 212), anchor="rm")

    # Sleek Timeline Progress Bar (y = 324..340)
    prog = clamp((year - 1950.0) / 100.0)
    draw.rounded_rectangle([BOARD_L, 326, BOARD_R, 340], radius=7, fill=(28, 32, 60))
    fill_r = int(BOARD_L + max(14, prog * (BOARD_R - BOARD_L)))
    draw.rounded_rectangle([BOARD_L, 326, fill_r, 340], radius=7, fill=(0, 245, 212))
    # 2025 marker
    x_25 = int(BOARD_L + 0.75 * (BOARD_R - BOARD_L))
    draw.line([(x_25, 319), (x_25, 347)], fill=(255, 255, 255, 200), width=2)
    draw.text((x_25, 358), "2025", font=get_font(FONT_MONO, 18), fill=TEXT_MUTED, anchor="mm")

    # --- 2. LIVING EXPANDING CONTINENT CHAMBERS ---
    for r in range(5):
        x0, y0, x1, y1 = boxes[r]
        c = REGIONS[r]["color"]
        fl_c = REGIONS[r]["floor"]
        fl = float(st["chamber_flash"][r])
        bw = x1 - x0

        # Chamber background & reactive border
        bg_c = blend(fl_c, c, fl * 0.14)
        out_c = blend(c, (255, 255, 255), fl * 0.55)
        draw.rounded_rectangle([x0, y0, x1, y1], radius=24, fill=(*bg_c, 238),
                               outline=(*out_c, int(185 + 70 * fl)), width=3)

        # Subtle dot floor texture inside chamber
        for gx in range(int(x0) + 32, int(x1) - 16, 44):
            for gy in range(int(y0) + 64, int(y1) - 16, 44):
                draw.ellipse([gx - 1.5, gy - 1.5, gx + 1.5, gy + 1.5], fill=(*c, 34))

        # Chamber Header Strip
        mult = pops_b[r] / max(0.01, init_pops_b[r])
        n_count = len(st["animos"][r])
        draw.text((x0 + 18, y0 + 28), REGIONS[r]["name"], font=get_font(FONT_BOLD, 28 if bw > 300 else 23),
                  fill=c, anchor="lm")

        stat_str = f"{pops_b[r]:.2f}B ({shares[r]:.1f}%)" if bw > 360 else f"{pops_b[r]:.2f}B"
        draw.text((x1 - 18, y0 + 28), stat_str, font=get_font(FONT_MONO, 24 if bw > 300 else 20),
                  fill=TEXT_WHITE, anchor="rm")

        # Growth Multiplier Badge (shows WHY it's exploding!)
        if bw > 430 and year > 1953:
            badge_x = x0 + 165
            m_txt = f"×{mult:.1f}"
            draw.rounded_rectangle([badge_x, y0 + 13, badge_x + 76, y0 + 43], radius=10,
                                   fill=(*c, 42), outline=(*c, 180), width=1)
            draw.text((badge_x + 38, y0 + 28), m_txt, font=get_font(FONT_MONO, 20), fill=c, anchor="mm")

        # Draw all Living Animos inside this chamber!
        # Slightly smaller radius in super-packed Asia so all 264 fit cleanly & adorably
        base_r = 10.5 if r == 0 else (11.5 if r in (1, 2, 3) else 13.0)
        for ax, ay, avx, aph, apop in st["animos"][r]:
            draw_animo(draw, ax, ay, avx, aph, apop, c, base_r)

    # Mitosis Birth Rings
    for px, py, lf, mr, rr, gg, bb in st["pop_rings"]:
        rad = 8.0 + (1.0 - lf) * mr
        a = int(220 * lf * lf)
        draw.ellipse([px - rad, py - rad, px + rad, py + rad],
                     outline=(int(rr), int(gg), int(bb), a), width=3)

    # Europe Decline Stardust Ghosts
    for gx, gy, lf, rr, gg, bb in st["ghosts"]:
        a = int(220 * lf)
        draw.ellipse([gx - 10, gy - 10, gx + 10, gy + 10], outline=(int(rr), int(gg), int(bb), a), width=2)
        draw.text((gx, gy - 18), "-20M", font=get_font(FONT_MONO, 18), fill=(255, 220, 120, a), anchor="mm")

    # Story Beat Banner
    banner = st["banner"]
    if banner is not None:
        age = banner["age"]
        dur = banner["dur"]
        fade = clamp(age / 0.18) * clamp((dur - age) / 0.35)
        bc = banner["color"]
        by = 414
        bw = 860
        bx0 = (WIDTH - bw) // 2
        draw.rounded_rectangle([bx0, by - 30, bx0 + bw, by + 30], radius=18,
                               fill=(10, 12, 26, int(238 * fade)),
                               outline=(*bc, int(255 * fade)), width=3)
        draw.text((WIDTH // 2, by), banner["text"], font=get_font(FONT_BOLD, 28),
                  fill=(*bc, int(255 * fade)), anchor="mm")

    # 2050 Finale Summary Overlay (15.5s - 18.0s)
    if t >= 15.5:
        fa = clamp((t - 15.5) / 0.5)
        cl, cr, ct, cb = 92, 988, 912, 1204
        draw.rounded_rectangle([cl, ct, cr, cb], radius=26,
                               fill=(10, 12, 26, int(240 * fa)),
                               outline=(0, 245, 212, int(235 * fa)), width=3)
        draw.text((WIDTH // 2, ct + 42), "100 YEARS OF MULTIPLICATION (1950 → 2050)",
                  font=get_font(FONT_MONO, 25), fill=(255, 255, 255, int(255 * fa)), anchor="mm")
        rows = [
            ("AFRICA", "11 → 124 ANIMOS", "11.0× EXPLOSION", REGIONS[1]["color"]),
            ("ASIA",   "69 → 264 ANIMOS", "3.8× GIANT",      REGIONS[0]["color"]),
            ("EUROPE", "27 → 35 ANIMOS",  "PEAKED & SHRINKING", REGIONS[2]["color"]),
        ]
        for i_r, (nm, cnt, tag, rc) in enumerate(rows):
            ry = ct + 108 + i_r * 66
            draw.ellipse([cl + 30, ry - 11, cl + 52, ry + 11], fill=(*rc, int(255 * fa)))
            draw.text((cl + 72, ry), nm, font=get_font(FONT_BOLD, 30), fill=(*TEXT_WHITE, int(255 * fa)), anchor="lm")
            draw.text((cl + 245, ry), cnt, font=get_font(FONT_MONO, 27), fill=(215, 222, 245, int(255 * fa)), anchor="lm")
            draw.text((cr - 30, ry), tag, font=get_font(FONT_BOLD, 26), fill=(*rc, int(255 * fa)), anchor="rm")

    # --- 3. BOTTOM LIVE GROWTH MULTIPLIER CARDS (y = 1716..1840) ---
    card_top, card_bot = 1716, 1834
    card_gap = 12
    cw = (BOARD_R - BOARD_L - card_gap * 3) / 4.0
    show_idx = [1, 0, 3, 2]  # Africa, Asia, Americas, Europe
    for k, r in enumerate(show_idx):
        cx0 = BOARD_L + k * (cw + card_gap)
        cx1 = cx0 + cw
        c = REGIONS[r]["color"]
        mult = pops_b[r] / max(0.01, init_pops_b[r])
        n_a = len(st["animos"][r])
        draw.rounded_rectangle([cx0, card_top, cx1, card_bot], radius=16,
                               fill=(18, 20, 40, 235), outline=(*c, 155), width=2)
        draw.text(((cx0 + cx1) / 2, card_top + 26), REGIONS[r]["name"], font=get_font(FONT_BOLD, 22), fill=c, anchor="mm")
        draw.text(((cx0 + cx1) / 2, card_top + 64), f"×{mult:.1f}", font=get_font(FONT_MONO, 36), fill=TEXT_WHITE, anchor="mm")
        draw.text(((cx0 + cx1) / 2, card_top + 98), f"{n_a} animos", font=get_font(FONT_MONO, 19), fill=TEXT_MUTED, anchor="mm")

    draw.text((WIDTH // 2, 1874), "SOURCE: UN WORLD POPULATION PROSPECTS · OUR WORLD IN DATA",
              font=get_font(FONT_MONO, 20), fill=(126, 132, 168), anchor="mm")

    return img


# ---------------------------------------------------------------------------
# Growth-Synced Bubbly Audio Engine (Hear the Birth Rate Accelerate!)
# ---------------------------------------------------------------------------
def build_audio(birth_events: list[tuple[float, int]],
                fade_events: list[tuple[float, int]],
                overtake_events: list[tuple[float, str]]) -> np.ndarray:
    n = int(DURATION * SAMPLE_RATE)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    # Bouncy 116 BPM upbeat funky groove bed
    bpm = 116.0
    step_sec = (60.0 / bpm) / 4.0
    bass_pat = [
        65.41, 0, 98.00, 0,  130.81, 0, 98.00, 116.54,
        87.31, 0, 87.31, 0,  98.00,  0, 116.54, 0,
    ]
    total_steps = int(DURATION / step_sec) + 1
    for s in range(total_steps):
        ts = s * step_sec
        if ts >= DURATION - 0.15:
            break
        i0 = int(ts * SAMPLE_RATE)
        if s % 4 == 0:
            kl = min(int(0.13 * SAMPLE_RATE), n - i0)
            if kl > 0:
                kt = np.arange(kl) / SAMPLE_RATE
                fq = 115.0 * np.exp(-kt * 26.0) + 48.0
                kick = np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * np.exp(-kt * 18.0) * 0.20
                left[i0:i0 + kl] += kick
                right[i0:i0 + kl] += kick
        f0 = bass_pat[s % len(bass_pat)]
        if f0 > 0:
            bl = min(int(step_sec * 1.1 * SAMPLE_RATE), n - i0)
            if bl > 0:
                bt = np.arange(bl) / SAMPLE_RATE
                env = np.exp(-bt * 10.0) * (1.0 - np.exp(-bt * 180.0))
                sig = (np.sin(2 * math.pi * f0 * bt) * 0.72 + np.sin(2 * math.pi * 2 * f0 * bt) * 0.22) * env * 0.16
                left[i0:i0 + bl] += sig
                right[i0:i0 + bl] += sig

    # Bubbly Mitosis Birth Pops! Each region has its own musical pitch (C-major9 pentatonic)
    # Asia=C5, Africa=G5 (bright & unmistakable!), Europe=E5, Americas=D5, Oceania=A5
    region_freqs = [523.25, 783.99, 659.25, 587.33, 880.00]
    region_pan = [0.50, 0.30, 0.32, 0.72, 0.74]
    last_pop = [-1.0] * 5

    for bt, r in birth_events:
        if bt - last_pop[r] < 0.045:
            continue
        last_pop[r] = bt
        i0 = int(bt * SAMPLE_RATE)
        if i0 >= n - 100:
            continue
        pl = min(int(0.11 * SAMPLE_RATE), n - i0)
        pt = np.arange(pl) / SAMPLE_RATE
        # Cute upward bubble-pop pitch sweep!
        f_base = region_freqs[r]
        fq = f_base * (0.72 + 0.42 * (1.0 - np.exp(-pt * 45.0)))
        ph = 2 * math.pi * np.cumsum(fq) / SAMPLE_RATE
        pop = np.sin(ph) * np.exp(-pt * 28.0) * (1.0 - np.exp(-pt * 450.0)) * 0.16
        pan = region_pan[r]
        left[i0:i0 + pl] += pop * (1.0 - pan * 0.45)
        right[i0:i0 + pl] += pop * (0.55 + pan * 0.45)

    # Gentle descending stardust sigh when Europe shrinks post-2025
    for ft, _ in fade_events:
        i0 = int(ft * SAMPLE_RATE)
        if i0 >= n - 100:
            continue
        fl = min(int(0.32 * SAMPLE_RATE), n - i0)
        pt = np.arange(fl) / SAMPLE_RATE
        fq = 587.33 * np.exp(-pt * 1.4)
        sig = np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * np.exp(-pt * 7.0) * 0.14
        left[i0:i0 + fl] += sig
        right[i0:i0 + fl] += sig

    # Milestone fanfare chords
    for ot, kind in overtake_events:
        notes = [523.25, 659.25, 783.99, 1046.50] if kind != "peak" else [659.25, 587.33, 523.25]
        for k, fq in enumerate(notes):
            i0 = int((ot + k * 0.06) * SAMPLE_RATE)
            if i0 >= n - 100:
                continue
            cl = min(int(0.50 * SAMPLE_RATE), n - i0)
            ct = np.arange(cl) / SAMPLE_RATE
            ch = np.sin(2 * math.pi * fq * ct) * np.exp(-ct * 6.5) * (1.0 - np.exp(-ct * 240.0)) * 0.19
            left[i0:i0 + cl] += ch
            right[i0:i0 + cl] += ch

    fade_in = np.minimum(1.0, t / 0.15)
    fade_out = np.minimum(1.0, np.maximum(0.0, (DURATION - t) / 0.45))
    env_m = fade_in * fade_out
    stereo = np.vstack([np.tanh(left * env_m * 1.15) * 0.88,
                        np.tanh(right * env_m * 1.15) * 0.88]).astype(np.float32)
    return stereo


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("[exp3] Simulating Living Animo Population Colony (1950 -> 2050)...")
    frames_state, birth_events, fade_events, overtake_events = run_simulation()
    print(f"[exp3] Simulation complete: {len(birth_events)} mitosis births, {len(fade_events)} declines, {len(overtake_events)} story beats")

    print("[exp3] Synthesizing 48 kHz birth-synced bubbly audio...")
    audio = build_audio(birth_events, fade_events, overtake_events)
    base_bg = build_base_bg()

    container = av.open(str(OUT_VIDEO), mode="w", options={"movflags": "faststart"})
    vstream = container.add_stream("libx264", rate=FPS)
    vstream.width = WIDTH
    vstream.height = HEIGHT
    vstream.pix_fmt = "yuv420p"
    vstream.options = {"crf": "18", "preset": "medium"}

    astream = container.add_stream("aac", rate=SAMPLE_RATE)
    astream.layout = "stereo"
    astream.bit_rate = 192000

    qa_frames = {
        15: OUT_DIR / "exp_colony_1_1950.png",
        255: OUT_DIR / "exp_colony_2_2000.png",
        510: OUT_DIR / "exp_colony_3_2050.png",
    }

    print(f"[exp3] Rendering {TOTAL_FRAMES} frames -> {OUT_VIDEO.name} ...")
    for f, st in enumerate(frames_state):
        img = render_frame(base_bg, st)
        if f in qa_frames:
            img.save(qa_frames[f])
        vf = av.VideoFrame.from_image(img)
        for pkt in vstream.encode(vf):
            container.mux(pkt)
        if (f + 1) % 90 == 0:
            print(f"  rendered {f + 1}/{TOTAL_FRAMES} frames (year {int(st['year'])})")

    for pkt in vstream.encode():
        container.mux(pkt)

    chunk_sz = 1024
    total_samples = audio.shape[1]
    pts = 0
    for start in range(0, total_samples, chunk_sz):
        chunk = audio[:, start:start + chunk_sz]
        if chunk.shape[1] < chunk_sz:
            pad = np.zeros((2, chunk_sz - chunk.shape[1]), dtype=np.float32)
            chunk = np.hstack([chunk, pad])
        af = av.AudioFrame.from_ndarray(np.ascontiguousarray(chunk), format="fltp", layout="stereo")
        af.sample_rate = SAMPLE_RATE
        af.pts = pts
        pts += chunk_sz
        for pkt in astream.encode(af):
            container.mux(pkt)

    for pkt in astream.encode():
        container.mux(pkt)

    container.close()
    mb = OUT_VIDEO.stat().st_size / (1024 * 1024)
    print(f"[exp3] DONE -> {OUT_VIDEO} ({mb:.2f} MB)")


if __name__ == "__main__":
    main()
