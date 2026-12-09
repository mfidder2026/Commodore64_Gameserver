/*
 * The standard lobby of the C64 Game Server framework (used by every game
 * that follows the "lobby loads the game" pattern; see README.md here).
 * Everything game specific comes from the game's game.h (build with
 * -I games/<game>/lobby).
 *
 * Finds the network hardware, connects to the C64 Game Server, shows the
 * other players and lets you invite one. When the server starts a session
 * this program writes a handoff block to $03C0 and loads the game, which
 * takes over the connection (see README.md here; Bubble Bobble: src/bbnet.s). After the game it loads
 * this program again; it then shows how the game ended and reconnects.
 *
 * Hardware:
 *   Ultimate 64 / C64 Ultimate  UDP through the Ultimate Command Interface
 *   WiC64                       TCP to the server (port + 1)
 *   RR-Net (VICE)               raw Ethernet to the server's pcap interface
 *
 * Config file CFG_FILE (written by this program):
 *   name=...   your name (A-Z, 0-9, max 8)
 *   server=... IP address of the game server (Ultimate and WiC64)
 *   mac=...    MAC address of the RR-Net (made up once, RR-Net only)
 *   direct=h|j head-to-head was played last, as host or joiner (games with DIRECT_DELAY)
 *   auto=...   tests: "invite" (a person), "bot" (invite a bot) or "accept"
 *              (games with tables: "invite" opens a table, "accept" sits down);
 *              head-to-head: "h" hosts, "j" searches and joins
 *   seats=n    tests, games with tables: "invite" starts with n players
 *   option=n   tests, games with tables: "invite" opens its table with option n
 *   bot=1      tests: a bot plays instead of the joystick (test game files)
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <conio.h>
#include <time.h>
#include <peekpoke.h>
#include <unistd.h>
#include <errno.h>

#include "net.h"
#include "game.h"

#define PROTO        1
#define SERVER_PORT  6465

/* messages */
#define M_HELLO     0x01
#define M_WELCOME   0x02
#define M_REJECT    0x03
#define M_LOBBY     0x04
#define M_CHALLENGE 0x05
#define M_ACCEPT    0x06
#define M_DECLINE   0x07
#define M_START     0x08
#define M_START_ACK 0x09
#define M_SESS_END  0x0B
#define M_PING      0x0C
#define M_PONG      0x0D
#define M_BYE       0x0E
#define M_CANCELLED 0x0F
#define M_PLAYERS   0x10
#define M_INVITE    0x11

/* handoff block for the game ($03C0, see README.md here) */
#define HB          ((unsigned char *)0x03C0)
#define HB_DRIVER   2
#define HB_SLOT     3
#define HB_SESSION  4
#define HB_SEED     5
#define HB_DELAY    7
#define HB_SOCKET   8
#define HB_FLAGS    9
#define HB_DEVICE   10
#define HB_PLAYERS  11      /* bits 0-3: players in the session (START), 4-7: a table's option */
#define HB_DSTMAC   12
#define HB_MYMAC    18
#define HB_SIZE     24
#ifdef HANDOFF_NAMES      /* game.h: the seats' names follow the block (games with tables) */
#ifndef GAME_TABLES
#error HANDOFF_NAMES needs GAME_TABLES
#endif
#define HB_NAMES    ((unsigned char *)0x03D8)   /* 4 x 8 characters, ASCII, 0 = end */
static void handoff_names(void);
#endif

/* result the game leaves at $033C: "BR", reason, UCI socket */
#define RESULT      ((unsigned char *)0x033C)

#define MAXPLAYERS 16
#define NICK_MAX   8

