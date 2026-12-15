/* SPDX-License-Identifier: GPL-3.0-or-later */
/* wobcore.c - inner loop of the wobble encoder (column Viterbi + column error diffusion).
 * Built as a shared library and called from wobenc.py with ctypes.
 *
 * Screen line y = average of field A colour PA[buf[y]] and field B colour PB[buf[y+1]].
 * Each column is a chain over rows 0..H, solved exactly (16 states per row).  Optional
 * error diffusion carries each column's linear-RGB error into the next column.
 */
#include <math.h>
#include <string.h>
#include <float.h>

#define MAXH 256

static void lin_to_lab(const float *c, float *lab) {
    float x = (0.4124f * c[0] + 0.3576f * c[1] + 0.1805f * c[2]) / 0.95047f;
    float y = (0.2126f * c[0] + 0.7152f * c[1] + 0.0722f * c[2]);
    float z = (0.0193f * c[0] + 0.1192f * c[1] + 0.9505f * c[2]) / 1.08883f;
    float v[3] = {x, y, z}, f[3];
    for (int k = 0; k < 3; k++)
        f[k] = v[k] > 216.0f / 24389.0f ? cbrtf(v[k]) : (24389.0f / 27.0f * v[k] + 16.0f) / 116.0f;
    lab[0] = 116.0f * f[1] - 16.0f;
    lab[1] = 500.0f * (f[0] - f[1]);
    lab[2] = 200.0f * (f[1] - f[2]);
}

/* target: H*W*3 linear RGB (row-major).  pair_lin/pair_lab: 256*3 (index i*16+j).
 * pair_fl: 256 flicker penalties (already weighted).  ed: error-diffusion strength (0 = off).
 * buf out: (H+1)*W.  Returns total cost (Lab squared error + flicker) of the chosen chains
 * measured against the diffused targets. */
double wob_encode(int W, int H, const float *target, const float *pair_lin, const float *pair_lab,
                  const float *pair_fl, float ed, unsigned char *buf) {
    static float err_next[MAXH][3], err_cur[MAXH][3];
    static float V[16], Vn[16];
    static unsigned char back[MAXH][16];
    static float tl[MAXH][3], tlab[MAXH][3];
    double total = 0;
    memset(err_next, 0, sizeof err_next);
    for (int x = 0; x < W; x++) {
        memcpy(err_cur, err_next, sizeof err_cur);
        memset(err_next, 0, sizeof err_next);
        for (int y = 0; y < H; y++) {
            for (int k = 0; k < 3; k++) {
                float v = target[(y * W + x) * 3 + k] + err_cur[y][k];
                if (v < 0) v = 0;
                if (v > 1) v = 1;
                tl[y][k] = v;
            }
            lin_to_lab(tl[y], tlab[y]);
        }
        for (int i = 0; i < 16; i++) V[i] = 0;
        for (int y = 0; y < H; y++) {
            float c[256];
            for (int p = 0; p < 256; p++) {
                float d0 = tlab[y][0] - pair_lab[p * 3], d1 = tlab[y][1] - pair_lab[p * 3 + 1],
                      d2 = tlab[y][2] - pair_lab[p * 3 + 2];
                c[p] = d0 * d0 + d1 * d1 + d2 * d2 + pair_fl[p];
            }
            for (int j = 0; j < 16; j++) {
                float best = FLT_MAX;
                int bi = 0;
                for (int i = 0; i < 16; i++) {
                    float v = V[i] + c[i * 16 + j];
                    if (v < best) { best = v; bi = i; }
                }
                Vn[j] = best;
                back[y][j] = (unsigned char)bi;
            }
            memcpy(V, Vn, sizeof V);
        }
        int s = 0;
        for (int j = 1; j < 16; j++) if (V[j] < V[s]) s = j;
        total += V[s];
        buf[H * W + x] = (unsigned char)s;
        for (int y = H - 1; y >= 0; y--) {
            s = back[y][s];
            buf[y * W + x] = (unsigned char)s;
        }
        if (ed > 0 && x + 1 < W) {
            for (int y = 0; y < H; y++) {
                int p = buf[y * W + x] * 16 + buf[(y + 1) * W + x];
                for (int k = 0; k < 3; k++) {
                    float e = (tl[y][k] - pair_lin[p * 3 + k]) * ed;
                    err_next[y][k] += 0.5f * e;
                    if (y > 0) err_next[y - 1][k] += 0.25f * e; else err_next[y][k] += 0.25f * e;
                    if (y + 1 < H) err_next[y + 1][k] += 0.25f * e; else err_next[y][k] += 0.25f * e;
                }
            }
        }
    }
    return total;
}

