"""What stands around the levels of the first game, modelled after its sprites (its own
Shapes collections 23 and 25). Laid out like scenery.py, in the pixels of the pictures.

python3 scenery1.py                 all of it, into the first game's plugin
python3 scenery1.py drum paper      only these; --out, --look and --close as for the creatures
"""
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, map_coordinates, maximum_filter
from scipy.spatial import cKDTree

import items1
import kit
import sdf
from items import HAZARD, IRON, SILVER, STEEL, WAX, Side, _inside, inks, lying, paint, ramp, stamp
from items1 import BLACK, GREY
from kit import A, Creature, Material, chain, noise, smooth
from rig import Part, Skeleton, turn
from scenery import VERMILION, curve, flat, lathe, one_of
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, torus, union

ENAMEL = ramp((10, 10, 10), (48, 47, 46), (112, 111, 109), (172, 171, 169), (222, 221, 219), (244, 243, 241))
STAIN = ramp((22, 12, 10), (76, 56, 50), (134, 106, 98), (186, 158, 148), (222, 202, 194))
RUSTED = ramp((12, 4, 3), (44, 20, 17), (84, 48, 43), (124, 84, 76), (168, 124, 112))
SHEET = ramp((60, 60, 60), (128, 128, 128), (176, 176, 176), (232, 232, 230), (252, 252, 250))
WARNING = ramp((70, 0, 2), (150, 0, 6), (176, 6, 10), (196, 186, 182), (230, 228, 224))
SHEEN = ramp((2, 2, 2), (14, 14, 15), (44, 44, 46), (110, 110, 112), (190, 190, 192), (240, 240, 240))
VERDANT = ramp((8, 16, 10), (28, 46, 32), (54, 84, 60), (92, 138, 100))


# ---- signs and stripes ----

def slanted(u, period, soft=.12):
    """Stripes, 0 or 1, with a narrow edge."""
    w = np.abs(u / period % 1 - .5) * 2
    return smooth(.5 - soft, .5 + soft, w)


def logo(u, v):
    """The ship's sign: a ring with a smaller ring in it that hangs on a short stem. u to the right, v down, the outer ring at 1."""
    d = np.hypot(u, v)
    inner = np.hypot(u - .10, v + .12)
    line = np.minimum(np.abs(d - .95), np.abs(inner - .52))
    stem = np.where((v > .36) & (v < .98), np.abs(u - .02), 9)
    return np.minimum(line, stem) < .06


# ---- barrels and gas cylinders ----

LID = 28.0, 28.4   # the middle of the lid and how far it reaches


def drum():
    """A waste barrel: white enamel over steel, rust running down from under its hoops, the ship's sign on its side."""
    s = Side(6.6, 28, 79.5)
    can = lathe(s, 28, [(25.0, 6.4), (25.6, 5.3), (27.5, 5.0), (28.3, 5.9), (28.3, 9.0), (27.5, 9.9), (25.2, 10.3), (25.2, 33.0), (27.5, 33.5), (28.4, 34.4), (28.4, 36.9), (27.7, 37.7),
                        (28.3, 38.4), (28.3, 40.5), (27.4, 41.4), (25.2, 41.9), (25.2, 68.0), (27.5, 68.5), (28.4, 69.4), (28.4, 72.6), (27.7, 73.4), (28.3, 74.2), (28.3, 78.4), (27.5, 79.5)], r=.5)

    def beaten(p):
        """Knocks and shallow dents between the hoops."""
        x, y, z = s.pixels(p)
        wall = smooth(11, 13, y) * smooth(32, 30, y) + smooth(43, 45, y) * smooth(67, 65, y)
        return (-5.5 * smooth(.56, .80, noise(p * .0095, 71)) - 1.6 * smooth(.6, .8, noise(p * .026, 72))) * wall
    can = bump(can, beaten)
    bung = union(cyl(5.0 * 6.6, s.at(0, 6.6)[1], s.at(0, 4.4)[1], center=(-11 * 6.6, -17 * 6.6), r=4, axis=1), k=1)
    teeth = [cyl(1.0 * 6.6, s.at(0, 5.2)[1], s.at(0, 3)[1], center=((-11 + 2.6 * np.sin(a)) * 6.6, (-17 + 2.6 * np.cos(a)) * 6.6), r=1, axis=1) for a in (.8, .8 + np.pi)]
    colours, lay, lies = inks(ENAMEL, STAIN, RUSTED, WAX, BLACK)
    word = stamp([("BIOWASTE", .0, -.06, .98)], 53, 9)

    def coat(p, n, ao, edge):
        x, y, z = s.pixels(p)
        dx, a = x - 28, np.arctan2(p[:, 0], p[:, 2])
        far = np.hypot(dx, z)
        shade = (.70 + .13 * (noise(p * .012, 73) - .5) + .07 * (noise(p * .07, 74) - .5)) * (.18 + .82 * ao ** 1.4) + .20 * np.clip(edge - .5, 0, 1)
        out = lay(0, shade)
        lid = (y < 7.2) & (n[:, 1] > .5) & (far < 25.4)
        # Runs of rust: how far down each one gets depends on the direction alone.
        across = np.stack([np.sin(a) * 6, np.cos(a) * 6, 0 * a], 1)
        runs = np.zeros(len(p))
        for top, seed, most in ((10.0, 75, 26), (41.4, 76, 24)):
            reach = most * smooth(.42, .86, noise(across * .8, seed)) * (.55 + .75 * noise(across * 2.6, seed + 10))
            runs = np.maximum(runs, np.where(y > top - 1, 1 - (y - top) / np.maximum(reach, .3), 0))
        runs = .95 * runs + .5 * (noise(p * [.10, .012, .10], 77) - .5) + .30 * (noise(p * .09, 78) - .5)
        blots = smooth(.60, .76, noise(p * .017, 79)) + .5 * (noise(p * .08, 80) - .5)
        # On the lid the rust sits in three pools, runs from the bung, and speckles between.
        spots = np.zeros(len(p))
        for u, w, r in ((10, -11, 4.6), (9, 4.6, 4.6), (15, 12.6, 3.4), (-2, 14, 2.4)):
            spots = np.maximum(spots, 1.25 - np.hypot(dx - u, z - w) / r)
        spots = np.maximum(spots, (1 - np.abs(dx + 11) / 3.4) * smooth(22, 0, z + 14) * (z > -16))
        spots = spots + .7 * (noise(p * .06, 81) - .5) + .9 * smooth(.66, .8, noise(p * .11, 82)) * smooth(18, 6, np.hypot(dx - 2, z - 11))
        rust = np.where(lid, spots, np.maximum(runs, blots * .62))
        hoops = np.any([(y > t) & (y < b) for t, b in ((4, 10.4), (32.8, 42.2), (67.8, 80))], axis=0) & ~lid
        rust = np.where(hoops, .14 + .8 * (noise(p * [.03, .12, .03], 83) - .42) + .55 * (1 - ao), rust)
        rust = rust + .34 * (noise(p * .22, 84) - .5) + .30 * (noise(p * .5, 85) - .5)
        out = np.where(rust > .28, lay(1, .92 * shade - .5 * (rust - .28)), out)
        out = np.where(rust > .62, lay(2, .30 + .62 * shade - .25 * (rust - .62)), out)
        # What is printed on both sides: a word in red at the foot, the sign to the right of the middle.
        for turned in (0, np.pi):
            b = (a - turned + np.pi) % (2 * np.pi) - np.pi
            out = np.where(word((b * 25.2 + 12.5) / 25, (y - 61.4) / 5.4) * (far > 24) * (rust < .7) > .5, lay(3, .40 * (.4 + .6 * ao)), out)
            out = np.where(logo((b * 25.2 - 15.6) / 8.6, (y - 21.6) / 9.0) & (far > 24) & (rust < .9), lay(4, .12), out)
        return np.where((ao < .3) & (far < 26.4), lay(4, .1), out)
    return s, [(can, colours, coat, dict(inks=lies, gloss=.42, relief=.15, grain=.25)),
               (cut(bung, *teeth, k=.4), items1.TRACE, kit.level(kit.metal, .1, .8), dict(gloss=.5, relief=.2, grain=.4, voxel=2.0))]


def bottle():
    """A gas cylinder: a polished dome, two labels with warning stripes, and a steel waist between two hoops."""
    s = Side(6.8, 15, 79)
    dome = lathe(s, 15, curve([(.2, .2), (4.6, .9), (8.6, 3.0), (11.4, 6.6), (12.5, 10.4), (12.6, 13.4)]))
    collar = lathe(s, 15, [(12.7, 10.8), (13.6, 11.2), (14.4, 12.4), (14.6, 15.0)])
    body = lathe(s, 15, [(14.6, 13.6), (15.3, 14.4), (15.3, 34.0), (15.0, 34.6), (14.4, 35), (14.4, 36.2), (15.1, 36.6), (15.3, 37.6), (15.3, 40.2), (14.9, 41.2), (13.9, 41.7), (13.8, 51.0), (14.9, 51.5),
                         (15.3, 52.4), (15.3, 55.2), (14.9, 56.2), (14.1, 56.6), (14.1, 58.4), (14.8, 58.8), (15.3, 59.6), (15.3, 78.0), (14.6, 79)], r=.4)
    colours, lay, lies = inks(STEEL, HAZARD, WARNING, VERDANT, IRON)
    print_ = stamp([("COMPRESSED", .02, .04, .23), ("DO NOT PUNCTURE", .02, .38, .165), ("KEEP UPRIGHT", .02, .64, .165)], 46, 22)

    def mirror(p, n, ao, edge):
        """The polished dome: bright, with a dark room in it."""
        a = np.arctan2(n[:, 0], n[:, 2])
        dark = np.maximum(np.exp(-(((a - .75) / .42) ** 2)), np.exp(-(((np.abs(a + .75) - np.pi) / .42) ** 2))) * smooth(.98, .80, n[:, 1]) * smooth(.12, .40, n[:, 1])
        return (.64 - .54 * dark + .06 * (noise(p * .03, 90) - .5)) * (.45 + .55 * ao)

    def labelled(p, n, ao, edge):
        x, y, z = s.pixels(p)
        a = np.arctan2(p[:, 0], p[:, 2])
        b = (a + np.pi / 2) % np.pi - np.pi / 2                    # both sides are the same
        steel = kit.level(kit.metal, .12, .85)(p, n, ao, edge)
        out = lay(0, steel)
        moss = noise(p * .022, 91) + .35 * noise(p * .09, 92)
        out = np.where((moss > .80) & (y > 33.6) & (y < 60), lay(3, .15 + .9 * steel), out)
        worn = (1 + .16 * (noise(p * .08, 93) - .5)) * (.35 + .65 * ao)
        scraped = noise(p * .05, 94) + .5 * noise(p * .17, 95) > 1.02
        for top, low in ((15.0, 33.6), (59.8, 78.0)):
            on = (y > top) & (y < low) & ~scraped
            slope = b * 15.3
            warn = slanted(slope + y, 5.4)
            out = np.where(on, lay(1, np.where(warn > .5, .88, .14) * worn), out)
            front = on & (np.abs(b) < .62)
            red = slanted(slope * .72 + y, 5.2) > .62
            ink = print_((b + .56) / 1.12, (y - top - 2) / (low - top - 4)) > .5
            field = np.where(red, .36, .93)
            out = np.where(front, lay(2, np.where(ink, .05, field) * worn), out)
            out = np.where(on & (np.minimum(y - top, low - y) < .5), lay(4, .3), out)
        return np.where((ao < .35), lay(4, .15), out)
    return s, [(dome, SILVER, mirror, dict(gloss=.85, relief=0, grain=.04)),
               (collar, RUSTED, kit.level(kit.metal, .1, .85), dict(gloss=.4, relief=.2, grain=.3)),
               (body, colours, labelled, dict(inks=lies, gloss=.45, relief=0, grain=.12))]


