#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""xcheck - compare XRoar window captures with the encoder's model of fields A and B.
usage: xcheck.py PICTURE.WOB CAP.png [CAP.png ...]   (captures of a 640x480 XRoar window at 192,144)"""
import sys
import numpy as np
from PIL import Image
LV = np.array([2, 71, 166, 253])      # XRoar's on-screen sRGB value for GIME levels 0..3 (measured)
w = open(sys.argv[1], 'rb').read()
PA = np.array(list(w[:16])); PB = np.array(list(w[16:32]))
d = np.frombuffer(w[32:], dtype=np.uint8).reshape(226, 160)
idx = np.zeros((226, 320), int); idx[:, 0::2] = d >> 4; idx[:, 1::2] = d & 15
def rgb(g):
    return np.stack([LV[((g >> 4) & 2) | ((g >> 2) & 1)], LV[((g >> 3) & 2) | ((g >> 1) & 1)], LV[((g >> 2) & 2) | (g & 1)]], -1)
fa = rgb(PA[idx[:225]]); fb = rgb(PB[idx[1:226]])
for f in sys.argv[2:]:
    c = np.asarray(Image.open(f).convert('RGB')).astype(int)[144:624, 192:832]
    best = None
    for o in range(-40, 60):
        ys = np.arange(225) * 2 + o
        ok = (ys >= 0) & (ys < 480)
        s = c[ys[ok]][:, 0::2]
        ea = np.mean(np.all(s == fa[ok], -1)); eb = np.mean(np.all(s == fb[ok], -1))
        cand = (max(ea, eb), o, 'A' if ea > eb else 'B', ok.sum())
        best = max(best, cand) if best else cand
    print(f"{f}: field {best[2]} exact-pixel match {best[0]*100:.2f}% at y offset {best[1]} ({best[3]} lines visible)")
