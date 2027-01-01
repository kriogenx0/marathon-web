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



def lying(yaw=0, across=0, up=0):
    return [{"Item": (turn(yaw=yaw), A([float(across), up, 0]))}]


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
COPPER = ramp((34, 14, 8), (88, 44, 28), (134, 68, 42), (176, 92, 58), (226, 150, 110))
MOSS = ramp((3, 6, 4), (14, 26, 18), (28, 48, 32), (44, 74, 48), (84, 118, 86))
MAGENTA = ramp((8, 0, 6), (46, 0, 26), (84, 2, 46), (134, 0, 66), (190, 0, 94), (244, 90, 164))
CHITIN = ramp((9, 0, 5), (50, 0, 24), (90, 0, 43), (142, 0, 64), (198, 0, 94), (226, 6, 110))  # the alien weapon: Bungie's own magenta
GRIPPED = ramp((7, 0, 4), (36, 0, 18), (70, 0, 35), (108, 0, 51), (156, 4, 74), (214, 24, 112))  # its handle, darker where it is held
CLAW = ramp((40, 22, 8), (104, 70, 26), (168, 128, 56), (214, 180, 98), (246, 226, 168))
AMBER = ramp((40, 38, 0), (104, 100, 0), (164, 160, 0), (196, 194, 4), (232, 230, 70))
OLIVE = ramp((10, 9, 0), (36, 32, 0), (58, 52, 2), (92, 86, 20))
YELLOW = ramp((44, 42, 0), (108, 106, 0), (170, 168, 4), (206, 202, 10), (232, 228, 60))
SLATE = ramp((14, 15, 26), (36, 38, 58), (62, 65, 94), (90, 94, 134), (134, 140, 186))
CREAM = ramp((70, 66, 50), (150, 144, 112), (208, 202, 170), (240, 236, 214))
HAZARD = ramp((8, 8, 6), (22, 20, 4), (190, 180, 6), (240, 230, 20))


LAMP = ramp((60, 0, 0), (130, 0, 0), (200, 2, 0), (252, 8, 4), (255, 90, 70))
FOREST = ramp((8, 22, 12), (24, 50, 30), (48, 88, 54), (92, 138, 94))
SKIN_ = ramp((96, 60, 44), (190, 140, 112), (226, 184, 156))
BOARD = ramp((2, 3, 6), (12, 14, 24), (24, 28, 44), (46, 52, 74))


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
    # Broad: as wide as Bungie's, and flush with the top of the gun (Alex).
    knob = s.slab([(45.2, 4.2), (46.4, 2.4), (50, 1.3), (53.4, 2.5), (56, 4.9), (57.2, 7.4), (56.6, 9.4), (54.6, 10.2), (47, 10.2), (45.4, 9)], lambda x, y: 8.4 - .012 * (x - 50) ** 2 - .05 * (y - 6) ** 2, r=3.1)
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
    rib = s.block(20, .45, 42, 4, 2.3, r=.4)           # the flat part, in between their back halves (Alex)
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
    # A ring sight, seen from its edge, with a pin in it; a small tube on top of a larger one (Alex), as in the player's hands.
    post = union(torus(4.3 * s.px, .62 * s.px, tuple(s.at(48.2, 4.6)), axis=0), s.block(45.8, 8.0, 50.6, 11, 2.6, r=.8), k=.6)
    bead = s.bar([(48.2, 8.6), (48.2, 4.6)], .55)
    body = union(s.rod(45, 91.4, 18.3, 5.7, r=.8), s.rod(45.6, 90, 12.2, 2.75, r=1.2), k=.8)
    body = cut(body, *[s.block(44, 20.6, 92, 21.15, 1.5, r=.15, z=k * 6.4) for k in (-1, 1)], k=.3)
    ridge = union(s.rod(87.0, 90.6, 18.3, 6.05, r=.35), s.rod(85.6, 88.4, 12.2, 3.05, r=.3))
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
               (ridge, STEELBLUE, kit.level(kit.lacquer, .16, .8), dict(gloss=.65, relief=0, grain=.08)),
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


def grenades():
    """Five rifle grenades in a bunch: dark green cases with round copper heads."""
    s = Side(6, 15.5, 22)
    cases, heads = [], []
    for x, z in ((10, 3.4), (21.2, 3.4), (3.9, -1.8), (27.4, -1.8), (15.3, -4.6)):
        cases.append(union(s.post(x, 21.9, 9.6, 3.35, r=.3, z=z), s.post(x, 22, 20.6, 3.75, r=.35, z=z), k=.3))
        heads.append(union(both(s.ball(x, 9.6, 3.7, 5.2, 3.7, z=z), s.block(x - 5, 0, x + 5, 9.8, 5, r=.1, z=z)), s.post(x, 10.9, 9.2, 3.85, r=.4, z=z), k=.3))
    return s, [(union(*cases), MOSS, kit.level(paint, .1, .85), dict(gloss=.45, relief=0, grain=.08)),
               (union(*heads), COPPER, kit.level(kit.metal, .15, .85), dict(gloss=.6, relief=0, grain=.12))]


