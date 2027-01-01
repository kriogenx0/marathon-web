"""What enemies and the player shoot, and how it bursts: one small model for each shooter.

python3 shots.py NAME [...]   builds these, or all without a name
They fly along z. A sequence has one pose for each tick, so that everything moves smoothly.
"""
import sys

import numpy as np

import kit
from kit import A, AWAY, Creature, LASTING, Material, chain, smooth, swell, twins
from bolt import net
from rig import Part, Skeleton, noise, turn, unit
from sdf import _bounds, bump, cone, cut, cyl, ellipsoid, loft, torus, union
from kit import tube
from smoke import billow

HERE = A([0, 0, 0], float)


def evenly(n, seed=0):
    """n directions, spread evenly."""
    at = np.arange(n) + .5
    up, way = 1 - 2 * at / n, np.pi * (1 + 5 ** .5) * at + seed
    return np.stack([np.cos(way) * np.sqrt(1 - up ** 2), up, np.sin(way) * np.sqrt(1 - up ** 2)], 1)


# ---- surfaces ----

def shimmer(p, n, ao, edge):
    return .75 + .6 * (noise(p * .05, 4) - .5)


def patches(p, n, ao, edge):
    """Fire: bright patches in dark red."""
    return .55 + 1.3 * (noise(p * .016, 6) - .5) + .4 * (noise(p * .05, 7) - .5)


def paint(p, n, ao, edge):
    """Lacquered metal with worn edges."""
    return (.62 + .14 * (noise(p * .03, 1) - .5) + .3 * np.clip(edge - .45, 0, 1)) * (.15 + .85 * ao ** 1.4)


FLAMES = [[(20, 0, 0), (120, 6, 0), (230, 40, 0), (255, 140, 10), (255, 226, 60)]]
FLAME = [[(255, 92, 6)] * 2]  # its hue: the shader makes it paler where it is hot, and redder at the edge
EMBER = [[(12, 0, 0), (70, 2, 0), (150, 14, 0), (240, 90, 6), (255, 170, 20)]]
SUNNY = [[(200, 60, 0), (255, 130, 10), (255, 200, 60), (255, 245, 150)]]
LILAC = [[(40, 40, 70), (104, 104, 160), (170, 170, 226), (238, 238, 255)]]
AQUA = [[(8, 54, 54), (34, 142, 136), (104, 214, 202), (228, 255, 248)]]  # the sprites are lilac; Alex asked for a greener blast, like the flash at the muzzle
SILVER = [[(8, 8, 10), (60, 60, 64), (150, 150, 154), (235, 235, 238)]]
SCARLET = [[(16, 0, 0), (80, 0, 0), (165, 8, 6), (230, 60, 40)]]
WHITE = [(40, 40, 40), (150, 150, 150), (236, 236, 230), (255, 255, 252)]


def light(ramp, low=.6, high=1.0):
    """A soft ball of light."""
    return Material(ramp, kit.level(shimmer, low, high), glow=1, gloss=kit.GLASS, relief=0)


def spark(ramp, low=.6, high=1.0):
    """What glows with a clear edge."""
    return Material(ramp, kit.level(shimmer, low, high), glow=1, gloss=.3, relief=0)


def fire(ramp, low=.1, high=1.0, lasting=False):
    return Material(ramp, kit.level(patches, low, high), glow=LASTING if lasting else 1, gloss=kit.CLOUD)


def shell(ramp, low=.05, high=.9, gloss=.6):
    return Material(ramp, kit.level(paint, low, high), gloss=gloss, relief=0, grain=.1)


# ---- parts and poses ----

