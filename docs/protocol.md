# C64 Game Server protocol (version 1)

This is the contract between the server and the C64s, for every game. The
platform part (`$00-$7F`) is the same for all games. Each game adds its own
messages (`$80-$FF`), described at the end of this document.

## Transport

| C64 | Transport | Framing |
|---|---|---|
| C64 Ultimate (Command Interface) | UDP to port `gamePort` (6465) | one datagram = one message |
| WiC64 | TCP to port `tcpPort` (6466), NoDelay | `[length][message]` in the stream |
| VICE RR-Net (raw Ethernet) | Ethernet frames, EtherType `$88B5`, via pcap | destination MAC, source MAC, `$88B5`, `[length][message]` |
| VICE RR-Net with ip65 (Wizard of Wor) | UDP, like the Ultimate | one datagram = one message |

- A message is `[type][payload]`, at most **255 bytes**.
- 16-bit values are little-endian.
- **UDP:** the server answers to the sender's IP address and **source port**. The C64 Ultimate sends from a random port, which is fine.
- **Raw Ethernet:** the C64 broadcasts its first HELLO. The server answers from its own MAC (`pcapMac`), and from then on the C64 talks only to that MAC. The C64 accepts only frames sent from the server's MAC to its own MAC. Frames can carry padding, so a message's length comes from its length byte, not from the frame size.
- Packets can get lost (about 1% measured on UDP). **Whoever waits for an answer repeats its message until the answer comes.** Every message may arrive twice.
- No encryption, no accounts. LAN only.

Internally the server identifies a client by an `IPEndPoint`:

- UDP: the IPv4 address and port;
- TCP: the IPv4-mapped IPv6 address;
- raw Ethernet: an IPv6 link-local address (`fe80::`) made from the client's MAC (EUI-64).

## Message types

| Type | Name | Direction |
|---|---|---|
| `$01` | HELLO | C64 → server |
| `$02` | WELCOME | server → C64 |
| `$03` | REJECT | server → C64 |
| `$04` | LOBBY | server → C64 |
| `$05` | CHALLENGE | server → C64 |
| `$06` | ACCEPT | C64 → server |
| `$07` | DECLINE | C64 → server |
| `$08` | START | server → C64 |
| `$09` | START_ACK | C64 → server |
| `$0A` | OPPONENT_LEFT | server → C64 |
| `$0B` | SESSION_END | both |
| `$0C` | PING | both |
| `$0D` | PONG | both |
| `$0E` | BYE | C64 → server |
| `$0F` | CHALLENGE_CANCELLED | server → C64 |
| `$10` | PLAYERS | server → C64 |
| `$11` | INVITE | C64 → server |
| `$12` | TABLE_OPEN | C64 → server |
| `$13` | TABLE_JOIN | C64 → server |
| `$14` | TABLE_LEAVE | C64 → server |
| `$15` | TABLE_START | C64 → server |
| `$16` | TABLES | server → C64 |
| `$17` | TABLE | server → C64 |
| `$80-$FF` | game specific | both, only within a session |

Types `$00-$7F` belong to the platform and are the same for every game. The
server hands types `$80-$FF` to the game module of the sender's session.

**Rule for game messages:** byte 1 is always the **session id** from START.
The server drops a game message whose session id does not match the sender's
session. This way old packets never end up in a new session.

## Platform messages

### `$01` HELLO (C64 → server)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$01` |
| 1 | 1 | protocol version (`$01`) |
| 2 | 1 | game id (Wizard of Wor `$01`, Bubble Bobble `$03`) |
| 3 | 1 | game version (`$01`) |
| 4 | 1 | nickname length (1-8) |
| 5 | n | nickname, ASCII `A-Z` and `0-9` (the C64 converts from PETSCII) |
| 5+n | 1 | optional: client kind, 0 = a person at a C64 (default), 1 = bot |

The kind shows in the player lists (PLAYERS) and on the dashboard. A C64 leaves the byte out.

Repeat it, for example every 0.5 s, until a WELCOME or REJECT comes.