def rockets():
    """Two rockets on their tails: a red nose, a silver body with a red band, red fins."""
    s = Side(6, 15.5, 58)
    noses, bodies, dark, fins = [], [], [], []
    for x, z, yaw in ((8.2, -3.4, 25), (23.2, 3.4, -15)):
        noses.append(both(s.ball(x, 14, 4.75, 13.6, 4.75, z=z), s.block(x - 6, -2, x + 6, 13.4, 6, r=.1, z=z)))
        bodies.append(union(cut(s.post(x, 51.4, 15.6, 4.7, r=.5, z=z), s.post(x, 50.2, 49.7, 9, r=.05, z=z)), s.post(x, 56.4, 51, 2.9, r=.4, z=z)))
        dark.append(union(s.post(x, 16.2, 12.8, 4.35, r=.2, z=z), s.post(x, 52.6, 48, 3.9, r=.2, z=z)))
        fin = s.slab([(4.2, 41.4), (5.6, 40.6), (7.4, 44), (8.6, 49), (8.7, 57), (7.6, 58), (5.4, 55.2), (4.2, 53)], .55, r=.3)
        shift = s.at(0, 0)[0]

        def around(p, a, fin=fin, x=x, z=z):
            q = p - A([(x - s.x0) * 6, 0, z * 6])
            c, d = np.cos(a), np.sin(a)
            return fin(np.stack([q[:, 0] * c + q[:, 2] * d + shift, q[:, 1], q[:, 2] * c - q[:, 0] * d], 1))
        for k in range(4):
            f = lambda p, a=np.radians(yaw + 90 * k), around=around: around(p, a)
            m = A([(x - s.x0) * 6, 0, z * 6])
            f.bounds = m + A([-56, -2, -56]), m + A([56, 110, 56])
            fins.append(f)
    bands = [cut(s.post(x, 24.8, 21.2, 4.95, r=.25, z=z), s.block(x - 1.4, 18, x - .1, 28, 6, r=.05, z=z + 6)) for x, z in ((8.2, -3.4), (23.2, 3.4))]
    return s, [(union(*noses), WAX, kit.level(paint, .05, .8), dict(gloss=.6, relief=0, grain=.02)),
               (union(*bodies), SILVER, kit.level(paint, .30, .98), dict(gloss=.6, relief=0, grain=.02)),
               (union(*bands), WAX, kit.level(paint, .05, .8), dict(gloss=.5, relief=0, grain=.02)),
               (union(*dark), IRON, kit.metal, dict(gloss=.5, relief=0)),
               (union(*fins), WAX, kit.level(paint, .05, .8), dict(gloss=.5, relief=0, grain=.02))]


def launcher():
    """The SPNKR: two long black barrels, the second below the first and behind it, in two collars
    that run round both; a padded bar over a shoulder rest, a trigger unit and a wooden grip on the
    side that faces you. The same gun as launcher_whole() in tools/weapons3d/models.py."""
    s = Side(6, 70, 49)
    top, low = A([6.3, 3.0]), A([13.8, -3.7])       # row and depth of each barrel's axis

    def rods(x0, x1, radius, r=.3):
        return union(*[s.rod(x0, x1, y, radius, r=r, z=z) for y, z in (top, low)])

    def hull(x0, x1, radius, r=.3):                 # round both barrels, straight between them
        mid, half = s.at((x0 + x1) / 2, 0)[0], (x1 - x0) / 2 * s.px
        p0, p1 = s.at(0, *top)[1:], s.at(0, *low)[1:]

        def f(p):
            t = np.clip((p[:, 1:] - p0) @ (p1 - p0) / ((p1 - p0) @ (p1 - p0)), 0, 1)
            d = np.linalg.norm(p[:, 1:] - p0 - t[:, None] * (p1 - p0), axis=1) - (radius - r) * s.px
            e = np.abs(p[:, 0] - mid) - half + r * s.px
            return np.minimum(np.maximum(d, e), 0) + np.hypot(np.maximum(d, 0), np.maximum(e, 0)) - r * s.px
        reach = A([half, radius * s.px, radius * s.px]) + 4
        f.bounds = (A([mid, *np.minimum(p0, p1)]) - reach, A([mid, *np.maximum(p0, p1)]) + reach)
        return f

    def plate(outline, half, z, **k):               # an outline, z towards the viewer
        return place(s.slab(outline, half, **k), at=(0, 0, z * s.px))

    seams = union(*[s.block(3, y - .16, 133, y + .16, .3, r=.05, z=z + k * 5.05) for y, z in (top, low) for k in (-1, 1)])
    barrels = cut(rods(2.4, 138.6, 5.05, .2), rods(-9, 27, 4.1, .1), seams)
    mouths = cut(rods(1, 4, 5.12, .45), rods(-9, 20, 4.0, .1))
    backs = cut(rods(137, 144.2, 5.05, .45), rods(141.4, 150, 4.3, .1))
    ends = union(rods(25.6, 29, 4.4), cut(rods(139, 143.4, 4.0, .6), rods(142.9, 150, 2.4, .2)))
    collars = cut(union(*[union(hull(x0, x1, 5.65, .4), hull(x0 + 2.6, x1 - 2.6, 5.95, .35), k=.3 * s.px) for x0, x1 in ((53, 63), (133, 143.4))]),
                  hull(40, 150, 5.0))
    webs = cut(union(hull(55.4, 60.8, 5.3), hull(135.4, 141, 5.3)), rods(40, 150, 4.8))
    bar = union(s.block(79.4, 15, 139.6, 21.4, 2.5, r=1.5, z=2.4), s.block(78.6, 15.9, 140.4, 20.6, 1.9, r=.8, z=2.4), k=.5 * s.px)
    rest = plate(bent([(80.4, 20), (138.4, 20), (138, 24.6), (134, 28), (128, 31.4), (124, 35), (120.4, 38.2), (117.6, 36.4), (114.4, 30.6), (110, 27.4), (105, 26.4), (100, 28.2), (97, 32), (95.4, 36.4),
                       (92.4, 38), (87, 36), (83.6, 31.6), (81, 26)], (0, 1)), 1.5, 1.8, r=.6,
                 holes=[[(86, 26), (90.2, 26), (90.2, 29.4), (88.2, 31), (86.2, 29)]])
    pad = plate(bent([(94.6, 37.2), (96.2, 31), (99.5, 27), (105, 25.1), (110.4, 26.1), (115, 29.8), (118.4, 37.2), (116.8, 37), (113.4, 31.2), (109.6, 28.2), (105, 27.2), (101, 28.8), (98.4, 32.6), (96.8, 37)], (0, 6, 7, 13)),
                2.1, 1.8, r=.45)
    rail = s.block(54, 19.6, 84, 24, 1.2, r=.5, z=2.0)
    under = union(plate(bent([(29, 17.2), (57, 17.2), (57, 21.6), (38, 21.6), (36, 24), (29, 24)], (0, 1, 2, 5)), 1.3, 2.2, r=.4),
                  plate(bent([(47.6, 18), (58.6, 18), (59.4, 21), (57.8, 24.6), (53, 25.6), (48.4, 24.4)], ()), 1.9, 2.3, r=.5), k=.3 * s.px)
    shine = union(plate(bent([(35, 17.4), (56.4, 17.4), (56.4, 19), (40, 19), (38.8, 20), (39, 22), (41.4, 23.4), (53, 23.4), (53, 25), (41, 25), (36.6, 23.6), (35, 21.4)], (1, 2, 7, 8)), 1.5, 3.1, r=.5),
                  s.ball(51.4, 21, 1.5, 1.5, 1.2, z=4.1), s.block(53.6, 20.6, 58.4, 21.5, .6, r=.25, z=4.1), k=.2 * s.px)
    trigger = s.bar([(49, 23.6), (46.6, 24.2), (45.6, 25.6), (45.4, 27.4)], .62, z=2.3)
    # The grip is shaped for a right hand (Alex): grooves for three fingers in front, a hollow under the
    # rail for the thumb, a swell for the palm and a flared end. In the pixels of launcher_whole().
    hand = lambda x, y: ((x - 51.6) / .85 + 55.6, (y - 23.2) / .85 + 25.6)
    wide = lambda x, y: .85 * np.interp(y, [25.4, 28, 30, 33.5, 36.8, 39.4], [1.15, 1.35, 1.6, 1.95, 1.75, 2.1]) * np.sqrt(np.clip(1 - .62 * ((x - 60.6 - .11 * (y - 28)) / 4.6) ** 2, .2, 1))
    grip = plate(bent([(51.6 + .85 * (x - 55.6), 23.2 + .85 * (y - 25.6)) for x, y in (
        (55.6, 25.6), (56, 28.4), (57.1, 30.1), (56.6, 31.7), (57.7, 33.2), (57.2, 34.8), (58.3, 36.3), (57.7, 38.3), (57.8, 39.9), (59.5, 40.7),
        (64.3, 40.5), (66.1, 39.6), (65.7, 38), (64.5, 36), (64.5, 33.6), (64.5, 31.6), (63.6, 29.6), (62.6, 28), (63.4, 26.8), (64, 25.6))]), lambda x, y: wide(*hand(x, y)), 2.3, r=1.0)
    shine = union(shine, place(s.ball(57.1, 34.5, .5, .5, 1.95), at=(0, 0, 2.3 * s.px)))   # its screw

    def held(p, n, ao, edge):                       # a panel of fine diamonds on each side, for the palm and the fingertips
        x, y = hand(*s.pixels(p)[:2])
        rim = np.hypot((x - 61.1 - .11 * (y - 28)) / 2.1, (y - 33.4) / 3.6) - 1
        saw = lambda t: np.abs((t / .8) % 1 - .5) * 2
        lines = np.clip(-rim * 8, 0, 1) * np.maximum(saw(x + .6 * y), saw(x - .6 * y)) ** 3 + .9 * np.exp(-(rim * 14) ** 2)
        return wood(p, n, ao, edge) * (1 - .55 * lines * (np.abs(n[:, 2]) > .4))

    def even(low, high):                            # no wear: the walls are so thin that all of them would count as edges
        return kit.level(lambda p, n, ao, edge: kit.metal(p, n, ao, np.minimum(edge, .45)), low, high)
    black = even(.16, .74)
    return s, [(barrels, IRON, black, dict(gloss=.55, relief=0, grain=.06)),
               (mouths, IRON, black, dict(gloss=.55, relief=0, grain=.06, voxel=1.1)),
               (backs, IRON, black, dict(gloss=.55, relief=0, grain=.06)),
               (union(ends, webs), IRON, kit.level(kit.metal, .0, .3), dict(gloss=.4, relief=0)),
               (collars, SILVER, even(.04, .44), dict(gloss=.6, relief=0, grain=.06)),
               (bar, IRON, kit.level(paint, .2, .85), dict(gloss=.42, relief=0, grain=.06)),
               (rest, SILVER, kit.level(paint, .04, .31), dict(gloss=.45, relief=0, grain=.08)),
               (pad, MAHOGANY, kit.level(paint, .0, .42), dict(gloss=.3, relief=0, grain=.04)),
               (union(rail, under), SILVER, kit.level(kit.metal, .03, .40), dict(gloss=.5, relief=0, grain=.1)),
               (union(shine, trigger), SILVER, kit.level(kit.metal, .4, 1), dict(gloss=.7, relief=0)),
               (grip, MAHOGANY, kit.level(held, 0, .7), dict(gloss=.4, relief=.15, grain=.12, voxel=1.4))]


