/*
 * Nebula Kart OME - settings for the framework's standard lobby
 * (framework/c64/lobby, see framework/c64/lobby/README.md)
 *
 * Strings are compiled by cc65 for the C64's lower/upper case character set:
 * write them in normal mixed case.
 */
#ifndef GAME_H
#define GAME_H

/* the game on the server (server.json "games": id 9, module "lockstep", up to 4 players) */
#define GAME_ID       9
#define GAME_VERSION  1

/* title lines of the lobby screens (max. 40 characters) */
#define GAME_TITLE    "         NEBULA KART  *  ONLINE"
#define GAME_TAGLINE  "   up to four racers across the nebula"

/* settings file on the disk */
#define CFG_FILE      "nebula.cfg"

/* game file to load per network type (the lobby itself is "nebula") */
#define FILE_UCI      "nku"     /* C64 Ultimate / Ultimate 64 */
#define FILE_WIC      "nkw"     /* WiC64 */
#define FILE_RR       "nkr"     /* RR-Net (VICE) */

/* the raster effects are timed for PAL */
#define GAME_PAL_ONLY 1

/* key L: the game file without a session is the normal one-player game */
#define LOCAL_GAME_TEXT "local game (1 player)"

/* tables instead of invitations (up to four racers; the computer drives the empty karts) */
#define GAME_TABLES
#define TABLE_SEATS       4
#define TABLE_OPTION_NAME "Race"
#define TABLE_OPTIONS     "The cup", "Dune Run", "Ice Ridge", "Lava Rift", "Neon Canyon", "Moss Moon"
#define SEAT_NAME         "racer"
#define HANDOFF_NAMES     /* the seats' names at $03D8 for the game's HUD */

/* head-to-head without the server (menu key H): the input delay in ticks, as the
   server's inputDelay */
#define DIRECT_DELAY  3

#endif
