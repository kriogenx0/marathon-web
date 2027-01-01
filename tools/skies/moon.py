"""The moon sky of Marathon 2 and Infinity: pale dust, brown spires, a banded
planet low in the sky and the alien ship. Each stands where Bungie's has it.

usage: moon.py OUT.png [WIDTH] [OVERSAMPLE]
"""
import sys

import numpy as np

from scene import *

W = int(sys.argv[2]) if len(sys.argv) > 2 else 2048
SS = int(sys.argv[3]) if len(sys.argv) > 3 else 1
H = W * 540 // 1024
HORIZON = .515
view = View(W * SS, H * SS, HORIZON, .20)
EYE = 1.6
LIGHT = np.array([-.55, .50, .67])                 # in the picture: right, up, toward us
rng = np.random.default_rng(29)
BOWLS = [(d * np.cos(a), d * np.sin(a), s) for d, a, s in
         zip(2.2 + 24 * rng.random(170) ** 1.3, 2 * np.pi * rng.random(170), .16 * (9 ** (rng.random(170) ** 2.2)))]


def height(x, y, r):
    h = -.3 + 1.5 * fbm(x * .11, y * .11, 4, 40) * smooth(3, 14, r) + 3.2 * eroded(x * .06, y * .06, 7, 60) * smooth(15, 30, r)
    for cx, cy, s in BOWLS:
        if s < .5:
            continue
        d = np.hypot(x - cx, y - cy) / s
        h = h + s * (.20 * np.where(d < 1, d * d - 1, 0) + .09 * np.exp(-((d - 1) / .25) ** 2))
    return h + .05 * (eroded(x * 1.7, y * 1.7, 9, 20) - .4)


def fine(x, y, r):
    h = height(x, y, r)
    for cx, cy, s in BOWLS:
        if s >= .5:
            continue
        d = np.hypot(x - cx, y - cy) / s
        h = h + s * (.22 * np.where(d < 1, d * d - 1, 0) + .10 * np.exp(-((d - 1) / .25) ** 2))
    pebbles = smooth(.70, .92, noise(x * 7, y * 7, 130)[0]) * .03 + smooth(.72, .9, noise(x * 17, y * 17, 131)[0]) * .012
    return h + pebbles * smooth(8, 3, r)


dist = view.terrain(height, EYE, .4, 60)
land = np.isfinite(dist)
th = view.u * 2 * np.pi
r = np.where(land, dist, 60)
x, y = r * np.cos(th), r * np.sin(th)
hgt, n = normal(fine, x, y, r, .003 + .0022 * r)
az = .30 * 2 * np.pi
L = np.array([np.cos(az) * .80, np.sin(az) * .80, .60])
lit = shadow(height, x, y, height(x, y, r), L, 8, 12)
sun = np.clip((n * L).sum(-1), 0, 1) * lit
dust = mix(rgb(136, 116, 106), rgb(176, 156, 142), fbm(x * .5, y * .5, 6, 31)[..., None]) * (.82 + .36 * fbm(x * 16, y * 16, 4, 3))[..., None]
# The long brown stain in front of the planet.
s = (view.u - .49) / .5
stain = smooth(.060, -.030, np.abs(view.v - (.545 + .62 * np.clip(s, 0, 1) ** .75) + .10 * (fbm(x * .8, y * .8, 6, 9) - .5)) - .055 * np.clip(1 - s * 1.2, .1, 1)) * smooth(-.02, .03, s) * smooth(1.0, .5, s)
dust = mix(dust, rgb(74, 34, 24), (.8 * stain * smooth(.30, .62, fbm(x * 1.6, y * 1.6, 7, 12) + .10))[..., None])
ground = dust * (sun[..., None] * rgb(255, 244, 232) * 1.25 + rgb(60, 62, 84) * .30)
ground = ground * (1 - .35 * smooth(6, 30, r))[..., None]

# Space.
def gas(places):
    return np.clip(sum(blob(view, u, v, s) * a for u, v, s, a in places), 0, 1.3)