class Shot:
    """Collects bones and parts, and makes the poses."""

    def __init__(self):
        self.bones, self.solid, self.clear, self.materials, self.ways = [], [], [], [], {}
        self.varied = ()  # sequences of balls that many of fly at once: the game turns and sizes each differently

    def material(self, m):
        if m not in self.materials:
            self.materials.append(m)
        return self.materials.index(m)

    def add(self, name, shape, m, voxel, keep=.3, ball=False, hard=0, fine=1):
        """ball: it can be sized (kit.swell) and is thinnest across the way it points."""
        clear = m.gloss in (kit.GLASS, kit.CLOUD)
        self.bones += [name, name + "2"] if ball else [name]
        part = Part(shape, self.material(m), twins(name) if ball else name, voxel=voxel, keep=keep, scene=not clear, hard=hard, fine=fine)
        (self.clear if clear else self.solid).append(part)

    def more(self, name, shape, m, voxel, keep=.3, hard=0, fine=1):
        """Another piece on a bone that is there already."""
        self.solid.append(Part(shape, self.material(m), name, voxel=voxel, keep=keep, hard=hard, fine=fine))

    def ready(self):
        assert len(set(self.bones)) == len(self.bones), "a twin has the name of another bone"
        self.rig = Skeleton({n: (None, (0, 0, 0)) for n in self.bones})
        self.parts = lambda: self.solid + self.clear

    def pose(self, **shown):
        """bone=(turn, place) or, for a ball, bone=(place, size) or (place, size, way)."""
        w = {n: AWAY for n in self.rig.names}
        for name, how in shown.items():
            if name + "2" in w:
                at, size, *way = how
                if size > .4:
                    swell(w, name, name + "2", A(at, float), way[0] if way else (0, 1, 0), min(size, 1))
            elif how is not None:
                w[name] = (how[0], A(how[1], float))
        return w

    def lobes(self, prefix, n, size, m, seed):
        """Puffs of fire or smoke that fly apart."""
        self.ways = self.ways | {prefix: evenly(n, seed)}
        for i in range(n):
            self.add(f"{prefix}{i:02}", billow(size, 4, seed + i), m, size / 9, .22, ball=True)

    def wheel(self, *prefixes):
        """They fly apart as a ring across the way of the shot, as whoever is shot at sees it."""
        for prefix in prefixes:
            n = len(self.ways[prefix])
            a = np.arange(n) * 2 * np.pi / n
            self.ways[prefix] = np.stack([np.cos(a), np.sin(a), .16 * np.cos(np.arange(n) * 2.4)], 1)

    def ring(self, name, r, thick, m):
        """A thin ring of light across the way of the shot; its size goes from 0 to 1."""
        self.add(name, bump(torus(r, thick, axis=1), lambda p: thick * .9 * (noise(p * (5 / r) + 3, 3) - .5)), m, thick / 1.8, .5, ball=True)

    def fling(self, prefix, out, size=1.0, fall=0.0, spin=0.0):
        """The puffs, or sparks, of a prefix, each this far from the middle."""
        shown = {}
        for i, way in enumerate(self.ways[prefix]):
            far = out * (.86 + .28 * (i * .618 % 1))
            at = way * far - A([0, fall, 0])
            shown[f"{prefix}{i:02}"] = (at, size) if f"{prefix}{i:02}2" in self.rig.names else (turn(spin * (i + 1), spin * 2, 0), at) if size > .03 else None
        return shown

    def streaks(self, prefix, n, long, thick, m, seed):
        """Sparks: drops drawn out along the way they fly."""
        ways = evenly(n, seed)
        self.shards(prefix, n, lambda i: cone(ways[i] * -long * (.6 + .8 * (i * .382 % 1)), ways[i] * thick, thick * .2, thick * (.6 + .5 * (i * .618 % 1))), m, seed, thick / 2.6)

    def shards(self, prefix, n, shape, m, seed, voxel=2.5):
        self.ways = self.ways | {prefix: evenly(n, seed)}
        for i in range(n):
            self.add(f"{prefix}{i:02}", shape(i), m, voxel, .3)


def eased(t, end):
    """How far something thrown is, 0 to 1: fast at first."""
    return 1 - (1 - t / end) ** 2


def comet(s, core, haze, r, tail, spikes=0, long=1.6, spike=None, white=None):
    """A ball of light in a flame that streams back from it, and rays that flicker."""
    s.add("Seed", ellipsoid((r * (.42 if white else .3),) * 3, (0, 0, r * (1.0 if white else .1))), white or spark(core.ramp, .9), r / 12, .5)
    for i, (at, size) in enumerate(((-.06, 1.22), (-.42, .9), (-.75, .55))):
        s.add(f"Haze{i}", bump(ellipsoid((r * size, r * size, r * size + tail * (.02 + .16 * i)), (0, 0, tail * at)), lambda p, i=i: r * .5 * (noise(p * (2.2 / r), 30 + i) - .5)), haze, r / 7, .3)
    s.add("Core", union(ellipsoid((r * .9, r * .9, r)), cone((0, 0, 0), (0, 0, -tail * .7), r * .62, r * .12), k=r * .5), core, r / 9, .3)
    if spikes:
        for half in (0, 1):  # two sets, seen in turn
            ways = [unit(w * [1, 1, .7] - [0, 0, .25]) for w in evenly(spikes, 2 + 3 * half)]
            s.add("Rays" + "AB"[half], union(*[cone(w * r * .5, w * r * (long * (.7 + .6 * (i * .618 % 1))), r * .10, r * .03) for i, w in enumerate(ways)]), spike or haze, r / 18, .3)


