#!/usr/bin/env python3
"""Mijnmol's border HUD: the sprites shown in the opened upper and lower border during play.

    python3 tools/border_hud.py --lang en|nl --out DIR [--preview]

During play the screen holds only the mine; everything else is in the border (src/mijnmol.asm, "border HUD"):
  - the lower border: one sprite per mole in its own color: its name, a bomb with the number of sticks of
    dynamite it may lay at once, a flame with the size of its fire, and in a battle a dot per round to win
    (filled: won);
  - the upper border: LEVEL, LIVES and SCORE (solo, co-op) or ROUND and TIME (battle).

Writes to DIR:
  hud_bar.bin         8 sprites (64 bytes each), mole i in sprite i: its name
  hud_top_coop.bin    8 sprites: the upper border in solo and co-op, the words only
  hud_top_battle.bin  4 sprites: the upper border in a battle
  gen_hud.asm         the digits (also with the bomb and the flame), the dots, the x of every upper border
                      sprite and the place of every digit there (the game draws them into the sprites)

The words come from src/texts.asm (TX_LEVEL, TX_LIVES, TX_SCORE, TX_ROUND, TX_TIME), the names of the
moles too. Every glyph is drawn here; nothing is read from another game. --preview draws
build/preview/hud_<lang>.png with example values.
"""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
TEXTS = os.path.join(ROOT, "src", "texts.asm")
PREVIEW = os.path.join(ROOT, "build", "preview")

# A narrow font: 5 x 7 pixels, 6 pixels apart (so a 24-pixel sprite holds four letters).
FONT5 = """
A .###. #...# #...# ##### #...# #...# #...#
B ####. #...# #...# ####. #...# #...# ####.
C .###. #...# #.... #.... #.... #...# .###.
D ####. #...# #...# #...# #...# #...# ####.
E ##### #.... #.... ####. #.... #.... #####
F ##### #.... #.... ####. #.... #.... #....
G .###. #...# #.... #.### #...# #...# .####
H #...# #...# #...# ##### #...# #...# #...#
I .###. ..#.. ..#.. ..#.. ..#.. ..#.. .###.
J ..### ...#. ...#. ...#. ...#. #..#. .##..
K #...# #..#. #.#.. ##... #.#.. #..#. #...#
L #.... #.... #.... #.... #.... #.... #####
M #...# ##.## #.#.# #.#.# #...# #...# #...#
N #...# #...# ##..# #.#.# #..## #...# #...#
O .###. #...# #...# #...# #...# #...# .###.
P ####. #...# #...# ####. #.... #.... #....
Q .###. #...# #...# #...# #.#.# #..#. .##.#
R ####. #...# #...# ####. #.#.. #..#. #...#
S .#### #.... #.... .###. ....# ....# ####.
T ##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..
U #...# #...# #...# #...# #...# #...# .###.
V #...# #...# #...# #...# #...# .#.#. ..#..
W #...# #...# #...# #.#.# #.#.# #.#.# .#.#.
X #...# #...# .#.#. ..#.. .#.#. #...# #...#
Y #...# #...# .#.#. ..#.. ..#.. ..#.. ..#..
Z ##### ....# ...#. ..#.. .#... #.... #####
0 .###. #...# #..## #.#.# ##..# #...# .###.
1 ..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.
2 .###. #...# ....# ...#. ..#.. .#... #####
3 ##### ...#. ..#.. ...#. ....# #...# .###.
4 ...#. ..##. .#.#. #..#. ##### ...#. ...#.
5 ##### #.... ####. ....# ....# #...# .###.
6 ..##. .#... #.... ####. #...# #...# .###.
7 ##### ....# ...#. ..#.. .#... .#... .#...
8 .###. #...# #...# .###. #...# #...# .###.
9 .###. #...# #...# .#### ....# ...#. .##..
"""

# The mole's sprite: rows 0-6 the name; rows 8-14 a bomb (pixels 0-4), the number of sticks (6-10), a flame
# (13-17) and the size of the fire (19-23); rows 16-20 the dots.
BOMB = "....# ...#. .###. ##### ##.## ##### .###."
FLAME = "..#.. .##.. .##.# ####. ##### ##### .###."
DOT_ON = ".###. ##### ##### ##### .###."    # a round won (battle)
DOT_OFF = ".###. #...# #...# #...# .###."   # not (yet)

