/*
 * Standard lobby: head-to-head, two C64s on the same LAN without the server
 * (included by main.c when the game's game.h defines DIRECT_DELAY).
 *
 * One C64 hosts, the other joins. The lobbies agree on a session and hand it to
 * the game exactly as a server's START would; the game then sends its INPUTs to
 * the other C64 instead of the server, which relays them unchanged anyway.
 *
 *   C64 Ultimate  needs firmware with OPEN_UDP_LOCAL ($0A, GideonZ/1541ultimate#962,
 *                 pull request #1016): UDP from a fixed local port, 6464 <-> 6464.
 *                 The host announces itself (HERE) every 0.5 s from port 6465 to
 *                 the subnet's broadcast address, port 6464, and listens with $0A
 *                 to 0.0.0.0 (lwIP matches an "any" remote against every sender).
 *                 The joiner listens with $0A to 0.0.0.0, remote 6465, for a HERE.
 *   RR-Net        raw Ethernet: HERE goes to the broadcast MAC, the rest to the
 *                 other C64's MAC (the game's "server" MAC).
 *
 * Messages (docs/protocol.md, "Head-to-head"):
 *   HERE      $18 proto game version ip(4) n nick       host -> broadcast
 *   HELLO     $01 proto game version n nick ip(4)      joiner -> host
 *   START     $08 session slot(1) players(2) n seed(2) delay [option]   host -> joiner
 *   START_ACK $09 session                              joiner -> host
 * The host's game is slot 0, the joiner's slot 1. Games with tables: the host
 * chooses the table's option first (start parameter 3, n = 4); the other seats
 * are the game's own (computer players). The handoff flags' bits 1-2 carry our
 * slot in a head-to-head game (net.s: with more than two seats the INPUT type
 * carries the sender's slot, which the server's relay would otherwise set).
 */

#define M_HERE        0x18
#define PORT_GAME     6464
#define PORT_HERE     6465

static char peer_nick[NICK_MAX + 1];
static char peer_ip[16];
static unsigned char session, seed0, seed1, d_option;

static void ipstr(char *s, const unsigned char *ip)
{
    sprintf(s, "%u.%u.%u.%u", ip[0], ip[1], ip[2], ip[3]);
}

static unsigned char ours(unsigned char at)
{
    return msg[at] == PROTO && msg[at + 1] == GAME_ID && msg[at + 2] == GAME_VERSION;
}

static void take_nick(unsigned char at)
{
    unsigned char n = msg[at] > NICK_MAX ? NICK_MAX : msg[at];
    memcpy(peer_nick, msg + at + 1, n);
    peer_nick[n] = 0;
}

static unsigned char put_hdr(unsigned char type)
{
    msg[0] = type; msg[1] = PROTO; msg[2] = GAME_ID; msg[3] = GAME_VERSION;
    return 4;
}

static unsigned char put_nick_msg(unsigned char p)
{
    unsigned char n = strlen(nick);
    msg[p] = n;
    memcpy(msg + p + 1, nick, n);
    return p + 1 + n;
}

static void dline(unsigned char y, unsigned char color, const char *s)
{
    cclearxy(0, y, 40);
    gotoxy(0, y);
    textcolor(color);
    cputs(s);
    textcolor(COLOR_WHITE);
}

static unsigned char any_key(void)
{
    if (!kbhit()) return 0;
    cgetc();
    return 1;
}

/* START for the joiner (slot 1) or for our own game (slot 0): 8 or 9 bytes */
static unsigned char put_start(unsigned char slot)
{
    msg[0] = M_START; msg[1] = session; msg[2] = slot; msg[3] = 2; msg[4] = 3;
    msg[5] = seed0; msg[6] = seed1; msg[7] = DIRECT_DELAY;
#ifdef GAME_TABLES
    msg[4] = 4;
    msg[8] = d_option;
    return 9;
#else
    return 8;
#endif
}

/* the game: the same handoff as a server's START (msg holds a START) */
static void direct_start(unsigned char role)
{
    if (direct_role != role) { direct_role = role; cfg_dirty = 1; }
    direct_session = 1;
    start_session();                            /* does not return */
}

