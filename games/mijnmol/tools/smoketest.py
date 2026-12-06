#!/usr/bin/env python3
"""
Smoke test for Mijnmol in VICE: boots the packed game, starts every game mode through the test bytes
and checks that the game really runs.

    python tools/smoketest.py [--no-build] [--lang en|nl] [scenario ...]

Scenarios: solo, coop2, coop4, battle4, battle8, codes (default: all). Each one starts its own VICE (real
speed, minimized), waits for the title screen, writes the mode and the number of moles to the test bytes
($8504, $8505: see src/mijnmol.asm), and stops at the game loop: the mode, the number of moles and
the moles' start cells must be right. Then the moles walk and drop dynamite (test keys, $8500-$8503)
for a while; at the game loop again the frame counter must have moved and the moles too.
Screenshots go to build/smoke_<scenario>.png. battle8 plays eight moles on one C64 (only the test
tool can do that locally; moles 5-8 stand still).
codes types level codes (src/codes.asm): a wrong one, then the code of level 3, which must start a solo game
at level 3; after that level the code screen must show the code of level 4 and wait for fire.
"""
from __future__ import annotations

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build  # noqa: E402
sys.path.insert(0, os.path.join(build.ROOT, "..", "..", "framework", "tools"))
import vicemon  # noqa: E402

SCENARIOS = {"solo": (1, 1), "coop2": (2, 2), "coop4": (2, 4), "battle4": (3, 4), "battle8": (3, 8)}
ALL = list(SCENARIOS) + ["codes"]
PORT = 6610
# test keys per phase: bits 0 up, 1 down, 2 left, 3 right, 4 fire
PHASES = [[0x08, 0x04, 0x08, 0x04], [0x18, 0x14, 0x18, 0x14], [0x02, 0x01, 0x02, 0x01], [0x00, 0x00, 0x00, 0x00]]


def labels(name: str) -> dict[str, int]:
    out = {}
    with open(os.path.join(build.BUILD, "ka", name, "mijnmol.vs")) as f:
        for line in f:
            p = line.split()
            if len(p) == 3 and p[0] == "al":
                out[p[2].lstrip(".")] = int(p[1].split(":")[-1], 16)
    return out


def run(scenario: str, prg: str, lab: dict[str, int]) -> list[str]:
    mode, npl = SCENARIOS[scenario]
    errors = []
    ram_path = os.path.join(build.BUILD, f"smoke_{scenario}.bin")
    v = vicemon.start(prg, PORT, extra=["-autostartprgmode", "1"])  # real speed: warp would lose every life
    try:
        time.sleep(4)                       # unpacking, the title screen
        vicemon.monitor(PORT, f"> {lab['TESTNPL']:04x} {npl:02x}", f"> {lab['TESTMODE']:04x} {mode:02x}")
        _, ram = vicemon.stop_at(PORT, lab["game"], ram_path, timeout=60)
        vicemon.monitor(PORT, "del")
        vars_ = lab["VARS"]
        got_mode, got_npl = ram[vars_ + 38], ram[vars_ + 46]
        if (got_mode, got_npl) != (mode - 1, npl):
            errors.append(f"mode/moles {got_mode}/{got_npl}, expected {mode - 1}/{npl}")
        pv = lab["PV"]
        on = [ram[pv + 15 * 8 + i] for i in range(8)]
        if on != [1] * npl + [0] * (8 - npl):
            errors.append(f"P_ON {on}")
        starts = {(ram[pv + i], ram[pv + 16 + i]) for i in range(npl)}
        if len(starts) != npl:
            errors.append(f"moles share start cells: {sorted(starts)}")
        def place(ram: bytes) -> list[tuple[int, ...]]:
            """P_TX, P_SX, P_TY, P_SY of the moles that get test keys (1-4)."""
            return [tuple(ram[pv + f * 8 + i] for f in range(4)) for i in range(min(npl, 4))]

        # look after every phase: a mole that blows itself up starts the level again, back at its start
        frame0, pos0 = ram[0x1E], place(ram)
        moved = [False] * len(pos0)
        for keys in PHASES:     # only the moles that play (solo ORs all four into Moos' keys)
            keys = keys[:npl] + [0] * (4 - min(npl, 4))
            vicemon.monitor(PORT, f"> {lab['TESTKEYS']:04x} " + " ".join(f"{k:02x}" for k in keys))
            time.sleep(1.5)
            _, ram = vicemon.stop_at(PORT, lab["game"], ram_path, timeout=60)
            vicemon.monitor(PORT, "del")
            moved = [m or now != start for m, now, start in zip(moved, place(ram), pos0)]
        if ram[0x1E] == frame0:
            errors.append("the frame counter did not move")
        if not any(moved):
            errors.append("no mole moved")
        # the border HUD (VICE is PAL): on, with a lower border sprite for every mole
        border, hudok, baron = ram[lab["BORDER"]], ram[lab["HUDOK"]], ram[lab["BARON"]]
        if (border, hudok, baron) != (1, 1, (1 << npl) - 1):
            errors.append(f"border HUD: BORDER {border}, HUDOK {hudok}, BARON {baron:08b}")
        shot = os.path.join(build.BUILD, f"smoke_{scenario}.png").replace("\\", "/")
        vicemon.monitor(PORT, f'screenshot "{shot}" 2')
    except (TimeoutError, RuntimeError, OSError) as e:
        errors.append(str(e))
    finally:
        v.kill()
    return errors


