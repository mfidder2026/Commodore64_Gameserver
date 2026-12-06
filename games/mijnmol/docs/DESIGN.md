# MIJNMOL: design

An original C64 game: a maze arcade game with dynamite, written for this repository. Nothing in it
comes from an existing game: the name, the characters, the tiles, the levels and the music are its
own. All graphics and levels are made from text by the tools in `tools/`.

## Story
Moos the mole works in the deepest mine in the land. Underground beasts have taken over the lift
shafts. Moos blasts his way through loose earth with dynamite, drives the beasts out and, on every
level of the mine, looks for the hidden ladder down. His friends Mies, Bram, Saar, Joop, Fien, Kees
and Lot can help, or fight him for the mine.

## Rules
- The field is 20 x 12 cells of 16 x 16 pixels and fills the whole screen; the level, the lives, the
  score and every mole's dynamite live in the border (see Screens).
- **Granite** (grey) cannot be destroyed. **Loose earth** (brown) can be blasted away.
- **Dynamite** is dropped with fire/space. After a little over two seconds it explodes in a cross.
  The fire stops at granite and earth, and sets off other dynamite at once (a chain reaction).
- Under the earth there may be:
  - **extra dynamite**: one more stick at a time;
  - **a flame**: the fire reaches one cell further;
  - **a boot**: the mole runs faster;
  - **a gem**: 500 points;
  - **the ladder** (a red hatch): the exit. It turns green when every beast is gone.
- A beast or the fire costs a life, and the level starts again.

## Game modes
| Mode | Moles | What |
|---|---|---|
| Solo (title key 1, fire or space) | 1 | Moos through the mine, 3 lives |
| Co-op (key 2) | 2-4 | together through the mine with shared lives (1 + 2 per mole) and one score. Every death costs a life and restarts the level. Whoever steps on the open ladder takes everyone down. |
| Battle (key 3) | 2-8 | against each other in an arena (`arenas.txt`), without beasts. The last mole standing wins the round; if the last ones go down together, or the 90 seconds run out, it is a draw. The first to win 3 rounds wins. Every round everyone starts again with 1 stick and a small fire; the arena changes every round. |

Locally, co-op and battle ask for the number of moles (2-4). Online the number of players at the
table decides: up to 8 moles in a battle; co-op takes 2-4 (with more, the table plays a battle);
alone at a table the host plays solo.

The moles use the sprites: mole i is sprite i, so the beasts get the sprites the moles leave free
(7 alone, 6 with two moles, 4 with four).

| Mole | Fur | Name color |
|---|---|---|
| MOOS | grey | white |
| MIES | red | red |
| BRAM | light blue | blue |
| SAAR | light green | green |
| JOOP | orange | yellow |
| FIEN | cyan | cyan |
| KEES | purple | purple |
| LOT | white | white |

## Beasts
| Name | Color | Speed | Behaviour | Points |
|---|---|---|---|---|
| beetle | purple | slow | wanders at random | 100 |
| slimer | green | slow | often crawls toward the nearest mole | 200 |
| bat | light blue | fast | flutters at random | 400 |

## Controls
| | Moos | Mies | Bram, Saar |
|---|---|---|---|
| walk | W A S D, or joystick port 2 | cursor keys (SHIFT + cursor = up / left), or joystick port 1 | joysticks 3 and 4 on a 4-player adapter (Protovision, user port) |
| dynamite | SPACE or fire | RETURN or fire | fire |

Solo: everything controls Moos (both joysticks, W A S D, cursor keys, SPACE, RETURN).
Title screen: **1** (or fire / SPACE) solo, **2** co-op, **3** battle; then **2**, **3** or **4**
moles. **M**: music on/off. **C**: a level code (see Level codes). Online every control of a C64 moves its own mole; **Q** quits for
everyone. In VICE on a Mac the arrow keys work directly: VICE adds SHIFT for up and left.

The 4-player adapter: `$DD03 = $80` makes PB7 an output that selects the joystick: PB7 = 1 reads
joystick 3 (directions PB0-PB3, fire PB4), PB7 = 0 joystick 4 (directions PB0-PB3, fire PB5). The
game only reads it in local games of 3-4 moles, never online (a WiC64 uses the user port too). In
VICE: `-userportdevice 3` (the CGA user port joystick adapter), with joystick ports 3 and 4 set to
devices in the settings.