img = np.zeros((view.h, view.w, 3), np.float32) + rgb(4, 4, 8)
c1, c2, c3 = gas_cloud(view, 1.0, 3), gas_cloud(view, 2.6, 13), gas_cloud(view, 1.6, 33)
blue = gas([(.03, .20, .20, 1), (.13, .37, .14, .8), (.48, .14, .20, 1), (.40, .40, .2, .9), (.82, .22, .18, 1), (.95, .38, .2, .7), (.26, .30, .2, .4)])
red = gas([(.20, .16, .07, 1), (.45, .27, .06, .9), (.62, .20, .09, 1), (.69, .32, .06, .9), (.01, .09, .06, .8), (.56, .02, .10, .6)])
img += rgb(36, 84, 190) * (.30 * blue * smooth(.28, .72, c1) * (.35 + 1.1 * c2))[..., None]
img += rgb(214, 70, 96) * (.6 * red * smooth(.26, .66, c3) * (.3 + 1.2 * c2))[..., None]
img += stars(view, 4200, 9, 1.0)


def planet(img, u, v, radius, bands, light):
    mask, a, b, c = ball(view, u, v, radius)
    tilt = a * .955 + b * .30                       # the bands stand nearly upright
    along = b * .955 - a * .30
    bend = fbm(tilt * 3 + 5, along * 2 + c, 5, 71)
    band = fbm(tilt * 7 + bend * 1.3, along * .7 + c * .5, 7, 75)
    curl = fbm(tilt * 14 + 3 * bend, along * 5 + 2 * band, 6, 78)
    lam = np.clip(a * light[0] + b * light[1] + c * light[2], 0, 1) ** .9
    col = mix(bands[0], bands[1], smooth(.32, .62, band * .75 + curl * .25)[..., None])
    col = mix(col, bands[2], (smooth(.56, .74, band) * .7)[..., None])
    face = col * (lam * 1.35)[..., None] + bands[1] * (.25 * (1 - c) ** 3 * lam)[..., None]
    return mix(img, face, mask[..., None])


light = LIGHT / np.linalg.norm(LIGHT)
img = planet(img, .597, .380, .163, (rgb(104, 64, 48), rgb(166, 122, 98), rgb(206, 178, 152)), light)
img = planet(img, .228, .077, .018, (rgb(20, 84, 44), rgb(52, 146, 76), rgb(150, 196, 150)), light)


