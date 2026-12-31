"""A square of lava that repeats: plates of cooling crust with molten seams.

usage: lava.py OUT.jpg [SIZE]
"""
import sys

import numpy as np
from PIL import Image

N = int(sys.argv[2]) if len(sys.argv) > 2 else 1024
u, v = np.meshgrid((np.arange(N) + .5) / N, (np.arange(N) + .5) / N)


def noise(x, y, cells, seed):
    t = np.random.default_rng(seed).random((cells, cells))
    x, y = x * cells, y * cells
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    f, g = x - i, y - j
    f, g = f * f * f * (f * (f * 6 - 15) + 10), g * g * g * (g * (g * 6 - 15) + 10)
    a = lambda dj, di: t[(j + dj) % cells, (i + di) % cells]
    return (a(0, 0) * (1 - f) + a(0, 1) * f) * (1 - g) + (a(1, 0) * (1 - f) + a(1, 1) * f) * g


def fbm(x, y, cells, octaves, seed):
    return sum(noise(x, y, cells << k, seed + k) * .5 ** k for k in range(octaves)) / (2 - 2 ** (1 - octaves))


def seams(x, y, cells, seed):
    """Distance to the nearest edge between plates, and each plate's number."""
    r = np.random.default_rng(seed)
    px, py, num = r.random((cells, cells)), r.random((cells, cells)), r.random((cells, cells))
    x, y = x * cells, y * cells
    i, j = np.floor(x).astype(int), np.floor(y).astype(int)
    d1, near, pts = np.full(x.shape, 9.), np.zeros(x.shape), []
    nx, ny = np.zeros(x.shape), np.zeros(x.shape)
    for dj in range(-2, 3):
        for di in range(-2, 3):
            jj, ii = (j + dj) % cells, (i + di) % cells
            ax, ay = i + di + px[jj, ii] - x, j + dj + py[jj, ii] - y
            d = ax * ax + ay * ay
            m = d < d1
            d1, near = np.where(m, d, d1), np.where(m, num[jj, ii], near)
            nx, ny = np.where(m, ax, nx), np.where(m, ay, ny)
            pts.append((ax, ay))
    edge = np.full(x.shape, 9.)
    for ax, ay in pts:
        ex, ey = ax - nx, ay - ny
        l = np.hypot(ex, ey)
        e = ((ax + nx) * ex + (ay + ny) * ey) / 2 / np.maximum(l, 1e-6)
        edge = np.where(l > 1e-4, np.minimum(edge, e), edge)
    return edge, near


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


wx = u + .11 * (fbm(u, v, 4, 6, 1) - .5) + .02 * (fbm(u, v, 24, 4, 7) - .5)
wy = v + .11 * (fbm(u, v, 4, 6, 11) - .5) + .02 * (fbm(u, v, 24, 4, 17) - .5)
big, plate = seams(wx, wy, 5, 3)
small, chip = seams(wx, wy, 13, 5)
flow = fbm(u, v, 3, 5, 21)                       # where it runs hotter
width = .030 + .10 * smooth(.48, .80, flow)
heat = 1.05 * np.exp(-(np.maximum(big, 0) / width) ** 1.1)
heat = heat + .55 * np.exp(-(np.maximum(small, 0) / (.05 + .07 * smooth(.5, .8, flow))) ** 1.1) * smooth(.42, .72, flow)
heat = heat + .16 * smooth(.60, .85, flow)
skin = fbm(u, v, 16, 6, 31)
heat = np.clip(heat * (.45 + .95 * skin), 0, 1.1)

# Crust: ropy relief lit from one side, and the glow of the seams on it.
h = .5 * fbm(wx, wy, 10, 7, 41) + .10 * np.sin((fbm(u, v, 5, 4, 51) * 30 + plate * 6)) + .5 * smooth(0, .22, big)
sx, sy = (np.roll(h, 1, 1) - np.roll(h, -1, 1)) * N / 34, (np.roll(h, 1, 0) - np.roll(h, -1, 0)) * N / 34
light = np.clip((sx * .5 + sy * .5 + .75) / np.sqrt(1 + sx * sx + sy * sy), 0, 1.3)
c = lambda *k: (np.array(k) / 255.) ** 2.2
crust = (c(74, 50, 42) * (.45 + .6 * plate[..., None]) * (.5 + skin[..., None])) * light[..., None]
img = crust + c(255, 60, 8) * (.30 * np.exp(-np.maximum(big, 0) / .13) * (.3 + .7 * light) + .025)[..., None]
stops = np.array([0, .22, .45, .68, .9, 1.25])
ramp = np.array([c(40, 6, 0), c(150, 20, 2), c(236, 66, 4), c(255, 132, 16), c(255, 208, 72), c(255, 244, 176)])
glow = np.stack([np.interp(heat, stops, ramp[:, k]) for k in range(3)], -1)
img = img + (glow - img) * smooth(.12, .42, heat)[..., None]
Image.fromarray((np.clip(img, 0, 1) ** (1 / 2.2) * 255 + .5).astype(np.uint8)).save(sys.argv[1], quality=88, subsampling=0)
