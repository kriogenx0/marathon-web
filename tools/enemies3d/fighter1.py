"""The first game's Pfhor fighter, modelled after its sprites (its Shapes collection 9).

The same creature as fighter.py's, so its bones and moves come from there; its head, its
armour and its legs are drawn differently.
"""
import numpy as np

import falls
import fighter as later
import kit
from fighter import ACROSS, ARM, ARMOUR, BLADE, BODY, CLAW, EYE, GORE, HAZE, J, SHAFT, SKIN, SMOKE, SPARK, SPARK_AT, STAIN, TRAIL, TRUNK, ramp
from kit import Creature, Material, chain, gem, loft_y, mirrored, noise, sides, slim, smooth, tube
from rig import Part, Skeleton, turn
from sdf import both, box, bump, cone, cut, ellipsoid, place, union


RIG = Skeleton(BODY.bones)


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
    s = J["UArmL"]  # bare shoulders, that fill the caps
    round_ = [ellipsoid((31, 38, 36), s * [x, 1, 1] + [-3 * x, -6, 0]) for x in (-1, 1)]
    return union(slim(union(ribs, waist, ellipsoid((66, 42, 46), (0, 508, -2)), k=16), TRUNK), neck, *round_, k=14)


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
    """A smooth wedge over the mouth, down to the throat, worn over the jaw."""
    wedge = tube([(0, 800, 40), (0, 774, 52), (0, 738, 50)], [31, 32, 17])
    keel = cone((0, 798, 66), (0, 742, 64), 9, 6)
    return cut(union(wedge, keel, k=8), ellipsoid((62, 15, 46), (0, 818, 60)), ellipsoid((60, 90, 40), (0, 790, -10)), k=2)


def tubes():
    """Thin breathing tubes: out of the mask, level past the neck and down into the shoulders."""
    line = tube([(24, 772, 46), (48, 784, 34), (76, 789, 12), (92, 780, -14), (88, 750, -34), (66, 722, -52)], [6.5] * 6, 6)
    left = bump(line, lambda p: 1.4 * np.sin((p[:, 2] - p[:, 0]) * .5))
    return union(left, mirrored(left))


def blade():
    """One large crystal, and four smaller ones that stand round it, each clear of the next."""
    at = later.on_staff
    around = [place(gem((0, 28, 0), 86, 28, 19), rx=13 * np.sin(a), rz=-13 * np.cos(a), at=at(628, 25 * np.cos(a), 25 * np.sin(a))) for a in np.arange(4) * np.pi / 2 + np.pi / 4]
    return union(gem(at(704), 134, 31, 31), *around, k=0)


def cuirass():
    """Armour worn over the ribs: a breastplate cut deep at the throat and drawn to a point over the belly, and
    a yoke across the shoulders with a round pack on it, drawn to a point too. Below both the body is bare."""
    body = union(ellipsoid((108, 86, 74), (0, 672, -8)), ellipsoid((50, 60, 50), (0, 612, 8)), k=22)
    hollow = union(ellipsoid((91, 80, 57), (0, 668, -10)), ellipsoid((40, 70, 36), (0, 606, 6)), k=16)
    throat = union(ellipsoid((58, 62, 80), (0, 742, 70)), cone((0, 700, -4), (0, 830, 8), 56, 62), k=10)
    plate = cut(body, hollow, throat, lambda p: p[:, 1] - 588 - .50 * np.abs(p[:, 0]), k=1.5)
    plate = cut(plate, lambda p: np.maximum(np.abs(p[:, 2] + 12) - 4.5, p[:, 1] - 690), k=1.5)  # front and back are two plates
    keel = tube([(0, 672, 76), (0, 636, 70), (0, 606, 58)], [5, 11, 6])
    yoke = both(ellipsoid((128, 46, 34), (0, 716, -52)), lambda p: 662 + .34 * np.abs(p[:, 0]) - p[:, 1])
    yoke = cut(yoke, ellipsoid((86, 70, 44), (0, 690, -14)), k=2)
    pack = union(ellipsoid((44, 60, 40), (0, 698, -78)), tube([(-22, 750, -88), (0, 762, -98), (22, 750, -94), (10, 734, -114), (-10, 738, -114)], [9, 10, 10, 8, 5]), k=4)
    plug = union(*[ellipsoid((27 - i * 4, 11, 15), (0, 634 - i * 19, -70 + i * 5)) for i in range(2)])
    return slim(union(plate, keel, yoke, pack, plug, k=2.5), TRUNK)