def tanks(s, columns, stripes):
    """Black fuel tanks side by side, each (x, z, radius, top row, bottom row), with rows of yellow dashes round them."""
    shape = union(*[s.post(x, y1, y0, r, r=r * .55, z=z) for x, z, r, y0, y1 in columns])
    colours, lay, lies = inks(IRON, AMBER)
    coat = kit.level(kit.metal, .08, .56)

    def taped(p, n, ao, edge):
        x, y, z = s.pixels(p)
        on = np.zeros(len(p), bool)
        d = [np.hypot(x - cx, z - cz) - r for cx, cz, r, _, _ in columns]
        own = np.argmin(np.abs(d), 0)
        for k, (cx, cz, r, _, _) in enumerate(columns):
            a = np.arctan2(z - cz, x - cx) * r
            dash = np.sin((a + .5 * y) * 2 * np.pi / 3.1) > -.05
            for y0, y1 in stripes:
                on |= (own == k) & dash & (y > y0) & (y < y1)
        return np.where(on, lay(1, kit.level(paint, .1, .8)(p, n, ao, edge)), lay(0, coat(p, n, ao, edge)))
    return shape, colours, taped, dict(gloss=.5, relief=0, grain=.05, inks=lies)


def flamethrower():
    """The TOZT: a round black gun with a white nozzle and two wooden handles, on a hose to its two tanks."""
    s = Side(6, 35, 59)
    body = s.slab(bent([(10.4, 38), (10.4, 26), (12, 20), (15.4, 16), (20, 15), (29, 15), (35, 16.8), (39, 20), (42.4, 23), (43.8, 26), (43.4, 31), (30.4, 31), (30, 36), (25, 40), (12, 40.4)], (0,)),
                  round_(27, 15, 7.2, .3), r=1.5)
    body = cut(body, *[s.block(x, 20, x + .8, 27, .8, r=.3, z=k * 6.7) for x in (33, 35, 37) for k in (-1, 1)], *[s.block(17, 17.6, 17.7, 36, 1.0, r=.2, z=k * 6.6) for k in (-1, 1)], k=.3)
    nozzle = cut(s.rod(3.4, 15, 22.4, 3.3, r=.5), s.rod(0, 9, 22.4, 2.3, r=.2))
    ring = cut(s.rod(2, 4, 22.4, 3.6, r=.4), s.rod(0, 9, 22.4, 2.3, r=.2))
    pilot = union(s.ball(2.2, 27.6, 2, 1.9, 1.9), s.bar([(2.8, 28.6), (9.4, 34.6), (12.4, 35.6)], 1.0), s.bar([(12.6, 30.8), (11.2, 33.4), (12.4, 36.4)], 1.1), k=.8)
    dial = union(*[cyl(2.9 * s.px, k * 6.4 * s.px if k > 0 else -8.2 * s.px, 8.2 * s.px if k > 0 else -6.4 * s.px, center=tuple(s.at(25.2, 33.4)[:2]), r=4, axis=2) for k in (-1, 1)])
    front = s.slab(bent([(24.4, 34), (29.6, 34), (30.6, 40), (33, 46.4), (28.6, 47.4), (26.6, 43), (25, 39)], (0, 1)), 3.2, r=1.4)
    back = s.slab(bent([(35.6, 28), (43, 28), (46, 33), (46, 39.6), (47, 41.4), (45, 44.4), (42, 45.8), (39.2, 45.8), (39, 40.2), (37, 39.8), (37, 33)], (0, 1)), 3.6, r=1.5)
    cap = union(s.ball(31.4, 48, 3.0, 2.7, 3.0), s.ball(33, 51.4, 2.2, 2.3, 2.2), s.ball(56.6, 46.4, 2.7, 2.7, 2.7), s.bar([(53, 48.4), (56, 46.6)], 1.3), k=.8)
    column = s.bar([(14.4, 38), (15, 44), (15, 50)], 2.0)
    smooth_ = [(15, 48), (15.4, 51), (17.4, 53.6), (20.6, 55.2), (25, 55.8), (30, 55.4), (33.6, 54.4), (37, 55.2), (41, 56.6), (45.4, 57.2), (48.4, 55.8), (50.4, 52.4), (52.4, 49.4), (54.6, 47.8)]
    hose = s.bar(smooth_, 1.5)
    ribs = lambda p: .8 * np.sin((p[:, 0] + .6 * p[:, 1]) * .9)
    pair = tanks(s, [(53.4, -1.4, 5.7, .2, 37.4), (65, 1.4, 6.0, .4, 40)], [(9.4, 13), (28.6, 32.8)])
    collar = union(s.slab(bent([(53.4, 36), (65, 38), (64.6, 42), (60, 43), (57.6, 45), (55.6, 43.4)], ()), 3.0, r=1.0), s.bar([(59, 24), (59, 26)], 1), k=.5)
    straps = union(*[s.block(55, y, 63, y + 2, 3.0, r=.5) for y in (6, 24)])
    return s, [(body, IRON, kit.level(kit.metal, .08, .60), dict(gloss=.5, relief=0, grain=.06)),
               (nozzle, SILVER, kit.level(paint, .5, 1.1), dict(gloss=.6, relief=0)),
               (union(ring, column, k=.2), IRON, kit.level(paint, .03, .45), dict(gloss=.4, relief=0)),
               (union(pilot, dial, cap), SILVER, kit.level(kit.metal, .4, 1.05), dict(gloss=.75, relief=0, grain=.04)),
               (union(front, back), MAHOGANY, kit.level(wood, 0, .55), dict(gloss=.4, relief=.3, grain=.12)),
               (bump(hose, ribs), IRON, kit.level(paint, .05, .5), dict(gloss=.35, relief=0)),
               pair,
               (union(collar, straps), IRON, kit.level(kit.metal, .15, .8), dict(gloss=.5, relief=0, grain=.1))]


