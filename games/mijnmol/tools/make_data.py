#!/usr/bin/env python3
"""Builds all of MIJNMOL's data from text: tiles, sprites, levels and the title screen (music: tools/music.py).

    python3 tools/make_data.py [--lang en|nl] [--out DIR] [--preview]

Writes tiles.bin, tile_colors.bin, sprites.bin, font.bin, levels.bin, levels_obj.bin, codes.bin, arenas.bin,
arenas_obj.bin, title.bin and gen_const.asm to build/gen (or DIR), and the level codes as text in codes.txt.
--lang picks the language of the in-game texts: the title screen and the level and arena names (default en).
--preview also draws PNGs into build/preview: the tiles, sprites, moles in all player colors, the font, a mock
game screen, the levels and the title screen.

levels_obj.bin and arenas_obj.bin hold one OBJ_SIZE (64) byte record per level or arena:
    0       number of enemies (0-7; arenas: 0)
    1-21    7 x enemy type, x, y (unused: 0)
    22-31   0
    32-47   start x, y of players 0-7
    48-63   0

codes.bin holds the level codes: CODE_LEN screen codes per level (see level_codes).

Everything is original work (see tools/gfx.py, levels.txt and arenas.txt); nothing is read from another game.
"""
import argparse, hashlib, os, sys
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gfx  # noqa: E402

OUT = os.path.join(ROOT, "build", "gen")
PREVIEW = os.path.join(ROOT, "build", "preview")

LANGS = ("en", "nl")               # also the order of the names on a "= NAME | NAME" line

PALETTE = [0x000000, 0xFFFFFF, 0x68372B, 0x70A4B2, 0x6F3D86, 0x588D43, 0x352879, 0xB8C76F,
           0x6F4F25, 0x433900, 0x9A6759, 0x444444, 0x6C6C6C, 0x9AD284, 0x6C5EB5, 0x959595]
PALETTE = [((c >> 16) & 255, (c >> 8) & 255, c & 255) for c in PALETTE]   # PIL wants (r, g, b)
BG = 0                             # $d021 black
MC1 = gfx.GLOBAL_COLORS["CHAR_MC1"]          # $d022: tile pixels %01
MC2 = gfx.GLOBAL_COLORS["CHAR_MC2"]          # $d023: tile pixels %10
SPR_MC1 = gfx.GLOBAL_COLORS["SPR_MC1"]       # $d025: sprite pixels %01
SPR_MC2 = gfx.GLOBAL_COLORS["SPR_MC2"]       # $d026: sprite pixels %11
SPR_COLOR = {"moos": 12, "beetle": 4, "slimer": 5, "bat": 14, "poof": 4, "cage": 15, "cable": 9}
MOLE_COLORS = [12, 2, 14, 13, 8, 3, 4, 1]    # the own color of players 0-7 (fur)

FIRST_TILE_CHAR = 64
LAST_TILE_CHAR = 159               # 160-255 belong to the lift scene
T_FLOOR, T_ROCK, T_EARTH, T_DYN, T_FIRE, T_EXIT, T_PUDYN, T_PUFIRE, T_PUSPD, T_GEM = range(10)
MAX_ENEMIES = 7
MAX_PLAYERS = 8
OBJ_SIZE = 64                      # object record per level or arena (levels_obj.bin, arenas_obj.bin)
OBJ_STARTS = 32                    # offset of the 8 start positions (x, y) in that record

# Screen limits. The game copies the 16 name bytes of a level or arena page to a fixed 16-character
# field (column 12; row 18 of the lift scene, row 11 of the duel round screen).
SCREEN_W, SCREEN_H = 40, 25
NAME_LEN = 16
LABEL_WIDTH = 16                   # icon labels: columns 4-19 (column 20 stays free) or 24-39
TOP_SCORE_ROW = 23                 # the game prints the top score here on the title screen

# Level codes: after a level the game shows the code of the next one; typed on the title screen (C), it starts
# there. A code is consonant, vowel, consonant, vowel, consonant (easy to read out and to copy), made from the
# level's map, so it is the same in every language and changes when the level does.
CODE_LEN = 5
CODE_CONSONANTS = "BDFGHKLMNPRSTVZ"
CODE_VOWELS = "AEIOU"


def rows_of(text, width, height, name):
    rows = text.strip("\n").split("\n")
    if len(rows) != height:
        sys.exit(f"{name}: {len(rows)} lines, expected {height}")
    for i, r in enumerate(rows):
        if len(r) != width:
            sys.exit(f"{name} line {i}: {len(r)} characters, expected {width}: {r!r}")
    return rows


# ------------------------------------------------------------------ tiles and characters
TILE_BITS = {".": 0, "o": 1, "g": 2, "x": 3}


def char_bytes(rows):
    """8 rows of 4 multicolor pixels -> 8 bytes."""
    out = []
    for r in rows:
        v = 0
        for ch in r:
            v = (v << 2) | TILE_BITS[ch]
        out.append(v)
    return out


