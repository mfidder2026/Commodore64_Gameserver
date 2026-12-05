// players.asm — MIJNMOL for up to eight moles: mole i is sprite i, the beasts use the sprites left over.
// Placed at $a000 (BASIC is off).
//
// Game modes (MODE):  0 solo   1 co-op through the mine levels (2-4 moles, shared lives)
//                     2 battle in an arena (2-8 moles, the last one standing wins the round)
// Locally (2-4 moles): mole 1 plays with joystick 2 / W A S D / SPACE, mole 2 with joystick 1 / cursor keys /
// RETURN, moles 3 and 4 with joysticks 3 and 4 on a 4-player adapter in the user port.
// Online (started by the game server lobby, 1-8 moles) every C64 runs the whole game in lockstep:
// every tick (2 frames, 25 per second) net.s exchanges the input, and everything the game decides
// depends only on that input, the seed from the handoff block and the frame count.

// ---- switching moles ----------------------------------------------------------------
load_player:                    // X = mole: its values to PTX..PSPEED, BACTIVE, KEYS, KEYSOLD
        stx PCUR
        ldy #0
!:      lda P_BASE,x
        sta VARS,y
        txa
        clc
        adc #NPMAX
        tax
        iny
        cpy #11
        bne !-
        lda P_BASE,x            // X = mole + 11 * NPMAX
        sta BACTIVE
        lda P_BASE+NPMAX,x
        sta KEYS
        lda P_BASE+2*NPMAX,x
        sta KEYSOLD
        ldx PCUR
        rts

save_player:                    // and back to mole PCUR
        ldx PCUR
        ldy #0
!:      lda VARS,y
        sta P_BASE,x
        txa
        clc
        adc #NPMAX
        tax
        iny
        cpy #11
        bne !-
        lda BACTIVE
        sta P_BASE,x
        lda KEYS
        sta P_BASE+NPMAX,x
        lda KEYSOLD
        sta P_BASE+2*NPMAX,x
        ldx PCUR
        rts

.macro EachPlayer(routine) {
        lda #0
        sta PLOOP
!loop:  ldx PLOOP
        lda P_ON,x
        beq !next+
        jsr load_player
        jsr routine
        jsr save_player
!next:  inc PLOOP
        lda PLOOP
        cmp NPL
        bne !loop-
        rts
}

players_update:
        EachPlayer(player_update)

players_collide:                // only when beasts are about (never in a battle)
        lda ALIVE
        bne !+
        rts
!:      EachPlayer(collide)

// ---- input per frame --------------------------------------------------------------
get_inputs:
        ldx #NPMAX-1            // previous input: for 'fire just pressed'
!:      lda P_KEYS,x
        sta P_KOLD,x
        dex
        bpl !-
        lda NETDRV
        bne !net+
        jsr read_controls
        lda MODE
        bne !multi+
        lda K1                  // solo: all controls belong to Moos
        ora K2
        ora K3
        ora K4
        sta P_KEYS
        rts
!multi: ldx #3                  // K1..K4 -> moles 0..3
!:      lda K1,x
        sta P_KEYS,x
        dex
        bpl !-
        rts
!net:   lda #1                  // (waitframe: this frame has its tick)
        sta NETSTEP
        lda FRAME               // a tick lasts two frames: the second keeps the same input
        and #1
        bne !done+
        jsr NET_STEP            // waits until the input of every C64 for this tick has arrived
        lda #1
        sta NETLIVE
        lda NET_KEYS            // Q on any C64: quit
        and #$40
        beq !+
        lda #END_QUIT
        jmp NET_END
!:      ldx NPL                 // slot i is mole i
        dex
!:      lda NET_IN0,x
        eor #$1f
        and #$1f
        sta P_KEYS,x
        dex
        bpl !-
!done:  rts

// ---- end of a game ------------------------------------------------------------------
game_end:                       // local: back to the title; online: back to the lobby
        lda NETDRV
        beq !+
        lda #END_GAMEOVER
        jmp NET_END
!:      jmp title

// ---- screens in text mode -------------------------------------------------------------
text_screen:                    // display off, text mode in the game's colors, empty screen
        jsr sprites_off
        jsr waitframe
        lda #$0b
        sta $d011
        lda #$02
        sta $d018
        jsr colors_game
        jmp clearscreen

