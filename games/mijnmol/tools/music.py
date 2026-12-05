#!/usr/bin/env python3
"""MIJNMOL's tune: instruments, patterns and order as text -> build/gen/gen_song.asm.

    python3 tools/music.py [--out DIR]

An original composition in D major: a heroic adventure march. The player (the music driver in the
assembler source) uses tricks from 1980s C64 music: one-frame-per-note arpeggio chords, pulse width
modulation, vibrato that only starts after a while, upward bends, a 'hard restart' for tight attacks and
drums made of noise and pulse waves that sound between the bass notes.

Voices: 1 = bass with drums, 2 = melody, 3 = chords (voice 3 also plays the sound effects; during an
effect the chords are silent for a moment).

Notation in the patterns (one word = one sixteenth):
  D5      note (also C#5 or Bb4)         -      hold the previous note
  D5^2    bend: starts 2 semitones lower and quickly slides up
  .       rest                            sn     snare drum (bass voice only)
  T:A3    tom that falls from A3          @name  other instrument for the following notes
"""
import argparse, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "build", "gen")

SPEED = 5                        # frames per sixteenth: 50 / 5 * 60 / 4 = 150 beats per minute
BAR = 16

# ------------------------------------------------------------------ wave tables
# per frame (waveform, note): int = semitones above the played note (may be negative),
# ("abs", n) = fixed note. After the last row the table jumps back to 'loop'.
A = lambda n: ("abs", n)
WAVES = {
    "silent":  ([(0x00, 0)], 0),
    "pulse":   ([(0x40, 0)], 0),
    "saw":     ([(0x20, 0)], 0),
    "snare":   ([(0x80, A(84)), (0x40, A(55)), (0x40, A(50)), (0x80, A(81)), (0x80, A(77))], 4),
    "tom":     ([(0x40, 0), (0x40, -2), (0x40, -4), (0x40, -6), (0x40, -8), (0x40, -10)], 5),
    "arp_maj": ([(0x40, 0), (0x40, 4), (0x40, 7)], 0),
    "arp_min": ([(0x40, 0), (0x40, 3), (0x40, 7)], 0),
    "arp_7":   ([(0x40, 0), (0x40, 4), (0x40, 7), (0x40, 10)], 0),
}

# ------------------------------------------------------------------ instruments
# AD, SR, wave table, pulse width start (high byte), PWM speed (+$80 = restart on every note),
# vibrato delay (frames), vibrato depth (7 = wide, 8 = narrow, 0 = none), gate frames (0 = whole note)
INSTR = {
    "silent":  (0x00, 0x00, "silent",  0x08, 0x00, 0,  0, 0),
    "bass":    (0x08, 0xa9, "pulse",   0x05, 0x14, 0,  0, 0),
    "snare":   (0x0a, 0x00, "snare",   0x08, 0x00, 0,  0, 0),
    "tom":     (0x0a, 0x00, "tom",     0x06, 0x00, 0,  0, 0),
    "lead":    (0x09, 0xa8, "pulse",   0x08, 0x20, 12, 7, 0),
    "brass":   (0x1a, 0xb9, "saw",     0x08, 0x00, 8,  7, 0),
    "arp_maj": (0x06, 0x60, "arp_maj", 0x04, 0x30, 0,  0, 0),
    "arp_min": (0x06, 0x60, "arp_min", 0x04, 0x30, 0,  0, 0),
    "arp_7":   (0x06, 0x60, "arp_7",   0x04, 0x30, 0,  0, 0),
}

# ------------------------------------------------------------------ bass and chord patterns (written on D)
BASS = {
    "groove": "D2 D2 D3 D2 sn D2 D3 D2  D2 D2 D3 D2 sn D3 D2 D3",
    "roll":   "D2 D2 D3 D2 sn D2 D3 D2  sn sn T:A3 T:A3 T:F3 T:F3 T:D3 T:D3",
    "heavy":  "D2 - - D2 - - D2 D3  sn - - D2 - D2 D3 -",
}
ARP = {
    "pump": "D4 - - D4 - - D4 -  D4 - - D4 - - D4 -",
    "long": "D4 - - - - - - -  D4 - - - - - - -",
}
BASS_TR = {"D": 0, "E": 2, "F": 3, "F#": 4, "G": 5, "A": 7, "Bb": -4, "B": -3, "C": -2}
ARP_TR = {"D": 0, "E": 2, "F": 3, "F#": 4, "G": -7, "A": -5, "Bb": -4, "B": -3, "C": -2}

