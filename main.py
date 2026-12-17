#!/usr/bin/env python3
"""
Deny Everything: The Cat on the Keyboard
Make.fun one-image entry, drawn procedurally with the Python standard library only.

Strategy
--------
The gag has to land at thumbnail size in a single frame, so the composition is
built around three oversized, instantly readable beats, in reading order:
  1. FACE  - a huge orange cat head turned straight to the viewer: wide white
             eyes with pupils darting sideways, raised brows, tiny "o" mouth.
             That is the denial; no caption is needed.
  2. PAWS  - one front paw is raised beside the face, palm out ("not me!"),
             while the OTHER paw is still planted on a glowing, depressed
             keyboard key in the foreground. The contradiction is the joke.
  3. PROOF - behind the cat a bright monitor shows rows of keyboard-mash
             gibberish ("asdfghjkl;;;;" ...), the evidence it is denying.
Supporting cues: sweat drops, a tail curled into a question-mark hook,
radiating "press" lines around the guilty key, thick dark outlines and a
warm-orange-on-teal palette so every silhouette survives shrinking.

Design choices considered and rejected
--------------------------------------
- A speech bubble / caption ("wasn't me!"): rejected - the brief says text
  blocks do not fit this bounty, and the face + raised paw say it better.
- Multi-panel before/after: rejected - one frame only; the caught-in-the-act
  instant is funnier than a sequence.
- Photoreal / painterly rendering: rejected - impossible to keep readable at
  thumbnail size with a stdlib rasterizer; bold flat shapes with heavy
  outlines read far better small.
- Cat seen from behind facing the screen: rejected - hides the expression,
  which is the top judging criterion after the story beat.
- Both paws on the keyboard: rejected - loses the "denying" gesture; one paw
  up + one paw guilty is the whole comedy contrast.
- Detailed room / desk clutter: rejected - competes with the cat at small
  size; only monitor, desk band and keyboard are kept.

Implementation notes
--------------------
No PIL / numpy: the grading sandbox is stdlib-only, so this file carries its
own tiny rasterizer (signed-distance anti-aliased ellipses, rounded rects,
capsules and polygons) and its own PNG encoder (zlib + struct). Everything is
fixed constants - no randomness, no network - so the output is byte-identical
on every run. Canvas is 1024x1024, well under the 1 MiB gate.
"""

import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- palette ---
INK = (38, 26, 32)          # warm near-black outline
BG_TOP = (18, 52, 66)       # deep teal
BG_BOT = (10, 30, 44)
GLOW = (255, 196, 110)      # warm halo behind the monitor
SCREEN = (214, 240, 232)    # pale mint screen
SCREEN_BAR = (140, 196, 188)
GIB = (38, 92, 104)         # gibberish ink on screen
DESK = (112, 66, 44)
DESK_DARK = (84, 46, 30)
KB_BODY = (52, 48, 66)      # keyboard chassis
KEY = (238, 230, 214)       # cream keycaps
KEY_ALT = (196, 200, 214)
KEY_HOT = (255, 176, 48)    # the guilty, glowing key
FUR = (244, 140, 52)        # orange cat
FUR_DARK = (206, 100, 34)   # stripes / shading
CREAM = (255, 238, 214)     # muzzle, belly, paw
PINK = (244, 130, 148)      # nose, inner ear, toe beans
EYE_W = (255, 252, 244)
PUPIL = (30, 22, 26)
SWEAT = (120, 205, 240)
BLUSH = (248, 150, 120)

canvas = bytearray(W * H * 3)


def _blend(x, y, color, cov):
    if cov <= 0.0:
        return
    if cov > 1.0:
        cov = 1.0
    i = (y * W + x) * 3
    inv = 1.0 - cov
    canvas[i] = int(canvas[i] * inv + color[0] * cov + 0.5)
    canvas[i + 1] = int(canvas[i + 1] * inv + color[1] * cov + 0.5)
    canvas[i + 2] = int(canvas[i + 2] * inv + color[2] * cov + 0.5)


def _clamp01(v):
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else v)


