#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""wobenc - encode a picture for the CoCo 3 "wobble" display (320x225, the GIME's tallest 16-colour mode).

Based on Wobblemode (CoCo 1/2) by Simon Jonassen, encoder and tooling by John Christopher;
this is an independent CoCo 3 implementation.

How the display works (see README): one 4bpp frame buffer of 226 rows is shown with the GIME
vertical offset alternating between row 0 (field A, palette PA) and row 1 (field B, palette PB)
on every 60 Hz field.  Screen line y therefore shows

    field A: PA[buf[y][x]]      field B: PB[buf[y+1][x]]

and the eye sees the average of the two.  Every screen line is a pair of palette indices, so a
line can show any of the 16 x 16 = 256 (PA, PB) pairs, built from the GIME's 64-colour palette.

Encoding per column is a chain (row y is the field-B colour of line y-1 and the field-A colour
of line y), so it is solved exactly with a Viterbi pass over 16 states per row (wobcore.c).
The cost is CIELAB error plus a penalty on the field-to-field L* difference of each pixel
(--flicker).  The two palettes come from a greedy search over the 64 GIME colours.

Flicker: the default weight (4) keeps the two fields close in brightness, which was needed
for a steady picture on an IPS LCD (see README).  --flicker 0.1 reproduces v0.1.0 (more
colours, heavy 30 Hz flicker).  --one-palette and --antiphase are experimental options.

Usage:
  wobenc.py IN.png OUT.WOB [--preview PREFIX] [--flicker W] [--dither A] [--kernel K]
            [--ed S] [--sweeps N] [--display xroar|rgbtohdmi-ega] [--levels a,b,c,d]
            [--one-palette] [--antiphase W]