def flying(s, ticks, spikes=True, turnful=90):
    out = []
    for t in range(ticks + 1):
        r = turn(roll=turnful * t / ticks)
        shown = {n: (r, HERE) for n in ("Seed", "Core")} | {f"Haze{i}": (turn(roll=(-1) ** i * turnful * t / ticks), HERE) for i in range(3)}
        if spikes:
            shown["RaysA" if t % 4 < 2 else "RaysB"] = (r, HERE)
        out.append(s.pose(**shown))
    return out


# ---- the shots ----

def fighter():
    """A charge from the staff: yellow, in sparks of the wearer's colour."""
    s = Shot()
    comet(s, light(5, .75), fire(4, .45, 1, True), 42, 130, 17, 1.75, spark(4, .6, 1))
    s.lobes("Puff", 13, 58, fire(4, .4, 1, True), 3)
    s.lobes("Fire", 9, 46, fire(5, .5, 1, True), 8)
    s.streaks("Spark", 16, 26, 5, spark(5, .7, 1), 5)
    s.wheel("Puff", "Fire")
    s.add("Flash", ellipsoid((95,) * 3), light(5, .7), 8, ball=True)
    s.ready()
    burst = [s.pose(Flash=(HERE, .9 * smooth(7, 1, t)), **s.fling("Puff", 28 + 105 * eased(t, 10), .8 + .2 * smooth(0, 4, t) - .4 * smooth(6, 10, t)),
                    **s.fling("Fire", 18 + 92 * eased(t, 10), 1 - .5 * smooth(5, 10, t)), **s.fling("Spark", 30 + 145 * eased(t, 10))) for t in range(11)]
    return "What a fighter's staff shoots", 9, s, {9: ("shot", flying(s, 6)), 10: ("its burst", burst)}


def hunter():
    """A green ball with a yellow heart."""
    s = Shot()
    comet(s, light(3, .7), fire(4, .45, 1, True), 38, 100)
    s.lobes("Smk", 13, 76, Material([[(0, 0, 0), (52, 54, 52), (130, 136, 130)]] * 4, kit.level(patches, .3, .95), glow=LASTING, gloss=kit.CLOUD), 5)
    s.lobes("Fire", 8, 40, fire(3, .3, .9, True), 9)
    s.wheel("Smk", "Fire")
    s.add("Flash", ellipsoid((80,) * 3), light(3, .7), 7, ball=True)
    s.ready()
    burst = [s.pose(Flash=(HERE, smooth(5, 0, t)), **s.fling("Smk", 40 + 135 * eased(t, 8), 1 - .4 * smooth(5, 8, t)), **s.fling("Fire", 20 + 115 * eased(t, 8), 1 - .4 * smooth(4, 8, t))) for t in range(9)]
    return "What a hunter shoots", 5, s, {5: ("shot", flying(s, 10, False, 360)), 4: ("its burst", burst)}


def hummer():
    """A small, hot drop of light."""
    s = Shot()
    comet(s, light(4, .85), fire(4, .5, 1, True), 30, 70, white=spark([WHITE] * 5, .8))
    s.streaks("Spark", 22, 14, 4.6, spark(4, .65, 1), 4)
    s.add("Flash", ellipsoid((52,) * 3), light(4, .8), 5, ball=True)
    s.ready()
    burst = [s.pose(Flash=(HERE, smooth(6, 0, t)), **s.fling("Spark", 14 + 86 * eased(t, 15), t < 9, fall=.12 * t * t)) for t in range(16)]
    for t in range(9, 16):  # they go out one after the other
        kept = s.fling("Spark", 14 + 86 * eased(t, 15), 1, fall=.12 * t * t)
        burst[t] = s.pose(**{k: v for i, (k, v) in enumerate(kept.items()) if i * 7 % 22 > (t - 8) * 2.9})
    return "What a hummer shoots", 15, s, {5: ("shot", flying(s, 4, False, 180)), 6: ("its burst", burst)}


