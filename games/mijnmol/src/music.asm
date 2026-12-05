// music.asm — the music player of MIJNMOL.
// Runs from $c000 (copied there at startup). Song and instruments: tools/music.py.
//
// Per voice: an order list of patterns (with transposition), patterns with notes, and instruments with
// a wave table (waveform + note per frame: arpeggios and drums), pulse width modulation,
// delayed vibrato and pitch bends. Two frames before each new note the gate closes and the
// envelope drops to zero ('hard restart'), so every attack sounds equally tight.
// Voice 3 shares the music with the sound effects: while an effect is playing, the music does not
// write to voice 3, and it only joins in again at the next note after the effect.

.label MZ_P   = $50             // pointer into the pattern
.label MZ_O   = $52             // pointer into the order list
.label MZ_FL  = $54             // frequency for this frame
.label MZ_FH  = $55
.label MZ_UL  = $56             // vibrato step
.label MZ_UH  = $57
.label MZ_T   = $58
.label MZ_Y   = $59
.label MZ_I   = $5a

.label MV     = $8600           // 3 bytes per voice
.label M_TPOS = MV+$00          // position in the order list
.label M_PPL  = MV+$03          // position in the pattern
.label M_PPH  = MV+$06
.label M_TRN  = MV+$09          // transposition
.label M_DUR  = MV+$0c          // length of the next note in frames
.label M_CNT  = MV+$0f          // frames until the next note
.label M_INS  = MV+$12
.label M_NOTE = MV+$15
.label M_WPOS = MV+$18          // position in the wave table
.label M_GT   = MV+$1b          // frames until the gate closes (0 = never)
.label M_GATE = MV+$1e          // 1 = gate open
.label M_PWL  = MV+$21
.label M_PWH  = MV+$24
.label M_PWD  = MV+$27          // 0 = pulse width rising, 1 = falling
.label M_VCNT = MV+$2a          // frames since the start of the note
.label M_OFL  = MV+$2d          // bend: pitch offset
.label M_OFH  = MV+$30
.label M_SLM  = MV+$33          // bend: frames left
.label M_BEND = MV+$36          // bend for the next note (semitones)
.label M_WAVE = MV+$39
.label M_MUTE = MV+$3c          // voice 3 stays silent until the next note
.const MV_SIZE = $40

music_init:
        lda #0
        ldx #MV_SIZE-1
!:      sta MV,x
        dex
        bpl !-
        ldx #2
!:      lda #<empty             // first read: end of pattern -> start of the order list
        sta M_PPL,x
        lda #>empty
        sta M_PPH,x
        lda #$08
        sta M_PWH,x
        dex
        bpl !-
        rts
empty:  .byte $ff

music_tick:
        lda MUSICON
        bne !+
        rts
!:
#if SOLO0                       // for testing only: play a single voice (-define SOLO1 etc.)
        ldx #0
        jmp voice
#elif SOLO1
        ldx #1
        jmp voice
#elif SOLO2
        ldx #2
        jmp voice
#else
        ldx #2
!:      jsr voice
        dex
        bpl !-
        rts
#endif

// ---- one voice, X = 0..2 ------------------------------------------------------
voice:
        lda M_CNT,x
        bne !+
        jsr readnote
!:      dec M_CNT,x
        lda M_CNT,x
        cmp #2
        bne !nohr+
        lda #0                  // hard restart
        sta M_GATE,x
        jsr allowed
        bcs !nohr+
        ldy SIDOFS,x
        lda #0
        sta $d405,y
        sta $d406,y
!nohr:  lda M_GT,x
        beq !+
        dec M_GT,x
        bne !+
        lda #0
        sta M_GATE,x
!:
        // wave table: waveform and note for this frame
        ldy M_WPOS,x
!wt:    lda WT_W,y
        cmp #$ff
        bne !+
        lda WT_N,y
        tay
        jmp !wt-
!:      sta M_WAVE,x
        lda WT_N,y
        bmi !abs+
        cmp #$40
        bcc !+
        ora #$80                // negative step
!:      clc
        adc M_NOTE,x
        jmp !set+
!abs:   and #$7f
!set:   sta MZ_I
        iny
        tya
        sta M_WPOS,x
        ldy MZ_I
        lda FREQLO,y
        sta MZ_FL
        lda FREQHI,y
        sta MZ_FH

        // bend: add the offset and halve it
        lda M_SLM,x
        beq !nob+
        clc
        lda MZ_FL
        adc M_OFL,x
        sta MZ_FL
        lda MZ_FH
        adc M_OFH,x
        sta MZ_FH
        lda M_OFH,x
        cmp #$80
        ror
        sta M_OFH,x
        ror M_OFL,x
        dec M_SLM,x
!nob:
        // vibrato: after the delay 0,+1,+2,+1,0,-1,-2,-1 times (frequency >> depth)
        ldy M_INS,x
        lda I_VDEP,y
        beq !nov+
        sta MZ_T
        lda M_VCNT,x
        cmp I_VDEL,y
        bcc !nov+
        and #7
        sta MZ_I
        lda MZ_FL
        sta MZ_UL
        lda MZ_FH
        ldy MZ_T
!sh:    lsr
        ror MZ_UL
        dey
        bne !sh-
        sta MZ_UH
        ldy MZ_I
        lda VIBM,y
        beq !nov+
        bmi !neg+
        tay
!up:    clc
        lda MZ_FL
        adc MZ_UL
        sta MZ_FL
        lda MZ_FH
        adc MZ_UH
        sta MZ_FH
        dey
        bne !up-
        beq !nov+
