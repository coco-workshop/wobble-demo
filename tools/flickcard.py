#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flickcard - flicker threshold test card for the wobble kernel (.WOB out).

16 solid patches in a 4x4 grid, read left to right, top to bottom.  Patch k is palette
index k on every row, so it shows colour PA[k] on field A and PB[k] on field B: pure 30 Hz
flicker, no dithering, no line shift effects.  Patches are ordered by rising field-to-field
difference in L*; the list of pairs and their L* difference is printed.
usage: flickcard.py OUT.WOB [--levels a,b,c,d]"""
import sys, argparse
import numpy as np
sys.path.insert(0, __import__('os').path.dirname(__file__))
from wobenc import Model, lin_to_lab, H, W
ap = argparse.ArgumentParser(); ap.add_argument('out')
ap.add_argument('--layout', default='', help='16 comma-separated patch numbers, by screen position')
ap.add_argument('--levels', default='2,71,166,253')
a = ap.parse_args()
m = Model([int(v) for v in a.levels.split(',')])
lab = lin_to_lab(m.lin)
mixL = lin_to_lab(m.mix_lin)[..., 0]
targets = [0, 2, 4, 6, 8, 10, 12, 14, 17, 20, 24, 28, 33, 38, 44, 52]
PA, PB, got = [], [], []
dl = np.abs(lab[:, None, 0] - lab[None, :, 0])
mix = lin_to_lab(m.mix_lin)
used = set()
for t in targets:
    # pair with |dL*| closest to t, mix near mid-tone and low in chroma; no repeats
    score = (dl - t) ** 2 * 40 + 0.2 * ((mix[..., 0] - 55) ** 2 + mix[..., 1] ** 2 + mix[..., 2] ** 2)
    for (u, v) in used:
        score[u, v] = score[v, u] = np.inf
    i, j = np.unravel_index(np.argmin(score), score.shape)
    used.add((i, j))
    PA.append(i); PB.append(j); got.append(dl[i, j])
PA = np.array(PA); PB = np.array(PB)
buf = np.zeros((H + 1, W), dtype=np.uint8)
order = [int(v) - 1 for v in a.layout.split(',')] if a.layout else list(range(16))
for pos, k in enumerate(order):
    r, c = divmod(pos, 4)
    y0, y1 = r * (H + 1) // 4, (r + 1) * (H + 1) // 4
    x0, x1 = c * 80, (c + 1) * 80
    buf[y0:y1, x0 + 4:x1 - 4] = k            # 4-pixel gaps between columns
for k in range(16):
    print(f"patch {k + 1:2d}: field A {m.gime[PA[k]]:02X}  field B {m.gime[PB[k]]:02X}  "
          f"dL* {got[k]:5.1f}  mixed L* {lin_to_lab(m.mix_lin[PA[k], PB[k]])[0]:5.1f}")
# the gaps use index 0 = patch 1 (dL* 0), so they are steady
hi = buf[:, 0::2]; lo = buf[:, 1::2]
open(a.out, 'wb').write(bytes(m.gime[PA]) + bytes(m.gime[PB]) + ((hi << 4) | lo).astype(np.uint8).tobytes())
