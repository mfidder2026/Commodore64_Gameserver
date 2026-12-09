// ============================================================================
// MIJNMOL — an original maze arcade game for the Commodore 64 (Kick Assembler 5)
// Moos the mole blasts his way through the mine with dynamite. See docs/DESIGN.md.
// Data (tiles, sprites, levels, font) comes from tools/make_data.py, the title picture from
// tools/title_picture.py, the lift scene from tools/lift_scene.py, the music from tools/music.py.
// Up to 8 moles (co-op or battle, also online): players.asm; the network code is the game server's
// framework/c64/net/net.s (tools/build.py).
// During play the mine fills the whole screen; the score, the lives and every mole's dynamite are shown in the
// opened upper and lower border (hud.asm).
// Build options: LANG_NL (Dutch texts), RASTERTIME (the border shows the game loop's time per frame).
// ============================================================================
.encoding "screencode_upper"
#import "gen_const.asm"
#import "gen_lift.asm"
#import "gen_title_picture.asm"
#import "gen_net.asm"
#import "gen_hud.asm"
#import "texts.asm"

// ---- memory -----------------------------------------------------------------
// This file assembles one memory image ($0801-$cfff) with everything in its final place; tools/build.py
// packs it with the framework's packer (framework/c64/packer), which unpacks it at startup with the
// screen blanked and jumps to start.
//   $0801-$3fff code and data              $4000 screen, $4400 border HUD sprites, $4800 charset (font 0-63,
//   tiles 64-159, lift scene 160-255), $5000 sprites (then the battle's upper border), $5800 lift scene
//   sprites, $5c00/$6000 title picture
//   $8000-$85ff variables (cleared at startup), $8600 music variables, $8640 border HUD variables,
//   $8700 buffers, $8800 title picture colors
//   $8c00 the network code for Ultimate, RR-Net and WiC64 (one of them is copied to $b000)
//   $a000 multi-player code and the arenas  $b000 network code      $c000 music
// BASIC is off ($01 = $36), so $a000-$bfff is RAM.
.const SCREEN  = $4000
.const CHARSET = $4800
.const SPRDATA = $5000
.const LIFTSPR = $5800          // lift scene sprites (tools/lift_scene.py), up to 16
.const HUDBAR  = $4400          // border HUD (hud.asm, tools/border_hud.py): the lower border, one sprite per mole
.const HUDTOPC = $4600          //   the upper border in solo and co-op (8 sprites)
.const HUDTOPB = $5580          //   the upper border in a battle (4 sprites, after the game's sprites)
.const HUD_TOP_Y = 26           //   upper border sprites (their text in rows 14-20: lines 40-46)
.const HUD_BAR_Y = 253          // lower border sprites
.const IRQ_TOP   = 48
.const IRQ_BAR   = 234
.const IRQ_OPEN  = 248
.const IRQ_UPPER = 290
.const HUD_GREY  = 11           // a mole that is down
.const HUD_TEXT  = 3            // the upper border
.const HUD_HURRY = 2            // the clock in its last ten seconds
.const D011_GAME = $1f          // display on, 25 rows, fine scroll 7
.const SPRPTR  = SCREEN + $3f8
.const COLRAM  = $d800
.const SPR0    = (SPRDATA - $4000) / 64
.const LSPR0   = (LIFTSPR - $4000) / 64

.const PICSCR  = $5c00          // title picture: colors %01/%10
.const PICBMP  = $6000          // title picture: bitmap
.const MAP     = $8000          // 240: type per cell (T_...)
.const UNDER   = $8100          // 240: what lies under the earth
.const FIRET   = $8200          // 240: fire time per cell (0 = no fire)
.const FIREG   = $8300          // 240: which fire tile
.label VARS   = $8400          // game variables (256 bytes)
.label TESTKEYS = $8500         // test tool: key bits (same bits as KEYS) for moles 1-4
.label TESTMODE = $8504         // test tool: 1-3 = pick solo / co-op / battle on the title screen
.label TESTNPL = $8505         // test tool: number of moles for that pick (2-4; tests up to 8)
.label BOMBS  = $8540          // dynamite: 4 arrays of NBOMB bytes
.label PV     = $8580          // per-mole variables: 16 fields of 8 bytes (players.asm)
                                // $8600-$863f: the music player's variables (music.asm)
.label HUDV   = $8640          // the border HUD's variables (hud.asm, $8640-$86bf): not part of the game's state
.const OBJBUF  = $8700          // objects of the level being loaded (OBJ_SIZE bytes)
.const NET_TAIL = $8780         // net.s: net_end's last part (128 bytes, netgame.inc)
.const PICCOL  = $8800          // title picture: color RAM (%11), 1000 bytes
.const NETSRC  = $8c00          // the three network drivers, one after the other
.const EXTRA   = $a000          // multi-player code and arenas
.const NETCODE = $b000          // net.s from the game server (one of the three drivers)
.const YPOS_TOP = 52            // sprite y of row 0 of the mine (screen row 0, fine scroll 7: line 55)

// cell types
.const T_FLOOR  = 0
.const T_ROCK   = 1
.const T_EARTH  = 2
.const T_DYN    = 3
.const T_FIRE   = 4
.const T_EXIT   = 5
.const T_PUDYN  = 6
.const T_PUFIRE = 7
.const T_PUSPD  = 8
.const T_GEM    = 9

.const NPMAX    = 8             // max moles (players)
.const NBOMB    = 16            // max dynamite at once
.const NEN      = 7             // max enemies (they use the sprites the moles leave free)
.const FUSETIME = 140           // fuse, in frames
.const FIRETIME = 26            // how long the fire burns
.const WINS_NEEDED = 3          // battle: rounds needed to win
.const END_GAMEOVER = 1         // reason for net_end: the game is over
.const END_QUIT = 5             //                     a player quit (Q)

// ---- zeropage -----------------------------------------------------------------
.label ZP_PTR  = $10
.label ZP_CPTR = $12
.label ZP_SRC  = $14
.label ZP_DST  = $16
.label CNTLO   = $18
.label CNTHI   = $19
.label TMP     = $1a
.label TMP2    = $1b
.label TMP3    = $1c
.label CELL    = $1d
.label FRAME   = $1e
.label KEYS    = $1f            // bit0 up, 1 down, 2 left, 3 right, 4 fire (1 = pressed)
.label KEYSOLD = $20
.label RND     = $21
.label MTX     = $22            // entity being moved: cell + pixel within the cell
.label MSX     = $23
.label MTY     = $24
.label MSY     = $25
.label MDIR    = $26
.label TCH     = $27
.label TCOL    = $28
.label CUR     = $29
.label STEPK   = $2a
.label RANGE   = $2b
.label DIRI    = $2c
.label FREEM   = $2d
.label EIDX    = $2e
.label TXTCOL  = $2f
.label CELLW   = $30
.label BIDX    = $31
.label WAITN   = $32

// ---- variables ----------------------------------------------------------------
.label PTX      = VARS+0
.label PSX      = VARS+1
.label PTY      = VARS+2
.label PSY      = VARS+3
.label PDIR     = VARS+4
.label PANIM    = VARS+5
.label PSTATE   = VARS+6        // 0 alive, 1 dying, 2 dead
.label PTIMER   = VARS+7
.label PMAXB    = VARS+8
.label PRANGE   = VARS+9
.label PSPEED   = VARS+10
.label LIVES    = VARS+11
.label LEVEL    = VARS+12
.label SCORE    = VARS+13       // 3 bytes BCD, most significant first
.label TOPSCORE = VARS+16       // 3 bytes BCD
.label BACTIVE  = VARS+19
.label ALIVE    = VARS+20
.label EXITOPEN = VARS+21
.label LEVELDONE= VARS+22
.label MUSICON  = VARS+23
.label SFXT     = VARS+26
.label SFXF     = VARS+27
.label SFXD     = VARS+28
.label SFXW     = VARS+29
.label MKEYOLD  = VARS+30
.label TPAGE    = VARS+32       // title: 0 picture, 1 instructions
.label SCRY     = VARS+33       // lift scene: fine scroll 0-7
.label WPAR     = VARS+34       // lift scene: 0 = top half of a tile row, 1 = bottom half
.label SCENET   = VARS+35
.label SCENELEN = VARS+36
.label PCUR     = VARS+37       // mole being moved now (0 Moos, 1 Mies, ...)
.label MODE     = VARS+38       // 0 solo, 1 co-op, 2 battle
.label ROUND    = VARS+39       // battle: round (BCD)
.label RTIME    = VARS+40       // battle: seconds left (BCD)
.label RTFR     = VARS+41       // battle: frames until the next second
.label RWIN     = VARS+42       // battle: round winner (0-7, $ff draw)
.label PLOOP    = VARS+43
.label NALIVE   = VARS+44       // battle: moles still standing
.label ARENA    = VARS+45       // battle: which arena
.label NPL      = VARS+46       // moles in this game (1-8): sprites 0..NPL-1, the enemies use the rest
// VARS+37..46 are part of the network game checksum; what follows differs per C64
.label NETDRV   = VARS+48       // 0 no network, 1 Ultimate, 2 RR-Net, 3 WiC64
.label NETLIVE  = VARS+49       // 1 = the first net_step has run (waitframe may tick)
.label K1       = VARS+50       // input of this C64: mole 1 (joystick 2, W A S D, SPACE)
.label K2       = VARS+51       //                    mole 2 (joystick 1, cursor keys, RETURN)
.label K3       = VARS+52       //                    mole 3 (joystick 3 on a 4-player adapter)
.label K4       = VARS+53       //                    mole 4 (joystick 4)
.label JMASK    = VARS+54       // rows not held down by the joystick in port 1 (1 = free)
.label DTMP     = VARS+55
.label MYSLOT   = VARS+56       // online: the mole of this C64
.label LROW     = VARS+57       // lift scene: next row of the map
.label SIDX     = VARS+58       // sprites_prepare: sprite of the beast
.label PBEST    = VARS+59       // toward_player: the nearest mole
.label NETSTEP  = VARS+60       // online: 1 = get_inputs ran since the last waitframe
.label STARTLV  = VARS+61       // the level the next game starts at (a level code, codes.asm), 0 = level 1
.label KEYPREV  = VARS+62       // getkey: the key that was down the last time
.label CODEN    = VARS+63       // code entry: letters typed

