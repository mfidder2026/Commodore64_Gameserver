; =============================================================================
; Mijnmol: settings for the game server's framework/c64/net/net.s
; (tools/build.py assembles net.s three times, once per driver; the game picks the
; one the lobby's handoff block names)
; =============================================================================

.define NET_LOBBY "MIJNMOL"             ; the lobby's file name on the disk
NET_PLAYERS = 8                         ; up to eight moles (a battle; co-op takes 2-4)
NET_WIC_SEND_EVERY = 2                  ; 25 ticks a second: a WiC64 sends every 2nd
NET_WIC_POLL_EVERY = 8                  ; and reads at least every 8th tick (VICE)
NET_TAIL = $8780                        ; net_end's last part (free RAM, not $0400:
                                        ; CINT clears the screen while it runs)
NET_INPUT = $0810                       ; the game's keyboard + joystick reader

; The state checksum (every 64 ticks): the field ($8000), the mole being moved, level,
; lives and score ($8400-$840F), its dynamite, the beasts left, the exit ($8413-$8416),
; the mode, round, round time, arena and number of moles ($8425-$842E), the beasts
; ($8460-$849F), the dynamite and every mole ($8540-$85FF), and the random generator
; and frame counter (zero page $1E-$21). Not the top score, the music switch and the
; sound ($8410-$8412, $8417-$8424), nor the music ($8600): those differ per C64 and do
; not steer the game.
.define NET_CK_START $8000, $8400, $8413, $8425, $8460, $8540, $001E
.define NET_CK_LEN   240,   16,    4,     10,    $40,   192,   4
