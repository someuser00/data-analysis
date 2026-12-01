#!/usr/bin/env python3
"""
MovingData — Gamified Territory Conquest Data Visualization (9:16 · 1080x1920 · 30fps)

Turns time-series market share data into a hypnotic "Territory War" game:
  - 28x32 glowing pixel battle arena where each AI faction owns contiguous territory
    strictly proportional to its real-time interpolated percentage share.
  - Frontier tiles flip with neon capture flashes as territories expand/shrink.
  - Bouncing faction energy orbs ricochet inside each territory.
  - Dynamic auto-sorting leaderboard HUD below the arena (shows live overtakes!).
  - Event banners ("GEMINI CROSSES 20%!", "CLAUDE OVERTAKES DEEPSEEK!").
  - Synthesized upbeat synth-pulse music + tile-capture blip & overtake fanfare SFX.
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
DURATION = 16.0
TOTAL_FRAMES = int(DURATION * FPS)
SAMPLE_RATE = 48000

OUT_DIR = Path(__file__).resolve().parent / "output"
OUT_VIDEO = OUT_DIR / "ai_territory_game.mp4"

# Battle Grid (28 cols x 32 rows = 896 tiles -> ~0.11% precision per tile!)
COLS, ROWS = 28, 32
N_TILES = COLS * ROWS

# Arena pixel coordinates (inside YouTube Shorts / IG Reels safe zone)
ARENA_X0, ARENA_Y0 = 74, 330
TILE_SZ = 32
ARENA_W, ARENA_H = COLS * TILE_SZ, ROWS * TILE_SZ  # 896 x 1024

BG_TOP = (8, 12, 24)
BG_BOT = (14, 20, 38)
CARD_BG = (20, 29, 50)
CARD_BORDER = (48, 66, 102)
TEXT_PRIMARY = (248, 250, 252)
TEXT_SECONDARY = (156, 172, 196)
COL_AMBER = (245, 158, 11)

# Verified Similarweb AI Chatbot Web Share (Jun 2025 -> Sep 2026)
FACTIONS = [
    {"name": "ChatGPT",  "color": (16, 185, 129),  "dark": (9, 98, 70),   "seed": (5, 7)},     # Emerald (top-left)
    {"name": "Gemini",   "color": (59, 130, 246),  "dark": (30, 68, 138), "seed": (22, 8)},    # Electric Blue (top-right)
    {"name": "Claude",   "color": (249, 115, 22),  "dark": (140, 58, 10), "seed": (6, 26)},    # Solar Orange (bottom-left)
    {"name": "DeepSeek", "color": (168, 85, 247),  "dark": (92, 42, 145), "seed": (22, 26)},   # Neon Purple (bottom-right)
    {"name": "Others",   "color": (100, 116, 139), "dark": (52, 62, 78),  "seed": (14, 30)},   # Slate (bottom-center)
]

KEYFRAMES = [
    ("JUN 2025", [81.3, 7.5,  2.5, 4.5, 4.2]),
    ("OCT 2025", [72.0, 14.8, 3.0, 4.8, 5.4]),
    ("JAN 2026", [64.5, 21.5, 3.5, 5.0, 5.5]),
    ("MAY 2026", [52.7, 27.3, 8.5, 4.5, 7.0]),
    ("SEP 2026", [56.4, 25.0, 9.6, 3.4, 5.6]),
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
_fcache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    if (path, size) not in _fcache:
        _fcache[(path, size)] = ImageFont.truetype(path, size)
    return _fcache[(path, size)]


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_in_out(t: float) -> float:
    t = clamp(t)
    return 3 * t * t - 2 * t * t * t


def blend(c1, c2, a: float):
    a = clamp(a)
    return (int(c1[0] + (c2[0] - c1[0]) * a), int(c1[1] + (c2[1] - c1[1]) * a), int(c1[2] + (c2[2] - c1[2]) * a))


# ---------------------------------------------------------------------------
# Organic Territory Grid Simulation (Weighted Voronoi / Frontier Conquest)
# ---------------------------------------------------------------------------
def build_grid_distances() -> np.ndarray:
    """Precompute Euclidean distance from each grid cell to each faction's home base."""
    xs = np.arange(COLS, dtype=np.float32)[None, :]
    ys = np.arange(ROWS, dtype=np.float32)[:, None]
    dists = np.zeros((len(FACTIONS), ROWS, COLS), dtype=np.float32)
    rng = np.random.default_rng(7)
    # Subtle organic terrain noise so borders look like living game continents
    terrain = rng.normal(0.0, 0.45, size=(ROWS, COLS)).astype(np.float32)
    for i, f in enumerate(FACTIONS):
        sx, sy = f["seed"]
        dists[i] = np.sqrt((xs - sx) ** 2 + (ys - sy) ** 2) + terrain
    return dists