#ifdef GAME_TABLES
/* the host chooses the table's option (TABLE_OPTION_NAME); 0 = back */
static unsigned char choose_option(void)
{
    unsigned char key, joy, lastjoy = 0xFF;
    if (auto_mode == 'h') { d_option = auto_option < NOPTIONS ? auto_option : 0; return 1; }
    if (d_option >= NOPTIONS) d_option = 0;
    title();
    cputs("Head-to-head: hosting\r\n\r\n");
    cputs(TABLE_OPTION_NAME ":\r\n\r\n");
    dline(23, COLOR_YELLOW, "Cursor/joystick: change  RETURN/FIRE: ok");
    for (;;) {
        cclearxy(0, 5, 40);
        gotoxy(2, 5);
        textcolor(COLOR_LIGHTGREEN);
        cprintf("< %s >", option_text[d_option]);
        textcolor(COLOR_WHITE);
        do {
            key = kbhit() ? cgetc() : 0;
            joy = joy2();
            if (joy & ~lastjoy & 4) key = CH_CURS_LEFT;
            if (joy & ~lastjoy & 8) key = CH_CURS_RIGHT;
            if (joy & ~lastjoy & 1) key = CH_CURS_UP;
            if (joy & ~lastjoy & 2) key = CH_CURS_DOWN;
            if (joy & ~lastjoy & 16) key = CH_ENTER;
            lastjoy = joy;
        } while (!key);
        if (key == CH_CURS_LEFT || key == CH_CURS_UP) d_option = d_option ? d_option - 1 : NOPTIONS - 1;
        if (key == CH_CURS_RIGHT || key == CH_CURS_DOWN) d_option = (d_option + 1) % NOPTIONS;
        if (key == CH_ENTER || key == ' ') return 1;
        if (key == 0x5F) return 0;                                    /* left arrow */
    }
}
#endif

/* ------------------------------------------------------------------- host */

static void direct_host(void)
{
    unsigned char ann = 0xFF, lst = 0xFF, peer = 0xFF, linked = 0, n;
    clock_t last = 0, since = 0;
    char line[40];

#ifdef GAME_TABLES
    if (!choose_option()) return;
#endif
    title();
    cputs("Head-to-head: hosting\r\n\r\n");
    if (drv == DRV_UCI) {
        unsigned char b[4], i;
        const unsigned char *ip = net_ipcfg();
        for (i = 0; i < 4; ++i) b[i] = ip[i] | (unsigned char)~ip[4 + i];
        ipstr(line, b);
        ann = net_open_local(line, PORT_GAME, PORT_HERE);
        lst = net_open_local("0.0.0.0", PORT_GAME, PORT_GAME);
        if (ann == 0xFF || lst == 0xFF) {
            net_close_socket(ann);
            net_close_socket(lst);
            status("Cannot open the sockets.");
            sleep(3);
            return;
        }
        ipstr(line, ip);
        cprintf("This C64: %s\r\n", line);
        net_use_socket(lst);
    }
    net_direct_begin();
#ifdef GAME_TABLES
    cprintf("%s: %s\r\n", TABLE_OPTION_NAME, option_text[d_option]);
#endif
    dline(23, COLOR_YELLOW, "Waiting for the other C64. Key: back");

    session = (PEEK(0xD012) ^ PEEK(0xDC04) ^ (unsigned char)clock()) | 1;
    seed0 = PEEK(0xDC04) ^ PEEK(0xD012);
    seed1 = (PEEK(0xDC05) ^ (unsigned char)(clock() >> 3)) | 0x80;    /* never 0 */

    for (;;) {
        if (any_key() && auto_mode != 'h') break;
        if (!linked && elapsed(last, CLOCKS_PER_SEC / 2)) {          /* HERE every 0.5 s */
            last = now();
            if (drv == DRV_UCI) net_use_socket(ann);
            n = put_hdr(M_HERE);
            memcpy(msg + n, net_ipcfg(), 4);
            n = put_nick_msg(n + 4);
            send(n);
            if (drv == DRV_UCI) net_use_socket(lst);
        }
        if (linked && elapsed(last, CLOCKS_PER_SEC / 4)) {           /* START every 0.25 s */
            last = now();
            send(put_start(1));
            if (elapsed(since, CLOCKS_PER_SEC * 5)) {                 /* no answer: wait again */
                linked = 0;
                dline(21, COLOR_ORANGE, "No answer, waiting again.");
                if (drv == DRV_UCI) {
                    net_close_socket(peer);
                    lst = net_open_local("0.0.0.0", PORT_GAME, PORT_GAME);
                    net_use_socket(lst);
                } else
                    net_direct_begin();
            }
        }
        if (!rx()) continue;
        if (!linked && msg[0] == M_HELLO && msglen >= 5 && ours(1) && msglen >= 5 + msg[4] + 4) {
            take_nick(4);
            ipstr(peer_ip, msg + 5 + msg[4]);
            if (drv == DRV_UCI) {
                net_close_socket(lst);
                lst = 0xFF;
                peer = net_open_local(peer_ip, PORT_GAME, PORT_GAME);
                if (peer == 0xFF) {
                    lst = net_open_local("0.0.0.0", PORT_GAME, PORT_GAME);
                    net_use_socket(lst);
                    continue;
                }
                net_use_socket(peer);
            } else
                net_set_peer_mac(net_from_mac());
            linked = 1;
            last = 0;
            since = now();
            gotoxy(0, 21);
            cclearxy(0, 21, 40);
            gotoxy(0, 21);
            textcolor(COLOR_LIGHTGREEN);
            put_nick(peer_nick, 0);
            textcolor(COLOR_WHITE);
            if (drv == DRV_UCI) cprintf(" (%s)", peer_ip);
            cputs(" joins.");
            continue;
        }
        if (linked && msg[0] == M_START_ACK && msg[1] == session) {
            net_close_socket(ann);
            put_start(0);
            direct_start('h');
        }
    }
    net_close_socket(ann);
    net_close_socket(lst);
    net_close_socket(peer);
    net_use_socket(0xFF);
}

