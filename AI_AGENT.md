# AI_AGENT.md: rules for AI agents working on this repository

Every AI agent (and every human) working on this repository reads this file first.

This repository is the **Commodore 64 Game Server**: one game server, a shared C64
framework and several *Online Multiplayer Enabled* (OME) games. Read this file
before changing anything. These rules keep all games working together. The
repository is public, so everything in it must be in **English**: code,
comments, docs and commit messages.

## Layout: where things live

| Path | What | Who uses it |
|---|---|---|
| `server/` | The game server (C#/.NET 8): core, transports, game modules, bots, dashboard, tests | all games |
| `framework/c64/lobby/` | The standard C64 lobby (cc65) with Ultimate/WiC64/RR-Net drivers; `tables.c` for games with tables (`GAME_TABLES`) | every game with `"lobby": "framework"` |
| `framework/c64/net/` | In-game network code for lockstep games: handoff, lockstep, checksums, drivers, back to the lobby. `NET_PLAYERS = 2-8` for more than two players, `NET_SPLIT = 1` for four segments (cramped games), `NET_BOT_PERSON = 1` for a test bot that moves like a person | Exploding Fist, Pitstop II, M.U.L.E., Archon, Spy vs Spy, Nebula Kart, Mijnmol (Bubble Bobble still has its own copy, `src/bbnet.s`) |
| `framework/c64/packer/` | LZ packer + self-extracting loader | games that need it |
| `framework/c64/linktest/` | The C64 Ultimate link test (cc65): two C64s directly, the firmware's `$0A` (UDP from a fixed local port) or RR-Net; uses the lobby's `uci.s` and `rrnet.s` | `RELEASE/tools/linktest.d64` |
| `framework/tools/c64env.py` | Finds VICE and cc65 | every build/test script |
| `framework/tools/vicemon.py`, `dis6502.py`, `nettest.py` | VICE monitor helper, a 6502 disassembler, the generic end-to-end test (reads `game.json` "nettest") | game tools |
| `framework/tools/imagebuild.py`, `determinism.py` | The "snapshot + patches" build for games without source (areas files may include others), and the determinism test (several VICEs, RAM compared); `waitpatch.py` generates wait loop patches for games with virtual frames; `ImageGame(local_net=False)` builds the local game without `net.s` | Exploding Fist, Pitstop II, M.U.L.E., Archon, Spy vs Spy |
| `framework/release/` | Start scripts (server, VICE) and the README for `RELEASE/` | the release |
| `framework/release/Dockerfile`, `docker-compose.yml` | The server in the user's own Docker: an image built from RELEASE's `server/linux-x64` / `linux-arm64` (no registry; [docs/docker.md](docs/docker.md)) | the release |
| `games/<name>/` | One game: `game.json`, `README.md`, source, tools, docs | that game only |
| `docs/` | Architecture, protocol, adding-a-game, central images | everyone |
| `build.py` | Builds/tests the server and all games via `games/*/game.json`; `release` fills `RELEASE/` | everyone |
| `RELEASE/` | The latest ready-to-run files: server builds, disk images, start scripts. Generated, but committed | players |

## The main rule: shared changes apply to all games

**Framework or server changes are changes for every game.**

1. **Do not fork shared code into a game folder.** If a game needs different
   behaviour from the lobby, the packer, the tool lookup or the server, make the
   shared code configurable: `game.h` for the lobby, `settings` and the module for
   the server, `BotProfile` for the bots. Then use that setting in the game.
2. **After changing shared code, build and test every game.** Run `python build.py`
   and `python build.py test`, not only the game you were working on.
3. **Fix a bug where it lives.** A bug in the lobby, a driver, the protocol or the
   server is fixed in `framework/` or `server/` once, not patched per game.
4. **Protocol changes** (`docs/protocol.md`, `server/src/C64GameServer.Core/Protocol/Protocol.cs`, the C64
   drivers) must stay backward compatible, or be done for all games in the same
   change. Message types `$00-$7F` are the platform's; `$80-$FF` belong to a game.
   Byte 1 of a game message is always the session id.
5. **Keep these in sync** when a game is added or changed:
   - `games/<name>/game.json`;
   - the default games in `server/src/C64GameServer.Core/Core/ServerConfig.cs`;
   - the module in `GameRegistry.FromConfig` (`Games/GameModules.cs`);
   - the bot profile in `BotProfile.For` (`Bots/BotClient.cs`);
   - the table in `README.md` and the section in `docs/protocol.md`.
6. **Every game supports the same networks**: C64 Ultimate (UDP), WiC64 (TCP, real and in
   VICE) and VICE with RR-Net. A new game, or a new network type, is only done when all
   games have it. The standard lobby already has all three drivers.

## The lobby standard (every game)

Every OME game gives the player the same experience as Wizard of Wor:

1. **Start**: a menu (standard lobby): local game, head-to-head, online via a game server,
   change name, change server. The name and (Ultimate, WiC64) the server's IP are asked when
   first needed and saved on the disk; once a server is set, later starts go straight to the
   lobby. The player can enter any server's IP, so they can also play on someone else's server.
   Without network hardware a game with a local game (`LOCAL_GAME_TEXT`) loads it at once.
2. **Lobby**: a list of everyone online *for this game*, with **PERSON**/**BOT** and
   **FREE**/**BUSY**/**PLAYING** (from the PLAYERS message).
3. **Choose**: joystick/cursor up-down selects, **FIRE**/RETURN invites. The player can
   choose a person or a bot.
4. **Invited**: the bottom line shows the inviter; **FIRE** (or Y) plays, **N** declines.
5. **After a game**, or when the opponent disappears: back to the lobby.
6. **F1** in the lobby goes back to the start menu; from there the player connects again.

New games use `framework/c64/lobby` with a `games/<name>/lobby/game.h`. They do not
get their own lobby unless the lobby has to live inside the game (as in Wizard of
Wor) and the game still meets the standard above.

## The server and the dashboard

- Games are generic in the core. Game-specific logic only lives in a module
  (`IGameModule` / `RelayModule`) in `server/src/C64GameServer.Core/Games/`.
- The dashboard (`server/src/C64GameServer/Dashboard.cs`) builds **one tab per game**
  from the `games` list. Never hard-code a game in the page. Everything in the status
  JSON that belongs to a game carries a `gameId`: players, sessions, challenges and events.
- Event log entries get their game from the session or the player (`LogEvent`). Pass
  `game:` when there is neither.
- Bots are configured per game in `server.json` (`games[].bots`). A bot plays real
  lockstep as described by its game's `BotProfile`: packet length, input window, tick
  rate, idle input, and how long to wait for the first input.
- Run `dotnet test` in `server/` after every server change (`python build.py server`).

## Per-game rules

### Bubble Bobble OME (`games/bubblebobble`)

- **No byte of the original rebb64 may move.** Changes are same-size patches
  (`BB_PATCH_END`) or code in the BB-LAN areas. `tools/build.py` checks the layout
  against `tools/original-layout.json`. `python tools/build.py verify` must stay
  byte-identical to the original.
- Memory is almost full: RR build 2 bytes free, UCI 26, WiC64 37
  (`python tools/build.py` prints it). The packed PRG must stay below `$D000`.
- Determinism: `python tools/dettest.py` must PASS after every change to `src/`.
- Head-to-head without the server (lobby key H, `DIRECT_DELAY` in `lobby/game.h`):
  `python tools/directtest.py 80` (two VICEs with RR-Net, host and joiner, no server).
- The lobby ↔ game handoff block at `$03C0` and the result at `$033C` are described in
  `docs/TECHNICAL.md`; the lobby and the game must agree on them.

### The Way of the Exploding Fist OME (`games/explodingfist`)

- **No source code**: the base is `orig/fist-1158.bin`, the RAM image at the game's entry (made by
  `tools/snapshot.py` from the clean disk; its hash is in `orig/fist-1158.json`). Never edit it; all changes are
  ca65 patches in `src/main.s`. A segment `P_xxxx` lands at `$xxxx`; every patched byte must lie in an area of
  `src/areas.json` (the build checks it). Same-size patches in the original code, new code in `$F540-$FF3F`
  (the invisible floor rows of the bitmap; about 1.1 KB left).
