#!/usr/bin/env python3
"""The MIJNMOL title picture, drawn in code and converted to a C64 multicolour bitmap.

The picture: Moos the mole, from the waist up, in a dark mine. He wears his yellow miner's helmet with its lamp,
holds up a bundle of three dynamite sticks with a fizzing fuse in one paw and a big diamond in the other. The
fuse is the key light: warm orange on the rock to the right, while the diamond and a cluster of crystals in the
left wall throw a cool blue light. Behind him on the right a timbered tunnel with rails runs into the dark, with
a cart full of gems and two eyes watching from the far end. Over it all: MIJNMOL in big chrome letters. There is
no text in any language, so one picture serves every translation.

How it is made, the way a pixel artist would work rather than a renderer:
  - every shape is painted as (ramp, value) samples on a supersampled canvas; a ramp is a short list of C64
    colours from dark to light, e.g. black, dark grey, grey, light grey, white for the fur
  - forms are lit with a few artist's rules: a local colour, a number of steps darker in shadow and lighter in
    the light, a hot spot, a cool rim light on the left and a warm one near the fuse
  - between two steps of a ramp only a narrow band is dithered (a 50% checker, or 2x2 Bayer for some ramps),
    so most areas are flat clusters of colour
  - parts (head, helmet, paws, ...) get dark outlines where they lie in front of something else
  - each 4x8 cell may hold the background and three other colours; where a cell has more, every choice of
    three is tried and the pixels are requantized along their own ramps, keeping the one closest in Lab

    python3 tools/title_picture.py [--out DIR] [--preview]
        -> DIR/title_picture.rle, DIR/title_picture.bin, DIR/gen_title_picture.asm
           (DIR defaults to build/gen/common)
           --preview also writes build/preview/title_picture*.png
"""
import argparse
import os
from contextlib import contextmanager
from itertools import combinations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
OUT = os.path.join(GAME, "build", "gen", "common")
PREVIEW = os.path.join(GAME, "build", "preview")

# ---------------------------------------------------------------- the C64
# Colodore palette
PAL = np.array([
    (0x00, 0x00, 0x00), (0xff, 0xff, 0xff), (0x81, 0x33, 0x38), (0x75, 0xce, 0xc8),
    (0x8e, 0x3c, 0x97), (0x56, 0xac, 0x4d), (0x2e, 0x2c, 0x9b), (0xed, 0xf1, 0x71),
    (0x8e, 0x50, 0x29), (0x55, 0x38, 0x00), (0xc4, 0x6c, 0x71), (0x4a, 0x4a, 0x4a),
    (0x7b, 0x7b, 0x7b), (0xa9, 0xff, 0x9f), (0x70, 0x6d, 0xeb), (0xb2, 0xb2, 0xb2)], np.float32) / 255
BLACK, WHITE, RED, CYAN, PURPLE, GREEN, BLUE, YELLOW, ORANGE, BROWN, LRED, DGREY, GREY, LGREEN, LBLUE, LGREY = \
    range(16)
BG = BLACK                                  # $D021, shared by every cell

PW, PH = 160, 200                           # multicolour pixels (each one two screen pixels wide)
W, H = 320, 200                             # drawing coordinates: square screen pixels
SUB_X, SUB_Y = 4, 2                         # samples per multicolour pixel
RW, RH = PW * SUB_X, PH * SUB_Y
_yy, _xx = np.mgrid[0:RH, 0:RW].astype(np.float32)
SCREEN_X = (_xx + 0.5) * W / RW             # sample centres in drawing coordinates
SCREEN_Y = (_yy + 0.5) * H / RH
PX = np.floor(SCREEN_X / 2)                 # the multicolour pixel a sample belongs to
PY = np.floor(SCREEN_Y)
X, Y = SCREEN_X, SCREEN_Y                   # the coordinates shapes are drawn in (see view())
VIEW = (0.0, 0.0, 1.0, 0.0)                 # pivot x, pivot y, scale, shift down: from X, Y to the screen


def to_screen(x, y, v=None):
    px, py, k, dy = VIEW if v is None else v
    return px + (x - px) * k, py + (y - py) * k + dy


@contextmanager
def view(v):
    """draw in coordinates that are scaled by k round (px, py) and moved down by dy on the screen"""
    global X, Y, VIEW
    saved = X, Y, VIEW
    px, py, k, dy = v
    X = px + (SCREEN_X - px) / k
    Y = py + (SCREEN_Y - py - dy) / k
    VIEW = v
    try:
        yield
    finally:
        X, Y, VIEW = saved

# ---------------------------------------------------------------- colour ramps (dark -> light)
RAMPS = {}


def ramp(name, colours, band=0.4, levels=3):
    """a ramp of C64 colours. Between two steps the picture is flat, except for a band (part of the step)
    that is dithered: with 3 levels only a 50% checker, with 5 levels also 25% and 75%."""
    RAMPS[name] = (len(RAMPS), list(colours), band, levels)
    return RAMPS[name][0]


R_BLACK = ramp("black", [BLACK])
R_WHITE = ramp("white", [WHITE])
R_FUR = ramp("fur", [BLACK, DGREY, GREY, LGREY, WHITE], 0.85, 5)
R_FUR_COOL = ramp("fur_cool", [BLACK, BLUE, LBLUE, CYAN, WHITE])
R_FUR_WARM = ramp("fur_warm", [BLACK, BROWN, ORANGE, YELLOW, WHITE])
R_PINK = ramp("pink", [BLACK, BROWN, RED, LRED, WHITE])
R_GOLD = ramp("gold", [BLACK, BROWN, ORANGE, YELLOW, WHITE])
R_GOLD_COOL = ramp("gold_cool", [BLACK, BLUE, LBLUE, CYAN, WHITE])
R_TNT = ramp("tnt", [BLACK, BROWN, RED, LRED, WHITE])
R_FIRE = ramp("fire", [BLACK, BROWN, ORANGE, YELLOW, WHITE], 0.6, 5)
R_STEEL = ramp("steel", [BLACK, DGREY, GREY, LGREY, WHITE])
R_ICE = ramp("ice", [BLACK, BLUE, LBLUE, CYAN, WHITE])
R_AMETHYST = ramp("amethyst", [BLACK, BLUE, PURPLE, LRED, WHITE])
R_EMERALD = ramp("emerald", [BLACK, BROWN, GREEN, LGREEN, WHITE])
R_WOOD = ramp("wood", [BLACK, BROWN, ORANGE, YELLOW], 0.4, 5)
R_ROCK_COOL = ramp("rock_cool", [BLACK, BLUE, PURPLE, LBLUE, CYAN], 0.9, 5)
R_ROCK_WARM = ramp("rock_warm", [BLACK, BROWN, ORANGE, YELLOW], 0.9, 5)
R_ROCK_DIM = ramp("rock_dim", [BLACK, BROWN, DGREY, GREY], 0.5, 5)
R_LOGO = ramp("logo", [BLACK, BLUE, PURPLE, LBLUE, CYAN, WHITE], 0.45, 5)
R_LOGO_SIDE = ramp("logo_side", [BLACK, BLUE, PURPLE, LBLUE])

RAMP_LIST = sorted(RAMPS.values())
RAMP_COLOURS = [r[1] for r in RAMP_LIST]
RAMP_BAND = np.array([r[2] for r in RAMP_LIST], np.float32)
RAMP_LEVELS = np.array([r[3] for r in RAMP_LIST])

# ---------------------------------------------------------------- the canvas
RAMP = np.zeros((RH, RW), np.int16)         # which ramp
VAL = np.zeros((RH, RW), np.float32)        # how light, 0..1 along the ramp
PART = np.zeros((RH, RW), np.int16)         # which part (for outlines)

PARTS = [("background", "none")]            # z order: later parts are in front


