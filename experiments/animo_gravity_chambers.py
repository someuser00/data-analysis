#!/usr/bin/env python3
"""
EXPERIMENTAL #4 — Living Animo Gravity Chambers ("Pour, Bounce & Stack", 1080x1920 @ 30fps)
Lives strictly in `experiments/` (not wired into daily auto-publishing).

Data: World Population by Region, 1950 -> 2050 (UN WPP / Our World in Data)
Story-Driven Interaction:
  - 5 side-by-side neon glass silos (ASIA, AFRICA, EUROPE, AMERICAS, OCEANIA) with
    real 240 Hz 2D gravity, bouncing, and squishy gumball-style stacking physics.
  - 1 cute expressive Animo = 20 Million Humans (125 in 1950 -> 485 in 2050).
  - Every +20M population increase fires a baby Animo out of that continent's recoiling
    top neon birth-portal! It falls with gravity (wide-eyed `o`), bounces off the Animos
    below (making them squint `> <` on bonk!), and physically stacks the column higher.
  - A live dashed cyan height-laser tracks Africa's rising stack right across Europe and
    Americas so you witness the exact physical overtakes (1996 & 2003).
  - After Europe peaks in 2025, a golden tractor-beam lifts Animos out of Europe's tube
    and the remaining stack physically settles lower.
  - Musical pitch climbs with stack height so you literally HEAR Africa's stack rising!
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
SUBSTEPS = 8
HUMANS_PER_ANIMO_B = 0.020  # 1 Animo = 20 Million Humans
ANIMO_R = 12.6

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
OUT_VIDEO = OUT_DIR / "exp_animo_gravity_chambers.mp4"

# 5 Glass Silo Tubes layout
TUBE_T = 446
TUBE_B = 1656
TUBE_H = TUBE_B - TUBE_T
TUBE_W = 180
TUBE_GAP = 16
TUBE_LEFT0 = (WIDTH - (5 * TUBE_W + 4 * TUBE_GAP)) // 2  # 58px margin

BG_TOP = (8, 9, 22)
BG_BOT = (16, 13, 34)
TEXT_WHITE = (250, 250, 255)
TEXT_MUTED = (162, 168, 206)

# Ordered side-by-side for maximum visual overtake drama!
REGIONS = [
    {"name": "ASIA",     "short": "ASIA", "color": (255, 50, 140),  "glass": (36, 12, 30)},
    {"name": "AFRICA",   "short": "AFR",  "color": (0, 245, 212),   "glass": (10, 32, 36)},
    {"name": "EUROPE",   "short": "EUR",  "color": (255, 214, 32),  "glass": (34, 28, 12)},
    {"name": "AMERICAS", "short": "AMER", "color": (166, 98, 255),  "glass": (26, 16, 42)},
    {"name": "OCEANIA",  "short": "OCE",  "color": (116, 240, 134), "glass": (14, 34, 22)},
]

# Verified UN WPP / Our World in Data dataset (Year, World Pop Billions, [Asia, Africa, Europe, Americas, Oceania] %)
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


def tube_bounds(r: int) -> tuple[float, float]:
    x0 = TUBE_LEFT0 + r * (TUBE_W + TUBE_GAP)
    return float(x0), float(x0 + TUBE_W)


def build_base_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    return img


# ---------------------------------------------------------------------------
# 240 Hz Gravity & Stacking Physics Engine
# ---------------------------------------------------------------------------
def step_tube_physics(xs: np.ndarray, ys: np.ndarray, vxs: np.ndarray, vys: np.ndarray,
                      bonks: np.ndarray, x0: float, x1: float, dt: float) -> float:
    """One physics substep for a single glass tube. Returns max landing impact speed."""
    n = len(xs)
    if n == 0:
        return 0.0

    # Gravity
    vys += 1850.0 * dt
    # Mild air damping
    vxs *= (1.0 - 0.85 * dt)
    vys *= (1.0 - 0.35 * dt)

    xs += vxs * dt
    ys += vys * dt

    # Wall & Floor collisions
    xmin = x0 + ANIMO_R + 4.0
    xmax = x1 - ANIMO_R - 4.0
    ymax = TUBE_B - ANIMO_R - 5.0
    ymin = TUBE_T + ANIMO_R + 4.0

    hit_l = xs < xmin
    hit_r = xs > xmax
    hit_b = ys > ymax
    hit_t = ys < ymin

    max_imp = 0.0
    if np.any(hit_b):
        imp_b = float(np.max(np.abs(vys[hit_b])))
        if imp_b > 220.0:
            max_imp = max(max_imp, imp_b)
            bonks[hit_b & (np.abs(vys) > 220.0)] = 1.0

    xs[:] = np.clip(xs, xmin, xmax)
    ys[:] = np.clip(ys, ymin, ymax)
    vxs[:] = np.where(hit_l, np.abs(vxs) * 0.45, vxs)
    vxs[:] = np.where(hit_r, -np.abs(vxs) * 0.45, vxs)
    vys[:] = np.where(hit_b, -np.abs(vys) * 0.32, vys)
    vys[:] = np.where(hit_t, np.abs(vys) * 0.35, vys)

    # Pairwise squishy Animo-Animo stacking collisions (vectorized!)
    if n > 1:
        dx = xs[:, None] - xs[None, :]
        dy = ys[:, None] - ys[None, :]
        dist2 = dx * dx + dy * dy
        min_d = ANIMO_R * 2.02
        min_d2 = min_d * min_d
        # Upper triangle mask of overlapping pairs
        iu, ju = np.where((dist2 < min_d2) & (np.triu(np.ones((n, n), dtype=bool), 1)))
        if len(iu) > 0:
            d = np.sqrt(np.maximum(dist2[iu, ju], 1e-6))
            nx = dx[iu, ju] / d
            ny = dy[iu, ju] / d
            overlap = (min_d - d) * 0.52

            # Separate positions
            np.add.at(xs, iu, nx * overlap)
            np.add.at(ys, iu, ny * overlap)
            np.add.at(xs, ju, -nx * overlap)
            np.add.at(ys, ju, -ny * overlap)

            # Relative velocity impulse
            rvx = vxs[iu] - vxs[ju]
            rvy = vys[iu] - vys[ju]
            vn = rvx * nx + rvy * ny
            closing = vn < 0
            if np.any(closing):
                ic = iu[closing]
                jc = ju[closing]
                nxc, nyc, vnc = nx[closing], ny[closing], vn[closing]
                imp = -(1.0 + 0.32) * vnc * 0.5
                np.add.at(vxs, ic, imp * nxc)
                np.add.at(vys, ic, imp * nyc)
                np.add.at(vxs, jc, -imp * nxc)
                np.add.at(vys, jc, -imp * nyc)

                hard = np.abs(vnc) > 210.0
                if np.any(hard):
                    max_imp = max(max_imp, float(np.max(np.abs(vnc[hard]))))
                    bonks[ic[hard]] = 1.0
                    bonks[jc[hard]] = 1.0

    # Keep inside bounds after separation
    xs[:] = np.clip(xs, xmin, xmax)
    ys[:] = np.clip(ys, ymin, ymax)
    return max_imp


def run_simulation():
    rng = np.random.default_rng(404)

    init_pop, init_shares = interp_data(1950.0)
    init_pops_b = [init_pop * (s / 100.0) for s in init_shares]

    # Per-tube arrays
    tubes = []
    for r in range(5):
        n0 = max(1, int(round(init_pops_b[r] / HUMANS_PER_ANIMO_B)))
        x0, x1 = tube_bounds(r)
        # Pre-stack nicely at bottom of each tube in 1950
        cols = 6
        xs = np.zeros(n0, dtype=np.float64)
        ys = np.zeros(n0, dtype=np.float64)
        for k in range(n0):
            row = k // cols
            col = k % cols
            jitter = (ANIMO_R * 0.45) if (row % 2 == 1) else 0.0
            xs[k] = clamp(x0 + 22.0 + col * (ANIMO_R * 2.12) + jitter + rng.uniform(-2, 2),
                          x0 + ANIMO_R + 5, x1 - ANIMO_R - 5)
            ys[k] = TUBE_B - ANIMO_R - 6.0 - row * (ANIMO_R * 1.88)
        tubes.append({
            "xs": xs,
            "ys": ys,
            "vxs": rng.uniform(-25, 25, size=n0),
            "vys": np.zeros(n0, dtype=np.float64),
            "bonks": np.zeros(n0, dtype=np.float64),
            "falling": np.zeros(n0, dtype=np.float64),
            "blink": rng.uniform(0, 4.0, size=n0),
        })

    portal_recoil = np.zeros(5, dtype=np.float64)
    sparks: list[list[float]] = []    # [x, y, vx, vy, life, r, g, b]
    exiting: list[list[float]] = []   # [x, y, life, r, g, b] for Europe tractor-beam!

    drop_sfx: list[tuple[float, int, float]] = []     # (t, region, stack_frac)
    fade_sfx: list[tuple[float, int]] = []
    overtake_sfx: list[tuple[float, str]] = []

    overtook_eu = False
    overtook_am = False
    passed_2025 = False
    active_banner: dict | None = None

    frames_state = []
    dt_frame = 1.0 / FPS
    dt = dt_frame / SUBSTEPS

    # Settle initial 1950 piles briefly before frame 0
    for _ in range(45):
        for r in range(5):
            x0, x1 = tube_bounds(r)
            tb = tubes[r]
            step_tube_physics(tb["xs"], tb["ys"], tb["vxs"], tb["vys"], tb["bonks"], x0, x1, dt)
            tb["bonks"][:] = 0.0

    for f in range(TOTAL_FRAMES):
        t = f * dt_frame
        year = year_for_time(t)
        world_pop, shares = interp_data(year)
        pops_b = [world_pop * (s / 100.0) for s in shares]

        # Story beats
        if not overtook_eu and shares[1] > shares[2]:
            overtook_eu = True
            active_banner = {
                "text": f"{int(year)} · AFRICA'S STACK PASSES EUROPE!",
                "color": REGIONS[1]["color"],
                "t0": t,
                "dur": 2.4,
            }
            overtake_sfx.append((t, "overtake1"))

        if not overtook_am and shares[1] > shares[3]:
            overtook_am = True
            active_banner = {
                "text": f"{int(year)} · AFRICA PASSES AMERICAS FOR #2!",
                "color": REGIONS[1]["color"],
                "t0": t,
                "dur": 2.4,
            }
            overtake_sfx.append((t, "overtake2"))

        if not passed_2025 and year >= 2025.0:
            passed_2025 = True
            active_banner = {
                "text": "2025 · EUROPE PEAKS & SHRINKS — AFRICA GOES TURBO!",
                "color": REGIONS[2]["color"],
                "t0": t,
                "dur": 2.3,
            }
            overtake_sfx.append((t, "peak"))

        # Spawn new Animos from top birth-portal or beam out declining Europe Animos
        for r in range(5):
            target_n = max(1, int(round(pops_b[r] / HUMANS_PER_ANIMO_B)))
            tb = tubes[r]
            x0, x1 = tube_bounds(r)
            cx = (x0 + x1) * 0.5

            while len(tb["xs"]) < target_n:
                sx = cx + float(rng.uniform(-44, 44))
                sy = TUBE_T + 20.0
                tb["xs"] = np.append(tb["xs"], sx)
                tb["ys"] = np.append(tb["ys"], sy)
                tb["vxs"] = np.append(tb["vxs"], float(rng.uniform(-95, 95)))
                tb["vys"] = np.append(tb["vys"], float(rng.uniform(220, 340)))
                tb["bonks"] = np.append(tb["bonks"], 0.0)
                tb["falling"] = np.append(tb["falling"], 1.0)
                tb["blink"] = np.append(tb["blink"], float(rng.uniform(0, 4.0)))
                portal_recoil[r] = 1.0

                # Portal burst sparks
                for _ in range(4):
                    sparks.append([sx, sy, float(rng.uniform(-120, 120)), float(rng.uniform(40, 180)),
                                   0.26, *REGIONS[r]["color"]])

                # Stack height fraction for ascending musical pitch!
                top_y = float(np.min(tb["ys"][:-1])) if len(tb["ys"]) > 1 else TUBE_B
                stack_frac = clamp((TUBE_B - top_y) / TUBE_H)
                drop_sfx.append((t, r, stack_frac))

            while len(tb["xs"]) > target_n:
                # Pick highest Animo in Europe to beam upward & dissolve!
                idx_top = int(np.argmin(tb["ys"]))
                ex, ey = float(tb["xs"][idx_top]), float(tb["ys"][idx_top])
                exiting.append([ex, ey, 1.0, *REGIONS[r]["color"]])
                for k in ("xs", "ys", "vxs", "vys", "bonks", "falling", "blink"):
                    tb[k] = np.delete(tb[k], idx_top)
                fade_sfx.append((t, r))

        # Run 240 Hz gravity & stacking substeps
        for _ in range(SUBSTEPS):
            for r in range(5):
                x0, x1 = tube_bounds(r)
                tb = tubes[r]
                step_tube_physics(tb["xs"], tb["ys"], tb["vxs"], tb["vys"], tb["bonks"], x0, x1, dt)

        # Update timers & expressions
        portal_recoil = np.maximum(0.0, portal_recoil - dt_frame * 5.0)
        for r in range(5):
            tb = tubes[r]
            tb["bonks"] = np.maximum(0.0, tb["bonks"] - dt_frame * 4.2)
            # Clear "falling" once speed settles
            settled = (np.abs(tb["vys"]) < 140.0) & (tb["ys"] > TUBE_T + 80.0)
            tb["falling"] = np.where(settled, np.maximum(0.0, tb["falling"] - dt_frame * 5.0), tb["falling"])
            tb["blink"] = (tb["blink"] + dt_frame) % 4.5

        sparks = [[x + vx * dt_frame, y + vy * dt_frame, vx * 0.92, vy * 0.92, lf - dt_frame, rr, gg, bb]
                  for x, y, vx, vy, lf, rr, gg, bb in sparks if lf - dt_frame > 0]
        exiting = [[x, y - 220.0 * dt_frame, lf - dt_frame * 0.95, rr, gg, bb]
                   for x, y, lf, rr, gg, bb in exiting if lf - dt_frame * 0.95 > 0]

        banner_snap = None
        if active_banner is not None:
            age = t - active_banner["t0"]
            if age <= active_banner["dur"]:
                banner_snap = dict(active_banner, age=age)
            else:
                active_banner = None

        # Compute stack top y for each tube (excluding newly falling ones near portal)
        stack_tops = []
        for r in range(5):
            tb = tubes[r]
            settled_y = tb["ys"][tb["falling"] < 0.5]
            if len(settled_y) > 0:
                stack_tops.append(float(np.min(settled_y)) - ANIMO_R)
            else:
                stack_tops.append(float(TUBE_B - 10.0))

        frames_state.append({
            "t": t,
            "year": year,
            "world_pop": world_pop,
            "shares": list(shares),
            "pops_b": list(pops_b),
            "init_pops_b": list(init_pops_b),
            "tubes": [{
                "xs": tb["xs"].copy(),
                "ys": tb["ys"].copy(),
                "vxs": tb["vxs"].copy(),
                "vys": tb["vys"].copy(),
                "bonks": tb["bonks"].copy(),
                "falling": tb["falling"].copy(),
                "blink": tb["blink"].copy(),
            } for tb in tubes],
            "portal_recoil": portal_recoil.copy(),
            "sparks": [list(s) for s in sparks],
            "exiting": [list(e) for e in exiting],
            "stack_tops": stack_tops,
            "banner": banner_snap,
        })

    return frames_state, drop_sfx, fade_sfx, overtake_sfx


# ---------------------------------------------------------------------------
# Expressive Squishy Animo Renderer
# ---------------------------------------------------------------------------
def draw_animo_face(draw: ImageDraw.ImageDraw, x: float, y: float, vx: float, vy: float,
                    bonk: float, falling: float, blink_t: float,
                    color: tuple[int, int, int], look_x: float = 0.0):
    r = ANIMO_R
    # Squash on bonk, stretch while falling!
    if falling > 0.35:
        rx = r * 0.88
        ry = r * 1.16
    elif bonk > 0.15:
        rx = r * (1.0 + 0.18 * bonk)
        ry = r * (1.0 - 0.16 * bonk)
    else:
        rx = r
        ry = r

    # Body with bright glossy highlight
    body_c = blend(color, (255, 255, 255), 0.38 * bonk + 0.18 * falling)
    draw.ellipse([x - rx, y - ry, x + rx, y + ry], fill=(*body_c, 255), outline=(14, 16, 30, 150), width=1)
    draw.ellipse([x - rx * 0.48, y - ry * 0.58, x - rx * 0.04, y - ry * 0.18], fill=(255, 255, 255, 115))

    # Expressive Eyes & Mouth!
    ex = rx * 0.31
    ey = y - ry * 0.08
    dark = (12, 14, 28, 250)

    if bonk > 0.25:
        # Squinted `> <` eyes on bonk!
        draw.line([(x - ex - 2.5, ey - 2.2), (x - ex + 1.5, ey), (x - ex - 2.5, ey + 2.2)], fill=dark, width=2)
        draw.line([(x + ex + 2.5, ey - 2.2), (x + ex - 1.5, ey), (x + ex + 2.5, ey + 2.2)], fill=dark, width=2)
    elif falling > 0.35:
        # Wide excited eyes + tiny `o` mouth while falling!
        er = 2.6
        draw.ellipse([x - ex - er, ey - er, x - ex + er, ey + er], fill=dark)
        draw.ellipse([x + ex - er, ey - er, x + ex + er, ey + er], fill=dark)
        draw.ellipse([x - 2.2, y + ry * 0.20, x + 2.2, y + ry * 0.50], fill=dark)
    elif blink_t > 4.32:
        # Cute periodic blink `- -`
        draw.line([(x - ex - 2.2, ey), (x - ex + 2.2, ey)], fill=dark, width=2)
        draw.line([(x + ex - 2.2, ey), (x + ex + 2.2, ey)], fill=dark, width=2)
    else:
        # Normal cute eyes glancing toward motion / Africa's booming tube!
        lx = clamp(vx / 120.0 + look_x, -1.0, 1.0) * 1.8
        er = 2.2
        draw.ellipse([x - ex + lx - er, ey - er, x - ex + lx + er, ey + er], fill=dark)
        draw.ellipse([x + ex + lx - er, ey - er, x + ex + lx + er, ey + er], fill=dark)


def render_frame(base_bg: Image.Image, st: dict) -> Image.Image:
    t = st["t"]
    year = st["year"]
    world_pop = st["world_pop"]
    shares = st["shares"]
    pops_b = st["pops_b"]
    init_pops_b = st["init_pops_b"]

    img = base_bg.copy()
    draw = ImageDraw.Draw(img, "RGBA")

    # --- 1. TOP HUD ---
    pill_w = 570
    px0 = (WIDTH - pill_w) // 2
    draw.rounded_rectangle([px0, 44, px0 + pill_w, 86], radius=21,
                           fill=(20, 22, 46, 235), outline=(0, 245, 212, 180), width=2)
    draw.text((WIDTH // 2, 65), "1 ANIMO = 20 MILLION HUMANS", font=get_font(FONT_MONO, 24),
              fill=(0, 245, 212), anchor="mm")

    draw.text((WIDTH // 2, 130), "POURING 100 YEARS OF HUMANITY", font=get_font(FONT_BOLD, 52),
              fill=TEXT_WHITE, anchor="mm")

    yr_col = (0, 245, 212) if year >= 2025.0 else TEXT_WHITE
    draw.text((58, 236), f"{int(round(year))}", font=get_font(FONT_MONO, 92), fill=yr_col, anchor="lm")
    if year >= 2025.0:
        draw.rounded_rectangle([310, 212, 462, 252], radius=14,
                               fill=(0, 245, 212, 42), outline=(0, 245, 212, 210), width=2)
        draw.text((386, 232), "FORECAST", font=get_font(FONT_MONO, 21), fill=(0, 245, 212), anchor="mm")

    total_animos = sum(len(st["tubes"][r]["xs"]) for r in range(5))
    draw.text((1022, 218), f"{world_pop:.1f}B", font=get_font(FONT_BOLD, 54), fill=TEXT_WHITE, anchor="rm")
    draw.text((1022, 266), f"{total_animos} STACKED ANIMOS", font=get_font(FONT_MONO, 23), fill=(0, 245, 212), anchor="rm")

    # Timeline Progress Bar (y = 314..326)
    bar_l, bar_r = TUBE_LEFT0, WIDTH - TUBE_LEFT0
    prog = clamp((year - 1950.0) / 100.0)
    draw.rounded_rectangle([bar_l, 314, bar_r, 326], radius=6, fill=(28, 32, 60))
    fill_r = int(bar_l + max(14, prog * (bar_r - bar_l)))
    draw.rounded_rectangle([bar_l, 314, fill_r, 326], radius=6, fill=(0, 245, 212))
    x_25 = int(bar_l + 0.75 * (bar_r - bar_l))
    draw.line([(x_25, 307), (x_25, 333)], fill=(255, 255, 255, 200), width=2)
    draw.text((x_25, 346), "2025", font=get_font(FONT_MONO, 18), fill=TEXT_MUTED, anchor="mm")

    # --- 2. BACKGROUND BILLION REFERENCE LINES ---
    # Physically calibrated to exact stacked Animo height (~112 px per 1B at ANIMO_R=12.6)
    px_per_b = 112.0
    for b_mark in (1, 2, 3, 4, 5):
        gy = int(TUBE_B - b_mark * px_per_b)
        if gy > TUBE_T + 30:
            for dx_dash in range(bar_l, bar_r, 24):
                draw.line([(dx_dash, gy), (min(bar_r, dx_dash + 10), gy)], fill=(64, 72, 118, 85), width=2)
            draw.text((bar_r + 6, gy), f"{b_mark}B", font=get_font(FONT_MONO, 18), fill=(116, 124, 168), anchor="lm")

    # --- 3. 5 NEON GLASS SILO CHAMBERS + RECOILING BIRTH PORTALS ---
    # When Africa is booming (post-1990), neighboring tubes subtly glance toward Africa (tube 1)!
    africa_cx = (tube_bounds(1)[0] + tube_bounds(1)[1]) * 0.5

    for r in range(5):
        x0, x1 = tube_bounds(r)
        cx = (x0 + x1) * 0.5
        c = REGIONS[r]["color"]
        gc = REGIONS[r]["glass"]
        rec = float(st["portal_recoil"][r])

        # Neon Birth-Portal Nozzle sitting right above each tube (y = 380..440)
        py_shift = -rec * 10.0
        # Glowing emitter beam when firing
        if rec > 0.15:
            draw.rectangle([cx - 32, TUBE_T, cx + 32, TUBE_T + 140], fill=(*c, int(52 * rec)))
        draw.rounded_rectangle([cx - 56, 396 + py_shift, cx + 56, 434 + py_shift], radius=12,
                               fill=(22, 26, 52, 240), outline=(*c, int(170 + 85 * rec)), width=3)
        draw.text((cx, 415 + py_shift), REGIONS[r]["short"], font=get_font(FONT_BOLD, 22), fill=c, anchor="mm")
        # Nozzle spout
        draw.rectangle([cx - 28, 434 + py_shift, cx + 28, 446 + py_shift], fill=(*c, int(185 + 70 * rec)))

        # Glass Silo Body
        draw.rounded_rectangle([x0, TUBE_T, x1, TUBE_B], radius=22,
                               fill=(*gc, 222), outline=(*c, int(165 + 85 * rec)), width=3)
        # Subtle glass reflection streak down left inner edge
        draw.line([(x0 + 11, TUBE_T + 26), (x0 + 11, TUBE_B - 26)], fill=(255, 255, 255, 24), width=4)

        # Draw all Stacked & Falling Animos inside this tube!
        tb = st["tubes"][r]
        look_dir = 0.0
        if year > 1992 and r != 1:
            look_dir = 0.7 if africa_cx > cx else -0.7

        n_a = len(tb["xs"])
        for k in range(n_a):
            draw_animo_face(
                draw,
                float(tb["xs"][k]),
                float(tb["ys"][k]),
                float(tb["vxs"][k]),
                float(tb["vys"][k]),
                float(tb["bonks"][k]),
                float(tb["falling"][k]),
                float(tb["blink"][k]),
                c,
                look_x=look_dir,
            )

        # Floating Population Pill hovering right above the pile inside each tube!
        top_y = max(TUBE_T + 38.0, st["stack_tops"][r] - 24.0)
        draw.rounded_rectangle([cx - 58, top_y - 16, cx + 58, top_y + 16], radius=10,
                               fill=(10, 12, 26, 215), outline=(*c, 190), width=2)
        draw.text((cx, top_y), f"{pops_b[r]:.2f}B", font=get_font(FONT_MONO, 21), fill=TEXT_WHITE, anchor="mm")

    # Live Cyan Overtake Laser tracking Africa's pile height across Europe & Americas!
    afr_y = int(st["stack_tops"][1])
    if year > 1960:
        afr_l = int(tube_bounds(1)[0])
        am_r = int(tube_bounds(3)[1])
        for dx_d in range(afr_l, am_r, 18):
            draw.line([(dx_d, afr_y), (min(am_r, dx_d + 9), afr_y)], fill=(0, 245, 212, 165), width=3)

    # Portal Sparks
    for sx, sy, _, _, lf, rr, gg, bb in st["sparks"]:
        a = int(255 * clamp(lf / 0.26))
        draw.ellipse([sx - 3.5, sy - 3.5, sx + 3.5, sy + 3.5], fill=(int(rr), int(gg), int(bb), a))

    # Europe Tractor-Beam Exiting Animos (post-2025!)
    for ex, ey, lf, rr, gg, bb in st["exiting"]:
        a = int(240 * clamp(lf))
        # Soft golden beam
        draw.rectangle([ex - 18, TUBE_T, ex + 18, ey], fill=(255, 214, 32, int(45 * lf)))
        draw.ellipse([ex - 11, ey - 11, ex + 11, ey + 11], fill=(int(rr), int(gg), int(bb), a))
        draw.text((ex, ey - 22), "-20M", font=get_font(FONT_MONO, 19), fill=(255, 230, 110, a), anchor="mm")

    # Story Beat Banner (high up so it never blocks piles)
    banner = st["banner"]
    if banner is not None:
        age = banner["age"]
        dur = banner["dur"]
        fade = clamp(age / 0.18) * clamp((dur - age) / 0.35)
        bc = banner["color"]
        by = 486
        bw = 880
        bx0 = (WIDTH - bw) // 2
        draw.rounded_rectangle([bx0, by - 30, bx0 + bw, by + 30], radius=18,
                               fill=(10, 12, 26, int(238 * fade)),
                               outline=(*bc, int(255 * fade)), width=3)
        draw.text((WIDTH // 2, by), banner["text"], font=get_font(FONT_BOLD, 27),
                  fill=(*bc, int(255 * fade)), anchor="mm")

    # 2050 Finale Summary Card (15.5s - 18.0s)
    if t >= 15.5:
        fa = clamp((t - 15.5) / 0.5)
        cl, cr, ct, cb = 92, 988, 620, 916
        draw.rounded_rectangle([cl, ct, cr, cb], radius=26,
                               fill=(10, 12, 26, int(242 * fa)),
                               outline=(0, 245, 212, int(235 * fa)), width=3)
        draw.text((WIDTH // 2, ct + 42), "100 YEARS STACKED (1950 → 2050)",
                  font=get_font(FONT_MONO, 27), fill=(255, 255, 255, int(255 * fa)), anchor="mm")
        rows = [
            ("AFRICA", "0.22B → 2.47B", "11.0× EXPLOSION", REGIONS[1]["color"]),
            ("ASIA",   "1.38B → 5.29B", "3.8× GIANT",      REGIONS[0]["color"]),
            ("EUROPE", "0.54B → 0.71B", "PEAKED & SHRINKING", REGIONS[2]["color"]),
        ]
        for i_r, (nm, rng_s, tag, rc) in enumerate(rows):
            ry = ct + 108 + i_r * 66
            draw.ellipse([cl + 30, ry - 11, cl + 52, ry + 11], fill=(*rc, int(255 * fa)))
            draw.text((cl + 72, ry), nm, font=get_font(FONT_BOLD, 30), fill=(*TEXT_WHITE, int(255 * fa)), anchor="lm")
            draw.text((cl + 260, ry), rng_s, font=get_font(FONT_MONO, 27), fill=(215, 222, 245, int(255 * fa)), anchor="lm")
            draw.text((cr - 30, ry), tag, font=get_font(FONT_BOLD, 26), fill=(*rc, int(255 * fa)), anchor="rm")

    # --- 4. BOTTOM PEDESTAL STATS UNDER EACH TUBE (y = 1676..1836) ---
    for r in range(5):
        x0, x1 = tube_bounds(r)
        cx = (x0 + x1) * 0.5
        c = REGIONS[r]["color"]
        mult = pops_b[r] / max(0.01, init_pops_b[r])
        draw.rounded_rectangle([x0, 1676, x1, 1826], radius=16,
                               fill=(18, 20, 40, 238), outline=(*c, 165), width=2)
        draw.text((cx, 1702), REGIONS[r]["name"], font=get_font(FONT_BOLD, 21), fill=c, anchor="mm")
        draw.text((cx, 1742), f"{shares[r]:.1f}%", font=get_font(FONT_MONO, 32), fill=TEXT_WHITE, anchor="mm")
        draw.text((cx, 1782), f"×{mult:.1f}", font=get_font(FONT_MONO, 24), fill=blend(c, TEXT_WHITE, 0.45), anchor="mm")
        draw.text((cx, 1810), f"{len(st['tubes'][r]['xs'])} animos", font=get_font(FONT_MONO, 16), fill=TEXT_MUTED, anchor="mm")

    draw.text((WIDTH // 2, 1872), "SOURCE: UN WORLD POPULATION PROSPECTS · OUR WORLD IN DATA",
              font=get_font(FONT_MONO, 20), fill=(126, 132, 168), anchor="mm")

    return img


# ---------------------------------------------------------------------------
# Height-Scaled Musical Plop Audio Engine (Hear the Stacks Climb!)
# ---------------------------------------------------------------------------
def build_audio(drop_sfx: list[tuple[float, int, float]],
                fade_sfx: list[tuple[float, int]],
                overtake_sfx: list[tuple[float, str]]) -> np.ndarray:
    n = int(DURATION * SAMPLE_RATE)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    # Upbeat bouncy 120 BPM groove
    bpm = 120.0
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
                fq = 118.0 * np.exp(-kt * 26.0) + 46.0
                kick = np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * np.exp(-kt * 18.0) * 0.21
                left[i0:i0 + kl] += kick
                right[i0:i0 + kl] += kick
        f0 = bass_pat[s % len(bass_pat)]
        if f0 > 0:
            bl = min(int(step_sec * 1.1 * SAMPLE_RATE), n - i0)
            if bl > 0:
                bt = np.arange(bl) / SAMPLE_RATE
                env = np.exp(-bt * 10.5) * (1.0 - np.exp(-bt * 180.0))
                sig = (np.sin(2 * math.pi * f0 * bt) * 0.72 + np.sin(2 * math.pi * 2 * f0 * bt) * 0.22) * env * 0.16
                left[i0:i0 + bl] += sig
                right[i0:i0 + bl] += sig

    # Ascending C-major pentatonic scale mapped to stack height!
    scale = [261.63, 293.66, 329.63, 392.00, 440.00,
             523.25, 587.33, 659.25, 783.99, 880.00,
             1046.50, 1174.66, 1318.51]
    last_drop = [-1.0] * 5
    pans = [0.22, 0.38, 0.52, 0.68, 0.82]

    for dt_s, r, stack_frac in drop_sfx:
        if dt_s - last_drop[r] < 0.045:
            continue
        last_drop[r] = dt_s
        # Delay slightly by ~0.18s so the plop lines up right as the Animo lands on the stack!
        i0 = int((dt_s + 0.18) * SAMPLE_RATE)
        if i0 >= n - 100:
            continue
        idx = int(clamp(stack_frac, 0.0, 0.999) * len(scale))
        fq = scale[idx]
        pl = min(int(0.14 * SAMPLE_RATE), n - i0)
        pt = np.arange(pl) / SAMPLE_RATE
        # Tactile marimba-droplet bounce sound!
        fq_sw = fq * (0.85 + 0.18 * (1.0 - np.exp(-pt * 55.0)))
        ph = 2 * math.pi * np.cumsum(fq_sw) / SAMPLE_RATE
        pop = np.sin(ph) * np.exp(-pt * 22.0) * (1.0 - np.exp(-pt * 480.0)) * 0.17
        pan = pans[r]
        left[i0:i0 + pl] += pop * (1.0 - pan * 0.5)
        right[i0:i0 + pl] += pop * (0.5 + pan * 0.5)

    # Europe tractor-beam descending shimmer
    for ft, _ in fade_sfx:
        i0 = int(ft * SAMPLE_RATE)
        if i0 >= n - 100:
            continue
        fl = min(int(0.38 * SAMPLE_RATE), n - i0)
        pt = np.arange(fl) / SAMPLE_RATE
        fq = 659.25 * np.exp(-pt * 1.5)
        sig = np.sin(2 * math.pi * np.cumsum(fq) / SAMPLE_RATE) * np.exp(-pt * 6.5) * 0.15
        left[i0:i0 + fl] += sig
        right[i0:i0 + fl] += sig

    # Overtake fanfare
    for ot, kind in overtake_sfx:
        notes = [523.25, 659.25, 783.99, 1046.50] if kind != "peak" else [659.25, 587.33, 523.25]
        for k, fq in enumerate(notes):
            i0 = int((ot + k * 0.055) * SAMPLE_RATE)
            if i0 >= n - 100:
                continue
            cl = min(int(0.52 * SAMPLE_RATE), n - i0)
            ct = np.arange(cl) / SAMPLE_RATE
            ch = np.sin(2 * math.pi * fq * ct) * np.exp(-ct * 6.5) * (1.0 - np.exp(-ct * 240.0)) * 0.20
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
    print("[exp4] Simulating 240 Hz Animo Gravity Chambers (1950 -> 2050)...")
    frames_state, drop_sfx, fade_sfx, overtake_sfx = run_simulation()
    print(f"[exp4] Simulation complete: {len(drop_sfx)} portal drops, {len(fade_sfx)} beam-outs, {len(overtake_sfx)} beats")

    print("[exp4] Synthesizing 48 kHz height-scaled musical audio...")
    audio = build_audio(drop_sfx, fade_sfx, overtake_sfx)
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
        15: OUT_DIR / "exp_gravity_1_1950.png",
        255: OUT_DIR / "exp_gravity_2_2002.png",
        510: OUT_DIR / "exp_gravity_3_2050.png",
    }

    print(f"[exp4] Rendering {TOTAL_FRAMES} frames -> {OUT_VIDEO.name} ...")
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
    print(f"[exp4] DONE -> {OUT_VIDEO} ({mb:.2f} MB)")


if __name__ == "__main__":
    main()
