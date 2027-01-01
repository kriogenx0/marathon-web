"""What lies around to be picked up in the first game, modelled after its sprites (its own
Shapes collection 7). Laid out like items.py, in the pixels of each item's one picture.

python3 items1.py                 all of them, into the first game's plugin
python3 items1.py magnum fusion   only these; --out, --look and --close as for the creatures
"""
import sys

import numpy as np

import kit
import m1_launcher_whole as whole
from items import (AMBER, BLUED, CARD, CERAMIC, HAZARD, IRON, LAMP, RIG, SILVER, STEEL, WALNUT, WAX, YELLOW,
                   Side, bent, chitin, drawing, inks, key, lying, paint, ramp, round_, rounded, stamp, wood)
from kit import A, Creature, Material, noise, smooth
from rig import Part
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, torus, union

BLACK = ramp((2, 2, 3), (9, 9, 11), (22, 22, 25), (44, 44, 49), (84, 84, 90))
CHROME = ramp((2, 2, 3), (9, 9, 11), (30, 30, 33), (96, 96, 100), (222, 222, 226))
PETROL = ramp((0, 8, 9), (0, 20, 23), (4, 38, 44), (14, 66, 76), (44, 116, 130))
TURQUOISE = ramp((0, 28, 34), (0, 60, 72), (0, 92, 108), (0, 134, 156), (60, 186, 204))
GREY = ramp((14, 14, 14), (52, 52, 51), (98, 98, 96), (138, 138, 136), (186, 186, 184), (232, 232, 230))
FLESH = ramp((8, 0, 6), (34, 0, 20), (62, 0, 36), (98, 0, 56), (146, 0, 82), (206, 40, 128))
OLIVE_ = ramp((22, 18, 0), (60, 52, 4), (98, 86, 8), (150, 136, 20))
TRACE = ramp((52, 30, 8), (118, 74, 26), (170, 114, 48), (206, 150, 84), (238, 196, 140))
CYAN = ramp((0, 26, 34), (0, 84, 100), (0, 150, 176), (60, 200, 220), (220, 236, 238))
GREEN = ramp((8, 26, 14), (24, 54, 32), (46, 88, 54), (74, 124, 80), (120, 168, 124))
SCREEN = ramp((0, 0, 0), (2, 6, 4), (0, 54, 4), (0, 104, 8), (40, 190, 50))

black = kit.level(kit.metal, .12, .72)
rubber = kit.level(paint, .1, .7)
bright = kit.level(kit.metal, .2, .95)


def chrome(low, high, flat=False):
    """Dark polished metal with narrow bright streaks along it, as the originals draw round things; flat: for what lies along the picture."""
    def f(p, n, ao, edge):
        a = np.arctan2(n[:, 1] if flat else -n[:, 0], np.abs(n[:, 2]))
        streak = np.exp(-((a - .80) / .20) ** 2) + .55 * np.exp(-((a + .95) / .10) ** 2) + .22 * np.exp(-((a - .15) / .35) ** 2)
        streak = streak * (np.hypot(n[:, 1] if flat else n[:, 0], n[:, 2]) > .6)
        return (low + (high - low) * np.clip(streak, 0, 1) + .10 * (noise(p * .05, 2) - .5) + .3 * np.clip(edge - .5, 0, 1)) * (.2 + .8 * ao)
    return f


# ---- the guns ----

def magnum():
    """A heavy revolver in a black shroud: a scope on top, a wooden fore-end, a wooden grip that kicks out behind."""
    s = Side(6, 24.5, 35)
    shroud = s.slab(bent([(.4, 11), (1.2, 8.6), (3.6, 6.7), (7, 5.4), (8, 3.8), (12.4, 3.4), (14, 4.4), (20, 4.7), (21, 5.3), (38.8, 5.3), (39.4, 9), (42.6, 9.4), (43.2, 11), (43, 14.2), (37, 14.6),
                          (37, 10.6), (25, 10.6), (25, 14.6), (4.4, 14.6), (3.6, 12)], (6, 7, 8, 13, 14, 15, 16, 17)), rounded(4.6, 5.0, 6), r=.8)
    shroud = cut(shroud, *[s.block(x, 7.0, x + 1.5, 9.0, 1, r=.4, z=k * 4.9) for x in (9, 12.4, 15.8, 19.2) for k in (-1, 1)],
                 *[s.block(8, 10.7, 24, 11.2, .5, r=.15, z=k * 4.8) for k in (-1, 1)], s.rod(-2, 6, 9.6, 1.3, r=.1), k=.4)
    nose = cut(union(s.rod(.1, 5, 9.6, 2.4, r=.5), s.slab([(.1, 10), (4.4, 10), (4.4, 15), (3, 14.8), (1.6, 12.8), (.4, 12)], 2.5, r=.6), k=.8), s.rod(-2, 6, 9.6, 1.35, r=.1))
    fore = s.slab(bent([(4.6, 14), (24.4, 14), (24.4, 19.8), (23.6, 20.6), (5.6, 20.6), (4.4, 19)], (0, 1)), lambda x, y: 4.7 * np.sqrt(np.clip(1 - np.clip((y - 16.2) / 5.4, 0, 1) ** 2, .2, 1)), r=1.0)
    fore = cut(fore, *[s.block(x, 16.6, x + 6, 17.2, .6, r=.2, z=k * 4.8) for x in (12, 18) for k in (-1, 1)], k=.3)
    band = union(s.block(4.2, 14, 11, 18.4, 4.9, r=.5), s.slab([(5, 20), (24, 20), (24, 21), (5.4, 21)], 2.6, r=.3))
    drum = s.rod(25.4, 36.8, 9.7, 4.4, r=.8)
    flutes = [cone(tuple(s.at(24, 9.7 + 5.2 * np.sin(a), 5.2 * np.cos(a))), tuple(s.at(33, 9.7 + 5.2 * np.sin(a), 5.2 * np.cos(a))), 1.3 * 6, 1.3 * 6) for a in np.arange(6) * np.pi / 3 + np.pi / 2]
    frame = union(s.slab([(35.4, 11), (38.4, 11), (38.4, 17), (36, 20.6), (33, 20.8), (33.6, 17.4), (35.4, 15)], 2.8, r=.5), s.block(24.6, 13.8, 37, 14.8, 2.2, r=.3), k=.4)
    guard = union(s.bar([(25.8, 14), (25.6, 17.2), (26.8, 19.4), (29.4, 20.5), (34, 20.6)], .85), s.bar([(26.2, 14), (28.4, 13.6)], .7), k=.4)
    trigger = union(s.bar([(31.2, 14), (32.2, 15.4), (31.5, 17.6)], .75), s.bar([(33.4, 14), (34.4, 16)], .7), k=.4)
    hammer = union(s.slab([(39.2, 9.6), (39.8, 7), (41.4, 5.9), (43.6, 6.2), (43.9, 8.6), (42.6, 8.8), (42, 10)], 1.3, r=.4), s.block(38.6, 8.6, 41, 12, 1.5, r=.4), k=.3)
    grip = s.slab(bent([(36, 13.8), (43, 13.8), (42.8, 17), (43.5, 20), (45, 23.6), (47.2, 26.4), (49, 28.4), (47.4, 30), (45, 31.4), (41.6, 32.6), (38.4, 33.8), (34.6, 35), (34.4, 33.6), (36, 31.4), (36, 28),
                        (35, 25), (33.6, 22), (33.6, 20), (35.4, 17)], (0, 1, 6, 11)), lambda x, y: 3.4 + 1.1 * np.sin(np.clip((y - 14) / 20, 0, 1) * np.pi), r=1.7)
    stud = s.pin(41.4, 27, 1.5, 4.9)
    scope = union(s.rod(24.2, 39.9, 1.75, 1.75, r=.4), s.rod(24, 28.4, 1.75, 2.0, r=.4), s.rod(36.2, 40, 1.75, 2.0, r=.4), *[s.rod(x, x + .9, 1.75, 2.1, r=.2) for x in (30.2, 34.2)], k=.2)
    scope = cut(scope, s.rod(22, 24.9, 1.75, 1.5, r=.1), s.rod(39.2, 42, 1.75, 1.5, r=.1))
    lens = union(s.ball(25.1, 1.75, .5, 1.6, 1.6), s.ball(38.9, 1.75, .5, 1.6, 1.6))
    mount = union(s.block(26, 3.4, 38.6, 5.6, 1.5, r=.3), *[s.block(x, 2.6, x + 2, 5.6, 1.9, r=.3) for x in (29.4, 33.4)], k=.2)

    def handle(p, n, ao, edge):
        """Paler along the foot of the grip."""
        x, y, z = s.pixels(p)
        return wood(p, n, ao, edge) * .8 + .30 * smooth(27, 33, y + .35 * (x - 41)) * ao
    return s, [(shroud, BLACK, kit.level(kit.lacquer, .1, .75), dict(gloss=.55, relief=0, grain=.08)),
               (nose, STEEL, bright, dict(gloss=.6, relief=0, grain=.2)),
               (fore, WALNUT, kit.level(wood, .12, 1.1), dict(gloss=.4, relief=.3, grain=.2)),
               (union(band, mount), BLACK, black, dict(gloss=.5, relief=0, grain=.1)),
               (cut(drum, *flutes, k=.5), STEEL, bright, dict(gloss=.68, relief=0, grain=.12)),
               (frame, STEEL, kit.level(kit.metal, .1, .6), dict(gloss=.6, relief=0, grain=.12)),
               (guard, STEEL, bright, dict(gloss=.65, relief=0, grain=.12)),
               (union(trigger, hammer), BLUED, kit.level(kit.metal, .1, .85), dict(gloss=.55, relief=0, grain=.12)),
               (grip, WALNUT, handle, dict(gloss=.36, relief=.3, grain=.2)),
               (stud, STEEL, bright, dict(gloss=.7, relief=0)),
               (scope, STEEL, kit.level(kit.metal, .02, .62), dict(gloss=.6, relief=0, grain=.1)),
               (lens, ramp((10, 4, 24), (44, 24, 96), (110, 90, 190)), kit.level(kit.lacquer, .2, .7), dict(gloss=.9, relief=0))]


