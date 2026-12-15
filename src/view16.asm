*******************************************************************************
* VIEW16 - plain 16-colour picture viewer for the CoCo 3
*
* Mode: GIME 320x225, 16 colours, 160 bytes/row, picture at physical $60000.
* One palette, one picture: nothing changes from field to field, so it cannot
* flicker.  Used to show spatially dithered pictures (tools/dither16.py).
*
* The picture and palette are put in place by LOADM (tools/mkbin.py, same .WOB
* layout as the wobble demo: only PA and rows 0..224 are used).
* No keys.  No exit: press RESET.
*
* Copyright (C) 2026 coco-workshop.
* SPDX-License-Identifier: GPL-3.0-or-later
*******************************************************************************

PALA    equ     $0E00           ; 16 bytes palette (GIME values)
VOFF    equ     $60000/8        ; frame buffer row 0 -> $C000

        org     $0E20
start   orcc    #$50            ; no interrupts needed
        sta     $FFD9           ; 1.79 MHz
        clr     $FF92           ; GIME IRQ sources off
        clr     $FF93           ; GIME FIRQ sources off
        lda     #$34            ; PIA0 CA1/CB1 IRQs off
        sta     $FF01
        sta     $FF03

        ldx     #PALA           ; palette
        ldu     #$FFB0
        ldb     #16
pal     lda     ,x+
        sta     ,u+
        decb
        bne     pal
        ldd     #VOFF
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
idle    bra     idle

        end     start
