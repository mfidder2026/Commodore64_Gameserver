// codes.asm — level codes. After every level but the last a screen shows the code of the next level;
// on the title screen C asks for a code, and the game starts at the level it belongs to.
// The codes come from tools/make_data.py (codes.bin; build/gen/<lang>/codes.txt lists them): CODE_LEN letters per
// level, made from the level's map, the same in English and Dutch.
// Included at $a000 by mijnmol.asm, after players.asm (text_screen, screen_on).

.const CODE_COL = floor((40 - 2 * CODE_LEN + 1) / 2)          // the letters, with a space between them
.const CODE_FOR_COL = floor((40 - TX_CODE_FOR.size() - 3) / 2) // "THE CODE FOR LEVEL 2:"
.const CODE_LV_COL = floor((40 - TX_LEVEL.size() - 2) / 2)    // "LEVEL 4"
.const KEY_DEL = $80            // getkey: keys that are not letters
.const KEY_RETURN = $81
.const KEY_STOP = $82

// ---- after a level: the code of the next one --------------------------------------------
code_screen:                    // LEVEL = the level that comes next (1..); locally until fire, online 4 seconds
        jsr text_screen
        Print(CODE_FOR_COL, 6, t_code_for, 7)
        lda LEVEL
        clc
        adc #49                 // its number, 2-9
        sta SCREEN+6*40+CODE_FOR_COL+TX_CODE_FOR.size()+1
        lda #58                 // ':'
        sta SCREEN+6*40+CODE_FOR_COL+TX_CODE_FOR.size()+2
        lda #7
        sta COLRAM+6*40+CODE_FOR_COL+TX_CODE_FOR.size()+1
        sta COLRAM+6*40+CODE_FOR_COL+TX_CODE_FOR.size()+2
        lda LEVEL
        jsr code_ptr
        ldy #0
        ldx #0
!:      lda (ZP_SRC),y
        sta SCREEN+10*40+CODE_COL,x
        lda #1
        sta COLRAM+10*40+CODE_COL,x
        inx
        inx
        iny
        cpy #CODE_LEN
        bne !-
        Print(centre(TX_CODE_USE1), 15, t_code_use1, 3)
        Print(centre(TX_CODE_USE2), 16, t_code_use2, 3)
        lda NETDRV
        beq !local+
        jsr screen_on
        lda #200                // online: every C64 waits just as long
        jmp wait_frames
!local: Print(centre(TX_FIRE), 21, t_fire, 5)
        jsr screen_on
        jsr wait_release
!:      jsr waitframe
        jsr sound_tick
        jsr readinput
        lda KEYS
        and #$10
        beq !-
        rts

code_ptr:                       // A = level -> ZP_SRC = its code
        sta TMP
        asl
        asl
        adc TMP                 // x 5 (C is clear: A < 64)
        clc
        adc #<level_codes
        sta ZP_SRC
        lda #>level_codes
        adc #0
        sta ZP_SRC+1
        rts

// ---- title screen: C ----------------------------------------------------------------------
code_title:                     // from title_wait: a code, then 1 solo or 2 co-op; RUN STOP back to the title
        jsr code_entry
        bcs !+
        jmp title
!:      jmp choose_players

code_entry:                     // C=1: a game starts (MODE, STARTLV); C=0: back
        jsr text_screen
        Print(centre(TX_CODE_ASK), 6, t_code_ask, 7)
        Print(centre(TX_CODE_KEYS), 22, t_code_keys, 3)
        jsr screen_on
        jsr getkey              // the C that brought us here is still down: not a letter of the code
        lda #0
        sta CODEN
!new:   jsr code_draw
!loop:  jsr waitframe
        jsr sound_tick
        jsr getkey
        beq !loop-
        cmp #KEY_STOP
        bne !+
        clc
        rts
!:      cmp #KEY_DEL
        bne !+
        lda CODEN
        beq !loop-
        dec CODEN
        jmp !new-
!:      cmp #27                 // letters only (the digits are for the choice after it)
        bcs !loop-
        ldx CODEN
        sta CODEBUF,x
        inx
        stx CODEN
        cpx #CODE_LEN
        bne !new-
        jsr code_draw
        jsr code_find
        bcs code_found
        Print(centre(TX_CODE_WRONG), 13, t_code_wrong, 2)
        lda #100                // two seconds
        jsr wait_frames
        ldx #39
        lda #32
!:      sta SCREEN+13*40,x
        dex
        bpl !-
        lda #0
        sta CODEN
        jmp !new-

