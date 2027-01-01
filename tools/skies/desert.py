"""Marathon Infinity's desert skies: far mountains over dunes, by day and at
night. The outlines follow Bungie's picture.

usage: desert.py day|night OUT.png [WIDTH] [OVERSAMPLE]
"""
import sys

import numpy as np

from scene import *

NIGHT = sys.argv[1] == "night"
W = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
SS = int(sys.argv[4]) if len(sys.argv) > 4 else 1
H = W * 540 // 1024
HORIZON = .50
view = View(W * SS, H * SS, HORIZON, 0.20)
EYE = 2.2
# Mountains: place along the strip, distance, height, width.
PEAKS = [(.625, 52, 16.0, 13), (.66, 54, 14.5, 12), (.70, 54, 13.0, 12), (.745, 56, 11.5, 11), (.585, 50, 10.5, 9),
         (.79, 56, 8.5, 9), (.54, 52, 7.0, 8), (.385, 46, 7.5, 7), (.42, 47, 6.2, 7), (.345, 47, 5.6, 6),
         (.05, 52, 10.0, 9), (.085, 53, 8.6, 8), (.015, 52, 8.0, 8), (.20, 50, 5.8, 7), (.24, 50, 5.2, 6),
         (.86, 53, 7.0, 8), (.91, 52, 7.6, 8), (.96, 52, 7.4, 7)]


def place(u, d):
    return d * np.cos(2 * np.pi * u), d * np.sin(2 * np.pi * u)


def dunes(x, y):
    """Long crests, gentle to windward and steep behind."""
    bend = 5 * fbm(x * .06, y * .06, 3, 21)
    t = (x * .20 + y * .09 + bend) % 1
    crest = np.where(t < .60, smooth(0, .60, t), smooth(1, .60, t))
    return crest * (.35 + fbm(x * .12, y * .12, 3, 25))


def height(x, y, r, octaves=8):
    out = smooth(16, 40, r)
    h = -.7 + 1.3 * dunes(x, y) * smooth(2, 9, r) * smooth(34, 18, r) + 2.4 * fbm(x * .05, y * .05, 3, 40) * out
    bx = x + 7 * (fbm(x * .10, y * .10, 5, 71) - .5)
    by = y + 7 * (fbm(x * .10, y * .10, 5, 75) - .5)
    gully = ridges(x * .16, y * .16, octaves, 80)
    for u, d, a, s in PEAKS:
        cx, cy = place(u, d)
        q = np.sqrt((bx - cx) ** 2 + (by - cy) ** 2 + .2) / (s * 1.25)
        c = np.clip(1 - .62 * q * (1 + .35 * (gully - .5)), 0, 1)
        h = np.maximum(h, h * .4 + a * (.75 * c ** 1.5 + .25 * c ** 4))
    return h + 4.6 * (gully - .42) * smooth(.5, 6, h) * out


def coarse(x, y, r):
    return height(x, y, r, 4)


dist = view.terrain(height, EYE, 0.5, 90)
land = np.isfinite(dist)
th = view.u * 2 * np.pi
r = np.where(land, dist, 90)
x, y = r * np.cos(th), r * np.sin(th)
hgt, n = normal(height, x, y, r, 0.004 + 0.0022 * r)

# Wind ripples in the near sand, only in the light: too fine for the outline.
wind = x * 4.2 + y * 1.9 + 3.2 * fbm(x * .8, y * .8, 4, 33)
ripple = np.cos(wind * 2 * np.pi) * .13 * smooth(13, 2, r) * smooth(1.6, .2, hgt)
n = n + np.stack([ripple * .91, ripple * .41, 0 * ripple], -1)
n = n / np.linalg.norm(n, axis=-1, keepdims=True)

az = (.33 if NIGHT else .36) * 2 * np.pi
L = np.array([np.cos(az) * .86, np.sin(az) * .86, .51])
lit = shadow(coarse, x, y, coarse(x, y, r), L, 18, 14)
sunlight = np.clip((n * L).sum(-1), 0, 1) * lit

grain = fbm(x * 22, y * 22, 4, 3)
sand = mix(rgb(188, 118, 62), rgb(214, 152, 92), fbm(x * .3, y * .3, 5, 31)[..., None]) * (.86 + .28 * grain)[..., None]
strata = fbm(x * .15 + 3, hgt * 2.6 + 2 * fbm(x * .3, y * .3, 3, 5), 5, 7)
rock = mix(rgb(142, 84, 54), rgb(206, 150, 104), smooth(.3, .7, strata)[..., None])
rocky = smooth(.10, .30, 1 - n[..., 2]) * smooth(20, 34, r)
ground = mix(sand, rock, rocky[..., None])

if NIGHT:
    sun_c, amb = rgb(150, 178, 235) * .20, rgb(60, 84, 136) * .10
    horizon, zenith, haze = rgb(74, 88, 116) * .75, rgb(3, 5, 12), rgb(56, 68, 92) * .75
else:
    sun_c, amb = rgb(255, 232, 196) * 2.2, rgb(142, 166, 206) * .85
    horizon, zenith, haze = rgb(226, 234, 246) * 1.25, rgb(38, 78, 142) * .8, rgb(206, 206, 214) * .92

hollow = .6 + .8 * smooth(.25, .6, eroded(x * .6, y * .6, 5, 20))
img = ground * (sunlight[..., None] * sun_c + amb * ((.45 + .55 * n[..., 2]) * hollow)[..., None])
fog = 1 - np.exp(-np.clip(r - 8, 0, None) / 46) * np.exp(-np.clip(3.2 - hgt, 0, 4) * np.clip(r - 22, 0, 40) * .010)
img = mix(img, haze, np.clip(fog, 0, 1)[..., None])

el = np.clip((HORIZON - view.v) / HORIZON, 0, 1)
sky = mix(horizon, zenith, (el ** .55)[..., None])
# High ice cloud, combed by the wind, in long streaks as in the original.
cx, cy = np.cos(th) / (el + .3), np.sin(th) / (el + .3)


def ice(u):
    x, y = u * 9, el * 9 - u * 9 * .18
    bend = fbm(x * .6, y * .9, 4, 51)
    fibre = fbm(x * .9 + bend, y * 5.5 + bend * 5, 8, 55)
    return smooth(.42, .80, fibre) * smooth(.44, .66, fbm(x * .55 + 4, y * 1.1, 4, 61))


cirrus = strip(ice, view.u) * smooth(.02, .25, el) * .8
if NIGHT:
    band = np.exp(-((el - .38 - .22 * np.sin(th * 2 + 1)) / .13) ** 2) * smooth(.35, .7, fbm(cx * 2, cy * 2, 6, 91))
    sky = sky + (stars(view, 7000, 9, .75) + stars(view, 9000, 10, .32) * (band * 2.2)[..., None]) * (smooth(.03, .35, el) * (1 - .8 * cirrus))[..., None]
    sky = sky + rgb(120, 130, 170) * (band * .035)[..., None]
    sky = mix(sky, rgb(70, 84, 112) * .5, (cirrus * .4)[..., None])
else:
    sky = mix(sky, rgb(252, 252, 255) * 1.12, cirrus[..., None])
img = np.where(land[..., None], img, sky)
finish(img, (W, H)).save(sys.argv[2])
