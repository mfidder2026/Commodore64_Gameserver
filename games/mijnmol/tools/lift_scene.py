#!/usr/bin/env python3
"""The MIJNMOL lift scene: the moles ride an iron cage down the mine shaft before each level.

    python3 tools/lift_scene.py [--out DIR] [--preview]

Writes into DIR (default build/gen/common):
    lift_chars.bin    LIFT_NCHARS x 8 bytes: multicolour characters for screen codes 160 .. 160+LIFT_NCHARS-1
    lift_map.bin      LIFT_H x 40 bytes: the shaft as screen codes, row by row; row LIFT_H-1 joins row 0
    lift_colors.bin   40 bytes: colour RAM per column, 0-7 (the code adds 8 for multicolour)
    lift_sprites.bin  LIFT_NSPRITES x 64 bytes: the sprite images (loaded at $5800)
    gen_lift.asm      Kick Assembler constants: colours, sprite indices, positions, cable and panel
--preview also writes build/preview/lift_scene.png (the composed screen in the C64 palette, doubled: left while
descending with one mole, right on arrival with four moles and the level panel) and lift_scene_parts.png (the
characters and sprites, enlarged).

The scene, seen from the front: a timbered shaft. Square corner posts hold cross beams with iron bolts; two
steel guide rails run down the middle, held by clamps. Rock walls of boulders with gold veins (crystals and
copper in one column each) frame the shaft; the far wall lies in darkness, except where the two lanterns that
hang under the beams light up the stones, the posts and the timber around them. A side tunnel with a lamp far
inside opens on the left, a ladder runs down on the right. The cage is a riveted iron cage painted red oxide,
with a steel rope socket, a lamp and a barred gate; up to four moles look out over the gate.

How it is made: everything sits on the character grid, so the map needs no lossy reduction. The rock is
packed from boulder tiles of 1 x 1 to 3 x 2 characters (a few shapes, drawn once per lighting: lit, ordinary,
dark), the timber, iron, lanterns and tunnel are character art. The map loops: the rock walls are packed on a
ring of LIFT_H rows, the far wall in the two bands between the beams. Deterministic.

Colour RAM is the same in every row of a column (the scroll code does not move it), so the art plans for that:
%11 is yellow almost everywhere (lamp light, gold, timber highlights), cyan in the columns of the rails and the
rope (steel), and cyan and green in one column of each rock wall (the boulders' glints and veins there become
crystals and copper ore).
"""
import argparse
import os
import random
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
GAME = os.path.dirname(HERE)
OUT = os.path.join(GAME, "build", "gen", "common")
PREVIEW = os.path.join(GAME, "build", "preview")

# C64 colours (Pepto), as in make_data.py
PALETTE = [0x000000, 0xFFFFFF, 0x68372B, 0x70A4B2, 0x6F3D86, 0x588D43, 0x352879, 0xB8C76F,
           0x6F4F25, 0x433900, 0x9A6759, 0x444444, 0x6C6C6C, 0x9AD284, 0x6C5EB5, 0x959595]
PAL = np.array([((c >> 16) & 255, (c >> 8) & 255, c & 255) for c in PALETTE], np.float64)
BLACK, WHITE, RED, CYAN, PURPLE, GREEN, BLUE, YELLOW, ORANGE, BROWN, LRED, DGREY, GREY, LGREEN, LBLUE, LGREY = \
    range(16)

# ------------------------------------------------------------------ scene colours
BG, MC1, MC2 = BLACK, DGREY, ORANGE        # $d021, $d022 (%01: stone, shadow), $d023 (%10: timber, lit rock)
SPR_MC1, SPR_MC2 = YELLOW, LRED            # $d025 (%01 in multicolour sprites), $d026 (%11)
BORDER = BLACK                             # $d020
MOLE_COLORS = [GREY, RED, LBLUE, LGREEN]   # fur of the moles (the sprites' own colour)

FIRST_CODE = 160                           # our characters start at screen code 160
MAXCHARS = 96
H = 24                                     # rows in the map (it loops)
MW, MH = 160, H * 8                        # the map in multicolour pixels

# colour RAM per column (0-7)
STEEL_COLS = (13, 25)
CABLE_COL = 19
COLRAM = [YELLOW] * 40
for _c in STEEL_COLS + (CABLE_COL,):
    COLRAM[_c] = CYAN
CRYSTAL_COL = 2                            # veins and glints in this column are crystals
COPPER_COL = 37                            # ... and copper ore in this one
COLRAM[CRYSTAL_COL] = CYAN
COLRAM[COPPER_COL] = GREEN

# ------------------------------------------------------------------ geometry (character cells)
OUTER_L = range(0, 6)                      # rock left of the timber frame
POST_L = (6, 7)                            # left corner post
POST_R = (32, 33)                          # right corner post
OUTER_R = range(34, 40)                    # rock right of the timber frame
RAIL_COLS = (13, 25)                       # steel guide rails (the cage's guide shoes run on them)
BEAM_ROWS = (3, 15)                        # cross beams
LADDER = (26, 27)                          # ladder on the far wall, right
TUNNEL = (10, 9, 3, 3)                     # side tunnel: column, row, width, height (the lintel is the top row)
LANTERNS = [(11, 4), (28, 16)]             # lanterns under the beams: left column, top row (2 x 2 characters)
FAR_LEFT = range(8, 13)                    # far wall left of the rails
DEEP = range(14, 25)                       # far wall behind the cage: darkest
FAR_RIGHT = range(28, 32)                  # far wall right of the ladder

# ------------------------------------------------------------------ helpers
def hash2(i, j, seed):
    i = np.asarray(i, np.int64)
    j = np.asarray(j, np.int64)
    n = (i * 374761393 + j * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF).astype(np.float64) / 16777216.0


def art(text):
    """Text art (digits 0-3, one line per pixel row) as an array of levels."""
    rows = text.strip("\n").split("\n")
    assert len(set(len(r) for r in rows)) == 1, text
    return np.array([[int(c) for c in r] for r in rows], np.int64)