# ---- paper ----

def sheet(across, along, yaw, lift=0.0, seed=1, torn=None):
    """A printed sheet of paper on the floor, its edges curled up a little: the shape and its print."""
    c, k = np.cos(np.radians(yaw)), np.sin(np.radians(yaw))
    half = A([94.0, 161.0])

    def own(p):
        x, z = p[:, 0] - across, p[:, 2] - along
        return c * x - k * z, k * x + c * z

    def height(a, b):
        curl = 15 * smooth(.62, 1.05, np.abs(a) / half[0]) * smooth(.35, 1.0, np.abs(b) / half[1]) * noise(np.stack([np.sign(a) * 3.1, np.sign(b) * 5.3, 0 * a], 1) + seed, seed)
        return lift + 2.5 + curl + 4.5 * noise(np.stack([a, b, 0 * a], 1) * .011, seed + 5)

    def f(p):
        a, b = own(p)
        d = np.maximum(np.maximum(np.abs(a) - half[0], np.abs(b) - half[1]), np.abs(p[:, 1] - height(a, b)) - 2.0)
        if torn:
            d = np.maximum(d, torn(a, b))
        return d * .7
    r = float(np.hypot(*half)) + 6
    f.bounds = (A([across - r, -4 + lift, along - r]), A([across + r, 34 + lift, along + r]))
    f.haste = 2
    # A page with a heading, two columns, a picture and a table.
    dice = np.random.default_rng(seed)
    bars = [(.08, .05, .62, .085)]
    for column in (.08, .54):
        for row in np.arange(.12, .40, .021):
            bars.append((column, row, column + .38 * (1 if dice.random() < .8 else dice.uniform(.3, .8)), row + .010))
    bars += [(.08, .56, .46, .74)] + [(.54, row, .54 + .38 * dice.uniform(.7, 1), row + .010) for row in np.arange(.56, .92, .021)]
    bars += [(.08, row, .46, row + .007) for row in np.arange(.77, .93, .026)]
    page = stamp([], 80, 137, bar=bars)

    def printed(p, n, ao, edge):
        a, b = own(p)
        ink = page(a / (2 * half[0]) + .5, b / (2 * half[1]) + .5) * (n[:, 1] > .3)
        white = .80 + .10 * (noise(p * .02, seed + 7) - .5) + .14 * n[:, 1]
        return np.where(ink > .5, .24 + .10 * noise(p * .2, 3), white) * (.45 + .55 * ao)
    return f, printed


def paper():
    """Loose sheets on the floor: one, one that is torn to pieces, and a few on top of each other."""
    def scraps(a, b):
        """Pieces with ragged gaps between them."""
        q = np.stack([a, b, 0 * a], 1)
        rag = 26 * (noise(q * .03, 5) - .5) + 9 * (noise(q * .12, 6) - .5)
        near = np.min([np.abs(a * np.cos(t) + b * np.sin(t) - at + rag) for t, at in ((.25, 30), (1.35, 62), (1.9, -52))], axis=0)
        hole = np.minimum(np.hypot((a - 66) / 1.0, (b - 70) / 1.5) - 34 + rag, np.hypot(a + 74, (b + 30) / 1.4) - 24 + rag)
        return -np.minimum(near - 5, hole)
    how = dict(gloss=.12, relief=0, grain=.03)
    lean = 47
    sheets = [("SheetA", sheet(0, 0, lean, seed=1)), ("SheetB", sheet(0, 0, lean, seed=2, torn=scraps)),
              ("SheetC", sheet(-40, 30, lean, seed=3)), ("SheetC", sheet(52, -34, -38, 6, seed=4)), ("SheetC", sheet(10, 60, 80, 12, seed=5, torn=lambda a, b: b - 40 + 14 * noise(np.stack([a, b, 0 * a], 1) * .04, 8)))]
    return None, [(f, SHEET, printed, how, bone) for bone, (f, printed) in sheets]


# ---- the crate, the orb ----

def crate():
    """A sealed crate for something alive: a plated steel box that hangs in a frame of white tubes, a red sign on a black screen in front."""
    s = Side(6.7, 0, 0)
    far, up, low = 31.5, -66.0, 0.0
    corners = [(x, y, z) for x in (-far, far) for y in (up + 2.6, low - 2.6) for z in (-far, far)]
    edges = [(a, b) for i, a in enumerate(corners) for b in corners[i + 1:] if sum(u != v for u, v in zip(a, b)) == 1 and not (a[0] != b[0] and a[1] > -20)]     # none below at the front and the back
    bars = union(*[cone(tuple(s.at(*a)), tuple(s.at(*b)), 2.3 * 6.7, 2.3 * 6.7) for a, b in edges], k=2)
    knobs = union(*[s.ball(x, y, 3.2, 3.2, 3.2, z=z) for x, y, z in corners])
    sleeves = []
    for a, b in edges:
        a, b = A(a), A(b)
        for t in (.30, .70):
            m, d = a + (b - a) * t, (b - a) / np.linalg.norm(b - a) * .45
            sleeves.append(cone(tuple(s.at(*(m - d))), tuple(s.at(*(m + d))), 2.9 * 6.7, 2.9 * 6.7))
    cx, top, bottom, h = 0, -56.5, -9.5, 23.5
    whole = box((h * 6.7,) * 3, tuple(s.at(cx, (top + bottom) / 2)), r=8)
    grooves = []
    for yaw in (0, 90, 180, 270):
        def g(x0, y0, x1, y1, deep, yaw=yaw):
            """A groove in one of its faces, measured from the face's upper left corner."""
            q = place(box((abs(x1 - x0) / 2 * 6.7, abs(y1 - y0) / 2 * 6.7, deep * 6.7), r=1), at=(((x0 + x1) / 2 - h) * 6.7, s.at(0, top + (y0 + y1) / 2)[1], h * 6.7))
            return place(q, ry=yaw)
        rim = [(3.2, 3.2, 43.8, 4.0), (3.2, 43.0, 43.8, 43.8), (3.2, 3.2, 4.0, 43.8), (43.0, 3.2, 43.8, 43.8)]
        inner = [(8.2, 6.4, 9.0, 41.4), (12.8, 6.4, 13.6, 41.4), (33.6, 6.4, 34.4, 41.4), (38.6, 6.4, 39.4, 41.4), (8.2, 39.6, 13.4, 40.4), (33.8, 39.6, 39.2, 40.4), (15.2, 3.4, 15.8, 6.6), (28.4, 3.4, 29.0, 6.6),
                 (15.2, 40.4, 15.8, 43.4), (28.4, 40.4, 29.0, 43.4), (0, 17.4, 3.4, 18.2), (43.6, 17.4, 47, 18.2), (0, 31, 3.4, 31.8), (43.6, 31, 47, 31.8)]
        grooves += [g(*q, 1.0) for q in rim + inner] + [g(15.4, 7.0, 30.8, 8.9, 2.6), g(15.4, 37.2, 30.8, 39.2, 2.6)]
    screen_at = lambda k: place(box((5.6 * 6.7, 5.1 * 6.7, 1.6 * 6.7), r=1.5), at=(-2.0 * 6.7, s.at(0, top + 18.6)[1], k * h * 6.7))
    dial_at = lambda k, more=0: place(box(((2.3 + more) * 6.7, (1.9 + more) * 6.7, 1.0 * 6.7), r=1), at=(k * 5.6 * 6.7, s.at(0, top + 28.6)[1], k * h * 6.7))
    whole = cut(whole, *grooves, screen_at(1), screen_at(-1), dial_at(1), dial_at(-1), k=.5)
    frame = cut(union(*[place(box((6.8 * 6.7, 6.3 * 6.7, .9 * 6.7), r=1.5), at=(-2.0 * 6.7, s.at(0, top + 18.6)[1], k * h * 6.7)) for k in (-1, 1)], *[dial_at(k, .7) for k in (-1, 1)]),
                *[place(box((5.3 * 6.7, 4.8 * 6.7, 20), r=1), at=(-2.0 * 6.7, s.at(0, top + 18.6)[1], k * h * 6.7)) for k in (-1, 1)],
                *[place(box((2.2 * 6.7, 1.8 * 6.7, 20), r=1), at=(k * 5.6 * 6.7, s.at(0, top + 28.6)[1], k * h * 6.7)) for k in (-1, 1)], k=.3)
    glass = union(*[place(box((5.6 * 6.7, 5.1 * 6.7, .35 * 6.7), r=.5), at=(-2.0 * 6.7, s.at(0, top + 18.6)[1], k * (h - .8) * 6.7)) for k in (-1, 1)],
                  *[place(box((2.3 * 6.7, 1.9 * 6.7, .35 * 6.7), r=.5), at=(k * 5.6 * 6.7, s.at(0, top + 28.6)[1], k * (h - .5) * 6.7)) for k in (-1, 1)], k=0)
    mounts = union(*[cone(tuple(s.at(x * 20, y0, z * 20)), tuple(s.at(x * 29.6, y1, z * 29.6)), 2.0 * 6.7, 1.4 * 6.7) for x in (-1, 1) for z in (-1, 1) for y0, y1 in ((-52, up + 4.4), (-14, low - 4.4))])

    def biohazard(u, v):
        """Three open rings round a small one. u right, v down, 1 across its reach."""
        out = np.zeros(len(u), bool)
        for a in (-90, 30, 150):
            q = u - .42 * np.cos(np.radians(a)), v - .42 * np.sin(np.radians(a))
            r = np.hypot(*q)
            outward = np.hypot(q[0] - .27 * np.cos(np.radians(a)), q[1] - .27 * np.sin(np.radians(a)))
            out |= (r < .50) & (outward > .37)
        return out & (np.hypot(u, v) > .13)
    lights, shade_of, lights_lie = inks(items1.SCREEN, WAX)

    def shown(p, n, ao, edge):
        x, y, z = p[:, 0] / 6.7, s.pixels(p)[1], p[:, 2]
        u = np.where(z > 0, 1, -1) * (x + 2.0 * np.sign(z) * np.sign(z))
        sign = biohazard((x + 2.0) / 4.7, -(y - (top + 18.2)) / 4.7) & (np.abs(n[:, 2]) > .6)
        return np.where(sign, shade_of(1, .70), shade_of(0, .10 + .40 * ((np.abs(y - top - 28.6) < .35) & (np.abs(u) > 3.6))))
    colours, lay, lies = inks(GREY, WAX, ramp((60, 34, 30), (124, 88, 80), (176, 140, 130)))

    def plated(p, n, ao, edge):
        """Brushed plates with lighter edges, and two lines of small print under the screen."""
        x, y, z = p[:, 0] / 6.7, s.pixels(p)[1], p[:, 2]
        steel = (.44 + .10 * (noise(p * .02, 101) - .5) + .10 * (noise(p * [.25, .04, .25], 102) - .5) + .52 * np.clip(edge - .45, 0, 1)) * (.15 + .85 * ao ** 1.3)
        side = np.sign(z) * (np.abs(n[:, 2]) > .8)
        u = x * side
        text = noise(np.stack([np.floor(x * 2.2), 0 * x, 0 * x], 1) * 3.7 + 9, 103) > .45
        out = lay(0, steel)
        out = np.where((side != 0) & (u > -7.4) & (u < -.4) & (np.abs(y - top - 27.4) < .8) & text, lay(2, .5), out)
        return np.where((side != 0) & (u > -6.6) & (u < -3) & (np.abs(y - top - 30.6) < .5), lay(1, .72), out)
    tubes, tone, tubes_lie = inks(ENAMEL, HAZARD, WARNING)

    def taped(p, n, ao, edge):
        """White tubes, each with a length of warning tape round its middle."""
        q = np.stack([p[:, 0], p[:, 1] - 33 * 6.7, p[:, 2]], 1) / 6.7
        axis = np.argmin(np.abs(np.abs(q) - [far, 30.4, far]) < 4.2, axis=1)   # the way the tube runs
        along = np.take_along_axis(q, axis[:, None], 1)[:, 0]
        round_ = q.sum(1) - along
        coat = .72 + .12 * (noise(p * .02, 104) - .5)
        soot = noise(p * .03, 105) + .4 * noise(p * .11, 106) > .92
        out = tone(0, np.where(soot, .32, coat) * (.3 + .7 * ao))
        on, worn = np.abs(along) < 12.0, (.4 + .6 * ao) * (1 + .1 * (noise(p * .1, 107) - .5))
        out = np.where(on, tone(1, np.where(slanted(along + .8 * round_, 4.6) > .5, .88, .12) * worn), out)
        return np.where(np.abs(along) < 4.4, tone(2, np.where(slanted(along + .8 * round_, 3.0) > .5, .36, .92) * worn), out)
    return s, [(bars, tubes, taped, dict(inks=tubes_lie, gloss=.45, relief=0, grain=.12)),
               (knobs, ENAMEL, kit.level(paint, .3, 1.05), dict(gloss=.6, relief=0, grain=.06, voxel=2.6, keep=.45)),
               (union(union(*sleeves), mounts, k=0), IRON, kit.level(kit.metal, .1, .85), dict(gloss=.45, relief=0, grain=.12)),
               (whole, colours, plated, dict(inks=lies, gloss=.42, relief=0, grain=.12)),
               (frame, GREY, kit.level(kit.metal, .3, 1.0), dict(gloss=.5, relief=0, grain=.1)),
               (glass, lights, shown, dict(inks=lights_lie, gloss=.8, glow=lambda v: .55 * smooth(.6, .7, v), relief=0, grain=0))]


