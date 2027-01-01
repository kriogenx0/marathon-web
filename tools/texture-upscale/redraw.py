"""Enlarge a wall 4x without a trained model: dithering is averaged away inside
each patch of colour, and steps along edges are drawn out into clean lines.
For the walls the upscaled set left out (Marathon 1's 17:27, 19:6 and 19:17).

usage: redraw.py [--gentle] OUT_DIR IN.png ...       (IN from extract_shapes.py)
--gentle: for small round things and lettering, which full strength eats into
"""
import os
import sys

import numpy as np
from PIL import Image

SCALE = 4


def blur(a, sigma):
    """Gaussian blur of a repeating picture."""
    fy = np.fft.fftfreq(a.shape[0])[:, None]
    fx = np.fft.fftfreq(a.shape[1])[None]
    g = np.exp(-2 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy))
    if a.ndim == 3:
        g = g[..., None]
    return np.fft.ifft2(np.fft.fft2(a, axes=(0, 1)) * g, axes=(0, 1)).real


def undither(a, tone, radius=2):
    """Average each pixel with its neighbours of nearly the same colour, judged
    on a softened copy so a speckle does not count as a colour of its own."""
    guide = .5 * blur(a, .8) + .5 * a
    total, weight = 0, 0
    for dy in range(-radius, radius + 1):
        for dx in range(-radius, radius + 1):
            move = lambda p: np.roll(p, (dy, dx), (0, 1))
            d2 = ((move(guide) - guide) ** 2).sum(2, keepdims=True)
            w = np.exp(-(dx * dx + dy * dy) / 3.0 - d2 / (2 * tone * tone))
            total, weight = total + w * move(a), weight + w
    return total / weight


def slope(a):
    return (np.roll(a, -1, 1) - np.roll(a, 1, 1)) / 2, (np.roll(a, -1, 0) - np.roll(a, 1, 0)) / 2


def draw_out(a, rounds=14):
    """Coherence-enhancing shock filter (Weickert 2003): colours spread along
    an edge up to the line where it turns, which sharpens and straightens it. Soft shading
    has no edge to find and is left alone."""
    hard = np.sqrt(sum(p * p for p in slope(blur(a.mean(2), 1.2))))
    hard = np.clip((blur(hard, 1.5) - 8) / 8, 0, 1)[..., None]
    for _ in range(rounds):
        l = blur(a.mean(2), 1.1)
        gx, gy = slope(l)
        xx, xy, yy = (blur(p, 3.0) for p in (gx * gx, gx * gy, gy * gy))
        angle = .5 * np.arctan2(2 * xy, xx - yy)      # across the edges
        c, s = np.cos(angle), np.sin(angle)
        lxx = np.roll(l, -1, 1) - 2 * l + np.roll(l, 1, 1)
        lyy = np.roll(l, -1, 0) - 2 * l + np.roll(l, 1, 0)
        lxy = slope(gx)[1]
        turn = np.tanh((c * c * lxx + 2 * c * s * lxy + s * s * lyy) * 3)[..., None]
        near = [np.roll(a, m, (0, 1)) for m in ((0, 1), (0, -1), (1, 0), (-1, 0))]
        up, down = np.maximum.reduce([a] + near), np.minimum.reduce([a] + near)
        a = a + .4 * hard * np.where(turn < 0, -turn * (up - a), turn * (down - a))
    return a


def main(out, paths, gentle=False):
    os.makedirs(out, exist_ok=True)
    for path in paths:
        # Some are a pixel or two over 128, and those pixels are blank.
        a = np.asarray(Image.open(path).convert("RGB"), np.float32)[:128, :128]
        a = undither(a, 9 if gentle else 20)
        pad = 8
        big = Image.fromarray(np.clip(np.pad(a, ((pad, pad), (pad, pad), (0, 0)), "wrap"), 0, 255).astype(np.uint8))
        big = big.resize((big.width * SCALE, big.height * SCALE), Image.BICUBIC)
        k = pad * SCALE
        b = blur(np.asarray(big, np.float32)[k:-k, k:-k], 1.2 if gentle else 1.6)
        b = blur(draw_out(b, 3 if gentle else 14), .6)
        name = os.path.splitext(os.path.basename(path))[0] + ".jpg"
        Image.fromarray(np.clip(b, 0, 255).astype(np.uint8)).save(os.path.join(out, name), quality=92, subsampling=0)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--gentle"]
    main(args[0], args[1:], "--gentle" in sys.argv)
