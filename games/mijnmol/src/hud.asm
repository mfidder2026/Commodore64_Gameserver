// hud.asm — the border HUD: during play the screen shows only the mine, everything else is in the border.
//
// The mine fills screen rows 0-23 with fine scroll 7 (lines 55-246). Four raster IRQs a frame (irq):
//   IRQ_TOP   (line 48)  the game's sprites back (DSPR..., filled by sprites_write) and the music
//   IRQ_BAR   (line 234) the field's sprites are done (they end by line 232): the sprites move into the
//                        lower border, one per mole (HUDBAR, lines 253-273)
//   IRQ_OPEN  (line 248) 24 rows until line 251: the VIC does not close the border, so it stays open
//                        down to the bottom of this frame and from the top of the next one
//   IRQ_UPPER (line 290) 25 rows again; the sprites move into the upper border (HUDTOPC or HUDTOPB,
//                        lines 26-46). Not before line 256 + HUD_TOP_Y: the VIC compares the sprite Y
//                        with the low 8 bits of the raster line, so earlier they would show up here too.
// With BORDER = 0 (title, lift scene, text screens) only IRQ_TOP plays the music, as before.
// The sprites hold their words (tools/border_hud.py); the game draws the numbers, bomb, flame and dots
// into them: hud_update does one mole and one digit a frame, hud_refresh all of them.
// The HUD only reads the game's variables: it plays no part in what the game decides (lockstep).

// (its constants: src/mijnmol.asm, after HUDBAR)
.errorif IRQ_UPPER < 256 + HUD_TOP_Y + 1, "IRQ_UPPER: the upper border sprites would show up in the lower border"
.errorif YPOS_TOP + 16 < IRQ_TOP + 12, "IRQ_TOP: too late for a sprite in row 1 of the mine (row 0 is granite)"
.errorif YPOS_TOP + 16*10 + 21 > IRQ_BAR, "IRQ_BAR: a sprite in row 10 of the mine is not done yet (row 11 is granite)"

irq:                            // via the KERNAL ($0314); $ea81 restores the registers
        lda #1
        sta $d019
        lda IRQST
        bne !+
        jmp irq_top
!:      cmp #1
        bne !+
        jmp irq_bar
!:      cmp #2
        bne irq_upper
        jmp irq_open

irq_upper:                      // 3: 25 rows again, the upper border's sprites
        lda $d011
        and #$7f                // (IRQ_TOP lies below line 256)
        ora #$08
        sta $d011
        lda #IRQ_TOP
        sta $d012
        lda #0
        sta IRQST
        lda BORDER
        bne !+
        jmp $ea81
!:      .for (var i = 0; i < 8; i++) {
        lda TOPX+i
        sta $d000+2*i
        lda #HUD_TOP_Y
        sta $d001+2*i
        lda TOPP+i
        sta SPRPTR+i
        lda TOPC+i
        sta $d027+i
        }
        lda TOPXH
        sta $d010
        lda TOPON
        sta $d015
        jmp $ea81

irq_bar:                        // 1: the lower border's sprites, hires
        lda BORDER
        bne !+
        jmp irq_reset
!:
        .for (var i = 0; i < 8; i++) {
        lda BARX+i
        sta $d000+2*i
        lda #HUD_BAR_Y
        sta $d001+2*i
        lda #(HUDBAR - $4000) / 64 + i
        sta SPRPTR+i
        lda BARC+i
        sta $d027+i
        }
        lda BARXH
        sta $d010
        lda #0
        sta $d01c
        lda BARON
        sta $d015
        lda #IRQ_OPEN
        sta $d012
        lda #2
        sta IRQST
        jmp $ea81

irq_open:                       // 2: 24 rows between line 247 and 251
        lda BORDER
        beq irq_reset
        lda $d011
        and #$77
        ora #$80                // (IRQ_UPPER lies past line 255: bit 8 of the compare)
        sta $d011
        lda #<IRQ_UPPER
        sta $d012
        lda #3
        sta IRQST
        jmp $ea81