def orb():
    """A ball of black polished steel with a bright band set in a groove round its middle."""
    s = Side(8, 21.5, 42.4)
    c = tuple(s.at(21.5, 21.4))
    ball = cut(ellipsoid((21.2 * 8,) * 3, c), place(torus(21.4 * 8, 1.05 * 8, axis=1), at=tuple(s.at(21.5, 23.0))), k=1.5)
    band = lathe(s, 21.5, [(20.4, 22.5), (21.2, 22.55), (21.2, 23.4), (20.4, 23.45)], r=.1)

    def steel(p, n, ao, edge):
        lit = n @ np.float32([-.45, .85, .28])                    # a wide soft light from the upper left
        return (.10 + .86 * smooth(.0, .95, lit) ** 1.25 + .05 * (noise(p * .012, 111) - .5)) * (.2 + .8 * ao)
    return s, [(ball, SHEEN, steel, dict(gloss=.88, relief=0, grain=.04)),
               (band, SILVER, kit.level(paint, .4, 1.1), dict(gloss=.8, glow=.25, relief=0, grain=0, voxel=2.6, keep=.16))]


# ---- the satellite dish, the escape pod ----

COPPERY = ramp((18, 6, 4), (56, 30, 26), (98, 66, 60), (140, 102, 92), (198, 160, 144), (255, 222, 180))
UMBER = ramp((12, 4, 4), (42, 24, 22), (84, 58, 53), (124, 90, 82), (170, 132, 120))
GUNGREY = ramp((10, 11, 14), (30, 32, 38), (52, 54, 62), (80, 82, 94), (124, 128, 148))
PORCELAIN = ramp((70, 70, 72), (140, 140, 142), (190, 190, 190), (226, 226, 226), (252, 252, 252))
MAROON = ramp((2, 1, 1), (12, 4, 4), (30, 12, 12), (62, 40, 39), (120, 104, 104), (214, 206, 206))
HULL = ramp((3, 4, 4), (14, 15, 15), (28, 30, 30), (46, 48, 48), (78, 82, 82), (120, 122, 122))
GOLD = ramp((44, 24, 6), (124, 76, 26), (206, 140, 70), (255, 208, 144), (255, 244, 224))


