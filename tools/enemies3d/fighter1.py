"""The first game's Pfhor fighter, modelled after its sprites (its Shapes collection 9).

The same creature as fighter.py's, so its bones and moves come from there; its head, its
armour and its legs are drawn differently.
"""
import numpy as np

import fighter as later
import kit
from fighter import ACROSS, ARM, ARMOUR, BLADE, CLAW, EYE, GORE, HAZE, J, RIG, SHAFT, SKIN, SMOKE, SPARK, SPARK_AT, STAIN, TRAIL, TRUNK, ramp
from kit import Creature, Material, chain, gem, loft_y, mirrored, noise, sides, slim, smooth, tube
from rig import Part, turn
from sdf import both, box, bump, cone, cut, ellipsoid, place, union


def leg():
    """Bare and muscular, with a long spur that sweeps down behind the knee."""
    h, k, a = J["ThighL"], J["ShinL"], J["FootL"]
    thigh = tube([h + [2, 6, 0], h + [10, -60, 10], h + [8, -140, 10], k + [0, 22, 2]], [29, 34, 25, 17])
    knee = ellipsoid((19, 26, 23), k + [0, 2, 8])
    shin = tube([k, k + [3, -58, -10], k + [1, -140, -6], a + [0, 6, 0]], [18, 24, 13, 11.5])
    cord = tube([k + [10, 0, 18], k + [9, -80, 14], a + [2, 10, 10]], [6, 8, 4], 4)
    spur = chain([k + [0, -18, -14], k + [2, -44, -46], k + [3, -84, -72], k + [3, -122, -80]], [16, 13, 9, 2], 8)
    return union(thigh, knee, shin, cord, spur, k=11)


def leg_bones(p):
    k = J["ShinL"][1]
    side = np.where(p[:, 0] < 0, "R", "L")
    share = smooth(k + 34, k - 34, p[:, 1])
    share[(p[:, 2] < -30) & (p[:, 1] < k + 10)] = 1  # the spur
    return ["Thigh" + s for s in side], ["Shin" + s for s in side], share


def torso():
    """Bare at the throat and round the waist: ribs and cords show there."""
    ribs = union(ellipsoid((82, 88, 58), (0, 668, -4)), ellipsoid((40, 30, 30), (30, 706, 36)), ellipsoid((40, 30, 30), (-30, 706, 36)), cone((-78, 712, -6), (78, 712, -6), 32, 32), k=16)
    waist = loft_y([(500, 60, 44), (540, 46, 36), (590, 42, 33), (630, 60, 44)])
    cords = [cone((x * 40, 724, 26), (x * 11, 790, 22), 9, 7) for x in (-1, 1)]
    neck = union(cone((0, 715, -4), (0, 790, 6), 34, 23), *cords, k=8)
    return union(slim(union(ribs, waist, ellipsoid((66, 42, 46), (0, 508, -2)), k=16), TRUNK), neck, k=14)


def skull():
    """A smooth round cap, and a thin whip that hangs from the back of it."""
    dome = union(ellipsoid((45, 40, 54), (0, 846, -8)), ellipsoid((37, 40, 36), (0, 814, 14)), ellipsoid((30, 34, 30), (0, 800, -28)), k=16)
    whip = tube([(0, 846, -54), (0, 838, -80), (0, 818, -112), (0, 796, -146), (0, 786, -168)], [15, 8, 6, 5, 1.5])
    brow = tube([(-37, 838, 30), (-20, 853, 42), (0, 850, 46), (20, 853, 42), (37, 838, 30)], [6, 7, 7, 7, 6])
    sockets = [ellipsoid((16, 13, 15), (x, 832, 50)) for x in (-19, 19)] + [ellipsoid((11, 9, 11), (0, 808, 53))]
    return cut(union(dome, whip, brow, k=9), *sockets, k=4)


def eyes():
    return union(*[ellipsoid((7.6, 7.2, 8), at) for at in ((-18, 831, 40), (18, 831, 40), (0, 809, 45))])


def mask():
    """A smooth wedge over the mouth, down to the throat, on a strap round the head."""
    wedge = tube([(0, 800, 40), (0, 774, 52), (0, 738, 50)], [31, 32, 17])
    keel = cone((0, 798, 66), (0, 742, 64), 9, 6)
    strap = cut(place(ellipsoid((49, 8, 58)), at=(0, 789, -6)), ellipsoid((41, 20, 50), (0, 789, -6)), k=1)
    return cut(union(wedge, keel, strap, k=8), ellipsoid((62, 15, 46), (0, 818, 60)), k=5)


def tubes():
    """Thin breathing tubes: out of the mask, level past the neck and down into the shoulders."""
    line = tube([(24, 772, 46), (48, 784, 34), (76, 789, 12), (92, 780, -14), (88, 750, -34), (66, 722, -52)], [6.5] * 6, 6)
    left = bump(line, lambda p: 1.4 * np.sin((p[:, 2] - p[:, 0]) * .5))
    return union(left, mirrored(left))