/* ------------------------------------------------------------------- join */

/* the host's IP typed in: 1 = ok */
static unsigned char ask_ip(void)
{
    title();
    cputs("Head-to-head: the host's IP address\r\n\r\n");
    if (!input(peer_ip, 15, 1) || !*peer_ip) return 0;
    strcpy(peer_nick, "host");
    return 1;
}

static void direct_join(unsigned char typed)
{
    unsigned char srch = 0xFF, peer = 0xFF, found = 0, n;
    clock_t last = 0, since = 0;
    char line[40];

    if (typed && !ask_ip()) return;
    title();
    cputs("Head-to-head: joining\r\n\r\n");
    if (drv == DRV_UCI) {
        ipstr(line, net_ipcfg());
        cprintf("This C64: %s\r\n", line);
    }
    net_direct_begin();
    dline(23, COLOR_YELLOW, typed ? "Calling the host. Key: back" : "Searching the host. Key: back");
search:
    if (drv == DRV_UCI && !typed) {
        srch = net_open_local("0.0.0.0", PORT_HERE, PORT_GAME);
        if (srch == 0xFF) { status("Cannot open the socket."); sleep(3); return; }
        net_use_socket(srch);
    }
    found = typed;
    for (;;) {
        if (any_key() && auto_mode != 'j') break;
        if (found == 1) {                                             /* connect to the host */
            if (drv == DRV_UCI) {
                net_close_socket(srch);
                srch = 0xFF;
                peer = net_open_local(peer_ip, PORT_GAME, PORT_GAME);
                if (peer == 0xFF) { status("Cannot open the socket."); sleep(3); break; }
                net_use_socket(peer);
            }
            found = 2;
            since = now();
            last = 0;
            gotoxy(0, 21);
            cclearxy(0, 21, 40);
            gotoxy(0, 21);
            cputs("Host: ");
            textcolor(COLOR_LIGHTGREEN);
            put_nick(peer_nick, 0);
            textcolor(COLOR_WHITE);
            if (drv == DRV_UCI) cprintf(" (%s)", peer_ip);
        }
        if (found == 2 && elapsed(last, CLOCKS_PER_SEC / 2)) {        /* HELLO every 0.5 s */
            last = now();
            n = put_nick_msg(4);
            put_hdr(M_HELLO);
            memcpy(msg + n, net_ipcfg(), 4);
            send(n + 4);
            if (!typed && elapsed(since, CLOCKS_PER_SEC * 4)) {       /* an old HERE: search again */
                dline(21, COLOR_ORANGE, "No answer, searching again.");
                if (drv == DRV_UCI) { net_close_socket(peer); peer = 0xFF; }
                else net_direct_begin();
                goto search;
            }
        }
        if (!rx()) continue;
        if (found == 0 && msg[0] == M_HERE && msglen >= 9 && ours(1)) {
            ipstr(peer_ip, msg + 4);
            take_nick(8);
            if (drv == DRV_RR) net_set_peer_mac(net_from_mac());
            found = 1;
            continue;
        }
        if (found == 2 && msg[0] == M_START && msglen >= 8 && msg[4] >= 3
            && (drv != DRV_RR || !memcmp(net_from_mac(), net_server_mac(), 6)))
            direct_start('j');
    }
    net_close_socket(srch);
    net_close_socket(peer);
    net_use_socket(0xFF);
}