static char nick[NICK_MAX + 1];
static char server[32];
static unsigned char mymac[6];
static unsigned char auto_mode;          /* 0, 'i'nvite, 'a'ccept */
static unsigned char bot;
#ifdef GAME_TABLES
static unsigned char auto_seats = 2;     /* config "seats": auto=i starts its table with this many */
static unsigned char auto_option;        /* config "option": the option of that table */
#endif
static unsigned char cfg_dirty;
static unsigned char direct_role;        /* 'h' / 'j': the last game was head-to-head (direct.c) */
static unsigned char direct_session;     /* 1: this session is head-to-head (handoff flags bits 1-3) */
static unsigned char send_sock = 0xFF;   /* head-to-head for more than two: the broadcast socket */

static unsigned char drv;                /* DRV_* */
static unsigned char msg[256];
static unsigned char msglen;

struct player { unsigned char id, flags; char nick[NICK_MAX + 1]; };
static struct player players[MAXPLAYERS];
static unsigned char nplayers, total_players;
static unsigned char sel;
static unsigned char myid;
static unsigned char last_reason;       /* how the last game ended (shown in the lobby) */

static const char *const end_text[] = {
    "", "game over", "desync - the C64s disagreed", "timeout - no answer",
    "ended by the server", "a player quit", "your opponent left"
};

/* ------------------------------------------------------------- helpers */

static clock_t now(void) { return clock(); }
static unsigned char elapsed(clock_t since, unsigned int ticks) { return clock() - since >= ticks; }

static void title(void)
{
    bgcolor(COLOR_BLACK);
    bordercolor(COLOR_BLACK);
    clrscr();
    textcolor(COLOR_LIGHTGREEN);
    cputs(GAME_TITLE "\r\n");
    textcolor(COLOR_GRAY2);
    cputs(GAME_TAGLINE "\r\n\r\n");
    textcolor(COLOR_WHITE);
}

/* names are kept as ASCII upper case ($41-$5A); show them in capitals */
static void put_nick(const char *n, unsigned char width)
{
    unsigned char i = 0;
    for (; n[i]; ++i) cputc(n[i] >= 0x41 && n[i] <= 0x5A ? n[i] + 0x80 : n[i]);
    for (; i < width; ++i) cputc(' ');
}

static void status(const char *s)
{
    gotoxy(0, 23);
    cclearxy(0, 23, 40);
    gotoxy(0, 23);
    textcolor(COLOR_YELLOW);
    cputs(s);
    textcolor(COLOR_WHITE);
}

