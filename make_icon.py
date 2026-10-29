#!/usr/bin/env python3
"""Generate ambient_vlm_music.png icon."""
from PIL import Image, ImageDraw, ImageFilter

SIZE = 256
cx, cy = SIZE // 2, SIZE // 2

# ── Layer 1: background ──────────────────────────────────────────────────────
base = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
bd = ImageDraw.Draw(base)
bd.rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=46, fill=(11, 11, 24, 255))

# Subtle centre radial glow in background
bg_glow = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
bgd = ImageDraw.Draw(bg_glow)
for r in range(100, 0, -8):
    a = int(22 * (1 - r / 100))
    bgd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(35, 25, 75, a))
bg_glow = bg_glow.filter(ImageFilter.GaussianBlur(14))
base = Image.alpha_composite(base, bg_glow)

# ── Layer 2: sound-wave arcs (centred, )) and (( shapes) ────────────────────
# PIL arc angles: 0°=3 o'clock, 90°=6 o'clock, 180°=9 o'clock, 270°=12 o'clock
# Right arc: clockwise 300→60 passes through 0° (right side)
# Left arc:  clockwise 120→240 passes through 180° (left side)
WAVE_BLUE = (85, 128, 255)
wave_specs = [
    # (rx, ry, alpha, line_width)
    (74, 50, 75,  3),   # outermost — faintest
    (56, 38, 145, 4),   # middle
    (38, 26, 220, 5),   # innermost — brightest
]

waves = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
wd = ImageDraw.Draw(waves)
for rx, ry, alpha, lw in wave_specs:
    col = WAVE_BLUE + (alpha,)
    bbox = [cx - rx, cy - ry, cx + rx, cy + ry]
    wd.arc(bbox, start=300, end=60,  fill=col, width=lw)  # right: )
    wd.arc(bbox, start=120, end=240, fill=col, width=lw)  # left:  (

# Glow pass on waves only
wave_glow = waves.filter(ImageFilter.GaussianBlur(5))
waves = Image.alpha_composite(wave_glow, waves)

base = Image.alpha_composite(base, waves)

# ── Layer 3: centre "speaker-eye" circles ────────────────────────────────────
bd = ImageDraw.Draw(base)
# Shadow ring
bd.ellipse([cx - 30, cy - 30, cx + 30, cy + 30], fill=(15, 15, 40, 255))
# Outer ring
bd.ellipse([cx - 27, cy - 27, cx + 27, cy + 27],
           fill=(30, 40, 110, 255), outline=(85, 128, 255, 200), width=3)
# Mid ring
bd.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=(55, 82, 185, 255))
# Bright inner ring
bd.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=(85, 128, 255, 255))
# Gold iris / clapper dot
bd.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=(255, 200, 65, 255))

# Tiny specular highlight
bd.ellipse([cx - 8, cy - 9, cx - 4, cy - 6], fill=(255, 255, 255, 140))

# ── Layer 4: knuckle dots (hint at hand tracking) ────────────────────────────
dot_y = cy + 66
for dx in (cx - 22, cx - 8, cx + 8, cx + 22):
    bd.ellipse([dx - 4, dot_y - 4, dx + 4, dot_y + 4],
               fill=(85, 128, 255, 140))
bd.line([(cx - 26, dot_y), (cx + 26, dot_y)],
        fill=(85, 128, 255, 60), width=2)

# ── Final: clip to rounded-rect badge shape ───────────────────────────────────
mask = Image.new("L", (SIZE, SIZE), 0)
ImageDraw.Draw(mask).rounded_rectangle([0, 0, SIZE - 1, SIZE - 1], radius=46, fill=255)
base.putalpha(mask)

import os
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ambient_vlm_music.png")
base.save(out)
print(f"Saved {out}")