def defender():
    """A whirl of green light that rolls forward on its edge."""
    s = Shot()
    arms = []
    for k in range(5):
        a = np.radians(72 * k)
        reach = 1.3 if k == 0 else 1
        points = [A([0, np.sin(a - b) * q, np.cos(a - b) * q]) for q, b in ((30 + 88 * i / 9 * (1 + (reach - 1) * i / 9), 1.9 * (i / 9) ** 1.25) for i in range(10))]
        arms.append(chain(points, list(np.interp(np.arange(10), [0, 4, 7, 9], [18, 16, 10, 2.5])), k=6))
    flat = lambda f: _pressed(f, .55)
    s.add("Whirl", flat(union(ellipsoid((52, 48, 48)), *arms, k=12)), Material(3, swirled, glow=.6, gloss=.4, relief=0), 4, .35)
    s.lobes("Puff", 34, 56, fire(3, .05, .8, True), 4)
    s.wheel("Puff")
    s.streaks("Spark", 26, 26, 4.5, spark(3, .3, .8), 6)
    s.add("Flash", ellipsoid((95,) * 3), light(3, .4, .75), 9, ball=True)
    s.ready()
    spin = lambda a: turn(pitch=a)
    shot = [s.pose(Whirl=(spin(72 * t / 3), HERE)) for t in range(4)]
    burst = [s.pose(Flash=(HERE, smooth(6, 0, t)), **s.fling("Puff", 40 + 215 * eased(t, 15), 1 - .55 * smooth(8, 15, t)), **s.fling("Spark", 40 + 235 * eased(t, 15))) for t in range(16)]
    return "What a defender shoots", 10, s, {4: ("shot", shot), 5: ("its burst", burst)}


def swirled(p, n, ao, edge):
    """Bright along the middle of the arms, dark between them."""
    return .16 + .45 * np.abs(n[:, 0]) ** 4 * smooth(.3, .9, ao) + .2 * (noise(p * .07, 5) - .5)


def _pressed(f, share):
    """Flat across x."""
    g = lambda p: f(p * A([1 / share, 1, 1]).astype(p.dtype)) * share
    low, high = _bounds(f)
    g.bounds = low * A([share, 1, 1]), high * A([share, 1, 1])
    return g


def yeti():
    """A lump of rock, or in the lava levels a lump of fire."""
    s = Shot()
    comet(s, light(4, .75), fire(1, .5, 1, True), 47, 150)
    rock = lambda size, seed: bump(ellipsoid((size, size * .92, size)), lambda p: size * .45 * (noise(p * (2.4 / size), seed) - .5) + size * .16 * (noise(p * (6 / size), seed + 1) - .5))
    stone = Material(2, kit.level(lambda p, n, ao, edge: (.52 + .7 * (noise(p * .06, 3) - .5) + .3 * (edge - .5)) * (.3 + .7 * ao), .05, 1), gloss=.2)
    s.add("Rock", rock(82, 5), stone, 5, .35)
    s.shards("Chip", 14, lambda i: rock(11 + 5 * (i % 4), 20 + i), stone, 3)
    s.streaks("Spark", 20, 13, 6, spark((1, 4), .6, 1), 8)
    s.add("Flash", ellipsoid((85,) * 3), light(4, .7), 8, ball=True)
    s.ready()
    shot = flying(s, 8, False, 360)
    out = lambda t: 24 + 90 * eased(t, 20)
    embers = [s.pose(Flash=(HERE, smooth(7, 0, t)), **{k: v for i, (k, v) in enumerate(s.fling("Spark", out(t), 1, fall=.1 * t * t).items()) if i * 7 % 20 > (t - 8) * 1.7}) for t in range(21)]
    chips = [s.pose(**{k: v for i, (k, v) in enumerate(s.fling("Chip", out(t), 1, fall=.22 * t * t, spin=11 * t).items()) if i * 5 % 14 > (t - 10) * 1.4}) for t in range(21)]
    return "What a yeti throws", 11, s, {6: ("lava", shot), 7: ("its burst", embers), 10: ("rock", [s.pose(Rock=(turn(36 * t, 0, 12 * np.sin(t * .628)), HERE)) for t in range(11)]), 11: ("its burst", chips)}


def trooper():
    """A white grenade that rides on a yellow flame."""
    s = Shot()
    s.add("Body", union(ellipsoid((31, 31, 48), (0, 0, 98)), cone((0, 0, 95), (0, 0, 66), 30, 25), k=8), shell(0, .55, 1), 3)
    s.more("Body", union(cone((0, 0, 66), (0, 0, 20), 12, 14), cyl(38, -18, 22, r=5), cyl(31, -28, -10, r=4), torus(38, 3, (0, 0, 12)), torus(38, 3, (0, 0, -8))), shell(0, .02, .42), 3)
    s.add("Haze", union(ellipsoid((48, 48, 40), (0, 0, -36)), cone((0, 0, -40), (0, 0, -138), 34, 8), k=14), fire(7, .4, 1, True), 6)
    s.add("Fire", union(ellipsoid((36, 36, 32), (0, 0, -34)), cone((0, 0, -36), (0, 0, -118), 24, 5), k=10), light(6, .75), 4)
    for half in (0, 1):
        s.add("Rays" + "AB"[half], union(*[cone(A([0, 0, -30]) + w * 28, A([0, 0, -34]) + w * (52 + 22 * (i * .618 % 1)), 4.5, 1) for i, w in enumerate(evenly(11, 1 + 4 * half) * [1, 1, .7])]), spark(7, .55, 1), 2.4)
    s.ready()
    shot = []
    for t in range(7):
        r = turn(roll=90 * t / 6)
        shot.append(s.pose(Body=(r, HERE), Fire=(r, A([0, 0, 5 * (t % 2)])), Haze=(r, HERE), **{"RaysA" if t % 4 < 2 else "RaysB": (r, HERE)}))
    return "A trooper's grenade", 8, s, {5: ("grenade", shot)}


