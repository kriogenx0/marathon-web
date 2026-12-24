"""The Pfhor cyborg on tracks, modelled after its sprites (Shapes collection 31)."""
import numpy as np

import kit
from kit import A, Biped, Burst, Creature, Material, chain, fold, loft_y, scatter, sides
from rig import Part, Skeleton, noise, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, torus, union

SKIN, STEEL, TRACK, BLADE, HOSE, LIGHT, LAMP, GORE, FLAME = range(9)

# ---- bones ----

ARM = unit([.20, -.98, .04])
SHOULDER, UPPER, FORE = (172, 700, -20), 180, 150
WRIST_R = A(SHOULDER) * [-1, 1, 1] + ARM * [-1, 1, 1] * (UPPER + FORE)
WAY_R = ARM * [-1, 1, 1]
MUZZLE = Burst("Flash", 12, WRIST_R + WAY_R * 118, fold=tuple(WAY_R), forward=.1)
BODY = Biped(pelvis=(0, 430, 0), chest=(0, 500, 0), head=(0, 750, 0), hip=(40, 420, 0), thigh=100, shin=100,
             shoulder=SHOULDER, upper=UPPER, fore=FORE, fist=30, arm=ARM,
             more=MUZZLE.bones("HandR") | {"Base": (None, (0, 0, 0)), "Crust": ("Base", (0, 0, 0)), "Hoses": ("Base", (0, 0, 0)), "Blaze": (None, (0, 0, 0))} | kit.gore_bones((0, 620, 0)))
RIG = Skeleton(BODY.bones)
J = RIG.joint
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]

# ---- shapes, for the creature's left; the right is mirrored ----


def torso():
    hull = loft_y([(400, 34, 34, 0), (440, 56, 46, 6), (500, 66, 50, 8), (570, 86, 62, 4), (650, 118, 76, 0), (715, 122, 70, -6), (760, 60, 46, -8)])
    chest = [ellipsoid((62, 48, 36), (x, 676, 56)) for x in (-56, 56)]
    ribs = [chain([(x * 104, y, 20), (x * 70, y - 18, 58), (x * 26, y - 6, 66)], [9, 10, 8], 5) for x in (-1, 1) for y in (610, 578, 546)]
    muscles = [ellipsoid((22, 24, 16), (x, y, 52)) for x in (-22, 22) for y in (468, 512)]
    collar = cone((-150, 716, -14), (150, 716, -14), 40, 40)
    blades = [ellipsoid((50, 66, 30), (x, 660, -58)) for x in (-62, 62)]
    spine = cone((0, 440, -56), (0, 760, -76), 11, 9)
    return cut(union(hull, *chest, *ribs, *muscles, collar, *blades, k=20), spine, k=16)


def head():
    skull = union(ellipsoid((58, 66, 74), (0, 884, 0)), ellipsoid((44, 50, 46), (0, 846, 36)), k=26)
    neck = chain([(0, 740, -14), (0, 790, 4), (0, 836, 20)], [48, 36, 38], 18)
    cords = [chain([(x, 740, 24), (x * .7, 790, 38), (x * .8, 836, 50)], [13, 11, 9], 8) for x in (-28, 28)]
    hollows = [ellipsoid((15, 22, 14), (x, 876, 66)) for x in (-26, 26)]
    return cut(union(skull, neck, *cords, k=12), *hollows, k=9)


def upper_arm():
    cap = ellipsoid((50, 54, 54), S + [4, 0, 0])
    plate = place(box((26, 58, 42), r=20), at=S + ARM * 98 + [16, 0, 0], rz=11)
    core = cone(S, E, 36, 30)
    stub = cone(S + ARM * 70, S + ARM * 62 + [58, 22, -30], 20, 17)
    band = [place(torus(41, 8, axis=1), at=S + ARM * d, rz=11) for d in (52, 142)]
    return union(cap, plate, core, stub, *band, k=9)