#if defined(GAME_TABLES) && TABLE_SEATS > 2
/* ------------------------------------------------------- a table for more
 * Games with more than two seats (M.U.L.E.): up to TABLE_SEATS C64s at the
 * host's table; the game's computer players take the empty seats. Every C64
 * hears all others, in the lobby and in the game: it receives with $0A to
 * 0.0.0.0, remote 6465, local 6464, and sends with $0A from local 6465 to the
 * subnet's broadcast address, port 6464 (RR-Net: the broadcast MAC). The game
 * gets both sockets (handoff byte 8 receives, byte 12 sends).
 *   HERE      $18 proto game version ip(4) n nick session option count {jid(2) n nick}  host
 *   HELLO     $01 proto game version n nick ip(4) jid(2)       joiner, every 0.5 s
 *   BYE       $0E jid(2)                                       joiner leaves
 *   START     $08 session slot players 4 seed(2) delay option count {jid(2)}   host
 *   START_ACK $09 session jid(2)                               joiner
 * A joiner's slot is its place in START's list (+1); the host is slot 0.
 */
#define SEATS_MAX (TABLE_SEATS - 1)
struct seat { unsigned int jid; char nick[NICK_MAX + 1]; clock_t heard; };
static struct seat seats[SEATS_MAX];
static unsigned char nseats;
static unsigned char rsock = 0xFF, ssock = 0xFF;
static unsigned int my_jid;

static void bc_close(void)
{
    net_close_socket(ssock);
    net_close_socket(rsock);
    ssock = rsock = 0xFF;
    net_use_socket(0xFF);
}

/* the two broadcast sockets (Ultimate); RR-Net: the broadcast MAC. 1 = ok */
static unsigned char bc_open(void)
{
    char line[16];
    unsigned char b[4], i;
    const unsigned char *ip = net_ipcfg();
    net_direct_begin();
    if (drv != DRV_UCI) return 1;
    for (i = 0; i < 4; ++i) b[i] = ip[i] | (unsigned char)~ip[4 + i];
    ipstr(line, b);
    ssock = net_open_local(line, PORT_GAME, PORT_HERE);
    rsock = net_open_local("0.0.0.0", PORT_HERE, PORT_GAME);
    if (ssock == 0xFF || rsock == 0xFF) {
        bc_close();
        status("Cannot open the sockets.");
        sleep(3);
        return 0;
    }
    net_use_socket(rsock);
    return 1;
}

static void bc_send(unsigned char len)
{
    if (drv == DRV_UCI) net_use_socket(ssock);
    send(len);
    if (drv == DRV_UCI) net_use_socket(rsock);
}

static unsigned int jid_at(unsigned char at) { return msg[at] | (msg[at + 1] << 8); }

