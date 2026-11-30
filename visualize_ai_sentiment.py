#!/usr/bin/env python3
"""
Animated 1080p MP4 Data Visualization: Public Sentiment on AI (2026)
Data source: Our World in Data — "No matter how you ask, more Americans are negative
than positive about AI" (Max Roser, Nov 16, 2026) & underlying probability-sample surveys
(Pew Research Center, Gallup/Bentley, Quinnipiac University, ABC News/WaPo/Ipsos).

Renders a 28-second, 1920x1080 @ 30fps H.264 MP4 video using Pillow + PyAV.
"""

import math
import os
from pathlib import Path

import av
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
WIDTH, HEIGHT = 1920, 1080
FPS = 30
DURATION = 28.0
TOTAL_FRAMES = int(DURATION * FPS)

OUT_DIR = Path(__file__).resolve().parent / "output"
OUT_VIDEO = OUT_DIR / "ai_sentiment_2026.mp4"

# Palette — Dark editorial theme
BG_TOP = (10, 15, 28)       # #0A0F1C
BG_BOT = (15, 23, 42)       # #0F172A
CARD_BG = (22, 32, 54)      # #162036
CARD_BORDER = (45, 62, 95)  # #2D3E5F
GRID_DOT = (36, 49, 76)

TEXT_PRIMARY = (248, 250, 252)    # #F8FAFC
TEXT_SECONDARY = (148, 163, 184)  # #94A3B8
TEXT_MUTED = (100, 116, 139)      # #64748B

COL_NEG = (244, 63, 94)        # Coral-red #F43F5E (Negative / Concerned)
COL_NEG_DARK = (190, 18, 60)   # Deep crimson #BE123C (Very concerned)
COL_NEUTRAL = (71, 85, 105)    # Slate #475569 (Neutral / Equal / Unsure)
COL_POS = (16, 185, 129)       # Emerald #10B981 (Positive / Excited)
COL_AMBER = (245, 158, 11)     # Amber #F59E0B (Highlight accent)
COL_DEM = (59, 130, 246)       # Blue #3B82F6 (Democrats)
COL_REP = (249, 115, 22)       # Orange #F97316 (Republicans)

# ---------------------------------------------------------------------------
# Verified Data (Our World in Data, Nov 2026 & primary survey toplines)
# ---------------------------------------------------------------------------
SURVEYS_2026 = [
    {
        "name": "Pew Research Center",
        "meta": "Jun 2026 · n = 3,488 · \"AI in daily life makes you feel...\"",
        "neg": 52, "neg_label": "More concerned",
        "mid": 37, "mid_label": "Equally both",
        "pos": 9,  "pos_label": "More excited",
        "other": 2,
    },
    {
        "name": "Gallup / Bentley Univ.",
        "meta": "May 2026 · n = 3,270 · \"Does AI do more harm or more good?\"",
        "neg": 39, "neg_label": "More harm",
        "mid": 52, "mid_label": "Equal amounts",
        "pos": 9,  "pos_label": "More good",
        "other": 0,
    },
    {
        "name": "Quinnipiac University",
        "meta": "Mar 2026 · n = 1,397 · \"Impact of AI on day-to-day life?\"",
        "neg": 55, "neg_label": "More harm",
        "mid": 11, "mid_label": "Unsure / DK",
        "pos": 34, "pos_label": "More good",
        "other": 0,
    },
    {
        "name": "ABC / WaPo / Ipsos",
        "meta": "Oct 2026 · n = 2,545 · \"Is AI a bad or good thing for society?\"",
        "neg": 57, "neg_label": "Bad for society",
        "mid": 1,  "mid_label": "",
        "pos": 42, "pos_label": "Good for society",
        "other": 0,
    },
]

PEW_YEARS = [2021, 2022, 2023, 2024, 2025, 2026]
PEW_ALL_CONCERNED = [37, 38, 52, 51, 50, 52]
PEW_ALL_EXCITED = [18, 15, 10, 11, 10, 9]
PEW_DEM_CONCERNED = [31, 31, 46, 46, 51, 56]
PEW_REP_CONCERNED = [45, 45, 59, 55, 50, 49]

# Quinnipiac Sep 2026 (n = 1,202): Threat to human survival
SURVIVAL_SLICES = [
    ("Very concerned", 38, COL_NEG_DARK),
    ("Somewhat concerned", 35, COL_NEG),
    ("Not so concerned", 14, COL_NEUTRAL),
    ("Not concerned at all", 11, COL_POS),
    ("No answer", 2, (40, 52, 74)),
]

# ---------------------------------------------------------------------------
# Fonts & Easing Helpers
# ---------------------------------------------------------------------------
FONT_REGULAR = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
FONT_BOLD = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
FONT_ITALIC = "/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf"
FONT_MONO = "/usr/share/fonts/truetype/liberation/LiberationMono-Bold.ttf"

_font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    key = (path, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(path, size)
    return _font_cache[key]


def clamp(v: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, v))