def blade():
    """Broad leaves of crystal, folded round a long point."""
    at = later.on_staff
    leaves = [gem(at(664 + 16 * (i % 2), 24 * np.cos(a), 19 * np.sin(a)), 84, 25, 18, -11 * np.cos(a)) for i, a in enumerate(np.arange(4) * np.pi / 2 + .5)]
    return union(gem(at(702), 126, 38, 27), *leaves, k=2)


def cuirass():
    """A breastplate cut deep at the throat and drawn to a point over the belly; behind, a round pack over a jointed spine."""
    body = union(ellipsoid((106, 86, 72), (0, 672, -8)), ellipsoid((50, 60, 48), (0, 612, 8)), k=26)
    hollow = union(ellipsoid((92, 76, 58), (0, 672, -10)), ellipsoid((42, 60, 38), (0, 610, 6)), k=20)
    throat = union(ellipsoid((58, 62, 80), (0, 742, 70)), cone((0, 700, -4), (0, 830, 8), 56, 62), k=10)
    plate = cut(body, hollow, throat, lambda p: p[:, 1] - 574 - .42 * np.abs(p[:, 0]), k=6)
    keel = tube([(0, 672, 74), (0, 630, 68), (0, 590, 54)], [5, 12, 7])
    pack = union(ellipsoid((46, 62, 40), (0, 694, -72)), tube([(-22, 748, -84), (0, 762, -96), (22, 748, -92), (10, 732, -112), (-10, 736, -112)], [9, 10, 10, 8, 5]), k=7)
    spine = union(*[ellipsoid((33 - i * 3, 13, 17), (0, 622 - i * 21, -66 + i * 4)) for i in range(4)])
    return slim(union(plate, keel, pack, spine, k=7), TRUNK)


def pauldron():
    """A smooth round cap that slopes off the shoulder and flares at its rim."""
    s = J["UArmL"]
    cap = cut(union(ellipsoid((46, 46, 52), s + [2, 0, 0]), ellipsoid((36, 15, 48), s + [36, -28, 0]), k=12), ellipsoid((38, 44, 42), s + [0, -18, 0]),
              place(box((120, 60, 120), r=2), at=s + [0, -98, 0], rz=-14), k=5)
    ridge = tube([s + [-24, 40, 34], s + [14, 40, 30], s + [44, 4, 26], s + [62, -22, 20]], [5, 7, 7, 4])
    return union(cap, ridge, k=8)


def bracer():
    """A smooth drop, fattest at the elbow."""
    e, w = J["LArmL"], J["HandL"]
    return union(tube([e - ARM * 44, e - ARM * 12, e + ARM * 34, w - ARM * 36, w - ARM * 4], [6, 25, 31, 24, 15]),
                 tube([e - ARM * 30 + ACROSS * 20, e + ARM * 30 + ACROSS * 33, w - ARM * 20 + ACROSS * 20], [4, 7, 4]), k=9)


def loincloth():
    """A smooth belt with a short point in front and a broad one behind."""
    belt = both(ellipsoid((86, 76, 66), (0, 512, -4)), box((100, 32, 90), (0, 520, 0), r=8))
    front = loft_y([(372, 4, 5), (410, 17, 10), (460, 36, 14), (530, 62, 17)])
    back = loft_y([(420, 16, 10), (442, 34, 15), (474, 46, 19), (530, 66, 20)])
    return slim(union(belt, place(front, at=(0, 0, 46)), place(back, at=(0, 0, -50)), k=12), TRUNK)


def thigh_plate():
    """A long leaf down the outside of the thigh."""
    h = J["ThighL"]
    return cut(ellipsoid((27, 92, 31), h + [20, -98, 10]), ellipsoid((34, 124, 41), h + [-5, -98, 10]), k=4)


