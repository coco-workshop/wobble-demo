#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""levelcard - steady GIME level test card (.WOB, same palette on both fields).
4 bands top to bottom: red, green, blue, grey; 4 columns left to right: level 0,1,2,3.
usage: levelcard.py OUT.WOB"""
import sys
import numpy as np
sys.path.insert(0, __import__('os').path.dirname(__file__))
from wobenc import gime_value, H, W
pal = []
for ch in range(4):
    for l in range(4):
        rgb = [l if (ch == 3 or ch == c) else 0 for c in range(3)]
        pal.append(gime_value(*rgb))
buf = np.zeros((H + 1, W), dtype=np.uint8)
for k in range(16):
    ch, l = divmod(k, 4)
    y0, y1 = ch * (H + 1) // 4, (ch + 1) * (H + 1) // 4
    buf[y0:y1, l * 80:(l + 1) * 80] = k
hi, lo = buf[:, 0::2], buf[:, 1::2]
open(sys.argv[1], 'wb').write(bytes(pal) * 2 + ((hi << 4) | lo).astype(np.uint8).tobytes())
print(" ".join(f"{v:02X}" for v in pal))