# ------------------------------------------------------------- primitives ---
def fill_ellipse(cx, cy, rx, ry, color, alpha=1.0):
    x0 = max(0, int(cx - rx - 2)); x1 = min(W - 1, int(cx + rx + 2))
    y0 = max(0, int(cy - ry - 2)); y1 = min(H - 1, int(cy + ry + 2))
    scale = min(rx, ry)
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        for x in range(x0, x1 + 1):
            dx = (x - cx) / rx
            d = math.sqrt(dx * dx + dy * dy)
            cov = _clamp01(0.5 - (d - 1.0) * scale) * alpha
            if cov:
                _blend(x, y, color, cov)


def outlined_ellipse(cx, cy, rx, ry, color, outline=INK, ow=10, alpha=1.0):
    fill_ellipse(cx, cy, rx + ow, ry + ow, outline, alpha)
    fill_ellipse(cx, cy, rx, ry, color, alpha)


def fill_rrect(x0, y0, x1, y1, r, color, alpha=1.0):
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    hx, hy = (x1 - x0) / 2.0 - r, (y1 - y0) / 2.0 - r
    for y in range(max(0, int(y0) - 2), min(H - 1, int(y1) + 2) + 1):
        qy = abs(y - cy) - hy
        for x in range(max(0, int(x0) - 2), min(W - 1, int(x1) + 2) + 1):
            qx = abs(x - cx) - hx
            ax, ay = max(qx, 0.0), max(qy, 0.0)
            dist = math.sqrt(ax * ax + ay * ay) + min(max(qx, qy), 0.0) - r
            cov = _clamp01(0.5 - dist) * alpha
            if cov:
                _blend(x, y, color, cov)


def _seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    wx, wy = px - ax, py - ay
    vv = vx * vx + vy * vy
    t = 0.0 if vv == 0 else max(0.0, min(1.0, (wx * vx + wy * vy) / vv))
    dx, dy = wx - t * vx, wy - t * vy
    return math.sqrt(dx * dx + dy * dy)


def capsule(ax, ay, bx, by, r, color, alpha=1.0):
    x0 = max(0, int(min(ax, bx) - r - 2)); x1 = min(W - 1, int(max(ax, bx) + r + 2))
    y0 = max(0, int(min(ay, by) - r - 2)); y1 = min(H - 1, int(max(ay, by) + r + 2))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            cov = _clamp01(0.5 - (_seg_dist(x, y, ax, ay, bx, by) - r)) * alpha
            if cov:
                _blend(x, y, color, cov)


def outlined_capsule(ax, ay, bx, by, r, color, ow=9):
    capsule(ax, ay, bx, by, r + ow, INK)
    capsule(ax, ay, bx, by, r, color)


def polyline(points, r, color, alpha=1.0):
    for (ax, ay), (bx, by) in zip(points, points[1:]):
        capsule(ax, ay, bx, by, r, color, alpha)


def outlined_polyline(points, r, color, ow=9):
    polyline(points, r + ow, INK)
    polyline(points, r, color)


def fill_poly(points, color, alpha=1.0):
    xs = [p[0] for p in points]; ys = [p[1] for p in points]
    x0 = max(0, int(min(xs)) - 2); x1 = min(W - 1, int(max(xs)) + 2)
    y0 = max(0, int(min(ys)) - 2); y1 = min(H - 1, int(max(ys)) + 2)
    n = len(points)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            inside = False
            dmin = 1e9
            for i in range(n):
                ax, ay = points[i]
                bx, by = points[(i + 1) % n]
                d = _seg_dist(x, y, ax, ay, bx, by)
                if d < dmin:
                    dmin = d
                if (ay > y) != (by > y):
                    if x < (bx - ax) * (y - ay) / (by - ay) + ax:
                        inside = not inside
            dist = -dmin if inside else dmin
            cov = _clamp01(0.5 - dist) * alpha
            if cov:
                _blend(x, y, color, cov)


def outlined_poly(points, color, ow=9):
    # Cheap thick outline: stroke the closed path, then fill.
    closed = points + [points[0]]
    polyline(closed, ow, INK)
    fill_poly(points, color)


def arc_points(cx, cy, rx, ry, a0, a1, steps=24):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
             cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
            for i in range(steps + 1)]


def bezier(p0, p1, p2, p3, steps=28):
    pts = []
    for i in range(steps + 1):
        t = i / steps; u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


