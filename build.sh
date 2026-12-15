#!/bin/sh
# build.sh - source pictures -> encoded .WOB -> SPHERES.BIN, CHART.BIN, WOBBLE.DSK
# SPDX-License-Identifier: GPL-3.0-or-later
#            plus the display test tools -> TESTS.DSK
set -e
cd "$(dirname "$0")"
mkdir -p build out src_img
gcc -O3 -march=native -ffast-math -shared -fPIC -o tools/libwobcore.so tools/wobcore.c -lm
python3 tools/scenes.py src_img
lwasm -9 -f decb -o build/KERNEL.BIN --list=build/wobble.lst src/wobble.asm
for n in spheres chart; do
  N=$(echo $n | tr a-z A-Z)
  python3 tools/wobenc.py src_img/$n.png out/$N.WOB --preview out/$n --sweeps 4
  python3 tools/flickstat.py out/$N.WOB
  python3 tools/mkbin.py bin build/KERNEL.BIN out/$N.WOB build/$N.BIN
done
python3 tools/mkbin.py dsk build/WOBBLE.DSK build/SPHERES.BIN build/CHART.BIN

# test tools
lwasm -9 -f decb -o build/FLKTEST.BIN --list=build/flktest.lst src/flktest.asm
python3 tools/levelcard.py out/LEVELS.WOB > /dev/null
python3 tools/mkbin.py bin build/KERNEL.BIN out/LEVELS.WOB build/LEVELS.BIN
python3 tools/flickcard.py out/FLICKER.WOB > /dev/null
python3 tools/mkbin.py bin build/KERNEL.BIN out/FLICKER.WOB build/FLICKER.BIN
python3 tools/mkbin.py dsk build/TESTS.DSK build/FLKTEST.BIN build/LEVELS.BIN build/FLICKER.BIN

# plain 16-colour dithered pictures (VIEW16), for the RGBtoHDMI EGA palette (E) and XRoar (X)
gcc -O3 -march=native -ffast-math -shared -fPIC -o tools/libdithercore.so tools/dithercore.c -lm
lwasm -9 -f decb -o build/VIEW16.BIN --list=build/view16.lst src/view16.asm
for n in spheres chart; do
  for d in rgbtohdmi-ega xroar; do
    S=$([ $n = spheres ] && echo DSPH || echo DCHRT)$([ $d = xroar ] && echo X || echo E)
    python3 tools/dither16.py src_img/$n.png out/$S.WOB --preview out/$S.png --display $d
    python3 tools/mkbin.py bin build/VIEW16.BIN out/$S.WOB build/$S.BIN
  done
done
python3 tools/mkbin.py dsk build/DITHER.DSK build/DSPHE.BIN build/DCHRTE.BIN build/DSPHX.BIN build/DCHRTX.BIN