.label BCELL    = BOMBS         // dynamite: cell, fuse, range, owner (mole 0-7)
.label BTIME    = BOMBS+NBOMB
.label BRANGE   = BOMBS+2*NBOMB
.label BOWNER   = BOMBS+3*NBOMB
.label ETYPE    = VARS+$60      // enemies: type 1 beetle, 2 slimer, 3 bat
.label ETX      = VARS+$68
.label ESX      = VARS+$70
.label ETY      = VARS+$78
.label ESY      = VARS+$80
.label EDIR     = VARS+$88      // $ff = stands still
.label ESTATE   = VARS+$90      // 0 gone, 1 alive, 2 vanishing
.label ETIMER   = VARS+$98
.label SPRX     = VARS+$a0      // shadow of the sprite registers
.label SPRXH    = VARS+$a8
.label SPRY     = VARS+$b0
.label SPRP     = VARS+$b8
.label SPRC     = VARS+$c0
.label SPRON    = VARS+$c8
.label LBASEX   = VARS+$d0      // lift scene: x of each sprite before the sway (8 bytes)
.label CODEBUF  = VARS+$d8      // code entry: the letters (CODE_LEN bytes)

.label BORDER   = HUDV+0        // 1 = the border HUD is on (the raster IRQs, hud.asm)
.label IRQST    = HUDV+1        // the next raster IRQ: 0 IRQ_TOP, 1 IRQ_BAR, 2 IRQ_OPEN, 3 IRQ_UPPER
.label HUDOK    = HUDV+2        // 1 = a PAL C64 (pal_check): the border HUD may go on
.label HUDK     = HUDV+3        // hud_step: which mole and which digit
.label HUDTMP   = HUDV+4
.label BARON    = HUDV+5        // the lower border: sprites on, x bit 8
.label BARXH    = HUDV+6
.label TOPON    = HUDV+7        // the upper border: sprites on, x bit 8, number of digits
.label TOPXH    = HUDV+8
.label TOPN     = HUDV+9
.label DSPRXH   = HUDV+10       // the game's sprites for IRQ_TOP: x bit 8, on
.label DSPRON   = HUDV+11
.label BARX     = HUDV+$10      // 8 bytes each: lower border x and color
.label BARC     = HUDV+$18
.label TOPX     = HUDV+$20      // upper border x, sprite pointer, color, group (tools/border_hud.py)
.label TOPP     = HUDV+$28
.label TOPC     = HUDV+$30
.label TOPG     = HUDV+$38
.label TOPSLO   = HUDV+$40      // upper border digits: where, from which byte, how
.label TOPSHI   = HUDV+$48
.label TOPSRC   = HUDV+$50
.label TOPHOW   = HUDV+$58
.label DSPRX    = HUDV+$60      // the game's sprites for IRQ_TOP (sprites_shadow)
.label DSPRY    = HUDV+$68
.label DSPRP    = HUDV+$70
.label DSPRC    = HUDV+$78

// 8 bytes per field, one per mole (X = 0 Moos, 1 Mies, ...); the first 11 in the same order as
// PTX..PSPEED. The game moves one mole at a time: load_player puts its values in PTX..,
// save_player stores them back.
.label P_BASE   = PV
.label P_TX     = P_BASE+0*NPMAX
.label P_SX     = P_BASE+1*NPMAX
.label P_TY     = P_BASE+2*NPMAX
.label P_SY     = P_BASE+3*NPMAX
.label P_DIR    = P_BASE+4*NPMAX
.label P_ANIM   = P_BASE+5*NPMAX
.label P_STATE  = P_BASE+6*NPMAX
.label P_TIMER  = P_BASE+7*NPMAX
.label P_MAXB   = P_BASE+8*NPMAX
.label P_RANGE  = P_BASE+9*NPMAX
.label P_SPEED  = P_BASE+10*NPMAX
.label P_BACT   = P_BASE+11*NPMAX   // -> BACTIVE
.label P_KEYS   = P_BASE+12*NPMAX   // -> KEYS
.label P_KOLD   = P_BASE+13*NPMAX   // -> KEYSOLD
.label P_WINS   = P_BASE+14*NPMAX   // battle: rounds won
.label P_ON     = P_BASE+15*NPMAX   // 1 = playing

.macro Print(col, row, text, color) {
        lda #<text
        sta ZP_SRC
        lda #>text
        sta ZP_SRC+1
        lda #color
        sta TXTCOL
        ldx #col
        ldy #row
        jsr print
}

.macro Copy(src, dst, len) {
        lda #<src
        sta ZP_SRC
        lda #>src
        sta ZP_SRC+1
        lda #<dst
        sta ZP_DST
        lda #>dst
        sta ZP_DST+1
        lda #<len
        sta CNTLO
        lda #>len
        sta CNTHI
        jsr memcpy
}

*= $0801 "Basic"
BasicUpstart(start)
*= $080d "Jumps"
        jmp start               // the game server lobby starts the game with JMP $080d (SYS 2061)
        jmp net_input           // $0810: net.s reads the input of this C64 here (netgame.inc)

// ============================================================================
*= $0813 "Code"
start:
        sei
        cld
        ldx #$ff
        txs
        lda #$7f                // no CIA interrupts: we read keys and joystick ourselves
        sta $dc0d
        sta $dd0d
        lda $dc0d
        lda $dd0d
        lda #0
        sta $d01a
        lda #$0b                // display off until the title picture is ready
        sta $d011
        lda #$36                // BASIC off: $a000-$bfff is RAM
        sta $01
        lda #<nmi               // RESTORE does nothing (the unpacker has used $0200-$03bf)
        sta $0318
        lda #>nmi
        sta $0319
        lda #0
        ldx #$10
!:      sta $00,x               // clear zeropage $10-$4f: in a network game every C64 starts out identical
        inx
        cpx #$50
        bne !-
        tax
!:      sta VARS,x
        sta MAP,x               // field, under the earth, fire: cleared too (the checksum includes them)
        sta UNDER,x
        sta FIRET,x
        sta FIREG,x
        sta TESTKEYS,x          // test bytes, dynamite, moles ($8500-$85ff)
        inx
        bne !-
        ldx #$7f
!:      sta HUDV,x              // the border HUD: off
        dex
        bpl !-
        jsr pal_check
        jsr read_handoff
        lda #1
        sta MUSICON
        lda #$a7
        sta RND
        jsr copy_net
        jsr init_vic
        jsr init_sprites
        jsr init_sid
        jsr music_init
        lda #<irq               // music on a raster interrupt: keeps steady time, even while the game is busy
        sta $0314
        lda #>irq
        sta $0315
        lda #$30
        sta $d012
        lda $d011
        and #$7f
        sta $d011
        lda #1
        sta $d01a
        sta $d019
        cli
        lda NETDRV
        beq !+
        jmp net_begin           // started by the lobby for a network game
!:      jmp title

// ---- handoff block from the lobby ($03c0, see framework/c64/lobby/README.md of the game server) ----
read_handoff:                   // "BL" + driver 1-3 -> NETDRV
.if (NET_AVAILABLE == 1) {
        lda $03c0
        cmp #$42                // "B"
        bne !no+
        lda $03c1
        cmp #$4c                // "L"
        bne !no+
        lda #0                  // block has been read: the next start is a normal one again
        sta $03c0
        lda $03c2
        cmp #4
        bcs !no+
        sta NETDRV
}
!no:    rts

copy_net:                       // the driver named by the lobby to $b000, the block to net_hb
        ldx NETDRV
        beq !done+
        lda NETSRCLO-1,x
        sta ZP_SRC
        lda NETSRCHI-1,x
        sta ZP_SRC+1
        lda NETLENLO-1,x
        sta CNTLO
        lda NETLENHI-1,x
        sta CNTHI
        lda #<NETCODE
        sta ZP_DST
        lda #>NETCODE
        sta ZP_DST+1
        jsr memcpy
        lda #$42                // put "BL" back (we cleared it): net_start checks it
        sta $03c0
        ldx #23
!:      lda $03c0,x
        sta NET_HB,x
        dex
        bpl !-
        lda #0
        sta $03c0
!done:  rts
NETSRCLO: .byte <net_uci_src, <net_rr_src, <net_wic_src
NETSRCHI: .byte >net_uci_src, >net_rr_src, >net_wic_src
NETLENLO: .byte <(net_rr_src - net_uci_src), <(net_wic_src - net_rr_src), <(net_src_end - net_wic_src)
NETLENHI: .byte >(net_rr_src - net_uci_src), >(net_wic_src - net_rr_src), >(net_src_end - net_wic_src)

nmi:    rti

init_vic:
        lda #0
        sta $d020
        sta $d021
        sta $d015
        jsr colors_game
        lda $dd02
        ora #%00000011
        sta $dd02
        lda $dd00
        and #%11111100
        ora #%00000010          // VIC bank 1: $4000-$7fff
        sta $dd00
        lda #$02                // screen $4000, charset $4800
        sta $d018
        lda #$18                // multicolor, 40 columns (the display stays off)
        sta $d016
        rts

colors_game:                    // the colors of the field (the lift scene has its own)
        lda #0
        sta $d021
        lda #CHAR_MC1           // %01
        sta $d022
        lda #CHAR_MC2           // %10
        sta $d023
        lda #SPR_MC1
        sta $d025
        lda #SPR_MC2
        sta $d026
        rts

init_sprites:                   // the font, tiles and sprites are already in place (see the end of this file)
        lda #$ff
        sta $d01c               // all sprites multicolor
        lda #0
        sta $d017
        sta $d01d
        sta $d01b
        sta $d015
        sta SPRON
        rts

init_sid:
        ldx #$18
        lda #0
!:      sta $d400,x
        dex
        bpl !-
        lda #$0a                // voice 1: bass
        sta $d405
        lda #$00
        sta $d406
        lda #$0a                // voice 2: melody
        sta $d40c
        lda #$54
        sta $d40d
        lda #$00
        sta $d409
        lda #$06
        sta $d40a
        lda #$00                // voice 3: effects
        sta $d410
        lda #$08
        sta $d411
        lda #$0f
        sta $d418
        rts

// ---- helpers -----------------------------------------------------------------
memcpy:                         // ZP_SRC -> ZP_DST, CNTHI:CNTLO bytes
        ldy #0
