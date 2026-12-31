"""Marathon 2's stone wall with openings (18:9), redrawn as carved windows.

Keeps Bungie's layout: the beam with its glyphs, two piers with small panes
above and below a glyph block, the mossy sill, and the openings under it, all
in the same places. The openings are open, as shots go through them.

usage: windows.py "web/plugins-marathon2/HD Textures"
"""
import os
import sys

import numpy as np
from PIL import Image

N, K = 512, 2                # drawn at twice the size, then brought down
M = N * K
Y, X = (np.mgrid[0:M, 0:M] + .5) / K


def blur(a, sigma):
    """Gaussian blur of a repeating picture; sigma in finished pixels."""
    f = np.fft.fftfreq(M) * K
    g = np.exp(-2 * (np.pi * sigma) ** 2 * f * f)
    return np.fft.ifft2(np.fft.fft2(a) * g[:, None] * g[None]).real


def box(x0, y0, x1, y1, r=0.0):
    """Distance to a rounded box, negative inside, on the repeating tile."""
    dx = np.abs((X - (x0 + x1) / 2 + N / 2) % N - N / 2) - (x1 - x0) / 2 + r
    dy = np.abs((Y - (y0 + y1) / 2 + N / 2) % N - N / 2) - (y1 - y0) / 2 + r
    return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r


def step(d, width):
    """0 where d < 0, rising to 1 over `width` with a rounded shoulder."""
    t = np.clip(d / width, 0, 1)
    return np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1))


def noise(rng, size, octaves=4):
    out, a = 0, 1.0
    for _ in range(octaves):
        n = blur(rng.standard_normal((M, M)), size)
        out, a, size = out + a * n / n.std(), a * .6, size / 2.1
    return out / np.std(out)


def glyphs(rng, x0, y0, x1, y1, cell):
    """Rows of the angular S'pht letters, as strokes: distance to the nearest."""
    d = np.full((M, M), 1e3)
    rows = max(1, round((y1 - y0) / (cell * 1.35)))
    high = (y1 - y0) / rows
    for r in range(rows):
        x, top = x0, y0 + r * high
        while x + cell * .5 < x1:
            w = min(cell * rng.choice([.6, .8, 1.0]), x1 - x)
            a, b, c, e = x + 2, top + 3, x + w - 2, top + high - 3
            m = (b + e) / 2
            strokes = [(a, b, c, b), (a, m, c, m), (a, e, c, e), (a, b, a, m), (a, m, a, e), (c, b, c, m), (c, m, c, e)]
            for i in rng.choice(7, 4, replace=False):
                p = strokes[i]
                d = np.minimum(d, box(p[0] - 1, p[1] - 1, p[2] + 1, p[3] + 1, .8))
            x += w + 1.5
    return d