irq_reset:                      // the border HUD went off: only IRQ_TOP from now on
        lda $d011
        and #$7f
        ora #$08
        sta $d011
        lda #IRQ_TOP
        sta $d012
        lda #0
        sta IRQST
        jmp $ea81

irq_top:                        // 0: the game's sprites, the music
        lda BORDER
        bne !+
        jmp !music+
!:
        .for (var i = 0; i < 8; i++) {
        lda DSPRX+i
        sta $d000+2*i
        lda DSPRY+i
        sta $d001+2*i
        lda DSPRP+i
        sta SPRPTR+i
        lda DSPRC+i
        sta $d027+i
        }
        lda DSPRXH
        sta $d010
        lda #$ff                // the game's sprites are multicolor
        sta $d01c
        lda DSPRON
        sta $d015
        lda #IRQ_BAR
        sta $d012
        lda #1
        sta IRQST
!music: jsr music_tick
        jmp $ea81

pal_check:                      // with interrupts off: HUDOK = 1 on a PAL C64 (312 lines). With fewer
!:      lda $d012               // lines (NTSC) IRQ_UPPER would never come: no border HUD there.
!:      cmp $d012
        beq !-
        bmi !--                 // A = the last line before the raster starts again (low 8 bits)
        ldx #0
        cmp #$20
        bcc !+
        inx
!:      stx HUDOK
        rts

// ---- the HUD itself -------------------------------------------------------------------
hud_init:                       // the start of a level or round, after sprites_prepare: the border HUD on
        lda HUDOK
        bne !+
        rts
!:      ldx NPL                 // the lower border: NPL sprites, 40 pixels apart, centred
        lda HUDBARON-1,x
        sta BARON
        lda HUDBARXH-1,x
        sta BARXH
        txa
        asl
        asl
        asl
        tay
        ldx #0
!:      lda HUDBARX-8,y
        sta BARX,x
        iny
        inx
        cpx #8
        bne !-
        ldx #0                  // the upper border: solo and co-op, or a battle
        ldy #0
        lda MODE
        cmp #2
        bne !+
        inx
        ldy #8
!:      lda HUDT_XH,x
        sta TOPXH
        lda HUDT_ON,x
        sta TOPON
        lda HUDT_DIGITS,x
        sta TOPN
        ldx #0
!:      lda HUDT_X,y
        sta TOPX,x
        lda HUDT_P,y
        sta TOPP,x
        lda HUDT_GROUP,y
        sta TOPG,x
        lda HUDT_SLO,y
        sta TOPSLO,x
        lda HUDT_SHI,y
        sta TOPSHI,x
        lda HUDT_SRC,y
        sta TOPSRC,x
        lda HUDT_HOW,y
        sta TOPHOW,x
        iny
        inx
        cpx #8
        bne !-
        lda MODE                // the dots: a battle only (the sprites keep them from an earlier battle)
        cmp #2
        beq !dots+
        ldx #7
!mole:  lda HUDBARLO,x
        sta ZP_DST
        lda HUDBARHI,x
        sta ZP_DST+1
        lda #0
        ldy #HUD_BAR_DOTS
!:      sta (ZP_DST),y
        iny
        cpy #HUD_BAR_DOTS+15
        bne !-
        dex
        bpl !mole-
!dots:  jsr hud_refresh
        jsr sprites_shadow      // the game's sprites for IRQ_TOP, then the HUD on
        lda #1
        sta BORDER
        rts

hud_refresh:                    // every mole and every digit now
        lda #0
!:      jsr hud_step
        ldx HUDK
        inx
        txa
        cpx #8
        bne !-
        rts

hud_update:                     // every frame: one mole, one digit, the colors
        lda FRAME
        and #7
hud_step:                       // A = which mole and which digit (0-7)
        sta HUDK
        cmp NPL
        bcs !+
        tax
        jsr hud_mole
!:      ldx HUDK
        cpx TOPN
        bcs hud_colors
        jsr hud_digit
        // falls through

hud_colors:                     // the moles' colors (grey when down); the clock red at the end of a round
        ldx NPL
        dex
!:      lda P_STATE,x
        bne !grey+
        lda PCOL,x
        bne !set+               // (no mole is black)