!loop:  lda CNTLO
        ora CNTHI
        beq !done+
        lda (ZP_SRC),y
        sta (ZP_DST),y
        inc ZP_SRC
        bne !+
        inc ZP_SRC+1
!:      inc ZP_DST
        bne !+
        inc ZP_DST+1
!:      lda CNTLO
        bne !+
        dec CNTHI
!:      dec CNTLO
        jmp !loop-
!done:  rts

waitframe:                      // waits for raster line 251 (below the playfield)
!:      lda $d012
        cmp #$fb
        beq !-
!:      lda $d012
        cmp #$fb
        bne !-
        inc FRAME
        lda NETLIVE             // online, a frame without get_inputs since the last one (a
        beq !done+              // pause: text screens, the lift scene, wait_frames): the ticks
        lda NETSTEP             // go on here, so every C64 keeps reading the network (VICE's
        bne !done+              // WiC64 loses what it is not asked for within 30 frames, see
        jsr get_inputs          // net.s) and a pause takes as long everywhere
!done:  lda #0
        sta NETSTEP
        rts

wait_frames:                    // A = number of frames; the music keeps playing
        sta WAITN
!:      jsr waitframe
        jsr sound_tick
        dec WAITN
        bne !-
        rts

rnd:                            // 8-bit LFSR; preserves X and Y
        lda RND
        asl
        bcc !+
        eor #$1d
!:      sta RND
        rts

cellof:                         // X = column, Y = row -> A = cell
        txa
        clc
        adc MUL20,y
        rts

blocked:                        // X = cell -> C=1 if it cannot be entered; preserves X and Y
        lda MAP,x
        cmp #T_ROCK
        beq !yes+
        cmp #T_EARTH
        beq !yes+
        cmp #T_DYN
        beq !yes+
        clc
        rts
!yes:   sec
        rts

nearcell:                       // nearest cell of MTX/MSX/MTY/MSY -> A
        ldx MTX
        lda MSX
        cmp #8
        bcc !+
        inx
!:      ldy MTY
        lda MSY
        cmp #8
        bcc !+
        iny
!:      jmp cellof

clearscreen:
        ldx #0
!:      lda #32
        sta SCREEN,x
        sta SCREEN+$100,x
        sta SCREEN+$200,x
        sta SCREEN+$2e8,x
        lda #1
        sta COLRAM,x
        sta COLRAM+$100,x
        sta COLRAM+$200,x
        sta COLRAM+$2e8,x
        inx
        bne !-
        rts

setptr:                         // X = column, Y = row -> ZP_PTR (screen) and ZP_CPTR (color)
        txa
        clc
        adc ROWLO,y
        sta ZP_PTR
        sta ZP_CPTR
        lda ROWHI,y
        adc #0
        sta ZP_PTR+1
        clc
        adc #>(COLRAM-SCREEN)
        sta ZP_CPTR+1
        rts

print:                          // ZP_SRC = text (ends with $ff), X/Y = column/row, TXTCOL
        jsr setptr
        ldy #0
!:      lda (ZP_SRC),y
        cmp #$ff
        beq !done+
        sta (ZP_PTR),y
        lda TXTCOL
        sta (ZP_CPTR),y
        iny
        bne !-
!done:  rts

print_bcd3:                     // ZP_SRC = 3 BCD bytes, X/Y = column/row, TXTCOL
        jsr setptr
        lda #0
        sta TMP2
        sta TMP
!loop:  ldy TMP2
        lda (ZP_SRC),y
        pha
        lsr
        lsr
        lsr
        lsr
        ora #48
        ldy TMP
        sta (ZP_PTR),y
        lda TXTCOL
        sta (ZP_CPTR),y
        iny
        pla
        and #$0f
        ora #48
        sta (ZP_PTR),y
        lda TXTCOL
        sta (ZP_CPTR),y
        iny
        sty TMP
        inc TMP2
        lda TMP2
        cmp #3
        bne !loop-
        rts

add_lo:                         // A (BCD) added to the lowest two digits; preserves X and Y
        sed
        clc
        adc SCORE+2
        sta SCORE+2
        lda SCORE+1
        adc #0
        sta SCORE+1
        lda SCORE
        adc #0
        sta SCORE
        cld
        rts

add_mid:                        // A (BCD) x 100; preserves X and Y
        sed
        clc
        adc SCORE+1
        sta SCORE+1
        lda SCORE
        adc #0
        sta SCORE
        cld
        rts

update_top:                     // SCORE > TOPSCORE -> copy it
        ldx #0
!:      lda SCORE,x
        cmp TOPSCORE,x
        bcc !done+
        bne !copy+
        inx
        cpx #3
        bne !-
        rts
!copy:  ldx #2
!:      lda SCORE,x
        sta TOPSCORE,x
        dex
        bpl !-
!done:  rts

// ---- input --------------------------------------------------------------------
// Bits: 0 up, 1 down, 2 left, 3 right, 4 fire (1 = pressed).
// K1 (Moos): joystick port 2, W A S D, SPACE.  K2 (Mies): joystick port 1, cursor keys, RETURN.
// K3, K4 (Bram, Saar): joysticks 3 and 4 on a 4-player adapter in the user port (local games of 3-4 moles).
// Solo (MODE 0): everything controls Moos. The joystick in port 1 pulls keyboard rows low:
// we then read no keys in those rows (JMASK), otherwise it would count as W, A or SPACE.
read_controls:
        lda #$ff
        sta $dc00
        lda $dc01               // joystick port 1 (0 = pressed)
        eor #$ff
        and #$1f
        sta K2
        eor #$ff
        sta JMASK
        lda $dc00               // joystick port 2
        eor #$ff
        and #$1f
        sta K1
        lda #%11111101          // column 1: W (row 1), A (row 2), S (row 5), left SHIFT (row 7)
        jsr scan
        sta TMP
        and #%00000010
        beq !+
        lda #1
        jsr k1or
!:      lda TMP
        and #%00000100
        beq !+
        lda #4
        jsr k1or
!:      lda TMP
        and #%00100000
        beq !+
        lda #2
        jsr k1or
!:      lda #%11111011          // column 2: D (row 2)
        jsr scan
        and #%00000100
        beq !+
        lda #8
        jsr k1or
!:      lda #%01111111          // column 7: SPACE (row 4)
        jsr scan
        and #%00010000
        beq !+
        lda #$10
        jsr k1or
!:      lda #%10111111          // column 6: right SHIFT (row 4)
        jsr scan
        and #%00010000
        sta TMP2
        lda TMP
        and #%10000000
        ora TMP2
        sta TMP2                // not 0 = SHIFT pressed
        lda #%11111110          // column 0: CRSR down (row 7), CRSR right (row 2), RETURN (row 1)
        jsr scan
        sta TMP3
        and #%10000000          // CRSR up/down: with SHIFT up
        beq !nocv+
        lda #2
        ldx TMP2
        beq !+
        lda #1
!:      ora K2
        sta K2
!nocv:  lda TMP3
        and #%00000100          // CRSR left/right: with SHIFT left
        beq !noch+
        lda #8
        ldx TMP2
        beq !+
        lda #4
!:      ora K2
        sta K2
!noch:  lda TMP3
        and #%00000010          // RETURN: fire for Mies
        beq !+
        lda K2
        ora #$10
        sta K2
!:      lda #%11101111          // column 4: M (music)
        jsr scan
        and #%00010000
        cmp MKEYOLD
        beq !same+
        sta MKEYOLD
        cmp #0
        beq !same+
        jsr toggle_music
!same:  lda #$ff
        sta $dc00
        lda #0
        sta K3
        sta K4
        lda NETDRV              // online the user port may hold a WiC64: leave it alone
        bne !noad+
        lda NPL
        cmp #3
        bcc !noad+
        lda #$80                // 4-player adapter: PB7 (output) selects the joystick
        sta $dd03
        sta $dd01               // PB7 = 1: joystick 3 on PB0-PB3, fire PB4
        lda $dd01
        eor #$ff
        and #$1f
        sta K3
        lda #0
        sta $dd01               // PB7 = 0: joystick 4 on PB0-PB3, fire PB5
        lda $dd01
        eor #$ff
        sta TMP
        and #$0f
        sta K4
        lda TMP
        and #$20
        lsr
        ora K4
        sta K4
!noad:  ldx #3                  // the test tool's keys
!:      lda K1,x
        ora TESTKEYS,x
        sta K1,x
        dex
        bpl !-
        rts

k1or:   ora K1
        sta K1
        rts

scan:                           // A = column -> A = pressed rows (1 = pressed), without the joystick rows
        sta $dc00
        lda $dc01
        eor #$ff
        and JMASK
        rts

readinput:                      // for the screens in between: KEYS = all controls combined
        lda KEYS
        sta KEYSOLD
        jsr read_controls
        lda K1
        ora K2
        ora K3
        ora K4
        sta KEYS
        rts

net_input:                      // for net.s (via $0810): the input of this C64, like $dc00, plus Q (bit 6)
        jsr read_controls
        lda K1
        ora K2
        eor #$1f                // active low, like the joystick
        and #$1f
        sta TMP
        lda #%01111111          // column 7: Q (row 6) = quit
        sta $dc00
        lda $dc01
        ldx #$ff
        stx $dc00
        and #%01000000
        eor #%01000000
        ora TMP
        rts

// ---- title screen -------------------------------------------------------------
// Alternates the title picture and the instructions until fire/space is pressed.
title:
        jsr sprites_off
        jsr wait_release
!seq:   jsr show_picture
        lda #250
        jsr title_wait
        bcs !go+
        lda #150
        jsr title_wait
        bcs !go+
        jsr show_info
        lda #250
        jsr title_wait
        bcs !go+
        lda #250
        jsr title_wait
        bcs !go+
        jmp !seq-
!go:    jmp choose_players

title_wait:                     // A = frames; C=1 if a choice was made (MODE: 0 solo, 1 co-op, 2 battle); C: codes.asm
        sta WAITN
!loop:  jsr waitframe
        jsr sound_tick
        jsr readinput
        lda TPAGE
        beq !+
        lda FRAME               // instructions: blinking line at the bottom
        lsr
        lsr
        lsr
        and #7
        tax
        lda FLASHCOL,x
        ldx #39
!fl:    sta COLRAM+24*40,x
        dex
        bpl !fl-
!:      ldx TESTMODE            // test tool
        beq !+
        dex
        lda #0
        sta TESTMODE
        jmp !pick+