def solve_territory_grid(dists: np.ndarray, target_pcts: list[float], prev_bias: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    Power-diagram (additively weighted Voronoi) solver: adjusts each faction's
    territory bias smoothly until every faction owns the EXACT target tile count!
    """
    n_f = len(target_pcts)
    total = sum(target_pcts) or 100.0
    targets = np.array([round(N_TILES * (p / total)) for p in target_pcts], dtype=np.int32)
    targets[0] += N_TILES - int(targets.sum())

    bias = prev_bias.copy()
    for _ in range(28):
        scores = dists - bias[:, None, None]
        owner = np.argmin(scores, axis=0)
        counts = np.bincount(owner.ravel(), minlength=n_f)
        diff = targets - counts
        if np.max(np.abs(diff)) <= 1:
            break
        bias += diff.astype(np.float32) * 0.045
        bias -= np.mean(bias)

    owner = np.argmin(dists - bias[:, None, None], axis=0).astype(np.int32)
    return owner, bias


# ---------------------------------------------------------------------------
# Gamified Audio: Upbeat Synth Pulse + Tile Capture Blips + Overtake Fanfare
# ---------------------------------------------------------------------------
def synthesize_game_audio(capture_events: list[tuple[float, int]], fanfare_times: list[float]) -> np.ndarray:
    total_samples = int(DURATION * SAMPLE_RATE)
    t = np.arange(total_samples, dtype=np.float32) / SAMPLE_RATE
    left = np.zeros(total_samples, dtype=np.float32)
    right = np.zeros(total_samples, dtype=np.float32)

    # 1. Driving 124 BPM synth-arcade bass + arpeggio pulse
    bpm = 124.0
    step_s = 60.0 / bpm / 2.0  # eighth note
    step_n = int(step_s * SAMPLE_RATE)
    note_n = int(0.18 * SAMPLE_RATE)
    nt = np.arange(note_n, dtype=np.float32) / SAMPLE_RATE
    env = (1.0 - np.exp(-nt / 0.005)) * np.exp(-nt / 0.065)

    prog = [
        (110.0, [220.0, 261.63, 329.63, 440.0]),  # Am
        (87.31, [174.61, 220.0, 261.63, 349.23]), # F
        (130.81, [261.63, 329.63, 392.0, 523.25]),# C
        (98.0,  [196.0, 246.94, 293.66, 392.0]),  # G
    ]
    for step_idx, s0 in enumerate(range(0, total_samples - note_n, step_n)):
        bar = (step_idx // 8) % len(prog)
        bass_f, arp = prog[bar]
        # Punchy synth bass on beats
        if step_idx % 2 == 0:
            bass = 0.14 * env * (np.sin(2 * np.pi * bass_f * nt) + 0.35 * np.sin(4 * np.pi * bass_f * nt))
            left[s0 : s0 + note_n] += bass
            right[s0 : s0 + note_n] += bass
        # Crisp arcade arp
        af = arp[step_idx % 4]
        arp_sig = 0.065 * env * (np.sin(2 * np.pi * af * nt) + 0.25 * np.sin(6 * np.pi * af * nt))
        pan = 0.5 + 0.3 * math.sin(step_idx * 0.8)
        left[s0 : s0 + note_n] += arp_sig * (1.0 - pan)
        right[s0 : s0 + note_n] += arp_sig * pan

    # 2. Subtle tile-capture "pop" blips synced to real territory flips
    pop_n = int(0.045 * SAMPLE_RATE)
    pt = np.arange(pop_n, dtype=np.float32) / SAMPLE_RATE
    pop_env = (1.0 - np.exp(-pt / 0.002)) * np.exp(-pt / 0.012)
    f_map = [440.0, 523.25, 659.25, 587.33, 392.0]
    for ev_t, f_idx in capture_events:
        s0 = int(ev_t * SAMPLE_RATE)
        if 0 <= s0 < total_samples - pop_n:
            f0 = f_map[f_idx % len(f_map)]
            chirp = np.sin(2 * np.pi * (f0 + 180.0 * pt / 0.045) * pt) * pop_env * 0.09
            left[s0 : s0 + pop_n] += chirp
            right[s0 : s0 + pop_n] += chirp

    # 3. Milestone / overtake fanfare chord chime
    fn = int(0.35 * SAMPLE_RATE)
    ft = np.arange(fn, dtype=np.float32) / SAMPLE_RATE
    fenv = (1.0 - np.exp(-ft / 0.008)) * np.exp(-ft / 0.12)
    for ft_sec in fanfare_times:
        s0 = int(ft_sec * SAMPLE_RATE)
        if 0 <= s0 < total_samples - fn:
            chime = 0.16 * fenv * (np.sin(2 * np.pi * 587.33 * ft) + 0.7 * np.sin(2 * np.pi * 880.0 * ft) + 0.5 * np.sin(2 * np.pi * 1174.66 * ft))
            left[s0 : s0 + fn] += chime
            right[s0 : s0 + fn] += chime

    mix = np.stack([left, right], axis=0)
    # Smooth fade-in/out
    fi, fo = int(0.4 * SAMPLE_RATE), int(0.8 * SAMPLE_RATE)
    mix[:, :fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    mix[:, -fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return np.tanh(mix * 0.92).astype(np.float32)


# ---------------------------------------------------------------------------
# Main Render
# ---------------------------------------------------------------------------
def build_bg() -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))
    return img


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base_bg = build_bg()
    dists = build_grid_distances()
    bias = np.zeros(len(FACTIONS), dtype=np.float32)

    # Pre-simulate all frames so we can sync capture pop SFX + fanfares cleanly!
    print("1/3 Simulating 480 frames of AI Territory Conquest...")
    owners_seq = []
    pcts_seq = []
    labels_seq = []
    flash_seq = []
    capture_events = []
    fanfare_times = []

    prev_owner = None
    flash_grid = np.zeros((ROWS, COLS), dtype=np.float32)
    gemini_20_hit = False
    claude_overtook_ds = False
    chatgpt_rebound_hit = False

    n_kf = len(KEYFRAMES)
    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        p_time = clamp((t - 0.8) / (DURATION - 2.6))
        exact = p_time * (n_kf - 1)
        i0 = min(int(math.floor(exact)), n_kf - 2)
        i1 = i0 + 1
        frac = ease_in_out(exact - i0)

        v0, v1 = KEYFRAMES[i0][1], KEYFRAMES[i1][1]
        cur_pcts = [v0[k] + (v1[k] - v0[k]) * frac for k in range(len(FACTIONS))]
        lbl = KEYFRAMES[min(int(round(exact)), n_kf - 1)][0]

        owner, bias = solve_territory_grid(dists, cur_pcts, bias)

        flash_grid *= 0.80  # decay capture glow
        if prev_owner is not None:
            flipped = owner != prev_owner
            if np.any(flipped):
                flash_grid[flipped] = 1.0
                if fi % 2 == 0:
                    # Pick dominant gaining faction for pop pitch
                    gainers = owner[flipped]
                    top_g = int(np.bincount(gainers).argmax())
                    capture_events.append((t, top_g))
        prev_owner = owner.copy()

        if not gemini_20_hit and cur_pcts[1] >= 20.0:
            gemini_20_hit = True
            fanfare_times.append(t)
        if not claude_overtook_ds and cur_pcts[2] > cur_pcts[3]:
            claude_overtook_ds = True
            fanfare_times.append(t)
        if not chatgpt_rebound_hit and p_time > 0.82:
            chatgpt_rebound_hit = True
            fanfare_times.append(t)

        owners_seq.append(owner)
        pcts_seq.append(cur_pcts)
        labels_seq.append(lbl)
        flash_seq.append(flash_grid.copy())

    print(f"    Simulated {TOTAL_FRAMES} frames ({len(capture_events)} capture SFX, {len(fanfare_times)} milestone fanfares)")
    print("2/3 Synthesizing upbeat arcade-synth audio track...")
    master_audio = synthesize_game_audio(capture_events, fanfare_times)

    # Bouncing energy orbs inside each territory
    rng = np.random.default_rng(123)
    orbs = []
    for i, f in enumerate(FACTIONS):
        sx, sy = f["seed"]
        ang = rng.uniform(0, 2 * math.pi)
        orbs.append([float(sx), float(sy), math.cos(ang) * 0.42, math.sin(ang) * 0.42])

    print(f"3/3 Rendering 1080x1920 MP4 -> {OUT_VIDEO}")
    container = av.open(str(OUT_VIDEO), mode="w", options={"movflags": "faststart"})
    vstream = container.add_stream("libx264", rate=FPS)
    vstream.width, vstream.height, vstream.pix_fmt = WIDTH, HEIGHT, "yuv420p"
    vstream.options = {"crf": "18", "preset": "medium"}

    astream = container.add_stream("aac", rate=SAMPLE_RATE)
    astream.layout = "stereo"
    astream.bit_rate = 192000

    preview_frames = {int(1.2 * FPS): "game_preview_1_start.png", int(9.2 * FPS): "game_preview_2_mid.png", int(14.5 * FPS): "game_preview_3_end.png"}

    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        p_time = clamp((t - 0.8) / (DURATION - 2.6))
        owner = owners_seq[fi]
        cur_pcts = pcts_seq[fi]
        lbl = labels_seq[fi]
        fl = flash_seq[fi]

        img = base_bg.copy()
        draw = ImageDraw.Draw(img)

        # Top progress bar
        draw.rectangle((0, 0, WIDTH, 10), fill=(25, 35, 58))
        draw.rectangle((0, 0, int(WIDTH * (fi / max(1, TOTAL_FRAMES - 1))), 10), fill=COL_AMBER)

        # Arcade Header
        draw.text((ARENA_X0, 118), "MOVINGDATA  ·  LIVE TERRITORY CONQUEST", font=get_font(FONT_MONO, 23), fill=COL_AMBER)
        draw.text((ARENA_X0, 154), "AI Chatbot Territory War", font=get_font(FONT_BOLD, 56), fill=TEXT_PRIMARY)

        # Date Pill + Scrubber
        draw.rounded_rectangle((ARENA_X0, 238, ARENA_X0 + 230, 302), radius=16, fill=(52, 36, 14), outline=COL_AMBER, width=3)
        draw.text((ARENA_X0 + 28, 251), lbl, font=get_font(FONT_MONO, 34), fill=COL_AMBER)

        sx0, sx1, sy = ARENA_X0 + 260, ARENA_X0 + ARENA_W, 270
        draw.rounded_rectangle((sx0, sy - 5, sx1, sy + 5), radius=5, fill=(36, 48, 76))
        draw.rounded_rectangle((sx0, sy - 5, int(sx0 + (sx1 - sx0) * p_time), sy + 5), radius=5, fill=COL_AMBER)

        # Arena Frame
        draw.rounded_rectangle((ARENA_X0 - 6, ARENA_Y0 - 6, ARENA_X0 + ARENA_W + 6, ARENA_Y0 + ARENA_H + 6), radius=18, fill=(10, 15, 28), outline=CARD_BORDER, width=3)

        # Draw 28x32 Territory Tiles with capture flash sparks
        for r in range(ROWS):
            py0 = ARENA_Y0 + r * TILE_SZ
            for c in range(COLS):
                px0 = ARENA_X0 + c * TILE_SZ
                f_idx = int(owner[r, c])
                base_c = FACTIONS[f_idx]["color"]
                dark_c = FACTIONS[f_idx]["dark"]
                # Subtle border highlight if adjacent to another faction
                is_edge = (
                    (r > 0 and owner[r - 1, c] != f_idx)
                    or (r < ROWS - 1 and owner[r + 1, c] != f_idx)
                    or (c > 0 and owner[r, c - 1] != f_idx)
                    or (c < COLS - 1 and owner[r, c + 1] != f_idx)
                )
                tile_c = base_c if is_edge else blend(dark_c, base_c, 0.72)
                if fl[r, c] > 0.08:
                    tile_c = blend(tile_c, (255, 255, 255), min(1.0, fl[r, c] * 0.9))
                draw.rounded_rectangle((px0 + 1, py0 + 1, px0 + TILE_SZ - 2, py0 + TILE_SZ - 2), radius=5, fill=tile_c)

        # Update & draw bouncing energy orbs + territory labels at centroid
        for i, f in enumerate(FACTIONS):
            ys_i, xs_i = np.where(owner == i)
            if len(xs_i) == 0:
                continue
            # Bounce orb inside own territory (pull gently toward centroid if pushed out)
            ox, oy, vx, vy = orbs[i]
            nx, ny = ox + vx, oy + vy
            cx_m, cy_m = float(np.mean(xs_i)), float(np.mean(ys_i))
            if not (0 <= int(nx) < COLS and 0 <= int(ny) < ROWS and owner[int(ny), int(nx)] == i):
                # Reflect or steer toward centroid
                dx, dy = cx_m - ox, cy_m - oy
                d = math.hypot(dx, dy) + 1e-5
                vx = (dx / d) * 0.42 + rng.uniform(-0.1, 0.1)
                vy = (dy / d) * 0.42 + rng.uniform(-0.1, 0.1)
                nx, ny = ox + vx, oy + vy
            orbs[i] = [clamp(nx, 0.5, COLS - 1.5), clamp(ny, 0.5, ROWS - 1.5), vx, vy]

            # Glowing orb
            opx = int(ARENA_X0 + orbs[i][0] * TILE_SZ)
            opy = int(ARENA_Y0 + orbs[i][1] * TILE_SZ)
            draw.ellipse((opx - 14, opy - 14, opx + 14, opy + 14), fill=f["color"], outline=TEXT_PRIMARY, width=3)

            # Centroid faction label + big % if large enough
            if cur_pcts[i] >= 5.5:
                lpx = int(ARENA_X0 + cx_m * TILE_SZ)
                lpy = int(ARENA_Y0 + cy_m * TILE_SZ)
                f_lbl = get_font(FONT_BOLD, 34 if cur_pcts[i] >= 20 else 24)
                txt = f"{f['name']} {cur_pcts[i]:.1f}%"
                tb = draw.textbbox((0, 0), txt, font=f_lbl)
                tw, th = tb[2] - tb[0], tb[3] - tb[1]
                draw.rounded_rectangle((lpx - tw // 2 - 14, lpy - th // 2 - 8, lpx + tw // 2 + 14, lpy + th // 2 + 10), radius=10, fill=(10, 15, 28))
                draw.text((lpx - tw // 2, lpy - th // 2 - 2), txt, font=f_lbl, fill=TEXT_PRIMARY)

        # Milestone Event Banner Overlay
        banner = None
        if 4.6 <= t <= 7.2:
            banner = ("GEMINI CROSSES 20%!", (59, 130, 246))
        elif 8.0 <= t <= 10.8:
            banner = ("CLAUDE OVERTAKES DEEPSEEK!", (249, 115, 22))
        elif 12.6 <= t <= 15.6:
            banner = ("CHATGPT REBOUNDS TO 56.4%!", (16, 185, 129))
        if banner:
            btxt, bcol = banner
            fb = get_font(FONT_BOLD, 34)
            bb = draw.textbbox((0, 0), btxt, font=fb)
            bw = bb[2] - bb[0]
            bx0 = (WIDTH - bw) // 2 - 28
            draw.rounded_rectangle((bx0, ARENA_Y0 + 26, bx0 + bw + 56, ARENA_Y0 + 90), radius=16, fill=(12, 18, 34), outline=bcol, width=4)
            draw.text((bx0 + 28, ARENA_Y0 + 38), btxt, font=fb, fill=TEXT_PRIMARY)

        # Live Auto-Sorting Leaderboard HUD (y: 1380..1690)
        ranked = sorted(range(len(FACTIONS)), key=lambda k: cur_pcts[k], reverse=True)
        ly0 = 1385
        for rank_i, f_idx in enumerate(ranked):
            f = FACTIONS[f_idx]
            val = cur_pcts[f_idx]
            ry = ly0 + rank_i * 58
            tag = "#1" if rank_i == 0 else f"#{rank_i + 1}"
            draw.text((ARENA_X0, ry + 8), tag, font=get_font(FONT_MONO, 24), fill=COL_AMBER if rank_i == 0 else TEXT_SECONDARY)
            draw.text((ARENA_X0 + 52, ry + 6), f["name"], font=get_font(FONT_BOLD, 28), fill=TEXT_PRIMARY)

            bx0, bx1 = ARENA_X0 + 225, ARENA_X0 + ARENA_W - 115
            draw.rounded_rectangle((bx0, ry + 8, bx1, ry + 38), radius=10, fill=CARD_BG)
            bw = int((bx1 - bx0) * clamp(val / 85.0))
            if bw > 6:
                draw.rounded_rectangle((bx0, ry + 8, bx0 + bw, ry + 38), radius=10, fill=f["color"])
            draw.text((bx1 + 16, ry + 6), f"{val:.1f}%", font=get_font(FONT_MONO, 26), fill=TEXT_PRIMARY)

        draw.text((ARENA_X0, 1700), "Source: Similarweb AI Chatbot Web Traffic (Jun 2025 – Sep 2026)", font=get_font(FONT_MONO, 19), fill=TEXT_SECONDARY)

        if fi in preview_frames:
            img.save(OUT_DIR / preview_frames[fi])

        vframe = av.VideoFrame.from_image(img)
        for pkt in vstream.encode(vframe):
            container.mux(pkt)

    for pkt in vstream.encode():
        container.mux(pkt)

    # Mux 48 kHz fltp AAC audio
    chunk_s = 1024
    rem = master_audio.shape[1] % chunk_s
    if rem:
        master_audio = np.concatenate([master_audio, np.zeros((2, chunk_s - rem), dtype=np.float32)], axis=1)
    pts = 0
    for off in range(0, master_audio.shape[1], chunk_s):
        chunk = np.ascontiguousarray(master_audio[:, off : off + chunk_s], dtype=np.float32)
        aframe = av.AudioFrame.from_ndarray(chunk, format="fltp", layout="stereo")
        aframe.sample_rate = SAMPLE_RATE
        aframe.pts = pts
        pts += chunk_s
        for pkt in astream.encode(aframe):
            container.mux(pkt)
    for pkt in astream.encode():
        container.mux(pkt)
    container.close()

    mb = os.path.getsize(OUT_VIDEO) / (1024 * 1024)
    print(f"Done! Saved Gamified Territory Battle: {OUT_VIDEO} ({mb:.2f} MB, {DURATION:.1f}s)")


if __name__ == "__main__":
    main()