def ease_out_cubic(t: float) -> float:
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in_out_cubic(t: float) -> float:
    t = clamp(t)
    return 4 * t * t * t if t < 0.5 else 1 - ((-2 * t + 2) ** 3) / 2


def seg_progress(t: float, start: float, end: float) -> float:
    if end <= start:
        return 1.0 if t >= end else 0.0
    return clamp((t - start) / (end - start))


def blend_color(c1: tuple[int, int, int], c2: tuple[int, int, int], alpha: float) -> tuple[int, int, int]:
    a = clamp(alpha)
    return (
        int(c1[0] + (c2[0] - c1[0]) * a),
        int(c1[1] + (c2[1] - c1[1]) * a),
        int(c1[2] + (c2[2] - c1[2]) * a),
    )


def build_base_background() -> Image.Image:
    """Pre-render gradient + subtle dot grid once for fast frame composition."""
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        col = blend_color(BG_TOP, BG_BOT, y / HEIGHT)
        draw.line([(0, y), (WIDTH, y)], fill=col)

    # Subtle dot matrix
    for gx in range(48, WIDTH, 48):
        for gy in range(48, HEIGHT, 48):
            draw.ellipse((gx - 1, gy - 1, gx + 1, gy + 1), fill=GRID_DOT)
    return img


def draw_rounded_rect(draw: ImageDraw.ImageDraw, xy, radius: int, fill=None, outline=None, width: int = 1):
    draw.rounded_rectangle(xy, radius=radius, fill=fill, outline=outline, width=width)


def draw_pill(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, bg, fg, font, pad_x=18, pad_y=8):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw_rounded_rect(draw, (x, y, x + tw + pad_x * 2, y + th + pad_y * 2), radius=(th + pad_y * 2) // 2, fill=bg)
    draw.text((x + pad_x, y + pad_y - bbox[1]), text, font=font, fill=fg)
    return x + tw + pad_x * 2


def draw_footer(draw: ImageDraw.ImageDraw, alpha: float = 1.0, progress: float = 0.0):
    f_foot = get_font(FONT_REGULAR, 18)
    col = blend_color(BG_BOT, TEXT_MUTED, alpha)
    draw.text(
        (90, HEIGHT - 54),
        "Source: Our World in Data (Max Roser, Nov 2026) · Pew Research · Gallup/Bentley · Quinnipiac · ABC/WaPo/Ipsos",
        font=f_foot,
        fill=col,
    )
    # Subtle progress bar along very bottom edge
    bar_w = int(WIDTH * clamp(progress))
    draw.rectangle((0, HEIGHT - 5, WIDTH, HEIGHT), fill=(25, 35, 58))
    if bar_w > 0:
        draw.rectangle((0, HEIGHT - 5, bar_w, HEIGHT), fill=COL_NEG)


def draw_header(draw: ImageDraw.ImageDraw, eyebrow: str, title: str, subtitle: str, alpha: float):
    y_shift = int((1.0 - ease_out_cubic(alpha)) * 22)
    f_eye = get_font(FONT_MONO, 19)
    f_title = get_font(FONT_BOLD, 48)
    f_sub = get_font(FONT_REGULAR, 24)

    c_eye = blend_color(BG_TOP, COL_AMBER, alpha)
    c_title = blend_color(BG_TOP, TEXT_PRIMARY, alpha)
    c_sub = blend_color(BG_TOP, TEXT_SECONDARY, alpha)

    draw.text((90, 58 + y_shift), eyebrow, font=f_eye, fill=c_eye)
    draw.text((90, 92 + y_shift), title, font=f_title, fill=c_title)
    draw.text((90, 152 + y_shift), subtitle, font=f_sub, fill=c_sub)


# ---------------------------------------------------------------------------
# Scene 1: Title & Hook (0.0s – 4.0s)
# ---------------------------------------------------------------------------
def render_scene_1(img: Image.Image, t: float, total_p: float):
    draw = ImageDraw.Draw(img)
    fade_in = ease_out_cubic(seg_progress(t, 0.1, 1.1))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(t, 3.3, 4.0))
    alpha = fade_in * fade_out

    # Decorative glowing accent bar on left
    bar_h = int(260 * ease_out_cubic(seg_progress(t, 0.2, 1.0)) * fade_out)
    if bar_h > 2:
        draw_rounded_rect(draw, (140, 350, 150, 350 + bar_h), radius=5, fill=COL_NEG)

    # Eyebrow pill
    p_eye = ease_out_cubic(seg_progress(t, 0.2, 0.9)) * fade_out
    if p_eye > 0.02:
        draw_pill(
            draw,
            180,
            346 + int((1 - p_eye) * 20),
            "OUR WORLD IN DATA  ·  NOVEMBER 2026 SYNTHESIS",
            bg=blend_color(BG_TOP, (45, 22, 38), p_eye),
            fg=blend_color(BG_TOP, COL_NEG, p_eye),
            font=get_font(FONT_MONO, 20),
        )

    # Main Title
    p_title = ease_out_cubic(seg_progress(t, 0.45, 1.3)) * fade_out
    f_big = get_font(FONT_BOLD, 88)
    draw.text(
        (180, 412 + int((1 - p_title) * 30)),
        "Public Sentiment on AI",
        font=f_big,
        fill=blend_color(BG_TOP, TEXT_PRIMARY, p_title),
    )

    # Subtitle
    p_sub = ease_out_cubic(seg_progress(t, 0.85, 1.65)) * fade_out
    f_sub = get_font(FONT_REGULAR, 36)
    draw.text(
        (180, 526 + int((1 - p_sub) * 24)),
        "No matter how you ask, more Americans are negative than positive.",
        font=f_sub,
        fill=blend_color(BG_TOP, TEXT_SECONDARY, p_sub),
    )

    # Animated survey badges
    badges = ["Pew Research (n=3,488)", "Gallup / Bentley (n=3,270)", "Quinnipiac (n=1,397)", "ABC / WaPo / Ipsos (n=2,545)"]
    bx = 180
    f_badge = get_font(FONT_REGULAR, 21)
    for i, b in enumerate(badges):
        pb = ease_out_cubic(seg_progress(t, 1.2 + i * 0.16, 1.85 + i * 0.16)) * fade_out
        if pb > 0.02:
            nx = draw_pill(
                draw,
                bx,
                630 + int((1 - pb) * 18),
                b,
                bg=blend_color(BG_BOT, CARD_BG, pb),
                fg=blend_color(BG_BOT, TEXT_PRIMARY, pb),
                font=f_badge,
                pad_x=20,
                pad_y=11,
            )
            bx = nx + 18

    draw_footer(draw, alpha=alpha, progress=total_p)


