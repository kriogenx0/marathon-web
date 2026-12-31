"""What the first game's creatures and player shoot, and how it bursts: one small model for each shooter.

python3 shots1.py NAME [...]   builds these, or all without a name
Built like shots.py, whose parts and fire they share. The compiler's bolt is bolt1.py, the juggernaut's missile missile1.py.
"""
import sys

import numpy as np

import kit
from kit import A, Creature, LASTING, Material, chain, smooth, tube
from rig import noise, turn, unit
from sdf import bump, cone, cut, cyl, ellipsoid, loft, place, torus, union
from shots import EMBER, FLAMES, HERE, LILAC, SILVER, STEEL, SUNNY, WHITE, Shot, burning, comet, eased, evenly, fire, fireballs, flying, light, patches, rolling, shell, spark, thrown

PALE = [[(34, 34, 50), (128, 128, 160), (206, 206, 232), (250, 250, 255)]]
YELLOW = [(60, 50, 4), (150, 134, 12), (226, 204, 20), (255, 234, 60)]
TEAL = [(0, 30, 34), (0, 78, 90), (0, 128, 146), (0, 170, 194)]
MINT = [(4, 50, 28), (14, 108, 60), (36, 166, 98), (70, 226, 146)]
# Each wearer's colour beside the yellow.
CHARGES = [[(4, 50, 26), (10, 96, 52), (34, 166, 97), (60, 222, 140)], [(44, 0, 28), (88, 0, 55), (150, 0, 92), (200, 30, 130)],
           [(60, 6, 0), (130, 20, 0), (227, 34, 0), (255, 84, 40)], [(4, 0, 60), (8, 0, 130), (14, 0, 235), (70, 60, 255)]]


def band(r, thick, seed, rough=.5, deep=.6):
    """An uneven ring of fire, for a ball that points along the shot: r to the middle of it, thick from there to its edge."""
    def f(p):
        q = np.hypot(p[:, 0], p[:, 2])
        way = p * A([1, 0, 1]) / np.maximum(q, 1)[:, None]
        at = r * (1 + .16 * rough * (noise(way * 1.3, seed) - .5))
        wide = thick * (1 + rough * (1.5 * (noise(way * 2.1, seed + 1) - .5) + 1.0 * (noise(way * 5.5, seed + 2) - .5)))
        return np.hypot(q - at, p[:, 1] / deep) - wide
    far = r * 1.1 + thick * (1 + rough)
    f.bounds = (A([-far, -thick * 1.6, -far]), A([far, thick * 1.6, far]))
    return f


def across(inner, outer, seed=4, torn=.5):
    """A shade that goes from 0 at the inner edge of a ring to 1 at its outer edge."""
    def f(p, n, ao, edge):
        q = np.hypot(p[:, 0], p[:, 2])
        return (q - inner) / (outer - inner) + torn * (noise(p * (3.2 / (outer - inner)), seed) - .5) + .4 * torn * (noise(p * (9 / (outer - inner)), seed + 1) - .5)
    return f


def husk(r, thick, seed, torn, grain=2.2):
    """A shell of fire that is in shreds; torn: 0 whole, 1 gone."""
    def f(p):
        d = np.linalg.norm(p, axis=1)
        way = p / np.maximum(d, 1)[:, None]
        way = way + .35 * np.stack([noise(way * 1.6, seed + 20 + i) - .5 for i in range(3)], 1)
        left = .62 * noise(way * A([1, 2.2, 1]) * grain, seed) + .38 * noise(way * grain * 2.4, seed + 1) - torn
        shell_ = np.abs(d - r * (1 + .12 * (noise(way * 2, seed + 2) - .5))) - thick * np.clip(left * 5, .25, 1)
        return np.maximum(shell_, -left * r / grain * .8)
    f.bounds = (A([-r * 1.08 - thick] * 3), A([r * 1.08 + thick] * 3))
    return f


def shreds(ramp, low, high):
    """Fire with an edge."""
    return Material(ramp, kit.level(patches, low, high), glow=1, gloss=.2, relief=0)