/* the table from line y: the host, the seats, the computer's seats */
static void draw_table(const char *host, unsigned char y)
{
    unsigned char i;
    for (i = 0; i < TABLE_SEATS; ++i) {
        cclearxy(0, y + i, 40);
        gotoxy(2, y + i);
        textcolor(COLOR_GRAY2);
#ifdef SEAT_NAMES
        cprintf("%-8s", seat_names[i]);
#else
        cprintf("%s %u  ", SEAT_NAME, i + 1);
#endif
        textcolor(COLOR_WHITE);
        if (i == 0) put_nick(host, 0);
        else if (i <= nseats) {
            put_nick(seats[i - 1].nick, 0);
            if (seats[i - 1].jid == my_jid) cputs(" (you)");
        } else {
            textcolor(COLOR_GRAY2);
            cputs(EMPTY_SEAT_TEXT);
            textcolor(COLOR_WHITE);
        }
    }
}

static void drop_seat(unsigned char i)
{
    for (; i + 1 < nseats; ++i) seats[i] = seats[i + 1];
    --nseats;
}

static unsigned char seat_of(unsigned int jid)
{
    unsigned char i;
    for (i = 0; i < nseats; ++i)
        if (seats[i].jid == jid) return i;
    return 0xFF;
}

static unsigned char put_table_start(unsigned char slot)
{
    unsigned char i, p = 10;
    msg[0] = M_START; msg[1] = session; msg[2] = slot; msg[3] = nseats + 1; msg[4] = 4;
    msg[5] = seed0; msg[6] = seed1; msg[7] = DIRECT_DELAY; msg[8] = d_option; msg[9] = nseats;
    for (i = 0; i < nseats; ++i) {
        msg[p++] = seats[i].jid & 0xFF;
        msg[p++] = seats[i].jid >> 8;
    }
    return p;
}

static void table_host(void)
{
    unsigned char n, i, starting = 0, acks = 0, redraw = 1, key, joy, lastjoy = 0xFF, p;
    clock_t last = 0;
    unsigned int jid;
    char line[16];

    if (!choose_option()) return;
    title();
    cputs("Head-to-head: your table\r\n\r\n");
    if (drv == DRV_UCI) { ipstr(line, net_ipcfg()); cprintf("This C64: %s\r\n", line); }
    cprintf("%s: %s\r\n", TABLE_OPTION_NAME, option_text[d_option]);
    if (!bc_open()) return;
    nseats = 0;
    my_jid = 0;
    session = (PEEK(0xD012) ^ PEEK(0xDC04) ^ (unsigned char)clock()) | 1;
    seed0 = PEEK(0xDC04) ^ PEEK(0xD012);
    seed1 = (PEEK(0xDC05) ^ (unsigned char)(clock() >> 3)) | 0x80;    /* never 0 */
    dline(23, COLOR_YELLOW, "RETURN/FIRE: start   <-: back");
    for (;;) {
        if (redraw) { draw_table(nick, 6); redraw = 0; }
        if (elapsed(last, starting ? CLOCKS_PER_SEC / 4 : CLOCKS_PER_SEC / 2)) {
            last = now();
            if (starting) n = put_table_start(0xFF);
            else {                                                    /* HERE with the table */
                n = put_hdr(M_HERE);
                memcpy(msg + n, net_ipcfg(), 4);
                n = put_nick_msg(n + 4);
                msg[n++] = session;
                msg[n++] = d_option;
                msg[n++] = nseats;
                for (i = 0; i < nseats; ++i) {
                    msg[n++] = seats[i].jid & 0xFF;
                    msg[n++] = seats[i].jid >> 8;
                    p = strlen(seats[i].nick);
                    msg[n++] = p;
                    memcpy(msg + n, seats[i].nick, p);
                    n += p;
                }
            }
            bc_send(n);
        }
        if (!starting)                                                /* a joiner went quiet */
            for (i = 0; i < nseats; ++i)
                if (elapsed(seats[i].heard, CLOCKS_PER_SEC * 5)) { drop_seat(i); redraw = 1; break; }

        key = kbhit() ? cgetc() : 0;
        joy = joy2();
        if (joy & ~lastjoy & 16) key = CH_ENTER;
        lastjoy = joy;
        if (auto_mode == 'h' && nseats + 1 >= auto_seats) key = CH_ENTER;
        if (key == 0x5F) break;                                       /* left arrow */
        if ((key == CH_ENTER || key == ' ') && !starting) {
            starting = 1;
            acks = 0;
            last = 0;
            if (!nseats) {                                            /* alone: against the computer */
                send_sock = ssock;
                put_table_start(0);
                direct_start('h');
            }
            dline(23, COLOR_YELLOW, "Starting...   <-: back");
        }

        if (!rx()) continue;
        if (!starting && msg[0] == M_HELLO && msglen >= 5 && ours(1) && msglen >= 5 + msg[4] + 6) {
            jid = jid_at(5 + msg[4] + 4);
            i = seat_of(jid);
            if (i == 0xFF && nseats < SEATS_MAX) {
                i = nseats++;
                seats[i].jid = jid;
                n = msg[4] > NICK_MAX ? NICK_MAX : msg[4];
                memcpy(seats[i].nick, msg + 5, n);
                seats[i].nick[n] = 0;
                redraw = 1;
            }
            if (i != 0xFF) seats[i].heard = now();
        } else if (!starting && msg[0] == M_BYE && msglen >= 3) {
            i = seat_of(jid_at(1));
            if (i != 0xFF) { drop_seat(i); redraw = 1; }
        } else if (starting && msg[0] == M_START_ACK && msglen >= 4 && msg[1] == session) {
            i = seat_of(jid_at(2));
            if (i != 0xFF) acks |= 1 << i;
            if (acks == (1 << nseats) - 1) {                          /* all are on their way */
                send_sock = ssock;
                put_table_start(0);
                direct_start('h');
            }
        }
    }
    bc_close();
}