Example, nickname `ERIK`, Wizard of Wor: `01 01 01 01 04 45 52 49 4B`

### `$02` WELCOME (server → C64)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$02` |
| 1 | 1 | protocol version |
| 2 | 1 | client id (1-255) |

The player is now in the lobby of their game.

### `$03` REJECT (server → C64)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$03` |
| 1 | 1 | reason: 1 = name in use, 2 = version mismatch, 3 = unknown game, 4 = server full, 5 = invalid name |

### `$04` LOBBY (server → C64)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$04` |
| 1 | 1 | number of waiting players for this game, yourself included |

The server sends this to everyone in the lobby every 2 s, so the C64 knows the connection is alive.

### `$10` PLAYERS (server → C64)

The lobby list: all **other** players of the same game. The people come first, then the bots, each in order of arrival. At most 16.

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$10` |
| 1 | 1 | total number of players in the list |
| 2 | 1 | index of the first player in this message |
| 3 | 1 | number of players in this message (at most 6) |
| 4 | … | per player: client id (1), flags (1), nickname length (1), nickname (n) |

Flags:

- bit 0 = bot;
- bits 1-2 = status: `0` free, `2` busy (answering or waiting for a challenge), `4` playing.

A long list comes in pages of 6, because the C64 reads at most 128 bytes per packet.

The server sends the list to everyone who is not playing: shortly after each change (at most every 200 ms), and otherwise every second. Bots get no lists.

Example, 1 of 3 players, the bot `GARWOR`, playing: `10 03 00 01 04 05 06 47 41 52 57 4F 52`

### `$11` INVITE (C64 → server)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$11` |
| 1 | 1 | client id of the chosen opponent (from PLAYERS) |
| 2 | 1 | sequence number: each new invitation gets a higher number |

- If the opponent is free, the server creates a challenge. The inviter has accepted it by inviting; only the opponent gets a CHALLENGE. The inviter gets player slot 0.
- If the opponent is not free (or unknown), the server answers with CHALLENGE_CANCELLED, challenge id 0, reason 4.
- Repeat INVITE, for example every 0.5 s, until START or CHALLENGE_CANCELLED comes. The server ignores repeats with the same sequence number.
- **Withdraw:** DECLINE with challenge id 0.

A bot accepts every challenge.

### `$05` CHALLENGE (server → C64)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$05` |
| 1 | 1 | challenge id |
| 2 | 1 | length of the opponent's nickname |
| 3 | n | opponent's nickname (ASCII) |

- The server repeats this every 0.5 s until the C64 answers (ACCEPT or DECLINE), for at most 30 s.
- A repeated CHALLENGE with the same id: send your answer again.
- A challenge comes from another player's INVITE. With `autoPair` on, it can also come from the server itself, which then pairs waiting players.

### `$06` ACCEPT / `$07` DECLINE (C64 → server)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$06` or `$07` |
| 1 | 1 | challenge id |

- The session starts only when **all** players have accepted.
- After a decline or a timeout, `autoPair` does not pair the same players again for 60 s. Inviting again works at once.
- DECLINE with challenge id 0 withdraws your own invitation.

### `$0F` CHALLENGE_CANCELLED (server → C64)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$0F` |
| 1 | 1 | challenge id |
| 2 | 1 | reason: 1 = declined (or withdrawn), 2 = no answer within 30 s, 3 = a player left, 4 = not free (answer to INVITE, challenge id 0) |

The player is back in the lobby.

## Tables (games with more than two seats)

A game configured with `"tables": true` (M.U.L.E.) has tables instead of invitations. A host
opens a table with an option (M.U.L.E.: the level), others sit down until it is full
(`maxPlayers`), and the host starts the session whenever he likes, also alone: the game plays
the empty seats. The players get the slots of their seats (the host 0). Auto pairing never
pairs players of such a game.

The C64 repeats each request (about every 0.5 s) until its answer comes: TABLE for
OPEN, JOIN and LEAVE, START for TABLE_START. The server handles repeats without side effects.

### `$12` TABLE_OPEN (C64 → server)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$12` |
| 1 | 1 | the table's option (0-15; M.U.L.E.: 0 beginner, 1 standard, 2 tournament) |

