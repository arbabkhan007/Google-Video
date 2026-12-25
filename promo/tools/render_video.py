#!/usr/bin/env python3
"""Frame renderer for the 60 s cricket promo (1920x1080, 30 fps).

Everything is drawn here -- AI stills get a cinematic grade, animated Ken Burns
moves, camera shake, light flashes, particles and exact typography. Frames are
piped straight into ffmpeg (bundled with imageio-ffmpeg).

Usage:
  python promo/tools/render_video.py --preview 1.5,8.0,15.0 --out-dir promo/build/preview
  python promo/tools/render_video.py --full --video promo/build/video_silent.mp4
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import imageio_ffmpeg

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
FONTS = ASSETS / "fonts"

W, H = 1920, 1080
FPS = 30
DUR = 60.0
SRC_W, SRC_H = 2560, 1440  # cover-resized working copies of the AI stills

ANTON = str(FONTS / "Anton-Regular.ttf")
BEBAS = str(FONTS / "BebasNeue-Regular.ttf")
BARLOW = str(FONTS / "BarlowCondensed-Bold.ttf")

# ---------------------------------------------------------------- palette ----
GOLD_STOPS = [(0.00, (255, 253, 240)), (0.22, (255, 219, 120)), (0.46, (236, 176, 42)),
              (0.62, (255, 244, 196)), (0.82, (222, 158, 28)), (1.00, (176, 104, 12))]
WHITE_STOPS = [(0.0, (255, 255, 255)), (0.55, (238, 244, 250)), (1.0, (186, 199, 214))]
FALCON_STOPS = [(0.0, (255, 249, 190)), (0.3, (255, 219, 60)), (0.7, (250, 186, 0)), (1.0, (196, 128, 0))]
LION_STOPS = [(0.0, (255, 214, 190)), (0.3, (255, 128, 80)), (0.68, (222, 32, 30)), (1.0, (128, 8, 10))]
DOLPHIN_STOPS = [(0.0, (200, 255, 230)), (0.32, (110, 240, 190)), (0.66, (40, 200, 210)), (1.0, (10, 120, 190))]

TEAM_COLORS = {
    "falcon": (255, 210, 20),
    "lion": (230, 40, 34),
    "dolphin": (30, 200, 190),
}

# ------------------------------------------------------------------ scenes ---
# Each shot: (t0, t1, image, z0, z1, pan0, pan1, vertical_pan, grade)
# pan values are -1..1 across the available slack of the zoomed frame.
SHOTS = [
    # S1 -- grand opening, night stadium aerial with the red ball
    dict(t=(0.00, 3.20), img="scene1_stadium_night", z=(1.03, 1.16), pan=(-0.15, 0.10), vpan=0.0,
         grade=dict(tint=(1.02, 1.00, 1.10), warm=0.10, contrast=1.10, sat=1.14, vig=0.55)),
    dict(t=(3.20, 7.00), img="scene1_stadium_night", z=(1.30, 1.20), pan=(0.30, -0.25), vpan=0.10,
         grade=dict(tint=(1.05, 1.01, 1.05), warm=0.16, contrast=1.12, sat=1.16, vig=0.62)),
    # S2 -- tournament announcement, batsman / bowler slow motion
    dict(t=(7.00, 10.60), img="scene2_batsman_bowler", z=(1.10, 1.22), pan=(-0.10, 0.20), vpan=0.0,
         grade=dict(tint=(1.04, 1.02, 1.08), warm=0.12, contrast=1.12, sat=1.15, vig=0.60)),
    dict(t=(10.60, 14.00), img="scene2_batsman_bowler", z=(1.34, 1.24), pan=(0.35, -0.20), vpan=-0.15,
         grade=dict(tint=(1.06, 1.00, 1.04), warm=0.18, contrast=1.14, sat=1.18, vig=0.66)),
    # S3 -- Falcon Strikers (yellow / black)
    dict(t=(14.00, 18.60), img="scene3_falcon", z=(1.04, 1.20), pan=(-0.20, 0.12), vpan=0.0,
         grade=dict(tint=(1.06, 1.02, 0.96), warm=0.22, contrast=1.12, sat=1.20, vig=0.60)),
    dict(t=(18.60, 21.40), img="scene3_falcon", z=(1.28, 1.16), pan=(0.28, -0.10), vpan=0.12,
         grade=dict(tint=(1.08, 1.03, 0.92), warm=0.26, contrast=1.14, sat=1.24, vig=0.64)),
    dict(t=(21.40, 24.00), img="scene3_falcon", z=(1.46, 1.58), pan=(-0.30, 0.20), vpan=0.0,
         grade=dict(tint=(1.06, 1.02, 0.94), warm=0.20, contrast=1.16, sat=1.22, vig=0.68)),
    # S4 -- Lion Kings (red / black)
    dict(t=(24.00, 28.40), img="scene4_lion", z=(1.05, 1.22), pan=(-0.18, 0.14), vpan=0.0,
         grade=dict(tint=(1.12, 0.98, 0.96), warm=0.24, contrast=1.14, sat=1.22, vig=0.62)),
    dict(t=(28.40, 31.60), img="scene4_lion", z=(1.30, 1.18), pan=(0.30, -0.12), vpan=0.10,
         grade=dict(tint=(1.14, 0.96, 0.94), warm=0.28, contrast=1.16, sat=1.26, vig=0.66)),
    dict(t=(31.60, 34.00), img="scene4_lion", z=(1.48, 1.60), pan=(-0.25, 0.22), vpan=0.0,
         grade=dict(tint=(1.12, 0.97, 0.95), warm=0.22, contrast=1.16, sat=1.24, vig=0.68)),
    # S5 -- Dolphin Warriors (green / blue)
    dict(t=(34.00, 38.40), img="scene5_dolphin", z=(1.04, 1.20), pan=(-0.16, 0.12), vpan=0.0,
         grade=dict(tint=(0.96, 1.06, 1.08), warm=0.10, contrast=1.12, sat=1.22, vig=0.60)),
    dict(t=(38.40, 41.60), img="scene5_dolphin", z=(1.28, 1.16), pan=(0.30, -0.14), vpan=0.10,
         grade=dict(tint=(0.94, 1.08, 1.10), warm=0.08, contrast=1.14, sat=1.26, vig=0.64)),
    dict(t=(41.60, 44.00), img="scene5_dolphin", z=(1.46, 1.58), pan=(-0.28, 0.22), vpan=0.0,
         grade=dict(tint=(0.96, 1.06, 1.08), warm=0.12, contrast=1.16, sat=1.24, vig=0.68)),
    # S6 -- the ultimate battle, fast montage
    dict(t=(44.00, 46.20), img="scene6_battle", z=(1.06, 1.24), pan=(-0.20, 0.18), vpan=0.0,
         grade=dict(tint=(1.06, 1.02, 1.00), warm=0.18, contrast=1.18, sat=1.22, vig=0.64)),
    dict(t=(46.20, 48.10), img="scene2_batsman_bowler", z=(1.55, 1.44), pan=(0.40, -0.10), vpan=-0.20,
         grade=dict(tint=(1.06, 1.02, 1.02), warm=0.20, contrast=1.20, sat=1.24, vig=0.66)),
    dict(t=(48.10, 50.00), img="scene6_battle", z=(1.50, 1.62), pan=(0.32, -0.28), vpan=0.16,
         grade=dict(tint=(1.08, 1.02, 1.00), warm=0.22, contrast=1.20, sat=1.24, vig=0.68)),
    dict(t=(50.00, 53.00), img="scene1_stadium_night", z=(1.24, 1.40), pan=(-0.10, 0.30), vpan=0.10,
         grade=dict(tint=(1.04, 1.02, 1.10), warm=0.16, contrast=1.18, sat=1.24, vig=0.72)),
    # S7 -- grand finale
    dict(t=(53.00, 55.60), img="scene6_trophy_close", z=(1.06, 1.22), pan=(0.0, 0.0), vpan=-0.10,
         grade=dict(tint=(1.06, 1.02, 0.98), warm=0.28, contrast=1.12, sat=1.18, vig=0.58)),
    dict(t=(55.60, 60.00), img="scene7_trophy", z=(1.10, 1.34), pan=(0.0, 0.0), vpan=0.0,
         grade=dict(tint=(1.06, 1.02, 0.98), warm=0.26, contrast=1.12, sat=1.20, vig=0.56)),
]

# cuts that get a flash + whip blur (scene changes and a few in-scene slams)
BANDS = [
    dict(t=(52.9, 60.0), y=(30, 430), strength=0.45),
]

HARD_CUTS = [3.20, 7.00, 10.60, 14.00, 18.60, 21.40, 24.00, 28.40, 31.60, 34.00,
             38.40, 41.60, 44.00, 46.20, 48.10, 50.00, 53.00, 55.60]
BIG_HITS = [7.00, 14.00, 24.00, 34.00, 44.00, 53.00]  # accent flash colour matches

# ------------------------------------------------------------------- text ----
# y is the vertical centre of the rendered line.
TEXTS = [
    # --- Scene 1: institution + tournament title ---
    dict(text="THE EDUCATORS", font=BEBAS, size=64, fill=WHITE_STOPS, tracking=16, y=196, t=(0.55, 6.60)),
    dict(text="ABDALI CAMPUS", font=BEBAS, size=104, fill=GOLD_STOPS, tracking=20, y=284, t=(0.90, 6.60)),
    dict(rule=dict(w=760, h=5, color=(232, 190, 90)), y=352, t=(1.30, 6.60)),
    dict(text="INTER-HOUSE CRICKET", font=ANTON, size=112, fill=WHITE_STOPS, tracking=4, y=474, t=(1.75, 6.60)),
    dict(text="TOURNAMENT 2026", font=ANTON, size=132, fill=GOLD_STOPS, tracking=6, y=606, t=(2.15, 6.60)),
    dict(rule=dict(w=1180, h=3, color=(255, 236, 180)), y=690, t=(2.55, 6.60)),
    dict(text="WEDNESDAY  ·  30 DECEMBER 2026  ·  SAEED SPORTS CITY", font=BEBAS, size=46,
         fill=WHITE_STOPS, tracking=8, y=742, t=(3.30, 6.60)),
    # --- Scene 2: one ground, three teams ---
    dict(text="ONE GROUND.", font=ANTON, size=128, fill=WHITE_STOPS, tracking=4, y=830, t=(7.35, 8.35)),
    dict(text="THREE TEAMS.", font=ANTON, size=128, fill=WHITE_STOPS, tracking=4, y=830, t=(8.35, 9.30)),
    dict(text="ONE CHAMPION.", font=ANTON, size=148, fill=GOLD_STOPS, tracking=4, y=830, t=(9.30, 10.55), slam=True),
    dict(text="30 DECEMBER 2026", font=ANTON, size=104, fill=GOLD_STOPS, tracking=4, y=770, t=(10.95, 13.85), slam=True),
    dict(text="SAEED SPORTS CITY  ·  THE EDUCATORS ABDALI CAMPUS", font=BEBAS, size=44,
         fill=WHITE_STOPS, tracking=8, y=862, t=(11.35, 13.85)),
    # --- Scene 3: Falcon Strikers (yellow / black) ---
    dict(text="REPRESENTING GRADE 8", font=BEBAS, size=56, fill=WHITE_STOPS, tracking=12, y=214, t=(14.55, 17.80)),
    dict(text="CAPTAIN", font=BEBAS, size=40, fill=("solid", (255, 214, 40)), tracking=14, y=284, t=(16.30, 17.80)),
    dict(text="MUHAMMAD ARBAB KHAN", font=ANTON, size=74, fill=WHITE_STOPS, tracking=2, y=364, t=(16.30, 17.80)),
    dict(text="FALCON STRIKERS", font=ANTON, size=176, fill=FALCON_STOPS, tracking=2, y=505,
         t=(17.90, 21.35), slam=True, stroke=10),
    dict(text="FAST.  FOCUSED.  FEARLESS.", font=BEBAS, size=76, fill=WHITE_STOPS, tracking=10, y=668, t=(19.30, 24.00)),
    dict(text="FALCON STRIKERS  ·  GRADE 8", font=BEBAS, size=42, fill=("solid", (255, 220, 60)),
         tracking=10, y=900, t=(21.60, 23.95)),
    # --- Scene 4: Lion Kings (red / black) ---
    dict(text="REPRESENTING GRADES 9 & 10", font=BEBAS, size=56, fill=WHITE_STOPS, tracking=12, y=214, t=(24.55, 27.70)),
    dict(text="CAPTAIN", font=BEBAS, size=40, fill=("solid", (255, 120, 90)), tracking=14, y=284, t=(26.40, 27.70)),
    dict(text="AMER RASHEED", font=ANTON, size=74, fill=WHITE_STOPS, tracking=2, y=364, t=(26.40, 27.70)),
    dict(text="LION KINGS", font=ANTON, size=176, fill=LION_STOPS, tracking=4, y=505,
         t=(27.80, 31.55), slam=True, stroke=10),
    dict(text="COURAGE.  STRENGTH.  CONQUEST.", font=BEBAS, size=72, fill=WHITE_STOPS, tracking=10, y=668, t=(29.40, 34.00)),
    dict(text="LION KINGS  ·  GRADES 9 & 10", font=BEBAS, size=42, fill=("solid", (255, 110, 90)),
         tracking=10, y=900, t=(31.75, 33.95)),
    # --- Scene 5: Dolphin Warriors (green / blue) ---
    dict(text="REPRESENTING GRADE 7", font=BEBAS, size=56, fill=WHITE_STOPS, tracking=12, y=214, t=(34.55, 37.70)),
    dict(text="CAPTAIN", font=BEBAS, size=40, fill=("solid", (120, 245, 205)), tracking=14, y=284, t=(36.20, 37.70)),
    dict(text="RASHID ASHIQ", font=ANTON, size=74, fill=WHITE_STOPS, tracking=2, y=364, t=(36.20, 37.70)),
    dict(text="DOLPHIN WARRIORS", font=ANTON, size=164, fill=DOLPHIN_STOPS, tracking=2, y=505,
         t=(37.80, 41.55), slam=True, stroke=10),
    dict(text="UNITED IN SPIRIT.  POWERFUL IN ACTION.", font=BEBAS, size=64, fill=WHITE_STOPS,
         tracking=8, y=668, t=(39.40, 44.00)),
    dict(text="DOLPHIN WARRIORS  ·  GRADE 7", font=BEBAS, size=42, fill=("solid", (110, 240, 205)),
         tracking=10, y=900, t=(41.75, 43.95)),
    # --- Scene 6: the ultimate battle ---
    dict(text="EVERY RUN MATTERS.", font=ANTON, size=118, fill=WHITE_STOPS, tracking=4, y=860, t=(44.55, 46.15)),
    dict(text="EVERY WICKET COUNTS.", font=ANTON, size=118, fill=WHITE_STOPS, tracking=4, y=860, t=(46.30, 48.05)),
    dict(text="GLORY AWAITS.", font=ANTON, size=126, fill=GOLD_STOPS, tracking=4, y=860, t=(48.20, 49.85), slam=True),
    dict(text="WHO WILL RULE THE PITCH?", font=ANTON, size=132, fill=GOLD_STOPS, tracking=2, y=830,
         t=(50.10, 53.00), slam=True, stroke=8),
    # --- Scene 7: grand finale ---
    dict(text="THE EDUCATORS ABDALI CAMPUS", font=BEBAS, size=54, fill=WHITE_STOPS, tracking=12, y=132, t=(53.55, 60.00)),
    dict(text="INTER-HOUSE CRICKET TOURNAMENT 2026", font=BEBAS, size=82, fill=GOLD_STOPS, tracking=6, y=208, t=(54.15, 60.00)),
    dict(rule=dict(w=1180, h=4, color=(236, 196, 100)), y=266, t=(54.55, 60.00)),
    dict(text="WEDNESDAY, 30 DECEMBER 2026  ·  SAEED SPORTS CITY", font=BEBAS, size=50,
         fill=WHITE_STOPS, tracking=8, y=326, t=(55.20, 60.00)),
    dict(text="LET THE GAME BEGIN!", font=ANTON, size=152, fill=GOLD_STOPS, tracking=2, y=846,
         t=(57.05, 60.00), slam=True, stroke=10, pulse=True),
]


# --------------------------------------------------------------- utilities ---
def ease_out_cubic(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_in_out(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * x)


def cover_resize(img: Image.Image, w: int, h: int) -> Image.Image:
    sw, sh = img.size
    scale = max(w / sw, h / sh)
    img = img.resize((int(round(sw * scale)), int(round(sh * scale))), Image.LANCZOS)
    left = (img.width - w) // 2
    top = (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))


def gradient(stops, size) -> Image.Image:
    w, h = size
    col = np.zeros((h, 1, 3), dtype=np.float32)
    pos = np.linspace(0.0, 1.0, h)
    for i in range(len(stops) - 1):
        p0, c0 = stops[i]
        p1, c1 = stops[i + 1]
        m = (pos >= p0) & (pos <= p1)
        if not np.any(m):
            continue
        u = (pos[m] - p0) / max(p1 - p0, 1e-6)
        for ch in range(3):
            col[m, 0, ch] = c0[ch] + (c1[ch] - c0[ch]) * u
    col = np.repeat(col, w, axis=1)
    return Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB")


def measure(text: str, font: ImageFont.FreeTypeFont, tracking: float) -> float:
    if not text:
        return 0.0
    return sum(font.getlength(ch) for ch in text) + tracking * (len(text) - 1)


def draw_tracked(img: Image.Image, xy, text: str, font, tracking: float, **kw) -> None:
    d = ImageDraw.Draw(img)
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=font, **kw)
        x += font.getlength(ch) + tracking


def make_text_layer(spec: dict) -> Image.Image:
    font = ImageFont.truetype(spec["font"], spec["size"])
    tracking = spec.get("tracking", 0)
    text = spec["text"]
    pad = int(spec["size"] * 0.62) + 24
    tw = int(math.ceil(measure(text, font, tracking)))
    asc, desc = font.getmetrics()
    th = asc + desc
    img = Image.new("L", (tw + pad * 2, th + pad * 2), 0)
    stroke = spec.get("stroke", 0)
    if stroke:
        draw_tracked(img, (pad, pad), text, font, tracking, fill=255, stroke_width=stroke, stroke_fill=255)
    draw_tracked(img, (pad, pad), text, font, tracking, fill=255)
    mask_all = img
    mask_fill = Image.new("L", img.size, 0)
    draw_tracked(mask_fill, (pad, pad), text, font, tracking, fill=255)

    fill_spec = spec["fill"]
    if isinstance(fill_spec, tuple) and fill_spec[0] == "solid":
        fill_img = Image.new("RGB", img.size, fill_spec[1])
    else:
        fill_img = gradient(fill_spec, img.size)

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.paste(fill_img, (0, 0), mask_fill)

    if stroke:
        stroke_layer = Image.new("RGBA", img.size, (8, 6, 4, 235))
        inv = Image.eval(mask_fill, lambda v: 255 - v)
        stroke_mask = Image.composite(mask_all, Image.new("L", img.size, 0), inv)
        layer.paste(stroke_layer, (0, 0), stroke_mask)

    # glow / drop shadow
    glow = mask_all.filter(ImageFilter.GaussianBlur(max(6, spec["size"] * 0.075)))
    glow_rgba = Image.new("RGBA", img.size, (0, 0, 0, 0))
    glow_col = spec.get("glow", (255, 210, 120))
    glow_alpha = glow.point(lambda v: int(v * 0.55))
    glow_layer = Image.new("RGBA", img.size, glow_col + (255,))
    glow_rgba.paste(glow_layer, (0, 0), glow_alpha)
    shadow = mask_all.filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * 0.85))
    shadow_layer = Image.new("RGBA", img.size, (0, 0, 0, 255))
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(glow_rgba)
    out.paste(shadow_layer, (3, 6), shadow)
    out.alpha_composite(layer)

    # specular sheen across the upper third of the glyphs
    sheen = np.zeros((img.height, 1), dtype=np.float32)
    yy = np.linspace(0, 1, img.height)
    sheen[:, 0] = np.clip(1.0 - np.abs(yy - 0.30) / 0.26, 0, 1) * 0.30
    sheen_img = Image.fromarray((np.repeat(sheen, img.width, axis=1) * 255).astype(np.uint8), "L")
    sheen_mask = Image.composite(sheen_img, Image.new("L", img.size, 0), mask_fill)
    out.paste(Image.new("RGBA", img.size, (255, 255, 255, 255)), (0, 0), sheen_mask)
    return out


def make_rule_layer(spec: dict) -> Image.Image:
    pad = 24
    w, h = spec["w"], spec["h"]
    img = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([pad, pad, pad + w, pad + h - 1], fill=spec["color"] + (255,))
    glow = img.filter(ImageFilter.GaussianBlur(7))
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    out.alpha_composite(glow)
    out.alpha_composite(img)
    return out


# --------------------------------------------------------------- particles ---
def build_particles(count: int = 170, seed: int = 11):
    rng = np.random.default_rng(seed)
    p = dict(
        x=rng.uniform(0, W, count), y=rng.uniform(-200, H, count),
        vy=rng.uniform(40, 150, count), vx=rng.uniform(-22, 22, count),
        size=rng.uniform(2, 6, count), spin=rng.uniform(0, 6.28, count),
        colour=rng.integers(0, 4, count),
    )
    return p


CONFETTI_COLOURS = [(255, 208, 64), (255, 255, 255), (255, 138, 42), (120, 230, 200)]


def draw_particles(frame: Image.Image, t: float, intensity: float) -> None:
    if intensity <= 0.01:
        return
    p = PARTICLES
    d = ImageDraw.Draw(frame, "RGBA")
    for i in range(len(p["x"])):
        y = (p["y"][i] + p["vy"][i] * t) % (H + 260) - 130
        x = (p["x"][i] + p["vx"][i] * t + 26 * math.sin(t * 1.3 + p["spin"][i])) % (W + 60) - 30
        s = p["size"][i]
        a = int(210 * intensity * (0.45 + 0.55 * abs(math.sin(t * 2.0 + p["spin"][i]))))
        col = CONFETTI_COLOURS[p["colour"][i]]
        d.rectangle([x, y, x + s * 1.7, y + s], fill=col + (a,))


# -------------------------------------------------------------- background ---
def load_sources() -> dict[str, Image.Image]:
    out = {}
    for name in {s["img"] for s in SHOTS}:
        path = ASSETS / f"{name}.jpg"
        img = Image.open(path).convert("RGB")
        out[name] = cover_resize(img, SRC_W, SRC_H)
    return out


def shot_at(t: float):
    for s in SHOTS:
        if s["t"][0] <= t < s["t"][1]:
            return s
    return SHOTS[-1]


def frame_background(sources, t: float) -> np.ndarray:
    shot = shot_at(t)
    t0, t1 = shot["t"]
    u = ease_in_out((t - t0) / max(t1 - t0, 1e-6))
    z = shot["z"][0] + (shot["z"][1] - shot["z"][0]) * u
    pan = shot["pan"][0] + (shot["pan"][1] - shot["pan"][0]) * u
    vpan = shot["vpan"]
    src = sources[shot["img"]]

    # subtle handheld drift
    shake_amp = 3.0
    sx = shake_amp * math.sin(t * 5.3) + shake_amp * 0.6 * math.sin(t * 11.7)
    sy = shake_amp * 0.8 * math.cos(t * 4.1) + shake_amp * 0.5 * math.sin(t * 9.3)

    cw, ch = SRC_W / z, SRC_H / z
    slack_x = (SRC_W - cw) / 2
    slack_y = (SRC_H - ch) / 2
    cx = SRC_W / 2 + pan * slack_x + sx
    cy = SRC_H / 2 + vpan * slack_y + sy
    left = min(max(cx - cw / 2, 0), SRC_W - cw)
    top = min(max(cy - ch / 2, 0), SRC_H - ch)
    crop = src.crop((int(left), int(top), int(left + cw), int(top + ch)))
    base = crop.resize((W, H), Image.BICUBIC)
    arr = np.asarray(base, dtype=np.float32)

    g = shot["grade"]
    c = g["contrast"]
    arr -= 128.0
    arr *= c
    arr += 128.0
    lum = arr.mean(axis=2, keepdims=True)
    arr -= lum
    arr *= g["sat"]
    arr += lum
    arr *= np.asarray(g["tint"], dtype=np.float32)
    warm = g["warm"]
    if warm:
        arr[..., 0] += 16.0 * warm
        arr[..., 2] -= 12.0 * warm
    # filmic shadow lift (linear stand-in for an exponential curve)
    arr += 6.0 * np.clip(1.0 - arr * (1.0 / 60.0), 0.0, 1.0)
    np.clip(arr, 0, 255, out=arr)
    arr *= SCRIM
    for band in BANDS:
        if band["t"][0] <= t < band["t"][1]:
            arr *= band_curve(band, t)
    return arr


def band_curve(band, t: float) -> np.ndarray:
    y0, y1 = band["y"]
    u = np.clip((_yy_full - y0) / 130.0, 0, 1) * np.clip((y1 - _yy_full) / 130.0, 0, 1)
    u = np.sin(u * np.pi / 2) ** 1.2
    m = (1.0 - band["strength"] * u).reshape(H, 1, 1)
    return m.astype(np.float32)


def apply_vignette_and_grain(arr: np.ndarray, t: float, strength: float) -> np.ndarray:
    arr = arr * VIGNETTE_GAIN * (1.0 - strength)
    arr = arr + VIGNETTE_TINT * strength
    idx = int(t * FPS) % len(GRAIN)
    arr = arr + GRAIN[idx]
    return np.clip(arr, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ overlay --
def apply_cut_effects(frame: Image.Image, t: float) -> Image.Image:
    for c in HARD_CUTS:
        d = abs(t - c)
        if d < 0.20:
            k = max(0.0, 1.0 - d / 0.20)
            if c in BIG_HITS:
                col = (255, 248, 232)
                amt = 0.72 * k ** 1.6
            else:
                col = (255, 255, 255)
                amt = 0.45 * k ** 2
            if amt > 0.01:
                flash = Image.new("RGB", frame.size, col)
                frame = Image.blend(frame.convert("RGB"), flash, min(amt, 0.85))
            if d < 0.13:
                r = 10.0 * (1 - d / 0.13)
                frame = frame.filter(ImageFilter.GaussianBlur(r * 0.6))
    return frame


def overlay_light_sweep(frame: Image.Image, t: float) -> Image.Image:
    """Slow anamorphic light streak drifting across the frame for extra gloss."""
    cyc = (t % 9.5) / 9.5
    qw, qh = W // 6, H // 6
    x = (-400 + cyc * (W + 800)) / 6
    layer = Image.new("RGBA", (qw, qh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.polygon([(x, 0), (x + 30, 0), (x + 80, qh), (x + 36, qh)], fill=(255, 236, 200, 26))
    layer = layer.filter(ImageFilter.GaussianBlur(10)).resize(frame.size, Image.BILINEAR)
    return Image.alpha_composite(frame.convert("RGBA"), layer).convert("RGB")


def render_text_layers() -> None:
    global TEXT_LAYERS
    TEXT_LAYERS = []
    for spec in TEXTS:
        if "rule" in spec:
            layer = make_rule_layer(spec["rule"])
            width = spec["rule"]["w"]
        else:
            layer = make_text_layer(spec)
            width = None
        TEXT_LAYERS.append(dict(spec=spec, layer=layer, width=width))


def composite_texts(frame: Image.Image, t: float) -> Image.Image:
    for item in TEXT_LAYERS:
        spec = item["spec"]
        t_in, t_out = spec["t"]
        if t < t_in or t > t_out:
            continue
        layer = item["layer"]
        in_dur = 0.42
        out_dur = 0.38
        u = (t - t_in) / in_dur
        alpha = ease_out_cubic(u) if u < 1 else 1.0
        offset_y = (1 - ease_out_cubic(min(u, 1.0))) * 46
        if spec.get("slam"):
            alpha = min(1.0, max(0.0, (t - t_in) / 0.10))
            offset_y = 0.0
        remaining = t_out - t
        if remaining < out_dur:
            k = max(remaining, 0) / out_dur
            alpha *= k ** 0.8
            offset_y -= (1 - k) * 26
        if spec.get("pulse"):
            alpha *= 0.90 + 0.10 * math.sin((t - t_in) * 6.0)
        if alpha <= 0.01:
            continue

        # rule grows out from the centre
        if "rule" in spec:
            uw = (t - t_in) / 0.45
            if uw < 1:
                full = layer.width
                cut_w = max(2, int(full * ease_out_cubic(uw)))
                x0 = (full - cut_w) // 2
                layer = layer.crop((x0, 0, x0 + cut_w, layer.height))
                px = W // 2 - cut_w // 2
            else:
                px = W // 2 - layer.width // 2
            py = int(spec["y"] - layer.height / 2 + offset_y)
        else:
            px = W // 2 - layer.width // 2
            py = int(spec["y"] - layer.height / 2 + offset_y)

        if alpha < 0.999:
            arr = np.asarray(layer).copy()
            arr[..., 3] = (arr[..., 3].astype(np.float32) * alpha).astype(np.uint8)
            layer = Image.fromarray(arr, "RGBA")
        frame.paste(layer, (px, py), layer)
    return frame


# --------------------------------------------------------------- module init -
PARTICLES = build_particles()
_yy, _xx = np.mgrid[0:H, 0:W].astype(np.float32)
_r = np.sqrt((( _xx - W / 2) / (W / 2)) ** 2 + ((_yy - H / 2) / (H / 2)) ** 2) / 1.414
VIGNETTE_GAIN = (1.0 - 0.62 * np.clip(_r, 0, 1) ** 2.1)[..., None].astype(np.float32)
_yy_full = np.arange(H, dtype=np.float32)[:, None]
_yv = np.linspace(0.0, 1.0, H, dtype=np.float32)
_top = 0.74 + 0.26 * np.clip(_yv / 0.20, 0, 1) ** 0.8
_bot = 1.0 - 0.36 * np.clip((_yv - 0.52) / 0.48, 0, 1) ** 1.3
SCRIM = np.minimum(_top, _bot)[:, None, None].astype(np.float32)
VIG_MASK = {v: ((1.0 - v) + v * VIGNETTE_GAIN).astype(np.float32) for v in (0.45, 0.55)}
VIGNETTE_TINT = np.zeros((H, W, 3), dtype=np.float32)
GRAIN = []
_g = np.random.default_rng(23)
for _ in range(6):
    n = _g.normal(0, 1.35, (H, W, 1)).astype(np.float32)
    GRAIN.append(np.repeat(n, 3, axis=2))
del _yy, _xx, _r


def render_frame(sources, t: float) -> Image.Image:
    arr = frame_background(sources, t)
    frame = Image.fromarray(arr.astype(np.uint8), "RGB")

    frame = apply_cut_effects(frame, t)
    particle_amt = 0.0
    if 53.0 <= t:
        particle_amt = min(1.0, (t - 53.0) / 1.5)
    if 44.0 <= t < 53.0:
        particle_amt = 0.35
    draw_particles(frame, t, particle_amt)

    frame = frame.convert("RGBA")
    frame = composite_texts(frame, t)
    frame = frame.convert("RGB")
    frame = overlay_light_sweep(frame, t)

    arr = np.asarray(frame, dtype=np.float32)
    vig = 0.55 if shot_at(t)["grade"]["vig"] >= 0.6 else 0.45
    arr *= VIG_MASK[vig]
    idx = int(t * FPS) % len(GRAIN)
    arr += GRAIN[idx]
    np.clip(arr, 0, 255, out=arr)
    return Image.fromarray(arr.astype(np.uint8), "RGB")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", default=None, help="comma separated timestamps")
    ap.add_argument("--out-dir", default=str(ROOT / "build" / "preview"))
    ap.add_argument("--full", action="store_true")
    ap.add_argument("--video", default=str(ROOT / "build" / "video_silent.mp4"))
    ap.add_argument("--start", type=float, default=0.0)
    ap.add_argument("--end", type=float, default=DUR)
    ap.add_argument("--sheet", default=None, help="write a contact sheet of previews")
    args = ap.parse_args()

    sources = load_sources()
    render_text_layers()

    if args.preview:
        out_dir = Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        thumbs = []
        for chunk in args.preview.split(","):
            t = float(chunk)
            img = render_frame(sources, t)
            p = out_dir / f"frame_{t:05.2f}.jpg"
            img.save(p, quality=92)
            print(p)
            thumbs.append((t, img))
        if args.sheet:
            cols = 3
            tw, th = 640, 360
            rows = (len(thumbs) + cols - 1) // cols
            sheet = Image.new("RGB", (cols * tw, rows * th), (12, 12, 14))
            for i, (t, img) in enumerate(thumbs):
                sheet.paste(img.resize((tw, th), Image.LANCZOS), ((i % cols) * tw, (i // cols) * th))
            sheet.save(args.sheet, quality=90)
            print(args.sheet)
        return 0

    if args.full:
        out = Path(args.video)
        out.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        cmd = [ffmpeg, "-y", "-v", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "19", "-tune", "film",
               "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
               "-color_trc", "bt709", "-movflags", "+faststart", str(out)]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        n0, n1 = int(round(args.start * FPS)), int(round(args.end * FPS))
        for i in range(n0, n1):
            t = i / FPS
            frame = render_frame(sources, t)
            proc.stdin.write(frame.tobytes())
            if (i - n0) % 90 == 0:
                print(f"frame {i}/{n1} ({t:5.2f}s)", flush=True)
        proc.stdin.close()
        rc = proc.wait()
        print(f"encoded {out} rc={rc}")
        return rc
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
