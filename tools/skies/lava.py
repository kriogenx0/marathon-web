"""Marathon 2's lava skies: the alien city, its mountains and moon, by day and
at night. Each thing stands where Bungie's picture has it.

usage: lava.py day|night OUT.png [WIDTH] [OVERSAMPLE]
"""
import sys

import numpy as np

from scene import *

MODE = sys.argv[1]
W = int(sys.argv[3]) if len(sys.argv) > 3 else 2048
SS = int(sys.argv[4]) if len(sys.argv) > 4 else 2
H = W * 540 // 1024
NIGHT = MODE == "night"
# The night picture is the day's, turned over left to right and moved along.
U = (lambda u: (1.005 - u) % 1) if NIGHT else (lambda u: u)

view = View(W * SS, H * SS, 0.45, 0.20)
EYE = 1.5
# Peaks: place along the strip, distance, height, width.
PEAKS = [(U(u), r, h, w) for u, r, h, w in [
    (.107, 30, 14.5, 5.0), (.055, 21, 6.2, 3.6), (.238, 31, 12.5, 4.8), (.272, 34, 11.5, 4.5),
    (.440, 32, 25.0, 6.0), (.400, 29, 9.5, 5.0), (.485, 30, 9.0, 4.0), (.563, 31, 14.0, 4.2),
    (.678, 35, 14.5, 4.5), (.877, 31, 15.0, 5.5), (.980, 32, 12.0, 5.0), (.010, 33, 11.5, 5.0),
    (.190, 19, 5.0, 3.0), (.330, 24, 5.0, 4.5), (.520, 25, 5.5, 4.5), (.930, 27, 6.0, 4.0)]]


def coarse(x, y, r, octaves=5):
    far = smooth(10, 26, r)
    h = -0.6 + 1.1 * fbm(x * 0.16, y * 0.16, 3, 40) * smooth(2, 9, r) + far * 3.4 * eroded(x * .09, y * .09, 3, 60)
    # Hills in front of the city, and the dark cone nearer by.
    for u, d, a, s in ((U(.72), 17, 3.3, 5.0), (U(.62), 18, 2.2, 4), (U(.80), 18, 2.6, 4), (U(.665), 9.0, 1.25, 1.5)):
        cx, cy = d * np.cos(2 * np.pi * u), d * np.sin(2 * np.pi * u)
        h = h + a * np.exp(-((x - cx) ** 2 + (y - cy) ** 2) / (s * s))
    # Mountains: ridges run down from each top, and the outline wanders.
    bx = x + 3.4 * (fbm(x * .22, y * .22, 4, 71) - .5)
    by = y + 3.4 * (fbm(x * .22, y * .22, 4, 75) - .5)
    gully = ridges(x * .30, y * .30, octaves, 80)
    for u, d, a, s in PEAKS:
        cx, cy = d * np.cos(2 * np.pi * u), d * np.sin(2 * np.pi * u)
        dx, dy = bx - cx, by - cy
        q = np.sqrt(dx * dx + dy * dy + .12) / (s * 1.12)
        spur = 1 + .30 * np.cos(np.arctan2(dy, dx) * 5 + a * 7 + 2.5 * gully) * smooth(.05, .8, q)
        c = np.clip(1 - .60 * q / spur, 0, 1)
        h = np.maximum(h, h * .5 + a * (.62 * c ** 1.7 + .38 * c ** 5))
    rough = 0.05 + 0.95 * smooth(8, 20, r)
    return h + rough * 3.8 * (gully - .42) * smooth(-.4, 4, h) * smooth(27, 9, h)


def channel(x, y, r):
    bed = fbm(x * .55, y * .55, 4, 11) + .22 * (fbm(x * 4, y * 4, 4, 12) - .5)
    river = 1 - np.abs(2 * fbm(x * .22 + .3, y * .22, 3, 14) - 1) * 9
    return river, smooth(.16, .34, river + (bed - .5) * 1.5) * smooth(8.5, 7.5, r), bed


def height(x, y, r):
    h = coarse(x, y, r)
    d = eroded(x * 0.9, y * 0.9, 9, 20)
    near = smooth(9, 3, r)
    rocks = near * (.10 * (eroded(x * 2.7, y * 2.7, 8, 120) - .4) + .05 * smooth(.62, .85, noise(x * 5, y * 5, 130)[0]) * (.6 + .8 * fbm(x * 22, y * 22, 3, 131)))
    return h + (0.16 + 0.75 * smooth(8, 24, r)) * (d - .4) + rocks * smooth(1, .6, channel(x, y, r)[1])