def fusion():
    """A dark top over a turquoise frame that runs from the front down and back to the handle; a white strip in front."""
    s = Side(6, 23.5, 31)
    top = s.slab(bent([(0, 3.4), (3.6, 2.2), (43.4, 2.2), (43.8, 9.2), (47, 10), (47, 13.6), (45, 15), (38, 15), (31, 14.4), (30, 11), (3, 11), (0, 8)], (3, 8, 9, 10)), rounded(1.9, 5.2, 5, .16), r=.8)
    top = cut(top, *[s.block(32, y, 45, y + .6, .9, r=.15, z=k * 5.2) for y in (5.9, 8.7) for k in (-1, 1)], *[s.block(x, 4.0, x + 1.6, 4.8, 1, r=.2, z=k * 4.8) for x in np.arange(16, 30, 3.2) for k in (-1, 1)],
              s.rod(-2, 2.4, 6.2, 1.9, r=.2), k=.3)
    core = s.ball(1.8, 6.2, 1.4, 1.8, 1.8)
    hole = [(22.2, 14), (30, 14), (33.4, 14.6), (33.4, 20.2), (34.6, 22.6), (35.8, 26), (35.6, 28), (31, 28), (28.6, 25.4), (26.4, 22), (25.6, 20.2), (23.2, 19.4), (22.2, 17.6)]
    frame = s.slab(bent([(4.4, 9.8), (38, 9.8), (43.6, 13), (43.8, 17), (42.6, 20), (41.8, 22.6), (42.6, 27), (42.2, 30), (41, 31), (28.6, 31), (26, 28.6), (24, 28), (5.4, 28), (4.4, 26.6)], (0, 1)),
                   lambda x, y: 4.7 - .5 * smooth(30, 36, x), r=1.2, holes=[bent(hole)])
    frame = cut(frame, *[s.block(15.6, y, 20 + (y - 20) * .9, y + .5, .5, r=.15, z=k * 4.7) for y in (22.6,) for k in (-1, 1)], k=.3)
    inside = s.slab(bent(hole), 3.4, r=.3)
    through = s.slab([tuple(A(q) + .25 * (A((29.5, 21.5)) - q) / np.linalg.norm(A((29.5, 21.5)) - q)) for q in bent(hole)], 20, r=.1)
    rim = cut(both(lambda p: inside(p) - 1.7 * s.px, s.block(17, 12.6, 40, 30, 7, r=.1)), through)
    panel = s.block(5.8, 3.2, 14.2, 28.2, 5.0, r=.5)
    strip = union(*[s.block(7.0, a, 13.2, b, 5.45, r=.3) for a, b in ((4.4, 9.6), (10.1, 12.2), (12.7, 27.2))])
    sight = union(torus(1.7 * 6, .62 * 6, tuple(s.at(9.6, 1.2)), axis=0), s.block(7.2, 1.6, 12.2, 3, 1.9, r=.4), k=.5)
    lug = union(s.post(3.3, 8.6, 18, .75, r=.2), s.block(2, 9, 5, 15, 2.6, r=.5), k=.3)
    marks = union(*[s.pin(x, y, r, 5.4) for x, y, r in ((26.4, 8.2, .95), (30.8, 8.4, .85))], s.block(33.6, 7.1, 38.8, 7.9, 5.35, r=.2))
    rear = union(s.block(39, 10.6, 46.4, 13.8, 5.0, r=.8), s.block(44, 4.4, 45, 8.4, 3, r=.3), k=.4)
    trigger = s.bar([(32.6, 14), (33.3, 15.6), (32.5, 17.4)], .7)

    def lit(p, n, ao, edge):
        """White below, falling off into the dark of the panel above."""
        x, y, z = s.pixels(p)
        return (.12 + .80 * smooth(13.5, 20, y)) * (.35 + .65 * ao) * (1 + .1 * (noise(p * .1, 3) - .5))
    ribs = lambda p: .5 * np.sin(s.pixels(p)[1] * 4.2) * smooth(17, 19, s.pixels(p)[1]) * smooth(34.5, 36, s.pixels(p)[0])
    return s, [(top, PETROL, kit.level(kit.plate, .05, .62), dict(gloss=.45, relief=0, grain=.12)),
               (bump(frame, ribs), TURQUOISE, kit.level(kit.plate, .15, .95), dict(gloss=.45, relief=0, grain=.12)),
               (union(rim, panel), BLACK, rubber, dict(gloss=.35, relief=0, grain=.08)),
               (strip, SILVER, lit, dict(gloss=.5, relief=0, grain=.05, keep=.7)),
               (union(sight, rear, trigger), BLACK, black, dict(gloss=.45, relief=0, grain=.1)),
               (lug, STEEL, kit.level(kit.metal, .05, .6), dict(gloss=.5, relief=0, grain=.1)),
               (marks, CERAMIC, kit.level(paint, .4, 1.1), dict(gloss=.5, relief=0)),
               (core, CYAN, kit.level(paint, .1, .5), dict(gloss=.8, relief=0))]


def rifle():
    """A long black rifle over a drum of grenade tubes, with a display on top, a silver finger guard and an open stock."""
    s = Side(6, 49.5, 39)
    body = s.slab([(2, 7.2), (5, 7), (5, 5.4), (7, 5.4), (7.6, 6.2), (11.6, 6), (12.2, 4.2), (16, 4.2), (16.4, 5), (24.6, 5), (25, 3.4), (45, 3.4), (45.4, 2.2), (51, 2.4), (52, 3.2), (69, 3.2), (70.4, 5.8), (75, 6.6),
                   (75, 15), (62, 16.4), (16.4, 16.4), (16.4, 11), (2, 10.8)], rounded(3.4, 4.6, 6, .2), r=.8)
    body = cut(body, *[s.block(x, 6.6, x + 5, 7.6, .8, r=.25, z=k * 4.6) for x in (20, 28, 36, 44) for k in (-1, 1)], *[s.block(57, 4.6, 66, 9.0, .6, r=.3, z=k * 4.4) for k in (-1, 1)],
               s.rod(0, 6, 8.9, 1.2, r=.1), k=.4)
    display = cut(union(s.slab([(25, .4), (43.6, .4), (44.6, 1.6), (44.6, 5), (25, 5)], 3.3, r=.4), s.block(71, 4.2, 76, 7, 2.0, r=.3)), *[s.block(24.4, 1.6, 43, 3.4, .6, r=.1, z=k * 3.4) for k in (-1, 1)], k=.2)
    barrel = cut(union(s.rod(1.8, 14, 8.9, 2.1, r=.3), s.rod(4.6, 7.4, 8.9, 2.7, r=.3), k=.3), s.rod(0, 8, 8.9, 1.2, r=.1))
    lower = cut(union(s.rod(.2, 17, 17.1, 1.7, r=.3), s.rod(.1, 3.4, 17.1, 2.0, r=.3), s.block(3, 15, 16, 16.6, 1.5, r=.3), s.post(6.5, 17, 19.9, .55, r=.2), k=.3), s.rod(-2, 6, 17.1, 1.05, r=.1))
    brackets = union(s.block(5, 10, 7, 16, 1.5, r=.3), s.block(8, 11, 10.2, 16, 1.6, r=.3))
    # A thick ring around the front, and a short heat sink behind it, as on the gun in the hand (Alex).
    high = 9.9
    ring = union(s.rod(11.4, 16.3, high, 6.3, r=.6), both(s.rod(11.4, 20, high, 6.3, r=.6), s.block(11, 2, 21, high, 8, r=.1)), k=.3)
    sink = union(*[s.rod(19, 24.6, high - 4.9 * np.cos(a), .85, r=.25, z=4.9 * np.sin(a)) for a in np.radians((-65, -39, -13, 13, 39, 65))], k=0)
    y0, r0 = 21.9, 12.1
    hub = union(cone(tuple(s.at(13.6, y0 + 1.6)), tuple(s.at(17, y0)), 2.8 * 6, 7.6 * 6), s.rod(15, 55, y0, 5.6, r=.4), k=1)
    plates = union(*[s.rod(a, b, y0, r0, r=.5) for a, b in ((16.2, 18.2), (34.7, 36.3), (52.7, 54.6))])
    spots = [(y0 + 8.6 * np.sin(a), 8.6 * np.cos(a)) for a in np.arange(8) * np.pi / 4 + np.pi / 8]
    tubes = union(*[s.rod(17.6, 53.4, y, 3.35, r=.3, z=z) for y, z in spots])
    pod = union(s.ball(54.6, 21.2, 4.2, 7.0, 7.0), s.slab(bent([(56.6, 11.4), (61.8, 12), (62.4, 16), (59, 17.4), (56.6, 17.4)]), 4.9, r=.9), k=.6)
    guard = s.slab(bent([(54.6, 24.4), (57.4, 24.8), (62.4, 29), (67.2, 33.4), (68.4, 36.2), (68, 38.8), (66.8, 38.8), (66, 36.4), (61, 32.4), (56, 29.6), (54.4, 28)], (0, 10)), 2.3, r=.6)
    grip = s.slab(bent([(62, 17), (75, 17), (75.4, 20), (76.4, 21), (75.2, 23), (76, 25), (78, 26), (78, 30.4), (80, 32.6), (79, 34.4), (76, 36.2), (74, 37.2), (67.6, 37), (67.6, 36), (71.4, 36), (71, 31), (69.4, 27.4), (66.6, 25),
                        (67.4, 23), (65.4, 20.4)], (0, 1, 13, 14)), 3.5, r=1.4)
    trigger = s.bar([(67, 21.4), (65.6, 22.8), (64.4, 24.6)], .7)
    stock = s.slab(bent([(68, 7), (76, 7.2), (90.8, 7.2), (91, 5.1), (94, 5.1), (94.2, 11), (94, 13), (95.6, 15.6), (94, 17.6), (84, 17.4), (75, 17.6), (68, 17)], (0, 3, 4, 11), 1), 3.1, r=.7,
                   holes=[bent([(86, 10.4), (89.4, 10), (91.6, 10), (92.4, 14), (86.2, 14)], (), 1)])
    stock = cut(stock, *[s.block(78, 9.6, 84.4, 13.0, .6, r=.3, z=k * 3.2) for k in (-1, 1)], k=.3)
    spine = s.slab([(63, 14.2), (95, 14.8), (96.4, 17), (99, 20.8), (97.6, 21), (94, 18), (86, 17.4), (76, 17.6), (63, 17)], 3.4, r=.4)
    lamps = union(*[s.block(a, 2.0, b, 3.0, 3.35, r=.2) for a, b in ((25.6, 27), (33, 34), (41, 42))])
    ribbed = lambda p: .45 * np.sin(s.pixels(p)[1] * 3.4) * smooth(24, 26, s.pixels(p)[1])
    return s, [(body, BLACK, black, dict(gloss=.42, relief=0, grain=.12)),
               (union(display, plates, k=0), BLACK, kit.level(kit.metal, .05, .6), dict(gloss=.4, relief=0, grain=.1)),
               (union(barrel, lower, hub, trigger, ring), BLACK, kit.level(kit.metal, .2, .85), dict(gloss=.5, relief=0, grain=.12)),
               (union(brackets, pod), STEEL, kit.level(kit.metal, .05, .72), dict(gloss=.6, relief=0, grain=.12)),
               (sink, SILVER, kit.level(kit.metal, .3, .95), dict(gloss=.7, relief=0, grain=.1)),
               (tubes, STEEL, chrome(.16, .80, True), dict(gloss=.66, relief=0, grain=.12)),
               (union(guard, spine), STEEL, kit.level(kit.metal, .15, .85), dict(gloss=.6, relief=0, grain=.12)),
               (union(bump(grip, ribbed), stock, k=0), BLACK, rubber, dict(gloss=.3, relief=.3, grain=.12)),
               (lamps, LAMP, kit.level(paint, .3, .8), dict(gloss=.6, glow=.5, relief=0))]