def pauldron():
    """A hard cap on the shoulder, open below, with a thick lip that stands off the arm."""
    s = J["UArmL"]
    cap = cut(union(ellipsoid((47, 47, 54), s + [2, 0, 0]), ellipsoid((40, 15, 52), s + [38, -27, 0]), k=9), ellipsoid((32, 42, 38), s + [-2, -22, 0]),
              place(box((120, 60, 120), r=1), at=s + [0, -98, 0], rz=-14), k=1.5)
    ridge = tube([s + [-24, 40, 34], s + [14, 40, 30], s + [44, 4, 26], s + [64, -22, 20]], [5, 7, 7, 4])
    return union(cap, ridge, k=5)


def bracer():
    """A hard drop strapped to the outside of the forearm, fattest at the elbow; the arm lies bare on the inside."""
    e, w = J["LArmL"], J["HandL"]
    out = union(tube([e - ARM * 44, e - ARM * 12, e + ARM * 34, w - ARM * 36, w - ARM * 4], [7, 27, 33, 26, 16]),
                tube([e - ARM * 30 + ACROSS * 21, e + ARM * 30 + ACROSS * 35, w - ARM * 20 + ACROSS * 21], [4, 7, 4]), k=6)
    bed = tube([e - ARM * 60 - ACROSS * 24, e + ARM * 10 - ACROSS * 27, w + ARM * 20 - ACROSS * 20], [22, 25, 20])
    return cut(out, bed, k=1.5)


def loincloth():
    """A belt that stands off the hips, with a short point in front and a broad plate behind."""
    belt = both(ellipsoid((90, 76, 70), (0, 506, -4)), box((104, 29, 94), (0, 513, 0), r=5))
    belt = cut(belt, ellipsoid((66, 70, 46), (0, 528, -4)), k=1.5)
    front = loft_y([(372, 4, 5), (410, 17, 10), (460, 36, 14), (530, 62, 17)])
    back = loft_y([(410, 22, 10), (420, 34, 14), (474, 46, 18), (520, 58, 19)])
    return slim(union(belt, place(front, at=(0, 0, 48)), place(back, at=(0, 0, -54)), k=4), TRUNK)


def thigh_plate():
    """A long leaf down the outside of the thigh."""
    h = J["ThighL"]
    return cut(ellipsoid((31, 92, 33), h + [20, -98, 10]), ellipsoid((34, 124, 41), h + [-5, -98, 10]), k=1.2)


def parts():
    return [
        *sides(RIG, leg(), SKIN, leg_bones, voxel=5, keep=.30),
        *sides(RIG, later.foot(), SKIN, "Foot", voxel=4, keep=.24),
        *sides(RIG, later.claws(), SHAFT, "Foot", voxel=3.2, keep=.3),
        *sides(RIG, later.arm(), SKIN, later.arm_bones, voxel=5, keep=.32),
        *sides(RIG, hand(), SKIN, "Hand", voxel=2.4, keep=.2),
        Part(torso(), SKIN, later.torso_bones, voxel=5, keep=.34),
        Part(skull(), SKIN, "Head", voxel=3.4, keep=.24),
        Part(eyes(), EYE, "Head", voxel=2.4, keep=.35),
        Part(mask(), ARMOUR, "Head", voxel=3, keep=.18),
        Part(tubes(), ARMOUR, "Chest", voxel=3.2, keep=.36),
        Part(cuirass(), ARMOUR, "Chest", voxel=4.4, keep=.18),
        *sides(RIG, pauldron(), ARMOUR, "Chest", voxel=4, keep=.26),
        *sides(RIG, bracer(), ARMOUR, "LArm", voxel=4, keep=.24),
        Part(loincloth(), ARMOUR, "Pelvis", voxel=4.6, keep=.22),
        *sides(RIG, thigh_plate(), ARMOUR, "Thigh", voxel=4.4, keep=.34),
        Part(later.shaft(), SHAFT, "Staff", voxel=4, keep=.28),
        Part(later.collar(), CLAW, "Staff", voxel=3.4, keep=.22),
        Part(blade(), BLADE, "Staff", voxel=3.4, keep=.16),
        *[Part(gush(i), GORE, f"Gore{i}", voxel=7, keep=.22, scene=False) for i in range(5)],
        Part(kit.splat(1.3, rx=-90), GORE, kit.twins("Splash"), scene=False),
        Part(pool(), STAIN, kit.twins("Puddle"), voxel=7, keep=.1, scene=False),
        *[Part(guts(i), GUTS, f"Gore{i}", voxel=6, keep=.3, scene=False) for i in range(5)],
        # The charge is light, not a thing: a white heart, a warm glow round it and a green one round that.
        Part(ellipsoid((74, 84, 74), SPARK_AT), HEART, kit.twins("Shock"), voxel=7, keep=.5, scene=False),
        Part(ellipsoid((104, 110, 104), SPARK_AT), HAZE, kit.twins("Shock"), voxel=11, keep=.5, scene=False),
        Part(spit(), SPARK, kit.twins("Shock"), voxel=3.4, keep=.4, scene=False),
        Part(ellipsoid((138, 142, 138), SPARK_AT), AURA, kit.twins("Shock"), voxel=16, keep=.5, scene=False),
        *[Part(flare(i), HEART if i < 3 else HAZE if i < 7 else AURA, kit.twins(name), voxel=9, keep=.4, scene=False) for i, name in enumerate(TRAIL[:12])],
        *[Part(later.wisp(i), SMOKE, kit.twins(name), voxel=4, keep=.16, scene=False) for i, name in enumerate(TRAIL) if i % 2 or i > 11],
    ]