/* wob_encode_lp - as wob_encode, but the flicker penalty is on a local low-pass of the
 * field-A minus field-B luminance (L*), so neighbouring pixels flickering in opposite phase
 * cancel instead of being forbidden.  Low-pass for line y of column x:
 *     f = (1-h)/2 * (d(y) + d(y+1)) + h * dprev(y)      dprev = column x-1 (already chosen)
 * where d(y) = L*(PA[s_y]) - L*(PB[s_{y+1}]).  d(y+1) needs s_{y+2}, so the chain state is
 * the pair (s_y, s_{y+1}): 256 states, 16 transitions each.
 * pair_dl: 256 values of d per (i,j).  wraw: weight on d(y)^2; wlp: weight on f^2. */
double wob_encode_lp(int W, int H, const float *target, const float *pair_lin, const float *pair_lab,
                     const float *pair_dl, float wraw, float wlp, float h, float ed, unsigned char *buf) {
    static float err_next[MAXH][3], err_cur[MAXH][3];
    static float V[256], Vn[256];
    static unsigned char back[MAXH][256];
    static float tl[MAXH][3], tlab[MAXH][3];
    static float dprev[MAXH];
    static float cc[256];
    double total = 0;
    memset(err_next, 0, sizeof err_next);
    memset(dprev, 0, sizeof dprev);
    for (int x = 0; x < W; x++) {
        memcpy(err_cur, err_next, sizeof err_cur);
        memset(err_next, 0, sizeof err_next);
        for (int y = 0; y < H; y++) {
            for (int k = 0; k < 3; k++) {
                float v = target[(y * W + x) * 3 + k] + err_cur[y][k];
                tl[y][k] = v < 0 ? 0 : v > 1 ? 1 : v;
            }
            lin_to_lab(tl[y], tlab[y]);
        }
        /* line 0 */
        for (int p = 0; p < 256; p++) {
            float d0 = tlab[0][0] - pair_lab[p * 3], d1 = tlab[0][1] - pair_lab[p * 3 + 1],
                  d2 = tlab[0][2] - pair_lab[p * 3 + 2];
            V[p] = d0 * d0 + d1 * d1 + d2 * d2 + wraw * pair_dl[p] * pair_dl[p];
        }
        for (int y = 0; y + 1 < H; y++) {
            /* colour + raw flicker cost of line y+1 for each pair (j,k) */
            for (int p = 0; p < 256; p++) {
                float d0 = tlab[y + 1][0] - pair_lab[p * 3], d1 = tlab[y + 1][1] - pair_lab[p * 3 + 1],
                      d2 = tlab[y + 1][2] - pair_lab[p * 3 + 2];
                cc[p] = d0 * d0 + d1 * d1 + d2 * d2 + wraw * pair_dl[p] * pair_dl[p];
            }
            float hp = h * dprev[y], hv = 0.5f * (1.0f - h);
            for (int j = 0; j < 16; j++) {
                for (int k = 0; k < 16; k++) {
                    float dnext = hv * pair_dl[j * 16 + k] + hp;
                    float best = FLT_MAX;
                    int bi = 0;
                    for (int i = 0; i < 16; i++) {
                        float f = hv * pair_dl[i * 16 + j] + dnext;
                        float v = V[i * 16 + j] + wlp * f * f;
                        if (v < best) { best = v; bi = i; }
                    }
                    Vn[j * 16 + k] = best + cc[j * 16 + k];
                    back[y + 1][j * 16 + k] = (unsigned char)bi;
                }
            }
            memcpy(V, Vn, sizeof V);
        }
        /* last line: low-pass without d(y+1) */
        int sp = 0;
        float bv = FLT_MAX;
        for (int p = 0; p < 256; p++) {
            float f = (1.0f - h) * pair_dl[p] + h * dprev[H - 1];
            float v = V[p] + wlp * f * f;
            if (v < bv) { bv = v; sp = p; }
        }
        total += bv;
        buf[H * W + x] = (unsigned char)(sp & 15);
        buf[(H - 1) * W + x] = (unsigned char)(sp >> 4);
        for (int y = H - 1; y >= 1; y--) {
            int i = back[y][sp];
            buf[(y - 1) * W + x] = (unsigned char)i;
            sp = i * 16 + (sp >> 4);
        }
        for (int y = 0; y < H; y++) {
            int p = buf[y * W + x] * 16 + buf[(y + 1) * W + x];
            dprev[y] = pair_dl[p];
            if (ed > 0 && x + 1 < W) {
                for (int k = 0; k < 3; k++) {
                    float e = (tl[y][k] - pair_lin[p * 3 + k]) * ed;
                    err_next[y][k] += 0.5f * e;
                    if (y > 0) err_next[y - 1][k] += 0.25f * e; else err_next[y][k] += 0.25f * e;
                    if (y + 1 < H) err_next[y + 1][k] += 0.25f * e; else err_next[y][k] += 0.25f * e;
                }
            }
        }
    }
    return total;
}
