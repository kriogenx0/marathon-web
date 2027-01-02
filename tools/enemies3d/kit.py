"""What the creatures share: shapes for bodies, a two-legged body that is posed by
its hands and feet, surfaces, and making and checking the files of a model.

A creature's file defines a Creature and calls its main():

    NAME.py [--look PICTURE] [--out FOLDER] [--poses]

Without arguments it writes the model, its skins and its MML to the plugin; with
--poses only its poses and its MML, for the model that is there.
--look also draws every frame of the sprite above the same frame of the model,
and prints how wide both are at several heights.
"""
import argparse
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import binary_closing, gaussian_filter, grey_closing, map_coordinates
from scipy.spatial.transform import Rotation

from rig import TO_ENGINE, Mesh, PackedMesh, Part, aim, bake, colour, draw, noise, turn, unit, write_dim3, write_packed_poses
import sdf  # found by rig.py
from sdf import bump, cone, cut, ellipsoid, loft, place, union
from shapes import MARATHON, SHAPES, Collection

A = np.array
PLUGIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "web", "plugins", "3D Enemies")
PLUGIN_1 = os.path.join(os.path.dirname(PLUGIN), "..", "plugins-marathon", "3D Enemies")  # for the first game


# ---- shapes ----

def slim(f, share):
    """The shape made narrower from side to side."""
    return lambda p: f(p / A([share, 1, 1], np.float32)) * share


def mirrored(f):
    return lambda p: f(p * A([-1, 1, 1], np.float32))


def chain(points, radii, k=8.0):
    return union(*[cone(points[i], points[i + 1], radii[i], radii[i + 1]) for i in range(len(points) - 1)], k=k)


def tube(points, radii, steps=4):
    """A limb along a smooth curve through the points, without chain()'s swellings
    where its pieces meet."""
    q = np.column_stack([A(points, float), radii])
    ends = np.vstack([2 * q[0] - q[1], q, 2 * q[-1] - q[-2]])
    t = np.arange(steps)[:, None] / steps
    line = [((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3) / 2 for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:])]
    line = np.vstack([*line, q[-1:]])
    pieces = [cone(a[:3], b[:3], a[3], b[3]) for a, b in zip(line, line[1:])]

    def f(p):
        out = pieces[0](p)
        for piece in pieces[1:]:
            np.minimum(out, piece(p), out=out)
        return out
    return f


def loft_y(sections, power=2.0):
    """Hull along y. sections: (y, half width, half depth[, middle z])."""
    s = sorted((-q[0], q[1], (q[3] if len(q) > 3 else 0) - q[2], (q[3] if len(q) > 3 else 0) + q[2]) for q in sections)
    f = loft(s, r=0, power=power)
    return lambda p: f(np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1))


def flow(sections, count=36):
    """loft_y sections with smooth curves between them."""
    at = np.array(sorted(sections), float)
    y = np.linspace(at[0, 0], at[-1, 0], count)
    slopes = np.gradient(at[:, 1:], at[:, 0], axis=0)
    i = np.clip(np.searchsorted(at[:, 0], y, "right") - 1, 0, len(at) - 2)
    h = (at[i + 1, 0] - at[i, 0])[:, None]
    t = ((y - at[i, 0]) / h[:, 0])[:, None]
    a, b, m, n = at[i, 1:], at[i + 1, 1:], slopes[i] * h, slopes[i + 1] * h
    v = (2 * t ** 3 - 3 * t ** 2 + 1) * a + (t ** 3 - 2 * t ** 2 + t) * m + (3 * t ** 2 - 2 * t ** 3) * b + (t ** 3 - t ** 2) * n
    return [(p, *q) for p, q in zip(y, v)]


def about(axis, degrees):
    """A turn around any axis."""
    x, y, z = unit(axis)
    a, cross = np.radians(degrees), np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(a) * cross + (1 - np.cos(a)) * cross @ cross


def gem(at, half, wide, deep, tilt=0.0):
    """A faceted, leaf-shaped crystal."""
    def f(p):
        q = np.abs(p)
        k = q[:, 0] / wide + q[:, 2] / deep
        lean = np.where(p[:, 1] < 0, .55, 1.0)
        return (k + q[:, 1] / (half * lean) - 1) * min(wide, deep) * .62
    return place(f, at=at, rz=tilt)


def smooth(low, high, x):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def fold(first, second, axis, low, high):
    """How a limb or trunk bends: from one bone to the other along an axis."""
    way = A(axis, float)
    return lambda p: ([first] * len(p), [second] * len(p), smooth(low, high, p @ way))


def sides(rig, f, material, bone, **kw):
    """The same shape for the left and the right. bone without its L or R, or a
    function that gives the bones of the left one."""
    def right(p):
        first, second, share = bone(p * [-1, 1, 1])
        swap = lambda names: [n[:-1] + "R" if n.endswith("L") else n for n in names]
        return swap(first), swap(second), share
    if callable(bone):
        return [Part(f, material, bone, **kw), Part(mirrored(f), material, right, **kw)]
    names = (bone, bone) if bone in rig.names else (bone + "L", bone + "R")
    return [Part(f, material, names[0], **kw), Part(mirrored(f), material, names[1], **kw)]


# ---- poses ----

# Where parts go that a frame doesn't show. The engine keeps positions as short
# numbers within a few body sizes and holds the rest at the limit, so that all
# corners out here meet in one point and nothing is drawn.
AWAY = (np.eye(3), A([1e6, 1e6, 1e6], float))


def put_away(rig, world, *names):
    for name in names:
        for n in family(rig, name):
            world[n] = AWAY


def gore_bones(at):
    """The bones of what gore() makes; at is where it hides in the chest."""
    return {f"Gore{i}": (None, at) for i in range(5)} | {
        n: (None, (0, 0, 0)) for n in ("Splash", "Splash2", "Puddle", "Puddle2")}


def scatter(rig, world, gores=None):
    """Places gore: five spots for its lumps, and one for the splash. "bleed" lets the chest burst open, "lie" puts a
    puddle under the body."""
    named = gores if isinstance(gores, str) else None
    for i in range(5):
        if gores is None or named:
            put_away(rig, world, f"Gore{i}")
        else:
            world[f"Gore{i}"] = (turn(40 * i, 70 * i), np.asarray(gores[i], float))
    put_away(rig, world, "Splash", "Puddle")
    r, at = world["Chest"]
    if named == "bleed":
        world["Splash"] = (r, at + r @ (rig.joint["Gore0"] - rig.joint["Chest"]))
    elif named == "lie":
        world["Puddle"] = (turn(), (at + world["Pelvis"][1]) / 2 * [1, 0, 1])
    elif gores is not None and len(gores) > 5:
        world["Splash"] = (turn(0, 50), np.asarray(gores[5], float))
    for name in ("Splash", "Puddle"):
        world[name + "2"] = world[name]


def carry(rig, world, name, by=None, turned=None, move=(0, 0, 0)):
    """Places a bone as its parent (or another bone) carries it."""
    r, at = world[by or rig.parent[name]]
    base = rig.joint[by or rig.parent[name]]
    world[name] = (r if turned is None else r @ turned, at + r @ (rig.joint[name] - base + A(move, float)))


def rest(rig, **moves):
    """A pose from turns within the parent: bone=turn or bone=(turn, move)."""
    world = {}
    for name in rig.names:
        m = moves.get(name, (None, (0, 0, 0)))
        r, move = m if isinstance(m, tuple) else (m, (0, 0, 0))
        r = np.eye(3) if r is None else r
        if rig.parent[name] is None:
            world[name] = (r, rig.joint[name] + A(move, float))
        else:
            carry(rig, world, name, turned=r, move=move)
    return world


def family(rig, name):
    out = [name]
    for n in rig.names:
        if rig.parent[n] in out:
            out.append(n)
    return out


def tear(rig, world, apart):
    """Torn off: (bone, move, extra turn), children follow."""
    for name, move, extra in apart:
        pivot = world[name][1].copy()
        for n in family(rig, name):
            r, p = world[n]
            world[n] = (extra @ r, pivot + extra @ (p - pivot) + move)


def drop(rig, world, name, r, at):
    """Puts a bone and what hangs on it somewhere."""
    r0, p0 = world[name]
    extra = r @ r0.T
    for n in family(rig, name):
        a, p = world[n]
        world[n] = (extra @ a, A(at, float) + extra @ (p - p0))