# ---------------------------------------------------------------------------
# Scene 2: Four Major US Surveys — Stacked Horizontal Bars (4.0s – 11.5s)
# ---------------------------------------------------------------------------
def render_scene_2(img: Image.Image, t: float, total_p: float):
    draw = ImageDraw.Draw(img)
    lt = t - 4.0  # local time: 0.0 -> 7.5s
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.7))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, 6.8, 7.5))
    alpha = fade_in * fade_out

    draw_header(
        draw,
        "CROSS-SURVEY COMPARISON · 2026 PROBABILITY SAMPLES",
        "Wording Shifts the Numbers, Never the Direction",
        "Every major probability-sample US poll finds more negative than positive sentiment toward AI.",
        alpha,
    )

    # Legend
    leg_y = 212
    f_leg = get_font(FONT_BOLD, 20)
    leg_items = [
        (COL_NEG, "Negative / Concerned / Harm"),
        (COL_NEUTRAL, "Neutral / Equal / Unsure"),
        (COL_POS, "Positive / Excited / Good"),
    ]
    lx = 90
    for col, lbl in leg_items:
        c_box = blend_color(BG_TOP, col, alpha)
        c_txt = blend_color(BG_TOP, TEXT_SECONDARY, alpha)
        draw_rounded_rect(draw, (lx, leg_y + 2, lx + 20, leg_y + 22), radius=5, fill=c_box)
        draw.text((lx + 30, leg_y), lbl, font=f_leg, fill=c_txt)
        bbox = draw.textbbox((0, 0), lbl, font=f_leg)
        lx += (bbox[2] - bbox[0]) + 72

    # 4 Survey Rows
    bar_x = 530
    bar_w = 1280
    bar_h = 62
    start_y = 278
    row_gap = 152

    f_name = get_font(FONT_BOLD, 28)
    f_meta = get_font(FONT_REGULAR, 19)
    f_pct = get_font(FONT_BOLD, 25)
    f_sub_lbl = get_font(FONT_REGULAR, 17)

    for idx, s in enumerate(SURVEYS_2026):
        ry = start_y + idx * row_gap
        p_row = ease_out_cubic(seg_progress(lt, 0.35 + idx * 0.45, 1.55 + idx * 0.45))
        a_row = clamp(seg_progress(lt, 0.25 + idx * 0.45, 0.75 + idx * 0.45)) * fade_out

        # Label column
        draw.text((90, ry - 4), s["name"], font=f_name, fill=blend_color(BG_BOT, TEXT_PRIMARY, a_row))
        # Wrap meta onto 2 clean lines if needed
        meta_parts = s["meta"].split(" · ")
        line1 = " · ".join(meta_parts[:2])
        line2 = meta_parts[2] if len(meta_parts) > 2 else ""
        draw.text((90, ry + 32), line1, font=f_meta, fill=blend_color(BG_BOT, TEXT_MUTED, a_row))
        if line2:
            draw.text((90, ry + 56), line2, font=get_font(FONT_ITALIC, 18), fill=blend_color(BG_BOT, TEXT_SECONDARY, a_row))

        # Track background
        draw_rounded_rect(
            draw,
            (bar_x, ry, bar_x + bar_w, ry + bar_h),
            radius=12,
            fill=blend_color(BG_BOT, CARD_BG, a_row),
            outline=blend_color(BG_BOT, CARD_BORDER, a_row),
            width=1,
        )

        # Animated segments
        neg_val = s["neg"] * p_row
        mid_val = s["mid"] * p_row
        pos_val = s["pos"] * p_row

        w_neg = int(bar_w * (neg_val / 100.0))
        w_mid = int(bar_w * (mid_val / 100.0))
        w_pos = int(bar_w * (pos_val / 100.0))

        cur_x = bar_x
        if w_neg > 4:
            draw_rounded_rect(
                draw, (cur_x, ry, cur_x + w_neg, ry + bar_h), radius=10, fill=blend_color(BG_BOT, COL_NEG, fade_out)
            )
            pct_txt = f"{int(round(neg_val))}%"
            if w_neg > 95:
                draw.text((cur_x + 18, ry + 16), pct_txt, font=f_pct, fill=blend_color(BG_BOT, TEXT_PRIMARY, a_row))
                if w_neg > 235:
                    draw.text(
                        (cur_x + 86, ry + 22),
                        s["neg_label"],
                        font=f_sub_lbl,
                        fill=blend_color(BG_BOT, (255, 228, 232), a_row),
                    )
            cur_x += w_neg + 3

        if w_mid > 4:
            draw_rounded_rect(
                draw, (cur_x, ry, cur_x + w_mid, ry + bar_h), radius=8, fill=blend_color(BG_BOT, COL_NEUTRAL, fade_out)
            )
            if w_mid > 85:
                draw.text(
                    (cur_x + 14, ry + 16),
                    f"{int(round(mid_val))}%",
                    font=f_pct,
                    fill=blend_color(BG_BOT, TEXT_PRIMARY, a_row),
                )
                if w_mid > 210 and s["mid_label"]:
                    draw.text(
                        (cur_x + 80, ry + 22),
                        s["mid_label"],
                        font=f_sub_lbl,
                        fill=blend_color(BG_BOT, (226, 232, 240), a_row),
                    )
            cur_x += w_mid + 3

        if w_pos > 4:
            draw_rounded_rect(
                draw, (cur_x, ry, cur_x + w_pos, ry + bar_h), radius=10, fill=blend_color(BG_BOT, COL_POS, fade_out)
            )
            if w_pos > 70:
                draw.text(
                    (cur_x + 14, ry + 16),
                    f"{int(round(pos_val))}%",
                    font=f_pct,
                    fill=blend_color(BG_BOT, TEXT_PRIMARY, a_row),
                )
                if w_pos > 210:
                    draw.text(
                        (cur_x + 82, ry + 22),
                        s["pos_label"],
                        font=f_sub_lbl,
                        fill=blend_color(BG_BOT, (209, 250, 229), a_row),
                    )

    # Bottom Callout Banner
    p_call = ease_out_cubic(seg_progress(lt, 3.1, 4.0)) * fade_out
    if p_call > 0.02:
        cy = 900 + int((1 - p_call) * 20)
        draw_rounded_rect(
            draw,
            (90, cy, WIDTH - 90, cy + 78),
            radius=14,
            fill=blend_color(BG_BOT, (36, 22, 42), p_call),
            outline=blend_color(BG_BOT, COL_NEG, p_call * 0.7),
            width=2,
        )
        draw.text(
            (126, cy + 24),
            "KEY TAKEAWAY:  In Pew's 2026 survey, concerned Americans outnumber excited ones by >5 to 1 (52% vs. 9%).",
            font=get_font(FONT_BOLD, 24),
            fill=blend_color(BG_BOT, TEXT_PRIMARY, p_call),
        )

    draw_footer(draw, alpha=alpha, progress=total_p)


