#!/usr/bin/env python3
"""Extract Freedoom's menu art for the page's Freedoom screen.

Writes PNGs (title picture, logo, skull cursor, big and small fonts as
atlases with JSON metrics) and WAVs (menu sounds) from freedoom2.wad, so the
page can draw a menu that looks like the game's own. Freedoom is BSD
licensed; its COPYING ships with the site.

usage: extract_freedoom_ui.py <freedoom2.wad> <outdir>
"""
import json
import os
import struct
import sys
import zlib


def png(path, w, h, rgba):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = b"".join(b"\0" + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


class Wad:
    def __init__(self, path):
        d = self.d = open(path, "rb").read()
        n, off = struct.unpack("<4xii", d[:12])
        self.lumps = {}
        for i in range(n):
            p, s = struct.unpack("<ii", d[off + 16 * i: off + 16 * i + 8])
            name = d[off + 16 * i + 8: off + 16 * i + 16].rstrip(b"\0").decode("latin1").upper()
            self.lumps.setdefault(name, (p, s))
        p, _ = self.lumps["PLAYPAL"]
        self.pal = [tuple(d[p + 3 * i: p + 3 * i + 3]) for i in range(256)]

    def lump(self, name):
        p, s = self.lumps[name]
        return self.d[p:p + s]

    def patch(self, name):
        """Doom picture -> (w, h, leftoffset, topoffset, rgba)."""
        d = self.lump(name)
        w, h, lo, to = struct.unpack("<HHhh", d[:8])
        rgba = bytearray(w * h * 4)
        for x in range(w):
            (p,) = struct.unpack("<I", d[8 + 4 * x: 12 + 4 * x])
            top = -1
            while d[p] != 0xFF:
                delta, length = d[p], d[p + 1]
                top = delta if delta > top else top + delta    # tall patches
                for i in range(length):
                    y = top + i
                    if 0 <= y < h:
                        r, g, b = self.pal[d[p + 3 + i]]
                        rgba[(y * w + x) * 4: (y * w + x) * 4 + 4] = bytes((r, g, b, 255))
                p += length + 4
        return w, h, lo, to, rgba


def atlas(glyphs, height):
    """glyphs: {char: (w, h, xoff, yoff, rgba)} -> one strip PNG + metrics."""
    x, meta = 1, {}
    for c, (w, h, xo, yo, _) in glyphs.items():
        meta[c] = {"x": x, "w": w, "h": h, "xo": xo, "yo": yo}
        x += w + 1
    W, H = max(x, 1), height
    img = bytearray(W * H * 4)
    for c, (w, h, xo, yo, rgba) in glyphs.items():
        gx = meta[c]["x"]
        for y in range(min(h, H)):
            img[(y * W + gx) * 4:(y * W + gx + w) * 4] = rgba[y * w * 4:(y + 1) * w * 4]
    return W, H, img, meta


def fon2(data):
    """ZDoom FON2 font -> ({char: (w, h, 0, 0, rgba)}, height, spacewidth)."""
    assert data[:4] == b"FON2"
    height, first, last, constant, _shading, palsize, flags = struct.unpack("<HBBBBBB", data[4:12])
    p = 12
    if flags & 1:
        p += 2
    count = last - first + 1
    if constant:
        widths = [struct.unpack("<H", data[p:p + 2])[0]] * count
        p += 2
    else:
        widths = list(struct.unpack("<%dH" % count, data[p:p + 2 * count]))
        p += 2 * count
    pal = [tuple(data[p + 3 * i:p + 3 * i + 3]) for i in range(palsize + 1)]
    p += 3 * (palsize + 1)
    glyphs = {}
    for i, w in enumerate(widths):
        if not w:
            continue
        n, px = w * height, bytearray()
        while len(px) < n:
            code = data[p]; p += 1
            if code < 128:
                px += data[p:p + code + 1]; p += code + 1
            elif code > 128:
                px += bytes([data[p]]) * (257 - code); p += 1
        rgba = bytearray(n * 4)
        for j in range(n):
            if px[j]:
                r, g, b = pal[px[j]]
                rgba[j * 4:j * 4 + 4] = bytes((r, g, b, 255))
        glyphs[chr(first + i)] = (w, height, 0, 0, rgba)
    space = widths[0] if first == 32 and widths[0] else max(widths) // 2
    return glyphs, height, space


def wav(path, dmx):
    fmt, rate, n = struct.unpack("<HHI", dmx[:8])
    pcm = dmx[8 + 16: 8 + n - 16] if n > 32 else dmx[8:8 + n]
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVEfmt " +
                struct.pack("<IHHIIHH", 16, 1, 1, rate, rate, 1, 8) + b"data" + struct.pack("<I", len(pcm)) + pcm)


def main():
    wad, out = Wad(sys.argv[1]), sys.argv[2]
    os.makedirs(out, exist_ok=True)
    for name in ("TITLEPIC", "BOSSBACK", "M_DOOM", "M_SKULL1", "M_SKULL2"):
        w, h, _, _, rgba = wad.patch(name)
        png(os.path.join(out, name.lower() + ".png"), w, h, rgba)

    fonts = {}
    glyphs, height, space = fon2(wad.lump("DBIGFONT"))
    W, H, img, meta = atlas(glyphs, height)
    png(os.path.join(out, "bigfont.png"), W, H, img)
    fonts["big"] = {"image": "bigfont.png", "height": height, "space": space, "glyphs": meta}

    small = {}
    for c in range(33, 96):
        name = "STCFN%03d" % c
        if name in wad.lumps:
            w, h, lo, to, rgba = wad.patch(name)
            small[chr(c)] = (w, h, -lo, -to, rgba)
    sh = max(g[1] for g in small.values())
    W, H, img, meta = atlas(small, sh)
    png(os.path.join(out, "smallfont.png"), W, H, img)
    fonts["small"] = {"image": "smallfont.png", "height": sh + 1, "space": 4, "glyphs": meta}
    json.dump(fonts, open(os.path.join(out, "fonts.json"), "w"))

    for name in ("DSPSTOP", "DSPISTOL", "DSSWTCHN", "DSSWTCHX"):
        wav(os.path.join(out, name[2:].lower() + ".wav"), wad.lump(name))


if __name__ == "__main__":
    main()