## Level codes
Every level from the second on has a code of five letters (consonant, vowel, consonant, vowel,
consonant), shown after the level before it. **C** on the title screen asks for one: letters, DEL
erases, RUN STOP goes back; an unknown code is cleared again. With a known code the game shows the
level and its name and starts there with **1** (solo) or **2** (co-op), for that one game; the score
starts at 0 and the lives as usual. `tools/make_data.py` makes the codes from each level's map (so
they are the same in English and Dutch and change when a level does, and no two differ in only one
letter) and lists them in `build/gen/<lang>/codes.txt`; `src/codes.asm` shows and checks them and
reads the keyboard matrix itself.

## Screens
- **Title**: a multicolor bitmap of Moos in the mine, alternating with the instructions.
- **Lift scene**: before every level the moles ride a cage down the shaft: the whole shaft scrolls
  smoothly upward past timber, lanterns and guide rails, the cage sways gently, the moles blink now
  and then. After a lost life the ride is shorter. A framed panel shows the level, its name and the
  lives.
- **In the mine**: the field fills the screen; everything else is in the opened top and bottom
  border (a PAL C64; on NTSC the border stays closed and so does the HUD). Top: the level, the lives
  and the score, or in a battle the round and the clock (red in the last ten seconds). Bottom: one
  sprite per mole in its own color with its name, a bomb with the number of sticks it may lay, a
  flame with the size of its fire and in a battle a dot per round won (three win the battle). A mole
  that is down turns grey.
- **Level code**: after every level but the last, a screen with the code of the next level; locally it
  waits for fire (time to write it down), online it stays four seconds.
- **Battle**: before every round a screen with the round, the arena and the score of every mole.
- **Online**: first a three-second screen that tells every player which mole they are.

## Technique
- One memory image, packed by the framework's packer (`framework/c64/packer`): everything lies in
  its final place, and the unpacker runs with the screen blanked, so nothing shows before the title
  picture.
  | Address | What |
  |---|---|
  | `$0801-$3fff` | code, tables, texts, the instructions screen, levels, the lift scene map |
  | `$4000` | screen (VIC bank 1) |
  | `$4400`, `$4600` | border HUD sprites: the moles (bottom), the top in solo and co-op |
  | `$4800` | character set: font 0-63, tiles 64-159, lift scene 160-255 |
  | `$5000`, `$5580`, `$5800` | sprites, the battle's top border sprites, lift scene sprites |
  | `$5c00`, `$6000` | title picture: screen, bitmap |
  | `$8000-$85ff` | field, variables, moles, dynamite (cleared at the start) |
  | `$8600`, `$8640` | music variables, border HUD variables (`HUDV`) |
  | `$8700`, `$8780` | the level's objects, `net_end`'s tail |
  | `$8800` | title picture: color RAM |
  | `$8c00` | `net.s` three times (Ultimate, RR-Net, WiC64); the lobby's handoff block says which one goes to `$b000` |
  | `$a000` | arenas, the multi-player code (`src/players.asm`) and the level codes (`src/codes.asm`) |
  | `$b000` | the network code |
  | `$c000` | music |
- Multicolor character mode; per tile character a color of its own (0-7), shared colors from
  `tools/gfx.py`. Sprites multicolor: the mole's own color is its fur.
- Per mole the values live in `PV` (16 fields of 8 bytes). The single-player code works on
  `PTX..`; `load_player`/`save_player` switch a mole in and out.
- Lockstep: a tick is 2 frames (25 per second). Every tick `net_step` exchanges the inputs (slot i
  = mole i); everything the game decides depends only on those inputs, the server's seed and the
  frame count. Every 64 ticks the server compares a checksum of the field and the game state
  (`src/netgame.inc`). The ticks never stop during a session: in a frame without `get_inputs` (the
  lift scene, text screens, pauses) `waitframe` runs it, so every C64 keeps reading the network
  (VICE's WiC64 loses what a C64 does not read within 30 frames) and Q works everywhere.
- Border HUD (`src/hud.asm`, sprites from `tools/border_hud.py`): the field lies in screen rows
  0-23 with fine scroll 7 (lines 55-246). Four raster interrupts a frame: line 48 gives the game its
  sprites back and plays the music; line 234 (the field's sprites end by line 232: rows 0 and 11 of
  every level are granite) moves the sprites into the bottom border; line 248 switches to 24 rows, so
  the VIC never closes the border; line 290 switches back to 25 rows and moves the sprites into the
  top border. The HUD only reads the game's variables, outside the checksum: it plays no part in the
  lockstep. `hud_update` redraws one mole and one digit a frame.
- Music: an own adventure march in D major (`tools/music.py`), played by `src/music.asm` on the
  raster interrupt at line 48, so the tempo never stumbles. Voice 1: bass with drums in between, voice 2:
  melody, voice 3: arpeggio chords and the sound effects.
- Texts: `src/texts.asm`, English or Dutch (build option `LANG_NL`).