def fuel():
    """Two of the flamethrower's tanks, strapped together under a white valve with a ring."""
    s = Side(6, 12.5, 49)
    pair = tanks(s, [(6.6, 1.4, 5.9, 11, 49), (18.2, -1.4, 5.7, 11, 49)], [(20.6, 24.4), (39, 43)])
    valve = union(torus(2.3 * 6, 1.05 * 6, tuple(s.at(15.4, 3.4)), axis=2), s.bar([(12.6, 5.8), (9.6, 7.6), (7.4, 10), (6.8, 13)], 1.2), k=1.2)
    neck = union(s.post(15.8, 11.6, 5.4, 2.5, r=.6), s.block(12.6, 7, 19, 10, 2.8, r=.8), k=.6)
    straps = union(*[s.block(7, y, 18, y + 2, 3.4, r=.5) for y in (16, 31)])
    return s, [pair,
               (valve, SILVER, kit.level(kit.metal, .5, 1.05), dict(gloss=.75, relief=0, grain=.04)),
               (union(neck, straps), IRON, kit.level(kit.metal, .1, .7), dict(gloss=.5, relief=0, grain=.1))]


def chitin(p, n, ao, edge):
    """Grown, not made: blotches and veins, lighter where it bulges."""
    q = p * A([.05, .08, .08]) + 1.1 * np.stack([noise(p * .03, k) for k in (1, 2, 3)], 1)
    veins = np.clip(1 - np.abs(noise(q * 1.7, 6) - .5) * 9, 0, 1)
    v = .30 + .30 * (noise(q, 5) - .5) + .24 * veins * noise(p * .05, 9) + .22 * np.clip(n[:, 1], 0, 1)
    return (v + .35 * np.clip(edge - .5, 0, 1)) * (.15 + .85 * ao ** 1.3) * (1 - .45 * np.clip(-n[:, 1] + .1, 0, 1))