dist = view.terrain(height, EYE, 0.35, 60)
land = np.isfinite(dist)
th = view.u * 2 * np.pi
r = np.where(land, dist, 60)
x, y = r * np.cos(th), r * np.sin(th)
hgt, n = normal(height, x, y, r, 0.004 + 0.0022 * r)

# Light: the low sun behind the city by day, the red moon at night.
sun_u = U(.755) if NIGHT else .732
az = (sun_u + (0.10 if not NIGHT else -.06)) * 2 * np.pi
L = np.array([np.cos(az) * .82, np.sin(az) * .82, .57])
lit = shadow(coarse, x, y, coarse(x, y, r), L, 14, 14)
sunlight = np.clip((n * L).sum(-1), 0, 1) * lit

steep = 1 - n[..., 2]
strata = fbm(x * .5 + 3, hgt * 5 + fbm(x, y, 3, 5) * 2, 4, 7)
tone = fbm(x * .35, y * .35, 5, 31)
rock = mix(rgb(92, 50, 38), rgb(150, 92, 58), strata[..., None])
rock = mix(rock, rgb(96, 88, 104), (smooth(18, 28, r) * .75)[..., None])      # far, bluish peaks
ash = mix(rgb(84, 40, 28), rgb(126, 74, 44), tone[..., None])
ash = mix(ash, rgb(150, 122, 66), (smooth(12, 16, r) * smooth(24, 18, r) * .7)[..., None])
ground = mix(ash, rock, smooth(.12, .4, steep)[..., None])
ground = ground * (0.7 + 0.6 * fbm(x * 9, y * 9, 4, 3))[..., None]
ground = mix(ground, rgb(196, 178, 140), (smooth(8, 15, hgt) * smooth(.62, .35, steep) * .55)[..., None])

# Rivers of lava in the low ground: cooling crust, bright where it splits.
river, flow, bed = channel(x, y, r)
wx, wy = x + .25 * fbm(x * 3, y * 3, 3, 18), y + .25 * fbm(x * 3, y * 3, 3, 19)
crack = ridges(wx * 3.2, wy * 3.2, 5, 17)
hot = smooth(.50, .86, crack + (river - .5) * .16)
lava = mix(rgb(38, 12, 8), rgb(255, 78, 10) * 1.6, hot[..., None]) + (smooth(.76, .95, crack + (river - .5) * .1)[..., None] * rgb(255, 214, 90) * 2.2)
near_lava = smooth(-.7, .5, river + (bed - .5) * 1.2) ** 2 * smooth(9.5, 6, r)

if NIGHT:
    sun_c, amb = rgb(255, 120, 160) * .30, rgb(70, 46, 110) * .10
    horizon, zenith = rgb(66, 28, 80) * .6, rgb(5, 3, 13)
    haze = rgb(48, 22, 60) * .55
else:
    sun_c, amb = rgb(255, 214, 150) * 2.1, rgb(214, 150, 90) * .55
    horizon, zenith = rgb(255, 206, 74) * 1.2, rgb(196, 112, 30) * .85
    haze = rgb(238, 168, 66) * .85

img = ground * (sunlight[..., None] * sun_c + amb * (.45 + .55 * n[..., 2:]) * (.55 + .9 * smooth(.25, .6, eroded(x * .9, y * .9, 5, 20)))[..., None])
glow = 1.0 if NIGHT else .5
img = img + ground * rgb(255, 70, 16) * (near_lava * (1 - flow) * 1.6 * glow)[..., None]
img = mix(img, lava * (1.0 if NIGHT else 1.25), flow[..., None])
fog = 1 - np.exp(-np.clip(r - 3, 0, None) / (62 if NIGHT else 44)) * np.exp(-np.clip(1.5 - hgt, 0, 3) * np.clip(r - 6, 0, 30) * .012)
img = mix(img, haze, np.clip(fog, 0, 1)[..., None])

# Sky: dust-laden air, thickest at the horizon, with thin high cloud.
el = np.clip((view.hor / view.h - view.v) / (view.hor / view.h), 0, 1)
sky = mix(horizon, zenith, (el ** .75)[..., None])
cd = 1 / (el + .10)
cx, cy = cd * np.cos(th) * 1.6, cd * np.sin(th) * 1.6
warp = fbm(cx * .5, cy * .5, 4, 51)
cloud = fbm(cx * .8 + warp * 2.2, cy * .8 - warp * 1.4, 8, 55)
wisps = smooth(.47, .74, cloud) * smooth(0, .16, el)
lum = fbm(cx * .8 + warp * 2.2 + .12, cy * .8 - warp * 1.4, 6, 55) - cloud
if NIGHT:
    sky = sky + stars(view, 2600, 9, .8) * (smooth(.05, .5, el) * (1 - .85 * wisps))[..., None]
    sky = mix(sky, rgb(58, 30, 74) * .55, (wisps * .55)[..., None])