def part(name, outline="black"):
    """register a part in front of all earlier ones; outline: none, black or soft (darker on the lit side)"""
    PARTS.append((name, outline))
    return len(PARTS) - 1


def paint(mask, ramp_id, val, part_id=None):
    sel = mask if mask.dtype == bool else mask > 0.5
    RAMP[sel] = ramp_id
    VAL[sel] = val[sel] if isinstance(val, np.ndarray) else val
    if part_id is not None:
        PART[sel] = part_id


def light_up(mask, amount):
    """add light to whatever is already there"""
    VAL[:] = np.clip(VAL + mask * amount, 0, 1)


def checker(phase=0):
    """the 50% pattern on the multicolour grid"""
    return (PX + PY + phase) % 2 == 0


# ---------------------------------------------------------------- shapes
def ellipse(cx, cy, rx, ry):
    return ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 <= 1


def rotated(cx, cy, ang):
    """local coordinates around (cx, cy), turned by ang (radians, clockwise on screen)"""
    c, s = np.cos(ang), np.sin(ang)
    dx, dy = X - cx, Y - cy
    return dx * c + dy * s, -dx * s + dy * c


def polygon(pts):
    im = Image.new("L", (RW, RH), 0)
    pts = [to_screen(x, y) for x, y in pts]
    ImageDraw.Draw(im).polygon([(x * RW / W, y * RH / H) for x, y in pts], fill=255)
    return np.asarray(im) > 127


def seg_dist(ax, ay, bx, by):
    """distance to segment a-b and the position t (0..1) along it"""
    dx, dy = bx - ax, by - ay
    t = np.clip(((X - ax) * dx + (Y - ay) * dy) / (dx * dx + dy * dy), 0, 1)
    return np.hypot(X - ax - t * dx, Y - ay - t * dy), t


def tube(pts, r0, r1=None):
    """a round tube along a polyline, radius r0 -> r1; returns mask and normals (nx, ny, nz)"""
    r1 = r0 if r1 is None else r1
    n = len(pts) - 1
    best = np.full((RH, RW), 1e9, np.float32)
    nx = np.zeros((RH, RW), np.float32)
    ny = np.zeros((RH, RW), np.float32)
    for i in range(n):
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        d, t = seg_dist(ax, ay, bx, by)
        r = r0 + (r1 - r0) * (i + t) / n
        rel = d / r
        upd = rel < best
        best = np.where(upd, rel, best)
        cx, cy = ax + t * (bx - ax), ay + t * (by - ay)
        nx = np.where(upd, (X - cx) / r, nx)
        ny = np.where(upd, (Y - cy) / r, ny)
    nz = np.sqrt(np.clip(1 - nx * nx - ny * ny, 0, 1))
    return best <= 1, (nx, ny, nz)


def line(pts, width):
    m, _ = tube(pts, width / 2)
    return m


def dome(cx, cy, rx, ry, ang=0.0):
    """normals of an ellipsoid seen from the front (optionally turned)"""
    u, v = rotated(cx, cy, ang)
    nu = np.clip(u / rx, -1, 1)
    nv = np.clip(v / ry, -1, 1)
    nz = np.sqrt(np.clip(1 - nu * nu - nv * nv, 0, 1))
    c, s = np.cos(ang), np.sin(ang)
    nx, ny = nu * c - nv * s, nu * s + nv * c
    ln = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    return nx / ln, ny / ln, nz / ln


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def hash2(i, j, seed):
    n = (np.asarray(i).astype(np.int64) * 374761393 + np.asarray(j).astype(np.int64) * 668265263
         + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF).astype(np.float32) / 16777216.0


def vnoise(x, y, sc, seed):
    xs, ys = x / sc, y / sc
    xi, yi = np.floor(xs), np.floor(ys)
    xf, yf = xs - xi, ys - yi
    xi, yi = xi.astype(np.int64), yi.astype(np.int64)
    u, v = xf * xf * (3 - 2 * xf), yf * yf * (3 - 2 * yf)
    a, b = hash2(xi, yi, seed), hash2(xi + 1, yi, seed)
    c, d = hash2(xi, yi + 1, seed), hash2(xi + 1, yi + 1, seed)
    return (a + (b - a) * u) * (1 - v) + (c + (d - c) * u) * v


def voronoi(u, v, cell, seed):
    """distance to the nearest and second nearest feature point, the id and the centre of the nearest cell"""
    gu, gv = np.floor(u / cell), np.floor(v / cell)
    d1 = np.full(u.shape, 1e9, np.float32)
    d2 = np.full(u.shape, 1e9, np.float32)
    cid = np.zeros(u.shape, np.float32)
    cu_ = np.zeros(u.shape, np.float32)
    cv_ = np.zeros(u.shape, np.float32)
    for du in (-1, 0, 1):
        for dv in (-1, 0, 1):
            cu, cv = gu + du, gv + dv
            iu, iv = cu.astype(np.int64), cv.astype(np.int64)
            px = (cu + 0.15 + 0.7 * hash2(iu, iv, seed)) * cell
            py = (cv + 0.15 + 0.7 * hash2(iu, iv, seed + 1)) * cell
            d = np.hypot(u - px, v - py)
            closer = d < d1
            d2 = np.where(closer, d1, np.minimum(d2, d))
            cid = np.where(closer, hash2(iu, iv, seed + 2), cid)
            cu_ = np.where(closer, px, cu_)
            cv_ = np.where(closer, py, cv_)
            d1 = np.where(closer, d, d1)
    return d1, d2, cid, cu_, cv_


def height_normals(h, strength):
    gy, gx = np.gradient(h)
    nx, ny = -gx * strength, -gy * strength
    ln = np.sqrt(nx * nx + ny * ny + 1)
    return nx / ln, ny / ln, 1 / ln


def blur(a, r):
    """gaussian blur, r in drawing pixels"""
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(r * RW / W)), np.float32) / 255


def inflate(mask, r):
    """normals of a soft, rounded form with the outline of `mask` (r: how round, in drawing pixels)"""
    h = blur(mask.astype(np.float32), r)
    return height_normals(h, 3.0 * r * RW / W)


# ---------------------------------------------------------------- light
MOOS_VIEW = (128.0, 63.0, 1.1, -6.0)        # Moos is drawn in his own coordinates, 10% bigger on screen
SPARK_M = (236.0, 72.0)                     # the fizzing fuse: the key light (warm), in Moos' coordinates
FUSE_M = [(215.3, 106.5), (215.0, 96.0), (217.5, 86.0), (225.0, 77.5), (235.0, 72.0)]   # from the middle stick
GEM_M = (58.0, 132.0)                       # the diamond in Moos' paw (cool)
SPARK = to_screen(*SPARK_M, MOOS_VIEW)      # the same two lights on the screen
GEM = to_screen(*GEM_M, MOOS_VIEW)
CRYSTALS = (22.0, 92.0)                     # crystals in the wall on the left (cool)
KEY = np.array([0.72, -0.5, 0.48])         # direction towards the spark, as Moos sees it
KEY = KEY / np.linalg.norm(KEY)


def lambert(n, d):
    return np.clip(n[0] * d[0] + n[1] * d[1] + n[2] * d[2], 0, 1)


def towards(lx, ly, lz):
    d = np.stack([lx - X, ly - Y, np.full_like(X, lz)])
    return d / np.linalg.norm(d, axis=0)


def rim(n, side=-1.0):
    """a cool edge light on the silhouette, from behind on the left"""
    nx, ny, nz = n
    return smooth(0.35, 0.75, side * nx) * smooth(0.85, 0.35, nz) * smooth(0.7, -0.3, ny)


def glow(lx, ly, reach):
    d = np.hypot(X - lx, Y - ly)
    return 1 / (1 + (d / reach) ** 2)