def dish():
    """The communications dish: a white bowl with a horn in it on a dark ribbed housing, over a turntable with a striped rim and a copper ball on each arm."""
    s = Side(6.6, 95.5, 190.5)
    px = 6.6
    # The bowl looks to the right of the viewer. across: to its left, up, and out along its axis, from where the horn stands in it.
    turned, seat = turn(yaw=43, pitch=-3), s.at(124, 62, 30)
    on = lambda a, b, c: tuple(seat + turned @ (A([a, b, c], float) * px))

    def local(p):
        return ((p - seat) @ turned).T / px

    def spun(outline, r=.4):
        """Turned about the axis of the bowl: outline is (radius, how far out along it)."""
        ring = A([(0, outline[0][1]), *outline, (0, outline[-1][1])], float)
        ring = np.concatenate([ring, (ring * A([-1, 1]))[::-1]])
        def f(p):
            a, b, c = local(p)
            return _inside(ring, np.stack([np.hypot(a, b), c], 1)) * px
        wide = max(q for q, _ in outline) + 2
        ends = A([on(x, y, z) for x in (-wide, wide) for y in (-wide, wide) for z in (min(q for _, q in outline) - 2, max(q for _, q in outline) + 2)])
        f.bounds = ends.min(0), ends.max(0)
        return f
    deep = lambda q: 20.5 * (q / 63.0) ** 2
    bowl = spun([(q, deep(q)) for q in np.linspace(2, 62.6, 16)] + [(63.4, 20.8), (63.4, 19.4)] + [(q, deep(q) - 1.9) for q in np.linspace(62, 2, 14)])
    shell = spun([(20, -1.2), (40, deep(40) - 2.6), (61.6, 17.4), (61.9, 21.6), (62.8, 22.4), (65.6, 22.2), (66.8, 20.6), (67.2, 17.6), (67.0, 13.4), (64, 11.6), (55, 6.4), (45, 1.6), (36, -2.6), (27, -7), (22, -10)])
    housing = spun([(24, -3.4), (27.5, -4.4), (27.5, -12), (24.8, -13), (24.8, -24), (26.4, -25), (26.4, -34), (24.0, -35), (24.0, -46), (25.6, -47), (25.6, -55), (22.4, -56.4), (22.4, -66), (19.4, -68.4)])
    knobs, teeth = [], []
    for a in (0, 90, 180, 270):
        x, y = 14.2 * np.sin(np.radians(a)), 14.2 * np.cos(np.radians(a))
        knobs.append(union(cone(on(x, y, -64), on(x, y, -77), 7.2 * px, 7.2 * px), cone(on(x, y, -76), on(x, y, -79.5), 5.2 * px, 5.2 * px), k=2))
        teeth += [cone(on(x + 7.3 * np.sin(t), y + 7.3 * np.cos(t), -70), on(x + 7.3 * np.sin(t), y + 7.3 * np.cos(t), -82), .75 * px, .75 * px) for t in np.arange(12) * np.pi / 6]
    knobs = cut(union(*knobs), *teeth, k=1)
    # Panels on the housing: grooves along it.
    slots = [cone(on(26.6 * np.sin(t), 26.6 * np.cos(t), -36), on(24.6 * np.sin(t), 24.6 * np.cos(t), -66), 1.0 * px, 1.0 * px) for t in np.arange(10) * np.pi / 5 + .2]
    windows = [cone(on(25.6 * np.sin(t), 25.6 * np.cos(t), -16), on(25.6 * np.sin(t), 25.6 * np.cos(t), -21), 2.6 * px, 2.6 * px) for t in np.arange(10) * np.pi / 5 + .5]
    housing = cut(housing, *slots, *windows, k=1)
    stalk = union(cone(on(0, 0, -1), on(0, 0, 21), 4.6 * px, 3.4 * px), cone(on(0, 0, .4), on(0, 0, 2.6), 6.4 * px, 5.6 * px), k=2)
    horn = union(cone(on(0, 0, 19), on(0, 0, 48), 9.0 * px, 9.0 * px), *[cone(on(0, 0, z), on(0, 0, z + 3.4), 10.2 * px, 10.2 * px) for z in (22, 30, 38)], k=2)
    lip = cut(cone(on(0, 0, 46), on(0, 0, 53), 10.6 * px, 10.6 * px), cone(on(0, 0, 45), on(0, 0, 60), 5.6 * px, 5.6 * px), k=2)
    strut = cone(on(0, -9.6, 48), on(-1.0, -61.4, 19.6), .9 * px, .9 * px)

    table = lathe(s, 95.5, [(16.6, 84), (16.6, 98.4), (28, 99), (28.4, 100), (28.4, 107.6), (28, 108)])
    plate_ = lathe(s, 95.5, [(37, 107.6), (38.2, 108.6), (38.2, 116.8), (37.6, 117.6), (38.6, 118.0), (38.6, 119.2), (37, 119.8)])
    neck = lathe(s, 95.5, [(28.4, 119.6), (28.4, 134), (29.2, 134.6), (29.2, 137.4), (28, 138)])
    neck = cut(neck, *[place(box((3.4 * px, 4.2 * px, 3 * px), r=3), at=(29.4 * px * np.sin(t), s.at(0, 129.4)[1], 29.4 * px * np.cos(t)), ry=np.degrees(t)) for t in np.arange(8) * np.pi / 4 + .1], k=1)
    rim = lathe(s, 95.5, [(37.4, 137.6), (38.2, 138.2), (38.2, 148.0), (38.8, 148.5), (38.8, 151.0), (37.6, 152.4), (30, 152.6)])
    foot = lathe(s, 95.5, [(28.6, 151.8), (28.6, 158.4), (27.6, 159.6), (17, 160)])
    post = lathe(s, 95.5, [(16.4, 158), (16.4, 189.4), (15.6, 190.5)])
    flutes = [cone((16.8 * px * np.sin(t), s.at(0, 160)[1], 16.8 * px * np.cos(t)), (16.8 * px * np.sin(t), s.at(0, 200)[1], 16.8 * px * np.cos(t)), 1.5 * px, 1.5 * px) for t in np.arange(8) * np.pi / 4 + .15]
    strips = union(*[place(box((1.2 * px, 15 * px, .8 * px), r=1.5), at=(16.3 * px * np.sin(t), s.at(0, 174)[1], 16.3 * px * np.cos(t)), ry=np.degrees(t)) for t in np.arange(8) * np.pi / 4 + .54])
    yoke = union(cone(tuple(s.at(95.5, 98)), on(0, -20, -38), 13 * px, 10 * px), k=1)

    arm = turn(yaw=-17) @ A([1.0, 0, 0])
    middle = s.at(95.5, 129)
    arms = union(*[cone(tuple(middle + arm * k * 20 * px), tuple(middle + arm * k * 52 * px), 7.4 * px, 7.4 * px) for k in (-1, 1)])
    collars = union(*[cone(tuple(middle + arm * k * 27 * px), tuple(middle + arm * k * 33 * px), 9.4 * px, 8.6 * px) for k in (-1, 1)])
    balls = union(*[ellipsoid((24 * px,) * 3, tuple(middle + arm * k * 71 * px)) for k in (-1, 1)])
    mirror_at = A(on(0, 0, -112)) + [0, -11 * px, 0]
    mirror = ellipsoid((18.2 * px,) * 3, tuple(mirror_at))
    link = cone(on(0, -4, -66), tuple(mirror_at), 3.4 * px, 3.4 * px)

    seams = lambda t: np.abs((t / (np.pi / 4)) % 1 - .5) * (np.pi / 4)

    def white(p, n, ao, edge):
        """The bowl's inside: smooth and white, with fine joints between its eight leaves, darker toward the horn's foot."""
        a, b, c = local(p)
        q, t = np.hypot(a, b), np.arctan2(a, b)
        v = .95 + .16 * smooth(-40, 30, b + .5 * a) + .04 * (noise(p * .006, 121) - .5)
        v = v - .30 * (seams(t) * q < .34) * (q > 7) - .30 * smooth(8, 6, q)
        # The shadow that the horn throws up the bowl.
        w = np.hypot((a - 7.5 * smooth(4, 30, b)) / np.interp(b, [2, 9, 15, 36, 42], [5, 5, 10.5, 10.5, 5]), 0)
        shade = smooth(1.06, .94, w) * smooth(0, 3, b) * smooth(43, 40, b)
        return v * (1 - .62 * shade) * (.9 + .1 * ao)

    def ball_skin(p, n, ao, edge):
        """Old copper with a pitted bloom."""
        return (.46 + .20 * n[:, 1] + .14 * (noise(p * .018, 122) - .5) + .09 * (noise(p * .12, 123) - .5)) * (.35 + .65 * ao)

    def two_skies(p, n, ao, edge):
        """A polished ball: the sky above, the copper ground below."""
        up = n[:, 1]
        return np.where(up > .02, sky(0, .55 + .42 * smooth(.55, .0, up)), np.where(up > -.14, sky(2, .95), sky(1, .25 + .75 * smooth(-.35, -.95, up))))
    mirrored, sky, skies = inks(ramp((50, 52, 72), (84, 86, 112), (130, 132, 170), (184, 186, 224)), ramp((60, 34, 30), (112, 78, 70), (170, 150, 142), (214, 212, 210)), PORCELAIN)
    striped, lay, lies = inks(GREY, HAZARD)

    def warned(p, n, ao, edge):
        x, y, z = s.pixels(p)
        t = np.arctan2(p[:, 0], p[:, 2])
        coat = kit.level(kit.metal, .2, .85)(p, n, ao, edge)
        band = (y > 139) & (y < 147.4) & (np.abs(n[:, 1]) < .5)
        plain = np.abs((t / (np.pi / 3)) % 1 - .5) > .39                # bare metal between the pieces of tape
        worn = (.4 + .6 * ao) * (1 + .12 * (noise(p * .06, 124) - .5))
        return np.where(band & ~plain, lay(1, np.where(slanted(t * 38.2 + y, 6.4) > .5, .86, .14) * worn), lay(0, coat))
    umber = lambda p, n, ao, edge: (.40 + .26 * (noise(p * [.05, .004, .05], 125) - .5) + .22 * (noise(p * .014, 126) - .5) + .4 * np.clip(edge - .5, 0, 1)) * (.2 + .8 * ao ** 1.3)
    dark = lambda *a: .42 * umber(*a)
    slate = kit.level(kit.plate, .08, .8)
    return s, [(bowl, PORCELAIN, white, dict(gloss=.55, relief=0, grain=.03, voxel=6.0, keep=.22)),
               (shell, GUNGREY, slate, dict(gloss=.5, relief=.2, grain=.2, voxel=7.0, keep=.2)),
               (housing, GUNGREY, slate, dict(gloss=.45, relief=.2, grain=.25)),
               (knobs, GUNGREY, kit.level(kit.metal, .1, .8), dict(gloss=.5, relief=.2, grain=.2)),
               (stalk, UMBER, umber, dict(gloss=.45, relief=.2, grain=.2)),
               (horn, GUNGREY, slate, dict(gloss=.5, relief=.2, grain=.2)),
               (lip, PORCELAIN, kit.level(paint, .3, 1.1), dict(gloss=.5, relief=0, grain=.05)),
               (strut, GUNGREY, kit.level(paint, .0, .3), dict(gloss=.4, relief=0, grain=.05, voxel=2.6, keep=.3)),
               (union(table, yoke), UMBER, dark, dict(gloss=.4, relief=.2, grain=.25)),
               (plate_, GREY, kit.level(kit.metal, .1, .85), dict(gloss=.6, relief=0, grain=.15)),
               (union(neck, foot, cut(post, *flutes, k=1)), UMBER, umber, dict(gloss=.4, relief=.2, grain=.25)),
               (strips, GREY, kit.level(kit.metal, .2, .9), dict(gloss=.55, relief=0, grain=.1)),
               (rim, striped, warned, dict(inks=lies, gloss=.45, relief=0, grain=.12)),
               (arms, PORCELAIN, kit.level(paint, .1, 1.0), dict(gloss=.6, relief=0, grain=.08)),
               (union(collars, link), GUNGREY, kit.level(kit.metal, .1, .7), dict(gloss=.5, relief=0, grain=.12)),
               (balls, COPPERY, ball_skin, dict(gloss=.86, relief=0, grain=.1, voxel=8.0, keep=.25)),
               (mirror, mirrored, two_skies, dict(inks=skies, gloss=.88, relief=0, grain=0))]