static void table_join(void)
{
    unsigned char found = 0, i, n, p, sum, lastsum = 0, slot;
    unsigned char st[9];
    clock_t last = 0, heard = 0;

    title();
    cputs("Head-to-head: joining a table\r\n\r\n");
    if (!bc_open()) return;
    my_jid = ((PEEK(0xDC04) ^ PEEK(0xD012)) | ((unsigned int)PEEK(0xDC05) << 8)) ^ (unsigned int)clock();
    my_jid |= 1;
    dline(23, COLOR_YELLOW, "Searching a table.   <-: back");
    for (;;) {
        if (kbhit() && cgetc() == 0x5F && auto_mode != 'j') break;
        if (found && elapsed(last, CLOCKS_PER_SEC / 2)) {             /* HELLO every 0.5 s */
            last = now();
            n = put_nick_msg(4);
            put_hdr(M_HELLO);
            memcpy(msg + n, net_ipcfg(), 4);
            msg[n + 4] = my_jid & 0xFF;
            msg[n + 5] = my_jid >> 8;
            bc_send(n + 6);
        }
        if (found && elapsed(heard, CLOCKS_PER_SEC * 5)) {            /* the host is gone */
            found = 0;
            for (i = 2; i < 5 + TABLE_SEATS; ++i) cclearxy(0, i, 40);
            dline(21, COLOR_ORANGE, "The host is gone. Searching again.");
            dline(23, COLOR_YELLOW, "Searching a table.   <-: back");
        }
        if (!rx()) continue;
        if (msg[0] == M_HERE && msglen >= 9 && ours(1)) {
            p = 9 + msg[8];
            if (msglen < p + 3) continue;
            if (!found) {
                found = 1;
                session = msg[p];
                take_nick(8);
                ipstr(peer_ip, msg + 4);
                last = 0;
                lastsum = 0xFF;
                cclearxy(0, 21, 40);
            } else if (msg[p] != session) continue;                   /* another host */
            heard = now();
            d_option = msg[p + 1];
            nseats = msg[p + 2] > SEATS_MAX ? SEATS_MAX : msg[p + 2];
            p += 3;
            sum = d_option + nseats;
            for (i = 0; i < nseats && p + 3 <= msglen; ++i) {
                seats[i].jid = jid_at(p);
                n = msg[p + 2] > NICK_MAX ? NICK_MAX : msg[p + 2];
                memcpy(seats[i].nick, msg + p + 3, n);
                seats[i].nick[n] = 0;
                sum += msg[p] + msg[p + 1] + n;
                p += 3 + msg[p + 2];
            }
            if (sum != lastsum) {                                     /* the table changed */
                lastsum = sum;
                cclearxy(0, 2, 40);
                gotoxy(0, 2);
                cputs("Table of ");
                put_nick(peer_nick, 0);
                if (drv == DRV_UCI) cprintf(" (%s)", peer_ip);
                cclearxy(0, 3, 40);
                gotoxy(0, 3);
                cprintf("%s: %s", TABLE_OPTION_NAME, d_option < NOPTIONS ? option_text[d_option] : (const char *)"?");
                draw_table(peer_nick, 5);
                dline(23, COLOR_YELLOW, seat_of(my_jid) == 0xFF ? "Asking for a seat.   <-: back"
                                                                 : "Waiting for the host to start.  <-: back");
            }
            continue;
        }
        if (found && msg[0] == M_START && msglen >= 10 && msg[1] == session) {
            slot = 0;
            for (i = 0; i < msg[9] && 11 + 2 * i < msglen; ++i)
                if (jid_at(10 + 2 * i) == my_jid) slot = i + 1;
            if (!slot) {
                dline(21, COLOR_ORANGE, "The game started without you.");
                found = 0;
                continue;
            }
            memcpy(st, msg, 9);
            for (i = 0; i < 3; ++i) {                                  /* the host waits for all */
                msg[0] = M_START_ACK; msg[1] = session;
                msg[2] = my_jid & 0xFF; msg[3] = my_jid >> 8;
                bc_send(4);
            }
            memcpy(msg, st, 9);
            msg[2] = slot;
            send_sock = ssock;
            direct_start('j');
        }
    }
    msg[0] = M_BYE;                                                   /* leave the table */
    msg[1] = my_jid & 0xFF;
    msg[2] = my_jid >> 8;
    if (found) { bc_send(3); bc_send(3); }
    bc_close();
}
#define TABLE_DIRECT 1
#endif