def swell(world, name, twin, at, way, width):
    """Bones can't scale. The corners of a ball of fire lie halfway between two bones
    instead (share .5): turned apart around its length, the way it points, they
    draw it in, down to a line at a half turn. width: 0 to 1."""
    along = aim([0, 1, 0], [0, 0, 1], way, [.3, .2, 1])
    half = np.degrees(np.arccos(np.clip(width, 0, 1)))
    world[name] = (along @ turn(yaw=-half), A(at, float))
    world[twin] = (along @ turn(yaw=half), A(at, float))


def gore(at, size, material, spread=1.0, pool=None):
    """What a body spills: lumps, a splash and a puddle (or pool: another shape and its material), for the bones of gore_bones()."""
    return lumps(at, size, material, spread=spread) + [
        Part(splash(size), material, twins("Splash"), scene=False),
        Part(*(pool or (puddle(size), material)), twins("Puddle"), voxel=7, keep=.1, scene=False)]


def twins(name):
    """Hangs a part halfway between a bone and its twin, for swell()."""
    return lambda p: ([name] * len(p), [name + "2"] * len(p), np.full(len(p), .5))


def between(a, b, u):
    """The arguments of a pose on the way from one to another."""
    out = {}
    for name in a:
        x, y = A(a[name], float), A(b[name], float)
        if x.shape == (3, 3):
            q = Rotation.from_matrix(x)
            out[name] = (q * Rotation.from_rotvec((q.inv() * Rotation.from_matrix(y)).as_rotvec() * u)).as_matrix()
        else:
            out[name] = x + (y - x) * u
    return out


def there(place):
    return place[1][0] < AWAY[1][0]


def play(rig, start, keys, ticks, land=.72, shake=9.0, gush=(.02, .72)):
    """The poses of a death, one for each tick: from start through the keys, each reached
    in the middle of the sprite frame it stands for, and down into the last one, which
    is the body that stays. The game picks any of the sprite's corpses for it, so make
    them all that pose. land: when in the last frame it hits the ground, shaking.
    Blood sprays up out of the wound and falls, and the puddle spreads.
    gush: from when to when it sprays, as shares of the whole."""
    total = len(keys) * ticks
    when = [0.0] + [(i + .5) * ticks for i in range(len(keys) - 1)] + [total - ticks * (1 - land)]
    poses = [start] + keys
    blood = ("Splash", "Splash2", "Puddle", "Puddle2")
    tracks = {}
    for name in rig.names:
        if name in blood:
            continue
        shown = [there(w[name]) for w in poses]
        if not any(shown):
            continue
        # What only comes out later starts where it hides in the chest; what vanishes stays put until then.
        places = []
        for w, on in zip(poses, shown):
            chest = w["Chest"] if there(w["Chest"]) else None
            if on:
                places.append(w[name])
            elif name.startswith("Gore") and chest:
                places.append((chest[0], chest[1] + chest[0] @ (rig.joint[name] - rig.joint["Chest"])))
            else:
                places.append(places[-1] if places else poses[shown.index(True)][name])
        parent = rig.parent[name]
        if parent:
            # Turns are blended as they are in the room: within the parent, a knee that faces another way whips the leg about.
            hung = [(r, pr.T @ (at - pat)) for (r, at), (pr, pat) in zip(places, tracks[parent]["places"])]
        else:
            hung = places
        q = np.stack([Rotation.from_matrix(r).as_quat() for r, _ in hung])
        for i in range(1, len(q)):
            q[i] *= np.sign(q[i] @ q[i - 1]) or 1
        tracks[name] = dict(places=places, shown=shown, move=PchipInterpolator(when, np.hstack([q, np.stack([at for _, at in hung])])))
    wound = rig.joint["Gore0"] - rig.joint["Chest"]
    out = []
    for tick in range(total + 1):
        t = min(tick, when[-1])
        # The last stretch is a fall, faster and faster.
        if t > when[-2]:
            u = (t - when[-2]) / (when[-1] - when[-2])
            t = when[-2] + (when[-1] - when[-2]) * (.45 * u + .55 * u * u)
        since = (tick - when[-1]) / max(total - when[-1], 1)
        world = dict.fromkeys(rig.names, AWAY)
        for name in tracks:
            m = tracks[name]["move"](t)
            r, at = Rotation.from_quat(m[:4]).as_matrix(), m[4:]
            if rig.parent[name]:
                pr, pat = world[rig.parent[name]]
                at = pat + pr @ at
            elif since > 0:
                at = at + [0, shake * np.sin(np.pi * since) * (1 - since), 0]
            world[name] = (r, at)
        nearest = int(np.searchsorted(when, t + 1e-6)) - 1
        for name, track in tracks.items():
            # Gore comes loose as soon as it moves, the rest shows or goes with its key pose.
            show = track["shown"][nearest] or (name.startswith("Gore") and any(track["shown"][nearest:nearest + 2]))
            if not show:
                world[name] = AWAY
        bleeding(rig, world, wound, tick / total, poses[-1], gush)
        out.append(world)
    out[0], out[-1] = start, keys[-1]
    return out


def bleeding(rig, world, wound, t, end, gush):
    """The spray opens at the wound, rises, falls and runs dry; the puddle spreads under the body."""
    r, at = world["Chest"] if there(world["Chest"]) else (turn(), A([0, 300, 0], float))
    if gush[0] < t < gush[1]:
        u = (t - gush[0]) / (gush[1] - gush[0])
        put = at + r @ wound
        put = put + r @ A([0, 0, 90.0]) + [0, 260 * u - 420 * u * u, 0]
        put[1] = max(put[1], 20)
        swell(world, "Splash", "Splash2", put, r @ A([.12, .3, 1.0]), np.sin(np.pi * min(u * 1.25 + .12, 1)) ** .7)
    else:
        world["Splash"] = world["Splash2"] = AWAY
    if there(end["Puddle"]) and t > .55:
        rp, ap = end["Puddle"]
        turned = np.degrees(np.arccos(np.clip(1 - (1 - t) / .45 * .95, 0, 1)))
        world["Puddle"], world["Puddle2"] = (rp @ turn(yaw=-turned), ap), (rp @ turn(yaw=turned), ap)
    else:
        world["Puddle"] = world["Puddle2"] = AWAY


class Heights:
    """How high a body lies over the floor in a pose, to run blood over it."""

    def __init__(self, rig, world, parts, step=9.0):
        points = []
        for q in parts:
            v = sdf.mesh(sdf.Piece(q.shape, None, step * .8, 1))[0].astype(float)
            first, second, share = q.bones(v) if callable(q.bones) else ([q.bones] * len(v), [q.bones] * len(v), np.zeros(len(v)))
            first, second, put = np.array(first), np.array(second), np.zeros_like(v)
            for n in set(first) | set(second):
                r, at = world[n]
                put += ((v - rig.joint[n]) @ r.T + at) * (np.where(first == n, 1 - share, 0) + np.where(second == n, share, 0))[:, None]
            points.append(put)
        points = np.concatenate(points)
        self.step, self.low = step, points[:, [0, 2]].min(0) - 6 * step
        ix = ((points[:, [0, 2]] - self.low) / step).astype(int)
        grid = np.zeros(ix.max(0) + 8)
        np.maximum.at(grid, tuple(ix.T), points[:, 1])
        self.grid = gaussian_filter(grey_closing(grid, 3), .8)

    def __call__(self, at):
        return map_coordinates(self.grid, ((A(at, float)[:2] - self.low) / self.step - .5)[:, None], order=1, mode="constant")[0]

    def down(self, at):
        """Which way it slopes down."""
        d = self.step
        return A([self((at[0] - d, at[1])) - self((at[0] + d, at[1])), self((at[0], at[1] - d)) - self((at[0], at[1] + d))]) / (2 * d)


def trickles(heights, tops, seed, runs=8, far=300.0, fat=10.0):
    """Blood on a fallen body: a pool at each top (x, z), from which thin runs find their way down and fork."""
    r = np.random.RandomState(seed)
    out = []
    on = lambda at: A([at[0], heights(at) + 1, at[1]])
    for top in tops:
        top = A(top, float)
        for _ in range(6):
            out.append(ellipsoid((r.uniform(16, 30), 8, r.uniform(16, 30)), on(top + r.uniform(-26, 26, 2))))
        for i in range(runs):
            a = (i + r.uniform(-.3, .3)) * 2 * np.pi / runs
            starts = [(top, A([np.cos(a), np.sin(a)]), far * r.uniform(.5, 1), fat)]
            while starts:
                at, way, left, wide = starts.pop()
                line = [on(at)]
                while left > 0 and wide > 3:
                    slope = heights.down(at)
                    way = way * .8 + slope * .6 + r.uniform(-.45, .45, 2)
                    way = way / max(np.linalg.norm(way), .3)
                    at = at + way * 10
                    left, wide = left - 10 - 6 * np.linalg.norm(slope), wide * .985
                    line.append(on(at))
                    if line[-1][1] < 6:
                        break
                    if r.uniform() < .07 and len(line) > 3:
                        starts.append((at, A([way[1], -way[0]]) * r.choice([-1, 1]), left * .5, wide * .75))
                if len(line) > 2:
                    out.append(tube(line, list(np.linspace(wide * 1.3, wide * .7, len(line))), 3))
                    out.append(ellipsoid((wide * 1.2,) * 3, line[-1]))
    return union(*out, k=2.5)


