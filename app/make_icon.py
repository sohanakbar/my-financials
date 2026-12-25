"""Draws the logo as fnavy.png and fnavy.ico, without extra packages."""
import math, os, struct, zlib
HERE = os.path.dirname(os.path.abspath(__file__))


def box(x, y, l, t, w, h, r):  # inside a rounded rectangle?
    dx, dy = max(l + r - x, x - l - w + r, 0), max(t + r - y, y - t - h + r, 0)
    return l <= x <= l + w and t <= y <= t + h and math.hypot(dx, dy) <= r


def colour(x, y):  # the F list, on a 100 by 100 square
    if not box(x, y, 0, 0, 100, 100, 16):
        return None
    if box(x, y, 26, 24, 50, 15, 2) or box(x, y, 26, 43.5, 35, 15, 2) or box(x, y, 26, 63, 15, 15, 2):
        return 255, 255, 255
    return 0x00, 0x23, 0x45


def png(n, s=4):
    rows = b""
    for j in range(n):
        rows += b"\0"
        for i in range(n):
            c = [colour((i + (a + .5) / s) * 100 / n, (j + (b + .5) / s) * 100 / n) for a in range(s) for b in range(s)]
            c = [x for x in c if x]
            rows += bytes([*(round(sum(x[k] for x in c) / len(c)) for k in range(3)), round(255 * len(c) / s / s)]) if c else b"\0\0\0\0"
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    return b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 6, 0, 0, 0)) + ch(b"IDAT", zlib.compress(rows, 9)) + ch(b"IEND", b"")


imgs = {n: png(n) for n in (256, 48, 32, 16)}
open(os.path.join(HERE, "web", "fnavy.png"), "wb").write(imgs[256])
out, off = struct.pack("<HHH", 0, 1, len(imgs)), 6 + 16 * len(imgs)
for n, d in imgs.items():
    out += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(d), off)
    off += len(d)
open(os.path.join(HERE, "fnavy.ico"), "wb").write(out + b"".join(imgs.values()))
# the page carries the icon itself, so a window can never fall back to a remembered one
import base64, re
page = os.path.join(HERE, "web", "index.html")
html = open(page, encoding="utf-8", newline="").read()
html, n = re.subn(r'<link rel="icon"[^>]*>', '<link rel="icon" type="image/png" href="data:image/png;base64,' + base64.b64encode(imgs[256]).decode() + '">', html)
assert n == 1
open(page, "w", encoding="utf-8", newline="").write(html)