def parts():
    return [
        *sides(RIG, leg(), SKIN, leg_bones, voxel=5, keep=.30),
        *sides(RIG, later.foot(), SKIN, "Foot", voxel=4, keep=.24),
        *sides(RIG, later.claws(), SHAFT, "Foot", voxel=3.2, keep=.3),
        *sides(RIG, later.arm(), SKIN, later.arm_bones, voxel=5, keep=.32),
        *sides(RIG, later.hand(), SKIN, "Hand", voxel=3.6, keep=.2),
        Part(torso(), SKIN, later.torso_bones, voxel=5, keep=.34),
        Part(skull(), SKIN, "Head", voxel=3.4, keep=.24),
        Part(eyes(), EYE, "Head", voxel=2.4, keep=.35),
        Part(mask(), ARMOUR, "Head", voxel=3, keep=.18),
        Part(tubes(), ARMOUR, "Chest", voxel=3.2, keep=.36),
        Part(cuirass(), ARMOUR, "Chest", voxel=4.4, keep=.18),
        *sides(RIG, pauldron(), ARMOUR, "Chest", voxel=4, keep=.18),
        *sides(RIG, bracer(), ARMOUR, "LArm", voxel=4, keep=.24),
        Part(loincloth(), ARMOUR, "Pelvis", voxel=4.6, keep=.22),
        *sides(RIG, thigh_plate(), ARMOUR, "Thigh", voxel=4.4, keep=.34),
        Part(later.shaft(), SHAFT, "Staff", voxel=4, keep=.28),
        Part(later.collar(), CLAW, "Staff", voxel=3.4, keep=.22),
        Part(blade(), BLADE, "Staff", voxel=3.4, keep=.16),
        *kit.lumps((0, 672, -22), .8, GORE),
        Part(jets(), GORE, kit.twins("Splash"), voxel=6, keep=.3, scene=False),
        Part(pool(), STAIN, kit.twins("Puddle"), voxel=7, keep=.1, scene=False),
        *[Part(guts(i), GUTS, f"Gore{i}", voxel=6, keep=.3, scene=False) for i in range(5)],
        Part(spit(), SPARK, kit.twins("Shock"), voxel=3.4, keep=.5, scene=False),
        Part(ellipsoid((70, 70, 70), SPARK_AT), HAZE, kit.twins("Shock"), voxel=9, keep=.5, scene=False),
        *[Part(later.wisp(i), SMOKE, kit.twins(name), voxel=4, keep=.16, scene=False) for i, name in enumerate(TRAIL)],
    ]


GUTS = 11


def pool():
    """It bleeds out: a wide, thin pool with lobes, and a few drops beside it."""
    r = np.random.RandomState(5)
    out = []
    for x, z, a, b in ((0, 0, 190, 120), (-170, 30, 130, 62), (165, -20, 140, 70), (60, 105, 120, 60), (-70, -95, 110, 54), (260, 40, 60, 28), (-275, -10, 52, 24)):
        out.append(place(ellipsoid((a, 9, b)), at=(x, 4, z), ry=r.uniform(-14, 14)))
    for a in r.uniform(0, 6.28, 8):
        fat = r.uniform(9, 20)
        out.append(ellipsoid((fat * 1.6, 6, fat), np.array([np.cos(a) * r.uniform(300, 380), 3, np.sin(a) * r.uniform(170, 240)])))
    film = bump(union(*out, k=14), lambda p: 6 * np.sin(p[:, 0] * .05 + 1) * np.sin(p[:, 2] * .07))
    return lambda p: np.maximum(film(p), np.abs(p[:, 1] - 5) - 6)


def jets():
    """The blood spurts out in long thin jets that end in drops."""
    r = np.random.RandomState(7)
    out = [ellipsoid(r.uniform(12, 26, 3), r.uniform(-40, 40, 3)) for _ in range(6)]
    for i, z in enumerate(np.linspace(-.9, .97, 30)):
        way = np.array([np.cos(i * 2.4) * np.sqrt(1 - z * z), np.sin(i * 2.4) * np.sqrt(1 - z * z), z])
        far = r.uniform(170, 400)
        bend = r.uniform(-22, 22, 3)
        fat = r.uniform(4.5, 8.5)
        out.append(tube([way * 14, way * far * .5 + bend, way * far], [fat * 1.6, fat, fat * .55], 3))
        out += [ellipsoid((fat * k,) * 3, way * far * at + r.uniform(-8, 8, 3)) for at, k in ((1.02, 1.3), (1.13, .9))]
    return union(*out, k=6)


def guts(seed):
    """A loop of gut that a violent death throws out."""
    r = np.random.RandomState(20 + seed)
    at = np.array([0, 672, -22.0])
    turns = np.linspace(0, 1, 11)
    a, b = r.uniform(0, 6.28, 2)
    line = [at + [150 * (t - .5) + 34 * np.sin(9 * t + a), 26 * np.sin(12 * t + b), 58 * np.cos(9 * t + a)] for t in turns]
    return bump(tube(line, [13 + 3 * np.sin(5 * t + b) for t in turns], 6), lambda p: 1.6 * np.sin(p[:, 0] * .5))


def spit():
    """Green and blue light that crawls off the charge in jagged arms."""
    r = np.random.RandomState(9)
    out = []
    for i, z in enumerate(np.linspace(-.95, .95, 30)):
        way = np.array([np.cos(i * 2.4) * np.sqrt(1 - z * z), np.sin(i * 2.4) * np.sqrt(1 - z * z), z])
        far = 88 + 60 * r.uniform() ** 1.5
        out.append(tube([SPARK_AT + way * 40, SPARK_AT + way * far * .7 + r.uniform(-15, 15, 3), SPARK_AT + way * far + r.uniform(-12, 12, 3)], [11, 6, 2], 2))
    return union(*out, k=2)


