"""Marathon 1's sky, a square of stars that repeats: Bungie's own stars, each
where it was and in its colour but as fine points, over fainter ones.

usage: startile.py SOURCE.png OUT.jpg     (SOURCE from extract_shapes.py)
"""
import sys

import numpy as np
from PIL import Image

N = 1024
src = np.asarray(Image.open(sys.argv[1]).convert("RGB"), np.float32)
k = N // src.shape[0]
rng = np.random.default_rng(1)
sky = np.zeros((N, N, 3), np.float32) + np.array([.0001, .0001, .0002])
yy, xx = np.mgrid[-12:13, -12:13]


def star(x, y, colour, light, size):
    ix, iy = int(x), int(y)
    d2 = (xx - (x - ix)) ** 2 + (yy - (y - iy)) ** 2
    spot = np.exp(-d2 / (2 * size ** 2)) + .035 * np.exp(-np.sqrt(d2) / (1.6 * size))
    sky[np.ix_((iy + yy[:, 0]) % N, (ix + xx[0]) % N)] += spot[..., None] * colour * light


for y, x in np.argwhere(src.max(2) > 24):
    c = (src[y, x] / 255) ** 2.2
    light = c.max()
    c = .45 * c / light + .55                       # real stars are only tinted
    star((x + rng.random()) * k, (y + rng.random()) * k, c, .35 + 2.6 * light, .95 + .9 * light)
for _ in range(1500):
    warm = rng.random()
    c = np.array([.75 + .25 * warm, .86, 1.05 - .35 * warm])
    star(rng.random() * N, rng.random() * N, c, .012 + .10 * rng.random() ** 5, .85)
out = np.clip(1 - np.exp(-1.6 * sky), 0, 1) ** (1 / 2.2)
Image.fromarray((out * 255 + rng.random((N, N, 1)) * .8).astype(np.uint8)).save(sys.argv[2], quality=90, subsampling=0)