else:
    sky = mix(sky, rgb(255, 226, 140) * 1.0 * (1 + 3 * lum[..., None]), (wisps * .5)[..., None])


def moon(sky, u, v, radius, base, dark, light, seed, strength, air):
    mask, a, b, c = ball(view, u, v, radius)
    def relief(a, b, c):
        return (.42 * craters(a, b, c, 900, seed, .012, .20)) + .03 * fbm(a * 5 + c, b * 5 - c, 7, seed)
    e = 1.2 / (radius * view.h)
    h0 = relief(a, b, c)
    nx, ny = a - (relief(a + e, b, c) - h0) / e * .9, b - (relief(a, b + e, c) - h0) / e * .9
    ln = np.sqrt(nx * nx + ny * ny + c * c)
    lam = np.clip((nx * light[0] + ny * light[1] + c * light[2]) / ln, 0, 1) ** .8
    sea = smooth(.46, .60, fbm(a * 1.7 + 5, b * 1.7 + c, 6, seed + 9))
    col = mix(base, dark, sea[..., None]) * (.7 + .6 * fbm(a * 14, b * 14, 5, seed + 3))[..., None]
    face = col * (lam * strength)[..., None]
    return mix(sky, face + sky * air, mask[..., None])


if NIGHT:
    sky = moon(sky, U(.752), .182, .124, rgb(236, 112, 124), rgb(150, 52, 70), (-.35, .25, .9), 4, .95, .5)
    sky = moon(sky, U(.290), .17, .037, rgb(190, 178, 110), rgb(110, 98, 60), (-.75, .1, .65), 6, .8, .5)
    asp = view.w / view.h
    d = np.hypot(((view.u - U(.752) + .5) % 1 - .5) * asp, view.v - .182)
    sky += rgb(255, 90, 120)[None, None] * (.05 * np.exp(-np.clip(d - .12, 0, None) / .08))[..., None]
else:
    sky = moon(sky, .110, .243, .124, rgb(232, 178, 112), rgb(150, 104, 58), (.55, .1, .8), 4, .85, .38)
    asp = view.w / view.h
    d = np.hypot(((view.u - .732 + .5) % 1 - .5) * asp, view.v - .30)
    sky += rgb(255, 236, 190) * (7 * smooth(.086, .080, d) + .9 * np.exp(-d / .07) + .28 * np.exp(-d / .3))[..., None]
img = np.where(land[..., None], img, sky)


# The city: turned spires with terraces, narrow windows and a bridge.
# Place, base and top (rows of the picture), widths up the spire.
SPIRES = [
    (.752, .455, .130, 30, [.052, .040, .026, .013, .0095, .0135, .011, .0125, .009, .0085, .004]),
    (.704, .455, .202, 30, [.050, .040, .026, .013, .008, .0075, .0072, .0065, .0065, .006, .003]),
    (.664, .450, .294, 29, [.022, .017, .011, .008, .0068, .0062, .006, .0055, .003]),
    (.680, .450, .316, 31, [.017, .013, .009, .0065, .005, .003]),
    (.779, .450, .316, 28, [.020, .015, .010, .0072, .006, .0055, .003]),
    (.799, .450, .297, 30, [.018, .013, .0085, .007, .0066, .0062, .004]),
    (.813, .445, .303, 29, [.016, .011, .008, .0062, .0056, .0052, .003]),
    (.836, .440, .188, 31, [.019, .013, .0095, .008, .0066, .0070, .0055, .0052, .0045, .0040, .0036]),
    (.340, .450, .308, 46, [.019, .012, .0075, .006, .0056, .0060, .0045, .003]),
    (.941, .450, .268, 46, [.018, .012, .0095, .008, .0080, .0050, .0046, .0044, .003]),
    (.956, .450, .345, 46, [.012, .007, .005, .0045, .003])]
