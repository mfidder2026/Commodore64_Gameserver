; =============================================================================
; Mijnmol: a jump table in front of net.s, so the game finds every driver's
; routines at the same addresses (tools/build.py links it first, at $B000)
; =============================================================================
        .import net_start, net_step, net_idle, net_end

.segment "JUMP"
        jmp     net_start               ; $B000  C=1: no handoff (local game)
        jmp     net_step                ; $B003  once per tick
        jmp     net_idle                ; $B006  while waiting without ticks
        jmp     net_end                 ; $B009  A = reason, never returns