def launcher():
    """Two rockets in front of a dark hull with a horn: the shapes and colours of tools/weapons3d/m1_launcher_whole.py."""
    s = Side(6, 50, 48)
    low = A([0, 24 * 6.0, 0])                               # there the middle is the origin, here the floor
    ends = (s.at(-1, 49, -15), s.at(102, -4, 15))

    def stand(f):
        g = lambda p: f((p - low).astype(np.float32))
        g.bounds = ends
        return g

    def look(m, fine):
        tint = A(m.rgb, float) / max(m.rgb) * 250
        colours, lay, lies = inks(ramp((0, 0, 0), (250, 250, 247)), ramp((0, 0, 0), tuple(tint)))
        level_ = lambda c: c @ A([.3, .59, .11]) / 250

        def coat(p, n, ao, edge):
            c = (m.paint((p - low).astype(np.float32)) if m.paint else np.repeat([m.rgb], len(p), 0)).astype(float)
            c = c * (1 + .12 * (noise(p * .05, 2)[:, None] - .5)) * (.25 + .75 * ao[:, None])
            tinted = c.max(1) > 1.5 * c.min(1)
            return np.where(tinted, lay(1, level_(c) / level_(tint)), lay(0, level_(c)))
        return colours, coat, dict(inks=lies, gloss=float(np.clip(m.gloss + .08, 0, .8)), glow=float(m.glow), relief=0, grain=.04, voxel=fine, keep=min(.6, .085 * (2 / fine) ** 1.3))
    return s, [(stand(q.shape), *look(q.material, q.voxel)) for group in whole.pieces().values() for q in group]


def flamethrower():
    """A squat black gun with a bright drum and pipe, two tanks standing in front, and a pilot light behind."""
    s = Side(6, 27.5, 50)
    tanks, colours, taped, how = bottles(s, [(8.0, 2.4, 5.4, 4, 45.4), (12.2, -5.2, 4.9, 1.2, 44)], [(0, 19.4, 31.4)])
    caps = union(s.ball(7.4, 3.8, 4.4, 3.4, 4.0, z=2.4), s.post(7.2, .4, 4, 1.5, r=.4, z=2.4), s.ball(13, 2.0, 3.4, 2.0, 3.4, z=-5.2), s.bar([(7.4, 1.6), (10, .9), (13, 1.2)], .8, z=-1), k=.6)
    upper = s.post(8.0, 18.2, 6.4, 5.55, r=.5, z=2.4)
    pipe = s.bar([(3, 9.4), (1.4, 11.6), (1.0, 15), (1.2, 20.6)], .95, z=3.4)
    foot = union(s.post(10.4, 44.6, 47.8, 2.4, r=.6, z=1), s.block(8, 45.2, 13.6, 46.4, 2, r=.4, z=1), s.rod(17, 27, 46.9, 1.4, r=.5), k=.4)
    body = s.slab(bent([(17, 27.4), (29.4, 27.4), (29.4, 16), (34, 15.4), (37, 13.6), (43, 13.4), (46, 16.6), (48.2, 20.4), (48.6, 28), (50, 29.6), (47.6, 34.4), (44.4, 38.6), (41.2, 41.4), (40.6, 44.6), (38, 47),
                        (37.4, 49.4), (25, 50), (20, 49), (19.4, 45), (27.6, 44.4), (27.6, 41), (34.8, 40.8), (34.8, 32), (18, 32)], (0, 1)), round_(30, 26, 8.0, .4), r=1.6)
    body = cut(body, *[s.block(x, 20, x + 1, 28, .9, r=.3, z=k * 7.6) for x in (38, 40.4, 42.8, 45) for k in (-1, 1)], k=.4)
    top = union(s.rod(13, 37, 22.2, 2.7, r=.8), s.block(30, 17.6, 36, 28, 5.6, r=1.2), s.rod(9, 21, 36.6, 3.2, r=1.0), s.block(12, 34, 20, 42, 3.0, r=1), k=1)
    rail = union(s.rod(16.6, 35, 18.5, 1.75, r=.8), s.bar([(30, 15.6), (35.4, 13.9), (40.6, 12.3), (43.2, 13)], 1.0), k=.6)
    drum = cut(union(s.rod(18.2, 28, 38, 6.3, r=1.6)), *[torus(6.35 * 6, .3 * 6, tuple(s.at(x, 38)), axis=0) for x in (20.2, 26)], k=.3)
    ring = s.bar([(28.4, 32.6), (31.8, 32.2), (33.4, 33.8), (33.6, 38), (32.6, 41.4)], .95)
    trigger = s.bar([(30.4, 33), (31.2, 35.4), (30.4, 38)], .7)
    ribs = union(*[s.block(x, 19.6, x + 1.1, 27.6, 7.9, r=.4) for x in (39.2, 41.6, 43.9)])
    light = s.block(45.9, 20.6, 48.8, 26.2, 7.4, r=.6)
    tail = s.bar([(47.4, 29.8), (50.6, 29.4), (52.6, 27.9), (55.4, 27.2)], 1.5)
    claws = union(s.slab(bent([(35, 40), (41, 40), (40.8, 44.4), (38.4, 47), (37.6, 49.6), (34, 49.8), (34, 44)], (0, 1)), 3.6, r=1.0), k=1)
    tints, lay, lies = inks(LAMP, HAZARD)

    def chequered(p, n, ao, edge):
        x, y, z = s.pixels(p)
        return np.where((np.floor((x - 45.9) / 1.35) + np.floor((y - 20.6) / 1.4)) % 2 > 0, lay(0, .66), lay(1, .9))
    return s, [(tanks, colours, taped, how),
               (upper, STEEL, chrome(.10, 1.0), dict(gloss=.7, relief=0, grain=.06)),
               (caps, SILVER, kit.level(kit.metal, .3, 1.0), dict(gloss=.7, relief=0, grain=.1)),
               (union(pipe, foot, ring, trigger), SILVER, kit.level(kit.metal, .3, .9), dict(gloss=.65, relief=0, grain=.1)),
               (union(body, claws, k=1), BLACK, black, dict(gloss=.45, relief=0, grain=.12)),
               (top, BLACK, kit.level(kit.metal, .2, .85), dict(gloss=.45, relief=0, grain=.12)),
               (rail, SILVER, kit.level(kit.metal, .5, 1.05), dict(gloss=.7, relief=0, grain=.08)),
               (drum, SILVER, kit.level(kit.metal, .35, 1.0), dict(gloss=.7, relief=0, grain=.1)),
               (union(ribs, tail), STEEL, kit.level(kit.metal, .05, .45), dict(gloss=.5, relief=0, grain=.12)),
               (light, tints, chequered, dict(inks=lies, gloss=.6, glow=.35, relief=0, grain=0))]