# The ship, as rounded bodies met along each line of sight. One unit is 1/64
# of the picture's width; x right, y up, z toward us, from its box's corner.
def ship(img):
    u0, v0, unit = 280 / 1024, 60 / 540, 1 / 65.536
    sel = (view.u > u0 - .005) & (view.u < u0 + .2) & (view.v > v0 - .005) & (view.v < v0 + .20)
    px = (view.u[sel] - u0) / unit
    py = -(view.v[sel] - v0) / unit * (view.h / view.w)

    def rod(x, y, z, a, b, ra, rb, flat=1.0):
        a, b = np.array(a, float), np.array(b, float)
        d = b - a
        t = np.clip(((x - a[0]) * d[0] + (y - a[1]) * d[1] + (z - a[2]) * d[2]) / (d @ d), 0, 1)
        return np.sqrt((x - a[0] - t * d[0]) ** 2 + (y - a[1] - t * d[1]) ** 2 + ((z - a[2] - t * d[2]) / flat) ** 2) - (ra + (rb - ra) * t)

    def egg(x, y, z, c, size, turn):
        k, s = np.cos(turn), np.sin(turn)
        dx, dy = x - c[0], y - c[1]
        q = np.sqrt(((dx * k + dy * s) / size[0]) ** 2 + ((dy * k - dx * s) / size[1]) ** 2 + ((z - c[2]) / size[2]) ** 2)
        return (q - 1) * min(size)

    def join(a, b, k):
        h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
        return b + (a - b) * h - k * h * (1 - h)

    def body(x, y, z):
        plates = .018 * np.abs((x * 2.1 + y * .8) % 1 - .5) + .012 * np.abs((y * 3.4 - x * .5) % 1 - .5)
        d = rod(x, y, z, (.62, -.95, -.2), (8.8, -2.45, -.2), .02, .62, .55)
        d = join(d, rod(x, y, z, (.75, -1.0, -.15), (5.3, -2.65, .05), .02, .92, .40), .30)
        d = join(d, egg(x, y, z, (6.7, -3.45, .35), (2.7, .82, .80), -.10), .30)
        d = join(d, rod(x, y, z, (4.6, -3.1, .3), (5.6, -3.45, .5), .28, .42), .25)
        d = np.minimum(d, join(egg(x, y, z, (9.9, -3.05, .55), (1.15, .70, .72), -.14), rod(x, y, z, (10.9, -3.25, .3), (11.8, -3.8, .1), .22, .17), .2))
        d = join(d, rod(x, y, z, (6.95, -4.1, .3), (6.85, -6.2, .4), .26, .09), .18)
        for a, b, ra, rb in (((8.9, -4.0, .3), (10.2, -6.3, .8), .13, .05), ((10.35, -3.7, .6), (10.8, -5.2, .9), .07, .03),
                             ((7.75, -1.95, -.2), (8.15, -1.2, -.3), .035, .015), ((9.15, -2.25, .2), (9.7, -1.05, 0), .045, .018)):
            d = np.minimum(d, rod(x, y, z, a, b, ra, rb))
        port = np.sqrt((x - 5.5) ** 2 + (y + 3.45) ** 2 + ((z - 1.0) * 1.0) ** 2) - .33
        return np.maximum(d, -port) + plates

    z = np.full(px.shape, 2.2)
    for _ in range(90):                             # flattened parts overstate their distance: small steps, and back out
        z = np.maximum(z - np.clip(body(px, py, z), -.3, .5) * .35, -3)
    hit = (body(px, py, z) < .03) & (z > -2.5)
    e = .02
    g = np.stack([body(px + e, py, z) - body(px - e, py, z), body(px, py + e, z) - body(px, py - e, z), body(px, py, z + e) - body(px, py, z - e)], -1)
    g /= np.linalg.norm(g, axis=-1, keepdims=True) + 1e-9
    lam = np.clip((g * light).sum(-1), 0, 1)
    shade = np.ones_like(z)
    for k in range(1, 12):
        d = .12 * k
        shade = np.minimum(shade, np.clip(body(px + light[0] * d, py + light[1] * d, z + light[2] * d) / d * 8 + .3, 0, 1))
    half = light + np.array([0, 0, 1.])
    spec = np.clip((g * half).sum(-1) / np.linalg.norm(half), 0, 1) ** 28
    wear = fbm(px * 5, py * 5 + z, 6, 200)
    col = mix(rgb(46, 48, 44), rgb(92, 90, 80), wear[..., None])
    # Hull plates of uneven age, and the seams between them.
    i, j = np.floor(px * 2.3 + py * .6), np.floor(py * 4.2 - px * .55)
    col = col * (.62 + .7 * ((np.sin(i * 12.9 + j * 78.2) * 43758.5) % 1))[..., None]
    seam = np.minimum(np.abs((px * 2.3 + py * .6) % 1 - .5), np.abs((py * 4.2 - px * .55) % 1 - .5))
    col = col * (1 - .6 * smooth(.44, .49, .5 - np.minimum(seam, .5) + 0))[..., None]
    green = smooth(1.0, .2, np.hypot(px - 9.15, py + 3.05)) + .7 * smooth(.75, .2, np.hypot((px - 8.2) * .7, py + 2.95))
    col = mix(col, rgb(70, 116, 22), np.clip(green * (.2 + wear), 0, .8)[..., None])
    out = col * (lam * shade * 1.7 + .10)[..., None] + (spec * shade * .30)[..., None]
    out = out + rgb(60, 90, 160) * (.10 * np.clip(-g[..., 0], 0, 1))[..., None]
    port = smooth(.36, .28, np.hypot(px - 5.5, py + 3.45))
    out = mix(out, mix(rgb(222, 150, 98), rgb(130, 78, 50), fbm(px * 7, py * 7, 4, 210)[..., None]), port[..., None])
    glow = smooth(.30, .05, np.hypot((px - 10.65) * .8, py + 3.65))
    out = out + rgb(255, 110, 30) * glow[..., None]
    img[sel] = np.where(hit[..., None], out, img[sel])


ship(img)
img = np.where(land[..., None], ground, img)