GUTS, HEART, AURA = 11, 12, 13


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


def hand():
    """Three long, bony fingers and a thumb closed round the staff, with gaps between them."""
    w, arm, up = later.J["HandL"], later.ARM, later.ACROSS
    grip = w + arm * later.FIST
    palm = union(ellipsoid((15, 15, 31), w + arm * 17 + up * 11), cone(w - arm * 10, w + arm * 12, 13, 15), k=8)
    out = []
    for i, z in enumerate((-25, 0, 25)):
        far = 27 + 2 * (i == 1)
        ring = [grip + arm * (far * np.cos(t)) + up * (far * np.sin(t)) + [0, 0, z * (1 - .10 * k)] for k, t in enumerate((2.35, 1.35, .25, -.85, -1.85))]
        out.append(chain(ring, [8, 7.6, 7, 6.2, 3.2], 1))  # drawn to a claw
        out += [ellipsoid((9.6,) * 3, ring[1]), ellipsoid((8.8,) * 3, ring[2]), ellipsoid((7.6,) * 3, ring[3])]  # knuckles
        out.append(cone(w + arm * 10 + up * 12 + [0, 0, z * .5], ring[0], 7, 8))
    thumb = chain([w + arm * 8 - up * 6 + [0, 0, 24], grip - arm * 14 - up * 29 + [0, 0, 33], grip + arm * 12 - up * 31 + [0, 0, 26], grip + arm * 27 - up * 17 + [0, 0, 20]], [10, 8.6, 7.4, 3.4], 2)
    return union(palm, union(*out, k=1.2), thumb, k=3)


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


def gush(seed):
    """What bursts out in a violent death: a ragged clot of blood that throws out thick tongues."""
    r = np.random.RandomState(40 + seed)
    at = np.array([0, 672, -22.0])
    out = [ellipsoid(r.uniform(26, 48, 3), at + r.uniform(-40, 40, 3)) for _ in range(5)]
    for i, z in enumerate(np.linspace(-.9, .9, 11)):
        way = np.array([np.cos(i * 2.4 + seed) * np.sqrt(1 - z * z), .55 * np.sin(i * 2.4 + seed) * np.sqrt(1 - z * z), z])
        far = r.uniform(90, 205)
        end = at + way * far
        out += [tube([at + way * 20, at + way * far * .55 + r.uniform(-20, 20, 3), end], [24, 11, 5], 6), ellipsoid((r.uniform(7, 14),) * 3, end)]
    return bump(union(*out, k=14), lambda p: 5 * (noise(p * .05, 3) - .5))


def guts(seed):
    """A loop of gut that a violent death throws out."""
    r = np.random.RandomState(20 + seed)
    at = np.array([0, 672, -22.0])
    turns = np.linspace(0, 1, 11)
    a, b = r.uniform(0, 6.28, 2)
    line = [at + [250 * (t - .5) + 46 * np.sin(9 * t + a), 40 + 40 * np.sin(12 * t + b), 84 * np.cos(9 * t + a)] for t in turns]
    return bump(tube(line, [18 + 3 * np.sin(5 * t + b) for t in turns], 6), lambda p: 1.6 * np.sin(p[:, 0] * .5))


def spit():
    """Thin sparks that crawl out of the light, crooked, some of them forked."""
    r = np.random.RandomState(9)
    out = []
    for i, z in enumerate(np.linspace(-.9, .9, 15)):
        way = np.array([np.cos(i * 2.4) * np.sqrt(1 - z * z), np.sin(i * 2.4) * np.sqrt(1 - z * z), z])
        far = 84 + 92 * r.uniform() ** 1.6
        line = [SPARK_AT + way * 46] + [SPARK_AT + way * far * u + r.uniform(-17, 17, 3) for u in (.62, .8, 1)]
        out.append(tube(line, [7, 6, 4.5, 2.5], 2))
        if i % 2:
            out.append(tube([line[2], line[2] + way * 24 + r.uniform(-32, 32, 3)], [4.5, 2.5], 2))
    return union(*out, k=2)