# ------------------------------------------------------------------ the song
INTRO = dict(
    chords="D D",
    bass="groove roll",
    arp="pump pump",
    lead="""
        . . . . . . . . . . . . . . . .    | . . . . . . . . . . A4 - B4 - C#5 -
    """)

A_LEAD_1_6 = """
        D5 - - - - - A4 - D5 - - E5 F#5 - - -  | G5 - F#5 - E5 - D5 - E5 - - - - - . .
        C5 - - - - - G4 - C5 - - D5 E5 - - -   | F5 - E5 - D5 - C5 - D5 - - - - - . .
        F5 - - - D5 - F5 - Bb5 - - - A5 - G5 - | E5 - - - C5 - E5 - G5 - - - F5 - E5 -
"""
PART_A = dict(
    chords="D D C C Bb C D D",
    bass="groove groove groove groove groove groove groove roll",
    arp="pump " * 8,
    lead=A_LEAD_1_6 + """
        F#5 - - - - - - - D5 - E5 - F#5 - G5 - | A5^2 - - - - - - - - - - - . . . .
    """)
PART_A2 = dict(PART_A, lead=A_LEAD_1_6 + """
        F#5 - - - - - - - A5 - B5 - C#6 - - -  | D6^3 - - - - - - - - - - - . . . .
    """)
PART_B = dict(
    chords="Bm G A D Em G A A7",
    bass="groove groove groove groove groove groove groove roll",
    arp="pump " * 8,
    lead="""
        B4 - - - D5 - F#5 - - - E5 - D5 - C#5 - | D5 - - - B4 - - - G4 - - - B4 - D5 -
        C#5 - - - E5 - A5 - - - G5 - F#5 - E5 - | F#5 - - - - - - - D5 - - - A4 - - -
        G5 - - - F#5 - E5 - B4 - - - E5 - G5 -  | B5 - - - A5 - G5 - D5 - - - G5 - B5 -
        A5 - - - - - - - G5 - F#5 - E5 - C#5 -  | E5 - - - - - - - . . A4 - B4 - C#5 -
    """)
PART_C = dict(
    chords="Dm Dm Bb C Dm Dm Bb A",
    bass="heavy heavy heavy heavy heavy heavy groove roll",
    arp="long long long long long long pump pump",
    lead="""
        @brass A5^2 - - - - - - - - - - - F5 - E5 - | D5 - - - - - - - - - - - . . . .
        @brass F5^2 - - - - - - - D5 - - - Bb4 - - - | C5 - - - - - - - E5 - - - G5 - - -
        @brass A5^2 - - - - - - - - - - - C6 - Bb5 - | A5 - - - - - - - F5 - - - D5 - - -
        F5 - - - D5 - F5 - Bb5 - - - A5 - G5 -  | A5 - - - - - - - . . A4 - B4 - C#5 -
    """)
PRELUDE = [INTRO]
LOOP = [PART_A, PART_A2, PART_B, PART_A, PART_C]     # repeated forever

# ------------------------------------------------------------------ conversion
NOTE_NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def note(tok):
    m = re.fullmatch(r"([A-G])(#|b)?(\d)", tok)
    if not m:
        sys.exit(f"unknown note: {tok}")
    n = NOTE_NAMES[m.group(1)] + {"#": 1, "b": -1, None: 0}[m.group(2)] + 12 * int(m.group(3))
    if not 0 <= n < 96:
        sys.exit(f"note out of range: {tok}")
    return n