- Our code lies under the KERNAL ROM: never switch the KERNAL in from there (`$01` must keep `$E000` as RAM);
  the framework's `net_end` copies its last part to `NET_TAIL` for that reason.
- Determinism: `python tools/dettest.py 6200` (a whole match: PAL, NTSC, 0-3 frames of jitter) must PASS. The
  IRQ's display, the music and its zero page (`$14-$33`, `$F9-$FE`) may differ; the checksum
  (`src/netgame.inc`) leaves them out.
- End to end: `python ../../framework/tools/nettest.py . 120 [--wic64|--bot]`.

### Wizard of Wor OME (`games/wizardofwor`)

- Every change to the original image is a same-size patch. The cartridge build must
  keep matching `BASELINE_CART_MD5` (checked by `tools/build.py`).
- 64tass: a native one (`TASS_DIR`, `paths.local.json` or `c64/64tass/`), otherwise in WSL (`tools/64tass.sh`).
- Determinism: `python tools/dettest.py` (PAL vs NTSC).
- The network code lives at `$5D00-$7FFF` (`src/net/`); its data ends at about `$7F58`, so only about
  170 bytes are left there. The drivers are `uci.asm`, `net_rrnet.asm` (ip65, UDP) and `wic64.asm`
  (TCP). A WiC64 sends every 4th tick and the server gives WiC64 sessions an input delay of 8.