def bottles(s, columns, patches):
    """Black tanks, each (x, z, radius, top row, bottom row); patches: (which tank, from row, to row) with slanting yellow stripes."""
    shape = union(*[s.post(x, y1, y0, r, r=r * .5, z=z) for x, z, r, y0, y1 in columns])
    shape = cut(shape, *[torus(r * 6, .28 * 6, tuple(s.at(x, y, z)), axis=1) for x, z, r, y0, y1 in columns for y in (y0 + 4.6, y1 - 3.4)], k=.3)
    colours, lay, lies = inks(BLACK, HAZARD, AMBER)
    coat = kit.level(kit.lacquer, .12, .72)

    def taped(p, n, ao, edge):
        x, y, z = s.pixels(p)
        d = np.argmin([np.abs(np.hypot(x - cx, z - cz) - r) for cx, cz, r, _, _ in columns], 0)
        out = lay(0, coat(p, n, ao, edge))
        worn = 1 + .16 * (noise(p * .09, 5) - .5)
        for own, y0, y1 in patches:
            cx, cz, r = columns[own][:3]
            around = np.arctan2(z - cz, x - cx) * r
            on = (d == own) & (y > y0) & (y < y1)
            line = np.sin((around - 1.0 * y) * 2 * np.pi / 9.4)
            out = np.where(on, lay(1, np.clip(.5 + 5 * (line - .25), .08, .9) * worn * (.4 + .6 * ao)), out)
            out = np.where(on & ((y < y0 + .9) | (y > y1 - .9)), lay(2, .25 * worn), out)
        return out
    return shape, colours, taped, dict(gloss=.5, relief=0, grain=.05, inks=lies)


def alien():
    """A grown thing like a boar's head: a magenta hide, two cyan eyes, a row of cyan teeth, a hollow ear and a horn."""
    s = Side(6, 28.5, 53)
    deep = lambda x, y: 12.5 * np.sqrt(np.clip(1 - ((y - 28) / 30) ** 2, .15, 1)) * (1 - .30 * smooth(34, 56, x)) * (1 - .25 * smooth(12, 0, x))
    head = s.slab(bent([(6.4, 23), (9, 20), (13, 19), (15.4, 12), (18, 6), (21.6, 1.6), (26, .4), (31, 3.6), (37, 8.6), (40.6, 11.6), (42, 17), (42, 25), (45, 29.4), (49, 32.6), (54, 33), (57, 37), (57, 46.4),
                        (53.4, 50), (48.6, 49.8), (32.6, 50.4), (30, 52), (25, 53), (16, 53), (10, 49.4), (5, 44.4), (2, 40.4), (0, 36.4), (0, 31), (3.4, 26.4)]), deep, r=5)
    ear = [tuple(s.at(x, y)) for x, y in ((8.2, 24), (7.4, 17), (7.8, 11), (10, 6.4), (13.6, 3.2), (18.6, 1.4), (23, 1.6))]
    ear = union(*[cone(a, b, 1.75 * 6, 1.75 * 6) for a, b in zip(ear, ear[1:])], k=4)
    skin_ = s.slab(bent([(8, 22), (7.6, 12), (11, 5.6), (17, 2.4), (22, 2.4), (17, 9), (15, 18), (13, 21)]), 1.8, r=1.2)
    horn = union(s.slab(bent([(37, 9.6), (44.6, 7.2), (50, 5.2), (55.4, 5.2), (57, 8), (57, 13), (55.6, 19.6), (53, 23), (50.2, 22.6), (50, 19), (47, 17.4), (44, 19.6), (41, 22.6), (37, 20)]), lambda x, y: 6.4 - 1.6 * smooth(18, 23, y), r=2.4),
                 s.ball(53, 10.4, 4.2, 5.2, 7.4), k=8)
    brow = [s.bar([(28.6, 26.2), (35, 26.4), (41, 28), (46, 30)], 1.15, z=k * 11.4) for k in (-1, 1)]
    mouth = s.slab(bent([(25, 46.6), (27, 42.2), (33, 40.2), (42, 39.8), (47.4, 41), (47.8, 44.6), (44, 46.6), (32, 47), (27.4, 48.4)]), 40, r=1)
    gums = both(s.slab(bent([(25, 46.6), (27, 42.2), (33, 40.2), (42, 39.8), (47.4, 41), (47.8, 44.6), (44, 46.6), (32, 47), (27.4, 48.4)]), 40, r=1), lambda p: head(p) + 2.4 * 6)
    pits = [s.ball(34, 17, 3.7, 3.4, 4, z=k * 12.4) for k in (-1, 1)] + [s.ball(8, 28.4, 4.6, 4.8, 5, z=k * 9.6) for k in (-1, 1)] + [s.ball(18.4, 17.4, 2.8, 5.4, 3, z=k * 12.6) for k in (-1, 1)]
    out = union(cut(union(head, k=1), both(mouth, lambda p: -(head(p) + 2.4 * 6)), *pits, *brow, k=5), horn, k=9)

    def on_hide(x, y):
        """Where the hide is, at that spot of the picture, on the side."""
        z = np.linspace(0, 20, 200)
        return float(z[np.argmax(head((s.at(0, 0) + np.stack([np.full(200, x) * 6.0, -np.full(200, y) * 6.0, z * 6.0], 1)).astype(np.float32)) > 0)])
    eyes = union(*[s.ball(x, y, a, b, 2.2, z=k * (on_hide(x, y) - d)) for x, y, a, b, d in ((34.2, 17.2, 2.4, 2.1, 1.3), (7.8, 28.4, 3.5, 3.7, 1.8)) for k in (-1, 1)])
    teeth = union(*[place(ellipsoid((w * 6, h * 6, 2.2 * 6)), at=tuple(s.at(x, y, k * (on_hide(x, y) - 1.7))), rz=lean) for x, y, w, h, lean in
                    ((27.4, 45.2, 1.2, 2.2, 14), (31, 43.6, 1.3, 2.4, 6), (34.6, 43.2, 1.5, 2.6, 0), (38, 43, 1.5, 2.6, 0), (41.6, 43.2, 1.4, 2.5, -4), (45, 43.6, 1.1, 2.1, -8)) for k in (-1, 1)])
    folds = lambda p: 5 * ((1 - np.abs(np.sin(p[:, 0] * .024 - p[:, 1] * .030 + 3.4 * noise(p * .010, 4)))) ** 2 - .4) + 2.6 * (noise(p * .045, 5) - .5)

    def hide(p, n, ao, edge):
        """Bright along the ridges, near black under the jaw."""
        x, y, z = s.pixels(p)
        under = smooth(38, 50, y - .35 * x + 6) * smooth(-.1, -.7, n[:, 1] - .3)
        rims = np.clip(n[:, 1], 0, 1) ** 2 * .22
        return (.86 * chitin(p, n, ao, edge) + rims + .12 * smooth(46, 56, x)) * (1 - .6 * under)
    return s, [(bump(out, folds), FLESH, hide, dict(gloss=.45, relief=.5, grain=.15)),
               (bump(ear, folds), FLESH, kit.level(chitin, .35, 1.1), dict(gloss=.45, relief=.5, grain=.15)),
               (skin_, FLESH, kit.level(chitin, .0, .45), dict(gloss=.35, relief=.5, grain=.15)),
               (gums, FLESH, lambda p, n, ao, edge: .03 + .06 * ao, dict(gloss=.6, relief=0, grain=0)),
               (eyes, CYAN, lambda p, n, ao, edge: .42 + .34 * n[:, 1] + .1 * noise(p * .05, 2), dict(gloss=.9, relief=0, grain=0, glow=.08)),
               (teeth, CYAN, lambda p, n, ao, edge: (.34 + .55 * smooth(41, 45, 90 - s.pixels(p)[1] - 45) + .1 * noise(p * .1, 2)) * (.4 + .6 * ao), dict(gloss=.75, relief=0, grain=0))]


# ---- ammunition ----