def fighter():
    """A charge from the staff: a yellow heart in ragged rays of a colour, with a thin tail. It bursts into a yellow ring with a blue rim. A pixel is 6 units."""
    s = Shot()
    comet(s, light([YELLOW] * 4, .25, .55), fire(CHARGES, .05, .65, True), 36, 140, 17, 1.7, spark(CHARGES, .3, .8))
    # From the inner edge to the outer one: yellow, dark green, blue.
    hues = [[(255, 230, 30), (226, 204, 20), (170, 160, 16), (8, 66, 36), (0, 62, 72), (0, 78, 90), (0, 92, 106)]] * 4
    ringed = lambda inner, outer: Material(hues, across(inner, outer), glow=LASTING, gloss=kit.CLOUD)
    s.add("Ball", rolling(78, 4), Material(hues, lambda p, n, ao, edge: .62 - .9 * (n[:, 1] ** 2 - .45) + .7 * (noise(p * .05, 5) - .5), glow=LASTING, gloss=kit.CLOUD), 8, .4, ball=True)
    s.add("BandA", band(72, 52, 3, .35), ringed(20, 124), 8, .4, ball=True)
    s.add("BandB", band(108, 34, 9, .6), ringed(68, 142), 8, .4, ball=True)
    s.add("RingA", band(146, 12, 15, 1.3, 1), Material(hues, across(130, 164, 6, .7), glow=1, gloss=.3, relief=0), 5, .5, ball=True)
    s.add("RingB", band(150, 7.5, 27, 1.5, 1), Material(hues, across(132, 168, 8, .7), glow=1, gloss=.3, relief=0), 4.5, .5, ball=True)
    s.ready()
    shown = lambda name, t, first, last, small: {name: (HERE, small + (1 - small) * (t - first) / (last - first), (0, 0, 1))} if first <= t <= last else {}
    burst = [s.pose(**shown("Ball", t, 0, 2, .75), **shown("BandA", t, 2, 4, .8), **shown("BandB", t, 4, 6, .86), **shown("RingA", t, 6, 10, .88), **shown("RingB", t, 7, 10, .9)) for t in range(11)]
    return "What the first game's fighter shoots from its staff", 9, s, {9: ("shot", flying(s, 6)), 10: ("its burst", burst)}


def hunter():
    """A green ball with a yellow heart that trails off. It bursts into a dark blue ring, ragged outside, with yellow inside. A pixel is 7 units."""
    s = Shot()
    green = [(0, 20, 0), (2, 60, 0), (8, 110, 2), (30, 180, 14)]
    haze, heart = fire([green] * 2, .1, .85, True), light([YELLOW] * 2, .15, .5)
    for i, (q, z) in enumerate(((52, 4), (40, -16), (26, -38))):
        s.add(f"Haze{i}", bump(ellipsoid((q, q, q * 1.05), (0, 0, z)), lambda p, i=i: 14 * (noise(p * .06, 30 + i) - .5)), haze, 6, .3)
    s.add("Core", union(ellipsoid((22, 22, 24), (0, 0, 2)), cone((0, 0, 0), (0, 0, -66), 17, 8), k=12), heart, 4, .3)
    s.add("Seed", union(ellipsoid((11, 11, 12), (0, 0, 2)), *[ellipsoid((q, q, q * 1.5), (0, 0, z)) for z, q in ((-80, 5), (-98, 3.4))]), spark([YELLOW] * 2, .5, .8), 3, .4)
    # From the inner edge to the outer one: yellow (in the second set orange), blue, black.
    hues = [[heart, dim, (48, 56, 20), (0, 48, 56), (0, 60, 70), (0, 32, 38), (0, 9, 11)] for heart, dim in (((176, 158, 20), (120, 104, 8)), ((200, 130, 24), (120, 70, 10)))]
    ringed = lambda inner, outer: Material(hues, across(inner, outer, 14, .6), glow=LASTING, gloss=kit.CLOUD)
    s.add("Ball", rolling(88, 14), Material(hues, lambda p, n, ao, edge: .75 - .8 * (n[:, 1] ** 2 - .35) + .7 * (noise(p * .045, 5) - .5), glow=LASTING, gloss=kit.CLOUD), 9, .4, ball=True)
    s.add("BandA", band(82, 52, 33, .8), ringed(20, 146), 9, .4, ball=True)
    s.add("BandB", union(band(122, 46, 39, .9), chain([(-96, 0, 40), (-10, 0, 10), (90, 0, -50)], [22, 15, 26], 14), k=20), ringed(60, 180), 9, .4, ball=True)
    s.add("BandC", union(band(172, 50, 45, 1.0), chain([(130, 0, -110), (64, 0, -34)], [44, 18], 12), chain([(-120, 0, 120), (-58, 0, 80)], [42, 20], 12), k=24), ringed(104, 236), 10, .4, ball=True)
    s.ready()
    shown = lambda name, t, first, last, small: {name: (HERE, small + (1 - small) * (t - first) / (last - first), (0, 0, 1))} if first <= t <= last else {}
    burst = [s.pose(**shown("Ball", t, 0, 2, .8), **shown("BandA", t, 2, 4, .85), **shown("BandB", t, 4, 6, .85), **shown("BandC", t, 6, 8, .88)) for t in range(9)]
    return "What the first game's hunter shoots", 5, s, {6: ("shot", flying(s, 10, False, 360)), 7: ("its burst", burst)}