screen_on:
        jsr waitframe
        lda #$1b
        sta $d011
        rts

name_ptr:                       // X = mole -> ZP_SRC = its name, TXTCOL = its color; preserves X
        lda NAMELO,x
        sta ZP_SRC
        lda NAMEHI,x
        sta ZP_SRC+1
        lda PCOLTXT,x
        sta TXTCOL
        rts

// ---- local: how many moles ------------------------------------------------------------
// After the title: solo starts at once; co-op and battle first ask for the number of moles (2-4).
choose_players:
        lda #1
        sta NPL
        lda MODE
        bne !+
        jmp newgame
!:      lda TESTNPL             // test tool: the number is given
        beq !ask+
        sta NPL
        lda #0
        sta TESTNPL
        jmp newgame
!ask:   jsr text_screen
        Print(centre(TX_HOW_MANY), 5, t_how_many, 7)
        Print(centre(TX_PRESS_234), 8, t_press_234, 1)
        Print(centre(TX_CTRL1), 13, t_ctrl1, 12)
        Print(centre(TX_CTRL2), 15, t_ctrl2, 2)
        Print(centre(TX_CTRL3), 18, t_ctrl3, 14 & 7)
        Print(centre(TX_CTRL4), 19, t_ctrl4, 14 & 7)
        jsr screen_on
        jsr wait_release
!loop:  jsr waitframe
        jsr sound_tick
        jsr readinput
        ldx #2
        lda KEYS                // fire: two moles
        and #$10
        bne !go+
        lda #%01111111          // column 7: 2 (row 3)
        jsr scan
        and #%00001000
        bne !go+
        lda #%11111101          // column 1: 3 (row 0), 4 (row 3)
        jsr scan
        ldx #$ff
        stx $dc00
        ldx #3
        lsr
        bcs !go+
        ldx #4
        and #%00000100
        bne !go+
        jmp !loop-
!go:    stx NPL
        lda #$ff
        sta $dc00
        jmp newgame

// ---- battle -----------------------------------------------------------------------
// The first to win WINS_NEEDED rounds wins. A round lasts at most 90 seconds; the last mole
// standing wins it. If the last ones go down together, or time runs out, it is a draw.
battle_start:
        lda #0
        sta ROUND
        lda #$ff
        sta ARENA
        // falls through to battle_round

battle_round:
        sed
        lda ROUND
        clc
        adc #1
        sta ROUND
        cld
        ldx ARENA               // next arena
        inx
        cpx #NUM_ARENAS
        bcc !+
        ldx #0
!:      stx ARENA
        jsr text_screen
        Print(centre(TX_ROUND) - 2, 6, t_round, 7)
        lda ROUND
        lsr
        lsr
        lsr
        lsr
        ora #48
        sta SCREEN+6*40+centre(TX_ROUND)-1+TX_ROUND.size()
        lda ROUND
        and #$0f
        ora #48
        sta SCREEN+6*40+centre(TX_ROUND)+TX_ROUND.size()
        lda #7
        sta COLRAM+6*40+centre(TX_ROUND)-1+TX_ROUND.size()
        sta COLRAM+6*40+centre(TX_ROUND)+TX_ROUND.size()
        lda #0                  // arena name: 16 characters after the 240 cells
        sta ZP_SRC
        lda #>arenas
        clc
        adc ARENA
        sta ZP_SRC+1
        ldy #240
        ldx #0
!:      lda (ZP_SRC),y
        sta SCREEN+9*40+12,x
        lda #3
        sta COLRAM+9*40+12,x
        iny
        inx
        cpx #16
        bne !-
        jsr scoreline
        jsr screen_on
        lda #5
        jsr sfx
        lda #125
        jsr wait_frames
        ldx #NPMAX-1            // every round everyone starts over with 1 stick and a small fire
!:      lda #1
        sta P_MAXB,x
        lda #2
        sta P_RANGE,x
        lda #0
        sta P_SPEED,x
        dex
        bpl !-
        lda #$90                // 90 seconds
        sta RTIME
        lda #50
        sta RTFR
        jmp level_start