def splash(size):
    """Drops flying apart, as a mesh: large ones near the wound, small ones ahead, each with a thin tail that points back."""
    r = np.random.RandomState(5)
    out = []
    for i, z in enumerate(np.linspace(-.85, .97, 27)):
        way = A([np.cos(i * 2.4) * np.sqrt(1 - z * z), np.sin(i * 2.4) * np.sqrt(1 - z * z), z], float)
        far, fat = r.uniform(70, 330), r.uniform(4, 10)
        head = way * far + r.uniform(-14, 14, 3)
        bend, back = r.uniform(-.5, .5, 3) * fat, way * fat * r.uniform(5, 12)
        out.append(tongue([head + way * fat * .5, head, head - back * .3 + bend, head - back * .65 - bend, head - back], [fat * .75, fat, fat * .45, fat * r.uniform(.2, .6), .8], 4))
        for _ in range(2):
            v, n, t = bead(r, r.uniform(1.8, 5), r.uniform(4, 11))
            turned = aim([0, 1, 0], [0, 0, 1], way, [.3, .2, 1])
            out.append(((turned @ v.T).T + head + way * r.uniform(-60, 60) + r.normal(size=3) * 13, (turned @ n.T).T, t))
    v, n, t = joined(out)
    return v * size, n, t


def puddle(size):
    """Flat on the ground, with a ragged edge and bits in it."""
    r = np.random.RandomState(8)
    bits = [ellipsoid(r.uniform(12, 30, 3) * size * [1.3, .8, 1.3], A([np.cos(a), 0, np.sin(a)]) * r.uniform(60, 250) * size + [0, 8, 0])
            for a in np.linspace(0, 6.28, 13)]

    def film(p):
        around = np.arctan2(p[:, 0], p[:, 2])
        edge = 235 + 32 * np.sin(around * 5 + 1) + 24 * np.sin(around * 8) + 15 * np.sin(around * 13 + 2)
        return np.maximum((np.hypot(p[:, 0], p[:, 2]) - edge * size) * .5, np.abs(p[:, 1] - 7) - 7)
    return union(film, *bits, k=10)


def stains(size):
    """Less than a puddle: a few flat blots that run into each other, and drops beside them."""
    r = np.random.RandomState(11)
    out = []
    for x, z, a, b in ((0, 0, 95, 62), (-85, 55, 70, 40), (80, -45, 82, 38), (120, 60, 48, 30), (-60, -95, 58, 34), (15, 120, 62, 32)):
        out.append(place(ellipsoid((a * size, 9, b * size)), at=(x * size, 4, z * size), ry=r.uniform(-35, 35)))
    for a in r.uniform(0, 6.28, 9):
        fat = r.uniform(7, 17) * size
        out.append(ellipsoid((fat * 1.5, 6, fat), A([np.cos(a), 0, np.sin(a)]) * r.uniform(165, 235) * size + [0, 3, 0]))
    film = bump(union(*out, k=9), lambda p: 7 * np.sin(p[:, 0] * .09 + 1) * np.sin(p[:, 2] * .11))
    return lambda p: np.maximum(film(p), np.abs(p[:, 1] - 5) - 6)


def lumps(at, size, material, count=5, spread=1.0):
    """The parts for bones Gore0 to Gore4, hidden around a place in the chest."""
    out = []
    for i in range(count):
        c = A(at, float) + A([(24, 6, 4), (-24, -8, 0), (0, 18, -6), (12, -22, 2), (-12, 14, 6)][i % 5]) * spread
        r = np.random.RandomState(i)
        balls = [ellipsoid(r.uniform(9, 18, 3) * size, c + r.uniform(-12, 12, 3) * spread) for _ in range(4)]
        # Strands that whip about once it is torn loose; they lie upright in the chest.
        ends = [c + A([r.uniform(-34, 34) * spread, y * size, r.uniform(-14, 14)]) for y in (96, 78, -70, -92)]
        strands = [chain([c, (c + e) / 2 + r.uniform(-9, 9, 3), e], [10 * size, 6 * size, 4 * size], 5) for e in ends]
        balls += strands + [ellipsoid((8 * size,) * 3, e) for e in ends]
        out.append(Part(union(*balls, k=8), material, f"Gore{i}", voxel=5, keep=.4, scene=False))
    return out


class Burst:
    """Spikes of light that show only while something flashes."""

    def __init__(self, name, count, at, fold=(0, 1, 0), forward=-.85):
        self.name, self.count, self.at, self.fold = name, count, A(at, float), unit(fold)
        side = aim([0, 1, 0], [0, 0, 1], self.fold, [.3, .2, .9])
        self.ways = [side @ unit([np.cos(i * 2.4) * np.sqrt(1 - z * z), z, np.sin(i * 2.4) * np.sqrt(1 - z * z)])
                     for i, z in enumerate(np.linspace(forward, .95, count))]

    def bones(self, parent):
        return {f"{self.name}{i}": (parent, tuple(self.at)) for i in range(self.count)}

    def parts(self, material, length, radius, back=0, **kw):
        way = self.fold
        return [Part(cone(self.at - way * back, self.at + way * (length * (1 + .15 * (i % 3)) - back), radius, 1.0),
                     material, f"{self.name}{i}", scene=False, **kw) for i in range(self.count)]

    def place(self, rig, world, opened, reach):
        """opened: 0 not there, 1 all around."""
        if not opened:
            return put_away(rig, world, *(f"{self.name}{i}" for i in range(self.count)))
        parent = rig.parent[f"{self.name}0"]
        r, at = world[parent]
        middle = at + r @ (self.at - rig.joint[parent])
        for i, d in enumerate(self.ways):
            out = unit(self.fold * (1 - opened) + d * opened)
            world[f"{self.name}{i}"] = (r @ aim(self.fold, [.31, .17, .93], out, [.31, .17, .93]), middle + r @ (out * reach * opened))

    def lit(self, rig, world):
        """Where it flashes in this pose; None if it doesn't."""
        if world[f"{self.name}0"][1][0] >= AWAY[1][0]:
            return None
        parent = rig.parent[f"{self.name}0"]
        r, at = world[parent]
        return at + r @ (self.at - rig.joint[parent])