def sparkle(x, y, size, glint=None):
    """a four-pointed star with short diagonals: a white core, the outer rays in a colour of `glint`"""
    glint = R_FIRE if glint is None else glint
    for dx, dy, ln in ((1, 0, size), (0, 1, size * 0.85), (0.7, 0.7, size * 0.45), (0.7, -0.7, size * 0.45)):
        for sgn in (-1, 1):
            m, _ = tube([(x, y), (x + sgn * dx * ln, y + sgn * dy * ln)], max(0.9, size * 0.12), 0.35)
            paint(m, glint, 0.82)
            m, _ = tube([(x, y), (x + sgn * dx * ln * 0.7, y + sgn * dy * ln * 0.7)], max(0.6, size * 0.07), 0.3)
            paint(m, R_WHITE, 1)
    paint(ellipse(x, y, size * 0.2 + 0.6, size * 0.2 + 0.5), R_WHITE, 1)


# ---------------------------------------------------------------- the mine
VPX, VPY = 274.0, 124.0                     # vanishing point of the tunnel
TW, TH = 62.0, 46.0                         # half width and half height of the tunnel at depth 1
FRONT = 1.2                                 # depth of the front frame


def rock_wall():
    """the rock face of the cave: rough boulders, lit by the spark (warm) and the gems (cool)"""
    paint(np.ones((RH, RW), bool), R_BLACK, 0.0, 0)
    wob_x = 14 * (vnoise(X, Y, 26, 3) - 0.5)
    wob_y = 10 * (vnoise(X, Y, 26, 4) - 0.5)
    sy = 1.45
    d1, d2, cid, cu, cv = voronoi(X + wob_x, (Y + wob_y) * sy, 30, 7)
    edge = d2 - d1
    cx, cy = cu - wob_x, cv / sy - wob_y                    # centre of the boulder, on screen (roughly)
    # a rounded boulder, a little tilted, with a rough surface
    pillow = smooth(0.0, 14.0, edge)
    rough = vnoise(X, Y, 2.2, 5) * 0.5 + vnoise(X, Y, 5, 6) * 0.5
    h = pillow * 6 + rough * 1.2
    nx, ny, nz = height_normals(h, 0.9 * RW / W)
    tilt_x = (hash2(np.floor(cu * 13), np.floor(cv * 13), 41) - 0.5) * 0.8
    tilt_y = (hash2(np.floor(cu * 13), np.floor(cv * 13), 43) - 0.5) * 0.6 - 0.2
    nx, ny = nx + tilt_x * nz, ny + tilt_y * nz
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    n = (nx / ln, ny / ln, nz / ln)
    warm = lambert(n, towards(*SPARK, 28)) * glow(*SPARK, 58)
    cool = lambert(n, towards(*GEM, 22)) * glow(*GEM, 40) + lambert(n, towards(*CRYSTALS, 22)) * glow(*CRYSTALS, 32)
    v = (0.04 + 1.25 * warm + 1.0 * cool) * (0.5 + 0.5 * pillow) * (0.85 + 0.3 * cid)
    v = v * smooth(50, 100, Y)
    # a boulder takes the hue of the light that wins at its centre
    wc = 1 / (1 + (np.hypot(cx - SPARK[0], cy - SPARK[1]) / 58) ** 2)
    cc = 1 / (1 + (np.hypot(cx - GEM[0], cy - GEM[1]) / 40) ** 2) + \
        1 / (1 + (np.hypot(cx - CRYSTALS[0], cy - CRYSTALS[1]) / 32) ** 2)
    RAMP[:] = np.where(wc > cc, R_ROCK_WARM, R_ROCK_COOL)
    VAL[:] = np.clip(v, 0, np.where(wc > cc, 0.62, 0.58)) * (edge > 1.6)


def tunnel():
    """the tunnel on the right: plank ceiling, rock walls, rails and timber frames, fading into the dark"""
    p = part("tunnel", "none")
    dx, dy = X - VPX, Y - VPY
    inside = (np.abs(dx) < TW / FRONT) & (np.abs(dy) < TH / FRONT)
    zx = TW / np.maximum(np.abs(dx), 1e-3)
    zy = TH / np.maximum(np.abs(dy), 1e-3)
    wall = zx < zy
    z = np.minimum(zx, zy)
    fog = np.exp(-(z - FRONT) * 0.7)
    warm = glow(*SPARK, 70)
    # walls: rock in tunnel coordinates
    u = z * 14
    v = np.where(wall, dy * z / TH, dx * z / TW) * 14
    t1, t2, tid, _, _ = voronoi(u, v * 1.2, 4.5, 11)
    th = smooth(0.0, 1.6, t2 - t1)
    wv = (0.12 + 0.5 * th) * (0.7 + 0.5 * tid) * fog * (0.6 + 0.8 * warm)
    paint(inside & wall, R_ROCK_DIM, np.clip(wv, 0, 0.8), p)
    # ceiling: planks running into the tunnel
    ceil = inside & ~wall & (dy < 0)
    wx = dx * z / TW
    plank = np.floor(wx * 5 + 0.5)
    pv = (0.3 + 0.12 * hash2(plank, 0, 61)) * fog * (0.6 + 0.9 * warm)
    paint(ceil, R_WOOD, np.clip(pv, 0, 0.8), p)
    paint(ceil & (np.abs((wx * 5 + 0.5) % 1.0 - 0.5) > 0.42), R_BLACK, 0)
    # the floor of the tunnel and of the cave in front of it
    left_x = VPX - TW / FRONT
    edge_y = VPY + TH / FRONT + np.maximum(0, left_x - X) * 0.45
    floor = (dy > 0) & ((inside & ~wall) | (Y > edge_y))
    fz = TH / np.maximum(dy, 1e-3)
    fx = dx * fz / TW
    ff = np.exp(-np.clip(fz - FRONT, 0, None) * 0.7)
    grit = vnoise(X, Y * 2.5, 1.5, 21)
    paint(floor, R_ROCK_DIM, np.clip((0.1 + 0.3 * grit) * ff * (0.7 + 0.6 * warm), 0, 0.75), p)
    paint(floor & (np.abs(Y - edge_y) < 0.8) & ~inside, R_BLACK, 0)
    # rails and sleepers
    onfloor = floor & (fz < 9)
    sleeper = onfloor & (np.abs(fx) < 0.5) & ((fz * 2.6) % 1.0 < 0.4)
    paint(sleeper, R_WOOD, np.clip(0.4 * ff * (0.7 + 0.6 * warm), 0, 0.6))
    paint(sleeper & ((fz * 2.6) % 1.0 > 0.3), R_BLACK, 0)
    for rx in (-0.32, 0.32):
        paint(onfloor & (np.abs(fx - rx) < 0.045), R_STEEL, np.clip(0.3 * ff, 0, 1))
        paint(onfloor & (np.abs(fx - rx + 0.02) < 0.016), R_STEEL, np.clip((0.55 + 0.45 * warm) * ff, 0, 1))
    paint(inside & (z > 7.0), R_BLACK, 0)
    # timber frames, back to front
    for zf in (5.6, 3.7, 2.5, 1.75, FRONT):
        f = float(np.exp(-(zf - FRONT) * 0.7))
        def P(wx_, wy_):
            return VPX + wx_ * TW / zf, VPY + wy_ * TH / zf
        t = 0.16 if zf == FRONT else 0.12
        posts = [[P(-1, -1), P(-1 + t, -1), P(-1 + t, 1), P(-1, 1)], [P(1 - t, -1), P(1, -1), P(1, 1), P(1 - t, 1)]]
        beam = [P(-1.08, -1 - 0.18), P(1.08, -1 - 0.18), P(1.08, -1 + 0.02), P(-1.08, -1 + 0.02)]
        for q in posts:
            m = polygon(q)
            grain = 0.08 * (vnoise(X * 0.5, Y * 0.05, 1, 31) - 0.5)
            paint(m, R_WOOD, np.clip((0.3 + 0.45 * warm + grain) * f, 0, 0.8), p)
            # a lit edge on the left of each post, a dark groove on the right
            paint(m & (np.abs(X - q[0][0] - 1.2 / zf) < 1.2 / zf), R_WOOD, np.clip((0.45 + 0.5 * warm) * f, 0, 0.9))
            paint(m & (np.abs(X - q[1][0] + 0.8 / zf) < 0.8 / zf), R_BLACK, 0)
        m = polygon(beam)
        paint(m, R_WOOD, np.clip((0.32 + 0.45 * warm) * f, 0, 0.62), p)
        paint(m & (Y < beam[0][1] + 2.0 / zf), R_WOOD, np.clip((0.5 + 0.4 * warm) * f, 0, 0.72))
        bot = beam[2][1]
        paint(polygon([beam[3], beam[2], (beam[2][0], bot + 3 / zf), (beam[3][0], bot + 3 / zf)]), R_BLACK, 0)