!:      lda #%11111011          // column 2: C (row 4) = a level code (codes.asm)
        jsr scan
        and #%00010000
        beq !+
        pla                     // leaves title_wait and the title
        pla
        jmp code_title
!:      lda #%01111111          // column 7: 1 (row 0), 2 (row 3)
        jsr scan
        sta TMP
        lda #%11111101          // column 1: 3 (row 0)
        jsr scan
        ldx #$ff
        stx $dc00
        ldx #2
        lsr
        bcs !pick+
        dex
        lda TMP
        and #%00001000
        bne !pick+
        dex
        lda TMP
        lsr
        bcs !pick+
        lda KEYS                // fire or space: solo
        and #$10
        bne !pick+
        dec WAITN
        bne !loop-
        clc
        rts
!pick:  stx MODE
        sec
        rts

show_picture:                   // multicolor bitmap: screen $5c00, bitmap $6000
        jsr waitframe
        lda #$0b                // display off while copying
        sta $d011
        Copy(PICCOL, COLRAM, 1000)
        lda #PIC_BG
        sta $d021
        lda #0
        sta TPAGE
        lda #$78
        sta $d018
        lda #$18
        sta $d016
        jsr waitframe
        lda #$3b
        sta $d011
        rts

show_info:                      // text mode with the instructions and the top score
        jsr waitframe
        lda #$0b
        sta $d011
        jsr colors_game
        Copy(titledata, SCREEN, 1000)
        Copy(titledata+1000, COLRAM, 1000)
        Print(TOP_COL, 23, t_top, 7)
        lda #<TOPSCORE
        sta ZP_SRC
        lda #>TOPSCORE
        sta ZP_SRC+1
        lda #1
        sta TXTCOL
        ldx #TOP_COL+TX_TOP.size()+1
        ldy #23
        jsr print_bcd3
        lda #$02
        sta $d018
        lda #1
        sta TPAGE
        jsr waitframe
        lda #$1b
        sta $d011
        rts

wait_release:                   // waits until fire is released
!:      jsr waitframe
        jsr sound_tick
        jsr readinput
        lda KEYS
        and #$10
        bne !-
        rts

// ---- game flow ----------------------------------------------------------------
newgame:
        lda RND
        eor FRAME
        bne !+
        lda #1
!:      sta RND
        lda #0
        sta SCORE
        sta SCORE+1
        sta SCORE+2
        lda STARTLV             // level 1, or the level of a code (codes.asm): for this game only
        sta LEVEL
        lda #0
        sta STARTLV
        ldx #NPMAX-1            // moles 0..NPL-1 play
!loop:  lda #0
        sta P_SPEED,x
        sta P_WINS,x
        sta P_STATE,x
        sta P_ON,x
        cpx NPL
        bcs !+
        lda #1
        sta P_ON,x
!:      lda #1
        sta P_MAXB,x
        lda #2
        sta P_RANGE,x
        dex
        bpl !loop-
        lda MODE
        cmp #2
        bne !+
        jmp battle_start
!:      lda NPL                 // lives (shared): 1 + 2 per mole, solo 3
        asl
        ora #1
        sta LIVES
        // falls through to level_intro

// ---- lift scene: the moles ride a cage down the shaft ---------------------------------
// The whole shaft scrolls up smoothly (24-row mode + fine scroll); color RAM has one value per column and
// never moves. The cage stays in place and sways gently. Graphics: tools/lift_scene.py (gen_lift.asm).
// Sprites: the cage parts in front of the moles first, then the moles (LM0..LM0+3), then the parts behind.
.var cageParts = List().add(
        List().add(L_CAGE0, LIFT_CAGE0_X, LIFT_CAGE0_Y, LIFT_CAGE0_COL, LIFT_CAGE0_XEXP, LIFT_CAGE0_YEXP, LIFT_CAGE0_MC, LIFT_CAGE0_FRONT),
        List().add(L_CAGE1, LIFT_CAGE1_X, LIFT_CAGE1_Y, LIFT_CAGE1_COL, LIFT_CAGE1_XEXP, LIFT_CAGE1_YEXP, LIFT_CAGE1_MC, LIFT_CAGE1_FRONT),
        List().add(L_CAGE2, LIFT_CAGE2_X, LIFT_CAGE2_Y, LIFT_CAGE2_COL, LIFT_CAGE2_XEXP, LIFT_CAGE2_YEXP, LIFT_CAGE2_MC, LIFT_CAGE2_FRONT))
.var cageFront = List()
.var cageBack = List()
.for (var k = 0; k < LIFT_CAGE_N; k++) {
        .if (cageParts.get(k).get(7) == 1) {
                .eval cageFront.add(cageParts.get(k))
        } else {
                .eval cageBack.add(cageParts.get(k))
        }
}
.const LM0 = cageFront.size()   // sprite of the first mole
.var cageSprites = List()       // [sprite number, part]
.for (var k = 0; k < cageFront.size(); k++) .eval cageSprites.add(List().add(k, cageFront.get(k)))
.for (var k = 0; k < cageBack.size(); k++) .eval cageSprites.add(List().add(LM0 + 4 + k, cageBack.get(k)))
.var cageMask = 0
.var cageXexp = 0
.var cageYexp = 0
.var cageMc = 0
.for (var k = 0; k < cageSprites.size(); k++) {
        .var n = cageSprites.get(k).get(0)
        .var c = cageSprites.get(k).get(1)
        .eval cageMask = cageMask | (1 << n)
        .eval cageXexp = cageXexp | (c.get(4) << n)
        .eval cageYexp = cageYexp | (c.get(5) << n)
        .eval cageMc = cageMc | (c.get(6) << n)
}
.const MOLES_MASK = $0f << LM0
.const LIFT_LEVEL_COL = floor((40 - TX_LEVEL.size() - 2) / 2)   // "LEVEL 3"
.const LIFT_LIVES_COL = floor((40 - TX_LIVES.size() - 2) / 2)   // "LIVES 4"
.errorif LM0 + 4 + cageBack.size() > 8, "the lift scene needs more than 8 sprites"

level_intro:
        lda #150                // new level: long descent
        jmp !+
level_retry:
        lda #50                 // after losing a life: short descent
!:      sta SCENELEN
        jsr sprites_off
        jsr waitframe
        lda #$0b
        sta $d011
        lda #$02                // text mode (we may come from the title picture)
        sta $d018
        lda #LIFT_BG
        sta $d021
        lda #LIFT_MC1
        sta $d022
        lda #LIFT_MC2
        sta $d023
        lda #LIFT_SPR_MC1
        sta $d025
        lda #LIFT_SPR_MC2
        sta $d026
        ldx #39                 // color RAM: one value per column, multicolor
!:      lda lift_colors,x
        ora #8
        .for (var r = 0; r < 25; r++) {
        sta COLRAM+r*40,x
        }
        dex
        bpl !-
        lda #0
        sta LROW
        ldy #0                  // fill the shaft: rows 0..24
!fill:  sty TMP3
        jsr lift_row
        ldy TMP3
        iny
        cpy #25
        bne !fill-
        jsr lift_cable
        // sprites: the cage parts (from gen_lift.asm) and the moles
        ldx #7
!:      lda #0
        sta SPRXH,x
        sta LBASEX,x
        dex
        bpl !-
        .for (var k = 0; k < cageSprites.size(); k++) {
        .var n = cageSprites.get(k).get(0)
        .var c = cageSprites.get(k).get(1)
        lda #LSPR0+c.get(0)
        sta SPRP+n
        lda #c.get(1)
        sta LBASEX+n
        lda #c.get(2)
        sta SPRY+n
        lda #c.get(3)
        sta SPRC+n
        }
        lda NPL                 // mole i: X from the table for NPL moles
        sec
        sbc #1
        asl
        asl
        sta TMP
        ldx #0
!:      txa
        clc
        adc TMP
        tay
        lda LMOLEX,y
        sta LBASEX+LM0,x
        lda #LIFT_MOLE_Y
        sta SPRY+LM0,x
        lda PCOL,x
        sta SPRC+LM0,x
        lda #LSPR0+L_MOLE
        sta SPRP+LM0,x
        inx
        cpx NPL
        bne !-
        ldx NPL
        lda LMOLEON,x
        ora #cageMask
        sta SPRON
        lda #cageXexp | (LIFT_MOLE_XEXP * MOLES_MASK)
        sta $d01d
        lda #cageYexp | (LIFT_MOLE_YEXP * MOLES_MASK)
        sta $d017
        lda #cageMc | MOLES_MASK
        sta $d01c
        jsr scene_frame
        lda #7
        sta SCRY
        lda #$17                // 24 rows, fine scroll 7, display on
        sta $d011
        lda #8                  // rumble of the lift
        jsr sfx
!down:  jsr scene_frame
        jsr scroll2
        dec SCENELEN
        bne !down-
!align: lda SCRY                // coast until the text rows line up again
        cmp #3
        beq !land+
        jsr scene_frame
        jsr scroll1
        jmp !align-
!land:  lda #7                  // thud: the cage stops
        jsr sfx
        jsr lift_panel
        lda #110
        sta SCENELEN
!wait:  jsr scene_frame
        dec SCENELEN
        bne !wait-
        jsr sprites_off
        lda #0
        sta $d017
        sta $d01d
        lda #$ff                // the game's sprites are all multicolor
        sta $d01c
        lda #$0b
        sta $d011
        jmp level_start

scene_frame:                    // one frame of the lift scene: the cage sways gently, the moles blink now and then
        jsr waitframe
        lda FRAME
        lsr
        lsr
        lsr
        and #15
        tax
        lda SWAY,x
        sta TMP
        ldx #7
!:      lda LBASEX,x
        clc
        adc TMP
        sta SPRX,x
        dex
        bpl !-
        ldx #0
!:      lda BLINKT,x            // every mole blinks at its own moment
        clc
        adc FRAME
        and #127
        cmp #6
        lda #LSPR0+L_MOLE
        bcs !open+
        lda #LSPR0+L_MOLE_BLINK
!open:  sta SPRP+LM0,x
        inx
        cpx NPL
        bne !-
        jsr sprites_write
        jmp sound_tick

scroll2:                        // the shaft 2 pixels up
        lda SCRY
        sec
        sbc #2
        jmp scroll_set
scroll1:                        // the shaft 1 pixel up
        lda SCRY
        sec
        sbc #1
