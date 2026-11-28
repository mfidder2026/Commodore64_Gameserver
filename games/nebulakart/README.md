# Nebula Kart OME

> Part of the **[Commodore 64 Game Server](../../README.md)**. *Online Multiplayer Enabled*: up to four racers, each on their own C64; the computer drives the empty karts.

**Nebula Kart** is a new game, not a port: a pseudo-3D kart racer for the C64 across three alien
worlds (Dune Run, Ice Ridge, Lava Rift, Neon Canyon, Moss Moon), with parallax skies, hills, jumps, time gates and a sprite
multiplexer. Its source lives in its own repository,
[mfidder2026/nebula-kart](https://github.com/mfidder2026/nebula-kart) (Kick Assembler), here as the
submodule `nebula-kart`. The game was built for lockstep from the start.

<p align="center">
  <img src="docs/images/game-4players.png" width="100%" alt="Four C64s in one race, each from its own kart">
</p>

## Status

| Step | State |
|---|---|
| 1. Four equal karts | **done**: every person's kart runs the full physics (steering velocity, curves, jumps, crashes, cells, gates, laps, the clock), in the same order on every C64 |
| 2. Deterministic | **done**: `python tools/dettest.py 9000`: four bots, PAL, PAL with 0-3 frames of waiting per tick and NTSC end in the same game state |
| 3. Network code for 4 players (`framework/c64/net`) | **done**: `NET_PLAYERS = 4`, the code at `$E000` |
| 4. Lobby with tables | **done**: the standard lobby; the table's option is the race |
| 5. End-to-end test | **done** over WiC64 in VICE: 2 players (41 matching checksums), 4 players (204 matching checksums in 2 minutes), back to the lobby after the race. **RR-Net and a real C64 Ultimate: not yet tested** |

## Playing

Load the disk's first file, `nebula`: the framework's standard lobby, with **tables**.

- `N` opens a table: choose the race with the joystick or the cursor keys, FIRE opens it:
  - **The cup**: Dune Run, Ice Ridge, Lava Rift, Neon Canyon and Moss Moon, three laps each;
  - **Dune Run**, **Ice Ridge**, **Lava Rift**, **Neon Canyon** or **Moss Moon**: one race.
- Up to three others sit down (FIRE on a table). The host starts with FIRE whenever they like,
  also alone; the computer drives the empty karts.
- The players are racers 1-4 in the order they sat down; each uses joystick port 2. Fire or up
  accelerates, down brakes, left and right steer.
- Every C64 shows the race from its own kart, in its own colour (light blue, green, purple,
  cyan). The HUD shows your lap, position, speed, time and score, and the racers' names from the
  lobby in their colours (the lobby option `HANDOFF_NAMES`). After each race it shows the
  finishing order, after the cup the standings by score.
- The clock: 30 seconds per race, time gates add 10. Out of time, your kart stops until the
  others are done. The race ends when every racer has finished or run out of time; after the
  last race everyone is back at the lobby.
- `Q` (any player) ends the game for all.
- Key `L` in the lobby: the normal one-player game with the title, the demo and the high scores.

**Head-to-head, without a server:** as M.U.L.E.: up to four C64s on the same network press **H**,
the host **1** (it opens a table and chooses the race), the others **2**. See the
[standard lobby](../../framework/c64/lobby/README.md#head-to-head-directc).

## How the online version works

The game logic was already a fixed tick in the main loop, with the raster interrupt only
displaying. For four players:

- **Four equal karts.** A kart's state is 32 bytes of the zero page (position, speeds, the
  curve under it, lap, clock, score, timers). The state of every kart lives in `kState`; the
  kart being ticked is swapped into the zero page. A kart table (`$CEC0`) holds every kart's
  track position, x, lap and speed. Before a kart's tick the other three become its
  "opponents" (a view), so the old one-player code for collisions, positions and the autopilot
  works unchanged. One C64 with one player never swaps.
- **The same order everywhere.** The people's karts tick in the order 0-3 on every C64; the
  local kart is swapped back for the display. Sounds and HUD messages only come from the
  local kart. Cells and gates are a bit per kart.
- **The computer's karts** drive on at their own speed in their own lane, as in the
  one-player game.
- **Lockstep.** `netTick` calls the framework's `net_step` before every tick and turns the four
  inputs into the karts' joystick bits. The checksum covers the kart table, the track and the
  race state.
- **Memory.** `net.s` is assembled for `$E000` per network type; the game file carries it at
  `$5000` (where the one-player build has its C128 monitor code) and copies it up at start. The
  files are packed with the framework's packer, whose unpacker puts the handoff block into
  `net_hb`. `NET_TAIL` is `$C000` (the lobby loads up to about `$6700`).
- **Speed.** Four karts with the full physics cost about 2,000-3,000 cycles each per tick; with four
  players the display runs at 25 frames per second while the game keeps 50 ticks per second.

## Building

```bash
git submodule update --init games/nebulakart/nebula-kart
python tools/build.py disk        # build/nebula.d64: the lobby and the game per network type
python tools/build.py testdisk    # build/nebula-test.d64: NETBOT builds for nettest.py
python tools/dettest.py 6000      # the determinism test
python ../../framework/tools/nettest.py . 120 --wic64 --players 4
```

Besides cc65 and VICE (through `framework/tools/c64env.py`) the build needs **Java** and
**Kick Assembler**: `$KICKASS_JAR`, `"KICKASS_JAR"` in `paths.local.json`, or
`c64/kick/KickAss.jar` next to the repository. `$NEBULA_KART_DIR` builds from another copy of
the source than the submodule.

| File | What |
|---|---|
| `nebula-kart/` | The game (submodule): `src/race.asm`, `src/front.asm`; `src/netgame.asm` and `src/netgame.inc` for the network build |
| `lobby/game.h` | The standard lobby's settings: game id 9, tables with the race as the option, `HANDOFF_NAMES` |
| `tools/build.py` | `net.s` per network type, the game with Kick Assembler (`-define NET`), the packer, the lobby, the disk |
| `tools/dettest.py` | The determinism test (`DETTEST`: four bots, no network) |