# ---------------------------------------------------------------------------
# Scene 3: 2021–2026 Trend & Partisan Flip (11.5s – 20.0s)
# ---------------------------------------------------------------------------
def _draw_animated_polyline(draw, pts, progress, color, width=6, dot_r=8):
    """Draw a multi-segment polyline up to normalized progress in [0, 1]."""
    if progress <= 0 or len(pts) < 2:
        return pts[0]
    n_segs = len(pts) - 1
    exact = progress * n_segs
    full = int(math.floor(exact))
    frac = exact - full

    drawn_pts = pts[: min(full + 1, len(pts))]
    if full < n_segs and frac > 0:
        x0, y0 = pts[full]
        x1, y1 = pts[full + 1]
        cx = x0 + (x1 - x0) * frac
        cy = y0 + (y1 - y0) * frac
        drawn_pts.append((cx, cy))

    if len(drawn_pts) >= 2:
        draw.line(drawn_pts, fill=color, width=width, joint="curve")

    # Draw milestone dots for reached vertices
    for i in range(min(full + 1, len(pts))):
        px, py = pts[i]
        draw.ellipse((px - dot_r, py - dot_r, px + dot_r, py + dot_r), fill=color, outline=BG_BOT, width=2)

    # Leading pulse dot
    lx, ly = drawn_pts[-1]
    draw.ellipse((lx - dot_r - 2, ly - dot_r - 2, lx + dot_r + 2, ly + dot_r + 2), fill=color, outline=TEXT_PRIMARY, width=2)
    return (lx, ly)


