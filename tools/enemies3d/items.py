"""What lies around to be picked up, modelled after the sprites (Shapes collection 7).

Each item has one picture, so each shape is laid out in that picture's own pixels, x to the
right and y down (class Side), and stands up from the floor as the picture does.

python3 items.py                 all of them, into the plugin
python3 items.py magnum fusion   only these; --out, --look and --close as for the creatures
"""
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import kit
from kit import A, Creature, Material, chain, noise, smooth
from rig import Part, Skeleton, turn
from sdf import both, box, bump, cut, cyl, ellipsoid, place, torus, union

RIG = Skeleton({"Item": (None, (0, 0, 0))})



def lying(yaw=0):
    return [{"Item": (turn(yaw=yaw), A([0.0, 0, 0]))}]


class Side:
    """The picture as a drawing board: px a pixel in the world, x0 the middle, floor the row it stands on."""

    def __init__(self, px, x0, floor):
        self.px, self.x0, self.floor = px, x0, floor

    def at(self, x, y, z=0.0):
        return A([(x - self.x0) * self.px, (self.floor - y) * self.px, z * self.px], float)

    def pixels(self, p):
        return p[:, 0] / self.px + self.x0, self.floor - p[:, 1] / self.px, p[:, 2] / self.px

    def slab(self, outline, half, r=1.0, holes=()):
        """An outline cut from a plate; half: half its thickness, or that as a function of (x, y)."""
        rings = [A([self.at(*q)[:2] for q in ring]) for ring in (outline, *holes)]
        thick = half if callable(half) else lambda x, y: np.full(len(x), float(half))
        r = r * self.px

        def f(p):
            q = p[:, :2].astype(float)
            d = np.max([_inside(ring, q) * (-1 if k else 1) for k, ring in enumerate(rings)], axis=0) + r
            x, y, _ = self.pixels(p)
            e = np.abs(p[:, 2]) - thick(x, y) * self.px + r
            return np.minimum(np.maximum(d, e), 0) + np.hypot(np.maximum(d, 0), np.maximum(e, 0)) - r
        most = float(np.max(thick(rings[0][:, 0] / self.px + self.x0, self.floor - rings[0][:, 1] / self.px))) * self.px * 1.6
        f.bounds = (np.append(rings[0].min(0) - 4, -most - 4), np.append(rings[0].max(0) + 4, most + 4))
        return f

    def rod(self, x0, x1, y, radius, r=.6, z=0.0):
        """A round bar along the picture."""
        c = self.at(0, y, z)
        return cyl(radius * self.px, self.at(x0, 0)[0], self.at(x1, 0)[0], center=(c[1], c[2]), r=r * self.px, axis=0)

    def post(self, x, y0, y1, radius, r=.6, z=0.0):
        """A round bar upright, from row y0 down to y1."""
        c = self.at(x, 0, z)
        return cyl(radius * self.px, self.at(0, y1)[1], self.at(0, y0)[1], center=(c[0], c[2]), r=r * self.px, axis=1)

    def pin(self, x, y, radius, half, r=.4):
        """A round bar through it, towards the viewer."""
        c = self.at(x, y)
        return cyl(radius * self.px, -half * self.px, half * self.px, center=(c[0], c[1]), r=r * self.px, axis=2)

    def ring(self, x, y, radius, thick):
        return torus(radius * self.px, thick * self.px, tuple(self.at(x, y)), axis=2)

    def ball(self, x, y, rx, ry, rz, z=0.0):
        return ellipsoid((rx * self.px, ry * self.px, rz * self.px), tuple(self.at(x, y, z)))

    def block(self, x0, y0, x1, y1, half, r=.6, z=0.0):
        a, b = self.at(x0, y1, z), self.at(x1, y0, z)
        return box(((b[0] - a[0]) / 2, (b[1] - a[1]) / 2, half * self.px), tuple((a + b) / 2), r=r * self.px)

    def bar(self, points, radius, z=0.0):
        """A thin rod bent along points."""
        return chain([tuple(self.at(x, y, z)) for x, y in points], [radius * self.px] * len(points), 1)


def _inside(ring, q):
    """The distance to a closed line, below 0 inside it."""
    best, inside = np.full(len(q), 1e18), np.zeros(len(q), bool)
    for s, e in zip(ring, np.roll(ring, -1, axis=0)):
        w, along = q - s, e - s
        t = np.clip((w @ along) / max(float(along @ along), 1e-9), 0, 1)
        best = np.minimum(best, ((w - t[:, None] * along) ** 2).sum(1))
        if s[1] != e[1]:
            cross = (s[1] > q[:, 1]) != (e[1] > q[:, 1])
            inside ^= cross & (w[:, 0] < w[:, 1] / along[1] * along[0])
    return np.where(inside, -1, 1) * np.sqrt(best)


# ---- surfaces and colours ----

def ramp(*colours):
    return [list(colours)]