def pod():
    """The escape pod: a dark round hull that leans back, a deep red canopy between two pistons, a warning board under it, and two skids that end in steel balls."""
    px = 6.5
    at = lambda x, y, z: A([x * px, (y + 19.5) * px, (z + 45) * px], float)
    own = lambda p: (p[:, 0] / px, p[:, 1] / px - 19.5, p[:, 2] / px - 45)
    ball = lambda x, y, z, a, b, c: ellipsoid((a * px, b * px, c * px), tuple(at(x, y, z)))
    bar = lambda a, b, r, q=None: cone(tuple(at(*a)), tuple(at(*b)), r * px, (q or r) * px)
    block = lambda x, y, z, a, b, c, r=1.0, pitch=0: place(box((a * px, b * px, c * px), r=r * px), at=tuple(at(x, y, z)), rx=pitch)

    # The hull: an egg whose top leans back.
    centre, lean = (0, 76, -53), -.25

    def egg(p):
        x, y, z = own(p)
        z = z - centre[2] - lean * (y - centre[1])
        q = np.stack([x / 57, (y - centre[1]) / 94, z / 62], 1)
        d = (np.abs(q) ** 2.25).sum(1) ** (1 / 2.25)
        return (d - 1) * 57 * px * .8
    egg.bounds = tuple(at(-60, -16, -152)), tuple(at(60, 174, 40))
    # Grooves over its top from front to back, and joints round its sides.
    over = [bar((x, 152, -26), (x, 171, -84), 1.0) for x in np.arange(-24, 25, 6)]

    def lines(p):
        x, y, z = own(p)
        w = z - lean * (y - 76)
        a = np.abs(w + 58 + 10 * np.sin(y * .03)) - .5
        b = np.where(np.abs(x) > 20, np.abs(y - 96 - .32 * (w + 58)) - .5, 9)
        c = np.where((np.abs(x) > 20) & (w < -58), np.abs(y - 40) - .5, 9)
        return -3.2 * smooth(.9, .1, np.minimum(np.minimum(a, b), c))
    hull = bump(egg, lines)

    profile = A([(26, 30), (25.5, 46), (12, 95), (-3, 148), (-10, 153), (-70, 152), (-80, 60), (-60, 8), (4, 4), (14, 12)], float)
    def slab(half, grow, r, lines=profile):
        """The canopy's side view, as wide as half, with round edges."""
        def f(p):
            x, y, z = own(p)
            d = _inside(lines, np.stack([z, y], 1)) - grow + r
            e = np.abs(x) - half + r
            return (np.minimum(np.maximum(d, e), 0) + np.hypot(np.maximum(d, 0), np.maximum(e, 0)) - r) * px
        f.bounds = tuple(at(-half - 1, lines[:, 1].min() - 2, lines[:, 0].min() - 2)), tuple(at(half + 1, lines[:, 1].max() + 2, lines[:, 0].max() + 2))
        return f
    canopy = slab(27.5, 0, 9)
    frame = cut(slab(31.0, 1.2, 4), slab(24.5, 9, 9), k=1)
    hull = cut(hull, slab(31.6, 1.4, 4), k=2)

    beam = union(block(0, 155, -13, 25, 5.5, 13, 2.5, 12), block(0, 149, -4, 23, 6, 6.5, 1.5, 14), block(-23.5, 148, -7, 4, 8, 8, 2, 12), block(23.5, 148, -7, 4, 8, 8, 2, 12), k=1.5)
    lamp = place(box((17.6 * px, 4.4 * px, 3 * px), r=2.6 * px), at=tuple(at(0, 146.4, 1.4)), rx=12)
    beam = cut(beam, place(box((18.4 * px, 5.2 * px, 5 * px), r=2 * px), at=tuple(at(0, 146.4, 2.6)), rx=12), k=1)
    joint, sleeve, rod, piston, bands = [], [], [], [], []
    for k in (-1, 1):
        x = 31.5 * k
        top, low = A([x, 149, 1.5]), A([x, 50, 30.0])
        way = lambda t: tuple(top + (low - top) * t)
        joint += [ball(*top, 6.0, 6.0, 6.0), bar(tuple(top), (x * .86, 156, -14), 3.0, 4.4)]
        sleeve.append(bar(way(.03), way(.135), 4.9))
        bands.append(bar(way(.10), way(.115), 5.15))
        rod.append(bar(way(.12), way(.27), 2.3))
        piston.append(union(bar(way(.24), way(.98), 4.2), bar(way(.235), way(.255), 4.7), k=.5))
    board = block(0, 44, 29.4, 33, 11.5, 1.6, .8, 0)
    sill = union(block(0, 27, 21, 27, 4, 7, 1.5), block(0, 30.6, 24, 29, 2, 4, 1), k=1)
    stays = union(*[bar((k * 29, 32, 24), (k * 34, 13, 4), 4.0, 5.0) for k in (-1, 1)], *[bar((k * 34, 8, -20), (k * 30, 24, -34), 7.0) for k in (-1, 1)], *[bar((k * 34, 6, -66), (k * 26, 20, -62), 7.0) for k in (-1, 1)], k=2)
    feet = union(*[ball(k * 36, 0, 0, 19.5, 19.5, 19.5) for k in (-1, 1)])
    skids = union(*[bar((k * 36, -4, -6), (k * 36, -4, -86), 14.6) for k in (-1, 1)])
    slots, blades, glows = [], [], []
    for k in (-1, 1):
        for (y0, z0), (y1, z1), x0, x1 in (((128, -20), (92, -11), 38, 47), ((58, -12), (32, -20), 47, 41)):
            slots.append(bar((k * x0, y0, z0), (k * x1, y1, z1), 5.4))
            blades.append(bar((k * (x0 - .4), y0, z0 - 2.6), (k * (x1 - .4), y1, z1 - 2.6), 2.2))
            glows.append(bar((k * (x0 - 2.6), y0 - 2, z0 + 1.6), (k * (x1 - 2.6), y1 + 2, z1 + 1.6), .9))
    hose = kit.tube([tuple(at(*q)) for q in ((33, 40, 22), (37, 43, 19), (39, 36, 18), (38, 27, 17), (41, 19, 12), (39, 13, 6))], [1.5 * px] * 6)

    def dim(p, n, ao, edge):
        """Dark red glass with the seat's outline and rows of instruments just visible in it."""
        x, y, z = own(p)
        front_ = n[:, 2] > .55
        seat = smooth(18, 14, np.abs(x)) * smooth(24, 34, y) * smooth(108, 100, y)
        rows = .5 + .5 * np.sin(y * 2.1)
        v = .08 + .08 * (noise(p * .006, 131) - .5) + front_ * seat * (.02 + .16 * rows * (noise(np.stack([np.floor(x / 5), np.floor(y / 3), 0 * x], 1) * 4.1, 132) > .48))
        card = front_ * (np.abs(x - 9) < 8) * (np.abs(y - 126) < 3.6)
        sheen = front_ * np.exp(-((x + 14) / 5.5) ** 2 - ((y - 112) / 21) ** 2) + .8 * front_ * np.exp(-((x - 4) / 2.0) ** 2 - ((y - 139) / 4) ** 2)      # the bay's lamps, mirrored in the glass
        v = v + .95 * sheen
        return np.where(card > 0, .48 + .3 * (noise(p * .12, 133) - .5), v) * (.6 + .4 * ao)

    def shell(p, n, ao, edge):
        x, y, z = own(p)
        sheet_ = noise(np.floor(np.stack([np.sign(x), y / 46, (z + 200) / 37], 1)) * 5.7 + .5, 134) - .5
        rib = (np.abs(x) < 29) & (y > 120) & (np.abs(((x + 27) / 9) % 1 - .5) > .43) & (n[:, 1] > .25)
        side = smooth(.52, .56, noise(np.stack([.02 * y, .02 * (z + .5 * y), 0 * y], 1), 147)) * (np.abs(n[:, 0]) > .3)
        return (.40 + .26 * sheet_ + .40 * rib + .16 * side + .12 * (noise(p * .01, 135) - .5) + .10 * (noise(p * .06, 136) - .5) + .12 * n[:, 1] + .5 * np.clip(edge - .5, 0, 1)) * (.15 + .85 * ao)
    art, lay, lies = inks(HAZARD, WARNING, GREY)

    def print_(x, y):
        """Two lines of small print, as unreadable as in the original."""
        row = np.floor((49.5 - y) / 4.2)
        line = ((49.5 - y) / 4.2) % 1 < .62
        letter = noise(np.stack([np.floor(x / .75), row * 7.3, 0 * x], 1) * 3.7, 145) > .47
        word = noise(np.stack([np.floor(x / 5.2 + row * .37), row * 5.1, 0 * x], 1) * 2.9, 146) > .34
        return line & letter & word & (row >= 0) & (row < 2) & (np.abs(x + 4 - 5 * row) < 19)

    def signs(p, n, ao, edge):
        """The board: warning stripes above and below, red and white in the middle, with a few words on it."""
        x, y, z = own(p)
        worn = (.45 + .55 * ao) * (1 + .14 * (noise(p * .06, 137) - .5))
        warn = lay(0, np.where(slanted(x * .55 - y * 1.0, 6.2) > .5, .88, .12) * worn)
        red = lay(1, np.where(print_(x, y), .04, np.where(slanted(x * .45 - y * 1.0, 4.4) > .55, .34, .93)) * worn)
        out = np.where(np.abs(y - 44) < 5.6, red, warn)
        scraped = noise(p * .05, 138) + .5 * noise(p * .17, 139) > 1.06
        return np.where((n[:, 2] > .6) & ~scraped, out, lay(2, .35 * worn))
    runner, tone, runner_lies = inks(GREY, HAZARD, HULL)

    def skid(p, n, ao, edge):
        """Grey on top, dark below, a warning stripe along either shoulder."""
        x, y, z = own(p)
        up = n[:, 1]
        steel = kit.level(kit.metal, .1, .75)(p, n, ao, edge)
        stripe = (np.abs(up - .52) < .13) & (z < -20) & (z > -80)
        out = np.where(up > .30, tone(0, steel), tone(2, .7 * steel))
        return np.where(stripe, tone(1, np.where(slanted(z, 7) > .5, .84, .12) * (.4 + .6 * ao)), out)
    brown = lambda p, n, ao, edge: (.42 + .10 * n[:, 2] + .22 * (noise(p * [.05, .006, .05], 140) - .5) + .14 * (noise(p * .02, 141) - .5) + .3 * np.clip(edge - .5, 0, 1)) * (.25 + .75 * ao)
    steel = kit.level(kit.metal, .3, 1.05)
    return None, [(cut(hull, *over, *slots, k=1.5), HULL, shell, dict(gloss=.5, relief=.2, grain=.2, voxel=7.0, keep=.3)),
                  (canopy, MAROON, dim, dict(gloss=.9, relief=0, grain=0, voxel=6.0, keep=.3)),
                  (frame, HULL, shell, dict(gloss=.45, relief=.1, grain=.15)),
                  (beam, GREY, lambda p, n, ao, edge: kit.level(kit.metal, .15, .9)(p, n, ao, edge) + .30 * (n[:, 1] > .6) * ((np.abs(own(p)[2] + 9) < .5) | (np.abs(np.abs(own(p)[0]) - 14) < .5)), dict(gloss=.5, relief=.1, grain=.15)),
                  (lamp, GOLD, lambda p, n, ao, edge: .72 - .22 * own(p)[0] / 17 + .10 * (noise(p * .04, 142) - .5), dict(gloss=.7, glow=.55, relief=0, grain=0)),
                  (union(*joint, *sleeve), SILVER, steel, dict(gloss=.6, relief=0, grain=.1)),
                  (union(*rod), SILVER, kit.level(kit.metal, .5, 1.2), dict(gloss=.8, relief=0, grain=.04)),
                  (union(*piston, *bands), UMBER, brown, dict(gloss=.5, relief=0, grain=.12)),
                  (board, art, signs, dict(inks=lies, gloss=.35, relief=0, grain=.08)),
                  (sill, GREY, kit.level(kit.metal, .1, .8), dict(gloss=.5, relief=0, grain=.15)),
                  (stays, HULL, kit.level(kit.metal, .1, .8), dict(gloss=.45, relief=0, grain=.12)),
                  (feet, SILVER, lambda p, n, ao, edge: (.46 + .34 * n[:, 1] + .20 * n[:, 2] + .55 * smooth(.55, .8, noise(p * [.022, .03, .022], 143)) * (n[:, 1] > -.5) - .25 * smooth(.45, .2, noise(p * .035, 144))) * (.3 + .7 * ao), dict(gloss=.75, relief=.15, grain=.2)),
                  (skids, runner, skid, dict(inks=runner_lies, gloss=.45, relief=0, grain=.15)),
                  (union(*blades), GREY, kit.level(kit.metal, .2, .9), dict(gloss=.6, relief=0, grain=.08)),
                  (union(*glows), items1.CYAN, lambda p, n, ao, edge: np.full(len(p), .42), dict(gloss=.5, glow=.35, relief=0, grain=0)),
                  (hose, GREY, kit.level(paint, .1, .8), dict(gloss=.4, relief=0, grain=.1))]


