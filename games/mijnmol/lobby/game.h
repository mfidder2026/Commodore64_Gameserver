/*
 * Mijnmol - settings for the game server's standard lobby
 * (framework/c64/lobby, see framework/c64/lobby/README.md).
 * tools/build.py compiles the lobby with -I lobby.
 *
 * Strings are compiled by cc65 for the C64's lower/upper case character set:
 * write them in normal mixed case.
 */
#ifndef GAME_H
#define GAME_H

/* the game on the server (server.json "games": id 10, module "lockstep", up to 8 players) */
#define GAME_ID       10
#define GAME_VERSION  1

/* title lines of the lobby screens (max. 40 characters) */
#define GAME_TITLE    "          MIJNMOL  *  ONLINE"
#define GAME_TAGLINE  "   up to eight moles, one mine, dynamite"

/* settings file on the disk */
#define CFG_FILE      "mijnmol.cfg"

/* one game file holds all three drivers (the lobby itself is "mijnmol") */
#define FILE_UCI      "mmgame"
#define FILE_WIC      "mmgame"
#define FILE_RR       "mmgame"

/* tested on PAL only */
#define GAME_PAL_ONLY 1

/* menu key L: the game on this C64 */
#define LOCAL_GAME_TEXT "local game (1-4 players)"

/* tables: up to eight moles; the host chooses the game. Co-op takes 2-4 moles (more
   play a battle); alone at a table the host plays solo. Empty seats stay empty. */
#define GAME_TABLES
#define TABLE_SEATS       8
#define TABLE_OPTION_NAME "Game"
#define TABLE_OPTIONS     "Co-op (2-4)", "Battle (2-8)"
#define SEAT_NAME         "mole"
#define SEAT_NAMES        "Moos", "Mies", "Bram", "Saar", "Joop", "Fien", "Kees", "Lot"
#define EMPTY_SEAT_TEXT   "-"

/* head-to-head without the server (menu key H): the input delay in ticks (25 ticks a second),
   as the server's inputDelay; the host chooses the game, everything goes by broadcast */
#define DIRECT_DELAY  2

#endif