### `$13` TABLE_JOIN (C64 → server)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$13` |
| 1 | 1 | table id (from TABLES) |

A full or closed table: the answer is TABLE with seat `$FF`.

### `$14` TABLE_LEAVE / `$15` TABLE_START (C64 → server)

One byte each. The host leaving closes the table (everyone at it gets TABLE with seat `$FF`).
Only the host can start: the session's START parameters are the game's own, followed by the
table's option.

### `$16` TABLES (server → C64)

The open tables of the game, oldest first, at most 8. Sent with PLAYERS (after each change and
every second) to everyone who is not playing.

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$16` |
| 1 | 1 | number of tables |
| 2 | … | per table: table id (1), option (1), seats taken (1), length of the host's nickname (1), nickname (n) |

### `$17` TABLE (server → C64)

Your own table: after each change, with PLAYERS, and as the answer to a request.

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$17` |
| 1 | 1 | table id |
| 2 | 1 | option |
| 3 | 1 | your seat (0 = host), `$FF` = you are at no table (left, closed, full) |
| 4 | 1 | number of seats taken |
| 5 | … | per seat: nickname length (1), nickname (n) |

### `$08` START (server → C64)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$08` |
| 1 | 1 | session id |
| 2 | 1 | your player slot (0, 1, …) |
| 3 | 1 | number of players |
| 4 | 1 | length of the start parameters (n) |
| 5 | n | the game's start parameters (see the game sections) |

The server repeats START every 0.25 s for at most 10 s. It stops when the C64 sends a START_ACK or its first game message.

### `$09` START_ACK (C64 → server)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$09` |
| 1 | 1 | session id |

Send it for every START you receive, repeats included.

### `$0A` OPPONENT_LEFT (server → C64)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$0A` |
| 1 | 1 | session id |

An opponent is gone: nothing was heard for 10 s, or the opponent sent BYE. The session is over and you are back in the lobby.

### `$0B` SESSION_END (both directions)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$0B` |
| 1 | 1 | session id |
| 2 | 1 | reason: 1 = game over, 2 = desync, 3 = timeout, 4 = ended by the administrator, 5 = player quits |

- C64 → server: the game is over (reason 1), or the player quits (reason 5).
- Server → C64: the session is over. Reason 2 (desync) means the two games ran apart.

Afterwards all players are back in the lobby.

### `$0C` PING / `$0D` PONG (both directions)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$0C` or `$0D` |
| 1 | 2 | token (returned unchanged) |

- Answer every PING with a PONG that has the same token.
- The server pings every 2 s and shows the round-trip time on the dashboard.
- A C64 with nothing to send (in the lobby) sends a PING every 2 s itself, as a keepalive.
- **Timeout:** a client the server has not heard from for 10 s is gone. A game module can allow longer, for example while a C64 loads the game.

### `$0E` BYE (C64 → server)

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$0E` |

The player leaves the server.

## Flow

```
C64 A                      server                      C64 B
HELLO  ------------------>
       <------------------ WELCOME
       <------------------ PLAYERS (empty)     <-------- HELLO
                           WELCOME --------------------->
       <------------------ PLAYERS (B)     PLAYERS (A) ---->
INVITE (B) -------------->
                           CHALLENGE (A) --------------->
                                           <------------ ACCEPT
       <------------------ START slot 0    START slot 1 --->
START_ACK --------------->                 <------------ START_ACK
INPUT  ------------------> INPUT ----------------------->
       <------------------ INPUT <---------------------- INPUT
...
SESSION_END (1) --------->                 <------------ SESSION_END (1)
       <------------------ LOBBY           LOBBY -------->