def trooper():
    """A black grenade with a light in its nose and a small fire behind. A pixel is 6 units, its middle is at its tail."""
    s = Shot()
    nose = [[(8, 72, 40), (28, 140, 82), (49, 207, 125), (120, 246, 176)], [(54, 0, 34), (100, 0, 62), (149, 0, 92), (214, 50, 150)], [(80, 10, 0), (150, 20, 0), (227, 34, 0), (255, 110, 70)], [(6, 0, 80), (10, 0, 150), (11, 0, 235), (90, 90, 255)]]
    black = [[(4, 4, 5), (34, 34, 38), (84, 86, 98), (150, 152, 172)]] * 4
    body = union(cone((0, 0, 62), (0, 0, 100), 27, 21), cone((0, 0, 62), (0, 0, 40), 27, 19), k=6)
    s.add("Body", cut(body, ellipsoid((15, 15, 15), (0, -3, 116)), k=2), shell(black, .05, .85), 2.6)
    s.more("Body", union(cyl(17, -4, 48, r=3), torus(17, 3.4, (0, 0, 8)), torus(17, 3.4, (0, 0, 24)), *[cyl(28.5, z, z + 5, r=2) for z in (58, 72)]), shell(black, 0, .4), 2.4)
    s.add("Nose", ellipsoid((13.5, 13.5, 14), (0, -3, 114)), spark(nose, .5, 1), 2)
    s.add("Haze", union(ellipsoid((29, 29, 20), (0, 0, -8)), cone((0, 0, -10), (0, 0, -64), 20, 4), k=8), fire([[(120, 0, 0), (200, 0, 4), (255, 20, 10), (255, 90, 20)]] * 4, .5, 1, True), 4)
    s.add("Fire", union(ellipsoid((18, 18, 14), (0, 0, -8)), cone((0, 0, -10), (0, 0, -44), 12, 3), k=6), light([[(180, 160, 10), (240, 220, 20), (255, 230, 120), (255, 220, 180)]] * 4, .6), 2.6)
    s.ready()
    shot = [s.pose(**{n: (turn(roll=9 * t), A([0, 0, 3.0 * (t % 2) if n == "Fire" else 0])) for n in ("Body", "Nose", "Haze", "Fire")}) for t in range(11)]
    return "The first game's trooper's grenade", 26, s, {3: ("grenade", shot)}