scroll_set:
        bpl !+
        clc
        adc #8
        sta SCRY
        ora #$10
        sta $d011
        jsr lift_shift          // still in the lower border: done before the raster reaches the top rows
        ldy #24
        jsr lift_row
        jmp lift_cable
!:      sta SCRY
        ora #$10
        sta $d011
        rts

lift_shift:                     // the screen one character row up, top to bottom (ahead of the raster)
        .for (var r = 0; r < 24; r++) {
        ldx #39
!:      lda SCREEN+(r+1)*40,x
        sta SCREEN+r*40,x
        dex
        bpl !-
        }
        rts

lift_row:                       // Y = screen row: map row LROW goes there; LROW moves on (the map loops)
        ldx #0
        jsr setptr
        ldx LROW
        lda LMAPLO,x
        sta ZP_SRC
        lda LMAPHI,x
        sta ZP_SRC+1
        ldy #39
!:      lda (ZP_SRC),y
        sta (ZP_PTR),y
        dey
        bpl !-
        inx
        cpx #LIFT_H
        bcc !+
        ldx #0
!:      stx LROW
        rts

lift_cable:                     // the cable from the top of the screen down to the cage
        lda #LIFT_CABLE_CHAR
        .for (var r = 0; r < LIFT_CABLE_ROWS; r++) {
        sta SCREEN+r*40+LIFT_CABLE_COL0
        .if (LIFT_CABLE_COL1 != $ff) {
        sta SCREEN+r*40+LIFT_CABLE_COL1
        }
        }
        rts

lift_panel:                     // the framed panel: level, level name, lives
        .for (var r = LIFT_PANEL_Y0; r <= LIFT_PANEL_Y1; r++) {
        .var edge = r == LIFT_PANEL_Y0 || r == LIFT_PANEL_Y1
        lda #(r == LIFT_PANEL_Y0 ? LIFT_PANEL_TL : (r == LIFT_PANEL_Y1 ? LIFT_PANEL_BL : LIFT_PANEL_L))
        sta SCREEN+r*40+LIFT_PANEL_X0
        lda #(r == LIFT_PANEL_Y0 ? LIFT_PANEL_TR : (r == LIFT_PANEL_Y1 ? LIFT_PANEL_BR : LIFT_PANEL_R))
        sta SCREEN+r*40+LIFT_PANEL_X1
        lda #LIFT_PANEL_COL+8
        sta COLRAM+r*40+LIFT_PANEL_X0
        sta COLRAM+r*40+LIFT_PANEL_X1
        ldx #LIFT_PANEL_X1-LIFT_PANEL_X0-1
!:      lda #(r == LIFT_PANEL_Y0 ? LIFT_PANEL_T : (r == LIFT_PANEL_Y1 ? LIFT_PANEL_B : LIFT_PANEL_FILL))
        sta SCREEN+r*40+LIFT_PANEL_X0,x
        lda #(edge ? LIFT_PANEL_COL+8 : LIFT_PANEL_TEXTCOL)
        sta COLRAM+r*40+LIFT_PANEL_X0,x
        dex
        bne !-
        }
        Print(LIFT_LEVEL_COL, LIFT_PANEL_ROW1, t_level, LIFT_PANEL_TEXTCOL)
        lda LEVEL
        clc
        adc #49
        sta SCREEN+LIFT_PANEL_ROW1*40+LIFT_LEVEL_COL+TX_LEVEL.size()+1
        lda #LIFT_PANEL_TEXTCOL
        sta COLRAM+LIFT_PANEL_ROW1*40+LIFT_LEVEL_COL+TX_LEVEL.size()+1
        lda #0                  // level name: 16 characters after the 240 cells
        sta ZP_SRC
        lda #>levels
        clc
        adc LEVEL
        sta ZP_SRC+1
        ldy #240
        ldx #0
!:      lda (ZP_SRC),y
        sta SCREEN+LIFT_PANEL_ROW2*40+12,x
        lda #LIFT_PANEL_TEXTCOL
        sta COLRAM+LIFT_PANEL_ROW2*40+12,x
        iny
        inx
        cpx #16
        bne !-
        Print(LIFT_LIVES_COL, LIFT_PANEL_ROW3, t_lives, LIFT_PANEL_TEXTCOL)
        lda LIVES
        ora #48
        sta SCREEN+LIFT_PANEL_ROW3*40+LIFT_LIVES_COL+TX_LIVES.size()+1
        lda #LIFT_PANEL_TEXTCOL
        sta COLRAM+LIFT_PANEL_ROW3*40+LIFT_LIVES_COL+TX_LIVES.size()+1
        rts

LMAPLO:  .fill LIFT_H, <(lift_map + i*40)
LMAPHI:  .fill LIFT_H, >(lift_map + i*40)
LMOLEX:  .byte LIFT_MOLE_X1_0, 0, 0, 0
         .byte LIFT_MOLE_X2_0, LIFT_MOLE_X2_1, 0, 0
         .byte LIFT_MOLE_X3_0, LIFT_MOLE_X3_1, LIFT_MOLE_X3_2, 0
         .byte LIFT_MOLE_X4_0, LIFT_MOLE_X4_1, LIFT_MOLE_X4_2, LIFT_MOLE_X4_3
LMOLEON: .fill 5, ((1 << i) - 1) << LM0                 // sprites of 0-4 moles
BLINKT:  .byte 0, 64, 32, 96                             // blink moments of the moles

level_start:
        jsr colors_game
        jsr clearscreen
        jsr load_level
        jsr draw_field
        lda #D011_GAME          // display on, 25 rows, fine scroll 7: the mine in the middle (hud.asm)
        sta $d011
        lda #0
        sta LEVELDONE
        jsr sprites_prepare
        jsr hud_init            // the score and the rest in the border
        lda NETDRV              // network: don't wait for the keys of this C64 (both C64s in step)
        bne game
        jsr wait_release

game:
        jsr waitframe
#if RASTERTIME
        lda #2                  // the border shows how much of a frame the game loop takes
        sta $d020
#endif
        jsr sprites_write
        jsr sound_tick
        jsr get_inputs
        jsr players_update
        jsr bombs_update
        jsr fire_update
        jsr enemies_update
        jsr players_collide
        jsr sprites_prepare
        jsr hud_update
#if RASTERTIME
        lda #0
        sta $d020
#endif
        lda MODE
        cmp #2
        bne !+
        jmp battle_check
!:      lda LEVELDONE
        bne level_done
        ldx NPL                 // co-op: every death costs a (shared) life
        dex
!:      lda P_STATE,x
        cmp #2
        beq player_dead
        dex
        bpl !-
        jmp game

level_done:
        lda #6
        jsr sfx
        lda #$10                // 1000 points
        jsr add_mid
        jsr hud_refresh
        lda #100
        jsr wait_frames
        inc LEVEL
        lda LEVEL
        cmp #NUM_LEVELS
        bne !+
        jmp win
!:      jsr code_screen         // the code of the next level (codes.asm)
        jmp level_intro

player_dead:
        dec LIVES
        bne !+
        jmp gameover
!:      jmp level_retry

gameover:
        jsr sprites_off
        jsr clearscreen
        Print(centre(TX_GAMEOVER), 10, t_gameover, 2)
        jsr show_score
        jsr update_top
        lda #200
        jsr wait_frames
        jmp game_end

win:
        jsr sprites_off
        jsr clearscreen
        Print(centre(TX_CONGRATS), 7, t_congrats, 7)
        Print(centre(TX_WIN1), 10, t_win1, 1)
        Print(centre(TX_WIN2), 11, t_win2, 1)
        jsr show_score
        jsr update_top
        lda #250
        jsr wait_frames
        jmp game_end

show_score:
        Print(14, 14, t_score, 3)
        lda #<SCORE
        sta ZP_SRC
        lda #>SCORE
        sta ZP_SRC+1
        lda #1
        sta TXTCOL
        ldx #20
        ldy #14
        jmp print_bcd3

load_level:                     // level LEVEL, or in a battle arena ARENA
        lda #0
        sta ZP_SRC
        sta ZP_DST+1
        lda MODE
        cmp #2
        beq !arena+
        lda #>levels            // field: one page per level
        clc
        adc LEVEL
        sta ZP_SRC+1
        lda LEVEL               // objects: OBJ_SIZE (64) bytes per level
        ldx #6
!:      asl
        rol ZP_DST+1
        dex
        bne !-
        clc
        adc #<levels_obj
        sta ZP_DST
        lda ZP_DST+1
        adc #>levels_obj
        sta ZP_DST+1
        jmp !load+
!arena: lda #>arenas
        clc
        adc ARENA
        sta ZP_SRC+1
        lda ARENA
        ldx #6
!:      asl
        rol ZP_DST+1
        dex
        bne !-
        clc
        adc #<arenas_obj
        sta ZP_DST
        lda ZP_DST+1
        adc #>arenas_obj
        sta ZP_DST+1
!load:  ldy #OBJ_SIZE-1
!:      lda (ZP_DST),y
        sta OBJBUF,y
        dey
        bpl !-
        ldy #0
!:      lda (ZP_SRC),y
        and #$0f
        sta MAP,y
        lda (ZP_SRC),y
        lsr
        lsr
        lsr
        lsr
        sta UNDER,y
        lda #0
        sta FIRET,y
        sta FIREG,y
        iny
        cpy #240
        bne !-
        lda #0
        ldx #NBOMB-1
!:      sta BTIME,x
        dex
        bpl !-
        sta EXITOPEN
        ldx #NPMAX-1            // the moles: start cells from the objects (bytes 32-47)
!loop:  lda #0
        sta P_BACT,x
        sta P_SX,x
        sta P_SY,x
        sta P_ANIM,x
        lda #1
        sta P_DIR,x
        lda P_ON,x              // not playing: gone (state 2)
        eor #1
        asl
        sta P_STATE,x
        txa
        asl
        tay
        lda OBJBUF+32,y
        sta P_TX,x
        lda OBJBUF+33,y
        sta P_TY,x
        dex
        bpl !loop-
        lda #8                  // beasts: as many as the moles leave sprites free
        sec
        sbc NPL
        sta TMP
        lda OBJBUF              // number of beasts in the level
        cmp TMP
        bcc !+
        lda TMP
!:      sta ALIVE
        sta TMP
        ldx #0
        ldy #0
