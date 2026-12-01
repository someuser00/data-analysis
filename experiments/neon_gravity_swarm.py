#!/usr/bin/env python3
"""
EXPERIMENTAL — Funky Neon Synthwave Gravity-Swarm Data Visualization (1080x1920 @ 30fps)
Lives strictly in `experiments/` (not wired into daily auto-publishing).

Data: Share of World Population by Region, 1950 -> 2050 (UN WPP / Our World in Data)
Visuals:
  - Synthwave perspective neon horizon grid + deep cosmic ultraviolet backdrop
  - 5 glowing gravity wells (Asia, Africa, Americas, Europe, Oceania) whose neon radii
    pulse and scale dynamically with each region's share of humanity
  - 500 living neon particles with glowing motion trails physically flying between
    continents as population shares shift from 1950 to 2050
  - Expanding shockwave rings + neon arcade callouts on historic overtakes
    (1996: Africa overtakes Europe · 2002: Africa overtakes Americas)
  - Funky 118 BPM synthwave bassline + shimmering chord stabs + overtake chimes (48 kHz AAC)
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
N_PARTICLES = 500

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output"
OUT_VIDEO = OUT_DIR / "exp_neon_gravity_swarm.mp4"

# Funky Synthwave Neon Palette
BG_TOP = (9, 5, 22)
BG_BOT = (22, 9, 44)
GRID_NEON = (92, 32, 148)
TEXT_WHITE = (250, 248, 255)
TEXT_SOFT = (182, 168, 214)

REGIONS = [
    {"name": "ASIA",     "color": (255, 46, 151),  "pos": (540, 640)},   # Hot Magenta
    {"name": "AFRICA",   "color": (0, 245, 212),   "pos": (760, 1080)},  # Electric Cyan
    {"name": "EUROPE",   "color": (254, 228, 64),  "pos": (290, 1015)},  # Neon Gold
    {"name": "AMERICAS", "color": (155, 93, 229),  "pos": (315, 1340)},  # Laser Violet
    {"name": "OCEANIA",  "color": (128, 237, 153), "pos": (795, 1385)},  # Acid Lime
]

# Verified UN WPP / Our World in Data regional shares (%) + World Population (Billions)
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


def build_synthwave_bg() -> Image.Image:
    """Deep cosmic gradient + glowing retro-futuristic perspective horizon grid."""
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        draw.line([(0, y), (WIDTH, y)], fill=blend(BG_TOP, BG_BOT, y / HEIGHT))

    # Perspective synthwave grid along bottom third
    horizon_y = 1480
    vp_x = WIDTH // 2
    draw.line([(0, horizon_y), (WIDTH, horizon_y)], fill=(180, 50, 220), width=2)
    for i in range(-10, 11):
        bx = vp_x + i * 165
        draw.line([(vp_x + i * 24, horizon_y), (bx, HEIGHT)], fill=blend(BG_BOT, GRID_NEON, 0.55), width=2)
    for k in range(1, 10):
        frac = (k / 10.0) ** 1.7
        gy = int(horizon_y + frac * (HEIGHT - horizon_y))
        draw.line([(0, gy), (WIDTH, gy)], fill=blend(BG_BOT, GRID_NEON, 0.35 + 0.45 * frac), width=2)

    # Subtle twinkling starfield in upper sky
    rng = np.random.default_rng(99)
    for _ in range(90):
        sx = int(rng.integers(20, WIDTH - 20))
        sy = int(rng.integers(40, horizon_y - 40))
        sr = int(rng.integers(1, 3))
        sc = blend(BG_TOP, (210, 195, 255), float(rng.uniform(0.25, 0.7)))
        draw.ellipse((sx - sr, sy - sr, sx + sr, sy + sr), fill=sc)
    return img


# ---------------------------------------------------------------------------
# Funky Synthwave Audio Engine (118 BPM Bass + Chord Stabs + Overtake Chimes)
# ---------------------------------------------------------------------------
def synthesize_funky_synthwave(overtake_times: list[float]) -> np.ndarray:
    total_samples = int(DURATION * SAMPLE_RATE)
    left = np.zeros(total_samples, dtype=np.float32)
    right = np.zeros(total_samples, dtype=np.float32)

    bpm = 118.0
    step_s = 60.0 / bpm / 4.0  # 16th-note funky groove
    step_n = int(step_s * SAMPLE_RATE)
    note_n = int(0.16 * SAMPLE_RATE)
    nt = np.arange(note_n, dtype=np.float32) / SAMPLE_RATE

    # Funky slap-synth bassline in D minor / Dorian
    bass_pattern = [
        73.42, 0.0, 73.42, 87.31,  0.0, 73.42, 110.0, 98.0,
        65.41, 0.0, 65.41, 82.41,  0.0, 65.41,  98.0, 87.31,
    ]
    chords = [
        [293.66, 349.23, 440.00, 523.25],  # Dm7
        [261.63, 329.63, 392.00, 493.88],  # Cmaj7
        [233.08, 293.66, 349.23, 440.00],  # Bbmaj7
        [220.00, 261.63, 329.63, 392.00],  # Am7
    ]

    bass_env = (1.0 - np.exp(-nt / 0.004)) * np.exp(-nt / 0.060)
    kick_n = int(0.14 * SAMPLE_RATE)
    kt = np.arange(kick_n, dtype=np.float32) / SAMPLE_RATE
    kick_sig = 0.24 * np.sin(2.0 * np.pi * (48.0 + 115.0 * np.exp(-kt / 0.022)) * kt) * np.exp(-kt / 0.055)

    for step_idx, s0 in enumerate(range(0, total_samples - max(note_n, kick_n), step_n)):
        # Four-on-the-floor kick on beats (every 4 sixteenth notes)
        if step_idx % 4 == 0:
            left[s0 : s0 + kick_n] += kick_sig
            right[s0 : s0 + kick_n] += kick_sig

        # Funky syncopated synth bass
        bf = bass_pattern[step_idx % len(bass_pattern)]
        if bf > 0:
            # Saw-like warm harmonic stack
            sig = (
                np.sin(2.0 * np.pi * bf * nt)
                + 0.45 * np.sin(4.0 * np.pi * bf * nt)
                + 0.20 * np.sin(6.0 * np.pi * bf * nt)
            ) * bass_env * 0.14
            left[s0 : s0 + note_n] += sig
            right[s0 : s0 + note_n] += sig

        # Shimmering stereo chord stabs on off-beats
        if step_idx % 8 in (2, 6):
            ch = chords[(step_idx // 16) % len(chords)]
            stab_env = (1.0 - np.exp(-nt / 0.006)) * np.exp(-nt / 0.095)
            stab = sum(np.sin(2.0 * np.pi * f * nt) for f in ch) * stab_env * 0.035
            pan = 0.28 if step_idx % 8 == 2 else 0.72
            left[s0 : s0 + note_n] += stab * (1.0 - pan)
            right[s0 : s0 + note_n] += stab * pan

    # Neon overtake laser-chime
    cn = int(0.45 * SAMPLE_RATE)
    ct = np.arange(cn, dtype=np.float32) / SAMPLE_RATE
    cenv = (1.0 - np.exp(-ct / 0.008)) * np.exp(-ct / 0.16)
    for ot in overtake_times:
        s0 = int(ot * SAMPLE_RATE)
        if 0 <= s0 < total_samples - cn:
            sweep = np.sin(2.0 * np.pi * (440.0 + 440.0 * (ct / 0.45)) * ct) * 0.10
            chime = (np.sin(2.0 * np.pi * 587.33 * ct) + 0.65 * np.sin(2.0 * np.pi * 880.0 * ct)) * 0.12
            fx = (sweep + chime) * cenv
            left[s0 : s0 + cn] += fx
            right[s0 : s0 + cn] += fx

    mix = np.stack([left, right], axis=0)
    fi, fo = int(0.35 * SAMPLE_RATE), int(0.85 * SAMPLE_RATE)
    mix[:, :fi] *= np.linspace(0.0, 1.0, fi, dtype=np.float32)
    mix[:, -fo:] *= np.linspace(1.0, 0.0, fo, dtype=np.float32)
    return np.tanh(mix * 0.90).astype(np.float32)


# ---------------------------------------------------------------------------
# Main Particle Swarm Render
# ---------------------------------------------------------------------------
def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base_bg = build_synthwave_bg()

    # Initialize 500 particles assigned to 1950 shares
    rng = np.random.default_rng(42)
    n_reg = len(REGIONS)
    init_counts = [round(N_PARTICLES * (p / 100.0)) for p in KEYFRAMES[0][2]]
    init_counts[0] += N_PARTICLES - sum(init_counts)

    p_owner = np.concatenate([np.full(c, i, dtype=np.int32) for i, c in enumerate(init_counts)])
    p_pos = np.zeros((N_PARTICLES, 2), dtype=np.float32)
    p_vel = np.zeros((N_PARTICLES, 2), dtype=np.float32)
    p_prev = np.zeros((N_PARTICLES, 2), dtype=np.float32)
    p_orbit_r = rng.uniform(0.25, 0.92, size=N_PARTICLES).astype(np.float32)
    p_angle = rng.uniform(0.0, 2.0 * math.pi, size=N_PARTICLES).astype(np.float32)
    p_ang_vel = rng.uniform(0.035, 0.085, size=N_PARTICLES).astype(np.float32) * rng.choice([-1.0, 1.0], size=N_PARTICLES)

    for i in range(N_PARTICLES):
        rx, ry = REGIONS[p_owner[i]]["pos"]
        rad = math.sqrt(KEYFRAMES[0][2][p_owner[i]]) * 26.0 * p_orbit_r[i]
        p_pos[i] = [rx + math.cos(p_angle[i]) * rad, ry + math.sin(p_angle[i]) * rad]
        p_prev[i] = p_pos[i]

    # Pre-scan overtake timestamps for audio sync + shockwave rings
    overtake_events = []  # (time_s, region_idx, banner_text)
    hit_eu = False
    hit_am = False
    n_kf = len(KEYFRAMES)
    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        p_t = clamp((t - 0.5) / (DURATION - 2.3))
        ex = p_t * (n_kf - 1)
        i0 = min(int(math.floor(ex)), n_kf - 2)
        f = ex - i0
        v0, v1 = KEYFRAMES[i0][2], KEYFRAMES[i0 + 1][2]
        pcts = [v0[k] + (v1[k] - v0[k]) * f for k in range(n_reg)]
        if not hit_eu and pcts[1] > pcts[2]:
            hit_eu = True
            overtake_events.append((t, 1, "AFRICA OVERTAKES EUROPE!"))
        if not hit_am and pcts[1] > pcts[3]:
            hit_am = True
            overtake_events.append((t, 1, "AFRICA OVERTAKES AMERICAS!"))

    print("1/2 Synthesizing 118 BPM funky synthwave track...")
    master_audio = synthesize_funky_synthwave([e[0] for e in overtake_events])

    print(f"2/2 Rendering {TOTAL_FRAMES} frames of Neon Gravity Swarm -> {OUT_VIDEO}")
    container = av.open(str(OUT_VIDEO), mode="w", options={"movflags": "faststart"})
    vstream = container.add_stream("libx264", rate=FPS)
    vstream.width, vstream.height, vstream.pix_fmt = WIDTH, HEIGHT, "yuv420p"
    vstream.options = {"crf": "18", "preset": "medium"}

    astream = container.add_stream("aac", rate=SAMPLE_RATE)
    astream.layout = "stereo"
    astream.bit_rate = 192000

    previews = {int(0.8 * FPS): "exp_swarm_1_1950.png", int(9.5 * FPS): "exp_swarm_2_2005.png", int(16.8 * FPS): "exp_swarm_3_2050.png"}

    for fi in range(TOTAL_FRAMES):
        t = fi / FPS
        p_t = clamp((t - 0.5) / (DURATION - 2.3))
        ex = p_t * (n_kf - 1)
        i0 = min(int(math.floor(ex)), n_kf - 2)
        f = ex - i0

        year = int(round(KEYFRAMES[i0][0] + (KEYFRAMES[i0 + 1][0] - KEYFRAMES[i0][0]) * f))
        pop_b = KEYFRAMES[i0][1] + (KEYFRAMES[i0 + 1][1] - KEYFRAMES[i0][1]) * f
        v0, v1 = KEYFRAMES[i0][2], KEYFRAMES[i0 + 1][2]
        cur_pcts = [v0[k] + (v1[k] - v0[k]) * f for k in range(n_reg)]

        # Reassign particles smoothly from shrinking regions to growing regions!
        target_counts = [round(N_PARTICLES * (p / 100.0)) for p in cur_pcts]
        target_counts[0] += N_PARTICLES - sum(target_counts)
        cur_counts = [int(np.sum(p_owner == k)) for k in range(n_reg)]

        donors = [k for k in range(n_reg) if cur_counts[k] > target_counts[k]]
        receivers = [k for k in range(n_reg) if cur_counts[k] < target_counts[k]]
        for d in donors:
            excess = cur_counts[d] - target_counts[d]
            if excess <= 0 or not receivers:
                continue
            d_idxs = np.where(p_owner == d)[0]
            for pid in d_idxs[:excess]:
                if not receivers:
                    break
                r = receivers[0]
                p_owner[pid] = r
                cur_counts[d] -= 1
                cur_counts[r] += 1
                if cur_counts[r] >= target_counts[r]:
                    receivers.pop(0)

        # Beat pulse synced to 118 BPM!
        beat_phase = (t * 118.0 / 60.0) % 1.0
        beat_pulse = math.exp(-beat_phase * 5.5)

        # Update particle physics (spring-attraction to orbiting target inside assigned gravity well)
        p_prev[:] = p_pos
        p_angle += p_ang_vel
        well_radii = [max(26.0, math.sqrt(cur_pcts[k]) * 26.5) + beat_pulse * 4.5 for k in range(n_reg)]

        for i in range(N_PARTICLES):
            k = int(p_owner[i])
            wx, wy = REGIONS[k]["pos"]
            r_tgt = well_radii[k] * p_orbit_r[i]
            tx = wx + math.cos(p_angle[i]) * r_tgt
            ty = wy + math.sin(p_angle[i]) * r_tgt
            p_vel[i, 0] = p_vel[i, 0] * 0.80 + (tx - p_pos[i, 0]) * 0.085
            p_vel[i, 1] = p_vel[i, 1] * 0.80 + (ty - p_pos[i, 1]) * 0.085
            p_pos[i] += p_vel[i]

        img = base_bg.copy()
        draw = ImageDraw.Draw(img)

        # Top Neon Header
        draw.rectangle((0, 0, WIDTH, 10), fill=(35, 18, 66))
        draw.rectangle((0, 0, int(WIDTH * (fi / max(1, TOTAL_FRAMES - 1))), 10), fill=(0, 245, 212))

        draw.text((70, 96), "MOVINGDATA LAB  ·  NEON GRAVITY SWARM", font=get_font(FONT_MONO, 22), fill=(0, 245, 212))
        draw.text((70, 130), "Where Humanity Lives", font=get_font(FONT_BOLD, 60), fill=TEXT_WHITE)

        # Giant Glowing Year + World Pop Counter
        draw.rounded_rectangle((70, 218, 330, 318), radius=20, fill=(24, 12, 52), outline=(255, 46, 151), width=4)
        draw.text((104, 232), str(year), font=get_font(FONT_MONO, 64), fill=(254, 228, 64))

        draw.rounded_rectangle((355, 218, 960, 318), radius=20, fill=(24, 12, 52), outline=(0, 245, 212), width=3)
        draw.text((385, 230), "WORLD POPULATION", font=get_font(FONT_MONO, 20), fill=(0, 245, 212))
        draw.text((385, 258), f"{pop_b:.1f} BILLION HUMANS", font=get_font(FONT_BOLD, 40), fill=TEXT_WHITE)

        # Draw Gravity Well Rings (concentric neon aura)
        for k, reg in enumerate(REGIONS):
            wx, wy = reg["pos"]
            r = well_radii[k]
            col = reg["color"]
            # Outer soft halo + crisp neon ring
            draw.ellipse((wx - r - 14, wy - r - 14, wx + r + 14, wy + r + 14), outline=blend(BG_BOT, col, 0.28), width=6)
            draw.ellipse((wx - r, wy - r, wx + r, wy + r), fill=blend(BG_TOP, col, 0.16), outline=col, width=4)

        # Expanding shockwave rings on overtakes
        for ot, r_idx, _ in overtake_events:
            dt_ev = t - ot
            if 0.0 <= dt_ev <= 1.4:
                sw_r = well_radii[r_idx] + dt_ev * 260.0
                fade = 1.0 - (dt_ev / 1.4)
                wx, wy = REGIONS[r_idx]["pos"]
                draw.ellipse((wx - sw_r, wy - sw_r, wx + sw_r, wy + sw_r), outline=blend(BG_BOT, REGIONS[r_idx]["color"], fade), width=5)

        # Draw 500 Living Neon Particles with motion trails
        for i in range(N_PARTICLES):
            col = REGIONS[int(p_owner[i])]["color"]
            x0, y0 = float(p_prev[i, 0]), float(p_prev[i, 1])
            x1, y1 = float(p_pos[i, 0]), float(p_pos[i, 1])
            spd = math.hypot(x1 - x0, y1 - y0)
            if spd > 2.5:
                # Glowing comet trail for particles migrating between continents!
                draw.line([(x0 - (x1 - x0) * 1.4, y0 - (y1 - y0) * 1.4), (x1, y1)], fill=blend(col, TEXT_WHITE, 0.4), width=4)
            pr = 5 if spd > 4.0 else 4
            draw.ellipse((x1 - pr, y1 - pr, x1 + pr, y1 + pr), fill=blend(col, TEXT_WHITE, 0.35))

        # Draw Region Name + Live % Badges centered on each gravity well
        for k, reg in enumerate(REGIONS):
            wx, wy = reg["pos"]
            pct_s = f"{cur_pcts[k]:.1f}%"
            f_n = get_font(FONT_MONO, 24 if cur_pcts[k] >= 12 else 20)
            f_p = get_font(FONT_BOLD, 46 if cur_pcts[k] >= 20 else (34 if cur_pcts[k] >= 8 else 24))
            nb = draw.textbbox((0, 0), reg["name"], font=f_n)
            pb = draw.textbbox((0, 0), pct_s, font=f_p)
            bw = max(nb[2] - nb[0], pb[2] - pb[0]) + 34
            bh = (nb[3] - nb[1]) + (pb[3] - pb[1]) + 28
            draw.rounded_rectangle((wx - bw // 2, wy - bh // 2, wx + bw // 2, wy + bh // 2), radius=14, fill=(10, 6, 26), outline=reg["color"], width=3)
            draw.text((wx - (nb[2] - nb[0]) // 2, wy - bh // 2 + 10), reg["name"], font=f_n, fill=reg["color"])
            draw.text((wx - (pb[2] - pb[0]) // 2, wy - bh // 2 + (nb[3] - nb[1]) + 16), pct_s, font=f_p, fill=TEXT_WHITE)

        # Neon Arcade Overtake Callout Banner
        for ot, r_idx, btxt in overtake_events:
            if 0.0 <= t - ot <= 2.8:
                fb = get_font(FONT_BOLD, 34)
                bb = draw.textbbox((0, 0), btxt, font=fb)
                bw = bb[2] - bb[0]
                bx0 = (WIDTH - bw) // 2 - 28
                draw.rounded_rectangle((bx0, 348, bx0 + bw + 56, 412), radius=18, fill=(14, 8, 34), outline=(0, 245, 212), width=4)
                draw.text((bx0 + 28, 360), btxt, font=fb, fill=(0, 245, 212))
                break

        # Bottom Funky Bar Strip (y: 1550..1670)
        draw.text((70, 1525), "LIVE SHARE OF 100% HUMANITY", font=get_font(FONT_MONO, 20), fill=TEXT_SOFT)
        bx = 70
        bar_w = 900
        for k, reg in enumerate(REGIONS):
            sw = max(4, int(bar_w * (cur_pcts[k] / 100.0)))
            draw.rounded_rectangle((bx, 1560, bx + sw - 3, 1614), radius=8, fill=reg["color"])
            bx += sw

        draw.text((70, 1640), "Source: UN World Population Prospects · Our World in Data (1950–2050)", font=get_font(FONT_MONO, 19), fill=TEXT_SOFT)

        if fi in previews:
            img.save(OUT_DIR / previews[fi])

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
    print(f"Done! Saved Neon Gravity Swarm experiment: {OUT_VIDEO} ({mb:.2f} MB, {DURATION:.1f}s)")


if __name__ == "__main__":
    main()
