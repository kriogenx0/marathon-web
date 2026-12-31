"""Skies in open space: Marathon 2's planet among nebulae, and Infinity's
plain stars. Each thing stands where Bungie's picture has it.

usage: space.py planet|stars OUT.png [WIDTH] [OVERSAMPLE]
"""
import sys

import numpy as np

from scene import *

MODE = sys.argv[1]
W = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
SS = int(sys.argv[4]) if len(sys.argv) > 4 else 1
H = W * 540 // 1024
view = View(W * SS, H * SS, .5, .2)
ASP = W / H


def cloud(scale, seed, octaves=8):
    def at(u):
        x, y = u * ASP * 3.2 * scale, view.v * 3.2 * scale
        bend, bend2 = fbm(x * .8, y * .8, 5, seed + 40), fbm(x * .8, y * .8, 5, seed + 45)
        return fbm(x + 1.7 * bend, y - 1.7 * bend2, octaves, seed)
    return strip(at, view.u)


def near(u, v, size):
    d = np.hypot(((view.u - u + .5) % 1 - .5) * ASP, view.v - v) / size
    return np.exp(-d * d)


img = np.zeros((view.h, view.w, 3), np.float32) + rgb(4, 4, 7)
if MODE == "stars":
    # Clusters where the original has them, and the faint band of a galaxy.
    knots = sum(near(u, v, .10) * a for u, v, a in [(.87, .23, 1), (.09, .57, 1), (.27, .67, 1), (.20, .22, .7), (.53, .28, .7), (.19, .61, .8), (.66, .64, .6)])
    dust = cloud(1.3, 3)
    img = img + rgb(96, 104, 140) * (.035 * knots * smooth(.3, .7, dust))[..., None]
    img = img + stars(view, 5200, 9, .8) + stars(view, 26000, 11, .30) * (knots * 1.6)[..., None]
else:
    blue = sum(near(u, v, s) * a for u, v, s, a in [(.76, .22, .30, 1), (.86, .12, .24, 1), (.07, .28, .24, .7), (.50, .80, .16, .8), (.69, .82, .12, .5),
                                                    (.92, .40, .22, .8), (.03, .62, .2, .5), (.97, .86, .16, .5), (.12, .05, .2, .5)])
    red = sum(near(u, v, s) * a for u, v, s, a in [(.54, .40, .16, 1), (.84, .58, .14, 1), (.91, .55, .09, .9), (.085, .35, .06, .8), (.675, .56, .05, .8),
                                                   (.30, .83, .05, .7), (.05, .71, .05, .5), (.63, .04, .08, .5)])
    gas, fine = cloud(1.0, 3), cloud(2.6, 13)
    lane = smooth(.42, .62, cloud(1.8, 23))
    body = smooth(.30, .72, gas) * (.35 + 1.1 * fine) * (1 - .75 * lane)
    img = img + rgb(52, 92, 200) * (.42 * np.clip(blue, 0, 1.3) * body)[..., None]
    img = img + rgb(120, 170, 235) * (.30 * np.clip(blue, 0, 1.2) * smooth(.52, .8, gas) * fine)[..., None]
    img = img + rgb(224, 66, 74) * (.75 * np.clip(red, 0, 1.2) * smooth(.28, .66, cloud(1.5, 33)) * (.3 + 1.2 * fine) * (1 - .6 * lane))[..., None]
    img = img + rgb(236, 150, 220) * (1.5 * near(.925, .36, .08) * smooth(.40, .75, cloud(2.0, 53)) * fine)[..., None]
    img = img + stars(view, 5200, 9, 1.0) * (1 - .5 * lane * np.clip(blue + red, 0, 1))[..., None]

    def planet(img, u, v, radius, light):
        mask, a, b, c = ball(view, u, v, radius)
        air_mask, *_ = ball(view, u, v, radius * 1.02)
        def relief(a, b, c):
            return eroded(a * 3.2 + c * 1.7, b * 3.2 - c * 1.3, 10, 60)
        e = 1.2 / (radius * view.h)
        h0 = relief(a, b, c)
        # Land high, dry seas low; ice toward the top, as on the original.
        n = np.stack([a - (relief(a + e, b, c) - h0) / e * .10, b - (relief(a, b + e, c) - h0) / e * .10, c], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        lam = np.clip((n * light).sum(-1), 0, 1)
        soft = np.clip((np.stack([a, b, c], -1) * light).sum(-1) * 1.6 + .1, 0, 1)
        wide = fbm(a * 1.6 + c + 2, b * 1.6 - c, 7, 77)
        rust, ochre = mix(rgb(86, 44, 26), rgb(176, 96, 46), h0[..., None]), mix(rgb(112, 98, 62), rgb(196, 166, 104), h0[..., None])
        col = mix(rust, ochre, smooth(.40, .60, wide)[..., None])
        col = mix(col, rgb(116, 152, 124), (smooth(.42, .85, wide + b * .45) * .6)[..., None])
        swirl = fbm(a * 2.4 + 1.8 * fbm(a * 2, b * 3, 4, 88) + c, b * 6 - a * 2, 8, 85)
        veil = smooth(.54, .76, swirl) * .75
        face = mix(col, rgb(236, 226, 206), veil[..., None]) * (lam * soft * 1.9)[..., None]
        rim = (1 - c) ** 3 * soft
        face = face + rgb(150, 196, 214) * (rim * .55)[..., None]
        img = mix(img, img + rgb(140, 190, 214) * .25 * soft[..., None], (air_mask * (1 - mask))[..., None])
        return mix(img, face, mask[..., None])

    light = np.array([-.62, .30, .72]) / np.linalg.norm([-.62, .30, .72])
    img = planet(img, .327, .427, .277, light)
    img = planet(img, .945, .452, .028, light)
finish(img, (W, H)).save(sys.argv[2])