code_found:                     // A = the level: show it, then 1 solo, 2 co-op (or fire: solo)
        sta STARTLV
        Print(CODE_LV_COL, 13, t_level, 5)
        lda STARTLV
        clc
        adc #49
        sta SCREEN+13*40+CODE_LV_COL+TX_LEVEL.size()+1
        lda #5
        sta COLRAM+13*40+CODE_LV_COL+TX_LEVEL.size()+1
        lda #0                  // its name: 16 characters after the 240 cells
        sta ZP_SRC
        lda #>levels
        clc
        adc STARTLV
        sta ZP_SRC+1
        ldy #240
        ldx #0
!:      lda (ZP_SRC),y
        sta SCREEN+15*40+12,x
        lda #1
        sta COLRAM+15*40+12,x
        iny
        inx
        cpx #16
        bne !-
        Print(centre(TX_CODE_START), 18, t_code_start, 7)
!loop:  jsr waitframe
        jsr sound_tick
        jsr getkey
        ldx #0
        cmp #49                 // 1
        beq !go+
        inx
        cmp #50                 // 2
        beq !go+
        cmp #KEY_STOP
        beq !back+
        jsr readinput           // fire or SPACE: solo
        ldx #0
        lda KEYS
        and #$10
        beq !loop-
!go:    stx MODE
        sec
        rts
!back:  lda #0
        sta STARTLV
        clc
        rts

code_draw:                      // the letters typed so far, a - for every one still to come
        ldx #0
        ldy #0
!loop:  lda #45                 // '-'
        cpy CODEN
        bcs !+
        lda CODEBUF,y
!:      sta SCREEN+10*40+CODE_COL,x
        lda #1
        sta COLRAM+10*40+CODE_COL,x
        inx
        inx
        iny
        cpy #CODE_LEN
        bne !loop-
        rts

code_find:                      // CODEBUF -> C=1 and A = its level (1..), C=0 if no level has it
        lda #NUM_LEVELS-1
        sta TMP2
!level: lda TMP2
        jsr code_ptr
        ldy #CODE_LEN-1
!:      lda (ZP_SRC),y
        cmp CODEBUF,y
        bne !next+
        dey
        bpl !-
        lda TMP2
        sec
        rts
!next:  dec TMP2
        bne !level-             // level 1 has no code: it is where every game starts
        clc
        rts

// ---- the keyboard -------------------------------------------------------------------------
getkey:                         // A = a key that went down since the last call (screen code or KEY_...), else 0 (Z=1)
        lda #%11111110          // column 0
        sta TMP2
        ldx #0                  // X = column * 8 + row
!col:   lda TMP2
        jsr scan
        sta TMP3
        ldy #8
!row:   lsr TMP3
        bcc !next+
        lda KEYTAB,x
        bne !got+
!next:  inx
        dey
        bne !row-
        sec                     // the next column
        rol TMP2
        bcs !col-
        lda #0
!got:   ldx #$ff
        stx $dc00
        cmp KEYPREV
        beq !same+
        sta KEYPREV
        tax                     // Z = no key
        rts
!same:  lda #0
        rts

KEYTAB:                         // the keyboard matrix (column x 8 + row) -> screen code; 0 = not used here
        .byte KEY_DEL, KEY_RETURN, 0, 0, 0, 0, 0, 0     // DEL RETURN CRSR F7 F1 F3 F5 CRSR
        .byte 0, 23, 1, 0, 26, 19, 5, 0                 // 3 W A 4 Z S E SHIFT
        .byte 0, 18, 4, 0, 3, 6, 20, 24                 // 5 R D 6 C F T X
        .byte 0, 25, 7, 0, 2, 8, 21, 22                 // 7 Y G 8 B H U V
        .byte 0, 9, 10, 0, 13, 11, 15, 14               // 9 I J 0 M K O N
        .byte 0, 16, 12, 0, 0, 0, 0, 0                  // + P L - . : @ ,
        .byte 0, 0, 0, 0, 0, 0, 0, 0                    // pound * ; HOME SHIFT = arrow /
        .byte 49, 0, 0, 50, 0, 0, 17, KEY_STOP          // 1 arrow CTRL 2 SPACE C= Q RUN/STOP

level_codes: .import binary "codes.bin"

t_code_for:   .text TX_CODE_FOR
              .byte $ff
t_code_use1:  .text TX_CODE_USE1
              .byte $ff
t_code_use2:  .text TX_CODE_USE2
              .byte $ff
t_fire:       .text TX_FIRE
              .byte $ff
t_code_ask:   .text TX_CODE_ASK
              .byte $ff
t_code_keys:  .text TX_CODE_KEYS
              .byte $ff
t_code_wrong: .text TX_CODE_WRONG
              .byte $ff
t_code_start: .text TX_CODE_START
              .byte $ff
