"""The guns as the player holds them: the same ones that lie around to be picked up (items.py), made
smaller and turned so that they lie along +y with their top at +z, the right hand's side at +x and
the middle of the handle a little below the origin (see LIES in player.py).
"""
import numpy as np

import items
import kit
from kit import A, Material, noise
from sdf import cut

HANDLE = A([0, -4.0, -10])  # where the middle of each handle is


class Gun:
    """size: how many units a pixel of the pickup's picture is here. at, way: the middle of its handle in that
    picture, and which way that runs downwards. mirror: swaps its sides. thin: {piece: share of its thickness, or
    that as a function of the picture's pixels}, as hands close around slim handles. cuts: {piece: what to take away,
    as a function of the picture (items.Side)}. drop: pieces to leave out. voxel, keep: how finely it is cut and the share of
    triangles that stays, or those by piece; haste: {piece: how roughly they are merged (see sdf.py)}. fine: {piece: its share of the skin}. more: what else there is, as in parts()."""

    def __init__(self, make, size, at, way=(0, 1), mirror=False, thin=(), cuts=(), drop=(), voxel=2.4, keep=.15, haste=(), fine=(), more=()):
        self.side, pieces = make()
        self.k, self.at, self.hand = size / self.side.px, self.side.at(*at), 1 if mirror else -1
        self.turn = A([[0, 0, self.hand], [-1, 0, 0], [0, 1, 0]], float)  # from the picture to here
        self.way = self.up(*way)
        self.thin, self.more, self.cuts = dict(thin), more, {i: f(self.side) for i, f in dict(cuts).items()}
        self.fine, self.haste = dict(fine), dict(haste)
        self.pieces = [(i, *q) for i, q in enumerate(pieces) if i not in drop]
        self.voxel, self.keep = (q if isinstance(q, dict) else {None: q} for q in (voxel, keep))

    def spot(self, x, y, z=0.0):
        """Where a pixel of the picture is on this gun."""
        return tuple(self.turn @ (self.side.at(x, y, z) - self.at) * self.k + HANDLE)

    def up(self, across, down):
        """Up a handle that runs this way down in the picture."""
        v = self.turn @ A([-across, down, 0], float)
        return tuple(v / np.linalg.norm(v))

    def turned(self, profile, y, z=0.0, sides=12):
        """A mesh of something round along the gun: profile [(x, radius)] in pixels, from the front backwards."""
        at = self.spot(0, y, z)
        return lathe([(self.spot(x, y)[1], max(r, 0) * self.k * self.side.px) for x, r in reversed(profile)], (at[0], at[2]), sides)

    def hoop(self, x, y, radius, thick, axis=0, around=12, sides=5):
        """A mesh of a ring, in pixels; axis 0: one looks through it from the side of the gun, 1: along the gun."""
        scale = self.k * self.side.px
        a, b = (g.ravel() for g in np.meshgrid(np.arange(around + 1) * 2 * np.pi / around, np.arange(sides + 1) * 2 * np.pi / sides, indexing="ij"))
        i, j = (1, 2) if axis == 0 else (2, 0)
        way = np.zeros((len(a), 3))
        way[:, i], way[:, j] = np.cos(a), np.sin(a)
        n = way * np.cos(b)[:, None]
        n[:, axis] = np.sin(b)
        v = way * radius * scale + n * thick * scale + A(self.spot(x, y))
        k = (np.arange(around)[:, None] * (sides + 1) + np.arange(sides)).ravel()
        t = np.concatenate([np.stack([k, k + sides + 1, k + sides + 2], 1), np.stack([k, k + sides + 2, k + 1], 1)])
        face = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        if (face * n[t[:, 0]]).sum() < 0:
            t = t[:, ::-1]
        return v.astype(np.float32), n.astype(np.float32), t

    def brick(self, x0, y0, x1, y1, half, z=0.0, bevel=.4):
        """A mesh of a box, in pixels."""
        scale = self.k * self.side.px
        return block((half * scale, (x1 - x0) / 2 * scale, (y1 - y0) / 2 * scale), A(self.spot((x0 + x1) / 2, (y0 + y1) / 2, z)), bevel * scale)

    def back(self, p, thin=1.0):
        q = ((p - HANDLE) @ self.turn) / self.k + self.at
        if callable(thin):
            x, y, _ = self.side.pixels(q)
            thin = thin(x, y)
        q[:, 2] /= thin
        return q

    def parts(self):
        """[(shape, colours, surface, how, voxel, keep, fine)], each shape around the origin; a surface wants points there too."""
        out = []
        for i, f, colours, surface, how in self.pieces:
            t = self.thin.get(i, 1.0)
            if i in self.cuts:
                f = cut(f, self.cuts[i])

            def shape(p, f=f, t=t):
                return f(self.back(p, t)) * self.k * (.6 if callable(t) else min(t, 1.0))

            def painted(p, n, ao, edge, surface=surface, t=t):
                # So small, all of it is near an edge: don't let it look worn all over.
                return surface(self.back(p, t), n @ self.turn, ao, np.minimum(edge, .5))
            shape.haste = self.haste.get(i, 3)
            out.append((shape, colours, painted, {k: v for k, v in how.items() if k != "voxel"}, self.voxel.get(i, self.voxel[None]), self.keep.get(i, self.keep[None]), self.fine.get(i, 1.0)))
        return out + [(*q, None, None, 1.0) for q in (self.more(self) if callable(self.more) else self.more)]