!loop:  cpy #NEN
        beq !done+
        cpy TMP
        bcs !off+
        lda OBJBUF+1,x
        sta ETYPE,y
        lda OBJBUF+2,x
        sta ETX,y
        lda OBJBUF+3,x
        sta ETY,y
        lda #0
        sta ESX,y
        sta ESY,y
        sta ETIMER,y
        lda #1
        sta ESTATE,y
        jsr rnd
        and #3
        sta EDIR,y
        inx
        inx
        inx
        iny
        jmp !loop-
!off:   lda #0
        sta ESTATE,y
        iny
        jmp !loop-
!done:  lda ALIVE
        bne !+
        lda #1
        sta EXITOPEN
!:      rts

draw_field:
        ldx #0
!:      jsr drawcell
        inx
        cpx #240
        bne !-
        rts

// ---- drawing ------------------------------------------------------------------
drawcell:                       // X = cell; preserves X
        stx CELL
        lda MAP,x
        cmp #T_FIRE
        bne !nf+
        ldy FIREG,x
        lda FRAME               // fire flickers: yellow / white
        and #4
        beq !yel+
        lda #8+1
        jmp !have+
!yel:   lda TILECOL,y
        jmp !have+
!nf:    cmp #T_DYN
        bne !nd+
        ldy #G_DYNAMITE_A
        lda FRAME
        and #8
        beq !+
        ldy #G_DYNAMITE_B
!:      lda TILECOL,y
        jmp !have+
!nd:    cmp #T_EXIT
        bne !ne+
        ldy #G_HATCH
        lda EXITOPEN
        beq !+
        lda #8+5                // open: green
        jmp !have+
!:      lda #8+2                // closed: red
        jmp !have+
!ne:    tay
        lda L2G,y
        tay
        lda TILECOL,y
!have:  sta TCOL
        tya
        asl
        asl
        clc
        adc #64
        sta TCH
        lda CELLLO,x
        sta ZP_PTR
        sta ZP_CPTR
        lda CELLHI,x
        ora #>SCREEN
        sta ZP_PTR+1
        lda CELLHI,x
        ora #>COLRAM
        sta ZP_CPTR+1
        ldy #0
        lda TCH
        sta (ZP_PTR),y
        lda TCOL
        sta (ZP_CPTR),y
        iny
        lda TCH
        clc
        adc #1
        sta (ZP_PTR),y
        lda TCOL
        sta (ZP_CPTR),y
        ldy #40
        lda TCH
        clc
        adc #2
        sta (ZP_PTR),y
        lda TCOL
        sta (ZP_CPTR),y
        iny
        lda TCH
        clc
        adc #3
        sta (ZP_PTR),y
        lda TCOL
        sta (ZP_CPTR),y
        ldx CELL
        rts

// ---- movement -----------------------------------------------------------------
// A = direction (0 up, 1 down, 2 left, 3 right) for MTX/MSX/MTY/MSY. C=1 if it moved.
// A figure is always aligned to a row or column. If it is a few pixels off,
// it first slides into line (cornering help), if the cell in the requested direction is free.
move:
        sta MDIR
        cmp #2
        bcc !vert+
        jmp move_h
!vert:  lda MSX
        beq !xal+
        ldy MTY                 // cornering help: which row do we want to enter?
        lda MDIR
        bne !d1+
        dey
        jmp !r1+
!d1:    iny
!r1:    lda MSX
        cmp #8
        bcs !right+
        ldx MTX
        jsr cellof
        tax
        jsr blocked
        bcs !no+
        dec MSX
        sec
        rts
!right: ldx MTX
        inx
        jsr cellof
        tax
        jsr blocked
        bcs !no+
        inc MSX
        lda MSX
        cmp #16
        bne !+
        lda #0
        sta MSX
        inc MTX
!:      sec
        rts
!xal:   lda MSY
        beq !chk+
        lda MDIR                // between two rows: move on freely
        bne !d2+
        dec MSY
        sec
        rts
!d2:    inc MSY
        lda MSY
        cmp #16
        bne !+
        lda #0
        sta MSY
        inc MTY
!:      sec
        rts
!chk:   ldx MTX
        ldy MTY
        lda MDIR
        bne !d3+
        dey
        jsr cellof
        tax
        jsr blocked
        bcs !no+
        dec MTY
        lda #15
        sta MSY
        sec
        rts
!d3:    iny
        jsr cellof
        tax
        jsr blocked
        bcs !no+
        lda #1
        sta MSY
        sec
        rts
!no:    clc
        rts

move_h:
        lda MSY
        beq !yal+
        ldx MTX                 // cornering help: which column do we want to enter?
        lda MDIR
        cmp #3
        beq !r+
        dex
        jmp !c+
!r:     inx
!c:     lda MSY
        cmp #8
        bcs !down+
        ldy MTY
        jsr cellof
        tax
        jsr blocked
        bcs !no+
        dec MSY
        sec
        rts
!down:  ldy MTY
        iny
        jsr cellof
        tax
        jsr blocked
        bcs !no+
        inc MSY
        lda MSY
        cmp #16
        bne !+
        lda #0
        sta MSY
        inc MTY
!:      sec
        rts
!yal:   lda MSX
        beq !chk+
        lda MDIR
        cmp #3
        beq !r2+
        dec MSX
        sec
        rts
!r2:    inc MSX
        lda MSX
        cmp #16
        bne !+
        lda #0
        sta MSX
        inc MTX
!:      sec
        rts
!chk:   ldx MTX
        ldy MTY
        lda MDIR
        cmp #3
        beq !r3+
        dex
        jsr cellof
        tax
        jsr blocked
        bcs !no+
        dec MTX
        lda #15
        sta MSX
        sec
        rts
!r3:    inx
        jsr cellof
        tax
        jsr blocked
        bcs !no+
        lda #1
        sta MSX
        sec
        rts
!no:    clc
        rts

// ---- player -------------------------------------------------------------------
player_update:
        lda PSTATE
        beq !alive+
        cmp #1
        bne !+
        dec PTIMER
        bne !+
        lda #2
        sta PSTATE
!:      rts
!alive: lda PTX
        sta MTX
        lda PSX
        sta MSX
        lda PTY
        sta MTY
        lda PSY
        sta MSY
        lda KEYS
        ldx #0
        lsr
        bcs !dir+
        ldx #1
        lsr
        bcs !dir+
        ldx #2
        lsr
        bcs !dir+
        ldx #3
        lsr
        bcs !dir+
        jmp !nodir+
!dir:   stx PDIR
        jsr pstep
        lda PSPEED
        beq !nodir+
        cmp #2
        beq !two+
        lda FRAME
        and #1
        beq !nodir+
!two:   jsr pstep
!nodir: lda MTX
        sta PTX
        lda MSX
        sta PSX
        lda MTY
        sta PTY
        lda MSY
        sta PSY
        lda KEYS                // fire just pressed: dynamite
        and #$10
        beq !+
        lda KEYSOLD
        and #$10
        bne !+
        jsr place_bomb
!:      jmp player_cell

pstep:  lda PDIR
        jsr move
        bcc !+
        inc PANIM
!:      rts

place_bomb:                     // MTX.. = player
        lda BACTIVE
        cmp PMAXB
        bcs !no+
        jsr nearcell
        tax
        lda MAP,x
        bne !no+                // only on an empty floor
        ldy #0
!:      lda BTIME,y
        beq !found+
        iny
        cpy #NBOMB
        bne !-
!no:    rts
!found: txa
        sta BCELL,y
        lda PCUR
        sta BOWNER,y
        lda #FUSETIME
        sta BTIME,y
        lda PRANGE
        sta BRANGE,y
        lda #T_DYN
        sta MAP,x
        jsr drawcell
        inc BACTIVE
        lda #1
        jmp sfx

player_cell:                    // what lies on the cell of Moos?
        jsr nearcell
        tax
        lda MAP,x
        cmp #T_FIRE
        bne !+
        jmp player_die
!:      cmp #T_PUDYN
        bne !+
        lda PMAXB
        cmp #8
        bcs !take+
        inc PMAXB
        jmp !take+
!:      cmp #T_PUFIRE
        bne !+
        lda PRANGE
        cmp #8
        bcs !take+
        inc PRANGE
        jmp !take+
!:      cmp #T_PUSPD
        bne !+
        lda PSPEED
        cmp #2
        bcs !take+
        inc PSPEED
        jmp !take+
!:      cmp #T_GEM
        bne !+
        lda #$05                // 500 points
        jsr add_mid
        jmp !take2+
!:      cmp #T_EXIT
        bne !done+
        lda EXITOPEN
        beq !done+
        lda #1
        sta LEVELDONE
!done:  rts
!take:  lda #$50                // 50 points
        jsr add_lo
!take2: lda #T_FLOOR
        sta MAP,x
        jsr drawcell
        lda #3
        jmp sfx

player_die:
        lda PSTATE
        bne !+
        lda #1
        sta PSTATE
        lda #90
        sta PTIMER
        lda #4
        jsr sfx
!:      rts

collide:                        // does an enemy touch Moos?
        lda PSTATE
        bne !done+
        ldx #0
!loop:  lda ESTATE,x
        cmp #1
        bne !next+
        lda ETX,x
        sec
        sbc PTX
        clc
        adc #1
        cmp #3
        bcs !next+
        sec
        sbc #1
        asl
        asl
        asl
        asl
        clc
        adc ESX,x
        sec
        sbc PSX
        bpl !+
        eor #$ff
        clc
        adc #1
!:      cmp #11
        bcs !next+
        lda ETY,x
        sec
        sbc PTY
        clc
        adc #1
        cmp #3
        bcs !next+
        sec
        sbc #1
        asl
        asl
        asl
        asl
        clc
        adc ESY,x
        sec
        sbc PSY
        bpl !+
        eor #$ff
        clc
        adc #1
!:      cmp #11
        bcs !next+
        jmp player_die
!next:  inx
        cpx #NEN
        bne !loop-
!done:  rts

// ---- dynamite and fire --------------------------------------------------------
bombs_update:
        ldy #0
!loop:  lda BTIME,y
        beq !next+
        sec
        sbc #1
        sta BTIME,y
        bne !anim+
        sty BIDX
        jsr explode
        ldy BIDX
        jmp !next+
!anim:  lda FRAME
        and #7
        bne !next+
        sty BIDX
        ldx BCELL,y
        jsr drawcell
        ldy BIDX