# ---- moves: it holds the staff steeper and further forward, and leans less ----

later.GUARD.update(pelvis=(0, 412, -34), foot_l=(98, 0, 96), foot_r=(-112, 0, -70), chest=turn(4, -8), head=turn(2, 0), prop=(-46, 580, 158), prop_way=(-.36, .92, .1))
later.RUN.update(hips=turn(5), chest=turn(7), head=turn(2), prop_way=(.62, .77, .08))
for moved in (later.RAISED, later.STRUCK):
    moved.update({k: v for k, v in later.GUARD.items() if k in ("toes_l", "toes_r")})


# ---- skin ----

GREEN = ramp("010f08", "053a1f", "0b6737", "138049", "22a661", "2fc877", "39e48b", "b5ffd8")
CYAN = ramp("00161a", "00363e", "005f6c", "00879b", "009cb2", "00b0c9", "7fe8f6", "ffffff")
BONE = ramp("16140f", "3d3b2d", "7a765a", "9c9673", "b7b087", "cfc99f", "dad5b4", "f6f3e4")
CHARGE = ramp("001418", "00606c", "00a0b4", "f0c89a", "fff4e0")
SPIT = ramp("00303a", "007f92", "1fb98c", "6fe8b8", "d8fff0")
LIGHT = ramp("5a3414", "b8783c", "f0c890", "fff0d0", "ffffff")
GUT = ramp("2a1408", "5c3118", "8f5630", "b87b4a", "d99e6c", "f0c096", "ffe2c4", "fff4e4")
# The other ranks wear other colours; their blades glow green.
COLOURS = [(GREEN, CYAN)] + later.VARIANTS[1:4]


def hide(p, n, ao, edge):
    """Pale and smooth over long muscles, brown where the light doesn't reach."""
    v = .56 + .34 * (noise(p * [.10, .015, .10], 4) - .5) + .22 * (noise(p * .02, 1) - .5) + .08 * n[:, 1] + .12 * n[:, 2]
    v = v * (.80 + .20 * smooth(60, 330, p[:, 1]) + .12 * smooth(735, 790, p[:, 1]))
    around = np.minimum(np.linalg.norm((np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1) - [18, 831, 48]) / [17, 14, 26], axis=1), np.linalg.norm((p - [0, 809, 50]) / [15, 11, 26], axis=1))
    v = v * (.12 + .88 * smooth(.75, 1.25, around))  # the eyes lie in dark hollows
    return np.clip(v + .2 * (edge - .5), 0, 1) * (.04 + .96 * smooth(.3, 1.0, ao) ** 1.6)


def shell(p, n, ao, edge):
    """Smooth lacquer, light above and dark below."""
    return np.clip(kit.lacquer(p, n, ao, edge) * (.72 + .46 * n[:, 1] + .20 * n[:, 2]), 0, .95)


def materials():
    out = list(later.MATERIALS)
    out[SKIN] = Material([BONE] * 4, hide, gloss=.26, relief=.5, grain=.4)
    out[ARMOUR] = Material([c[0] for c in COLOURS], shell, gloss=lambda v: .34 + .30 * v, relief=.35, grain=.5)
    out[BLADE] = Material([c[1] for c in COLOURS], kit.level(kit.crystal, 0, .72), glow=lambda v: .15 * v, gloss=.7)
    out[CLAW] = Material([c[0] for c in COLOURS], kit.level(kit.horn, .3, 1), gloss=lambda v: .30 + .30 * v)
    out[SHAFT] = Material([later.WOOD] * 4, kit.level(kit.grain, 0, .28), gloss=.25)
    out[EYE] = Material([later.RED] * 4, kit.level(kit.eye, .18, .5), glow=.4, gloss=.65, relief=0)
    out[SPARK] = Material([SPIT] * 4, kit.level(later.crackle, .3, .8), glow=.8, gloss=.2, relief=0)
    out[HAZE] = Material([LIGHT] * 4, kit.level(later.crackle, .42, .78), glow=1, gloss=kit.GLASS, relief=0)
    out.append(Material([GUT] * 4, kit.wet, gloss=.6))
    out[SMOKE] = Material([CHARGE] * 4, kit.level(later.crackle, .2, .6), glow=kit.LASTING, gloss=kit.CLOUD, relief=0)
    return out


def sequences():
    return {k: v for k, v in later.sequences().items() if k != 12}


if __name__ == "__main__":
    Creature("fighter", "The first game's Pfhor fighter", 9, RIG, parts, sequences(), materials(), scale=.88, first=True,
             stays="The blood splash (8), the bolt (9) and its explosions (10, 11) stay sprites.", detail=1.3, flash=(later.SHOCK, (.5, .48, .32), 300)).main()