def forearm():
    joint = ellipsoid((42, 42, 42), E)
    core = cone(E, W, 32, 36)
    casing = place(box((30, 56, 44), r=16), at=E + ARM * 88 + [10, 0, 0], rz=11)
    hose = chain([E + [0, 20, -34], E + ARM * 60 + [0, 0, -58], W + [0, 0, -34]], [11, 11, 11], 5)
    return union(joint, core, casing, hose, k=9)


def scythe():
    """The bone blade on the back of the forearm."""
    line = [E + ARM * 90 + [36, 0, 8], W + ARM * 20 + [58, 0, 14], W + ARM * 90 + [54, 0, 26], W + ARM * 158 + [18, 0, 36]]
    return chain(line, [23, 26, 18, 2], 12)


def hand():
    return union(ellipsoid((30, 30, 34), W + ARM * 14), *[chain([W + ARM * 24 + [0, 0, z], W + ARM * 58 + [8, 0, z * 1.5], W + ARM * 88 + [-6, 0, z * 1.2]], [12, 10, 4], 4) for z in (-20, 0, 20)], k=7)


def gun():
    """Built onto the right arm in place of a hand."""
    at = lambda d, x=0.0, z=0.0: WRIST_R + WAY_R * d + [x, 0, z]
    drum = cone(at(-6), at(44), 40, 38)
    pipes = [cone(at(40, 20 * np.cos(a), 20 * np.sin(a)), at(104, 20 * np.cos(a), 20 * np.sin(a)), 10, 10) for a in (0, 2.1, 4.2)]
    barrel = cone(at(40), at(122), 17, 14)
    return cut(union(drum, *pipes, barrel, k=5), cone(at(104), at(140), 8, 9), k=2)


def base():
    """The carriage."""
    hull = loft_y([(24, 100, 150, -70), (90, 156, 196, -66), (160, 166, 206, -70), (215, 146, 170, -60), (262, 74, 96, -30)], power=2.5)
    cheeks = [ellipsoid((56, 62, 60), (x, 92, 112)) for x in (-66, 66)]
    brow = [ellipsoid((38, 32, 34), (x, 158, 126)) for x in (-86, 86)]
    arch = ellipsoid((40, 56, 120), (0, 4, 120))
    ridge = chain([(0, 262, -120), (0, 236, -230), (0, 130, -282), (0, 20, -250)], [36, 44, 44, 30], 24)
    slot = ellipsoid((38, 124, 46), (0, 128, -308))
    plates = [chain([(x * 20, 256, 60), (x * 120, 222, 10), (x * 134, 206, -160)], [16, 20, 18], 10) for x in (-1, 1)]
    return cut(union(hull, *cheeks, *brow, ridge, *plates, k=26), arch, slot, k=10)


def strip():
    return ellipsoid((31, 116, 34), (0, 128, -288))


def lamps():
    return union(*[ellipsoid((19, 17, 14), at) for at in ((-86, 160, 154), (86, 160, 154), (-86, 196, -246), (86, 196, -246))])