class Spray:
    """Blood that shoots out of a wound: streaks and drops, each on a bone of its own, fly outward, bend down and land."""

    def __init__(self, count=16, size=1.0, seed=3, far=1.0, seconds=.74, round_=False):
        r = np.random.RandomState(seed)
        self.count, self.size, self.seconds = count, size, seconds
        self.names = [f"Jet{i}" for i in range(count)]
        # All round the wound, more of them forward and up; the first ones are the fastest.
        # round_: evenly to all sides instead, for what bursts in the air.
        z = (np.arange(count) + .5) / count * (1.9 if round_ else 1.55) - (.95 if round_ else .55)
        a = np.arange(count) * 2.4 + .5
        side = np.sqrt(1 - z * z)
        self.ways = [unit([np.cos(b) * q, np.sin(b) * q * (1 if round_ else .8) + (0 if round_ else .25), c]) for b, q, c in zip(a, side, z)]
        order = r.permutation(count)
        self.starts = .012 + .20 * order / count
        self.speeds = r.uniform(1500, 3100, count) * (1.1 - .3 * order / count) * size * far

    def bones(self):
        return {n: (None, (0, 0, 0)) for n in self.names}

    def parts(self, material, **kw):
        """A streak with a heavy head and a torn tail, and loose drops around it. They point up at rest."""
        out = []
        for i, name in enumerate(self.names):
            r = np.random.RandomState(70 + i)
            fat, long = r.uniform(5.5, 11) * self.size, r.uniform(60, 150) * self.size
            wave = r.uniform(-1.6, 1.6, (2, 2)) * fat
            line = [(0, .5 * fat, 0), (0, 0, 0), (wave[0, 0], -.3 * long, wave[0, 1]), (wave[1, 0], -.65 * long, wave[1, 1]), (0, -long, 0)]
            pieces = [tongue(line, [fat * .75, fat, fat * .42, fat * r.uniform(.25, .8), 1.2], 5)]
            for _ in range(3):
                v, n, t = bead(r, fat * r.uniform(.25, .75), fat * r.uniform(.6, 1.9))
                pieces.append((v + [r.normal() * 1.7 * fat, r.uniform(-1.1, .7) * long, r.normal() * 1.7 * fat], n, t))
            out.append(Part(joined(pieces), material, name, scene=False, **kw))
        return out

    def away(self, poses):
        """For the moves in which nobody bleeds."""
        for w in poses:
            for n in self.names:
                w.setdefault(n, AWAY)
        return poses

    def fly(self, w, now, from_, floor=None):
        """Puts every drop where it is at this share of the death. from_: the turn and place of the wound for each, or None."""
        for name, way, start, speed, wound in zip(self.names, self.ways, self.starts, self.speeds, from_):
            w[name] = AWAY
            t = (now - start) * self.seconds
            if t <= 0 or wound is None:
                continue
            v = wound[0] @ way * speed
            at = wound[1] + v * (1 - np.exp(-5 * t)) / 5 - A([0, 1900 * t * t, 0])  # the air slows it
            if floor is None or at[1] > floor:
                w[name] = (aim([0, 1, 0], [0, 0, 1], v * np.exp(-5 * t) - A([0, 1900 * t, 0]), [.3, .2, 1]), at)

    def run(self, rig, poses, wound="Gore0"):
        """Adds the flying blood to the poses of a death."""
        chest = [w["Chest"] if there(w["Chest"]) else None for w in poses]
        hole = rig.joint[wound] - rig.joint["Chest"] + [0, 0, 40 * self.size]
        out = []
        for k, w in enumerate(poses):
            w = dict(w)
            now = k / (len(poses) - 1)
            last = k == len(poses) - 1
            from_ = [None if last else chest[min(int(np.ceil(s * (len(poses) - 1))), len(poses) - 1)] for s in self.starts]
            self.fly(w, now, [f and (f[0], f[1] + f[0] @ hole) for f in from_], 12)
            out.append(w)
        return out


def closed(rows, tip, end):
    """Rings of points, one after the other, with a point at both ends: vertices, normals, triangles."""
    n = len(rows[0])
    v = np.concatenate([[tip], *rows, [end]])
    ring = lambda k: 1 + n * k + np.arange(n)
    t = [np.stack([np.zeros(n, int), ring(0), np.roll(ring(0), -1)], 1)]
    for k in range(len(rows) - 1):
        a, b, c, d = ring(k), np.roll(ring(k), -1), ring(k + 1), np.roll(ring(k + 1), -1)
        t += [np.stack([a, c, b], 1), np.stack([b, c, d], 1)]
    t.append(np.stack([np.full(n, len(v) - 1), np.roll(ring(len(rows) - 1), -1), ring(len(rows) - 1)], 1))
    t = np.concatenate(t)
    face = np.cross(v[t[:, 2]] - v[t[:, 0]], v[t[:, 1]] - v[t[:, 0]])
    if (face * (v[t].mean(1) - v.mean(0))).sum() < 0:
        t, face = t[:, ::-1], -face
    normal = np.zeros_like(v)
    for c in range(3):
        np.add.at(normal, t[:, c], face)
    return v, normal / np.maximum(np.linalg.norm(normal, axis=1), 1e-9)[:, None], t


def bead(r, fat, long):
    """A drop that flies up, a little drawn out and never quite round; the finest are mere specks."""
    if fat < 3:
        sides, ups = 4, (.25,)
    else:
        sides, ups = (6, (.62, 0, -.55)) if fat > 6 else (5, (.45, -.35))
    a = np.arange(sides) * 2 * np.pi / sides + r.uniform(0, 1)
    wide = lambda u: np.sqrt(1 - u * u) if u > 0 else (1 + u) ** .8
    lean = A([r.normal(), 0, r.normal()]) * fat * .22
    rows = [np.stack([np.cos(a), np.full(sides, 0), np.sin(a)], 1) * fat * wide(u) * r.uniform(.72, 1.2, (sides, 1)) + lean * u + [0, u * long, 0] for u in ups]
    return closed(rows, A([0, long, 0], float) + lean, A([0, -long, 0], float) - lean)


def joined(pieces):
    base, out = 0, ([], [], [])
    for v, n, t in pieces:
        for to, x in zip(out, (v, n, t + base)):
            to.append(x)
        base += len(v)
    return tuple(np.concatenate(x) for x in out)


def tongue(line, fat, sides=6):
    """A strand of blood along a line, as a mesh; fat: how thick it is at each of its points."""
    line = A(line, float)
    ways = np.gradient(line, axis=0)
    side = np.cross(ways[0], [.31, .52, .79])
    a = np.arange(sides) * 2 * np.pi / sides
    rows = []
    for at, way, f in zip(line, ways, fat):
        way = unit(way)
        side = unit(side - way * (side @ way))
        rows.append(at + (np.cos(a)[:, None] * side + np.sin(a)[:, None] * np.cross(way, side)) * f)
    return closed(rows, line[0], line[-1] + unit(ways[-1]) * fat[-1])


def splat(size=1.0, seed=4, rx=0, count=21, far=1.0):
    """Blood that bursts from a wound, around the origin, flat along z, as a mesh: a torn sheet whose edge runs out into thin
    tongues of every length. They bend down, swell where a drop is about to come off, and throw drops ahead of them.
    count: of the tongues; far: how much longer than usual they are; rx: degrees that it's turned by."""
    r = np.random.RandomState(seed)
    at = np.arange(count) * 2 * np.pi / count + r.uniform(-.24, .24, count)
    long = np.where(np.arange(count) % 3 == 0, r.uniform(120, 200, count), r.uniform(62, 125, count))[r.permutation(count)] * far
    # The sheet: it reaches out towards each tongue and is pulled in between them.
    n = 56
    a = np.arange(n) * 2 * np.pi / n
    apart = np.abs((a[:, None] - at + np.pi) % (2 * np.pi) - np.pi)
    reach = 41 + 9 * np.sin(2 * a + r.uniform(0, 6)) + 7 * np.sin(5 * a + r.uniform(0, 6))
    begin = reach[(at / (2 * np.pi) * n).round().astype(int) % n]
    round_, reach = reach, reach + (np.exp(-(apart / .11) ** 2) * (5 + long * .16)).max(1)

    def ring(k, z, rough):
        far = round_ * k + (reach - round_) * k ** 4
        x, y = np.cos(a) * far, np.sin(a) * far
        return np.stack([x, y, z + rough * (noise(np.stack([x * .05, y * .05, np.full(n, seed * 3.7 + z)], 1), seed) - .5)], 1)

    out = [closed([ring(.45, -9, 0), ring(.88, -4, 6), ring(1, 5, 10), ring(.8, 16, 24), ring(.4, 22, 34)], A([0, 0, -10.0]), A([0, 0, 24.0]))]
    for i in range(count):
        way = A([np.cos(at[i]), np.sin(at[i]), r.uniform(-.1, .7)])
        far, bend = long[i], r.uniform(-15, 15, 3)
        u = np.linspace(min(begin[i] * .62 / far, .5), 1, 6)
        line = [0, 0, 5] + way * (u * far)[:, None] + bend * np.sin(u * 2.6)[:, None] - A([0, .0013, 0]) * ((u * far) ** 2)[:, None]
        fat = r.uniform(4.5, 7.5) * np.linspace(1, .12, 6) ** .9 + .8
        for k in (2, 4, 5):  # beads
            if r.uniform() < .55:
                fat[k] *= r.uniform(1.6, 2.6)
        out.append(tongue(line, fat, 5))
        for _ in range(r.randint(1, 4)):
            v, m, t = bead(r, r.uniform(1.8, 5.5), r.uniform(5, 15))
            turned = aim([0, 1, 0], [0, 0, 1], line[-1] - line[-3], [.3, .2, 1])
            out.append(((turned @ v.T).T + line[-1] + unit(line[-1] - line[-3]) * r.uniform(14, 60) + r.normal(size=3) * 7, (turned @ m.T).T, t))
    v, m, t = joined(out)
    r_ = turn(rx)
    return (v * size) @ r_.T, m @ r_.T, t


class Glow:
    """The light of a shot whose flash doesn't show, on a bone of its own."""

    def __init__(self, name, at):
        self.name, self.at = name, tuple(at)

    def bones(self, parent=None):
        return {self.name: (parent, self.at)}

    def place(self, rig, world, shining):
        """shining: whether, or where else than usual."""
        at = self.at if shining is True else shining
        world[self.name] = (np.eye(3), A(at, float)) if shining else AWAY

    def lit(self, rig, world):
        at = world[self.name][1]
        return None if at[0] >= AWAY[1][0] else at


