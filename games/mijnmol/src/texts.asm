// texts.asm — every text of the game, in English or (build option LANG_NL) Dutch.
// The strings are constants, so the code can centre them at assembly time (centre()).
// The texts themselves are placed by mijnmol.asm (t_... labels, ending with $ff).
// Characters: A-Z, 0-9, space and ! , . : - + ? ' (the game's font, tools/gfx.py).

.function centre(s) {
        .return floor((40 - s.size()) / 2)
}

// the moles: names (also in the lobby, lobby/game.h) and two-letter abbreviations for the HUD
.const NAME0 = "MOOS"
.const NAME1 = "MIES"
.const NAME2 = "BRAM"
.const NAME3 = "SAAR"
.const NAME4 = "JOOP"
.const NAME5 = "FIEN"
.const NAME6 = "KEES"
.const NAME7 = "LOT"

#if LANG_NL
.const TX_LEVEL      = "LAAG"
.const TX_LIVES      = "LEVENS"
.const TX_FIRE       = "VUUR"
.const TX_TOP        = "TOPSCORE"
.const TX_CONGRATS   = "GEFELICITEERD!"
.const TX_WIN1       = "ALLE MIJNLAGEN ZIJN"
.const TX_WIN2       = "VAN BEESTEN BEVRIJD!"
.const TX_ROUND      = "RONDE"
.const TX_TIME       = "TIJD"
.const TX_WINS_ROUND = " WINT DE RONDE"
.const TX_DRAW       = "GELIJKSPEL!"
.const TX_WINS_GAME  = " WINT HET GEVECHT!"
.const TX_YOU_ARE    = "JIJ BENT "
.const TX_MODE_SOLO  = "ALLEEN DOOR DE MIJN"
.const TX_MODE_COOP  = "SAMEN DOOR DE MIJN"
.const TX_MODE_FIGHT = "GEVECHT: IEDER VOOR ZICH"
.const TX_QUIT       = "Q = STOPPEN"
.const TX_HOW_MANY   = "HOEVEEL MOLLEN?"
.const TX_PRESS_234  = "DRUK 2, 3 OF 4"
.const TX_CTRL1      = "MOOS: JOYSTICK 2, W A S D + SPATIE"
.const TX_CTRL2      = "MIES: JOYSTICK 1, CURSOR + RETURN"
.const TX_CTRL3      = "BRAM EN SAAR: JOYSTICK 3 EN 4 OP"
.const TX_CTRL4      = "EEN 4-SPELER-ADAPTER IN DE USERPORT"
// HUD row 0 (solo and co-op): where the words and the numbers go
.const HUD_LEVEL_NUM = 5        // "LAAG 1"
.const HUD_LIVES     = 7        // "LEVENS 3"
#else
.const TX_LEVEL      = "LEVEL"
.const TX_LIVES      = "LIVES"
.const TX_FIRE       = "FIRE"
.const TX_TOP        = "TOP SCORE"
.const TX_CONGRATS   = "WELL DONE!"
.const TX_WIN1       = "EVERY LEVEL OF THE MINE"
.const TX_WIN2       = "IS FREE OF BEASTS!"
.const TX_ROUND      = "ROUND"
.const TX_TIME       = "TIME"
.const TX_WINS_ROUND = " WINS THE ROUND"
.const TX_DRAW       = "A DRAW!"
.const TX_WINS_GAME  = " WINS THE BATTLE!"
.const TX_YOU_ARE    = "YOU ARE "
.const TX_MODE_SOLO  = "SOLO THROUGH THE MINE"
.const TX_MODE_COOP  = "TOGETHER THROUGH THE MINE"
.const TX_MODE_FIGHT = "BATTLE: EVERY MOLE FOR ITSELF"
.const TX_QUIT       = "Q = QUIT"
.const TX_HOW_MANY   = "HOW MANY MOLES?"
.const TX_PRESS_234  = "PRESS 2, 3 OR 4"
.const TX_CTRL1      = "MOOS: JOYSTICK 2, W A S D + SPACE"
.const TX_CTRL2      = "MIES: JOYSTICK 1, CURSOR + RETURN"
.const TX_CTRL3      = "BRAM AND SAAR: JOYSTICKS 3 AND 4"
.const TX_CTRL4      = "ON A 4-PLAYER ADAPTER, USER PORT"
.const HUD_LEVEL_NUM = 6        // "LEVEL 1"
.const HUD_LIVES     = 8        // "LIVES 3"
#endif
.const TX_SCORE      = "SCORE"
.const TX_DYN        = "DYN"
.const TX_GAMEOVER   = "GAME OVER"
.const TX_ONLINE     = "MIJNMOL ONLINE"

.const YOU_COL = floor((40 - TX_YOU_ARE.size() - 4) / 2)     // "YOU ARE MOOS"
.const WINNER_COL = floor((40 - TX_WINS_GAME.size() - 4) / 2) // "MOOS WINS THE BATTLE!"
.const TOP_COL = floor((40 - TX_TOP.size() - 7) / 2)           // "TOP SCORE 001234"

.errorif TX_LEVEL.size() + 1 > HUD_LEVEL_NUM, "HUD: the level word is too long"
.errorif HUD_LIVES + TX_LIVES.size() + 1 > 14, "HUD: the lives word is too long"
