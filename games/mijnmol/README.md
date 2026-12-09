# Mijnmol

> Part of the **[Commodore 64 Game Server](../../README.md)**. *Online Multiplayer Enabled*: up to eight moles, each on their own C64.

**Mijnmol** ("mine mole") is an original maze arcade game for the C64, written for this repository:
Moos the mole blasts his way through a mine with dynamite, past beetles, slimers and bats, and down
the ladder to the next level. Alone, together with up to three friends through the mine, or up to
eight moles against each other in an arena. English and Dutch. The mine fills the whole screen: the
score, the lives and every mole's dynamite and fire are shown in the opened border (PAL).

<p align="center">
  <img src="docs/images/title.png" width="32%" alt="The title picture">
  <img src="docs/images/lift.png" width="32%" alt="The lift scene">
  <img src="docs/images/coop.png" width="32%" alt="Four moles in the mine">
</p>
<p align="center">
  <img src="docs/images/battle.png" width="32%" alt="Eight moles in a battle">
  <img src="docs/images/round.png" width="32%" alt="Before a round">
  <img src="docs/images/lobby-table.png" width="32%" alt="A table in the lobby">
</p>

## Playing

Load the disk's first file (`LOAD"*",8,1` / `RUN`): the framework's standard lobby
([framework/c64/lobby](../../framework/c64/lobby/README.md)) with **tables**. `mijnmol.d64` is the
English version, `mijnmol-nl.d64` the Dutch one; they play together online.
- **L** in the start menu: the game on this C64. On the title screen **1** (or fire) solo,
  **2** co-op, **3** battle; co-op and battle then ask for **2**, **3** or **4** moles.
  Moos plays with joystick 2 or W A S D + SPACE, Mies with joystick 1 or the cursor keys + RETURN,
  Bram and Saar with joysticks 3 and 4 on a 4-player adapter in the user port (Protovision/CGA).
  **M** switches the music. After every level a code of five letters: **C** on the title screen and
  that code start the next game at that level.
- **Online:** a host opens a table and chooses the game, **Co-op (2-4)** or **Battle (2-8)**;
  the others sit down, the host starts. Seat 1 plays Moos, seat 2 Mies, and so on up to Lot.
  Co-op with more than four moles plays a battle; alone at the table the host plays solo.
  **Q** (any player) ends the game for everyone; after the game every C64 goes back to the lobby.
- **Head-to-head, without a server:** **H** in the start menu; the host opens a table on the LAN,
  the others join (C64 Ultimate with the Command Interface's `$0A`, or VICE with RR-Net).

The rules, the modes, the beasts and the memory map: [docs/DESIGN.md](docs/DESIGN.md).

## Status

| Step | State |
|---|---|
| 1. The game: solo, co-op 2-4, battle 2-8, English and Dutch | **done**: `python tools/smoketest.py` starts every mode in VICE |
| 2. Online, at a table | **done** over WiC64: VICE ↔ VICE (`nettest.py --wic64`), co-op with 2 and 4 C64s and battles with 3 (English and Dutch together), 4 and 8, whole games with matching checksums. Over RR-Net (VICE with Npcap on Windows): co-op with 4 C64s through the server (`nettest.py . 120 --players 4`) and head-to-head without a server with 2 and 4 C64s (`nettest.py . 60 --direct [--players 4]`). The C64 Ultimate is **not yet tested** with this game |
| 3. Docs and release | **done** |

## Building

```bash
python tools/build.py                 # build/mijnmol.prg (English); --lang nl: build/mijnmol-nl.prg
python tools/build.py run [--lang nl] # build and start it in VICE
python tools/build.py disk            # build/mijnmol.d64 and build/mijnmol-nl.d64: the lobby + the game
python tools/build.py testdisk        # build/mijnmol-test.d64: a test bot plays (nettest)
python tools/smoketest.py             # every mode in VICE
python ../../framework/tools/nettest.py . 300 --players 4 [--option 1] [--wic64]
```

Needs Kick Assembler (`KICKASS_JAR`, see `framework/tools/c64env.py`), Java, cc65, VICE and Python 3
with Pillow and numpy.

The tools make everything from text and code:

| Tool | Makes |
|---|---|
| `tools/gfx.py`, `tools/make_data.py` | the font, the tiles and sprites (as text art), the levels (`levels.txt`) and their codes, the arenas (`arenas.txt`) and the instructions screen, per language; `--preview` writes PNGs to `build/preview` |
| `tools/title_picture.py` | the title picture (a multicolor bitmap) |
| `tools/lift_scene.py` | the lift scene: the shaft's characters and map, the cage and the moles |
| `tools/music.py` | the music (`src/music.asm` plays it) |
| `tools/border_hud.py` | the border HUD's sprites (the words, the moles' names) and the digits, bomb, flame and dots the game draws into them; `--preview` writes a PNG |
| `tools/build.py` | the network code (the framework's `net.s` per driver), the game image, packing, the lobby, the disks |

## How the online version works

- One game file (`mmgame`) holds the network code for all three drivers (C64 Ultimate, WiC64,
  RR-Net); the game copies the one the lobby's handoff block names to `$B000`.
- Lockstep through the framework's `net.s` with `NET_PLAYERS = 8`: a tick is two frames (25 per
  second); every tick each C64 sends its input and waits for everyone's (slot i = mole i). The game
  reads its own controls (`NET_INPUT`: both joysticks and the keyboard, plus Q).
- Everything the game decides depends only on the inputs, the server's seed and the frame count.
  Every 64 ticks the server compares a checksum of the field, the moles, the beasts and the
  dynamite (`src/netgame.inc`).
- The table's option (handoff byte 11, bits 4-7) is the game: 0 co-op, 1 battle; the number of
  players (bits 0-3) is the number of moles.
