*******************************************************************************
* WOBBLE - CoCo 3 line-pair colour display (after Jonassen's CoCo 1/2 Wobblemode)
*
* Mode: GIME 320x225, 16 colours (the tallest 16-colour graphics mode),
*       160 bytes/row, one frame buffer of 226 rows at physical $60000.
*
* Every 60 Hz field, during vertical blanking, the kernel alternates:
*   field A: vertical offset = row 0, palette PA
*   field B: vertical offset = row 1, palette PB
* so screen line y shows PA[row y] then PB[row y+1]; the eye averages the two.
* 16 x 16 index pairs per line -> up to 256 perceived colours at once, each the
* average of two of the GIME's 64 colours.
*
* The picture and both palettes are put in place by LOADM (see tools/mkbin.py):
* the picture is streamed through an MMU window at $4000, PA/PB land at PALA.
*
* Keys: SPACE toggles the wobble.  Off: the fields are shown one at a time,
*       field A for 60 fields (1 s), then field B for 60 fields, and so on,
*       so each half of the picture can be inspected on its own.
* No exit: press RESET.
*
* Technique: Wobblemode by Simon Jonassen (CoCo 1/2), encoder and tooling by
* John Christopher.  This is an independent CoCo 3 implementation.
*
* Copyright (C) 2026 coco-workshop.
* SPDX-License-Identifier: GPL-3.0-or-later
*******************************************************************************

PALA    equ     $0E00           ; 16 bytes field-A palette (GIME values)
PALB    equ     $0E10           ; 16 bytes field-B palette
VOFFA   equ     $60000/8        ; frame buffer row 0  -> $C000
VOFFB   equ     ($60000+160)/8  ; frame buffer row 1  -> $C014
SLOWN   equ     60              ; wobble off: fields per A/B step (60 = 1 s at 60 Hz)

        org     $0E20
start   orcc    #$50            ; no interrupts: the kernel polls FS
        sta     $FFD9           ; 1.79 MHz
        clr     $FF92           ; GIME IRQ sources off
        clr     $FF93           ; GIME FIRQ sources off
        lda     #$34            ; PIA0 CB1 (FS): falling edge, IRQ off
        sta     $FF03
        sta     $FF01           ; PIA0 CA1 (HS): IRQ off

        ldx     #PALA           ; palette first, so the mode switch shows the picture
        lbsr    setpal
        ldd     #VOFFA
        std     $FF9D
        lda     #$4C            ; GIME mode, MMU on, $FExx constant
        sta     $FF90
        lda     #$80            ; graphics, 1 line per row, 60 Hz
        sta     $FF98
        lda     #$7E            ; LPF=11 (225 lines), HRES=111 (160 B/row), CRES=10 (16 col)
        sta     $FF99
        clr     $FF9A           ; border black
        clr     $FF9C           ; vertical scroll 0
        clr     $FF9F           ; horizontal offset 0, no virtual width

        lda     $FF02           ; clear any pending FS flag
loop    lda     $FF03           ; wait for FS (start of vertical blanking)
        bpl     loop
        lda     $FF02           ; acknowledge

        lda     wobon           ; wobble on: A/B alternate every field
        beq     slow
        lda     field
        eora    #1
        sta     field
        bra     show
slow    dec     slowcnt         ; wobble off: switch A/B every SLOWN fields
        bne     show
        lda     #SLOWN
        sta     slowcnt
        lda     field
        eora    #1
        sta     field
show    lda     field
        bne     fieldb
        ldd     #VOFFA
        std     $FF9D
        ldx     #PALA
        bra     dopal
fieldb  ldd     #VOFFB
        std     $FF9D
        ldx     #PALB
dopal   lbsr    setpal

        lda     #$7F            ; keyboard column 7 (SPACE is row 3)
        sta     $FF02
        lda     $FF00
        anda    #$08            ; 0 = pressed
        tfr     a,b
        eora    prevkey         ; changed since last field?
        stb     prevkey
        anda    #$08
        beq     loop
        tstb                    ; changed: act on the press only
        bne     loop
        lda     wobon
        eora    #1
        sta     wobon
        bne     loop
        clr     field           ; turning it off: start on field A for a full second
        lda     #SLOWN
        sta     slowcnt
        bra     loop

* copy 16 palette bytes from X to the GIME palette
setpal  ldu     #$FFB0
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        ldd     ,x++
        std     ,u++
        rts

field   fcb     0
wobon   fcb     1
prevkey fcb     $08
slowcnt fcb     SLOWN

        end     start