scoreline:                      // every mole with its wins, one per row from row 12
        ldx #0
!loop:  stx PLOOP
        jsr name_ptr
        txa
        clc
        adc #12
        tay
        ldx #16
        jsr print               // ZP_PTR/ZP_CPTR: column 16 of that row
        lda MODE                // the wins: battle only
        cmp #2
        bne !+
        ldx PLOOP
        lda P_WINS,x
        ora #48
        ldy #7
        sta (ZP_PTR),y
        lda TXTCOL
        sta (ZP_CPTR),y
!:      ldx PLOOP
        inx
        cpx NPL
        bne !loop-
        rts

battle_check:                   // after every frame of a battle
        dec RTFR                // the clock
        bne !t+
        lda #50
        sta RTFR
        sed
        lda RTIME
        sec
        sbc #1
        sta RTIME
        cld
        bne !t+
        lda #$ff                // time up: draw
        sta RWIN
        jmp battle_round_end
!t:     lda #0                  // who is still standing, who is going down?
        sta NALIVE
        sta TMP
        lda #$ff
        sta RWIN
        ldx NPL
        dex
!loop:  lda P_STATE,x
        bne !down+
        inc NALIVE
        stx RWIN
        jmp !next+
!down:  cmp #1
        bne !next+
        inc TMP
!next:  dex
        bpl !loop-
        lda TMP
        bne !play+              // a mole is still going down: wait for it
        lda NALIVE
        cmp #2
        bcs !play+
        jmp battle_round_end    // RWIN = the last one standing, $ff = nobody
!play:  jmp game

battle_round_end:
        jsr sprites_write       // the moles that are down disappear (the shadow is already updated)
        Print(9, 12, t_band, 7) // a black band across the arena
        ldx RWIN
        bmi !draw+
        inc P_WINS,x
        jsr name_ptr
        ldx #11
        ldy #12
        jsr print               // Y = length of the name
        tya
        clc
        adc #11
        tax
        lda #<t_wins_round
        sta ZP_SRC
        lda #>t_wins_round
        sta ZP_SRC+1
        ldy #12
        jsr print
        lda #6
        jsr sfx
        jmp !msg+
!draw:  Print(centre(TX_DRAW), 12, t_draw, 7)
!msg:   jsr battle_hud_update
        lda #150
        jsr wait_frames
        ldx NPL
        dex
!:      lda P_WINS,x
        cmp #WINS_NEEDED
        beq battle_over
        dex
        bpl !-
        jmp battle_round

battle_over:                    // X = the winner
        stx RWIN
        jsr text_screen
        ldx RWIN
        jsr name_ptr
        ldx #WINNER_COL
        ldy #6
        jsr print
        tya
        clc
        adc #WINNER_COL
        tax
        lda #<t_wins_game
        sta ZP_SRC
        lda #>t_wins_game
        sta ZP_SRC+1
        ldy #6
        jsr print
        jsr scoreline
        jsr screen_on
        lda #6
        jsr sfx
        lda #250
        jsr wait_frames
        jmp game_end

// HUD row 0: ROUND nn  TIME nn  then per mole its initial and its wins (from column 17, 3 apart)
battle_hud_static:
        Print(0, 0, t_round, 3)
        Print(9, 0, t_time, 3)
        lda #1
        sta COLRAM+6
        sta COLRAM+7
        sta COLRAM+14
        sta COLRAM+15
        ldx NPL
        dex
!:      ldy BHUDCOL,x
        lda PCOLTXT,x
        sta COLRAM,y
        sta COLRAM+1,y
        txa
        asl
        stx PLOOP
        tax
        lda ABBR,x              // the first letter of the name
        sta SCREEN,y
        ldx PLOOP
        dex
        bpl !-
        rts

battle_hud_update:
        lda ROUND
        lsr
        lsr
        lsr
        lsr
        ora #48
        sta SCREEN+6
        lda ROUND
        and #$0f
        ora #48
        sta SCREEN+7
        lda RTIME
        lsr
        lsr
        lsr
        lsr
        ora #48
        sta SCREEN+14
        lda RTIME
        and #$0f
        ora #48
        sta SCREEN+15
        ldx NPL
        dex