!neg:   eor #$ff
        tay
        iny
!dn:    sec
        lda MZ_FL
        sbc MZ_UL
        sta MZ_FL
        lda MZ_FH
        sbc MZ_UH
        sta MZ_FH
        dey
        bne !dn-
!nov:   lda M_VCNT,x
        cmp #$ff
        beq !+
        inc M_VCNT,x
!:
        // pulse width back and forth between $0200 and $0e00
        ldy M_INS,x
        lda I_PWM,y
        and #$7f
        beq !nop+
        sta MZ_T
        lda M_PWD,x
        bne !pdn+
        clc
        lda M_PWL,x
        adc MZ_T
        sta M_PWL,x
        lda M_PWH,x
        adc #0
        sta M_PWH,x
        cmp #$0e
        bcc !nop+
        lda #1
        sta M_PWD,x
        bne !nop+
!pdn:   sec
        lda M_PWL,x
        sbc MZ_T
        sta M_PWL,x
        lda M_PWH,x
        sbc #0
        sta M_PWH,x
        cmp #$02
        bcs !nop+
        lda #0
        sta M_PWD,x
!nop:
        jsr allowed
        bcs !done+
        ldy SIDOFS,x
        lda MZ_FL
        sta $d400,y
        lda MZ_FH
        sta $d401,y
        lda M_PWL,x
        sta $d402,y
        lda M_PWH,x
        sta $d403,y
        lda M_WAVE,x
        ora M_GATE,x
        sta $d404,y
!done:  rts

allowed:                        // C = 0: this voice may write to the SID now
        cpx #2
        bne !ok+
        lda SFXT
        beq !+
        lda #1
        sta M_MUTE
        sec
        rts
!:      lda M_MUTE
        bne !no+
!ok:    clc
        rts
!no:    sec
        rts

// ---- reading notes --------------------------------------------------------------
readnote:
        lda M_PPL,x
        sta MZ_P
        lda M_PPH,x
        sta MZ_P+1
        ldy #0
!rd:    lda (MZ_P),y
        iny
        cmp #$60
        bcc !note+
        beq !rest+
        cmp #$a0
        bcc !dur+
        cmp #$c0
        bcc !ins+
        cmp #$ff
        beq !next+
        and #$0f                // $c0-$cf: bend for the next note
        sta M_BEND,x
        jmp !rd-
!dur:   and #$1f                // $80-$9f: length
        sty MZ_Y
        tay
        lda DURFR,y
        sta M_DUR,x
        ldy MZ_Y
        jmp !rd-
!ins:   and #$1f                // $a0-$bf: instrument
        sta M_INS,x
        jmp !rd-
!next:  jsr nextpat             // $ff: end of pattern
        jmp !rd-
!rest:  jsr savepos             // $60: rest
        lda M_DUR,x
        sta M_CNT,x
        lda #0
        sta M_GATE,x
        sta M_GT,x
        rts
!note:  clc                     // $00-$5f: note
        adc M_TRN,x
        sta M_NOTE,x
        jsr savepos
        jmp startnote

savepos:
        tya
        clc
        adc MZ_P
        sta M_PPL,x
        lda MZ_P+1
        adc #0
        sta M_PPH,x
        rts

nextpat:                        // next entry from the order list; MZ_P = new pattern, Y = 0
        lda ORDLO,x
        sta MZ_O
        lda ORDHI,x
        sta MZ_O+1
        ldy M_TPOS,x
!rd:    lda (MZ_O),y
        iny
        cmp #$fe                // $fe nn: jump to position nn
        bne !+
        lda (MZ_O),y
        tay
        jmp !rd-
!:      cmp #$80
        bcc !pat+
        sec                     // $80-$bf: transposition (value - $a0)
        sbc #$a0
        sta M_TRN,x
        jmp !rd-
!pat:   pha
        tya
        sta M_TPOS,x
        pla
        tay
        lda PATLO,y
        sta MZ_P
        lda PATHI,y
        sta MZ_P+1
        ldy #0
        rts

startnote:
        ldy M_INS,x
        sty MZ_I
        lda M_DUR,x
        sta M_CNT,x
        lda I_GATE,y
        sta M_GT,x
        lda I_WAVE,y
        sta M_WPOS,x
        lda #1
        sta M_GATE,x
        lda #0
        sta M_VCNT,x
        sta M_SLM,x
        lda I_PWM,y
        bpl !+
        lda I_PW,y              // pulse width reset on every note
        sta M_PWH,x
        lda #0
        sta M_PWL,x
!:      lda M_BEND,x
        beq !nob+
        lda M_NOTE,x            // offset = freq(note - bend) - freq(note)
        sec
        sbc M_BEND,x
        tay
        lda FREQLO,y
        sta MZ_FL
        lda FREQHI,y
        sta MZ_FH
        ldy M_NOTE,x
        sec
        lda MZ_FL
        sbc FREQLO,y
        sta M_OFL,x
        lda MZ_FH
        sbc FREQHI,y
        sta M_OFH,x
        lda #7
        sta M_SLM,x
        lda #0
        sta M_BEND,x
!nob:   cpx #2
        bne !w+
        lda SFXT
        bne !x+
        sta M_MUTE
!w:     ldy MZ_I
        lda I_AD,y
        pha
        lda I_SR,y
        ldy SIDOFS,x
        sta $d406,y
        pla
        sta $d405,y
!x:     rts

SIDOFS: .byte 0, 7, 14
VIBM:   .byte 0, 1, 2, 1, 0, $ff, $fe, $ff