# ---- what hangs and lies in the Pfhor's laboratory ----

SHELL = ramp((2, 8, 3), (10, 24, 12), (26, 48, 30), (54, 78, 58), (110, 130, 112), (190, 200, 190))
EMBRYO = ramp((36, 34, 22), (74, 70, 46), (120, 114, 78), (164, 158, 114), (206, 200, 156))
VEIN = ramp((60, 20, 8), (120, 46, 22), (190, 84, 48), (236, 136, 92), (255, 196, 160))
HEART = ramp((60, 0, 0), (120, 0, 0), (176, 8, 8), (226, 40, 32), (255, 130, 110))


def egg():
    """An unborn Pfhor in an egg of dark green glass."""
    s = Side(8, 27, 105)
    inside = lambda *q: tuple(s.at(*q))
    limb = lambda points, radii, k=5: chain([inside(*q) for q in points], [r * 8 for r in radii], k)
    body = union(limb([(29.5, 35, 2), (28, 40, 0), (25, 45, -2), (24, 52, -1), (24.5, 58, 2), (25, 65, 6)], [6.6, 4.4, 5.0, 4.8, 3.9, 1.8], 16),
                 limb([(25, 45, -1), (18, 44, 2), (12.6, 44.6, 5)], [2.6, 1.9, 1.3]), limb([(12.6, 44.6, 5), (15.5, 48, 9), (20, 51, 10)], [1.3, 1.2, .8]),
                 limb([(25, 45, -1), (33, 44, 1), (42, 45.4, 3)], [2.7, 2.1, 1.5]), limb([(42, 45.4, 3), (44, 50, 6), (43, 55.4, 9)], [1.6, 1.4, .8]),
                 limb([(23.4, 53, 0), (18, 54.5, 5), (15.5, 57, 8), (13.5, 63, 6)], [3.0, 2.3, 1.9, .9]), limb([(25, 54, 0), (30, 56, 6), (30, 61, 8), (27.6, 66, 6)], [2.9, 2.2, 1.8, .9]),
                 s.ball(33, 33, 4.4, 3.6, 4.6, z=-1), s.ball(27, 31.4, 3.2, 2.2, 3.4, z=2), k=7)
    heart = union(s.ball(25.4, 37.2, 2.4, 2.2, 2.2, z=4.6), s.ball(28.2, 37.6, 1.9, 2.0, 2.0, z=5.0), s.ball(26.6, 39.8, 1.6, 1.6, 1.8, z=4.4), k=6)
    cord = kit.tube([inside(*q) for q in ((24.4, 27, 1), (22, 29.4, 4), (17.6, 33, 6), (14, 37, 5), (14.4, 41, 3), (17.4, 41.6, 1), (21, 43, 0))], [11, 13, 14, 13, 13, 11, 8])
    bubbles = union(*[s.ball(x, y, r, r, r, z=z) for x, y, r, z in ((32, 18, 1.4, 8), (33.4, 25.4, 1.5, 9), (28, 30, .9, 9), (37.4, 35, 1.4, 9), (23, 40.6, 1.2, 9), (30.4, 50.4, 1.5, 9), (18, 24, .9, -6), (40, 28, .8, -4), (20, 62, 1.0, -8), (35, 63, .9, -6), (26, 72, .8, 2), (38, 52, 1.0, -7))], k=0)
    shell = ellipsoid((27 * 8, 45.6 * 8, 27 * 8), inside(27, 46))
    middle = inside(27, 46)

    def moss(p):
        """A dark growth on the inside of the glass: closed at the bottom, in rags further up."""
        rise = (p[:, 1] - middle[1]) / 365
        rag = noise(p * [.013, .008, .013], 156) + .35 * noise(p * .05, 157)
        d = np.maximum(shell(p) + 5, -shell(p) - 15)
        return np.maximum(d, (.30 + .95 * smooth(-1.0, .55, rise) - rag) * 70)
    moss.bounds = tuple(A(middle) - [220, 370, 220]), tuple(A(middle) + [220, 370, 220])
    wet = lambda p, n, ao, edge: (.46 + .24 * n[:, 1] + .16 * (noise(p * .05, 151) - .5) + .8 * np.clip(edge - .5, 0, 1)) * (.3 + .7 * ao)

    def yolk(p, n, ao, edge):
        """Clear in the middle, with dark veins that climb up from the bottom."""
        low = smooth(0, -260, p[:, 1] - inside(27, 46)[1])
        vein = np.abs(noise(p * [.016, .007, .016], 152) - .5) < .022 + .02 * low
        glare = smooth(1.15, .25, np.linalg.norm((p - inside(15, 18, 12)) / [96, 128, 130], axis=1))  # a lamp's, on the upper left
        return .84 * glare + .16 - .10 * low + .16 * vein * smooth(120, -120, p[:, 1] - inside(27, 46)[1]) + .10 * smooth(.2, .9, n[:, 1])
    return s, [(body, EMBRYO, wet, dict(gloss=.55, glow=.12, relief=.3, grain=.1, voxel=3.4, keep=.3)),
               (heart, HEART, wet, dict(gloss=.7, glow=.5, relief=0, grain=0, voxel=3.0, keep=.3)),
               (cord, VEIN, lambda p, n, ao, edge: .36 + .4 * (np.sin(p[:, 0] * .16 + p[:, 1] * .16) > 0) * .5 + .2 * n[:, 1], dict(gloss=.6, glow=.15, relief=0, grain=0, voxel=3.4, keep=.3)),
               (bubbles, SILVER, lambda p, n, ao, edge: np.full(len(p), .7), dict(gloss=.9, glow=.3, relief=0, grain=0, voxel=2.6, keep=.3)),
               (moss, SHELL, lambda p, n, ao, edge: .12 + .22 * (noise(p * .06, 158) - .4), dict(gloss=.5, relief=.3, grain=.2, voxel=6.0, keep=.16)),
               (shell, SHELL, yolk, dict(gloss=kit.GLASS, relief=0, voxel=9.0, keep=.5))]


CABLE = ramp((70, 26, 12), (150, 62, 32), (216, 110, 70), (246, 164, 126), (255, 228, 206), (255, 255, 250))
SLIME = ramp((10, 34, 18), (32, 74, 44), (62, 116, 74), (104, 160, 112), (190, 230, 190))


def armor():
    """A hunter's armor, empty and hung up, with loose cables: the shapes are the hunter's own."""
    import hunter1 as h
    from rig import Skeleton as Bones
    size = 1.11
    at = lambda x, y, z: A([(x - 34) * 8, (135 - y) * 8, z * 8], float) / size
    bones = Bones(h.BODY.bones | {"Cable": (None, (0, 0, 0))})
    loops = [((40, 3.4, 2), (44.6, 3.6, 9), (46.4, 8, 13), (45, 13, 15), (42, 17.4, 16), (36.4, 18.2, 12)), ((52, 13, 4), (55.6, 13.8, 11), (57.6, 18.6, 14), (56.4, 23, 16), (52, 26.6, 17), (46.6, 26.4, 12)),
             ((20.6, 32.6, 12), (18.2, 36, 16), (20, 40, 18), (24.6, 41, 18), (29, 38.6, 17), (31.4, 34, 12)), ((36.6, 47, 9), (38.4, 50.6, 14), (42, 54.4, 17), (47, 57, 18), (52, 57, 16), (57, 54.4, 9))]
    cables = union(*[kit.tube([tuple(at(*q)) for q in loop], [9.4] * 6) for loop in loops], k=0)
    slime = union(ellipsoid((50, 27, 52), tuple(at(33, 117, 6))), ellipsoid((18, 38, 22), tuple(at(38, 112, 8))), ellipsoid((22, 13, 26), tuple(at(29.6, 119, 7))), ellipsoid((9, 22, 9), tuple(at(30, 122, 8))), k=14)
    own = {h.SHELL: h.SHELL, h.BELLOWS: h.BELLOWS, h.CUFF: h.CUFF, h.EYE: h.EYE, h.DARK: h.DARK}
    kept = [q for q in h.parts() if q.material in own]

    def parts():
        return kept + [Part(cables, 5, "Cable", voxel=3.2, keep=.24, scene=False), Part(slime, 6, "Cable", voxel=4.4, keep=.24, scene=False)]

    def striped(p, n, ao, edge):
        """Bright bands along the cable, some brighter than others."""
        t = noise(p * .075, 153)
        return .34 + .5 * smooth(.50, .66, t) + .10 * n[:, 1]

    def empty(p, n, ao, edge):
        """What is left of the hide, dried up and dark."""
        v = h.folded(p, n, ao, edge)
        return np.where(v > .5, .5 + .45 * (v - .5), .4 * v)
    hang = dict(pelvis=(0, 612, 0), hips=turn(2), chest=turn(5), head=turn(20, 8), foot_l=(34, 156, -4), foot_r=(-30, 154, -8), toes_l=turn(58, 4), toes_r=turn(62, -4),
                knee_l=(.1, 0, 1), knee_r=(-.1, 0, 1), hand_l=(178, 470, 14), hand_r=(-172, 480, 8), elbow_l=(1, 0, -.25), elbow_r=(-1, 0, -.25))
    w = h.BODY.pose(bones, **hang)
    w["Cable"] = (np.eye(3), np.zeros(3))
    for n in bones.names:
        w.setdefault(n, kit.AWAY)
    turned = {n: (turn(yaw=24) @ m, turn(yaw=24) @ t) if kit.there((m, t)) else (m, t) for n, (m, t) in w.items()}
    materials = [Material([h.BROWN], h.armour, gloss=lambda v: .36 + .2 * v, grain=.4, even=True), Material([np.vstack([h.GREEN, h.OLIVE])], empty, gloss=.3, relief=.5, grain=.35), Material([h.BROWN], kit.level(h.cupped, 0, .7), gloss=.4, relief=.4, grain=.5),
                 Material([h.RED], kit.level(kit.eye, .2, .55), glow=.3, gloss=.8, relief=0), Material([h.BROWN], kit.level(kit.plate, 0, .2), gloss=.3),
                 Material(CABLE, striped, gloss=.6, glow=.2, relief=0, grain=0), Material(SLIME, kit.level(kit.wet, .3, .8), gloss=.8, relief=.2, grain=0)]
    return Creature("scenery-armor", "Empty hunter's armor", 25, bones, parts, {2: ("hanging", [w, turned])}, materials, scale=size, first=True)


TAN = ramp((26, 10, 5), (74, 34, 19), (128, 66, 40), (178, 100, 64), (214, 140, 98), (240, 190, 156))