def render_scene_3(img: Image.Image, t: float, total_p: float):
    draw = ImageDraw.Draw(img)
    lt = t - 11.5  # local time: 0.0 -> 8.5s
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.7))
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, 7.8, 8.5))
    alpha = fade_in * fade_out

    draw_header(
        draw,
        "PEW RESEARCH CENTER · 2021 TO 2026 TREND",
        "Concern Surged in 2023 — and the Partisan Gap Flipped",
        "Share of US adults saying increased AI use in daily life makes them more concerned vs. more excited.",
        alpha,
    )

    # Two side-by-side cards
    left_box = (90, 224, 1060, 960)
    right_box = (1095, 224, 1830, 960)

    for box in (left_box, right_box):
        draw_rounded_rect(
            draw,
            box,
            radius=18,
            fill=blend_color(BG_BOT, CARD_BG, alpha),
            outline=blend_color(BG_BOT, CARD_BORDER, alpha),
            width=2,
        )

    # --- LEFT PANEL: All US Adults (Concerned vs Excited) ---
    draw.text((130, 254), "All US Adults (2021–2026)", font=get_font(FONT_BOLD, 28), fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))
    draw.text((130, 290), "Ratio widened from ~2:1 (2021) to >5:1 (2026)", font=get_font(FONT_REGULAR, 20), fill=blend_color(BG_BOT, TEXT_SECONDARY, alpha))

    lx0, ly0, lx1, ly1 = 200, 356, 1005, 840
    f_axis = get_font(FONT_MONO, 18)

    # Horizontal gridlines (0% to 70%)
    for pct in range(0, 71, 10):
        gy = int(ly1 - (pct / 70.0) * (ly1 - ly0))
        draw.line([(lx0, gy), (lx1, gy)], fill=blend_color(CARD_BG, (40, 54, 82), alpha), width=1)
        draw.text((lx0 - 58, gy - 10), f"{pct}%", font=f_axis, fill=blend_color(CARD_BG, TEXT_MUTED, alpha))

    # Year ticks
    xs_left = [int(lx0 + (i / 5.0) * (lx1 - lx0)) for i in range(6)]
    for i, yr in enumerate(PEW_YEARS):
        draw.text((xs_left[i] - 24, ly1 + 14), str(yr), font=f_axis, fill=blend_color(CARD_BG, TEXT_SECONDARY, alpha))

    pts_conc = [(xs_left[i], int(ly1 - (PEW_ALL_CONCERNED[i] / 70.0) * (ly1 - ly0))) for i in range(6)]
    pts_exc = [(xs_left[i], int(ly1 - (PEW_ALL_EXCITED[i] / 70.0) * (ly1 - ly0))) for i in range(6)]

    p_line1 = ease_in_out_cubic(seg_progress(lt, 0.5, 4.2))
    c_conc = blend_color(CARD_BG, COL_NEG, alpha)
    c_exc = blend_color(CARD_BG, COL_POS, alpha)

    # Shaded gap polygon up to current animation point
    if p_line1 > 0.02:
        n_segs = 5
        exact = p_line1 * n_segs
        full = int(math.floor(exact))
        frac = exact - full
        top_poly = pts_conc[: min(full + 1, 6)]
        bot_poly = pts_exc[: min(full + 1, 6)]
        if full < n_segs and frac > 0:
            top_poly.append((
                pts_conc[full][0] + (pts_conc[full + 1][0] - pts_conc[full][0]) * frac,
                pts_conc[full][1] + (pts_conc[full + 1][1] - pts_conc[full][1]) * frac,
            ))
            bot_poly.append((
                pts_exc[full][0] + (pts_exc[full + 1][0] - pts_exc[full][0]) * frac,
                pts_exc[full][1] + (pts_exc[full + 1][1] - pts_exc[full][1]) * frac,
            ))
        poly = top_poly + list(reversed(bot_poly))
        if len(poly) >= 3:
            draw.polygon(poly, fill=blend_color(CARD_BG, (58, 28, 44), alpha * 0.7))

    end_c = _draw_animated_polyline(draw, pts_conc, p_line1, c_conc, width=7, dot_r=8)
    end_e = _draw_animated_polyline(draw, pts_exc, p_line1, c_exc, width=7, dot_r=8)

    # Value labels on vertices
    f_val = get_font(FONT_BOLD, 21)
    reached = int(math.floor(p_line1 * 5))
    for i in range(min(reached + 1, 6)):
        x_off = -4 if i == 0 else -20
        draw.text((pts_conc[i][0] + x_off, pts_conc[i][1] - 36), f"{PEW_ALL_CONCERNED[i]}%", font=f_val, fill=c_conc)
        draw.text((pts_exc[i][0] + x_off, pts_exc[i][1] + 16), f"{PEW_ALL_EXCITED[i]}%", font=f_val, fill=c_exc)

    # Legend pills inside left panel
    draw_pill(draw, 130, 898, "More Concerned: 37% -> 52%", bg=blend_color(CARD_BG, (68, 24, 38), alpha), fg=c_conc, font=get_font(FONT_BOLD, 19))
    draw_pill(draw, 490, 898, "More Excited: 18% -> 9%", bg=blend_color(CARD_BG, (18, 56, 46), alpha), fg=c_exc, font=get_font(FONT_BOLD, 19))

    # --- RIGHT PANEL: The Partisan Flip ---
    draw.text((1135, 254), "The Partisan Flip", font=get_font(FONT_BOLD, 28), fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))
    draw.text((1135, 290), "% \"More concerned than excited\" by party", font=get_font(FONT_REGULAR, 20), fill=blend_color(BG_BOT, TEXT_SECONDARY, alpha))

    rx0, ry0, rx1, ry1 = 1200, 356, 1785, 840
    for pct in range(0, 71, 10):
        gy = int(ry1 - (pct / 70.0) * (ry1 - ry0))
        draw.line([(rx0, gy), (rx1, gy)], fill=blend_color(CARD_BG, (40, 54, 82), alpha), width=1)
        draw.text((rx0 - 58, gy - 10), f"{pct}%", font=f_axis, fill=blend_color(CARD_BG, TEXT_MUTED, alpha))

    xs_right = [int(rx0 + (i / 5.0) * (rx1 - rx0)) for i in range(6)]
    for i, yr in enumerate(PEW_YEARS):
        draw.text((xs_right[i] - 24, ry1 + 14), str(yr), font=f_axis, fill=blend_color(CARD_BG, TEXT_SECONDARY, alpha))

    pts_dem = [(xs_right[i], int(ry1 - (PEW_DEM_CONCERNED[i] / 70.0) * (ry1 - ry0))) for i in range(6)]
    pts_rep = [(xs_right[i], int(ry1 - (PEW_REP_CONCERNED[i] / 70.0) * (ry1 - ry0))) for i in range(6)]

    p_line2 = ease_in_out_cubic(seg_progress(lt, 1.3, 5.2))
    c_dem = blend_color(CARD_BG, COL_DEM, alpha)
    c_rep = blend_color(CARD_BG, COL_REP, alpha)

    _draw_animated_polyline(draw, pts_rep, p_line2, c_rep, width=7, dot_r=8)
    _draw_animated_polyline(draw, pts_dem, p_line2, c_dem, width=7, dot_r=8)

    reached2 = int(math.floor(p_line2 * 5))
    for i in range(min(reached2 + 1, 6)):
        x_off = -4 if i == 0 else -20
        dy_dem = -36 if PEW_DEM_CONCERNED[i] >= PEW_REP_CONCERNED[i] else 16
        dy_rep = -36 if PEW_REP_CONCERNED[i] > PEW_DEM_CONCERNED[i] else 16
        draw.text((pts_dem[i][0] + x_off, pts_dem[i][1] + dy_dem), f"{PEW_DEM_CONCERNED[i]}%", font=f_val, fill=c_dem)
        draw.text((pts_rep[i][0] + x_off, pts_rep[i][1] + dy_rep), f"{PEW_REP_CONCERNED[i]}%", font=f_val, fill=c_rep)

    # Crossover annotation pill
    p_cross = ease_out_cubic(seg_progress(lt, 4.6, 5.5)) * fade_out
    if p_cross > 0.02:
        cx_dot, cy_dot = xs_right[4], int((pts_dem[4][1] + pts_rep[4][1]) / 2)
        draw.ellipse((cx_dot - 16, cy_dot - 16, cx_dot + 16, cy_dot + 16), outline=blend_color(CARD_BG, COL_AMBER, p_cross), width=3)
        draw_pill(
            draw,
            1410,
            630 + int((1 - p_cross) * 14),
            "2025–26: Democrats overtake",
            bg=blend_color(CARD_BG, (58, 42, 16), p_cross),
            fg=blend_color(CARD_BG, COL_AMBER, p_cross),
            font=get_font(FONT_BOLD, 18),
            pad_x=14,
            pad_y=7,
        )

    draw_pill(draw, 1135, 898, "Democrats: 31% -> 56% (+25)", bg=blend_color(CARD_BG, (20, 38, 68), alpha), fg=c_dem, font=get_font(FONT_BOLD, 19))
    draw_pill(draw, 1490, 898, "Republicans: 45% -> 49%", bg=blend_color(CARD_BG, (68, 34, 18), alpha), fg=c_rep, font=get_font(FONT_BOLD, 19))

    draw_footer(draw, alpha=alpha, progress=total_p)