/* ------------------------------------------------------------------ menu */

static void direct_menu(void)
{
    unsigned char key;
    char line[20];
    for (;;) {
        title();
        textcolor(COLOR_YELLOW);
#ifdef TABLE_DIRECT
        cprintf("Head-to-head: up to %u C64s, no server\r\n\r\n", TABLE_SEATS);
#else
        cputs("Head-to-head: two C64s, no server\r\n\r\n");
#endif
        textcolor(COLOR_WHITE);
        if (drv == DRV_UCI) {
            ipstr(line, net_ipcfg());
            cprintf("This C64: %s\r\n\r\n", line);
        }
#ifdef TABLE_DIRECT
        cputs("  1          open a table (the computer\r\n"
              "             plays the empty seats)\r\n"
              "  2          sit down at a table\r\n");
#else
        cputs("  1          host a game\r\n"
              "  2          join: search the host\r\n");
        if (drv == DRV_UCI) cputs("  3          join: type the host's IP\r\n");
#endif
        cputs("  <-         back\r\n");
        if (last_reason) {
            gotoxy(0, 21);
            textcolor(COLOR_YELLOW);
            cprintf("Last game: %s", end_text[last_reason]);
            textcolor(COLOR_WHITE);
            last_reason = 0;
        }
        if (auto_mode == 'h') key = '1';
        else if (auto_mode == 'j') key = '2';
        else key = cgetc();
#ifdef TABLE_DIRECT
        if (key == '1') table_host();
        else if (key == '2') table_join();
#else
        if (key == '1') direct_host();
        else if (key == '2') direct_join(0);
        else if (key == '3' && drv == DRV_UCI) direct_join(1);
#endif
        else if (key == 0x5F) return;                                 /* left arrow */
        net_disconnect();
    }
}