def packet(colour, lines, ink):
    """A box of cartridges, a corner to the front: a printed sleeve around a white tray, and a lid of bright foil with dark bands."""
    s = Side(6, 0, 0)
    w, h = 19.6 * 3.0, 12.4 * 6.0
    tray = union(box((w, h * .20, w), (0, h * .20, 0), r=3.0), box((w - 5, h * .3, w - 5), (0, h * .4, 0), r=2), k=0)
    sleeve = box((w - 2.4, h * .27, w - 2.4), (0, h * .63, 0), r=1.6)
    lid = union(box((w - .6, h * .055, w - .6), (0, h * .93, 0), r=1.6), box((w * .62, 2.6, w * .62), (0, h + 1.2, 0), r=1.0), k=0)
    straps = union(box((w * .16, 3.2, w + .2), (0, h + .4, 0), r=1), box((w + .2, 3.2, w * .16), (0, h + .4, 0), r=1), k=0)
    seal = cyl(5.4, h + 2, h + 5.2, center=(-w * .52, w * .52), r=1.2, axis=1)
    art = stamp([(text, x, y, size) for text, x, y, size in lines], 40, 17)
    edge_ = stamp([], 40, 17, bar=[(0, .0, 1, .07), (0, .93, 1, 1)] + [(x, .93, x + .035, 1.2) for x in np.arange(0, 1, .09)])

    def face(p):
        q = p[:, [0, 2]]
        flat = np.abs(q).max(1) > w - 4.4
        first = np.abs(q[:, 0]) > np.abs(q[:, 1])
        return np.where(first, -np.sign(q[:, 0]) * q[:, 1], np.sign(q[:, 1]) * q[:, 0]) / (2 * w) + .5, flat
    colours, lay, lies = inks(colour, ink, BLACK)

    def printed(p, n, ao, edge):
        u, flat = face(p)
        at = (u - .04) / .92, (h * .885 - p[:, 1]) / (h * .51)
        v = paint(p, n, ao, edge)
        return np.where((edge_(*at) > .5) & flat, lay(2, .35), np.where((art(*at) > .5) & flat, lay(1, v), lay(0, v + .16)))
    return s, [(tray, CARD, kit.level(paint, .1, 1.0), dict(gloss=.25, relief=0, grain=.04)),
               (sleeve, colours, printed, dict(inks=lies, gloss=.4, relief=0, grain=.03)),
               (lid, SILVER, kit.level(kit.metal, .3, 1.0), dict(gloss=.6, relief=0, grain=.12)),
               (straps, BLACK, kit.level(paint, .1, .5), dict(gloss=.4, relief=0, grain=.05)),
               (seal, WAX, kit.level(paint, .2, .8), dict(gloss=.6, relief=0))]


def cartridges():
    return packet(YELLOW, [(".44", -.01, .10, .72), ("MAG", .54, .16, .40)], WAX)


def rifle_rounds():
    return packet(ramp((60, 0, 0), (130, 0, 2), (180, 0, 8), (212, 8, 16), (240, 70, 60)), [("7.62", -.01, .12, .66), ("52", .70, .30, .44)], ramp((20, 0, 0), (52, 0, 4), (84, 0, 8), (110, 4, 12)))


def cell():
    """The fusion pistol's: a dark canister with a bright core in front, warning stripes beside it, and two pins on top."""
    s = Side(6, 12, 25)
    can = cut(union(s.post(12, 25, 6.4, 11.6, r=1.2), s.post(12, 24, 21.6, 12.0, r=.6), k=.4), *[place(box((2.8 * 6, 9.6 * 6, 12), r=4), at=(9.9 * 6 * np.sin(a), s.at(0, 15.6)[1], 9.9 * 6 * np.cos(a) + 0), ry=np.degrees(a)) for a in ()], k=.4)
    windows = [place(box((3.0 * 6, 4.6 * 6, 9), r=4), at=(11.6 * 6 * np.sin(a), s.at(0, 17.4)[1], 11.6 * 6 * np.cos(a)), ry=np.degrees(a)) for a in (0, np.pi)]
    can = cut(can, *windows, k=1)
    cores = union(*[place(box((2.5 * 6, 4.2 * 6, 4), r=3.4), at=(10.5 * 6 * np.sin(a), s.at(0, 17.4)[1], 10.5 * 6 * np.cos(a)), ry=np.degrees(a)) for a in (0, np.pi)])
    ribs = union(*[place(box((.8 * 6, 9.4 * 6, .7 * 6), r=2), at=(11.8 * 6 * np.sin(a), s.at(0, 15.6)[1], 11.8 * 6 * np.cos(a)), ry=np.degrees(a)) for a in [t + d for t in (0, np.pi) for d in (-.34, .34)]])
    collar = union(s.post(12, 7.2, 5.4, 9.8, r=.5), s.post(12, 6, 4.4, 8.0, r=.4), k=.3)
    head = s.block(6.6, 2.4, 17.4, 6, 3.4, r=.8)
    head = cut(head, *[s.block(x, 1, x + .8, 4.6, 5, r=.2) for x in (8.4, 10.4, 12.6, 14.8)], k=.3)
    pins = union(*[s.post(x, 6, y, .8, r=.3) for x, y in ((5, .4), (18.9, 1.8))], *[s.post(x, 6, 4.2, 1.5, r=.4) for x in (5, 18.9)], k=.3)
    tip = union(s.post(18.9, 2.2, -.1, .95, r=.35))
    colours, lay, lies = inks(IRON, HAZARD, OLIVE_)

    def taped(p, n, ao, edge):
        x, y, z = s.pixels(p)
        a = np.arctan2(x - 12, np.abs(z)) * 11.6              # along the skin, from the middle of either face
        side = np.abs(a)
        coat = kit.level(kit.metal, .06, .62)(p, n, ao, edge)
        out = lay(0, coat)
        on = (y > 11.4) & (y < 21.4) & (side > 4.6) & (np.hypot(x - 12, z) > 11)
        line = np.sin(8 * np.arctan2(x - 12, z) + y * 2 * np.pi / 9.1)
        worn = (1 + .14 * (noise(p * .09, 5) - .5)) * (.4 + .6 * ao)
        out = np.where(on, lay(1, np.clip(.5 + 5 * (line - .1), .08, .86) * worn), out)
        return np.where(on & ((y < 12.3) | (y > 20.6)), lay(2, .6 * worn), out)
    return s, [(can, colours, taped, dict(inks=lies, gloss=.5, relief=0, grain=.1)),
               (cores, SILVER, kit.level(kit.metal, .2, .95), dict(gloss=.6, relief=0, grain=.08, keep=.4)),
               (union(ribs, collar), GREY, kit.level(kit.metal, .1, .8), dict(gloss=.5, relief=0, grain=.12)),
               (head, GREY, kit.level(kit.metal, .0, .6), dict(gloss=.5, relief=0, grain=.12)),
               (pins, BLACK, kit.level(kit.metal, .2, .9), dict(gloss=.55, relief=0, grain=.08)),
               (tip, WAX, kit.level(paint, .3, .95), dict(gloss=.7, relief=0, keep=.5))]


def grenades():
    """Seven rifle grenades in a bundle: black and chrome tubes, a bright rim and a dimple on each."""
    s = Side(6, 11, 23)
    cases, rims, tips = [], [], []
    spots = [(0.0, 0.0, 1.0)] + [(7.2 * np.sin(a), 7.2 * np.cos(a), 2.4 + .7 * np.cos(3 * a)) for a in np.arange(6) * np.pi / 3 + .5236]
    for x, z, top in spots:
        x += 11
        cases.append(union(s.post(x, 23, top + 2.6, 3.45, r=.4, z=z), s.post(x, 23, 21.4, 3.55, r=.3, z=z), k=.2))
        rims.append(union(s.post(x, top + 3, top + .6, 3.2, r=.8, z=z)))
        rims[-1] = cut(rims[-1], s.ball(x, top - .2, 1.9, 1.9, 1.9, z=z), k=.3)
        tips.append(s.post(x, top + 3, top + .9, .95, r=.4, z=z))
    grooves = [torus(3.5 * 6, .3 * 6, tuple(s.at(x + 11, y, z)), axis=1) for x, z, _ in spots for y in (8.4, 19.6)]
    return s, [(cut(union(*cases), *grooves, k=.2), CHROME, chrome(.24, 1.1), dict(gloss=.6, relief=0, grain=.05)),
               (union(*rims), SILVER, kit.level(kit.metal, .15, .9), dict(gloss=.7, relief=0, grain=.08)),
               (union(*tips), BLACK, black, dict(gloss=.5, relief=0))]


def rockets():
    """Two of the launcher's rockets, standing on their fins."""
    s = Side(6, 9.5, 48)
    noses, bodies, rings, fins = [], [], [], []
    for x, z, top, yaw in ((6.9, 2.6, 2.0, 20), (13.2, -3.0, 0.0, -20)):
        noses.append(both(s.ball(x, top + 10.4, 4.15, 10.4, 4.15, z=z), s.block(x - 6, -4, x + 6, top + 10.4, 6, r=.1, z=z)))
        bodies.append(cut(union(s.post(x, 44.6, top + 10, 4.2, r=.3, z=z), s.post(x, 46.4, 44, 2.9, r=.5, z=z), k=.2), torus(4.2 * 6, .24 * 6, tuple(s.at(x, top + 14, z)), axis=1), k=.2))
        rings += [s.post(x, b, a, 4.45, r=.3, z=z) for a, b in ((33.8, 35.2), (36.1, 37.2), (38.2, 39.2))]
        fin = s.slab([(3.8, 38.6), (5.2, 38.6), (7.4, 41), (7.8, 44), (7.8, 47.6), (5.4, 47.8), (5.0, 45.4), (3.8, 45)], .5, r=.25)
        shift, middle = s.at(0, 0)[0], A([(x - s.x0) * 6, 0, z * 6])
        for k in range(4):
            c, d = np.cos(np.radians(yaw + 90 * k)), np.sin(np.radians(yaw + 90 * k))

            def f(p, c=c, d=d, fin=fin, middle=middle):
                q = p - middle
                return fin(np.stack([q[:, 0] * c + q[:, 2] * d + shift, q[:, 1], q[:, 2] * c - q[:, 0] * d], 1))
            f.bounds = middle + A([-52, -2, -52]), middle + A([52, 62, 52])
            fins.append(f)
    return s, [(union(*noses), CHROME, chrome(.50, 1.15), dict(gloss=.7, relief=0, grain=.08)),
               (union(*bodies), CHROME, chrome(.24, 1.05), dict(gloss=.55, relief=0, grain=.12)),
               (union(*rings), BLACK, black, dict(gloss=.5, relief=0)),
               (union(*fins), GREY, kit.level(kit.metal, .05, .5), dict(gloss=.5, relief=0, grain=.12, keep=.4))]