BLUED = ramp((4, 5, 8), (16, 17, 23), (34, 36, 46), (62, 65, 80), (110, 114, 134))
GUNMETAL = ramp((16, 16, 24), (44, 45, 62), (74, 75, 98), (112, 114, 142), (176, 180, 206), (226, 230, 244))
STEEL = ramp((14, 14, 16), (62, 62, 66), (116, 116, 120), (170, 170, 174), (226, 226, 230))
WALNUT = ramp((6, 1, 1), (24, 6, 3), (46, 15, 7), (74, 30, 15), (112, 56, 32))
CERAMIC = ramp((60, 60, 62), (124, 124, 126), (180, 180, 180), (212, 212, 210), (244, 244, 242))
TEAL = ramp((2, 14, 26), (6, 46, 70), (20, 92, 120), (70, 160, 190))
LILAC = ramp((50, 54, 100), (98, 104, 168), (134, 142, 214))
CARD = ramp((96, 96, 96), (168, 168, 166), (216, 216, 212), (244, 244, 240))
IRON = ramp((3, 3, 4), (15, 16, 18), (34, 36, 40), (62, 64, 70), (104, 106, 114))
SILVER = ramp((26, 26, 28), (74, 74, 76), (112, 112, 114), (150, 150, 152), (206, 206, 208), (244, 244, 244))
STEELBLUE = ramp((8, 10, 16), (32, 36, 50), (58, 64, 84), (92, 100, 126), (150, 158, 184), (232, 235, 244))
MAHOGANY = ramp((5, 1, 0), (26, 7, 2), (50, 14, 4), (80, 28, 10), (118, 56, 28))
WAX = ramp((34, 0, 0), (92, 0, 0), (146, 2, 2), (190, 8, 6), (232, 50, 40))
BRASS = ramp((34, 32, 22), (84, 80, 58), (124, 120, 86), (168, 162, 118), (226, 220, 178))
RED = ramp((44, 0, 0), (98, 0, 0), (136, 2, 2), (164, 14, 10), (206, 60, 50))
BLUE = ramp((8, 24, 48), (20, 58, 104), (30, 84, 146), (44, 104, 176), (96, 150, 210))
YELLOW = ramp((44, 42, 0), (108, 106, 0), (170, 168, 4), (206, 202, 10), (232, 228, 60))
SLATE = ramp((14, 15, 26), (36, 38, 58), (62, 65, 94), (90, 94, 134), (134, 140, 186))
CREAM = ramp((70, 66, 50), (150, 144, 112), (208, 202, 170), (240, 236, 214))
HAZARD = ramp((8, 8, 6), (22, 20, 4), (190, 180, 6), (240, 230, 20))


def paint(p, n, ao, edge):
    """An even coat, worn a little at the edges."""
    v = .62 + .12 * (noise(p * .03, 1) - .5) + .06 * (noise(p * .3, 3) - .5)
    return (v + .3 * np.clip(edge - .5, 0, 1)) * (.2 + .8 * ao ** 1.3)


def wood(p, n, ao, edge):
    """Long grain down the handle."""
    q = p * A([.30, .035, .12]) + .8 * np.stack([noise(p * .03, s) for s in (4, 5, 6)], 1)
    v = .27 + .38 * (noise(q, 7) - .5) + .18 * (noise(q * 3.1, 8) - .5)
    return (v + .25 * np.clip(edge - .45, 0, 1)) * (.2 + .8 * ao ** 1.3)


def hazard(side, wide=6.6, lean=1.0, phase=0.0):
    """Yellow and black stripes that slant across the picture."""
    def f(p, n, ao, edge):
        x, y, z = side.pixels(p)
        s = np.sin((x + lean * y + z + phase) * 2 * np.pi / wide)
        worn = .10 * (noise(p * .08, 5) - .5)
        return np.clip(.5 + s * 5, .05, .95) * (1 + worn) * (.35 + .65 * ao)
    return f


def inks(*ramps):
    """Several colour ramps in one material: the joined ramp, lay(k, v), a shade v (0..1)
    of the kth, and where each lies (Material's inks)."""
    joined, starts = [], []
    for q in ramps:
        starts.append(len(joined))
        joined += q[0]
    last = len(joined) - 1

    def lay(k, v):
        return (starts[k] + np.clip(v, 0, 1) * (len(ramps[k][0]) - 1)) / last
    return [joined], lay, [(a / last, (a + len(q[0]) - 1) / last) for a, q in zip(starts, ramps)]