def man():
    """A crewman the Pfhor have laid out on their table, flat on his back in his shorts."""
    from people import Figure, hairs
    who = Figure()
    h = who.human
    wrist = who.reach(A([who.W]))[0]
    feet = h.field((-150, -12, -120), (150, 114, 150), 1.3, soft=.6)
    ankle = 74
    arm = lambda p: np.where(np.abs(p[:, 0]) > 150, who.reach(p) - wrist - 4, -99)
    body = both(lambda p: who.loose(p) - .2 + 2.4 * smooth(ankle + 26, ankle + 8, p[:, 1]), lambda p: ankle - p[:, 1], arm, lambda p: p[:, 1] - 690)
    foot = both(lambda p: feet(p) + 2.4 * smooth(ankle + 8, ankle + 26, p[:, 1]), lambda p: p[:, 1] - ankle - 34)
    hand = lambda s: both(who.hands[s], lambda p: wrist - 6 - who.reach(p))
    shorts = both(bump(lambda p: who.loose(p) - 4.5, lambda p: 1.6 * (noise(p * [.05, .016, .05], 154) - .5) * 2), lambda p: 318 + .10 * np.abs(p[:, 0]) - p[:, 1], lambda p: p[:, 1] - 456, lambda p: np.abs(p[:, 0]) - 135)
    SKIN, CLOTH, HAIR, EYE = range(4)

    def parts():
        return [Part(body, SKIN, who.hang, voxel=3.2, keep=.24), Part(foot, SKIN, who.hang, voxel=1.9, keep=.2), *[Part(hand(s), SKIN, who.hang, voxel=1.6, keep=.2) for s in "LR"], Part(who.head(), SKIN, who.hang, voxel=1.6, keep=.2, fine=2.2),
                Part(shorts, CLOTH, h.hang("Pelvis", "ThighL", "ThighR", "Chest"), voxel=3.0, keep=.24), Part(who.hair(), HAIR, "Head", voxel=2.4, keep=.25), Part(who.eyes(), EYE, "Head", voxel=1.4, keep=.3, fine=3.5)]

    def posed(yaw, other=1):
        flat = turn(yaw=yaw)
        at = lambda x, y, z: tuple(flat @ A([x, y, z], float))
        w = who.pose(held=False, pelvis=at(0, 62, 10), hips=flat @ turn(-90), chest=flat @ turn(-91), head=flat @ turn(-84, -26), foot_l=at(74, 40, 440), foot_r=at(-218, 40, 330), toes_l=flat @ turn(-66, 14), toes_r=flat @ turn(-58, -44),
                     knee_l=at(.1, 1, 0), knee_r=at(-.8, 1, 0), hand_l=at(206, 30, 40), hand_r=at(-262, 26, 26), elbow_l=at(1, -.2, 0), elbow_r=at(-1, -.2, 0), prop=(0, 0, 0))
        for n in who.rig.names:
            if n not in w or n in ("Gun", "Ribs"):
                w[n] = kit.AWAY
        return w
    sheet_ = lambda p, n, ao, edge: (.74 + .10 * (noise(p * .03, 155) - .5) + .18 * n[:, 2]) * (.25 + .75 * ao)
    materials = [Material(TAN, lambda *q: .78 * who.skin(*q), gloss=.35, relief=.3, grain=.2), Material(PORCELAIN, sheet_, gloss=.2, relief=.3, grain=.2), Material(ramp((8, 5, 4), (24, 16, 12), (50, 34, 26), (90, 64, 50)), hairs, gloss=.25, relief=.6, grain=.4),
                 Material(ramp((10, 6, 4), (60, 36, 20), (150, 140, 132), (235, 230, 224)), who.iris, gloss=.9, relief=0)]
    return Creature("scenery-man", "Crewman on a Pfhor table", 25, who.rig, parts, {3: ("lying", [posed(90), posed(90)])}, materials, scale=.86, first=True)


# ---- the ships that hang in space ----

ROCKY = ramp((3, 3, 3), (24, 25, 24), (62, 64, 62), (126, 128, 126), (208, 208, 208), (250, 250, 250))
BRONZE = ramp((1, 1, 0), (20, 12, 5), (50, 34, 17), (108, 84, 62), (200, 190, 176), (250, 246, 240))
SPACE = .45   # how deep they are for their width


class Painted:
    """What the sprite shows of a ship, for the sides that face the viewer: its light and dark, its small lights, and signs of one color."""

    def __init__(self, s, collection, sequence, soft=.9):
        c = kit.Collection(collection, kit.MARATHON)
        picture = np.asarray(c.picture(c.sequence(sequence)[0][0])[0], float)
        self.s, self.there, self.rgb = s, picture[..., 3] > 0, picture[..., :3]
        light = self.rgb.mean(2)
        around = self.blur(light, 2.0)
        self.lamps = [(x + .5, y + .5) for y, x in zip(*np.nonzero(self.there & (light > around + 42) & (light > 88) & (maximum_filter(light, 3) == light)))]
        for x, y in self.lamps:  # they go on sharply, as lights, not into the shading
            light[int(y), int(x)] = np.median(light[max(int(y) - 1, 0):int(y) + 2, max(int(x) - 1, 0):int(x) + 2])
        self.light = self.blur(light, soft)

    def blur(self, x, soft):
        return gaussian_filter(np.where(self.there, x, 0.0), soft) / np.maximum(gaussian_filter(self.there.astype(float), soft), .05)

    def tone(self, p, colours):
        """Which shade of these colours the picture has there."""
        x, y, _ = self.s.pixels(p)
        v = map_coordinates(self.light, [y - .5, x - .5], order=1, mode="nearest")
        return np.interp(v, [np.mean(q) for q in colours[0]], np.linspace(0, 1, len(colours[0])))

    def lit(self, p, size=.55):
        x, y, _ = self.s.pixels(p)
        return cKDTree(self.lamps).query(np.stack([x, y], 1))[0] < size

    def sign(self, body, which, lift=1.0):
        """The part of a body under the pixels of one color, a little raised."""
        mask = gaussian_filter((which(*np.moveaxis(self.rgb, 2, 0)) & self.there).astype(float), .55)
        rows, columns = np.nonzero(mask > .1)

        def f(p):
            x, y, z = self.s.pixels(p)
            inside = map_coordinates(mask, [y - .5, x - .5], order=1, mode="nearest")
            return np.maximum(np.maximum(body(p) - lift * self.s.px, (.42 - inside) * 2.2 * self.s.px), -z * self.s.px)
        low, high = self.s.at(columns.min() - 1, rows.max() + 2, 0), self.s.at(columns.max() + 2, rows.min() - 1, 40)
        f.bounds = low, high
        return f


def spindle(s, rows):
    """A long body along the picture, from rows of x, its top, its bottom, half its depth and how far it lies to the front."""
    x, top, bottom, half, front = A(rows, float).T
    rounded = [PchipInterpolator(x, q) for q in ((top + bottom) / 2, (bottom - top) / 2, half, front)]

    def f(p):
        X, Y, Z = s.pixels(p)
        middle, h, w, z = (g(np.clip(X, x[0], x[-1])) for g in rounded)
        d = (np.hypot((Y - middle) / h, (Z - z) / w) - 1) * np.minimum(h, w)
        return np.maximum(d, np.maximum(x[0] - X, X - x[-1])) * s.px
    f.bounds = s.at(x[0] - 1, bottom.max() + 1, (front - half).min() - 1), s.at(x[-1] + 1, top.min() - 1, (front + half).max() + 1)
    f.haste = 1.5
    return f


def seen(art, colours, extra, side, light=1.0):
    """Painted as the sprite where it faces the viewer; round the edge and behind, a plain dark shade."""
    def surface(p, n, ao, edge):
        p, n = p * [1, 1, 1 / SPACE], n * [1, 1, SPACE]
        n = n / np.linalg.norm(n, axis=1, keepdims=True)
        front = smooth(-.05, .3, n[:, 2])
        tone = light * art.tone(p, colours)
        v = front * (tone + extra(p) * (.25 + tone)) + (1 - front) * side * (.6 + .8 * noise(p * .02, 171))
        return np.where((front > .5) & art.lit(p), .97, np.clip(v, .01, .93))
    return surface


GLINT = dict(gloss=.2, glow=lambda v: .7 * smooth(.94, .97, v), relief=.12, grain=.03)


def alien_ship():
    """A long brown ship with a sharp bow and a red sign, on three dark pods of rock."""
    s = Side(7, 192, 101)
    art = Painted(s, 23, 8)
    hull = spindle(s, [(0, 33, 36, 2, 0), (10, 27, 36, 6, 0), (20, 21, 36, 9, 0), (30, 14, 36, 12, 0), (40, 10, 37.5, 14, 0), (50, 7.5, 39, 16, 0), (62, 5, 39.7, 18, 0), (78, 5, 40.6, 19, 0),
                       (90, 7, 41.2, 20, 0), (120, 14, 42, 20, 0), (140, 17, 42, 19, 0), (160, 19, 42, 17, 0), (180, 24, 41.5, 14, 0), (200, 24.6, 41, 11, 0), (210, 27, 40.5, 8, 0), (222, 34, 39, 3, 0)])
    belly = spindle(s, [(76.5, 38, 42, 4, 0), (90, 37, 48, 9, 2), (103, 36, 52, 12, 4), (118, 36, 58, 15, 6), (135, 36, 60, 16, 7), (150, 36, 57, 16, 7), (165, 36, 53, 16, 6), (180, 36, 50.5, 14, 5), (200, 37, 48, 11, 4), (229, 40, 44, 5, 3)])
    upper = spindle(s, [(84, 6, 11, 3, -10), (95, 3.4, 14, 6, -10), (110, 1, 18, 9, -10), (125, 0, 19, 11, -10), (145, .8, 18.4, 11, -10), (157, 4, 17, 9, -10), (165, 7.6, 15, 5, -10), (168.4, 10.4, 12.6, 2, -10)])
    lower = spindle(s, [(70, 62, 64.6, 2, 2), (78, 57, 67, 5, 2), (90, 54, 68, 8, 2), (110, 53, 70, 11, 2), (130, 52, 74, 14, 2), (150, 51, 78, 16, 2), (170, 50, 78, 17, 2), (195, 48.6, 77.6, 17, 2),
                        (215, 49, 76.4, 15, 2), (230, 50, 75, 13, 2), (250, 53, 71.4, 9, 2), (268, 57.6, 68.8, 5, 2), (280.4, 62, 65, 2, 2)])
    rear = spindle(s, [(197, 25, 40, 4, -3), (205, 22.6, 46, 9, -3), (220, 18.4, 51, 14, -3), (235, 17, 54, 17, -3), (250, 17, 55, 18, -3), (265, 21, 55, 17, -3), (280, 26, 54.4, 14, -3), (295, 30, 52, 10, -3), (303, 34, 49, 6, -3), (307.8, 39.6, 43, 2, -3)])
    rock = bump(union(upper, lower, rear), lambda p: 9 * (noise(p * .018, 172) - .5) + 5 * (noise(p * .05, 173) - .5))
    rock.haste = hull.haste = belly.haste = 1.5
    grit = lambda p: .30 * (noise(p * .05, 174) - .5) + .34 * (noise(p * .13, 175) - .5)
    plates = lambda p: .22 * (noise(np.floor(p / [90, 46, 200]) * 7.3 + .5, 176) - .5) + .22 * (noise(p * .09, 177) - .5) - .22 * smooth(.06, .02, np.abs((p[:, 1] + .1 * p[:, 0]) / 46 % 1 - .5))
    sign = art.sign(hull, lambda r, g, b: r > 2.2 * g + 30)
    lamp = ellipsoid((9.4 * 7, 2.3 * 7, 5 * 7), tuple(s.at(273, 43.4, 13)))
    return s, [(flat(rock, SPACE), ROCKY, seen(art, ROCKY, grit, .10), GLINT),
               (flat(belly, SPACE), ROCKY, seen(art, ROCKY, plates, .12), GLINT),
               (flat(hull, SPACE), BRONZE, seen(art, BRONZE, plates, .16), GLINT),
               (flat(sign, SPACE), VERMILION, lambda p, n, ao, edge: np.full(len(p), .72), dict(gloss=.2, glow=.35, relief=0, grain=0)),
               (flat(lamp, SPACE), PORCELAIN, lambda p, n, ao, edge: smooth(1.05, .1, np.hypot((s.pixels(p)[0] - 273) / 9.4, (s.pixels(p)[1] - 43.4) / 2.3)), dict(gloss=.2, glow=.8, relief=0, grain=0))]


