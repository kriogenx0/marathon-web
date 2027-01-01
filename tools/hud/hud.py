"""Draws the on-screen display's instruments: the motion sensor's dial and glass,
its compass lamps, and the health and oxygen gauge with its lit fills.

usage: hud.py OUTDIR
Everything is worked out at 3x and brought down; one HUD unit is 4 pixels.
"""
import os
import sys

import numpy as np
from PIL import Image

OUT, K, SS = sys.argv[1], 4, 3
rng = np.random.default_rng(7)
LIGHT = np.array([-.45, -.70, .62])
LIGHT /= np.linalg.norm(LIGHT)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def field(w, h):
    y, x = np.mgrid[0:h * K * SS, 0:w * K * SS]
    return (x + .5) / (K * SS), (y + .5) / (K * SS)


def save(name, rgb, a):
    im = np.dstack([np.clip(rgb, 0, 1) ** (1 / 2.2) * np.ones(a.shape + (3,)), np.clip(a, 0, 1)])
    im[..., :3] *= im[..., 3:]                      # average colour by coverage
    h, w = a.shape[0] // SS, a.shape[1] // SS
    im = im.reshape(h, SS, w, SS, 4).mean((1, 3))
    im[..., :3] /= np.maximum(im[..., 3:], 1e-4)
    Image.fromarray((np.clip(im, 0, 1) * 255 + .5).astype(np.uint8), 'RGBA').save(os.path.join(OUT, name), optimize=True)


def metal(height, x, y, brush, base=(.115, .125, .125)):
    """Dark worn metal with the given relief (in units)."""
    height = height + brush * .012
    gy, gx = np.gradient(height, 1 / (K * SS))
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    lam = np.clip((n * LIGHT).sum(2), 0, 1)
    h = LIGHT + np.array([0, 0, 1])
    s = np.clip((n * (h / np.linalg.norm(h))).sum(2), 0, 1)
    sky = smooth(.2, 1, -n[..., 1])                 # the room above, mirrored
    c = np.array(base)[None, None] * (.30 + 1.1 * lam + .12 * brush)[..., None]
    return c + (s ** 40 * .55 + s ** 8 * .10 + sky * .20)[..., None] * np.array([1, .98, .94])


def grain(shape, along):
    g = rng.normal(size=shape)
    k = np.ones(along) / along
    return np.apply_along_axis(lambda r: np.convolve(np.r_[r, r[:along - 1]], k, 'valid'), 1, g) * along ** .5


# --- motion sensor: 80 units across, its glass 70
S, C, R = 80, 40., 35.
x, y = field(S, S)
dx, dy = x - C, y - C
r, th = np.hypot(dx, dy), np.arctan2(dy, dx)
ring = np.sqrt(np.clip(1 - ((r - 37.2) / 2.6) ** 2, 0, 1)) * 1.9 - .5 * np.exp(-((r - 37.2) / .28) ** 2)
turn = grain((64, 2048), 5)
brush = turn[(np.clip((r - 34) * 10, 0, 63)).astype(int), ((th / (2 * np.pi) + .5) * 2047).astype(int)] * .25
body = metal(ring, x, y, brush)
glass = r < R
line = lambda d, w: smooth(w, w * .35, np.abs(d))
face = np.array([.0035, .016, .008]) * (1.5 - .9 * (r / R) ** 2)[..., None]
marks = sum(line(r - q, .34) * a for q, a in ((8.75, .5), (17.5, .55), (26.25, .5)))
marks = marks + (line(dx, .26) + line(dy, .26)) * .32 * (r > 3) * (r < 33)
ticks = np.abs((th / (2 * np.pi) * 24 + .5) % 1 - .5) * 2 * np.pi / 24 * r
marks = marks + line(ticks, .36) * smooth(31.2, 31.6, r) * .9
face = face + np.array([.03, .22, .08]) * marks[..., None]
face = face * (1 - .75 * smooth(R - 4.5, R, r) * smooth(.4, -.9, (dx + dy) / (r + 1e-6) / 1.42 * -1))[..., None]
rgb = np.where(glass[..., None], face, body)
save('dial.png', rgb, np.where(glass, .93, smooth(39.9, 39.5, r)))

# The glass over the contacts: a window's reflection and a bright lower rim.
a = smooth(34, 31, r) * smooth(-3, -9, dy + .35 * dx + 10 * (dx / R) ** 2 - 2) * (.05 + .13 * smooth(6, -32, dy))
a = a + .20 * smooth(30.5, 34.8, r) * smooth(.45, 1, (dx + dy) / (r + 1e-6) / 1.42)
save('glass.png', np.ones(r.shape + (3,)) * np.array([.80, .95, 1.0]), a * (r < R))

