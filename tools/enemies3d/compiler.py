"""The S'pht compiler, modelled after its sprites (Shapes collection 16)."""
import numpy as np

import kit
from kit import A, Burst, Creature, Material, chain, loft_y, rest, sides
from rig import Part, Skeleton, noise, turn
from sdf import both, bump, cone, cut, ellipsoid, place, torus, union

SHELL, ROBE, GEM, EYE, FRAME, POT, FLASH = range(7)

# ---- bones ----

GEM_AT = A([0, 705, 158.0])
MUZZLE = Burst("Flash", 18, GEM_AT, fold=(0, 0, 1), forward=-.3)
HINGE = (0, 720, -78)
RIG = Skeleton({"Body": (None, (0, 720, 0)), "Head": ("Body", (0, 790, -20)), "Braid": ("Body", (0, 930, -80)), "RobeL": ("Body", HINGE), "RobeR": ("Body", HINGE),
                "HemL": ("RobeL", (150, 420, 20)), "HemR": ("RobeR", (-150, 420, 20)), "Pot": ("Body", (0, 640, 20))}
               | MUZZLE.bones("Body"))

# ---- shapes ----


def helmet():
    """A smooth, pointed egg that leans over the gem."""
    egg = union(ellipsoid((94, 104, 118), (0, 858, 14)), ellipsoid((66, 80, 80), (0, 826, 76)), ellipsoid((58, 60, 60), (0, 916, -10)), k=50)
    rim = [chain([(x * .9, 836, -40), (x, 826, 30), (x * .72, 806, 104)], [13, 13, 10], 6) for x in (-96, 96)]
    slots = [ellipsoid((16, 13, 34), (x, 848, 66)) for x in (-84, 84)]
    return cut(union(egg, *rim, k=8), *slots, k=4)


def eyes():
    return union(*[ellipsoid((9, 9, 10), (s * x, 848, z)) for s in (-1, 1) for x, z in ((88, 48), (83, 66), (74, 84))])


def collar():
    """Plates around the neck that come down to a V in front."""
    ring = place(torus(98, 27, axis=1), at=(0, 812, -26), rx=10)
    front = [chain([(x * 104, 812, 20), (x * 84, 780, 96), (x * 46, 744, 134)], [26, 24, 13], 12) for x in (-1, 1)]
    inner = [chain([(x * 60, 800, 96), (x * 22, 764, 140)], [17, 11], 8) for x in (-1, 1)]
    gap = both(ellipsoid((90, 60, 80), (0, 850, 90)))
    return union(cut(ring, gap, k=6), *front, *inner, k=9)


def shoulder():
    egg = place(ellipsoid((66, 50, 62)), at=(152, 786, -14), rz=-28)
    lip = place(torus(52, 9, axis=1), at=(166, 760, -14), rz=-28)
    return union(egg, lip, k=6)


HULL = loft_y([(40, 172, 118, 30), (120, 176, 120, 28), (420, 172, 118, 30), (560, 184, 126, 34), (620, 190, 128, 36), (700, 180, 104, 20), (770, 126, 80, 6)], power=2.4)


def folds(p):
    """Long pleats in front, hanging bows at the back."""
    around = np.arctan2(p[:, 0], p[:, 2] - 30)
    front = np.clip(np.cos(around) + .35, 0, 1)
    hang = np.clip((640 - p[:, 1]) / 240, 0, 1)
    pleats = 7 * np.sin(np.abs(p[:, 0]) * .115 + .8 * np.sin(p[:, 1] * .006)) * front * (.35 + .65 * hang)
    bows = 7 * np.sin((p[:, 1] - .0034 * p[:, 0] ** 2) * .075) * np.clip(-np.cos(around), 0, 1) * np.clip((p[:, 1] - 260) / 200, 0, 1)
    gather = 8 * np.exp(-((p[:, 1] - 610) / 40) ** 2) * front
    return pleats + bows + gather


def robe():
    """The left half, hollow. The halves swing open like doors."""
    outer = bump(HULL, folds)
    inner = lambda p: outer(p) + 14
    below = lambda p: p[:, 1] - 95 + .32 * (p[:, 2] - 20) - 8 * np.sin(p[:, 0] * .05)
    neck = ellipsoid((120, 40, 84), (0, 782, 4))
    return cut(both(outer, lambda p: -7 - p[:, 0]), inner, below, neck, k=4)


def robe_bones(p):
    return ["RobeL"] * len(p), ["HemL"] * len(p), kit.smooth(-560, -260, -p[:, 1])


def gem():
    return ellipsoid((31, 54, 22), GEM_AT)