def alien():
    """The alien weapon: a grown magenta body with humps along its back and a golden spine. Under it a handle
    for a hand, with hollows for three fingers, and a claw of a trigger that the first one pulls (Alex)."""
    s = Side(6, 60, 39)
    body = s.slab(bent([(0, 17), (0, 9.6), (2.4, 5.2), (6, 3.4), (12, 3), (74, 3), (81, 5), (90, 7), (92, 13), (83, 16), (79, 18), (60, 18), (30, 17.6), (14, 19), (10, 21.8), (5, 21.8), (2, 20)], ()),
                  lambda x, y: (6.4 + 1.8 * smooth(14, 4, x)) * np.sqrt(np.clip(1 - ((y - 11.4) / 11) ** 2, .15, 1)), r=1.8)
    humps = [s.ball((a + b) / 2, 4.6, (b - a) / 2 + .4, 3.6, 4.4) for a, b in ((12, 19), (25, 32), (38, 45), (51, 57), (64, 70))]
    spike = s.bar([(8.6, 5), (8.4, 1.2)], 1.0)
    stock = s.slab(bent([(82, 5), (100, 5), (113, 7.4), (120, 9), (124, 9.4), (124, 19), (123, 23), (120.6, 24), (115, 21), (108, 17), (101, 14), (92, 13.4), (82, 14)], (0, 12)),
                   lambda x, y: 4.0 + .8 * smooth(100, 120, x), r=1.8)
    clip = s.slab(bent([(60.4, 13), (75, 13), (75, 35), (73, 37), (69.8, 39), (65, 39), (62, 37), (60.4, 35.4)], (0, 1)), round_(24, 40, 5.4, .1), r=1.8)
    clip = cut(clip, *[s.bar([(x, 17), (x + b, 25), (x, 33)], .7, z=k * 5.0) for x, b in ((64.8, .6), (71, -.6)) for k in (-1, 1)], k=1.2)
    rows = np.linspace(12.6, 30.4, 60)
    hollows = .6 * np.cos(2 * np.pi * (rows - 20.3) / 2.8) * smooth(18.4, 19.8, rows) * smooth(29.4, 28, rows)
    front = np.interp(rows, (12.6, 17, 20, 23, 26, 28, 29, 29.8, 30.4), (80, 82.4, 84.3, 85.5, 86.2, 86.6, 87.1, 88.4, 90.6)) - hollows
    back = np.interp(rows, (12.6, 15, 17, 18.5, 20, 21.5, 23, 26, 27.6, 28.8, 29.8, 30.4), (92, 91.2, 92.4, 93.8, 95, 95.9, 96.3, 95.9, 95.7, 95, 93.5, 91.6))

    def palm(x, y):
        """Round for the hand: slimmer under the body, full in the palm and flared at its foot."""
        a, b = np.interp(y, rows, front), np.interp(y, rows, back)
        full = np.interp(y, (13, 17, 23, 27, 29, 30), (4.6, 4.0, 4.9, 4.3, 4.9, 4.4))
        return full * np.sqrt(np.clip(1 - ((x - (a + b) / 2) / ((b - a) * .53)) ** 2, .08, 1))
    grip = s.slab([*zip(front, rows), *zip(back[::-1], rows[::-1])], palm, r=1.0)
    claw = chain([tuple(s.at(x, y)) for x, y in ((79.0, 15.6), (80.3, 17.8), (80.5, 19.4), (79.9, 21.0), (78.9, 22.0))], [7.0, 6.2, 5.2, 4.0, 2.6], 1)
    sinew = chain([tuple(s.at(x, y)) for x, y in ((73.4, 21), (75.6, 23), (78.4, 24.2), (81.4, 23.7), (83.8, 21.8), (86.4, 20.2))], [7.5, 5.2, 4.2, 4.2, 5.2, 7.5], 1)
    spine = s.slab(bent([(17, 3.6), (18, 2), (79, 2.2), (100, 2.8), (112, 3.6), (120, 5), (120.4, 11), (116, 10.4), (105, 7.6), (96, 6.2), (80, 5.4), (74, 3.8)], (5, 6)),
                   lambda x, y: 1.6 + 2.6 * smooth(72, 100, x), r=.8)
    keel = s.slab(bent([(11, 16), (60.6, 14.6), (60.6, 18.8), (49, 19), (39, 20), (28, 21), (20, 21.8), (11, 22)], (0, 1, 2)), 3.6, r=1.0)
    tip = s.slab([(119.6, 4.6), (124.8, 4.8), (125, 10), (119.8, 10.4)], 4.6, r=.9)
    muzzle = cut(s.ball(1.6, 12.4, 2.4, 5, 5), s.ball(-1.6, 12.4, 3, 3.2, 3.2), k=.8)
    scales = lambda p: 1.4 * (noise(p * .09, 11) - .5) * 2 + .8 * np.sin(p[:, 0] * .16 + 2 * noise(p * .04, 4))

    def shaded(p, n, ao, edge):
        """As in Bungie's picture: wet and bright along the back, plum below it and nearly black
        along the belly; the clip bright at its shoulders and black at its foot."""
        x, y, z = s.pixels(p)
        wet = noise(np.stack([x * .17, y * .55, z * .02], 1), 5)     # streaks along the gun
        clip = smooth(13, 15, y) * smooth(59, 61, x) * smooth(77, 75, x)
        back = smooth(6.2, 3.4, y + 5 * (wet - .5))
        belly = smooth(8.6, 11.6, y + 1.6 * (wet - .5)) * smooth(112, 92, x)
        body = (.25 + .22 * (.5 - wet) + .40 * back + .26 * smooth(.42, .28, wet)) * (1 - .93 * belly)
        ribs = np.maximum(smooth(1.5, .4, np.abs(x - 67.6)), np.maximum(smooth(63, 61.6, x), smooth(72.6, 74, x)))
        held = (.24 + .5 * ribs * smooth(24, 15, y)) * smooth(33, 22, y) + .03
        return (body * (1 - clip) + held * clip) * (.35 + .65 * ao) + .10 * (chitin(p, n, ao, edge) - .4) * (1 - .8 * belly)

    def ribbed(p, n, ao, edge):
        """Tough skin in narrow rings round the handle, polished by the hand on the ridges."""
        x, y, z = s.pixels(p)
        ring = .5 + .5 * np.cos(2 * np.pi * (y + .18 * (x - 90) + 1.1 * noise(p * .05, 3)) / 1.2)
        return (.20 + .34 * ring ** 2 * (.5 + noise(p * .08, 12)) + .36 * (noise(p * .11, 8) - .5)) * (.25 + .75 * ao) + .4 * np.clip(edge - .5, 0, 1)
    return s, [(bump(union(body, *humps, spike, stock, muzzle, k=2.2), scales), CHITIN, shaded, dict(gloss=.16, relief=.5, grain=.1)),
               (bump(clip, scales), CHITIN, shaded, dict(gloss=.16, relief=.5, grain=.1)),
               (spine, AMBER, kit.level(chitin, .3, 1.15), dict(gloss=.55, relief=.4, grain=.2)),
               (keel, OLIVE, kit.level(chitin, .2, 1), dict(gloss=.4, relief=.4, grain=.2)),
               (tip, CHITIN, kit.level(chitin, .55, 1), dict(gloss=.5, relief=.3)),
               (grip, GRIPPED, ribbed, dict(gloss=.3, relief=.6, grain=.1, voxel=2.6)),
               (claw, CLAW, kit.level(kit.horn, .2, 1), dict(gloss=.6, relief=.3, grain=.05, voxel=1.8)),
               (sinew, CHITIN, kit.level(chitin, .25, .9), dict(gloss=.4, relief=.4, grain=.1, voxel=1.8))]