def juggernaut():
    """The juggernaut's missile: a long steel spindle with four fins and a red glow."""
    s = Shot()
    outline = [(-10, 60), (40, 94), (130, 122), (250, 126), (370, 112), (500, 80), (640, 48), (760, 22), (812, 5)]
    body = loft([(z, r, -r, r) for z, r in outline], r=2)
    rings = union(*[torus(r, 5, (0, 0, z)) for z, r in ((90, 109), (150, 122), (210, 124), (270, 124), (330, 117), (390, 107))])
    mouth = cyl(46, -40, 30, r=3)
    s.add("Body", cut(union(body, rings, k=4), mouth, k=4), shell(1, .05, .95, .7), 9, .25)
    fins = []
    for k in range(4):
        blade = _outline([(20, 60), (60, 150), (170, 150), (330, 92), (330, 60)], 7)
        fins.append(place_roll(blade, 90 * k))
    s.more("Body", union(*fins), shell(1, .02, .6, .6), 6, .3)
    s.more("Body", union(*[torus(r, 3.5, (0, 0, z)) for z, r in ((66, 101),)]), Material(2, kit.level(shimmer, .5, .85), glow=.6, gloss=.5, relief=0), 6, .25)
    vents = [ellipsoid((13, 26, 22), (x, -44, z)) for z, x in ((120, 114), (190, 119), (260, 118), (330, 110))]
    s.more("Body", union(*vents, *[ellipsoid((13, 26, 22), (-x, -44, z)) for z, x in ((120, 114), (190, 119), (260, 118), (330, 110))]), Material(2, kit.level(shimmer, .35, .7), glow=.35, gloss=.6, relief=0), 4, .4)
    s.more("Body", cut(ellipsoid((46, 30, 170), (0, -108, 200)), ellipsoid((60, 40, 60), (0, -60, 20))), shell(2, .1, .6, .7), 6, .3)
    s.add("Fire", union(ellipsoid((46, 46, 40), (0, 0, 0)), cone((0, 0, 0), (0, 0, -60), 40, 18), k=12), light(FLAMES * 2, .6, .95), 7)
    s.ready()
    shot = [s.pose(Body=(np.eye(3), HERE), Fire=(turn(roll=45 * t), A([0, 0, 14 * (t % 2)]))) for t in range(11)]
    return "A juggernaut's missile", 2, s, {4: ("missile", shot)}


def _outline(points, thick):
    """A plate in the plane of z and y, x across: points are (z, y), going round."""
    q = A(points, float)
    g = lambda p: np.maximum(_poly(q)(p), np.abs(p[:, 0]) - thick)
    g.bounds = (A([-thick - 2, q[:, 1].min() - 2, q[:, 0].min() - 2]), A([thick + 2, q[:, 1].max() + 2, q[:, 0].max() + 2]))
    return g


def _poly(q):
    """The signed distance to a polygon in the plane of z and y."""
    def f(p):
        x = p[:, [2, 1]]
        far, inside = np.full(len(x), 1e9), np.zeros(len(x), bool)
        for a, b in zip(q, np.roll(q, -1, 0)):
            e, w = b - a, x - a
            far = np.minimum(far, np.linalg.norm(w - np.clip(w @ e / (e @ e), 0, 1)[:, None] * e, axis=1))
            crosses = (a[1] > x[:, 1]) != (b[1] > x[:, 1])
            with np.errstate(divide="ignore", invalid="ignore"):
                inside ^= crosses & (x[:, 0] < e[0] * (x[:, 1] - a[1]) / (e[1] if e[1] else 1e-9) + a[0])
        return np.where(inside, -far, far)
    return f