def run_codes(prg: str, lab: dict[str, int], lang: str) -> list[str]:
    """Level codes. The keys come in through the monitor: CIA 1 port B becomes an output ($DC03 = $FF) and
    row 5 is written low to $DC01, so every column reads row 5 as pressed. getkey takes the first key of that
    row in KEYTAB; column 0 there is F3 (not used), so KEYTAB's byte for column 1 (S) says which key it is.
    Row 5 is no joystick row: the game never masks it. The test jumps to code_title (as if C was pressed):
    C lies in row 4, the joystick's fire row."""
    errors = []
    codes = {}
    with open(os.path.join(build.BUILD, "gen", lang, "codes.txt")) as f:
        for line in f:
            nr, code = line.split(":")
            codes[int(nr.split()[1])] = code.strip()
    ram_path = os.path.join(build.BUILD, "smoke_codes.bin")
    vars_ = lab["VARS"]
    slot = lab["KEYTAB"] + 1 * 8 + 5

    def key(screen_code: int) -> None:
        vicemon.monitor(PORT, f"> {slot:04x} {screen_code:02x}", "bank cpu", "> dc01 df", wait=0.3)
        time.sleep(0.25)
        vicemon.monitor(PORT, "bank cpu", "> dc01 ff", wait=0.3)
        time.sleep(0.25)

    def saved(first: int, last: int) -> bytes:
        """RAM first-last, as it is now."""
        path = os.path.join(build.BUILD, "smoke_codes_peek.bin")
        if os.path.exists(path):
            os.remove(path)
        vicemon.monitor(PORT, f'bsave "{path.replace(os.sep, "/")}" 0 {first:04x} {last:04x}', wait=0.5)
        for _ in range(30):
            if os.path.exists(path) and os.path.getsize(path) > last - first:
                break
            time.sleep(0.1)
        with open(path, "rb") as f:
            return f.read()

    def typed(text: str) -> None:
        for ch in text:
            key(ord(ch) - 64)

    v = vicemon.start(prg, PORT, extra=["-autostartprgmode", "1"])
    try:
        time.sleep(4)                       # as in run(): VICE starts, the game unpacks
        vicemon.stop_at(PORT, lab["title_wait"], ram_path, timeout=60)
        vicemon.monitor(PORT, "del", "bank cpu", "> dc03 ff", "> dc01 ff", f"g {lab['code_title']:04x}")
        time.sleep(1)
        typed("QQQQQ")                      # no code has a Q
        time.sleep(3)                       # the message, then the letters are cleared
        got = saved(vars_, vars_ + 255)
        if (got[lab["CODEN"] - vars_], got[lab["STARTLV"] - vars_]) != (0, 0):
            errors.append("a wrong code was not cleared")
        typed(codes[3])
        time.sleep(0.5)
        key(49)                             # 1: solo
        vicemon.monitor(PORT, "bank cpu", "> dc03 00", f"> {slot:04x} 13")   # the keyboard as it was (S)
        _, ram = vicemon.stop_at(PORT, lab["game"], ram_path, timeout=60)
        vicemon.monitor(PORT, "del")
        got = (ram[vars_ + 12], ram[vars_ + 38], ram[lab["STARTLV"]])
        if got != (2, 0, 0):
            errors.append(f"code {codes[3]}: level/mode/STARTLV {got}, expected (2, 0, 0)")
        vicemon.monitor(PORT, f"> {vars_ + 22:04x} 01")    # LEVELDONE: the level is done
        vicemon.stop_at(PORT, lab["code_screen"], ram_path, timeout=30)
        vicemon.monitor(PORT, "del")
        time.sleep(1.5)
        scr = saved(0x4000, 0x43e7)
        shown = "".join(chr(c + 64) for c in scr[10 * 40 + 15:10 * 40 + 25:2])
        if shown != codes[4]:
            errors.append(f"the code screen shows {shown!r}, expected {codes[4]!r}")
        shot = os.path.join(build.BUILD, "smoke_codes.png").replace("\\", "/")
        vicemon.monitor(PORT, f'screenshot "{shot}" 2')
        vicemon.monitor(PORT, f"> {lab['TESTKEYS']:04x} 10")    # fire: on to level 4
        time.sleep(0.5)
        vicemon.monitor(PORT, f"> {lab['TESTKEYS']:04x} 00")
        _, ram = vicemon.stop_at(PORT, lab["game"], ram_path, timeout=60)
        vicemon.monitor(PORT, "del")
        if ram[vars_ + 12] != 3:
            errors.append(f"after the code screen: level {ram[vars_ + 12] + 1}, expected 4")
    except (TimeoutError, RuntimeError, OSError, KeyError) as e:
        errors.append(str(e))
    finally:
        v.kill()
    return errors


def main() -> None:
    lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "en"
    chosen = [a for a in sys.argv[1:] if a in ALL] or ALL
    name = "mijnmol" if lang == "en" else f"mijnmol-{lang}"
    if "--no-build" not in sys.argv:
        build.net()
        build.game(lang)
    prg = os.path.join(build.BUILD, f"{name}.prg")
    lab = labels(name)
    failed = False
    for scenario in chosen:
        errors = run_codes(prg, lab, lang) if scenario == "codes" else run(scenario, prg, lab)
        print(f"{scenario:8} {'ok' if not errors else 'FAIL: ' + '; '.join(errors)}", flush=True)
        failed |= bool(errors)
    print("FAIL" if failed else "PASS: every mode runs")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
