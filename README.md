# Commodore 64 Game Server

**Online multiplayer for the Commodore 64.** Two to four players, each on their own C64,
play together over the network: a real C64 with a **C64 Ultimate / Ultimate 64**
or a **WiC64**, or the **VICE** emulator, in any combination. A small server on
the LAN runs the lobby, pairs the players and relays their joystick inputs.

This repository holds the server, a framework for C64 games, and the games
themselves. Every game is **Online Multiplayer Enabled (OME)**: you start it, see
the lobby with everyone who is online, and choose an opponent, either a person or
one of the server's bots. Games for more than two (M.U.L.E.) have tables: open one,
let others sit down, start; the game's own computer players fill the empty seats.

**Head-to-head, without a server:** two C64s on the same network can also play
without the server (key **H** in every game's start menu): one hosts, the other finds it
on the LAN by itself. This works on two **C64 Ultimates** whose firmware has the new
Command Interface command `$0A` ([GideonZ/1541ultimate#962](https://github.com/GideonZ/1541ultimate/issues/962))
and between two VICEs with RR-Net.

<p align="center">
  <img src="games/bubblebobble/docs/images/game-alice-2.png" width="32%" alt="Bubble Bobble OME">
  <img src="games/wizardofwor/docs/images/game_a.png" width="32%" alt="Wizard of Wor OME">
  <img src="games/explodingfist/docs/images/game-bob-2.png" width="32%" alt="The Way of the Exploding Fist OME">
</p>

> **LAN only.** The server has no encryption, accounts or passwords. Never
> forward its ports to the internet.

## Download: the RELEASE folder

Everything to play is in **[RELEASE](RELEASE/README.md)**, ready to run. Download
the repository (*Code → Download ZIP*) and open that folder:

| | |
|---|---|
| `start-server.bat` / `start-server.sh` | The game server for Windows / Linux and a Raspberry Pi (no .NET installation needed) |
| `vice-wic64.bat` | Starts VICE with the WiC64 emulation and the game of your choice: the easiest way to play |
| `vice-rrnet.bat` | Starts VICE with an RR-Net cartridge |
| `games/*.d64` | The games, for VICE, a C64 Ultimate or a real disk drive |
| `tools/linktest.d64` | The C64 Ultimate link test: two Ultimates (or two VICEs) find each other and measure their direct link ([framework/c64/linktest](framework/c64/linktest/README.md)) |
| `Dockerfile`, `docker-compose.yml` | The game server in your own Docker (a PC, a NAS, a Raspberry Pi): `docker compose up -d --build` in this folder, see [docs/docker.md](docs/docker.md) |

## Contents

- [Download: the RELEASE folder](#download-the-release-folder)
- [The games](#the-games)
- [How it works](#how-it-works)
- [What you need](#what-you-need)
- [Quick start](#quick-start)
- [C64 Ultimate: turn on the Command Interface](#c64-ultimate-turn-on-the-command-interface)
- [The lobby (all games)](#the-lobby-all-games)
- [The game server](#the-game-server)
- [Repository layout](#repository-layout)
- [Building and testing](#building-and-testing)
- [Adding a game](#adding-a-game)
- [Documentation](#documentation)
- [Credits and legal](#credits-and-legal)

## The games

| | Game | Id | C64 network | Details |
|---|---|---|---|---|
| ![](games/wizardofwor/docs/images/lobby.png) | **Wizard of Wor OME**<br>Two Worriors in the dungeon, 60 ticks per second. The lobby is part of the game. | 1 | Ultimate, WiC64, VICE (WiC64 or RR-Net) | [games/wizardofwor](games/wizardofwor/README.md) |
| ![](games/bubblebobble/docs/images/lobby-players.png) | **Bubble Bobble OME**<br>Bub on one C64, Bob on the other, 25 ticks per second. Uses the framework's standard lobby. | 3 | Ultimate, WiC64, VICE (WiC64 or RR-Net) | [games/bubblebobble](games/bubblebobble/README.md) |
| ![](games/explodingfist/docs/images/lobby-players.png) | **The Way of the Exploding Fist OME**<br>White against red, four bouts. The standard lobby and the framework's network code. | 4 | Ultimate, WiC64, VICE (WiC64 or RR-Net) | [games/explodingfist](games/explodingfist/README.md) |
| ![](games/pitstop2/docs/images/race-driver1.png) | **Pitstop II OME**<br>Split-screen Formula 1, one driver per C64, three laps. The standard lobby and the framework's network code. | 5 | Ultimate, WiC64, VICE (WiC64 or RR-Net) | [games/pitstop2](games/pitstop2/README.md) |
| ![](games/mule/docs/images/tables.png) | **M.U.L.E. OME**<br>Up to four colonists on planet Irata; the computer plays the empty seats. The lobby has tables. | 6 | Ultimate, WiC64, VICE (WiC64 or RR-Net) | [games/mule](games/mule/README.md) |
| ![](games/archon/docs/images/board.png) | **Archon OME**<br>The light side against the dark side: a chess-like board, every capture a real-time battle. The standard lobby. | 7 | Ultimate, WiC64, VICE (WiC64 or RR-Net) | [games/archon](games/archon/README.md) |
| ![](games/spyvsspy/docs/images/split-screen.png) | **Spy vs Spy OME**<br>White against black in the embassy: traps, fights, the airport. The lobby has tables; alone, you play against the computer's spy. Optional: each C64 shows only its own spy. | 8 | Ultimate, WiC64, VICE (WiC64 or RR-Net) | [games/spyvsspy](games/spyvsspy/README.md) |
| ![](games/nebulakart/docs/images/race.png) | **Nebula Kart OME**<br>A pseudo-3D kart race for up to four C64s, each with its own view; the computer drives the empty karts. The lobby has tables: the cup or one track. A new game, built for lockstep. | 9 | Ultimate, WiC64, VICE (WiC64 or RR-Net) | [games/nebulakart](games/nebulakart/README.md) |
| ![](games/mijnmol/docs/images/battle.png) | **Mijnmol**<br>An original game written for this repository: moles with dynamite in a mine. Solo, co-op for 2-4 moles, or a battle of up to eight C64s at one table. English and Dutch. | 10 | Ultimate, WiC64, VICE (WiC64 or RR-Net) | [games/mijnmol](games/mijnmol/README.md) |

All games run on the same networks. In VICE the WiC64 emulation is the
simplest: `RELEASE/vice-wic64.bat` sets it up.

Game id 2 is the *Relay demo*: a configuration-only example of a game that needs
no server code (see [Adding a game](#adding-a-game)).

### Wizard of Wor OME

<p align="center">
  <img src="games/wizardofwor/docs/images/setup_wic64.png" width="32%" alt="Setup menu with a WiC64">
  <img src="games/wizardofwor/docs/images/lobby_challenge.png" width="32%" alt="A challenge in the lobby">
  <img src="games/wizardofwor/docs/images/game_b.png" width="32%" alt="In the dungeon">
</p>

The original 1983 Commodore game, rebuilt from a commented disassembly. Every change to the
original is a same-size patch. The game was made deterministic and tick based: a PAL
and an NTSC machine produce identical game states. Besides the online play through the server
it can also play **locally** (two joysticks) and **directly** (one machine hosts, a second
machine joins, no server). Two C64 Ultimates with firmware that has the new command `$0A`
play head-to-head this way, and the player finds the host on the LAN by itself. → [Wizard of Wor OME README](games/wizardofwor/README.md)

### Bubble Bobble OME

<p align="center">
  <img src="games/bubblebobble/docs/images/lobby-settings.png" width="32%" alt="First start: name and server">
  <img src="games/bubblebobble/docs/images/lobby-invited.png" width="32%" alt="Invited">
  <img src="games/bubblebobble/docs/images/game-bob-2.png" width="32%" alt="Bob's C64">
</p>

The C64 Bubble Bobble (Firebird, 1987), built from the byte-exact
[rebb64](https://github.com/zaidka/rebb64) reconstruction. Game time became
virtual and every session starts from a freshly loaded game file, so both C64s
compute exactly the same game. No byte of the original moves. PAL only.
→ [Bubble Bobble OME README](games/bubblebobble/README.md) ·
[manual](games/bubblebobble/docs/MANUAL.md) ·
[technical description](games/bubblebobble/docs/TECHNICAL.md)

### The Way of the Exploding Fist OME

<p align="center">
  <img src="games/explodingfist/docs/images/lobby-invited.png" width="32%" alt="Invited">
  <img src="games/explodingfist/docs/images/game-alice-2.png" width="32%" alt="White's C64">
  <img src="games/explodingfist/docs/images/game-bob-2.png" width="32%" alt="Red's C64">
</p>

The karate classic by Beam Software (Melbourne House, 1985): the original
two-player match of four bouts, one fighter per C64. There is no source code
of this game: the base is the RAM image its own loader leaves when the game
starts, and every change is a checked patch to it. The boot picture and the
scream are gone; the standard lobby is in front. It is the first game on the
framework's shared network code ([framework/c64/net](framework/c64/net/net.s)).
Deterministic over a whole match on PAL, NTSC and with network-like delays.
→ [Exploding Fist OME README](games/explodingfist/README.md)

### Pitstop II OME

<p align="center">
  <img src="games/pitstop2/docs/images/race-driver1.png" width="45%" alt="Driver 1's C64">
  <img src="games/pitstop2/docs/images/race-driver2.png" width="45%" alt="Driver 2's C64">
</p>

The racing classic by Epyx (1984): split-screen Formula 1 with pit stops, one driver per C64.
Both C64s show the whole split screen. The session picks the track; three laps. Built like
Exploding Fist, from the RAM image at the game's start plus checked patches (from the tape
version, without the crack's intro, documents and trainer). The race logic ran in the raster
IRQ, interleaved with the drawing by timing; the online version runs it in fixed slots of the
main loop, so it is deterministic on PAL, NTSC and with network delays. Key `L` in the lobby
loads the original game.
→ [Pitstop II OME README](games/pitstop2/README.md)

### M.U.L.E. OME

<p align="center">
  <img src="games/mule/docs/images/tables.png" width="32%" alt="The tables">
  <img src="games/mule/docs/images/table-host.png" width="32%" alt="At a table">
  <img src="games/mule/docs/images/game-4players.png" width="32%" alt="Four C64s in the town">
</p>

The economic strategy classic by Ozark Softscape (Electronic Arts, 1983): up to four
colonists grab land, build M.U.L.E.s and trade on planet Irata. The first game for more
than two: in the lobby a host opens a **table** with the level, up to three others sit
down, and the host starts; M.U.L.E.'s own computer players take the empty seats. The
game's frame logic ran in the raster IRQ; the online version runs it in "virtual frames"
where the main program waits, so it is deterministic on PAL, NTSC and with network
delays. The cracker's texts on the disk are removed; the original game is on its own disk.
→ [M.U.L.E. OME README](games/mule/README.md)

### Archon OME

<p align="center">
  <img src="games/archon/docs/images/board.png" width="32%" alt="The board">
  <img src="games/archon/docs/images/battle.png" width="32%" alt="A battle in the arena">
  <img src="games/archon/docs/images/game-over.png" width="32%" alt="The light side wins">
</p>

The strategy and action classic by Free Fall Associates (Electronic Arts, 1983): the light
side against the dark side on a chess-like board, where every capture is a real-time battle
in the arena. One side per C64. Built like M.U.L.E., from the RAM image at the game's start
plus checked patches: the frame logic of the raster IRQ and the KERNAL's jiffy clock became
virtual, so it is deterministic on PAL, NTSC and with network delays. The cracker's line on
the title is removed; key `L` in the lobby loads the original game.
→ [Archon OME README](games/archon/README.md)

### Spy vs Spy OME

<p align="center">
  <img src="games/spyvsspy/docs/images/lobby-table.png" width="32%" alt="A table in the lobby">
  <img src="games/spyvsspy/docs/images/split-screen.png" width="32%" alt="The split screen">
  <img src="games/spyvsspy/docs/images/same-room.png" width="32%" alt="Both spies in one room">
</p>

The classic by First Star Software (1984), after the MAD Magazine cartoon: two spies search
an embassy for the briefcase and the secrets, set traps for each other and fight when they
meet, on a split screen. In the lobby a host opens a table with the level (1-8) and the
screen: split, or **private**, where each C64 shows only its own spy while the spies are in
different rooms (you no longer see where the other one sets its traps). Alone at the table
the host plays against the computer's spy. The game's main loop moves one spy per
pass and its demo recorder replays games pass by pass, so a pass became the tick; the clocks,
which the raster IRQ counted, now run in ticks. The cracker's line is removed; key `L` in the
lobby loads the original game.
→ [Spy vs Spy OME README](games/spyvsspy/README.md)

### Nebula Kart OME

<p align="center">
  <img src="games/nebulakart/docs/images/game-4players.png" width="96%" alt="Four C64s in one race">
</p>

A new game rather than a port: a pseudo-3D kart racer (Kick Assembler, its own repository
[Nebula-Kart](https://github.com/mfidder2026/Nebula-Kart)) across three alien worlds. Up to four
racers each drive their own kart on their own C64 and see the race from it; the computer drives
the empty karts. In the lobby a host opens a table with the race (the cup of three tracks, or one
track). Built for lockstep from the start: every person's kart runs the full physics in the same
order on every C64, and the display only reads the game state.
→ [Nebula Kart OME README](games/nebulakart/README.md)

### Mijnmol

<p align="center">
  <img src="games/mijnmol/docs/images/title.png" width="32%" alt="The title picture">
  <img src="games/mijnmol/docs/images/lift.png" width="32%" alt="The lift scene">
  <img src="games/mijnmol/docs/images/battle.png" width="32%" alt="Eight moles in a battle">
</p>

The only game here that is not a classic: an original maze game written in Kick Assembler for
this repository. Moos the mole blasts his way through the mine with dynamite, past beetles,
slimers and bats; before every level a lift takes the moles down the shaft. Alone, with up to
four moles together through the mine (joysticks 3 and 4 on a 4-player adapter), or online at
a table: co-op for 2-4 moles, or a battle of up to eight C64s, the last mole standing wins the
round. The mine fills the screen: scores, lives and every mole's dynamite are shown in the
opened border. The framework's `net.s` with eight players; one game file holds all three drivers.
English (`mijnmol.d64`) and Dutch (`mijnmol-nl.d64`).
→ [Mijnmol README](games/mijnmol/README.md)

## How it works

```
  C64 A (Ultimate)          game server (PC / Raspberry Pi)          C64 B (WiC64)
 ┌──────────────┐  UDP     ┌───────────────────────────────┐   TCP   ┌──────────────┐
 │ game          │◀───────▶│ lobby · invitations · sessions │◀──────▶│ game          │
 │  lockstep     │  inputs │ relay · checksum compare · bots│  inputs │  lockstep     │
 └──────────────┘          │ web dashboard (one tab a game) │         └──────────────┘
        VICE (RR-Net) ◀──raw Ethernet──▶ └───────────────────────────────┘
```

- **Lockstep.** Both C64s run the complete game. Over the network go only the
  joystick inputs, plus a checksum of the game state every 64 ticks. A tick runs
  only when the other player's input for that tick has arrived, so both machines
  compute the same game. Every input message repeats the last 8 or 16 inputs, so
  a lost packet costs nothing.
- **The server is not authoritative.** It does not know the game rules. It runs the
  lobby, starts sessions with a shared seed, relays inputs, compares checksums
  (a difference ends the session with *desync*) and handles timeouts.
- **One protocol for every game.** Message types `$00-$7F` (lobby, sessions, ping)
  are the same for all games; `$80-$FF` belong to the game. See
  [docs/protocol.md](docs/protocol.md).
- **Bots.** The server can run bots for every game. A bot sits in the lobby,
  accepts every challenge and plays real lockstep with random joystick moves, so
  a lone player always has an opponent.

More in [docs/architecture.md](docs/architecture.md).

## What you need

| Player's machine | Network | Notes |
|---|---|---|
| C64 **Ultimate / Ultimate 64** | UDP through the Ultimate Command Interface | **The Command Interface must be enabled**, see [below](#c64-ultimate-turn-on-the-command-interface) |
| C64 + **WiC64** (firmware 2.x) | TCP | |
| **VICE** with WiC64 emulation | TCP | The simplest emulator set-up: `RELEASE/vice-wic64.bat` |
| **VICE** with RR-Net | raw Ethernet (Bubble Bobble) or UDP (Wizard of Wor) | Needs [Npcap](https://npcap.com/): `RELEASE/vice-rrnet.bat`. With Wizard of Wor the server must run on another PC |

Plus **one computer on the LAN for the server**: Windows, Linux or a Raspberry
Pi. The release builds need no .NET installation; from source you need the .NET 8 SDK.

## Quick start

1. **Start the server**: `RELEASE/start-server.bat` (Windows) or `RELEASE/start-server.sh`
   (Linux, Raspberry Pi), or in your own Docker: `docker compose up -d --build` in `RELEASE`
   ([docs/docker.md](docs/docker.md)). From source: `cd server` and
   `dotnet run --project src/C64GameServer -c Release`.

   It prints the IP addresses the C64s can use and writes `server.json` with
   the defaults: all games, with bots for each. The dashboard is at
   http://localhost:8080/. You can also skip this step and play on someone else's server.

2. **Start a C64.**
   - **VICE:** double-click `RELEASE/vice-wic64.bat` and choose a game.
   - **Ultimate, WiC64:** put `RELEASE/games/<game>.d64` on the Ultimate, or on the disk drive.
     On the Ultimate, first turn on the **Command Interface** (see the next section).

3. **Enter your name and the server's IP address** the first time. They are saved on the disk.
   - Any server works.
   - In VICE on the server's own PC, use `127.0.0.1`.
   - Wizard of Wor first shows its menu: choose **4 PLAY VIA A GAME SERVER**.

4. **Choose an opponent** in the lobby, a person or a bot, and press FIRE. Play.

5. **F1** in the lobby opens the setup, to change your name or the server.

## C64 Ultimate: turn on the Command Interface

On a **C64 Ultimate** or **Ultimate 64** the games reach the network through
the Ultimate's **Command Interface**. It is **off by default**. Without it a game
finds no network hardware: Wizard of Wor says *NO NETWORK HARDWARE FOUND*,
Bubble Bobble says *Network: none found*.

1. Open the Ultimate menu (**F2**, or the menu button).
2. Go to **C64 and Cartridge Settings** and set **Command Interface** to **Enabled**.
   The exact place can differ a little between firmware versions.
3. Save the settings, so they are kept after a restart.
4. Connect the Ultimate to your network (LAN, or Wi-Fi on the C64 Ultimate) and
   check in its network settings that it has an IP address.

When it works, the game shows `NETWORK: C64 ULTIMATE` (Wizard of Wor) or
`Network: Ultimate, IP ...` (Bubble Bobble).

## The lobby (all games)

Every OME game has the same kind of lobby. This is a rule of the framework (see
[AI_AGENT.md](AI_AGENT.md)):

| Step | What the player sees |
|---|---|
| Start | The first time it asks for the name and the server's IP address (any server, also someone else's). After that it goes to the lobby by itself. |
| Lobby | **Everyone online for this game**: name, **PERSON** or **BOT**, and **FREE**, **BUSY** or **PLAYING**. |
| Choose | Joystick up/down (or keys) selects, **FIRE** invites. A bot accepts at once. |
| Invited | The bottom line shows who invites you: **FIRE** plays, **N** declines. |
| After the game | Back in the lobby, ready for the next game. |
| Setup | **F1** in the lobby: name and server, or (Wizard of Wor, Bubble Bobble) a local game. |
| Tables (M.U.L.E.) | Games for more than two show **tables** instead of players: **N** opens one (choose the level), **FIRE** sits down at one; the host starts with **FIRE**, the computer plays the empty seats. |

| Wizard of Wor OME | Bubble Bobble OME |
|---|---|
| ![](games/wizardofwor/docs/images/setup_menu.png) | ![](games/bubblebobble/docs/images/lobby-settings.png) |
| ![](games/wizardofwor/docs/images/lobby.png) | ![](games/bubblebobble/docs/images/lobby-players.png) |
| ![](games/wizardofwor/docs/images/lobby_challenge.png) | ![](games/bubblebobble/docs/images/lobby-invited.png) |
| ![](games/wizardofwor/docs/images/setup_wic64.png) | ![](games/bubblebobble/docs/images/lobby-menu.png) |

Wizard of Wor has its lobby inside the game. New games use the framework's
**standard lobby** ([framework/c64/lobby](framework/c64/lobby/README.md)), a
small C program with drivers for the Ultimate, the WiC64 and RR-Net that
loads the game once a session starts. Bubble Bobble uses it.

## The game server

The server (C#, .NET 8) runs on Windows, Linux and a Raspberry Pi, and as a Docker
container ([docs/docker.md](docs/docker.md)). One server hosts all games at the same time;
every player is in the lobby of their own game.

| C64 | Transport | Port |
|---|---|---|
| C64 Ultimate; VICE RR-Net (Wizard of Wor) | UDP | `gamePort` 6465 |
| WiC64 | TCP, `[length][message]` | `tcpPort` 6466 |
| VICE RR-Net (Bubble Bobble) | raw Ethernet, EtherType `0x88B5`, via pcap | `pcapInterface` |

### The dashboard

A live web page on port 8080. Each game has **its own tab** with its players, sessions,
challenges and events. A new game in `server.json` gets a new tab by itself.
The **All games** tab shows everything. You can kick players and end sessions.

![Dashboard, all games](docs/images/dashboard-all.png)

| Spy vs Spy tab (a table, private) | Bubble Bobble tab |
|---|---|
| ![](docs/images/dashboard-spyvsspy.png) | ![](docs/images/dashboard-bb.png) |

### server.json

Written with the defaults at the first start. The main parts:

```json
{
  "gamePort": 6465,
  "tcpPort": 6466,
  "dashboardPort": 8080,
  "pcapInterface": "",
  "games": [
    { "id": 1, "name": "Wizard of Wor", "module": "wizardofwor", "version": 1,
      "bots": ["WORLUK", "GARWOR", "THORWOR"] },
    { "id": 3, "name": "Bubble Bobble", "module": "bubblebobble", "version": 1,
      "bots": ["BUBBLUN", "BOBBLUN"],
      "settings": { "inputDelay": 2, "inputDelayWiC64": 4,
                    "inputTimeoutSeconds": 10, "loadTimeoutSeconds": 1800 } },
    { "id": 2, "name": "Relay demo", "module": "relay", "version": 1 }
  ]
}
```

| Setting | Meaning |
|---|---|
| `gamePort` / `tcpPort` | UDP port (Ultimate) / TCP port (WiC64; `0` = off) |
| `dashboardPort` | The web dashboard |
| `pcapInterface` | Network adapter for raw Ethernet (VICE RR-Net); empty = off. `--list-interfaces` lists them |
| `games[].bots` | Built-in bots of this game: they show up in its lobby and accept every challenge |
| `games[].settings` | Settings of the game's server module (see the game's README) |

Details, the firewall and raw Ethernet: [server/README.md](server/README.md).

### Firewall (Windows)

```bash
netsh advfirewall firewall add rule name="C64 Game Server (UDP)" dir=in action=allow protocol=UDP localport=6465
```

```bash
netsh advfirewall firewall add rule name="C64 Game Server (TCP)" dir=in action=allow protocol=TCP localport=6466,8080
```

## Repository layout

```
AI_AGENT.md               rules for AI agents working on this repository (read first)
build.py                  builds and tests everything: server + all games; "release" fills RELEASE/
RELEASE/                  ready to play: server builds, disk images, start scripts (generated, committed)
docs/                     architecture, protocol, adding a game, images
server/                   the game server (C#/.NET 8) and its tests
  src/C64GameServer.Core    core: lobby, sessions, transports, game modules, bots
  src/C64GameServer         the program: config, dashboard, transports
  src/C64Bot                a stand-alone bot that plays like a C64 (testing)
  tests/                    unit tests (fake clock, fake network)
framework/                shared by all games
  c64/lobby/                the standard lobby (cc65): Ultimate, WiC64, RR-Net drivers
  c64/net/                  in-game network code for lockstep games (Ultimate, WiC64, RR-Net)
  c64/packer/               LZ packer with a self-extracting loader
  c64/linktest/             the C64 Ultimate link test: two C64s directly (RELEASE/tools/linktest.d64)
  tools/c64env.py           finds VICE and cc65 for every build and test script
  release/                  start scripts and README for RELEASE/
games/
  wizardofwor/              Wizard of Wor OME   (game.json, README.md, src, tools, docs)
  bubblebobble/             Bubble Bobble OME   (game.json, README.md, src, lobby/game.h, tools, docs)
  explodingfist/            Exploding Fist OME  (game.json, README.md, orig, src, lobby/game.h, tools, docs)
  pitstop2/                 Pitstop II OME      (game.json, README.md, orig, src, lobby/game.h, tools, docs)
  mule/                     M.U.L.E. OME        (game.json, README.md, orig, src, lobby/game.h, tools, docs)
  archon/                   Archon OME          (game.json, README.md, orig, src, lobby/game.h, tools, docs)
  spyvsspy/                 Spy vs Spy OME      (game.json, README.md, orig, src, lobby/game.h, tools, docs)
  nebulakart/               Nebula Kart OME     (game.json, README.md, nebula-kart (submodule), lobby/game.h, tools, docs)
  mijnmol/                  Mijnmol             (game.json, README.md, src, levels, lobby/game.h, tools, docs)
```

Each game folder is self-contained and has a `game.json` (id, module, build
command, disk image, tests) that the root `build.py` reads.

## Building and testing

You need Python 3 and Pillow, the .NET 8 SDK,
[cc65](https://cc65.github.io/) and [VICE](https://vice-emu.sourceforge.io/).
Wizard of Wor also needs 64tass: a native one (`TASS_DIR`, `paths.local.json` or `c64/64tass`), or WSL with Ubuntu, where the build fetches it.

The tools are found through
[framework/tools/c64env.py](framework/tools/c64env.py), which tries these in order:

1. the environment variables `VICE_DIR` and `CC65_BIN`;
2. a `paths.local.json` in the repository root, for example `{"VICE_DIR": "C:\\vice\\bin", "CC65_BIN": "C:\\cc65\\bin"}`;
3. a `c64/vice/bin` or `c64/cc65/bin` folder next to the repository;
4. the PATH.

```bash
python build.py               # server + every game
```

```bash
python build.py list          # the games and their ids
```

```bash
python build.py bubblebobble  # one game
```

```bash
python build.py test          # server unit tests + every game's tests (start VICE, minimized)
```

```bash
python build.py release       # rebuild everything and refresh RELEASE/
```

End-to-end tests with real emulated C64s:

```bash
cd games/bubblebobble
python tools/nettest.py 120           # server + two VICEs over RR-Net
python tools/nettest.py 120 --wic64   # the same over VICE's WiC64 emulation
python tools/nettest.py 120 --bot     # one VICE against the built-in bot
cd ../wizardofwor
python tools/servertest.py 90         # server + two VICEs with the WiC64 emulation
python tools/servertest.py 90 --bot   # one VICE against a bot
```

## Adding a game

Read [docs/adding-a-game.md](docs/adding-a-game.md). In short:

1. Make the game deterministic and tick based, with inputs as the only thing that crosses the network.
2. Create `games/<name>/` with a `game.json`, a `README.md` and the source.
3. Use the standard lobby (`games/<name>/lobby/game.h`) and the network code in `framework/c64/net` (`netgame.inc`).
4. On the server, use the `relay` module, or write a module in
   `server/src/C64GameServer.Core/Games/`. Add a bot profile and the game to
   the default `server.json`. The dashboard tab appears by itself.
5. Add the game to the table in this README.

## Documentation

| Document | Contents |
|---|---|
| [RELEASE/README.md](RELEASE/README.md) | Playing: server, VICE, Ultimate, WiC64 |
| [AI_AGENT.md](AI_AGENT.md) | Rules for AI agents (and humans): where things live and what applies to all games |
| [docs/architecture.md](docs/architecture.md) | Server, framework and games: how they fit together |
| [docs/protocol.md](docs/protocol.md) | The network protocol, platform messages and each game's messages |
| [docs/docker.md](docs/docker.md) | The game server in your own Docker: start, settings, update |
| [docs/adding-a-game.md](docs/adding-a-game.md) | Step by step: a new OME game |
| [server/README.md](server/README.md) | Running and configuring the server |
| [framework/c64/lobby/README.md](framework/c64/lobby/README.md) | The standard lobby |
| [games/wizardofwor/README.md](games/wizardofwor/README.md) | Wizard of Wor OME |
| [games/bubblebobble/README.md](games/bubblebobble/README.md) | Bubble Bobble OME, with [manual](games/bubblebobble/docs/MANUAL.md) and [technical description](games/bubblebobble/docs/TECHNICAL.md) |

Some older design notes inside the game folders are in Dutch.

## Status

| Part | State |
|---|---|
| Server, lobby, sessions, bots, dashboard | 50 unit tests; bot ↔ bot and C64 ↔ bot sessions run without errors |
| Wizard of Wor OME | VICE ↔ VICE verified (direct over RR-Net, and via the server with the WiC64 emulation, matching checksums); PAL ↔ NTSC deterministic. With the WiC64 in VICE the game runs at about 35 instead of 60 ticks per second |
| Bubble Bobble OME | VICE ↔ VICE over RR-Net and WiC64 verified, with matching checksums; C64 ↔ bot |
| The Way of the Exploding Fist OME | VICE ↔ VICE over RR-Net and WiC64 and C64 ↔ bot verified, matching checksums, back to the lobby after the match; deterministic over a whole match (PAL, NTSC, delays). In VICE about 32 (RR-Net) / 18 (WiC64) instead of 46 ticks per second |
| Pitstop II OME | VICE ↔ VICE over RR-Net and WiC64 and C64 ↔ bot verified, matching checksums over whole races, back to the lobby after the finish; deterministic over 6000 ticks (PAL, NTSC, delays). In VICE about 38 (RR-Net) / 23 (WiC64) ticks per second |
| M.U.L.E. OME | 2, 3 and 4 VICEs over RR-Net and WiC64 at a table, matching checksums (four players: 660 compared in 4 minutes); deterministic with 0-4 human players (PAL, NTSC, delays), up to 50,000 ticks. In VICE about 37 ticks per second (50 on a real C64) |
| Archon OME | VICE ↔ VICE over RR-Net (10 minutes, 334 checksums compared) and WiC64 and C64 ↔ bot verified, back to the lobby after the game; deterministic over a whole game with 0-2 human players (PAL, NTSC, delays). In VICE about 36 (RR-Net) / 33 (WiC64) ticks per second |
| Spy vs Spy OME | VICE ↔ VICE at a table over RR-Net and WiC64 (matching checksums), alone against the computer, back to the lobby after the game; the private screen; deterministic with a bot against the computer and with two bots, levels 1-8 (PAL, NTSC, delays). In VICE about 25 passes per second online (34 locally) |
| Nebula Kart OME | 2 and 4 VICEs at a table over WiC64 (four players: 204 matching checksums in 2 minutes), the names from the lobby in the HUD, back to the lobby after the race; deterministic with four bots over 9000 ticks (PAL, NTSC, delays). In VICE about 26 (two players) / 17 (four) ticks per second over WiC64; RR-Net not yet tested |
| Mijnmol | VICE at tables over WiC64: co-op with 2 and 4 C64s, battles with 3 (English and Dutch together), 4 and 8, whole games with matching checksums; every mode starts and plays in VICE (`tools/smoketest.py`). In VICE about 15 ticks per second with eight C64s (25 on a real C64). Over RR-Net (VICE with Npcap on Windows): co-op with 4 C64s at a table, and head-to-head without a server with 2 and 4 C64s |
| Real C64 Ultimate / WiC64 hardware | built, **not yet tested on real hardware** |

## Credits and legal

- **Wizard of Wor** © 1980 Midway Mfg. Co. and © 1983 Commodore. It is based on the commented
  disassembly by [dabadab](https://github.com/dabadab/wizardofwor).
- **Bubble Bobble** © 1986 Taito Corporation; the C64 version is by Software Creations and was
  published by Firebird. It is based on [rebb64](https://github.com/zaidka/rebb64) by zaidka.
- **The Way of the Exploding Fist** © 1985 Beam Software / Melbourne House. The analysis by
  [Games Explained](https://github.com/gamesexplained/gamesexplained) helped to find the way around.
- **Pitstop II** © 1984 Epyx, by Stephen H. Landrum with Dennis Caswell.
- **M.U.L.E.** © 1983 Ozark Softscape (Dan Bunten, Bill Bunten, Jim Rushing, Alan Watson; music by
  Roy Glover), published by Electronic Arts.
- **Archon** © 1983 Free Fall Associates (Anne Westfall, Jon Freeman, Paul Reiche III), published by
  Electronic Arts.
- **Spy vs Spy** © 1984 First Star Software, designed by Michael Riedel, after the cartoon by Antonio
  Prohías (MAD Magazine).
- [ip65](https://github.com/cc65/ip65) is used under the Mozilla Public License 1.1.
- The WiC64 protocol follows the [wic64-library](https://github.com/WiC64-Team/wic64-library).
- The Ultimate Command Interface follows [Gideon Zweijtzer's firmware](https://github.com/GideonZ/1541ultimate)
  and [ultimate-uci-sdk](https://github.com/barryw/ultimate-uci-sdk).

These are non-commercial fan projects; all rights to the games stay with their
owners. The disk images in `RELEASE/` contain the games. If you are a rights holder and object, please open an issue. The
server, the framework, the network code and the tools are original work of
this project.