def tile_bytes(name):
    rows = rows_of(gfx.TILES[name], 8, 16, name)
    tl = [r[:4] for r in rows[:8]]
    tr = [r[4:] for r in rows[:8]]
    bl = [r[:4] for r in rows[8:]]
    br = [r[4:] for r in rows[8:]]
    return char_bytes(tl) + char_bytes(tr) + char_bytes(bl) + char_bytes(br)


def check_tiles():
    """All tile characters plus the logo block must fit in screen codes 64-159 (160-255: the lift scene)."""
    if set(gfx.TILE_ORDER) != set(gfx.TILES) or len(gfx.TILE_ORDER) != len(gfx.TILES):
        sys.exit("gfx.TILE_ORDER and gfx.TILES do not match")
    for name in gfx.TILE_ORDER:
        if not 0 <= gfx.TILE_COLOR[name] <= 7:
            sys.exit(f"{name}: TILE_COLOR must be 0-7 (multicolor characters have 3 bits of color)")
    n = 4 * len(gfx.TILE_ORDER) + len(gfx.CHARS)
    if FIRST_TILE_CHAR + n > LAST_TILE_CHAR + 1:
        sys.exit(f"{n} tile characters: more than fit in screen codes {FIRST_TILE_CHAR}-{LAST_TILE_CHAR}")


# ------------------------------------------------------------------ font
# The label used in gfx.FONT_BLOCKS for screen codes 0-63: ASCII 64-95 and 32-63, as in PETSCII
# (so the backslash stands for the pound sign, "^" for the arrow up and "_" for the arrow left).
FONT_CODE_CHARS = "".join(chr(64 + c) for c in range(32)) + "".join(chr(c) for c in range(32, 64))


def font_glyphs():
    """The 64 glyphs of gfx.FONT_BLOCKS in screen code order -> list of 64 x 8 rows of 8 characters."""
    glyphs = {}
    for label, art in gfx.FONT_BLOCKS:
        lines = art.strip("\n").split("\n")
        if len(lines) != 8:
            sys.exit(f"font block {label!r}: {len(lines)} lines, expected 8")
        for i, line in enumerate(lines):
            parts = line.split()
            if len(parts) != len(label) or any(len(p) != 8 or set(p) - set(".X") for p in parts):
                sys.exit(f"font block {label!r} line {i}: expected {len(label)} groups of 8 '.'/'X': {line!r}")
        for k, ch in enumerate(label):
            if ch in glyphs:
                sys.exit(f"font: {ch!r} is defined twice")
            glyphs[ch] = [line.split()[k] for line in lines]
    order = [FONT_CODE_CHARS[c] for c in range(64)]
    missing = [ch for ch in order if ch not in glyphs]
    if missing or len(glyphs) != 64:
        sys.exit(f"font: missing {missing!r}, extra {sorted(set(glyphs) - set(order))!r}")
    return [glyphs[ch] for ch in order]


def check_asm_texts(glyphs):
    """Every character in a .text string of src/*.asm (and in this file's texts) needs a glyph."""
    import glob, re
    texts = [t for lang in TITLE_TEXT.values() for t in lang.values()]
    for path in sorted(glob.glob(os.path.join(ROOT, "src", "*.asm"))):
        with open(path, encoding="utf-8") as f:
            texts += re.findall(r'\.text\s+"([^"]*)"', f.read())
    for t in texts:
        for ch in t.upper():
            code = screen_code(ch, f"text {t!r}")
            if ch != " " and not any("X" in r for r in glyphs[code]):
                sys.exit(f"font: {ch!r} (used in {t!r}) has an empty glyph")


def font_bytes(glyphs):
    out = []
    for g in glyphs:
        for r in g:
            out.append(int(r.replace(".", "0").replace("X", "1"), 2))
    return out


# ------------------------------------------------------------------ sprites
SPR_BITS = {".": 0, "y": 1, "c": 2, "p": 3}


def sprite_bytes(name):
    rows = rows_of(gfx.SPRITES[name], 12, 21, name)
    out = []
    for r in rows:
        bits = 0
        for ch in r:
            bits = (bits << 2) | SPR_BITS[ch]
        out += [(bits >> 16) & 255, (bits >> 8) & 255, bits & 255]
    return out + [0]


# ------------------------------------------------------------------ levels
ITEM = {"E": T_EXIT, "D": T_PUDYN, "V": T_PUFIRE, "L": T_PUSPD, "*": T_GEM}
ENEMY = {"k": 1, "s": 2, "v": 3}
ARENA_START = {str(i + 1): i for i in range(8)}
ARENA_START.update({"P": 0, "Q": 1})     # old names: P = 1 (Moos), Q = 2 (Mies)
FLOOR_CHARS = ".PQ" + "".join(ENEMY) + "".join(ARENA_START)   # cells a mole can stand on


def check_name(name, where):
    if len(name) > NAME_LEN:
        sys.exit(f"{where}: name {name!r} is {len(name)} characters, max {NAME_LEN}")
    for ch in name:
        screen_code(ch, where)


