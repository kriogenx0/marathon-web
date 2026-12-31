"""What stands and hangs around the levels, modelled after the sprites (Shapes collections 22 to 26).

Laid out in the picture's own pixels, as the pickups are (items.py). A lamp hangs from
the ceiling, which is where its picture has row `floor`.

python3 scenery.py                    all of them, into the plugin
python3 scenery.py water-lamp siren   only these; --out, --look and --close as for the creatures
"""
import sys

import numpy as np
from scipy.spatial import ConvexHull
from scipy.ndimage import binary_closing, distance_transform_edt, gaussian_filter, map_coordinates, zoom

import fighter
import hunter
import kit
import sdf  # found by kit
from kit import A, Creature, Material, chain, noise, smooth, tube
from items import (BRASS, CERAMIC, IRON, SILVER, Side, _inside, inks, lying, magnum, paint, ramp)
from rig import Part, Skeleton, turn
from sdf import cone, _bounds, both, box, bump, cut, ellipsoid, place, torus, union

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
BLOOD = ramp((14, 0, 0), (40, 0, 1), (74, 1, 2), (108, 3, 3), (150, 8, 6))
ICHOR = ramp((18, 14, 0), (56, 48, 0), (104, 94, 0), (150, 140, 2), (196, 188, 14))
VEINS = ramp((12, 0, 8), (34, 2, 24), (58, 4, 38), (84, 14, 58))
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


def spill(sequence, frame=0, colour=None, collection=22, high=7, fill=0, splashes=0, below=0):
    """A puddle with the outline its picture has. colour: which of its pixels belong to it.
    splashes: how many drops lie around it; its edge then runs in tongues, as blood does."""
    c = kit.Collection(collection)
    picture = np.asarray(c.picture(c.sequence(sequence)[0][frame])[0]).astype(int)
    mask = picture[..., 3] > 0
    if colour:
        mask &= colour(*np.moveaxis(picture[..., :3], 2, 0))
    mask[:below] = False  # what stands above the floor
    mask = np.pad(mask, 4)
    if fill:
        mask = binary_closing(mask, np.ones((fill, fill)))
    fine = gaussian_filter(zoom(mask.astype(float), 6, order=1, grid_mode=True, mode="nearest"), (3.4, 6.5)) - .38
    step = A([8 * SLANT / 6, 8 / 6])
    far = distance_transform_edt(fine < 0, sampling=step) - distance_transform_edt(fine >= 0, sampling=step)
    corner = ground(sequence, -4, -4, collection, frame)
    if splashes:
        rows, columns = np.indices(far.shape)
        dice = np.random.default_rng(sequence * 10 + frame)
        rim = np.argwhere((far > 4) & (far < 34))
        for row, column in rim[dice.choice(len(rim), splashes)]:
            wide = dice.uniform(2.5, 9) * (1 if dice.random() < .8 else 1.5)
            drop = np.hypot((rows - row) * step[0], (columns - column) * step[1] / dice.uniform(1, 1.7)) - wide
            far = np.minimum(far, drop)

    def deep(p):
        """How far inside its edge, below 0."""
        at = [(p[:, 2] - corner[2]) / step[0] - .5, (p[:, 0] - corner[0]) / step[1] - .5]
        q = p * [1, 0, 1]
        return map_coordinates(far, at, order=1, mode="nearest") + 9 * (noise(q * .035, 64) - .5) + 5 * (noise(q * .09, 65) - .5)

    def film(p):
        """A film of liquid: flat, with a round edge."""
        d = deep(p)
        return np.maximum(np.maximum(d, p[:, 1] - high * np.sqrt(np.clip(-d / 5, 0, 1))), -p[:, 1] - 4) * .8

    def swell(p):
        at = [(p[:, 2] - corner[2]) / step[0] - .5, (p[:, 0] - corner[0]) / step[1] - .5]
        d = map_coordinates(far, at, order=1, mode="nearest") + 5 * (noise(p * [.05, 0, .05], 51) - .5)
        return np.maximum(np.maximum(d, p[:, 1] - high * np.sqrt(np.clip(-d / 16, 0, 1))), -p[:, 1] - 4) * .8
    f = film if splashes else swell
    f.deep = deep
    f.haste = 2  # so flat that merging triangles faster tears it
    f.bounds = (corner + [0, -6, 0], corner + [fine.shape[1] * step[1], high + 4, fine.shape[0] * step[0]])
    return f


def pooled(p, n, ao, edge):
    """Thin at its edge, with slow swirls."""
    q = p * [.010, 0, .018]
    q = q + .7 * np.stack([noise(q * 1.7, k) for k in (52, 53, 54)], 1)
    swirls = .85 * (noise(q * 1.6, 55) - .5) + .30 * (noise(q * 5, 60) - .5) + .10 * (noise(p * .05, 56) - .5)
    return np.maximum(.46 + swirls, .22 + .3 * swirls)


def bloody(pool, dark=.36):
    """Fresh blood: almost black where it is deep (dark: how much), red where it thins out, and a dried rim."""
    def f(p, n, ao, edge):
        d = pool.deep(p)
        thick = smooth(0, -34, d + 16 * (noise(p * .02, 66) - .5))
        rim = smooth(-5, -1, d)
        return .66 - dark * thick - .30 * rim + .08 * (noise(p * .012, 67) - .5)
    return f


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
    if hasattr(f, 'haste'):
        g.haste = f.haste
    return (g, colours, lambda p, n, ao, edge: surface(back(p), n @ r, ao, edge), how, *bone)


FRESH = dict(gloss=.9, relief=0, grain=0)
WETNESS = dict(gloss=.85, relief=.05, grain=0)
reddish = lambda r, g, b: (r > 50) & (g < 40) & (b < 40)
yellowish = lambda r, g, b: (r > 60) & (g > 60) & (b < 40)


def puddles():
    return None, [(spill(14, 2 * k), WATER, pooled, WETNESS, f"Pool{k}") for k in range(4)]


def big_puddles():
    return None, [(spill(15), WATER, pooled, WETNESS)]


def blood_drops():
    pools = [spill(21, 2 * k, high=2.6, splashes=7) for k in range(2)]
    return None, [(pool, BLOOD, bloody(pool), FRESH, f"Pool{k}") for k, pool in enumerate(pools)]