# ---------------------------------------------------------------------------
# Scene 4: Existential Risk Donut Gauge + Key Stat Cards (20.0s – 28.0s)
# ---------------------------------------------------------------------------
def render_scene_4(img: Image.Image, t: float, total_p: float):
    draw = ImageDraw.Draw(img)
    lt = t - 20.0  # local time: 0.0 -> 8.0s
    fade_in = ease_out_cubic(seg_progress(lt, 0.0, 0.7))
    # Hold strong to the end, gentle fade on very last 0.6s
    fade_out = 1.0 - ease_in_out_cubic(seg_progress(lt, 7.4, 8.0))
    alpha = fade_in * fade_out

    draw_header(
        draw,
        "INTENSITY & EXISTENTIAL RISK · 2026 POLLING",
        "Strong Feelings Are Overwhelmingly Negative",
        "Nearly three in four Americans worry future AI could threaten human survival.",
        alpha,
    )

    # Left Card: Radial Donut Gauge
    draw_rounded_rect(
        draw,
        (90, 224, 960, 960),
        radius=18,
        fill=blend_color(BG_BOT, CARD_BG, alpha),
        outline=blend_color(BG_BOT, CARD_BORDER, alpha),
        width=2,
    )
    draw.text((135, 256), "Could future AI threaten human survival?", font=get_font(FONT_BOLD, 28), fill=blend_color(BG_BOT, TEXT_PRIMARY, alpha))
    draw.text((135, 294), "Quinnipiac University Poll · Sep 2026 · n = 1,202 US adults", font=get_font(FONT_REGULAR, 19), fill=blend_color(BG_BOT, TEXT_SECONDARY, alpha))

    # Draw donut arcs (2x supersampled center feel with thick PIL arc)
    cx, cy = 525, 575
    r_out = 215
    ring_w = 56
    bbox = (cx - r_out, cy - r_out, cx + r_out, cy + r_out)

    # Background ring
    draw.arc(bbox, start=0, end=360, fill=blend_color(CARD_BG, (34, 46, 72), alpha), width=ring_w)

    p_sweep = ease_out_cubic(seg_progress(lt, 0.4, 2.8))
    total_deg = 360.0 * p_sweep
    cur_angle = -90.0  # start at 12 o'clock

    for label, pct, col in SURVIVAL_SLICES:
        slice_deg = (pct / 100.0) * 360.0
        drawn_deg = min(slice_deg, max(0.0, total_deg - (cur_angle + 90.0)))
        if drawn_deg > 0.5:
            draw.arc(
                bbox,
                start=cur_angle,
                end=cur_angle + drawn_deg - 1.2,
                fill=blend_color(CARD_BG, col, alpha),
                width=ring_w,
            )
        cur_angle += slice_deg

    # Center Big Counter (0% -> 73%)
    big_num = int(round(73 * p_sweep))
    f_huge = get_font(FONT_BOLD, 96)
    num_str = f"{big_num}%"
    nb = draw.textbbox((0, 0), num_str, font=f_huge)
    nw, nh = nb[2] - nb[0], nb[3] - nb[1]
    draw.text((cx - nw // 2, cy - nh // 2 - 26), num_str, font=f_huge, fill=blend_color(CARD_BG, COL_NEG, alpha))

    sub_str = "CONCERNED"
    f_csub = get_font(FONT_MONO, 22)
    sb = draw.textbbox((0, 0), sub_str, font=f_csub)
    draw.text((cx - (sb[2] - sb[0]) // 2, cy + 44), sub_str, font=f_csub, fill=blend_color(CARD_BG, TEXT_PRIMARY, alpha))

    # Donut Legend Row (2x2 grid under donut)
    leg_pos = [(145, 835), (540, 835), (145, 888), (540, 888)]
    f_dl = get_font(FONT_BOLD, 21)
    for i in range(4):
        lbl, pct, col = SURVIVAL_SLICES[i]
        lx, ly = leg_pos[i]
        draw_rounded_rect(draw, (lx, ly + 4, lx + 18, ly + 22), radius=4, fill=blend_color(CARD_BG, col, alpha))
        draw.text((lx + 28, ly), f"{pct}%  {lbl}", font=f_dl, fill=blend_color(CARD_BG, TEXT_PRIMARY, alpha))

    # Right Column: 3 Animated Stat Cards
    cards = [
        {
            "stat": "8.5x",
            "accent": COL_NEG,
            "title": "Extreme Views Skew Heavily Negative",
            "body": "17% say AI is \"extremely bad\" for society vs. just 2% who say \"extremely good\" (ABC/WaPo/Ipsos, Oct 2026).",
        },
        {
            "stat": "47%",
            "accent": COL_AMBER,
            "title": "Gen Z Skepticism Spiked Fastest",
            "body": "Nearly half of adults aged 18–29 now say AI does more harm than good — up +11 pts in one year (Gallup, May 2026).",
        },
        {
            "stat": "50 / 49",
            "accent": COL_DEM,
            "title": "Personal Use vs. Societal Trust",
            "body": "Americans split 50% good / 49% bad on personal impact — yet strong personal feelings remain 5x more negative (15% vs. 3%).",
        },
    ]

    card_x0, card_x1 = 1000, 1830
    card_h = 222
    card_gap = 35
    card_y0 = 224

    for i, c in enumerate(cards):
        pc = ease_out_cubic(seg_progress(lt, 0.8 + i * 0.7, 1.7 + i * 0.7)) * fade_out
        if pc <= 0.01:
            continue
        cy0 = card_y0 + i * (card_h + card_gap)
        shift_x = int((1.0 - pc) * 55)

        draw_rounded_rect(
            draw,
            (card_x0 + shift_x, cy0, card_x1 + shift_x, cy0 + card_h),
            radius=16,
            fill=blend_color(BG_BOT, CARD_BG, pc),
            outline=blend_color(BG_BOT, CARD_BORDER, pc),
            width=2,
        )
        # Left accent strip
        draw_rounded_rect(
            draw,
            (card_x0 + shift_x, cy0 + 22, card_x0 + shift_x + 8, cy0 + card_h - 22),
            radius=4,
            fill=blend_color(BG_BOT, c["accent"], pc),
        )

        # Big stat on left inside card
        f_stat = get_font(FONT_BOLD, 56)
        draw.text(
            (card_x0 + shift_x + 34, cy0 + 70),
            c["stat"],
            font=f_stat,
            fill=blend_color(BG_BOT, c["accent"], pc),
        )

        # Title + wrapped body on right inside card
        tx = card_x0 + shift_x + 255
        draw.text(
            (tx, cy0 + 36),
            c["title"],
            font=get_font(FONT_BOLD, 24),
            fill=blend_color(BG_BOT, TEXT_PRIMARY, pc),
        )

        # Simple word-wrap for body
        f_body = get_font(FONT_REGULAR, 20)
        words = c["body"].split()
        lines, cur = [], ""
        max_w = (card_x1 - card_x0) - 290
        for w in words:
            test = (cur + " " + w).strip()
            if draw.textbbox((0, 0), test, font=f_body)[2] <= max_w:
                cur = test
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)

        for li, line in enumerate(lines):
            draw.text(
                (tx, cy0 + 82 + li * 30),
                line,
                font=f_body,
                fill=blend_color(BG_BOT, TEXT_SECONDARY, pc),
            )

    draw_footer(draw, alpha=alpha, progress=total_p)


# ---------------------------------------------------------------------------
# Main Render Pipeline
# ---------------------------------------------------------------------------
def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    base_bg = build_base_background()

    print(f"Rendering {TOTAL_FRAMES} frames ({WIDTH}x{HEIGHT} @ {FPS}fps, {DURATION:.1f}s) -> {OUT_VIDEO}")

    container = av.open(str(OUT_VIDEO), mode="w")
    stream = container.add_stream("libx264", rate=FPS)
    stream.width = WIDTH
    stream.height = HEIGHT
    stream.pix_fmt = "yuv420p"
    stream.options = {"crf": "18", "preset": "medium"}

    # Save keyframe PNG previews for quick visual QA
    preview_times = {2.0: "scene1_title.png", 9.0: "scene2_surveys.png", 17.8: "scene3_trends.png", 25.5: "scene4_risk.png"}
    preview_frames = {int(sec * FPS): name for sec, name in preview_times.items()}

    for frame_idx in range(TOTAL_FRAMES):
        t = frame_idx / FPS
        total_p = frame_idx / max(1, TOTAL_FRAMES - 1)
        frame_img = base_bg.copy()

        if t < 4.0:
            render_scene_1(frame_img, t, total_p)
        elif t < 11.5:
            render_scene_2(frame_img, t, total_p)
        elif t < 20.0:
            render_scene_3(frame_img, t, total_p)
        else:
            render_scene_4(frame_img, t, total_p)

        if frame_idx in preview_frames:
            frame_img.save(OUT_DIR / preview_frames[frame_idx])

        video_frame = av.VideoFrame.from_image(frame_img)
        for packet in stream.encode(video_frame):
            container.mux(packet)

        if (frame_idx + 1) % 120 == 0 or frame_idx == TOTAL_FRAMES - 1:
            print(f"  Encoded {frame_idx + 1}/{TOTAL_FRAMES} frames ({100.0 * (frame_idx + 1) / TOTAL_FRAMES:.0f}%)")

    # Flush encoder
    for packet in stream.encode():
        container.mux(packet)
    container.close()

    size_mb = os.path.getsize(OUT_VIDEO) / (1024 * 1024)
    print(f"Done! Saved {OUT_VIDEO} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