def crystals():
    """a cluster of glowing crystals in the left wall"""
    light_up(glow(*CRYSTALS, 16) * (RAMP != R_BLACK), 0.25)
    p = part("crystals", "black")
    cx, cy = CRYSTALS
    spikes = [(-1.9, 15, 5, R_ICE), (-1.35, 22, 6, R_ICE), (-0.75, 16, 5, R_AMETHYST), (-2.5, 12, 4, R_AMETHYST),
              (-0.2, 11, 4, R_ICE), (-2.95, 9, 3.5, R_ICE)]
    for ang, ln, w, r in spikes:
        ex, ey = cx + np.cos(ang) * ln, cy + np.sin(ang) * ln
        px_, py_ = -np.sin(ang) * w, np.cos(ang) * w
        tip = (cx + np.cos(ang) * (ln + w * 1.3), cy + np.sin(ang) * (ln + w * 1.3))
        a = polygon([(cx + px_, cy + py_), (ex + px_, ey + py_), tip, (ex, ey), (cx, cy)])
        b = polygon([(cx, cy), (ex, ey), tip, (ex - px_, ey - py_), (cx - px_, cy - py_)])
        lit_a = np.cos(ang + np.pi / 2) > 0
        paint(a, r, 0.85 if lit_a else 0.55, p)
        paint(b, r, 0.55 if lit_a else 0.85, p)
        paint(line([(cx + np.cos(ang) * 3, cy + np.sin(ang) * 3), (ex, ey)], 0.9), r, 1.0)


def cart():
    """a mine cart full of gems, further down the tunnel"""
    p = part("cart", "black")
    z = 1.45
    f = float(np.exp(-(z - FRONT) * 0.55)) * 1.2
    base = VPY + TH / z
    cx = VPX
    w_top, w_bot = 0.5 * TW / z, 0.42 * TW / z
    yt, yb = base - 0.62 * TH / z, base - 0.12 * TH / z
    for wx in (cx - w_bot * 0.6, cx + w_bot * 0.6):
        paint(ellipse(wx, base - 3.5, 4, 4), R_STEEL, 0.25 * f, p)
        paint(ellipse(wx, base - 3.5, 1.5, 1.5), R_STEEL, 0.5 * f)
    body = polygon([(cx - w_top, yt), (cx + w_top, yt), (cx + w_bot, yb), (cx - w_bot, yb)])
    t = np.clip((Y - yt) / (yb - yt), 0, 1)
    paint(body, R_STEEL, np.clip((0.55 - 0.3 * t + 0.15 * smooth(cx - 10, cx - w_top, X)) * f, 0, 1), p)
    for rx in (-0.5, 0, 0.5):
        paint(body & (np.abs(X - cx - rx * w_top) < 1.0), R_STEEL, 0.75 * f)
    rimm = polygon([(cx - w_top - 1.5, yt - 2.5), (cx + w_top + 1.5, yt - 2.5), (cx + w_top + 1, yt + 0.5),
                    (cx - w_top - 1, yt + 0.5)])
    # a heap of rubble with gems on top
    paint(ellipse(cx, yt, w_top - 1, 7) & (Y < yt), R_STEEL, 0.25, p)
    for gx, gy, s, r in ((cx - 11, yt - 3, 6, R_ICE), (cx + 11, yt - 3, 6, R_GOLD), (cx, yt - 8, 7, R_ICE)):
        tp, lf, rt, bt = (gx, gy - s), (gx - s, gy), (gx + s, gy), (gx, gy + s * 0.9)
        mp = (gx + s * 0.15, gy - s * 0.2)
        paint(polygon([tp, rt, bt, lf]), R_BLACK, 0, p)
        paint(polygon([tp, mp, rt]), r, 1.0)
        paint(polygon([tp, mp, lf]), r, 0.75)
        paint(polygon([lf, mp, bt]), r, 0.5)
        paint(polygon([mp, rt, bt]), r, 0.75)
    paint(rimm, R_STEEL, 0.5, p)
    paint(rimm & (Y < yt - 1.5), R_STEEL, 1.0)
    light_up(glow(cx, yt - 4, 14) * (RAMP != R_BLACK), 0.1)
    for sx, sy, s in ((cx + 1, yt - 15, 5.5), (cx - 15, yt - 6, 4)):
        sparkle(sx, sy, s, R_ICE)


def gem_in_wall(x, y, size, ramp_id):
    """a small gem stuck in the rock, catching the light"""
    s = size
    top, lf, rt, bt = (x, y - s), (x - s, y), (x + s, y), (x, y + s)
    paint(polygon([(x, y - s - 1), (x + s + 1.5, y), (x, y + s + 1), (x - s - 1.5, y)]), R_BLACK, 0)
    paint(polygon([top, rt, bt, lf]), ramp_id, 0.55)
    paint(polygon([top, (x, y), lf]), ramp_id, 0.95)
    paint(polygon([top, rt, (x, y)]), ramp_id, 0.75)
    paint(polygon([lf, (x, y), bt]), ramp_id, 0.4)


def eyes_in_the_dark():
    """something is watching from deep in the tunnel"""
    for ex, ey in ((266.0, 112.0), (283.0, 115.0)):
        for o in (-2.0, 2.0):
            paint(ellipse(ex + o, ey, 1.0, 0.6), R_FIRE, 0.82)


def draw_background():
    rock_wall()
    tunnel()
    eyes_in_the_dark()
    cart()
    crystals()
    for x, y, size, r in ((198, 66, 2.6, R_GOLD), (286, 58, 2.2, R_GOLD), (300, 72, 2.0, R_TNT),
                          (14, 150, 2.6, R_EMERALD), (38, 176, 2.2, R_AMETHYST), (88, 72, 2.0, R_ICE)):
        gem_in_wall(x, y, size, r)
    sparkle(198, 64, 4)
    sparkle(14, 148, 4, R_ICE)


# ---------------------------------------------------------------- Moos
def wrap_light(n, wrap=0.35):
    """lambert light from the spark, wrapped a little round the shadow side"""
    d = n[0] * KEY[0] + n[1] * KEY[1] + n[2] * KEY[2]
    return np.clip((d + wrap) / (1 + wrap), 0, 1)


def near_spark(r0=40.0, r1=230.0):
    return smooth(r1, r0, np.hypot(X - SPARK_M[0], Y - SPARK_M[1]))