```

## Head-to-head: two C64s without the server

The standard lobby can also start a session between two C64s on the same LAN
without a server (key **H** in its setup, for games whose `game.h` defines
`DIRECT_DELAY`; see [framework/c64/lobby](../framework/c64/lobby/README.md)). The two
lobbies agree on the session themselves and hand it to the game exactly as a
server's START would. The game then sends its INPUTs straight to the other C64;
with two players the server relays them unchanged anyway, so the game does not
know the difference. There is no checksum compare in a head-to-head game.

| Network | How the two C64s talk |
|---|---|
| C64 Ultimate | UDP 6464 ↔ 6464 with `OPEN_UDP_LOCAL` (`$0A`, firmware with [GideonZ/1541ultimate#962](https://github.com/GideonZ/1541ultimate/issues/962), pull request #1016). Older firmware: no head-to-head |
| VICE RR-Net | raw Ethernet: HERE to the broadcast MAC, everything else to the other C64's MAC |
| WiC64 | not possible (TCP to a server only) |

| Type | Name | Contents | Direction |
|---|---|---|---|
| `$18` | HERE | `$18`, proto, game id, game version, IP (4), name length, name | host → broadcast, every 0.5 s |
| `$01` | HELLO | as the server's HELLO, followed by the joiner's IP (4) | joiner → host, every 0.5 s |
| `$08` | START | session id (random), slot 1, 2 players, n, seed (2), `DIRECT_DELAY`, [the table's option: n = 4] | host → joiner, every 0.25 s |
| `$09` | START_ACK | session id | joiner → host, three times |

- **C64 Ultimate host:** `$0A` from local port 6465 to the subnet's broadcast address
  (IP | ~netmask), port 6464, for HERE; and `$0A` to `0.0.0.0`, remote 6464, local
  6464, which hears every sender (lwIP matches a connected socket with an "any"
  remote against all of them). A READ does not tell the sender, so HELLO carries
  the joiner's IP; the host then opens `$0A` to the joiner, 6464 ↔ 6464.
- **C64 Ultimate joiner:** `$0A` to `0.0.0.0`, remote 6465, local 6464 hears HERE;
  then `$0A` to the host, 6464 ↔ 6464. The host's IP can also be typed in.
- On START_ACK the host starts its game as slot 0, the joiner on START as slot 1.
- Games with more than two seats (M.U.L.E.): the server's relay puts the sender's slot in the
  INPUT type (`$80 + slot`); head-to-head the game does it itself (handoff flags bits 1-2).
  A server still receives `$80` only.

**A table for more than two (M.U.L.E.).** Up to four C64s; every one must hear all others,
so all messages, in the lobby and in the game, go by **broadcast**: an Ultimate receives with
`$0A` to `0.0.0.0`, remote 6465, local 6464, and sends with `$0A` from local 6465 to the
subnet's broadcast address, port 6464; RR-Net sends to the broadcast MAC. A joiner has a
random id (`jid`, 16 bit).

| Type | Name | Contents | Direction |
|---|---|---|---|
| `$18` | HERE | as above, then session id, option, seats n, n × (jid (2), name length, name) | host, every 0.5 s |
| `$01` | HELLO | as above, then jid (2) | joiner, every 0.5 s |
| `$0E` | BYE | jid (2) | joiner leaves the table |
| `$08` | START | session id, slot `$FF`, players, 4, seed (2), `DIRECT_DELAY`, option, n, n × jid (2) | host, every 0.25 s |
| `$09` | START_ACK | session id, jid (2) | joiner, three times |

A joiner's slot is its place in START's list + 1 (the host is slot 0); the host starts its game
when every joiner has answered. The host drops a seat that is silent for 5 s.
  The handoff block carries the socket to the other C64 (Ultimate) or its MAC
  as the "server" MAC (RR-Net).
- A joiner that hears nothing for 4 s after a HERE searches again (an old HERE);
  a host whose START is not answered for 5 s waits again.

## The lockstep pattern (both games)

Both games use the same scheme. A new lockstep game should copy it, so the
server's checksum compare and the bots work without new code.

- At tick `t` a C64 reads its joystick and stores it as its input for tick
  `t + delay`. Then it sends an INPUT with its newest inputs.
- A tick runs only when the opponent's input for that tick is there. While
  waiting, the C64 repeats its last INPUT.
- Every INPUT repeats the last *window* inputs, so a lost packet is covered by
  the next one.
- A receiver takes an input only for the tick right after the newest one it
  has, never across a gap: after lost packets it would otherwise run a tick
  with an input it never got (a desync). While waiting, every other repeat
  carries the window that ends *window*/2 ticks earlier, so a C64 that fell
  behind after lost packets still gets the tick it needs (`net.s`:
  `resend_input`).
- Every 64 ticks the C64 puts a checksum of the game state at the start of
  that tick into its INPUT messages. The server compares the checksums of the
  two players for the same tick. If they differ, it sends SESSION_END with
  reason 2 (desync) to both.

```
INPUT: $80, session, newest tick (16), checksum tick (16, $FFFF = none), checksum (16), <window> inputs
```

## Game: Wizard of Wor (id `$01`, version `$01`, module `wizardofwor`)

### Start parameters (in START, 4 bytes)

| Offset | Contents |
|---|---|
| 0 | seed for `random_number` |
| 1 | seed for the LFSR `rnd_state` (never 0) |
| 2 | input delay in ticks: `inputDelay` (4), or `inputDelayWiC64` (8) when a WiC64 takes part |
| 3 | tick rate (60) |

Slot 0 controls player 1 (yellow, actor 1), slot 1 controls player 2 (blue, actor 0).

### `$80` INPUT, 24 bytes

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$80` |
| 1 | 1 | session id |
| 2 | 2 | newest tick in this packet |
| 4 | 2 | tick of the last checksum (`$FFFF` = none yet) |
| 6 | 2 | checksum |
| 8 | 16 | inputs of ticks newest−15 … newest (joystick format, active low) |