static unsigned char valid_nick(const char *s)
{
    unsigned char i, c;
    if (!*s || strlen(s) > NICK_MAX) return 0;
    for (i = 0; (c = s[i]) != 0; ++i)
        if (!((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9'))) return 0;
    return 1;
}

/* read a line; keeps the old text on RETURN; ESC (left arrow) cancels */
static unsigned char input(char *buf, unsigned char max, unsigned char digits_dots)
{
    char tmp[33];
    unsigned char n = 0, c;
    cursor(1);
    for (;;) {
        c = cgetc();
        if (c == CH_ENTER) break;
        if (c == 0x5F) { cursor(0); return 0; }          /* left arrow */
        if (c == 0x14) {                                 /* DEL */
            if (n) { --n; gotox(wherex() - 1); cputc(' '); gotox(wherex() - 1); }
            continue;
        }
        if (n < max && ((c >= 'a' && c <= 'z' && !digits_dots) || (c >= '0' && c <= '9') ||
                        (c == '.' && digits_dots))) {
            tmp[n++] = c;
            cputc(c);
        }
    }
    cursor(0);
    if (n) { tmp[n] = 0; strcpy(buf, tmp); }
    return 1;
}

static unsigned char joy2(void)
{
    POKE(0xDC00, 0x7F);
    return ~PEEK(0xDC00) & 0x1F;
}

/* -------------------------------------------------------------- config */

static void cfg_load(void)
{
    FILE *f = fopen(CFG_FILE, "r");
    char line[40];
    char *v;
    if (!f) return;
    while (fgets(line, sizeof line, f)) {
        v = strchr(line, '=');
        if (!v) continue;
        *v++ = 0;
        v[strcspn(v, "\r\n")] = 0;
        if (!strcmp(line, "name") && valid_nick(v)) strcpy(nick, v);
        else if (!strcmp(line, "server")) { strncpy(server, v, 31); }
        else if (!strcmp(line, "mac") && strlen(v) == 12) {
            unsigned char i;
            for (i = 0; i < 6; ++i) {
                char h[3];
                h[0] = v[i * 2]; h[1] = v[i * 2 + 1]; h[2] = 0;
                mymac[i] = (unsigned char)strtoul(h, 0, 16);
            }
        }
        else if (!strcmp(line, "auto")) auto_mode = v[0];
        else if (!strcmp(line, "bot")) bot = v[0] == '1';
        else if (!strcmp(line, "direct")) direct_role = v[0];
#ifdef GAME_TABLES
        else if (!strcmp(line, "seats")) auto_seats = v[0] - '0';
        else if (!strcmp(line, "option")) auto_option = (unsigned char)atoi(v);
#endif
    }
    fclose(f);
}

static void cfg_save(void)
{
    FILE *f;
    if (!cfg_dirty) return;
    remove(CFG_FILE);
    f = fopen(CFG_FILE, "w");
    if (!f) return;
    fprintf(f, "name=%s\r", nick);
    if (*server) fprintf(f, "server=%s\r", server);
    if (mymac[0])
        fprintf(f, "mac=%02x%02x%02x%02x%02x%02x\r", mymac[0], mymac[1], mymac[2], mymac[3], mymac[4], mymac[5]);
    if (auto_mode) fprintf(f, "auto=%c\r", auto_mode);
    if (bot) fprintf(f, "bot=1\r");
    if (direct_role) fprintf(f, "direct=%c\r", direct_role);
    fclose(f);
    cfg_dirty = 0;
}

/* the name: RETURN keeps the old one, left arrow cancels when there is one */
static void ask_name(void)
{
    title();
    cputs("Your name (A-Z, 0-9, max. 8)\r\n");
    if (*nick) { cputs("["); put_nick(nick, 0); cputs("] "); }
    do {
        if (!input(nick, NICK_MAX, 0) && *nick) break;
        cputs("\r\n");
    } while (!valid_nick(nick));
    cfg_dirty = 1;
    cfg_save();
}

/* the game server's IP address (Ultimate, WiC64): RETURN keeps the old one */
static void ask_server(void)
{
    title();
    cputs("IP address of the game server\r\n"
          "(the PC or Raspberry Pi that runs it;\r\n"
          "it shows its address when it starts)\r\n\r\n");
    if (*server) cprintf("[%s] ", server);
    input(server, 31, 1);
    cfg_dirty = 1;
    cfg_save();
}

/* ----------------------------------------------------------- messages */

static void send(unsigned char len) { net_send(msg, len); }

static void send_hello(void)
{
    unsigned char n = strlen(nick);
    msg[0] = M_HELLO; msg[1] = PROTO; msg[2] = GAME_ID; msg[3] = GAME_VERSION;
    msg[4] = n;
    memcpy(msg + 5, nick, n);
    send(5 + n);
}

static void send2(unsigned char type, unsigned char a) { msg[0] = type; msg[1] = a; send(2); }

static unsigned char rx(void)
{
    msglen = net_recv(msg);
    return msglen;
}

/* ---------------------------------------------------------- the lobby */

static void draw_players(void)
{
    unsigned char i, y;
    gotoxy(0, 4);
    textcolor(COLOR_GRAY2);
    cprintf("Players online: %u\r\n\r\n", total_players);
    for (i = 0; i < MAXPLAYERS; ++i) {
        y = 6 + i;
        cclearxy(0, y, 40);
        if (i >= nplayers) continue;
        gotoxy(1, y);
        revers(i == sel);
        textcolor(players[i].id == myid ? COLOR_GRAY2 : COLOR_WHITE);
        put_nick(players[i].nick, 8);
        revers(0);
        gotoxy(12, y);
        textcolor(players[i].flags & 1 ? COLOR_LIGHTBLUE : COLOR_YELLOW);
        cputs(players[i].flags & 1 ? "BOT   " : "PERSON");
        gotoxy(20, y);
        switch (players[i].flags & 6) {
        case 0: textcolor(COLOR_GREEN); cputs("FREE"); break;
        case 2: textcolor(COLOR_ORANGE); cputs("BUSY"); break;
        default: textcolor(COLOR_RED); cputs("PLAYING"); break;
        }
    }
    textcolor(COLOR_WHITE);
}

static void take_players(void)
{
    unsigned char first = msg[2], count = msg[3], p = 4, i, n;
    total_players = msg[1];
    for (i = 0; i < count && first + i < MAXPLAYERS && p + 3 <= msglen; ++i) {
        struct player *pl = &players[first + i];
        pl->id = msg[p];
        pl->flags = msg[p + 1];
        n = msg[p + 2];
        if (n > NICK_MAX) n = NICK_MAX;
        memcpy(pl->nick, msg + p + 3, n);
        pl->nick[n] = 0;
        p += 3 + msg[p + 2];
    }
    nplayers = total_players < MAXPLAYERS ? total_players : MAXPLAYERS;
    if (sel >= nplayers) sel = nplayers ? nplayers - 1 : 0;
}

/* the game file for this network hardware */
static const char *game_file(void)
{
    return drv == DRV_UCI ? FILE_UCI : drv == DRV_WIC ? FILE_WIC : FILE_RR;
}

/* START: write the handoff block and load the game */
static void start_session(void)
{
    unsigned char session = msg[1], slot = msg[2];
    unsigned char *params = msg + 5;          /* msg[4] = parameter length */
    unsigned char i;

    for (i = 0; i < 3; ++i) send2(M_START_ACK, session);
    memset(HB, 0, HB_SIZE);
    HB[0] = 'b'; HB[1] = 'l';                 /* PETSCII "BL" = $42 $4C */
    HB[HB_DRIVER] = drv;
    HB[HB_SLOT] = slot;
    HB[HB_SESSION] = session;
    HB[HB_SEED] = params[0];
    HB[HB_SEED + 1] = params[1];
    HB[HB_DELAY] = params[2];
    HB[HB_SOCKET] = net_socket();
    HB[HB_FLAGS] = bot | (direct_session ? slot << 1 : 0);    /* head-to-head: our slot (net.s) */
    HB[HB_DEVICE] = PEEK(0xBA) ? PEEK(0xBA) : 8;
    HB[HB_PLAYERS] = (msg[3] & 15) | (msg[4] >= 4 ? params[3] << 4 : 0);   /* start parameter 3: the option */
    memcpy(HB + HB_DSTMAC, net_server_mac(), 6);
    memcpy(HB + HB_MYMAC, mymac, 6);
    if (drv == DRV_UCI)                       /* the socket the game sends on (net.s, more than two seats) */
        HB[HB_DSTMAC] = send_sock != 0xFF ? send_sock : net_socket();
#ifdef HANDOFF_NAMES
    handoff_names();
#endif
    cfg_save();
    title();
#if defined(GAME_TABLES) && defined(SEAT_NAMES)    /* every seat has a name */
    {
        static const char *const names[] = { SEAT_NAMES };
        cprintf("You are %s.\r\n\r\nLoading the game...", names[slot]);
    }
#elif defined(GAME_TABLES) && !defined(SLOT0_NAME) /* seats without names of their own */
    cprintf("You are %s %u.\r\n\r\nLoading the game...", SEAT_NAME, slot + 1);
#else
    cprintf("You play %s.\r\n\r\nLoading the game...", slot ? SLOT1_NAME : SLOT0_NAME);
#endif
    start_game(game_file());
}

static void lobby(void)
{
    enum { CONNECTING, LOBBY, INVITING, CHALLENGED } st = CONNECTING;
    clock_t last_send = 0, last_heard = now();
    unsigned char seq = 0, challenge = 0, redraw = 1, key, joy, lastjoy = 0;
    unsigned char target = 0;

    title();
    if (last_reason) {
        gotoxy(0, 21);
        textcolor(COLOR_YELLOW);
        cprintf("Last game: %s", end_text[last_reason]);
        textcolor(COLOR_WHITE);
        last_reason = 0;
    }
    status("Connecting to the server...   F1: menu");
    for (;;) {
        /* --- network */
        while (rx()) {
            last_heard = now();
            switch (msg[0]) {
            case M_WELCOME:
                myid = msg[2];
                if (st == CONNECTING) { st = LOBBY; redraw = 1; cfg_save(); status("FIRE/RETURN: invite   F1: menu"); }
                break;
            case M_REJECT:
                status(msg[1] == 1 ? "That name is already in use." : msg[1] == 2 ? "Wrong version." : "Rejected by the server.");
                sleep(3);
                return;
            case M_PLAYERS:
                if (st == CONNECTING) { st = LOBBY; status("FIRE/RETURN: invite   F1: menu"); }
                take_players();
                redraw = 1;
                break;
            case M_PING:
                msg[0] = M_PONG;
                send(3);
                break;
            case M_CHALLENGE:
                if (st == INVITING) break;          /* our own invitation */
                challenge = msg[1];
                if (st != CHALLENGED) {
                    char who[NICK_MAX + 1];
                    unsigned char n = msg[2] > NICK_MAX ? NICK_MAX : msg[2];
                    memcpy(who, msg + 3, n);
                    who[n] = 0;
                    st = CHALLENGED;
                    gotoxy(0, 23);
                    cclearxy(0, 23, 40);
                    gotoxy(0, 23);
                    textcolor(COLOR_LIGHTGREEN);
                    put_nick(who, 0);
                    cputs(" invites you! FIRE/Y: play N: no");
                    textcolor(COLOR_WHITE);
                }
                if (auto_mode == 'a') send2(M_ACCEPT, challenge);
                break;
            case M_CANCELLED:
                if (st == INVITING || st == CHALLENGED) {
                    st = LOBBY;
                    status(msg[2] == 1 ? "Declined.  FIRE/RETURN: invite" : "The invitation ended.");
                }
                break;
            case M_START:
                start_session();                    /* does not return */
                break;
            }
        }

        /* --- time */
        if (st == CONNECTING && elapsed(last_send, CLOCKS_PER_SEC / 2)) {
            send_hello();
            last_send = now();
            cputc('.');
        }
        if (st == INVITING && elapsed(last_send, CLOCKS_PER_SEC / 2)) {
            msg[0] = M_INVITE; msg[1] = target; msg[2] = seq;
            send(3);
            last_send = now();
        }
        if (st != CONNECTING && elapsed(last_heard, CLOCKS_PER_SEC * 8)) {
            st = CONNECTING;
            nplayers = 0;
            title();
            status("No answer from the server, trying again...");
            last_heard = now();
        }
        if (redraw && st != CONNECTING) { draw_players(); redraw = 0; }

        /* --- automatic play (tests) */
        if ((auto_mode == 'i' || auto_mode == 'b') && st == LOBBY) {
            unsigned char i;
            for (i = 0; i < nplayers; ++i)
                if (players[i].id != myid && !(players[i].flags & 6)
                    && (players[i].flags & 1) == (auto_mode == 'b')) {
                    target = players[i].id; ++seq; st = INVITING; last_send = 0;
                    status("Inviting...  N: cancel");
                    break;
                }
        }

        /* --- keys and joystick */
        key = kbhit() ? cgetc() : 0;
        joy = joy2();
        if (joy & ~lastjoy & 1) key = CH_CURS_UP;
        if (joy & ~lastjoy & 2) key = CH_CURS_DOWN;
        if (joy & ~lastjoy & 16) key = CH_ENTER;
        lastjoy = joy;
        if (!key) continue;

        if (key == CH_F1 && st != CHALLENGED) {
            msg[0] = M_BYE;
            send(1);
            return;
        }
        switch (st) {
        case LOBBY:
            if (key == CH_CURS_UP && sel) { --sel; redraw = 1; }
            if (key == CH_CURS_DOWN && sel + 1 < nplayers) { ++sel; redraw = 1; }
            if ((key == CH_ENTER || key == ' ') && sel < nplayers) {
                if (players[sel].id == myid) status("That is you.");
                else if (players[sel].flags & 6) status("That player is not free.");
                else {
                    target = players[sel].id; ++seq; st = INVITING; last_send = 0;
                    status("Inviting...  N: cancel");
                }
            }
            break;
        case INVITING:
            if (key == 'n') { send2(M_DECLINE, 0); st = LOBBY; status("FIRE/RETURN: invite   F1: menu"); }
            break;
        case CHALLENGED:
            if (key == CH_ENTER || key == 'y' || key == ' ') { send2(M_ACCEPT, challenge); status("Accepted, starting..."); }
            if (key == 'n') { send2(M_DECLINE, challenge); st = LOBBY; status("FIRE/RETURN: invite   F1: menu"); }
            break;
        }
    }
}

#ifdef GAME_TABLES
#include "tables.c"
#endif
#ifdef DIRECT_DELAY
#include "direct.c"
#endif

/* head-to-head: offered when the game has it and the network can (Ultimate with $0A, RR-Net) */
#ifdef DIRECT_DELAY
#define DIRECT_OK net_direct_ok()
#else
#define DIRECT_OK 0
#endif

/* --------------------------------------------------------------- main */

/* the server's address is needed for the Ultimate and the WiC64; RR-Net finds the server itself */
#define NEEDS_SERVER (drv == DRV_UCI || drv == DRV_WIC)
#if GAME_PAL_ONLY
/* PAL or NTSC, measured on the VIC: a PAL frame has 312 raster lines (the last
   one $137), NTSC 263 ($106). Not the KERNAL's flag $02A6: some machines (a
   C64 Ultimate) leave it 0 on PAL */
static unsigned char pal;
static unsigned char measure_pal(void)
{
    unsigned char top = 0, l;
    unsigned int i;
    for (i = 0; i < 4000; ++i)                  /* a few frames */
        if (PEEK(0xD011) & 0x80) {
            l = PEEK(0xD012);
            if (l > top) top = l;
        }
    return top > 0x20;
}
#define PAL_OK pal
#else
#define PAL_OK 1
#endif

#define NO_NETWORK_TEXT "Network: none found\r\n(Ultimate: enable the Command Interface)\r\n"

int main(void)
{
    unsigned char key, came_back = 0, reason = 0, autostart = 1;

    POKE(0xD015, 0);                                 /* the game's sprites */
    if (RESULT[0] == 'b' && RESULT[1] == 'r') {      /* back from a game */
        came_back = 1;
        reason = RESULT[2];
        RESULT[0] = 0;
    }
    cfg_load();
#if GAME_PAL_ONLY
    pal = measure_pal();
#endif

    title();
    cputs("Looking for network hardware...\r\n\r\n");
    drv = net_init(mymac, server);
    if (drv == DRV_RR && !mymac[0]) cfg_dirty = 1;   /* a new MAC was made up */
    if (came_back && drv == DRV_UCI) {
        net_close_socket(RESULT[3]);
        if (direct_role) {                    /* head-to-head: the game also had a send socket */
            unsigned char s;
            for (s = 0; s < 16; ++s) net_close_socket(s);
        }
    }

    for (;;) {
        title();
#if GAME_PAL_ONLY
        if (!pal)
            cputs("NTSC C64: the online game needs PAL.\r\n\r\n");
#endif
        switch (drv) {
        case DRV_UCI: cprintf("Network: Ultimate, IP %s\r\n", net_info()); break;
        case DRV_RR:  cputs("Network: RR-Net (VICE)\r\n"); break;
        case DRV_WIC: cprintf("Network: WiC64, IP %s\r\n", net_info()); break;
        default:      cputs(NO_NETWORK_TEXT); break;
        }
        cputs("Your name: "); put_nick(*nick ? nick : "-", 0); cputs("\r\n");
        textcolor(COLOR_YELLOW);
        cputs("\r\nChoose\r\n\r\n");
        textcolor(COLOR_WHITE);
#ifdef LOCAL_GAME_TEXT
        cputs("  L       " LOCAL_GAME_TEXT "\r\n");
#endif
        if (DIRECT_OK) cputs("  H       head-to-head: two C64s on\r\n"
                             "          this network, no server\r\n");
        if (drv != DRV_NONE) {
            cputs("  RETURN  online, via a game server\r\n");
            if (NEEDS_SERVER) cprintf("          (server: %s)\r\n", *server ? server : "not set yet");
            else cputs("          (found by itself on the LAN)\r\n");
        }
        cputs("\r\n  N       change your name\r\n");
        if (NEEDS_SERVER) cputs("  S       change the game server\r\n");

        /* back from a game, or a server was set before: straight on; else the menu */
        key = 0;
        if ((autostart || auto_mode) && drv != DRV_NONE && PAL_OK) {
            if (DIRECT_OK && (auto_mode ? auto_mode == 'h' || auto_mode == 'j' : direct_role != 0))
                key = 'h';                          /* back to head-to-head */
            else if (auto_mode || (*nick && (came_back || (NEEDS_SERVER ? *server : drv == DRV_RR))))
                key = CH_ENTER;                     /* the online lobby */
        }
#ifdef LOCAL_GAME_TEXT
        if (autostart && drv == DRV_NONE)
            key = 'l';                              /* no network: straight to the local game */
#endif
        if (came_back && reason < 7) last_reason = reason;
        autostart = came_back = 0;
        if (!key) key = cgetc();

        if (key == 'n') { ask_name(); continue; }
        if (key == 's' && NEEDS_SERVER) { ask_server(); continue; }
#if GAME_PAL_ONLY
        if (!PAL_OK && (key == CH_ENTER || key == CH_F1 || key == 'h')) {
            status(drv == DRV_UCI ? "Set the Ultimate to PAL (F2 menu)." : "Online play needs a PAL C64.");
            sleep(3);
            continue;
        }
#endif
#ifdef DIRECT_DELAY
        if (key == 'h' && DIRECT_OK && PAL_OK) {
            if (!*nick) ask_name();
            direct_menu();
            if (direct_role) { direct_role = 0; cfg_dirty = 1; cfg_save(); }   /* back to the setup: online next time */
            auto_mode = 0;
            continue;
        }
#endif
#ifdef LOCAL_GAME_TEXT
        if (key == 'l') {                       /* LOAD prints nothing here: say what happens */
            memset(HB, 0, HB_SIZE);
            title();
            if (drv == DRV_NONE)                /* (an Ultimate without its Command Interface: say so) */
                cputs(NO_NETWORK_TEXT "\r\n");
            cputs("Loading the game...");
#ifdef LOCAL_GAME_FILE
            start_game(LOCAL_GAME_FILE);
#else
            start_game(game_file());
#endif
        }
#endif
        if (key != CH_ENTER && key != CH_F1) continue;
        if (drv == DRV_NONE || !PAL_OK) continue;
        if (!*nick) ask_name();
        if (NEEDS_SERVER && !*server) {
            ask_server();
            if (!*server) continue;
        }
        if (net_connect(server, SERVER_PORT)) {
            status("Cannot open a connection to the server.");
            sleep(3);
            continue;
        }
#ifdef GAME_TABLES
        table_lobby();
#else
        lobby();
#endif
        net_disconnect();
        auto_mode = 0;
    }
    return 0;
}