def shade(mask, n, ramp_id, local, dark=1.4, light=0.8, spec=0.0, falloff=0.0, pid=None):
    """paint a lit form the way a pixel artist does: the ramp's local colour (a step number), up to `dark`
    steps darker in shadow and `light` steps lighter in full light, `spec` steps more in the hot spot"""
    s = wrap_light(n)
    pos = local - dark + (dark + light) * s + spec * smooth(0.9, 0.985, lambert(n, KEY))
    pos = pos - falloff * (1 - near_spark())
    paint(mask, ramp_id, np.clip(pos / (len(RAMP_COLOURS[ramp_id]) - 1), 0, 1), pid)


def fur_texture():
    """little zigzags: shading edges on fur break up into tufts instead of straight lines"""
    zig = np.abs(((PX + 2 * np.floor(PY / 3)) % 4) - 1.5) - 1.0
    return zig * 0.06


def shade_fur(mask, n, pid=None, local=2.0, falloff=1.0, cool_rim=True, warm_rim=True):
    shade(mask, n, R_FUR, local, dark=1.45, light=1.1, falloff=falloff, pid=pid)
    VAL[mask] = np.clip(VAL + fur_texture(), 0, 1)[mask]
    r = rim(n)
    if cool_rim:
        paint(mask & (r > 0.35), R_FUR_COOL, np.clip(0.3 + 0.55 * r, 0, 1))
    if warm_rim:
        hot = rim(n, 1.0) * near_spark(30, 150)
        paint(mask & (hot > 0.45), R_FUR_WARM, np.clip(0.55 + 0.45 * hot, 0, 1))


def furry(cx, cy, rx, ry, tufts=0.06, count=22, a0=0.15, a1=np.pi - 0.15):
    """an ellipse with pointed fur tufts along part of its edge (angles a0..a1, 0 = right, pi/2 = down)"""
    u, v = (X - cx) / rx, (Y - cy) / ry
    rho = np.hypot(u, v)
    ang = np.arctan2(v, u)
    saw = np.abs(((ang * count / (2 * np.pi)) % 1.0) - 0.5) * 2
    on = (ang > a0) & (ang < a1)
    return rho <= 1 + np.where(on, tufts * (1 - saw), 0)


def claw(x, y, dx, dy, ln=4.5, w=1.6, pid=None):
    """a small pale claw pointing along (dx, dy)"""
    px_, py_ = -dy * w, dx * w
    m = polygon([(x + px_, y + py_), (x - px_, y - py_), (x + dx * ln, y + dy * ln)])
    paint(m, R_STEEL, 0.9, pid)
    paint(m & (Y > y), R_STEEL, 0.6)


HEAD = (128.0, 122.0, 52.0, 44.0)


def moos_body(p_body):
    hx, hy, hrx, hry = HEAD
    body = furry(128, 234, 80, 80, 0.03, 30, -2.6, -0.5)
    shade_fur(body, dome(128, 234, 80, 80), p_body)
    # a lighter belly with a tufted top edge
    chest = furry(130, 214, 40, 38, 0.12, 18, -np.pi, 0) & body
    shade_fur(chest, dome(130, 214, 40, 38), local=2.9, cool_rim=False, warm_rim=False)
    # soft shadow under the head
    head_rho = np.hypot((X - hx) / hrx, (Y - hy) / hry)
    VAL[body] = (VAL - 0.3 * smooth(1.25, 1.0, head_rho))[body]


def moos_head(p_head):
    hx, hy, hrx, hry = HEAD
    head = furry(hx, hy, hrx, hry, 0.06, 26, 0.1, np.pi - 0.1) | furry(hx, hy + 14, hrx + 4, hry - 16, 0.08, 20,
                                                                        -0.3, np.pi + 0.3)
    shade_fur(head, dome(hx, hy, hrx + 2, hry), p_head)
    # the brim of the helmet throws a shadow on the forehead
    shadow = head & (Y < 104 + 0.0007 * (X - 132) ** 2 + 8 + 1.5 * fur_texture() / 0.06)
    VAL[shadow] = np.clip(VAL - 0.22, 0, 1)[shadow]
    # the face is a little lighter than the back of the head, so the eyes stand out
    face = ellipse(128, 126, 48, 30) & head
    VAL[face] = np.clip(VAL + 0.2 * smooth(1.0, 0.5, np.hypot((X - 128) / 48, (Y - 126) / 30)), 0, 1)[face]
    # the muzzle: lighter and a little forward
    muzzle = ellipse(128, 142, 30, 19.5)
    shade_fur(muzzle & head, dome(128, 142, 30, 19.5), local=2.55, falloff=0.6, cool_rim=False, warm_rim=False)
    # blushing cheeks
    for cx in (94, 162):
        paint(ellipse(cx, 139, 8.5, 4.5) & checker() & head, R_PINK, 0.62)
        paint(ellipse(cx, 139, 4.5, 2.2) & head, R_PINK, 0.62)


def moos_face():
    # eyes: big shiny beads
    for ex in (106.5, 149.5):
        eye = ellipse(ex, 117, 8, 11)
        paint(eye, R_BLACK, 0)
        paint(eye & ellipse(ex - 1, 125, 5.5, 4.5) & ~ellipse(ex, 122, 6, 5.5), R_FUR_COOL, 0.38)
        paint(ellipse(ex + 2.6, 112, 3.0, 3.6), R_WHITE, 1)
        paint(ellipse(ex - 3, 122.5, 1.2, 1.2), R_WHITE, 1)
    # nose: short and round, with a shine
    paint(ellipse(128, 131.5, 12.5, 9.5), R_BLACK, 0)
    nose = ellipse(128, 131, 11.5, 8.5)
    shade(nose, dome(128, 131, 11.5, 8.5), R_PINK, 3, dark=1.3, light=0.4)
    paint(ellipse(132.5, 127.5, 3.4, 2.1), R_WHITE, 1)
    paint(ellipse(124, 136, 3, 1.2) & nose, R_PINK, 0.4)
    # whiskers
    for sgn in (-1, 1):
        for a, b in ((-3.5, -6), (0, 0), (3.5, 6)):
            x0 = 128 + sgn * 24
            # light whiskers on the dark side, dark ones on the lit side
            paint(line([(x0, 138 + a), (x0 + sgn * 17, 138 + a + b)], 0.8), R_FUR, 0.85 if sgn < 0 else 0.2)
    # the grin: corners up, two front teeth, a pink tongue
    dx = X - 128
    top = 142.5 - 0.012 * dx ** 2
    bot = 143 + 10.5 * np.sqrt(np.clip(1 - (dx / 14.5) ** 2, 0, 1))
    mouth = (np.abs(dx) < 14.5) & (Y > top) & (Y < bot)
    paint(mouth | ((np.abs(dx) < 15.5) & (Y > top - 1) & (Y < bot + 1)), R_BLACK, 0)
    paint(mouth & ellipse(128, 154, 9, 4.5), R_PINK, 0.62)
    for tx in (125.4, 132.6):
        tooth = (np.abs(X - tx) < 2.6) & (Y > top) & (Y < 149.5)
        paint(tooth, R_WHITE, 1)
        paint(tooth & (Y > 148.5), R_STEEL, 0.7)
    for sgn in (-1, 1):
        paint(line([(128 + sgn * 14, 140.5), (128 + sgn * 17, 138.5)], 0.9), R_BLACK, 0)