def powerup():
    """What makes you invisible, invincible or sharp-eyed: a steel ball, split around its middle, with a red eye
    in a black socket on either side."""
    s = Side(6, 15, 49)
    c, r = tuple(s.at(15, 14.8)), 15 * s.px
    shell = cut(ellipsoid((r, r * .97, r), c), s.block(-2, 14.2, 32, 15.1, 20, r=.1),
                *[s.block(a, 16.2, a + 4.2, 17.0, 20, r=.15) for a in (2, 24)],
                *[cyl(7.7 * s.px, k * r * .72, k * r * 1.2, center=c[:2], r=3, axis=2) for k in (-1, 1)], k=3)
    core = ellipsoid((r * .955, r * .92, r * .955), c)
    core = cut(core, *[cyl(6.6 * s.px, k * r * .80, k * r * 1.2, center=c[:2], r=1, axis=2) for k in (-1, 1)], k=1)
    eyes = union(*[ellipsoid((6.8 * s.px, 6.3 * s.px, 4.2 * s.px), (c[0], c[1], k * r * .735)) for k in (-1, 1)])
    slits = union(*[s.block(a, 16.1, a + 4.2, 17.1, 20, r=.2) for a in (2, 24)])
    slits = both(slits, ellipsoid((r * .985, r * .955, r * .985), c))

    def brushed(p, n, ao, edge):
        return (.29 + .26 * n[:, 1] + .10 * (noise(p * .04, 2) - .5) + .05 * (noise(p * A([.03, .5, .03]), 3) - .5)) * (.25 + .75 * ao)

    def glass(p, n, ao, edge):
        return .50 + .30 * n[:, 1] + .1 * np.abs(n[:, 2])
    return s, [(shell, STEEL, brushed, dict(gloss=.55, relief=0, grain=.06)),
               (core, IRON, kit.level(kit.metal, .0, .3), dict(gloss=.4, relief=0, grain=0)),
               (slits, SILVER, kit.level(kit.metal, .5, 1), dict(gloss=.5, relief=0, grain=0)),
               (eyes, LAMP, glass, dict(gloss=.85, glow=.3, relief=0, grain=0))]


def health(colour, bands):
    """A white canister with coloured bands, a button on a stalk at its shoulder, and a coloured ball in a cup."""
    s = Side(6, 10, 44.4)
    rows = np.linspace(11, 44.4, 90)
    widths = 9.9 * np.minimum(np.clip(1 - np.clip((17.5 - rows) / 6.5, 0, 1) ** 2.6, 0, 1) ** (1 / 2.6), np.clip(1 - np.clip((rows - 37.4) / 7, 0, 1) ** 2.6, 0, 1) ** (1 / 2.6))

    def turned(p):
        x, y, z = s.pixels(p)
        wide = np.interp(y, rows, widths, left=0, right=0)
        away = np.maximum(np.hypot(x - 10.2, z) - wide, np.maximum(rows[0] - y, y - rows[-1]))
        return away * .6 * s.px
    turned.bounds = (s.at(-1, 46, -11), s.at(21.4, 9.5, 11))
    grooves = [torus(10.0 * s.px, .38 * s.px, tuple(s.at(10.2, y)), axis=1) for y in (21.6, *[y for b in bands for y in b])]
    can = cut(turned, *grooves, k=.6)
    hoops = union(*[cyl(10.35 * s.px, s.at(0, b)[1], s.at(0, a)[1], center=(s.at(10.2, 0)[0], 0), r=2.0, axis=1) for a, b in bands])
    stalk = union(s.post(2.8, 10.4, 20.6, 1.8, r=.5, z=5.4), s.block(1.0, 18.6, 4.8, 20.8, 2.3, r=.6, z=5.0), k=1)
    button = s.post(2.8, 8.9, 10.9, 2.0, r=.5, z=5.4)
    c = tuple(s.at(18.6, 7.4))
    cup = cut(ellipsoid((7.0 * s.px,) * 3, c), ellipsoid((6.0 * s.px,) * 3, c), s.block(8, -3, 30, 18, 6, r=.1, z=6.6), k=1.2)
    neck = s.bar([(12.4, 13), (15.6, 11.2), (17.4, 9.6)], 1.9, z=-3.4)
    ball = ellipsoid((5.75 * s.px,) * 3, c)
    enamelled = kit.level(paint, .02, .92)
    return s, [(can, CERAMIC, enamelled, dict(gloss=.5, relief=0, grain=.04)),
               (union(hoops, button), colour, kit.level(paint, .1, 1.0), dict(gloss=.5, relief=0, grain=.04)),
               (ball, colour, kit.level(paint, .1, 1.0), dict(gloss=.72, relief=0, grain=0)),
               (union(stalk, cup, neck), SILVER, kit.level(kit.metal, .12, .78), dict(gloss=.65, relief=0, grain=.06))]


def oxygen():
    """Two slate tanks in black straps, under a white valve whose pipe runs to the second."""
    s = Side(6, 11.5, 43.8)
    tank = lambda x, z, y0, y1: union(s.post(x, y0, y1, 5.4, r=3.0, z=z), k=1)
    left, right = tank(6.1, .8, 11, 41.2), tank(17.0, -.6, 12, 43.8)
    seams = [torus(5.4 * s.px, .22 * s.px, tuple(s.at(x, y, z)), axis=1) for x, z, y in ((6.1, .8, 14.8), (17, -.6, 15.8))]
    pair = cut(union(left, right), *seams, k=.4)
    straps = union(*[union(s.post(6.1, a, b, 5.75, r=.4, z=.8), s.post(17.0, a, b, 5.75, r=.4, z=-.6), s.block(6, a + .3, 17, b - .3, 4.6, r=.4), k=.5)
                     for a, b in ((19, 22.4), (36, 38.8))])
    buckles = union(*[s.block(10.2, a, 13.0, b, 5.4, r=.3) for a, b in ((19.4, 22), (36.3, 38.5))])
    neck = union(s.post(7.6, 5.6, 11.6, 2.3, r=.6), s.block(5.0, 5.6, 11.2, 8.4, 2.6, r=.8), s.post(17, 10.6, 12.6, 2.2, r=.5, z=-.6), k=.6)
    valve = union(torus(1.75 * s.px, 1.15 * s.px, tuple(s.at(9.2, 2.7)), axis=2), s.post(9.2, 4.2, 6, 1.2, r=.3),
                  s.bar([(10.6, 5.2), (13.4, 5.9), (15.7, 7.6), (16.8, 9.6), (17, 11.4)], .95), k=1)
    return s, [(pair, SLATE, kit.level(paint, .12, 1.0), dict(gloss=.5, relief=0, grain=.08)),
               (union(straps, neck, buckles, k=.3), IRON, kit.level(paint, .05, .55), dict(gloss=.3, relief=.2, grain=.1)),
               (valve, SILVER, kit.level(kit.metal, .5, 1.05), dict(gloss=.7, relief=0, grain=.04))]


