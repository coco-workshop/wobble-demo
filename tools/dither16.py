#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""dither16 - plain 16-colour picture for the CoCo 3 (320x225), spatial dithering only.

No temporal mixing: one palette and one picture, shown with VIEW16, so nothing flickers.

  * 16 colours chosen from the GIME's 64: k-means in CIELAB, snapped to GIME colours, then a
    greedy search that tries every GIME colour in every slot and keeps improvements, scored
    on the dithered result (--sweeps).
  * Serpentine Floyd-Steinberg error diffusion in linear light, nearest colour by CIELAB
    distance (dithercore.c).
  * Score: "perceived error" = both images blurred in linear light (Gaussian, sigma 1 px,
    a stand-in for the eye blending neighbouring dots), then mean squared CIELAB difference.

Usage:
  dither16.py IN.png OUT.WOB [--preview OUT.png] [--display xroar|rgbtohdmi-ega]
              [--levels a,b,c,d] [--sweeps N] [--strength S]

OUT.WOB uses the wobble layout so tools/mkbin.py can package it: palette (16 bytes) twice,
then 226 rows x 160 bytes (row 225 unused by VIEW16).
"""
import argparse, ctypes, os, sys
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wobenc import (Model, DISPLAYS, levels_from_args, srgb_to_lin, lin_to_srgb, lin_to_lab,
                    kmeans, W, H)

_LIB = None


def lib():
    global _LIB
    if _LIB is None:
        _LIB = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), "libdithercore.so"))
        fp = np.ctypeslib.ndpointer(dtype=np.float32, flags="C_CONTIGUOUS")
        _LIB.fs.argtypes = [ctypes.c_int, ctypes.c_int, fp, fp, ctypes.c_int, ctypes.c_float,
                            np.ctypeslib.ndpointer(dtype=np.uint8, flags="C_CONTIGUOUS")]
    return _LIB


def dither(tlin, P, m, strength=1.0):
    """Returns the index image (H,W) for palette P (indices into the 64 GIME colours)."""
    h, w = tlin.shape[:2]
    out = np.zeros((h, w), np.uint8)
    lib().fs(w, h, np.ascontiguousarray(tlin, np.float32),
             np.ascontiguousarray(m.lin[P], np.float32), len(P), strength, out)
    return out


def _gauss(img, sigma=1.0):
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    p = np.pad(img, ((r, r), (0, 0), (0, 0)), mode="edge")
    img = sum(k[i] * p[i:i + img.shape[0]] for i in range(2 * r + 1))
    p = np.pad(img, ((0, 0), (r, r), (0, 0)), mode="edge")
    return sum(k[i] * p[:, i:i + img.shape[1]] for i in range(2 * r + 1))


def perceived_error(a_lin, b_lin):
    d = lin_to_lab(_gauss(a_lin)) - lin_to_lab(_gauss(b_lin))
    return float((d * d).sum(-1).mean())


def choose_palette(tlin, m, sweeps, strength, log=print):
    lab64 = lin_to_lab(m.lin)
    cent = kmeans(lin_to_lab(tlin).reshape(-1, 3)[::5].copy(), 16)
    P = np.array([int(np.argmin(((lab64 - c) ** 2).sum(-1))) for c in cent], dtype=np.int64)
    score = lambda P: perceived_error(m.lin[P][dither(tlin, P, m, strength)], tlin)
    best = score(P)
    log(f"  start: perceived error {best:.1f}")
    for sw in range(sweeps):
        improved = False
        for k in range(16):
            keep = P[k]
            for c in range(64):
                if c == keep:
                    continue
                P[k] = c
                e = score(P)
                if e < best - 1e-9:
                    best, keep, improved = e, c, True
            P[k] = keep
        log(f"  sweep {sw}: perceived error {best:.1f}")
        if not improved:
            break
    return P, best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--display", default="xroar", choices=sorted(DISPLAYS))
    ap.add_argument("--levels", default=None)
    ap.add_argument("--sweeps", type=int, default=2)
    ap.add_argument("--strength", type=float, default=1.0, help="error diffusion strength")
    a = ap.parse_args()
    m = Model(levels_from_args(a.display, a.levels))
    img = np.asarray(Image.open(a.inp).convert("RGB").resize((W, H), Image.LANCZOS), dtype=np.float64)
    tlin = srgb_to_lin(img / 255.0)
    print(f"{a.inp} ({a.display if not a.levels else a.levels}):")
    P, err = choose_palette(tlin, m, a.sweeps, a.strength)
    idx = dither(tlin, P, m, a.strength)
    print(f"  palette: {' '.join(f'{v:02X}' for v in m.gime[P])}   colours used: {len(np.unique(idx))}")
    buf = np.zeros((H + 1, W), dtype=np.uint8)
    buf[:H] = idx
    pal = bytes(m.gime[P])
    data = ((buf[:, 0::2] << 4) | buf[:, 1::2]).astype(np.uint8)
    with open(a.out, "wb") as f:
        f.write(pal + pal + data.tobytes())
    if a.preview:
        Image.fromarray((lin_to_srgb(m.lin[P][idx]) * 255 + 0.5).astype(np.uint8)).save(a.preview)


if __name__ == "__main__":
    main()
