#!/usr/bin/env python3
"""
Determinism test for Nebula Kart OME (framework/tools/determinism.py does the work).

    python tools/dettest.py [ticks]

The test build (DETTEST, src/netgame.asm in the nebula-kart source) races without a network: a bot
drives all four karts with the full physics, and the game stops before tick <ticks>. The runs differ
in timing: PAL, PAL with 0-3 whole frames of waiting per tick (as the network may), and NTSC. The
game state must be identical: the kart table, every kart's state, the zero page of the local kart,
the cells taken; the display, the sound and the test code may differ.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "framework", "tools"))
import build  # noqa: E402
import determinism  # noqa: E402  (framework/tools/determinism.py)

# The game state that lockstep needs identical (everything else is ignored)
STATE = [
    (0x0016, 0x001E, "curve, the kart's x, speed, z, lap"),
    (0x0028, 0x0028, "manual"),
    (0x002A, 0x002B, "sky position (per kart)"),
    (0x0034, 0x0034, "curve tick"),
    (0x0042, 0x0042, "ticks run"),
    (0x0071, 0x0075, "crash, score, cells"),
    (0x0079, 0x007A, "top speed, boost"),
    (0x0087, 0x0087, "jump"),
    (0x008A, 0x0090, "clock, time up, gate flash, crest, hop, last step"),
    (0x0092, 0x0095, "track, race state, countdown, finish"),
    (0x009F, 0x009F, "finishing position"),
    (0x00AD, 0x00AE, "sideways velocity"),
    (0x00BC, 0x00C7, "kart index, bit, seats, race state per kart, last track"),
    (0x6700, 0x677F, "cells and gates taken (a bit per kart)"),
    (0xCEC0, 0xCEE3, "the kart table and the inputs"),
    (0xCF00, 0xCF7F, "every kart's state"),
]


def ignore_list() -> list[tuple[int, int, str]]:
    out, a = [], 0
    for s, e, _ in STATE:
        if a < s:
            out.append((a, s - 1, "not game state (display, sound, test code)"))
        a = e + 1
    out.append((a, 0xFFFF, "not game state"))
    return out


class Game:
    """What determinism.main needs: build(defines, name) -> PRG, read_labels(), build_dir."""
    build_dir = os.path.join(build.BUILD, "dettest")

    def __init__(self) -> None:
        self.vs = ""

    def build(self, defines: list[str], name: str) -> str:
        os.makedirs(self.build_dir, exist_ok=True)
        halt = next(int(d.split("=")[1]) for d in defines if d.startswith("HALT_AT="))
        with open(os.path.join(self.build_dir, "dettest.asm"), "w") as f:
            f.write(f".const HALT_AT = {halt}\n")
        netdir = build.net_code("RR", False)
        prg = os.path.join(self.build_dir, name + ".prg")
        flags = [x for d in defines if "=" not in d for x in ("-define", d)]
        build.run([*build.kickass(), os.path.join(build.source_dir(), "src", "race.asm"),
                   "-odir", self.build_dir, "-o", prg, "-libdir", netdir, "-libdir", self.build_dir,
                   "-define", "NET", *flags, "-vicesymbols"])
        self.vs = os.path.join(self.build_dir, "race.vs")
        return prg

    def read_labels(self) -> dict[str, int]:
        labels = {}
        with open(self.vs) as f:
            for line in f:
                p = line.split()
                if len(p) == 3 and p[0] == "al":
                    labels[p[2].lstrip(".")] = int(p[1].split(":")[1], 16)
        return labels


RUNS = [("pal", [], ["-pal"]), ("pal_jitter", ["JITTER"], ["-pal"]), ("ntsc", [], ["-ntsc"])]

if __name__ == "__main__":
    ticks = int(next((a for a in sys.argv[1:] if a.isdigit()), 6000))
    ok = determinism.main(Game(), ticks, "dt_halt", ["DETTEST"], RUNS, ignore_list())
    sys.exit(0 if ok else 1)