# One compass lamp, a lit piece of the rim at the top right; turned for the rest.
arc = np.abs(th + np.pi / 4)
lamp = smooth(.62, .58, arc) * smooth(1.05, .75, np.abs(r - 37.2))
halo = np.exp(-(np.maximum(np.abs(r - 37.2) - .8, 0) / 1.6) ** 2) * smooth(.85, .5, arc)
core = np.array([.35, 1.0, .40]) + .55 * (lamp * np.exp(-((r - 37.0) / .5) ** 2))[..., None]
save('lamp_ne.png', core, np.maximum(lamp, .45 * halo))
im = Image.open(os.path.join(OUT, 'lamp_ne.png'))
for name, t in (('nw', Image.Transpose.FLIP_LEFT_RIGHT), ('se', Image.Transpose.FLIP_TOP_BOTTOM), ('sw', Image.Transpose.ROTATE_180)):
    im.transpose(t).save(os.path.join(OUT, f'lamp_{name}.png'), optimize=True)

# --- gauge: 188 x 24, health window 180 x 9 at (4, 4), oxygen 180 x 4 at (4, 16)
W, H = 188, 24
x, y = field(W, H)


def box(x0, y0, w, h, rad):
    qx, qy = np.abs(x - x0 - w / 2) - w / 2 + rad, np.abs(y - y0 - h / 2) - h / 2 + rad
    return np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rad


edge, hp, ox = box(0, 0, W, H, 4), box(4, 4, 180, 9, 2), box(4, 16, 180, 4, 1.6)
relief = 1.5 * smooth(0, -2.2, edge) - .9 * smooth(1.0, 0, np.minimum(hp, ox))
brush = grain(x.shape, 90) * .30
body = metal(relief, x, y, brush)
hole = np.minimum(hp, ox) < 0
deep = np.array([.010, .012, .013]) * (1 + 1.2 * smooth(4, 13, y))[..., None] * np.ones(x.shape + (1,))
notch = line((x - 4 + 22.5) % 45 - 22.5, .30) * (hp < 0) * (x > 10) * (x < 178)
deep = deep + .05 * notch[..., None]
save('gauge.png', np.where(hole[..., None], deep, body), np.where(hole, .88, smooth(0, -.3, edge)))


def fill(name, w, h, rad):
    global x, y
    x, y = field(w, h)
    d = box(0, 0, w, h, rad)
    q = (y / h - .5) * 2
    glow = .30 + .75 * np.exp(-((q - .25) / .62) ** 2)           # lit gas in a tube
    shine = .85 * np.exp(-((q + .58) / .15) ** 2) + .16 * np.exp(-((q - .80) / .10) ** 2)
    c = np.ones(x.shape + (3,)) * np.clip(glow * .8 + shine, 0, 1)[..., None]
    save(name, c, smooth(0, -.3, d))


# White, so the display can tint them; and the highlight on its own, untinted.
fill('fill_health.png', 180, 9, 2)
fill('fill_oxygen.png', 180, 4, 1.6)
x, y = field(180, 16)
q1, q2 = (y / 9 - .5) * 2, ((y - 12) / 4 - .5) * 2
a = .55 * np.exp(-((q1 + .60) / .13) ** 2) * (y < 9) + .5 * np.exp(-((q2 + .5) / .2) ** 2) * (y > 12)
save('tube.png', np.ones(x.shape + (3,)), a * smooth(1, 3, x) * smooth(179, 177, x))

# --- contacts: a cross, a diamond and a hollow square, glowing, 12 units with their halo
x, y = field(12, 12)
dx, dy = np.abs(x - 6), np.abs(y - 6)
cross = np.minimum(np.maximum(dx - 3, dy - .95), np.maximum(dx - .95, dy - 3))
diamond = (dx + dy - 3.2) / 1.41
square = np.abs(np.maximum(dx, dy) - 2.4) - .65
for name, d in (('friend', cross), ('alien', diamond), ('hostile', square)):
    a = np.maximum(smooth(.15, -.15, d), .55 * np.exp(-np.maximum(d, 0) / .9) * smooth(6, 4, np.hypot(dx, dy)))
    save(f'blip_{name}.png', np.ones(x.shape + (3,)) * (.72 + .28 * smooth(0, -.8, d))[..., None], a)
