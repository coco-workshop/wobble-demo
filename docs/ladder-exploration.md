# Exploration: brightness "ladders" (branch explore/ladder)

## Question
Can the two palettes be built so that every screen line has (nearly) the same brightness on
both fields, while brightness still changes down the picture? That would remove the 30 Hz
flicker, including the edge shimmer from the 1-line shift.

## Method
`wobenc.py --cap C` forbids every (PA, PB) pair whose field-to-field difference exceeds C L*
(XRoar level model). The palette search then builds palettes around that constraint.
`--init-from` seeds the search from another picture's palettes. The scores are mean squared
CIELAB error against the source, measured on every 4th column, with no dithering and no
flicker term.

## Results (2026-12-14)

| | SPHERES | CHART | colours on screen (S / C) |
|---|---|---|---|
| plain 16 colours, no wobble | 357 | 446 | 16 / 16 |
| v0.1.0 setting (`--flicker 0.1`) | 98 | - | 102 / 126 |
| v0.2.0 default (`--flicker 4`) | 133 | 187 | 49 / 75 |
| cap 2 L* (seeded from v0.2.0) | 373 | 1147 | 14 / 16 |
| cap 3 L* | 337 | 1006 | 18 / 18 |

Over all 64 GIME colours, 248 ordered pairs differ by 2 L* or less (152 distinct averaged
colours). The pool of steady pairs exists, but one picture can only use 16 + 16 palette entries.

## Why it fails
With a hard cap, line y needs L(PA[s_y]) = L(PB[s_y+1]). Brightness can then change down a
column only through the gap between the A and B brightness of the slot in use. With 16 slots,
that allows only a few brightness steps, each at most one step per line. Sharp vertical edges
spread over several lines, and each brightness level gets only a few hues. The result is no
better than a plain 16-colour picture, and much worse for CHART.

## Caveats
- The palette search is greedy. A purpose-built ladder optimiser could do somewhat better, but
  the limit above is structural.
- The cap uses XRoar's brightness model, which did not reliably predict which pairs looked
  steady on the test display (RGBtoHDMI -> IPS LCD).

## Conclusion
A steady ladder costs more picture quality than it gains: it isn't worth pursuing. Of
everything measured, the v0.2.0 default (some edge shimmer) is the only one clearly better
than plain 16 colours.
