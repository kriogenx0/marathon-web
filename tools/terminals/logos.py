"""The Marathon logo that opens a terminal, redrawn as vector shapes.

Each picture keeps the size, layout and colours of Bungie's own; only its edges
are new. The circles are measured from the original, the letters are outlines
fitted to the box that each letter fills in the original, and the two broken
logos keep their noise cell by cell, because the noise is the picture.

usage: logos.py ORIGINALS_DIR OUT_DIR       # OUT_DIR/<id>.svg
  ORIGINALS_DIR: <id>.png from texture-upscale/terminal_pictures.py extract,
  with Infinity's 1603 as 1603-infinity.png.
Then: node render.mjs 2 OUT_DIR/<id>.svg <id>.png

Needs pillow, numpy, fonttools and macOS's fonts.
"""
import os
import sys

import numpy as np
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from PIL import Image

GREEN, RED = "#00ff00", "#c00000"
FONTS = {
    "mono": "/System/Library/Fonts/Supplemental/Andale Mono.ttf",
    "sans": "/System/Library/Fonts/Helvetica.ttc",
    "human": "/System/Library/Fonts/LucidaGrande.ttc",
}
_open = {}


def font(name):
    if name not in _open:
        f = TTFont(FONTS[name], fontNumber=0)
        _open[name] = (f.getGlyphSet(), f.getBestCmap())
    return _open[name]