# ------------------------------------------------------- tiny pixel font ----
# 5x7 glyphs, only for the gibberish the cat "typed" on the monitor.
FONT = {
    'a': ("01110", "00001", "01111", "10001", "10001", "10011", "01101"),
    's': ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    'd': ("00001", "00001", "01101", "10011", "10001", "10001", "01111"),
    'f': ("00111", "01000", "01000", "11110", "01000", "01000", "01000"),
    'g': ("01110", "10001", "10001", "01111", "00001", "10001", "01110"),
    'h': ("10000", "10000", "10110", "11001", "10001", "10001", "10001"),
    'j': ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    'k': ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    'l': ("11000", "01000", "01000", "01000", "01000", "01000", "11100"),
    'q': ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    'w': ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    'e': ("01110", "10001", "10000", "11110", "10000", "10001", "01110"),
    'r': ("10110", "11001", "10000", "10000", "10000", "10000", "10000"),
    't': ("01000", "01000", "11100", "01000", "01000", "01001", "00110"),
    'y': ("10001", "10001", "10001", "01111", "00001", "10001", "01110"),
    'u': ("10001", "10001", "10001", "10001", "10001", "10011", "01101"),
    'i': ("01110", "00100", "00000", "01100", "00100", "00100", "01110"),
    'o': ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    'p': ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    'z': ("11111", "00010", "00100", "01000", "10000", "10000", "11111"),
    'x': ("10001", "01010", "00100", "00100", "00100", "01010", "10001"),
    'c': ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    'v': ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    'b': ("10000", "10000", "10110", "11001", "10001", "10001", "11110"),
    'n': ("10000", "10000", "10110", "11001", "10001", "10001", "10001"),
    'm': ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    ';': ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    ',': ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    '[': ("00111", "00100", "00100", "00100", "00100", "00100", "00111"),
    ']': ("11100", "00100", "00100", "00100", "00100", "00100", "11100"),
    ' ': ("00000",) * 7,
}


def draw_text(x, y, text, scale, color):
    cx = x
    for ch in text:
        glyph = FONT.get(ch)
        if glyph:
            for row, line in enumerate(glyph):
                for col, bit in enumerate(line):
                    if bit == '1':
                        fill_rrect(cx + col * scale, y + row * scale,
                                   cx + (col + 1) * scale, y + (row + 1) * scale,
                                   0, color)
        cx += 6 * scale


# ------------------------------------------------------------------ scene ---
def draw_background():
    for y in range(H):
        t = y / (H - 1)
        r = int(BG_TOP[0] + (BG_BOT[0] - BG_TOP[0]) * t)
        g = int(BG_TOP[1] + (BG_BOT[1] - BG_TOP[1]) * t)
        b = int(BG_TOP[2] + (BG_BOT[2] - BG_TOP[2]) * t)
        row = bytes((r, g, b)) * W
        canvas[y * W * 3:(y + 1) * W * 3] = row
    # Warm halo so the monitor + cat pop off the teal.
    for i in range(14):
        fill_ellipse(512, 400, 580 - i * 20, 486 - i * 17, GLOW, alpha=0.026)


def draw_monitor():
    # Stand + neck (mostly hidden behind cat / keyboard).
    fill_rrect(462, 560, 562, 700, 10, INK)
    fill_rrect(372, 688, 652, 716, 12, INK)
    # Bezel, then screen.
    fill_rrect(96, 56, 928, 584, 34, INK)
    fill_rrect(122, 82, 902, 558, 22, SCREEN)
    # Title bar with three dots.
    fill_rrect(122, 82, 902, 128, 22, SCREEN_BAR)
    fill_rrect(122, 106, 902, 128, 2, SCREEN_BAR)
    for i, c in enumerate(((240, 110, 100), (250, 196, 80), (110, 205, 140))):
        fill_ellipse(158 + i * 42, 105, 13, 13, c)
    # The evidence: rows of keyboard-mash gibberish. The cat's head covers the
    # middle of the lower rows, which is fine - the top rows tell the story
    # and the visible fragments at the sides keep the screen "alive".
    lines = [
        "asdfghjkl;;;;asdfgh",
        "qwertyuiop[]qwerty",
        "zxcvbnm,,,,,zxcvbn",
        "asdf asdf asdf asdf",
        "hjkl hjkl;;;;hjkl;",
    ]
    for i, line in enumerate(lines):
        draw_text(158, 152 + i * 62, line, 6, GIB)
    # Blinking-cursor block after the last visible fragment.
    fill_rrect(806, 452, 836, 492, 3, GIB)


