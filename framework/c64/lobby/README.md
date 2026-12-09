# The standard lobby

A small C64 program (C with [cc65](https://cc65.github.io/), drivers in
assembly) that every OME game can use as its front end. It gives each game
the same lobby (see the lobby standard in [AI_AGENT.md](../../../AI_AGENT.md)):

1. It finds the network hardware: **C64 Ultimate** (Command Interface, UDP),
   **WiC64** (TCP) or **RR-Net** (raw Ethernet, VICE).
2. It shows a menu: **L** local game (`LOCAL_GAME_TEXT`; it says "Loading the game..." while it loads), **H** head-to-head (games with `DIRECT_DELAY`),
   **RETURN** online via a game server, **N** change the name, **S** change the server (Ultimate, WiC64).
   Without network hardware a game with **L** skips the menu and loads its local game at once; the screen
   still says *Network: none found* (with the hint for the Ultimate's Command Interface) while it loads.
   The name and the server's IP (any server) are asked when first needed and saved on the disk.
   Once a server is set (RR-Net: once there is a name), later starts connect to the lobby at once.
3. It connects and shows **everyone online for this game**: PERSON or BOT, and FREE, BUSY or PLAYING.
4. The player invites someone (FIRE/RETURN) or accepts an invitation (FIRE/Y; N declines).
   F1 goes back to the menu.
5. When the server starts the session, the lobby writes a **handoff block** and **loads the game file**. The game takes over the network connection.
6. After the game, the game loads the lobby again. The lobby shows how the game ended and reconnects.
7. **Head-to-head** (key **H** in the setup, games with `DIRECT_DELAY`): two C64s on the same LAN
   play without a server. One hosts, the other searches the LAN and joins (see below).

| Start | Lobby | Invited |
|---|---|---|
| ![](../../../games/bubblebobble/docs/images/lobby-menu.png) | ![](../../../games/bubblebobble/docs/images/lobby-players.png) | ![](../../../games/bubblebobble/docs/images/lobby-invited.png) |

## Files

| File | Contents |
|---|---|
| `main.c` | Screens, configuration file, lobby protocol, invitations, start of the game |
| `net.c`, `net.h` | Network layer: picks the driver, frames messages |
| `uci.s` | C64 Ultimate Command Interface (UDP) |
| `wic64.s` | WiC64 firmware 2.x (TCP, `[length][message]`) |
| `rrnet.s` | CS8900a / RR-Net, raw Ethernet frames with EtherType `$88B5` |
| `loader.s` | Loads the game file from a stub at `$033C` and starts it |
| `direct.c` | Head-to-head without the server (included by `main.c` when `game.h` defines `DIRECT_DELAY`) |

## Per game: `game.h`

All game-specific settings come from `games/<game>/lobby/game.h`. The game's
build compiles this folder with `-I games/<game>/lobby`:

```c
#define GAME_ID       3                   /* game id on the server */
#define GAME_VERSION  1
#define GAME_TITLE    "     BUBBLE BOBBLE  *  ONLINE"   /* max. 40 characters */
#define GAME_TAGLINE  "     two C64s, one game, one network"
#define CFG_FILE      "bblan.cfg"         /* settings file on the disk */
#define FILE_UCI      "bbu"               /* game file per network type */
#define FILE_WIC      "bbw"
#define FILE_RR       "bbr"
#define GAME_PAL_ONLY 1                   /* warn on NTSC machines */
#define LOCAL_GAME_TEXT "local game (2 joysticks)"   /* key L; leave undefined if none */
/* #define LOCAL_GAME_FILE "bbl"            optional: key L loads this file (default: the game file) */
#define SLOT0_NAME    "BUB (green)"       /* slot 0 = the inviter */
#define SLOT1_NAME    "BOB (blue)"
#define DIRECT_DELAY  2                   /* optional: head-to-head (key H), the input delay */
```

A game with more than two seats has **tables** instead of invitations (`tables.c`, see
docs/protocol.md): a host opens a table with an option, others sit down, the host starts.

```c
#define GAME_TABLES                       /* tables instead of invitations */
#define TABLE_SEATS       4               /* the server's maxPlayers */
#define TABLE_OPTION_NAME "Level"         /* the option the host chooses */
#define TABLE_OPTIONS     "Beginner", "Standard", "Tournament"
#define SEAT_NAME         "colonist"      /* "You are colonist 2." */
```

Optional: `SEAT_NAMES "Moos", "Mies", ...` (one name per seat, shown instead of
"colonist 2" at the table and in "You are Mies."), and `EMPTY_SEAT_TEXT "-"` for an
empty seat (default "computer": the game plays it).

The option reaches the game as start parameter 3 (handoff byte 11, bits 4-7).

With `#define HANDOFF_NAMES` (tables only) the lobby also gives the game the seats' names, after
the handoff block (see below). Nebula Kart shows them in its HUD.

Build, as in `games/bubblebobble/tools/build.py`:

```bash
cl65 -t c64 -O -I games/<game>/lobby -o lobby.prg framework/c64/lobby/main.c framework/c64/lobby/net.c \
     framework/c64/lobby/rrnet.s framework/c64/lobby/uci.s framework/c64/lobby/wic64.s framework/c64/lobby/loader.s
```

There are three game files, one per network type, so each holds only the driver
it needs. A game with room for all drivers can use the same name for all three.

## The contract between the lobby and the game

### Handoff block at `$03C0` (lobby → game, 24 bytes)

| Offset | Contents |
|---|---|
| 0-1 | `BL`: the block is valid |
| 2 | driver: 0 = none (local game), 1 = Ultimate, 2 = RR-Net, 3 = WiC64 |
| 3 | player slot (0 = the inviter) |
| 4 | session id |
| 5-6 | start parameters 0 and 1 (Bubble Bobble: the seed) |
| 7 | start parameter 2 (Bubble Bobble: the input delay) |
| 8 | UCI socket (Ultimate) |
| 9 | flags: bit 0 = test bot plays instead of the joystick; bits 1-2 = head-to-head: our slot (`net.s` puts it in the INPUT type when a game has more than two seats; with a server they are 0) |
| 10 | drive number (to load the lobby again) |
| 11 | bits 0-3: players in the session (from START; games with more than two seats, `NET_PLAYERS` in `net.s`); bits 4-7: start parameter 3, a table's option (games with tables) |
| 12-17 | RR-Net: the server's MAC (head-to-head for more than two: the broadcast MAC); Ultimate: byte 12 is the socket the game sends on (the same as byte 8, or the broadcast socket) |
| 18-23 | RR-Net: our own MAC |

With `HANDOFF_NAMES` in `game.h`, `$03D8-$03F7` holds the names of the seats 0-3 at the table: 8
characters each, ASCII as the server sends them, padded with 0 (all 0 in a head-to-head session).

`LOAD` does not touch `$03C0-$03FF`. A game packed with
[../packer](../packer) copies the block into the game: give `pack.py` the
address with `hb_addr`. The game must clear the `BL` marker.

The block carries the first three start parameters. A game that needs more
must extend the block **here**, for every game, and update this table.

### Result at `$033C` (game → lobby)

| Offset | Contents |
|---|---|
| 0-1 | `BR`: the game came back |
| 2 | reason (as SESSION_END): 1 game over, 2 desync, 3 timeout, 4 ended by the server, 5 a player quit, 6 the opponent left |
| 3 | UCI socket, so the lobby can close it |

Before it loads the lobby (`LOAD "<lobby>",<drive>` and `JMP $080D`), the game
resets the C64 to KERNAL state: `IOINIT`, `RAMTAS`, `RESTOR`, `CINT`. Keep the
result safe while `RAMTAS` clears the low memory, for example on the stack. See
`bb_end` in `games/bubblebobble/src/bbnet.s`.

### The connection

The lobby answers START with START_ACK (three times) before it loads the game.
The game continues on the connection the lobby opened, and sends no HELLO:

- **Ultimate:** the UDP socket in byte 8;
- **WiC64:** the TCP connection stays open;
- **RR-Net:** the two MAC addresses in the block.

The server's game module must allow a silent period while the game loads.
For Bubble Bobble that is `loadTimeoutSeconds`, through `IGameModule.IdleTimeout`.

## Head-to-head (`direct.c`)

With `DIRECT_DELAY` in `game.h` the menu offers **H: head-to-head** (no server) on a
C64 Ultimate whose firmware has `OPEN_UDP_LOCAL` (`$0A`, GideonZ/1541ultimate#962, pull
request #1016) and on VICE with RR-Net. Its menu:

- **1 host a game:** the C64 announces itself on the LAN and waits.
- **2 join: search the host:** finds a host of the same game on the LAN and joins it.
- **3 join: type the host's IP** (Ultimate): when the two are on different subnets.

The host plays slot 0, the joiner slot 1. In a game with tables (`GAME_TABLES`) the host first
chooses the table's option; the other seats are the game's own (computer players).

A game with more than two seats (`TABLE_SEATS` > 2, M.U.L.E.) gets a **table** instead: the host
opens it (**1**), up to `TABLE_SEATS` - 1 others find it and sit down (**2**), everyone sees the
seats, and the host starts whenever they like; the computer plays the empty seats. Every C64
must hear all others, so in the lobby and in the game they talk by **broadcast**: on an Ultimate
each receives with `$0A` to `0.0.0.0`, remote 6465, local 6464 (handoff byte 8) and sends with
`$0A` from local 6465 to the subnet's broadcast address, port 6464 (handoff byte 12); RR-Net
sends to the broadcast MAC (`net.s` then takes frames from any C64). With two seats it stays
one-to-one as above.
The lobbies agree on a session id, a seed
and the input delay (`DIRECT_DELAY`, as the server's `inputDelay` for that game) and
start the game through the normal handoff block: socket to the other C64 (Ultimate),
or its MAC as the server MAC (RR-Net). The game needs no change. Messages and ports:
[docs/protocol.md](../../../docs/protocol.md#head-to-head-two-c64s-without-the-server).

The configuration file remembers `direct=h` / `direct=j`, so after a head-to-head
game the lobby comes back to the head-to-head menu; left arrow there goes back to
the start menu.

## Configuration file

`CFG_FILE` on the disk, written by the lobby. These lines are for testing:

```
name=ALICE
server=192.168.1.10
mac=021111111101
auto=i       tests: i = invite the first free person, b = invite the first free bot, a = accept
             (games with tables: i opens a table, a sits down); h = host head-to-head, j = join it
direct=h     written by the lobby: the last game was head-to-head (h host, j joiner)
seats=n      tests, games with tables: auto=i starts its table when n players sit there
option=n     tests, games with tables: auto=i opens its table with option n
bot=1        tests: the game's test bot plays instead of the joystick
```

## Changing the lobby

This code is shared by every game that uses it. After a change:

- build and test all of these games: `python build.py`, `python build.py test`;
- run an end-to-end test: `games/bubblebobble/tools/nettest.py 120`, plus `--wic64` and `--bot` when the drivers or the lobby flow changed;
- keep the handoff and result tables above in step with the games.