class Biped:
    """A two-legged body. Joints are given for its left side; arm is the way the
    arms hang in the rest pose. palm is how far below the hand's middle the prop
    lies that it closes around; 0 if the fist is around the arm's own axis."""

    def __init__(self, pelvis, chest, head, hip, thigh, shin, shoulder, upper, fore, fist, arm, prop=None, more=None, palm=0):
        self.thigh, self.shin, self.upper, self.fore, self.fist, self.palm = thigh, shin, upper, fore, fist, palm
        self.grips = {}  # for hands that differ: fist, palm, and how far the grip lies towards the thumb
        self.arm = unit(arm)
        self.prop = prop[0] if prop else None
        self.bones = {"Pelvis": (None, pelvis), "Chest": ("Pelvis", chest), "Head": ("Chest", head)}
        if prop:
            self.bones[prop[0]] = (None, tuple(prop[1]))
        for s, k in (("L", 1), ("R", -1)):
            flip = A([k, 1, 1])
            h, a = A(hip) * flip, A(shoulder) * flip
            elbow = a + self.arm * flip * upper
            wrist = elbow + self.arm * flip * fore
            self.bones |= {
                "Thigh" + s: ("Pelvis", tuple(h)),
                "Shin" + s: ("Thigh" + s, tuple(h - [0, thigh, 0])),
                "Foot" + s: ("Shin" + s, tuple(h - [0, thigh + shin, 0])),
                "UArm" + s: ("Chest", tuple(a)),
                "LArm" + s: ("UArm" + s, tuple(elbow)),
                "Hand" + s: ("LArm" + s, tuple(wrist)),
            }
        self.bones |= more or {}

    def pose(self, rig, pelvis, hips=turn(), chest=None, head=None, foot_l=(80, 0, 0), foot_r=(-80, 0, 0),
             toes_l=turn(), toes_r=turn(), knee_l=(.25, 0, 1), knee_r=(-.25, 0, 1), prop=(0, 600, 120),
             prop_way=(0, 1, 0), prop_side=(0, .3, 1), grip_l=None, grip_r=None, hand_l=None, hand_r=None,
             elbow_l=(1, -.5, -.3), elbow_r=(-1, -.5, -.3), hold_l=None, hold_r=None):
        """World transforms of the bones. Feet are given by where the sole's middle
        rests; hands by how far along the prop they hold it, or a free position. hold is
        the way the hand reaches and the way its palm faces; for a handle that sticks
        out of the prop also where that is and which way it runs, as the prop was modelled."""
        joint, w = rig.joint, {}
        chest = hips if chest is None else chest
        head = chest if head is None else head
        at = np.asarray(pelvis, float)
        w["Pelvis"] = (hips, at)
        w["Chest"] = (chest, at + hips @ (joint["Chest"] - joint["Pelvis"]))
        w["Head"] = (head, w["Chest"][1] + chest @ (joint["Head"] - joint["Chest"]))
        way = unit(prop_way)
        if self.prop:
            w[self.prop] = (aim([0, 1, 0], [0, 0, 1], way, prop_side), np.asarray(prop, float))

        for s, foot_at, toes, knee in (("L", foot_l, toes_l, knee_l), ("R", foot_r, toes_r, knee_r)):
            hip = at + hips @ (joint["Thigh" + s] - joint["Pelvis"])
            ankle = np.asarray(foot_at, float) + toes @ [0, joint["Foot" + s][1], 0]
            bend, end = rig.bend(hip, ankle, self.thigh, self.shin, knee)
            w["Thigh" + s] = (aim([0, -1, 0], [0, 0, 1], bend - hip, knee), hip)
            w["Shin" + s] = (aim([0, -1, 0], [0, 0, 1], end - bend, knee), bend)
            w["Foot" + s] = (toes, end)

        for s, k, grip, free, elbow, hold in (("L", 1, grip_l, hand_l, elbow_l, hold_l), ("R", -1, grip_r, hand_r, elbow_r, hold_r)):
            hang = self.arm * [k, 1, 1]
            shoulder = w["Chest"][1] + chest @ (joint["UArm" + s] - joint["Chest"])
            target = np.asarray(free, float) if free is not None else np.asarray(prop, float) + way * grip
            if hold and free is None:
                fist, palm, off = self.grips.get(s, (self.fist, self.palm, 0))
                way = unit(prop_way)
                if len(hold) > 2:
                    r = w[self.prop][0]
                    target, way = np.asarray(prop, float) + r @ A(hold[2], float), unit(r @ A(hold[3], float))
                d = unit(A(hold[0], float) - way * (A(hold[0], float) @ way))
                along = way * (np.sign(k * np.cross(d, way) @ A(hold[1], float)) or 1)
                bend, end = rig.bend(shoulder, target - d * fist - k * np.cross(d, along) * palm - along * off, self.upper, self.fore, elbow)
                w["UArm" + s] = (aim(hang, [k, 0, 0], bend - shoulder, elbow), shoulder)
                w["LArm" + s] = (aim(hang, [k, 0, 0], end - bend, elbow), bend)
                w["Hand" + s] = (aim(hang, [0, 0, 1], d, along), end)
                continue
            # The wrist is a fist short of what the hand holds.
            wrist = target - unit(target - shoulder) * self.fist
            for _ in range(6):
                bend, end = rig.bend(shoulder, wrist, self.upper, self.fore, elbow)
                d = unit(end - bend)
                if free is None:
                    d = unit(d - way * (d @ way))
                wrist = target - d * self.fist
            bend, end = rig.bend(shoulder, wrist, self.upper, self.fore, elbow)
            out = A([k, 0, 0.0])
            w["UArm" + s] = (aim(hang, out, bend - shoulder, elbow), shoulder)
            w["LArm" + s] = (aim(hang, out, end - bend, elbow), bend)
            if free is None:
                turns = [aim(hang, [0, 0, 1], d, way * sign) for sign in (1, -1)]
                w["Hand" + s] = (max(turns, key=lambda r: np.trace(w["LArm" + s][0].T @ r)), end)
            else:
                w["Hand" + s] = (w["LArm" + s][0], end)
        return w


def other_side(pose):
    """The arguments of the mirrored pose: what the left did, the right does.
    Only for turns about x (nodding), which look the same from both sides."""
    out = {}
    for name, value in pose.items():
        if np.ndim(value) == 1 and name != "pelvis":
            value = tuple(A(value) * [-1, 1, 1])
        elif name == "pelvis":
            value = tuple(A(value) * [-1, 1, 1])
        ends = {"_l": "_r", "_r": "_l"}.get(name[-2:])
        out[name[:-2] + ends if ends else name] = value
    return out


def stride(size=1.0, width=1.0):
    """The legs of a run, in four frames."""
    at = lambda x, y, z: (x * size * width, y * size, z * size)
    contact = dict(foot_l=at(26, 0, 96), toes_l=turn(-8), foot_r=at(-34, 172, -238), toes_r=turn(78),
                   knee_l=(.1, 0, 1), knee_r=(-.1, 0, 1), pelvis=at(0, 470, 0))
    passing = dict(foot_l=at(26, 0, -66), toes_l=turn(8), foot_r=at(-30, 168, -92), toes_r=turn(48),
                   knee_l=(.1, 0, 1), knee_r=(-.12, 0, 1), pelvis=at(0, 494, 0))
    return [contact, passing, other_side(contact), other_side(passing)]


def lying(yaw=0.0, knees=1.0, arms=0, size=1.0, lift=62.0):
    """The arguments of a body on its back, head away from where it faced. The
    numbers are the fighter's; size is how much taller another body is."""
    flat = turn(yaw=yaw) @ turn(-86)
    t = lambda x, y, z: turn(yaw=yaw) @ A([x, y, z], float)
    at = lambda x, y, z: t(x * size, y * size, z * size)
    return dict(gores="lie", pelvis=t(0, lift, 40), hips=flat, chest=turn(yaw=yaw) @ turn(-92), head=turn(yaw=yaw + 38) @ turn(-88),
                foot_l=at(70, 14, 330 + 60 * (1 - knees)), foot_r=at(-96, 8, 300 + 170 * (1 - knees)),
                toes_l=turn(yaw=yaw + 18) @ turn(-30), toes_r=turn(yaw=yaw - 40) @ turn(-60),
                knee_l=t(.25, 1, 0), knee_r=t(-.9, .55 * knees, 0) + [0, .2, 0],
                prop=at(-290, 24, -120), prop_way=t(-.35, .02, -1), grip_r=-60 * size,
                hand_l=[at(290, 24, -60), at(210, 24, -330), at(60, 130, -40)][arms % 3],
                elbow_l=t(.4, .4, .4), elbow_r=t(-.3, .4, .5))