def wasp():
    """A lump of venom that drags a thread and loses drops; where it hits it splashes, hangs and runs down. A pixel is 4 units."""
    s = Shot()
    wet = Material([[(46, 22, 12), (92, 48, 28), (150, 77, 46), (206, 122, 86), (250, 172, 136)]] * 3, kit.level(kit.wet, .1, .95), gloss=.72, relief=.35, grain=0)
    lump = lambda p: 9 * (noise(p * .055, 5) - .5) + 5 * (noise(p * .13, 6) - .5)
    body = union(ellipsoid((37, 35, 38)), ellipsoid((29, 25, 40), (5, -5, -34)), cone((0, 0, -20), (-6, 3, -92), 25, 5), k=12)
    s.add("Blob", bump(union(body, tube([(-6, 3, -86), (-3, 7, -108), (-8, 4, -128)], [5, 4, 5.5], 5), k=5), lump), wet, 3, .3)
    s.add("Drops", union(ellipsoid((5, 5, 8), (-6, 5, -152)), *[ellipsoid((r_, r_, r_ * 1.3), tuple(w * [47, 47, 40] + [0, 0, -12])) for w, r_ in zip(evenly(13, 4), [3, 4.6, 3.6, 5, 3, 4, 3.2] * 2)]), wet, 2, .4)
    # The splash lies across the way of the shot, against what it hit.
    r = np.random.RandomState(8)
    arms = []
    for i in range(13):
        a = i * 2 * np.pi / 13 + r.uniform(-.2, .2)
        way, far = A([np.cos(a), np.sin(a), 0]), r.uniform(62, 112)
        arms.append(tube([way * 18, way * far * .6 + r.uniform(-9, 9, 3) * [1, 1, .4], way * far + [0, -5, 0]], [20, 11, 6], 4))
        arms.append(ellipsoid((r.uniform(9, 15), r.uniform(9, 15), 8), way * far))
    s.add("Splat", bump(cut(union(ellipsoid((62, 58, 20)), *arms, k=11), ellipsoid((9, 12, 40), (-20, -28, 0)), ellipsoid((7, 8, 40), (34, 22, 0)), k=4), lump), wet, 3.4, .3, ball=True)
    runs = [tube([(x, 26, 0), (x * 1.04, -10, 3), (x * .96, low, 2)], [w, w * .7, w * .5], 5) for x, low, w in ((-34, -44, 13), (-8, -98, 17), (18, -62, 14), (38, -28, 11))]
    s.add("Hang", bump(union(ellipsoid((50, 30, 17), (0, 28, 0)), *runs, *[ellipsoid((w, w * 1.4, w * .9), (x, low, 3)) for x, low, w in ((-33, -46, 9), (-8, -102, 12), (17, -65, 9.5))], k=10), lump), wet, 3.2, .3, ball=True)
    s.add("Dab", bump(union(ellipsoid((37, 35, 20)), *[ellipsoid((13, 13, 11), (33 * np.cos(a), 33 * np.sin(a), 0)) for a in np.arange(6) * 1.13], k=9), lump), wet, 3.2, .3, ball=True)
    s.lobes("Fly", 14, 13, wet, 6)
    s.wheel("Fly")
    s.ready()
    shot = [s.pose(Blob=(turn(roll=36 * t), HERE), Drops=(turn(roll=-36 * t), A([0, 0, -4.0 * (t % 3)]))) for t in range(11)]
    burst = []
    for t in range(21):
        size = .74 + .26 * smooth(3, 7, t) - .60 * smooth(10, 19, t)
        shown = {"Dab": (HERE, .72 + .14 * t, (0, 1, 0))} if t < 3 else {"Splat": (A([0, -26 * smooth(8, 20, t), 0]), size, (0, 1, 0))} if size > .16 else {}
        if t > 8:
            shown["Hang"] = (A([0, -30 * smooth(9, 20, t), 2]), .35 + .5 * smooth(8, 13, t) - .15 * smooth(15, 20, t), (0, 1, 0))
        fall = .75 * t * t
        if t < 13:
            shown |= {n: (A(at, float) - [0, fall, 0], *rest_) for n, (at, *rest_) in s.fling("Fly", 30 + 15 * t, 1 - .7 * smooth(6, 13, t)).items()}
        burst.append(s.pose(**shown))
    return "The first game's wasp's venom", 27, s, {2: ("venom", shot), 3: ("its splash", burst)}