def moos_helmet(p_helmet):
    tilt = -0.08
    cx, cy = 130, 101
    u, v = rotated(cx, cy, tilt)
    dome_m = ((u / 46) ** 2 + (v / 38) ** 2 <= 1) & (v < 0)
    n = dome(cx, cy, 46, 38, tilt)
    shade(dome_m, n, R_GOLD, 3.2, dark=1.0, light=0.3, spec=1.0, pid=p_helmet)
    r = rim(n)
    paint(dome_m & (r > 0.45), R_GOLD_COOL, np.clip(0.35 + 0.55 * r, 0, 1))
    # the ridge over the top
    ridge = dome_m & (np.abs(u) < 3.5) & (v < -27)
    paint(ridge & (u < 0), R_GOLD, 1.0)
    paint(ridge & (u >= 0), R_GOLD, 0.72)
    # brim: the top is lit, the front edge is darker
    brim = ((u / 58) ** 2 + ((v - 1) / 8) ** 2 <= 1)
    paint(brim, R_GOLD, np.clip(0.5 + 0.22 * smooth(cx - 50, cx + 50, X), 0, 1), p_helmet)
    top_b = brim & ((u / 56) ** 2 + ((v + 0.5) / 5.5) ** 2 <= 1) & ~dome_m
    paint(top_b, R_GOLD, np.clip(0.62 + 0.35 * smooth(cx - 40, cx + 50, X), 0, 1))
    brim_rim = brim & ~shift(brim, 2, 0) & (X < cx - 30)
    paint(brim_rim, R_GOLD_COOL, 0.75)
    # the lamp, glowing on the helmet round it
    lx, ly = cx - 2, cy - 21
    on_helmet = (PART == p_helmet) & (RAMP == R_GOLD)
    VAL[on_helmet] = np.clip(VAL + 0.2 * glow(lx, ly, 7), 0, 1)[on_helmet]
    paint(ellipse(lx, ly, 12, 11), R_STEEL, 0.4)
    paint(ellipse(lx + 0.8, ly - 0.8, 12, 11) & ~ellipse(lx, ly, 11, 10), R_STEEL, 0.85)
    paint(ellipse(lx, ly, 8.5, 8), R_FIRE, 0.78)
    paint(ellipse(lx, ly, 5.5, 5), R_FIRE, 1.0)
    paint(ellipse(lx, ly, 3.4, 3.0), R_WHITE, 1)
    paint(ellipse(lx + 3.5, ly - 3.2, 1.6, 1.2), R_WHITE, 1)


# the dynamite bundle is drawn straight on the multicolour pixel grid (columns and rows), so its edges are crisp
TNT_COL = 104                               # left outline column; 3 sticks of 4 columns with black seams
TNT_TOP = 104                               # top outline row: square-cut, all three at the same height
TNT_BOTTOM = 156
TNT_BAND = 112                              # top outline row of the paper band


def moos_dynamite(p_arm, p_stick, p_paw, p_claws):
    arm, n = tube([(186, 198), (214, 180), (221, 150)], 15, 11)
    shade_fur(arm, n, p_arm, cool_rim=False)
    # three square-cut red sticks: a dithered dark edge on the left, a light red shine right of the middle
    # (black, red and light red only, so the yellow paper band fits in the same cells)
    col = PX - TNT_COL
    j = col % 5                                              # 0: seam or outline, 1..4: across a stick
    bundle = (col >= 0) & (col <= 15) & (PY >= TNT_TOP) & (PY <= TNT_BOTTOM)
    paint(bundle, R_TNT, np.choose(np.clip(j, 0, 4).astype(int), [0.0, 0.5, 0.5, 0.75, 0.5]), p_stick)
    paint(bundle & ((j == 0) | ((j == 1) & checker())), R_BLACK, 0)
    # the paper band round the middle, with a black edge above and below
    band = bundle & (PY >= TNT_BAND) & (PY <= TNT_BAND + 4)
    paint(band, R_BLACK, 0)
    paper = band & (PY > TNT_BAND) & (PY < TNT_BAND + 4) & (j > 0)
    paint(paper, R_GOLD, 0.75)
    paint(paper & (j == 1) & checker(), R_BLACK, 0)
    # the paw: a broad palm behind, short fingers curled round the front of the bundle
    palm = ellipse(225, 144, 11, 12)
    shade(palm, dome(225, 144, 11, 12), R_PINK, 3, dark=1.2, light=0.3, pid=p_paw)
    fingers = ((134.5, 205.0), (141.0, 203.5), (147.5, 205.0))
    for fy, fx0 in fingers:
        cx, rx = (fx0 + 226) / 2, (226 - fx0) / 2
        paint(ellipse(cx, fy, rx + 0.9, 4.3), R_BLACK, 0, p_paw)
        f = ellipse(cx, fy, rx, 3.4)
        shade(f, dome(cx, fy, rx, 3.4), R_PINK, 3, dark=1.4, light=0.4)
    for fy, fx0 in fingers:
        claw(fx0 + 1.5, fy + 0.5, -1, 0.35, 5.5, 1.7, p_claws)


def moos_gem(p_arm, p_gem, p_paw):
    arm, n = tube([(70, 202), (60, 178), (58, 162)], 15, 11)
    shade_fur(arm, n, p_arm)
    # the diamond: facets of a brilliant
    A, B, M, C, D = (39, 127), (48, 117), (58, 116), (68, 117), (77, 127)
    g1, g2, g3 = (50, 128), (58, 128.5), (66, 128)
    K = (58, 151)
    paint(polygon([A, B, C, D, K]), R_ICE, 0.7, p_gem)
    for pts, v in (([A, B, g1], 0.55), ([B, M, g2, g1], 0.82), ([M, C, g3, g2], 0.95), ([C, D, g3], 0.75),
                   ([A, g1, K], 0.35), ([g1, g2, K], 0.6), ([g2, g3, K], 0.85), ([g3, D, K], 0.5)):
        paint(polygon(pts), R_ICE, v)
    paint(line([A, g1, g2, g3, D], 0.8), R_ICE, 1.0)
    paint(line([B, C], 0.8), R_WHITE, 1.0)
    # the paw cups it: palm below, four curled fingers over the point, a thumb at the side
    palm = ellipse(58, 158, 15, 8.5)
    shade(palm, inflate(palm, 5), R_PINK, 3, dark=1.3, light=0.3, pid=p_paw)
    for k, fx in enumerate((48.5, 55, 61.5, 68)):
        fy = 150.5 + abs(fx - 58.2) * 0.12
        f = ellipse(fx, fy, 3.6, 4.6)
        paint(ellipse(fx, fy, 4.4, 5.4), R_BLACK, 0)
        shade(f, dome(fx, fy, 3.6, 4.6), R_PINK, 3, dark=1.2, light=0.4)
        claw(fx + 0.3, fy - 4.2, 0.1, -1, 3.2, 1.1)
    sparkle(68, 117, 7, R_ICE)


def draw_moos():
    p_body = part("body", "soft")
    p_arm_r = part("arm_dynamite", "soft")
    p_head = part("head", "soft")
    p_helmet = part("helmet", "black")
    p_stick = part("dynamite", "black")
    p_paw_r = part("paw_dynamite", "black")
    p_claws_r = part("claws_dynamite", "none")              # they stick out over the bundle's outline
    p_arm_l = part("arm_gem", "soft")
    p_gem = part("gem", "black")
    p_paw_l = part("paw_gem", "black")
    moos_body(p_body)
    moos_head(p_head)
    moos_face()
    moos_helmet(p_helmet)
    moos_dynamite(p_arm_r, p_stick, p_paw_r, p_claws_r)
    moos_gem(p_arm_l, p_gem, p_paw_l)
    fizz()


