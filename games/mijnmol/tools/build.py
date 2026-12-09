#!/usr/bin/env python3
"""
Build script for Mijnmol: the data, the network code, the game, the lobby and the disks.

    python tools/build.py [--lang en|nl]            build/mijnmol.prg (English) or build/mijnmol-nl.prg
    python tools/build.py disk                      build/mijnmol.d64 and build/mijnmol-nl.d64
    python tools/build.py testdisk                  build/mijnmol-test.d64: a test bot plays (framework/tools/nettest.py)
    python tools/build.py run [--lang en|nl]        build and start the game in VICE (no network)

The game is written for Kick Assembler (src/mijnmol.asm); tools/make_data.py (font, tiles, sprites,
levels), tools/border_hud.py (the sprites in the border), tools/title_picture.py, tools/lift_scene.py and
tools/music.py make its data. The network
code is the framework's net.s, assembled once per network type (Ultimate, RR-Net, WiC64) for $B000
with the jump table src/jump.s in front; all three are in the game file, which copies the one the
lobby's handoff block names to $B000.
Kick Assembler writes one memory image with everything in its final place ($0801-$CFFF); the
framework's packer (framework/c64/packer) turns it into a self-extracting PRG that unpacks with the
screen blanked and starts the game at $080D.
Generated files go to build/gen/: common/ (music, title picture, lift scene), en/ and nl/ (graphics,
levels, texts), net/ and net-bot/ (the network code without and with the test bot).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")
SRC = os.path.join(ROOT, "src")
BUILD = os.path.join(ROOT, "build")
GEN = os.path.join(BUILD, "gen")
# the game server's framework: framework/ in Mijnmol's own repository, ../../framework in the game server's
FRAMEWORK = next((p for p in (os.path.join(ROOT, "framework"), os.path.join(ROOT, "..", "..", "framework"))
                  if os.path.isdir(p)), os.path.join(ROOT, "framework"))
sys.path.insert(0, os.path.join(FRAMEWORK, "tools"))
sys.path.insert(0, os.path.join(FRAMEWORK, "c64", "packer"))
import c64env  # noqa: E402
from pack import pack  # noqa: E402

NET_SRC = os.path.join(c64env.FRAMEWORK, "c64", "net", "net.s")
LOBBY_SRC = os.path.join(c64env.FRAMEWORK, "c64", "lobby")
DRIVERS = [("NET_UCI", "uci"), ("NET_RR", "rr"), ("NET_WIC", "wic")]  # order = handoff driver 1, 2, 3
SHARED = ["net_hb", "net_in0", "net_in1", "net_keys", "net_tick"]   # the same address in every driver
LANGS = ["en", "nl"]
LOBBY_FILE, GAME_FILE = "mijnmol", "mmgame"
ENTRY = 0x080D                  # jmp start (the lobby also starts a game file with JMP $080D)
IMAGE_START, IMAGE_END = 0x0400, 0xFFFB   # the packer's raw image


def run(cmd: list[str], cwd: str = ROOT, quiet: bool = False) -> str:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout + r.stderr)
        sys.exit(f"failed: {' '.join(cmd)}")
    if not quiet and r.stdout.strip():
        print(r.stdout.rstrip())
    return r.stdout


def stale(outputs: list[str], inputs: list[str]) -> bool:
    """True when an output is missing or older than an input (the slow tools only run when needed)."""
    if not all(os.path.exists(o) for o in outputs):
        return True
    newest = max(os.path.getmtime(i) for i in inputs)
    return any(os.path.getmtime(o) < newest for o in outputs)


def data(lang: str) -> None:
    common = os.path.join(GEN, "common")
    os.makedirs(common, exist_ok=True)
    for tool, output in (("title_picture.py", "title_picture.bin"), ("lift_scene.py", "gen_lift.asm"),
                         ("music.py", "gen_song.asm")):
        tool = os.path.join(TOOLS, tool)
        if stale([os.path.join(common, output)], [tool]):
            run([sys.executable, tool, "--out", common], quiet=True)
    out = os.path.join(GEN, lang)
    inputs = [os.path.join(TOOLS, f) for f in ("make_data.py", "gfx.py")] + \
             [os.path.join(ROOT, f) for f in ("levels.txt", "arenas.txt")]
    if stale([os.path.join(out, "gen_const.asm")], inputs):
        os.makedirs(out, exist_ok=True)
        run([sys.executable, os.path.join(TOOLS, "make_data.py"), "--lang", lang, "--out", out], quiet=True)
    hud = os.path.join(TOOLS, "border_hud.py")
    if stale([os.path.join(out, "gen_hud.asm")], [hud, os.path.join(SRC, "texts.asm")]):
        os.makedirs(out, exist_ok=True)
        run([sys.executable, hud, "--lang", lang, "--out", out], quiet=True)


def net(variant: str = "net", defines: list[str] | None = None) -> str:
    """net.s once per driver: build/gen/<variant>/net_uci.bin, net_rr.bin, net_wic.bin and gen_net.asm."""
    out = os.path.join(GEN, variant)
    tmp = os.path.join(BUILD, "obj", variant)
    os.makedirs(out, exist_ok=True)
    os.makedirs(tmp, exist_ok=True)
    dargs = sum((["-D", d] for d in defines or []), [])
    labels_per = {}
    jump_o = os.path.join(tmp, "jump.o")
    run([c64env.cc65("ca65"), "--cpu", "6502", "-o", jump_o, os.path.join(SRC, "jump.s")])
    for define, short in DRIVERS:
        net_o, lbl = os.path.join(tmp, f"net_{short}.o"), os.path.join(tmp, f"net_{short}.lbl")
        run([c64env.cc65("ca65"), "--cpu", "6502", "-I", SRC, "-D", define, *dargs, "-o", net_o, NET_SRC])
        run([c64env.cc65("ld65"), "-C", os.path.join(SRC, "net.cfg"), "-o", os.path.join(out, f"net_{short}.bin"),
             "-Ln", lbl, jump_o, net_o])
        labels = {}
        with open(lbl) as f:
            for line in f:
                m = re.match(r"al ([0-9A-F]+) \.(\w+)", line)
                if m:
                    labels[m.group(2)] = int(m.group(1), 16)
        labels_per[short] = labels
    for name in SHARED:
        where = {k: v[name] for k, v in labels_per.items()}
        if len(set(where.values())) != 1:
            sys.exit(f"{name} is not at the same address in every driver: {where}")
    first = labels_per["uci"]
    with open(os.path.join(BUILD, "main.lbl"), "w") as f:  # for framework/tools/nettest.py --direct (net_tick)
        for name in SHARED:
            f.write(f"al {first[name]:06X} .{name}\n")
    with open(os.path.join(out, "gen_net.asm"), "w") as f:
        f.write("// made by tools/build.py: do not edit\n.const NET_AVAILABLE = 1\n")
        f.write(".label NET_START = $b000\n.label NET_STEP = $b003\n.label NET_IDLE = $b006\n"
                ".label NET_END = $b009\n")
        for name in SHARED:
            f.write(f".label {name.upper()} = ${first[name]:04x}\n")
    return out


def image(raw: str, out: str) -> None:
    """Kick Assembler's PRG ($0801-...) as the packer's raw image: $0400-$FFFA, zeros around it."""
    with open(raw, "rb") as f:
        data = f.read()
    load = data[0] | data[1] << 8
    body = data[2:]
    if load < IMAGE_START or load + len(body) > 0xD000:
        sys.exit(f"the game image ${load:04X}-${load + len(body) - 1:04X} must lie in $0400-$CFFF")
    img = bytearray(IMAGE_END - IMAGE_START)
    img[load - IMAGE_START:load - IMAGE_START + len(body)] = body
    with open(out, "wb") as f:
        f.write(bytes([IMAGE_START & 0xFF, IMAGE_START >> 8]) + img)


def game(lang: str = "en", net_variant: str = "net", name: str | None = None,
         defines: list[str] | None = None) -> str:
    """Assembles src/mijnmol.asm and packs it: build/<name>.prg (default mijnmol.prg, mijnmol-nl.prg)."""
    data(lang)
    name = name or ("mijnmol" if lang == "en" else f"mijnmol-{lang}")
    odir = os.path.join(BUILD, "ka", name)
    os.makedirs(odir, exist_ok=True)
    raw = os.path.join(odir, "raw.prg")
    defs = (["LANG_NL"] if lang == "nl" else []) + (defines or [])
    out = run([*c64env.kickass(), os.path.join(SRC, "mijnmol.asm"), "-odir", odir, "-o", raw, "-vicesymbols",
               "-showmem", *sum((["-define", d] for d in defs), []),
               "-libdir", os.path.join(GEN, "common"), "-libdir", os.path.join(GEN, lang),
               "-libdir", os.path.join(GEN, net_variant)], quiet=True)
    if "Error" in out:
        print(out)
        sys.exit("assembling failed")
    for line in out.splitlines():
        if line.startswith("code up to"):
            print(f"{name}: {line.strip()}")
    img = os.path.join(odir, "image.prg")
    image(raw, img)
    prg = os.path.join(BUILD, f"{name}.prg")
    pack(img, prg, ENTRY)
    return prg


def lobby() -> str:
    """The framework's standard lobby with lobby/game.h: build/lobby.prg"""
    tmp = os.path.join(BUILD, "obj", "lobby")
    os.makedirs(tmp, exist_ok=True)
    files = []
    for f in ("main.c", "net.c", "rrnet.s", "uci.s", "wic64.s", "loader.s"):
        shutil.copy(os.path.join(LOBBY_SRC, f), tmp)  # cl65 leaves its objects next to the sources
        files.append(f)
    for f in os.listdir(LOBBY_SRC):
        if f.endswith((".h", ".c")) and f not in files:
            shutil.copy(os.path.join(LOBBY_SRC, f), tmp)  # included by main.c (net.h, direct.c, tables.c)
    out = os.path.join(BUILD, "lobby.prg")
    run([c64env.cc65("cl65"), "-t", "c64", "-O", "-I", os.path.join(ROOT, "lobby"), "-o", out,
         "-m", os.path.join(tmp, "lobby.map"), *files], cwd=tmp)
    return out