def parse_names(text, where):
    """'ENGLISH NAME | DUTCH NAME' -> {"en": ..., "nl": ...}"""
    names = [n.strip() for n in text.split("|")]
    if len(names) != len(LANGS) or not all(names):
        sys.exit(f"{where}: expected '= ENGLISH NAME | DUTCH NAME', got {text.strip()!r}")
    for n in names:
        check_name(n, where)
    return dict(zip(LANGS, names))


def read_levels(filename):
    """Per level: a line "= ENGLISH NAME | DUTCH NAME" and then the map. Returns [(names, rows)]."""
    levels, names, rows = [], None, []
    with open(os.path.join(ROOT, filename), encoding="utf-8") as f:
        for nr, line in enumerate(f, 1):
            line = line.rstrip("\n")
            if line.startswith("="):
                if names:
                    levels.append((names, rows))
                names, rows = parse_names(line[1:], f"{filename} line {nr}"), []
            elif line.startswith("#") and names is None:
                continue                   # explanation at the top
            elif names is not None and line.strip():
                rows.append(line)
    if names:
        levels.append((names, rows))
    return levels


def floor_bfs(rows, start):
    """Floor cells reachable from start over floor (not granite, not earth), in BFS order."""
    seen, q, order = {start}, deque([start]), []
    while q:
        x, y = q.popleft()
        order.append((x, y))
        for dx, dy in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            n = (x + dx, y + dy)
            if n not in seen and rows[n[1]][n[0]] in FLOOR_CHARS:
                seen.add(n); q.append(n)
    return order


def obj_record(enemies, starts):
    """OBJ_SIZE bytes: enemy count, 7 x (type, x, y), zeros, 8 x (start x, y), zeros."""
    obj = [len(enemies)]
    for t, x, y in enemies:
        obj += [t, x, y]
    obj += [0] * (OBJ_STARTS - len(obj))
    for x, y in starts:
        obj += [x, y]
    obj += [0] * (OBJ_SIZE - len(obj))
    assert len(obj) == OBJ_SIZE
    return obj