def emblem(cx, cy, r, color):
    """The logo: a disc with a ring and a stem cut out of it. In the original
    it is 83 pixels across, the ring 4 wide and 14 above the middle."""
    k = r / 41.5
    ring, width, up = 21.45 * k, 3.9 * k, 14 * k
    stem = 2.0 * k
    return (f'<mask id="m"><rect width="100%" height="100%" fill="#fff"/>'
            f'<circle cx="{cx:.2f}" cy="{cy - up:.2f}" r="{ring:.2f}" fill="none" stroke="#000" stroke-width="{width:.2f}"/>'
            f'<rect x="{cx - stem:.2f}" y="{cy - up + ring:.2f}" width="{2 * stem:.2f}" height="{r + up:.2f}" fill="#000"/></mask>'
            f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="{color}" mask="url(#m)"/>')


def coverage(path):
    a = np.asarray(Image.open(path).convert("RGB"), np.float32).max(2)
    return a / a.max()


def extent(line):
    """Where a run of partly covered pixels starts and ends."""
    on = np.flatnonzero(line > .2)
    a, b = on[0], on[-1]
    return a + 1 - min(1, line[a]), b + min(1, line[b])


def letters(cov, rows, cols, text, face, color, swap=()):
    """Outlines for `text`, each letter fitted to the box of the original's.
    `swap`: letters taken from another face."""
    y0, y1 = rows
    part = cov[y0:y1, cols[0]:cols[1]]
    on = part.max(0) > .3
    edges = np.flatnonzero(np.diff(np.r_[0, on.astype(int), 0]))
    runs = list(zip(edges[::2], edges[1::2]))
    if len(runs) != len(text):
        raise SystemExit(f"{text!r}: {len(runs)} shapes in the original: {runs}")
    out = []
    for ch, (a, b) in zip(text, runs):
        glyph = part[:, a:b]
        left, right = extent(glyph.max(0))
        top, bottom = extent(glyph.max(1))
        x, y, w, h = cols[0] + a + left, y0 + top, right - left, bottom - top
        if ch == "_":
            out.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}"/>')
            continue
        if ch == "1" and face == "mono":      # a plain stem with a flag
            out.append(f'<rect x="{x + w - 1.8:.2f}" y="{y:.2f}" width="1.8" height="{h:.2f}"/>'
                       f'<path d="M{x + w - 1:.2f} {y + .3:.2f}L{x:.2f} {y + 2.6:.2f}" stroke="{color}" stroke-width="1.5"/>')
            continue
        glyphs, cmap = font(dict(swap).get(ch, face))
        pen = BoundsPen(glyphs)
        glyphs[cmap[ord(ch)]].draw(pen)
        gx0, gy0, gx1, gy1 = pen.bounds
        if ch == "0" and face == "mono":      # its slash sticks out above and below
            slash = f'<path d="M{x + w * .14:.2f} {y + h:.2f}L{x + w * .8:.2f} {y:.2f}" stroke="{color}" stroke-width="1.7"/>'
            out.append(slash)
            y, h = y + 1, h - 2
        sx, sy = w / (gx1 - gx0), h / (gy1 - gy0)
        path = SVGPathPen(glyphs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
        glyphs[cmap[ord(ch)]].draw(TransformPen(path, (sx, 0, 0, -sy, x - gx0 * sx, y + gy1 * sy)))
        out.append(f'<path d="{path.getCommands()}"/>')
        if ch == "7" and face == "mono":      # and its sevens are crossed
            out.append(f'<rect x="{x:.2f}" y="{y + h * .45:.2f}" width="{w:.2f}" height="1.7"/>')
    return f'<g fill="{color}">{"".join(out)}</g>'


def cells(path, box, black=True):
    """A block of the original's noise, one square for each run of pixels."""
    a = np.asarray(Image.open(path).convert("RGB"))
    x0, y0, x1, y1 = box
    out = [f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" fill="#000"/>'] if black else []
    by = {}
    for y in range(y0, y1):
        x = x0
        while x < x1:
            end = x + 1
            while end < x1 and (a[y, end] == a[y, x]).all():
                end += 1
            if a[y, x].max() > 8:
                by.setdefault("#%02x%02x%02x" % tuple(a[y, x]), []).append(f"M{x} {y}h{end - x}v1h{x - end}z")
            x = end
    out += [f'<path fill="{c}" d="{"".join(d)}"/>' for c, d in sorted(by.items())]
    return f'<g shape-rendering="crispEdges">{"".join(out)}</g>'


def svg(w, h, *parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'<rect width="100%" height="100%" fill="#000"/>{"".join(parts)}</svg>\n')


def draw(src):
    at = lambda name: os.path.join(src, name + ".png")
    swap = (("0", "human"), ("O", "human"))
    yield "marathon", svg(83, 83, emblem(41.5, 41.5, 41.5, GREEN))

    yield "1600", svg(182, 119, emblem(89.5, 50.5, 41.5, GREEN),
                      letters(coverage(at("1600")), (99, 117), (0, 182), "DURANDAL_1707", "mono", GREEN, swap))

    yield "1607", svg(229, 41, emblem(22, 20, 16, GREEN),
                      letters(coverage(at("1607")), (4, 34), (41, 229), "rblake.255.24.2", "human", GREEN))

    yield "1603-infinity", svg(320, 48, emblem(32, 23.8, 21, GREEN),
                               letters(coverage(at("1603-infinity")), (6, 40), (62, 320), "marathon.0x0D.7", "sans", GREEN))

    noise = [(32, 27, 65, 48), (32, 58, 65, 70), (83, 52, 116, 89)]
    yield "1603", svg(150, 127, emblem(73.5, 47.5, 41.5, GREEN), *[cells(at("1603"), b) for b in noise],
                      letters(coverage(at("1603")), (97, 127), (0, 150), "~xf~``f4k@pF$", "mono", GREEN))

    # Tycho's: the disc is noise all over, cracked along straight lines. The
    # disc's own edge, ring and stem are smooth again.
    cx, cy, r = 82.5, 46.5, 41.5
    yield "1605", svg(166, 114, f'<clipPath id="c"><circle cx="{cx}" cy="{cy}" r="{r}"/></clipPath>',
                      emblem(cx, cy, r, "#a00000"),
                      f'<g clip-path="url(#c)"><g mask="url(#m)">{cells(at("1605"), (40, 4, 125, 89))}</g></g>',
                      letters(coverage(at("1605")), (91, 110), (0, 166), "TYCHO_005917", "mono", RED, swap))


if __name__ == "__main__":
    os.makedirs(sys.argv[2], exist_ok=True)
    for name, text in draw(sys.argv[1]):
        open(os.path.join(sys.argv[2], name + ".svg"), "w").write(text)
        print(name, len(text))