OUT.WOB layout: PA (16 bytes, GIME palette values) | PB (16 bytes) | 226 rows x 160 bytes.
"""
import argparse
import numpy as np
from PIL import Image

W, H = 320, 225
ROWS = H + 1


# ---------------------------------------------------------------- colour model
def srgb_to_lin(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def lin_to_srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


_M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
_WP = np.array([0.95047, 1.0, 1.08883])


def lin_to_lab(c):
    xyz = (c @ _M.T) / _WP
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    L = 116 * f[..., 1] - 16
    a = 500 * (f[..., 0] - f[..., 1])
    b = 200 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], -1)


def gime_value(r, g, b):
    """GIME palette byte for 2-bit levels r,g,b: bits 5..0 = R1 G1 B1 R0 G0 B0."""
    return ((r >> 1) << 5) | ((g >> 1) << 4) | ((b >> 1) << 3) | ((r & 1) << 2) | ((g & 1) << 1) | (b & 1)


# On-screen sRGB value of GIME levels 0..3 for known display paths.
#   xroar         : XRoar 1.13.1, measured from its window
#   rgbtohdmi-ega : RGBtoHDMI analog board, palette "RrGgBb (EGA)" (00/55/AA/FF per channel,
#                   from its source, src/osd.c; assumes the high comparator feeds the upper bit)
DISPLAYS = {"xroar": (2, 71, 166, 253), "rgbtohdmi-ega": (0, 85, 170, 255)}


def levels_from_args(display, levels):
    """--levels a,b,c,d wins; otherwise the named --display."""
    if levels:
        return [int(v) for v in levels.split(",")]
    return list(DISPLAYS[display])


class Model:
    def __init__(self, levels):
        lv = srgb_to_lin(np.array(levels) / 255.0)
        idx = np.arange(64)
        self.rgb = np.stack([idx // 16, (idx // 4) % 4, idx % 4], -1)     # colour c -> (r,g,b) levels
        self.lin = lv[self.rgb]                                             # (64,3) linear
        self.gime = np.array([gime_value(*t) for t in self.rgb], dtype=np.uint8)
        mix = (self.lin[:, None, :] + self.lin[None, :, :]) / 2             # (64,64,3)
        self.mix_lin = mix
        self.mix_lab = lin_to_lab(mix)
        Ls = lin_to_lab(self.lin)[:, 0]
        self.L = Ls
        self.flick = (Ls[:, None] - Ls[None, :]) ** 2                       # (64,64) luminance flicker


# ---------------------------------------------------------------- encoder
def _bayer(n):
    m = np.array([[0]])
    while m.shape[0] < n:
        m = np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]])
    return m / m.size - (m.size - 1) / (2 * m.size)


KERNELS = {"bayer2": _bayer(2), "bayer4": _bayer(4), "bayer8": _bayer(8),
           "checker": np.array([[-0.25, 0.25], [0.25, -0.25]])}


def kmeans(x, k, iters=20, seed=1):
    rng = np.random.default_rng(seed)
    c = x[rng.choice(len(x), k, replace=False)]
    for _ in range(iters):
        d = ((x[:, None, :] - c[None]) ** 2).sum(-1)
        a = d.argmin(1)
        for j in range(k):
            if (a == j).any():
                c[j] = x[a == j].mean(0)
    return c


def init_palettes(tlab, m, wf, one_palette=False):
    cent = kmeans(tlab.reshape(-1, 3)[::7].copy(), 16)
    if one_palette:
        lab64 = lin_to_lab(m.lin)
        P = np.array([int(np.argmin(((lab64 - c) ** 2).sum(-1))) for c in cent], dtype=np.int64)
        return P, P.copy()
    PA = np.zeros(16, dtype=np.int64)
    PB = np.zeros(16, dtype=np.int64)
    for i, c in enumerate(cent):
        d = ((m.mix_lab - c) ** 2).sum(-1) + wf * m.flick
        a, b = np.unravel_index(np.argmin(d), d.shape)
        PA[i], PB[i] = a, b
    return PA, PB


_LIB = None


def lib():
    global _LIB
    if _LIB is None:
        import ctypes, os
        _LIB = ctypes.CDLL(os.path.join(os.path.dirname(os.path.abspath(__file__)), "libwobcore.so"))
        _LIB.wob_encode.restype = ctypes.c_double
        fp = np.ctypeslib.ndpointer(dtype=np.float32, flags="C_CONTIGUOUS")
        _LIB.wob_encode.argtypes = [ctypes.c_int, ctypes.c_int, fp, fp, fp, fp, ctypes.c_float,
                                    np.ctypeslib.ndpointer(dtype=np.uint8, flags="C_CONTIGUOUS")]
        _LIB.wob_encode_lp.restype = ctypes.c_double
        _LIB.wob_encode_lp.argtypes = [ctypes.c_int, ctypes.c_int, fp, fp, fp, fp, ctypes.c_float,
                                       ctypes.c_float, ctypes.c_float, ctypes.c_float,
                                       np.ctypeslib.ndpointer(dtype=np.uint8, flags="C_CONTIGUOUS")]
    return _LIB


def c_encode(tlin, PA, PB, m, wf, ed):
    h, w = tlin.shape[:2]
    pl = np.ascontiguousarray(m.mix_lin[PA[:, None], PB[None, :]].reshape(256, 3), dtype=np.float32)
    pb = np.ascontiguousarray(m.mix_lab[PA[:, None], PB[None, :]].reshape(256, 3), dtype=np.float32)
    pf = np.ascontiguousarray((wf * m.flick[PA[:, None], PB[None, :]]).reshape(256), dtype=np.float32)
    buf = np.zeros((h + 1, w), dtype=np.uint8)
    cost = lib().wob_encode(w, h, np.ascontiguousarray(tlin, dtype=np.float32), pl, pb, pf, ed, buf)
    return buf, cost


def c_encode_lp(tlin, PA, PB, m, wraw, wlp, hlp, ed):
    h, w = tlin.shape[:2]
    pl = np.ascontiguousarray(m.mix_lin[PA[:, None], PB[None, :]].reshape(256, 3), dtype=np.float32)
    pb = np.ascontiguousarray(m.mix_lab[PA[:, None], PB[None, :]].reshape(256, 3), dtype=np.float32)
    dl = np.ascontiguousarray((m.L[PA][:, None] - m.L[PB][None, :]).reshape(256), dtype=np.float32)
    buf = np.zeros((h + 1, w), dtype=np.uint8)
    cost = lib().wob_encode_lp(w, h, np.ascontiguousarray(tlin, dtype=np.float32), pl, pb, dl,
                               wraw, wlp, hlp, ed, buf)
    return buf, cost


def search_palettes(tlin, PA, PB, m, wf, sweeps, log, one_palette=False):
    """Greedy local search: try every GIME colour in every palette slot, keep improvements.
    Columns are independent without error diffusion, so a column subsample is used."""
    sub = np.ascontiguousarray(tlin[:, ::4])
    _, best = c_encode(sub, PA, PB, m, wf, 0.0)
    log(f"  palette search start: cost/pixel {best / sub[..., 0].size:.2f}")
    for sw in range(sweeps):
        improved = False
        for which in ((0,) if one_palette else (0, 1)):
            for k in range(16):
                P = PA if which == 0 else PB
                keep = P[k]
                for c in range(64):
                    if c == keep:
                        continue
                    P[k] = c
                    if one_palette:
                        PB[k] = c
                    _, cost = c_encode(sub, PA, PB, m, wf, 0.0)
                    if cost < best - 1e-6:
                        best, keep, improved = cost, c, True
                P[k] = keep
                if one_palette:
                    PB[k] = keep
        log(f"  sweep {sw}: cost/pixel {best / sub[..., 0].size:.2f}")
        if not improved:
            break
    return PA, PB


def encode(img_srgb, m, wf=0.1, ed=0.8, dither=0.0, sweeps=3, log=print, wlp=0.0, wraw=0.0, hlp=0.0, one_palette=False, kernel="bayer4"):
    tlin = srgb_to_lin(img_srgb / 255.0)
    tlab = lin_to_lab(tlin)
    PA, PB = init_palettes(tlab, m, wf, one_palette)
    PA, PB = search_palettes(tlin, PA, PB, m, wf, sweeps, log, one_palette)
    if dither:
        # ordered offset in sRGB space, 'dither' x one 1/6 mixing step; breaks up the
        # vertical streaks that column-only error diffusion leaves
        ys, xs = np.mgrid[0:H, 0:W]
        k = KERNELS[kernel]
        s = lin_to_srgb(tlin) + dither * k[ys % k.shape[0], xs % k.shape[1]][..., None] / 6.0
        tlin = srgb_to_lin(np.clip(s, 0, 1))
    if wlp > 0:
        buf, _ = c_encode_lp(tlin, PA, PB, m, wraw, wlp, hlp, ed)
    else:
        buf, _ = c_encode(tlin, PA, PB, m, wf, ed)
    return buf, PA, PB


def render(buf, PA, PB, m):
    """Return (fieldA, fieldB, perceived) as sRGB uint8 images."""
    fa = m.lin[PA[buf[:H]]]
    fb = m.lin[PB[buf[1:]]]
    to8 = lambda c: (lin_to_srgb(c) * 255 + 0.5).astype(np.uint8)
    return to8(fa), to8(fb), to8((fa + fb) / 2)


def pack(buf, PA, PB, m):
    hi = buf[:, 0::2].astype(np.uint8)
    lo = buf[:, 1::2].astype(np.uint8)
    data = ((hi << 4) | lo).astype(np.uint8)
    return bytes(m.gime[PA]) + bytes(m.gime[PB]) + data.tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("inp")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--flicker", type=float, default=4.0,
                    help="luminance-flicker penalty weight (default 4: steady on an LCD; 0.1 = v0.1.0)")
    ap.add_argument("--antiphase", type=float, default=0.0,
                    help="weight on low-passed (local) flicker; >0 selects the 256-state encoder that "
                         "lets neighbouring pixels flicker in opposite phase")
    ap.add_argument("--raw-flicker", type=float, default=0.0,
                    help="with --antiphase: weight on each pixel's own flicker")
    ap.add_argument("--antiphase-h", type=float, default=0.0,
                    help="with --antiphase: share of the low-pass taken from the left neighbour (0 = vertical only)")
    ap.add_argument("--one-palette", action="store_true",
                    help="same palette on both fields, as in the original Wobblemode (only the 1-line shift)")
    ap.add_argument("--kernel", default="bayer4", choices=["bayer2", "bayer4", "bayer8", "checker"],
                    help="ordered dither kernel")
    ap.add_argument("--ed", type=float, default=0.3, help="column error-diffusion strength (0 = off)")
    ap.add_argument("--dither", type=float, default=1.0, help="ordered dither amplitude (0 = off)")
    ap.add_argument("--sweeps", type=int, default=3, help="palette search sweeps")
    ap.add_argument("--display", default="xroar", choices=sorted(DISPLAYS),
                    help="display path whose level values to use (default xroar)")
    ap.add_argument("--levels", default=None,
                    help="sRGB value of GIME levels 0..3 as a,b,c,d (overrides --display)")
    a = ap.parse_args()
    m = Model(levels_from_args(a.display, a.levels))
    img = np.asarray(Image.open(a.inp).convert("RGB").resize((W, H), Image.LANCZOS), dtype=np.float64)
    print(f"{a.inp}:")
    buf, PA, PB = encode(img, m, a.flicker, a.ed, a.dither, a.sweeps, wlp=a.antiphase, wraw=a.raw_flicker, hlp=a.antiphase_h, one_palette=a.one_palette, kernel=a.kernel)
    a_lv = m.rgb[PA[buf[:H]]].reshape(-1, 3)
    b_lv = m.rgb[PB[buf[1:]]].reshape(-1, 3)
    # light adds, so a channel's average depends on its unordered pair of levels
    # (0+2 is not 1+1): 10 values per channel, 1000 possible averaged colours in all
    key = np.concatenate([np.minimum(a_lv, b_lv), np.maximum(a_lv, b_lv)], 1)
    mixes = len(np.unique(key, axis=0))
    lines = len(np.unique(buf[:H].astype(int) * 16 + buf[1:], axis=None))
    print(f"  distinct perceived (averaged) colours on screen: {mixes}  (index pairs used: {lines}/256)")
    with open(a.out, "wb") as f:
        f.write(pack(buf, PA, PB, m))
    if a.preview:
        fa, fb, pv = render(buf, PA, PB, m)
        Image.fromarray(fa).save(a.preview + "_fieldA.png")
        Image.fromarray(fb).save(a.preview + "_fieldB.png")
        Image.fromarray(pv).save(a.preview + "_mix.png")
        # 16-colour reference: field A palette only, best single-palette mapping
        print("  PA:", " ".join(f"{v:02X}" for v in m.gime[PA]))
        print("  PB:", " ".join(f"{v:02X}" for v in m.gime[PB]))


if __name__ == "__main__":
    main()