def frame():
    ring = lambda p: np.hypot((np.hypot(p[:, 0] / 33, (p[:, 1] - GEM_AT[1]) / 57) - 1) * 38, p[:, 2] - GEM_AT[2] + 6) - 8
    core = chain([(0, 780, 40), (0, 700, 60), (0, 600, 30), (0, 520, 20)], [54, 48, 38, 26], 16)
    rods = [cone((x, 600, 40), (x * 1.1, 494, 34), 5, 5) for x in (-34, 34)]
    return union(ring, core, *rods, cone(GEM_AT, (0, 700, 80), 22, 30), k=6)


def pot():
    """What hangs inside: a ribbed vessel on two jointed rods."""
    vessel = both(ellipsoid((76, 140, 74), (0, 505, 26)), lambda p: p[:, 1] - 505)
    ribs = bump(vessel, lambda p: 2.5 * np.sin(p[:, 1] * .42))
    lid = place(torus(66, 10, axis=1), at=(0, 505, 26))
    joints = [ellipsoid((13, 11, 13), (x, y, 40)) for x in (-30, 30) for y in (520, 556, 600)]
    return union(ribs, lid, *joints, *[cone((x, 510, 40), (x, 610, 40), 7, 7) for x in (-30, 30)], k=4)


def braid():
    path = A([(0, 946, -48), (0, 910, -104), (0, 820, -132), (0, 720, -128), (0, 610, -122)])
    t = np.linspace(0, 4, 17)
    beads = [ellipsoid((15, 13, 15), [np.interp(k, range(5), path[:, i]) for i in range(3)]) for k in t]
    tails = [cone((x * .5, 606, -122), (x, 566, -122), 9, 7) for x in (-10, 10)]
    return union(*beads, *tails, k=2)


def parts():
    return [
        Part(helmet(), SHELL, "Head", voxel=4.6, keep=.2),
        Part(eyes(), EYE, "Head", voxel=2.6, keep=.25),
        Part(collar(), SHELL, "Body", voxel=4.6, keep=.22),
        *sides(RIG, shoulder(), SHELL, "Body", voxel=4.6, keep=.22),
        *sides(RIG, robe(), ROBE, robe_bones, voxel=5.4, keep=.17),
        Part(gem(), GEM, "Body", voxel=3.4, keep=.25),
        Part(frame(), FRAME, "Body", voxel=4.4, keep=.22),
        Part(pot(), POT, "Pot", voxel=4, keep=.18),
        Part(braid(), SHELL, "Braid", voxel=4, keep=.2),
        *MUZZLE.parts(FLASH, 130, 17, voxel=4, keep=.2),
    ]


# ---- poses ----

def pose(open_=0.0, flash=0.0, sway=0.0, **moves):
    """open_: 0 shut, 1 wide open."""
    wide = min(open_ * 1.0, 1)
    door = lambda s: turn(4 * sway, s * 66 * wide)
    hem = lambda s: turn(5 * sway + 4 * wide, -s * 10 * wide)
    w = rest(RIG, **{"RobeL": (door(1), (0, 0, -10 * wide)), "RobeR": (door(-1), (0, 0, -10 * wide)), "HemL": hem(1), "HemR": hem(-1),
                     "Braid": turn(3 * sway), "Pot": turn(-4 * sway), **moves})
    MUZZLE.place(RIG, w, flash, 6)
    return w


def sequences():
    return {0: ("idle", [pose()]), 1: ("attacking", [pose(.2, sway=-1), pose(.45, .35), pose(1, 1.0), pose(.25, sway=-1)]),
            2: ("dying", [pose(.22, Head=turn(-8)), pose(.5, .35, Head=turn(-16)), pose(1, 1.0, Head=turn(-24))]),
            3: ("moving", [pose(sway=1), pose(sway=.3)]), 7: ("being hit", [pose(.22, sway=-1, Head=turn(-12, 10))])}


def silk(p, n, ao, edge):
    big, fine = noise(p * .015, 1), noise(p * [.2, .03, .2], 3)
    return (.60 + .26 * (big - .5) + .16 * (fine - .5) + .5 * np.clip(edge - .5, 0, 1)) * (.06 + .94 * ao ** 1.8)


MATERIALS = [
    Material(0, kit.level(kit.lacquer, .1, 1.1), gloss=lambda v: .3 + .4 * v),
    Material(4, silk, gloss=.3),
    Material(3, kit.level(kit.crystal, .2, .95), glow=.5, gloss=1.0),
    Material(2, kit.eye, glow=.7, gloss=.9),
    Material(0, kit.level(kit.metal, 0, .4), gloss=.5),
    Material(0, kit.level(kit.lacquer, .25, 1.25), gloss=.6),
    Material(5, kit.bright, glow=1.0, gloss=.1),
]

if __name__ == "__main__":
    Creature("compiler", "The S'pht compiler", 16, RIG, parts, sequences(), MATERIALS, stays="Its bolts (4), their bursts (5) and its own burst (6) stay sprites.", detail=1.4).main()