- `python tools/servertest.py 90 [--bot]`: the server plus two VICEs with the WiC64 (or one against a bot).

### Pitstop II (`games/pitstop2`)

- Same "snapshot + patches" build as Exploding Fist (`orig/pitstop2-9403.bin`, from the tape version with
  the trainer question answered N). `python tools/build.py` is the clean original game as one PRG (`pitl`
  on the disk, loaded by the lobby's key L through `LOCAL_GAME_FILE`).
- Online builds (`ONLINE`, implied by `NET_*` and `DETTEST`) use `src/areas-online.json`. The raster IRQ
  only draws; the race logic (`$3835`-`$3EC9`, ends with RTI) runs as slots from the main loop
  (`pit_pass` at `$41A0`). Anything the display IRQ writes that the logic reads breaks lockstep: check new
  patches with a flow trace (IRQ writes vs logic/main reads) and `python tools/dettest.py 6000`.
- `python ../../framework/tools/nettest.py . 180 [--wic64|--bot]` is the end-to-end test.

### M.U.L.E. (`games/mule`)

- Two files on the disk: `m.u.l.e.` (title and options) loads `&` (the game, entry `$972B`). The snapshot
  is taken at `$972B` from the disk without the cracker's texts (`tools/crackfix.py`).
- Virtual frames: the raster IRQ `$5F17` only draws; its frame logic (clocks, inputs, count-downs, music,
  the frame task `$58`) runs as `mule_tick`, where the main program waits. `tools/waits.py` generates the
  wait loop patches (tight loops, loop heads, calls, jumps back): a new hang in the test build = a wait
  loop to add there. Find it with `hunt`-style runs: sample the PC, read the stack at `mule_tick`.
- Memory is scarce: our code fills gaps (`src/areas-online.json`; the README's table). Check every new
  "dead" area for indirect use: the raster handler `$8B3C` inside the old title is set via `JSR $8571`.
  VICE's memmap misses code above `$A000` and never sees VIC fetches below `$4000`.
- Session: slots = seats; the table's option is the level (`$E504`); `$972B` (the game's restart) ends it.
- `python tools/dettest.py <ticks> humans=N`; `python ../../framework/tools/nettest.py . 240 --players 4`.

### Archon (`games/archon`)

- One file on the tape (`$0801-$A9FF`, a block move, then `$6100`). The snapshot is taken at `$6100` from the
  file without the cracker's line (`tools/crackfix.py`); that clean file is also the lobby's key L (`archl`),
  with a `JMP $0810` at `$080D`: the lobby starts every game at `$080D` (SYS 2061), the tape's file has SYS 2064.
- Virtual frames as in M.U.L.E.: the raster IRQ's frame logic (through `$BCCC`) runs as `arch_tick` where the
  main program waits (`tools/waits.py`). The KERNAL's jiffy clock (`$A0-$A2`) is virtual too: 6 jiffies per
  5 ticks, the CIA timer IRQ only acknowledged. Wait stubs come first in `$C500` (same addresses in every build).
- All our code lies in `$C000-$CFFF`, which the game never touches. Slot 0 = light (port 1), slot 1 = dark.
- `python tools/dettest.py 10000 humans=1` (also `humans=2`, and no `humans=`: the demo);
  `python ../../framework/tools/nettest.py . 300 [--wic64|--bot]`. Two test bots rarely finish a game.

### Spy vs Spy (`games/spyvsspy`)

- One file on the disk; two unpackers and the cracker's mover end at `$660F`, where the snapshot is taken.
  The cracker's line on the options screen is blanked by a patch (`P_18E9`).
- A tick is one pass of the main loop (`$674E`, one spy per pass); `net_step` once per round. The clocks
  (`$9362`) run in the tick (7 virtual frames per 5 passes); the IRQ keeps drawing, sound and music, whose
  bytes the checksum and `tools/dettest.py` leave out. Anything new the IRQ writes that the game logic
  reads breaks lockstep. A desync that dettest does not show: halt both C64s of a nettest at the
  same tick (a temporary loop in `spy_tick`), save both RAMs with the monitor and compare them.
- `$C000-$CFFF` holds the demo's recorded inputs: online builds use `$C000-$C983` for our code (no demo
  there); the original game (`spyl`, `local_net=False`) keeps its demo, its entry lies in the table's
  unused ends.