SPRITE_W, SPRITE_H = 24, 21
BAR_NAME_ROW, BAR_INFO_ROW, BAR_DOTS_ROW = 0, 8, 16
BOMB_X, STICKS_X, FLAME_X, FIRE_X = 0, 6, 13, 19
TOP_TEXT_ROW = 14           # upper border: the text in rows 14-20 (the sprite starts 14 lines higher)
WINS_NEEDED = 3             # src/mijnmol.asm
SCREEN_X0, SCREEN_X1 = 24, 344   # sprite x of the 320 pixels between the side borders
MARGIN = 8                  # upper border: from the left and right edge of those pixels

# Where the numbers come from (src/mijnmol.asm, HUDSRC) and how a digit is taken from that byte.
SRC = {"SCORE0": 0, "SCORE1": 1, "SCORE2": 2, "LEVEL": 3, "LIVES": 4, "ROUND": 5, "RTIME": 6}
HIGH, LOW, PLUS1, BINARY = 0, 1, 2, 3


def glyphs():
    font = {}
    for line in FONT5.strip().splitlines():
        ch, *rows = line.split()
        if len(rows) != 7 or any(len(r) != 5 or set(r) - set(".#") for r in rows):
            sys.exit(f"border_hud: glyph {ch!r} is not 5 x 7")
        font[ch] = rows
    return font


def art(text, width, height, name):
    rows = text.split()
    if len(rows) != height or any(len(r) != width or set(r) - set(".#") for r in rows):
        sys.exit(f"border_hud: {name} is not {width} x {height}")
    return rows


def asm_texts(lang):
    """The string constants of src/texts.asm for one language (its #if LANG_NL / #else block and the rest)."""
    with open(TEXTS, encoding="utf-8") as f:
        lines = f.read().splitlines()
    out, branch = {}, None
    for line in lines:
        s = line.strip()
        if s.startswith("#if LANG_NL"):
            branch = "nl"
        elif s.startswith("#else"):
            branch = "en"
        elif s.startswith("#endif"):
            branch = None
        else:
            m = re.match(r'\.const\s+(\w+)\s*=\s*"([^"]*)"', s)
            if m and branch in (None, lang):
                out[m.group(1)] = m.group(2)
    return out


def bits(row):
    return [1 if c == "#" else 0 for c in row]


def to_bytes(pixels):
    """24 pixels (0/1) -> 3 bytes."""
    return [int("".join(map(str, pixels[8 * b:8 * b + 8])), 2) for b in range(3)]


def cell_rows(rows, shift):
    """A glyph (rows of '.'/'#', at most 8 - shift wide) as one byte per row, shifted right by shift."""
    return [int(("0" * shift + r.replace(".", "0").replace("#", "1")).ljust(8, "0"), 2) for r in rows]


class Strip:
    """A row of sprites seen as one bitmap: 24 * n pixels wide, 21 rows."""

    def __init__(self, sprites):
        self.n = sprites
        self.px = [[0] * (SPRITE_W * sprites) for _ in range(SPRITE_H)]

    def put(self, rows, x, y, name):
        for dy, r in enumerate(rows):
            for dx, c in enumerate(r):
                if c == "#":
                    if not (0 <= x + dx < SPRITE_W * self.n and 0 <= y + dy < SPRITE_H):
                        sys.exit(f"border_hud: {name} does not fit")
                    self.px[y + dy][x + dx] = 1

    def text(self, font, s, x, y):
        for k, ch in enumerate(s):
            if ch != " ":
                if ch not in font:
                    sys.exit(f"border_hud: no glyph for {ch!r} (in {s!r})")
                self.put(font[ch], x + 6 * k, y, repr(s))

    def sprites(self):
        """-> n x 64 bytes (C64 sprite blocks)."""
        out = []
        for s in range(self.n):
            for y in range(SPRITE_H):
                out += to_bytes(self.px[y][SPRITE_W * s:SPRITE_W * s + SPRITE_W])
            out.append(0)
        return out


def text_width(s):
    return 6 * len(s) - 1