!:      ldy BHUDCOL,x
        lda P_WINS,x
        ora #48
        sta SCREEN+1,y
        dex
        bpl !-
        rts

// ---- online -----------------------------------------------------------------------
// The lobby has set up the connection and loaded the game; the handoff block is in net_hb.
// The table's option (handoff byte 11, bits 4-7) is the game: 0 co-op, 1 battle.
net_begin:
        jsr NET_START           // C=1: no valid block after all -> just the game on this C64
        bcc !+
        lda #0
        sta NETDRV
        jmp title
!:      lda NET_HB+5            // seed from the server (in START): the same beasts on every C64
        eor NET_HB+6
        bne !+
        lda #1
!:      sta RND
        lda #0
        sta FRAME
        lda NET_HB+3
        sta MYSLOT
        lda NET_HB+11           // the number of moles (0 = an old lobby: 2)
        and #15
        bne !+
        lda #2
!:      cmp #NPMAX+1
        bcc !+
        lda #NPMAX
!:      sta NPL
        lda NET_HB+11
        lsr
        lsr
        lsr
        lsr
        tax
        lda #1                  // option 0: co-op
        cpx #0
        beq !+
        lda #2                  // option 1: battle
!:      ldx NPL
        cpx #2
        bcs !+
        lda #0                  // alone at the table: solo
!:      cpx #5
        bcc !+
        lda #2                  // co-op is for up to 4 moles: more play a battle
!:      sta MODE
        // falls through to net_hello

net_hello:                      // who is who: 3 seconds, in lockstep
        jsr text_screen
        Print(centre(TX_ONLINE), 3, t_online, 7)
        ldx MODE
        lda MODETXLO,x
        sta ZP_SRC
        lda MODETXHI,x
        sta ZP_SRC+1
        lda #3
        sta TXTCOL
        lda MODETXCOL,x
        tax
        ldy #6
        jsr print
        Print(YOU_COL, 10, t_you_are, 1)
        ldx MYSLOT              // only what this screen shows depends on this C64
        jsr name_ptr
        ldx #YOU_COL+TX_YOU_ARE.size()
        ldy #10
        jsr print
        jsr scoreline
        Print(centre(TX_QUIT), 22, t_quit, 3)
        jsr screen_on
        lda #150
        sta SCENET
!:      jsr waitframe
        jsr sound_tick
        jsr get_inputs
        dec SCENET
        bne !-
        jmp newgame

// ---- tables -------------------------------------------------------------------------
BHUDCOL:  .fill NPMAX, 17 + 3*i                  // battle HUD: column of each mole
CHUDCOL:  .fill 4, 29 + 3*i                      // co-op HUD
MODETXLO: .byte <t_mode_solo, <t_mode_coop, <t_mode_fight
MODETXHI: .byte >t_mode_solo, >t_mode_coop, >t_mode_fight
MODETXCOL:.byte centre(TX_MODE_SOLO), centre(TX_MODE_COOP), centre(TX_MODE_FIGHT)

t_round:      .text TX_ROUND
              .byte $ff
t_time:       .text TX_TIME
              .byte $ff
t_wins_round: .text TX_WINS_ROUND
              .byte $ff
t_draw:       .text TX_DRAW
              .byte $ff
t_band:       .fill 22, $20
              .byte $ff
t_wins_game:  .text TX_WINS_GAME
              .byte $ff
t_online:     .text TX_ONLINE
              .byte $ff
t_you_are:    .text TX_YOU_ARE
              .byte $ff
t_mode_solo:  .text TX_MODE_SOLO
              .byte $ff
t_mode_coop:  .text TX_MODE_COOP
              .byte $ff
t_mode_fight: .text TX_MODE_FIGHT
              .byte $ff
t_quit:       .text TX_QUIT
              .byte $ff
t_how_many:   .text TX_HOW_MANY
              .byte $ff
t_press_234:  .text TX_PRESS_234
              .byte $ff
t_ctrl1:      .text TX_CTRL1
              .byte $ff
t_ctrl2:      .text TX_CTRL2
              .byte $ff
t_ctrl3:      .text TX_CTRL3
              .byte $ff
t_ctrl4:      .text TX_CTRL4
              .byte $ff