def track():
    """Rounded triangle seen from the side, leaning in at the top."""
    corners = A([(46, 118), (46, -196), (142, -40)])  # y, z

    def outline(p):
        q = np.stack([p[:, 1], p[:, 2]], 1)
        inside = np.full(len(p), -1e9)
        for i in range(3):
            a, b = corners[i], corners[(i + 1) % 3]
            along = b - a
            out = unit([along[1], -along[0]])
            if out @ (corners.mean(0) - a) > 0:
                out = -out
            inside = np.maximum(inside, (q - a) @ out)
        near = np.min([np.linalg.norm(q - (a + np.clip(((q - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)[:, None] * (b - a)), axis=1)
                       for a, b in ((corners[i], corners[(i + 1) % 3]) for i in range(3))], axis=0)
        return np.where(inside < 0, -near, near) - 45

    middle = lambda p: p[:, 0] - (212 - .28 * p[:, 1])
    lugs = lambda p: 5 * np.clip(np.sin((p[:, 2] * .9 + np.where(p[:, 2] > -40, -1, 1) * p[:, 1] * .8) * .19) * 3, -1, 1)
    belt = lambda p: np.maximum(outline(p) - lugs(p), np.abs(middle(p)) - 44) * .8
    hollow = lambda p: np.maximum(outline(p) + 20, np.abs(middle(p) - 46) - 14)
    wheels = [lambda p, y=y, z=z, r=r: np.maximum(np.hypot(p[:, 1] - y, p[:, 2] - z) - r, np.abs(middle(p) - 20) - 20) for y, z, r in
              ((46, 104, 25), (46, 30, 25), (46, -50, 25), (46, -128, 25), (46, -184, 25), (124, -40, 27))]
    return union(cut(belt, hollow, k=3), *wheels, k=3)


def hoses(cut_off=False):
    r = np.random.RandomState(7)
    out = []
    for a in (25, 70, 115, 160, 205, 250, 295, 340):
        s, c = np.sin(np.radians(a)), np.cos(np.radians(a))
        top, low = A([s * 36, 470, c * 26]), A([s * 116, 232, c * 96 - 20])
        middle = A([s * r.uniform(118, 150), r.uniform(350, 390), c * r.uniform(90, 116) - 8])
        line = [low, low + [0, 60, 0], (low + [0, 60, 0] + middle) / 2 + [s * 16, 10, c * 16], middle]
        if cut_off:
            line = [low, low + [0, 60, 0], low + [s * 20, 60 + r.uniform(20, 130), c * 20]]
        else:
            line += [(middle + top) / 2 + [s * 14, 26, c * 14], top]
        out.append(chain(line, [16] * len(line), 9))
    ribbed = bump(union(*out), lambda p: 2.6 * np.sin(p[:, 1] * .44))
    return ribbed if cut_off else union(ribbed, chain([(0, 240, -20), (0, 440, 0)], [54, 34], 5), k=6)


def crust():
    """What bursts out over the carriage when it dies."""
    skin = base()
    film = both(lambda p: skin(p) - 9, lambda p: -skin(p) - 8, lambda p: (.50 - noise(p * .022, 5)) * 110 - .25 * (p[:, 1] - 130))
    return union(film, hoses(True), ellipsoid((96, 46, 100), (0, 262, -30)), k=10)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        Part(torso(), SKIN, "Chest", voxel=5.4, keep=.22),
        Part(head(), SKIN, "Head", voxel=4.4, keep=.22),
        *two(upper_arm(), STEEL, "UArm", voxel=4.8, keep=.2),
        *two(forearm(), STEEL, "LArm", voxel=4.8, keep=.2),
        *two(scythe(), BLADE, "LArm", voxel=4.4, keep=.22),
        Part(hand(), STEEL, "HandL", voxel=4.2, keep=.2),
        Part(gun(), STEEL, "HandR", voxel=4, keep=.2),
        Part(base(), STEEL, "Base", voxel=6.4, keep=.2),
        Part(strip(), LIGHT, "Base", voxel=5, keep=.24),
        Part(lamps(), LAMP, "Base", voxel=4, keep=.24),
        *two(track(), TRACK, "Base", voxel=5.4, keep=.2),
        Part(hoses(), HOSE, fold("Hoses", "Pelvis", (0, 1, 0), 300, 450), voxel=5, keep=.24),
        *MUZZLE.parts(FLAME, 170, 24, voxel=5, keep=.2),
        Part(crust(), GORE, "Crust", voxel=6, keep=.16, scene=False),
        Part(kit.splash(1.5), FLAME, "Blaze", voxel=9, keep=.16, scene=False),
        *kit.gore((0, 620, 0), 1.1, GORE),
    ]


# ---- poses ----

def pose(flash=0.0, gores=None, crust=False, blaze=None, gone=(), **body):
    w = BODY.pose(RIG, **{"pelvis": (0, 430, 0), "foot_l": (40, 180, 0), "foot_r": (-40, 180, 0), "elbow_l": (1, -.2, -.6), "elbow_r": (-1, -.2, -.6), **body})
    w["Base"] = (turn(), A([0, 0, 0], float))
    kit.carry(RIG, w, "Crust")
    kit.carry(RIG, w, "Hoses")
    MUZZLE.place(RIG, w, flash, 20)
    scatter(RIG, w, gores)
    if not crust:
        kit.put_away(RIG, w, "Crust")
    w["Blaze"] = kit.AWAY if blaze is None else (turn(*blaze[1]), A(blaze[0], float))
    kit.put_away(RIG, w, *gone)
    return w


REST = dict(hand_l=(232, 400, 60), hand_r=(-232, 400, 60))
AIM = dict(chest=turn(4, 14), hand_r=(-70, 668, 285), elbow_r=(-1, -.5, 0), hand_l=(10, 604, 190), elbow_l=(1, -.4, .1), head=turn(2))


def roll():
    return [pose(**{**REST, "hips": turn(s * 2), "chest": turn(3 * s, 3 * s), "hand_l": (228, 404, 60 + 40 * s), "hand_r": (-228, 404, 60 - 40 * s)}) for s in (0, 1, -1)]


def fire(flash):
    return pose(**{**AIM, "hand_r": (-70, 668 + 6 * (flash > 0), 285 - 18 * (flash > 0)), "flash": flash})


TOP = ("Hoses", "Chest", "Pelvis", *(f"Gore{i}" for i in range(5)), "UArmL", "UArmR", "Head")


def die():
    hurt = dict(chest=turn(-12, 10), head=turn(-24), hand_l=(280, 480, 60), hand_r=(-280, 480, 60))
    return [pose(gores="bleed", **hurt),
            pose(gores="bleed", blaze=((90, 640, 60), (0, 40)), **{**hurt, "chest": turn(-20, 20)}),
            pose(gores="bleed", crust=True, blaze=((-40, 660, 40), (40, 90)), **{**hurt, "chest": turn(-30, 34), "head": turn(-50)}),
            pose(crust=True, blaze=((0, 620, 0), (80, 150)), gone=TOP, **REST), pose(crust=True, blaze=((0, 520, -20), (120, 30)), gone=TOP, **REST), wreck()]


def wreck():
    w = pose(crust=True, gone=TOP, **REST)
    w["Head"] = (turn(-60, -40, 40), A([-230, 100, 200.0]))
    w["Puddle"] = w["Puddle2"] = (turn(), A([0, 0, 0], float))
    return w


def sequences():
    return {0: ("idle", [pose(**REST)]), 1: ("moving", roll()), 2: ("firing", [fire(0), fire(1.0)]), 3: ("dying", die()),
            4: ("breathing fire", [fire(0), fire(0), fire(1.0), fire(.8)]), 5: ("dead", [wreck()])}


def skin(p, n, ao, edge):
    """Pale, with dark sores."""
    sores = np.clip((noise(p * .024, 12) - .70) * 7, 0, 1)
    return (.55 * kit.lacquer(p, n, ao, edge) + .5 * kit.flesh(p, n, ao, edge)) * (1 - .6 * sores)


def rusty(p, n, ao, edge):
    return kit.lacquer(p, n, ao, edge) * (.86 - .5 * np.clip((noise(p * .02, 9) - .55) * 4, 0, 1))


MATERIALS = [
    Material(2, skin, gloss=.25),
    Material(4, rusty, gloss=lambda v: .25 + .45 * v),
    Material(5, kit.level(kit.metal, .02, .6), gloss=.2),
    Material(2, kit.level(kit.horn, .1, 1.0), gloss=.4),
    Material(4, kit.level(kit.lacquer, 0, .55), gloss=.5),
    Material(7, kit.level(kit.eye, .1, .85), glow=.8, gloss=.8),
    Material(4, kit.level(kit.bright, .3, 1.1), glow=.6, gloss=.8),
    Material(9, kit.level(kit.wet, .05, .95), gloss=.7),
    Material(8, lambda p, n, ao, edge: .30 + .75 * noise(p * .02, 6), glow=1.0, gloss=.1),
]

if __name__ == "__main__":
    Creature("cyborg", "The cyborg", 31, RIG, parts, sequences(), MATERIALS, stays="Its grenade (6), the flames (7) and the splash (8) stay sprites.", detail=1.25).main()