def build_level(nr, name, rows):
    tag = f"level {nr + 1} ({name})"
    rows = rows_of("\n".join(rows), 20, 12, tag)
    check_name(name, tag)
    cells, start, start2, enemies, exits = [], None, None, [], 0
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            border = x in (0, 19) or y in (0, 11)
            if border and ch != "#":
                sys.exit(f"{tag}: border at ({x},{y}) must be granite")
            if ch == "#":
                cells.append(T_ROCK)
            elif ch == "%":
                cells.append(T_EARTH)
            elif ch in ITEM:
                cells.append(T_EARTH | (ITEM[ch] << 4))
                exits += ch == "E"
            elif ch == ".":
                cells.append(T_FLOOR)
            elif ch == "P":
                cells.append(T_FLOOR); start = (x, y)
            elif ch == "Q":
                cells.append(T_FLOOR); start2 = (x, y)
            elif ch in ENEMY:
                cells.append(T_FLOOR); enemies.append((ENEMY[ch], x, y))
            else:
                sys.exit(f"{tag}: unknown character {ch!r} at ({x},{y})")
    if start is None:
        sys.exit(f"{tag}: no P")
    if exits != 1:
        sys.exit(f"{tag}: E appears {exits} times, there must be exactly 1 ladder")
    if len(enemies) > MAX_ENEMIES:
        sys.exit(f"{tag}: {len(enemies)} enemies, max {MAX_ENEMIES}")
    # everything that is not granite must be reachable from the start (earth can be blown up)
    seen, q = {start}, deque([start])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in seen and rows[n[1]][n[0]] != "#":
                seen.add(n); q.append(n)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch != "#" and (x, y) not in seen:
                sys.exit(f"{tag}: cell ({x},{y}) {ch!r} is unreachable")
    # Moos needs a safe spot at the start: at least 2 free neighbours
    sx, sy = start
    free = sum(rows[sy + dy][sx + dx] in ".P" for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
    if free < 2:
        sys.exit(f"{tag}: the start has too few free neighbours to dodge dynamite")
    for t, x, y in enemies:
        if abs(x - sx) + abs(y - sy) < 6:
            sys.exit(f"{tag}: enemy at ({x},{y}) is too close to the start")
    # player starts: 0 at P, 1 at Q (if any), the rest on the free floor cells nearest P
    starts = [start] + ([start2] if start2 else [])
    taken = set(starts) | {(x, y) for t, x, y in enemies}
    for cell in floor_bfs(rows, start):
        if len(starts) == MAX_PLAYERS:
            break
        if cell not in taken:
            starts.append(cell)
            taken.add(cell)
    starts += [starts[-1]] * (MAX_PLAYERS - len(starts))   # small pocket: repeat the last cell
    page = cells + [screen_code(ch) for ch in name.center(NAME_LEN)]
    return page, obj_record(enemies, starts), rows, start, enemies


def build_arena(nr, name, rows):
    """A battle arena: like a level, but with the starts 1-8 of all moles, without ladder and enemies."""
    tag = f"arena {nr + 1} ({name})"
    rows = rows_of("\n".join(rows), 20, 12, tag)
    check_name(name, tag)
    cells, starts = [], {}
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if (x in (0, 19) or y in (0, 11)) and ch != "#":
                sys.exit(f"{tag}: border at ({x},{y}) must be granite")
            if ch == "#":
                cells.append(T_ROCK)
            elif ch == "%":
                cells.append(T_EARTH)
            elif ch in ITEM and ch != "E":
                cells.append(T_EARTH | (ITEM[ch] << 4))
            elif ch == ".":
                cells.append(T_FLOOR)
            elif ch in ARENA_START:
                cells.append(T_FLOOR)
                p = ARENA_START[ch]
                if p in starts:
                    sys.exit(f"{tag}: start {p + 1} appears more than once (at {starts[p]} and {(x, y)})")
                starts[p] = (x, y)
            else:
                sys.exit(f"{tag}: unknown character {ch!r} at ({x},{y})")
    missing = [str(p + 1) for p in range(MAX_PLAYERS) if p not in starts]
    if missing:
        sys.exit(f"{tag}: start(s) {', '.join(missing)} missing; every arena needs the starts 1-8")
    seen, q = {starts[0]}, deque([starts[0]])
    while q:
        x, y = q.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (x + dx, y + dy)
            if n not in seen and rows[n[1]][n[0]] != "#":
                seen.add(n); q.append(n)
    for p, (sx, sy) in sorted(starts.items()):
        if (sx, sy) not in seen:
            sys.exit(f"{tag}: start {p + 1} cannot reach start 1")
        free = sum(rows[sy + dy][sx + dx] in FLOOR_CHARS for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        if free < 2:
            sys.exit(f"{tag}: start {p + 1} has too few free neighbours")
    page = cells + [screen_code(ch) for ch in name.center(NAME_LEN)]
    return page, obj_record([], [starts[p] for p in range(MAX_PLAYERS)]), rows


# ------------------------------------------------------------------ text
def level_codes(levels):
    """One code per level (see CODE_LEN): different for every level, and none like another but for one letter."""
    codes = []
    for nr, (_, rows) in enumerate(levels):
        level = "\n".join(rows)
        salt = 0
        while True:
            n = int.from_bytes(hashlib.sha256(f"mijnmol {nr} {salt}\n{level}".encode()).digest(), "big")
            code = ""
            for i in range(CODE_LEN):
                letters = CODE_VOWELS if i % 2 else CODE_CONSONANTS
                code += letters[n % len(letters)]
                n //= len(letters)
            if all(sum(a != b for a, b in zip(code, other)) >= 2 for other in codes):
                break
            salt += 1
        codes.append(code)
    return codes


def screen_code(ch, where="text"):
    if "@" <= ch <= "_":               # @ A-Z [ \ ] ^ _ (the last three: pound, arrow up, arrow left)
        return ord(ch) - 64
    if 32 <= ord(ch) <= 63:
        return ord(ch)
    sys.exit(f"{where}: no screen code for {ch!r}")


# ------------------------------------------------------------------ title screen
FONT5 = {
    "M": ["X...X", "XX.XX", "X.X.X", "X...X", "X...X"],
    "I": ["XXX", ".X.", ".X.", ".X.", "XXX"],
    "J": ["..XX", "...X", "...X", "X..X", ".XX."],
    "N": ["X...X", "XX..X", "X.X.X", "X..XX", "X...X"],
    "O": [".XXX.", "X...X", "X...X", "X...X", ".XXX."],
    "L": ["X...", "X...", "X...", "X...", "XXXX"],
}

# tile icons on the title screen: (row, column, tile)
TITLE_ICONS = [(9, 1, "dynamite_a"), (9, 21, "hatch"), (12, 1, "extra_dynamite"), (12, 21, "flame"),
               (15, 1, "boot"), (15, 21, "gem")]

# where each title text goes: (key, row, column or None = centered, color, max width)
TITLE_LAYOUT = [
    ("subtitle",    7, None, gfx.CYAN,   SCREEN_W),
    ("dynamite",    9, 4,    gfx.WHITE,  LABEL_WIDTH),
    ("dynamite_2", 10, 4,    gfx.YELLOW, LABEL_WIDTH),
    ("ladder",      9, 24,   gfx.WHITE,  LABEL_WIDTH),
    ("ladder_2",   10, 24,   gfx.YELLOW, LABEL_WIDTH),
    ("extra",      12, 4,    gfx.WHITE,  LABEL_WIDTH),
    ("flame",      12, 24,   gfx.WHITE,  LABEL_WIDTH),
    ("boot",       15, 4,    gfx.WHITE,  LABEL_WIDTH),
    ("gem",        15, 24,   gfx.WHITE,  LABEL_WIDTH),
    ("warning",    18, None, gfx.YELLOW, SCREEN_W),
    ("moos_keys",  19, None, gfx.WHITE,  SCREEN_W),
    ("mies_keys",  20, None, gfx.RED,    SCREEN_W),
    ("more_keys",  21, None, gfx.GREEN,  SCREEN_W),
    ("modes",      22, None, gfx.CYAN,   SCREEN_W),
    ("start",      24, None, gfx.WHITE,  SCREEN_W),
]

TITLE_TEXT = {
    "en": {
        "subtitle":   "MOOS THE MOLE IN THE DEEP MINE",
        "dynamite":   "DYNAMITE",
        "dynamite_2": "SPACE OR FIRE",
        "ladder":     "LADDER DOWN",
        "ladder_2":   "CLEAR FOES FIRST",
        "extra":      "EXTRA STICK",
        "flame":      "BIGGER BLAST",
        "boot":       "FASTER",
        "gem":        "500 POINTS",
        "warning":    "BEWARE OF BEETLES, SLIMERS AND BATS!",
        "moos_keys":  "MOOS: W A S D + SPACE, JOYSTICK 2",
        "mies_keys":  "MIES: CURSOR KEYS + RETURN, JOYSTICK 1",
        "more_keys":  "BRAM + SAAR: JOYSTICK 3 + 4 (ADAPTER)",
        "modes":      "1 SOLO  2 CO-OP  3 BATTLE  M MUSIC",
        "start":      "PRESS 1, 2 OR 3 TO START   C CODE",
    },
    "nl": {
        "subtitle":   "MOOS DE MOL IN DE DIEPE MIJN",
        "dynamite":   "DYNAMIET",
        "dynamite_2": "SPATIE OF VUUR",
        "ladder":     "LADDER OMLAAG",
        "ladder_2":   "NA DE BEESTEN",
        "extra":      "EXTRA STAAF",
        "flame":      "GROTER VUUR",
        "boot":       "SNELLER",
        "gem":        "500 PUNTEN",
        "warning":    "PAS OP: KEVERS, SLIJMERS, VLEERMUIZEN!",
        "moos_keys":  "MOOS: W A S D + SPATIE, JOYSTICK 2",
        "mies_keys":  "MIES: CURSOR + RETURN, JOYSTICK 1",
        "more_keys":  "BRAM + SAAR: JOYSTICK 3 + 4 (ADAPTER)",
        "modes":      "1 ALLEEN  2 SAMEN  3 GEVECHT  M MUZIEK",
        "start":      "DRUK 1, 2 OF 3 OM TE BEGINNEN  C CODE",
    },
}


def build_title(tile_index, block_char, lang):
    texts = TITLE_TEXT[lang]
    if set(texts) != {key for key, *_ in TITLE_LAYOUT}:
        sys.exit(f"title ({lang}): the texts do not match TITLE_LAYOUT")
    scr = [32] * (SCREEN_W * SCREEN_H)
    col = [1] * (SCREEN_W * SCREEN_H)
    used = {(TOP_SCORE_ROW, x): "the top score line" for x in range(SCREEN_W)}

    def claim(row, x, what):
        """Screen offset of (x, row); stops if it is off the screen or already in use."""
        if not (0 <= row < SCREEN_H and 0 <= x < SCREEN_W):
            sys.exit(f"title ({lang}): {what} goes off the screen at ({x},{row})")
        if (row, x) in used:
            sys.exit(f"title ({lang}): {what} overlaps {used[row, x]} at ({x},{row})")
        used[row, x] = what
        return row * SCREEN_W + x

    def text(row, s, color, x, width):
        if len(s) > width:
            sys.exit(f"title ({lang}): {s!r} is {len(s)} characters, max {width}")
        x = (SCREEN_W - len(s)) // 2 if x is None else x
        for i, ch in enumerate(s):
            o = claim(row, x + i, repr(s))
            scr[o] = screen_code(ch, f"title ({lang})")
            col[o] = color

    def icon(row, x, name):
        c = FIRST_TILE_CHAR + 4 * tile_index[name]
        for i, (dx, dy) in enumerate(((0, 0), (1, 0), (0, 1), (1, 1))):
            o = claim(row + dy, x + dx, f"icon {name}")
            scr[o] = c + i
            col[o] = gfx.TILE_COLOR[name] + 8

    word = "MIJNMOL"
    width = sum(len(FONT5[c][0]) for c in word) + len(word) - 1
    x0 = (SCREEN_W - width) // 2
    for c in word:
        glyph = FONT5[c]
        for gy, line in enumerate(glyph):
            for gx, px in enumerate(line):
                if px == "X":
                    o = claim(1 + gy, x0 + gx, "the logo")
                    scr[o] = block_char
                    col[o] = gfx.YELLOW + 8
        x0 += len(glyph[0]) + 1
    for row, x, name in TITLE_ICONS:
        icon(row, x, name)
    for key, row, x, color, width in TITLE_LAYOUT:
        text(row, texts[key], color, x, width)
    return scr, col


# ------------------------------------------------------------------ previews
# A mock game screen with every tile and sprite (only for --preview). Row 0 is the status line.
#   # granite  % earth  . floor  d/e dynamite (frames a/b)  H/G ladder (closed/open)
#   X extra dynamite  F flame  B boot  * gem
#   fire, yellow: + middle  - horizontal  | vertical  < > ^ v ends  @ burning earth
#   fire, white (the other flicker color): 0 = : [ ] A V & (same order)
SCENE = """
####################
#..%%%%%%%^%%%%%%..#
#.#%#%#%#%|#%#%#%#.#
#..%%%%%%<-+--->%%.#
#.#%#.#%#%|#%#.#%#.#
#..%%.%%%.v%%%.*%%.#
#.#.#.#%#%%#%#.#.#.#
#....%%%%.X.F.B%%%.#
#.#%#%#%#.#%#%#[==.#
#.H.d.e%%..G%&====]#
#%%%%%%%%.%%%%%%A%%#
####################"""
SCENE_TILES = {"#": "granite", "%": "earth", ".": "floor", "d": "dynamite_a", "e": "dynamite_b",
               "H": "hatch", "G": "hatch", "X": "extra_dynamite", "F": "flame", "B": "boot", "*": "gem"}
SCENE_FIRE = "+-|<>^v@"
SCENE_FIRE_WHITE = "0=:[]AV&"
FIRE_TILES = ["fire_mid", "fire_h", "fire_v", "fire_l", "fire_r", "fire_u", "fire_d", "earth_burn"]
# sprites: (name, cell x, cell y, pixel dx, pixel dy, own color)
SCENE_SPRITES = [("moos_down_a", 1, 1, 0, 0, 12), ("moos_right_b", 3, 9, 6, 0, 2), ("moos_up_a", 9, 8, 0, 4, 14),
                 ("moos_left_a", 17, 2, 0, 0, 13), ("moos_dead_a", 9, 5, 0, 0, 8), ("moos_down_b", 18, 6, 0, 0, 3),
                 ("moos_right_a", 5, 7, 0, 0, 4), ("moos_left_b", 13, 5, 0, 0, 1),
                 ("beetle_a", 1, 7, 0, 0, 4), ("beetle_b", 3, 7, 0, 0, 4), ("slimer_a", 17, 4, 0, 0, 5),
                 ("slimer_b", 17, 8, 0, -6, 5), ("bat_a", 7, 6, 0, 0, 14), ("bat_b", 5, 5, 0, 0, 14),
                 ("poof_a", 1, 4, 0, 0, 4), ("poof_b", 1, 2, 0, 0, 5)]
SCENE_HUD = [(0, "LAAG", 3), (5, "1", 1), (7, "LEVENS", 3), (14, "3", 1), (16, "SCORE", 3), (22, "012750", 1),
             (29, "DYN", 3), (32, "2", 1), (34, "VUUR", 3), (38, "3", 1)]


def put_mc(img, rows, cols, ox, oy):
    """Multicolor pixels (2 screen pixels wide); cols maps each character to a color or None (transparent)."""
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            c = cols[ch]
            if c is None:
                continue
            for sx in range(2):
                px, py = ox + x * 2 + sx, oy + y
                if 0 <= px < img.width and 0 <= py < img.height:
                    img.putpixel((px, py), PALETTE[c])


def put_tile(img, name, ox, oy, own=None):
    rows = rows_of(gfx.TILES[name], 8, 16, name)
    put_mc(img, rows, {".": BG, "o": MC1, "g": MC2, "x": gfx.TILE_COLOR[name] if own is None else own}, ox, oy)


def put_sprite(img, name, ox, oy, own=None):
    rows = rows_of(gfx.SPRITES[name], 12, 21, name)
    own = SPR_COLOR[name.split("_")[0]] if own is None else own
    put_mc(img, rows, {".": None, "y": SPR_MC1, "c": own, "p": SPR_MC2}, ox, oy)


def put_char(img, rows, color, ox, oy):
    put_mc(img, rows, {".": BG, "o": MC1, "g": MC2, "x": color}, ox, oy)


def put_text(img, glyphs, text, color, ox, oy):
    """Hires text in the game font."""
    for i, ch in enumerate(text):
        for y, r in enumerate(glyphs[screen_code(ch)]):
            for x, px in enumerate(r):
                if px == "X":
                    img.putpixel((ox + i * 8 + x, oy + y), PALETTE[color])


def save(img, name, scale):
    img.resize((img.width * scale, img.height * scale), 0).save(os.path.join(PREVIEW, name))


def scene_image(glyphs):
    from PIL import Image
    img = Image.new("RGB", (320, 200), PALETTE[BG])
    rows = rows_of(SCENE, 20, 12, "SCENE")
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            ox, oy = x * 16, 8 + y * 16
            if ch in SCENE_FIRE:
                put_tile(img, FIRE_TILES[SCENE_FIRE.index(ch)], ox, oy)
            elif ch in SCENE_FIRE_WHITE:
                put_tile(img, FIRE_TILES[SCENE_FIRE_WHITE.index(ch)], ox, oy, own=gfx.WHITE)
            else:
                put_tile(img, SCENE_TILES[ch], ox, oy, own={"H": gfx.RED, "G": gfx.GREEN}.get(ch))
    for name, x, y, dx, dy, own in SCENE_SPRITES:
        put_sprite(img, name, x * 16 + dx, 8 + y * 16 - 2 + dy, own)
    for x, text, color in SCENE_HUD:
        put_text(img, glyphs, text, color, x * 8, 0)
    return img


def previews(levels_built, tile_index, title, block_char, glyphs):
    try:
        from PIL import Image
    except ImportError:
        print("no PIL: previews skipped")
        return
    os.makedirs(PREVIEW, exist_ok=True)
    # tile sheet: every tile; below it the other flicker color (fire white, ladder open green);
    # then 3 x 3 patches of floor, earth and granite and a granite frame around floor
    n = len(gfx.TILE_ORDER)
    img = Image.new("RGB", (n * 20 + 4, 44 + 52), PALETTE[11])
    for i, name in enumerate(gfx.TILE_ORDER):
        put_tile(img, name, 4 + i * 20, 4)
        alt = gfx.WHITE if name in FIRE_TILES else gfx.GREEN if name == "hatch" else None
        if alt is not None:
            put_tile(img, name, 4 + i * 20, 24, own=alt)
    mixed = ["earth", "earth", "granite", "earth", "floor", "earth", "granite", "earth", "earth"]
    framed = ["granite"] * 4 + ["floor"] + ["granite"] * 4
    for k, patch in enumerate((["floor"] * 9, ["earth"] * 9, ["granite"] * 9, framed, mixed)):
        for j, name in enumerate(patch):
            put_tile(img, name, 4 + k * 56 + (j % 3) * 16, 44 + (j // 3) * 16)
    save(img, "tiles.png", 4)
    # sprite sheet
    per_row = 8
    m = len(gfx.SPRITE_ORDER)
    img = Image.new("RGB", (per_row * 28 + 4, (m + per_row - 1) // per_row * 25 + 4), PALETTE[11])
    for i, name in enumerate(gfx.SPRITE_ORDER):
        x, y = 4 + i % per_row * 28, 4 + i // per_row * 25
        put_mc(img, ["." * 12] * 21, {".": BG}, x, y)
        put_sprite(img, name, x, y)
    save(img, "sprites.png", 4)
    # the moles in the eight player colors, on floor and on earth
    moles = [s for s in gfx.SPRITE_ORDER if s.startswith("moos_") and "lift" not in s]
    img = Image.new("RGB", (len(moles) * 22 + 2, len(MOLE_COLORS) * 24 + 2), PALETTE[11])
    for r, own in enumerate(MOLE_COLORS):
        for i, name in enumerate(moles):
            put_mc(img, ["." * 10] * 22, {".": BG}, 2 + i * 22, 2 + r * 24)
            put_sprite(img, name, 4 + i * 22, 4 + r * 24, own)
    save(img, "moles.png", 3)
    # font: all 64 characters and some lines of text in the colors 1-7
    img = Image.new("RGB", (320, 120), PALETTE[0])
    for c in range(64):
        put_text(img, glyphs, FONT_CODE_CHARS[c] if c != 32 else " ", 1, 32 + (c % 32) * 8, 8 + (c // 32) * 10)
    samples = ["MOOS THE MOLE IN THE DEEP MINE", "SCORE 0123456789  LIVES 3", "PAS OP VOOR KEVERS, SLIJMERS",
               "EN VLEERMUIZEN! GEFELICITEERD!", "1 SOLO  2 CO-OP  3 BATTLE  M MUSIC",
               "WHAT? IT'S 50% + 3: [A-Z] <=> /#$&*()", "PRESS 1, 2 OR 3 TO START", "> JIJ BENT MOOS"]
    for i, text in enumerate(samples):
        put_text(img, glyphs, text, 1 + i % 7, 8, 34 + i * 10)
    save(img, "font.png", 3)
    # mock game screen
    save(scene_image(glyphs), "scene.png", 2)
    # levels as they look on screen
    gfxname = {T_FLOOR: "floor", T_ROCK: "granite", T_EARTH: "earth"}
    for nr, (page, obj, rows, start, enemies) in enumerate(levels_built):
        img = Image.new("RGB", (320, 200), PALETTE[0])
        for i in range(240):
            x, y = i % 20, i // 20
            put_tile(img, gfxname[page[i] & 15], x * 16, 8 + y * 16)
        for p in range(MAX_PLAYERS - 1, -1, -1):
            x, y = obj[OBJ_STARTS + 2 * p], obj[OBJ_STARTS + 2 * p + 1]
            put_sprite(img, "moos_down_a", x * 16, 8 + y * 16 - 2, MOLE_COLORS[p])
        for t, x, y in enemies:
            put_sprite(img, ["", "beetle_a", "slimer_a", "bat_a"][t], x * 16, 8 + y * 16 - 2)
        put_text(img, glyphs, bytes(page[240:256]).decode("latin-1").translate(SCREEN_TO_ASCII).strip(), 1, 0, 0)
        save(img, f"level{nr + 1}.png", 2)
    # title screen
    scr, col = title
    img = Image.new("RGB", (320, 200), PALETTE[0])
    block_rows = rows_of(gfx.CHARS["gold_block"], 4, 8, "gold_block")
    inv = {FIRST_TILE_CHAR + 4 * g: name for name, g in tile_index.items()}
    for i in range(1000):
        x, y = (i % 40) * 8, (i // 40) * 8
        c = scr[i]
        if c == block_char:
            put_char(img, block_rows, col[i] & 7, x, y)
        elif FIRST_TILE_CHAR <= c < block_char:
            base = c - (c - FIRST_TILE_CHAR) % 4
            name, k = inv[base], c - base
            rows = rows_of(gfx.TILES[name], 8, 16, name)
            part = [r[(k % 2) * 4:(k % 2) * 4 + 4] for r in rows[(k // 2) * 8:(k // 2) * 8 + 8]]
            put_char(img, part, gfx.TILE_COLOR[name], x, y)
        elif c < 64:
            put_text(img, glyphs, FONT_CODE_CHARS[c], col[i] & 7, x, y)
    put_text(img, glyphs, "TOPSCORE 001250", 7, 12 * 8, TOP_SCORE_ROW * 8)   # printed by the game
    save(img, "title.png", 2)


SCREEN_TO_ASCII = {c: FONT_CODE_CHARS[c] for c in range(64)}


def main():
    ap = argparse.ArgumentParser(description="Builds MIJNMOL's tiles, sprites, levels and title screen.")
    ap.add_argument("--lang", choices=LANGS, default="en", help="language of the in-game texts (default en)")
    ap.add_argument("--out", default=OUT, help="output directory (default build/gen)")
    ap.add_argument("--preview", action="store_true", help="also draw PNGs into build/preview")
    args = ap.parse_args()
    out = args.out
    os.makedirs(out, exist_ok=True)

    def write(name, data):
        with open(os.path.join(out, name), "wb") as f:
            f.write(bytes(data))

    check_tiles()
    tile_index = {name: i for i, name in enumerate(gfx.TILE_ORDER)}
    chars = []
    for name in gfx.TILE_ORDER:
        chars += tile_bytes(name)
    block_char = FIRST_TILE_CHAR + 4 * len(gfx.TILE_ORDER)
    chars += char_bytes(rows_of(gfx.CHARS["gold_block"], 4, 8, "gold_block"))
    write("tiles.bin", chars)
    write("tile_colors.bin", (gfx.TILE_COLOR[n] + 8 for n in gfx.TILE_ORDER))

    spr = []
    for name in gfx.SPRITE_ORDER:
        spr += sprite_bytes(name)
    write("sprites.bin", spr)

    glyphs = font_glyphs()
    write("font.bin", font_bytes(glyphs))
    check_asm_texts(glyphs)

    levels = read_levels("levels.txt")
    built = [build_level(i, names[args.lang], r) for i, (names, r) in enumerate(levels)]
    write("levels.bin", sum((b[0] for b in built), []))
    write("levels_obj.bin", sum((b[1] for b in built), []))
    codes = level_codes(levels)
    write("codes.bin", [screen_code(ch, "level code") for code in codes for ch in code])
    with open(os.path.join(out, "codes.txt"), "w") as f:
        f.write("".join(f"level {i + 1}: {code}\n" for i, code in enumerate(codes) if i))

    arenas = read_levels("arenas.txt")
    arenas_built = [build_arena(i, names[args.lang], r) for i, (names, r) in enumerate(arenas)]
    write("arenas.bin", sum((b[0] for b in arenas_built), []))
    write("arenas_obj.bin", sum((b[1] for b in arenas_built), []))

    titles = {lang: build_title(tile_index, block_char, lang) for lang in LANGS}   # checks every language
    title = titles[args.lang]
    write("title.bin", title[0] + title[1])

    with open(os.path.join(out, "gen_const.asm"), "w") as f:
        f.write("// made by tools/make_data.py: do not edit\n")
        f.write(f".const NUM_LEVELS = {len(built)}\n")
        f.write(f".const CODE_LEN = {CODE_LEN}\n")
        f.write(f".const NUM_ARENAS = {len(arenas_built)}\n")
        f.write(f".const NUM_TILES = {len(gfx.TILE_ORDER)}\n")
        f.write(f".const NUM_SPRITES = {len(gfx.SPRITE_ORDER)}\n")
        f.write(f".const CHAR_BYTES = {len(chars)}\n")
        f.write(f".const OBJ_SIZE = {OBJ_SIZE}\n")
        for i, name in enumerate(gfx.TILE_ORDER):
            f.write(f".const G_{name.upper()} = {i}\n")
        for i, name in enumerate(gfx.SPRITE_ORDER):
            f.write(f".const S_{name.upper()} = {i}\n")
        f.write(f".const BLOCK_CHAR = {block_char}\n")
        for name in ("CHAR_MC1", "CHAR_MC2", "SPR_MC1", "SPR_MC2"):    # $d022, $d023, $d025, $d026
            f.write(f".const {name} = {gfx.GLOBAL_COLORS[name]}\n")
    if args.preview:
        previews(built, tile_index, title, block_char, glyphs)
    print(f"{len(gfx.TILE_ORDER)} tiles ({len(chars)} bytes of characters), {len(gfx.SPRITE_ORDER)} sprites, "
          f"{len(built)} levels: "
          + ", ".join(f"{names[args.lang]} ({len(b[4])} enemies)" for (names, _), b in zip(levels, built))
          + f"; {len(arenas_built)} arenas ({args.lang})")


if __name__ == "__main__":
    main()