!next:  iny
        cpy #NBOMB
        bne !loop-
        rts

explode:                        // BIDX = which dynamite
        ldy BIDX
        ldx BOWNER,y            // the owner may place another stick
        dec P_BACT,x
        lda BRANGE,y
        sta RANGE
        lda BCELL,y
        sta CUR
        tax
        lda #T_FLOOR
        sta MAP,x
        lda #G_FIRE_MID
        jsr setfire
        lda #3
        sta DIRI
!dir:   lda CUR
        sta CELLW
        lda #1
        sta STEPK
!step:  ldy DIRI
        lda CELLW
        clc
        adc DELTA,y
        sta CELLW
        tax
        lda MAP,x
        cmp #T_ROCK
        beq !end+
        cmp #T_EARTH
        bne !+
        lda #G_EARTH_BURN
        jsr setfire
        jmp !end+
!:      cmp #T_DYN
        bne !+
        jsr trigger_bomb
        jmp !end+
!:      cmp #T_EXIT
        beq !cont+
        cmp #T_PUDYN
        bcc !floor+
        jsr armgfx              // item: burns up, the fire stops
        jsr setfire
        jmp !end+
!floor: jsr armgfx
        jsr setfire
!cont:  lda STEPK
        cmp RANGE
        bcs !end+
        inc STEPK
        jmp !step-
!end:   dec DIRI
        bmi !done+
        jmp !dir-
!done:  lda #2
        jmp sfx

armgfx:                         // fire tile for step STEPK in direction DIRI -> A; preserves X
        ldy DIRI
        lda STEPK
        cmp RANGE
        bcc !arm+
        lda ENDG,y
        rts
!arm:   lda ARMG,y
        rts

setfire:                        // X = cell, A = fire tile; preserves X
        sta TMP
        lda MAP,x
        cmp #T_FIRE
        bne !new+
        lda FIREG,x             // already burning: becomes a cross (burning earth stays)
        cmp #G_EARTH_BURN
        beq !timer+
        lda #G_FIRE_MID
        sta FIREG,x
        jmp !timer+
!new:   cmp #T_EARTH
        beq !earth+
        lda #0                  // floor or item: nothing lies underneath anymore
        sta UNDER,x
!earth: lda TMP
        sta FIREG,x
        lda #T_FIRE
        sta MAP,x
!timer: lda #FIRETIME
        sta FIRET,x
        jmp drawcell

trigger_bomb:                   // X = cell with dynamite: make it explode shortly
        ldy #0
!loop:  lda BTIME,y
        beq !next+
        txa
        cmp BCELL,y
        bne !next+
        lda BTIME,y
        cmp #4
        bcc !next+
        lda #3
        sta BTIME,y
!next:  iny
        cpy #NBOMB
        bne !loop-
        rts

fire_update:
        ldx #0
!loop:  lda FIRET,x
        beq !next+
        dec FIRET,x
        bne !burn+
        lda UNDER,x             // fire out: what lay underneath reappears
        sta MAP,x
        lda #0
        sta UNDER,x
        jsr drawcell
        jmp !next+
!burn:  lda FRAME
        and #3
        bne !next+
        jsr drawcell
!next:  inx
        cpx #240
        bne !loop-
        rts

open_exit:
        lda #1
        sta EXITOPEN
        ldx #0
!loop:  lda MAP,x
        cmp #T_EXIT
        bne !+
        jsr drawcell
!:      inx
        cpx #240
        bne !loop-
        lda #5
        jmp sfx

// ---- enemies ------------------------------------------------------------------
enemies_update:
        ldx #0
!loop:  stx EIDX
        lda ESTATE,x
        beq !next+
        cmp #2
        bne !alive+
        dec ETIMER,x            // vanishing
        bne !next+
        lda #0
        sta ESTATE,x
        dec ALIVE
        bne !next+
        jsr open_exit
        jmp !next+
!alive: jsr enemy_step
!next:  ldx EIDX
        inx
        cpx #NEN
        bne !loop-
        rts

enemy_step:                     // EIDX = which enemy
        ldx EIDX
        lda ETX,x
        sta MTX
        lda ESX,x
        sta MSX
        lda ETY,x
        sta MTY
        lda ESY,x
        sta MSY
        lda ETYPE,x
        cmp #3                  // bat: every frame; the others every other frame
        beq !go+
        lda FRAME
        and #1
        beq !check+
!go:    lda MSX
        ora MSY
        bne !move+
        jsr enemy_think
!move:  ldx EIDX
        lda EDIR,x
        bmi !back+
        jsr move
!back:  ldx EIDX
        lda MTX
        sta ETX,x
        lda MSX
        sta ESX,x
        lda MTY
        sta ETY,x
        lda MSY
        sta ESY,x
!check: jsr nearcell
        tax
        lda MAP,x
        cmp #T_FIRE
        bne !+
        jmp enemy_die
!:      rts

enemy_think:                    // enemy is aligned on a cell: pick a direction
        ldx MTX
        ldy MTY
        jsr cellof
        sta CUR
        lda #0
        sta FREEM
        ldy #3
!dl:    lda CUR
        clc
        adc DELTA,y
        tax
        jsr blocked
        rol FREEM               // bit d = 1: direction d is blocked
        dey
        bpl !dl-
        lda FREEM
        eor #$0f
        and #$0f
        sta FREEM
        bne !+
        ldx EIDX                // completely enclosed: stand still
        lda #$ff
        sta EDIR,x
        rts
!:      ldx EIDX
        lda EDIR,x              // don't turn back, except in a dead end
        bmi !rev+
        and #3
        eor #1
        tay
        lda BIT,y
        eor #$ff
        and FREEM
        bne !+
!rev:   lda FREEM
!:      sta TMP
        lda ETYPE,x             // slimer: half of the time toward Moos
        cmp #2
        bne !rand+
        jsr rnd
        bmi !rand+
        jsr toward_player
        tay
        lda BIT,y
        and TMP
        beq !rand+
        tya
        sta EDIR,x
        rts
!rand:  lda EDIR,x              // straight on if possible (3 out of 4 times)
        bmi !pick+
        tay
        lda BIT,y
        and TMP
        beq !pick+
        jsr rnd
        and #3
        bne !keep+
!pick:  jsr rnd
        and #3
        tay
        lda BIT,y
        and TMP
        beq !pick-
        tya
        sta EDIR,x
!keep:  rts

toward_player:                  // X = enemy -> A = direction toward the nearest mole still alive
        lda #$ff
        sta DTMP                // nearest distance so far
        lda #0
        sta PBEST
        ldy NPL
        dey
!:      lda P_STATE,y
        bne !next+
        jsr pdist
        cmp DTMP
        beq !+                  // on a tie the mole with the lowest number
        bcs !next+
!:      sta DTMP
        sty PBEST
!next:  dey
        bpl !-
        ldy PBEST
        lda P_TX,y
        sec
        sbc ETX,x
        sta TMP2
        bpl !+
        eor #$ff
        clc
        adc #1
!:      sta TMP3
        lda P_TY,y
        sec
        sbc ETY,x
        pha
        bpl !+
        eor #$ff
        clc
        adc #1
!:      cmp TMP3
        pla
        bcs !vert+
        lda TMP2
        bmi !l+
        lda #3
        rts
!l:     lda #2
        rts
!vert:  bmi !u+
        lda #1
        rts
!u:     lda #0
        rts

pdist:                          // X = enemy, Y = mole -> A = distance in cells (dx + dy); preserves X and Y
        lda P_TX,y
        sec
        sbc ETX,x
        bpl !+
        eor #$ff
        clc
        adc #1
!:      sta TMP2
        lda P_TY,y
        sec
        sbc ETY,x
        bpl !+
        eor #$ff
        clc
        adc #1
!:      clc
        adc TMP2
        rts

enemy_die:
        ldx EIDX
        lda #2
        sta ESTATE,x
        lda #40
        sta ETIMER,x
        ldy ETYPE,x
        lda EPOINTS,y
        jsr add_mid
        lda #7
        jmp sfx

// ---- sprites ------------------------------------------------------------------
sprites_off:
        lda #0
        sta BORDER              // the border HUD off first (its raster IRQs leave the sprites alone)
        sta $d015
        sta SPRON
        rts

sprites_prepare:                // mole i = sprite i, the beasts use sprites NPL..7
        lda #0
        sta SPRON
        ldx NPL
        dex
!:      stx PLOOP
        txa
        tay
        jsr player_sprite
        ldx PLOOP
        dex
        bpl !-
        ldx #0
!loop:  txa
        clc
        adc NPL
        cmp #8
        bcc !+
        rts
!:      sta SIDX
        lda ESTATE,x
        bne !+
        jmp !next+
!:      ldy ETX,x
        lda XLO,y
        clc
        adc ESX,x
        sta TMP
        lda XHI,y
        adc #0
        sta TMP2
        ldy ETY,x
        lda YPOS,y
        clc
        adc ESY,x
        ldy SIDX
        sta SPRY,y
        lda TMP
        sta SPRX,y
        lda TMP2
        sta SPRXH,y
        ldy ETYPE,x
        lda ECOL,y
        sta TMP3
        lda ESTATE,x
        cmp #2
        beq !poof+
        lda FRAME
        cpy #3
        beq !fast+
        lsr
!fast:  lsr
        lsr
        lsr
        and #1
        clc
        adc ESHAPE,y
        jmp !set+
!poof:  lda ETIMER,x
        lsr
        lsr
        lsr
        and #1
        clc
        adc #S_POOF_A
!set:   clc
        adc #SPR0
        ldy SIDX
        sta SPRP,y
        lda TMP3
        sta SPRC,y
        lda BIT,y
        ora SPRON
        sta SPRON
!next:  inx
        cpx #NEN
        beq !+
        jmp !loop-
!:      rts

player_sprite:                  // X = mole, Y = sprite
        stx TMP2
        lda P_TX,x
        tax
        lda XLO,x
        ldx TMP2
        clc
        adc P_SX,x
        sta SPRX,y
        lda P_TX,x
        tax
        lda XHI,x
        adc #0
        sta SPRXH,y
        ldx TMP2
        lda P_TY,x
        tax
        lda YPOS,x
        ldx TMP2
        clc
        adc P_SY,x
        sta SPRY,y
        lda PCOL,x
        sta SPRC,y
        lda P_STATE,x
        beq !alive+
        cmp #2
        beq !gone+
        lda FRAME
        lsr
        lsr
        lsr
        and #1
        clc
        adc #S_MOOS_DEAD_A
        jmp !shape+
