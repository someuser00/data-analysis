#!/usr/bin/env python3
"""
EXPERIMENTAL #2 — Funky Physics Arena Clash Data Visualization (1080x1920 @ 30fps)
Lives strictly in `experiments/` (not wired into daily auto-publishing).

Data: Share of World Population by Region, 1950 -> 2050 (UN WPP / Our World in Data)
Concept:
  - 5 glowing, 3D-shaded neon continent orbs bounce & collide inside a reactive
    neon bumper arena with real 180 Hz 2D elastic collision physics.
  - Each orb's AREA scales strictly with its real population share: watch Europe
    shrink from #2 giant (21.7%) into a tiny marble (7.3%) getting bullied around
    the ring as Africa inflates from 9.0% into a 25.5% cyan juggernaut!
  - Reactive bumper walls flash in the hitting orb's color, collisions burst with
    neon sparks + micro screen-shake, and every bounce triggers a pentatonic
    musical synth-pluck pitched inversely to orb size over a 124 BPM funky groove.
  - Live animated leaderboard at the bottom physically slides & swaps ranks on
    overtakes (1996: Africa > Europe, 2003: Africa > Americas), capped by a 2050
    100-year scoreboard summary.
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
SUBSTEPS = 6

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
OUT_VIDEO = OUT_DIR / "exp_physics_arena_clash.mp4"

# Arena geometry
ARENA_L = 62
ARENA_R = 1018
ARENA_T = 438
ARENA_B = 1438
ARENA_W = ARENA_R - ARENA_L
ARENA_H = ARENA_B - ARENA_T

# High-contrast arcade palette
BG_TOP = (8, 9, 20)
BG_BOT = (16, 12, 34)
ARENA_BG = (11, 13, 27)
TEXT_WHITE = (250, 250, 255)
TEXT_MUTED = (162, 168, 204)

REGIONS = [
    {"name": "ASIA",     "short": "ASIA", "color": (255, 42, 133)},  # Electric Magenta
    {"name": "AFRICA",   "short": "AFR",  "color": (0, 245, 212)},   # Neon Cyan
    {"name": "EUROPE",   "short": "EUR",  "color": (255, 214, 10)},  # Arcade Gold
    {"name": "AMERICAS", "short": "AMER", "color": (163, 92, 255)},  # Hyper Violet
    {"name": "OCEANIA",  "short": "OCE",  "color": (114, 239, 132)}, # Acid Mint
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
            # Smoothstep for natural demographic flow
            t = t * t * (3.0 - 2.0 * t)
            pop = p0 + (p1 - p0) * t
            shares = [s0[j] + (s1[j] - s0[j]) * t for j in range(5)]
            return pop, shares
    return KEYFRAMES[-1][1], list(KEYFRAMES[-1][2])


def share_to_radius(share_pct: float) -> float:
    # Area-proportional sizing with a crisp playable minimum for Oceania
    return max(35.0, math.sqrt(max(share_pct, 0.4)) * 30.8)


def year_for_time(t: float) -> float:
    # 0.0 - 1.1s: hold 1950 while orbs drop & bounce in
    # 1.1 - 15.2s: sweep 1950 -> 2050
    # 15.2 - 18.0s: hold 2050 for finale scoreboard
    if t <= 1.1:
        return 1950.0
    if t >= 15.2:
        return 2050.0
    p = (t - 1.1) / (15.2 - 1.1)
    return 1950.0 + p * 100.0


def build_base_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))

    # Subtle dot matrix inside arena
    draw.rounded_rectangle(
        [ARENA_L, ARENA_T, ARENA_R, ARENA_B],
        radius=28,
        fill=ARENA_BG,
        outline=(42, 48, 86),
        width=3,
    )
    for gx in range(ARENA_L + 44, ARENA_R - 20, 48):
        for gy in range(ARENA_T + 44, ARENA_B - 20, 48):
            draw.ellipse([gx - 2, gy - 2, gx + 2, gy + 2], fill=(28, 33, 62))
    return img


# ---------------------------------------------------------------------------
# Physics Simulation (pre-run cleanly so audio & video are 100% locked!)
# ---------------------------------------------------------------------------
def run_simulation():
    rng = np.random.default_rng(77)

    # Initial positions spread nicely inside arena
    pos = np.array([
        [370.0, 790.0],   # Asia (big top-left)
        [775.0, 1180.0],  # Africa (bottom-right, ready to surge)
        [765.0, 745.0],   # Europe (top-right, starts #2!)
        [345.0, 1215.0],  # Americas (bottom-left)
        [560.0, 1020.0],  # Oceania (zippy pinball in center)
    ], dtype=np.float64)

    # Energetic arcade velocities (px/sec)
    vel = np.array([
        [210.0, 175.0],
        [-340.0, -290.0],
        [-245.0, 265.0],
        [295.0, -240.0],
        [430.0, -370.0],
    ], dtype=np.float64)

    trails: list[list[tuple[float, float, float]]] = [[] for _ in range(5)]
    flash = np.zeros(5, dtype=np.float64)          # orb hit flash 0..1
    wall_flash = [0.0, 0.0, 0.0, 0.0]              # L, R, T, B
    wall_color = [(0, 245, 212)] * 4

    sparks: list[list[float]] = []                 # [x, y, vx, vy, life, max_life, r, g, b]
    rings: list[list[float]] = []                  # [x, y, radius, max_r, life, r, g, b]
    shake = 0.0

    # Animated leaderboard y-slots (smoothly interpolated!)
    _, init_shares = interp_data(1950.0)
    init_order = sorted(range(5), key=lambda k: init_shares[k], reverse=True)
    rank_pos = np.zeros(5, dtype=np.float64)
    for slot, idx in enumerate(init_order):
        rank_pos[idx] = float(slot)

    # Overtake trackers
    overtook_eu = False
    overtook_am = False
    passed_2025 = False
    active_banner: dict | None = None

    # Recorded per-frame snapshots + audio events
    frames_state = []
    audio_hits: list[tuple[float, int, float, float]] = []       # (t, region_idx, speed, radius)
    overtake_sfx: list[tuple[float, str]] = []                   # (t, kind)
    last_hit_time = [-1.0] * 5

    dt_frame = 1.0 / FPS
    dt = dt_frame / SUBSTEPS

    for f in range(TOTAL_FRAMES):
        t = f * dt_frame
        year = year_for_time(t)
        world_pop, shares = interp_data(year)
        radii = np.array([share_to_radius(s) for s in shares], dtype=np.float64)
        masses = radii * radii  # physical mass proportional to area!

        # Detect historic overtakes
        if not overtook_eu and shares[1] > shares[2]:
            overtook_eu = True
            active_banner = {
                "text": f"{int(year)} · AFRICA OVERTAKES EUROPE!",
                "color": REGIONS[1]["color"],
                "t0": t,
                "dur": 2.2,
                "pair": (1, 2),
            }
            overtake_sfx.append((t, "overtake1"))
            shake = max(shake, 14.0)
            mx = (pos[1, 0] + pos[2, 0]) * 0.5
            my = (pos[1, 1] + pos[2, 1]) * 0.5
            rings.append([mx, my, 40.0, 420.0, 1.0, *REGIONS[1]["color"]])
            for _ in range(28):
                ang = rng.uniform(0, 2 * math.pi)
                spd = rng.uniform(180, 620)
                sparks.append([pos[1, 0], pos[1, 1], math.cos(ang) * spd, math.sin(ang) * spd,
                               0.65, 0.65, *REGIONS[1]["color"]])

        if not overtook_am and shares[1] > shares[3]:
            overtook_am = True
            active_banner = {
                "text": f"{int(year)} · AFRICA CLAIMS #2 IN THE WORLD!",
                "color": REGIONS[1]["color"],
                "t0": t,
                "dur": 2.3,
                "pair": (1, 3),
            }
            overtake_sfx.append((t, "overtake2"))
            shake = max(shake, 16.0)
            rings.append([pos[1, 0], pos[1, 1], radii[1], 480.0, 1.0, *REGIONS[1]["color"]])
            for _ in range(32):
                ang = rng.uniform(0, 2 * math.pi)
                spd = rng.uniform(220, 680)
                sparks.append([pos[1, 0], pos[1, 1], math.cos(ang) * spd, math.sin(ang) * spd,
                               0.7, 0.7, *REGIONS[1]["color"]])

        if not passed_2025 and year >= 2025.0:
            passed_2025 = True
            active_banner = {
                "text": "2025 · TODAY (8.2B) → FORECASTING TO 2050",
                "color": (255, 255, 255),
                "t0": t,
                "dur": 1.8,
                "pair": None,
            }
            overtake_sfx.append((t, "today"))

        # Physics substeps
        in_finale = t >= 15.2
        for _ in range(SUBSTEPS):
            # Keep lively arcade energy (gentle speed regulation so they never stall or go crazy)
            for i in range(5):
                spd = math.hypot(vel[i, 0], vel[i, 1])
                if in_finale:
                    vel[i] *= (1.0 - 2.4 * dt)
                else:
                    target_min = 210.0 + (1.0 - clamp(radii[i] / 240.0)) * 240.0
                    target_max = 520.0 + (1.0 - clamp(radii[i] / 240.0)) * 260.0
                    if spd < target_min and spd > 1e-3:
                        vel[i] *= 1.0 + 1.8 * dt
                    elif spd > target_max:
                        vel[i] *= 1.0 - 1.5 * dt

            pos += vel * dt

            # Wall collisions
            for i in range(5):
                r = radii[i]
                hit_w = -1
                if pos[i, 0] - r < ARENA_L:
                    pos[i, 0] = ARENA_L + r
                    vel[i, 0] = abs(vel[i, 0]) * 0.99
                    hit_w = 0
                    hx, hy = ARENA_L, pos[i, 1]
                elif pos[i, 0] + r > ARENA_R:
                    pos[i, 0] = ARENA_R - r
                    vel[i, 0] = -abs(vel[i, 0]) * 0.99
                    hit_w = 1
                    hx, hy = ARENA_R, pos[i, 1]

                if pos[i, 1] - r < ARENA_T:
                    pos[i, 1] = ARENA_T + r
                    vel[i, 1] = abs(vel[i, 1]) * 0.99
                    hit_w = 2
                    hx, hy = pos[i, 0], ARENA_T
                elif pos[i, 1] + r > ARENA_B:
                    pos[i, 1] = ARENA_B - r
                    vel[i, 1] = -abs(vel[i, 1]) * 0.99
                    hit_w = 3
                    hx, hy = pos[i, 0], ARENA_B

                if hit_w >= 0 and not in_finale:
                    spd = math.hypot(vel[i, 0], vel[i, 1])
                    wall_flash[hit_w] = 1.0
                    wall_color[hit_w] = REGIONS[i]["color"]
                    flash[i] = max(flash[i], 0.55)
                    if t - last_hit_time[i] > 0.085 and spd > 140:
                        last_hit_time[i] = t
                        audio_hits.append((t, i, spd * 0.72, float(r)))
                    for _ in range(5):
                        ang = rng.uniform(0, 2 * math.pi)
                        sp = rng.uniform(90, 320)
                        sparks.append([hx, hy, math.cos(ang) * sp, math.sin(ang) * sp,
                                       0.28, 0.28, *REGIONS[i]["color"]])

            # Pairwise elastic orb collisions
            for i in range(5):
                for j in range(i + 1, 5):
                    dx = pos[j, 0] - pos[i, 0]
                    dy = pos[j, 1] - pos[i, 1]
                    dist = math.hypot(dx, dy)
                    min_dist = radii[i] + radii[j] + 4.0
                    if dist < min_dist:
                        if dist < 1e-4:
                            nx, ny = 1.0, 0.0
                            dist = 1.0
                        else:
                            nx, ny = dx / dist, dy / dist

                        # Separate overlap weighted by inverse mass
                        overlap = min_dist - dist
                        inv_m1 = 1.0 / masses[i]
                        inv_m2 = 1.0 / masses[j]
                        inv_sum = inv_m1 + inv_m2
                        pos[i, 0] -= nx * overlap * (inv_m1 / inv_sum)
                        pos[i, 1] -= ny * overlap * (inv_m1 / inv_sum)
                        pos[j, 0] += nx * overlap * (inv_m2 / inv_sum)
                        pos[j, 1] += ny * overlap * (inv_m2 / inv_sum)

                        # Relative velocity along normal
                        rvx = vel[j, 0] - vel[i, 0]
                        rvy = vel[j, 1] - vel[i, 1]
                        vel_along_n = rvx * nx + rvy * ny
                        if vel_along_n < 0:
                            restitution = 0.98 if not in_finale else 0.45
                            impulse = -(1.0 + restitution) * vel_along_n / inv_sum
                            vel[i, 0] -= impulse * inv_m1 * nx
                            vel[i, 1] -= impulse * inv_m1 * ny
                            vel[j, 0] += impulse * inv_m2 * nx
                            vel[j, 1] += impulse * inv_m2 * ny

                            impact = abs(vel_along_n)
                            if impact > 90 and not in_finale:
                                flash[i] = 1.0
                                flash[j] = 1.0
                                shake = max(shake, min(11.0, impact * 0.015))
                                cx = pos[i, 0] + nx * radii[i]
                                cy = pos[i, 1] + ny * radii[i]
                                c_mix = blend(REGIONS[i]["color"], REGIONS[j]["color"], 0.5)
                                rings.append([cx, cy, 12.0, 120.0 + impact * 0.12, 1.0, *c_mix])
                                for _ in range(11):
                                    ang = rng.uniform(0, 2 * math.pi)
                                    sp = rng.uniform(140, 480)
                                    col = REGIONS[i]["color"] if rng.random() < 0.5 else REGIONS[j]["color"]
                                    sparks.append([cx, cy, math.cos(ang) * sp, math.sin(ang) * sp,
                                                   0.38, 0.38, *col])
                                # Trigger musical hit for the smaller/faster orb
                                hit_idx = i if radii[i] < radii[j] else j
                                if t - last_hit_time[hit_idx] > 0.06:
                                    last_hit_time[hit_idx] = t
                                    audio_hits.append((t, hit_idx, impact, float(radii[hit_idx])))

        # Update trails, sparks, rings, flashes, leaderboard slots
        for i in range(5):
            trails[i].append((float(pos[i, 0]), float(pos[i, 1]), float(radii[i])))
            if len(trails[i]) > 8:
                trails[i].pop(0)
        flash = np.maximum(0.0, flash - dt_frame * 3.8)
        for w in range(4):
            wall_flash[w] = max(0.0, wall_flash[w] - dt_frame * 3.2)
        shake = max(0.0, shake - dt_frame * 36.0)

        new_sparks = []
        for s in sparks:
            s[0] += s[2] * dt_frame
            s[1] += s[3] * dt_frame
            s[2] *= 0.93
            s[3] *= 0.93
            s[4] -= dt_frame
            if s[4] > 0:
                new_sparks.append(s)
        sparks = new_sparks

        new_rings = []
        for rg in rings:
            rg[4] -= dt_frame * 2.2
            if rg[4] > 0:
                new_rings.append(rg)
        rings = new_rings

        order = sorted(range(5), key=lambda k: shares[k], reverse=True)
        for slot, idx in enumerate(order):
            rank_pos[idx] += (slot - rank_pos[idx]) * 0.22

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
            "pos": pos.copy(),
            "vel": vel.copy(),
            "radii": radii.copy(),
            "trails": [list(tr) for tr in trails],
            "flash": flash.copy(),
            "wall_flash": list(wall_flash),
            "wall_color": list(wall_color),
            "sparks": [list(s) for s in sparks],
            "rings": [list(rg) for rg in rings],
            "shake": shake,
            "rank_pos": rank_pos.copy(),
            "order": list(order),
            "banner": banner_snap,
        })

    return frames_state, audio_hits, overtake_sfx


# ---------------------------------------------------------------------------
# Frame Renderer
# ---------------------------------------------------------------------------
def draw_crown(draw: ImageDraw.ImageDraw, cx: float, cy: float, tilt: float = 0.0):
    # Sleek golden vector crown above #1 orb
    pts_local = [
        (-24, 12), (-28, -10), (-11, 1), (0, -16), (11, 1), (28, -10), (24, 12)
    ]
    ca, sa = math.cos(tilt), math.sin(tilt)
    pts = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts_local]
    draw.polygon(pts, fill=(255, 214, 10), outline=(255, 248, 200))


def render_frame(base_bg: Image.Image, st: dict, rng_shake: np.random.Generator) -> Image.Image:
    t = st["t"]
    year = st["year"]
    world_pop = st["world_pop"]
    shares = st["shares"]
    pos = st["pos"]
    vel = st["vel"]
    radii = st["radii"]
    flash = st["flash"]
    shake = st["shake"]

    # Beat pulse synced to 124 BPM
    beat_phase = (t * 124.0 / 60.0) % 1.0
    beat_kick = math.exp(-beat_phase * 7.0)

    sx = int(rng_shake.uniform(-shake, shake)) if shake > 0.3 else 0
    sy = int(rng_shake.uniform(-shake, shake)) if shake > 0.3 else 0

    img = base_bg.copy()
    draw = ImageDraw.Draw(img, "RGBA")

    # --- 1. TOP HUD ---
    f_eyebrow = get_font(FONT_MONO, 24)
    f_title = get_font(FONT_BOLD, 56)
    f_year = get_font(FONT_MONO, 92)
    f_pop = get_font(FONT_BOLD, 48)
    f_pop_lbl = get_font(FONT_MONO, 22)

    # Eyebrow pill
    pill_w = 500
    px0 = (WIDTH - pill_w) // 2
    draw.rounded_rectangle([px0, 56, px0 + pill_w, 98], radius=21, fill=(24, 20, 48, 220), outline=(0, 245, 212, 160), width=2)
    draw.text((WIDTH // 2, 77), "POPULATION ARENA · 1950 → 2050", font=f_eyebrow, fill=(0, 245, 212), anchor="mm")

    # Punchy Hook Title
    draw.text((WIDTH // 2, 146), "WHO GROWS. WHO SHRINKS.", font=f_title, fill=TEXT_WHITE, anchor="mm")

    # Giant Year (left) + World Pop (right)
    yr_str = f"{int(round(year))}"
    yr_col = (0, 245, 212) if year >= 2025 else TEXT_WHITE
    draw.text((76, 256), yr_str, font=f_year, fill=yr_col, anchor="lm")
    if year >= 2025.0:
        draw.rounded_rectangle([326, 232, 474, 272], radius=14, fill=(0, 245, 212, 42), outline=(0, 245, 212, 200), width=2)
        draw.text((400, 252), "FORECAST", font=get_font(FONT_MONO, 21), fill=(0, 245, 212), anchor="mm")

    draw.text((1006, 238), f"{world_pop:.1f}B", font=f_pop, fill=TEXT_WHITE, anchor="rm")
    draw.text((1006, 282), "WORLD POPULATION", font=f_pop_lbl, fill=TEXT_MUTED, anchor="rm")

    # Live 100% Stacked Share Bar (y = 338..384)
    bar_l, bar_r, bar_t, bar_b = 64, 1016, 338, 384
    bar_w = bar_r - bar_l
    draw.rounded_rectangle([bar_l - 2, bar_t - 2, bar_r + 2, bar_b + 2], radius=14, fill=(20, 22, 44), outline=(55, 62, 108), width=2)
    cur_x = float(bar_l)
    total_sh = sum(shares)
    for idx in st["order"]:
        seg_w = (shares[idx] / total_sh) * bar_w
        c = REGIONS[idx]["color"]
        x0 = int(cur_x)
        x1 = int(cur_x + seg_w)
        if x1 > x0 + 1:
            draw.rectangle([x0 + 1, bar_t + 3, x1 - 1, bar_b - 3], fill=(*c, 235))
            if seg_w >= 84:
                draw.text(((x0 + x1) // 2, (bar_t + bar_b) // 2), f"{REGIONS[idx]['short']} {shares[idx]:.0f}%",
                          font=get_font(FONT_BOLD, 20), fill=(10, 12, 22), anchor="mm")
        cur_x += seg_w

    # Tiny timeline progress bar underneath (y = 398..408)
    prog = clamp((year - 1950.0) / 100.0)
    draw.rounded_rectangle([bar_l, 398, bar_r, 408], radius=5, fill=(32, 36, 66))
    fill_r = int(bar_l + max(10, prog * bar_w))
    draw.rounded_rectangle([bar_l, 398, fill_r, 408], radius=5, fill=(0, 245, 212))
    # 2025 tick mark
    x_2025 = int(bar_l + 0.75 * bar_w)
    draw.line([(x_2025, 393), (x_2025, 413)], fill=(255, 255, 255, 190), width=2)

    # --- 2. REACTIVE NEON BUMPER ARENA ---
    al, ar, at, ab = ARENA_L + sx, ARENA_R + sx, ARENA_T + sy, ARENA_B + sy

    # Ambient arena pulse border
    border_alpha = int(100 + 60 * beat_kick)
    draw.rounded_rectangle([al, at, ar, ab], radius=28, outline=(95, 110, 195, border_alpha), width=4)

    # Reactive glowing wall bumpers (L=0, R=1, T=2, B=3)
    wf = st["wall_flash"]
    wc = st["wall_color"]
    if wf[0] > 0.02:
        c = wc[0]
        a = int(245 * wf[0])
        draw.line([(al + 2, at + 24), (al + 2, ab - 24)], fill=(*c, a), width=10)
        draw.line([(al + 8, at + 24), (al + 8, ab - 24)], fill=(*c, a // 3), width=18)
    if wf[1] > 0.02:
        c = wc[1]
        a = int(245 * wf[1])
        draw.line([(ar - 2, at + 24), (ar - 2, ab - 24)], fill=(*c, a), width=10)
        draw.line([(ar - 8, at + 24), (ar - 8, ab - 24)], fill=(*c, a // 3), width=18)
    if wf[2] > 0.02:
        c = wc[2]
        a = int(245 * wf[2])
        draw.line([(al + 24, at + 2), (ar - 24, at + 2)], fill=(*c, a), width=10)
        draw.line([(al + 24, at + 8), (ar - 24, at + 8)], fill=(*c, a // 3), width=18)
    if wf[3] > 0.02:
        c = wc[3]
        a = int(245 * wf[3])
        draw.line([(al + 24, ab - 2), (ar - 24, ab - 2)], fill=(*c, a), width=10)
        draw.line([(al + 24, ab - 8), (ar - 24, ab - 8)], fill=(*c, a // 3), width=18)

    # Expanding collision shockwave rings
    for rg in st["rings"]:
        rx, ry, r0, rmax, life, rr, gg, bb = rg
        rad = r0 + (1.0 - life) * (rmax - r0)
        a = int(210 * life * life)
        draw.ellipse([rx + sx - rad, ry + sy - rad, rx + sx + rad, ry + sy + rad],
                     outline=(int(rr), int(gg), int(bb), a), width=max(2, int(6 * life)))

    # Overtake electric tether between Africa & overtaken continent
    banner = st["banner"]
    if banner and banner.get("pair") and banner["age"] < 1.1:
        ia, ib = banner["pair"]
        fade = 1.0 - (banner["age"] / 1.1)
        x1, y1 = pos[ia, 0] + sx, pos[ia, 1] + sy
        x2, y2 = pos[ib, 0] + sx, pos[ib, 1] + sy
        draw.line([(x1, y1), (x2, y2)], fill=(0, 245, 212, int(190 * fade)), width=8)
        draw.line([(x1, y1), (x2, y2)], fill=(255, 255, 255, int(230 * fade)), width=3)

    # Motion trails (ghost afterimages)
    for i in range(5):
        c = REGIONS[i]["color"]
        tr = st["trails"][i]
        for k, (tx, ty, trad) in enumerate(tr[:-1]):
            frac = (k + 1) / max(1, len(tr))
            a = int(28 * frac * frac)
            r_tr = trad * (0.72 + 0.25 * frac)
            draw.ellipse([tx + sx - r_tr, ty + sy - r_tr, tx + sx + r_tr, ty + sy + r_tr], fill=(*c, a))

    # Draw 5 Physical Neon Orbs
    for i in range(5):
        cx, cy = pos[i, 0] + sx, pos[i, 1] + sy
        r = radii[i] * (1.0 + 0.028 * beat_kick + 0.06 * flash[i])
        c = REGIONS[i]["color"]
        fl = float(flash[i])

        # Outer neon halo
        for mul, alpha in [(1.24, 24), (1.12, 52)]:
            rr = r * mul
            draw.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=(*c, alpha))

        # Deep saturated glass body
        body_col = blend((16, 18, 36), c, 0.30 + 0.35 * fl)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(*body_col, 242))

        # Inner glowing core gradient
        core_r = r * 0.72
        core_col = blend(c, (255, 255, 255), 0.20 + 0.45 * fl)
        draw.ellipse([cx - core_r, cy - core_r, cx + core_r, cy + core_r], fill=(*core_col, 55))

        # Crisp neon rim (flashes pure white on impact)
        rim_col = blend(c, (255, 255, 255), fl * 0.85)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(*rim_col, 255), width=max(4, int(r * 0.055)))

        # Glossy 3D top-left specular crescent
        spec_r = r * 0.28
        scx, scy = cx - r * 0.33, cy - r * 0.33
        draw.ellipse([scx - spec_r, scy - spec_r * 0.65, scx + spec_r, scy + spec_r * 0.65],
                     fill=(255, 255, 255, 68))

        # Crown on #1 leader
        if i == st["order"][0]:
            tilt = clamp(vel[i, 0] / 900.0, -0.35, 0.35)
            draw_crown(draw, cx, cy - r - 18, tilt)

        # Crisp label inside orb (or sleek floating tag for tiny Oceania)
        sh = shares[i]
        pop_b = world_pop * (sh / 100.0)
        if r >= 72:
            name_sz = int(clamp(r * 0.24, 20, 44))
            pct_sz = int(clamp(r * 0.30, 24, 56))
            draw.text((cx, cy - r * 0.22), REGIONS[i]["name"], font=get_font(FONT_BOLD, name_sz), fill=TEXT_WHITE, anchor="mm")
            draw.text((cx, cy + r * 0.14), f"{sh:.1f}%", font=get_font(FONT_MONO, pct_sz), fill=blend(c, TEXT_WHITE, 0.65), anchor="mm")
            if r >= 115:
                draw.text((cx, cy + r * 0.48), f"{pop_b:.2f}B", font=get_font(FONT_MONO, int(r * 0.14)), fill=(220, 224, 245, 210), anchor="mm")
        else:
            # Tiny orb (Oceania): floating micro-pill right above it
            draw.text((cx, cy), f"{sh:.1f}%", font=get_font(FONT_MONO, 19), fill=TEXT_WHITE, anchor="mm")
            tag_y = max(at + 24, cy - r - 20)
            draw.rounded_rectangle([cx - 56, tag_y - 14, cx + 56, tag_y + 14], radius=10,
                                   fill=(14, 18, 36, 220), outline=(*c, 220), width=2)
            draw.text((cx, tag_y), "OCEANIA", font=get_font(FONT_BOLD, 18), fill=c, anchor="mm")

    # Collision sparks
    for s in st["sparks"]:
        x, y, _, _, life, max_life, rr, gg, bb = s
        a = int(255 * clamp(life / max_life))
        rad = max(2.0, 5.5 * (life / max_life))
        draw.ellipse([x + sx - rad, y + sy - rad, x + sx + rad, y + sy + rad],
                     fill=(int(rr), int(gg), int(bb), a))

    # Overtake / Milestone Arcade Banner inside top of arena
    if banner is not None:
        age = banner["age"]
        dur = banner["dur"]
        fade = clamp(age / 0.18) * clamp((dur - age) / 0.32)
        bc = banner["color"]
        by = at + 46
        bw = 820
        bx0 = (WIDTH - bw) // 2
        draw.rounded_rectangle([bx0, by - 32, bx0 + bw, by + 32], radius=18,
                               fill=(12, 14, 30, int(235 * fade)),
                               outline=(*bc, int(255 * fade)), width=3)
        draw.text((WIDTH // 2, by), banner["text"], font=get_font(FONT_BOLD, 30),
                  fill=(*bc, int(255 * fade)), anchor="mm")

    # 2050 Finale Scoreboard Overlay (15.5s - 18.0s)
    if t >= 15.4:
        fin_a = clamp((t - 15.4) / 0.55)
        card_l, card_r, card_t, card_b = 104, 976, 1118, 1406
        draw.rounded_rectangle([card_l, card_t, card_r, card_b], radius=24,
                               fill=(10, 12, 26, int(235 * fin_a)),
                               outline=(0, 245, 212, int(220 * fin_a)), width=3)
        draw.text((WIDTH // 2, card_t + 40), "100-YEAR SHIFT (1950 → 2050)",
                  font=get_font(FONT_MONO, 27), fill=(255, 255, 255, int(255 * fin_a)), anchor="mm")
        rows = [
            ("AFRICA",  "9.0% → 25.5%", "+183% SHARE", REGIONS[1]["color"]),
            ("EUROPE",  "21.7% → 7.3%", "-66% SHARE",  REGIONS[2]["color"]),
            ("ASIA",    "55.4% → 54.5%", "#1 ALL CENTURY", REGIONS[0]["color"]),
        ]
        for idx_r, (nm, rng_s, delta_s, rc) in enumerate(rows):
            ry = card_t + 106 + idx_r * 66
            draw.ellipse([card_l + 32, ry - 11, card_l + 54, ry + 11], fill=(*rc, int(255 * fin_a)))
            draw.text((card_l + 74, ry), nm, font=get_font(FONT_BOLD, 32), fill=(*TEXT_WHITE, int(255 * fin_a)), anchor="lm")
            draw.text((card_l + 315, ry), rng_s, font=get_font(FONT_MONO, 30), fill=(215, 222, 245, int(255 * fin_a)), anchor="lm")
            draw.text((card_r - 34, ry), delta_s, font=get_font(FONT_BOLD, 28), fill=(*rc, int(255 * fin_a)), anchor="rm")

    # --- 3. ANIMATED LIVE LEADERBOARD (y = 1468..1836) ---
    lb_top = 1472
    row_h = 68
    lb_l, lb_r = 64, 1016
    f_rk = get_font(FONT_MONO, 28)
    f_nm = get_font(FONT_BOLD, 28)
    f_val = get_font(FONT_MONO, 28)

    for i in range(5):
        slot = float(st["rank_pos"][i])
        ry = int(lb_top + slot * row_h)
        c = REGIONS[i]["color"]
        sh = shares[i]
        pop_b = world_pop * (sh / 100.0)
        rank_num = st["order"].index(i) + 1

        # Row card
        draw.rounded_rectangle([lb_l, ry, lb_r, ry + 56], radius=14,
                               fill=(18, 21, 42, 230),
                               outline=(*c, 130 if rank_num <= 2 else 75), width=2)

        # Rank badge
        draw.text((lb_l + 34, ry + 28), f"#{rank_num}", font=f_rk, fill=c, anchor="mm")
        draw.text((lb_l + 76, ry + 28), REGIONS[i]["name"], font=f_nm, fill=TEXT_WHITE, anchor="lm")

        # Mini live bar
        b0 = lb_l + 275
        b_max = 415
        bw = max(6, int((sh / 62.0) * b_max))
        draw.rounded_rectangle([b0, ry + 18, b0 + b_max, ry + 38], radius=8, fill=(28, 32, 58))
        draw.rounded_rectangle([b0, ry + 18, b0 + bw, ry + 38], radius=8, fill=(*c, 230))

        # Share % + Population
        draw.text((lb_r - 145, ry + 28), f"{sh:4.1f}%", font=f_val, fill=TEXT_WHITE, anchor="rm")
        draw.text((lb_r - 24, ry + 28), f"{pop_b:.2f}B", font=get_font(FONT_MONO, 24), fill=TEXT_MUTED, anchor="rm")

    # Source footer
    draw.text((WIDTH // 2, 1872), "SOURCE: UN WORLD POPULATION PROSPECTS · OUR WORLD IN DATA",
              font=get_font(FONT_MONO, 20), fill=(126, 132, 168), anchor="mm")

    return img


# ---------------------------------------------------------------------------
# Physics-Synced Audio Engine (124 BPM Funky Groove + Musical Bounce Plucks)
# ---------------------------------------------------------------------------
def build_audio(audio_hits: list[tuple[float, int, float, float]], overtake_sfx: list[tuple[float, str]]) -> np.ndarray:
    n = int(DURATION * SAMPLE_RATE)
    t = np.arange(n, dtype=np.float64) / SAMPLE_RATE
    left = np.zeros(n, dtype=np.float64)
    right = np.zeros(n, dtype=np.float64)

    bpm = 124.0
    beat_sec = 60.0 / bpm
    step_sec = beat_sec / 4.0  # 16th notes

    # Funky C-minor slap-synth bassline (16-step pattern)
    # Notes: C2=65.41, Eb2=77.78, F2=87.31, G2=98.00, Bb2=116.54, C3=130.81
    bass_pat = [
        65.41, 0, 65.41, 130.81,  0, 98.00, 116.54, 0,
        77.78, 0, 77.78, 87.31,   0, 98.00, 0, 116.54,
    ]
    total_steps = int(DURATION / step_sec) + 1
    for s in range(total_steps):
        ts = s * step_sec
        if ts >= DURATION - 0.15:
            break
        i0 = int(ts * SAMPLE_RATE)
        # Kick on beats (0, 4, 8, 12)
        if s % 4 == 0:
            kl = min(int(0.14 * SAMPLE_RATE), n - i0)
            if kl > 0:
                kt = np.arange(kl) / SAMPLE_RATE
                freq = 125.0 * np.exp(-kt * 28.0) + 46.0
                ph = 2.0 * math.pi * np.cumsum(freq) / SAMPLE_RATE
                kick = np.sin(ph) * np.exp(-kt * 18.0) * 0.24
                left[i0:i0 + kl] += kick
                right[i0:i0 + kl] += kick
        # Crisp offbeat hi-hat shimmer (2, 6, 10, 14)
        if s % 4 == 2:
            hl = min(int(0.045 * SAMPLE_RATE), n - i0)
            if hl > 0:
                ht = np.arange(hl) / SAMPLE_RATE
                rng_h = np.random.default_rng(s + 100)
                noise = rng_h.standard_normal(hl)
                # simple high-pass via diff
                hp = np.diff(noise, prepend=0.0)
                hat = hp * np.exp(-ht * 75.0) * 0.045
                left[i0:i0 + hl] += hat * 0.85
                right[i0:i0 + hl] += hat * 1.15

        # Funky bass pluck
        f0 = bass_pat[s % len(bass_pat)]
        if f0 > 0:
            bl = min(int(step_sec * 1.15 * SAMPLE_RATE), n - i0)
            if bl > 0:
                bt = np.arange(bl) / SAMPLE_RATE
                env = np.exp(-bt * 11.0) * (1.0 - np.exp(-bt * 160.0))
                sig = (np.sin(2 * math.pi * f0 * bt) * 0.65 +
                       np.sin(2 * math.pi * 2 * f0 * bt) * 0.25 +
                       np.sin(2 * math.pi * 3 * f0 * bt) * 0.10) * env * 0.19
                left[i0:i0 + bl] += sig
                right[i0:i0 + bl] += sig

    # Musical Pentatonic Collision Plucks (C minor pentatonic across octaves)
    # Mapped inversely to orb radius so big Asia = warm low pluck, tiny Oceania = crisp high ping!
    penta = [130.81, 155.56, 174.61, 196.00, 233.08,
             261.63, 311.13, 349.23, 392.00, 466.16,
             523.25, 622.25, 698.46, 783.99, 932.33, 1046.50]

    for hit_t, reg_idx, spd, rad in audio_hits:
        i0 = int(hit_t * SAMPLE_RATE)
        if i0 >= n - 100:
            continue
        # Radius 240 -> index ~2, radius 35 -> index ~14
        norm = clamp(1.0 - (rad - 35.0) / 205.0)
        note_idx = int(round(norm * (len(penta) - 1)))
        freq = penta[clamp_int(note_idx, 0, len(penta) - 1)]
        amp = clamp(spd / 750.0, 0.22, 0.95) * 0.22

        pl = min(int(0.24 * SAMPLE_RATE), n - i0)
        pt = np.arange(pl) / SAMPLE_RATE
        # FM marimba-glass pluck
        mod = np.sin(2 * math.pi * freq * 2.0 * pt) * np.exp(-pt * 32.0) * 1.4
        pluck = np.sin(2 * math.pi * freq * pt + mod) * np.exp(-pt * 15.0) * (1.0 - np.exp(-pt * 400.0))
        # Subtle stereo spread by region
        pan = [0.42, 0.62, 0.35, 0.68, 0.50][reg_idx]
        left[i0:i0 + pl] += pluck * amp * (1.0 - pan * 0.5)
        right[i0:i0 + pl] += pluck * amp * (0.5 + pan * 0.5)

    # Overtake Power-Up Fanfare Chimes
    for sfx_t, kind in overtake_sfx:
        notes = [523.25, 622.25, 783.99, 1046.50] if kind != "today" else [523.25, 783.99]
        for k, fq in enumerate(notes):
            i0 = int((sfx_t + k * 0.055) * SAMPLE_RATE)
            if i0 >= n - 100:
                continue
            cl = min(int(0.55 * SAMPLE_RATE), n - i0)
            ct = np.arange(cl) / SAMPLE_RATE
            env = np.exp(-ct * 6.5) * (1.0 - np.exp(-ct * 220.0))
            chime = (np.sin(2 * math.pi * fq * ct) * 0.7 + np.sin(2 * math.pi * fq * 2 * ct) * 0.25) * env * 0.22
            left[i0:i0 + cl] += chime
            right[i0:i0 + cl] += chime

    # Master fade in/out + soft limiter
    fade_in = np.minimum(1.0, t / 0.15)
    fade_out = np.minimum(1.0, np.maximum(0.0, (DURATION - t) / 0.45))
    env_m = fade_in * fade_out
    stereo = np.vstack([np.tanh(left * env_m * 1.15) * 0.88,
                        np.tanh(right * env_m * 1.15) * 0.88]).astype(np.float32)
    return stereo


def clamp_int(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, v))


# ---------------------------------------------------------------------------
# Main Export
# ---------------------------------------------------------------------------
def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("[exp2] Simulating 180 Hz 2D physics arena (1950 -> 2050)...")
    frames_state, audio_hits, overtake_sfx = run_simulation()
    print(f"[exp2] Simulation complete: {len(audio_hits)} musical collisions, {len(overtake_sfx)} story beats")

    print("[exp2] Synthesizing 48 kHz physics-synced audio...")
    audio = build_audio(audio_hits, overtake_sfx)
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

    # Save 3 keyframes for visual QA
    qa_frames = {
        18: OUT_DIR / "exp_clash_1_1950.png",
        245: OUT_DIR / "exp_clash_2_overtake.png",
        505: OUT_DIR / "exp_clash_3_2050.png",
    }

    rng_shake = np.random.default_rng(123)
    print(f"[exp2] Rendering {TOTAL_FRAMES} frames -> {OUT_VIDEO.name} ...")
    for f, st in enumerate(frames_state):
        img = render_frame(base_bg, st, rng_shake)
        if f in qa_frames:
            img.save(qa_frames[f])
        vf = av.VideoFrame.from_image(img)
        for pkt in vstream.encode(vf):
            container.mux(pkt)
        if (f + 1) % 90 == 0:
            print(f"  rendered {f + 1}/{TOTAL_FRAMES} frames (year {int(st['year'])})")

    for pkt in vstream.encode():
        container.mux(pkt)

    # Encode audio in exact 1024-sample fltp stereo chunks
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
    print(f"[exp2] DONE -> {OUT_VIDEO} ({mb:.2f} MB)")


if __name__ == "__main__":
    main()