def burst(t, size=1.0):
    """A body coming apart, t from 0 (whole) to 1 (on the ground): where its gore
    flies and which limbs come off."""
    up = 1 - t
    g = [A(d, float) for d in ((150, 60, 60), (-130, 90, 20), (20, 170, -60), (60, -40, 120), (-90, 30, -130))]
    gores = [(A([0, 560 * up + 26, -60]) + d * (.5 + 1.1 * t) * [1, max(up, 0), 1]) * size for d in g]
    if t < .7:
        gores.append(A([0, 600 * up + 40, -50 - 40 * t]) * size)
    apart = [("Head", A([70 * t, 150 * t * (1 - 3.6 * t) - 40 * t, 60 * t]), turn(-110 * t, 60 * t, 40 * t)),
             ("LArmL", A([120 * t, 120 * t - 520 * t * t, 60 * t]), turn(40 * t, 90 * t, -60 * t)),
             ("UArmR", A([-90 * t, 130 * t - 560 * t * t, 30 * t]), turn(-60 * t, 10, 70 * t)),
             ("ShinL", A([50 * t, 100 * t - 170 * t * t, 90 * t]), turn(70 * t, 20 * t)),
             ("ThighR", A([-50 * t, 0, -20 * t]), turn(0, -30 * t, -20 * t))]
    return gores, [(name, move * size, extra) for name, move, extra in apart]


def strew(rig, world, yaw=0.0, size=1.0):
    """Lays a body's limbs and gore on the ground, piece by piece."""
    q = turn(yaw=yaw)
    put = {"Head": (q @ turn(-70, 40, 30), (120, 34, 70)), "LArmL": (q @ turn(80, 30, 60), (230, 26, -40)),
           "UArmR": (q @ turn(80, -60, 0), (-210, 28, -150)), "ShinL": (q @ turn(-88, 60), (170, 26, 190)),
           "ThighR": (q @ turn(-88, -50), (-80, 38, 60))}
    for name, (r, at) in put.items():
        world[name] = (r, q @ (A(at, float) * size))
        for n in family(rig, name)[1:]:  # stretched out, or a knee would poke through the floor
            carry(rig, world, n)
    for i, at in enumerate(((60, 14, -60), (-70, 12, 10), (10, 16, 110), (150, 10, 40), (-150, 10, -50))):
        world[f"Gore{i}"] = (turn(90 * i, 50 * i), q @ (A(at, float) * size))
    world["Puddle"] = world["Puddle2"] = (q, A([0, 0, 0], float))


# ---- surfaces: brightness (0 to 1) from place, direction, occlusion and edges ----

def flesh(p, n, ao, edge):
    """Stringy muscle along the limbs, mottled."""
    big, fine = noise(p * .018, 1), noise(p * .22, 3)
    fibre = noise(p * [.17, .018, .17], 4)
    veins = np.abs(noise(p * [.05, .03, .05], 5) - .5) * 2
    v = .68 + .42 * (fibre - .5) + .28 * (big - .5) + .20 * (fine - .5) - .22 * np.clip(.2 - veins, 0, 1) / .2
    return (v + .16 * (edge - .5)) * (.08 + .92 * ao ** 1.5)


def plate(p, n, ao, edge):
    """Scuffed, pitted armour, lighter along its edges."""
    big, mid, fine = noise(p * .018, 1), noise(p * .06, 2), noise(p * .22, 3)
    scuff = np.clip((noise(p * [.3, .05, .3], 6) - .74) * 5, 0, 1)
    pits = np.clip(noise(p * .11, 8) - .66, 0, 1) * 1.1
    v = .60 + .34 * (big - .5) + .26 * (mid - .5) + .14 * (fine - .5) + .14 * scuff - pits
    return (v + .55 * np.clip(edge - .45, 0, 1)) * (.08 + .92 * ao ** 1.6)


def lacquer(p, n, ao, edge):
    """Smooth, polished armour."""
    v = .60 + .30 * (noise(p * .018, 1) - .5) + .12 * (noise(p * .06, 2) - .5) + .08 * (noise(p * .22, 3) - .5)
    return (v + .55 * np.clip(edge - .45, 0, 1)) * (.06 + .94 * ao ** 1.7)


def eye(p, n, ao, edge):
    return .55 + .3 * n[:, 1] + .2 * n[:, 2]


def grain(p, n, ao, edge):
    v = .42 + .4 * (noise(p * [.2, .03, .2], 7) - .5) + .2 * (noise(p * .22, 3) - .5) + .1 * edge
    return v * (.3 + .7 * ao)


def crystal(p, n, ao, edge):
    facet = .5 + .5 * np.sin(n @ A([7.0, 5.0, 9.0]) + p[:, 1] * .03)
    return .34 + .34 * facet + .16 * (noise(p * .06, 2) - .5) + .30 * np.clip(edge - .55, 0, 1)


def horn(p, n, ao, edge):
    return (.74 + .2 * (noise(p * .06, 2) - .5) + .2 * np.clip(edge - .4, 0, 1)) * (.35 + .65 * ao)


def wet(p, n, ao, edge):
    return .6 + .5 * (noise(p * .06, 2) - .5) + .3 * (noise(p * .22, 3) - .5)


def bright(p, n, ao, edge):
    return np.full(len(p), .9)


def metal(p, n, ao, edge):
    """Machined, with worn edges and grime in the corners."""
    brushed = noise(p * [.04, .4, .04], 9)
    v = .50 + .16 * (brushed - .5) + .24 * (noise(p * .03, 1) - .5) + .10 * (noise(p * .22, 3) - .5)
    return (v + .75 * np.clip(edge - .45, 0, 1)) * (.05 + .95 * ao ** 1.5)


def cloth(p, n, ao, edge):
    """Woven, darker down in its folds."""
    v = .56 + .26 * (noise(p * [.03, .006, .03], 1) - .5) + .12 * (noise(p * [.25, .08, .25], 3) - .5)
    return (v + .3 * (edge - .5)) * (.10 + .90 * ao ** 1.4)


def level(f, low, high):
    """A surface kept between two shades of its ramp."""
    return lambda *a: low + (high - low) * np.clip(f(*a), 0, 1)


def blend(ramps):
    """The average of colour ramps, stretched to the longest."""
    most = max(len(r) for r in ramps)
    return np.mean([[np.interp(np.linspace(0, len(r) - 1, most), range(len(r)), channel) for channel in np.transpose(r)] for r in ramps], axis=0).T


def ramp(*c):
    """A colour ramp from hex colours."""
    return [tuple(int(x[i:i + 2], 16) for i in (0, 2, 4)) for x in c]


BLOOD = {  # by colour, from dark to light
    "red": ramp("0a0000", "1e0001", "3c0001", "5c0102", "820504"),
    "yellow": ramp("6a6200", "908600", "b4a804", "d2c60c", "e8dc1a"),
    "green": ramp("1c2400", "354400", "526900", "6f8c02", "8db40c"),
    "sky": ramp("20232f", "3f425b", "5f638a", "8088b8", "a4adeb"),
    "sea": ramp("04301a", "0c5a34", "168a50", "26b86e", "4ce494"),
    "purple": ramp("10000a", "2c001c", "4e0034", "74004e", "9c0068"),
    "pink": ramp("16000d", "3c0025", "690041", "8f0059", "b00a6c"),
    "teal": ramp("00262c", "00515d", "00748a", "0096b0", "3cc4d8"),
    "grey": ramp("1c1c1e", "4c4c50", "86868a", "bcbcc0", "f0f0f2"),
}


GLASS, CLOUD = "glass", "cloud"  # as a gloss
HUMAN = .07  # as the glow of human skin, eyes and visors: the game then leaves out the grain that it adds to a surface up close (lit_model.frag)
LASTING = .93  # as the glow of a CLOUD: it doesn't thin out while its sequence plays