def flare(i):
    """What hangs in the air behind the blow: soft light, drawn out along its way, hot near the blade."""
    return ellipsoid((40 - 1.4 * i, 66, 40 - 1.4 * i), SPARK_AT)


# ---- moves: it holds the staff steeper and further forward, and leans less ----

later.GUARD.update(pelvis=(0, 412, -34), foot_l=(98, 0, 96), foot_r=(-112, 0, -70), chest=turn(4, -8), head=turn(2, 0), prop=(-46, 580, 158), prop_way=(-.36, .92, .1))
later.RUN.update(hips=turn(5), chest=turn(7), head=turn(2), prop_way=(.62, .77, .08))
for moved in (later.RAISED, later.STRUCK):
    moved.update({k: v for k, v in later.GUARD.items() if k in ("toes_l", "toes_r")})


def dying_hard():
    """It bursts: blood and guts fly to all sides, and the body comes apart."""
    out = [later.pose(**later.REEL)]
    for t, y, lean in ((.25, 440, -14), (.5, 350, -22), (.75, 200, -40)):
        up = 1 - t
        gores = [np.array([x * (.55 + t), 520 * up + h * up + 24, z * (.55 + t) - 40]) for x, h, z in ((210, 90, 60), (-200, 130, 40), (10, 260, -70), (80, -60, 170), (-110, 20, -170))]
        gores.append(np.array([0, 600 * up + 40, -50 - 40 * t]))
        apart = [("Chest", (-70 * t, 90 * t, -60 * t), turn(-30 * t, 40 * t, 25 * t)),
                 ("Head", (110 * t, 190 * t * up, 80 * t), turn(-110 * t, 60 * t, 40 * t)),
                 ("UArmL", (190 * t, 130 * t - 200 * t * t, 60 * t), turn(40 * t, 90 * t, -60 * t)),
                 ("UArmR", (-170 * t, 170 * t - 240 * t * t, 30 * t), turn(-60 * t, 10, 70 * t)),
                 ("ShinL", (90 * t, 110 * t - 150 * t * t, 90 * t), turn(70 * t, 20 * t)),
                 ("ThighR", (-120 * t, 60 * t - 60 * t * t, -20 * t), turn(-40 * t, -30 * t, -40 * t))]
        out.append(later.pose(pelvis=(0, y, -60), hips=turn(lean), chest=turn(lean - 14), head=turn(-30), foot_l=(110, 0, 50), foot_r=(-110, 0, -30),
                              prop=(-300 - 120 * t, 560 * up + 30, 60), prop_way=(-.9, .7 * (1 - 1.2 * t), .2), hand_l=(290, 640 * up + 40, 20), hand_r=(-270, 640 * up + 40, 20),
                              gores=gores, apart=[(n, np.array(m, float), a) for n, m, a in apart]))
    return out + [remains()]


def remains(yaw=0.0):
    """What is left: the trunk in two halves and the limbs, strewn over blood and guts."""
    w = later.pose(**kit.lying(yaw, .3))
    q = turn(yaw=yaw)
    for name, r, at in (("Pelvis", turn(-84, 50), (60, 58, 90)), ("Chest", turn(-70, -40, 20), (-90, 66, -90)), ("Head", turn(-20, 30, 15), (-20, 70, 60)),
                        ("UArmL", turn(80, 30, 60), (240, 30, -60)), ("UArmR", turn(80, -60, 0), (-260, 30, -60)),
                        ("ThighL", turn(-60, 80), (120, 44, 20)), ("ShinL", turn(-88, 60), (250, 28, 170)), ("ThighR", turn(-86, -70), (-110, 40, 130)), ("ShinR", turn(-88, 40), (-300, 28, 60))):
        w[name] = (q @ r, q @ np.array(at, float))
        for n in kit.family(RIG, name)[1:]:
            kit.carry(RIG, w, n)
    w["Staff"] = (q @ turn(0, 0, 86), q @ np.array([-60, 26, -210.0]))
    for i, at in enumerate(((90, 26, -90), (-110, 24, 40), (20, 30, 120), (190, 22, 60), (-200, 22, -110))):
        w[f"Gore{i}"] = (turn(0, 70 * i), q @ np.array(at, float))
    w["Puddle"] = w["Puddle2"] = (q, np.zeros(3))
    return w