!grey:  lda #HUD_GREY
!set:   sta BARC,x
        dex
        bpl !-
        lda #HUD_TEXT           // group 1 of a battle: the clock
        ldx MODE
        cpx #2
        bne !+
        ldx RTIME
        cpx #$10
        bcs !+
        lda #HUD_HURRY
!:      sta HUDTMP
        ldx #7
!loop:  lda #HUD_TEXT
        ldy TOPG,x
        dey
        bne !+
        lda HUDTMP
!:      sta TOPC,x
        dex
        bpl !loop-
        rts

hud_mole:                       // X = mole: its sticks, its fire and (battle) its dots
        lda HUDBARLO,x
        sta ZP_DST
        lda HUDBARHI,x
        sta ZP_DST+1
        lda P_RANGE,x
        jsr hud_times7          // -> X = 7 * min(A, 9)
        stx HUDTMP
        ldx HUDK
        lda P_MAXB,x
        jsr hud_times7
        ldy #HUD_BAR_INFO       // bytes 0 and 1: the bomb, the sticks, the left of the flame
!:      lda hud_info0,x
        sta (ZP_DST),y
        iny
        lda hud_info1,x
        sta (ZP_DST),y
        iny
        iny
        inx
        cpy #HUD_BAR_INFO+21
        bne !-
        ldx HUDTMP
        ldy #HUD_BAR_INFO+2     // byte 2: the rest of the flame and the fire
!:      lda hud_info2,x
        sta (ZP_DST),y
        iny
        iny
        iny
        inx
        cpy #HUD_BAR_INFO+23
        bne !-
        lda MODE
        cmp #2
        bne !done+
        ldx HUDK
        lda P_WINS,x
        cmp #WINS_NEEDED+1
        bcc !+
        lda #WINS_NEEDED
!:      tax
        lda MUL15,x
        tax
        ldy #HUD_BAR_DOTS
!:      lda hud_dots,x
        sta (ZP_DST),y
        inx
        iny
        cpy #HUD_BAR_DOTS+15
        bne !-
!done:  rts

hud_times7:                     // A = a value -> X = 7 * min(A, 9)
        cmp #10
        bcc !+
        lda #9
!:      tax
        lda MUL7,x
        tax
        rts

hud_digit:                      // X = a digit of the upper border: draw it into its sprite
        lda TOPSLO,x
        sta ZP_DST
        lda TOPSHI,x
        sta ZP_DST+1
        ldy TOPSRC,x
        lda HUDSRCLO,y
        sta hud_src+1
        lda HUDSRCHI,y
        sta hud_src+2
hud_src: lda $ffff
        ldy TOPHOW,x
        beq !high+
        dey
        beq !low+
        dey
        bne !have+              // 3: the byte itself
        clc                     // 2: the byte + 1 (LEVEL counts from 0)
        adc #1
        jmp !have+
!high:  lsr
        lsr
        lsr
        lsr
        jmp !have+
!low:   and #$0f
!have:  cmp #10
        bcc !+
        lda #9
!:      tax
        lda MUL7,x
        tax
        ldy #0
!:      lda hud_digits,x
        sta (ZP_DST),y
        inx
        iny
        iny
        iny
        cpy #21
        bne !-
        rts

sprites_shadow:                 // the border HUD is on: the game's sprites go to IRQ_TOP's shadow
        lda #0
        sta TMP
        ldx #7
!loop:  lda SPRX,x
        sta DSPRX,x
        lda SPRY,x
        sta DSPRY,x
        lda SPRP,x
        sta DSPRP,x
        lda SPRC,x
        sta DSPRC,x
        lda SPRXH,x
        beq !+
        lda TMP
        ora BIT,x
        sta TMP
!:      dex
        bpl !loop-
        lda TMP
        sta DSPRXH
        lda SPRON
        sta DSPRON
        rts