def fizz():
    """the burning fuse: a white-hot core, a halo, long rays and flying sparks"""
    sx, sy = SPARK_M
    behind = PART <= 1                                       # only the cave and the tunnel get the halo
    d = np.hypot((X - sx) / 1.0, (Y - sy) / 0.85)
    paint((d < 22) & behind & (VAL > 0.05) & checker(), R_FIRE, 0.45)
    paint((d < 15) & behind & checker(), R_FIRE, 0.62)
    paint((d < 15) & behind & ~checker(), R_FIRE, 0.45)
    paint((d < 10.5) & behind, R_FIRE, 0.62)
    paint(line(FUSE_M, 3.6), R_BLACK, 0)
    paint(line([(x + 0.9, y) for x, y in FUSE_M], 1.6), R_STEEL, 0.75)
    paint(d < 7.5, R_FIRE, 0.75)
    paint((d < 7.5) & checker(), R_FIRE, 1.0)
    rng = np.random.RandomState(5)
    for k in range(22):
        a = rng.uniform(0, 2 * np.pi)
        r = rng.uniform(13, 30)
        ex, ey = sx + np.cos(a) * r, sy + np.sin(a) * r * 0.8
        tail = rng.uniform(2, 4.5)
        paint(line([(ex, ey), (ex - np.cos(a) * tail, ey - np.sin(a) * tail * 0.8)], 1.0), R_FIRE,
              float(rng.choice([0.6, 0.8, 0.8, 1.0])))
    for dx, dy, ln, w in ((1, 0, 30, 2.8), (0, 1, 23, 2.8), (0.71, 0.71, 11, 1.9), (0.71, -0.71, 11, 1.9)):
        for sgn in (-1, 1):
            m, _ = tube([(sx, sy), (sx + sgn * dx * ln, sy + sgn * dy * ln)], w, 0.4)
            paint(m, R_FIRE, 0.8)
            m, _ = tube([(sx, sy), (sx + sgn * dx * ln * 0.8, sy + sgn * dy * ln * 0.8)], w * 0.45, 0.3)
            paint(m, R_WHITE, 1)
    paint(ellipse(sx, sy, 4.2, 3.6), R_WHITE, 1)


# ---------------------------------------------------------------- the logo
UNIT = 4.0                                  # logo font unit in screen pixels; letters are 10 units high
STROKE = 3.3
GAP = 1.5
LOGO_TOP = 4


def box(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def rounded(x0, y0, x1, y1, c):
    """a box with chamfered corners (soften() rounds them)"""
    return [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c), (x1 - c, y1), (x0 + c, y1), (x0, y1 - c),
            (x0, y0 + c)]


S = STROKE
GLYPHS = {   # (polygons, holes) in font units, and the letter width
    "M": ([box(0, 0, S, 10), box(11.4 - S, 0, 11.4, 10),
           [(0, 0), (S, 0), (5.7, 4.9), (11.4 - S, 0), (11.4, 0), (11.4, 3.2), (5.7, 8.8), (0, 3.2)]], [], 11.4),
    "I": ([box(0, 0, S, 10)], [], S),
    "J": ([box(7.6 - S, 0, 7.6, 7), rounded(0, 3.4, 7.6, 10, 2.4)], [box(S, 0, 7.6 - S, 6.7)], 7.6),
    "N": ([box(0, 0, S, 10), box(9.6 - S, 0, 9.6, 10),
           [(0, 0), (S, 0), (9.6, 6.2), (9.6, 10), (9.6 - S, 10), (0, 3.8)]], [], 9.6),
    "O": ([rounded(0, 0, 9.8, 10, 2.6)], [rounded(S, 3.1, 9.8 - S, 6.9, 0.5)], 9.8),
    "L": ([box(0, 0, S, 10), box(0, 6.7, 7.4, 10)], [], 7.4),
}


def soften(mask, r):
    """round the corners of a mask: blur and threshold"""
    im = Image.fromarray(mask.astype(np.uint8) * 255)
    b = np.asarray(im.filter(ImageFilter.GaussianBlur(r * RW / W)), np.float32) / 255
    return b > 0.5


def shift(m, dx, dy):
    """move a sample mask by dx, dy drawing pixels (whole samples)"""
    sx, sy = int(round(dx * RW / W)), int(round(dy * RH / H))
    out = np.zeros_like(m)
    out[max(sy, 0):RH + min(sy, 0), max(sx, 0):RW + min(sx, 0)] = \
        m[max(-sy, 0):RH - max(sy, 0), max(-sx, 0):RW - max(sx, 0)]
    return out


def logo_letters():
    word = "MIJNMOL"
    total = (sum(GLYPHS[c][2] for c in word) + GAP * (len(word) - 1)) * UNIT
    x = round((W - total) / 2 - 3)
    face = np.zeros((RH, RW), bool)
    for c in word:
        polys, holes, width = GLYPHS[c]
        m = np.zeros((RH, RW), bool)
        for pts in polys:
            m |= polygon([(x + u * UNIT, LOGO_TOP + v * UNIT) for u, v in pts])
        for pts in holes:
            m &= ~polygon([(x + u * UNIT, LOGO_TOP + v * UNIT) for u, v in pts])
        face |= m
        x += (width + GAP) * UNIT
    return soften(face, 1.4)


def draw_logo():
    """MIJNMOL in chunky chrome letters: a bevelled face with a horizon, a deep blue side, a black outline and a
    shadow"""
    face = logo_letters()
    height = 10 * UNIT
    # the side: the face pushed back, down and to the right
    depth = 7
    ext = np.zeros_like(face)
    for k in range(1, depth + 1):
        ext |= shift(face, k * 0.5, k)
    ext &= ~face
    allm = face | ext
    outline = (shift(allm, 2, 0) | shift(allm, -2, 0) | shift(allm, 0, 1) | shift(allm, 0, -1)) & ~allm
    p = part("logo", "none")
    VAL[:] = VAL * (1 - 0.9 * (soften(allm, 3) | shift(allm, 4, 7)))       # shadow behind the logo
    paint(outline, R_BLACK, 0, p)
    # side faces: those under a letter are darker than those to the right of it
    t_ext = np.clip((Y - LOGO_TOP) / (height + depth), 0, 1)
    paint(ext, R_LOGO_SIDE, 0.38 - 0.1 * t_ext, p)
    side = ext & shift(face, 2, 0) & ~shift(face, 0, 2)
    paint(side, R_LOGO_SIDE, 0.62)
    paint(ext & ~shift(ext, 0, -1) & ~shift(face, 0, 1), R_LOGO_SIDE, 0.12)
    # front face: chrome, light above the horizon and darker below it
    t = np.clip((Y - LOGO_TOP) / height, 0, 1)
    v = np.where(t < 0.52, 0.62 + 0.38 * smooth(0.05, 0.5, t), 0.3 + 0.36 * smooth(0.52, 1.0, t))
    paint(face, R_LOGO, v, p)
    # bevel: edges facing up and left catch the light, edges facing down and right are dark
    up = face & ~shift(face, 0, 2)
    left = face & ~shift(face, 2, 0)
    down = face & ~shift(face, 0, -2)
    right = face & ~shift(face, -2, 0)
    paint(down | right, R_LOGO, 0.28)
    paint(up | left, R_LOGO, 1.0)
    paint(left & (t > 0.52), R_LOGO, 0.72)
    for sx, sy, size in ((25, 6, 7), (251, 9, 5)):
        sparkle(sx, sy, size, R_ICE)


def vignette():
    """the corners and the bottom edge fall off into the dark"""
    r = np.hypot((X - 150) / 175, (Y - 112) / 108)
    VAL[:] = VAL * (1 - 0.45 * smooth(0.8, 1.15, r))


def draw():
    draw_background()
    with view(MOOS_VIEW):
        draw_moos()
    vignette()
    draw_logo()


# ---------------------------------------------------------------- to multicolour pixels
BAYER = np.array([[0.125, 0.625], [0.875, 0.375]], np.float32)


def mode_of(a, exclude=None):
    best = np.zeros(a.shape[:2], a.dtype)
    cnt = np.full(a.shape[:2], -1)
    for v in np.unique(a):
        if exclude is not None and v == exclude:
            continue
        c = (a == v).sum(-1)
        upd = c > cnt
        best[upd], cnt[upd] = v, c[upd]
    return best