def canister():
    """The flamethrower's: two black bottles, one with warning stripes, under a white valve."""
    s = Side(6, 12.5, 40)
    shape, colours, taped, how = bottles(s, [(5.8, 2.2, 4.3, 5, 38.4), (16.6, -1.0, 6.3, 8, 40)], [(1, 17.4, 28.6)])
    neck = union(s.post(16.6, 9.4, 3.4, 3.6, r=1.2, z=-1), s.block(12, 9.4, 21, 12, 5.0, r=.8, z=-1), s.block(6, 20, 14, 23, 2.4, r=.5), k=.8)
    valve = union(s.bar([(18.6, 1.1), (15.6, 2.6), (12.6, 5.2), (11, 8.4)], 1.35, z=1.6), s.post(16.4, 5, .4, 1.9, r=.5, z=-1), s.bar([(12.6, 14.2), (14.6, 12), (17.6, 10.9)], 1.45, z=5.2), k=.8)
    clamp = union(torus(1.9 * 6, .75 * 6, tuple(s.at(4.4, 15.2, 6.0)), axis=2), s.block(1.0, 12.6, 6.4, 14, 5.6, r=.5, z=1.6), k=.6)
    hoops = union(*[torus(4.35 * 6, .34 * 6, tuple(s.at(5.8, y, 2.2)), axis=1) for y in (28.4, 31.4)], s.block(8.0, 27, 9.4, 33, .8, r=.3, z=5.6))
    return s, [(shape, colours, taped, how),
               (neck, BLACK, kit.level(kit.metal, .15, .8), dict(gloss=.45, relief=0, grain=.12)),
               (union(valve, clamp), SILVER, kit.level(kit.metal, .4, 1.0), dict(gloss=.7, relief=0, grain=.08)),
               (hoops, STEEL, kit.level(kit.metal, .1, .9), dict(gloss=.6, relief=0, grain=.1, keep=.5))]


# ---- power-ups and chips ----

def ball():
    """What makes you invisible or invincible: a steel ball with a bright band, a red eye in a black socket on either side."""
    s = Side(6, 14.5, 74)
    c, r = tuple(s.at(14.5, 14.5)), 14.4 * s.px
    shell = cut(ellipsoid((r, r, r), c), s.block(-2, 13.3, 32, 17.4, 20, r=.2), *[cyl(7.3 * s.px, k * r * .74, k * r * 1.2, center=c[:2], r=3, axis=2) for k in (-1, 1)], k=2)
    colours, lay, lies = inks(STEEL, BLACK)
    band = both(ellipsoid((r * .975,) * 3, c), s.block(-2, 14.2, 32, 16.9, 20, r=.2))
    band = cut(band, *[cyl(7.5 * s.px, k * r * .72, k * r * 1.2, center=c[:2], r=2, axis=2) for k in (-1, 1)])
    core = cut(ellipsoid((r * .94,) * 3, c), *[cyl(6.4 * s.px, k * r * .80, k * r * 1.2, center=c[:2], r=1, axis=2) for k in (-1, 1)], k=1)
    lids = union(*[torus(6.9 * s.px, .62 * s.px, (c[0], c[1], k * r * .845), axis=2) for k in (-1, 1)])
    eyes = union(*[ellipsoid((5.4 * s.px, 5.3 * s.px, 4.0 * s.px), (c[0], c[1], k * r * .745)) for k in (-1, 1)])

    def brushed(p, n, ao, edge):
        x, y, _ = s.pixels(p)
        v = (.46 + .24 * n[:, 1] + .10 * (noise(p * .04, 2) - .5) + .06 * (noise(p * A([.03, .5, .03]), 3) - .5)) * (.25 + .75 * ao)
        holes = np.min([np.hypot(x - at, y - 6.6) for at in (5.4, 14.5, 23.4)], 0) < .85
        return np.where(holes, lay(1, .05), lay(0, v))

    def glass(p, n, ao, edge):
        """Lit from above on the left, black where it turns away."""
        side = np.sign(p[:, 2])
        return .05 + .55 * smooth(-.15, 1.0, .75 * n[:, 1] - .55 * side * n[:, 0]) + .06 * noise(p * .06, 3)
    return s, [(shell, colours, brushed, dict(inks=lies, gloss=.62, relief=0, grain=.08)),
               (band, CERAMIC, kit.level(paint, .45, 1.05), dict(gloss=.5, relief=0, grain=.03, keep=.5)),
               (core, BLACK, kit.level(kit.metal, .05, .4), dict(gloss=.5, relief=0, grain=.04)),
               (lids, STEEL, lambda p, n, ao, edge: (.20 + .5 * smooth(.2, 1, -n[:, 1] * .7 + .5 * np.sign(p[:, 2]) * n[:, 0])) * (.4 + .6 * ao), dict(gloss=.6, relief=0, grain=.04)),
               (eyes, ramp((4, 0, 0), (44, 0, 0), (104, 0, 4), (172, 0, 8), (240, 30, 20)), glass, dict(gloss=.88, glow=.12, relief=0, grain=0))]


def frame(s, x0, y0, x1, y1, wide, half, r=.6):
    """A square ring, wide pixels across."""
    return cut(s.block(x0, y0, x1, y1, half, r=r), s.block(x0 + wide, y0 + wide, x1 - wide, y1 - wide, half * 3, r=r))


def infravision():
    """Two bright square frames, one in the other, around a red dome, with a dark lug at the side."""
    s = Side(6, 17, 50)                                    # it hangs in the air, as in its picture
    outer, inner = frame(s, 3, 0, 32.4, 30.8, 2.6, 3.6), frame(s, 7.8, 4.8, 29.4, 28.2, 2.4, 4.4)
    outer = cut(outer, s.block(-2, 9.6, 6, 21.6, 9, r=.2), k=.3)
    back = union(s.block(4, 1, 32, 30, 2.2, r=.5), *[s.block(31, y, 34, y + 1.3, 1.6, r=.3) for y in (12.8, 18.8, 24)], *[s.block(31.6, y, 33.2, y + 4, 2.4, r=.3) for y in (2, 7)], k=.2)
    lug = cut(union(s.block(0, 9.8, 10.6, 21.8, 3.4, r=.8), s.block(6, 10.8, 13, 20.8, 4.0, r=.8), k=.6), *[s.block(-1, y, 9.4, y + .5, .5, r=.15, z=k * 3.4) for y in (12.4, 18.8) for k in (-1, 1)], k=.2)
    lines = union(*[s.block(x, 15.4, x + 1.3, 16.6, 3.8, r=.25) for x in (.6, 2.6, 4.6, 6.6)])
    ring = torus(7.9 * 6, .9 * 6, tuple(s.at(18.6, 16.4)), axis=2)
    ring = union(place(ring, at=(0, 0, 3.6 * 6)), place(ring, at=(0, 0, -3.6 * 6)))
    dome = s.ball(18.6, 16.4, 7.7, 7.7, 7.4)

    def glass(p, n, ao, edge):
        """Red, with darker veins inside."""
        q = noise(p * .06, 3)
        return .40 + .30 * n[:, 1] - .10 * n[:, 0] - .34 * np.clip(1 - np.abs(q - .5) * 9, 0, 1) * np.abs(n[:, 2])
    bone = kit.level(paint, .2, 1.1)
    return s, [(union(outer, inner), GREY, bone, dict(gloss=.45, relief=0, grain=.12)),
               (back, BLACK, kit.level(paint, .1, .7), dict(gloss=.4, relief=0, grain=.1)),
               (union(lug, ring), IRON, kit.level(kit.metal, .1, .85), dict(gloss=.45, relief=0, grain=.12)),
               (lines, WAX, kit.level(paint, .3, .9), dict(gloss=.5, glow=.3, relief=0, keep=.6)),
               (dome, ramp((40, 0, 4), (110, 0, 10), (190, 0, 22), (244, 10, 24), (255, 120, 90)), glass, dict(gloss=.9, glow=.18, relief=0, grain=0))]


def circuit(s, wide, high, draw, box_, half):
    """A green board with copper on both faces: the shape, its colours and its surface. draw paints 200 where the copper is, 100 for pale green."""
    art = drawing(wide, high, draw)
    colours, lay, lies = inks(GREEN, TRACE)

    def etched(p, n, ao, edge):
        x, y, z = s.pixels(p)
        ink = np.where(np.abs(n[:, 2]) > .8, art(np.where(z > 0, x, 2 * s.x0 - x), y), 0)
        v = .30 + .30 * (noise(p * .05, 3) - .5) + .1 * (noise(p * .4, 4) - .5)
        shade = .35 + .65 * ao
        return np.where(ink > 150, lay(1, (.62 + .5 * (v - .3)) * shade), lay(0, (v + .38 * (ink > 50)) * shade))
    return s.block(*box_, half, r=.3), colours, etched, dict(inks=lies, gloss=.5, relief=0, grain=.05)