def draw():
    rng = np.random.default_rng(189)
    rough = noise(rng, 2.2, 3)
    wobble = noise(rng, 14, 3) * .5            # hand-cut edges are never quite straight

    # The openings: between the piers, the piers' small panes, and below the sill.
    piers = (112, 358)
    holes = [box(170, 90, 300, 348, 14), box(416, 90, 512 + 54, 348, 14)]
    for c in piers:
        holes += [box(c - 41, 118, c + 41, 180, 9), box(c - 41, 266, c + 41, 328, 9)]
    holes += [box(c - 19, 420, c + 19, 453, 6) for c in (35, 227, 395)]
    holes += [box(i * 64 + 7, 484, i * 64 + 57, N + 26, 8) for i in range(8)]
    edge = np.minimum.reduce(holes) + wobble   # distance from an opening into the stone
    alpha = np.clip(edge * K + .5, 0, 1)

    # Heights, in pixels: a rebate round every opening, then a rounded moulding.
    h = 2.5 * step(edge, 2) + 5 * step(edge - 5, 5)
    # Beam and sill stand proud of the piers.
    beam, sill = box(-300, 34, 900, 88), box(-300, 349, 900, 369)
    foot = box(-300, 458, 900, 482)
    for d, up in ((beam, 4), (sill, 7), (foot, 4)):
        h += up * step(-d - .5, 5) * step(edge, 3)
    # Glyph panels sunk into the beam and the piers, the letters raised in them.
    panels = [(8, 46, 248, 77, 15), (264, 46, 504, 77, 15)] + [(c - 38, 199, c + 38, 247, 17) for c in piers]
    sunk = np.zeros((M, M))
    for x0, y0, x1, y1, cell in panels:
        inside = step(-box(x0, y0, x1, y1, 3), 3)
        letters = 1 - np.clip(glyphs(rng, x0 + 5, y0 + 3, x1 - 5, y1 - 3, cell) / 1.4, 0, 1)
        h += inside * (4.2 * letters - 5)
        sunk = np.maximum(sunk, inside * (1 - letters))
    # Joints between the blocks.
    joint = np.minimum.reduce([np.abs((X - c + N / 2) % N - N / 2) + np.where((Y > a) & (Y < b), 0, 1e3)
                               for c, a, b in ((256, 34, 88), (0, 34, 88), (135, 349, 369), (330, 349, 369), (480, 349, 369),
                                               (90, 369, 414), (290, 369, 414), (440, 369, 414),
                                               (130, 414, 458), (310, 414, 458), (460, 414, 458), (64, 458, 482), (250, 458, 482), (420, 458, 482))])
    joint = np.minimum(joint, np.where((X * 0 + Y > 405) & (Y < 423), np.abs(Y - 414), 1e3))
    joint = np.maximum(joint + wobble * .5, -edge)
    crack = 1 - np.clip((joint - .6) / 1.6, 0, 1)
    h -= 3 * crack
    # Chips out of the edges, pits and grain.
    chips = np.clip(noise(rng, 5, 3) - 1.25, 0, 1.2) * np.clip(1.4 - np.abs(edge - 6) / 9, 0, 1)
    pits = np.clip(noise(rng, 1.6, 2) - 1.7, 0, 1)
    h += -5 * chips - 2.2 * pits + .42 * rough + .8 * noise(rng, 9, 2)

    # Colour: grey stone, warmer where Bungie's is stained, moss under the sill.
    tone = 1 + .10 * noise(rng, 26, 3) + .055 * rough
    warm = np.clip(.45 + .4 * noise(rng, 40, 2) + .5 * np.exp(-((X - 380) / 90) ** 2) * (Y > 100), 0, 1)[..., None]
    rgb = (np.array([104, 103, 99]) * (1 - warm) + np.array([122, 103, 93]) * warm) * tone[..., None]
    low = blur(h, 5)
    shade = np.clip(1 + (h - low) * .085, .35, 1.3) * np.clip(.62 + edge * .05, .62, 1)
    shade *= 1 - .5 * np.maximum(sunk, crack)
    # Light from above on the mouldings, the shadow of the beam and the sill below them.
    shade *= 1 + np.clip((np.roll(h, -K, 0) - np.roll(h, K, 0)) * .11, -.35, .4)
    for y, long in ((88, 20), (369, 16), (482, 6)):
        shade *= 1 - .45 * np.exp(-np.clip(Y - y, 0, None) / long * 1.6) * (Y > y)
    drip = np.clip(noise(rng, 5, 1) * .5 + .5, 0, 1)
    grow = np.zeros((M, M))
    for y, reach, much in ((349, 24, 1.0), (34, 9, .55), (458, 10, .5)):
        grow = np.maximum(grow, much * np.exp(-np.clip(Y - y, 0, None) / (reach * (.25 + drip * drip * 1.6))) * (Y > y - 1))
    patch = np.clip(.3 + .6 * noise(rng, 20, 2), 0, 1)
    moss = np.clip(grow * patch * (1 + .35 * rough), 0, .85)[..., None]
    rgb = rgb * (1 - moss) + np.array([112, 114, 38]) * tone[..., None] * moss
    h += moss[..., 0] * (1.2 + .5 * rough)
    return np.clip(rgb * shade[..., None], 0, 255), alpha, h


def down(a):
    return a.reshape((N, K, N, K) + a.shape[2:]).mean((1, 3))


def main(plugin):
    rgb, alpha, h = draw()
    rgb, alpha, h = down(rgb), down(alpha), down(h)
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / 2
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / 2
    n = np.dstack([-dx, -dy, np.full_like(h, 1.5)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    wet = np.clip((h - np.roll(h, 3, 0)) * .02, -.05, .05)
    mat = np.dstack([(n[..., 0] + 1) * 127.5, (n[..., 1] + 1) * 127.5, np.clip(.86 - wet, .7, 1) * 255])
    out = os.path.join(plugin, "textures", "c18_b009")
    Image.fromarray(np.dstack([rgb, alpha * 255]).round().astype(np.uint8)).save(out + ".png", optimize=True)
    Image.fromarray(mat.round().astype(np.uint8)).save(out + "_bump.jpg", quality=88)


if __name__ == "__main__":
    main(sys.argv[1])