side = -1 if NIGHT else 1
for u, base, top, d, widths in sorted(SPIRES, key=lambda s: -s[3]):
    cu = U(u)
    t = (base - view.v) / (base - top)
    du = (view.u - cu + .5) % 1 - .5
    sel = (t > -.3) & (t < 1.03) & (np.abs(du) < .06)
    tt, dd = np.clip(t[sel], 0, 1), du[sel]
    k = np.linspace(0, 1, len(widths))
    w = np.interp(tt, k, widths)
    w = (w + np.interp(np.clip(tt + .03, 0, 1), k, widths) + np.interp(np.clip(tt - .03, 0, 1), k, widths)) / 3
    # Grown, not built: the outline swells and pits, with worn ledges.
    seed = int(u * 1000)
    w = w * (1 + .16 * (fbm(tt * 16 + seed, dd * 0 + (dd > 0) * 7.3, 5, 70) - .5))
    ledge = np.abs((tt * 17 + .3 * noise(dd * 200, tt * 9, 5)[0]) % 1 - .5) * 2
    w = w * (1 + .05 * smooth(.75, .95, ledge))
    w = np.where(tt >= 1, 0, w * np.sqrt(np.clip((1 - tt) * 22, 0, 1)))
    a = np.clip(dd / np.maximum(w, 1e-5), -1, 1)
    inside = np.clip((w - np.abs(dd)) * view.w + .5, 0, 1)
    inside *= ~(land[sel] & (dist[sel] < d))
    phi = np.arcsin(a)
    skin = eroded(phi * 2.4 + seed, tt * 26, 8, 90)
    skin2 = eroded(phi * 2.4 + seed + .03, tt * 26, 8, 90)
    skin3 = eroded(phi * 2.4 + seed, tt * 26 + .05, 8, 90)
    nx = a + (skin - skin2) * 7 * np.cos(phi)
    nz = np.sqrt(np.clip(1 - a * a, 0, 1))
    up = .12 + (skin - skin3) * 5 - .5 * smooth(.55, .8, ledge) + .5 * smooth(.8, .97, ledge)
    ln = np.sqrt(nx * nx + nz * nz + up * up)
    toward = np.clip(((sun_u - cu + .5) % 1 - .5) * 30, -1, 1)
    key = np.clip((nx * toward * .75 + nz * .18 + up * .6) / ln, 0, 1)
    rim = np.clip(np.abs(a), 0, 1) ** 5
    col = mix(rgb(112, 58, 40), rgb(74, 42, 38), fbm(phi * 3 + seed, tt * 30, 5, 95)[..., None])
    c = col * (key[..., None] * sun_c * .8 + amb * (.6 + .7 * skin[..., None]))
    if not NIGHT:
        c = c + rgb(255, 170, 80) * (rim * .10)[..., None]
    # Windows: short slots on the terraces, few of them lit by day.
    row = tt * 74 * (base - top) / .3
    slot = phi * w / .00115
    pick = noise(np.floor(slot) + .5 + seed, np.floor(row) + .5, 200)[0]
    win = smooth(.26, .14, np.abs(row % 1 - .5)) * smooth(.34, .20, np.abs(slot % 1 - .5)) * (np.abs(a) < .9)
    on = pick > (.70 if NIGHT else .74)
    dimmer = .55 + .9 * noise(np.floor(slot) * 3.1 + .5, np.floor(row) * 1.7 + .5, 201)[0]
    c = mix(c, c * .35, (win * ~on)[..., None])
    c = mix(c, rgb(255, 128, 58) * ((1.3 if NIGHT else .8) * dimmer)[..., None], (win * on)[..., None])
    f = 1 - np.exp(-(d - 3) / (62 if NIGHT else 44)) * (.55 if d > 40 else 1)
    # Mist gathers round the foot.
    f = f + (1 - f) * .45 * smooth(.30, 0, tt)
    c = mix(c, haze if d < 40 else mix(haze, horizon, .6), f[..., None] if np.ndim(f) else f)
    img[sel] = mix(img[sel], c, inside[..., None])

# The bridge between the two tallest.
ua, ub = sorted((U(.7065), U(.749)))
if ub - ua < .2:
    t = (view.u - ua) / (ub - ua)
    sel = (t > 0) & (t < 1) & (np.abs(view.v - .28) < .05)
    tt = t[sel]
    arch = .5 - .5 * np.cos((tt - .5) * 2 * np.pi)
    lo, hi = .284 + .030 * (np.abs(tt - .5) * 2) ** 3.5, .264 - .006 * (np.abs(tt - .5) * 2) ** 3
    vv = view.v[sel]
    m = np.clip((lo - vv) * view.h + .5, 0, 1) * np.clip((vv - hi) * view.h + .5, 0, 1)
    b = (vv - hi) / (lo - hi)
    s = eroded(tt * 14, b * 3, 7, 97)
    c = mix(rgb(112, 58, 40), rgb(74, 42, 38), s[..., None]) * (amb * (.6 + .6 * s[..., None]) + sun_c * (.35 * smooth(.35, 0, b) + .06)[..., None])
    c = mix(c, haze, 1 - np.exp(-27 / (62 if NIGHT else 44)))
    img[sel] = mix(img[sel], c, m[..., None])

finish(img, (W, H)).save(sys.argv[2])