def lathe(profile, centre, sides=14):
    """A mesh turned around the line along y through centre (x, z): profile [(y, radius)], the outside first and then
    inwards. Rounder for its few triangles than a shape that is cut and simplified."""
    v, n, t = [], [], []
    a = np.arange(sides + 1) * 2 * np.pi / sides
    ring = np.stack([np.cos(a), np.zeros(sides + 1), np.sin(a)], 1)
    for (y0, r0), (y1, r1) in zip(profile, profile[1:]):
        out = A([r0 - r1, y1 - y0], float) / np.hypot(r0 - r1, y1 - y0)      # along y, and away from the axis
        k = len(v) * (sides + 1)
        for y, r in ((y0, r0), (y1, r1)):
            v.append(ring * r + [centre[0], y, centre[1]])
            n.append(ring * out[1] + [0, out[0], 0])
        for i in range(sides):
            quad = [(k + i, k + sides + 1 + i, k + sides + 2 + i), (k + i, k + sides + 2 + i, k + i + 1)]
            t += [q for q, r in zip(quad, (r1, r0)) if r > .01]
    return np.concatenate(v).astype(np.float32), np.concatenate(n).astype(np.float32), np.array(t, int)


def joined(*meshes):
    base = np.cumsum([0] + [len(m[0]) for m in meshes])
    return tuple(np.concatenate([m[i] + (base[k] if i == 2 else 0) for k, m in enumerate(meshes)]) for i in range(3))


def barrels(gun, axes, radius, back, deep, colours, tone, gloss, sides, more=()):
    """Open in front: axes: (row, depth) of each in the picture; back: where they end there; deep: how far one looks in."""
    r, tubes, at = radius * gun.k * gun.side.px, [], []
    for row, depth in axes:
        x, y, z = gun.spot(.5, row, depth)
        tubes.append(lathe([(gun.spot(back, 0)[1], 0), (gun.spot(back, 0)[1], r), (y - 1.2, r), (y, r - 1.2), (y, r * .84), (y - 1.2, r * .80), (y - deep, r * .80), (y - deep, 0)], (x, z), sides))
        at.append((x, z))
    mouth = y

    def surface(p, n, ao, edge):
        inside = (np.min([np.hypot(p[:, 0] - x, p[:, 2] - z) for x, z in at], axis=0) < r * .9) & (p[:, 1] < mouth - 1)
        v = kit.level(kit.metal, *tone)(p * 1.6, n, ao, np.minimum(edge, .45))
        return np.where(inside, .03 + .25 * np.clip((p[:, 1] - mouth) / 40 + 1, 0, 1) ** 2, v)
    return joined(*tubes, *more), colours, surface, dict(gloss=gloss, relief=0, grain=.06)


def tubes(gun):
    """The launcher's two barrels, with a cap at the back."""
    return [barrels(gun, ((6.3, 3.0), (13.8, -3.7)), 5.05, 144.2, 60, items.IRON, (.22, .8), .55, 16)]


def pair(gun):
    """The shotgun's two barrels, with the flat part in between their back halves and the band round their front."""
    flat, band = gun.brick(20, .9, 34, 3.4, 2.3, bevel=.2), gun.brick(1.8, .2, 3.4, 7.4, 6.1, bevel=.6)
    return [barrels(gun, ((3.7, -2.9), (3.7, 2.9)), 3.1, 34, 30, items.STEELBLUE, (.06, .6), .62, 11, (flat, band))]