def extravision():
    """A bright square frame around a green circuit board, with a steel dome in the middle and pins at the sides."""
    s = Side(6, 15.5, 43)                                  # this one too
    rim = union(frame(s, 0, 0, 29, 30.4, 2.9, 3.0), s.block(28.4, 2, 29.4, 29, 2.0, r=.3), k=.2)
    rim = cut(rim, *[s.block(7.4, y, 9, y + 3, 1.0, r=.2, z=k * 3.2) for y in (-.6, 27.8) for k in (-1, 1)], s.block(8.9, -1, 9.1, 40, 9, r=.05), k=.3)

    def draw(rect, pen, k):
        rect(4, 4, 27, 6.2, 100), rect(4, 4, 6, 26, 100)
        for a in ((17.2, 4, 18.2, 8.2), (10.8, 8, 27, 9), (22, 9, 23, 27), (22, 14, 27, 15), (20, 18.6, 27, 19.6), (7, 10, 8, 20.4), (6, 14.2, 11, 15.2), (6, 20, 11, 21), (10.2, 21, 11, 27), (15, 20, 17, 27)):
            rect(*a, 200)
        pen.line([q * k for q in (10.8, 8.6, 14, 6)], fill=200, width=int(k * .9))
        for x, y in ((14, 6), (9, 9.4), (21.4, 9.6), (21.6, 11.4), (23.4, 18), (10.6, 22.4), (13, 23.6), (20, 22), (25, 11.6), (25.4, 24)):
            pen.ellipse([q * k for q in (x - .7, y - .7, x + .7, y + .7)], fill=200)
    board = circuit(s, 31, 31, draw, (2, 2, 28, 29), 1.5)
    dome = union(*[cut(s.ball(15, 15.2, 4.4, 4.9, 4.2, z=k * 1.4), s.block(8, 17.6, 22, 18.0, 9, r=.05)) for k in (-1, 1)])
    seat = union(*[torus(4.6 * 6, .6 * 6, tuple(s.at(15, 15.2, k * 1.8)), axis=2) for k in (-1, 1)])
    chips = union(*[s.block(a, b, c, d, 2.5, r=.25) for a, b, c, d in ((7.4, 21.6, 10, 25.4), (19.2, 11, 21, 13.6), (24, 16, 26, 17.8), (18.4, 23, 21, 25), (11, 6.4, 13, 7.6))])
    pins = union(*[s.block(28, y, 31, y + 2.0, 1.3, r=.4) for y in (10.4, 13.4, 18.8, 23.8)], *[s.block(-.9, y, 2, y + 1.6, 1.3, r=.4) for y in (10.6, 13.8, 17, 20.6)])
    return s, [(rim, GREY, kit.level(paint, .3, 1.1), dict(gloss=.45, relief=0, grain=.12)),
               board,
               (dome, STEEL, kit.level(kit.metal, .1, .85), dict(gloss=.75, relief=0, grain=.06)),
               (union(seat, chips), BLACK, rubber, dict(gloss=.4, relief=0, grain=.05)),
               (pins, STEEL, kit.level(kit.metal, .1, .9), dict(gloss=.6, relief=0, grain=.1, keep=.5))]


def card():
    """A circuit card: a grey carrier with a handle on either side, a green board with a black chip, and a comb of contacts below."""
    s = Side(6, 21, 33)
    body = cut(union(s.block(5, 1, 36, 33, 2.0, r=.6), s.block(12, 0, 29, 4.6, 2.6, r=.5), s.block(8.6, 18.4, 32.6, 32.4, 2.4, r=.5), k=.3), s.block(9.2, 4.8, 32.8, 18.2, 9, r=.4),
               s.block(13.6, 22.6, 27.4, 40, 9, r=.3), *[s.block(8.9, y, 32.6, y + .5, .5, r=.1, z=k * 2.5) for y in (21.6,) for k in (-1, 1)], k=.3)
    walls = union(*[s.block(a, 1.6, a + 2, 31, 3.2, r=.4) for a in (7.2, 32.4)], s.block(9, 2.0, 33, 3.0, 3.0, r=.3), k=.2)
    handles = union(frame(s, 0, 6.2, 7, 22.2, 1.3, 1.5, r=.4), frame(s, 35, 6.6, 42, 22.6, 1.3, 1.5, r=.4))

    def draw(rect, pen, k):
        rect(9, 4.8, 33, 6, 100), rect(9, 16.6, 33, 18.4, 100)
        for y in (7.2, 16.0):
            for x in np.arange(11, 31.6, 1.55):
                pen.ellipse([q * k for q in (x - .55, y - .55, x + .55, y + .55)], fill=200)
        for x in (10.6, 12.3, 29.4, 31):
            rect(x, 7, x + .7, 16, 200)
        rect(10.6, 7.8, 31.6, 8.3, 200)
    board = circuit(s, 42, 33, draw, (9, 4.6, 33, 18.4), 1.0)
    chip = cut(s.block(13.8, 9.2, 28.4, 14.4, 2.3, r=.4), *[s.pin(15.2, 10.6, .5, 9)], k=.2)
    legs = union(*[s.block(x, 8.4, x + .55, 15.2, 1.5, r=.1) for x in np.arange(14.6, 28, 1.3)])
    strip = s.block(13.2, 20, 28.2, 21, 2.7, r=.2)
    comb = union(*[s.block(x, 22, x + 1.35, 33, 1.0, r=.2) for x in np.arange(14.0, 27, 1.87)])
    web = union(s.block(13.4, 22, 27.6, 25, .7, r=.1), *[s.pin(x, y, .55, 2.75) for x in (7.9, 34.0) for y in np.arange(23, 31.6, 1.9)])
    return s, [(body, GREY, kit.level(paint, .05, .85), dict(gloss=.45, relief=0, grain=.12)),
               (union(walls, handles), GREY, kit.level(paint, .2, 1.05), dict(gloss=.45, relief=0, grain=.12)),
               board,
               (chip, BLACK, kit.level(paint, .1, .6), dict(gloss=.45, relief=0, grain=.03)),
               (union(legs, comb), SILVER, kit.level(kit.metal, .05, .75), dict(gloss=.65, relief=0, grain=.06, keep=.5)),
               (union(strip, web), CERAMIC, kit.level(paint, .3, 1.1), dict(gloss=.45, relief=0, keep=.5))]


def buffer():
    """The electro buffer: a heavy steel ring on edge, with a bar across it and a dark lens behind."""
    s = Side(6, 13.6, 22)
    ring = union(torus(9.6 * 6, 1.7 * 6, tuple(s.at(14, 10.8)), axis=2), cut(cyl(11.2 * 6, -3 * 6, 3 * 6, center=tuple(s.at(14, 10.8)[:2]), r=5, axis=2), cyl(8.6 * 6, -30, 30, center=tuple(s.at(14, 10.8)[:2]), r=2, axis=2)), k=2)
    ring = cut(ring, *[torus(11.2 * 6, .4 * 6, tuple(s.at(14, 10.8, z)), axis=2) for z in (-1.2, 1.2)], k=.4)
    lugs = union(s.block(0, 7, 5.4, 15, 2.6, r=1.2), s.block(22.6, 7.4, 26.6, 13.6, 2.2, r=1.0), *[s.block(x, 7.6, x + .6, 14.4, 2.9, r=.2) for x in (1.4, 3.0)], k=.3)
    foot = s.block(8, 20.4, 20, 22, 3.6, r=.6)
    bar = union(s.block(5, 10.7, 23, 12.3, 3.4, r=.6), k=0)
    lens = union(s.ball(14, 10.8, 8.9, 8.9, 2.8), k=0)
    spark = union(*[s.ball(10.8, 7.4, 2.4, 2.2, 1.0, z=k * 2.3) for k in (-1, 1)])
    return s, [(ring, STEEL, kit.level(kit.metal, .25, 1.0), dict(gloss=.65, relief=0, grain=.12)),
               (union(lugs, foot), IRON, kit.level(kit.metal, .1, .9), dict(gloss=.5, relief=0, grain=.12)),
               (bar, SILVER, kit.level(kit.metal, .4, 1.0), dict(gloss=.65, relief=0, grain=.08)),
               (lens, BLACK, kit.level(kit.lacquer, .1, .7), dict(gloss=.85, relief=0, grain=0)),
               (spark, CERAMIC, kit.level(paint, .5, 1.1), dict(gloss=.8, relief=0))]