def marathon():
    """The Marathon: a small moon made into a ship, with a lit crater in its side and its engine at the stern."""
    s = Side(10, 72, 153)
    art = Painted(s, 25, 6, .75)
    outline = [(60, 0), (68, 1.6), (77, 3), (107, 8), (121, 12.6), (126, 24), (139, 37), (142.6, 45), (141, 58), (133, 66), (118, 82), (104, 88.6), (75, 93.4), (66, 91), (44, 80.6), (29, 73), (26, 48), (29, 22), (38, 10), (50, 6)]
    dome = lambda x, y: 34 * np.sqrt(np.clip(1 - ((x - 80) / 64) ** 2 - ((y - 47) / 50) ** 2, .02, 1))
    moon = s.slab(outline, dome, r=3)
    on = lambda x, y, up=0.0: s.at(x, y, float(dome(x, y)) + up)
    bowl = ellipsoid((17 * 10, 25 * 10, 15 * 10), tuple(on(66, 48, 3)))
    ridges = union(chain([on(47, 21), on(50, 42), on(54, 60), on(64, 75), on(73, 84)], [13, 17, 17, 17, 14]), chain([on(63, 13), on(72, 18), on(86, 21), on(88, 40), on(91, 56)], [14, 18, 20, 20, 13]),
                   chain([on(33, 20), on(40, 44), on(47, 58), on(62, 70)], [13, 16, 18, 14]), k=8)
    solid = bump(union(cut(moon, bowl, k=22), ridges, k=16), lambda p: 26 * (noise(p * .009, 181) - .5) + 11 * (noise(p * .03, 182) - .5) + 5 * (noise(p * .08, 183) - .5))
    solid.haste = 1.5
    grit = lambda p: .12 * (noise(p * .035, 184) - .5) + .20 * (noise(p * .1, 185) - .5)
    ball = ellipsoid((3.9 * 10,) * 3, tuple(on(67.3, 45.7, -7)))
    # The engine looks past the viewer to the right, half turned away.
    aside, hub = 49, s.at(30, 47.8, 40)
    out = lambda f: place(f, at=tuple(hub), ry=aside)
    drum = out(union(ellipsoid((272, 272, 80), (0, 0, -126)), cyl(204, -120, -44, r=8, axis=2), k=10))
    face = out(cut(cyl(194, -100, 10, r=4, axis=2), ellipsoid((180, 180, 32), (0, 0, 14)), k=6))
    core = out(ellipsoid((46, 46, 26), (0, 0, -10)))
    axes = sdf.rot(0, aside, 0)

    def own(p):
        a, b, _ = ((p * [1, 1, 1 / SPACE] - hub) @ axes).T
        return np.hypot(a, b), np.arctan2(b, a), a, b

    def ringed(p, n, ao, edge):
        r, _, a, b = own(p)
        lines = np.max([smooth(9, 4, np.abs(r - at)) * deep for at, deep in ((74, .9), (112, .62), (126, .45))], axis=0)
        ticks = (np.minimum(np.abs(a), np.abs(b)) < 5) & (r > 118) & (r < 152)
        return np.clip(.80 - .10 * smooth(120, 190, r) - .82 * lines - .6 * ticks - .1 * (noise(p * .05, 186) - .5) - .6 * smooth(189, 193, r), .02, 1)

    def finned(p, n, ao, edge):
        r, turned, _, _ = own(p)
        return np.clip(.20 + .10 * np.sin(turned * 44) * smooth(150, 210, r) + .12 * (noise(p * .06, 187) - .5) + .16 * smooth(212, 196, r), .03, .6)
    return s, [(flat(solid, SPACE), ROCKY, seen(art, ROCKY, grit, .10, 1.15), GLINT),
               (flat(drum, SPACE), ROCKY, finned, dict(gloss=.25, relief=.1, grain=.03)),
               (flat(face, SPACE), PORCELAIN, ringed, dict(gloss=.3, glow=.12, relief=0, grain=0, voxel=6.5, keep=.3)),
               (flat(core, SPACE), VERMILION, lambda p, n, ao, edge: np.full(len(p), .66), dict(gloss=.5, glow=.35, relief=0, grain=0, voxel=5.0, keep=.4)),
               (flat(ball, SPACE), PORCELAIN, lambda p, n, ao, edge: .30 + .45 * smooth(0, .9, n[:, 1] - .4 * n[:, 0] + .4), dict(gloss=.2, glow=.2, relief=0, grain=0, voxel=6.5, keep=.5))]


STILL = {"Item": (np.eye(3), np.zeros(3))}
lifted = lambda up, yaw=0: [{"Item": (turn(yaw=yaw), A([0.0, up, 0]))}]
# Tipped over so that what was on top looks at the viewer, then turned to the left.
tipped = lambda up, yaw, forward=0: [{"Item": (turn(yaw=yaw) @ turn(pitch=90), turn(yaw=yaw) @ A([0.0, up, forward]))}]
SHEETS = ("SheetA", "SheetB", "SheetC")
# The game picks one of the pictures for each thing it places. Half of them are the others mirrored: here those are turned.
strewn = one_of(SHEETS, SHEETS) + [{b: (turn(yaw=160) @ m, t) if b != "Item" else (m, t) for b, (m, t) in pose.items()} for pose in one_of(SHEETS, SHEETS)]

SCENERY = {
    # collection, title, shape, {sequence: (what it is, poses)}, voxel, share of triangles kept, size of the skin, scale
    "drum": (23, "Waste barrel", drum, {0: ("standing", [STILL] + lying(128)), 1: ("on its side", tipped(187, -46, -250) + tipped(187, 46, -250))}, 4.4, .42, 1024, 1),
    "bottle": (23, "Gas cylinder", bottle, {2: ("standing", [STILL] + lying(140))}, 3.4, .34, 1024, 1),
    "bottle-lying": (23, "Large gas cylinder", bottle, {3: ("on its side", tipped(104, -58, -268) + tipped(104, 58, -268))}, 3.4, .34, 1024, 1.5),
    "paper": (23, "Loose paper", paper, {4: ("sheets", strewn)}, 3.4, .16, 1024, 1),
    "crate": (23, "Crate for something alive", crate, {7: ("crate", lying(-21) + lying(21))}, 3.6, .18, 1024, 1),
    "dish": (23, "Communications dish", dish, {5: ("dish", [STILL] + lying(-86))}, 4.6, .13, 2048, 1),
    "pod": (23, "Escape pod", pod, {6: ("pod", lying(-20.7) + lying(20.7))}, 4.6, .105, 2048, 1),
    "orb": (25, "Steel orb", orb, {5: ("orb", [STILL])}, 4.4, .4, 512, 1),
    "egg": (25, "Unborn Pfhor in its egg", egg, {1: ("egg", [STILL] + lying(150))}, 4.4, .3, 1024, 1),
    "electrosynth": (25, "Electrosynth on a ship", items1.electrosynth, {4: ("electrosynth", lifted(104 * 6 / 8))}, 1.8, .2, 1024, 8 / 6),
    "alien-ship": (23, "Alien ship in space", alien_ship, {8: ("ship", [STILL])}, 14.0, .4, 2048, 1),
    "marathon": (25, "The Marathon in space", marathon, {6: ("ship", [STILL])}, 13.0, .4, 2048, 1),
}

BACKDROPS = ("alien-ship", "marathon")


WHOLE = {"armor": armor, "man": man}      # these have a body to pose


def make(name):
    if name in WHOLE:
        return WHOLE[name]()
    collection, title, shape, sequences, voxel, keep, size, scale = SCENERY[name]
    sdf.REACH = 3200 if name in BACKDROPS else 1340 if name in ("dish", "pod") else 1240
    pieces = shape()[1]
    bones = ["Item"] + sorted({bone for _, _, _, _, *own in pieces for bone in own})
    rig = Skeleton({b: (None, (0, 0, 0)) for b in bones})
    parts = lambda: [Part(f, k, *bone or ["Item"], voxel=how.get("voxel", voxel), keep=how.get("keep", keep), hard=38, flat=True, scene=how.get("gloss") != kit.GLASS)
                     for k, (f, _, _, how, *bone) in enumerate(pieces)]
    materials = [Material(colours, surface, **{a: b for a, b in how.items() if a not in ("voxel", "keep")}) for _, colours, surface, how, *_ in pieces]
    return Creature("scenery-" + name, title, collection, rig, parts, sequences, materials, scale=scale, size=size, fineness=0, first=True, backdrop=name in BACKDROPS)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in SCENERY or a in WHOLE]
    sys.argv[1:] = [a for a in sys.argv[1:] if a not in SCENERY and a not in WHOLE]
    for name in names or [*SCENERY, *WHOLE]:
        make(name).main()
