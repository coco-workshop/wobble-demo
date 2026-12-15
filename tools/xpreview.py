#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""xpreview - doc pictures from XRoar captures: source, field A, field B and their
linear-light average (what the two fields add up to), each 640x450.
usage: xpreview.py NAME PICTURE.WOB SOURCE.png CAPDIR OUTDIR"""
import sys, glob, subprocess, os
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(__file__))
from wobenc import srgb_to_lin, lin_to_srgb
name, wob, src, cap, out = sys.argv[1:6]
xc = os.path.join(os.path.dirname(__file__), 'xcheck.py')
def crop(f, o=15):
    return np.asarray(Image.open(f).convert('RGB')).astype(float)[144:624, 192:832][o:o + 450:2, 0::2]
def field(want):
    for f in sorted(glob.glob(cap + '/c*.png')):
        r = subprocess.run(['python3', xc, wob, f], capture_output=True, text=True).stdout
        if f'field {want} exact-pixel match 100.00%' in r:
            return crop(f)
    sys.exit(f"no exact field {want} capture in {cap}")
a, b = field('A'), field('B')
mix = lin_to_srgb((srgb_to_lin(a / 255) + srgb_to_lin(b / 255)) / 2) * 255
s = np.asarray(Image.open(src).convert('RGB')).astype(float)
for tag, im in (('source', s), ('xroar_fieldA', a), ('xroar_fieldB', b), ('xroar_mix', mix)):
    Image.fromarray((im + 0.5).astype(np.uint8)).resize((640, 450), Image.NEAREST).save(f'{out}/{name}_{tag}.png')
print(name, 'distinct colours in the averaged XRoar view:',
      len(np.unique((mix + 0.5).astype(np.uint8).reshape(-1, 3), axis=0)))
