#!/usr/bin/env python3
"""
Smoke test for Mijnmol in VICE: boots the packed game, starts every game mode through the test bytes
and checks that the game really runs.

    python tools/smoketest.py [--no-build] [--lang en|nl] [scenario ...]

Scenarios: solo, coop2, coop4, battle4, battle8 (default: all). Each one starts its own VICE (real
speed, minimized), waits for the title screen, writes the mode and the number of moles to the test bytes
($8504, $8505: see src/mijnmol.asm), and stops at the game loop: the mode, the number of moles and
the moles' start cells must be right. Then the moles walk and drop dynamite (test keys, $8500-$8503)
for a while; at the game loop again the frame counter must have moved and the moles too.
Screenshots go to build/smoke_<scenario>.png. battle8 plays eight moles on one C64 (only the test
tool can do that locally; moles 5-8 stand still).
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


def main() -> None:
    lang = sys.argv[sys.argv.index("--lang") + 1] if "--lang" in sys.argv else "en"
    chosen = [a for a in sys.argv[1:] if a in SCENARIOS] or list(SCENARIOS)
    name = "mijnmol" if lang == "en" else f"mijnmol-{lang}"
    if "--no-build" not in sys.argv:
        build.net()
        build.game(lang)
    prg = os.path.join(build.BUILD, f"{name}.prg")
    lab = labels(name)
    failed = False
    for scenario in chosen:
        errors = run(scenario, prg, lab)
        print(f"{scenario:8} {'ok' if not errors else 'FAIL: ' + '; '.join(errors)}", flush=True)
        failed |= bool(errors)
    print("FAIL" if failed else "PASS: every mode runs")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
