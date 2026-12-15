# wobble: line-pair colour pictures for the CoCo 3

This repo shows still pictures on a stock CoCo 3 in the GIME's tallest 16-colour mode, **320×225**, with more colours than the 16-entry palette by mixing two fields.

It is a CoCo 3 version of *Wobblemode*, the CoCo 1/2 technique by Simon Jonassen, with its encoder and tooling by John Christopher (see [Credits](#credits)). On every other 60 Hz field, one frame buffer is moved down by a single line. On the CoCo 3, this is done with the GIME vertical offset register. This version also swaps between two 16-colour palettes.

| | field A (even fields) | field B (odd fields) |
|---|---|---|
| vertical offset | row 0 | row 1 |
| palette | PA (16 of 64) | PB (16 of 64) |

Screen line *y* shows `PA[row y]`, then `PB[row y+1]`, and the eye averages the two. Each line can be any of 16 × 16 = 256 index pairs, chosen from 1,000 possible averages of the GIME's 64 colours. All the work happens in vertical blanking: 2 offset writes and 16 palette writes per field. No CPU time is used during the active display.

![SPHERES: source and XRoar fields averaged](docs/spheres_xroar_mix.png)

## Flicker: read this first

The two fields alternate at **30 Hz**. Wherever field A and field B differ in brightness, that spot flickers. Most of it comes from the 1-line shift: every horizontal edge in the picture appears at two heights, one line apart, on alternate fields. The original write-up claims no *full-screen* flicker, and says the line-to-line flicker is "suppressed" by dithering. It relies on CRT persistence over composite video. It does not claim the picture is free of flicker.

**Tested on:** a real CoCo 3 → RGBtoHDMI (genlocked) → IPS LCD, with these results:
* The first encoder (v0.1.0) flickered heavily. So did a single-palette version that follows the write-up.
* On a steady test card (same palette on both fields, solid bands), the only flicker was the band boundaries moving by one line. With the wobble turned off, the card was steady.
* Solid patches alternating between two colours (`FLKTEST`): differences of about 0–2 L\* looked steady; 5 L\* and above mostly did not. XRoar's brightness model did not fully predict which pairs looked steady (see [Open questions](#open-questions)).

So the default encoder now keeps the two fields close in brightness (`--flicker 4`). Even so, some shimmer remains along horizontal edges on a sharp LCD:

| picture | colours on screen | pixels with field difference >2 L\* | >5 L\* | >10 L\* | max |
|---|---|---|---|---|---|
| SPHERES (default) | 49 | 25% | 7.3% | 2.7% | 23 |
| CHART (default) | 75 | 30% | 19% | 6.3% | 41 |
| SPHERES with `--flicker 0.1` (v0.1.0 setting) | 102 | 76% | 74% | 70% | 70 |

These numbers are computed from the encoded pictures with `tools/flickstat.py`, using XRoar's level values. On a CRT, the higher-colour settings may well be acceptable, but that is untested.

## Running it

```
LOADM"SPHERES":EXEC        (or LOADM"CHART":EXEC)
```

* **SPACE** switches the wobble off and on. When it is off, the two fields are shown one at a time: field A for one second (60 fields), then field B for one second, and so on, so each half of the picture can be inspected on its own. Each is a steady 16-colour picture, but the palettes were chosen for the pair, not as best 16-colour images.
* **RESET** exits.

Each BIN loads its 36,160-byte picture into physical `$60000–$68D3F` (MMU blocks `$30–$34`), so a 128K CoCo 3 is enough.

### Test tools (`TESTS.DSK`)

| program | what |
|---|---|
| `FLKTEST` | One patch in the centre of a steady dark grey screen, alternating between the two colours of a pair every field (palette swap only, no line shift). SPACE steps through 16 pairs, and the white square at the top shows which one is on. Pair 1 has the same colour on both fields: it is the "no flicker" reference. |
| `LEVELS` | A steady level card (same palette on both fields): bands of red, green, blue and grey, levels 0–3 from left to right. With the wobble on, only the band edges move. |
| `FLICKER` | The same 16 pairs as a 4×4 grid. Where you look on the screen affects the result, so `FLKTEST` is the better test. |

## Plain 16-colour dithered pictures (`DITHER.DSK`, branch display-levels)

This approach has no temporal mixing: one palette and one picture, shown by `VIEW16`, so nothing changes between fields and nothing can flicker. The colour depth comes from spatial dithering instead: serpentine Floyd–Steinberg error diffusion in linear light, with the 16 colours chosen from the 64 for each picture (`tools/dither16.py`).

| program | picture | tuned for |
|---|---|---|
| `DSPHE` | SPHERES | RGBtoHDMI analog board, palette "RrGgBb (EGA)" |
| `DCHRTE` | CHART | RGBtoHDMI analog board, palette "RrGgBb (EGA)" |
| `DSPHX` | SPHERES | XRoar |
| `DCHRTX` | CHART | XRoar |

`LOADM"DSPHE":EXEC` and so on; RESET exits. The display path matters because it decides how bright each GIME level looks, and the palette is chosen to match it.

Perceived error against the source (both images blurred with a 1-pixel Gaussian in linear light, then mean squared CIELAB difference; lower is better), measured in each display's own colours:

| | SPHERES | CHART |
|---|---|---|
| dithered, RGBtoHDMI EGA | 13.0 | 33.4 |
| dithered, XRoar | 14.7 | 37.6 |
| v0.2.0 wobble, fields averaged (XRoar) | 96.6 | 181.2 |

The blur is an assumption about how the eye blends neighbouring dots at viewing distance. Up close on a sharp display, the dither pattern is visible.

## Files

| file | what |
|---|---|
| `src/wobble.asm` | 6809 display kernel (lwasm) |
| `src/flktest.asm` | flicker test tool |
| `src/view16.asm` | plain 16-colour viewer (no line shift, no palette swap) |
| `tools/dither16.py`, `tools/dithercore.c` | spatial dither encoder for VIEW16 |
| `tools/wobenc.py`, `tools/wobcore.c` | encoder: picture → `.WOB` (PA, PB, 226×160 bytes) |
| `tools/mkbin.py` | builds the LOADM BIN (MMU-window segments) and DECB `.DSK` images |
| `tools/scenes.py` | renders the two original test pictures |
| `tools/flickstat.py` | field-to-field brightness difference of a `.WOB` |
| `tools/levelcard.py`, `tools/flickcard.py` | test card generators |
| `tools/xcheck.py`, `tools/xpreview.py` | compare XRoar captures with the encoder's model; make the doc pictures |
| `build.sh` | builds everything into `build/` |

To build, you need gcc, Python 3 with numpy and Pillow, and lwasm (lwtools 4.25).

## Encoder

Each column is a chain: row *y* is the field-A colour of line *y* and the field-B colour of line *y−1*. That makes the choice of indices an exact Viterbi problem with 16 states per row, minimising CIELAB error plus `--flicker` × (field-to-field L\* difference)². The two palettes come from a greedy search over the 64 GIME colours for each of the 32 slots. Dithering uses an ordered pattern (`--kernel bayer2|bayer4|bayer8|checker`, `--dither`) plus light column-to-column error diffusion (`--ed`).

The colours are mixed in linear light, so a channel's average depends on its unordered pair of levels: 0+2 is not 1+1. Level values default to how XRoar draws them (sRGB 2, 71, 166, 253, measured from XRoar's window). `--display rgbtohdmi-ega` uses the RGBtoHDMI analog board's "RrGgBb (EGA)" palette instead (0, 85, 170, 255, from its source code). `--levels` sets any other values.

These options are experimental:
* `--one-palette`: the same palette on both fields, as in the original Wobblemode.
* `--antiphase W`: a 256-state encoder that lets neighbouring lines flicker in opposite phase.

## Differences from the original Wobblemode

* **Line shift:** the GIME vertical offset register instead of the SAM V2 / 70–71 HS timing trick.
* **Pixel format:** 4bpp pixels instead of the semigraphics and character-ROM codebook. The 320×225 mode gives one pixel per nibble.
* **Palettes:** two palettes of 16 chosen from 64 per picture, swapped every field, instead of the fixed VDG tones.
* **Kernel:** writes the palette every field.
* **Encoder:** the write-up's "gradient-adaptive error diffusion" and its flicker scoring are not described in detail, so they are not reproduced. The flicker penalty is this project's own.

## Verification status

**Measured in XRoar 1.13.1** (CoCo 3, RGB):
* VIEW16 (DSPHE, DCHRTE, DSPHX, DCHRTX): 10 captures each matched the encoded picture exactly, and all 10 were identical to each other.
* Every capture of SPHERES, CHART, LEVELS and FLICKER matched the encoder's model of field A or field B exactly, pixel for pixel, with all 225 lines visible.
* Captures alternated between the fields while the wobble was on.
* With the wobble off (SPHERES, 97 timestamped captures over 5.2 s): field A for about 1.0 s after the key press, then B, A, B, A, with each switch 0.96–1.03 s after the last (capture timing accurate to about ±0.05 s). After SPACE again, the fields alternated every field.
* `FLKTEST`: for pairs 1–8, the patch showed exactly that pair's colours and the marker followed SPACE. Pairs 9–16 were not stepped through in XRoar.

**Observed on real hardware** (CoCo 3 → RGBtoHDMI → IPS LCD): the flicker findings above. These are visual judgements on one display, not instrument measurements.

**Assumed, not measured:**
* That a real GIME latches the vertical offset late enough after the FS falling edge. XRoar's model latches it 7 lines after FS falls. The real-hardware runs worked, but their timing was not measured.
* That XRoar's level values match a real monitor.

**Untested:** CRT displays; loading from a real floppy.

## Open questions

* On the test display, some pairs with large hue changes (green against magenta) looked steadier than smaller brightness changes. A per-channel brightness model fitted to those observations did not hold up against the `LEVELS` card. We don't yet have a model that predicts what looks steady.
* Could the two palettes be built as brightness "ladders", so that brightness can change down the screen with no field-to-field difference? Under investigation.

## Credits

* **Wobblemode**, the technique this demo is based on: **Simon Jonassen**, who created it and wrote the display kernel for the stock CoCo 1/2.
* **Wobblemode's subpixel encoder and conversion tools** (CoCo 1/2): **John Christopher**, working with Simon Jonassen.
* The description we followed: their write-up *"Wobblemode: High-Color Subpixel Display Synthesis on the Stock TRS-80 Color Computer 1 & 2"*.

This repo is an independent CoCo 3 implementation based on that write-up. It contains no code, data or pictures from the original. The kernel, encoder and test pictures were written for this project. [Differences from the original Wobblemode](#differences-from-the-original-wobblemode) lists where it departs from the write-up.

## Licence

* **Software** (`src/`, `tools/`, `build.sh`): GPL-3.0-or-later. See [`LICENSE`](LICENSE).
* **Documentation and pictures** (`README.md`, `CHANGELOG.md`, `docs/`): CC BY-SA 4.0. See [`LICENSE-CC-BY-SA-4.0.txt`](LICENSE-CC-BY-SA-4.0.txt).

Copyright (C) 2026 coco-workshop. The licences cover this project's own work only. They make no claim on the original Wobblemode by Simon Jonassen and John Christopher.
