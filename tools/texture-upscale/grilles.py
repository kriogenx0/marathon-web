"""The walls one can see through: smooth outlines instead of pixel steps, bars
with rounded edges, and the scanned metal and relief the other walls have.

usage: grilles.py PLUGIN_DIR SOURCE_DIR cNN_bNNN ...

SOURCE_DIR holds the plain see-through PNGs. Writes NAME.png and
NAME_bump.jpg and lists the bump map in the plugin's MML.
"""
import os
import re
import sys

import numpy as np
from PIL import Image, ImageFilter

import make_material_maps as maps

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE = maps.SIZE


def soften(a, radius):
    """Gaussian blur of a repeating 0..1 picture."""
    pad = int(radius * 4) + 1
    big = Image.fromarray((np.pad(a, pad, mode="wrap") * 255).astype(np.uint8))
    return np.asarray(big.filter(ImageFilter.GaussianBlur(radius)), np.float32)[pad:-pad, pad:-pad] / 255


def fill_holes(rgb, a):
    """Carry the metal's colours out over the gaps, so no gap colour bleeds in."""
    out, have = rgb * a[..., None], a.copy()
    for r in (1, 2, 4, 8, 16, 32):
        w = soften(a, r)
        c = np.dstack([soften(rgb[..., i] / 255 * a, r) for i in range(3)]) * 255 / np.maximum(w, 1e-3)[..., None]
        new = (have < .5) & (w > .02)
        out[new], have[new] = c[new], 1
    return np.clip(out, 0, 255).astype(np.uint8)


def outline(a):
    """The same shape without its steps, four times as fine, then brought down."""
    n = a.shape[0]
    s = soften(a, n / 128 * .85)
    pad = 8
    k = SIZE * 4 // n
    big = Image.fromarray((np.pad(s, pad, mode="wrap") * 255).astype(np.uint8))
    big = np.asarray(big.resize((big.width * k,) * 2, Image.BICUBIC), np.float32)[pad * k:-pad * k, pad * k:-pad * k] / 255
    hard = np.clip((big - .47) * 14 + .5, 0, 1)
    return hard.reshape(SIZE, 4, SIZE, 4).mean((1, 3))


def main(plugin, source, names):
    layers = maps.load_detail(os.path.join(HERE, "detail"))
    mml = os.path.join(plugin, "textures.mml")
    text = open(mml).read()
    for name in names:
        im = np.asarray(Image.open(os.path.join(source, name + ".png")).convert("RGBA"), np.float32)
        a = (im[..., 3] > 127).astype(np.float32)
        col, mat = maps.with_detail(fill_holes(im[..., :3], a), layers, seed=sum(map(ord, name)))
        alpha = outline(a)
        # Bars are round at the edge: they turn away from the eye and catch the light on top.
        h = np.clip(soften(alpha, 5) * 2 - 1, 0, 1) ** .6
        dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 5
        dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 5
        n = mat[..., :2].astype(np.float32) / 127.5 - 1 - np.dstack([dx, dy])
        n /= np.maximum(1, np.linalg.norm(n, axis=2, keepdims=True) * 1.05)
        mat[..., :2] = (n + 1) * 127.5
        lit = 1 + np.clip(dy * .5, -.35, .55) + np.clip(dx * .15, -.15, .15)
        col = np.clip(col * lit[..., None] * (.62 + .38 * np.clip(h * 1.6, 0, 1))[..., None], 0, 255).astype(np.uint8)
        out = os.path.join(plugin, "textures", name)
        Image.fromarray(np.dstack([col, (alpha * 255).astype(np.uint8)])).save(out + ".png", optimize=True)
        Image.fromarray(mat[..., :3]).save(out + "_bump.jpg", quality=82)
        text, k = re.subn(rf'(<texture [^>]*?)(?:offset_image="[^"]*" )?normal_image="textures/{name}\.png"/>',
                          rf'\1offset_image="textures/{name}_bump.jpg" normal_image="textures/{name}.png"/>', text)
        print(name, k)
    open(mml, "w").write(text)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