def drawing(wide, high, draw, scale=20):
    """Something flat, drawn in the picture's pixels: draw(rect, pen) paints with numbers 0 to 255.
    Gives a function from (x, y) to those numbers."""
    im = Image.new("L", (wide * scale, high * scale), 0)
    pen = ImageDraw.Draw(im)
    draw(lambda x0, y0, x1, y1, ink, r=0: pen.rounded_rectangle([v * scale for v in (x0, y0, x1, y1)], r * scale, fill=ink), pen, scale)
    ink = np.asarray(im)
    return lambda x, y: ink[np.clip(y * scale, 0, ink.shape[0] - 1).astype(int), np.clip(x * scale, 0, ink.shape[1] - 1).astype(int)]


def key():
    """The door key: a pass with a cut corner, its bearer's picture, a red seal, print and a bar code."""
    s = Side(6, 18, 20.4)
    card = s.slab([(.3, 0), (27, 0), (35.6, 7.4), (35.6, 20.4), (.3, 20.4)], .75, r=.35, holes=[[(31.4, 9.0), (33, 9.0), (33, 10.8), (31.4, 10.8)]])
    # white, grey print, dark bars, green, dark green, skin, red
    WHITE, PRINT, BARS, GREEN, DARK, SKIN, SEAL = 10, 20, 30, 40, 50, 60, 70

    def draw(rect, pen, k):
        at = lambda *v: [q * k for q in v]
        rect(1.8, 1.8, 8.4, 11.0, WHITE)
        rect(2.2, 2.2, 8.0, 10.6, GREEN)
        pen.ellipse(at(3.7, 3.0, 6.7, 7.4), fill=SKIN)
        pen.pieslice(at(3.4, 2.4, 7.0, 6.4), 180, 360, fill=DARK)
        pen.pieslice(at(2.4, 7.6, 7.9, 14.6), 180, 360, fill=DARK)
        rect(2.2, 10.6, 8.0, 15, 0)
        pen.ellipse(at(11.4, 2.0, 20.2, 10.8), fill=SEAL)
        rect(15.2, 1.6, 16.0, 7.2, 0)
        rect(15.2, 7.0, 20.6, 7.9, 0)
        for y, x1 in ((2.3, 26.2), (4.0, 28.6), (5.7, 30.0), (7.8, 28.4), (9.5, 29.6)):
            x = 21.4
            for w in (1.9, 1.2, 2.6, 1.5, 2.1, 1.7, 2.4):
                if x + w > x1:
                    break
                rect(x, y, x + w, y + .75, PRINT)
                x += w + .45
        x, widths = 2.0, (.9, .4, .5, 1.1, .4, .8, .4, 1.2, .6, .4, .9)
        i = 0
        while x < 32.4:
            w = widths[i % 11]
            rect(x, 13.0, x + w, 18.9, BARS)
            x += w + widths[(i * 3 + 4) % 11] * .8
            i += 1
    art = drawing(36, 21, draw)

    def reverse(rect, pen, k):
        """The back: a magnetic stripe, the seal and more print."""
        rect(-1, 2.2, 37, 5.8, BARS)
        pen.ellipse([q * k for q in (4, 8, 13, 17)], fill=SEAL)
        rect(7.9, 7.6, 8.7, 13.2, 0)
        rect(7.9, 13, 13.4, 13.9, 0)
        for y in np.arange(8.6, 17, 1.8):
            rect(16, y, 29 - (y * 7) % 5, y + .75, PRINT)
    back = drawing(36, 21, reverse)
    colours, lay, lies = inks(CARD, STEEL, FOREST, RED, SKIN_)

    def printed(p, n, ao, edge):
        x, y, z = s.pixels(p)
        flat = np.abs(n[:, 2]) > .8
        ink = np.where(flat, np.where(z > 0, art(x, y), back(36 - x, y)), 0)
        v = .60 + .10 * (noise(p * .05, 1) - .5) + .05 * (noise(p * .5, 2) - .5)
        out = lay(0, v * (.4 + .6 * ao))
        for code, k, shade in ((WHITE, 0, .98), (PRINT, 1, .45), (BARS, 1, .33), (GREEN, 2, .72), (DARK, 2, .22), (SKIN, 4, .6), (SEAL, 3, .6)):
            out = np.where(ink == code, lay(k, shade * v / .6), out)
        return out
    return s, [(card, colours, printed, dict(inks=lies, gloss=.5, relief=0, grain=.03))]