Waiting C64s repeat their last INPUT about every 20 ms. A WiC64 sends INPUT only every 4th tick
(each packet still carries 16 ticks) and repeats it about every 64 ms. Details:
[games/wizardofwor/docs/netcode.md](../games/wizardofwor/docs/netcode.md) (in Dutch).

## Game: Bubble Bobble (id `$03`, version `$01`, module `lockstep`, also called `bubblebobble`)

After START the C64 **loads the game file from disk** (or tape): a real 1541 needs
about a minute, an emulated 1541 or a tape much longer. Until a player's first INPUT
the server waits up to `loadTimeoutSeconds` (1800, 30 minutes) before it drops them
and sends OPPONENT_LEFT to the others; the waiting games have no limit of their own
before the other's first INPUT. A game message from a C64 whose session is gone (it
finished loading after the other gave up) gets OPPONENT_LEFT, so its game goes back to the lobby.

### Start parameters (in START, 3 bytes)

| Offset | Contents |
|---|---|
| 0-1 | seed (16 bit, never 0) |
| 2 | input delay in ticks: `inputDelay` (2), or `inputDelayWiC64` (4) when a WiC64 takes part |

Slot 0 (the inviter) plays Bub (green), slot 1 plays Bob (blue). A tick is one
game pass: 25 ticks per second on PAL.

### `$80` INPUT, 16 bytes

| Offset | Size | Contents |
|---|---|---|
| 0 | 1 | `$80` |
| 1 | 1 | session id |
| 2 | 2 | newest tick in this packet |
| 4 | 2 | tick of the last checksum (`$FFFF` = none yet) |
| 6 | 2 | Fletcher-16 checksum |
| 8 | 8 | inputs of ticks newest−7 … newest |

Input byte:

- bits 0-4: joystick (active low, as `$DC00`);
- bit 5: `C=` (pause on both machines);
- bit 6: `Q` (quit on both machines).

A WiC64 sends only every other tick, because each transfer costs the C64 time.

Details: [games/bubblebobble/docs/TECHNICAL.md](../games/bubblebobble/docs/TECHNICAL.md).

## Game: The Way of the Exploding Fist (id `$04`, version `$01`, module `lockstep`)

The same messages and start parameters as Bubble Bobble: the game uses the framework's network code
([framework/c64/net/net.s](../framework/c64/net/net.s)), which Bubble Bobble's is a copy of. One tick
is one pass of the bout loop (about 46 per second). Slot 0 (the inviter) plays the white fighter,
slot 1 the red one. Input byte bit 6 (Q) ends the match for both. The default input delay is 3;
a WiC64 sends only every 4th tick, with an input delay of 4.