def draw_desk():
    fill_poly([(0, 742), (W, 742), (W, H), (0, H)], DESK)
    capsule(0, 742, W, 742, 5, DESK_DARK)
    # A few wood-grain streaks, kept subtle.
    for (x0, y0, x1) in ((40, 800, 300), (700, 790, 980), (60, 940, 260), (760, 950, 990)):
        capsule(x0, y0, x1, y0 + 8, 4, DESK_DARK, alpha=0.45)


def draw_tail():
    # Tail curls up on the left into a question-mark hook.
    pts = (bezier((268, 820), (120, 800), (96, 640), (150, 540)) +
           bezier((150, 540), (186, 452), (120, 420), (104, 350))[1:])
    outlined_polyline(pts, 34, FUR, ow=9)
    # Stripes across the tail.
    for (x, y, dx, dy) in ((150, 720, 30, 14), (128, 600, 32, 6), (150, 478, 28, -12)):
        capsule(x - dx, y - dy, x + dx, y + dy, 11, FUR_DARK)
    fill_ellipse(104, 344, 30, 30, FUR_DARK)  # dark tip


def draw_cat_body():
    # Body: big sitting loaf, bottom hidden behind the keyboard.
    outlined_ellipse(500, 668, 292, 268, FUR, ow=11)
    # Belly.
    fill_ellipse(500, 700, 168, 190, CREAM)
    # Side stripes.
    for (x, y, dx) in ((282, 600, 36), (276, 676, 38), (718, 600, 36), (724, 676, 38)):
        capsule(x - dx, y, x + dx, y + 16, 13, FUR_DARK)


def draw_cat_head():
    # Ears first (behind the head disc).
    outlined_poly([(268, 300), (322, 96), (452, 216)], FUR, ow=9)
    outlined_poly([(556, 216), (688, 96), (740, 300)], FUR, ow=9)
    fill_poly([(318, 262), (346, 152), (418, 222)], PINK)
    fill_poly([(600, 222), (668, 152), (692, 262)], PINK)
    # Head.
    outlined_ellipse(504, 392, 248, 216, FUR, ow=11)
    # Forehead stripes.
    for (x, y0, y1) in ((440, 196, 256), (504, 186, 252), (568, 196, 256)):
        capsule(x, y0, x, y1, 12, FUR_DARK)
    # Cheek stripes.
    capsule(282, 430, 344, 446, 11, FUR_DARK)
    capsule(726, 430, 664, 446, 11, FUR_DARK)
    # Blush.
    fill_ellipse(330, 500, 46, 26, BLUSH, alpha=0.55)
    fill_ellipse(678, 500, 46, 26, BLUSH, alpha=0.55)
    # Muzzle.
    fill_ellipse(504, 516, 118, 78, CREAM)

    # --- the denial face ---
    # Raised brows, high and arched.
    polyline(arc_points(408, 322, 74, 40, math.pi * 1.08, math.pi * 1.92), 11, INK)
    polyline(arc_points(600, 322, 74, 40, math.pi * 1.08, math.pi * 1.92), 11, INK)
    # Wide innocent eyes; pupils dart sideways, away from the guilty paw.
    for ex in (408, 600):
        outlined_ellipse(ex, 404, 64, 78, EYE_W, ow=8)
        fill_ellipse(ex - 22, 388, 25, 36, PUPIL)
        fill_ellipse(ex - 32, 372, 9, 13, EYE_W)
        fill_ellipse(ex - 12, 404, 5, 7, EYE_W)
    # Nose.
    outlined_poly([(478, 484), (530, 484), (504, 514)], PINK, ow=5)
    # Tiny "o" mouth - mid-denial.
    outlined_ellipse(504, 556, 25, 33, (122, 44, 52), ow=7)
    fill_ellipse(504, 570, 14, 13, PINK)
    # Whiskers.
    for (x0, y0, x1, y1) in ((392, 500, 252, 472), (392, 528, 258, 536),
                             (616, 500, 756, 472), (616, 528, 750, 536)):
        capsule(x0, y0, x1, y1, 5, INK, alpha=0.75)


def draw_raised_paw():
    # Left paw up beside the face, palm out: "not me!"
    outlined_capsule(338, 748, 218, 486, 46, FUR, ow=9)
    outlined_ellipse(204, 442, 62, 72, FUR, ow=9)
    # Toe beans facing the viewer sell the palm-out gesture.
    fill_ellipse(204, 462, 30, 24, PINK)
    for (x, y) in ((166, 410), (204, 396), (242, 410)):
        fill_ellipse(x, y, 14, 18, PINK)