def rocket():
    """The player's rockets and grenades, dark steel with a pointed nose, and their fire. A pixel is 8 units, their middle is near the tail."""
    s = Shot()
    steel, dark, rim = shell(SILVER, .5, 1, .3), shell(SILVER, 0, .2), shell(SILVER, .7, 1, .3)

    def nose(z0, z1, r):
        """A pointed arch."""
        ring = [(z, r * np.sqrt(max(1 - ((z - z0) / (z1 - z0)) ** 1.9, 0))) for z in np.linspace(z0, z1, 9)]
        return chain([(0, 0, z - q * .35) for z, q in ring], [max(q, 2.5) for _, q in ring], 3)

    def tail(name, r, z, fins):
        """Black grooves, the checkered engine and the glow in it; z is where the body ends."""
        s.more(name, union(cyl(r * .86, 6, z + 4, r=2), *[cyl(r * .98, a, a + 5, r=1.5) for a in np.linspace(34, z - 9, 3)]), dark, 3, fine=STEEL)
        s.more(name, union(cut(cyl(r * .88, -14, 30, r=3), cyl(r * .66, -40, 0)), *[place(cyl(4.5, -13, 27, center=(r * .86, 0), r=2), rz=30 * k) for k in range(12)]), shell(SILVER, .05, .55), 2.8, fine=STEEL)
        if fins:
            s.more(name, union(*[place(loft_fin(r), rz=45 + 90 * k) for k in range(4)]), shell(SILVER, .25, .6), 3, fine=STEEL)
        s.more(name, cyl(r * .68, -9, -4, r=2), spark(SUNNY, .2, .9), 3, fine=STEEL)

    loft_fin = lambda r: chain([(r * .9, 0, 34), (r * 1.38, 0, 6), (r * 1.42, 0, -40)], [4, 5, 4], 2)
    s.add("Rocket", union(nose(232, 328, 47), cyl(47, 96, 240, r=4)), steel, 3.6, fine=STEEL)
    s.more("Rocket", union(cyl(48.5, 66, 98, r=4), *[place(cyl(3, 100, 226, center=(46, 0), r=2), rz=60 * k) for k in range(6)]), rim, 3, fine=STEEL)
    tail("Rocket", 47, 66, True)
    s.add("Grenade", union(nose(86, 166, 40), cyl(40, 66, 92, r=4)), steel, 3.2, fine=STEEL)
    tail("Grenade", 40, 66, False)
    jet = lambda r, back: union(ellipsoid((r, r, r * .7)), cone((0, 0, 0), (0, 0, -back), r * .8, r * .15), k=r * .3)
    s.add("Jet", jet(27, 80), light(SUNNY, .7), 4)
    s.add("Haze", jet(38, 112), light(FLAMES, .45, .75), 5)
    fireballs(s, .72)
    # Explosions: a star of sparks, a yellow heart, and shells of fire that tear.
    sun = [[(170, 20, 0), (226, 56, 0), (255, 120, 6), (255, 176, 20), (255, 220, 50), (255, 240, 110)]]
    r_ = np.random.RandomState(5)
    s.add("Star", bump(union(ellipsoid((215,) * 3), *[cone(w * 150, w * r_.uniform(260, 395), 46, 7) for w in evenly(46, 3)], k=18), lambda p: 30 * (noise(p * .02, 8) - .5)),
          Material(sun, lambda p, n, ao, edge: 1.25 - .0046 * np.maximum(np.linalg.norm(p, axis=1) - 190, 0) + 1.5 * (noise(p * .017, 9) - .5) + .6 * (noise(p * .05, 10) - .5) - .62, glow=1, gloss=.2, relief=0), 24, .4, ball=True)
    s.add("Sun", rolling(262, 51), Material(sun, lambda *a: .12 + burning(262)(*a), glow=LASTING, gloss=kit.CLOUD), 21, .4, ball=True)
    s.add("SunA", rolling(172, 57), Material(sun, lambda *a: .2 + burning(172)(*a), glow=LASTING, gloss=kit.CLOUD), 15, .4, ball=True)
    s.add("Heart", ellipsoid((165,) * 3), light(SUNNY, .3, .7), 15, ball=True)
    s.lobes("Red", 9, 235, fire(EMBER, .05, .72, True), 3)
    s.add("HuskA", husk(290, 13, 61, .52), shreds(EMBER, .2, .85), 11, .5, ball=True)
    s.add("HuskB", husk(540, 26, 71, .50), shreds(EMBER, .1, .8), 28, .35, ball=True)
    s.add("HuskC", husk(665, 24, 81, .60), shreds(EMBER, .05, .65), 28, .35, ball=True)
    # The alien weapon's hits: a small ball that opens into a ring.
    s.add("Hit", ellipsoid((62,) * 3), light(SUNNY, .2, .55), 6, ball=True)
    s.ring("RingA", 98, 11, spark(SUNNY, 0, .5))
    s.ring("RingB", 84, 15, spark(EMBER, .1, .6))
    s.ready()
    turning = lambda t: (turn(roll=90 * t / 10), HERE)
    flies = [s.pose(Rocket=turning(t), Jet=(turn(roll=60 * t), A([0, 0, -8 + 8 * (t % 2)])), Haze=(turn(roll=-40 * t), A([0, 0, -8 - 8 * (t % 2)]))) for t in range(11)]
    bang = []
    for t in range(21):
        shown = {"Star": (HERE, .8 + .05 * t)} if t < 5 else {}
        if 4 <= t < 13:
            shown |= s.fling("Red", 250 + 30 * eased(t - 4, 9), .82 + .18 * smooth(4, 7, t) - .5 * smooth(9, 13, t))
        if 5 <= t < 17:
            shown["Sun"] = (HERE, .9 - .5 * smooth(9, 17, t))
            shown["Heart"] = (HERE, .95 - .75 * smooth(7, 13, t))
        if 7 <= t < 16:
            shown["HuskB"] = (HERE, .86 + .14 * smooth(7, 15, t))
        if t > 13:
            shown["HuskC"] = (HERE, .85 + .15 * smooth(13, 20, t))
        bang.append(s.pose(**shown))
    pop = []
    for t in range(19):
        shown = {"Sun": (HERE, float(np.interp(t, [3, 5, 9, 12, 15, 18], [.86, .96, 1, .84, .6, .42])))} if t > 2 else {"SunA": (HERE, .88 + .06 * t)}
        shown["Heart"] = (HERE, float(np.interp(t, [0, 2, 4, 7], [.8, .95, .7, .3])))
        if t > 5:
            shown["HuskA"] = (HERE, .88 + .12 * smooth(6, 17, t))
        pop.append(s.pose(**shown))
    hit = [s.pose(Hit=(HERE, smooth(3.4, 0, t)), RingA=(HERE, .55 + .45 * t / 5, (0, 0, 1)), RingB=(HERE, .6 + .4 * t / 5, (0, 0, 1))) for t in range(6)]
    return "The first game's rockets, grenades and their fire", 4, s, {0: ("rocket", flies), 1: ("its explosion", bang), 3: ("grenade", [s.pose(Grenade=turning(t)) for t in range(11)]), 9: ("its explosion", pop),
                                                                      5: ("where the alien weapon hits", hit), 6: ("flame of the flamethrower", [s.pose(**thrown(s, t)) for t in range(8)])}