def place_roll(f, roll):
    r = turn(roll=roll)
    g = lambda p: f(p @ r.astype(p.dtype))
    corners = A([[f.bounds[i][0], f.bounds[j][1], f.bounds[k][2]] for i in (0, 1) for j in (0, 1) for k in (0, 1)]) @ r.T
    g.bounds = (corners.min(0) - 1, corners.max(0) + 1)
    return g


def marbled(p, n, ao, edge):
    """Steel with black waves in it."""
    q = p + 26 * np.stack([noise(p * .03, 40 + i) - .5 for i in range(3)], 1)
    wave = .5 + .5 * np.sin(q @ A([.28, .19, .13]) + 3 * noise(p * .02, 44))
    return (.10 + .85 * smooth(.25, .7, wave) * (.55 + .6 * noise(p * .05, 45))) * smooth(.1, .7, ao)


def cyborg():
    """A steel ball that rolls and bounces, with a red eye on every side."""
    s = Shot()
    ways = [A(w, float) for w in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    ball = ellipsoid((70,) * 3)

    def grooved(p):
        q = np.sort(np.abs(p) / np.maximum(np.linalg.norm(p, axis=1), 1)[:, None], axis=1)
        seam = smooth(.05, .015, q[:, 2] - q[:, 1])  # where two sides meet
        return -5 * seam - 2.5 * smooth(.10, .05, np.abs(np.sqrt(np.maximum(1 - q[:, 2] ** 2, 0)) - .52))
    s.add("Ball", cut(bump(ball, grooved), *[ellipsoid((22,) * 3, tuple(w * 72)) for w in ways], k=3), Material(4, marbled, gloss=.75, relief=0, grain=.05), 3, .45)
    s.more("Ball", union(*[ellipsoid((21,) * 3, tuple(w * 52)) for w in ways]), Material(7, kit.level(shimmer, .5, .95), glow=.5, gloss=.8, relief=0), 3)
    s.ready()
    return "What a cyborg throws", 31, s, {6: ("ball", [s.pose(Ball=(turn(pitch=90 * t / 9), HERE)) for t in range(10)])}


FIREBALLS = (("BallA", 112), ("BallB", 155), ("BallC", 212), ("BallD", 292), ("BallE", 410))


def rolling(r, seed):
    """A round ball of fire with shallow, billowing swellings."""
    return bump(ellipsoid((r,) * 3), lambda p: r * (.24 * (noise(p * 2.4 / r, seed) - .5) + .10 * (noise(p * 6 / r, seed + 1) - .5)))


def burning(r, warm=0.0):
    """Fire that rolls over itself: hot above, darker and torn below."""
    def f(p, n, ao, edge):
        q = p / r
        q = q + .55 * np.stack([noise(q * 1.7, 70 + i) - .5 for i in range(3)], 1)
        v = .40 + warm + .42 * q[:, 1] + .95 * (noise(q * 2.0, 6) - .5) + .42 * (noise(q * 5, 7) - .5) + .16 * (noise(q * 11, 8) - .5)
        return np.clip(v, 0, 1)
    return f


def thrown(s, t):
    """The flame t ticks after it left the barrel: it swells to its full size."""
    r = float(np.interp(t, [0, 1, 2, 3, 4, 5, 6, 7], [84, 108, 150, 200, 256, 318, 372, 408]))
    return {name: (HERE, min(r / full, 1.0), unit([0, 0, 1])) for name, full in FIREBALLS if .7 < r / full < 2}


def flame(r, seed):
    """A ball that a flame's tongues rise from: the shader tears them out of its taller top."""
    return bump(union(ellipsoid((r * .88,) * 3, (0, -r * .12, 0)), ellipsoid((r * .56, r * .85, r * .56), (0, r * .3, 0)), k=r * .4),
                lambda p: r * (.26 * (noise(p * 2.2 / r, seed) - .5) + .08 * (noise(p * 6 / r, seed + 1) - .5)))


def fireballs(s, kept=.8):
    """The thrown flame: round balls, one growing into the next. The game turns each in its
    own way and draws the flames on them (varied, in lit_model.frag), of the skin's hue.
    kept: share of their triangles."""
    for name, r in FIREBALLS:
        s.add(name, flame(r, r), Material(FLAME, lambda p, n, ao, edge: np.full(len(p), .5), glow=LASTING, gloss=kit.CLOUD, relief=0), r / 15, kept, ball=True, fine=.35)
    s.varied = (6,)


STEEL = 4  # a rocket is small beside its fire, and is looked at from close by: its share of the skin


def rocket():
    """The player's rockets and grenades, the juggernaut's rockets, and their fire."""
    s = Shot()
    red, steel, dark = shell(SCARLET, .1, .9), shell(SILVER, .3, 1, .7), shell(SILVER, 0, .25)
    s.add("Rocket", union(ellipsoid((36, 36, 74), (0, 0, 306)), cyl(35, 268, 308, r=3)), red, 4, fine=STEEL)
    s.more("Rocket", union(cyl(35, 146, 262, r=3), cyl(33, 40, 130, r=3)), steel, 4, fine=STEEL)
    s.more("Rocket", union(cyl(28, 30, 275, r=2), cyl(24, 2, 40, r=3)), dark, 4, fine=STEEL)
    s.more("Rocket", union(cyl(36.5, 122, 148, r=3), *[place_roll(_outline([(150, 28), (112, 62), (24, 66), (8, 56), (40, 28)], 4), 45 + 90 * k) for k in range(4)]), red, 3, fine=STEEL)
    s.add("Grenade", union(ellipsoid((40, 40, 46), (0, 0, 118)), cyl(40, 78, 120, r=2), cyl(36, 58, 82, r=3)), shell(SILVER, .1, .75, .7), 3.4, fine=STEEL)
    s.more("Grenade", union(*[cyl(39, z, z + 9, r=3) for z in (2, 17, 32, 47)]), shell(SILVER, 0, .45, .7), 3, fine=STEEL)
    s.more("Grenade", cyl(34, 6, 60, r=3), dark, 3.4, fine=STEEL)
    s.more("Grenade", cyl(26, -4, 8, r=3), spark(SUNNY, .2, .6), 3, fine=STEEL)
    jet = lambda r, back: union(ellipsoid((r, r, r)), cone((0, 0, 0), (0, 0, -back), r * .8, r * .15), k=r * .3)
    s.add("Jet", jet(27, 95), light(SUNNY, .7), 4)
    s.add("Haze", jet(40, 125), light(FLAMES, .45, .75), 5)
    s.lobes("Big", 9, 250, fire(FLAMES, .25, 1, True), 3)
    s.lobes("Mid", 6, 150, fire(FLAMES, .3, 1, True), 13)
    s.lobes("Dim", 4, 160, fire(EMBER, .15, .85, True), 23)
    fireballs(s)
    s.add("Flash", ellipsoid((330,) * 3), light(SUNNY, .7), 26, ball=True)
    s.add("Pop", ellipsoid((170,) * 3), light(SUNNY, .7), 14, ball=True)
    s.ready()
    turning = lambda t: (turn(roll=90 * t / 10), HERE)
    flies = [s.pose(Rocket=turning(t), Jet=(turn(roll=60 * t), A([0, 0, 8 * (t % 2)])), Haze=(turn(roll=-40 * t), A([0, 0, -8 * (t % 2)]))) for t in range(11)]
    blast = [s.pose(Flash=(HERE, 1.05 * smooth(9, 1, t)), **s.fling("Big", 130 + 400 * eased(t, 20), .75 + .25 * smooth(0, 6, t) - .55 * smooth(11, 20, t)), **s.fling("Mid", 60 + 150 * eased(t, 20), 1 - .55 * smooth(9, 20, t))) for t in range(21)]
    pop = [s.pose(Pop=(HERE, 1.0 * smooth(10, 1, t)), **s.fling("Mid", 45 + 190 * eased(t, 18), .7 + .3 * smooth(0, 6, t) - .5 * smooth(10, 18, t)), **s.fling("Dim", 20 + 150 * eased(t, 18), 1 - .5 * smooth(10, 18, t))) for t in range(19)]
    flame = [s.pose(**thrown(s, t)) for t in range(8)]
    trail = [s.pose(**s.fling("Dim", 18 + 105 * eased(t, 16), .7 + .3 * smooth(0, 6, t) - .5 * smooth(10, 16, t)), Pop=(HERE, .4 * smooth(4, 0, t))) for t in range(17)]
    return "Rockets, grenades and their fire", 4, s, {0: ("rocket", flies), 1: ("its explosion", blast), 3: ("grenade", [s.pose(Grenade=turning(t)) for t in range(11)]), 9: ("its explosion", pop),
                                                      6: ("flame of the flamethrower", flame), 24: ("trail of a juggernaut's missile", trail)}


def fusion():
    """The fusion pistol's stars and rings of light."""
    s = Shot()
    crown = lambda r, thick, small: union(*[cone(HERE, A(w, float) * r, thick, 1) for w in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))],
                                          *[cone(HERE, w * small * (.8 + .4 * (i * .618 % 1)), thick * .7, 1) for i, w in enumerate(evenly(14, 2))])
    for name, r, small, core in (("Minor", 200, 105, 62), ("Major", 264, 135, 92)):
        s.add(name, crown(r, 14 if name == "Minor" else 20, small), spark(AQUA, .45, .95), 4, .3)
        s.add(name + "H", ellipsoid((core * 1.55,) * 3), light(AQUA, .35, .7), core / 7)
        s.add(name + "C", ellipsoid((core * .8,) * 3), light([WHITE], .8), core / 8)
    s.add("Glow", ellipsoid((140,) * 3), light(AQUA, .5, .9), 12, ball=True)
    s.lobes("Near", 16, 44, fire(AQUA, .5, 1, True), 3)
    s.lobes("Far", 20, 62, fire(AQUA, .5, 1, True), 5)
    s.wheel("Near", "Far")
    s.ring("RingA", 225, 9, spark(AQUA, .5, 1))
    s.ring("RingB", 330, 11, spark(AQUA, .5, 1))
    s.streaks("Spark", 20, 40, 6, spark(AQUA, .7, 1), 7)
    s.ready()
    fly = lambda n, ticks: [s.pose(**{n: (turn(30 * t, 90 * t / ticks, 90 * t / ticks), HERE), n + "H": (np.eye(3), HERE), n + "C": (np.eye(3), HERE)}) for t in range(ticks + 1)]
    burst = lambda n, ring, end, far: [s.pose(Glow=(HERE, smooth(end * .7, 0, t)), **{ring: (HERE, max(.2 + .8 * eased(t, end), .41), (0, 0, 1))}, **s.fling(n, far * (.12 + .68 * eased(t, end)), 1 - .55 * smooth(end * .5, end, t)), **s.fling("Spark", far * (.25 + .8 * eased(t, end)))) for t in range(end + 1)]
    trail = [s.pose(Glow=(HERE, .95 * smooth(7, 0, t))) for t in range(7)]
    return "The fusion pistol's shots", 4, s, {11: ("small shot", fly("Minor", 6)), 12: ("charged shot", fly("Major", 9)), 14: ("burst of the small shot", burst("Near", "RingA", 8, 225)),
                                               15: ("burst of the charged shot", burst("Far", "RingB", 16, 330)), 16: ("trail of the charged shot", trail)}