def downsample():
    """per multicolour pixel: the main part, its main ramp and the mean lightness"""
    def blocks(a):
        return a.reshape(PH, SUB_Y, PW, SUB_X).transpose(0, 2, 1, 3).reshape(PH, PW, -1)
    P, R, V = blocks(PART), blocks(RAMP), blocks(VAL)
    part_ = mode_of(P)
    inpart = P == part_[..., None]
    ramp_ = mode_of(np.where(inpart, R, -1), exclude=-1)
    sel = inpart & (R == ramp_[..., None])
    val = (V * sel).sum(-1) / np.maximum(sel.sum(-1), 1)
    return part_, ramp_, val


def outlines(part_, ramp_, val):
    """the edge of a part against anything behind it gets a dark line"""
    mode = np.array([{"none": 0, "black": 1, "soft": 2}[m] for _, m in PARTS])
    edge = np.zeros(part_.shape, bool)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        nb = np.roll(np.roll(part_, dy, 0), dx, 1)
        edge |= nb < part_
    m = mode[part_]
    ramp_ = ramp_.copy()
    val = val.copy()
    black = edge & ((m == 1) | ((m == 2) & (val < 0.6)))
    soft = edge & (m == 2) & ~black
    ramp_[black] = R_BLACK
    val[black] = 0
    val[soft] = val[soft] - 0.3
    return ramp_, val


def ramp_position(ramp_, val):
    n = np.array([len(c) for c in RAMP_COLOURS])[ramp_]
    return np.clip(val, 0, 1) * (n - 1)


def threshold():
    return BAYER[np.arange(PH)[:, None] % 2, np.arange(PW)[None, :] % 2]


def dither_step(frac, r, th):
    """0 or 1: take the lower or the upper colour of a step"""
    f = np.clip((frac - 0.5) / RAMP_BAND[r] + 0.5, 0, 1)
    f = np.where(RAMP_LEVELS[r] == 3, np.round(f * 2) / 2, f)
    return f > th


def quantize(ramp_, pos):
    th = threshold()
    idx = np.zeros((PH, PW), np.int32)
    lo = np.floor(pos).astype(np.int32)
    up = dither_step(pos - lo, ramp_, th)
    for r, cols in enumerate(RAMP_COLOURS):
        m = ramp_ == r
        if m.any():
            k = np.clip(lo + up, 0, len(cols) - 1)
            idx[m] = np.array(cols)[k[m]]
    return idx


def to_linear(c):
    return np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)


def lab(rgb):
    c = to_linear(np.asarray(rgb, np.float32))
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]], np.float32)
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883], np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


PLAB = lab(PAL)
PDIST = ((PLAB[:, None] - PLAB[None]) ** 2).sum(-1)


def requantize(ramp_, pos, th, want, allowed):
    """quantize pixels with only the colours in `allowed`, stepping along each pixel's own ramp"""
    out = np.zeros(ramp_.shape, np.int32)
    for i in np.ndindex(ramp_.shape):
        r = ramp_[i]
        cols = RAMP_COLOURS[r]
        avail = [k for k, c in enumerate(cols) if c in allowed]
        if not avail:
            out[i] = min(allowed, key=lambda c: PDIST[want[i], c])
            continue
        p = pos[i]
        lo = [k for k in avail if k <= p + 1e-6]
        hi = [k for k in avail if k >= p - 1e-6]
        if not lo:
            k = hi[0]
        elif not hi:
            k = lo[-1]
        elif lo[-1] == hi[0]:
            k = lo[-1]
        else:
            a, b = lo[-1], hi[0]
            k = b if dither_step((p - a) / (b - a), r, th[i]) else a
        out[i] = cols[k]
    return out


def fit_cells(idx, ramp_, pos):
    """every 4x8 cell: background + at most three colours; pick the three that keep the picture best"""
    th = threshold()
    out = idx.copy()
    clashes = 0
    for cy in range(PH // 8):
        for cx in range(PW // 4):
            sl = (slice(cy * 8, cy * 8 + 8), slice(cx * 4, cx * 4 + 4))
            blk = out[sl]
            used = np.unique(blk[blk != BG])
            if len(used) <= 3:
                continue
            clashes += 1
            best = None
            for tri in combinations(used, 3):
                cand = requantize(ramp_[sl], pos[sl], th[sl], blk, {BG, *tri})
                err = PDIST[cand, blk].sum()
                if best is None or err < best[0]:
                    best = (err, cand)
            out[sl] = best[1]
    return out, clashes


def encode(idx):
    """bitmap, screen and colour RAM bytes; a colour keeps its slot from the cell before where it can"""
    bitmap, screen, colour = [], [], []
    prev = [BLACK, BLACK, BLACK]
    for cy in range(PH // 8):
        for cx in range(PW // 4):
            blk = idx[cy * 8:cy * 8 + 8, cx * 4:cx * 4 + 4]
            used = [int(c) for c in np.unique(blk) if c != BG]
            assert len(used) <= 3
            slots = [None, None, None]
            for k in range(3):
                if prev[k] in used:
                    slots[k] = prev[k]
                    used.remove(prev[k])
            for k in range(3):
                if slots[k] is None:
                    slots[k] = used.pop(0) if used else prev[k]
            prev = slots
            pal = [BG] + slots
            screen.append((slots[0] << 4) | slots[1])
            colour.append(slots[2])
            for row in blk:
                ks = [pal.index(int(c)) if c != BG else 0 for c in row]
                bitmap.append((ks[0] << 6) | (ks[1] << 4) | (ks[2] << 2) | ks[3])
    return bitmap, screen, colour


def rle(data, esc):
    out, i = [], 0
    while i < len(data):
        j = i
        while j < len(data) and data[j] == data[i] and j - i < 255:
            j += 1
        n = j - i
        if n >= 4 or data[i] == esc:
            out += [esc, n, data[i]]
        else:
            out += data[i:j]
        i = j
    return out + [esc, 0]


def save_png(idx, name, scale=2):
    im = Image.fromarray((PAL[idx] * 255 + 0.5).astype(np.uint8))
    im.resize((PW * 2 * scale, PH * scale), Image.NEAREST).save(os.path.join(PREVIEW, name))


def main():
    ap = argparse.ArgumentParser(description="Render and pack the MIJNMOL title picture.")
    ap.add_argument("--out", metavar="DIR", default=OUT, help="output folder (default: build/gen/common)")
    ap.add_argument("--preview", action="store_true", help="also write preview PNGs to build/preview")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    draw()
    part_, ramp_, val = downsample()
    ramp_, val = outlines(part_, ramp_, val)
    pos = ramp_position(ramp_, val)
    idx = quantize(ramp_, pos)
    final, clashes = fit_cells(idx, ramp_, pos)
    bitmap, screen, colour = encode(final)
    raw = bytes(bitmap + screen + colour)
    esc = min(range(256), key=lambda v: raw.count(v))
    packed = rle(bitmap, esc) + rle(screen, esc) + rle(colour, esc)
    with open(os.path.join(args.out, "title_picture.rle"), "wb") as f:
        f.write(bytes(packed))
    with open(os.path.join(args.out, "title_picture.bin"), "wb") as f:
        f.write(raw)
    with open(os.path.join(args.out, "gen_title_picture.asm"), "w") as f:
        f.write("// made by tools/title_picture.py\n")
        f.write(f".const RLE_ESC = ${esc:02x}\n")
        f.write(f".const PIC_BG = {BG}                 // background colour ($d021) of the picture\n")
    if args.preview:
        os.makedirs(PREVIEW, exist_ok=True)
        save_png(idx, "title_picture_source.png")
        save_png(final, "title_picture.png")
        save_png(final, "title_picture_x4.png", 4)
    print(f"title picture: {clashes} cells needed fixing, 10000 bytes -> {len(packed)} bytes packed (esc ${esc:02x})")


if __name__ == "__main__":
    main()