def interface():
    """The cyberhead interface: a grey case with a big dark screen, a small one under it, and lenses down the side."""
    s = Side(6, 16, 24)
    case = cut(union(s.block(0, 0, 32, 24, 3.6, r=1.0), k=1), *[both(s.block(a, b, c, d, 9, r=.5), lambda p: 2.1 * 6 - np.abs(p[:, 2])) for a, b, c, d in ((9.2, 1.0, 31, 14), (10.8, 16.8, 31, 22.2), (1.6, 2.0, 8.2, 14))],
               *[cyl(3.7 * 6, k * 2.0 * 6 if k > 0 else -40, 40 if k > 0 else -2.0 * 6, center=tuple(s.at(5, 18.6)[:2]), r=2, axis=2) for k in (-1, 1)], k=.4)
    glyphs = drawing(32, 24, lambda rect, pen, k: [pen.ellipse([q * k for q in (15.6, 3, 24, 6.6)], fill=100), pen.ellipse([q * k for q in (17.8, 6.4, 21.6, 10.6)], fill=200),
                                                   pen.ellipse([q * k for q in (15.8, 17.6, 25.4, 20.6)], fill=100), *[rect(11.6, y, 12.8, y + .4, 100) for y in (2.4, 3.8, 5.2, 6.6)], *[rect(27, y, 30, y + .35, 100) for y in (10.6, 11.8, 13)]])
    colours, lay, lies = inks(SCREEN, WAX)

    def shown(p, n, ao, edge):
        x, y, z = s.pixels(p)
        ink = glyphs(x, y) * (np.abs(n[:, 2]) > .8)
        lines = .75 + .25 * np.sin(y * 18)
        return np.where(ink > 150, lay(1, .62 * lines), lay(0, .06 + .66 * (ink > 50) * lines))
    screens = union(s.block(9, .8, 31.2, 14.2, 2.7, r=.3), s.block(10.6, 16.6, 31.2, 22.4, 2.7, r=.3), k=0)
    eye = union(*[s.ball(5, 18.6, 3.5, 3.5, 2.0, z=k * 2.4) for k in (-1, 1)])
    panel = union(s.block(1.4, 1.8, 8.4, 14.2, 2.8, r=.3), *[s.pin(x, y, .55, 3.5) for x, y in ((2.6, 7.8), (4.4, 7.8), (2.6, 10.2), (4.4, 10.2), (6.8, 8.6), (6.8, 11.0), (2.6, 12.6), (4.4, 12.6))], k=0)
    white = union(*[s.ball(6.9, 4.6, 1.5, 1.5, 1.3, z=k * 2.8) for k in (-1, 1)])
    knobs = union(*[s.pin(x, y, .6, 3.6) for x, y in ((6.8, 11.0), (2.6, 7.8))])
    return s, [(case, GREY, kit.level(paint, .25, 1.05), dict(gloss=.45, relief=0, grain=.12, voxel=2.6, keep=.8)),
               (screens, colours, shown, dict(inks=lies, gloss=.8, glow=.3, relief=0, grain=0, voxel=3.4, keep=.9)),
               (panel, IRON, kit.level(kit.metal, .1, .95), dict(gloss=.45, relief=0, grain=.1)),
               (eye, SCREEN, lambda p, n, ao, edge: .10 + .45 * smooth(.2, .8, -n[:, 0] * .5 - n[:, 1] * .6), dict(gloss=.9, glow=.1, relief=0, grain=0)),
               (white, CERAMIC, kit.level(paint, .5, 1.1), dict(gloss=.8, relief=0)),
               (knobs, CYAN, kit.level(paint, .2, .7), dict(gloss=.6, relief=0, keep=.6))]


def electrosynth():
    """A steel sphere with a ring on top, red balls round its middle with bright studs between them, copper below."""
    s = Side(6, 16.5, 32)
    c = s.at(16.5, 18.4)
    upper = both(ellipsoid((12.4 * 6, 13.6 * 6, 12.4 * 6), tuple(c)), s.block(-2, 0, 40, 16.6, 20, r=.3))
    upper = cut(upper, *[place(box((.5 * 6, 40, .8 * 6), r=1), at=tuple(A(c) + [12.0 * 6 * np.sin(a), 0, 12.0 * 6 * np.cos(a)]), ry=np.degrees(a)) for a in np.arange(8) * np.pi / 4 + .02], k=.4)
    lower = both(ellipsoid((12.6 * 6, 13.6 * 6, 12.6 * 6), tuple(c)), s.block(-2, 20.4, 40, 33, 20, r=.3))
    dark = union(cyl(12.3 * 6, s.at(0, 20.8)[1], s.at(0, 16)[1], center=(c[0], 0), r=2, axis=1), k=0)
    ring = union(torus(3.9 * 6, .95 * 6, tuple(s.at(17, 4.6)), axis=2), s.post(16.7, 8.4, 5.6, 3.6, r=.8), k=2)
    round_at = lambda a, far, y: (c[0] + far * 6 * np.sin(a), s.at(0, y)[1], far * 6 * np.cos(a))
    way = np.arange(8) * np.pi / 4 + .30
    balls = union(*[ellipsoid((2.95 * 6,) * 3, round_at(a, 13.2, 18.4)) for a in way])
    studs = union(*[ellipsoid((1.3 * 6,) * 3, round_at(a + np.pi / 8, 12.6, 19)) for a in way])
    sockets = union(*[place(torus(2.9 * 6, .6 * 6, axis=2), at=round_at(a, 12.4, 18.4), ry=np.degrees(a)) for a in way])
    colours, lay, lies = inks(IRON, TRACE)

    def patched(p, n, ao, edge):
        """Copper plates between dark seams, the lowest part dark."""
        x, y, z = s.pixels(p)
        a = np.arctan2(p[:, 0] - c[0], p[:, 2])
        plates = smooth(.06, .12, np.abs((a / (np.pi / 4) + .5) % 1 - .5) * (np.pi / 4)) * smooth(27.8, 27.0, y) * smooth(21, 21.4, y) * (1 - .8 * (np.abs(y - 24.2) < .28))
        coat = kit.level(kit.metal, .1, .95)(p, n, ao, edge)
        return np.where(plates > .5, lay(1, .25 + .8 * coat), lay(0, .55 * coat))
    return s, [(upper, STEEL, kit.level(kit.metal, .1, .85), dict(gloss=.7, relief=0, grain=.1)),
               (lower, colours, patched, dict(inks=lies, gloss=.55, relief=0, grain=.12)),
               (union(dark, sockets), IRON, kit.level(kit.metal, .1, .8), dict(gloss=.45, relief=0, grain=.08)),
               (ring, IRON, kit.level(kit.metal, .2, 1.0), dict(gloss=.55, relief=0, grain=.12)),
               (balls, LAMP, lambda p, n, ao, edge: .40 + .30 * n[:, 1], dict(gloss=.88, glow=.25, relief=0, grain=0)),
               (studs, SILVER, kit.level(kit.metal, .4, 1.0), dict(gloss=.8, relief=0, keep=.5))]


ITEMS = {
    # as in items.py; the fusion pistol's picture is drawn larger in the world than the others
    "magnum": (0, "The magnum pistol", magnum, 1.4, .2, 1024, 0, 6, 0),
    "fusion": (1, "The fusion pistol", fusion, 1.4, .2, 1024, 0, 8, 0),
    "rifle": (2, "The assault rifle", rifle, 1.9, .15, 1024, 0, 6, 0),
    "launcher": (12, "The rocket launcher", launcher, 2.0, .22, 1024, 0, 6, 0),
    "flamethrower": (10, "The flamethrower", flamethrower, 1.8, .22, 1024, 0, 6, 0),
    "cartridges": (3, "Magnum cartridges", cartridges, 2.2, .2, 512, 45, 6, 0),
    "rifle-rounds": (5, "Assault rifle cartridges", rifle_rounds, 2.2, .2, 512, 45, 6, 0),
    "cell": (4, "The fusion pistol's cell", cell, 1.6, .15, 1024, 0, 6, 0),
    "grenades": (6, "Rifle grenades", grenades, 1.5, .2, 512, 0, 6, 0),
    "rockets": (7, "Rockets", rockets, 1.8, .25, 1024, 0, 6, 0),
    "canister": (11, "The flamethrower's canister", canister, 1.8, .22, 1024, 0, 6, 0),
    "ball": ({8: (0, 0), 9: (0, 42)}, "Invisibility and invincibility", ball, 2.2, .25, 1024, 0, 6, 0),
    "infravision": (14, "Infravision", infravision, 1.8, .4, 1024, 0, 6, 0),
    "extravision": (15, "Extravision", extravision, 1.7, .3, 1024, 0, 6, 0),
    "card": (16, "The circuit card", card, 1.6, .2, 1024, 0, 6, 0),
    "pass": (17, "The identity card", key, 1.5, .1, 1024, 0, 6, 0),
    "buffer": (18, "The electro buffer", buffer, 1.6, .3, 1024, 0, 6, 0),
    "interface": (19, "The cyberhead interface", interface, 1.6, .35, 1024, 0, 6, 0),
    "electrosynth": (20, "The electrosynth", electrosynth, 1.8, .2, 1024, 0, 6, 0),
    "alien": (13, "The alien weapon", alien, 2.6, .2, 1024, 0, 6, 0),
}


def make(name):
    sequence, title, shape, voxel, keep, size, yaw, px, fine = ITEMS[name]
    pieces = shape()[1]
    # A small or thin shape can ask for a finer mesh of its own.
    parts = lambda: [Part(f, k, "Item", voxel=how.get("voxel", voxel), keep=how.get("keep", keep), hard=38, flat=True) for k, (f, _, _, how) in enumerate(pieces)]
    materials = [Material(colours, surface, **{a: b for a, b in how.items() if a not in ("voxel", "keep")}) for _, colours, surface, how in pieces]
    # One shape can serve several items, each with its own place: {sequence: (across, up)}
    places = sequence if isinstance(sequence, dict) else {sequence: (0, 0)}
    return Creature("item-" + name, title, 7, RIG, parts, {k: (title, lying(yaw, *at)) for k, at in places.items()}, materials, scale=px / 6, size=size, fineness=fine, first=True)


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if a in ITEMS]
    sys.argv[1:] = [a for a in sys.argv[1:] if a not in ITEMS]
    for name in names or ITEMS:
        make(name).main()
