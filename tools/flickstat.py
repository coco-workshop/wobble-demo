#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""flickstat - field-to-field luminance difference of a .WOB (what flickers at 30 Hz).
usage: flickstat.py PICTURE.WOB [--display xroar|rgbtohdmi-ega] [--levels a,b,c,d]
Reports, in CIE L* units: RMS of the per-pixel A-B difference, RMS after a 3x3 box blur
(large-area flicker the eye sees from viewing distance), and the share of pixels whose
blurred difference exceeds 5 and 10 L*."""
import sys, argparse
import numpy as np
sys.path.insert(0, __import__('os').path.dirname(__file__))
from wobenc import Model, H, DISPLAYS, levels_from_args
ap = argparse.ArgumentParser(); ap.add_argument('wob')
ap.add_argument('--display', default='xroar', choices=sorted(DISPLAYS)); ap.add_argument('--levels', default=None)
a = ap.parse_args()
m = Model(levels_from_args(a.display, a.levels))
w = open(a.wob, 'rb').read()
inv = {int(g): c for c, g in enumerate(m.gime)}
PA = np.array([inv[b] for b in w[:16]]); PB = np.array([inv[b] for b in w[16:32]])
d = np.frombuffer(w[32:], dtype=np.uint8).reshape(H + 1, 160)
idx = np.zeros((H + 1, 320), int); idx[:, 0::2] = d >> 4; idx[:, 1::2] = d & 15
from wobenc import lin_to_lab
La = lin_to_lab(m.lin[PA[idx[:H]]])[..., 0]; Lb = lin_to_lab(m.lin[PB[idx[1:]]])[..., 0]
df = La - Lb
p = np.pad(df, 1, mode='edge')
bl = sum(p[i:i + H, j:j + 320] for i in range(3) for j in range(3)) / 9
print(f"{a.wob}: raw RMS {np.sqrt((df**2).mean()):.1f}  blurred RMS {np.sqrt((bl**2).mean()):.1f}  "
      f"blurred>5: {np.mean(np.abs(bl)>5)*100:.0f}%  >10: {np.mean(np.abs(bl)>10)*100:.0f}%")