def alien():
    """What the alien weapon shoots: a wheel of fire, all holes."""
    s = Shot()
    s.add("Cage", net(118, 20, 13, 3, ragged=.25), spark([[(150, 20, 0), (240, 80, 0), (255, 170, 20), (255, 236, 90)]], 0, .5), 5, .25)
    s.more("Cage", union(*[cone(w * 112, w * 152, 9, 1) for w in evenly(12, 1)]), spark([[(150, 20, 0), (240, 80, 0), (255, 170, 20), (255, 236, 90)]], 0, .2), 4)
    s.add("Core", ellipsoid((62,) * 3), light(SUNNY, .75), 7)
    s.lobes("Puff", 22, 66, fire(FLAMES, .2, .95, True), 3)
    s.wheel("Puff")
    s.streaks("Spark", 24, 46, 7, spark(SUNNY, .4, 1), 6)
    s.add("Flash", ellipsoid((120,) * 3), light(FLAMES, .6, .9), 11, ball=True)
    s.ready()
    fly = [s.pose(Cage=(turn(120 * t / 12, 30 * np.sin(t * np.pi / 6), 360 * t / 12), HERE), Core=(np.eye(3), HERE)) for t in range(13)]
    burst = [s.pose(Flash=(HERE, smooth(4, 0, t)), **s.fling("Puff", 60 + 215 * eased(t, 8), 1 - .5 * smooth(4, 8, t)), **s.fling("Spark", 60 + 270 * eased(t, 8))) for t in range(9)]
    return "The alien weapon's shots", 4, s, {22: ("shot", fly), 5: ("its burst", burst)}


SHOTS = {f"shot-{f.__name__}": f for f in (fighter, hunter, hummer, defender, yeti, trooper, juggernaut, cyborg, rocket, fusion, alien)}


def make(name):
    title, collection, s, sequences = SHOTS[name]()
    return Creature(name, title, collection, s.rig, s.parts, sequences, s.materials, size=512, varied=s.varied)


if __name__ == "__main__":
    names = [n for n in sys.argv[1:] if n in SHOTS]
    sys.argv = [sys.argv[0]] + [a for a in sys.argv[1:] if a not in SHOTS]
    for name in names or SHOTS:
        make(name).main()