def freq(n):
    hz = 440.0 * 2 ** ((n - 57) / 12)            # note 57 = A4
    return min(65535, round(hz * 16777216 / 985248))


def pattern_bytes(text, instr, ins_index):
    """Converts a pattern (text) to bytes. Returns (bytes, number of sixteenths)."""
    toks = text.split()
    events = []                                   # [instrument or None, note or None, bend, length]
    for t in toks:
        if t == "-":
            if not events:
                sys.exit(f"pattern starts with '-': {text!r}")
            events[-1][3] += 1
        elif t.startswith("@"):
            instr = t[1:]
        elif t == ".":
            if events and events[-1][1] is None:
                events[-1][3] += 1
            else:
                events.append([None, None, 0, 1])
        elif t == "sn":
            events.append(["snare", 48, 0, 1])     # the pitch is fixed in the wave table
        elif t.startswith("T:"):
            events.append(["tom", note(t[2:]), 0, 1])
        else:
            bend = 0
            if "^" in t:
                t, b = t.split("^")
                bend = int(b)
            events.append([instr, note(t), bend, 1])
    out, cur_i, cur_d, rows = [], None, None, 0
    for ins, n, bend, ln in events:
        rows += ln
        while ln > 0:                             # split rests longer than 32 sixteenths
            part = min(ln, 32)
            if n is not None and part != ln:
                sys.exit(f"note longer than 32 sixteenths in {text!r}")
            if n is not None and ins != cur_i:
                out.append(0xa0 | ins_index[ins]); cur_i = ins
            if part != cur_d:
                out.append(0x80 | (part - 1)); cur_d = part
            if n is None:
                out.append(0x60)
            else:
                if bend:
                    out.append(0xc0 | bend)
                out.append(n)
            ln -= part
    out.append(0xff)
    return out, rows


def chord(name):
    m = re.fullmatch(r"([A-G][#b]?)(m|7)?", name)
    return m.group(1), {"m": "arp_min", "7": "arp_7", None: "arp_maj"}[m.group(2)]


