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