# Spires: leaning horns of worn brown stone. Foot, tip (in Bungie's 1024 x 540
# points) and width at the foot; those further back come first.
HORNS = [(20, 300, 44, 262, 20), (62, 306, 80, 196, 30), (84, 308, 116, 178, 40), (118, 306, 141, 184, 32), (140, 308, 191, 98, 52),
         (165, 312, 206, 170, 44), (196, 312, 248, 128, 50), (222, 312, 250, 190, 40), (246, 312, 280, 152, 38), (276, 310, 310, 178, 34), (290, 318, 306, 262, 24),
         (348, 268, 366, 192, 28), (384, 272, 412, 226, 20), (402, 272, 424, 238, 22), (430, 274, 448, 240, 22), (452, 276, 466, 246, 20),
         (478, 284, 518, 172, 30), (500, 276, 512, 238, 20), (574, 262, 586, 222, 18), (612, 268, 627, 196, 22),
         (690, 294, 722, 216, 30), (706, 298, 768, 126, 40), (742, 300, 762, 196, 38), (764, 302, 820, 110, 50), (796, 306, 836, 190, 44), (816, 306, 874, 140, 42),
         (846, 308, 884, 196, 36), (872, 312, 892, 238, 28), (926, 290, 962, 226, 26), (948, 294, 1002, 170, 34), (978, 296, 990, 236, 22)]
for k, (x0, y0, x1, y1, wide) in enumerate(HORNS):
    big = wide * (.98 if y0 - y1 > 60 else .9)
    X, Y = view.u * 1024, view.v * 540
    X = np.where(X - x0 > 512, X - 1024, np.where(X - x0 < -512, X + 1024, X))
    dx, dy = x1 - x0, y1 - y0
    long = np.hypot(dx, dy)
    sel = (X > min(x0, x1) - wide * 1.6) & (X < max(x0, x1) + wide * 1.6) & (Y > y1 - 8) & (Y < y0 + 14)
    a, b = X[sel] - x0, Y[sel] - y0
    t = (a * dx + b * dy) / long ** 2
    side = (a * -dy + b * dx) / long                # points off the axis, + to the right
    side = side + 5 * (fbm(t * 5 + k * 3, side * .02, 3, 300) - .5) * smooth(0, .3, t)
    tt = np.clip(t, 0, 1)
    knobs = fbm(tt * 9 + k * 7, side * .05 + k, 5, 310)
    half = big * .5 * (1.35 * (1 - tt) ** 1.6 + .42 * (1 - tt) ** .35 + .10) * (.72 + .56 * knobs)
    half = half * np.sqrt(np.clip((1.0 - t) * 14, 0, 1)) + 1e-3
    q = side / half
    inside = np.clip((half - np.abs(side)) * view.w / 1024 + .5, 0, 1) * (t < 1)
    foot = smooth(y0 + 6, y0 - 5, Y[sel] + 7 * (fbm(X[sel] * .09, Y[sel] * .05, 4, 330) - .5) + 9 * q * q)
    q = np.clip(q, -1, 1)
    phi = np.arcsin(q)
    def skin(phi, s):
        return eroded(phi * 1.3 + k * 5, s * .055, 8, 340) + .35 * ridges(phi * 2.2 + k * 3 + s * .02, s * .018, 5, 350)
    s0 = skin(phi, tt * long)
    ex = (skin(phi + .04, tt * long) - s0) / .04
    ey = (skin(phi, tt * long + 1) - s0)
    nx, nz, ny = q - ex * .55 * np.cos(phi), np.sqrt(1 - q * q), .18 - ey * 6
    # turned with the lean of the horn
    lean = np.arctan2(dx, -dy)
    rx, ry = nx * np.cos(lean) + ny * np.sin(lean), ny * np.cos(lean) - nx * np.sin(lean)
    ln = np.sqrt(rx * rx + ry * ry + nz * nz)
    lam = np.clip((rx * light[0] + ry * light[1] + nz * light[2]) / ln, 0, 1)
    shine = np.clip((rx * light[0] * .7 + ry * light[1] * .7 + nz * 1.0) / ln / 1.12, 0, 1) ** 22
    stone = mix(rgb(44, 25, 18), rgb(104, 60, 40), smooth(.25, .75, s0)[..., None])
    stone = mix(stone, rgb(104, 88, 80), (smooth(.15, .0, tt + .25 * (knobs - .5)) * smooth(.3, .6, s0) * .8)[..., None])
    c = stone * (lam * 1.45 * (.35 + .9 * smooth(.15, .55, s0)) + .07)[..., None] + rgb(255, 190, 140) * (shine * .10)[..., None]
    c = c + rgb(60, 90, 170) * (.05 * np.clip(q, 0, 1) ** 3)[..., None]
    img[sel] = mix(img[sel], c, (inside * foot)[..., None])

finish(img, (W, H)).save(sys.argv[1])