def build(out_dir):
    ins_names = list(INSTR)
    ins_index = {n: i for i, n in enumerate(ins_names)}
    # wave table
    wt_w, wt_n, wt_start = [], [], {}
    for name, (rows, loop) in WAVES.items():
        wt_start[name] = len(wt_w)
        for w, n in rows:
            wt_w.append(w)
            if isinstance(n, tuple):
                wt_n.append(0x80 | n[1])
            else:
                if not -64 <= n < 64:
                    sys.exit(f"wave table {name}: step {n} too large")
                wt_n.append(n & 0x7f)
        wt_w.append(0xff); wt_n.append(wt_start[name] + loop)

    patterns, pat_index = [], {}

    def pat(text, instr):
        data, rows = pattern_bytes(text, instr, ins_index)
        key = bytes(data)
        if key not in pat_index:
            if len(data) > 255:
                sys.exit("pattern too long")
            pat_index[key] = len(patterns)
            patterns.append(data)
        return pat_index[key], rows

    orders = [[], [], []]
    trn_now = [None, None, None]
    used = set()

    def add(v, p, tr, force=False):
        if tr != trn_now[v] or force:
            orders[v].append(0xa0 + tr); trn_now[v] = tr
        orders[v].append(p)
        used.add((p, tr))

    def section(s, first):
        chords = s["chords"].split()
        bars = len(chords)
        bass, arp = s["bass"].split(), s["arp"].split()
        lead_bars = [b for line in s["lead"].splitlines() if line.strip() for b in line.split("|")]
        if not (len(bass) == len(arp) == len(lead_bars) == bars):
            sys.exit(f"part with {bars} chords has {len(bass)} bass, {len(arp)} arp and {len(lead_bars)} melody bars")
        for i, c in enumerate(chords):
            root, quality = chord(c)
            p, rows = pat(BASS[bass[i]], "bass")
            assert rows == BAR, (bass[i], rows)
            add(0, p, BASS_TR[root], first and i == 0)
            p, rows = pat(f"@{quality} " + ARP[arp[i]], quality)
            assert rows == BAR, (arp[i], rows)
            add(2, p, ARP_TR[root], first and i == 0)
        for i in range(0, bars, 2):              # melody per two bars (notes never cross the boundary)
            text = lead_bars[i] + " " + lead_bars[i + 1]
            p, rows = pat(text, "lead")
            if rows != 2 * BAR:
                sys.exit(f"melody bars {i + 1}-{i + 2} have {rows} sixteenths: {text!r}")
            add(1, p, 0, first and i == 0)

    for s in PRELUDE:
        section(s, False)
    loop_pos = [len(o) for o in orders]
    for i, s in enumerate(LOOP):
        section(s, i == 0)
    for v in range(3):
        orders[v] += [0xfe, loop_pos[v]]
        if len(orders[v]) > 255:
            sys.exit(f"order list of voice {v + 1} too long")

    # check that note + transposition + wave table stay inside the frequency table
    offs = {}
    for name, (rows, _) in WAVES.items():
        rel = [n for _, n in rows if not isinstance(n, tuple)]
        offs[name] = (min(rel), max(rel)) if rel else None
    for p, tr in used:
        ins = None
        for b in patterns[p]:
            if 0xa0 <= b < 0xc0:
                ins = ins_names[b & 0x1f]
            elif b < 0x60:
                if offs[INSTR[ins][2]] is None:
                    continue
                lo, hi = offs[INSTR[ins][2]]
                if not (0 <= b + tr + lo and b + tr + hi < 96):
                    sys.exit(f"pattern {p} with transposition {tr}: note {b} falls outside the frequency table")

    lines = ["// made by tools/music.py: do not edit"]
    f = [freq(n) for n in range(96)]
    lines.append("FREQLO: .byte " + ",".join(f"${x & 255:02x}" for x in f))
    lines.append("FREQHI: .byte " + ",".join(f"${x >> 8:02x}" for x in f))
    lines.append("DURFR:  .byte " + ",".join(str((i + 1) * SPEED) for i in range(32)))
    cols = list(zip(*[INSTR[n] for n in ins_names]))
    for label, vals in zip(["I_AD", "I_SR", None, "I_PW", "I_PWM", "I_VDEL", "I_VDEP", "I_GATE"], cols):
        if label:
            lines.append(f"{label}: .byte " + ",".join(f"${v:02x}" for v in vals))
    lines.append("I_WAVE: .byte " + ",".join(str(wt_start[g]) for g in cols[2]))
    lines.append("WT_W:   .byte " + ",".join(f"${v:02x}" for v in wt_w))
    lines.append("WT_N:   .byte " + ",".join(f"${v:02x}" for v in wt_n))
    lines.append("PATLO:  .byte " + ",".join(f"<pat{i}" for i in range(len(patterns))))
    lines.append("PATHI:  .byte " + ",".join(f">pat{i}" for i in range(len(patterns))))
    for i, p in enumerate(patterns):
        lines.append(f"pat{i}: .byte " + ",".join(f"${v:02x}" for v in p))
    for v in range(3):
        lines.append(f"ORD{v}: .byte " + ",".join(f"${x:02x}" for x in orders[v]))
    lines.append("ORDLO:  .byte <ORD0, <ORD1, <ORD2")
    lines.append("ORDHI:  .byte >ORD0, >ORD1, >ORD2")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "gen_song.asm"), "w") as fh:
        fh.write("\n".join(lines) + "\n")

    size = sum(len(p) for p in patterns) + sum(len(o) for o in orders)
    rows = sum(len(s["chords"].split()) for s in LOOP) * BAR
    print(f"music: {len(patterns)} patterns, {size} bytes of notes, loop of {rows * SPEED / 50:.0f} s, "
          f"{len(ins_names)} instruments")


def main():
    ap = argparse.ArgumentParser(description="Builds MIJNMOL's song (gen_song.asm).")
    ap.add_argument("--out", default=OUT, help="output directory (default build/gen)")
    build(ap.parse_args().out)


if __name__ == "__main__":
    main()