class Material:
    """ramp: which of the sprite's colour ramps, a tuple of ramps that the sprite
    dithers together, or a list with the colours of each variant. glow shines in the dark; glow and gloss can be functions of the shade.
    relief: how much the surface's details stand out, 0 to 1. GLASS as gloss makes it
    see-through, and with a glow of 1 a soft ball of light or gas; parts of glass come
    last, with scene=False. CLOUD is a ball of smoke or fire that billows and thins
    out in the course of its sequence. grain: how worn, creased and scuffed it is.
    inks: for a ramp that joins several, where each begins and ends (0 to 1).
    even: the pattern only colours it and nothing stands out, as on polished metal."""

    def __init__(self, ramp, surface, glow=0.0, gloss=.3, relief=1.0, grain=1.0, inks=None, even=False):
        steady = lambda x: float(np.mean(x(np.array([.3, .6])))) if callable(x) else x
        self.polish = float(smooth(.25, .5, steady(gloss))) if gloss not in (GLASS, CLOUD) else 0
        # Glass, gas, light and eyes are clean.
        self.inks, self.even = inks, even
        self.grain = 0 if gloss in (GLASS, CLOUD) or relief == 0 else grain * max(1 - 1.5 * steady(glow), 0)
        self.ramp, self.surface, self.glow, self.gloss, self.relief = ramp, surface, glow, gloss, relief


def worn(p, polish):
    """What use does to a surface: how deep it is dented, and how stained, both
    around 0. Dull skin is leathery, with creases and pores; polished armour has
    scuffs that run along it, and grime in patches."""
    crease = lambda f, seed: 1 - np.abs(2 * noise(p * f, seed) - 1)
    leather = -.75 * crease(.034, 21) ** 5 - .5 * crease(.075, 22) ** 5 + .5 * (noise(p * .15, 23) - .5) + .3
    bent = p + 30 * (np.stack([noise(p * .012, s) for s in (24, 25, 26)], 1) - .5)
    scuffs = sum(-smooth(.80, .97, 1 - np.abs(2 * noise(bent * A(way) + s, s) - 1)) * smooth(.45, .65, noise(p * .016, s + 3))
                 for s, way in ((31, (.075, .009, .02)), (32, (.012, .08, .016))))
    pits = -smooth(.74, .84, noise(p * .085, 36))
    armour = .8 * scuffs + .5 * pits + .12
    stain = noise(p * .011, 27) + .6 * noise(p * A((.05, .014, .05)), 28) + .4 * noise(p * .05, 29) - 1
    return leather * (1 - polish) + armour * polish, stain


# ---- making ----

MOST = 65535 // 3  # the engine numbers the triangles' corners in 16 bits