def lost_gun():
    """The crew's magnum in a smear of blood."""
    s, pieces = magnum()
    flat = turn(yaw=11) @ turn(pitch=-90)
    dull = lambda f: lambda *a: .38 * f(*a)
    gun = [moved((f, colours, dull(paint_), how), ground(12, 21, 7) + [0, 20, 0], .90, flat, s.at(28, 20)) for f, colours, paint_, how in pieces]
    pool = spill(12, 0, reddish, high=2.6, fill=11, splashes=26)
    return None, [(pool, BLOOD, bloody(pool), FRESH), *gun]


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
    veins = union(strand(13, curve([(24, 8), (21, 11), (23, 13.4), (30, 13.2), (35, 11), (41, 11.2), (43, 14)], 4), 3.8, 1),
                  strand(13, curve([(17, 8), (12.4, 12), (12.6, 15), (18, 16.6), (26, 15.6), (34, 15), (39.6, 16.6)], 4), 3.4, 1), k=2)
    bones = union(*[strand(13, line, wide, 12) for line, wide in (([(41, 15.6), (44, 14.4), (46.6, 13)], 4.4), ([(43, 16.4), (46, 16)], 3.6), ([(45, 14.6), (48.4, 12)], 3.4))], k=1)
    pool = spill(13, 0, reddish, high=3, fill=7, splashes=44)
    return None, [(pool, BLOOD, bloody(pool), FRESH), *head,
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
    pool = spill(20, 0, yellowish, high=3, fill=5, splashes=40)
    return None, [(pool, ICHOR, bloody(pool, 0), FRESH), *tip,
                  (shafts, wood, kit.level(kit.grain, 0, .6), dict(gloss=.25)),
                  (hand, OLDBONE, kit.level(kit.wet, .0, .75), dict(gloss=.35, relief=.3, grain=.2)), (meat, IRON, kit.level(kit.wet, .0, .5), dict(gloss=.6, relief=.3, grain=.1))]


# ---- the lava levels ----

ROSE = ramp((24, 12, 12), (76, 46, 44), (128, 82, 78), (180, 124, 116), (206, 148, 136))
ROSE_ROCK = ramp((26, 12, 12), (78, 44, 42), (122, 74, 68), (164, 108, 98), (208, 152, 130))
MOSS = ramp((14, 14, 8), (48, 46, 30), (86, 82, 54), (134, 128, 88), (196, 188, 132))
LICHEN = ramp((34, 32, 18), (92, 88, 56), (146, 138, 96), (196, 188, 142), (232, 228, 200))
GRANITE = ramp((14, 14, 16), (52, 52, 56), (94, 92, 102), (142, 140, 154), (190, 188, 202))
THORN = ramp((6, 18, 10), (24, 52, 32), (50, 92, 60), (86, 136, 94))
TUSK = ramp((22, 9, 10), (64, 34, 35), (106, 62, 61), (142, 92, 88))
OLIVE = ramp((6, 8, 2), (26, 32, 6), (50, 58, 8), (78, 86, 16), (112, 118, 44))
CAGE_GREEN = ramp((0, 14, 4), (0, 44, 8), (0, 80, 12), (20, 116, 24))
COPPER = ramp((26, 9, 2), (104, 42, 18), (172, 76, 36), (212, 112, 66), (236, 156, 112))
CHAR = ramp((2, 2, 2), (12, 13, 9), (24, 25, 17), (42, 40, 30))
SOOT = ramp((1, 2, 1), (4, 9, 4), (10, 22, 10), (24, 42, 24), (66, 76, 64))
SCREEN = ramp((0, 4, 0), (0, 40, 0), (0, 130, 0), (20, 250, 20))
GLARE = ramp((70, 70, 72), (140, 140, 142), (204, 204, 206), (248, 248, 250))


def hull(points):
    """A block with these corners and flat sides."""
    points = A(points, float)
    sides_ = ConvexHull(points).equations
    f = lambda p: (p @ sides_[:, :3].T + sides_[:, 3]).max(1)
    f.bounds = (points.min(0) - 14, points.max(0) + 14)
    return f


def rough(f, deep=14, size=.02, seed=1):
    """Its flat sides weathered."""
    g = lambda p: f(p) - deep * (noise(p * size, seed) - .5) - .45 * deep * (noise(p * size * 4, seed + 1) - .5)
    low, high = _bounds(f)
    g.bounds = (low - deep, high + deep)
    return g


def around(f, x, count, s, start=0.0):
    """The same part several times about the upright line at column x."""
    middle = s.at(x, 0)[0]
    return union(*[spun(f, middle, start + 360 / count * k) for k in range(count)])


def spun(f, middle, degrees):
    """f turned about the upright line at middle."""
    r, c = turn(yaw=degrees), A([middle, 0, 0], float)
    g = lambda p: f((p - c) @ r + c)
    low, high = _bounds(f)
    corners = (A([[(low, high)[i][0], (low, high)[j][1], (low, high)[l][2]] for i in (0, 1) for j in (0, 1) for l in (0, 1)], float) - c) @ r.T + c
    g.bounds = (corners.min(0), corners.max(0))
    return g


BULB = [(1.8, 13), (4.4, 13.8), (6.2, 16), (7.0, 19), (7.1, 21.6), (6.6, 24.4), (5.2, 27), (3.2, 28.4)]


def lantern():
    """A white bulb in green bars, on a stem under an olive cap."""
    s = Side(8, 7.5, 5)
    cap = lathe(s, 7.5, curve([(6.0, -.4), (6.3, 1), (6.2, 4), (5.0, 6), (3.6, 7.2), (2.2, 9)]))
    stem = lathe(s, 7.5, [(1.9, 7), (1.5, 9), (1.5, 12), (2.3, 13.6)])
    bulb = lathe(s, 7.5, curve(BULB) + [(3.0, 29.4), (2.6, 30)])
    bar = chain([tuple(s.at(7.5 + r - .1, y)) for r, y in BULB], [9.0] * len(BULB), 1)
    bars = union(around(bar, 7.5, 8, s, 22.5), lathe(s, 7.5, [(4.2, 13), (4.8, 13.6), (4.8, 14.6)]), lathe(s, 7.5, [(4.6, 26.8), (4.6, 28), (3.6, 28.4)]), k=1)
    light = lambda p, n, ao, edge: .80 + .16 * n[:, 2] ** 2 + .05 * (noise(p * .04, 2) - .5)
    return s, [(cap, OLIVE, kit.level(paint, .1, .85), dict(gloss=.35, relief=.3, grain=.15)),
               (stem, SILVER, kit.level(kit.metal, .2, .8), dict(gloss=.5, relief=0, grain=.08)),
               (bulb, GLARE, light, dict(gloss=.5, glow=.75, relief=0, grain=0)),
               (bars, CAGE_GREEN, kit.level(paint, .2, .95), dict(gloss=.4, relief=.1, grain=.08))]


def sooty(p, n, ao, edge):
    """Burnt black, with streaks of what it was."""
    return (.16 + .9 * np.clip(noise(p * [.05, .012, .05], 48) - .52, 0, 1) * 2 + .1 * (noise(p * .08, 49) - .5)) * (.3 + .7 * ao)


def lantern_broken():
    s = Side(8, 11, 8)
    cap = lathe(s, 11, curve([(1.4, 0), (1.5, 2.6), (5.6, 3.4), (6.1, 6), (6.0, 8), (4.8, 10.4), (2.6, 12.4)]))
    stem = lathe(s, 11, [(1.8, 11), (1.4, 13), (1.4, 16), (2.3, 17.6)])
    shell = cut(lathe(s, 11, curve([(1.8, 15.6), (4.0, 17), (6.0, 19.4), (7.8, 23), (8.4, 28.5)])), lathe(s, 11, curve([(.4, 17.4), (3.0, 18.6), (5.0, 20.4), (6.8, 23.6), (7.6, 30)])))
    shell = cut(shell, ragged(s, 26, 5.0, .03, 9), k=.4)
    return s, [(cap, OLIVE, lambda *a: .34 * kit.level(paint, .05, .7)(*a), dict(gloss=.2, relief=.4, grain=.25)),
               (stem, CHAR, kit.level(paint, .1, .6), dict(gloss=.3, relief=0, grain=.1)),
               (shell, SOOT, sooty, dict(gloss=.35, relief=.4, grain=.3))]


def cage_frame(s, x, y, spine=31.0):
    """Two hoops on uprights and one long arm down the side; y: the row its hoops start from."""
    hoop = lambda row: torus(5.9 * 8, .95 * 8, tuple(s.at(x, row)), axis=1)
    post = s.post(x - 5.9, y - 4, y + 6, .95)
    posts = around(post, x, 4, s)
    spoke = union(s.rod(x - 5.6, x + 5.6, y + .5, .8), place(s.rod(x - 5.6, x + 5.6, y + .5, .8), ry=90))
    arm = s.bar([(x - 5.9, y + 5), (x - 5.6, spine - 4), (x - 5.0, spine), (x - 3, spine + 1.4), (x, spine + 1.5)], 1.5)
    return union(hoop(y + .5), hoop(y + 6), posts, spoke, arm, s.post(x, y - 7, y + 1, 1.2), k=2)


def tube_lamp():
    """A white tube hung in a copper frame."""
    s = Side(8, 7, 2)
    tube_ = lathe(s, 7, [(3.6, 13.4), (4.2, 14.2), (4.2, 30.4), (3.6, 31.4)])
    cap = lathe(s, 7, [(2.4, 10.6), (4.4, 12), (4.4, 14)])

    def light(p, n, ao, edge):
        y = s.pixels(p)[1]
        rings = np.maximum(smooth(1.3, .7, np.abs(y - 19.6)), smooth(1.3, .7, np.abs(y - 25.6)))
        return .97 - .66 * rings - .05 * noise(p * .05, 3)
    return s, [(union(cage_frame(s, 7, 6), cap), COPPER, kit.level(kit.metal, .15, .95), dict(gloss=.5, relief=.1, grain=.12)),
               (tube_, GLARE, light, dict(gloss=.5, glow=lambda v: .75 * smooth(.45, .85, v), relief=0, grain=0))]


def tube_lamp_broken():
    s = Side(8, 7, 5)
    frame = cut(cage_frame(s, 7, 7, 32), ragged(s, 24.5, 4, .06, 6))
    shard = cut(lathe(s, 7, [(4.4, 13), (4.4, 27)]), lathe(s, 7, [(3.6, 14.5), (3.6, 29)]), ragged(s, 20.5, 8, .035, 14), k=.3)
    burnt = lambda *a: .24 * kit.level(kit.metal, .1, .9)(*a)
    return s, [(union(frame, lathe(s, 7, [(2.4, 11.6), (4.4, 13), (4.4, 14.6)])), COPPER, burnt, dict(gloss=.25, relief=.4, grain=.3)),
               (shard, SOOT, lambda *a: .06 + sooty(*a), dict(gloss=.5, relief=.2, grain=.2))]


def pillar(k, x0, floor):
    """A rose stone drum with a black band of green signs. k: its size beside the large one."""
    s = Side(8 * k, 22.5, floor)
    x = 22.5
    outline = [(20.6, -3), (22, -2.2), (22.2, 1), (21.6, 6), (19.8, 11), (18.4, 13.6), (18.4, 27.4), (19.6, 28), (21, 29), (21.4, 31), (21.4, 35), (20.8, 36.8),
               (19.4, 37.6), (19.4, 39.4), (20.4, 40.2), (20.6, 42), (20.6, 72.6), (20.0, 73.6), (19.6, 74), (19.6, 75), (20.6, 76), (20.8, 84), (21.4, 86), (22.2, 88), (22.2, floor)]
    body = lathe(s, x, outline)
    panel = place(box((3.0 * s.px, 12.5 * s.px, 3 * s.px), r=2), at=(0, s.at(0, 57.5)[1], 21.4 * s.px))
    body = cut(body, around(panel, x, 4, s), k=1)
    body.haste = 2
    band = lathe(s, x, [(18.7, 13.8), (18.8, 14.2), (18.8, 26.8), (18.7, 27.2)])

    def rosy(p, n, ao, edge):
        y = s.pixels(p)[1]
        pits = smooth(.60, .72, noise(p * .10 / k, 61)) * (y > 75) * .12
        return (.58 + .22 * (noise(p * .012 / k, 62) - .5) + .16 * (noise(p * .07 / k, 63) - .5) - pits + .10 * n[:, 1] + .3 * np.clip(edge - .55, 0, 1)) * (.2 + .8 * ao)

    def signs(p, n, ao, edge):
        """Dashes of light in rows, as on a screen."""
        a = np.degrees(np.arctan2(p[:, 0], p[:, 2])) / 360 * 118
        row, column = np.floor(s.pixels(p)[1] / 1.3).astype(int), np.floor(a).astype(int)
        dice = np.random.default_rng(8).random((64, 160))
        run = np.floor(a / 4).astype(int)
        lit = (dice[row % 64, run % 160] > .76) & (dice[(row * 7 + 3) % 64, column % 160] > .3)
        inside = (s.pixels(p)[1] > 15.4) & (s.pixels(p)[1] < 25.6)
        return np.where(lit & inside, .45 + .5 * dice[(row * 3 + 11) % 64, run % 160], .04)
    return s, [(body, ROSE, rosy, dict(gloss=.3, relief=.35, grain=.12)),
               (band, SCREEN, signs, dict(gloss=.6, glow=lambda v: .9 * smooth(.3, .6, v), relief=0, grain=0))]


def spikes(s, rods, radius=1.0, tip=.45, bent=0.0):
    """Rods, each from (column, row, depth) to its point; bent: how crooked, in pixels."""
    dice, out = np.random.default_rng(4), []
    for a, b in rods:
        a, b, u = A(a, float), A(b, float), np.linspace(0, 1, 6 if bent else 2)[:, None]
        line = a + (b - a) * u + bent * dice.uniform(-1, 1, (len(u), 3)) * np.sin(np.pi * np.minimum(u * 1.3, 1))
        out.append(chain([tuple(s.at(*q)) for q in line], list((radius + (tip - radius) * u[:, 0]) * s.px), 1))
    return union(*out)


def weather(p, n, ao, edge, speck=.24):
    """Old stone: broad stains, faint speckles, pale edges."""
    v = .50 + .34 * (noise(p * .012, 45) - .5) + .28 * (noise(p * .035, 46) - .5) + speck * (noise(p * .10, 47) - .5) + .16 * n[:, 1]
    return (v + .4 * np.clip(edge - .5, 0, 1)) * (.14 + .86 * ao)


def spiked_block():
    """A weathered corner block, rose on one side and mossy on the other, stuck full of iron spikes."""
    s = Side(8, 55, 82)
    lower = hull([s.at(*q) for q in ((54, 83, 32), (11, 83, 3), (62, 83, 24), (46, 83, -30), (24, 37, 2), (55, 41, 26), (58, 38, 6), (44, 34, -14))])
    upper = hull([s.at(*q) for q in ((54, 83, 31), (32, 83, 0), (89, 83, 4), (46, 83, -30), (42, 20, 0), (57, 18, 15), (78, 21, 2), (57, 14, -14), (82, 30, 3))])
    block_ = rough(union(lower, upper, k=6), 16, .018, 71)
    colours, lay, lies = inks(ROSE_ROCK, MOSS, LICHEN)

    def weathered(p, n, ao, edge):
        x, y, z = s.pixels(p)
        v = weather(p, n, ao, edge, .34)
        mossy = x + 9 * (noise(p * .02, 72) - .5) > 55 + .5 * (z < 0) * z
        top = (n[:, 1] + .4 * (noise(p * .03, 73) - .5) > .62)
        return np.where(top, lay(2, .35 + .6 * v), np.where(mossy, lay(1, .72 * v), lay(0, 1.05 * v)))
    face = lambda x: 3 + (x - 11) * 29 / 43
    left = [((33, 47, face(33) - 4), (13, 30, 22)), ((32, 52, face(32) - 3), (8, 38, 24)), ((33, 57, face(33) - 3), (2, 47, 24)), ((33, 62, face(33) - 3), (1, 57, 24)),
            ((33, 67, face(33) - 3), (8, 66, 26)), ((33, 73, face(33) - 3), (13, 74, 26)), ((33, 79, face(33) - 3), (17, 80, 28))]
    top = [((48, 26, 6), (42, 6, 8)), ((53, 26, 9), (51, 0, 9)), ((59, 24, 4), (58, 2, 4)), ((64, 24, 2), (69, 7, 3))]
    return s, [(block_, colours, weathered, dict(inks=lies, gloss=.12, relief=.8, grain=.3)),
               (spikes(s, left + top, 1.25, .7, .8), SILVER, kit.level(kit.metal, .15, .85), dict(gloss=.5, relief=.1, grain=.12))]


def horned_stones():
    """Two mossy stones on top of each other, tied with rods and tusks."""
    s = Side(8, 34, 77)
    below = hull([s.at(*q) for q in ((24, 50, 10), (28, 49, -12), (9, 52, 2), (5, 66, 4), (13, 78, 10), (30, 78, 27), (62, 78, 10), (67, 74, 2), (52, 56, 13), (54, 54, -12), (44, 78, -26), (12, 78, -12))])
    above = hull([s.at(*q) for q in ((40, 14, 3), (30, 20, 12), (47, 16, -12), (61, 22, 5), (62, 38, 6), (50, 47, 13), (48, 46, -13), (23, 44, 8), (18, 31, 3), (24, 26, -10), (44, 32, 21))])
    neck = hull([s.at(*q) for q in ((20, 34, 6), (32, 34, 19), (41, 40, 8), (30, 36, -10), (18, 60, 10), (30, 64, 22), (40, 56, 10), (30, 58, -12))])
    rock = rough(union(below, above, neck, k=14), 26, .016, 85)
    colours, lay, lies = inks(MOSS, LICHEN, COPPER)

    def overgrown(p, n, ao, edge):
        v = weather(p, n, ao, edge, .5)
        x, y, z = s.pixels(p)
        fine = .30 * (noise(p * .11, 83) - .5)
        pale = noise(p * .016, 81) + .30 * smooth(38, 24, x) * smooth(30, 42, y) * smooth(-4, 6, z) + fine
        rusty = noise(p * .02 + 9, 82) + fine
        return np.where(pale > .79, lay(1, .1 + .9 * v), np.where(rusty > .76, lay(2, .55 * v), lay(0, v)))
    poles = spikes(s, [((28, 40, 17), (26.5, 0, 18)), ((38, 36, 18), (37, 0, 18)), ((28, 54, 18), (11, 45, 20))], 1.6, 1.5)
    tusks = [chain([tuple(s.at(*q)) for q in line], [w * 8 for w in wide], 4) for line, wide in (
        (((9, 9, 19), (29, 6.4, 21), (49, 3, 19)), (1.8, 1.7, 1.0)), (((10, 21, 19), (30, 13.4, 21), (49, 7, 19)), (1.8, 1.7, 1.0)),
        (((14, 40, 14), (8, 46, 16), (4.4, 57, 17), (4.6, 69, 17), (8.6, 84 - 7, 16)), (.9, 1.7, 2.1, 1.9, .9)))]
    vine = chain([tuple(s.at(*q)) for q in ((38, 40, 18), (37, 47, 16), (34, 56, 20), (28, 66, 25), (20, 74, 24))], [7, 11, 14, 11, 6], 6)
    return s, [(rock, colours, overgrown, dict(inks=lies, gloss=.14, relief=.8, grain=.3)),
               (poles, SILVER, kit.level(kit.metal, .3, .9), dict(gloss=.5, relief=.1, grain=.1)),
               (union(*tusks), TUSK, kit.level(kit.horn, .1, .95), dict(gloss=.4, relief=.2, grain=.12)),
               (vine, THORN, kit.level(paint, .2, .95), dict(gloss=.3, relief=.4, grain=.2))]


def thorn_blob():
    """A grey lump bent over like a beast's head, with green thorns."""
    s = Side(8, 35, 75)
    trunk = chain([tuple(s.at(*q)) for q in ((36, 72, 0), (32, 56, 0), (33, 38, 0), (36, 22, 0), (38, 15, 0))], [180, 108, 74, 72, 52], 44)
    head = chain([tuple(s.at(*q)) for q in ((38, 20, 0), (47, 24, 0), (55, 29, 0))], [70, 74, 42], 30)
    base = union(s.ball(17, 72, 17, 9, 13), s.ball(52, 70, 17, 13, 13), s.ball(66, 74, 11, 9, 9), s.ball(40, 70, 26, 12, 17), k=40)
    lump = union(trunk, head, k=30)
    whole = union(lump, base, k=46)
    flat = lambda p: np.maximum(whole(p), -20 - p[:, 1])
    flat.bounds = whole.bounds = _bounds(union(lump, base, k=46))
    thorns = [((37, 14, 3), (37, 0, 3)), ((41, 16, 4), (45, 2, 4)), ((47, 20, 4), (51.5, 6, 4)), ((52, 23, 3), (57, 11, 3)), ((56, 26, 2), (60, 17, 2)),
              ((57, 66, 6), (58, 45, 7)), ((62, 69, 5), (65, 48, 6)), ((67, 72, 4), (72, 57, 5))]
    big = [((29, 52, 5), (10, 42, 10)), ((24, 68, 8), (0, 53, 13))]
    return s, [(rough(flat, 18, .017, 91), GRANITE, lambda *a: weather(*a) - .04, dict(gloss=.15, relief=.8, grain=.3)),
               (union(spikes(s, thorns, 1.3, .7), spikes(s, big, 2.4, 1.2)), THORN, kit.level(kit.horn, .15, 1.0), dict(gloss=.4, relief=.2, grain=.12))]


CLAY = ramp((22, 8, 4), (74, 32, 16), (122, 58, 32), (166, 86, 50), (206, 124, 82))
SCORCH = ramp((2, 2, 2), (12, 8, 6), (30, 18, 12), (78, 38, 20), (136, 70, 40))
DRYBONE = ramp((3, 3, 2), (62, 60, 55), (118, 114, 106), (170, 165, 154), (218, 213, 200))


def clods(s, seed, *stones):
    """Lumps of earth: (column, front row, depth, half width, height) each."""
    out = []
    for k, (x, z, wide, high) in enumerate(stones):
        for part in range(3):
            dice = np.random.default_rng(100 * (seed + k) + part)
            q = dice.normal(size=(11, 3)); q /= np.linalg.norm(q, axis=1)[:, None]
            share = (1, .72, .6)[part]
            low = 0 if part == 0 else dice.uniform(0, .25) * high
            middle = A([x + (part > 0) * dice.uniform(-.4, .4) * wide, z + (part > 0) * dice.uniform(-.5, .7) * wide])
            out.append(hull([s.at(middle[0] + a * wide * share, s.floor - low - (b + 1) / 2 * high * share, middle[1] + c * wide * share * .85) for a, b, c in q]))
    return rough(union(*out), 11, .035, seed)


def crumbs(s, seed, count, reach, deep=8, x=0):
    """Small bits of earth strewn around."""
    dice = np.random.default_rng(seed)
    return union(*[ellipsoid(tuple(dice.uniform(5, 13, 3)), (x + dice.uniform(-reach, reach) * 8, 3, dice.uniform(-deep, deep) * 8)) for _ in range(count)])


def light_dirt():
    """A heap of clods of red clay."""
    s = Side(8, 27, 10)
    heap = clods(s, 30, (6, 1, 4, 3), (15, -1, 5.2, 6), (26, -5, 6.4, 8.6), (21, 2, 5, 5.6), (33, -1, 5.6, 6.4), (29, 8, 7, 4.6), (36, 6, 4.6, 4.4), (42, 0, 5.4, 6.2), (51, -2, 3.4, 3.4))
    return s, [moved(piece, (0, 0, 0), .84) for piece in (
        (heap, CLAY, lambda *a: 1.15 * weather(*a, .5) - .22, dict(gloss=.08, relief=.8, grain=.35)),
        (crumbs(s, 31, 12, 26, 11), CLAY, weather, dict(gloss=.08, relief=.5, grain=.3)))]


def burnt_earth(p, n, ao, edge):
    """Charred black, with rusty edges where it broke."""
    v = weather(p, n, ao, edge, .3)
    rust = smooth(.56, .72, noise(p * .15, 74) + .7 * np.clip(edge - .5, 0, 1))
    return .40 * v + rust * (.10 + .55 * v)


def dark_dirt():
    """Two heaps of charred earth; the level picks one for each spot."""
    a, b = Side(8, 31, 14), Side(8, 18, 8)
    how = dict(gloss=.18, relief=.9, grain=.35)
    big = clods(a, 50, (5, 6, 4.4, 2.6), (14, 0, 6.4, 7), (24, -4, 7, 14), (21, 3, 6, 6.4), (32, -3, 6.4, 8), (39, 3, 6.4, 5.8), (47, 5, 5.6, 5), (53, -1, 5.4, 9), (14, 8, 5, 3), (56, 7, 4, 3), (18, -4, 7, 9.6), (31, -5, 7, 10), (39, -3, 7, 9), (46, -3, 6.6, 9))
    small = clods(b, 70, (6, 0, 4.2, 4), (12, -2, 4.4, 8), (18, 2, 5, 4.4), (24, -2, 4.6, 7.6), (30, 2, 4.4, 3.4))
    glint = union(*[chain([b.at(x, y, z), b.at(x + 1.6 * d, y + 2.6, z + 1.6)], [6, 2.5], 3) for x, y, z, d in ((10, .6, 0, -1), (13.5, 1.4, 1.4, 1), (17, 3.6, 3.6, -1), (23, 1, 0, 1), (26, 2.4, 1.6, 1), (29, 4.6, 3, -1))])
    return a, [moved(piece, (0, 0, 0), .84) for piece in (
               (big, SCORCH, burnt_earth, how, "DirtA"), (crumbs(a, 51, 14, 30, 12), SCORCH, burnt_earth, how, "DirtA"),
               (small, SCORCH, burnt_earth, how, "DirtB"), (crumbs(b, 71, 8, 17, 8), SCORCH, burnt_earth, how, "DirtB"),
               (glint, SLATE, lambda *a: .15 + weather(*a), how, "DirtB"))]


def bleached(p, n, ao, edge):
    """Old dry bone: pale, stained and pitted."""
    v = .62 + .26 * (noise(p * .02, 92) - .5) + .22 * (noise(p * .09, 93) - .5) + .10 * n[:, 1]
    return (v - .10 * noise(p * .05, 94) - .06 * noise(p * .3, 97)) * (.06 + .94 * ao ** 1.6)


DRY = dict(gloss=.16, relief=.4, grain=.12)


def long_bone(a, b, wide, k=5, seed=1):
    """A shaft, slimmest in the middle and a little bent, with two knuckles at each end."""
    a, b = A(a, float), A(b, float)
    way = (b - a) / np.linalg.norm(b - a)
    side = np.cross(way, [0, 1, 0]); side /= max(np.linalg.norm(side), 1e-6)
    bow = np.cross(side, way) * wide * (.7 if seed % 2 else -.4)
    u = np.linspace(0, 1, 7)
    shaft = chain([tuple(a + (b - a) * t + bow * np.sin(np.pi * t)) for t in u], [wide * (.62 + .36 * abs(2 * t - 1) ** 2.4) for t in u], 3)
    knobs = [ellipsoid((wide * 1.05, wide * .95, wide * 1.05), tuple(end + side * wide * .72 * w)) for end in (a, b) for w in (-1, 1)]
    return union(shaft, *knobs, k=k)


def bone_heap():
    """Three heaps of loose bones; the level picks one for each spot."""
    heaps = (((9, 2, 29, 10, 14), (12, 6, 21, 14, 10), (24, 6, 17, 16, 10), (3, 15, 12, 8, 11), (20, 2, 15, 13, 9), (29, 3, 31, 12, 10), (13, 11, 31, 15, 10), (3, 10, 22, 13, 10), (21, 15, 29, 12, 8)),
             ((17, 2, 36, 6, 13), (5, 8, 20, 14, 14), (20, 14, 37, 14, 14), (24, 4, 30, 16, 10), (12, 13, 27, 9, 9), (16, 9, 34, 9, 9), (2, 13, 11, 15, 8), (21, 18, 31, 17, 8), (36, 8, 35, 15, 9)),
             ((8, 6, 29, 2, 14), (12, 11, 32, 7, 13), (2, 12, 30, 12, 13), (10, 3, 24, 11, 9), (22, 15, 27, 4, 9), (24, 16, 7, 16, 9), (31, 3, 33, 13, 9), (14, 5, 12, 14, 9), (18, 14, 33, 14, 8)))
    out = []
    for h, (lines, middle, floor) in enumerate(zip(heaps, (18, 21, 19), (11, 12, 12))):
        def at(x, row, lift):
            return ((x - middle) * 8, max((floor + 5 - row) * 8 * .5, 0) + lift, (row - floor + 1) * 8 * 1.25)
        bones = [long_bone(at(x0, y0, w * (1 + .5 * (k % 3))), at(x1, y1, w * (1 + .5 * ((k + 1) % 3))), w, seed=k) for k, (x0, y0, x1, y1, w) in enumerate(lines)]
        out.append(moved((union(*bones, k=1), DRYBONE, bleached, DRY, f"Bones{h}"), (0, 0, 0), .84))
    return None, out


def leg_bone():
    """A single thigh bone, with its ball."""
    a, b = (-92, 15, 22), (78, 17, -34)
    shaft = long_bone(a, b, 15, 8)
    ball = union(chain([(78, 18, -34), (76, 26, -52), (66, 32, -66)], [12, 10, 9], 6), ellipsoid((17, 16, 17), (62, 33, -72)), k=6)
    return None, [(union(shaft, ball, k=8), DRYBONE, bleached, DRY)]


def chest(yaw, whole, breastbone=True):
    """A chest lying on its spine: nine pairs of flat ribs, small at the neck, that slant down to the breastbone.
    whole: how much is left of the broken ones, by (pair, side)."""
    yaw = turn(yaw=yaw)
    at = lambda x, y, z: tuple(yaw @ A([x, y, z]))
    #       half width, height, how far along the front ends lie
    pairs = ((40, 66, 26), (56, 84, 30), (68, 99, 34), (76, 110, 38), (81, 118, 42), (83, 122, 44), (82, 118, 40), (76, 104, 26), (66, 84, 14))
    ribs, front = [], []
    for k, (wide, high, lower) in enumerate(pairs):
        z = (k - 4) * 25
        for side in (-1, 1):
            # out from the spine, down a little, around the flank and in to the breastbone
            way = A([(7, 19, 0), (.42 * wide, 13, .10), (.80 * wide, 22, .22), (.99 * wide, .36 * high, .42), (.97 * wide, .60 * high, .62), (.74 * wide, .84 * high, .82), (.42 * wide, .97 * high, .95), (11, high, 1)], float)
            u = np.linspace(0, whole.get((k, side), 1.0), 9) * 7
            line = np.stack([np.interp(u, np.arange(8), way[:, c]) for c in range(3)], 1)
            wave = 2 * np.sin(k * 2.3 + side)
            for off in (-4.2, 4.2):
                ribs.append(kit.tube([at(side * (x + wave * (x > 30)), y, z + lower * t + off) for x, y, t in line], [5, 4.6, 4.4, 4.4, 4.6, 4.8, 4.8, 4.6, 4.2], 2))
        front.append((high, z + lower))
    ribs = union(*ribs, k=3.5)
    # the breastbone: broad at the neck, then a narrow blade that ends in a point
    blade = [hull([at(x, y + dy, z) for (y, z), wide in ((front[a], w0), (front[b], w1)) for x in (-wide, wide) for dy in (-4, 5)]) for a, b, w0, w1 in ((0, 1, 24, 14), (1, 3, 13, 11), (3, 5, 11, 15), (5, 6, 14, 4))]
    spine = []
    for k in range(-1, 11):
        z = (k - 4) * 25 - 2
        spine += [ellipsoid((13, 11, 12), at(0, 17, z)), chain([at(0, 12, z), at(0, 3, z + 9)], [6, 3.6], 2), chain([at(-20, 15, z + 3), at(0, 18, z), at(20, 15, z + 3)], [4, 6.4, 4], 2)]
    cage = union(ribs, *([union(*blade, k=3)] if breastbone else []), union(*spine, k=3), k=4)
    cage.haste = 2
    return cage


def ribcage():
    """A chest with some of its ribs broken off."""
    cage = chest(30, {(2, 1): .62, (4, -1): .8, (5, 1): .5, (6, -1): .9, (7, -1): .62, (7, 1): .7, (8, -1): .46, (8, 1): .5})
    shards = union(long_bone((-128, 6, 46), (-96, 5, 74), 6, 2), chain([(-60, 5, 118), (-34, 8, 126), (-12, 5, 122)], [5, 5, 3.4], 2), chain([(108, 5, 78), (128, 9, 60), (132, 5, 40)], [5, 5, 3.4], 2))
    shards.haste = 2
    return None, [moved((f, DRYBONE, bleached, DRY), (0, 0, 0), .86) for f in (cage, shards)]


def alien_skull():
    """The skull of one of the aliens: a rough dome with three points on top, and a mask of a face with slanting eyes that run into the nose."""
    s = Side(8, 11, 21.5)
    at = lambda *q: tuple(s.at(*q))
    dome = union(s.ball(11.4, 9.6, 8.8, 7.4, 8.6, -2.4), s.ball(11, 14.6, 7.6, 6, 6.4, 1), k=20)
    points = union(*[chain([at(x, 7, z), at(x + lean * .6, 3.6, z + .3), at(x + lean, top, z)], [21, 14, 4.5], 6) for x, lean, top, z in ((5.6, -.6, 1.8, 2), (9.8, .2, -.2, 3), (15.4, .9, .8, 1.6))])
    dome = bump(union(dome, points, k=12), lambda p: 5 * (noise(p * .06, 95) - .5) + 3 * (noise(p * .15, 96) - .5))
    brows = union(*[chain([at(*q) for q in line], [7, 11, 11, 9], 6) for line in (((2.6, 11.4, 2.6), (5.4, 12.6, 5.6), (8.0, 13.8, 7), (10, 14.8, 7.4)), ((19, 10.6, 2.2), (16, 11.8, 5.4), (13, 13.2, 7), (10.8, 14.8, 7.4)))])
    cheeks = hull([s.at(*q) for q in (
        (2.6, 12.6, 3.4), (2.6, 16, 5), (3.4, 20, 5), (6, 21, 6.4), (8, 20.8, 7.6), (9.6, 14, 7.6), (18.8, 12, 3), (18.6, 15.6, 4.8), (17.8, 20, 4.6), (15, 21, 6.2), (12.4, 20.8, 7.6),
        (2.8, 13, -4), (4, 20, -4), (18.6, 12.4, -4), (17.4, 20, -4))])
    nose = chain([at(10.4, 14.6, 7.6), at(10.2, 16.6, 8.6), at(9.8, 18, 8.4)], [7, 6, 4], 3)
    skull = union(dome, brows, cheeks, k=7)
    eyes = union(*[hull([s.at(x, y, z) for x, y in ring for z in (2.6, 15)]) for ring in (((3.0, 13.0), (3.8, 16.6), (8.0, 19.4), (9.8, 17.8), (8.8, 15.4)), ((17.8, 12.4), (16.8, 16), (12.4, 19), (10.8, 17.6), (12, 15)))])
    pit = hull([s.at(x, y, z) for x, y in ((8.6, 17.4), (11.6, 17.4), (10.6, 21), (8.2, 21)) for z in (4.4, 15)])
    skull = union(cut(skull, eyes, pit, k=3), nose, k=3)
    teeth = union(*[chain([at(x, 19.6, z), at(x + d, 21.9, z + .3)], [7.5, 2.4], 2) for x, z, d in ((5.2, 5.4, .2), (7.2, 6.6, .1), (12.2, 6.8, 0), (14.2, 6, -.2), (16.2, 5, -.3))])
    whole = union(skull, teeth, k=4)
    flat = lambda p: np.maximum(whole(p), -p[:, 1] - 2)
    flat.bounds = _bounds(whole)

    def face(p, n, ao, edge):
        """Bleached, and black inside its eyes and nose."""
        return bleached(p, n, ao, edge) * (1 - smooth(5, 1, np.minimum(eyes(p), pit(p))) * (nose(p) > 3))
    squat = A([1, .84, 1])   # seen a little from above, so the back of the dome adds to its height
    low = lambda p: flat(p / squat) * .84
    low.bounds = tuple(b * squat for b in _bounds(flat))
    return s, [(low, DRYBONE, lambda p, *a: face(p / squat, *a), DRY)]


# ---- the sewage levels ----

PLASTER = ramp((20, 19, 13), (74, 70, 52), (122, 117, 88), (178, 170, 130), (224, 218, 188))
LIME = ramp((0, 26, 0), (28, 36, 0), (84, 98, 0), (152, 194, 0), (222, 216, 178))
EMERALD = ramp((0, 10, 0), (0, 40, 0), (0, 92, 6), (0, 150, 10), (0, 222, 10))
SPECKLED = ramp((20, 19, 20), (66, 62, 62), (116, 110, 108), (170, 158, 154), (222, 214, 208))
SHALE = ramp((8, 8, 9), (24, 22, 22), (42, 40, 36), (70, 66, 56), (128, 122, 108))
CARAPACE = ramp((16, 6, 4), (72, 34, 22), (138, 74, 50), (206, 122, 90), (250, 200, 170))
GREEN_LIGHT, LAY_GREEN, GREENS = inks(LIME, EMERALD)
BIG_SHELL = [(16.8, 4.4), (17.8, 5.4), (17.6, 7), (16.6, 10), (15.4, 12), (14.6, 13.6)]
LONG_SHELL = [(16, 4.4), (16.9, 5.6), (16.4, 8), (14.6, 13), (12.6, 18), (11.0, 23), (10, 27.4), (9.6, 28.4)]


def plaster(p, n, ao, edge):
    """Pale, pitted stone with streaks running down it."""
    a = np.stack([p[:, 0], p[:, 1] * .16, p[:, 2]], 1)
    return (.68 + .60 * (noise(a * .055, 101) - .5) + .16 * (noise(p * .11, 102) - .5) + .25 * np.clip(edge - .5, 0, 1)) * (.2 + .8 * ao)


def turned(s, x, p, count):
    """Around the lamp in pixels, counted from the nearest of so many windows, and the row."""
    column, row, deep = s.pixels(p)
    a, share = np.arctan2(column - x, deep), 2 * np.pi / count
    return ((a + share / 2) % share - share / 2) * np.hypot(column - x, deep), row


def egg(u, y, outline, soft=.7):
    """How far inside a light: outline is (row, half width)."""
    wide = np.interp(y, [q[0] for q in outline], [q[1] for q in outline], left=0, right=0)
    return smooth(soft, -soft, np.abs(u) - wide) * (wide > 0)


def green_lamp():
    """A stone cone under the ceiling with a drum of green glass in it; a light shaped like an egg shows on each side."""
    s = Side(8, 18, 5)
    shell = rough(lathe(s, 18, curve(BIG_SHELL)), 5, .03, 103)
    foot = rough(lathe(s, 18, curve([(12.6, 31.8), (13, 33), (11.6, 35.4), (8.6, 37.6), (4, 38.8), (.5, 39)])), 4, .03, 104)
    glass = lathe(s, 18, [(14, 12), (14, 31.6), (13.2, 32.6)])

    def shine(p, n, ao, edge):
        u, y = turned(s, 18, p, 4)
        light = egg(u, y, ((14.4, .6), (15.4, 1.9), (17, 3), (19, 4.1), (21, 5), (24, 5.9), (26, 6.1), (28.5, 5.8), (31.8, 5)))
        core = egg(u, y, ((20.6, .4), (21.4, 1.2), (23.5, 1.9), (25.6, 1.4), (27, .4)))
        dark = np.where(np.abs(u) > 8.6, .02, .25)
        ring = LAY_GREEN(1, .42 + .4 * smooth(5, 1.5, np.abs(u)))
        return np.where((y < 17.4) & (light < .5), ring, LAY_GREEN(0, dark + (.74 - dark) * light + .24 * core))
    return s, [(shell, PLASTER, plaster, dict(gloss=.2, relief=.5, grain=.2)),
               (foot, PLASTER, lambda *a: plaster(*a) - .12, dict(gloss=.2, relief=.5, grain=.2)),
               (glass, GREEN_LIGHT, shine, dict(inks=GREENS, gloss=.7, glow=lambda v: .34 * smooth(.12, .4, v), relief=0, grain=0))]


def green_lamp_broken():
    """The cone with splinters of glass left in it, and the foot hanging on its bare rod."""
    s = Side(8, 18, 5)
    shell = rough(lathe(s, 18, curve(BIG_SHELL)), 5, .03, 103)
    foot = rough(lathe(s, 18.6, curve([(11.6, 32), (11.8, 33.4), (10.4, 35.6), (8, 37.8), (4, 39.4), (.5, 39.8)])), 4, .03, 104)
    ring = lambda x, wide, top, low: cut(lathe(s, x, [(wide, top), (wide, low)]), lathe(s, x, [(wide - 1.3, top - 2), (wide - 1.3, low + 2)]))
    above, below = cut(ring(18, 13.9, 12, 21), ragged(s, 17.4, 2.6, .03, 8), k=.3), ring(18.6, 11.2, 25, 33.4)
    low = both(below, ragged(s, 30.2, 4.4, .035, 12))
    above.haste = low.haste = 2
    rod = lathe(s, 18.4, [(1.3, 12), (1.2, 20), (1.6, 20.5), (1.6, 21.5), (1.1, 22), (1.1, 32.4)])
    return s, [(shell, PLASTER, lambda *a: plaster(*a) - .16, dict(gloss=.15, relief=.6, grain=.25)),
               (foot, PLASTER, lambda *a: plaster(*a) - .12, dict(gloss=.2, relief=.5, grain=.2)),
               (above, EMERALD, lambda p, n, ao, edge: .30 + .5 * noise(p * .02, 105), dict(gloss=.7, relief=0, grain=0)),
               (low, OLIVE, lambda p, n, ao, edge: .15 + .4 * noise(p * .02, 106), dict(gloss=.7, relief=0, grain=0)),
               (rod, PLASTER, kit.level(kit.metal, .05, .8), dict(gloss=.5, relief=0, grain=.1))]


def long_green_lamp():
    """A tall stone cone that ends in a pointed bulb of green glass."""
    s = Side(8, 16.8, 5)
    shell = rough(lathe(s, 16.8, curve(LONG_SHELL)), 4, .03, 107)
    glass = lathe(s, 16.8, curve([(8.9, 27.6), (9, 30), (8.8, 34), (7.8, 39), (6.2, 43.4), (4.2, 46.6), (2, 48.6), (.4, 49)]))

    def shine(p, n, ao, edge):
        u, y = turned(s, 16.8, p, 3)
        light = egg(u, y, ((28.6, 5.6), (32.5, 5.4), (35.5, 4), (38.8, 1.8)))
        core = egg(u, y, ((29.6, .9), (33, 1.2), (35.8, .5)))
        stem = egg(u, y, ((38.6, 1.9), (43, 1.8), (47.6, 1.6)))
        v = LAY_GREEN(0, .22 + .52 * light + .24 * core)
        return np.where((stem > .5) & (light < .5) | (y < 28.4) & (np.abs(u) < 3.4), LAY_GREEN(1, .95), v)
    return s, [(shell, PLASTER, lambda *a: .16 + plaster(*a), dict(gloss=.2, relief=.45, grain=.2)),
               (glass, GREEN_LIGHT, shine, dict(inks=GREENS, gloss=.7, glow=lambda v: .34 * smooth(.12, .4, v), relief=0, grain=0))]


def long_green_lamp_broken():
    """The tall cone torn open and burnt, with its wires hanging out."""
    s = Side(8, 17, 5)
    hole = union(s.ball(20.4, 21, 6.4, 7.2, 9, 9), s.ball(24, 27, 7, 5, 9, 5), k=16)
    shell = cut(lathe(s, 17, curve(LONG_SHELL)), lathe(s, 17, [(14, 8), (12.4, 13), (10.4, 18), (8.8, 23), (7.8, 30)]), k=1)
    shell = rough(cut(shell, rough(hole, 18, .03, 108), ragged(s, 27.4, 2.4, .03, 109), k=1), 4, .03, 107)
    shell.haste = 2

    def burnt(p, n, ao, edge):
        x, _, z = s.pixels(p)
        inward = n[:, 0] * (x - 17) + n[:, 2] * z < 0
        return np.where(inward, .03, plaster(p, n, ao, edge) * (.08 + .92 * smooth(6, 78, hole(p) + 60 * (noise(p * .03, 119) - .5))))
    wire = lambda *q: (lambda way: chain(way, [6] * len(way), 2))([tuple(s.at(*v)) for v in curve(q, 4)])
    red = union(wire((15.4, 12, 4), (15.4, 19, 7), (16.2, 24, 9), (16.8, 28, 8.6), (18.6, 31, 7.6)), wire((13.4, 19, 9.8), (15, 22, 10.6), (15.4, 27, 9), (13.6, 28, 7)))
    yellow = wire((20.4, 12, 3), (21.8, 18, 6), (21.6, 22, 7.4), (20, 25.6, 8))
    return s, [(shell, PLASTER, burnt, dict(gloss=.12, relief=.6, grain=.3)),
               (red, BLOOD, lambda p, n, ao, edge: .95 - .2 * noise(p * .05, 110), dict(gloss=.5, relief=0, grain=0)),
               (yellow, ICHOR, lambda p, n, ao, edge: .62 - .2 * noise(p * .05, 111), dict(gloss=.5, relief=0, grain=0))]


def antenna(k):
    """A stump of speckled stone with four dark blades on it, each drawn out to a long point. k: its size beside the big one."""
    s = Side(8 * k, 19, 98)
    ring = lambda row, left, right, deep: [s.at((left + right) / 2 + (right - left) / 2 * np.cos(a), row, deep * np.sin(a)) for a in np.arange(8) * np.pi / 4 + .3]
    rings = [ring(*q) for q in ((30, 15, 26, 5), (46, 12, 26, 6.4), (62, 8, 25, 8), (78, 5, 26.5, 10), (98, 1.6, 41, 15))]
    trunk = rough(union(*[hull(a + b) for a, b in zip(rings, rings[1:])], k=10 * k), 12 * k, .02 / k, 112)

    def blade(left, tip, low, deep):
        """A leaf that tilts down to its point, thick in the middle underneath."""
        (x0, y0), (x1, y1), (x2, x3, y2) = left, tip, low
        rim = [(x0, y0, 0), (x1, y1, 0)] + [(x0 + (x1 - x0) * u, y0 + (y1 - y0) * u ** 1.3, side * deep * w) for u, w in ((.08, .62), (.22, 1), (.42, .66)) for side in (-1, 1)]
        return hull([s.at(*q) for q in rim + [(x2, y2 - 2, 4), (x2, y2 - 2, -4), (x3, y2 - 3, 4), (x3, y2 - 3, -4)]])
    blades = [blade((8, 1), (66, 14.4), (19, 27, 21), 11), blade((7, 17.4), (49, 29.8), (19, 26, 34), 9.5),
              blade((3.4, 36), (37.6, 42.4), (15, 25, 50), 8.6), blade((1, 54), (30, 57.6), (10, 22, 64), 8.6)]
    blades = rough(union(*blades), 5 * k, .03 / k, 113)
    blades.haste = 2
    def speckled(p, n, ao, edge):
        q = p / k
        q = np.stack([q[:, 0], q[:, 1] * .36, q[:, 2]], 1)
        grain = noise(q * .085, 118) - .5
        return (.46 + 1.5 * grain + .3 * (noise(p / k * .012, 45) - .5)) * (.2 + .8 * ao)
    slate = lambda p, n, ao, edge: (.36 + .50 * (noise(p * .12 / k, 114) - .5) + .40 * np.clip(n[:, 1], 0, 1) + .7 * np.clip(edge - .55, 0, 1)) * (.3 + .7 * ao)
    return s, [(trunk, SPECKLED, speckled, dict(gloss=.15, relief=.7, grain=.35)), (blades, SHALE, slate, dict(gloss=.25, relief=.5, grain=.3))]


def junk():
    """What the sewage left behind: a dead crawler full of spines, or a torn-off claw. The level picks one for each spot."""
    flat = 1.15
    at = lambda x, row, lift=0.0: ((x - 14) * 8, max(lift, 1), (row - 12) * 8 * flat)
    line = ((6, 11, 2.6), (10.4, 13.6, 3.6), (13.4, 10.4, 3.2), (15.6, 7.2, 3.0), (18.6, 5.2, 3.0), (21.6, 5.8, 2.7), (24.4, 7.6, 2.0))
    dense = curve([(x, row, w * .74) for x, row, w in line], 2)
    body = union(*[ellipsoid((w * 8 * .7, w * 8 * .9, w * 8 * .9), at(x, row, w * 8 * .7)) for x, row, w in dense], k=1.5)
    thorns = []
    for (x, row, up), root in (((8, 3, 5), 3), ((3, 7.4, 4), 0), ((.6, 13.6, 2), 0), ((8.4, 21, 2), 1), ((12.6, 19, 2), 1), ((12.4, 0, 5), 3), ((17, 1, 6), 4), ((22.4, 0, 5), 5),
                               ((18.4, 12.4, 1), 4), ((21.4, 13, 1), 5), ((25.4, 13, 1), 6), ((28.8, 7, 2), 6), ((9, 9, 10), 1), ((15.6, 5, 10), 3), ((21, 4, 10), 5)):
        x0, row0, w = line[root]
        thorns.append(chain([at(x0, row0, w * 6), at((x0 + x) / 2, (row0 + row) / 2, up * 4 + w * 4), at(x, row, up * 6)], [7, 4.4, 1.6], 2))
    crawler = union(body, *thorns, k=3)
    claw = lambda x, row, lift=0.0: ((x - 12) * 8, max(lift, 1), (row - 10) * 8 * flat)
    palm = hull([claw(*q) for q in ((18.6, 9.4, 14), (17.6, 12.6, 8), (13, 6.4, 22), (10.6, 5.6, 14), (13.6, 15.4, 12), (9.6, 15, 14), (15.6, 9, 34), (12, 12.4, 32), (11, 8, 26), (18, 11, 2), (12, 15, 2), (12, 6, 2))])
    fingers = [chain([claw(*q) for q in points], [10, 9, 7, 2.4], 3) for points in (
        ((13.4, 7, 22), (11.4, 3.4, 26), (10, 1.4, 14), (8, .2, 3)), ((11.4, 7, 24), (7.6, 4.2, 36), (4.4, 2.4, 22), (1.2, 1, 3)),
        ((11, 10.4, 26), (6.6, 10, 40), (3, 8.8, 24), (0, 7.4, 3)), ((11, 14.6, 20), (7.6, 16.4, 32), (4, 17.2, 18), (1, 17.8, 3)))]
    hand = union(rough(palm, 6, .04, 115), *fingers, k=6)
    crawler.haste = hand.haste = 2

    def chitin(p, n, ao, edge):
        return (.40 + .44 * (noise(p * .035, 116) - .5) + .24 * (noise(p * .12, 117) - .5) + .26 * n[:, 1] + .3 * np.clip(edge - .5, 0, 1)) * (.1 + .9 * ao)


    def ringed(p, n, ao, edge):
        """Bright on the back of each ring, black between them; the spines are dark."""
        out = smooth(0, 10, body(p) + 2)
        v = (1.15 * chitin(p, n, ao, edge) + .55 * np.clip(n[:, 1], 0, 1) ** 2 - .34) * smooth(.25, .85, ao)
        return v * (1 - .72 * out) + .04
    how = dict(gloss=.4, relief=.5, grain=.2)
    return None, [(crawler, CARAPACE, ringed, how, "JunkA"), (hand, CARAPACE, lambda *a: chitin(*a) - .06, how, "JunkB")]


GRUBBY = ramp((14, 8, 5), (62, 54, 38), (112, 104, 76), (160, 150, 114), (206, 198, 164))
HUSK = ramp((10, 10, 8), (44, 43, 34), (84, 82, 64), (124, 120, 94), (168, 162, 132))
SLIME = ramp((16, 18, 0), (44, 54, 0), (82, 104, 0), (124, 150, 4), (190, 200, 60))
MEAT = ramp((16, 0, 0), (66, 4, 4), (122, 16, 12), (170, 52, 40), (214, 128, 108))
LEATHER = ramp((3, 3, 3), (12, 12, 12), (26, 26, 26), (48, 48, 48), (90, 90, 88))


def grubby(p, n, ao, edge):
    """Old bone with dirt in its hollows and on its underside."""
    dirt = smooth(.48, .72, noise(p * .035, 121)) * .22 + .16 * np.clip(-n[:, 1], 0, 1)
    return (.13 + bleached(p, n, ao, edge) - dirt) * (.3 + .7 * ao)


def human_skull(jaw=False):
    """A skull that looks along +z, about 105 long, with its middle at 0."""
    dome = union(ellipsoid((38, 39, 48), (0, 15, -12)), ellipsoid((33, 30, 30), (0, 14, 14)), k=14)
    brow = chain([(-29, 2, 24), (-14, 6, 37), (0, 3, 38), (14, 6, 37), (29, 2, 24)], [6, 6.5, 5, 6.5, 6], 5)
    cheeks = [chain([(k * 12, -22, 33), (k * 27, -17, 27), (k * 35, -10, 12), (k * 36, -6, -8)], [8, 7.5, 5, 4], 4) for k in (-1, 1)]
    face = union(ellipsoid((18, 24, 19), (0, -14, 20)), ellipsoid((17, 11, 16), (0, -33, 21)), k=10)
    head = union(dome, brow, *cheeks, face, k=6)
    sockets = [ellipsoid((11.5, 10, 17), (k * 15, -5, 37)) for k in (-1, 1)]
    nose = union(ellipsoid((3.6, 6, 14), (-3.2, -20, 40)), ellipsoid((3.6, 6, 14), (3.2, -20, 40)), ellipsoid((3, 7, 14), (0, -14, 42)), k=2)
    temples = [ellipsoid((7, 17, 17), (k * 40, 0, 10)) for k in (-1, 1)]
    head = cut(head, *sockets, nose, *temples, k=3)
    arc = lambda a, wide, deep: (wide * np.sin(a), 5 + deep * np.cos(a))
    teeth = [ellipsoid((3.5, 6.4, 3.5), (arc(a, 16, 31)[0], -44, arc(a, 16, 31)[1])) for a in np.linspace(-1.25, 1.25, 10)]
    head = union(head, *teeth, k=1.5)
    if jaw:
        head = union(head, place(jawbone(), at=(0, -48, 6)), k=1)
    black = union(*sockets, nose, k=1)
    black = lambda p, f=black: f(p)

    def surface(p, n, ao, edge):
        return grubby(p, n, ao, edge) * (1 - .93 * smooth(3.5, .5, black(p)))
    return head, surface


def jawbone():
    """A lower jaw: a bow with the chin at +z, a branch up at each end, and most of its teeth."""
    bow = chain([(-30, 0, -34), (-28, -6, -10), (-18, -9, 14), (-7, -9, 25), (7, -9, 25), (18, -9, 14), (28, -6, -10), (30, 0, -34)], [6, 7, 7, 7.5, 7.5, 7, 7, 6], 4)
    arms = [union(place(ellipsoid((5, 23, 12)), at=(k * 31, 10, -37), rx=-24), chain([(k * 31, 22, -46), (k * 31, 31, -50)], [5.4, 6], 2), k=4) for k in (-1, 1)]
    hooks = [chain([(k * 31, 16, -32), (k * 31, 29, -31)], [5, 2.6], 3) for k in (-1, 1)]
    teeth = [ellipsoid((4.3, 8.5, 4.3), (18 * np.sin(a), 1, 1 + 24 * np.cos(a))) for a in np.linspace(-1.35, 1.35, 9) if abs(a - .34) > .1]
    return union(bow, *arms, *hooks, *teeth, k=1.6)


def sewage_bones():
    """A skull with scattered bones, four bones of arms and legs, or a jaw. The level picks one for each spot."""
    on = lambda frame, x, y, up=10.0: tuple(ground(13, x, y, 24, frame) * [1, 1, .8] + [0, up, 0])
    skull, painted = human_skull()
    skull.haste = 2
    out = [moved((skull, GRUBBY, painted, DRY, "BonesA"), on(0, 33, 8, 47), 1.12, turn(yaw=26) @ turn(roll=-26) @ turn(pitch=-22))]
    knuckle = lambda x, y, k: union(ellipsoid((13 * k, 11 * k, 12 * k), on(0, x, y, 11)), chain([on(0, x - 2.2, y - 1, 9), on(0, x, y, 12), on(0, x + 2.2, y + .4, 9)], [4 * k, 6 * k, 4 * k], 2), k=3)
    loose = union(knuckle(3.4, 7.4, 1.1), knuckle(9.8, 7.6, 1.2), knuckle(17.6, 13.4, 1), long_bone(on(0, 1.6, 14), on(0, 11, 11.6), 8, 2), long_bone(on(0, 15, 6), on(0, 20.6, 5.4), 7, 2),
                  long_bone(on(0, 14, 10.4), on(0, 22, 10), 6, 2), long_bone(on(0, 23.4, 13), on(0, 27.6, 12.4), 5, 2), long_bone(on(0, 30, 17), on(0, 34.4, 16.4), 5, 2))
    limbs = union(*[long_bone(on(2, *a), on(2, *b), w, 3, k) for k, (a, b, w) in enumerate((((8.4, 2.6), (20.4, 6), 10), ((3.6, 9.6), (14.4, 7.6), 11), ((14.6, 12), (27, 10.6), 9), ((26.6, 5.4), (36.6, 8.8), 11)))])
    loose.haste = limbs.haste = 2
    jaw = jawbone()
    jaw.haste = 2
    return None, [*out, (loose, GRUBBY, grubby, DRY, "BonesA"), (limbs, GRUBBY, grubby, DRY, "BonesB"),
                  moved((jaw, GRUBBY, grubby, DRY, "BonesC"), on(4, 9.5, 5, 17), 1.3, turn(yaw=62) @ turn(roll=6))]


def big_bones():
    """A chest torn open, or a whole skeleton on its back. The level picks one for each spot."""
    left = {(k, side): v for k, (a, b) in enumerate(((.5, .56), (.7, .62), (.80, .86), (.92, .66), (.66, .94), (.95, .84), (.60, .9), (.84, .5), (.46, .66))) for side, v in ((-1, a), (1, b))}
    cage = chest(0, left, breastbone=False)
    torn = lambda p: .8 * cage(p * np.stack([1 / (1 + .0042 * np.clip(p[:, 1] - 20, 0, 200)), np.ones(len(p)), np.ones(len(p))], 1).astype(np.float32))  # the ribs spread as they rise
    low, high = _bounds(cage)
    torn.bounds, torn.haste = (low * A([1.6, 1, 1]), high * A([1.6, 1, 1])), 2
    mud = rough(union(*[ellipsoid(size, spot) for size, spot in (((62, 22, 40), (0, 6, -46)), ((70, 24, 48), (4, 6, 10)), ((52, 18, 40), (-6, 5, 62)))], k=20), 14, .04, 122)
    lie = turn(yaw=24)
    whole = chest(-78, {(3, 1): .7, (6, -1): .6, (7, -1): .62, (7, 1): .7, (8, -1): .46, (8, 1): .5})
    skull, painted = human_skull(jaw=True)
    skull.haste = 2
    hips = union(*[chain([(118, 14, -6), (134, 24, k * 30 - 6), (146, 30, k * 44 - 4), (160, 14, k * 34), (168, 8, k * 12)], [10, 11, 10, 9, 7], 5) for k in (-1, 1)], ellipsoid((22, 13, 17), (128, 13, -4)), k=5)
    limbs = union(long_bone((84, 40, 58), (164, 9, 96), 8, 3, 1), long_bone((168, 9, 98), (128, 8, 142), 6, 3, 2), long_bone((-70, 12, 78), (-4, 9, 118), 8, 3, 2),
                  chain([(122, 6, 146), (112, 6, 156), (104, 4, 158)], [5, 4, 3], 2), chain([(124, 6, 148), (118, 6, 162), (112, 4, 170)], [5, 4, 3], 2))
    hips.haste = limbs.haste = 2
    corpse = [moved((whole, GRUBBY, grubby, DRY), (-8, 0, 0), .74),
              moved((skull, GRUBBY, painted, DRY), (-148, 42, 14), .86, turn(yaw=24) @ turn(pitch=-42) @ turn(roll=16)),
              (hips, GRUBBY, grubby, DRY), (limbs, GRUBBY, grubby, DRY)]
    return None, [(*moved((torn, GRUBBY, grubby, DRY), (0, 0, 0), 1.12, lie), "ChestA"),
                  (*moved((mud, CHAR, lambda *a: .8 * weather(*a), dict(gloss=.2, relief=.7, grain=.3)), (0, 0, 0), 1, lie), "ChestA"),
                  *[(*moved(p, (4, 0, 0), .86), "ChestB") for p in corpse]]


def sewage_blood():
    pools = [spill(15, 2 * k, collection=24, high=2.6, splashes=n) for k, n in enumerate((9, 8, 5))]
    return None, [(pool, BLOOD, bloody(pool), FRESH, f"Pool{k}") for k, pool in enumerate(pools)]


def crew_pieces():
    """What is left of a crewman: a boot, slit open, with the stump still in it, or a helmet in a smear of blood. The level picks one."""
    from people import Figure
    who = Figure()
    ankle = A(who.human.joint["FootL"], float)
    thin = who.boots()
    low, high = _bounds(thin)
    whole = lambda p: thin(p) - 7 * smooth(20, 90, p[:, 1])
    x, z = ankle[0], ankle[2]
    slit = tube([(x - 36, 46, z - 8), (x - 36, 100, z - 14), (x - 42, 150, z - 10), (x - 44, 220, z - 8)], [8, 13, 15, 22], 4)
    slit = bump(slit, lambda p: 5 * (noise(p * .08, 133) - .5))
    boot = cut(both(whole, lambda p: 1 - p[:, 0]), slit, lambda p: 170 + 26 * (noise(p * .06, 134) - .5) - p[:, 1], k=2)
    boot.bounds = (A([0, low[1], low[2] - 8]), high + 8)
    boot.haste = 2
    pivot = (x, 0, z)
    drips = lambda p: smooth(.50, .60, noise(p * [.06, .012, .06], 135)) * smooth(60, 170, p[:, 1])
    hide, lay, lies = inks(LEATHER, MEAT)

    def black(p, n, ao, edge):
        plain = (.34 + .3 * (noise(p * .03, 123) - .5) + .5 * np.clip(edge - .5, 0, 1) + .18 * n[:, 1]) * (.2 + .8 * ao)
        near = np.maximum(smooth(9, 2, slit(p)), drips(p))
        return np.where(near > .5, lay(1, .42 + .2 * n[:, 1]), lay(0, plain))
    shoe = dict(gloss=.45, relief=.3, grain=.15, inks=lies)
    stump = rough(union(chain([(x + 8, 90, z - 6), (x + 4, 140, z - 6), (x + 2, 182, z - 6)], [22, 25, 25], 4), ellipsoid((15, 16, 17), (x + 2, 198, z - 6)), k=10), 10, .06, 124)
    stump.haste = 2
    bones = union(long_bone((x - 5, 160, z - 2), (x - 9, 232, z - 2), 9, 2), chain([(x + 12, 160, z - 12), (x + 15, 214, z - 12)], [6, 4], 2))
    bones.haste = 2
    flesh = lambda p, n, ao, edge: (.44 + .7 * (noise(p * .05, 125) - .5) + .2 * n[:, 1]) * (.3 + .7 * ao)
    raw = dict(gloss=.75, relief=.5, grain=.1)
    leg = [(boot, hide, black, shoe), (stump, MEAT, flesh, raw), (bones, GRUBBY, lambda *a: .15 + bleached(*a), DRY)]
    out = [(*moved(p, (-2, 0, -8), .80, turn(yaw=64), pivot), "CrewA") for p in leg]

    # the helmet, open side down to the left
    round_ = cut(ellipsoid((58, 54, 66), (0, 44, 0)), lambda p: p[:, 1] - 10, k=3)
    visor = place(box((44, 20, 30), r=10), at=(0, 36, 60), rx=-8)
    ridge = tube([(0, 40, 66), (0, 92, 34), (0, 101, 0), (0, 90, -40), (0, 50, -68)], [4, 6, 7, 6, 4], 4)
    rim = tube([(58 * np.cos(a), 14 + 5 * np.sin(a) ** 2, 65 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 13)], [6] * 13, 3)
    ears = [ellipsoid((9, 20, 20), (k * 57, 36, -4)) for k in (-1, 1)]
    helmet = cut(union(round_, ridge, rim, *ears, k=4), cut(visor, ellipsoid((49, 46, 57), (0, 44, 0))), ellipsoid((50, 47, 58), (0, 40, 0)), k=2)
    helmet.haste = 2
    glass = both(ellipsoid((52, 48, 60), (0, 43, 0)), box((46, 24, 60), (0, 36, 50)))
    straps = union(chain([(-54, 14, 10), (-66, 6, 22), (-76, 4, 40)], [5, 4.5, 4], 3), chain([(54, 14, 6), (62, 5, 24), (56, 4, 46)], [5, 4.5, 4], 3))
    tilt = turn(yaw=28) @ turn(roll=9)
    dull = lambda *a: lay(0, .9 * (.30 + .3 * (noise(a[0] * .03, 136) - .5) + .6 * np.clip(a[3] - .5, 0, 1) + .2 * a[1][:, 1]) * (.2 + .8 * a[2]))
    out += [(*moved(p, (-4, 2, -8), .84, tilt), "CrewB") for p in ((helmet, hide, dull, shoe), (straps, hide, dull, shoe), (glass, PITCH, lambda p, n, ao, edge: np.full(len(p), .05), dict(gloss=.8, relief=0, grain=0)))]
    a = spill(14, 0, reddish, collection=24, high=3, fill=7, splashes=30, below=18)
    b = spill(14, 2, None, collection=24, high=3, fill=5, splashes=26)
    return None, [(a, BLOOD, bloody(a), FRESH, "CrewA"), (b, BLOOD, bloody(b), FRESH, "CrewB"), *out]


CHITIN = ramp((4, 12, 8), (18, 42, 26), (38, 78, 48), (72, 118, 80), (130, 168, 132))


def pfhor_pieces():
    """What is left of a fighter: a torn breastplate with the flesh still in it, or a head with one arm up in the air and a leg."""
    wet = dict(gloss=.6, relief=.4, grain=.12)
    plate = dict(gloss=.5, relief=.3, grain=.12)
    skin = lambda p, n, ao, edge: (.48 + .5 * (noise(p * .03, 126) - .5) + .2 * n[:, 1]) * (.2 + .8 * ao)
    shell = lambda p, n, ao, edge: (.42 + .4 * (noise(p * .025, 127) - .5) + .6 * np.clip(edge - .5, 0, 1) + .16 * n[:, 1]) * (.2 + .8 * ao)
    gore = lambda p, n, ao, edge: (.42 + 1.1 * (noise(p * .045, 128) - .5) + .24 * n[:, 1]) * (.2 + .8 * ao)

    def at(x, y, z=0.0):
        """Where a pixel of the second picture is, this far in front of its middle."""
        near = 1 - z / 760  # nearer things look bigger
        return A([(x - 47) * 8 * near, max((33 - y) * 8 * near + z / 1.9, 4), z], float)
    limb = lambda spots, radii, k=4: tube([at(*q) for q in spots], radii, k)
    out = []

    # the head: a black hood torn open over a bony face with three eyes, tilted onto its jaw
    face = union(ellipsoid((62, 58, 52), (0, 16, 0)), ellipsoid((44, 40, 40), (0, -36, 14)), chain([(-54, 14, 24), (-26, 34, 48), (0, 27, 53), (26, 34, 48), (54, 14, 24)], [10, 11, 9, 11, 10], 6),
                 *[chain([(k * 54, 2, 20), (k * 42, -20, 34), (k * 24, -32, 42)], [11, 11, 8], 6) for k in (-1, 1)], k=12)
    holes = [ellipsoid((19, 17, 26), (k * 25, 5, 52)) for k in (-1, 1)] + [ellipsoid((11, 10, 22), (0, 45, 52)), ellipsoid((7, 12, 20), (0, -20, 56))]
    mouth = ellipsoid((30, 8, 30), (0, -52, 46))
    face = cut(face, *holes, mouth, k=4)
    fangs = [cone((x, -43, 48 - .016 * x * x), (x * .96, -58, 51 - .016 * x * x), 5, 2.6) for x in np.linspace(-26, 26, 7)] + [cone((x, -63, 44 - .016 * x * x), (x, -51, 48 - .016 * x * x), 5, 2.4) for x in np.linspace(-21, 21, 6)]
    face = union(face, *fangs, k=2)
    face.haste = 2
    dark = union(*holes, mouth, k=1)
    bony = lambda p, n, ao, edge: (.12 + skin(p, n, ao, edge)) * (1 - .9 * smooth(5, .5, dark(p)))
    hood = cut(ellipsoid((80, 78, 82), (0, 40, -22)), ellipsoid((68, 66, 74), (0, 34, -16)), k=3)
    open_ = lambda p: -(p[:, 2] * .8 - p[:, 1] * .62 + 20 + 26 * (noise(p * .045, 137) - .5))
    hood = cut(hood, open_, k=3)
    hood.haste = 2
    nod = turn(yaw=-8) @ turn(roll=-20) @ turn(pitch=8)
    head_at = tuple(at(50.6, 34.4, 74))
    out += [(*moved(p, head_at, .84, nod), "PartB") for p in ((face, HUSK, bony, wet), (hood, PITCH, lambda *a: .62 * shell(*a), plate))]

    # what the head lies against: shoulders, chest and the torn back
    trunk = rough(union(ellipsoid((92, 62, 70), at(47, 27, -30)), ellipsoid((60, 44, 50), at(40, 31, -6)), ellipsoid((58, 54, 46), at(55, 23, -44)), k=26), 12, .03, 138)
    ribs = union(limb([(41.6, 23, 10), (42.6, 19.6, 2), (45.6, 16, -16)], [5, 7, 4], 3), limb([(38.4, 20, 0), (41, 17, -8), (44.6, 15.4, -22)], [4, 6, 4], 3), limb([(45, 23, 4), (46.4, 19.4, -4), (48.4, 17, -18)], [4, 6, 4], 3))
    ribs.haste = 2
    out += [(trunk, PITCH, shell, plate, "PartB"), (ribs, GRUBBY, bleached, DRY, "PartB")]

    # the arm on the left, in its bracer, bent up over the floor
    green = union(limb([(41, 19.6, -10), (35, 20.4, -4), (28.6, 23, 6), (22, 27.4, 24)], [13, 19, 21, 13]), limb([(29.6, 22.4, 4), (30, 27, 22), (31, 31.6, 34), (36.6, 34.6, 34)], [17, 14, 13, 9]),
                  limb([(26, 23.4, 8), (22.4, 24.2, 6)], [12, 3], 2), k=8)
    green.haste = 2
    claw = lambda spots, wide: limb(spots, [wide, wide * .8, 1.6], 3)
    grip = union(claw([(22.6, 27, 24), (20.6, 29.4, 34), (20.4, 32, 42)], 8), claw([(22.2, 27.4, 24), (18.6, 28.8, 30), (17, 31, 40)], 8), claw([(23.4, 27.6, 26), (23, 30.6, 40), (23.8, 32.6, 48)], 8), k=4)
    grip.haste = 2
    out += [(green, CHITIN, shell, plate, "PartB"), (grip, HUSK, skin, wet, "PartB")]

    # the arm on the right, straight up with its claws spread, and a leg along the floor
    raised = union(limb([(59, 21, -40), (57.4, 16.4, -40), (54.6, 11.6, -34), (52.4, 8.4, -30)], [26, 21, 15, 17]),
                   claw([(52, 8.4, -30), (50.4, 4.4, -26), (48.6, -.4, -22)], 12), claw([(53, 8, -30), (54, 5, -32), (55.6, 2.6, -34)], 11), claw([(51.6, 9, -28), (48.6, 8.2, -20), (45.2, 6.8, -16)], 11), k=5)
    raised.haste = 2
    laid = union(limb([(67, 31.4, -20), (73, 31.6, -10), (78, 31.4, -6), (84, 32, -4), (89, 31.4, -8)], [20, 20, 15, 18, 11]), claw([(88, 31.4, -8), (91, 30.6, -10), (94.6, 31.6, -4)], 10), claw([(88, 31.8, -6), (90.6, 32.4, 2), (93, 33.6, 10)], 9),
                 limb([(73, 32, -6), (74.4, 35, 8), (76, 37.6, 22), (81, 37.8, 24)], [17, 14, 11, 8]), claw([(80.6, 37.8, 24), (83, 38, 26), (85.4, 38.6, 28)], 7), k=8)
    laid.haste = 2
    heap = rough(union(*[ellipsoid(size, at(*q)) for size, q in (((30, 42, 30), (61, 17, -48)), ((34, 46, 36), (65, 22, -40)), ((42, 46, 44), (64.6, 29, -20)), ((44, 34, 46), (66.4, 35, 4)), ((13, 26, 14), (67.4, 16.4, -46)), ((12, 24, 12), (62.6, 12.6, -52)))], k=14), 15, .05, 131)
    heap.haste = 2
    pool = spill(12, 2, yellowish, collection=24, high=3, fill=2, splashes=56, below=26)
    out += [(raised, HUSK, skin, wet, "PartB"), (laid, HUSK, skin, wet, "PartB"), (heap, SLIME, gore, wet, "PartB"), (pool, ICHOR, bloody(pool, 0), FRESH, "PartB")]

    # the breastplate on its side, open at the neck
    cuirass, cap = fighter.cuirass(), fighter.pauldron()
    cuirass.haste = cap.haste = 2
    middle, shoulder = (0, 676, -8), tuple(A(fighter.J["UArmL"], float))
    flat = turn(yaw=-12) @ turn(roll=84) @ turn(yaw=26)
    meat = rough(union(ellipsoid((50, 60, 40), (0, 716, -6)), ellipsoid((36, 38, 30), (8, 768, 0)), ellipsoid((34, 40, 26), (0, 612, 2)), k=16), 22, .07, 132)
    stubs = union(chain([(-34, 740, 20), (-40, 792, 34)], [9, 6], 2), chain([(20, 744, -20), (34, 800, -22)], [9, 5], 2), chain([(4, 750, 26), (0, 786, 44)], [7, 5], 2))
    meat.haste = stubs.haste = 2
    out += [(*moved(p, (-26, 64, 0), .80, flat, middle), "PartA") for p in ((cuirass, CHITIN, shell, plate), (meat, MEAT, gore, wet), (stubs, GRUBBY, lambda *a: .1 + bleached(*a), DRY))]
    out += [(*moved((cap, PITCH, shell, plate), (56, 34, 26), .9, turn(yaw=30) @ turn(roll=-30), shoulder), "PartA")]
    pool = spill(12, 0, yellowish, collection=24, high=3, fill=7, splashes=34)
    return None, [*out, (pool, ICHOR, bloody(pool, 0), FRESH, "PartA")]


# ---- the Pfhor's ship ----

ACID = ramp((0, 16, 0), (0, 74, 0), (0, 134, 0), (0, 190, 0), (40, 255, 30))
FROST = ramp((0, 26, 34), (0, 78, 94), (0, 128, 150), (0, 172, 200), (150, 226, 236))
MALACHITE = ramp((2, 18, 10), (4, 48, 26), (12, 84, 48), (24, 122, 72), (60, 170, 110))
TALLOW = ramp((18, 18, 0), (74, 72, 0), (132, 130, 0), (198, 194, 0), (246, 238, 130))
CARRION = ramp((4, 4, 5), (18, 17, 18), (38, 36, 36), (66, 62, 58), (110, 104, 96))
SCAB = ramp((5, 3, 3), (22, 14, 12), (46, 30, 26), (78, 50, 44), (120, 84, 74))
GRISTLE = ramp((26, 25, 25), (72, 70, 68), (116, 114, 110), (158, 156, 150), (212, 210, 204))


def glowing(p, seed, low, high, size=.02):
    """Light behind cloudy glass."""
    q = p + 22 * np.stack([noise(p * .02, seed + k) - .5 for k in (1, 2, 3)], 1)
    return low + (high - low) * (.65 * noise(q * size, seed) + .35 * noise(q * size * 2.6, seed + 4))


def pfhor_lamp(broken=False):
    """A wide, shallow bowl of cloudy green light under the ceiling, in a lavender rim."""
    s = Side(8, 27, 10)
    rim = lathe(s, 27, curve([(26.8, 10), (27.2, 10.8), (26.6, 11.8), (25, 12.4), (24.2, 11.8), (24, 10)]))
    outline = [(25, 11), (24.6, 12.4), (22.4, 14.6), (18.4, 16.8), (12.8, 18.4), (6.4, 19.3), (.4, 19.6)]
    bowl = lathe(s, 27, curve(outline))
    metal = (rim, LAVENDER, glazed, dict(gloss=.55, relief=0, grain=.04))
    if not broken:
        light = lambda p, n, ao, edge: glowing(p, 140, .46, 1.05) * (1 - .25 * smooth(18, 25, np.hypot(p[:, 0], p[:, 2]) / 8))
        return s, [metal, (bowl, ACID, light, dict(gloss=.65, glow=lambda v: .10 + .55 * smooth(.3, .8, v), relief=0, grain=0))]
    inner = lathe(s, 27, [(q - 1.3 if q > 2 else q, y - 1.1) for q, y in curve(outline)])
    shell = cut(bowl, inner, ragged(s, 16.4, 3.4, .016, 141), k=.4)
    shell.haste = 2
    back = lathe(s, 27, [(24.4, 10), (24.2, 10.9)])

    def dead(p, n, ao, edge):
        """Green outside, burnt black within and along the break."""
        return np.where(inner(p) < 3.5, .03, glowing(p, 140, .16, .66) * (.35 + .65 * smooth(18.6, 14, s.pixels(p)[1])))
    return s, [metal, (shell, ACID, dead, dict(gloss=.6, relief=0, grain=0)), (back, PITCH, lambda p, n, ao, edge: np.full(len(p), .1), dict(gloss=.1, relief=0, grain=0))]


def gemmed(s, x, outline, sides=6, seed=0):
    """Like lathe, but cut in flat faces."""
    turns = np.linspace(0, 2 * np.pi, sides, endpoint=False) + seed
    ring = A([(0, outline[0][1]), *outline, (0, outline[-1][1])], float)
    ring = np.concatenate([ring, (ring * A([-1, 1]))[::-1]])

    def f(p):
        px, py, pz = s.pixels(p)
        out = np.max([(px - x) * np.cos(t) + pz * np.sin(t) for t in turns], axis=0)
        return _inside(ring, np.stack([out, py], 1)) * s.px
    wide = max(q for q, _ in outline) * 1.2 + 1
    f.bounds = (s.at(x - wide, outline[-1][1] + 1, -wide), s.at(x + wide, outline[0][1] - 1, wide))
    return f


def crystal_lamp(broken=False):
    """A long blue crystal that hangs, point down, from a flat green cap."""
    s = Side(8, 11, 1)
    cap = lathe(s, 11, curve([(10, 1), (10.6, 1.9), (10, 2.9), (6.6, 3.5), (4.8, 4.6), (3.2, 5.2), (2.2, 5.4)]))
    core = gemmed(s, 11, [(1.8, 4), (2.0, 7), (2.7, 11), (3.2, 16), (3.0, 21), (2.3, 25), (1.5, 29.4), (.2, 33.2)], 6)
    blades = [(1.9, 6.4), (3.3, 10), (4.9, 14), (5.1, 20.6), (3.7, 24), (2.2, 28.6), (.6, 32)]
    fins = []
    for k in range(4):
        slab = s.slab([(11, 6), *[(11 + a, y) for a, y in blades], (11, 32)], lambda x, y: .95 - .14 * np.clip(x - 11, 0, 5), r=.1)
        fins.append(place(slab, ry=90 * k + 24))
    gem = union(core, *fins, k=1.5)
    facets = lambda p, n: .46 + .30 * n[:, 0] * np.sign(n[:, 2] + .01) + .16 * n[:, 1] + .30 * (noise(p * .045, 142) - .5)
    top = (cap, MALACHITE, kit.level(paint, .1, .95), dict(gloss=.55, relief=0, grain=.05))
    if not broken:
        def icy(p, n, ao, edge):
            sparks = smooth(.86, .89, noise(p * .11, 143))
            return np.clip(facets(p, n) - .22 * smooth(12, 5, s.pixels(p)[1]), .05, .78) + .5 * sparks
        return s, [top, (gem, FROST, icy, dict(gloss=.85, glow=lambda v: .12 + .34 * smooth(.35, .8, v), relief=0, grain=0))]
    hollow = gemmed(s, 11, [(1.6, 12), (2.2, 16), (2.2, 26)], 6)
    stub = cut(gem, hollow, ragged(s, 17.6, 3.6, .07, 144), k=.4)
    stub.haste = 2
    return s, [top, (stub, FROST, lambda p, n, ao, edge: np.clip(.62 * facets(p, n) - .1, .02, .6), dict(gloss=.75, relief=0, grain=0))]


def rod_lamp(broken=False):
    """A glass rod of green light that hangs from a trumpet and ends in a bulb."""
    s = Side(8, 7, 0)
    outline = curve([(7, 0), (6.8, 1.4), (4.8, 2.8), (3.4, 4.6), (2.5, 7), (1.95, 10), (1.9, 16), (1.95, 21), (2.6, 23.6), (3.8, 25.8), (4.1, 28.4), (3.5, 31), (1.9, 32.8), (.3, 33.2)])
    rod = lathe(s, 7, outline)

    def light(p, n, ao, edge):
        """Brightest along its outline, a dark core within."""
        u, y = turned(s, 7, p, 3)
        core = egg(u, y, ((4, .2), (8, .7), (22, .8), (26, 1.7), (29, 2.0), (31.6, .4)), 1.1)
        return .96 - core * (.52 + .25 * smooth(22, 28, y)) * (.7 + .6 * noise(p * [.03, .014, .03], 145))
    if not broken:
        return s, [(rod, ACID, light, dict(gloss=.7, glow=lambda v: .62 * smooth(.35, .9, v), relief=0, grain=0))]
    stub = cut(rod, lathe(s, 7, [(1.25, 8), (1.25, 30)]), ragged(s, 17, 2.4, .12, 146), k=.3)
    stub.haste = 2
    return s, [(stub, ACID, lambda p, n, ao, edge: (.92 - .7 * smooth(3, 13, s.pixels(p)[1])) * (.4 + .6 * ao), dict(gloss=.65, glow=lambda v: .3 * smooth(.6, .95, v), relief=0, grain=0))]


def board(x0, floor, px=8):
    """Where a pixel of a picture is in the world, z in front of the object's middle: nearer things look bigger."""
    def at(x, y, z=0.0):
        near = 1 - z / 760
        return A([(x - x0) * px * near, max((floor - y) * px * near + z / 1.9, 3), z], float)
    return at


def carrion(p, n, ao, edge):
    """Dark, wet meat with paler sinews on its ridges."""
    q = p * .02 + .7 * np.stack([noise(p * .012, k) for k in (147, 148, 149)], 1)
    return (.22 + .5 * np.abs(noise(q * 1.6, 150) - .5) * 2 + .18 * n[:, 1] + .6 * np.clip(edge - .5, 0, 1)) * (.15 + .85 * ao)


def gristle(p, n, ao, edge):
    return (.44 + .5 * (noise(p * .03, 151) - .5) + .22 * n[:, 1] - .25 * smooth(.62, .7, noise(p * .05, 152))) * (.25 + .75 * ao)


WET = dict(gloss=.6, relief=.45, grain=.12)
SINEWY = dict(gloss=.4, relief=.4, grain=.15)


def yellow_sac():
    """A swollen yellow sac growing out of a black carcass with grey claws at both ends."""
    at = board(24, 19)
    limb = lambda spots, radii: tube([at(*q) for q in spots], radii, 3)
    ribs = lambda p: 5 * np.sin(p[:, 2] * .10 + p[:, 1] * .07 + 3 * noise(p * .015, 153)) * smooth(-10, 50, p[:, 0])
    body = rough(union(ellipsoid((78, 60, 66), at(19.4, 14.6, -4)), ellipsoid((66, 48, 54), at(29, 16.4, -6)), ellipsoid((46, 34, 44), at(36, 18, 2)), ellipsoid((64, 26, 58), at(17, 19.6, 22)),
                       limb([(17.6, 4, -26), (22, 6.4, -26), (27, 10.6, -20), (32, 13.6, -8)], [26, 28, 28, 20]), k=26), 9, .025, 154)
    body = bump(body, ribs)
    middle, size = at(14.4, 9.4, 12), A([58, 76, 60], float)
    sac = ellipsoid(tuple(size), middle)

    def strap(*angles):
        """Over the dome, by (around, up) in degrees."""
        around, up = np.radians(A(angles, float)).T
        way = middle + size * 1.0 * np.stack([np.sin(around) * np.cos(up), np.sin(up), np.cos(around) * np.cos(up)], 1)
        return tube([tuple(q) for q in way], [5] * len(way), 3)
    straps = union(strap((-80, -10), (-50, 20), (-22, 38), (8, 48), (60, 62), (150, 50)), strap((62, -24), (42, 6), (18, 32), (-22, 52), (-90, 62), (-160, 40)), strap((-62, -34), (-34, -8), (-6, 10), (24, 14), (66, 26)), k=5)
    claws = union(limb([(16, 21.6, 40), (9.6, 21.6, 52), (4.6, 18.6, 40), (.6, 16.6, 28)], [17, 14, 9, 2]), limb([(14, 23, 56), (8.4, 22.4, 60), (4, 19.6, 50)], [12, 10, 3]),
                  limb([(20.6, 22, 44), (21.4, 25.4, 60), (21.8, 28.4, 78)], [17, 12, 3]),
                  limb([(34, 14, -8), (40, 12, -18), (45.6, 10.8, -24), (49, 10.8, -26)], [15, 10, 6, 2]), limb([(35, 15.6, 6), (41, 13.8, 6), (46.6, 12.9, 4), (51, 12.4, 2)], [15, 10, 6, 2]),
                  limb([(36, 18.6, 18), (41, 18.8, 24), (45, 17.8, 26), (48.4, 17.4, 26)], [14, 9, 5, 2]), limb([(35, 21.8, 34), (37.6, 26, 58), (42, 27.6, 68), (48, 28, 70)], [15, 9, 6, 2]), k=6)
    claws.haste = sac.haste = straps.haste = body.haste = 2
    lit = lambda p, n, ao, edge: (.70 + .14 * n[:, 1] + .3 * (noise(p * .03, 155) - .5) - .52 * smooth(130, 60, p[:, 1]) - .42 * smooth(-90, -40, p[:, 0])) * (.3 + .7 * ao)
    return None, [(body, CARRION, carrion, WET), (sac, TALLOW, lit, dict(gloss=.7, relief=.15, grain=.05)), (straps, CARRION, lambda *a: .5 * carrion(*a), WET), (claws, GRISTLE, gristle, SINEWY)]


def grey_wreck():
    """A torn-off piece of the ship: a swollen grey hull with two yellow portholes in front, three red lamps
    down its side, a thick roll over the top beside an open hatch with two flaps, and its cables on the floor."""
    lie, k = turn(yaw=-28), 1.08
    swell = lambda p: 5 * (noise(p * .014, 159) - .5) + 3 * (noise(p * .04, 160) - .5)
    hull = union(box((100, 52, 115), (0, 56, 0), r=26), ellipsoid((96, 40, 96), (20, 84, -10)), ellipsoid((60, 34, 40), (20, 36, 100)), k=24)
    hatch = box((56, 70, 74), (-40, 126, -18), r=14)
    front = (-4, 44, 122)
    nose = union(cone((-74, 54, 70), (-74, 54, 146), 46, 40), k=1)
    hull = cut(union(hull, nose, k=14), hatch, ellipsoid((27, 31, 26), front), cone((-74, 54, 132), (-74, 54, 190), 30, 31), k=5)
    dents = [ellipsoid((30, 26, 16), spot) for spot in ((104, 70, 40), (106, 62, -50), (50, 60, 134))]
    hull = bump(cut(hull, *dents, k=16), swell)
    roll = bump(tube([(34, 90, 124), (32, 120, 92), (34, 128, 30), (40, 126, -40), (46, 110, -100)], [15, 24, 27, 25, 17], 4), lambda p: 2.6 * np.sin(p[:, 2] * .13 + 2 * noise(p * .03, 161)))
    rims = union(place(torus(30, 6, (0, 0, 0), axis=2), at=(-4, 45, 121)), place(torus(38, 7.5, (0, 0, 0), axis=2), at=(-74, 54, 145)), k=2)
    flap = lambda x, wide, tall, z, tilt, turned_: place(cut(box((wide, tall / 2, 6), (0, tall / 2, 0), r=5), box((wide - 9, tall / 2 - 9, 6), (0, tall / 2, 7), r=3), k=2), at=(x, 92, z), rx=tilt, rz=turned_)
    flaps = bump(union(flap(-66, 34, 84, -84, -16, 7), flap(8, 42, 110, -88, -20, -6), k=2), swell)
    hull.haste = rims.haste = flaps.haste = 2
    laid = lambda piece: moved(piece, (4, 0, -6), k, lie)

    def plating(p, n, ao, edge):
        """Smooth grey, stained dark in clouds and where it is hollow; black in the hatch."""
        clouds = smooth(.42, .58, noise(p * .017, 162)) * .30 + .5 * (noise(p * .05, 163) - .5) + .2 * smooth(.5, .62, noise(p * .035, 166))
        inside = smooth(8, -4, hatch(p) - 3) * smooth(52, 60, p[:, 1])
        return (.60 - 1.1 * clouds + .22 * n[:, 1] + .5 * np.clip(edge - .5, 0, 1)) * (.12 + .88 * ao ** 1.3) * (1 - .9 * inside)

    def lining(p, n, ao, edge):
        """The flaps: a pale rim around dark, brownish leather."""
        across = lambda x, wide: np.clip((wide - 8 - np.abs(p[:, 0] - x)) / 4, 0, 1)
        dark = np.maximum(across(-66, 34), across(8, 42)) * smooth(-.1, .2, n[:, 2])
        return np.where(dark > .5, lay(1, .22 + .5 * (noise(p * [.05, .012, .05], 164) - .5)), lay(0, .74 + .3 * (noise(p * .05, 165) - .5)))
    colours, lay, lies = inks(GRISTLE, SCAB)
    glow_ball = lambda p, n, ao, edge: (.50 + .5 * (noise(p * .07, 158) - .5) + .2 * n[:, 1]) * (.4 + .6 * ao)
    yellow = union(ellipsoid((27, 30, 16), (-4, 44, 113)), ellipsoid((31, 31, 15), (-74, 54, 137)))
    red = union(*[ellipsoid((13, 14, 14), (99, 27, z)) for z in (78, 8, -62)])
    limb = lambda spots, radii: tube([at(*q) for q in spots], radii, 4)
    at = board(31, 25)
    cables = union(limb([(13, 24, 50), (6.4, 22.4, 56), (1.6, 25.6, 66), (.6, 31, 84), (4, 34.4, 116), (11, 35.4, 124)], [10, 10, 10, 11, 10, 7]), limb([(4.4, 34, 112), (8.2, 37, 146), (7.4, 41, 192), (10, 43.6, 222), (13.6, 44.4, 230)], [8, 8, 7.5, 7, 4]),
                   limb([(11, 35.4, 124), (16, 34.8, 118), (18.8, 37.4, 150), (20.4, 40.4, 184)], [8, 8, 7, 4]), k=4)
    cables.haste = 2
    red.haste = yellow.haste = 2
    shiny = dict(gloss=.85, relief=0, grain=.03)
    return None, [laid((hull, GRISTLE, plating, dict(gloss=.42, relief=.3, grain=.12))), laid((roll, GRISTLE, lambda *a: .74 * plating(*a), dict(gloss=.4, relief=.4, grain=.12))),
                  laid((rims, GRISTLE, lambda *a: .2 + gristle(*a), SINEWY)), laid((flaps, colours, lining, dict(inks=lies, gloss=.3, relief=.3, grain=.12))),
                  (cables, GRISTLE, gristle, SINEWY), laid((yellow, TALLOW, glow_ball, shiny | dict(glow=lambda v: .2 * smooth(.3, .7, v)))), laid((red, BLOOD, lambda *a: .2 + glow_ball(*a), shiny))]


IVORY = ramp((20, 19, 17), (88, 85, 77), (156, 153, 141), (210, 207, 195), (248, 246, 236))
VERDURE = ramp((0, 10, 0), (0, 36, 2), (0, 74, 4), (0, 118, 8), (20, 160, 26))
MOSS = ramp((4, 6, 0), (26, 34, 0), (56, 72, 0), (90, 112, 0), (130, 150, 20))
VERMILION = ramp((12, 0, 0), (48, 0, 0), (96, 0, 0), (140, 6, 4), (190, 40, 34))
FLESHY = ramp((40, 16, 14), (96, 48, 44), (150, 88, 82), (196, 132, 126), (232, 190, 184))
MUCUS = ramp((0, 44, 0), (0, 92, 0), (0, 134, 0), (0, 176, 0), (60, 222, 60))
SLUDGE = ramp((14, 0, 8), (48, 0, 20), (84, 0, 12), (118, 0, 0), (176, 14, 8))
greenish = lambda r, g, b: g > 50


def ivory(p, n, ao, edge):
    """Clean bone, dark where parts meet."""
    return (.12 + bleached(p, n, ao, edge) - .18 * np.clip(-n[:, 1], 0, 1)) * (.25 + .75 * ao)


def pfhor_skeleton():
    """An alien's big square skull, the bones of a neck and an arm, three hoops of ribs and a long bone in front of them."""
    at = board(40, 18)
    line = lambda spots, radii, k=3: tube([tuple(at(*q)) for q in spots], radii, k)
    bone = lambda a, b, wide, seed=0: long_bone(tuple(at(*a)), tuple(at(*b)), wide, 3, seed)

    # the skull stands on its jaw and looks a little to its right
    brain = union(ellipsoid((74, 56, 76), (0, 32, -14)), ellipsoid((70, 48, 52), (0, 22, 22)), k=24)
    face = union(box((64, 50, 46), (0, -26, 14), r=24), chain([(-60, 22, 34), (-30, 30, 58), (0, 24, 62), (30, 30, 58), (60, 22, 34)], [12, 12, 10, 12, 12], 6), *[chain([(k * 58, -6, 26), (k * 54, -32, 38), (k * 44, -56, 42)], [15, 14, 12], 6) for k in (-1, 1)], k=14)
    sockets = [place(box((17, 17, 30), r=8), at=(k * 30, 2, 60), rz=k * -8) for k in (-1, 1)]
    mouth = union(ellipsoid((15, 15, 30), (-6, -47, 60)), ellipsoid((9, 8, 20), (8, -26, 62)), k=5)
    dents = [ellipsoid((14, 26, 26), (k * 76, 0, 10)) for k in (-1, 1)]
    skull = cut(union(brain, face, k=16), *sockets, mouth, *dents, k=5)
    fangs = union(*[cone((x, -62, 56 - .008 * x * x), (x, -80, 58 - .008 * x * x), 7, 3) for x in (-40, -27, -14, 0, 13, 26, 39)])
    skull = bump(union(skull, fangs, k=3), lambda p: 3 * (noise(p * .05, 170) - .5))
    skull.haste = 2
    dark = union(*sockets, mouth, k=1)
    hollow = lambda p, n, ao, edge: ivory(p, n, ao, edge) * (1 - .94 * smooth(6, .5, dark(p)))
    head = moved((skull, IVORY, hollow, DRY), (-200, 80, 56), .94, turn(yaw=-12) @ turn(roll=2))

    knobs = [(21.4, 19, 40), (24, 17.6, 30), (27.4, 17.4, 22), (30.4, 15.8, 14), (33.4, 15.2, 6), (36.4, 14.6, 0), (39.6, 14.2, -4), (43, 14.4, -8), (46.6, 15.4, -12), (50.6, 16, -16), (54.6, 16.6, -20), (58.6, 17, -26)]
    spine = [union(ellipsoid((15, 13, 13), tuple(at(*q))), chain([tuple(at(q[0], q[1], q[2]) + d) for d in ((-3, 4, 12), (0, 15, -4))], [5, 3.4], 2), k=3) for q in knobs]
    spine.append(line(knobs, [8] * len(knobs), 4))
    hoops = []
    for k, wide, high, right in ((6, 58, 136, -58), (8, 62, 152, -24), (11, 62, 156, 4)):
        t = np.radians(np.linspace(212, right, 11))
        across = turn(yaw=-34) @ A([1.0, 0, 0])
        root = at(*knobs[k]) * [1, 0, 1]
        way = [tuple(root + across * wide * (np.cos(a) - np.cos(t[0])) + A([0, high * (.47 + .53 * np.sin(a)), 0])) for a in t]
        hoops.append(tube(way, [6, 7.5, 8.5, 9, 9.5, 9.5, 9, 8.5, 8, 7, 4.5], 3))
    loose = [line([(39.6, 20, 20), (41, 23, 44), (44.6, 24.8, 58), (48, 23.6, 50)], [4, 6.5, 6.5, 4]), line([(56.6, 24.6, 54), (62, 23, 44), (68, 20.6, 28), (73.4, 17.8, 10)], [5, 6.5, 6.5, 8]),
             ellipsoid((12, 9, 11), tuple(at(72.6, 13.6, -40))), ellipsoid((9, 8, 9), tuple(at(78.6, 13.4, -44)))]
    arm = [bone((22, 20, 40), (24.4, 25.4, 72), 8, 1), bone((22.6, 17.4, 30), (30, 17.6, 18), 9, 2)]
    long_ = bone((34, 30.4, 112), (64, 30.4, 112), 10, 3)
    rest = union(*spine, *hoops, *loose, *arm, long_, k=3)
    rest.haste = 2
    return None, [(*head,), (rest, IVORY, ivory, DRY)]


def hose(way, radius, step=17.0):
    """A ringed hose, and its paint: white rings over black."""
    q = A(curve(way, 8), float)
    far = np.append(0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1)))

    def along(p):
        best, t = np.full(len(p), 1e9), np.zeros(len(p))
        for a, b, start in zip(q, q[1:], far):
            k = np.clip((p - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
            d = np.linalg.norm(p - a - k[:, None] * (b - a), axis=1)
            near = d < best
            best[near], t[near] = d[near], (start + k * np.linalg.norm(b - a))[near]
        return best, t

    def f(p):
        d, t = along(p)
        return (d - radius - 1.6 * np.cos(t * 2 * np.pi / step)) * .8
    f.bounds = (q.min(0) - radius - 4, q.max(0) + radius + 4)
    return f, lambda p: np.cos(along(p)[1] * 2 * np.pi / step)


def pfhor_mask():
    """A fighter's green mask, torn off: a hood with a dark slit and a snout, a swollen filter behind it, and its ringed hoses."""
    at = board(21, 12)
    ball = lambda x, y, z, *size: ellipsoid(size, tuple(at(x, y, z)))
    line = lambda spots, radii, k=6: chain([tuple(at(*q)) for q in spots], radii, k)
    hood = union(ball(16.4, 7.4, 2, 70, 48, 62), line([(10, 9.4, 20), (5, 10.6, 30), (1.6, 11.6, 32)], [32, 24, 13]), ball(14, 11, 16, 74, 24, 56), k=18)
    brow = line([(8.6, 6.6, 34), (12, 3.6, 40), (17, 2.8, 42), (21.6, 4.2, 34)], [8, 11, 12, 9])
    slit = line([(9.6, 7.0, 56), (14.6, 6.4, 64), (20, 7.2, 54)], [9, 17, 11])
    filter_ = union(ball(30.6, 13.2, 4, 58, 44, 52), ball(24.6, 12.8, 14, 34, 40, 40), k=12)
    ridges = [line([(25.4, 7.4, 28), (24.6, 11, 50), (25, 15, 56)], [11, 14, 10]), line([(32.6, 9.6, 26), (31.8, 12.8, 52), (30.4, 16.4, 56)], [9, 12, 9])]
    groove = [line([(28.6, 8.6, 32), (28.4, 12, 58), (28, 16.6, 60)], [5, 7, 5]), line([(35.6, 11, 24), (35.4, 14, 42), (34.6, 17.4, 44)], [4, 6, 4])]
    shell = cut(union(union(hood, brow, k=8), union(filter_, *ridges, k=7), k=10), slit, *groove, k=5)
    shell = bump(both(shell, lambda p: -p[:, 1]), lambda p: 3 * (noise(p * .04, 171) - .5))
    low, high = _bounds(union(hood, filter_, brow))
    shell.bounds = (low * [1, 0, 1], high)
    shell.haste = 2
    leather = lambda p, n, ao, edge: (.30 + .7 * (noise(p * .022, 172) - .5) + .24 * n[:, 1] + .7 * np.clip(edge - .5, 0, 1)) * (.1 + .9 * ao ** 1.3) * (1 - .92 * smooth(7, 1, slit(p)))
    glint = line([(14, 6.6, 44), (17, 6.8, 43)], [6, 5])
    out = [(shell, VERDURE, leather, dict(gloss=.4, relief=.45, grain=.15)), (glint, FLESHY, lambda p, n, ao, edge: .4 + .3 * n[:, 1], dict(gloss=.8, relief=0, grain=0))]
    colours, lay, lies = inks(IVORY, PITCH)
    for way in (((24, 3, -20), (28.6, 1.6, -26), (33.4, 2.2, -26), (36, 5, -20)), ((36.6, 10, 8), (40.4, 7.8, 8), (44.4, 8.8, 14), (45.8, 12.6, 24), (48, 15.4, 42)),
                ((10, 11.4, 56), (6.6, 14, 76), (5.6, 18.6, 92), (8, 21.4, 104), (13, 20, 98), (18, 17.8, 84), (22, 19.6, 92), (26, 20.2, 96), (29, 17.4, 70))):
        f, rings = hose([tuple(at(*q)) for q in way], 7.5)
        f.haste = 2
        out.append((f, colours, lambda p, n, ao, edge, rings=rings: np.where(rings(p) > -.15, lay(0, (.62 + .3 * n[:, 1]) * (.4 + .6 * ao)), lay(1, .2)), dict(inks=lies, gloss=.5, relief=0, grain=.05)))
    return None, out


BLADE = lambda p: hunter.BLADE(p)
BLADE.bounds = (hunter.MIDDLE - 290, hunter.MIDDLE + 290)


def hunter_remains():
    """What is left of a hunter: its red shield leaning on two lumps of mossy flesh, a torn plate and a shoulder with a pale horn behind it."""
    flat = board(37, 18)
    at = lambda x, y, z=0.0: flat(x, y, z + 36)
    ball = lambda x, y, z, *size: ellipsoid(size, tuple(at(x, y, z)))
    line = lambda spots, radii, k=8: chain([tuple(at(*q)) for q in spots], radii, k)
    lumpy = lambda f, deep, seed: rough(f, deep, .03, seed)
    olive = lumpy(union(ball(35.6, 15.6, -6, 78, 82, 66), ball(31, 12, -14, 48, 62, 50), ball(42, 20, 12, 50, 50, 50), line([(26.6, 18, 34), (26.4, 23, 60), (27, 27, 80)], [12, 10, 9]), line([(44.8, 17, 40), (45, 23, 62), (44, 28, 86)], [14, 13, 16]), k=18), 14, 173)
    dark = lumpy(union(ball(17, 16.6, -8, 88, 60, 66), ball(9.6, 20, 8, 58, 44, 58), ball(22, 12.6, -20, 46, 44, 44), line([(12, 14, -4), (6, 13.8, -2), (1, 14, 4)], [24, 18, 12]), k=20), 16, 174)
    torn = moved((BLADE, None, None, None), tuple(at(55, 10.4, -58)), .40, hunter_turn((-.62, .74, -.2), (.1, .3, 1)), hunter.MIDDLE)[0]
    # the shield, point down to the right
    lean = hunter_turn((.80, -.58, .16), (-.02, .22, 1))
    where, k = tuple(at(53.4, 15.6, 52)), .72
    wells = union(*[ellipsoid((1.0 * size, 1.0 * size, 1.0 * size), hunter.MIDDLE + hunter.ARM * u) for u, size in hunter.SPOTS])
    blade = cut(BLADE, *[ellipsoid((size * .9, size * .9, size * .9), hunter.MIDDLE + hunter.ARM * u + hunter.OUT * 14) for u, size in hunter.SPOTS], k=3)
    blade.bounds = _bounds(BLADE)

    def lacquer(p, n, ao, edge):
        """Red, with a black rim, black behind and in its round wells."""
        q = p - hunter.MIDDLE
        u, v = q @ hunter.ARM, np.abs(q[:, 2])
        rim = smooth(.52, .62, v / np.maximum(84 * (1 - np.abs(u / 272) ** 1.7), 1))
        seam = smooth(4, 1.5, np.abs((u + 40) % 96 - 48)) * .6
        v = (.48 + .5 * (noise(p * .02, 175) - .5) + .16 * n[:, 1]) * (.3 + .7 * ao)
        return v * (1 - .92 * rim) * (1 - seam) * (1 - .92 * smooth(4, 0, wells(p))) * np.where(n @ hunter.OUT < 0, .15, 1)
    shoulder = lumpy(union(ball(65, 10.4, -30, 62, 48, 50), ball(71, 10, -34, 38, 40, 40), k=14), 8, 176)
    horn = line([(56.6, 9.6, 8), (59, 6.6, 16), (63, 5.4, 18), (66.4, 8, 16), (67.6, 12.4, 14)], [7, 12, 13, 11, 6], 5)
    for f in (olive, dark, blade, torn, shoulder, horn):
        f.haste = 2
    moss = lambda deep: lambda p, n, ao, edge: (deep + .7 * (noise(p * .025, 177) - .5) + .35 * (noise(p * .07, 178) - .5) + .24 * n[:, 1]) * (.12 + .88 * ao)
    ooze = spill(12, 0, lambda r, g, b: (g > 60) & (r > 40), collection=26, high=4, fill=6, splashes=18, below=24)
    plate = dict(gloss=.55, relief=.25, grain=.1)
    return None, [(olive, MOSS, moss(.38), WET), (dark, MOSS, moss(.12), WET), moved((blade, VERMILION, lacquer, plate), where, k, lean, hunter.MIDDLE),
                  (torn, MOSS, moss(.12), plate), (shoulder, VERMILION, lambda *a: .7 * carrion(*a), WET), (horn, FLESHY, lambda p, n, ao, edge: (.56 + .3 * n[:, 1]) * (.4 + .6 * ao), SINEWY),
                  (ooze, MOSS, lambda p, n, ao, edge: .44 + .3 * (noise(p * .04, 179) - .5), FRESH)]


def hunter_turn(along, face):
    """Turns the hunter's shield: its length on `along`, its outside to `face`."""
    unit_ = lambda v: v / np.linalg.norm(v)
    along = unit_(A(along, float))
    face = unit_(A(face, float) - A(face, float) @ along * along)
    ours = np.stack([hunter.ARM, hunter.OUT, np.cross(hunter.ARM, hunter.OUT)], 1).astype(float)
    return np.stack([along, face, np.cross(along, face)], 1) @ ours.T


def ship_bones():
    """Four bones thrown across each other."""
    on = lambda x, y, up=10.0: tuple(ground(13, x, y, 26, 0) * [1, 1, .8] + [0, up, 0])
    bones = union(long_bone(on(2.8, 4.2), on(8, 9.6, 18), 9, 3, 1), long_bone(on(4, 10.4), on(14.4, 6.2, 22), 9, 3, 2), long_bone(on(13, 5.6, 26), on(20.4, 9.8), 9, 3, 3),
                  long_bone(on(17, 5.8, 24), on(24.4, 2.4), 10, 3, 4), long_bone(on(23.6, 8.4), on(33.8, 7), 9, 3, 5))
    bones.haste = 2
    return None, [(bones, IVORY, ivory, DRY)]


def green_stuff():
    pools = [spill(11, 2 * k, greenish, collection=26, high=4, fill=2, splashes=9) for k in range(2)]
    shade = lambda p, n, ao, edge: .42 + .6 * (noise(p * .025, 180) - .5)
    return None, [(pool, MUCUS, shade, FRESH, f"Pool{k}") for k, pool in enumerate(pools)]


def alien_sludge():
    pools = [spill(18, 2 * k, None, collection=26, high=5, fill=3, splashes=n) for k, n in enumerate((14, 9, 6))]

    def mottled(p, n, ao, edge):
        """Thick red slime with purple in it, dark at its edges."""
        return .50 + .8 * (noise(p * .022, 181) - .5) - .16 * smooth(.5, .72, noise(p * .06, 182))
    return None, [(pool, SLUDGE, mottled, FRESH, f"Pool{k}") for k, pool in enumerate(pools)]


# ---- the Jjaro levels ----

NIGHT = ramp((3, 4, 4), (15, 17, 19), (38, 41, 42), (92, 96, 94), (226, 228, 226))
MIDNIGHT = ramp((3, 3, 6), (18, 19, 34), (62, 66, 112), (128, 138, 220), (242, 245, 255))


def dark_steel(p, n, ao, edge):
    """Nearly black metal, worn bright along its edges."""
    a = p * [.03, .006, .03]
    return (.20 + .22 * (noise(a, 190) - .5) + .08 * (noise(p * .07, 191) - .5) + .12 * n[:, 1] + .55 * np.clip(edge - .52, 0, 1)) * (.25 + .75 * ao)


NIGHT_STEEL = dict(gloss=.8, relief=.08, grain=.05)


def ribs(s, x, ways, points, radius, k=6):
    """The same rod on several sides of the upright line at column x: points are (how far out, row)."""
    return union(*[chain([s.at(x + far * np.cos(a), row, far * np.sin(a)) for far, row in points], [q * s.px for q in radius], k) for a in np.radians(ways)])


def cluster_lamp():
    """A black funnel held to the ceiling by four struts, with a round white light in its mouth. The game never breaks it."""
    s, x = Side(6, 28, 18), 28.4
    bowl = cut(lathe(s, x, [(21, 3), (22, 5), (21.4, 9), (18.6, 15), (16.4, 17.4), (16.8, 18.6), (13.6, 24), (12.2, 28.6), (12.6, 29.6)]), lathe(s, x, [(9.6, 22), (10.8, 27), (11.4, 32)]), k=1)
    struts = ribs(s, x, (39, 129, 219, 309), [(32, 3), (26.6, 11), (18.6, 20), (13, 29)], (3.4, 2.3, 2.0, 1.7), 8)
    pads = union(*[place(box((26, 13, 15), r=5), ry=-a, at=tuple(A(s.at(x + 33 * np.cos(np.radians(a)), 3, 33 * np.sin(np.radians(a)))))) for a in (39, 129, 219, 309)])
    frame = union(bowl, struts, pads, k=5)
    ring = lathe(s, x, curve([(11.4, 29.4), (12.6, 31), (12.4, 34), (11, 36.6), (9, 37)]))
    globe = ellipsoid((9 * 6, 9 * 6, 9 * 6), tuple(s.at(x, 38.4)))

    def seamed(p, n, ao, edge):
        """White, with thin grey seams that run down it."""
        a = np.degrees(np.arctan2(n[:, 0], n[:, 2])) % 90
        return .95 - .5 * smooth(5, 2.5, np.abs(a - 38) * np.hypot(n[:, 0], n[:, 2]))
    return s, [(frame, NIGHT, dark_steel, NIGHT_STEEL), (ring, PITCH, kit.level(paint, .1, .85), dict(gloss=.5, relief=0, grain=.05)),
               (globe, GLARE, seamed, dict(gloss=.6, glow=lambda v: .7 * smooth(.4, .9, v), relief=0, grain=0))]


def column_lamp():
    """A white tube of light from floor to ceiling, between two black feet, behind three rods with a pair of hoops."""
    s, x = Side(8, 11, 126), 11.4
    foot = lathe(s, x, [(7.4, 114.6), (8, 116), (10.6, 117), (12, 119), (12.2, 123), (11.4, 125.8), (11, 126)])
    head = lathe(s, x, [(11, 0), (12, 1), (12.2, 5), (10.8, 7.6), (9, 9), (8.2, 10), (8.2, 13.6), (6, 15.4)])
    bars = ribs(s, x, (30, 150, 270), [(7.9, 9), (7.9, 118)], (1.25, 1.25))
    hoops = union(*[cut(lathe(s, x, [(9.9, y - .8), (10.2, y - .4), (10.2, y + .4), (9.9, y + .8)]), lathe(s, x, [(7.6, y - 2), (7.6, y + 2)])) for y in (58, 70)])
    frame = union(foot, head, bars, hoops, k=3)
    frame.haste = 2
    return s, [(frame, NIGHT, dark_steel, NIGHT_STEEL), (lathe(s, x, [(4.4, 13), (4.4, 118)]), GLARE, lambda p, n, ao, edge: .88 + .1 * n[:, 2], dict(gloss=.6, glow=.8, relief=0, grain=0))]


def jjaro_rod():
    """A dark post with bands around it and a thin pipe up its side."""
    s = Side(4, 10, 118)
    post = lathe(s, 11.6, [(5.2, 0), (5.8, .8), (5.8, 38), (6.4, 39), (6.4, 53.4), (7.4, 54), (7.4, 55.4), (6.6, 56), (6.6, 65.6), (7.4, 66), (7.4, 67.6), (6.8, 68), (6.8, 115), (5, 116), (4.6, 121)])
    pipe = lathe(s, 3.4, [(1.8, 5), (2.3, 6), (2.3, 115.4), (1.8, 116)])
    clamps = union(*[place(box((5.4 * 4, 1.4 * 4, 2.6 * 4), r=2), at=tuple(s.at(5.4, y))) for y in (54.6, 66.8)])

    def shade(p, n, ao, edge):
        """Bare grey metal at the top, black further down."""
        y = s.pixels(p)[1]
        return dark_steel(p, n, ao, edge) * (.9 + .5 * smooth(39, 36, y)) + .34 * smooth(20, 17, y) + .10 * smooth(39, 36, y)
    return s, [(union(post, pipe, clamps, k=1.5), NIGHT, shade, NIGHT_STEEL)]


def glass_column():
    """A tall drum of dark glass between two black caps, with blue-white tubes of light in it."""
    s, x = Side(8, 20, 125), 20.4
    drum = lathe(s, x, [(18.8, 9), (18.8, 114)])
    caps = union(lathe(s, x, curve([(8, 0), (14, 1), (18, 4), (19.8, 9), (20, 11.6)])), lathe(s, x, curve([(20, 112), (20, 116), (18.4, 120.4), (14, 124), (9, 125)])))
    posts = ribs(s, x, (0, 180), [(19.4, 11), (19.4, 114)], (1.1, 1.1))

    def lit(p, n, ao, edge):
        """Each side shows two lights: a long low one and a shorter high one, in a blue haze."""
        px, y, z = s.pixels(p)
        a = np.degrees(np.arctan2(px - x, z)) % 90
        off = lambda middle: (a - middle + 45) % 90 - 45
        v = np.full(len(p), .05) + .06 * (noise(p * [.02, .005, .02], 195) - .5)
        for middle, top, low in ((-12, 26, 92), (26, 12, 78)):
            q = np.abs(off(middle)) / 90
            tall = smooth(top - 14, top + 12, y) * smooth(low + 16, low - 10, y)
            v = np.maximum(v, .98 * smooth(.10, .035, q) * smooth(.25, .75, tall))
            v = np.maximum(v, .70 * np.exp(-(q / .15) ** 2) * tall ** .4)
        return v
    return s, [(drum, MIDNIGHT, lit, dict(gloss=.85, glow=lambda v: .06 + .5 * smooth(.15, .95, v), relief=0, grain=0)), (union(caps, posts, k=2), NIGHT, dark_steel, dict(gloss=.6, relief=.1, grain=.08))]


def nub():
    """A black, polished knob: narrow above and below, wide in the middle, with a crooked glint of light on it."""
    s = Side(8, 10, 15)
    ring = lambda row, far, more=0.0: [s.at(10.8 + far * np.cos(a), row, .9 * far * np.sin(a)) for a in np.arange(8) * np.pi / 4 + more]
    knob = hull(ring(-.4, 4.6) + ring(2.6, 7) + ring(8.6, 11) + ring(11.6, 11) + ring(14.4, 7.6) + ring(16, 4.4))

    def glint(p, n, ao, edge):
        v = dark_steel(p, n, ao, edge)
        x, y, z = s.pixels(p)
        for turned_ in (0, 120, 240):
            a = np.radians(turned_)
            u, w = (x - 10.8) * np.cos(a) - z * np.sin(a), (x - 10.8) * np.sin(a) + z * np.cos(a)
            u = u / np.maximum(np.hypot(u, w), 1) * 11
            line = np.interp(y, [5, 9.4, 12, 14.6], [-3.2, -3.2, -4.4, -5.4])
            near = smooth(1.25, .5, np.abs(u - line)) * smooth(5.4, 6.4, y) * smooth(15.4, 14.4, y) * (w > 0)
            side = smooth(-4, -6, u) * smooth(-11.6, -8, u) * smooth(3, 7, y) * (w > 0)
            v = np.maximum(v + .22 * side, .97 * near)
        return v
    return s, [(knob, NIGHT, glint, dict(gloss=.85, relief=0, grain=.03))]


def whip():
    """A thin mast on a flat round foot, with a steel sleeve and a button on its end."""
    s, x = Side(8, 10, 125), 10.6
    mast = lathe(s, x, [(2.4, 0), (3.2, .7), (3.2, 1.9), (1.5, 3.2), (1.5, 72), (2.3, 73.4), (2.3, 104), (3.2, 105.4), (3.2, 119.6), (6, 121.2), (9.4, 123), (10.2, 125.4), (9.6, 128), (7.6, 129.4)])
    mast.haste = 2

    def shade(p, n, ao, edge):
        """A bright steel band on the sleeve, and a shine up the middle of the mast."""
        y = s.pixels(p)[1]
        band = smooth(110, 111, y) * smooth(117.6, 116.6, y)
        return dark_steel(p, n, ao, edge) + band * (.5 - .3 * smooth(114, 115, y) * smooth(116, 115.4, y)) + .5 * smooth(40, 80, y) * smooth(110, 95, y) * smooth(.75, .95, np.cos(3 * np.arctan2(p[:, 0], p[:, 2]) + .6))
    return s, [(mast, NIGHT, shade, NIGHT_STEEL)]


WARSHIP = ramp((2, 3, 3), (24, 30, 28), (62, 78, 66), (118, 128, 118), (200, 202, 202))
SUNLIGHT = ramp((40, 36, 20), (120, 110, 74), (190, 180, 132), (240, 236, 206), (255, 255, 250))
CORONA = ramp((8, 9, 6), (52, 48, 30), (112, 102, 66), (176, 164, 114), (222, 212, 160))
DUSK = ramp((0, 0, 0), (26, 18, 4), (84, 66, 34), (186, 174, 146), (240, 234, 220))
DEEP = .45
SUNWARD = A([-.62, .50, .60]) / np.linalg.norm([-.62, .50, .60])


def flat(f, share):
    """A shape pressed flat from front to back. What always shows the viewer the same side
    needs little depth, and with it a near viewer would see its near parts swell."""
    pressed = lambda p: f(p * A([1, 1, 1 / share]).astype(p.dtype)) * share
    pressed.haste = getattr(f, "haste", 1)
    return pressed


def warship():
    """The Pfhor's great ship as it hangs in space: a heavy head with a slot in its nose, a middle and two pods, on jointed arms.
    The sun lights it from the upper left; the far sides are black, with a few lit windows."""
    s = Side(16, 115, 135)
    part = lambda *points: hull([s.at(*q) for q in points])
    head = part((169, 66, -16), (180, 56, -22), (222, 61, -26), (231, 82, -30), (228, 104, -14), (172, 88, -20), (187, 101, 36), (212, 106, 38), (218, 118, 40), (206, 133, 42), (184, 126, 36), (178, 103, 30))
    nose = part((189, 104, 36), (211, 107.5, 38), (216, 118, 44), (205, 130, 45), (187, 122, 42), (189, 104, 30), (211, 108, 30), (205, 128, 30))
    slot = place(box((7.4 * 16, 1.5 * 16, 14 * 16), r=6), at=tuple(s.at(200, 116, 46)), rz=-17)
    cheek = part((178, 101, 44), (185.6, 98, 44), (187, 121, 48), (183, 124, 48), (179, 102, 28), (187, 99, 30), (187, 120, 34), (183, 123, 34))
    middle = part((102, 58, 18), (112, 41, 8), (136, 33, 0), (118, 60, 26), (156, 48, -14), (152, 60, -10), (137, 68, 4), (128, 71, 8), (115, 66, 22), (140, 36, -26), (120, 44, -22))
    lip = part((90, 60, 20), (97, 56, 10), (138, 65, 14), (132, 72, 14), (112, 71, 28), (104, 62, 0))
    high = part((117, 6, 10), (121, 1, 4), (134, 0, 2), (137, 5, 12), (136, 19, 12), (121, 17, 14), (146, 9, -12), (143, 18, -14), (124, 3, -18), (124, 17, -16))
    neck = union(part((136, 2, -2), (147, 9, -4), (156, 20, -6), (145, 21, 0), (138, 6, -20), (150, 12, -22), (156, 22, -22), (143, 20, -20)),
                 part((144, 17, -2), (156, 19, -6), (158, 30, -8), (142, 38, -2), (136, 32, -4), (145, 18, -20), (157, 24, -22), (142, 37, -20)), k=8)
    fins = union(part((138, 20, 4), (142.6, 21, 4), (143, 31, 4), (140, 26, 5), (141, 22, -8), (143, 30, -8)), part((129, 31, 6), (135, 24, 6), (136, 33, 6), (130, 35, 6), (134, 26, -8), (134, 34, -8)))
    right = part((140, 36.6, 2), (157, 43, 6), (173, 35, 2), (156, 30, -4), (160, 28, -20), (176, 27, -20), (172, 36, -16), (150, 42, -14))
    shoulder = part((168, 27, -2), (175, 22, -4), (184, 21, -4), (191, 25, 0), (190, 36, 4), (176, 35, 4), (172, 25, -22), (186, 22, -24), (194, 32, -22), (178, 36, -20))
    upper = part((180, 34, 4), (190, 32, 6), (204, 59, 6), (186, 59, 8), (192, 26, -16), (212, 58, -18), (184, 32, -20), (190, 60, -18))
    elbow = part((106, 14.6, 2), (109, 26, 6), (117, 38, 8), (124, 34, 2), (110, 17, -10), (124, 33, -12), (112, 30, -10))
    fore = part((79, 38, 8), (103, 17, 4), (107, 15, 0), (109, 27, 6), (95, 43, 10), (82, 38, -10), (107, 17, -12), (108, 28, -8), (95, 44, -8))
    pod = part((0, 69, 6), (32, 56, 10), (47, 57.6, 24), (81, 42, 14), (96, 44, 2), (93, 59, -4), (80, 70, 0), (40, 74, 8), (63, 37, -4), (70, 44, -24), (84, 60, -20), (30, 68, -10), (20, 62, 0))
    solid = cut(union(head, middle, lip, high, neck, fins, right, shoulder, upper, elbow, fore, pod, cheek, cut(nose, slot, k=2), k=6), slot, k=2)
    solid = bump(solid, lambda p: 5 * (noise(p * .006, 200) - .5))
    solid.haste = 1.5

    c = kit.Collection(25)
    picture = np.asarray(c.picture(c.sequence(9)[0][0])[0], float)
    solid_there = picture[..., 3:] > 0
    blur = lambda x: gaussian_filter(x, 1.1)
    light = blur(np.where(solid_there, picture[..., :3], 0).mean(2)) / np.maximum(blur(solid_there[..., 0].astype(float)), .05)
    painted = np.interp(light, (3, 28, 68, 115, 198), (0, .25, .5, .75, 1))

    def plated(p, n, ao, edge):
        """Weathered plates with seams across them; the sides away from the sun are black but for the windows."""
        p, n = p * [1, 1, 1 / DEEP], n * [1, 1, DEEP]
        n = n / np.linalg.norm(n, axis=1, keepdims=True)
        day = smooth(-.12, .5, n @ SUNWARD)
        q = np.stack([p @ A([.98, .17, .1]), p @ A([-.17, .97, .15]), p[:, 2]], 1)
        seams = smooth(.09, .03, np.abs(q[:, 1] / 74 % 1 - .5)) * smooth(.42, .56, noise(q * [.004, .02, .004], 205))
        sheet = noise(np.floor(q / [330, 74, 260]) * 7.3 + .5, 201) - .5
        fine = .16 * sheet + .16 * (noise(p * .012, 202) - .5) + .22 * (noise(p * .045, 203) - .5) - .22 * seams + .3 * np.clip(edge - .55, 0, 1)
        # Which sides are light and which are dark, as painted on the sprite; behind, as the sun has it.
        column, row, _ = s.pixels(p)
        front = smooth(.0, .35, n[:, 2])
        tone = map_coordinates(painted, [row, column], order=1, mode="nearest") ** 1.25
        v = front * (tone + fine * smooth(.02, .2, tone)) + (1 - front) * (.42 + fine) * day * (.35 + .65 * ao)
        v = v * (.08 + .92 * smooth(0, 14, slot(p.astype(np.float32))))
        windows = (noise(p * .055, 204) > .925) & (v < .1)
        return np.where(windows, .97, np.clip(v, .02, .86))
    beacons = [ellipsoid((13, 13, 20), tuple(s.at(*q))) for q in ((127, .4, 2), (169, 66, -16), (222, 61, -24), (178.6, 103, 32), (213, 106, 39), (218, 118, 41), (206, 133, 42), (30, 57, 10), (79.6, 41, 13), (193.6, 114, 45), (206, 118, 45), (231, 80, -30))]
    return s, [(flat(solid, DEEP), WARSHIP, plated, dict(gloss=.3, glow=lambda v: .6 * smooth(.9, .95, v), relief=.15, grain=.05)),
               (flat(union(*beacons), DEEP), VERMILION, lambda p, n, ao, edge: np.full(len(p), .7), dict(gloss=.4, glow=.5, relief=0, grain=0))]


def far_sun():
    """A sun: a white ball in a ragged, dying glow."""
    s = Side(16, 59, 119)
    middle = tuple(s.at(57, 58))
    ball = ellipsoid((48.5 * 16,) * 3, middle)
    # The glow hangs behind the ball, so that only its fading edge shows around it.
    glow = ellipsoid((82 * 16,) * 3, (middle[0], middle[1], -82 * 16))

    def ragged(p, n, ao, edge):
        # Where its skin is dark it is thin.
        return np.clip(.72 + 1.5 * (noise(p * .0042, 215) - .5) + .3 * (noise(p * .013, 216) - .5), .05, 1)
    return s, [(flat(ball, .3), SUNLIGHT, lambda p, n, ao, edge: np.full(len(p), 1.0), dict(gloss=.1, glow=.9, relief=0, grain=0)),
               (glow, CORONA, ragged, dict(gloss=kit.GLASS, glow=1.0, relief=0, grain=0))]


def night_planet():
    """The planet Lh'owon from its night side: black, with a thin morning on its upper left."""
    s = Side(20, 64, 127)
    ball = ellipsoid((63.6 * 20,) * 3, tuple(s.at(64, 63.4)))
    sun = A([-.62, .26, -.72])

    def dawn(p, n, ao, edge):
        n = n * [1, 1, .3]
        n = n / np.linalg.norm(n, axis=1, keepdims=True)
        q = p * .0016
        q = q + .5 * np.stack([noise(q * 2, 210 + k) - .5 for k in range(3)], 1)
        clouds = .55 + .9 * (noise(q * [1.4, 4, 1.4] * 2, 213) - .5) + .4 * (noise(q * 9, 214) - .5)
        return np.clip(smooth(.03, .86, n @ (sun / np.linalg.norm(sun))) * (.6 + .5 * clouds), 0, 1)
    return s, [(flat(ball, .3), DUSK, dawn, dict(gloss=.05, glow=lambda v: .85 * smooth(.05, .5, v), relief=0, grain=0))]


def hung(build):
    """The same thing upside down, hanging from the ceiling."""
    return lambda: (None, [moved(piece, (0, 0, 0), 1.0, turn(roll=180)) for piece in build()[1]])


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
    "blood-drops": (22, 21, "Blood drops", blood_drops, 2.6, .16, 512),
    "lost-gun": (22, 12, "A lost pistol", lost_gun, 3.0, .12, 1024),
    "pistol-clip": (22, 4, "Pistol clip", pistol_clip, 2.4, .25, 512),
    "crew-remains": (22, 13, "Remains of a crewman", crew_remains, 2.8, .3, 1024),
    "fighter-staff": (22, 20, "A fighter's staff", fighter_staff, 3.8, .28, 1024),
    "lantern": (23, 9, "Hanging light, lava levels", lantern, 2.4, .4, 512),
    "lantern-broken": (23, 19, "Broken hanging light, lava levels", lantern_broken, 2.4, .3, 512),
    "tube-lamp": (23, 10, "Second hanging light, lava levels", tube_lamp, 2.4, .35, 512),
    "tube-lamp-broken": (23, 20, "Broken second hanging light, lava levels", tube_lamp_broken, 2.4, .3, 512),
    "large-pillar": (23, 12, "Large cylinder", lambda: pillar(1.0, 22.5, 93), 6.5, .25, 1024),
    "small-pillar": (23, 13, "Small cylinder", lambda: pillar(.6, 22.5, 93), 4.0, .25, 1024),
    "light-dirt": (23, 3, "Heap of clay", light_dirt, 3.8, .3, 1024),
    "dark-dirt": (23, 4, "Heap of charred earth", dark_dirt, 3.8, .25, 1024),
    "bone-heap": (23, 5, "Loose bones", bone_heap, 3.0, .25, 1024),
    "leg-bone": (23, 6, "Thigh bone", leg_bone, 2.6, .3, 512),
    "ribcage": (23, 7, "Ribcage", ribcage, 2.4, .45, 1024),
    "alien-skull": (23, 8, "Alien skull", alien_skull, 2.6, .25, 1024),
    "spiked-block": (23, 14, "Spiked block", spiked_block, 5.5, .25, 1024),
    "horned-stones": (23, 15, "Horned stones", horned_stones, 5.5, .25, 1024),
    "thorn-blob": (23, 16, "Thorned lump", thorn_blob, 5.5, .25, 1024),
    "green-lamp": (24, 5, "Ceiling light, sewage levels", green_lamp, 3.6, .3, 1024),
    "green-lamp-broken": (24, 6, "Broken ceiling light, sewage levels", green_lamp_broken, 3.0, .25, 1024),
    "long-green-lamp": (24, 7, "Long ceiling light, sewage levels", long_green_lamp, 3.6, .3, 1024),
    "long-green-lamp-broken": (24, 8, "Broken long ceiling light, sewage levels", long_green_lamp_broken, 3.0, .25, 1024),
    "junk": (24, 4, "Junk", junk, 2.4, .3, 1024),
    "antenna": (24, 9, "Big antenna", lambda: antenna(1.0), 7.0, .3, 1024),
    "small-antenna": (24, 10, "Small antenna", lambda: antenna(.5), 3.5, .3, 1024),
    "pfhor-pieces": (24, 12, "Remains of a fighter", pfhor_pieces, 3.8, .3, 2048),
    "sewage-bones": (24, 13, "Bones, sewage levels", sewage_bones, 2.6, .42, 1024),
    "crew-pieces": (24, 14, "Remains of a crewman, sewage levels", crew_pieces, 2.8, .25, 1024),
    "sewage-blood": (24, 15, "Blood, sewage levels", sewage_blood, 2.6, .16, 1024),
    "big-bones": (24, 17, "Skeletons, sewage levels", big_bones, 3.2, .4, 2048),
    "pfhor-lamp": (26, 4, "Ceiling light, Pfhor ship", pfhor_lamp, 4.4, .35, 1024),
    "pfhor-lamp-broken": (26, 5, "Broken ceiling light, Pfhor ship", lambda: pfhor_lamp(True), 4.0, .3, 1024),
    "crystal-lamp": (26, 14, "Hanging crystal, Pfhor ship", crystal_lamp, 2.8, .5, 512),
    "crystal-lamp-broken": (26, 15, "Broken hanging crystal, Pfhor ship", lambda: crystal_lamp(True), 2.6, .4, 512),
    "rod-lamp": (26, 16, "Ceiling rod, Pfhor ship", rod_lamp, 2.6, .4, 512),
    "rod-lamp-broken": (26, 17, "Broken ceiling rod, Pfhor ship", lambda: rod_lamp(True), 2.2, .4, 512),
    "yellow-sac": (26, 6, "Yellow sac", yellow_sac, 4.0, .3, 1024),
    "grey-wreck": (26, 7, "Grey wreck", grey_wreck, 4.0, .3, 1024),
    "cluster-lamp": (25, 5, "Short light, Jjaro", cluster_lamp, 3.0, .35, 1024),
    "column-lamp": (25, 7, "Long light, Jjaro", column_lamp, 4.0, .3, 1024),
    "jjaro-rod": (25, 4, "Post with a pipe, Jjaro", jjaro_rod, 2.6, .3, 1024),
    "glass-column": (25, 11, "Glass drum, Jjaro", glass_column, 5.0, .3, 1024),
    "nub": (25, 13, "Knob on the floor, Jjaro", nub, 2.4, .3, 512),
    "nub-hung": (25, 17, "Knob on the ceiling, Jjaro", hung(nub), 2.4, .3, 512),
    "whip": (25, 14, "Mast on the floor, Jjaro", whip, 4.0, .4, 512),
    "whip-hung": (25, 15, "Mast on the ceiling, Jjaro", hung(whip), 4.0, .4, 512),
    "warship": (25, 9, "The Pfhor's great ship", warship, 15.0, .15, 1024),
    "far-sun": (25, 10, "Sun", far_sun, 40.0, .3, 512),
    "night-planet": (25, 12, "Lh'owon from space", night_planet, 50.0, .4, 1024),
    "pfhor-skeleton": (26, 9, "Skeleton of an alien", pfhor_skeleton, 3.4, .4, 1024),
    "pfhor-mask": (26, 10, "A fighter's mask", pfhor_mask, 2.8, .3, 1024),
    "green-stuff": (26, 11, "Green slime", green_stuff, 3.2, .16, 512),
    "hunter-remains": (26, 12, "Remains of a hunter", hunter_remains, 4.4, .3, 1024),
    "ship-bones": (26, 13, "Bones, Pfhor ship", ship_bones, 2.6, .35, 512),
    "alien-sludge": (26, 18, "Red slime", alien_sludge, 3.8, .16, 1024),
    "supply-can-sewage": (24, 11, "Alien supply can, sewage levels", lambda: supply_can(RUST), 6.5, .25, 1024),
}


# those with parts that move, or with several looks: the poses for the picture's frames
POOLS = [f"Pool{k}" for k in range(4)]
MOVES = {"green-stuff": one_of(POOLS[:2], [POOLS[k // 2] for k in range(4)]), "alien-sludge": one_of(POOLS[:3], [POOLS[k // 2] for k in range(6)]),
         "filtration": turning(), "machine": rocking(), "rocks": one_of(("RocksA", "RocksB"), ("RocksA", "RocksA", "RocksB", "RocksB")),
         "puddles": one_of(POOLS, [POOLS[k // 2] for k in range(8)]), "pfhor-pieces": one_of(("PartA", "PartB"), ("PartA", "PartA", "PartB", "PartB")),
         "sewage-bones": one_of(("BonesA", "BonesB", "BonesC"), [f"Bones{k}" for k in "AABBCC"]), "crew-pieces": one_of(("CrewA", "CrewB"), ("CrewA", "CrewA", "CrewB", "CrewB")),
         "sewage-blood": one_of(POOLS[:3], [POOLS[k // 2] for k in range(6)]), "big-bones": one_of(("ChestA", "ChestB"), ("ChestA", "ChestA", "ChestB", "ChestB")),
         "junk": one_of(("JunkA", "JunkB"), ("JunkA", "JunkA", "JunkB", "JunkB")), "dark-dirt": one_of(("DirtA", "DirtB"), ("DirtA", "DirtB", "DirtA", "DirtB")),
         "bone-heap": one_of([f"Bones{k}" for k in range(3)], [f"Bones{k // 2}" for k in range(6)]), "blood-drops": one_of(POOLS[:2], [POOLS[k // 2] for k in range(4)])}

BACKDROPS = ("warship", "far-sun", "night-planet")


def make(name):
    collection, sequence, title, shape, voxel, keep, size = SCENERY[name]
    sdf.REACH = 3200 if name in BACKDROPS else 1240  # how far out the shape goes
    pieces = shape()[1]
    bones = ["Item"] + sorted({bone for _, _, _, _, *own in pieces for bone in own})
    rig = Skeleton({b: (None, (0, 0, 0)) for b in bones})
    parts = lambda: [Part(f, k, *bone or ["Item"], voxel=voxel, keep=keep, hard=38, scene=how.get("gloss") != kit.GLASS) for k, (f, _, _, how, *bone) in enumerate(pieces)]
    materials = [Material(colours, surface, **how) for _, colours, surface, how, *_ in pieces]
    return Creature("scenery-" + name, title, collection, rig, parts, {sequence: (title, MOVES.get(name) or lying())}, materials, size=size, fineness=0, backdrop=name in BACKDROPS)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in SCENERY]
    sys.argv[1:] = [a for a in sys.argv[1:] if a not in SCENERY]
    for name in names or SCENERY:
        make(name).main()