def stamp(lines, wide, high, font="DejaVuSans-Bold.ttf", bar=()):
    """Print: a function from (0..1 across, 0..1 down) to how much ink. bar: (from, to) down for solid lines."""
    scale = 8
    im = Image.new("L", (int(wide * scale), int(high * scale)), 0)
    pen = ImageDraw.Draw(im)
    for text, x, y, size in lines:
        pen.text((x * im.width, y * im.height), text, fill=255, font=ImageFont.truetype(font, int(size * im.height)))
    for x0, y0, x1, y1 in bar:
        pen.rectangle((x0 * im.width, y0 * im.height, x1 * im.width, y1 * im.height), fill=255)
    ink = np.asarray(im, float) / 255

    def f(u, v):
        on = (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
        i, j = (np.clip(v, 0, .999) * ink.shape[0]).astype(int), (np.clip(u, 0, .999) * ink.shape[1]).astype(int)
        return np.where(on, ink[i, j], 0)
    return f


# ---- the items ----

def magnum():
    """The .44: a long scope on a heavy slide, two triggers in three rings, a walnut grip."""
    s = Side(6, 32, 50.5)
    round_top = lambda top, wide: lambda x, y: wide * np.sqrt(np.clip(1 - np.clip((top + 3.2 - y) / 3.4, 0, 1) ** 2, .08, 1))
    slide = union(s.slab([(2, 10.2), (3, 10), (37, 10.2), (38, 9), (54, 9), (57, 10.5), (59.5, 13), (61, 16), (61, 19.6), (2, 19.6)], round_top(9.6, 4.6), r=.9), k=1)
    slide = cut(slide,
                s.block(31.5, 9.0, 38.5, 13.6, 2.6, r=.5, z=3.6),                               # where the cases fly out
                *[place(s.block(x, 10.5, x + .75, 18.4, 1.2, r=.2, z=k * 4.9)) for x in (47, 48.7, 50.4, 52.1, 53.8, 55.5) for k in (-1, 1)],
                *[s.block(4, y, 30, y + .5, .5, r=.15, z=k * 4.8) for y in (17.4,) for k in (-1, 1)],
                s.rod(-2, 3.4, 14.4, 1.9, r=.2), k=.6)
    barrel = cut(s.rod(1.2, 40, 14.4, 2.6, r=.4), s.rod(0, 4, 14.4, 1.5, r=.1))
    frame = s.slab([(2.4, 19.2), (4.5, 21.4), (8, 23.6), (13, 24.8), (20, 25.6), (26, 24.8), (44, 23.4), (46, 28), (57, 23), (61.4, 20.4), (61, 19.2)],
                   lambda x, y: 4.1 - .5 * smooth(20, 26, y), r=1.0)
    frame = cut(frame, *[s.block(6, y, 22, y + .5, .5, r=.15, z=k * 4.1) for y in (21,) for k in (-1, 1)], k=.3)
    spur = s.slab([(57, 17), (61, 17.6), (64, 18), (64, 19.4), (57, 20)], 1.5, r=.5)
    guards = union(s.ring(28, 26.6, 4.1, .62), s.ring(37.3, 26.6, 4.1, .62), s.ring(42, 31.8, 4.0, .62), k=.8)
    triggers = union(s.bar([(32.4, 23.6), (32.0, 26.2), (32.9, 29)], .75), s.bar([(41.6, 23.6), (40.6, 25.6), (39.0, 27.9)], .8), k=.4)
    grip = s.slab([(47, 20.4), (58, 20.6), (56.4, 23.6), (56, 26.5), (58, 30), (60.4, 34), (61.8, 38.6), (62.6, 44), (62.4, 48.4), (61, 50.4), (51.6, 50.4), (50, 49),
                   (49.8, 41.5), (48, 38.4), (46.2, 34.4), (45.4, 29), (43.6, 26), (44, 22.4)], lambda x, y: 4.1 + .5 * np.sin(np.clip((y - 22) / 28, 0, 1) * np.pi), r=2.0)
    checks = lambda p: .7 * np.maximum(np.sin((p[:, 0] + p[:, 1]) * .63), np.sin((p[:, 0] - p[:, 1]) * .63)) * _within(s, p, 51, 60, 29, 45)
    butt = s.slab([(50.6, 48.8), (62.8, 47.6), (63.6, 49.4), (61.6, 50.6), (51, 50.6)], 4.4, r=.6)
    screws = union(*[both(s.pin(x, y, .95, 5.1), lambda p: 10 - np.abs(p[:, 2])) for x, y in ((53, 26.4), (57.6, 46.6))])
    tube_ = union(s.rod(0, 24, 4.2, 4.1, r=.8), s.rod(23, 26, 4.2, 3.3, r=.2), s.rod(25.2, 36, 4.2, 4.3, r=.8), s.rod(15, 17, 4.2, 4.5, r=.3), s.rod(33.8, 34.6, 4.2, 4.6, r=.2), k=.5)
    tube_ = cut(tube_, s.rod(-2, 1.6, 4.2, 3.3, r=.2), s.rod(34.6, 38, 4.2, 3.3, r=.2))
    knob = union(s.post(24.6, -1.0, 2, 1.7, r=.3), k=1)
    knob = union(knob, cyl(1.7 * s.px, 3 * s.px, 5.2 * s.px, center=tuple(s.at(24.6, 4.2)[:2]), r=1.2, axis=2))
    rail = union(s.block(2.4, 7.4, 21, 10.6, 1.9, r=.5), s.block(26, 8, 35, 10.6, 1.9, r=.5))
    lens = union(s.ball(1.8, 4.2, .7, 3.4, 3.4), s.ball(34.6, 4.2, .7, 3.4, 3.4))
    sight = s.slab([(53.6, 9.6), (54.2, 8.5), (55.6, 8.5), (56.6, 11)], 1.2, r=.3)
    return s, [(slide, GUNMETAL, kit.level(kit.metal, .04, .72), dict(gloss=.66, relief=0, grain=.08)),
               (barrel, STEEL, kit.metal, dict(gloss=.6, relief=0, grain=.4)),
               (union(frame, spur, sight, k=.6), BLUED, kit.level(kit.metal, .1, .7), dict(gloss=.5, relief=0, grain=.1)),
               (union(guards, triggers), BLUED, kit.level(kit.metal, .1, .75), dict(gloss=.55, relief=.3, grain=.3)),
               (bump(grip, checks), WALNUT, wood, dict(gloss=.34, relief=.3, grain=.2)),
               (union(butt, screws), GUNMETAL, kit.level(kit.metal, .1, .8), dict(gloss=.5, relief=0, grain=.4)),
               (union(tube_, knob, rail, k=.5), BLUED, kit.level(kit.lacquer, .06, .5), dict(gloss=.6, relief=0, grain=.08)),
               (lens, ramp((14, 4, 30), (60, 30, 120), (120, 90, 200)), kit.level(kit.lacquer, .2, .7), dict(gloss=.9, relief=0))]


def _within(side, p, x0, x1, y0, y1, soft=1.0):
    x, y, _ = side.pixels(p)
    return smooth(0, soft, x - x0) * smooth(0, soft, x1 - x) * smooth(0, soft, y - y0) * smooth(0, soft, y1 - y)


def fusion():
    """White ceramic, with a teal cooling face, a warning stripe and a round breech."""
    s = Side(6, 31, 38)
    def half(x, y):
        """Thinner towards the back, and stepped down behind the curve that runs to the trigger."""
        curve = np.interp(y, [18, 21, 24, 27, 30, 33, 36], [48, 40, 36, 32.5, 30, 28.6, 27.4])
        return 7.0 - 1.4 * smooth(27, 44, x) - 1.5 * smooth(0, 1.2, x - curve) * smooth(19, 21, y)

    shell = s.slab([(7.4, 1.4), (9, .6), (45, .6), (48, 1.4), (50.4, 3), (51.6, 6), (51.6, 9), (52, 11.6), (52.6, 17), (54, 20), (55, 25), (57, 31), (59, 32.6),
                    (55, 34.2), (45, 34.8), (31, 34.8), (28, 35.6), (25, 38), (7.6, 38)], half, r=1.3,
                   holes=[[(32.4, 12.4), (45, 12.4), (45.8, 13.4), (45.4, 15.4), (44, 16.9), (42, 17), (32.4, 17), (31.6, 16), (31.6, 13.4)],
                          [(42, 20.4), (43.6, 21.6), (45, 27), (44.8, 31.8), (41, 32), (39.2, 31.4), (38, 30), (37.6, 28), (38, 25.8), (39.2, 23.4), (40.6, 21.4)]])
    front = s.slab([(1.6, 2.4), (3, 1), (8, .8), (8, 29), (2.6, 29), (1.6, 27.6)], 6.2, r=.9)
    seam = [s.block(6.9, -1, 7.7, 40, 9, r=.1)]
    vents = [s.block(x, 31, x + .8, 36, 1, r=.2, z=k * 7) for x in (24, 26) for k in (-1, 1)]
    white = cut(union(shell, front), *seam, *vents, k=.25)
    face = cut(union(s.slab([(0, 3), (2.4, 3), (2.4, 28), (0, 28)], 5.4, r=.4)),
               *[s.block(-1, y, 1.0, y + .9, 4.6, r=.15) for y in np.arange(4.4, 27, 2.0)], k=.2)
    knob = union(s.ball(50.4, 6.3, 6.1, 4.8, 8.2), cyl(2.6 * s.px, -8.6 * s.px, 8.6 * s.px, center=tuple(s.at(49.6, 6.2)[:2]), r=3, axis=2), k=2)
    grip = s.slab([(42.6, 18.6), (45, 18), (52, 18), (53, 21), (54.2, 26), (55.8, 31.8), (45.2, 32.4), (45.2, 28), (44, 23.4)], 5.2, r=1.4)
    ribs = lambda p: .7 * np.maximum(np.sin((p[:, 0] + p[:, 1]) * .8), np.sin((p[:, 0] - p[:, 1]) * .8)) * _within(s, p, 43, 57, 20, 31)
    print_ = stamp([("FUSION", .02, .06, .74)], 44, 13.2)

    colours, lay, lies = inks(CERAMIC, LILAC, HAZARD, ramp((214, 14, 8), (226, 60, 40)))
    warn = hazard(s, 7.4, 1.0)

    def printed(p, n, ao, edge):
        x, y, z = s.pixels(p)
        side = np.abs(n[:, 2]) > .6
        u = np.where(z > 0, (x - 11) / 11, (22 - x) / 11)
        within = lambda x0, x1, y0, y1: side & (x > x0) & (x < x1) & (y > y0) & (y < y1)
        out = lay(0, paint(p, n, ao, edge))
        out = np.where(within(11, 42, 5, 7) | within(40, 42, -1, 7), lay(1, .55 * (.4 + .6 * ao)), out)
        out = np.where(within(11, 22, 7.9, 11.2) & (print_(u, (y - 7.9) / 3.3) > .5), lay(3, .5), out)
        return np.where(within(11, 22, 12, 37.4), lay(2, warn(p, n, ao, edge)), out)
    return s, [(white, colours, printed, dict(gloss=.42, relief=0, grain=0, inks=lies)),
               (face, TEAL, kit.level(kit.metal, .2, .95), dict(gloss=.6, relief=0, grain=.3)),
               (knob, CERAMIC, kit.level(paint, .35, 1.15), dict(gloss=.55, relief=0, grain=0)),
               (bump(grip, ribs), WALNUT, wood, dict(gloss=.3, relief=.3, grain=.2))]


def carton(colour, wide, high, big, small, band, lid=None):
    """A cardboard box of cartridges, a corner to the front: a coloured sleeve over a white tray."""
    s = Side(6, 0, 0)
    h, w = high * 6.0, wide * 3.0
    tray = box((w - 2, h * .46, w - 2), (0, h * .46, 0), r=2.2)
    sleeve = box((w, h * .375, w), (0, h * .625, 0), r=2.0)
    flap = box((w * .56, 3, w * .56), (0, h + 1.2, 0), r=1.0)
    art = stamp([(big, -.03, .02, .50), (small, .56, .17, .125)] if isinstance(big, str) else [*big, *small], 40, 26)
    lines = stamp([], 40, 26, bar=[(.0, .70, 1, .77), (.0, .87, 1, .92)])

    def face(p):
        """Across and down each side of the box, 0 to 1."""
        q = p[:, [0, 2]]
        flat = np.abs(q).max(1) > w - 3
        first = np.abs(q[:, 0]) > np.abs(q[:, 1])
        u = np.where(first, -np.sign(q[:, 0]) * q[:, 1], np.sign(q[:, 1]) * q[:, 0]) / (2 * w) + .5
        return u, flat

    colours, lay, lies = inks(colour, CARD)

    def printed(p, n, ao, edge):
        u, flat = face(p)
        at = (u - .05) / .9, (h - 4 - p[:, 1]) / (h * .72)
        dark = lines(*at) * flat > .5
        v = paint(p, n, ao, edge)
        return np.where(art(*at) * flat > .5, lay(1, band * v + .12), lay(0, np.where(dark, .1, v + .14)))

    def board(p, n, ao, edge):
        u, flat = face(p)
        line = flat * (np.abs(p[:, 1] - h * .13) < h * .03) * (np.abs(u - .5) < .36)
        return (.70 + .10 * (noise(p * .3, 4) - .5) - .46 * line) * (.3 + .7 * ao)
    return s, [(tray, CARD, board, dict(gloss=.14, relief=0, grain=.04)),
               (sleeve, colours, printed, dict(inks=lies, gloss=.3, relief=0, grain=.03)),
               (flap, lid or colour, kit.level(paint, .1, .5), dict(gloss=.25, relief=0, grain=.03))]


def rounds():
    return carton(YELLOW, 18.4, 14.2, ".44", "MAGNUM\n50 RDS", 1.0)


def battery():
    """The fusion pistol's: a slate block between two taped cells, with a cream cap and two pins."""
    s = Side(6, 15.5, 24)
    cells = [union(s.block(a, 4.3, b, 24, 5.4, r=.9), s.block(a + .6, 3.7, b - .6, 6, 4.6, r=.6), k=.4) for a, b in ((.4, 10.4), (20.8, 30.8))]
    grooves = [s.block(a, y, b, y + .55, .5, r=.15, z=k * 5.4) for a, b in ((.9, 9.4), (21.8, 30.3)) for y in (8.6, 22.1) for k in (-1, 1)]
    middle = cut(s.block(9.8, 5.2, 21.4, 24, 6.4, r=.8),
                 *[s.block(11.2, y, 20, y + .6, .5, r=.2, z=k * 6.5) for y in (21.6,) for k in (-1, 1)], k=.3)
    collar = s.block(9.0, 5.0, 22.2, 6.9, 6.8, r=.5)
    colours, lay, lies = inks(SLATE, HAZARD)
    warn, shell = hazard(s, 3.5, -1.0), kit.level(kit.plate, .1, .88)

    def taped(p, n, ao, edge):
        x, y, z = s.pixels(p)
        return np.where((y > 10) & (y < 21), lay(1, warn(p, n, ao, edge)), lay(0, shell(p, n, ao, edge)))
    cap = cut(union(s.block(9.4, 1.4, 21.8, 5.4, 4.6, r=1.1), s.block(10.6, .9, 20.6, 3, 3.6, r=.8), k=.6),
              *[s.block(x, 2.2, x + .5, 5.4, .5, r=.15, z=k * 4.7) for x in (12.3, 15.0, 16.3, 19.0) for k in (-1, 1)], k=.3)
    pins = union(*[union(s.post(x, -.2, 5, .62, r=.25), s.post(x, 3.0, 4.6, 1.15, r=.3)) for x in (4.6, 26.6)])
    return s, [(cut(union(*cells), *grooves, k=.3), colours, taped, dict(inks=lies, gloss=.42, relief=0, grain=.12)),
               (union(middle, collar), SLATE, kit.level(kit.plate, .05, .72), dict(gloss=.4, relief=0, grain=.12)),
               (cap, CREAM, paint, dict(gloss=.36, relief=0, grain=.05)),
               (pins, ramp((60, 52, 26), (140, 126, 74), (206, 194, 140), (244, 238, 206)), kit.metal, dict(gloss=.65, relief=.3, grain=.3))]


def bent(points, sharp=(), times=2):
    """An outline with its corners rounded off, but for the ones numbered in sharp."""
    ring, hard = [A(q, float) for q in points], [k in sharp for k in range(len(points))]
    for _ in range(times):
        out, keep = [], []
        for k, q in enumerate(ring):
            if hard[k]:
                out.append(q), keep.append(True)
            else:
                out += [q + .25 * (ring[k - 1] - q), q + .25 * (ring[(k + 1) % len(ring)] - q)]
                keep += [False, False]
        ring, hard = out, keep
    return [tuple(q) for q in ring]


def round_(middle, tall, wide, low=.12):
    """Half the thickness of a round body along the picture: tall above and below row middle, wide to the sides."""
    return lambda x, y: wide * np.sqrt(np.clip(1 - ((y - middle) / tall) ** 2, low, 1))


def rounded(top, wide, tall, low=.10):
    """Half the thickness of a body whose top is round: wide below, narrowing over tall rows up to row top."""
    return lambda x, y: wide * np.sqrt(np.clip(1 - np.clip((top + tall - y) / tall, 0, 1) ** 2, low, 1))


def rifle():
    """The MA-75B: a long silver shroud over a black grenade launcher, a ribbed magazine, a dark wooden grip and stock."""
    s = Side(6, 56, 54)
    girth = lambda x, y: round_(8.4, 8.2, 6.8)(x, y) * np.sqrt(np.clip((x + 1.2) / 9, .25, 1)) * (1 - .25 * smooth(76, 88, x))
    shroud = s.slab(bent([(0, 14.4), (0, 9.4), (1.6, 6.4), (4.6, 3.6), (9, 2), (16, 1.2), (72, 1.2), (79, 2.2), (84, 4.6), (86, 9), (86.8, 14.2)], (0, 10)), girth, r=1.1)
    bulge = s.slab(bent([(33, 12), (53, 12), (53, 17.4), (51.6, 19), (38, 19), (35, 17)], (0, 1)), round_(12.6, 7.4, 7.3, .05), r=1.6)
    shroud = cut(shroud, s.rod(-2, 5, 9.2, 1.9, r=.2), s.block(-2, 13.4, 87, 13.8, 9, r=.1),
                 *[s.block(x, 7.4, x + 6, 8.8, 1.2, r=.4, z=k * 6.9) for x in (13, 22, 31) for k in (-1, 1)],
                 s.block(58, 9.2, 72, 12.2, .7, r=.3, z=6.6), k=.4)
    muzzle = cut(s.rod(-.6, 8, 9.2, 1.7, r=.3), s.rod(-2, 3, 9.2, .95, r=.1))
    rail = cut(s.block(40, -.2, 59, 2, 2.0, r=.3), *[s.block(x, -1, x + .8, .6, 3, r=.1) for x in np.arange(42, 58, 2.4)], k=.1)
    under = s.slab([(3, 13.6), (90, 13.6), (90, 20.4), (77.5, 20.6), (77.5, 21), (59, 20.6), (54.4, 19.6), (53.6, 23), (52.8, 27.8), (37.6, 27.8), (36, 27),
                    (26, 27), (25.6, 21.6), (21, 20.4), (14, 18), (5, 15.6)], lambda x, y: np.where(x < 56, round_(17, 11.5, 6.4)(x, y) * (.55 + .45 * smooth(4, 26, x)), 4.8), r=1.0)
    under = cut(under, *[s.block(x, 16.4, x + 1.1, 19.4, .8, r=.3, z=k * 4.6) for x in (79, 82, 85) for k in (-1, 1)],
                *[s.block(x, 22, x + .7, 27, .8, r=.2, z=k * 4.6) for x in (31, 34, 37, 40, 43, 46, 49) for k in (-1, 1)], k=.3)
    launcher = cut(s.rod(20.8, 28, 24.6, 2.4, r=.4), s.rod(18, 26, 24.6, 1.6, r=.1))
    well = s.slab([(59.6, 15), (77, 15), (76.4, 27.2), (60, 27.2)], 5.2, r=.8)
    well = cut(well, *[s.block(x, 18.6, x + .7, 25.4, .6, r=.2, z=k * 5.2) for x in np.arange(62, 76, 2.0) for k in (-1, 1)], k=.2)
    clip = s.slab([(59.6, 27), (75.8, 27), (75.2, 34), (73.6, 42), (71, 50), (69.6, 54), (65, 53), (55.6, 48), (57.6, 42), (59, 34)], 4.3, r=.9)
    groove = [s.bar([(71.8, 30), (70.6, 38), (69, 44), (67.2, 49.4)], .45, z=k * 4.4) for k in (-1, 1)]
    clip = cut(clip, *groove, s.block(50, 27.3, 80, 28.1, 9, r=.1), k=.3)
    front = union(s.bar([(58.2, 20), (57.8, 24.6)], .7), s.bar([(58.6, 27.4), (57.8, 31.4)], .7),
                  s.bar([(79, 20), (79.4, 24), (81.4, 26.8), (85, 27)], .62), s.bar([(83, 20.4), (82.4, 22.6), (83.4, 24.8)], .7), k=.4)
    receiver = s.slab([(84.6, 4.4), (96, 4.6), (97, 8), (97, 15.4), (90.4, 16.2), (90, 21), (80, 20.4), (84, 13)], 4.9, r=1.0)
    screws = union(*[cyl(.95 * s.px, -5.2 * s.px, 5.2 * s.px, center=tuple(s.at(x, y)[:2]), r=1.0, axis=2) for x, y in ((88, 7), (87.4, 17.4), (93.6, 12.4))])
    stock = s.slab(bent([(94, 7.6), (104, 7.6), (113, 8.8), (119.4, 8.6), (120.6, 11), (120.6, 24.6), (118.6, 25), (114.4, 22), (109.4, 18.2), (104, 15), (99, 14), (94, 15)], (0, 4, 5, 11)),
                   lambda x, y: 3.6 + .5 * smooth(100, 118, x), r=1.2)
    cheek = s.slab(bent([(94, 4.8), (100, 4.8), (108, 5.7), (114, 7), (118.4, 8.6), (118, 10.4), (112, 9.8), (104, 8.4), (94, 7.8)], (0, 8)), 3.5, r=1.3)
    pad = s.slab([(119.2, 8.8), (121, 9.6), (121.2, 24.4), (119.2, 25)], 4.4, r=.7)
    grip = s.slab(bent([(83.4, 19.6), (89.6, 19.6), (89.8, 25), (94, 26), (95, 30.6), (97.4, 31.6), (96.4, 33.8), (92.6, 35.8), (90.4, 37.6), (88.4, 37), (88.2, 32.6), (86.2, 31.4), (86, 27),
                        (83, 26)], (0, 1)), lambda x, y: 3.4 + .4 * smooth(22, 30, y), r=1.4)
    colours, lay, lies = inks(SILVER, IRON)
    coat = kit.level(kit.metal, .12, .70)

    def silver(p, n, ao, edge):
        x, y, z = s.pixels(p)
        nose = smooth(11, 3, x + 1.5 * (noise(p * .05, 2) - .5))
        return lay(0, coat(p, n, ao, edge) * (1 - .55 * nose))
    return s, [(union(shroud, bulge, k=.8), colours, silver, dict(gloss=.55, relief=0, grain=.06, inks=lies)),
               (union(muzzle, launcher), SILVER, kit.level(kit.metal, .05, .5), dict(gloss=.5, relief=0, grain=.2)),
               (union(rail, under, front, receiver, k=.4), IRON, kit.level(paint, .02, .42), dict(gloss=.4, relief=0, grain=.1)),
               (well, SILVER, kit.level(kit.metal, .1, .62), dict(gloss=.45, relief=0, grain=.1)),
               (clip, SILVER, kit.level(paint, .08, .52), dict(gloss=.4, relief=0, grain=.08)),
               (screws, STEEL, kit.metal, dict(gloss=.6, relief=0)),
               (union(stock, pad, k=.3), IRON, kit.level(paint, .05, .48), dict(gloss=.3, relief=0, grain=.1)),
               (union(cheek, grip), MAHOGANY, kit.level(wood, .0, .55), dict(gloss=.4, relief=.3, grain=.15))]


def shotgun():
    """The WSTE: two blued barrels over a wooden fore-end, a bright breech block and a curved wooden stock."""
    s = Side(6, 40, 32)
    barrels = [cut(s.rod(-.2, 42, 3.7, 3.1, r=.4, z=z), s.rod(-2, 12, 3.7, 2.35, r=.1, z=z)) for z in (-2.9, 2.9)]
    rib = s.block(0, .2, 42, 2.4, 1.0, r=.3)
    band = s.block(1.4, .1, 3.0, 7.3, 6.2, r=.6)
    receiver = s.slab([(30.6, 1.2), (56, .6), (59.4, 1.4), (61.4, 3.4), (62, 8), (62.2, 12), (58, 13), (57, 16), (38.8, 16), (38.6, 9), (34.4, 8.4), (32, 6)],
                      lambda x, y: np.where(y < 9, round_(5, 5.2, 6.4, .3)(x, y), 5.0), r=1.0)
    receiver = cut(receiver, *[s.block(41.8, 2.0, 53.2, 7.6, .9, r=.3, z=k * 6.4) for k in (-1, 1)],
                   *[s.block(39.6, y, 56.4, y + .8, .6, r=.15, z=k * 5.0) for y in (10.2, 13.0) for k in (-1, 1)], k=.3)
    bolt = s.slab([(42.2, 2.3), (52.8, 2.3), (52.8, 7.3), (42.2, 7.3)], round_(5, 5.2, 6.3, .3), r=.4)
    studs = union(*[cyl(r * s.px, -d * s.px, d * s.px, center=tuple(s.at(x, y)[:2]), r=1.0, axis=2) for x, y, r, d in ((56.4, 4.4, 1.4, 6.6), (59.8, 11.2, 1.0, 5.5), (47.4, 12.1, .7, 5.3))])
    flutes = lambda p: 1.5 * np.clip(np.cos((s.pixels(p)[0] - 20) * 2 * np.pi / 4.0) - .35, 0, 1) * smooth(12.5, 15.5, s.pixels(p)[1])
    fore = s.slab(bent([(2.2, 6.6), (9.6, 4.6), (31, 4.6), (33.6, 8.4), (39, 9.2), (39, 17.8), (14.4, 17.8), (9.6, 16), (5, 13.8), (2.8, 10.4)], (0, 1, 2, 4, 5)),
                  lambda x, y: 6.6 - 2.2 * smooth(12, 18, y) - 1.4 * smooth(8, 2, x), r=1.7)
    plate_ = s.slab([(38.6, 15.4), (60, 15.4), (60, 18), (45, 18), (42, 16.8), (38.6, 16.8)], 3.8, r=.6)
    guard = s.bar([(45, 17.6), (46, 19.6), (48.6, 21.4), (52, 21.9), (55, 21.3), (57.2, 19.8), (58.6, 17.8)], .62)
    trigger = s.bar([(53.2, 17.6), (53.8, 19.2), (53.0, 21)], .7)
    stock = s.slab(bent([(58, 9), (60.6, 8.4), (62, 5.4), (64, 4.2), (67, 4), (66.6, 7.8), (68, 9), (72, 9.4), (77, 10.4), (81.4, 12.4), (84.6, 15.2), (86, 18.6), (85.6, 24), (84, 30),
                         (80, 31.6), (79.4, 28.6), (78, 25), (75.2, 22), (70.4, 20.2), (66, 18.2), (58, 18)], (0, 4, 13, 14, 20)), lambda x, y: 4.4 + 1.0 * smooth(66, 82, x), r=2.2)
    butt = s.slab(bent([(84.4, 18), (87, 17.8), (87.4, 26), (85.8, 29.6), (82.6, 31.2), (79, 32), (79, 30.6), (82.4, 29.4), (84.2, 26)], (0, 1, 5, 6)), 5.6, r=.8)
    steel = kit.level(kit.lacquer, .04, .52)
    return s, [(union(*barrels, rib, band, k=.4), STEELBLUE, steel, dict(gloss=.62, relief=0, grain=.08)),
               (receiver, STEELBLUE, steel, dict(gloss=.6, relief=0, grain=.08)),
               (union(bolt, studs), SILVER, kit.level(kit.metal, .2, .95), dict(gloss=.7, relief=0, grain=.15)),
               (plate_, IRON, kit.level(kit.metal, .05, .55), dict(gloss=.5, relief=0, grain=.1)),
               (union(guard, trigger), STEELBLUE, kit.level(kit.metal, .05, .6), dict(gloss=.6, relief=0)),
               (bump(fore, flutes), MAHOGANY, kit.level(wood, .0, .55), dict(gloss=.42, relief=.3, grain=.12)),
               (stock, MAHOGANY, kit.level(wood, .0, .55), dict(gloss=.42, relief=.3, grain=.12)),
               (butt, STEELBLUE, kit.level(paint, .0, .38), dict(gloss=.4, relief=0, grain=.1))]


def smg():
    """The KKV-7: a black shroud in front, a blue steel body on top of a thick magazine, a dark grip."""
    s = Side(6, 45, 51)
    shroud = s.slab([(0, 13), (1.2, 11.2), (13, 10.2), (21, 9.2), (44.4, 9.2), (45, 12), (45, 25.6), (22, 25.6), (12, 24.6), (1, 23.8), (.8, 21), (0, 20)],
                    lambda x, y: (5.6 + 1.2 * smooth(0, 22, x)) * np.sqrt(np.clip(1 - ((y - 15.4) / 7.0) ** 2, .30, 1)), r=1.1)
    shroud = cut(shroud, s.rod(-2, 3, 15.4, 2.6, r=.3), *[s.block(-1, 20, 46, 20.8, .7, r=.2, z=k * 5.0) for k in (-1, 1)],
                 *[s.block(x, 22, x + 3.4, 23.6, .6, r=.4, z=k * 4.2) for x in (6, 13, 20, 27, 34) for k in (-1, 1)], k=.4)
    muzzle = cut(s.rod(-.4, 6, 15.4, 1.9, r=.3), s.rod(-2, 4, 15.4, 1.1, r=.1))
    post = cut(union(s.block(46, .2, 50, 11, 1.7, r=1.0), s.block(45.4, 7.4, 50.8, 10.6, 2.6, r=.7), k=.6), s.pin(48.2, 2.6, .9, 4, r=.1), k=.2)
    bead = s.ball(48.2, 2.6, .8, .8, 1.5)
    body = s.slab([(45, 10), (47, 9.4), (91, 9.4), (91.4, 11), (91.4, 21.6), (90, 24), (47, 24), (45, 21.8)], round_(16.6, 7.8, 7.4), r=1.0)
    body = cut(body, *[s.block(44, y, 92, y + .55, d, r=.15, z=k * 7) for y, d in ((12.4, 1.4), (17.8, .7), (20.6, 1.5)) for k in (-1, 1)],
               k=.3)
    ridge = s.block(56, 14.8, 90.6, 16.1, 7.7, r=.5)
    sight = cut(s.slab([(76.6, 10), (77, 5.2), (81.6, 5.2), (82, 6.2), (84, 6.6), (84.6, 10)], 2.6, r=.6), s.block(75, 4, 86, 7, .8, r=.2), k=.3)
    # A drum that lies along the gun, as in the player's hands: round seen from the front.
    drum = s.slab(bent([(50, 25), (64.8, 25), (64.8, 41.6), (63, 46.6), (61, 47.8), (57, 47.8), (52, 46.4), (48.2, 45.2), (48.2, 40), (49.4, 32)], (0, 1, 2)), round_(36, 12.2, 11), r=1.2)
    drum = union(drum, s.block(63.4, 30, 65.4, 42, 6, r=.6))
    collar = s.block(51, 23, 64.4, 27, 5.4, r=.6)
    catch = union(s.bar([(49.6, 30.6), (48.2, 34.4), (47.8, 37.6)], .7), s.block(46.8, 31.6, 49, 33, 1.4, r=.4), k=.4)
    under = s.slab([(64.6, 23.4), (87, 23.4), (87, 28), (85.6, 29), (81, 29), (81, 30), (66, 30), (64.6, 28)], 4.4, r=.9)
    guard = s.bar([(65.6, 29), (65.8, 32.4), (67.2, 34.6), (69.6, 35.4), (72.4, 35.2)], .62)
    trigger = s.bar([(69.6, 29.4), (69.8, 31.2), (68.6, 32.8)], .75)
    grip = s.slab(bent([(72, 28), (81, 28), (81.2, 32.4), (85, 33.8), (87.6, 37.4), (89.6, 41), (91.2, 45), (91.2, 50.6), (81, 50.6), (79.8, 45), (77, 41.4), (74, 39.6), (73.8, 36), (71, 35), (72, 33)], (0, 1, 7, 8)),
                  lambda x, y: 4.0 + .6 * smooth(34, 46, y), r=1.6)
    checks = lambda p: .7 * np.maximum(np.sin((p[:, 0] + p[:, 1]) * .55), np.sin((p[:, 0] - p[:, 1]) * .55)) * _within(s, p, 74, 91, 36, 48)
    colours, lay, lies = inks(STEELBLUE)
    blue = kit.level(kit.lacquer, .08, .68)

    def fading(p, n, ao, edge):
        x, y, z = s.pixels(p)
        return lay(0, blue(p, n, ao, edge) * (1 - .9 * smooth(34, 42, y)))
    return s, [(shroud, IRON, kit.level(paint, .1, .62), dict(gloss=.42, relief=0, grain=.08)),
               (union(muzzle, bead), SILVER, kit.level(kit.metal, .1, .8), dict(gloss=.6, relief=0)),
               (union(body, post, sight, k=.5), STEELBLUE, blue, dict(gloss=.6, relief=0, grain=.08)),
               (ridge, STEELBLUE, kit.level(kit.metal, .5, 1.0), dict(gloss=.75, relief=0, grain=.1)),
               (union(drum, collar, catch, k=.4), colours, fading, dict(gloss=.55, relief=0, grain=.08, inks=lies)),
               (union(under, guard, trigger, k=.4), IRON, kit.level(paint, .05, .42), dict(gloss=.4, relief=0, grain=.1)),
               (bump(grip, checks), IRON, kit.level(paint, .05, .4), dict(gloss=.28, relief=0, grain=.1))]


def clip_box():
    return carton(RED, 22.6, 17.4, [("MA-75B", -.02, .05, .30), ("52", .02, .36, .30)], [("ASSAULT\nRIFLE", .50, .42, .125)], .8, lid=CARD)


def needles():
    return carton(BLUE, 18.4, 14.2, [("10", -.03, .02, .50), ("mm", .40, .30, .20)], [("KKV-7\n32 RDS", .58, .06, .12)], .85)


def shells():
    """Two red shotgun shells on their brass heads."""
    s = Side(6, 9.5, 24)
    cases, heads = [], []
    for x, z, r in ((5.4, -3.2, 4.4), (14, 2.6, 4.9)):
        case = union(s.post(x, 23, .9, r, r=.7, z=z))
        cx, _, cz = s.at(x, 0, z)

        def crimp(p, cx=cx, cz=cz):
            """The folded end: six creases that meet in the middle."""
            a, d = np.arctan2(p[:, 2] - cz, p[:, 0] - cx), np.hypot(p[:, 0] - cx, p[:, 2] - cz) / 6
            return -(1.6 * smooth(4.0, .5, d) + 1.0 * np.clip(np.cos(a * 6), .5, 1) * smooth(4.2, 3, d)) * smooth(2.4, 1.4, s.pixels(p)[1])
        cases.append(bump(case, crimp))
        heads.append(union(s.post(x, 23.6, 19.2, r + .25, r=.35, z=z), s.post(x, 24, 22.7, r + .75, r=.35, z=z), k=.3))
    return s, [(union(*cases), WAX, kit.level(paint, .05, .85), dict(gloss=.45, relief=0, grain=.02)),
               (union(*heads), BRASS, kit.level(kit.metal, .1, .8), dict(gloss=.6, relief=0, grain=.12))]


ITEMS = {
    # sequence, title, shape, voxel, share of triangles kept, size of the skin, turned by, how large a
    # pixel of its picture is in the world (6 on the drawing board), how fine its scratches are (0: none)
    "magnum": (0, "The magnum pistol", magnum, 1.4, .2, 1024, 0, 4, 0),
    "fusion": (1, "The fusion pistol", fusion, 1.7, .15, 1024, 0, 4, 0),
    "rounds": (3, "Magnum cartridges", rounds, 3.0, .15, 512, 45, 6, 0),
    "rifle": (2, "The assault rifle", rifle, 2.2, .15, 1024, 0, 6, 0),
    "clip-box": (5, "Assault rifle cartridges", clip_box, 3.0, .15, 512, 45, 6, 0),
    "shotgun": (18, "The shotgun", shotgun, 2.0, .22, 1024, 0, 6, 0),
    "shells": (19, "Shotgun shells", shells, 1.4, .4, 512, 0, 6, 0),
    "smg": (25, "The submachine gun", smg, 2.0, .28, 1024, 0, 6, 0),
    "needles": (24, "Submachine gun flechettes", needles, 3.0, .15, 512, 45, 6, 0),
    "battery": (4, "The fusion pistol's battery", battery, 1.4, .15, 512, 0, 6, 0),
}


def make(name):
    sequence, title, shape, voxel, keep, size, yaw, px, fine = ITEMS[name]
    pieces = shape()[1]
    parts = lambda: [Part(f, k, "Item", voxel=voxel, keep=keep, hard=38) for k, (f, *_) in enumerate(pieces)]
    materials = [Material(colours, surface, **how) for _, colours, surface, how in pieces]
    return Creature("item-" + name, title, 7, RIG, parts, {sequence: (title, lying(yaw))}, materials, scale=px / 6, size=size, fineness=fine)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in ITEMS]
    sys.argv[1:] = [a for a in sys.argv[1:] if a not in ITEMS]
    for name in names or ITEMS:
        make(name).main()