- Private screen (table option bit 3): `spy_irqhalf` (at the IRQ's start of a half) and `spy_irqend` show
  the other spy's half black (ECM + bitmap, no sprites). It only writes VIC registers; keep it that way.
- `NET_TAIL` must lie outside the SPY/NET segments (`$C984`, the copy of `$0200-$03FF`): net_end copies
  its last part there while it runs.
- Head-to-head (lobby key H, `DIRECT_DELAY` in `lobby/game.h`) for every framework game:
  `python ../../framework/tools/nettest.py . 60 --direct [--option N] [--players N]` (VICEs, no
  server; M.U.L.E. up to 4: a table, everything by broadcast).
- `python tools/dettest.py 10000 humans=1` (also `humans=2`, `level=1-8`, `private=0|1`);
  `python ../../framework/tools/nettest.py . 300 --players 2` (`--players 1`: alone against the computer;
  `--option N`: the table's option, 8-15 private).

### Nebula Kart (`games/nebulakart`)

- A new game with source (Kick Assembler), in its own repository: the submodule `games/nebulakart/nebula-kart`
  ([mfidder2026/nebula-kart](https://github.com/mfidder2026/nebula-kart)). Change the game there and update the
  submodule here. `$NEBULA_KART_DIR` builds from another copy. The build needs Java and Kick Assembler
  (`$KICKASS_JAR`, `paths.local.json` or `c64/kick/KickAss.jar`).
- `tools/build.py` assembles `net.s` for `$E000` per network type (`net.bin`, `netsyms.asm`), builds the game with
  `-define NET`, packs it (`hb_addr` = `net_hb` = `$E000`) and makes the disk. The game copies `net.s` from `$5000`
  to `$E000` at start, leaving `net_hb` alone. `NET_TAIL` is `$C000`: the lobby loads up to about `$6700`.
- Game state for lockstep: the kart table (`$CEC0`), every kart's state (`kState`, `$CF00`), the zero page of the
  local kart and the cells (`$6700`). Anything the display writes that a tick reads breaks lockstep.
- `python tools/dettest.py 6000` (four bots: PAL, PAL with delays, NTSC) must PASS;
  `python ../../framework/tools/nettest.py . 120 --wic64 --players 4` is the end-to-end test.

### Mijnmol (`games/mijnmol`)

- An original game with its own source (Kick Assembler 5, `src/*.asm`); all data comes from the Python
  tools in `tools/` (graphics as text art, levels in `levels.txt`/`arenas.txt`). Texts in English and
  Dutch (`src/texts.asm`, build option `LANG_NL`): every new text goes into both languages.
- One memory image with everything in its final place, packed by `framework/c64/packer` (entry `$080D`);
  the handoff stays at `$03C0`. `net.s` (`NET_PLAYERS = 8`) is assembled per driver and all three lie at
  `$8C00`; the game copies the lobby's one to `$B000`. Moles and dynamite at `$8540-$85FF`, the music's
  variables at `$8600`: keep them apart, the checksum covers the first, not the second.
- Mole i is sprite i and slot i; beasts take the sprites the moles leave free. Everything the game
  decides must depend only on the inputs, the seed and the frame count (lockstep, 2 frames a tick).
  Online, `waitframe` runs `get_inputs` itself in a frame that has none (pauses, the lift scene): the
  ticks never stop during a session, and every C64 must call `waitframe` equally often.
- Border HUD (`src/hud.asm`, `tools/border_hud.py`): the mine lies in screen rows 0-23 with fine scroll 7
  (`$D011 = $1F`); a chain of four raster IRQs (48, 234, 248, 290) opens the top and bottom border and puts
  the sprites there. Rows 0 and 11 of every level and arena must stay granite (`make_data.py` checks it): a
  sprite there would not be done before the IRQ at line 234. Its variables (`HUDV`, `$8640-$86BF`) lie
  outside the checksum, and it only reads game state. `sprites_write` fills a shadow that the IRQ at line 48
  writes to the VIC. PAL only: on NTSC (no line 290) the HUD stays off.
- Level codes (`src/codes.asm`): `make_data.py` makes one per level from its map (`codes.bin`; the list in
  `build/gen/<lang>/codes.txt`), so changing a level changes its code. Code entry is local only (title
  screen, key C) and reads the keyboard matrix itself; `STARTLV` lies outside the checksum. Online the
  code screen after a level waits a fixed 200 frames, never for a key.
- The 4-player adapter (user port) is only read in local games: online a WiC64 may sit there.
- `python tools/smoketest.py` (every mode in VICE); `python ../../framework/tools/nettest.py . 300
  --players N [--option 1] [--wic64]` (N up to 8; option 0 co-op, 1 battle).

## Open framework work

- Bubble Bobble still uses its own copy of the network code (`games/bubblebobble/src/bbnet.s`). Move it to
  `framework/c64/net/net.s` when there is room: it has only 2 bytes free in its RR-Net build, and `net.s` counts
  frames by the raster instead of the game's IRQ.
- Bubble Bobble's `tools/nettest.py` and `screenshots.py` can move to `framework/tools/nettest.py` (needs a
  "nettest" section in its `game.json`).

## Conventions

- **Python tools** import `c64env` for VICE/cc65. Never hard-code paths to a user's machine.
- **VICE in tests** always runs with `-minimized`. For fast disk access use `+drive8truedrive -virtualdev8`
  through `vicemon.start()`, or `vicemon.virtual_drive_args()`: VICE 3.10 renamed it (`-trapdevice8`).
  Feed keys by writing to `$0277`/`$C6` through the remote monitor, not with `-keybuf`. A game that scans the
  keyboard matrix itself (Mijnmol's level codes): make CIA 1 port B an output through the monitor (`bank cpu`,
  `> dc03 ff`) and write a row low to `$DC01`; every column then reads that row as pressed. Rows 0-4 are also
  joystick 1, which a game may mask. `vicemon.stop_at` leaves the monitor in `bank ram`: I/O needs `bank cpu`.
  A remote monitor command stops that C64 until it answers: in a network test keep them short
  (`vicemon.monitor(..., wait=0.3)`), or every other C64 waits too.
- **VICE's WiC64 loses data a C64 does not read for 30 frames** (VICE 3.10: after a TCP read it keeps
  reading the socket by itself and drops what nobody asked for). An online game must keep ticking (and
  so reading) through its pauses, title cards and scenes; `NET_WIC_POLL_EVERY` in `netgame.inc` adds a
  read every n ticks. Symptom: a session that stalls after a pause, a C64 whose `wic_need` is nonsense.
- **cc65 pitfalls:**
  - `'\r'` is not RETURN; use `CH_ENTER`.
  - `cl65 -t c64` translates character literals to PETSCII. In `.s` files write `$52`, not `'R'`, for ASCII protocol bytes.
  - Keep the sources building with cc65 2.18 too (Homebrew on macOS): it puts the names of every enum, even
    one inside a function, in one scope (so `main.c`'s states and `tables.c`'s `T_...` states differ), and a
    `?:` between a `const char *` and a string literal needs a `(const char *)` cast.
- **Secrets**: never write tokens, passwords or personal IP addresses into the repository. Screenshots of
  the dashboard get their IP addresses masked.
- **Generated files**: `build/`, `server/**/bin|obj|publish`, `server.json`, `server.log` and
  `paths.local.json` are not committed. `RELEASE/` is the exception: it is made by `python build.py release`
  and committed, so players can download everything in one place. Never edit files in `RELEASE/` by hand;
  change `framework/release/` or the games and run the release again.
- **Releases**: run `python build.py release` before pushing a change to a game, the lobby or the server,
  so `RELEASE/` always holds the latest version. It holds the server for win-x64 and linux-arm64
  (about 35 MB each).
- **Commits**: one logical change per commit, with an English message. Mention which games were
  rebuilt and tested.

## Commands

```bash
python build.py                 # server + all games
python build.py test            # server unit tests + all game tests
python build.py server          # server only (build + unit tests)
python build.py list            # games from games/*/game.json
python build.py release         # rebuild everything and refresh RELEASE/
cd server && dotnet run --project src/C64GameServer -c Release      # run the server (dashboard :8080)
cd games/bubblebobble && python tools/nettest.py 120 [--wic64|--bot] # end-to-end with VICE
cd games/wizardofwor && python tools/servertest.py 90 [--bot]        # end-to-end with VICE (WiC64)
```

## Definition of done for a change

- [ ] Builds: `python build.py`
- [ ] Tests: `python build.py test` (or at least `server` plus the touched games' tests)
- [ ] Protocol or lobby changed? End-to-end run (`nettest.py`) for a game that uses it
- [ ] Docs updated: the game's README, `docs/protocol.md`, the root `README.md` (game table, screenshots)
- [ ] `RELEASE/` refreshed: `python build.py release`