## Game: Pitstop II (id `$05`, version `$01`, module `lockstep`)

The same messages and start parameters as Exploding Fist (the framework's network code). One
tick is one drawing pass of the race (about 38 per second in VICE); the joysticks are read once
per tick. Slot 0 (the inviter) is driver 1 (the top half of the screen), slot 1 driver 2. The
seed picks the track (seed mod 7). Input byte bit 6 (Q) ends the race for both. The default
input delay is 3; a WiC64 sends every other tick, with an input delay of 4.

## Game: M.U.L.E. (id `$06`, version `$01`, module `lockstep`, tables)

The framework's network code for four players (`NET_PLAYERS = 4`): a table instead of an
invitation (see the tables above). The slots are the seats; the table's option is the level.
Seats without a player are played by M.U.L.E.'s own computer players. The server relays INPUT
with type `$80 + slot`. One tick is one virtual frame. Input byte bit 6 (Q, any player) ends
the session for all. The default input delay is 3; a WiC64 sends every other tick, with an
input delay of 4.

## Game: Archon (id `$07`, version `$01`, module `lockstep`)

The same messages and start parameters as Exploding Fist (the framework's network code). One
tick is one virtual frame (the raster IRQ's frame logic, run where the main program waits).
Slot 0 (the inviter) plays the light side, slot 1 the dark side. The seed picks who moves
first. Input byte bit 6 (Q) ends the game for both. The default input delay is 3; a WiC64
sends every other tick, with an input delay of 4.

## Game: Spy vs Spy (id `$08`, version `$01`, module `lockstep`, tables)

The framework's network code with tables of two seats: the table's option (0-15) is the
level in bits 0-2 (0-7: level 1-8) and the private screen in bit 3 (each C64 shows only its
own spy while the spies are in different rooms; only the picture changes). Slot 0 (the host) plays the white spy, slot 1 the black spy; a host
alone at the table plays white against the computer's spy (a session of one player).
One tick is one round of the game's main loop (white's pass and black's). Input byte bit 6
(Q) ends the game for both. The default input delay is 3; a WiC64 sends every other tick,
with an input delay of 4.

## Game: Nebula Kart (id `$09`, version `$01`, module `lockstep`, tables)

The framework's network code for up to four players (`NET_PLAYERS = 4`), with tables like
M.U.L.E.: the slots are the seats (kart 0-3), the computer drives the karts of empty seats. The
table's option is the race: 0 = the cup (five tracks), 1-5 = one track (Dune Run, Ice Ridge,
Lava Rift, Neon Canyon, Moss Moon). The lobby passes the seats' names after the handoff block
(`HANDOFF_NAMES`, see the standard lobby's README); the game shows them in its HUD. The seed is not used: the game has no randomness. One tick is one step of the game
logic (50 per second on PAL). Input byte bit 6 (Q, any player) ends the session for all; after
the last race everyone is back at the lobby (SESSION_END reason 1). The default input delay is
3; a WiC64 sends every other tick, with an input delay of 4.

## Game: Mijnmol (id `$0A`, version `$01`, module `lockstep`, tables)

The framework's network code for up to eight players (`NET_PLAYERS = 8`) at a table of eight
seats; slot i plays mole i (Moos, Mies, Bram, Saar, Joop, Fien, Kees, Lot). The table's option
is the game: 0 co-op (2-4 moles; with more players the game plays a battle), 1 battle (2-8).
A host alone at the table plays solo. The server relays INPUT with type `$80 + slot`. One tick
is two frames (25 per second); the game reads both joysticks and the keyboard (`NET_INPUT`).
Input byte bit 6 (Q, any player) ends the game for all. The default input delay is 2; a WiC64
sends every other tick, with an input delay of 4.

## Game: Relay demo (id `$02`, module `relay`)

No start parameters. The server forwards every game message unchanged to the
other players of the session. This is the configuration-only way to add a game
(see [adding-a-game.md](adding-a-game.md)).
