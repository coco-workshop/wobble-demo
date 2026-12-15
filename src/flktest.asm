*******************************************************************************
* FLKTEST - flicker threshold test for the wobble display (test tool, not the demo)
*
* GIME 320x225x16, same field loop as WOBBLE: palette PA on even fields, PB on
* odd fields.  The vertical offset stays on row 0 here: only the palette flips.
* The screen is steady dark grey (index 0) with one patch in the centre
* (index 1) whose colour is PAIRS[n].A on field A and PAIRS[n].B on field B.
* A row of 16 ticks at the top shows which pair is on (white = current).
* SPACE steps to the next pair (wraps).  No exit: press RESET.
*
* The screen is drawn by the program through MMU task 0 ($FFA2-$FFA6 -> blocks
* $30-$34 = physical $60000-$69FFF at CPU $4000-$DFFF), so the stack is moved
* to $0E00 first.  BASIC is not returned to.
*
* Technique: Wobblemode by Simon Jonassen (CoCo 1/2), encoder and tooling by
* John Christopher.  This is an independent CoCo 3 implementation.
*
* Copyright (C) 2026 coco-workshop.
* SPDX-License-Identifier: GPL-3.0-or-later
*******************************************************************************

SCR     equ     $4000           ; CPU address of physical $60000 after mapping
BPR     equ     160             ; bytes per row
PROW0   equ     68              ; patch rows 68..157 (90 rows)
PROWS   equ     90
PCOL0   equ     50              ; patch bytes 50..109 (pixels 100..219)
PCOLS   equ     60
TROW0   equ     8               ; tick rows 8..15
TROWS   equ     8

        org     $0E00
start   orcc    #$50
        lds     #$0E00
        sta     $FFD9           ; 1.79 MHz
        clr     $FF92
        clr     $FF93
        lda     #$34
        sta     $FF03
        sta     $FF01
        lda     #$4C            ; GIME mode, MMU on
        sta     $FF90
        ldd     #$3031          ; map physical $60000-$69FFF at $4000-$DFFF
        std     $FFA2
        ldd     #$3233
        std     $FFA4
        lda     #$34
        sta     $FFA6

* clear 226 rows to index 0
        ldx     #SCR
        ldd     #0
clr     std     ,x++
        cmpx    #SCR+226*BPR
        blo     clr
* patch: index 1
        ldx     #SCR+PROW0*BPR+PCOL0
        ldb     #PROWS
prow    lda     #PCOLS
        pshs    b
        ldb     #$11
pcol    stb     ,x+
        deca
        bne     pcol
        leax    BPR-PCOLS,x
        puls    b
        decb
        bne     prow

        clr     cur
        lbsr    setpair
        lbsr    ticks

        ldd     #$C000          ; vertical offset: row 0 (physical $60000)
        std     $FF9D
        lda     #$80
        sta     $FF98
        lda     #$7E            ; 320x225, 16 colours
        sta     $FF99
        clr     $FF9A
        clr     $FF9C
        clr     $FF9F

        lda     $FF02
loop    lda     $FF03           ; wait for FS
        bpl     loop
        lda     $FF02
        lda     field
        eora    #1
        sta     field
        bne     fb
        ldx     #pala
        bra     dopal
fb      ldx     #palb
dopal   ldu     #$FFB0
        ldb     #4
pl      lda     ,x+
        sta     ,u+
        decb
        bne     pl

        lda     #$7F            ; SPACE: column 7, row 3
        sta     $FF02
        lda     $FF00
        anda    #$08
        tfr     a,b
        eora    prevkey
        stb     prevkey
        anda    #$08
        beq     loop
        tstb
        bne     loop
        lda     cur             ; next pair
        inca
        anda    #15
        sta     cur
        bsr     setpair
        bsr     ticks
        bra     loop

* palette index 1 <- pair[cur]
setpair lda     cur
        lsla
        ldx     #pairs
        leax    a,x
        lda     ,x
        sta     pala+1
        lda     1,x
        sta     palb+1
        rts

* draw 16 ticks: 8x8 pixels (4 bytes) at x = 32+16k; index 2 (white) for the
* current pair, index 3 (mid grey) for the others
ticks   ldx     #SCR+TROW0*BPR+16
        clrb                    ; b = tick number
tk      lda     #$33
        cmpb    cur
        bne     tk1
        lda     #$22
tk1     pshs    b,x
        ldb     #TROWS
tk2     sta     ,x
        sta     1,x
        sta     2,x
        sta     3,x
        leax    BPR,x
        decb
        bne     tk2
        puls    b,x
        leax    8,x
        incb
        cmpb    #16
        bne     tk
        rts

field   fcb     0
prevkey fcb     $08
cur     fcb     0
*              idx0 idx1 idx2 idx3
pala    fcb     $07,$00,$3F,$38
palb    fcb     $07,$00,$3F,$38
* the 16 pairs of the FLICKER card (field A, field B), same order
pairs   fcb     $38,$38,$31,$38,$31,$39,$1C,$38
        fcb     $1D,$34,$19,$34,$10,$2A,$14,$2A
        fcb     $1C,$2A,$1C,$23,$16,$2F,$1C,$20
        fcb     $0A,$30,$07,$38,$02,$38,$05,$38

        end     start
