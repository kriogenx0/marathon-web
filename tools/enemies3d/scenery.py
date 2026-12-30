"""What stands and hangs around the levels, modelled after the sprites (Shapes collections 22 to 26).

Laid out in the picture's own pixels, as the pickups are (items.py). A lamp hangs from
the ceiling, which is where its picture has row `floor`.

python3 scenery.py                    all of them, into the plugin
python3 scenery.py water-lamp siren   only these; --out, --look and --close as for the creatures
"""
import sys

import numpy as np
from scipy.ndimage import binary_closing, distance_transform_edt, gaussian_filter, map_coordinates, zoom

import fighter
import kit
from kit import A, Creature, Material, chain, noise, smooth
from items import (BRASS, CERAMIC, IRON, SILVER, Side, _inside, inks, lying, magnum, paint, ramp)
from rig import Part, Skeleton, turn
from sdf import _bounds, both, box, bump, cut, ellipsoid, place, union

LAVENDER = ramp((20, 22, 34), (62, 65, 92), (98, 102, 146), (130, 136, 186), (164, 172, 238))
PITCH = ramp((2, 3, 2), (12, 16, 11), (24, 32, 22), (40, 58, 40), (62, 88, 62))
CYAN = ramp((0, 50, 62), (0, 96, 114), (0, 134, 156), (0, 176, 206), (90, 226, 246))
HIDE = ramp((0, 12, 16), (0, 38, 46), (0, 66, 78), (0, 98, 114), (0, 146, 168))
RUST = ramp((14, 6, 6), (44, 20, 20), (78, 38, 38), (112, 60, 58), (150, 92, 88))
GORE = ramp((10, 0, 4), (40, 0, 20), (84, 0, 44), (128, 0, 66))
VEIN = ramp((3, 4, 10), (14, 18, 44), (110, 0, 0), (146, 2, 2))
OLIVE_STEEL = ramp((18, 14, 12), (44, 42, 30), (74, 70, 50), (106, 100, 74), (150, 144, 116))
SALMON = ramp((60, 26, 26), (120, 66, 62), (170, 106, 98), (216, 148, 118), (240, 214, 184))
MAROON = ramp((16, 10, 9), (38, 26, 22), (66, 46, 38), (96, 72, 58))
TARNISH = [[[tuple((a * k + b * (4 - k)) // 4 for a, b in zip(u, v)) for u, v in zip(SALMON[0], OLIVE_STEEL[0])]] for k in (3, 2, 1)]
LENS = ramp((3, 5, 4), (16, 24, 18), (34, 54, 38), (120, 150, 126))

FLANGE = ramp((22, 10, 10), (74, 36, 36), (126, 74, 72), (184, 124, 112), (232, 224, 186))
IRON_OXIDE = ramp((14, 5, 0), (42, 18, 2), (74, 30, 4), (112, 48, 8), (156, 76, 24))
GIRDER = ramp((8, 4, 1), (26, 13, 4), (44, 20, 6), (62, 28, 9), (92, 46, 18))
GUNBLUE = ramp((2, 4, 12), (10, 18, 30), (24, 38, 52), (52, 64, 88), (104, 108, 146))
STEELBLUE = ramp((14, 18, 26), (44, 48, 66), (76, 78, 108), (112, 112, 152), (166, 166, 206))
SANDSTONE = ramp((20, 8, 6), (76, 34, 14), (128, 62, 32), (172, 92, 52), (206, 128, 84))
MUDSTONE = ramp((12, 4, 2), (40, 16, 4), (72, 30, 10), (108, 50, 24), (140, 78, 50))
SLATE = ramp((2, 3, 8), (6, 10, 20), (8, 20, 38), (14, 32, 58), (34, 54, 82))
VERDIGRIS = ramp((0, 8, 10), (0, 28, 32), (0, 50, 54), (10, 78, 80), (40, 110, 110))

WATER = ramp((0, 34, 42), (0, 78, 92), (0, 116, 134), (0, 146, 168), (30, 178, 200))
BLOOD = ramp((18, 0, 0), (56, 0, 0), (96, 0, 0), (136, 2, 0), (180, 8, 4))
ICHOR = ramp((16, 15, 0), (58, 56, 0), (102, 100, 0), (142, 140, 0), (184, 182, 8))
VEINS = ramp((16, 0, 40), (50, 0, 80), (88, 0, 88), (40, 10, 150))
OLDBONE = ramp((30, 24, 18), (84, 74, 58), (140, 128, 104), (190, 180, 150), (226, 220, 196))
PALLID = ramp((18, 6, 6), (70, 38, 34), (120, 82, 74), (160, 122, 108), (200, 166, 146))


def lathe(s, x, outline, r=.4):
    """Turned about the upright line at column x: outline is (radius, row) from the top down."""
    top, low = outline[0][1], outline[-1][1]
    ring = A([(0, top), *outline, (0, low)], float)
    ring = np.concatenate([ring, (ring * A([-1, 1]))[::-1]])

    def f(p):
        px, py, pz = s.pixels(p)
        return (_inside(ring, np.stack([np.hypot(px - x, pz), py], 1)) + 0) * s.px
    wide = max(q for q, _ in outline) + 1
    f.bounds = (s.at(x - wide, low + 1, -wide), s.at(x + wide, top - 1, wide))
    return f


def curve(points, n=6):
    """A smooth line through points (Catmull-Rom), for a turned outline."""
    q = A([points[0], *points, points[-1]], float)
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    out = [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
           for a, b, c, d in zip(q, q[1:], q[2:], q[3:])]
    return [tuple(v) for v in np.concatenate([*out, q[-1:]])]


def ragged(s, row, deep, size=.02, seed=3):
    """Everything below a torn edge: rows below row, give or take deep."""
    def f(p):
        x, y, z = s.pixels(p)
        a = np.stack([p[:, 0], np.zeros(len(p)), p[:, 2]], 1)
        return (row + deep * (noise(a * size, seed) - .5) * 2 + .5 * deep * (noise(a * size * 3.5, seed + 1) - .5) * 2 - y) * s.px * .7
    f.bounds = (A([-900.0, -900, -900]), A([900.0, 900, 900]))
    return f


# ---- the water levels ----

DISH = [(27, 10.0), (27.2, 10.9), (26, 11.7), (23.4, 12.5), (22.8, 12.4), (22.2, 13.2), (18.6, 14.7), (17.8, 14.6), (17.2, 15.4), (14.8, 17.2)]


def glazed(p, n, ao, edge):
    """Smooth and even, a little lighter where it faces down into the room."""
    return (.50 + .10 * (noise(p * .02, 1) - .5) - .16 * n[:, 1]) * (.35 + .65 * ao)


def lamp_end(s):
    """The brass knob at the bottom of the lamp, with a steel collar."""
    return (lathe(s, 27, curve([(1.4, 25.4), (3.4, 26), (3.9, 27.2), (3.2, 28.4), (1.6, 29.2), (1.1, 30.4), (.5, 30.9)])),
            lathe(s, 27, [(3.0, 24.6), (3.4, 25.0), (3.4, 25.8), (2.6, 26.2)]))


def water_lamp():
    """A lavender dish against the ceiling, with a glass bowl and a brass knob."""
    s = Side(8, 27, 10)
    dish = lathe(s, 27, [*DISH, (13, 17.6)])
    bowl = lathe(s, 27, curve([(12.6, 15.6), (13.0, 18), (12.7, 20.4), (11.2, 23), (8.6, 24.9), (5, 25.9), (2.4, 26.1)]))
    knob, collar = lamp_end(s)
    return s, [(dish, LAVENDER, glazed, dict(gloss=.55, glow=.35, relief=0, grain=.03)),
               (bowl, LAVENDER, lambda *a: .16 + glazed(*a), dict(gloss=.7, glow=.4, relief=0, grain=0)),
               (knob, BRASS, kit.level(kit.metal, .05, .6), dict(gloss=.6, relief=0, grain=.05)),
               (collar, SILVER, kit.level(kit.metal, .5, 1.1), dict(gloss=.7, relief=0, grain=.03))]


def water_lamp_broken():
    """The dish with a torn edge where the bowl was, and the bare rod."""
    s = Side(8, 27, 10)
    shell = cut(lathe(s, 27, [*DISH, (15, 18.4), (13, 19)]), lathe(s, 27, [(25, 10.6), (21, 12.0), (16, 14.2), (13.2, 16), (12.8, 21)]))
    shell = cut(shell, ragged(s, 14.3, 3.4, .012, 8), k=.5)

    def torn(p, n, ao, edge):
        """Burnt black inside."""
        x, y, z = s.pixels(p)
        inward = (n[:, 0] * (x - 27) + n[:, 2] * z) / np.maximum(np.hypot(x - 27, z), 1)
        return np.where((inward < -.05) | (np.hypot(x - 27, z) < 13), .06, glazed(p, n, ao, edge))
    back = lathe(s, 27, [(25.4, 10.0), (25.0, 10.8)])
    rod = union(lathe(s, 27, [(1.3, 10.4), (1.2, 16), (1.6, 16.4), (1.6, 17), (1.1, 17.4), (1.1, 22), (1.9, 22.6), (1.9, 23.4), (1.2, 24.4), (1.2, 26)]), lamp_end(s)[0], k=1)
    return s, [(shell, LAVENDER, torn, dict(gloss=.5, glow=lambda v: .3 * smooth(.1, .3, v), relief=0, grain=.04)),
               (back, PITCH, kit.level(paint, .1, .6), dict(gloss=.2, relief=0, grain=0)),
               (rod, BRASS, kit.level(kit.metal, .05, .6), dict(gloss=.55, relief=0, grain=.05)),
               (lamp_end(s)[1], SILVER, kit.level(kit.metal, .5, 1.1), dict(gloss=.7, relief=0, grain=.03))]


TUBE = [(4.4, 4), (4.4, 7.4), (5.2, 8.0), (6.3, 8.4), (6.5, 9), (6.5, 18.6), (6.2, 19.4), (5.6, 19.8), (5.5, 24.8)]


def tall_lamp():
    """A dark tube with a pointed window on each side, over a flat bulb of light."""
    s = Side(8, 8.5, 4)
    hole = [(8.5, 18.6), (9.4, 19.6), (10.8, 22), (11.4, 25.6), (5.6, 25.6), (6.2, 22), (7.6, 19.6)]
    windows = [s.slab(hole, 9, r=.2)]
    across = lambda f: (lambda g: (setattr(g, "bounds", (f.bounds[0][[2, 1, 0]], f.bounds[1][[2, 1, 0]])), g)[1])(lambda p: f(p[:, [2, 1, 0]]))
    windows.append(across(windows[0]))
    tube = cut(lathe(s, 8.5, TUBE), *windows, k=.4)
    core = lathe(s, 8.5, [(.4, 17.6), (1.6, 19), (3.4, 22), (4.6, 25)])
    bulb = lathe(s, 8.5, curve([(4.4, 24.2), (7, 25.2), (8.3, 27.2), (8.5, 28.4), (7.8, 30.4), (5.6, 32.4), (2.4, 33.6), (.5, 33.8)]))
    light = lambda p, n, ao, edge: .16 + .40 * smooth(26.5, 30.5, s.pixels(p)[1]) + .04 * (noise(p * .04, 2) - .5)
    return s, [(tube, PITCH, kit.level(kit.metal, .1, .62), dict(gloss=.4, relief=.2, grain=.1)),
               (union(core, bulb, k=2), CYAN, light, dict(gloss=.5, glow=.55, relief=0, grain=0))]


def tall_lamp_broken():
    s = Side(8, 6.5 + 1, 4)
    inside = lathe(s, 7.5, [(5.0, 12), (5.4, 13), (5.2, 27)])
    tube = cut(lathe(s, 7.5, TUBE), inside, ragged(s, 17.6, 2.6, .03, 5), k=.4)
    stub = lathe(s, 7.5, [(2.2, 11.6), (2.2, 14.4), (.8, 14.8), (.8, 17.6)])
    return s, [(tube, PITCH, kit.level(kit.metal, .05, .55), dict(gloss=.3, relief=.4, grain=.2)),
               (stub, IRON, kit.level(kit.metal, .1, .8), dict(gloss=.4, relief=0, grain=.1))]


def hide(p, n, ao, edge):
    """Wet, wrinkled skin."""
    q = p * .022 + .8 * np.stack([noise(p * .012, k) for k in (1, 2, 3)], 1)
    folds = np.abs(noise(q * 1.5, 5) - .5) * 2
    v = .26 + .55 * folds + .22 * (noise(p * .06, 6) - .5) + .2 * np.clip(n[:, 1], 0, 1)
    return (v + .5 * np.clip(edge - .5, 0, 1)) * (.15 + .85 * ao ** 1.4)


def wrinkles(p):
    q = p * .02 + .7 * np.stack([noise(p * .012, k) for k in (1, 2, 3)], 1)
    return 8 * (np.abs(noise(q * 1.5, 5) - .5) * 2 - .4) + 3 * (noise(p * .06, 7) - .5)


def tent_plan(s, p):
    """The siren's hood seen from above is an eight-sided ring: its long sides at distance `far`, their
    ends `half` off the middle. Gives how far out each point is, how near a corner, and how far along its side (0 to 1)."""
    x, y, z = s.pixels(p)
    u, w = np.abs(x - 31), np.abs(z)
    most, least = np.maximum(u, w), np.minimum(u, w)
    t = np.clip((y - 10) / 27, 0, 1)
    far, half = 24 + 2.4 * t + 4.4 * t ** 2, 14.6 + 2 * t + 2.6 * t ** 2
    long_ = least * far < half * most
    along = np.where(long_, least / half, np.clip(np.abs(most - least) / (far - half), 0, 1))
    side = np.maximum(most - far, (most + least - far - half) * .7071)
    return y, t, side, np.hypot(most - far, least - half), long_, np.clip(along, 0, 1)


def tent(s):
    """The siren's hood: a ridge down each flared corner, hollow faces between them, open below."""
    def body(p, grow=0.0, ridge=True):
        y, t, side, near, long_, along = tent_plan(s, p)
        d = side - grow + np.where(long_, 3.6, 1.8) * smooth(.05, .4, t) * (1 - along ** 2)
        if ridge:
            d = np.minimum(np.minimum(d, near - .95), np.maximum(side - .9, y - 13.2))    # the ridges, and the slab on top
        low = 37.6 - np.where(long_, 6.4, 3.0) * (1 - along ** 1.6) - y
        return np.maximum(np.maximum(d, 10 - y), -low) * s.px * .7
    f = lambda p: np.maximum(body(p), -np.maximum(body(p, -5.5, False), (14.6 - s.pixels(p)[1]) * s.px * .7))
    f.bounds = (s.at(-6, 40, -38), s.at(68, 8, 38))
    return f


def ridged(s):
    """Bright down the ridges and on the slab, near black in the hollows."""
    def f(p, n, ao, edge):
        y, t, side, near, long_, along = tent_plan(s, p)
        middle = np.exp(-(along * 3.2) ** 2) * long_
        lit = .46 * smooth(2.2, 1.1, near) + .40 * smooth(14.4, 13.4, y) + .22 * middle * (1 - t) + .12 * smooth(.8, 1, t)
        speck = .24 * (noise(p * .10, 14) - .5)
        inner = side < np.where(long_, -4.2, -3.0) * smooth(.05, .4, t) - 2.5
        return np.where(inner & (y > 14), .04, .27 * hide(p, n, ao, edge) + lit + speck)
    return f


def siren():
    s = Side(8, 31, 10)
    hood = bump(tent(s), lambda p: .4 * wrinkles(p))
    horn = lathe(s, 31, curve([(3, 13), (4, 18), (6, 23), (11, 28), (12, 29.4), (10.6, 29.6), (6, 27), (2, 25)]))
    return s, [(hood, HIDE, ridged(s), dict(gloss=.36, glow=.12, relief=.5, grain=.15)),
               (horn, PITCH, kit.level(paint, .05, .6), dict(gloss=.4, relief=0, grain=.05))]


def siren_broken():
    s = Side(8, 31, 10)
    bites = [ellipsoid((r * 8, h * 8, r * 8), tuple(s.at(x, y, z))) for x, y, z, r, h in
             ((60, 34, 4, 13, 16), (2, 20, 14, 7, 5), (38, 32, 24, 11, 14), (15, 21, 26, 6, 10), (58, 34, 22, 13, 15), (30, 42, -22, 13, 12), (54, 34, -20, 10, 13))]
    chewed = lambda p: 10 * (noise(p * .03, 4) - .5) + 5 * (noise(p * .09, 5) - .5)
    hood = cut(bump(tent(s), lambda p: .4 * wrinkles(p)), *[bump(b, chewed) for b in bites], k=2)
    guts = bump(union(ellipsoid((8.4 * 8, 7.6 * 8, 8 * 8), tuple(s.at(38, 25, 8))), ellipsoid((5.6 * 8, 7 * 8, 6 * 8), tuple(s.at(32, 21, 11))), k=20),
                lambda p: 9 * np.abs(np.sin(p[:, 0] * .07 + 2.2 * noise(p * .02, 3) + p[:, 1] * .015)))
    char = lathe(s, 31, [(19, 13), (18, 15), (10, 16.4)])
    return s, [(hood, HIDE, ridged(s), dict(gloss=.32, glow=.12, relief=.5, grain=.2)),
               (guts, GORE, kit.level(hide, .1, 1.5), dict(gloss=.65, relief=.4, grain=0)),
               (char, IRON, kit.level(paint, 0, .3), dict(gloss=.15, relief=.3, grain=0))]


def monitor():
    """The security monitor: a steel post with a copper dome and one dark glass eye."""
    s = Side(8, 21.8, 90)
    post = lathe(s, 21.8, [*curve([(1, 0), (7, .8), (13, 3.6), (17.6, 8), (20.4, 13), (21.3, 18), (21.4, 22)]),
                           (21.4, 45.4), (20.5, 45.8), (20.5, 47.0), (21.4, 47.4), (21.4, 88.4), (21, 90)])
    eye = tuple(s.at(21.6, 12.8, 15.2))
    size = lambda a, b, c: (a * 8, b * 8, c * 8)
    socket = ellipsoid(size(10.2, 7.2, 9), eye)
    rim = cut(ellipsoid(size(11.6, 8.6, 6.6), eye), ellipsoid(size(9.5, 6.5, 30), eye), k=1.5)
    lens = ellipsoid(size(9.9, 6.9, 5.2), eye)
    knob = union(s.ball(9.6, 35.4, 2.7, 1.9, 2.2, z=18.0), k=1)
    hole = s.ball(9.8, 38.0, 2.3, 1.7, 2.6, z=18.4)

    def streaked(p, n, ao, edge):
        a = np.stack([p[:, 0] * .05, p[:, 1] * .0015, p[:, 2] * .05], 1)
        return (.42 + .42 * (noise(a, 3) - .5) + .30 * (noise(a * 2.7, 4) - .5) + .08 * (noise(p * .05, 5) - .5)) * (.3 + .7 * ao)

    def copper(p, n, ao, edge):
        return (.42 + .22 * n[:, 1] + .16 * (noise(p * .02, 2) - .5) + .08 * (noise(p * .09, 3) - .5)) * (.3 + .7 * ao)
    colours, lay, lies = inks(SALMON, OLIVE_STEEL, MAROON, *TARNISH)

    def skin(p, n, ao, edge):
        """Copper that runs down into the steel in streaks, with maroon stains."""
        y = s.pixels(p)[1]
        q = np.stack([p[:, 0] * .05, p[:, 1] * .002, p[:, 2] * .05], 1)
        steel = np.where(noise(q * 1.6, 21) > .64, lay(2, streaked(p, n, ao, edge)), lay(1, streaked(p, n, ao, edge)))
        seam = (y > 45.6) & (y < 47.2)
        out, down = steel, y - 5 * (noise(q * 2, 22) - .5) - 3 * (noise(p * .06, 23) - .5)
        for k, row in ((5, 25), (4, 22), (3, 19), (0, 16)):
            out = np.where(down < row, lay(k, copper(p, n, ao, edge)), out)
        return np.where(seam, lay(1, .02), out)
    return s, [(cut(post, socket, hole, k=1), colours, skin, dict(inks=lies, gloss=.48, relief=.08, grain=.1)),
               (rim, SALMON, lambda *a: .42 + copper(*a), dict(gloss=.65, relief=0, grain=.03)),
               (lens, LENS, lambda p, n, ao, edge: .30 + .22 * n[:, 1], dict(gloss=.92, relief=0, grain=0)),
               (knob, SALMON, copper, dict(gloss=.55, relief=0, grain=.03)),
               (hole, IRON, kit.level(paint, 0, .2), dict(gloss=.2, relief=0, grain=0))]


def glyphs(u, v, tall=9.0, seed=5):
    """The aliens' writing: one angular sign under the other, a few bold strokes each. u runs across (-1 to 1), v down in rows."""
    cell = np.floor(v / tall).astype(int)
    w = (v / tall - cell) * 2 - 1
    out = np.zeros(len(u), bool)
    for c in np.unique(cell):
        dice, here = np.random.default_rng(1000 * seed + int(c) + 500), cell == c
        ends = dice.permutation(A([(-.85, -.7), (.85, -.7), (-.85, .0), (.85, .05), (-.8, .7), (.85, .7), (0, -.1)]))
        q = np.stack([u[here], w[here]], 1)
        near = np.full(len(q), 9.0)
        for a, b in zip(ends[:4], ends[1:5]):
            k = np.clip(((q - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
            near = np.minimum(near, np.linalg.norm(q - a - k[:, None] * (b - a), axis=1))
        out[here] = near < .21
    return out


def supply_can(skin):
    """The aliens' supply can: a drum in wrinkled hide between a white lid and a steel foot, with red script down its sides."""
    s = Side(8, 28, 90)
    drum = lathe(s, 28, [(26.2, 4), (26.6, 5), (26.6, 85), (26.2, 86)])
    around = lambda p: np.degrees(np.arctan2(p[:, 0], p[:, 2]))
    mouth = tuple(s.at(24.6, 51.6, 26.2))
    pit = ellipsoid((5.6 * 8, 7.0 * 8, 5 * 8), mouth)
    drum = cut(bump(drum, wrinkles), pit, k=3)
    lid = lathe(s, 28, [(24.6, 1.2), (26, 1.6), (26.9, 2.8), (26.9, 5.2), (26, 5.8)])
    foot = lathe(s, 28, [(26.8, 83.6), (28, 84.4), (28.4, 86), (28.4, 89.2), (28, 90)])
    plate = both(lathe(s, 28, [(27.6, 77.6), (28.0, 78), (28.0, 84.6)]), ellipsoid((12.4 * 8, 6.6 * 8, 20 * 8), tuple(s.at(24, 84.6, 26))))
    colours, lay, lies = inks(skin, VEIN)

    def scribe(p, n, ao, edge):
        a, y = around(p), s.pixels(p)[1]
        band, script = np.zeros(len(p)), np.zeros(len(p), bool)
        for k, (middle, half) in enumerate(((47, 15), (-60, 13), (176, 15))):
            off = (a - middle + 180) % 360 - 180
            band = np.maximum(band, smooth(half, half - 2, np.abs(off)))
            script |= (np.abs(off) < half) & glyphs(off / (half - 2), y - 6, seed=k + 5)
        body = lay(0, hide(p, n, ao, edge))
        return np.where(band > .5, lay(1, np.where(script, .82, .14) * (.5 + .5 * ao)), body)
    throat = lambda p, n, ao, edge: np.where(glyphs((s.pixels(p)[0] - 24.6) / 5.5, s.pixels(p)[1] - 46.5, 10.5, 9), .80, .0)
    inside = both(ellipsoid((5.9 * 8, 7.3 * 8, 5.4 * 8), mouth), lathe(s, 28, [(23.4, 30), (23.4, 70)]))
    return s, [(drum, colours, scribe, dict(inks=lies, gloss=.42, relief=.5, grain=.12)),
               (lid, CERAMIC, kit.level(paint, .0, .85), dict(gloss=.4, relief=.2, grain=.06)),
               (plate, CERAMIC, kit.level(paint, .0, .8), dict(gloss=.55, relief=0, grain=.04)),
               (foot, OLIVE_STEEL, kit.level(kit.metal, .1, .8), dict(gloss=.4, relief=.2, grain=.12)),
               (inside, VEIN, throat, dict(gloss=.5, relief=0, grain=0))]


def oxide(p, n, ao, edge):
    """Rusty iron: blotches, runs and worn edges."""
    v = .46 + .5 * (noise(p * .02, 31) - .5) + .3 * (noise(p * .08, 32) - .5) + .10 * n[:, 1]
    return (v - .10 * (1 - n[:, 1]) + .5 * np.clip(edge - .55, 0, 1)) * (.2 + .8 * ao)


def filtration():
    """The water filtration device: a bladed iron drum turning over a copper dish."""
    s = Side(8, 27, 45)
    drum = cut(lathe(s, 27, [(12, 3.0), (17, 3.4), (18.6, 4.6), (19, 7), (18.6, 20), (17, 28), (15.4, 31.4), (13, 32)]),
               lathe(s, 27, [(12.6, 0), (12.2, 5), (11, 12)]), k=2)
    blades = []
    for k in range(BLADES):
        blade = place(box((1.15 * 8, 10.6 * 8, 4.4 * 8), r=5), at=(0, (45 - 17) * 8, 18.6 * 8), rz=15)
        blades.append(place(blade, ry=360 / BLADES * k))
    wheel = union(drum, *blades, k=8)
    hub = lathe(s, 27, [(3.2, 1.8), (4.0, 2.6), (4.0, 14)])
    floor = lathe(s, 27, [(11.6, 11), (11.6, 13)])
    neck = lathe(s, 27, curve([(8.6, 30.5), (7.4, 33), (7.8, 36), (10.4, 39.6), (13.6, 42), (13.6, 43.6)]))
    dish = cut(lathe(s, 27, curve([(12, 41), (17, 41.2), (21, 40.6), (23.6, 40.4), (26, 41.2), (27, 43), (26.4, 45)])),
               lathe(s, 27, curve([(22.4, 38), (20.6, 41.2), (16, 42.6), (4, 42.8)])), k=4)

    def polished(p, n, ao, edge):
        x, y, z = s.pixels(p)
        rim = smooth(20, 24, np.hypot(x - 27, z))
        patina = smooth(.45, .62, noise(p * .008 + 3, 35)) * .10
        return (.14 + .24 * rim - patina + .24 * (noise(p * .015, 33) - .5) + .12 * (noise(p * .07, 34) - .5)) * (.25 + .75 * ao)
    return s, [(wheel, IRON_OXIDE, oxide, dict(gloss=.35, relief=.35, grain=.2), "Wheel"),
               (union(hub, floor), STEELBLUE, kit.level(kit.metal, .3, 1.0), dict(gloss=.65, relief=0, grain=.06), "Wheel"),
               (neck, MAROON, kit.level(oxide, .0, .5), dict(gloss=.4, relief=.2, grain=.15)),
               (dish, FLANGE, polished, dict(gloss=.75, relief=.05, grain=.08))]


BLADES = 9


def turning(ticks=6):
    """The wheel moves on by one blade while the picture's three frames pass."""
    return [{"Item": STILL, "Wheel": (turn(yaw=360 / BLADES * k / ticks), np.zeros(3))} for k in range(ticks + 1)]


def machine():
    """A block of machinery: posts, a cylinder in its housing, and a rod that rocks between two bearings."""
    s = Side(8, 45, 95)
    deep = 11
    frame = union(s.block(0, 0, 11, 99, deep, r=.7), s.block(80, 0, 91, 99, deep, r=.7), s.block(74.6, 32, 81, 99, 7, r=.5), s.block(74.6, 8, 81, 26, 7, r=.5))
    housing = s.block(9, 0, 39, 23, deep + 2.5, r=.8)
    plug = lambda y0, y1, wide: s.block(59.5 - wide, y0, 59.5 + wide, y1, deep - 1, r=.8)
    upper = union(both(s.pin(59.5, 18, 15.4, deep - 2, r=1), s.block(40, 1.4, 80, 21, deep)), s.block(45, 12, 80, 21, deep - 1, r=.7))
    lower = union(both(s.pin(59.5, 97, 13.8, deep - 2, r=1), s.block(40, 80, 80, 99, deep)), plug(96.5, 99, 15))

    def brace(a, b, wide, z, half=2.4):
        a, b = A(a, float), A(b, float)
        side = A([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a) * wide / 2
        bar = s.slab([a + side, b + side, b - side, a - side], half, r=.5)
        return place(bar, at=(0, 0, z * 8))
    braces = [brace((24, 101), (79, 47), 9.4, z) for z in (deep - 1, 1 - deep)] + [brace((35, 63), (50, 78), 8, z, 1.8) for z in (deep - 2.4, 2.4 - deep)]
    braces = both(union(*braces), s.block(8, 0, 83, 99, 20))
    ribs = lambda p: 5 * np.cos(np.arctan2(p[:, 0] - s.at(23.5, 0)[0], p[:, 2]) * 14)
    drum = bump(s.post(23.5, 20, 99, 12.6), ribs)
    straps = [both(cut(s.pin(59.5, y, 17.4, deep - 4, r=.8), s.pin(59.5, y, 13.0, deep + 4)), s.block(40, top, 80, low, deep)) for y, top, low in ((18, .4, 12.4), (97, 77, 98.6))]
    rod = union(s.post(59.5, 11, 88, 2.1), s.ball(56.6, 41, 2.6, 4.4, 2.4), k=6)
    flare = union(s.ball(59.5, 77, 3.4, 9, 3.2), k=1)
    ground = s.block(0, 97.6, 91, 99, deep - 1.5, r=.4)
    return s, [(union(frame, housing), GIRDER, oxide, dict(gloss=.25, relief=.4, grain=.25)),
               (braces, GIRDER, lambda *a: oxide(*a) - .08, dict(gloss=.25, relief=.4, grain=.25)),
               (union(upper, lower), GIRDER, lambda *a: .1 + oxide(*a), dict(gloss=.3, relief=.4, grain=.25)),
               (drum, GUNBLUE, kit.level(kit.metal, .05, .85), dict(gloss=.55, relief=0, grain=.1)),
               (union(*straps), STEELBLUE, kit.level(kit.metal, .1, .8), dict(gloss=.55, relief=.1, grain=.1)),
               (union(rod, flare, k=8), STEELBLUE, kit.level(kit.metal, .15, .95), dict(gloss=.65, relief=0, grain=.08), "Rod"),
               (ground, IRON, kit.level(paint, .1, .6), dict(gloss=.2, relief=.2, grain=.1))]


def rocking(ticks=20):
    """The rod swings from side to side and slides up and down, once in the picture's four frames."""
    middle, out = A([14.5 * 8, 45.0 * 8, 0]), []
    for k in range(ticks + 1):
        a = 2 * np.pi * k / ticks
        r = turn(roll=11.5 * np.cos(a))
        out.append({"Item": STILL, "Rod": (r, middle - r @ middle + A([0, 9 * 8 * np.sin(a), 0]))})
    return out


def boulder(s, x, z, wide, high, deep, seed, base=10):
    """A worn stone standing on the floor: an egg with flats knocked off and a rough skin."""
    c = s.at(x, base - high * .36, z)
    egg = ellipsoid((wide * 8, high * .66 * 8, deep * 8), tuple(c))
    dice = np.random.default_rng(seed)
    flats = dice.normal(size=(11, 3)); flats /= np.linalg.norm(flats, axis=1)[:, None]
    reach = np.linalg.norm(flats * A([wide, high * .66, deep]) * 8, axis=1) * dice.uniform(.84, .99, 11)

    def f(p):
        d = np.maximum(egg(p), ((p - c) @ flats.T - reach).max(1) * .8)
        d = d - 14 * (noise(p * .022 + seed, 41) - .5) - 7 * (noise(p * .10, 42) - .5)
        return np.maximum(d, -20 - p[:, 1])
    f.bounds = (c - A([wide, high * .66, deep]) * 8 - 14, c + A([wide, high * .66, deep]) * 8 + 14)
    return f


def stone(p, n, ao, edge):
    v = .46 + .40 * (noise(p * .018, 43) - .5) + .5 * (noise(p * .09, 44) - .5) + .16 * n[:, 1]
    return (v + .4 * np.clip(edge - .5, 0, 1)) * (.12 + .88 * ao)


def rocks():
    """Two heaps of rubble; the level picks one for each spot."""
    s = Side(8, 20, 10)
    rough = dict(gloss=.12, relief=.8, grain=.35)
    heap = lambda bone, *stones: [(f, colours, stone, rough, bone) for colours, f in stones]
    return s, [*heap("RocksA", (SANDSTONE, boulder(s, 21, -1, 14.5, 10.4, 10, 3)),
                    (SANDSTONE, union(boulder(s, 33.5, 9, 8.2, 5.6, 6, 5), boulder(s, 5.6, 7.5, 5.4, 4, 4, 6))),
                    (VERDIGRIS, boulder(s, 5.4, -5, 4.2, 6.4, 4, 7)), (SLATE, boulder(s, 15, 7, 8, 3.4, 5, 8))),
               *heap("RocksB", (SLATE, boulder(s, 14, -1, 14.5, 9.4, 9, 11)),
                    (MUDSTONE, union(boulder(s, 34.5, -4, 6.4, 9.6, 5.6, 12), boulder(s, 29, 8, 7, 5.4, 5, 13))),
                    (MUDSTONE, union(boulder(s, 6, 7, 6.4, 3.8, 4, 14), boulder(s, 20, 8.4, 5, 3.2, 4, 15))))]


# ---- what lies flat on the floor: its picture is seen from above at a slant, so rows run away from the viewer ----

SLANT = 1.9  # how much deeper it is than its picture is high


def ground(sequence, x, row, collection=22, frame=0):
    """Where a pixel of the picture lies on the floor."""
    c = kit.Collection(collection)
    _, _, _, left, _, top, _ = c.frames[c.sequence(sequence)[0][frame]]
    return A([left + x * 8, 0, (row * 8 - top) * SLANT], float)


def spill(sequence, frame=0, colour=None, collection=22, high=7, fill=0):
    """A puddle with the outline its picture has. colour: which of its pixels belong to it."""
    c = kit.Collection(collection)
    picture = np.asarray(c.picture(c.sequence(sequence)[0][frame])[0]).astype(int)
    mask = picture[..., 3] > 0
    if colour:
        mask &= colour(*np.moveaxis(picture[..., :3], 2, 0))
    mask = np.pad(mask, 4)
    if fill:
        mask = binary_closing(mask, np.ones((fill, fill)))
    fine = gaussian_filter(zoom(mask.astype(float), 6, order=1, grid_mode=True, mode="nearest"), (3.4, 6.5)) - .38
    step = A([8 * SLANT / 6, 8 / 6])
    far = distance_transform_edt(fine < 0, sampling=step) - distance_transform_edt(fine >= 0, sampling=step)
    corner = ground(sequence, -4, -4, collection, frame)

    def f(p):
        at = [(p[:, 2] - corner[2]) / step[0] - .5, (p[:, 0] - corner[0]) / step[1] - .5]
        d = map_coordinates(far, at, order=1, mode="nearest") + 5 * (noise(p * [.05, 0, .05], 51) - .5)
        return np.maximum(np.maximum(d, p[:, 1] - high * np.sqrt(np.clip(-d / 16, 0, 1))), -p[:, 1] - 4) * .8
    f.haste = 2  # so flat that merging triangles faster tears it
    f.bounds = (corner + [0, -6, 0], corner + [fine.shape[1] * step[1], high + 4, fine.shape[0] * step[0]])
    return f


def pooled(p, n, ao, edge):
    """Thin at its edge, with slow swirls."""
    q = p * [.010, 0, .018]
    q = q + .7 * np.stack([noise(q * 1.7, k) for k in (52, 53, 54)], 1)
    swirls = .85 * (noise(q * 1.6, 55) - .5) + .30 * (noise(q * 5, 60) - .5) + .10 * (noise(p * .05, 56) - .5)
    return np.maximum(.46 + swirls, .22 + .3 * swirls)


def moved(piece, at, k=1.0, r=np.eye(3), pivot=(0, 0, 0)):
    """A piece from somewhere else, turned about pivot, k times as large, with pivot put at `at`; its paint goes along."""
    f, colours, surface, how, *bone = piece
    at, pivot = A(at, float), A(pivot, float)
    back = lambda p: ((p - at) @ r) / k + pivot
    g = lambda p: f(back(p)) * k
    low, high = _bounds(f)
    corners = A([[(low, high)[i][0], (low, high)[j][1], (low, high)[l][2]] for i in (0, 1) for j in (0, 1) for l in (0, 1)], float)
    corners = ((corners - pivot) * k) @ r.T + at
    g.bounds = (corners.min(0), corners.max(0))
    return (g, colours, lambda p, n, ao, edge: surface(back(p), n @ r, ao, edge), how, *bone)


GORY = dict(gloss=.75, relief=.1, grain=.04)
WETNESS = dict(gloss=.85, relief=.05, grain=0)
reddish = lambda r, g, b: (r > 50) & (g < 40) & (b < 40)
yellowish = lambda r, g, b: (r > 60) & (g > 60) & (b < 40)


def puddles():
    return None, [(spill(14, 2 * k), WATER, pooled, WETNESS, f"Pool{k}") for k in range(4)]


def big_puddles():
    return None, [(spill(15), WATER, pooled, WETNESS)]


def blood_drops():
    return None, [(spill(21, 2 * k, high=5), BLOOD, pooled, GORY, f"Pool{k}") for k in range(2)]


def lost_gun():
    """The crew's magnum in a smear of blood."""
    s, pieces = magnum()
    flat = turn(yaw=11) @ turn(pitch=-90)
    dull = lambda f: lambda *a: .38 * f(*a)
    gun = [moved((f, colours, dull(paint_), how), ground(12, 21, 7) + [0, 20, 0], .90, flat, s.at(28, 20)) for f, colours, paint_, how in pieces]
    return None, [(spill(12, 0, reddish, high=6, fill=11), BLOOD, pooled, GORY), *gun]


def pistol_clip():
    """An empty magazine on its side."""
    s = Side(8, 7, 7)
    deep = lambda *points: [(x, 7 + (y - 7) * 1.6) for x, y in points]
    body = s.slab(deep((1.2, .6), (6.0, .2), (7.4, 3), (8.6, 6), (9.8, 9), (10.6, 10.4), (3.2, 10.6), (3.0, 7), (1.6, 3.6)), 1.7, r=.6)
    body = cut(body, s.slab(deep((1.8, -.6), (5.6, -.8), (5.9, 1.0), (2.2, 1.3)), 1.2, r=.2),
               *[s.pin(x, 7 + (y - 7) * 1.6, .42, 3) for x, y in ((4.4, 3.4), (5.3, 5.6), (6.3, 7.8))], k=.3)
    foot = s.slab(deep((2.4, 10.8), (11, 10.4), (13.6, 11.6), (13.8, 13.0), (12.6, 13.6), (2.6, 13.6)), 1.9, r=.6)
    lay = lambda p: moved(p, (0, 14, 0), 1.0, turn(pitch=-90))
    return None, [lay((body, GUNBLUE, lambda *a: .5 * kit.level(kit.metal, .1, .6)(*a), dict(gloss=.5, relief=0, grain=.12))),
                  lay((foot, IRON, kit.level(kit.metal, .1, .7), dict(gloss=.4, relief=.1, grain=.15)))]


def strand(sequence, points, thick, up):
    return chain([ground(sequence, x, y) + [0, up, 0] for x, y in points], [thick] * len(points), 3)


def crew_remains():
    """What an explosion leaves of a crewman: a head in a pool of blood, with veins and a few bones."""
    from people import Figure
    who = Figure()
    lay = turn(yaw=-28) @ turn(roll=80) @ turn(pitch=-14)
    at, pivot = ground(13, 25, 6) + [0, 26, 0], (0, 760, 10)
    smeared = lambda f: lambda p, n, ao, edge: f(p, n, ao, edge) * (1 - .75 * smooth(.40, .56, noise(p * .03, 57)))
    head = [moved(p, at, .78, lay, pivot) for p in
            ((who.head(), PALLID, smeared(who.skin), dict(gloss=.45, relief=.2, grain=.1)),
             (who.eyes(), OLDBONE, who.iris, dict(gloss=.9, relief=0, grain=0)),
             (who.hair(), IRON, lambda p, n, ao, edge: .06 + .2 * noise(p * [.7, .25, .7], 6), dict(gloss=.4, relief=.4, grain=.2)))]
    veins = union(strand(13, [(24, 8), (21, 11), (23, 13.4), (30, 13.2), (35, 11), (41, 11.2), (43, 14)], 3.6, 4),
                  strand(13, [(17, 8), (12.4, 12), (12.6, 15), (18, 16.6), (26, 15.6), (34, 15), (39.6, 16.6)], 3.2, 4), k=2)
    bones = union(*[strand(13, line, wide, 12) for line, wide in (([(41, 15.6), (44, 14.4), (46.6, 13)], 4.4), ([(43, 16.4), (46, 16)], 3.6), ([(45, 14.6), (48.4, 12)], 3.4))], k=1)
    lumps = union(*[ellipsoid((a, 12, b), tuple(ground(13, x, y) + [0, 4, 0])) for x, y, a, b in ((33, 9, 40, 26), (28, 17, 34, 22), (38, 14, 26, 18), (15, 13, 22, 18))], k=10)
    lumps = bump(lumps, lambda p: 6 * (noise(p * .05, 58) - .5))
    return None, [(union(spill(13, 0, reddish, fill=7), lumps, k=8), BLOOD, pooled, GORY), *head,
                  (veins, VEINS, kit.level(kit.wet, 0, .7), dict(gloss=.7, relief=0, grain=0)), (bones, OLDBONE, kit.wet, dict(gloss=.4, relief=.3, grain=.2))]


def fighter_staff():
    """A fighter's broken staff and what is left of its hand, in a pool of yellow blood."""
    horn, crystal, wood = VERDIGRIS, HIDE, PITCH
    out = turn(yaw=6) @ turn(roll=-90)
    tip = [moved(p, ground(20, 66, 21) + [0, 22, 0], 1.06, out, fighter.on_staff(560)) for p in
           ((fighter.blade(), crystal, lambda *a: 1.15 * kit.crystal(*a) - .08, dict(glow=lambda v: .12 * v, gloss=.8)),
            (fighter.collar(), horn, lambda *a: .15 + kit.horn(*a), dict(gloss=.6)))]
    rod = lambda points, wide: strand(20, points, wide, 14)
    shafts = union(rod([(39.6, 2.4), (50, 1.8), (60, 2.6), (70, 3.4), (79.4, 4.0)], 15), rod([(56, 24), (62, 22.6), (67, 21.2)], 13),
                   rod([(18.6, 19.6), (24, 18), (29, 16.4), (34, 15.4)], 13), k=2)
    hand = union(*[strand(20, line, w, h) for line, w, h in (([(46.6, 21), (49, 18), (53, 17.4)], 7, 14), ([(50.6, 25), (50.8, 21.4), (54, 19)], 7, 16), ([(57, 24.4), (56, 21), (54, 19)], 7, 16),
                                                              ([(54, 18.6), (57, 16), (60, 17.4)], 9, 18), ([(60, 17.4), (60.6, 20.6)], 6, 14))], k=5)
    meat = bump(union(*[ellipsoid((a, 16, b), tuple(ground(20, x, y) + [0, 4, 0])) for x, y, a, b in ((50, 21.6, 34, 30), (57, 18, 30, 28), (30, 17.6, 30, 24))], k=12), lambda p: 7 * (noise(p * .05, 59) - .5))
    return None, [(spill(20, 0, yellowish, fill=5), ICHOR, pooled, GORY), *tip,
                  (shafts, wood, kit.level(kit.grain, 0, .6), dict(gloss=.25)),
                  (hand, OLDBONE, kit.level(kit.wet, .0, .75), dict(gloss=.35, relief=.3, grain=.2)), (meat, IRON, kit.level(kit.wet, .0, .5), dict(gloss=.6, relief=.3, grain=.1))]


def one_of(bones, frames):
    """Poses that show one of the bones each, and put the others away."""
    return [{"Item": STILL} | {b: STILL if b == shown else kit.AWAY for b in bones} for shown in frames]


STILL = (np.eye(3), np.zeros(3))

SCENERY = {
    # collection, sequence, title, shape, voxel, share of triangles kept, size of the skin
    "water-lamp": (22, 5, "Ceiling light, water levels", water_lamp, 3.6, .4, 512),
    "water-lamp-broken": (22, 6, "Broken ceiling light, water levels", water_lamp_broken, 3.6, .4, 512),
    "tall-lamp": (22, 7, "Hanging light, water levels", tall_lamp, 2.6, .5, 512),
    "tall-lamp-broken": (22, 8, "Broken hanging light, water levels", tall_lamp_broken, 2.6, .3, 512),
    "siren": (22, 9, "Siren", siren, 5.5, .25, 1024),
    "siren-broken": (22, 23, "Broken siren", siren_broken, 5.5, .25, 1024),
    "monitor": (22, 16, "Security monitor", monitor, 6.0, .25, 1024),
    "supply-can": (22, 17, "Alien supply can, water levels", lambda: supply_can(HIDE), 6.5, .25, 1024),
    "filtration": (22, 11, "Water filtration device", filtration, 5.0, .16, 1024),
    "machine": (22, 18, "Machine block", machine, 8.0, .22, 1024),
    "rocks": (22, 10, "Rocks", rocks, 3.6, .5, 1024),
    "puddles": (22, 14, "Puddles", puddles, 4.0, .12, 1024),
    "big-puddles": (22, 15, "Big puddles", big_puddles, 4.0, .12, 1024),
    "blood-drops": (22, 21, "Blood drops", blood_drops, 4.0, .16, 512),
    "lost-gun": (22, 12, "A lost pistol", lost_gun, 3.0, .12, 1024),
    "pistol-clip": (22, 4, "Pistol clip", pistol_clip, 2.4, .25, 512),
    "crew-remains": (22, 13, "Remains of a crewman", crew_remains, 2.8, .3, 1024),
    "fighter-staff": (22, 20, "A fighter's staff", fighter_staff, 3.8, .28, 1024),
    "supply-can-sewage": (24, 11, "Alien supply can, sewage levels", lambda: supply_can(RUST), 6.5, .25, 1024),
}


# those with parts that move, or with several looks: the poses for the picture's frames
POOLS = [f"Pool{k}" for k in range(4)]
MOVES = {"filtration": turning(), "machine": rocking(), "rocks": one_of(("RocksA", "RocksB"), ("RocksA", "RocksA", "RocksB", "RocksB")),
         "puddles": one_of(POOLS, [POOLS[k // 2] for k in range(8)]), "blood-drops": one_of(POOLS[:2], [POOLS[k // 2] for k in range(4)])}


def make(name):
    collection, sequence, title, shape, voxel, keep, size = SCENERY[name]
    pieces = shape()[1]
    bones = ["Item"] + sorted({bone for _, _, _, _, *own in pieces for bone in own})
    rig = Skeleton({b: (None, (0, 0, 0)) for b in bones})
    parts = lambda: [Part(f, k, *bone or ["Item"], voxel=voxel, keep=keep, hard=38) for k, (f, _, _, _, *bone) in enumerate(pieces)]
    materials = [Material(colours, surface, **how) for _, colours, surface, how, *_ in pieces]
    return Creature("scenery-" + name, title, collection, rig, parts, {sequence: (title, MOVES.get(name) or lying())}, materials, size=size, fineness=0)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in SCENERY]
    sys.argv[1:] = [a for a in sys.argv[1:] if a not in SCENERY]
    for name in names or SCENERY:
        make(name).main()