def stamp(lvl, row, col, pat):
    """Put a pattern of whole characters with its top left at character (row, col); rows wrap."""
    for j in range(pat.shape[0] // 8):
        y0 = ((row + j) % H) * 8
        lvl[y0:y0 + 8, col * 4:col * 4 + pat.shape[1]] = pat[j * 8:j * 8 + 8]


# ------------------------------------------------------------------ rock
# The rock is built from boulder tiles of 1 x 1 to 3 x 2 characters, packed on the character grid. A tile is
# one boulder: an irregular rounded shape, lit from the upper left, with a dark lower right edge. Every lighting
# (near a lantern, ordinary, in the dark) draws the same shapes, and only the tiles that are used cost
# characters.
ROCK_STYLES = {
    # body, lit rim, shaded rim (levels); how much of the edge is lit; glints (%11) on the lit rim
    "lit": dict(body=2, rim=3, shade=1, lit=0.25, glint=0.0),                    # in a lantern's light
    "rock": dict(body=1, rim=2, shade=0, lit=0.25, glint=0.12),                  # ordinary
    "deep": dict(body=0, rim=1, shade=0, lit=0.75, glint=0.0, light=(-0.2, -0.98)),   # in the dark
}
ROCK_SHAPES = {(2, 2): 3, (3, 2): 2, (2, 1): 2, (1, 1): 1, (1, 2): 1}   # shape: variants
ORE_CHANCE = 0.15                          # share of 2 x 2 boulders with an ore vein (0.35 on the
                                           # crystal and copper columns)
ROCK_LIGHT = 104                           # far wall stones nearer to a lantern than this (pixels) show
ROCK_SIZES = [(2, 2, 2.0), (3, 2, 1.5), (2, 1, 0.8), (1, 1, 0.1), (1, 2, 0.2)]


def boulder(w, h, seed, st):
    """One boulder filling a tile of w x h characters (8h x 4w levels), lit from the upper left."""
    rng = random.Random(seed * 7919 + w * 31 + h)
    hp, wp = 8 * h, 4 * w
    yy, xx = np.mgrid[0:hp, 0:wp]
    sx, sy = xx * 2 + 1.0, yy + 0.5                       # screen pixel centres
    cx = 4 * w + rng.uniform(-0.6, 0.6)
    cy = 4 * h + rng.uniform(-0.4, 0.8)
    rx, ry = 4 * w - 1.0, 4 * h - 0.6
    dx, dy = (sx - cx) / rx, (sy - cy) / ry
    ang = np.arctan2(dy, dx)
    wob = sum(0.14 * np.sin(k * ang + rng.uniform(0, 6.3)) / k ** 0.5 for k in (2, 3, 5))
    rr = (np.abs(dx) ** 2.3 + np.abs(dy) ** 2.3) ** (1 / 2.3)
    solid = (rr < 1 + wob) & (sx > 1) & (sx < 8 * w - 1) & (sy > 0.6) & (sy < 8 * h - 0.6)
    sp = np.pad(solid, 2, constant_values=False)
    edge1 = solid & ~(sp[1:hp + 1, 2:wp + 2] & sp[3:hp + 3, 2:wp + 2] &        # a neighbour is outside
                      sp[2:hp + 2, 1:wp + 1] & sp[2:hp + 2, 3:wp + 3])
    nrm = np.hypot(dx, dy) + 1e-9
    lx, ly = st.get("light", (-0.5, -0.86))
    f = (dx * lx + dy * ly) / nrm                         # > 0: this side of the boulder faces the light
    out = np.where(solid, st["body"], 0)
    out[edge1 & (f > st["lit"])] = st["rim"]
    out[edge1 & (f < -0.55)] = st["shade"]
    # glints on the lit edge (colour RAM: yellow gold, cyan crystal or green copper)
    if st["glint"]:
        for y, x in np.argwhere(edge1 & (f > 0.6)):
            if rng.random() < st["glint"] * 0.35:
                out[y, x] = 3
    return out


def rock_tiles(style):
    """The boulder tiles of a lighting: (w, h) -> list of variants; "rock" also has an "ore" tile."""
    st = ROCK_STYLES[style]
    tiles = {(w, h): [boulder(w, h, k, st) for k in range(n)] for (w, h), n in ROCK_SHAPES.items()}
    if style == "rock":                     # a boulder with an ore vein: gold, crystal or copper by column
        ore = tiles[(2, 2)][0].copy()
        for y, x in ((3, 6), (4, 6), (5, 5), (6, 5), (7, 4), (8, 4), (8, 3), (9, 3), (10, 2), (11, 2), (12, 1)):
            if ore[y, x]:
                ore[y, x] = 3
                if ore[y + 1, x] and (y + 1, x) not in ((4, 6), (6, 5), (8, 4), (9, 3), (11, 2)):
                    ore[y + 1, x] = 0
        tiles["ore"] = ore
    return tiles


def light_at(col, row, w, h, band=None):
    """How a stone is lit: distance (screen pixels) from its centre to the nearest lantern; the beams block
    the light of a lantern for the far wall above them (band: the rows of that part of the far wall)."""
    sx, sy = (col + w / 2.0) * 8, (row + h / 2.0) * 8
    best = 1e9
    for lc, lr in LANTERNS:
        if band is not None and lr not in band:
            continue
        dy = (sy - (lr * 8 + 8) + MH / 2) % MH - MH / 2
        best = min(best, np.hypot(sx - (lc * 8 + 8), dy * 1.3))
    return best


def lay_tile(lvl, row, col, w, h, tiles, seed, variant=None):
    """Stamp a boulder tile; the variant (and now and then an ore vein) is picked from the position."""
    opts = tiles[(w, h)]
    k = int(hash2(row, col, seed) * len(opts)) if variant is None else variant
    chance = 0.35 if col <= CRYSTAL_COL < col + w or col <= COPPER_COL < col + w else ORE_CHANCE
    if "ore" in tiles and (w, h) == (2, 2) and variant is None and hash2(row, col, seed + 1) < chance:
        stamp(lvl, row, col, tiles["ore"])
    else:
        stamp(lvl, row, col, opts[k])


def pack_varied(free, sizes, seed, wrap=False, pre=(), tries=16):
    """pack() with the seed (of `tries`) whose stones least often repeat the shape of the stone next to them."""
    best = None
    for t in range(tries):
        stones = pack(free, sizes, seed * 1000 + t, wrap, pre)
        if stones is None:
            continue
        nr = free.shape[0]
        same = 0
        for i, (r, c, w, h) in enumerate(stones):
            for (r2, c2, w2, h2) in stones[i + 1:]:
                if (w, h) == (w2, h2) and ((c == c2 and ((r + h) % nr == r2 or (r2 + h2) % nr == r)) or
                                           (r == r2 and (c + w == c2 or c2 + w2 == c))):
                    same += 1
        if best is None or same < best[0]:
            best = (same, stones)
    assert best, "no packing"
    return best[1]


def pack(free, sizes, seed, wrap=False, pre=()):
    """Cover the True cells of `free` (rows x cols; rows wrap if `wrap`) with stones. sizes: (w, h, weight).
    Returns [(row, col, w, h)], or None if the search gives up. Backtracking in a seeded random order."""
    rng = random.Random(seed)
    nr, nc = free.shape
    occ = ~free.copy()
    stones = []

    def cells(r, c, w, h):
        return [((r + j) % nr, c + i) for j in range(h) for i in range(w)]

    def fits(r, c, w, h):
        if c + w > nc or (not wrap and r + h > nr) or h > nr:
            return False
        return not any(occ[p] for p in cells(r, c, w, h))

    for s in pre:
        assert fits(*s), s
        for p in cells(*s):
            occ[p] = True
        stones.append(tuple(s))
    order = [(r, c) for r in range(nr) for c in range(nc)]
    sys.setrecursionlimit(max(10000, sys.getrecursionlimit()))
    budget = [20000]                                  # give up on hopeless layouts

    def solve(k):
        budget[0] -= 1
        if budget[0] < 0:
            return False
        while k < len(order) and occ[order[k]]:
            k += 1
        if k == len(order):
            return True
        r, c = order[k]
        cand = [s for s in sizes if fits(r, c, s[0], s[1])]
        cand.sort(key=lambda s: -rng.random() ** (1.0 / s[2]))
        for w, h, _ in cand:
            for p in cells(r, c, w, h):
                occ[p] = True
            stones.append((r, c, w, h))
            if solve(k + 1):
                return True
            stones.pop()
            for p in cells(r, c, w, h):
                occ[p] = False
        return False

    return stones if solve(0) else None


# ------------------------------------------------------------------ timber, iron and steel (character art)
BEAM = art("0000\n3333\n2222\n2222\n2222\n2222\n1111\n0000")
BEAM_DIM = art("0000\n2222\n2222\n2222\n2222\n2222\n1111\n0000")          # in the rope's (cyan) column
BEAM_GRAIN = [art("0000\n3333\n2222\n2112\n2222\n2222\n1111\n0000"),
              art("0000\n3333\n2222\n2222\n1122\n2222\n1111\n0000")]
BEAM_BOLT = art("0000\n3333\n2002\n2312\n2112\n2002\n1111\n0000")
CLAMP_L = art("0031\n2131\n2131\n2131\n2131\n2131\n1131\n0031")            # the rail in front of the beam
CLAMP_R = art("1300\n1312\n1312\n1312\n1312\n1312\n1311\n1300")
RAIL_L = art("0031\n" * 8)                                                   # steel: cyan in colour RAM
RAIL_R = art("1300\n" * 8)
SHOE = art("""
00000000
01111110
01311310
01111110
01111110
01311310
01111110
00000000""")
POST = ["01222230", "01212230", "01222230", "01222230", "01221230", "01222230", "01222230", "01122230"]
LADDER_ART = art("""
21000021
21000021
21000021
21000021
21222221
21111121
21000021
21000021""")
LANTERN = """
00011000
00011000
00011000
00122100
01222210
00111100
01333310
13333331
13333331
13333331
01333310
00111100
00122100
00011000
00000000
00000000"""
def tunnel_art():
    """The side tunnel: a timber portal, a lamp far inside, rails running into the dark."""
    t = art("""
000000000000
033333333330
022222212220
022122222220
011111111110
000000000000
021000000120
021000000120
021000000120
021000000120
021000000120
021000000120
021002200120
021003300120
021002200120
021000000120
021000000120
021000000120
021010010120
021010010120
021010010120
021200002120
021200002120
011111111110""")

    assert t.shape == (TUNNEL[3] * 8, TUNNEL[2] * 4)
    return t


def paint():
    """The shaft as MH x MW levels 0-3, built on the character grid (it loops vertically)."""
    lvl = np.zeros((MH, MW), np.int64)
    tiles = {k: rock_tiles(k) for k in ROCK_STYLES}

    # ---- the rock at the sides: a ring of H rows, so it loops
    for cols, seed in ((OUTER_L, 3), (OUTER_R, 4)):
        free = np.ones((H, len(cols)), bool)
        for r, c, w, h in pack_varied(free, ROCK_SIZES[:3], seed):
            mid = cols[0] + c + w / 2.0
            style = "deep" if mid < 1.5 or mid > 38.5 else "rock"      # dark at the screen edges
            lay_tile(lvl, r, cols[0] + c, w, h, tiles[style], seed)

    # ---- the far wall: two bands between the beams; dark, except around the lanterns
    taken = set()
    for c, r in LANTERNS:
        taken |= {(r + j, c + i) for j in range(2) for i in range(2)}
    tc, tr, tw, th = TUNNEL
    taken |= {(tr + j, tc + i) for j in range(th) for i in range(tw)}
    regions = [(list(FAR_LEFT), False), (list(DEEP), True), (list(FAR_RIGHT), False)]
    nb = BEAM_ROWS[1] - BEAM_ROWS[0] - 1
    for b, top in enumerate((BEAM_ROWS[0] + 1, BEAM_ROWS[1] + 1)):
        for k, (cols, deep) in enumerate(regions):
            free = np.array([[((top + j) % H, c) not in taken for c in cols] for j in range(nb)])
            # the stones in a lantern's light: up to three of the same 2 x 2 boulder, so they share characters
            pre = []
            for lc, lr in LANTERNS:
                if top <= lr < top + nb and not deep:
                    for c0, r0 in ((lc + 2, lr), (lc - 2, lr), (lc, lr + 2), (lc + 2, lr + 2), (lc - 2, lr + 2)):
                        if all(c0 + i in cols and free[r0 - top + j, cols.index(c0 + i)] and
                               (r0 - top + j, cols.index(c0 + i)) not in
                               {(a + jj, b + ii) for a, b, ww, hh in pre for jj in range(hh) for ii in range(ww)}
                               for i in range(2) for j in range(2)) and len(pre) < 3:
                            pre.append((r0 - top, cols.index(c0), 2, 2))
            for r, c, w, h in pack_varied(free, ROCK_SIZES, 100 + 10 * b + k, pre=pre):
                d = light_at(cols[c], top + r, w, h, range(top, top + nb))
                if deep or d >= ROCK_LIGHT:
                    style = "deep"
                else:
                    style = "lit" if (r, c, w, h) in pre else "rock"
                lay_tile(lvl, top + r, cols[c], w, h, tiles[style], 7 + b, 0 if style == "lit" else None)

    # ---- corner posts, lit near the lanterns
    for row in range(H):
        for (c0, c1), lc, lr in ((POST_L, *LANTERNS[0]), (POST_R, *LANTERNS[1])):
            hot = lr - 1 <= row <= lr + 4
            p = art("\n".join(s if hot else s.replace("3", "2") for s in POST))
            if c0 > 20:
                p = p[:, ::-1]
            stamp(lvl, row, c0, p)

    # ---- rails and the ladder
    for row in range(H):
        stamp(lvl, row, RAIL_COLS[0], RAIL_L)
        stamp(lvl, row, RAIL_COLS[1], RAIL_R)
        stamp(lvl, row, LADDER[0], LADDER_ART)

    # ---- cross beams with iron shoes at the posts, bolts, and clamps holding the rails
    for br in BEAM_ROWS:
        stamp(lvl, br, POST_L[0], SHOE)
        stamp(lvl, br, POST_R[0], SHOE)
        for c in range(POST_L[1] + 1, POST_R[0]):
            if c == RAIL_COLS[0]:
                p = CLAMP_L
            elif c == RAIL_COLS[1]:
                p = CLAMP_R
            elif c == CABLE_COL:
                p = BEAM_DIM
            elif c in (8, 12, 14, 24, 26, 31):
                p = BEAM_BOLT
            elif c in (10, 16, 22, 29):
                p = BEAM_GRAIN[(c // 6) % 2]
            else:
                p = BEAM
            stamp(lvl, br, c, p)

    # ---- the side tunnel and the lanterns
    stamp(lvl, TUNNEL[1], TUNNEL[0], tunnel_art())
    for c, r in LANTERNS:
        stamp(lvl, r, c, art(LANTERN))
    return lvl


# ------------------------------------------------------------------ characters
def cells_of(lvl):
    """The map as H x 40 cells of 8 x 4 levels."""
    return lvl.reshape(H, 8, 40, 4).transpose(0, 2, 1, 3)


def char_bytes(p):
    """8 x 4 levels to 8 bytes (two bits per pixel, leftmost pixel in bits 7-6)."""
    return bytes(int(p[r, 0]) << 6 | int(p[r, 1]) << 4 | int(p[r, 2]) << 2 | int(p[r, 3]) for r in range(8))


# the hoisting rope: the same in every pixel row, so it does not seem to move while the walls scroll;
# dark grey and cyan (the rope's column has cyan in colour RAM), black on both sides
CABLE = art("0130\n" * 8)

# the panel border: a timber frame around a black slate (the inside is the font's space, hires)
PANEL_ART = {
    "tl": "0000\n0111\n0133\n0132\n0132\n0132\n0132\n0132",
    "t": "0000\n1111\n3333\n2222\n2222\n1111\n0000\n0000",
    "tr": "0000\n1110\n3310\n2310\n2310\n2310\n2310\n2310",
    "l": "0132\n0132\n0132\n0132\n0132\n0132\n0132\n0132",
    "r": "2310\n2310\n2310\n2310\n2310\n2310\n2310\n2310",
    "bl": "0132\n0132\n0132\n0132\n0133\n0111\n0000\n0000",
    "b": "0000\n0000\n1111\n2222\n2222\n3333\n1111\n0000",
    "br": "2310\n2310\n2310\n2310\n3310\n1110\n0000\n0000",
}
PANEL_ORDER = ["tl", "t", "tr", "l", "r", "bl", "b", "br"]


# ------------------------------------------------------------------ sprites
# multicolour: . transparent, y = $d025 (yellow), c = own colour, p = $d026 (light red)
# hires:       . transparent, # = own colour
MOLE = """
.....yy.....
...yyyyyy...
..yyy..yyy..
..yy.yy.yy..
..yyy..yyy..
.yyyyyyyyyy.
..cccccccc..
.cc.cccc.cc.
.cc.cccc.cc.
.cc.cccc.cc.
.cccccccccc.
.ccccppcccc.
.pccppppccp.
.cccppppccc.
..cc.yy.cc..
p..ccyycc..p
pp.cccccc.pp
ppcccccccpp.
.pp......pp.
............
............""".replace("ppcccccccpp.", "pppccccccppp")

# eyes closed: a short dark line instead of the tall eyes
MOLE_BLINK = MOLE.replace(".cc.cccc.cc.\n.cc.cccc.cc.\n.cc.cccc.cc.",
                          ".cccccccccc.\n.cccccccccc.\n.c..cccc..c.", 1)


def make_cage_body():
    """The cage body: 24 x 21 multicolour pixels over two sprites, both expanded in x and y (96 x 42 screen
    pixels, each pixel 4 x 2). Own colour black: the inside is dark, so the moles' eyes (transparent) show
    black. The iron is red oxide paint (light red) with yellow trim and rivets. Rows: 0-2 roof, 3-11 inside,
    12 gate rail, 13-17 barred gate, 18-19 floor. Columns 0 and 23 hold the guide shoes around the rails."""
    g = [["."] * 24 for _ in range(21)]

    def h(v, u0, u1, ch):
        for u in range(u0, u1 + 1):
            g[v][u] = ch

    h(0, 1, 22, "y")                        # roof: lit edge, red plate with rivets, dark underside
    h(0, 10, 13, "c")                       # (the lamp stands here)
    h(1, 0, 23, "p")
    for u in (3, 6, 17, 20):
        g[1][u] = "y"
    h(2, 0, 23, "c")
    for v in range(3, 12):                  # the inside, between two corner posts
        h(v, 1, 22, "c")
        g[v][1] = g[v][22] = "p"
    g[3][2] = g[3][21] = "p"                # corner gussets
    h(12, 1, 22, "y")                       # gate rail
    bars = (5, 8, 11, 12, 15, 18)           # two gate leaves meet in the middle
    for v in range(13, 18):
        h(v, 1, 22, "c")
        g[v][1] = g[v][22] = "p"
        for u in bars:
            g[v][u] = "p"
    h(15, 2, 21, "p")
    for u in bars:
        g[15][u] = "y"
    h(18, 0, 23, "p")                       # floor with rivets, dark underside
    for u in (3, 6, 9, 14, 17, 20):
        g[18][u] = "y"
    h(19, 1, 22, "c")
    g[1][0] = g[1][23] = "y"                # guide shoes on the rails
    g[18][0] = g[18][23] = "y"
    return ["".join(r) for r in g]


# The steel top: rope socket, crosshead, two chains down to the roof and the cage lamp under its hood;
# 12 x 21 multicolour pixels expanded in x and y (48 x 42 screen pixels, only the top 14 used), own colour grey
CAGE_TOP = """
.....cc.....
.....cc.....
....cccc....
....cppc....
.ccccccccccc
.c...cc...c.
.p..cyyc..p.
............
............
............
............
............
............
............
............
............
............
............
............
............
............""".replace(".ccccccccccc", "cccccccccccc")


def mc_rows(art, width=12):
    rows = [r.ljust(width, ".") for r in art.strip("\n").split("\n")]
    assert len(rows) == 21 and all(len(r) == width for r in rows), (len(rows), art)
    return rows


def mc_bytes(rows):
    m = {".": 0, "y": 1, "c": 2, "p": 3}
    out = bytearray()
    for r in rows:
        bits = 0
        for ch in r:
            bits = bits << 2 | m[ch]
        out += bits.to_bytes(3, "big")
    return bytes(out) + b"\0"


def hires_bytes(mask):
    out = bytearray()
    for r in mask:
        bits = 0
        for v in r:
            bits = bits << 1 | int(bool(v))
        out += bits.to_bytes(3, "big")
    return bytes(out) + b"\0"


# ------------------------------------------------------------------ layout (screen pixels; VIC x = +24, y = +50)
CABLE_ROWS = 6                # rope in screen rows 0..5; its lower end (y 44..51 depending on the fine scroll)
TOP_Y = 44                    # always hides in the rope socket at the top of the cage
BODY_Y = 58                   # top of the cage body
# the cage sprites, in priority order (the code gives cage k a lower hardware number than cage k+1)
CAGE_SPRITES = [
    dict(name="cage_top", x=132, y=TOP_Y, mc=True, color=GREY, xexp=1, yexp=1, front=0),
    dict(name="cage_left", x=108, y=BODY_Y, mc=True, color=BLACK, xexp=1, yexp=1, front=0),
    dict(name="cage_right", x=156, y=BODY_Y, mc=True, color=BLACK, xexp=1, yexp=1, front=0),
]
MOLE_Y = BODY_Y + 6           # top of the mole sprites (paws on the gate rail)
MOLE_CENTRES = {1: [156], 2: [146, 166], 3: [136, 156, 176], 4: [126, 146, 166, 186]}
PANEL = (10, 14, 29, 20)      # x0, y0, x1, y1 (inclusive, character cells)
PANEL_ROWS = (15, 17, 19)     # the three text lines
PANEL_COL = YELLOW            # colour RAM of the border cells (the code adds 8)
PANEL_TEXTCOL = WHITE
SAMPLE_TEXT = ("LEVEL 3", "LONG TUNNELS", "LIVES 4")


def build_sprites():
    body = mc_rows("\n".join(make_cage_body()), 24)
    images = {
        "cage_top": mc_rows(CAGE_TOP),
        "cage_left": [r[:12] for r in body],
        "cage_right": [r[12:] for r in body],
        "mole": mc_rows(MOLE),
        "mole_blink": mc_rows(MOLE_BLINK),
    }
    order = [s["name"] for s in CAGE_SPRITES] + ["mole", "mole_blink"]
    data = b""
    for k in order:
        v = images[k]
        data += hires_bytes(v) if isinstance(v, np.ndarray) else mc_bytes(v)
    return images, order, data


# ------------------------------------------------------------------ preview
GLYPHS = {
    " ": "........|........|........|........|........|........|........|........",
    "A": "...##...|..####..|.##..##.|.######.|.##..##.|.##..##.|.##..##.|........",
    "B": ".#####..|.##..##.|.##..##.|.#####..|.##..##.|.##..##.|.#####..|........",
    "C": "..####..|.##..##.|.##.....|.##.....|.##.....|.##..##.|..####..|........",
    "D": ".####...|.##.##..|.##..##.|.##..##.|.##..##.|.##.##..|.####...|........",
    "E": ".######.|.##.....|.##.....|.####...|.##.....|.##.....|.######.|........",
    "F": ".######.|.##.....|.##.....|.####...|.##.....|.##.....|.##.....|........",
    "G": "..####..|.##..##.|.##.....|.##.###.|.##..##.|.##..##.|..####..|........",
    "H": ".##..##.|.##..##.|.##..##.|.######.|.##..##.|.##..##.|.##..##.|........",
    "I": "..####..|...##...|...##...|...##...|...##...|...##...|..####..|........",
    "J": "...####.|....##..|....##..|....##..|....##..|.##.##..|..###...|........",
    "K": ".##..##.|.##.##..|.####...|.###....|.####...|.##.##..|.##..##.|........",
    "L": ".##.....|.##.....|.##.....|.##.....|.##.....|.##.....|.######.|........",
    "M": ".##...##|.###.###|.#######|.##.#.##|.##...##|.##...##|.##...##|........",
    "N": ".##..##.|.###.##.|.######.|.######.|.##.###.|.##..##.|.##..##.|........",
    "O": "..####..|.##..##.|.##..##.|.##..##.|.##..##.|.##..##.|..####..|........",
    "P": ".#####..|.##..##.|.##..##.|.#####..|.##.....|.##.....|.##.....|........",
    "Q": "..####..|.##..##.|.##..##.|.##..##.|.##..##.|..####..|....###.|........",
    "R": ".#####..|.##..##.|.##..##.|.#####..|.####...|.##.##..|.##..##.|........",
    "S": "..####..|.##..##.|.##.....|..####..|.....##.|.##..##.|..####..|........",
    "T": ".######.|...##...|...##...|...##...|...##...|...##...|...##...|........",
    "U": ".##..##.|.##..##.|.##..##.|.##..##.|.##..##.|.##..##.|..####..|........",
    "V": ".##..##.|.##..##.|.##..##.|.##..##.|.##..##.|..####..|...##...|........",
    "W": ".##...##|.##...##|.##...##|.##.#.##|.#######|.###.###|.##...##|........",
    "X": ".##..##.|.##..##.|..####..|...##...|..####..|.##..##.|.##..##.|........",
    "Y": ".##..##.|.##..##.|.##..##.|..####..|...##...|...##...|...##...|........",
    "Z": ".######.|.....##.|....##..|...##...|..##....|.##.....|.######.|........",
    "0": "..####..|.##..##.|.##.###.|.###.##.|.##..##.|.##..##.|..####..|........",
    "1": "...##...|...##...|..###...|...##...|...##...|...##...|.######.|........",
    "2": "..####..|.##..##.|.....##.|....##..|..##....|.##.....|.######.|........",
    "3": "..####..|.##..##.|.....##.|...###..|.....##.|.##..##.|..####..|........",
    "4": ".....##.|....###.|...####.|.##..##.|.#######|.....##.|.....##.|........",
    "5": ".######.|.##.....|.#####..|.....##.|.....##.|.##..##.|..####..|........",
    "6": "..####..|.##..##.|.##.....|.#####..|.##..##.|.##..##.|..####..|........",
    "7": ".######.|.##..##.|....##..|...##...|...##...|...##...|...##...|........",
    "8": "..####..|.##..##.|.##..##.|..####..|.##..##.|.##..##.|..####..|........",
    "9": "..####..|.##..##.|.##..##.|..#####.|.....##.|.##..##.|..####..|........",
}


def glyph(ch):
    g = GLYPHS.get(ch, GLYPHS[" "])
    return np.array([[c == "#" for c in r] for r in g.split("|")], bool)


def render(charset, scr, colram, sprites, fine=3):
    """The visible screen as 320 x 200 RGB. charset: code -> 8x4 levels; scr: 25 x 40 entries, each a code
    or a text character (font, hires); colram: 25 x 40. fine: $d011 fine scroll (24-row mode)."""
    img = np.zeros((216, 320, 3))
    off = fine - 3 + 8
    for r in range(25):
        for c in range(40):
            code, cr = scr[r][c], colram[r][c]
            y0 = r * 8 + off
            if isinstance(code, str):
                g = glyph(code)
                img[y0:y0 + 8, c * 8:c * 8 + 8] = np.where(g[..., None], PAL[cr & 7], PAL[BG])
                continue
            p = charset[code]
            if cr >= 8:
                lut = np.array([PAL[BG], PAL[MC1], PAL[MC2], PAL[cr & 7]])
                img[y0:y0 + 8, c * 8:c * 8 + 8] = np.repeat(lut[p], 2, axis=1)
            else:
                bits = np.unpackbits(np.frombuffer(char_bytes(p), np.uint8)).reshape(8, 8)
                img[y0:y0 + 8, c * 8:c * 8 + 8] = np.where(bits[..., None] == 1, PAL[cr], PAL[BG])
    img = img[8:208].copy()
    for spr in sorted(sprites, key=lambda s: -s["hw"]):          # back to front
        draw_sprite(img, spr)
    img[:4] = PAL[BORDER]                                         # 24-row mode: the border covers 4 lines at
    img[196:] = PAL[BORDER]                                       # the top and the bottom
    return img


def draw_sprite(img, s):
    sx, sy = (2 if s["xexp"] else 1), (2 if s["yexp"] else 1)
    hgt, wid = img.shape[:2]
    if s["mc"]:
        cmap = {"y": PAL[SPR_MC1], "c": PAL[s["color"]], "p": PAL[SPR_MC2]}
        for r, line in enumerate(s["img"]):
            for i, ch in enumerate(line):
                if ch != ".":
                    y, x = s["y"] + r * sy, s["x"] + i * 2 * sx
                    img[max(y, 0):min(y + sy, hgt), max(x, 0):min(x + 2 * sx, wid)] = cmap[ch]
    else:
        m = s["img"]
        for r in range(m.shape[0]):
            for i in range(m.shape[1]):
                if m[r, i]:
                    y, x = s["y"] + r * sy, s["x"] + i * sx
                    img[max(y, 0):min(y + sy, hgt), max(x, 0):min(x + sx, wid)] = PAL[s["color"]]


def scene_sprites(images, nmoles, blink=(), sway=0):
    out = []
    for k, cs in enumerate(CAGE_SPRITES):
        out.append(dict(hw=(k if cs["front"] else 4 + k), img=images[cs["name"]], mc=cs["mc"],
                        color=cs["color"], x=cs["x"] + sway, y=cs["y"], xexp=cs["xexp"], yexp=cs["yexp"]))
    for k, cx in enumerate(MOLE_CENTRES[nmoles]):
        out.append(dict(hw=0.5 + k, img=images["mole_blink" if k in blink else "mole"], mc=True,
                        color=MOLE_COLORS[k], x=cx - 12 + sway, y=MOLE_Y, xexp=False, yexp=False))
    return out


def screen_from_map(scr_map, start):
    """The screen as the code keeps it: rows 0..24 hold map rows start..start+24, the rope stamped on top."""
    scr = [[int(scr_map[(start + r) % H][c]) for c in range(40)] for r in range(25)]
    for r in range(CABLE_ROWS):
        scr[r][CABLE_COL] = CABLE_CODE[0]
    colr = [[COLRAM[c] + 8 for c in range(40)] for _ in range(25)]
    return scr, colr


CABLE_CODE = [0]


def preview(path, charset, scr_map, codes, images, panel_text=SAMPLE_TEXT):
    from PIL import Image
    # left: descending, one mole, between two character steps, cage swayed
    scr, colr = screen_from_map(scr_map, 5)
    a = render(charset, scr, colr, scene_sprites(images, 1, sway=1), fine=6)
    # right: arrived, four moles (one blinking), panel
    scr, colr = screen_from_map(scr_map, 17)
    x0, y0, x1, y1 = PANEL
    for r in range(y0, y1 + 1):
        for c in range(x0, x1 + 1):
            key = ("t" if r == y0 else "b" if r == y1 else "") + ("l" if c == x0 else "r" if c == x1 else "")
            if key:
                scr[r][c] = codes["panel_" + key]
                colr[r][c] = PANEL_COL + 8
            else:
                scr[r][c] = " "
                colr[r][c] = PANEL_TEXTCOL
    for row, text in zip(PANEL_ROWS, panel_text):
        c0 = x0 + 1 + (x1 - x0 - 1 - len(text)) // 2
        for k, ch in enumerate(text):
            scr[row][c0 + k] = ch
    b = render(charset, scr, colr, scene_sprites(images, 4, blink=(2,)), fine=3)
    gap = np.full((200, 12, 3), 40.0)
    both = np.concatenate([a, gap, b], 1)
    im = Image.fromarray(both.astype(np.uint8))
    im.resize((im.width * 2, im.height * 2), Image.NEAREST).save(path)


def parts_preview(path, chars, images):
    from PIL import Image
    n = len(chars)
    cols = 24
    rows = (n + cols - 1) // cols
    sheet = np.full((rows * 10 + 2, cols * 10 + 2, 3), 60.0)
    lut = np.array([PAL[BG], PAL[MC1], PAL[MC2], PAL[YELLOW]])
    for k, p in enumerate(chars):
        y, x = 2 + (k // cols) * 10, 2 + (k % cols) * 10
        sheet[y:y + 8, x:x + 8] = np.repeat(lut[p], 2, axis=1)
    canvas = np.full((66, 340, 3), 60.0)
    canvas[2:64, 168:290] = 0
    for k, cx in enumerate((10, 40, 70, 100)):
        draw_sprite(canvas, dict(img=images["mole"], mc=True, color=MOLE_COLORS[k], x=cx, y=4, xexp=False,
                                 yexp=False))
    draw_sprite(canvas, dict(img=images["mole_blink"], mc=True, color=GREY, x=130, y=4, xexp=False, yexp=False))
    for s in sorted(scene_sprites(images, 1), key=lambda s: -s["hw"]):
        s = dict(s)
        s["x"] += 180 - 108
        s["y"] += 4 - TOP_Y
        draw_sprite(canvas, s)
    w = max(sheet.shape[1], canvas.shape[1])
    out = np.full((sheet.shape[0] + canvas.shape[0], w, 3), 60.0)
    out[:sheet.shape[0], :sheet.shape[1]] = sheet
    out[sheet.shape[0]:, :canvas.shape[1]] = canvas
    im = Image.fromarray(out.astype(np.uint8))
    im.resize((im.width * 4, im.height * 4), Image.NEAREST).save(path)


# ------------------------------------------------------------------ main
def build():
    lvl = paint()
    chars, index = [], {}                               # the map's characters, in order of first use
    scr_map = np.zeros((H, 40), np.int64)
    cells = cells_of(lvl)
    for r in range(H):
        for c in range(40):
            key = cells[r, c].tobytes()
            if key not in index:
                index[key] = len(chars)
                chars.append(cells[r, c].copy())
            scr_map[r, c] = FIRST_CODE + index[key]
    codes = {}
    blank = [k for k, p in enumerate(chars) if not p.any()]
    if not blank:
        blank = [len(chars)]
        chars.append(np.zeros((8, 4), np.int64))
    codes["blank"] = FIRST_CODE + blank[0]
    for name, p in [("cable", CABLE)] + [("panel_" + k, art(PANEL_ART[k])) for k in PANEL_ORDER]:
        codes[name] = FIRST_CODE + len(chars)
        chars.append(p)
    assert len(chars) <= MAXCHARS, f"{len(chars)} characters, at most {MAXCHARS}"
    CABLE_CODE[0] = codes["cable"]
    return lvl, chars, scr_map, codes


def write_asm(path, nchars, codes, order):
    vx = lambda x: x + 24
    vy = lambda y: y + 50
    L = []
    a = L.append
    a("// MIJNMOL lift scene: generated by tools/lift_scene.py; do not edit.")
    a("// lift_map.bin: LIFT_H rows of 40 screen codes, looping (row LIFT_H-1 joins row 0). lift_colors.bin: colour")
    a("// RAM per column (0-7, add 8 for multicolour), the same in every row. lift_chars.bin: screen codes")
    a("// LIFT_FIRST .. LIFT_FIRST+LIFT_NCHARS-1. lift_sprites.bin: LIFT_NSPRITES images, at $5800.")
    a("")
    a(f".const LIFT_H          = {H:<5d} // rows in the map")
    a(f".const LIFT_FIRST      = {FIRST_CODE:<5d} // screen code of the first character")
    a(f".const LIFT_NCHARS     = {nchars:<5d} // characters in lift_chars.bin")
    a(f".const LIFT_NSPRITES   = {len(order):<5d} // sprite images in lift_sprites.bin")
    a(f".const LIFT_BLANK      = {codes['blank']:<5d} // an empty character (all $d021)")
    a("")
    a("// colours")
    a(f".const LIFT_BG         = {BG:<5d} // $d021: black")
    a(f".const LIFT_MC1        = {MC1:<5d} // $d022 (%01): dark grey, stone and shadow")
    a(f".const LIFT_MC2        = {MC2:<5d} // $d023 (%10): orange, timber and lit rock")
    a(f".const LIFT_SPR_MC1    = {SPR_MC1:<5d} // $d025: yellow, helmets, lamp and cage trim")
    a(f".const LIFT_SPR_MC2    = {SPR_MC2:<5d} // $d026: light red, noses, paws and the cage's red oxide paint")
    a("")
    a("// the cage: LIFT_CAGE_N sprites; give cage k a lower hardware sprite number than cage k+1 (k = 0 is on")
    a("// top). FRONT = 0: behind the moles. The code adds the sway to every X.")
    a(f".const LIFT_CAGE_N     = {len(CAGE_SPRITES):<5d} // number of cage sprites")
    for k in range(3):
        if k < len(CAGE_SPRITES):
            s = CAGE_SPRITES[k]
            idx, x, y, col = order.index(s["name"]), vx(s["x"]), vy(s["y"]), s["color"]
            xe, ye, mc, fr = s["xexp"], s["yexp"], int(s["mc"]), s["front"]
            what = s["name"].replace("_", " ")
        else:
            idx = x = y = col = xe = ye = mc = fr = 0
            what = "unused"
        a(f".const L_CAGE{k}         = {idx:<5d} // image: {what}")
        a(f".const LIFT_CAGE{k}_X     = {x:<5d} // VIC x")
        a(f".const LIFT_CAGE{k}_Y     = {y:<5d} // VIC y")
        a(f".const LIFT_CAGE{k}_COL   = {col:<5d} // own colour")
        a(f".const LIFT_CAGE{k}_XEXP  = {xe:<5d} // 1 = double width")
        a(f".const LIFT_CAGE{k}_YEXP  = {ye:<5d} // 1 = double height")
        a(f".const LIFT_CAGE{k}_MC    = {mc:<5d} // 1 = multicolour, 0 = hires")
        a(f".const LIFT_CAGE{k}_FRONT = {fr:<5d} // 1 = in front of the moles")
    a("")
    a("// the moles: multicolour, own colour = fur (grey 12, red 2, light blue 14, light green 13)")
    a(f".const L_MOLE          = {order.index('mole'):<5d} // image: a mole looking out of the cage")
    a(f".const L_MOLE_BLINK    = {order.index('mole_blink'):<5d} // image: the same with closed eyes")
    a(".const LIFT_MOLE_XEXP  = 0     // moles are not expanded")
    a(".const LIFT_MOLE_YEXP  = 0")
    a(f".const LIFT_MOLE_Y     = {vy(MOLE_Y):<5d} // VIC y of every mole (paws on the gate)")
    for n in range(1, 5):
        for k, cx in enumerate(MOLE_CENTRES[n]):
            a(f".const LIFT_MOLE_X{n}_{k}  = {vx(cx - 12):<5d} // VIC x of mole {k} when there are {n}")
    a("")
    a("// the rope: written into rows 0..LIFT_CABLE_ROWS-1 of the column after every shift (over the map's dark")
    a("// rock and beams; further down the cage covers the column). Its lower end hides in the rope socket at")
    a("// every fine scroll and every sway.")
    a(f".const LIFT_CABLE_CHAR = {codes['cable']:<5d} // a straight rope, the same in every pixel row")
    a(f".const LIFT_CABLE_COL0 = {CABLE_COL:<5d} // column of the rope")
    a(".const LIFT_CABLE_COL1 = $ff   // (one column only)")
    a(f".const LIFT_CABLE_ROWS = {CABLE_ROWS:<5d} // rows 0..{CABLE_ROWS - 1}")
    a("")
    a("// the level panel: a timber frame; inside the font (hires: colour RAM 0-7)")
    for k in PANEL_ORDER:
        a(f".const LIFT_PANEL_{k.upper():<4s}  = {codes['panel_' + k]:<5d} // border: {k}")
    a(".const LIFT_PANEL_FILL  = 32    // inside: the font's space")
    x0, y0, x1, y1 = PANEL
    a(f".const LIFT_PANEL_X0   = {x0:<5d} // left column")
    a(f".const LIFT_PANEL_Y0   = {y0:<5d} // top row")
    a(f".const LIFT_PANEL_X1   = {x1:<5d} // right column (inclusive)")
    a(f".const LIFT_PANEL_Y1   = {y1:<5d} // bottom row (inclusive)")
    for k, r in enumerate(PANEL_ROWS):
        a(f".const LIFT_PANEL_ROW{k + 1}  = {r:<5d} // text line {k + 1}")
    a(f".const LIFT_PANEL_COL   = {PANEL_COL:<5d} // colour RAM of the border (+8)")
    a(f".const LIFT_PANEL_TEXTCOL = {PANEL_TEXTCOL:<3d} // text colour")
    with open(path, "w") as f:
        f.write("\n".join(L) + "\n")


def main():
    ap = argparse.ArgumentParser(description="Build the MIJNMOL lift scene graphics.")
    ap.add_argument("--out", default=OUT, help="output directory (default build/gen/common)")
    ap.add_argument("--preview", action="store_true", help="also write PNG previews to build/preview")
    args = ap.parse_args()

    _, chars, scr_map, codes = build()
    images, order, sprdata = build_sprites()
    os.makedirs(args.out, exist_ok=True)
    with open(os.path.join(args.out, "lift_chars.bin"), "wb") as f:
        f.write(b"".join(char_bytes(p) for p in chars))
    with open(os.path.join(args.out, "lift_map.bin"), "wb") as f:
        f.write(bytes(int(v) for v in scr_map.reshape(-1)))
    with open(os.path.join(args.out, "lift_colors.bin"), "wb") as f:
        f.write(bytes(COLRAM))
    with open(os.path.join(args.out, "lift_sprites.bin"), "wb") as f:
        f.write(sprdata)
    write_asm(os.path.join(args.out, "gen_lift.asm"), len(chars), codes, order)
    print(f"lift scene: {len(chars)} characters, map {H} x 40, {len(order)} sprites -> {args.out}")
    if args.preview:
        os.makedirs(PREVIEW, exist_ok=True)
        charset = {FIRST_CODE + k: p for k, p in enumerate(chars)}
        preview(os.path.join(PREVIEW, "lift_scene.png"), charset, scr_map, codes, images)
        parts_preview(os.path.join(PREVIEW, "lift_scene_parts.png"), chars, images)
        print("previews written to", PREVIEW)


if __name__ == "__main__":
    main()
