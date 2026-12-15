# Changelog

## Unreleased (branch display-levels)
- `--display xroar|rgbtohdmi-ega` in wobenc.py and flickstat.py selects the on-screen level
  values by name: XRoar (2, 71, 166, 253, measured) or the RGBtoHDMI analog board with
  palette "RrGgBb (EGA)" (0, 85, 170, 255, from its source). `--levels` still overrides.
  Default unchanged (xroar); default build output identical to v0.2.0
- VIEW16 (src/view16.asm): plain 16-colour 320x225 viewer, no temporal mixing
- tools/dither16.py + dithercore.c: spatial dither encoder (serpentine Floyd-Steinberg in
  linear light, palette search scored on blurred CIELAB error)
- DITHER.DSK: SPHERES and CHART dithered for the RGBtoHDMI EGA palette and for XRoar

## v0.2.0 - 2026-12-14
- Default encoder setting keeps the two fields close in brightness (`--flicker 4`): v0.1.0
  flickered heavily on a real CoCo 3 -> RGBtoHDMI -> IPS LCD. Some edge shimmer remains (see README)
- New encoder options: `--one-palette` (as in the original Wobblemode), `--kernel`
  (bayer2/4/8, checker), `--antiphase` (experimental)
- Colour count reports distinct averaged colours (unordered level pairs per channel)
- With the wobble off (SPACE), the two fields are shown one at a time, switching every
  second (60 fields), instead of field A only
- Test tools on TESTS.DSK: FLKTEST (single-patch flicker test), LEVELS, FLICKER
- tools: flickstat.py, levelcard.py, flickcard.py, xcheck.py, xpreview.py
- README: flicker findings, differences from the original, verification status
- Credits for Wobblemode (Simon Jonassen; encoder and tooling John Christopher); full licence
  texts: LICENSE (GPL-3.0) and LICENSE-CC-BY-SA-4.0.txt (documentation)

## v0.1.0 - 2026-12-14
- First version (not published in a repo): GIME 320x225x16 line-pair display
  (vertical offset + palette swap per field), encoder, BIN/DSK builder, SPHERES and CHART