// ---- tables -----------------------------------------------------------------------------
.function hud_mask(xs, n) {     // bit i: sprite i lies right of x = 255
        .var m = 0
        .for (var i = 0; i < n; i++) {
                .if (xs.get(i) > 255) .eval m = m | (1 << i)
        }
        .return m
}
.function bar_x(n, i) {         // lower border: n moles, 40 pixels apart, centred in the 320 pixels
        .return 24 + floor((320 - (40*n - 16)) / 2) + 40*i
}
.var barMasks = List()
.for (var n = 1; n <= 8; n++) {
        .var m = 0
        .for (var i = 0; i < n; i++) {
                .if (bar_x(n, i) > 255) .eval m = m | (1 << i)
        }
        .eval barMasks.add(m)
}
HUDBARX:  .for (var n = 1; n <= 8; n++) {
          .fill 8, i < n ? <bar_x(n, i) : 0
          }
HUDBARXH: .fill 8, barMasks.get(i)
HUDBARON: .fill 8, (1 << (i+1)) - 1
HUDBARLO: .fill 8, <(HUDBAR + 64*i)
HUDBARHI: .fill 8, >(HUDBAR + 64*i)
HUDT_XH:  .byte hud_mask(HUD_TOP_COOP_X, HUD_TOP_COOP_SPRITES), hud_mask(HUD_TOP_BATTLE_X, HUD_TOP_BATTLE_SPRITES)
HUDT_ON:  .byte (1 << HUD_TOP_COOP_SPRITES) - 1, (1 << HUD_TOP_BATTLE_SPRITES) - 1
HUDT_DIGITS: .byte HUD_TOP_COOP_DIGITS, HUD_TOP_BATTLE_DIGITS
HUDT_X:   .fill 8, <HUD_TOP_COOP_X.get(i)
          .fill 8, <HUD_TOP_BATTLE_X.get(i)
HUDT_P:   .fill 8, (HUDTOPC - $4000) / 64 + i
          .fill 8, (HUDTOPB - $4000) / 64 + i
HUDT_GROUP: .fill 8, HUD_TOP_COOP_GROUP.get(i)
          .fill 8, HUD_TOP_BATTLE_GROUP.get(i)
HUDT_SLO: .fill 8, <(HUDTOPC + HUD_TOP_COOP_SLOT_OFS.get(i))
          .fill 8, <(HUDTOPB + HUD_TOP_BATTLE_SLOT_OFS.get(i))
HUDT_SHI: .fill 8, >(HUDTOPC + HUD_TOP_COOP_SLOT_OFS.get(i))
          .fill 8, >(HUDTOPB + HUD_TOP_BATTLE_SLOT_OFS.get(i))
HUDT_SRC: .fill 8, HUD_TOP_COOP_SLOT_SRC.get(i)
          .fill 8, HUD_TOP_BATTLE_SLOT_SRC.get(i)
HUDT_HOW: .fill 8, HUD_TOP_COOP_SLOT_HOW.get(i)
          .fill 8, HUD_TOP_BATTLE_SLOT_HOW.get(i)
// where a digit comes from (tools/border_hud.py, SRC)
HUDSRCLO: .byte <SCORE, <(SCORE+1), <(SCORE+2), <LEVEL, <LIVES, <ROUND, <RTIME
HUDSRCHI: .byte >SCORE, >(SCORE+1), >(SCORE+2), >LEVEL, >LIVES, >ROUND, >RTIME
MUL7:     .fill 10, 7*i
MUL15:    .fill WINS_NEEDED+1, 15*i
hud_digits: .fill HUD_DIGITS.size(), HUD_DIGITS.get(i)
hud_info0: .fill HUD_INFO0.size(), HUD_INFO0.get(i)
hud_info1: .fill HUD_INFO1.size(), HUD_INFO1.get(i)
hud_info2: .fill HUD_INFO2.size(), HUD_INFO2.get(i)
hud_dots: .for (var w = 0; w <= WINS_NEEDED; w++) {        // w rounds won: 5 rows of 3 dots
          .for (var r = 0; r < 5; r++) {
          .fill 3, i < w ? HUD_DOT_ON.get(r) : HUD_DOT_OFF.get(r)
          }
          }
.errorif WINS_NEEDED != 3, "hud_dots: the mole's sprite has room for 3 dots"