!alive: lda P_DIR,x
        tax
        lda PSHAPE,x
        sta TMP
        ldx TMP2
        lda P_ANIM,x
        lsr
        lsr
        lsr
        and #1
        clc
        adc TMP
!shape: clc
        adc #SPR0
        sta SPRP,y
        lda BIT,y
        ora SPRON
        sta SPRON
!gone:  rts

sprites_write:                  // shadow -> VIC (just after the raster line)
        lda BORDER
        beq !+
        jmp sprites_shadow      // the border HUD is on: IRQ_TOP writes them (hud.asm)
!:      lda #0
        sta TMP
        ldx #0
        ldy #0
!loop:  lda SPRX,x
        sta $d000,y
        lda SPRY,x
        sta $d001,y
        lda SPRP,x
        sta SPRPTR,x
        lda SPRC,x
        sta $d027,x
        lda SPRXH,x
        beq !+
        lda TMP
        ora BIT,x
        sta TMP
!:      iny
        iny
        inx
        cpx #8
        bne !loop-
        lda TMP
        sta $d010
        lda SPRON
        sta $d015
        rts

// ---- sound --------------------------------------------------------------------
sound_tick:                     // every frame from the game; the music itself runs in the interrupt
        jmp sfx_tick

toggle_music:                   // M: music off, or restart from the beginning
        lda MUSICON
        eor #1
        beq !+
        sei
        jsr music_init
        lda #1
        sta MUSICON
        cli
        rts
!:      sta MUSICON
        sta $d404
        sta $d40b
        lda SFXT
        bne !+
        sta $d412
!:      rts

sfx:                            // A = effect 1..8 on voice 3
        tax
        lda SFX_T,x             // first: from now on the music leaves voice 3 alone
        sta SFXT
        lda #0
        sta $d412
        lda SFX_AD,x
        sta $d413
        lda SFX_SR,x
        sta $d414
        lda SFX_F,x
        sta SFXF
        sta $d40f
        lda #0
        sta $d40e
        lda SFX_D,x
        sta SFXD
        lda SFX_W,x
        sta SFXW
        ora #1
        sta $d412
        rts

sfx_tick:
        lda SFXT
        beq !done+
        cmp #1
        beq !off+
        dec SFXT
        lda SFXF
        clc
        adc SFXD
        sta SFXF
        sta $d40f
        rts
!off:   lda SFXW                // close the gate before the music gets voice 3 back
        sta $d412
        dec SFXT
!done:  rts

//                 -   drop boom  take die   open done  enemy lift
SFX_W:  .byte 0,  $41, $81, $11, $21, $41, $11, $81, $81
SFX_AD: .byte 0,  $00, $0a, $00, $0a, $00, $00, $06, $00
SFX_SR: .byte 0,  $a0, $00, $a0, $00, $c0, $c0, $00, $70
SFX_F:  .byte 0,  $28, $20, $20, $30, $10, $14, $50, $03
SFX_D:  .byte 0,  $fd, $ff, $04, $ff, $03, $02, $fc, $00
SFX_T:  .byte 0,  6,   44,  14,  48,  22,  50,  14,  200

// ---- tables -------------------------------------------------------------------
MUL20:  .fill 12, i*20
XLO:    .fill 20, <(24 + i*16)
XHI:    .fill 20, >(24 + i*16)
YPOS:   .fill 12, YPOS_TOP + i*16
DELTA:  .byte 256-20, 20, 255, 1                // up, down, left, right
BIT:    .byte 1, 2, 4, 8, 16, 32, 64, 128
ARMG:   .byte G_FIRE_V, G_FIRE_V, G_FIRE_H, G_FIRE_H
ENDG:   .byte G_FIRE_U, G_FIRE_D, G_FIRE_L, G_FIRE_R
L2G:    .byte G_FLOOR, G_GRANITE, G_EARTH, G_DYNAMITE_A, G_FIRE_MID, G_HATCH
        .byte G_EXTRA_DYNAMITE, G_FLAME, G_BOOT, G_GEM
PSHAPE: .byte S_MOOS_UP_A, S_MOOS_DOWN_A, S_MOOS_LEFT_A, S_MOOS_RIGHT_A
// the moles: fur (sprite color) and the text color for names (0-7: the font is hires)
//              MOOS MIES BRAM SAAR JOOP FIEN KEES LOT
PCOL:    .byte  12,  2,   14,  13,  8,   3,   4,   1
PCOLTXT: .byte  1,   2,   6,   5,   7,   3,   4,   1
NAMELO:  .byte <t_name0, <t_name1, <t_name2, <t_name3, <t_name4, <t_name5, <t_name6, <t_name7
NAMEHI:  .byte >t_name0, >t_name1, >t_name2, >t_name3, >t_name4, >t_name5, >t_name6, >t_name7
ESHAPE: .byte 0, S_BEETLE_A, S_SLIMER_A, S_BAT_A
ECOL:   .byte 0, 4, 5, 14
EPOINTS:.byte 0, $01, $02, $04
FLASHCOL: .byte 1, 3, 7, 1, 3, 7, 5, 3
SWAY:   .byte 0, 0, 1, 1, 2, 2, 2, 1, 1, 0, 0, $ff, $ff, $fe, $ff, $ff   // sway of the cage
CELLLO: .fill 240, <(80*floor(i/20) + 2*(i - 20*floor(i/20)))     // the mine: screen rows 0-23
CELLHI: .fill 240, >(80*floor(i/20) + 2*(i - 20*floor(i/20)))
ROWLO:  .fill 25, <(SCREEN + i*40)
ROWHI:  .fill 25, >(SCREEN + i*40)

// ---- texts (src/texts.asm) ----------------------------------------------------------
t_level:      .text TX_LEVEL
              .byte $ff
t_lives:      .text TX_LIVES
              .byte $ff
t_score:      .text TX_SCORE
              .byte $ff
t_gameover:   .text TX_GAMEOVER
              .byte $ff
t_congrats:   .text TX_CONGRATS
              .byte $ff
t_win1:       .text TX_WIN1
              .byte $ff
t_win2:       .text TX_WIN2
              .byte $ff
t_top:        .text TX_TOP
              .byte $ff
t_name0:      .text NAME0
              .byte $ff
t_name1:      .text NAME1
              .byte $ff
t_name2:      .text NAME2
              .byte $ff
t_name3:      .text NAME3
              .byte $ff
t_name4:      .text NAME4
              .byte $ff
t_name5:      .text NAME5
              .byte $ff
t_name6:      .text NAME6
              .byte $ff
t_name7:      .text NAME7
              .byte $ff

#import "hud.asm"

// ---- data ---------------------------------------------------------------------
TILECOL:    .import binary "tile_colors.bin"
titledata:  .import binary "title.bin"
            .align $100
levels:     .import binary "levels.bin"
levels_obj: .import binary "levels_obj.bin"
lift_map:   .import binary "lift_map.bin"       // the lift scene (tools/lift_scene.py)
lift_colors:.import binary "lift_colors.bin"
code_end:
.errorif code_end > SCREEN, "code and data run into VIC bank 1"

// ---- VIC bank 1 ($4000-$7fff) --------------------------------------------------
*= HUDBAR "Border HUD: the moles"
            .import binary "hud_bar.bin"        // tools/border_hud.py: 8 sprites
*= HUDTOPC "Border HUD: upper border"
            .import binary "hud_top_coop.bin"   // 8 sprites
hud_top_end:
.errorif hud_top_end > CHARSET, "the border HUD runs into the font"
*= CHARSET "Font"
            .import binary "font.bin"           // screen codes 0-63
*= CHARSET+64*8 "Tiles"
            .import binary "tiles.bin"          // screen codes 64-159
tiles_end:
.errorif tiles_end > CHARSET+160*8, "the tiles run into the lift scene characters"
*= CHARSET+160*8 "Lift characters"
            .import binary "lift_chars.bin"     // screen codes 160-255
lift_chars_end:
.errorif lift_chars_end > CHARSET+$800, "too many lift scene characters"
*= SPRDATA "Sprites"
            .import binary "sprites.bin"
sprites_end:
.errorif sprites_end > HUDTOPB, "too many sprites (the battle's upper border follows them)"
*= HUDTOPB "Border HUD: upper border, battle"
            .import binary "hud_top_battle.bin" // 4 sprites
hud_topb_end:
.errorif hud_topb_end > LIFTSPR, "the battle's upper border runs into the lift scene sprites"
*= LIFTSPR "Lift sprites"
            .import binary "lift_sprites.bin"
lift_sprites_end:
.errorif lift_sprites_end > PICSCR, "too many lift scene sprites"
*= PICSCR "Title picture screen"
            .import binary "title_picture.bin", 8000, 1000
*= PICBMP "Title picture bitmap"
            .import binary "title_picture.bin", 0, 8000

// ---- $8000-$8bff: variables (cleared at startup), buffers, title picture colors ----
*= PICCOL "Title picture colors"
            .import binary "title_picture.bin", 9000, 1000

// ---- $8c00: net.s from the game server, one per driver (tools/build.py); copy_net puts one at $b000 ----
*= NETSRC "Network drivers"
net_uci_src: .import binary "net_uci.bin"
net_rr_src:  .import binary "net_rr.bin"
net_wic_src: .import binary "net_wic.bin"
net_src_end:
.errorif net_src_end > EXTRA, "the network drivers run into $a000"

// ---- $a000: multi-player code and the arenas (BASIC is off) ----
*= EXTRA "Players"
arenas:     .import binary "arenas.bin"        // one page per arena, like the levels
arenas_obj: .import binary "arenas_obj.bin"
#import "players.asm"
#import "codes.asm"
extra_end:
.errorif extra_end > NETCODE, "the multi-player code runs into the network code ($b000)"

// ---- $c000: the music ----
*= $c000 "Music"
#import "music.asm"
#import "gen_song.asm"
music_end:
.errorif music_end > $d000, "the music does not fit in $c000-$cfff"
.print "code up to $" + toHexString(code_end) + ", multi-player code up to $" + toHexString(extra_end) + ", music up to $" + toHexString(music_end)