def uplink():
    """The uplink chip: a dark circuit board on edge, with black chips on silver legs, a dial, a heat sink and a big slate cover."""
    s = Side(7, 17, 28)
    board = s.block(.2, .2, 33.8, 28, .8, r=.3)
    z = 1.6
    black = [s.block(a, 5, b, 8.6, 1.3, r=.25, z=z) for a, b in ((1.0, 5.0), (6.0, 8.2), (15.0, 19.4), (22, 24), (25, 29))]
    black += [s.block(1.0, 11, 11, 18, 1.7, r=.3, z=z), s.block(23, 11, 31.4, 18, 1.7, r=.3, z=z)]
    legs = []
    for a, b, y0, y1 in ((1, 5, 5, 8.6), (15, 19.4, 5, 8.6), (25, 29, 5, 8.6)):
        for x in np.arange(a + .5, b - .2, 1.0):
            legs += [s.block(x, y0 - .75, x + .45, y0 + .3, .35, r=.08, z=1.3), s.block(x, y1 - .3, x + .45, y1 + .75, .35, r=.08, z=1.3)]
    cover = cut(union(s.block(13, 19.4, 31, 26.4, 1.9, r=.5, z=1.8), s.block(14.4, 20.6, 29.6, 25.2, 2.4, r=.5, z=1.8), k=.3),
                *[s.pin(x, y, .4, 9) for x, y in ((13.7, 20.1), (30.3, 20.1), (13.7, 25.7), (30.3, 25.7))], k=.2)
    fins = union(s.block(4.6, 19.8, 12.2, 26.4, .7, r=.2, z=1.2), *[s.block(x, 19.8, x + .75, 26.4, 2.0, r=.15, z=1.8) for x in (4.7, 6.55, 8.4, 10.25, 11.5)])
    rails = union(*[s.block(a, y, b, y + 1.0, .9, r=.2, z=1.2) for a, b, y in ((3, 14.6, 9.6), (20.6, 31, 9.6), (3, 13, 18.4), (22, 31, 18.4))],
                  *[s.block(x, a, x + .9, b, .9, r=.2, z=1.2) for x, a, b in ((11.6, 9.6, 26.4), (22.0, 10, 18.6), (10.6, 4.6, 9.8), (20.9, 4.6, 9.8), (30.4, 4.6, 9.8))])
    c = tuple(s.at(17.4, 14.2)[:2])
    dial = cut(cyl(4.6 * 7, 0, 2.6 * 7, center=c, r=3, axis=2), cyl(2.7 * 7, 0, 4 * 7, center=c, r=1, axis=2), k=1.5)
    black.append(cyl(2.9 * 7, 0, 1.4 * 7, center=c, r=1, axis=2))
    frame = union(s.block(-.1, -.1, 34, .9, 1.2, r=.25), s.block(-.1, -.1, .9, 28, 1.2, r=.25))
    traces = drawing(34, 29, lambda rect, pen, k: [
        *[rect(x, 1.8, x + .28, 4.6, 200) for x in np.arange(1.6, 32.6, 1.1)],
        *[rect(1.4, y, 32.6, y + .3, 200) for y in (2.0, 27.2)], *[rect(x, 9.9, x + .3, 27.2, 200) for x in (32.0, 32.7)],
        *[pen.ellipse([q * k for q in (x - .4, 3.0, x + .4, 3.8)], fill=200) for x in (2, 9.6, 13, 20.6, 30.8)]])
    colours, lay, lies = inks(BOARD, SLATE)

    def etched(p, n, ao, edge):
        x, y, z = s.pixels(p)
        line = (np.abs(n[:, 2]) > .8) & (traces(x, y) > 99)
        v = .5 + .3 * (noise(p * .04, 3) - .5)
        return np.where(line, lay(1, .72 * (.4 + .6 * ao)), lay(0, v * (.4 + .6 * ao)))
    return s, [(board, colours, etched, dict(inks=lies, gloss=.45, relief=0, grain=.03)),
               (union(*black), IRON, kit.level(paint, .05, .45), dict(gloss=.45, relief=0, grain=.04)),
               (union(cover, fins, rails), SLATE, kit.level(kit.metal, .3, 1.02), dict(gloss=.5, relief=0, grain=.12)),
               (dial, SLATE, kit.level(kit.metal, .35, 1.1), dict(gloss=.5, relief=0, grain=.1)),
               (union(frame, *legs), SILVER, kit.level(kit.metal, .5, 1.1), dict(gloss=.6, relief=0, grain=.04))]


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
    "grenades": (6, "Rifle grenades", grenades, 1.5, .35, 512, 0, 6, 0),
    "rockets": (7, "Rockets", rockets, 1.8, .3, 1024, 0, 6, 0),
    "launcher": (12, "The rocket launcher", launcher, 2.6, .3, 1024, 0, 6, 0),
    "flamethrower": (10, "The flamethrower", flamethrower, 1.8, .3, 1024, 0, 6, 0),
    "fuel": (11, "The flamethrower's tanks", fuel, 1.8, .3, 1024, 0, 6, 0),
    "alien": (13, "The alien weapon", alien, 2.4, .2, 1024, 0, 6, 0),
    "powerup": ({8: (0, 0), 9: (12, 30), 14: (12, -18), 15: (12, 0)}, "The power-ups", powerup, 2.2, .25, 1024, 0, 6, 0),
    "health-red": (20, "Health, one charge", lambda: health(RED, [(26.4, 34.4)]), 2.1, .3, 1024, 0, 6, 0),
    "health-yellow": (21, "Health, two charges", lambda: health(YELLOW, [(24.6, 28.2), (33.4, 37.0)]), 2.1, .3, 1024, 0, 6, 0),
    "health-purple": (22, "Health, three charges", lambda: health(MAGENTA, [(24.2, 26.8), (29.8, 32.4), (35.2, 37.8)]), 2.1, .3, 1024, 0, 6, 0),
    "oxygen": (23, "Oxygen", oxygen, 2.0, .3, 1024, 0, 6, 0),
    "key": (17, "The door key", key, 1.5, .1, 1024, 0, 6, 0),
    "uplink": (16, "The uplink chip", uplink, 1.6, .2, 1024, 0, 6, 0),
    "battery": (4, "The fusion pistol's battery", battery, 1.4, .15, 512, 0, 6, 0),
}


def make(name):
    sequence, title, shape, voxel, keep, size, yaw, px, fine = ITEMS[name]
    pieces = shape()[1]
    voxels = [how.pop("voxel", voxel) for *_, how in pieces]        # a small piece can ask for more detail
    parts = lambda: [Part(f, k, "Item", voxel=v, keep=keep, hard=38) for k, ((f, *_), v) in enumerate(zip(pieces, voxels))]
    materials = [Material(colours, surface, **how) for _, colours, surface, how in pieces]
    # One shape can serve several items, each with its own place: {sequence: (across, up)}
    places = sequence if isinstance(sequence, dict) else {sequence: (0, 0)}
    return Creature("item-" + name, title, 7, RIG, parts, {k: (title, lying(yaw, *at)) for k, at in places.items()}, materials, scale=px / 6, size=size, fineness=fine)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in ITEMS]
    sys.argv[1:] = [a for a in sys.argv[1:] if a not in ITEMS]
    for name in names or ITEMS:
        make(name).main()
