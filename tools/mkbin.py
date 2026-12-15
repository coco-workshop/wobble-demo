#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""mkbin - build a LOADM-able CoCo 3 BIN from the kernel and one .WOB picture, and DECB disks.

  mkbin.py bin KERNEL.BIN PICTURE.WOB OUT.BIN
  mkbin.py dsk OUT.DSK FILE.BIN [FILE.BIN ...]

The BIN streams the 36,160-byte picture into physical $60000-$68D3F through the MMU window
at $4000-$5FFF: a one-byte segment writes the block number to $FFA2, then up to 8 KB of
picture follows; $FFA2 is restored to $3A at the end.  Palettes PA|PB go to $0E00, then the
kernel's own segments and its exec address.  Needs only a 128K CoCo 3 (blocks $30-$34).
"""
import sys

PALA = 0x0E00
BLOCK0 = 0x30
WINDOW = 0x4000
MMU_WIN = 0xFFA2
MMU_DEFAULT = 0x3A


def seg(addr, data):
    return bytes([0, len(data) >> 8, len(data) & 255, addr >> 8, addr & 255]) + data


def parse_decb(b):
    segs, i = [], 0
    while True:
        t = b[i]
        n = (b[i + 1] << 8) | b[i + 2]
        a = (b[i + 3] << 8) | b[i + 4]
        if t == 0xFF:
            return segs, a
        segs.append((a, b[i + 5:i + 5 + n]))
        i += 5 + n


def make_bin(kernel, wob):
    segs, exec_addr = parse_decb(kernel)
    pal, pic = wob[:32], wob[32:]
    assert len(pic) == 226 * 160, len(pic)
    out = b""
    for k in range(0, len(pic), 8192):
        out += seg(MMU_WIN, bytes([BLOCK0 + k // 8192]))
        out += seg(WINDOW, pic[k:k + 8192])
    out += seg(MMU_WIN, bytes([MMU_DEFAULT]))
    out += seg(PALA, pal)
    for a, d in segs:
        out += seg(a, d)
    return out + bytes([0xFF, 0, 0, exec_addr >> 8, exec_addr & 255])


def make_dsk(files):
    """Standard 35-track single-sided DECB disk."""
    disk = bytearray(b"\xFF" * (35 * 18 * 256))
    fat = bytearray(b"\xFF" * 68)
    dirents = []
    nextg = 0

    def gran_order():
        # granules near the directory first, like DECB; skip track 17
        order = []
        for d in range(17):
            for t in (16 - d, 18 + d):
                if 0 <= t < 35 and t != 17:
                    g = (t if t < 17 else t - 1) * 2
                    order += [g, g + 1]
        return order
    free = gran_order()

    for path, name, data in files:
        nsec = max(1, (len(data) + 255) // 256)
        grans = [free.pop(0) for _ in range((nsec + 8) // 9)]
        for n, g in enumerate(grans):
            t = g // 2
            t = t if t < 17 else t + 1
            s0 = (g % 2) * 9
            chunk = data[n * 2304:(n + 1) * 2304]
            off = (t * 18 + s0) * 256
            disk[off:off + len(chunk)] = chunk
            fat[g] = grans[n + 1] if n + 1 < len(grans) else 0xC0 + (nsec - 9 * (len(grans) - 1))
        last = len(data) % 256 or 256
        base, ext = name.split(".")
        ent = bytearray(32)
        ent[0:8] = base.ljust(8).encode()
        ent[8:11] = ext.ljust(3).encode()
        ent[11] = 2       # machine language
        ent[12] = 0       # binary
        ent[13] = grans[0]
        ent[14] = last >> 8
        ent[15] = last & 255
        dirents.append(bytes(ent))
    fatsec = bytearray(256)
    fatsec[0:68] = fat
    off = (17 * 18 + 1) * 256
    disk[off:off + 256] = fatsec
    dirbytes = b"".join(dirents)
    off = (17 * 18 + 2) * 256
    disk[off:off + 9 * 256] = b"\xFF" * (9 * 256)
    disk[off:off + len(dirbytes)] = dirbytes
    return bytes(disk)


if __name__ == "__main__":
    if sys.argv[1] == "bin":
        k = open(sys.argv[2], "rb").read()
        w = open(sys.argv[3], "rb").read()
        open(sys.argv[4], "wb").write(make_bin(k, w))
    elif sys.argv[1] == "dsk":
        files = []
        for p in sys.argv[3:]:
            name = p.replace("\\", "/").split("/")[-1].upper()
            files.append((p, name, open(p, "rb").read()))
        open(sys.argv[2], "wb").write(make_dsk(files))