def scope(gun):
    """The magnum's: a long tube with a dark lens in either end, its knob, and the rings around the triggers."""
    y = 4.2
    tube = gun.turned([(1.4, 0), (1.4, 3.3), (0, 3.3), (0, 4.1), (23.6, 4.1), (23.6, 3.3), (25.6, 3.3), (25.6, 4.3), (36, 4.3), (36, 3.3), (34.8, 3.3), (34.8, 0)], y, sides=10)
    fixed = joined(tube, gun.brick(22.9, -1, 26.3, 2, 1.7), gun.brick(23, 2.6, 26.2, 5.8, 5.2), gun.brick(2.4, 7.4, 21, 10.6, 1.9, bevel=0), gun.brick(26, 8, 35, 10.6, 1.9, bevel=0))
    front, back = gun.spot(1, y)[1], gun.spot(35.2, y)[1]

    def coat(p, n, ao, edge):
        glass = (np.abs(n[:, 1]) > .8) & ((p[:, 1] > front - 6) | (p[:, 1] < back + 6)) & (np.hypot(p[:, 0], p[:, 2] - gun.spot(0, y)[2]) < 3.3 * gun.k * 6)
        return np.where(glass, lay(1, .35 + .25 * noise(p * .2, 3)), lay(0, kit.level(kit.lacquer, .06, .5)(p, n, ao, np.minimum(edge, .5))))
    colours, lay, lies = items.inks(items.BLUED, items.ramp((14, 4, 30), (60, 30, 120), (120, 90, 200)))
    rings = joined(*[gun.hoop(x, y, 4.1, .66, around=11, sides=4) for x, y in ((28, 26.6), (37.3, 26.6), (42, 31.8))], gun.brick(32, 23.6, 33.2, 29, .7, bevel=0), gun.brick(39.6, 23.6, 41, 28, .7, bevel=0))
    return [(fixed, colours, coat, dict(gloss=.6, relief=0, grain=.08, inks=lies)),
            (rings, items.BLUED, kit.level(kit.metal, .1, .75), dict(gloss=.55, relief=0, grain=.3))]


def receiver(gun):
    """The submachine gun's: a small tube on top of a larger one, a ring sight in front and a stub at the back."""
    main = gun.turned([(45, 0), (45, 5.7), (87, 5.7), (87, 6.1), (90.6, 6.1), (91.4, 5.2), (91.4, 0)], 18.3, sides=13)
    slim = gun.turned([(45.6, 0), (45.6, 2.75), (85.6, 2.75), (85.6, 3.1), (88.4, 3.1), (89.6, 1.8), (90, 0)], 12.2, sides=9)
    sight = [gun.hoop(48.2, 4.6, 4.3, .66, axis=1, sides=4), gun.brick(45.8, 8.4, 50.6, 11, 2.6), gun.brick(47.8, 4.6, 48.6, 9, .45, bevel=0),
             gun.brick(76.6, 5.4, 84, 10.4, 2.4, bevel=.7)]
    return [(joined(main, slim, *sight), items.STEELBLUE, lambda p, n, ao, edge: kit.level(kit.lacquer, .08, .68)(p, n, ao, np.minimum(edge, .5)), dict(gloss=.6, relief=0, grain=.08))]


def block(half, centre, bevel=3.0):
    """A mesh of a box whose edges are cut off."""
    half, corners = A(half, float), {}
    if not bevel:
        faces = [[(half * (A(c) * 2 - 1) + centre) for c in [tuple(e if q == i else (u if q == (i + 1) % 3 else w) for q in range(3)) for u, w in ((0, 0), (1, 0), (1, 1), (0, 1))]]
                 for i in range(3) for e in (0, 1)]
        return flat(faces, centre)
    for c in np.ndindex(2, 2, 2):
        way = A(c) * 2 - 1
        for i in range(3):      # each corner once on each of its three faces
            corners[(*c, i)] = (half - bevel * (np.arange(3) != i)) * way + centre
    faces = []
    for i in range(3):
        j = (i + 1) % 3
        for end in (0, 1):
            at = lambda b, c, face: corners[tuple(end if q == i else b if q == j else c for q in range(3)) + (face,)]
            faces.append([at(0, 0, i), at(1, 0, i), at(1, 1, i), at(0, 1, i)])
            for b in (0, 1):    # the edge between this face and the next axis's
                faces.append([at(b, 0, i), at(b, 1, i), at(b, 1, j), at(b, 0, j)])
    faces += [[corners[(*c, i)] for i in range(3)] for c in np.ndindex(2, 2, 2)]
    return flat(faces, centre)


