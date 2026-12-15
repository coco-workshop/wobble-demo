#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate the two original source pictures for the wobble demo (320x225 RGB PNG).

  spheres.png : ray-traced spheres over a checker floor under a sunset sky
                (smooth shading and gradients: what the extra colours are for)
  chart.png   : colour test card: hue x lightness field, grey ramp, RGB ramps

Usage: scenes.py OUTDIR
"""
import sys, os
import numpy as np
from PIL import Image

W, H = 320, 225
PIXEL_ASPECT = 1.0        # XRoar shows 320x225 with square pixels


def norm(v):
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def sky(d):
    t = np.clip(d[..., 1], -0.2, 1.0)
    top = np.array([0.10, 0.12, 0.45])
    mid = np.array([0.85, 0.35, 0.45])
    hor = np.array([1.00, 0.75, 0.30])
    a = np.clip(t / 0.35, 0, 1)[..., None]
    b = np.clip((t - 0.35) / 0.65, 0, 1)[..., None]
    c = hor * (1 - a) + mid * a
    c = c * (1 - b) + top * b
    sun_dir = norm(np.array([0.3, 0.12, 1.0]))
    s = np.clip((d @ sun_dir), 0, 1)
    c = c + (s ** 400)[..., None] * np.array([1.0, 0.9, 0.6]) * 2.0
    c = c + (s ** 12)[..., None] * np.array([0.6, 0.3, 0.1]) * 0.5
    return c


SPHERES = [  # centre, radius, colour, reflectivity
    (np.array([-1.35, 0.75, 5.0]), 0.75, np.array([0.95, 0.15, 0.12]), 0.25),
    (np.array([0.35, 1.0, 6.2]), 1.0, np.array([0.15, 0.55, 0.95]), 0.45),
    (np.array([1.75, 0.55, 4.6]), 0.55, np.array([1.0, 0.78, 0.2]), 0.6),
    (np.array([-0.2, 0.35, 3.8]), 0.35, np.array([0.2, 0.9, 0.35]), 0.2),
]
LIGHT = norm(np.array([0.3, 0.6, 1.0]) * np.array([1, 1, 1]))
LIGHT = norm(np.array([-0.5, 0.8, -0.3]))


def trace(o, d, depth=0):
    n_rays = d.shape[0]
    t_best = np.full(n_rays, np.inf)
    hit = np.full(n_rays, -1)
    for k, (c, r, _, _) in enumerate(SPHERES):
        oc = o - c
        b = np.sum(oc * d, axis=1)
        cc = np.sum(oc * oc, axis=1) - r * r
        disc = b * b - cc
        ok = disc > 0
        t = np.where(ok, -b - np.sqrt(np.maximum(disc, 0)), np.inf)
        t = np.where(t > 1e-4, t, np.inf)
        better = t < t_best
        t_best[better] = t[better]
        hit[better] = k
    # floor y=0
    with np.errstate(divide="ignore", invalid="ignore"):
        tf = np.where(d[:, 1] < -1e-6, -o[:, 1] / d[:, 1], np.inf)
    floor = (tf < t_best) & (tf > 1e-4)
    col = sky(d)
    p = o + d * np.where(floor, tf, np.where(np.isfinite(t_best), t_best, 0))[:, None]

    def shadow(pts, nrm):
        sh = np.ones(pts.shape[0])
        so = pts + nrm * 1e-3
        for c, r, _, _ in SPHERES:
            oc = so - c
            b = np.sum(oc * LIGHT, axis=1)
            cc = np.sum(oc * oc, axis=1) - r * r
            disc = b * b - cc
            t = -b - np.sqrt(np.maximum(disc, 0))
            sh = np.where((disc > 0) & (t > 0), 0.35, sh)
        return sh

    if floor.any():
        pf = p[floor]
        chk = ((np.floor(pf[:, 0] * 1.0) + np.floor(pf[:, 2] * 1.0)) % 2).astype(float)
        base = np.where(chk[:, None] > 0.5, np.array([0.85, 0.82, 0.78]), np.array([0.25, 0.18, 0.30]))
        nrm = np.tile([0.0, 1.0, 0.0], (pf.shape[0], 1))
        diff = np.clip(nrm @ LIGHT, 0, 1) * shadow(pf, nrm)
        c = base * (0.25 + 0.75 * diff[:, None])
        if depth < 1:
            rd = d[floor] * np.array([1, -1, 1])
            c = c * 0.8 + 0.2 * trace(pf + nrm * 1e-3, rd, depth + 1)
        fog = np.clip((tf[floor] - 4) / 30, 0, 1)[:, None]
        c = c * (1 - fog) + sky(d[floor]) * fog
        col[floor] = c
    sph = (hit >= 0) & ~floor
    if sph.any():
        idx = np.where(sph)[0]
        for k, (cen, r, alb, refl) in enumerate(SPHERES):
            m = idx[hit[idx] == k]
            if m.size == 0:
                continue
            ps = p[m]
            nrm = norm(ps - cen)
            diff = np.clip(nrm @ LIGHT, 0, 1) * shadow(ps, nrm)
            h = norm(LIGHT - d[m])
            spec = np.clip(np.sum(nrm * h, axis=1), 0, 1) ** 60 * (diff > 0.4)
            c = alb * (0.18 + 0.82 * diff[:, None]) + spec[:, None] * 0.9
            if depth < 1:
                rd = d[m] - 2 * np.sum(d[m] * nrm, axis=1)[:, None] * nrm
                c = c * (1 - refl) + refl * trace(ps + nrm * 1e-3, rd, depth + 1)
            col[m] = c
    return col


def spheres():
    ss = 2
    ys, xs = np.mgrid[0:H * ss, 0:W * ss].astype(float)
    u = ((xs + 0.5) / (W * ss) - 0.5) * 2 * (W * PIXEL_ASPECT / H) * 0.55
    v = -((ys + 0.5) / (H * ss) - 0.5) * 2 * 0.55
    d = norm(np.stack([u, v - 0.12, np.ones_like(u)], axis=-1)).reshape(-1, 3)
    o = np.tile([0.0, 1.1, 0.0], (d.shape[0], 1))
    c = trace(o, d).reshape(H * ss, W * ss, 3)
    c = c.reshape(H, ss, W, ss, 3).mean(axis=(1, 3))
    c = np.clip(c, 0, 1) ** (1 / 1.0)
    return (c * 255 + 0.5).astype(np.uint8)


def hsv(h, s, v):
    i = np.floor(h * 6) % 6
    f = h * 6 - np.floor(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    r = np.choose(i.astype(int), [v, q, p, p, t, v])
    g = np.choose(i.astype(int), [t, v, v, q, p, p])
    b = np.choose(i.astype(int), [p, p, t, v, v, q])
    return np.stack([r, g, b], -1)


def chart():
    img = np.zeros((H, W, 3))
    # hue x lightness field, rows 0..139
    ys, xs = np.mgrid[0:160, 0:W].astype(float)
    h = xs / W
    l = 1 - ys / 159
    s = np.ones_like(h)
    v = np.minimum(1, 2 * l)
    s = np.minimum(1, 2 - 2 * l)
    img[0:160] = hsv(h, s, v)
    # grey ramp rows 166..187
    g = np.linspace(0, 1, W)
    img[166:188] = g[None, :, None]
    # R, G, B ramps rows 192..224 (three bands)
    for k in range(3):
        band = np.zeros((10, W, 3))
        band[..., k] = g[None, :]
        img[192 + k * 11:202 + k * 11] = band
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    Image.fromarray(spheres()).save(os.path.join(out, "spheres.png"))
    Image.fromarray(chart()).save(os.path.join(out, "chart.png"))