def fusion():
    """The fusion pistol's white stars, which fly to pieces. A pixel is 6 units."""
    s = Shot()
    r_ = np.random.RandomState(3)

    def star(size):
        """A lumpy heart that runs out in long and short points."""
        ways = [*np.eye(3), *-np.eye(3)]
        rays = [cone(HERE, A(w, float) * size * r_.uniform(.94, 1.06), size * .27, size * .012) for w in ways]
        rays += [cone(HERE, w * size * r_.uniform(.46, .66), size * .17, size * .012) for w in evenly(16, 2)]
        return bump(union(ellipsoid((size * .33,) * 3), *rays, k=size * .06), lambda p: size * .09 * (noise(p * 5.5 / size, 3) - .5))

    def pale(size):
        """White in the middle, lilac outside, with dark cracks."""
        return lambda p, n, ao, edge: 1.02 - .85 * smooth(.30, .75, np.linalg.norm(p, axis=1) / size) * smooth(1.0, .7, np.linalg.norm(p, axis=1) / size) + .9 * (noise(p * 7 / size, 6) - .55) - .5 * (1 - ao)
    for name, size in (("Minor", 104), ("Major", 232)):
        s.add(name, star(size), Material(LILAC, kit.level(pale(size), .05, .55), glow=1, gloss=.3, relief=0), size / 36, .3)
        s.add(name + "C", ellipsoid((size * .36,) * 3), light([WHITE], .15, .35), size / 14)
    broken = Material(PALE, lambda p, n, ao, edge: .92 + .75 * (noise(p * .05, 12) - .5) + .10 * n[:, 1] - .8 * (1 - ao), glow=1, gloss=.3, relief=0)

    def thorn(long, fat, bend, seed):
        """A splinter of the star: thick and broken off behind, drawn out to a bent point ahead."""
        line = [(0, -.22 * long, 0), (bend * .10, .12 * long, 0), (bend * .45, .52 * long, 0), (bend, long, 0)]
        return bump(tube(line, (fat * .55, fat, fat * .5, fat * .1)), lambda p: fat * .75 * (noise(p * (1.5 / fat), seed) - .5) * smooth(long * .9, long * .3, p[:, 1]))

    def chunk(size, seed):
        """A ragged piece of its middle."""
        r = np.random.RandomState(seed)
        knobs = [ellipsoid(A([.42, .5, .4]) * size * r.uniform(.8, 1.2), unit(r.normal(size=3)) * size * .55) for _ in range(4)]
        return bump(union(ellipsoid(A([.55, .75, .5]) * size), *knobs, k=size * .08), lambda p: size * .20 * (noise(p * (3 / size), seed) - .5))

    def loft_tail(long):
        """The glow it leaves behind."""
        return bump(cone((0, -long * .95, 0), (0, long * .1, 0), 4, 13), lambda p: 6 * (noise(p * .06, 9) - .5))
    # The points shoot away on all sides, no two alike: long and short, straight and bent, each with a streak of light behind it.
    count = 11
    round_ = (np.arange(count) + r_.uniform(-.3, .3, count)) * 2 * np.pi / count + .5
    points = [unit([np.cos(a), np.sin(a), z]) for a, z in zip(round_, np.tile((.15, -.7, .35, -.3, -.9, .05, -.5), 2))]
    s.ways = {"Tip": A(points)}
    longs = (100, 58, 78, 50, 88, 66, 108, 54, 74, 94, 46)
    speed = (1.0, 1.3, .86, 1.4, 1.1, .92, 1.15, 1.4, 1.0, .85, 1.5)
    for i, long in enumerate(longs):
        s.add(f"Tip{i:02}", thorn(long, 10 + long * .10, (-1) ** i * long * (.10 + .2 * (i * .618 % 1)), 40 + i), broken, 2.4, .35, ball=True)
        s.add(f"Tail{i:02}", loft_tail(long), fire(PALE, .7, 1.0), 3.0, .3, ball=True)
    s.ways |= {"Lump": A([unit(w) for w in ((-1, .35, -.3), (.9, .1, .3), (.15, 1, -.5), (-.3, -1, .2), (.5, -.7, -.8))])}
    for i, size in enumerate((50, 45, 28, 25, 22)):
        s.add(f"Lump{i:02}", chunk(size, 60 + i), broken, 2.8, .3, ball=True)
    s.streaks("Dust", 14, 24, 4.5, spark(LILAC, .4, .8), 7)
    s.add("Star", star(140), Material(LILAC, kit.level(pale(140), .05, .55), glow=1, gloss=.3, relief=0), 5, .2, ball=True)
    s.ready()

    def fly(n, ticks):
        return [s.pose(**{n: (turn(20 * np.sin(2 * np.pi * t / ticks), 25 * np.sin(2 * np.pi * t / ticks + 1), 90 * t / ticks), HERE), n + "C": (np.eye(3), HERE)}) for t in range(ticks + 1)]

    def burst(end, wide, some):
        """It flies to pieces: the points shoot outward, fast at first, and burn away as they go."""
        out = []
        for t in range(end + 1):
            shown = {}
            for i in range(0, len(points), some):
                far = wide * (62 + 100 * speed[i] * (1 - (1 - t / end) ** 1.6))
                left = 1 - .95 * smooth(end * .45, end * (.8 + .2 * (i * .382 % 1)), t)
                shown[f"Tip{i:02}"] = (points[i] * far, left, points[i])
                shown[f"Tail{i:02}"] = (points[i] * far, left * smooth(0, 2, t) * smooth(end * .9, end * .5, t), points[i])
            shown |= s.fling("Lump", wide * (18 + 46 * eased(t, end)), 1 - .95 * smooth(end * .3, end * .9, t))
            out.append(s.pose(**shown, **s.fling("Dust", wide * (70 + 115 * eased(t, end)), 1 if t < end * .75 else 0)))
        return out
    trail = [s.pose(Star=(HERE, 1 - .75 * smooth(0, 8, t), (0, 0, 1))) for t in range(10)]
    return "The first game's fusion pistol's shots", 1, s, {17: ("small shot", fly("Minor", 4)), 21: ("charged shot", fly("Major", 12)), 22: ("burst of the small shot", burst(12, 1, 2)), 23: ("burst of the charged shot", burst(12, 1.35, 1)), 24: ("trail of the charged shot", trail)}


SHOTS = {f"shot-{f.__name__}": f for f in (fighter, hunter, trooper, wasp, rocket, fusion)}


def make(name):
    title, collection, s, sequences = SHOTS[name]()
    return Creature(name, title, collection, s.rig, s.parts, sequences, s.materials, size=512, first=True, varied=s.varied)


if __name__ == "__main__":
    names = [n for n in sys.argv[1:] if n in SHOTS]
    sys.argv = [sys.argv[0]] + [a for a in sys.argv[1:] if a not in SHOTS]
    for name in names or SHOTS:
        make(name).main()