def disk(prg: str, d64: str) -> str:
    run([c64env.vice("c1541"), "-format", "mijnmol,mm", "d64", d64, "-write", lobby(), LOBBY_FILE,
         "-write", prg, GAME_FILE], quiet=True)
    print(f"built {os.path.relpath(d64, ROOT)}")
    return d64


def main(argv: list[str]) -> None:
    lang = argv[argv.index("--lang") + 1] if "--lang" in argv else "en"
    if lang not in LANGS:
        sys.exit(f"--lang: one of {', '.join(LANGS)}")
    action = next((a for a in argv[1:] if not a.startswith("--") and a not in LANGS), "")
    os.makedirs(BUILD, exist_ok=True)
    if action == "disk":
        net()
        for lg in LANGS:
            name = "mijnmol" if lg == "en" else f"mijnmol-{lg}"
            disk(game(lg), os.path.join(BUILD, f"{name}.d64"))
    elif action == "testdisk":
        net("net-bot", ["NETBOT"])
        disk(game(lang, "net-bot", name="mijnmol-test"), os.path.join(BUILD, "mijnmol-test.d64"))
    elif action in ("", "run"):
        net()
        prg = game(lang)
        if action == "run":
            subprocess.Popen([c64env.vice("x64sc"), "-pal", "-autostart", prg],
                             start_new_session=os.name != "nt")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv)