# ---- skin ----

GREEN = ramp("010f08", "053a1f", "0b6737", "138049", "22a661", "2fc877", "39e48b", "b5ffd8")
CYAN = ramp("00161a", "00363e", "005f6c", "00879b", "009cb2", "00b0c9", "7fe8f6", "ffffff")
BONE = ramp("16140f", "3d3b2d", "7a765a", "9c9673", "b7b087", "cfc99f", "dad5b4", "f6f3e4")
CHARGE = ramp("001418", "00606c", "00a0b4", "f0c89a", "fff4e0")
SPIT = ramp("00303a", "007f92", "1fb98c", "6fe8b8", "d8fff0")
WARM = ramp("1c150b", "2a2012", "382b18", "44351f")  # thin too
AIR = ramp("000806", "001611", "00241c", "003428")  # so dark that it is thin
LIGHT = ramp("5a3414", "b8783c", "f0c890", "fff0d0", "ffffff")
GUT = ramp("2a1408", "5c3118", "8f5630", "b87b4a", "d99e6c", "f0c096", "ffe2c4", "fff4e4")
# The other ranks wear other colours; their blades glow green.
RUST = ramp("100100", "340600", "5a0d02", "801302", "a41a03", "c82205", "f03a10", "ffb49c")
COLOURS = [(GREEN, CYAN), later.VARIANTS[1], (RUST, later.MINT), later.VARIANTS[3]]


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
    out[SKIN] = Material([BONE] * 4, hide, gloss=.2, relief=.5, grain=.4)
    out[ARMOUR] = Material([c[0] for c in COLOURS], shell, gloss=lambda v: .50 + .28 * v, relief=.2, grain=.25)
    out[BLADE] = Material([c[1] for c in COLOURS], kit.level(kit.crystal, 0, .72), glow=lambda v: .15 * v, gloss=.7)
    out[CLAW] = Material([c[0] for c in COLOURS], kit.level(kit.horn, .3, 1), gloss=lambda v: .30 + .30 * v)
    out[SHAFT] = Material([later.WOOD] * 4, kit.level(kit.grain, 0, .28), gloss=.25)
    out[EYE] = Material([later.RED] * 4, kit.level(kit.eye, .18, .5), glow=.4, gloss=.65, relief=0)
    out[SPARK] = Material([SPIT] * 4, kit.level(later.crackle, .45, .95), glow=1, gloss=kit.GLASS, relief=0)
    out[HAZE] = Material([WARM] * 4, kit.level(later.crackle, .2, .9), glow=1, gloss=kit.GLASS, relief=0)
    out.append(Material([GUT] * 4, kit.level(kit.wet, .12, .62), gloss=.5, relief=.3, grain=.2))
    out.append(Material([LIGHT] * 4, kit.level(later.crackle, .85, 1), glow=1, gloss=kit.GLASS, relief=0))
    out.append(Material([AIR] * 4, kit.level(later.crackle, .2, .9), glow=1, gloss=kit.GLASS, relief=0))
    out[SMOKE] = Material([CHARGE] * 4, kit.level(later.crackle, .2, .6), glow=kit.LASTING, gloss=kit.CLOUD, relief=0)
    return out


def sequences():
    out = {k: v for k, v in later.sequences().items() if k != 12}
    for t, w in enumerate(out[2][1]):  # the crystals start to glow, and the light grows until it strikes
        up = w["Staff"][0] @ np.array([0, 1, 0])
        kit.swell(w, "Shock", "Shock2", later.tip(w), up, .12 + .88 * float(smooth(0, 9, t)))
        if t < 10:  # only the blow leaves a trail
            kit.put_away(RIG, w, *(n + twin for n in TRAIL for twin in ("", "2")))
    out[1] = ("dying (hard)", kit.play(later.RIG, later.pose(**later.GUARD), dying_hard(), 3))
    out[6] = ("dead (hard)", [remains()] * 2)
    return out


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    burst = falls.scattered(later.RIG, sequences()[1][1], ("Chest", "Head", "UArmL", "UArmR", "ShinL", "ThighR", "Staff"))
    return {**later.others(mesh), 1: burst, 6: falls.last_of(burst)}


if __name__ == "__main__":
    Creature("fighter", "The first game's Pfhor fighter", 9, RIG, parts, sequences(), materials(), others=others, scale=.88, first=True,
             stays="The blood splash (8), the bolt (9) and its explosions (10, 11) stay sprites.", detail=1.3, flash=(later.SHOCK, (.62, .56, .34), 420)).main()