class Creature:
    """linger: (ticks, poses) of what stays behind in the air when a dying monster
    trails this effect.
    sequences: the sprite's sequence -> (what it is, poses for its frames, or
    the number of the sequence that has them). With more poses than the sprite has
    frames, the engine spreads them over the same time: the first is the start, the
    last the end.
    others: given the mesh, other ways to show a sequence: its number -> a list of
    poses for each. The engine picks one for each creature, the same for its death
    as for its body, so give both as many, in the same order."""

    def __init__(self, name, title, collection, rig, parts, sequences, materials, scale=1.0, size=1024,
                 stays="", variants=None, detail=1.0, flash=None, linger=None, fineness=1, backdrop=False, first=False, varied=(), others=None):
        self.first = first  # a character of the first game, which has art and numbers of its own
        self.fineness = fineness  # how many times smaller than on a creature its scratches and pores are
        self.linger = linger
        self.make_others, self.others = others, {}
        self.varied = varied  # sequences that the game turns and sizes differently for each object, and rolls
        self.backdrop = backdrop  # hangs far off: always shows the viewer the same side and is not cut by walls, as its sprite
        self.name, self.title, self.collection, self.rig = name, title, collection, rig
        self.parts, self.sequences, self.materials = parts, sequences, materials
        self.scale, self.size, self.stays = scale, size, stays
        # (Burst, colour of its light on the creature, how far that reaches, or that by sequence), or a list of them
        self.flashes = flash if isinstance(flash, list) else [flash] if flash else []
        self.detail = detail  # share of the parts' triangles to keep
        self.sprite = Collection(collection, MARATHON if first else SHAPES)
        self.variants = variants or len(self.sprite.cluts)

    def main(self):
        options = argparse.ArgumentParser()
        options.add_argument("--out", default=PLUGIN_1 if self.first else PLUGIN)
        options.add_argument("--look")
        options.add_argument("--close", help="draws one frame, large, from four sides")
        options.add_argument("--frame", help="the frame for --close: sequence.frame")
        options.add_argument("--only", help="sequences to look at, such as 0,2", default="")
        options.add_argument("--poses", action="store_true", help="only writes the poses and the description, for the mesh and the skin as they are")
        options = options.parse_args()
        if options.poses:
            path = os.path.join(options.out, "models", self.name)
            with open(path + ".dim3") as fh:  # a rig that two models share may have got more bones since
                self.rig.names = re.findall(r'<Bone tag="(\w+)"', fh.read())
            return self.repose(options.out, PackedMesh(path + ".a1m", self.rig))
        sdf.DETAIL *= self.detail
        mesh = Mesh(self.parts())
        if len(mesh.t) > MOST:
            raise SystemExit(f"{len(mesh.t)} triangles; the engine can't count past {MOST}. Lower detail.")
        print(f"{self.name}: {len(mesh.t)} triangles, {len(mesh.v)} vertices")
        self.others = self.make_others(mesh) if self.make_others else {}
        skins = self.write(options.out, mesh)
        if options.look:
            only = [int(s) for s in options.only.split(",") if s]
            self.compare(options.look, mesh, skins, only)
        if options.close:
            k, f = (int(x) for x in (options.frame or f"{min(self.sequences)}.0").split("."))
            world = self.sequences[k][1][f]
            skin = skins[0]
            mesh.parts = None
            with ProcessPoolExecutor(mp_context=get_context("fork")) as pool:
                pictures = list(pool.map(_close, [(mesh, self.rig, world, skin, yaw, self.scale) for yaw in (0, -45, -90, 180)]))
            sheet = Image.new("RGB", (4 * 860, 860))
            for i, picture in enumerate(pictures):
                sheet.paste(picture, (i * 860, 0))
            sheet.save(options.close)

    def shows_solid(self, mesh, poses):
        """Does it show more than glass, light and gas in any pose?"""
        solid = np.array([m.gloss not in (GLASS, CLOUD) for m in self.materials])[mesh.m]
        return any((np.abs(mesh.posed(self.rig, w)[0][solid]).max(1) < 1e5).any() for w in poses) if solid.any() else False

    def own(self):
        """The sequences with poses of their own, and the place of each in the model."""
        own = {k: v for k, v in self.sequences.items() if not isinstance(v[1], int)}
        return own, {k: i for i, k in enumerate(own)}

    def poses(self):
        """All that the model holds, in order: its sequences, what lingers, and the other ways."""
        own, _ = self.own()
        return ([v[1] for v in own.values()] + ([self.linger[1]] if self.linger else []),
                [way for ways in self.others.values() for way in ways])

    def repose(self, out, mesh):
        self.others = self.make_others(mesh) if self.make_others else {}
        write_packed_poses(os.path.join(out, "models", f"{self.name}.a1p"), self.rig, sum(self.poses(), []))
        with open(os.path.join(out, f"{self.name}.mml")) as fh:
            before = fh.read()
        clear = {int(q) for q in re.findall(r'<seq_map seq="(\d+)" model_seq="\d+" solid="false"', before)}
        self.describe(out, float(re.search(r'skin_span="(\d+)"', before).group(1)), clear)
        print(f"{self.name}: {sum(len(p) for p in sum(self.poses(), []))} poses")

    def write(self, out, mesh):
        models = os.path.join(out, "models")
        os.makedirs(models, exist_ok=True)
        own, _ = self.own()
        write_dim3(os.path.join(models, f"{self.name}.dim3"), os.path.join(models, f"{self.name}-poses.dim3"),
                   mesh, self.rig, *self.poses())

        def paint(p, n, material, ao, edge, height=False):
            m = self.materials[material]
            v = m.surface(p, n, ao, edge)
            dent, stain = worn(p, m.polish)
            if height and m.even:
                return np.full_like(v, .5)
            if height:  # relief is for the pattern alone, so undo it here
                return v + m.grain * (.21 - .13 * m.polish) * dent / max(m.relief, .1)
            wear = 1 + m.grain * (.30 * dent + .26 * stain)
            if m.inks is None:
                return v * wear
            # Wear only moves a colour along its own ramp.
            low, high = A(m.inks)[np.argmin([np.abs(v - np.clip(v, *q)) for q in m.inks], axis=0)].T
            return low + np.clip((v - low) / (high - low) * wear, 0, 1) * (high - low)
        value, material, height = bake(mesh, self.size, paint)
        skins = []
        for i in range(self.variants):
            own_ramps = self.sprite.ramps(i)
            ramps = [m.ramp[i] if isinstance(m.ramp, list) else blend([own_ramps[r] for r in np.atleast_1d(m.ramp)]) for m in self.materials]
            skins.append(colour(value, material, ramps))
            # On a small skin, fire would tinge the steel beside it.
            skins[-1].save(os.path.join(models, f"{self.name}{i}.jpg"), quality=86, subsampling=0 if self.size < 1024 else 2)
        # Red: what shines in the dark. Green: gloss. Blue: how high the surface stands.
        of = lambda x: x(value) if callable(x) else np.full(value.shape, x, float)
        surface = np.zeros(value.shape + (3,))
        for k, m in enumerate(self.materials):
            here = material == k
            clear = m.gloss in (GLASS, CLOUD)
            surface[here, 0], surface[here, 1] = of(m.glow)[here], 1 if clear else np.minimum(of(m.gloss)[here], .92)
            surface[here, 2] = 1 if m.gloss == CLOUD else .5 + (height[here] - .5) * m.relief
        Image.fromarray((np.clip(surface, 0, 1) * 255).astype(np.uint8)).save(
            os.path.join(models, f"{self.name}-surface.jpg"), quality=88, subsampling=0)

        glass = any(m.gloss in (GLASS, CLOUD) for m in self.materials)
        clear = {k for k, (_, poses) in own.items() if glass and not self.shows_solid(mesh, poses)}
        self.describe(out, mesh.span() * self.fineness, clear)
        size = sum(os.path.getsize(os.path.join(models, f)) for f in os.listdir(models)
                   if f.startswith(self.name))
        print(f"{size / 1e6:.1f} MB")
        return skins

    def describe(self, out, span, clear):
        """The file that the engine reads. span: how many units the skin spans. clear: sequences that show nothing solid."""
        own, order = self.own()
        lines = ["<!--", f"  {self.title} as a 3D model in place of its sprites, collection {self.collection}.",
                 f"  Written by tools/enemies3d/{os.path.basename(sys.argv[0])}; see the README there for how it works."]
        lines += [f"  {self.stays}"] if self.stays else []
        glass = ' glass="true"' if any(m.gloss in (GLASS, CLOUD) for m in self.materials) else ""
        backdrop = ' backdrop="true"' if self.backdrop else ""
        linger = f' linger_seq="{len(own)}" linger="{self.linger[0]}"' if self.linger else ""
        lines += ["-->", "<marathon>", "  <opengl>",
                  f'    <model coll="{self.collection}" type="dim3" file="models/{self.name}.dim3"'
                  f' file1="models/{self.name}-poses.dim3"',
                  f'           lit="true" scale="{self.scale:g}" side="0" force_sprite_depth="true" skin_span="{span:.0f}"{glass}{backdrop}{linger}>']
        for k, (what, poses) in self.sequences.items():
            source = poses if isinstance(poses, int) else k
            how = ' solid="false"' if {k, source} & clear else ""
            how += ' varied="true"' if k in self.varied else ""
            lines.append(f'      <seq_map seq="{k}" model_seq="{order[source]}"{how}/>  <!-- {what} -->')
        place, shown = len(own) + bool(self.linger), [(order[k], k, poses) for k, (_, poses) in own.items()]
        for k, ways in self.others.items():
            for way in ways:
                lines.append(f'      <seq_map seq="{k}" model_seq="{place}"{" solid=" + chr(34) + "false" + chr(34) if k in clear else ""} other="true"/>')
                shown.append((place, k, way))
                place += 1
        for burst, colour_of, reach in self.flashes:
            for at_place, k, poses in shown:
                for f, world in enumerate(poses):
                    at = burst.lit(self.rig, world)
                    if at is not None:
                        x, y, z = TO_ENGINE @ at
                        red, green, blue = colour_of
                        lines.append(f'      <flash model_seq="{at_place}" frame="{f}" x="{x:.0f}" y="{y:.0f}" z="{z:.0f}" reach="{reach[k] if isinstance(reach, dict) else reach:g}"'
                                     f' red="{red:g}" green="{green:g}" blue="{blue:g}"/>')
        for i in range(self.variants):
            lines.append(f'      <skin clut="{i}" normal_image="models/{self.name}{i}.jpg"'
                         f' glow_image="models/{self.name}-surface.jpg"/>')
        lines += ["    </model>", "  </opengl>", "</marathon>"]
        with open(os.path.join(out, f"{self.name}.mml"), "w") as fh:
            fh.write("\n".join(lines) + "\n")

    def compare(self, path, mesh, skins, only=()):
        """Sprite above model, frame by frame, at the same scale."""
        tiles, heads = [], []
        for k, (what, poses) in self.sequences.items():
            if isinstance(poses, int) or (only and k not in only):
                continue
            views = self.sprite.sequence(k)
            frames = len(views[0])
            if len(poses) < frames:
                raise SystemExit(f"sequence {k} has {frames} frames, not {len(poses)}")
            if len(poses) > frames:  # the middle of each frame's time
                poses = [poses[int((f + .5) / frames * (len(poses) - 1))] for f in range(frames)]
            turns = {1: [0], 4: [0, 90], 5: [0, 45, 90, 180], 8: [0, 45, 90, 180]}[len(views)]
            for view, yaw in enumerate(turns):
                # Views come every 45 degrees (every 90 when there are four).
                at = yaw // (90 if len(views) == 4 else 45)
                if yaw in (45, 180) and k != min(self.sequences):
                    continue
                for f, world in enumerate(poses):
                    if len(views) == 5 and yaw > 0:
                        at = min(at, 4)
                    heads.append((k, yaw, f, views[at][f], what))
                    tiles.append((mesh, self.rig, world, skins[0], -yaw, self.scale / self.unit_px()))
        parts, mesh.parts = mesh.parts, None  # shapes can't go to the workers
        with ProcessPoolExecutor(mp_context=get_context("fork")) as pool:
            pictures = list(pool.map(_tile, tiles))
        mesh.parts = parts
        columns = 10
        sheet = Image.new("RGB", (TILE * columns, 2 * TILE * -(-len(tiles) // columns)), (90, 90, 90))
        pen = ImageDraw.Draw(sheet)
        for i, ((k, yaw, f, frame, what), picture) in enumerate(zip(heads, pictures)):
            x, y = i % columns * TILE, i // columns * 2 * TILE
            sprite, left, top = self.sprite.picture(frame)
            ground = GROUND
            back = Image.new("RGB", (TILE, TILE), (107, 107, 107))
            back.paste(sprite, (TILE // 2 + round(left / self.sprite.unit), ground - round(top / self.sprite.unit)), sprite)
            sheet.paste(back, (x, y))
            sheet.paste(picture, (x, y + TILE))
            pen.text((x + 3, y + 2), f"{k}.{f} {yaw}  {what}", fill="white")
            if f == 0 and yaw in (0, 90) and k in list(self.sequences)[:2]:
                a = np.any(np.abs(np.asarray(back).astype(int) - 107) > 0, -1)
                b = binary_closing(np.any(np.abs(np.asarray(picture).astype(int) - 107) > 2, -1), iterations=2)
                rows = [ground - round(h / self.sprite.unit) for h in range(60, 2000, 100)]
                widths = [(int(a[r].sum()), int(b[r].sum())) for r in rows if r > 0 and (a[r].any() or b[r].any())]
                print(f"{what} {yaw}: sprite area {a.sum()}, model {b.sum()}; widths upwards (sprite, model) {widths}")
        sheet.save(path)

    def unit_px(self):
        return self.sprite.unit


TILE, GROUND = 190, 160


def _tile(a):
    mesh, rig, world, skin, yaw, scale = a
    # draw() puts height `up` in the middle.
    big = draw(mesh, rig, world, skin, yaw, height=TILE * 2, width=TILE * 2, scale=scale * 2,
               up=(GROUND - TILE / 2) / scale)
    return big.resize((TILE, TILE), Image.BOX)


def _close(a):
    mesh, rig, world, skin, yaw, scale = a
    v = mesh.posed(rig, world)[0]
    v = v[np.abs(v).max(1) < 1e5]
    fit = min(2, 960 / max(np.ptp(v[:, 1]), 1.05 * np.ptp(v[:, 0]), 1.05 * np.ptp(v[:, 2])) / scale)
    return draw(mesh, rig, world, skin, yaw, height=860, width=860, scale=.84 * scale * fit, up=(v[:, 1].min() + v[:, 1].max()) / 2 - 12 / scale / fit)