def draw_keyboard():
    # Perspective trapezoid: narrow far edge, wide near edge.
    top_l, top_r, bot_r, bot_l = (196, 738), (828, 738), (946, 984), (78, 984)

    def pt(u, v):
        tx = top_l[0] + (top_r[0] - top_l[0]) * u
        bx = bot_l[0] + (bot_r[0] - bot_l[0]) * u
        return (tx + (bx - tx) * v, top_l[1] + (bot_l[1] - top_l[1]) * v)

    outlined_poly([top_l, top_r, bot_r, bot_l], KB_BODY, ow=9)
    rows, cols = 4, 12
    guilty = (2, 8)  # (row, col) under the cat's right paw
    for r in range(rows):
        for c in range(cols):
            u0, u1 = c / cols, (c + 1) / cols
            v0, v1 = r / rows, (r + 1) / rows
            inset_u, inset_v = 0.10 / cols, 0.14 / rows
            quad = [pt(u0 + inset_u, v0 + inset_v), pt(u1 - inset_u, v0 + inset_v),
                    pt(u1 - inset_u, v1 - inset_v), pt(u0 + inset_u, v1 - inset_v)]
            if (r, c) == guilty:
                # Pressed down + glowing: shift the cap down a touch and
                # halo it so it reads even under the paw.
                cx = sum(p[0] for p in quad) / 4
                cy = sum(p[1] for p in quad) / 4
                fill_ellipse(cx, cy, 86, 52, KEY_HOT, alpha=0.45)
                quad = [(x, y + 7) for (x, y) in quad]
                fill_poly(quad, KEY_HOT)
            else:
                fill_poly(quad, KEY if (r + c) % 5 else KEY_ALT)
    # Long spacebar on the near row.
    quad = [pt(0.30, 0.90), pt(0.70, 0.90), pt(0.70, 0.985), pt(0.30, 0.985)]
    fill_poly(quad, KEY_ALT)
    return pt((guilty[1] + 0.5) / cols, (guilty[0] + 0.5) / rows)


def draw_guilty_paw(gx, gy):
    # Right leg reaches over the keyboard; paw still planted on the hot key.
    outlined_capsule(636, 640, gx - 6, gy - 34, 48, FUR, ow=9)
    # Radiating "press" lines around the key.
    for ang in (-2.6, -2.0, -1.2, -0.5, 0.15, 0.75):
        x0 = gx + 92 * math.cos(ang); y0 = gy + 58 * math.sin(ang)
        x1 = gx + 128 * math.cos(ang); y1 = gy + 84 * math.sin(ang)
        capsule(x0, y0, x1, y1, 7, KEY_HOT)
    # The depressed key itself, peeking out below the paw, still glowing.
    fill_rrect(gx - 62, gy + 16, gx + 62, gy + 56, 10, INK)
    fill_rrect(gx - 54, gy + 22, gx + 54, gy + 50, 8, KEY_HOT)
    outlined_ellipse(gx, gy - 26, 80, 54, FUR, ow=9)
    # Toe separations on the paw.
    for dx in (-38, 0, 38):
        capsule(gx + dx, gy - 2, gx + dx, gy + 22, 6, INK, alpha=0.8)


def draw_sweat():
    # Two sweat drops flying off the head - caught!
    for (x, y, s) in ((800, 300, 1.0), (852, 392, 0.72)):
        outlined_poly([(x, y - 44 * s), (x - 26 * s, y + 18 * s), (x + 26 * s, y + 18 * s)],
                      SWEAT, ow=5)
        fill_ellipse(x, y + 16 * s, 27 * s, 25 * s, SWEAT)
        fill_ellipse(x - 9 * s, y + 8 * s, 7 * s, 10 * s, EYE_W)


def render():
    draw_background()
    draw_monitor()
    draw_desk()
    draw_tail()
    draw_cat_body()
    draw_raised_paw()
    draw_cat_head()
    gx, gy = draw_keyboard()
    draw_guilty_paw(gx, gy)
    draw_sweat()
    return gx, gy


# -------------------------------------------------------------------- PNG ---
def write_png(path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += canvas[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    render()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path)
    print(f"wrote {path} ({size} bytes, {W}x{H})")


if __name__ == "__main__":
    main()