def bar(font, names):
    """The lower border: sprite i = mole i, with its name; the game draws the rest."""
    strip = Strip(8)
    for i, name in enumerate(names):
        if len(name) > 4:
            sys.exit(f"border_hud: the name {name!r} is longer than 4 letters")
        strip.text(font, name, SPRITE_W * i + (SPRITE_W - text_width(name)) // 2, BAR_NAME_ROW)
    return strip.sprites()


def top(font, groups):
    """groups: [(word, [(source, how), ...]), ...] -> sprite blocks, x of each sprite, group of each
    sprite, and per digit: (offset of its row 0 in the blocks, source, how)."""
    layout = []                 # (word, digits, first byte of the digits, bytes, sprites)
    for word, digits in groups:
        first = -(-(text_width(word) + 3) // 8)        # the digits start in this byte of the group
        nbytes = first + len(digits)
        layout.append((word, digits, first, nbytes, -(-nbytes // 3)))
    total = sum(g[4] for g in layout)
    if total > 8:
        sys.exit(f"border_hud: the upper border needs {total} sprites: {[g[0] for g in layout]}")
    strip = Strip(total)
    widths = [8 * g[3] for g in layout]                 # pixels in use per group
    x_left, x_right = SCREEN_X0 + MARGIN, SCREEN_X1 - MARGIN
    if len(layout) == 3:                                # left, centre of the rest, right
        gx = [x_left, 0, x_right - widths[2]]
        gx[1] = (x_left + widths[0] + gx[2]) // 2 - widths[1] // 2
    elif len(layout) == 2:
        gx = [x_left, x_right - widths[1]]
    else:
        sys.exit("border_hud: two or three groups in the upper border")
    xs, group_of, slots, s0 = [], [], [], 0
    for g, (word, digits, first, nbytes, nspr) in enumerate(layout):
        strip.text(font, word, SPRITE_W * s0 + 8 * first - 3 - text_width(word), TOP_TEXT_ROW)
        for s in range(nspr):
            xs.append(gx[g] + SPRITE_W * s)
            group_of.append(g)
        for j, (source, how) in enumerate(digits):
            b = first + j
            slots.append((64 * (s0 + b // 3) + 3 * TOP_TEXT_ROW + b % 3, SRC[source], how))
        s0 += nspr
    for g, x in enumerate(gx):          # (the unused end of a group's last sprite may lie under the border)
        if not SCREEN_X0 <= x and x + widths[g] <= SCREEN_X1:
            sys.exit(f"border_hud: {layout[g][0]!r} at x={x} reaches into the side border")
    return strip.sprites(), xs, group_of, slots


def info_tables(font):
    """Rows 8-14 of a mole's sprite, per digit d and row r (index d * 7 + r): bytes 0 and 1 with the bomb,
    the number of sticks and the left of the flame; byte 2 with the rest of the flame and the fire."""
    bomb, flame = art(BOMB, 5, 7, "BOMB"), art(FLAME, 5, 7, "FLAME")
    b0, b1, b2 = [], [], []
    for d in range(10):
        for r in range(7):
            left = [0] * 24
            right = [0] * 24
            for x, px in enumerate(bits(bomb[r])):
                left[BOMB_X + x] |= px
            for x, px in enumerate(bits(font[str(d)][r])):
                left[STICKS_X + x] |= px
                right[FIRE_X + x] |= px
            for x, px in enumerate(bits(flame[r])):
                (left if FLAME_X + x < 16 else right)[FLAME_X + x] |= px
            b0.append(to_bytes(left)[0])
            b1.append(to_bytes(left)[1])
            b2.append(to_bytes(right)[2])
    return b0, b1, b2


def write_asm(path, lang, digit_rows, info, tops):
    def lst(values):
        return "List().add(" + ", ".join(str(v) for v in values) + ")"

    with open(path, "w") as f:
        f.write(f"// made by tools/border_hud.py ({lang}): do not edit\n")
        f.write(f".const HUD_TOP_TEXT_ROW = {TOP_TEXT_ROW}\n")
        f.write(f".const HUD_BAR_INFO = {3 * BAR_INFO_ROW}     // a mole's sprite: first byte of the bomb row,\n")
        f.write(f".const HUD_BAR_DOTS = {3 * BAR_DOTS_ROW}     // and of the dots\n")
        f.write(f".const HUD_DIGITS = {lst(digit_rows)}   // 0-9, 7 rows each, pixels 1-5 of the byte\n")
        for k, values in enumerate(info):
            f.write(f".const HUD_INFO{k} = {lst(values)}   // byte {k} of the bomb row: digit * 7 + row\n")
        f.write(f".const HUD_DOT_ON = {lst(cell_rows(art(DOT_ON, 5, 5, 'DOT_ON'), 1))}\n")
        f.write(f".const HUD_DOT_OFF = {lst(cell_rows(art(DOT_OFF, 5, 5, 'DOT_OFF'), 1))}\n")
        for mode, (_, xs, group_of, slots) in tops.items():     # lists of 8 (the rest 0) and their length
            m = mode.upper()

            def pad(values):
                values = list(values)
                return lst(values + [0] * (8 - len(values)))
            f.write(f".const HUD_TOP_{m}_SPRITES = {len(xs)}\n")
            f.write(f".const HUD_TOP_{m}_X = {pad(xs)}\n")
            f.write(f".const HUD_TOP_{m}_GROUP = {pad(group_of)}\n")
            f.write(f".const HUD_TOP_{m}_DIGITS = {len(slots)}\n")
            f.write(f".const HUD_TOP_{m}_SLOT_OFS = {pad(s[0] for s in slots)}\n")
            f.write(f".const HUD_TOP_{m}_SLOT_SRC = {pad(s[1] for s in slots)}\n")
            f.write(f".const HUD_TOP_{m}_SLOT_HOW = {pad(s[2] for s in slots)}\n")


def preview(lang, bar_bytes, tops, digit_rows, info):
    """The bars with example values (as the game draws them), twice the size."""
    from PIL import Image
    colors = [0x6C6C6C, 0x68372B, 0x6C5EB5, 0x9AD284, 0x6F4F25, 0x70A4B2, 0x588D43, 0xFFFFFF]
    img = Image.new("RGB", (384, 120), (0, 0, 0))

    def draw(block, x, y, rgb):
        for r in range(SPRITE_H):
            for b in range(3):
                v = block[3 * r + b]
                for bit in range(8):
                    if v & (0x80 >> bit):
                        img.putpixel((x + 8 * b + bit, y + r), rgb)

    examples = {"coop": [1, 3, 0, 1, 2, 3, 4, 0], "battle": [0, 6, 8, 8]}
    for mode, y in (("coop", 4), ("battle", 34)):
        data, xs, _, slots = tops[mode]
        data = list(data)
        for (ofs, _, _), d in zip(slots, examples[mode]):
            for r in range(7):
                data[ofs + 3 * r] = digit_rows[7 * d + r]
        for s, x in enumerate(xs):
            draw(data[64 * s:64 * s + 64], x, y, (0x70, 0xA4, 0xB2))
    on, off = cell_rows(art(DOT_ON, 5, 5, ""), 1), cell_rows(art(DOT_OFF, 5, 5, ""), 1)
    for i in range(8):
        c = colors[i]
        block = list(bar_bytes[64 * i:64 * i + 64])
        sticks, fire, wins = 1 + i, 8 - i, i % 4
        for r in range(7):
            o = 3 * (BAR_INFO_ROW + r)
            block[o:o + 3] = [info[0][7 * sticks + r], info[1][7 * sticks + r], info[2][7 * fire + r]]
        for r in range(5):
            for j in range(WINS_NEEDED):
                block[3 * (BAR_DOTS_ROW + r) + j] = (on if j < wins else off)[r]
        draw(block, 32 + 40 * i, 80, (c >> 16, (c >> 8) & 255, c & 255))
    os.makedirs(PREVIEW, exist_ok=True)
    img.resize((768, 240), Image.NEAREST).save(os.path.join(PREVIEW, f"hud_{lang}.png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--lang", default="en", choices=("en", "nl"))
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "gen", "en"))
    ap.add_argument("--preview", action="store_true")
    args = ap.parse_args()
    font = glyphs()
    tx = asm_texts(args.lang)
    names = [tx[f"NAME{i}"] for i in range(8)]
    digit_rows = sum((cell_rows(font[str(d)], 1) for d in range(10)), [])
    bar_bytes = bar(font, names)
    score = [("SCORE0", HIGH), ("SCORE0", LOW), ("SCORE1", HIGH), ("SCORE1", LOW), ("SCORE2", HIGH),
             ("SCORE2", LOW)]
    tops = {
        "coop": top(font, [(tx["TX_LEVEL"], [("LEVEL", PLUS1)]), (tx["TX_LIVES"], [("LIVES", BINARY)]),
                           (tx["TX_SCORE"], score)]),
        "battle": top(font, [(tx["TX_ROUND"], [("ROUND", HIGH), ("ROUND", LOW)]),
                             (tx["TX_TIME"], [("RTIME", HIGH), ("RTIME", LOW)])]),
    }
    if len(tops["battle"][1]) > 4:
        sys.exit("border_hud: the battle's upper border may use 4 sprites (src/mijnmol.asm, HUDTOPB)")
    os.makedirs(args.out, exist_ok=True)
    for name, data in (("hud_bar.bin", bar_bytes), ("hud_top_coop.bin", tops["coop"][0]),
                       ("hud_top_battle.bin", tops["battle"][0])):
        with open(os.path.join(args.out, name), "wb") as f:
            f.write(bytes(data))
    info = info_tables(font)
    write_asm(os.path.join(args.out, "gen_hud.asm"), args.lang, digit_rows, info, tops)
    if args.preview:
        preview(args.lang, bar_bytes, tops, digit_rows, info)
    print(f"border HUD ({args.lang}): {len(tops['coop'][1])} + {len(tops['battle'][1])} upper border sprites")


if __name__ == "__main__":
    main()