def flat(faces, centre):
    """A mesh of flat faces, each a list of corners, around centre."""
    v, n, t = [], [], []
    for face in faces:
        face = A(face, float)
        way = np.cross(face[1] - face[0], face[2] - face[0])
        if way @ (face.mean(0) - centre) < 0:
            face, way = face[::-1], -way
        k = sum(map(len, v))
        v.append(face), n.append(np.repeat([way / np.linalg.norm(way)], len(face), 0))
        t += [(k, k + i, k + i + 1) for i in range(1, len(face) - 1)]
    return np.concatenate(v).astype(np.float32), np.concatenate(n).astype(np.float32), np.array(t, int)


slim = lambda x0, x1, y0, y1, t, soft=2: lambda x, y: 1 - (1 - t) * kit.smooth(0, soft, np.minimum(np.minimum(x - x0, x1 - x), np.minimum(y - y0, y1 - y)))

MAGNUM = Gun(items.magnum, 2.7, (53.4, 33), (6, 20), thin={4: .8}, drop=(3, 6, 7), voxel=1.7, keep={None: .15, 0: .12}, more=scope)
# Nothing of the white frame is left around the wooden grip, so that the hand fits: the first finger goes through the slot
# above it (Alex), the others close around the wood.
FUSION = Gun(items.fusion, 2.9, (48.7, 24.2), (3, 13), thin={0: slim(28, 66, 4, 46, .66, 7), 2: .82, 3: .42}, cuts={0: lambda s: s.slab([(43.6, 19.4), (60, 19.4), (62, 32.4), (45, 32.4)], 20, r=.1)}, voxel={None: 1.8, 2: 1.4}, keep={None: .15, 0: .12}, fine={0: 1.8})
RIFLE = Gun(items.rifle, 3.1, (90, 29), (5.5, 15), voxel=2.6, keep={None: .17, 2: .11}, haste={2: 7})
LAUNCHER = Gun(items.launcher, 3.05, (85.4, 30.6), (1, 4), mirror=True, drop=(0, 1, 2, 3), voxel=2.2, keep={None: .15, 5: .07}, fine={10: 1.6}, more=tubes)
# The tanks and the hose are on the player's back (see tank() in player.py).
FLAMER = Gun(items.flamethrower, 3.4, (42, 37), (3, 16), thin={4: .85}, cuts={3: lambda s: s.block(48, 30, 70, 60, 20)}, drop=(5, 6, 7), voxel={None: 2.2, 0: 1.8})
ALIEN = Gun(items.alien, 3.5, (90, 22.8), (4, 14), thin={5: .86}, voxel={None: 3.0, 5: 2.2, 6: 1.4, 7: 1.5}, keep={None: .15, 5: .24, 6: .3, 7: .3})
SHOTGUN = Gun(items.shotgun, 3.2, (80, 21), (5, 9), thin={6: slim(70, 90, 8, 34, .68)}, drop=(0,), voxel=2.4, keep={None: .15, 1: .12, 5: .08}, more=pair)
SMG = Gun(items.smg, 3.4, (82, 40), (9, 20), thin={6: .75}, drop=(2, 3), voxel=2.4, more=receiver)
TAKEN = {"Magnum": MAGNUM, "Magnum2": MAGNUM, "Fusion": FUSION, "Rifle": RIFLE, "Rocket": LAUNCHER, "Flamer": FLAMER, "Alien": ALIEN,
         "Shotgn": SHOTGUN, "Shotgn2": SHOTGUN, "Smg": SMG}
MUZZLES = {name: gun.spot(-1, y) for name, gun, y in (
    ("Magnum", MAGNUM, 14.4), ("Magnum2", MAGNUM, 14.4), ("Fusion", FUSION, 15), ("Rifle", RIFLE, 9.2), ("Rocket", LAUNCHER, 10), ("Flamer", FLAMER, 22.4),
    ("Alien", ALIEN, 12.4), ("Shotgn", SHOTGUN, 3.7), ("Shotgn2", SHOTGUN, 3.7), ("Smg", SMG, 15.4))}


def materials(names, rest):
    """What the guns are made of, each in all eight players' versions. rest(names, p): the points as seen from that gun's origin."""
    out, where = [], {}
    for gun in dict.fromkeys(TAKEN[n] for n in names):
        own = [n for n in names if TAKEN[n] is gun]
        where[gun] = len(out)
        for _, colours, surface, how, *_ in gun.parts():
            out.append(Material(colours * 8 if len(colours) == 1 else colours, lambda p, n, ao, edge, f=surface, own=own: f(rest(own, p), n, ao, edge), **how))
    return out, where
