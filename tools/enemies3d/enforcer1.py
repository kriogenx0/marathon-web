"""The first game's Pfhor enforcer, modelled after its sprites (its Shapes collection 14).

A thin tall figure with a horn for a head, that glides along in a long glittering robe. A
living gun as big as its trunk grows over its left shoulder and round its back.
"""
import numpy as np

import fighter1
import hunter1
import falls
import kit
from fighter import ramp
from kit import A, Creature, Glow, Material, chain, loft_y, noise, put_away, scatter, smooth, tube
from rig import Part, Skeleton, turn, unit
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, union

SHELL, ROBE, BONE, GUN, DARK, GORE, FLASH = range(7)

# ---- bones ----

WAIST = A([0, 500, -6.0])
KNEE = 262
S, E, W = A([-86, 632, -4.0]), A([-92, 522, -10.0]), A([-92, 412, 12.0])  # the only arm
GUN_AT = A([100, 615, 30.0])
MOUTH = A([150, 566, 196.0])
WOUND = (0, 620, 10)
SHOT = Glow("Shot", MOUTH)
BONES = {"Pelvis": (None, (0, 500, -6)), "Chest": ("Pelvis", (0, 520, -4)), "Head": ("Chest", (0, 716, 6)), "HemF": ("Pelvis", tuple(WAIST)), "HemB": ("Pelvis", tuple(WAIST)),
         "ShinF": ("HemF", (0, KNEE, -24)), "ShinB": ("HemB", (0, KNEE, -24)),
         "UArmR": ("Chest", tuple(S)), "LArmR": ("UArmR", tuple(E)), "HandR": ("LArmR", tuple(W)), "Gun": ("Chest", tuple(GUN_AT)), "Gun2": ("Chest", tuple(GUN_AT))}
BONES |= SHOT.bones() | {"Shot2": (None, tuple(MOUTH))} | kit.gore_bones(WOUND)
RIG = Skeleton(BONES)
J = RIG.joint
SAC = kit.twins("Gun")


# ---- shapes ----

def horn():
    """Rises off the brow and curls back to a point; behind it lies in ridges."""
    line = [(0, 740, 14), (0, 772, 3), (0, 804, -16), (0, 830, -39), (0, 845, -65), (0, 843, -91), (0, 826, -112)]
    f = chain(line, [33, 31, 26.5, 20, 13, 7, 1.5], 12)
    slim = lambda p: f(p * np.float32([1.36, 1, 1])) / 1.2
    middle = A([p[1:] for p in line], np.float32)

    def ridges(p):
        # How far along the bend a point lies, by its angle around the middle of the curl.
        a = np.arctan2(p[:, 1] - 742, -(p[:, 2] + 98))
        behind = smooth(12, 24, (middle[1][1] - p[:, 2]) - .55 * (p[:, 1] - 770))
        return -2.6 * behind * np.clip(np.sin(a * 24) - .1, 0, 1)
    return bump(slim, ridges)


def face():
    """A narrow beak under the horn, and the neck."""
    beak = chain([(0, 750, 40), (0, 730, 50), (0, 706, 44)], [17, 15, 10], 9)
    neck = tube([(0, 742, 6), (0, 700, 2), (0, 660, -2)], [23, 20, 27])
    rings = bump(neck, lambda p: 3.5 * np.sin(p[:, 1] * .42))
    return union(beak, rings, k=5)


def sockets():
    """Pale bone round narrow eyes."""
    rims = [place(ellipsoid((9, 11, 20), (0, 0, 0)), at=(k * 18, 742, 26), rx=14) for k in (1, -1)]
    return cut(union(*rims), *[place(ellipsoid((9, 2.6, 13), (0, 0, 0)), at=(k * 27, 740, 32), rx=14) for k in (1, -1)], k=1)


def eyes():
    return union(*[ellipsoid((6, 6, 12), (k * 17.5, 740, 31)) for k in (1, -1)])


def chest():
    """A narrow plate that runs down to a point, under a yoke with a seam."""
    yoke = union(loft_y([(622, 58, 40, 2), (650, 60, 44, 2), (684, 42, 38, 2), (712, 20, 24, 2)], power=2.4),
                 cone((-50, 648, 0), (-98, 646, -4), 27, 23), k=14)
    lower = loft_y([(530, 7, 12, 30), (558, 22, 27, 14), (592, 40, 38, 6), (624, 50, 42, 3)], power=2.3)
    line = lambda p: -7 * np.exp(-((p[:, 1] - 620) / 4) ** 2) - 4 * np.exp(-(p[:, 0] / 4) ** 2) * (p[:, 1] > 630) * (p[:, 2] > 0)
    fold = lambda p: 3 * np.exp(-((p[:, 1] - 668 - .8 * np.abs(p[:, 0])) / 7) ** 2) * (p[:, 2] > 0)
    return bump(union(yoke, lower, k=4), lambda p: line(p) + fold(p))


def cap():
    """A pointed cap over the arm."""
    out = union(ellipsoid((23, 20, 28), S + [0, 10, 0]), cone(S + [-6, 12, 0], S + [-34, -16, 0], 15, 3), cone(S + [6, 10, 0], S + [18, -24, 4], 14, 3), k=7)
    return cut(out, ellipsoid((16, 30, 22), S + [-6, -30, 0]), k=3)


def waist():
    f = tube([(0, 566, -4), (0, 520, -4), (0, 482, -6)], [28, 28, 32])
    return bump(f, lambda p: 1.6 * np.sin(p[:, 1] * .24))


def belt():
    """Clasps the waist: a long point in front, a high one behind."""
    hull = loft_y([(384, 63, 70, -16), (440, 57, 64, -13), (500, 51, 54, -8), (530, 47, 49, -8)], power=2.3)
    a = lambda p: np.abs(p[:, 0]) / 46
    top = lambda p: p[:, 1] - np.where(p[:, 2] > -8, 476 + 21 * a(p) ** 2, 497 + 28 * np.clip(1 - a(p), 0, 1))
    low = lambda p: (np.where(p[:, 2] > -8, 392 + 80 * a(p), 398 + 70 * a(p)) - p[:, 1]) * .55
    return cut(both(hull, top, low), tube([(0, 540, -6), (0, 440, -6)], [31, 31]), k=2)


def hips():
    """What the belt sits on: seen only when the robe swings up in the fall."""
    return bump(union(ellipsoid((43, 40, 45), (0, 462, -9)), ellipsoid((36, 34, 40), (0, 428, -14)), k=16), lambda p: 1.4 * np.sin(p[:, 1] * .3 + .05 * p[:, 2]))


def folds(p):
    """The cloth hangs in long folds that open towards the hem."""
    a = np.arctan2(p[:, 0], p[:, 2] + 30)
    drift = 2.4 * (noise(p * [.006, .005, .006], 4) - .5)
    down = smooth(470, 60, p[:, 1])
    return down * (7.5 * np.sin(a * 7 + drift) + 4.5 * np.sin(a * 13 + 2 * drift + 1)) + 2.4 * (noise(p * [.045, .02, .045], 8) - .5)


def robe():
    hull = loft_y([(-20, 124, 138, -46), (40, 108, 118, -40), (110, 86, 100, -35), (210, 70, 82, -27), (320, 58, 67, -20), (420, 50, 56, -14), (500, 42, 46, -8)], power=2.1)
    outer = bump(hull, folds)
    hem = lambda p: 9 + 5 * np.sin(p[:, 0] * .05 + 1) + 4 * np.sin(p[:, 2] * .06) - p[:, 1]
    inside = both(lambda p: outer(p) + 12, lambda p: p[:, 1] - 110)
    return cut(both(outer, hem, lambda p: p[:, 1] - 496), inside, k=3)


def robe_bones(p):
    """A front and a back that turn at the waist, and at the knees: turned towards each other, they lay the
    cloth flat. A point follows the two of the four bones that hold it most."""
    back, low = smooth(60, -130, p[:, 2]), smooth(KNEE + 46, KNEE - 46, p[:, 1])
    held = np.stack([(1 - back) * (1 - low), back * (1 - low), (1 - back) * low, back * low], 1)
    names = np.array(["HemF", "HemB", "ShinF", "ShinB"])
    first, second = np.argsort(-held, 1, kind="stable")[:, :2].T
    a, b = held[np.arange(len(p)), first], held[np.arange(len(p)), second]
    return list(names[first]), list(names[second]), b / (a + b)


def upper():
    way = E - S
    return union(tube([S, S + way * .5, E], [12, 9, 11]), ellipsoid((12, 14, 12), E), k=5)


def lower():
    return union(tube([E, (E + W) / 2 + [-3, 0, 0], W], [10, 11, 8]), ellipsoid((10, 11, 11), W), k=5)


def bracer():
    way = unit(W - E)
    at = W - way * 22
    f = cone(at - way * 34, at + way * 20, 17, 14)
    return cut(both(f, lambda p: (at - way * 32 - p) @ A(way, np.float32), lambda p: (p - at - way * 24) @ A(way, np.float32)), cone(at - way * 60, at - way * 28, 12, 12), k=2)


def hand():
    """Three long hooked fingers and a thumb."""
    palm = union(ellipsoid((9, 22, 17), W + [0, -22, 4]), ellipsoid((7, 10, 9), W + [2, -8, 12]), k=5)
    fingers = []
    for z, long, out in ((20, .92, -4), (6, 1.08, -7), (-8, .96, -4)):
        a = W + [0, -36, z * .8]
        fingers.append(chain([a, a + [out, -24 * long, z * .25], a + [out + 4, -46 * long, z * .3 + 2], a + [out + 15, -62 * long, z * .25 + 4]], [7, 5.6, 5, 2.4], 3))
    thumb = chain([W + [4, -14, 16], W + [10, -32, 27], W + [15, -50, 27]], [6.5, 5.4, 2.4], 3)
    return union(palm, *fingers, thumb, k=2.5)


# The gun, a living thing: a high hump behind, a low snout in front.

def lumps(p):
    return 9 * (noise(p * .022, 2) - .5) + 5 * (noise(p * .05, 6) - .5)


def flesh():
    body = union(place(ellipsoid((74, 74, 132), (0, 0, 0)), at=(108, 636, 12), rx=16, ry=-6),
                 place(ellipsoid((57, 42, 84), (0, 0, 0)), at=(148, 580, 106), rx=12, ry=-4),
                 ellipsoid((124, 70, 50), (32, 650, -84)), ellipsoid((37, 40, 46), (82, 708, -52)), ellipsoid((50, 36, 40), (134, 690, -58)),
                 ellipsoid((54, 38, 76), (100, 552, 44)), ellipsoid((40, 40, 46), (34, 662, 38)), k=26)
    crease = lambda p: -11 * np.exp(-((p[:, 1] - 698 - 14 * np.sin(p[:, 2] * .05) + .25 * (p[:, 0] - 90)) / 5) ** 2) * smooth(-10, -30, p[:, 2]) * (p[:, 0] > 20)
    split = lambda p: -10 * np.exp(-((p[:, 2] + 78 + .4 * (p[:, 1] - 640)) / 5) ** 2) * smooth(100, 130, p[:, 0])
    return bump(body, lambda p: lumps(p) + crease(p) + split(p))


FLESH = flesh()


def touch(at, way):
    """Where a line meets the gun's skin."""
    at, way = A(at, float), unit(way)
    for _ in range(90):
        at = at + way * .7 * float(FLESH(A([at], np.float32))[0])
    return at


LIPS = [touch((x, 566, 330), (0, 0, -1)) for x in (106, 128, 150, 172)] + [touch((330, 567, z), (-1, 0, 0)) for z in (146, 118)]
VENTS = [touch((330, 640, z), (-1, 0, 0)) for z in (100, 79, 57)]
STUD = touch((38, 668, 300), (0, 0, -1))
PORTS = [touch((-68, 610 + 16 * i, -300), (0, 0, 1)) for i in range(3)]


def behind(depth):
    """The line of the mouth, that far inside it."""
    return [at + unit(A([112, 566, 62.0]) - at) * depth for at in LIPS]


def sac():
    return cut(FLESH, tube(LIPS, [15] * len(LIPS), 3), tube(behind(13), [18] * len(LIPS), 3), *[ellipsoid((11, 20, 8.5), at) for at in VENTS], *[ellipsoid((17, 4.5, 8), at) for at in PORTS],
               ellipsoid((22, 24, 54), A(TANK) + [6, 0, 0]), k=4)


TANK = touch((330, 594, -44), (-1, 0, 0))


def teeth():
    """Upright bars in the long mouth."""
    line = np.array(behind(15))
    out = []
    for u in np.linspace(.1, len(line) - 1.1, 7):
        i = int(u)
        at = line[i] + (line[i + 1] - line[i]) * (u - i)
        out.append(cone(at + [0, 15, 0], at + [0, -14, 0], 7.4, 7.4))
    return union(*out)


def throat():
    return tube(behind(27), [13] * len(LIPS), 3)


def fittings():
    """Metal grown into it: a tank on its flank, a stud, bars in its vents."""
    tank = cyl(17, TANK[2] - 48, TANK[2] + 48, TANK[:2] + [1, 0], r=9)
    return union(bump(tank, lambda p: 1.6 * (np.abs(p[:, 2] - TANK[2]) > 36)), ellipsoid((10, 9, 8), STUD),
                 *[ellipsoid((6, 16, 5), at - [1, 0, 0]) for at in VENTS], *[ellipsoid((13, 3, 6), at) for at in PORTS])


def tusk():
    """The stump of the arm it swallowed."""
    at = touch((56, 584, 300), (0, 0, -1))
    return union(tube([at + [2, 30, -12], at + [0, 4, 3], at + [2, -24, -8]], [10, 13, 11]), chain([at + [0, -20, -4], at + [10, -34, 8], at + [22, -42, 10]], [8, 5, 2], 3), k=3)


def pod():
    """A small one sits on the right shoulder."""
    f = union(ellipsoid((19, 25, 21), (-60, 706, 6)), ellipsoid((14, 28, 16), (-58, 670, 12)), k=9)
    return bump(f, lambda p: .4 * lumps(p) - 4 * np.exp(-((p[:, 1] - 683) / 4) ** 2))


def hoses():
    return union(tube([(-10, 726, -8), (-22, 752, -10), (-42, 756, -8), (-58, 728, 0)], [4.5] * 4), tube([(10, 726, -8), (24, 750, -14), (44, 752, -26), (62, 734, -40)], [4.5] * 4),
                 ellipsoid((8, 8, 8), (-10, 726, -8)), ellipsoid((8, 8, 8), (10, 726, -8)))


def burst():
    """The chest torn open: many long, thin threads of blood flung out of it, towards +z."""
    return kit.splat(1.15, 9, rx=-90, count=30, far=1.5)


def blaze():
    """The light in its mouth, as wide as the mouth is. Laid down the way swell() stands it up."""
    level = kit.aim([0, 1, 0], [0, 0, 1], (0, 0, 1), [.3, .2, 1])
    ball = ellipsoid((72, 37, 46), (0, 0, 0))
    return lambda p: ball((p - A(MOUTH, np.float32)) @ A(level.T, np.float32))


def parts():
    body = [
        Part(robe(), ROBE, robe_bones, voxel=5.6, keep=.24),
        Part(belt(), SHELL, "Pelvis", voxel=4, keep=.24),
        Part(hips(), DARK, "Pelvis", voxel=6, keep=.2),
        Part(waist(), BONE, "Chest", voxel=4.4, keep=.2),
        Part(chest(), SHELL, "Chest", voxel=4, keep=.24),
        Part(cap(), SHELL, "Chest", voxel=3.6, keep=.24),
        Part(horn(), SHELL, "Head", voxel=3.2, keep=.3),
        Part(face(), SHELL, "Head", voxel=3.2, keep=.26),
        Part(sockets(), BONE, "Head", voxel=2.4, keep=.35),
        Part(eyes(), DARK, "Head", voxel=2.6, keep=.3),
        Part(hoses(), SHELL, "Chest", voxel=2.8, keep=.3),
        Part(upper(), BONE, "UArmR", voxel=3, keep=.24),
        Part(lower(), BONE, "LArmR", voxel=3, keep=.24),
        Part(bracer(), SHELL, "LArmR", voxel=3, keep=.24),
        Part(hand(), BONE, "HandR", voxel=2.4, keep=.32),
        Part(pod(), GUN, "Chest", voxel=3.6, keep=.24),
        Part(sac(), GUN, SAC, voxel=4.6, keep=.24),
        Part(throat(), DARK, SAC, voxel=4, keep=.16),
        Part(teeth(), SHELL, SAC, voxel=3, keep=.24),
        Part(fittings(), SHELL, SAC, voxel=3, keep=.24),
        Part(tusk(), BONE, SAC, voxel=3, keep=.26),
    ]
    lies = lying()
    heights = kit.Heights(RIG, lies, [q for q in body if q.bones != SAC])
    # Laid out in the room, each round the place its bone has in the end.
    runs = {i: place(kit.trickles(heights, tops, 30 + i, runs=6, fat=7.5), at=A(WOUND) - lies[f"Gore{i}"][1]) for i, tops in ((2, TOPS[:1]), (3, TOPS[1:]))}
    return body + [
        *[Part(runs.get(i) or place(hunter1.spatter(i), at=WOUND), GORE, f"Gore{i}", voxel=5.5 if i in runs else 7, keep=.24 if i in runs else .18, scene=False) for i in range(5)],
        Part(burst(), GORE, kit.twins("Splash"), scene=False),
        Part(hunter1.wide(fighter1.pool(), 1.15), GORE, kit.twins("Puddle"), voxel=7, keep=.14, scene=False),
        Part(blaze(), FLASH, kit.twins("Shot"), voxel=9, keep=.5, scene=False),
    ]


# ---- poses ----

def pose(pelvis=(0, 500, -6), hips=turn(), chest=turn(), head=turn(), hem_f=turn(), hem_b=turn(), shin_f=turn(), shin_b=turn(), arm=turn(), fore=turn(), hand=turn(), gun=turn(), gun_at=(0, 0, 0), full=1.0, flash=0.0,
         gores=None, loose=None):
    """full: how full the gun is, 1 or less. loose: where the gun lies when it has torn off, as a turn and a place."""
    w = {"Pelvis": (hips, A(pelvis, float))}
    for name, r in (("Chest", chest), ("Head", head), ("HemF", hem_f), ("HemB", hem_b), ("ShinF", shin_f), ("ShinB", shin_b), ("UArmR", arm), ("LArmR", fore), ("HandR", hand)):
        kit.carry(RIG, w, name, turned=r)
    kit.carry(RIG, w, "Gun", turned=gun, move=gun_at)
    r, at = loose or w["Gun"]
    half = np.degrees(np.arccos(full))
    w["Gun"], w["Gun2"] = (r @ turn(roll=half), at), (r @ turn(roll=-half), at)
    if flash:
        kit.swell(w, "Shot", "Shot2", at + r @ (MOUTH - GUN_AT), (0, 0, 1), flash)
    else:
        put_away(RIG, w, "Shot", "Shot2")
    scatter(RIG, w, gores)
    return w


def stand(u=0.0, **more):
    """It hovers: the robe sways, the arm hangs. u: where in the sway."""
    a = np.sin(u)
    return pose(**{**dict(pelvis=(0, 500 + 3 * np.cos(2 * u), -6), chest=turn(1, 2 * a), head=turn(0, -2 * a), hem_f=turn(1.5 * a, 0, 1.6 * a), hem_b=turn(1.5 * a, 0, 1.6 * a), arm=turn(3 * a),
                          fore=turn(-4 + 3 * a)), **more})


def glide():
    out = []
    for i in range(8):
        u = i * np.pi / 4
        s, c = np.sin(u), np.cos(u)
        out.append(pose(pelvis=(0, 503 + 5 * np.cos(2 * u), -6), hips=turn(2), chest=turn(0, 3 * s, 1.5 * s), head=turn(-1, -3 * s), hem_f=turn(-2 + 2 * c, 0, 2.5 * s), hem_b=turn(2 * s, 0, 2.5 * c),
                        shin_f=turn(3 * np.sin(u - 1), 0, 3 * np.sin(u - 1.2)), shin_b=turn(1 + 4 * np.sin(u - 1), 0, 3 * np.cos(u - 1.2)), arm=turn(1 + 8 * s, 0, 2), fore=turn(-9 + 6 * s), hand=turn(-6)))
    return out


def fire():
    return [stand(chest=turn(1 - 5 * b), gun=turn(-3 * b), gun_at=(0, 0, -16 * b), head=turn(4 * b), flash=f, arm=turn(-8 * b), fore=turn(-10 * b))
            for f, b in ((.55, 0), (.9, .3), (1, 1), (.6, .7), (0, .25))]


TOPS = [(-6, -115), (6, 225)]  # where the blood wells up on the body: the chest and the knees


def lying(yaw=0.0):
    """On its back in its blood, the knees up and folded to the side under the robe. The gun has burst and run dry."""
    q = turn(yaw=yaw)
    w = pose(pelvis=(0, 54, 30), hips=turn(-90, 0, 4), chest=turn(1, 0, 7), head=turn(-4, 34, 8), hem_f=turn(-8, 0, -4), hem_b=turn(-24, 0, 5),
             arm=turn(6, 0, -58), fore=turn(0, 0, 34), hand=turn(0, 60, 14), full=.12, loose=(turn(0, 24), A([60, -30, -120.0])))
    for name, along in (("ShinF", (.80, -.60, .02)), ("ShinB", (.97, -.02, .20))):  # the cloth falls flat
        w[name] = (hunter1.laid((0, -1, 0), (0, 0, 1), along), w[name][1])
    w = {n: (q @ r, q @ at) if kit.there((r, at)) else (r, at) for n, (r, at) in w.items()}
    for i, at in enumerate(((0, 40, 0), (0, 40, 0), (-6, 90, -115), (6, 140, 180), (0, 40, 0))):
        w[f"Gore{i}"] = (q, q @ A(at, float))
    return hunter1.bled(w, q)


def dying():
    """The chest bursts open: it is thrown back with its knees flung up in front, and falls on its back."""
    return [pose(gores="bleed", pelvis=(0, 372, -80), hips=turn(-12), chest=turn(-6, -8), head=turn(-14), hem_f=turn(-98), hem_b=turn(-90), shin_f=turn(124), shin_b=turn(116), arm=turn(-70, 0, -40),
                 fore=turn(-100), hand=turn(-20), gun=turn(-4, 0, -4), full=.94),
            pose(gores="bleed", pelvis=(0, 250, -120), hips=turn(-50), chest=turn(-14, -8), head=turn(-28, 10), hem_f=turn(-82), hem_b=turn(-76), shin_f=turn(132), shin_b=turn(126), arm=turn(-46, 0, -60),
                 fore=turn(-84), hand=turn(-20), gun=turn(-8, 0, -10), full=.7),
            pose(gores="bleed", pelvis=(0, 92, -60), hips=turn(-82), chest=turn(-10, -4), head=turn(4, 20), hem_f=turn(-86), hem_b=turn(-80), shin_f=turn(132), shin_b=turn(126), arm=turn(-20, 0, -80),
                 fore=turn(-70), hand=turn(-10), gun=turn(-6, 0, -8), full=.4),
            lying()]


def laid_open(poses):
    """The blood that lies on the body shows once it has hit the ground."""
    for w in poses[:-3]:
        put_away(RIG, w, "Gore2", "Gore3")
    return poses


def robe(w, **along):
    """Lays the cloth on the ground: which way each half of its skirt points, above and below the knee."""
    for name, way in along.items():
        r = hunter1.laid((0, -1, 0), (0, 0, 1 if name.endswith("F") else -1), way)
        root = w[RIG.parent[name]]
        w[name] = (r, root[1] + root[0] @ (J[name] - J[RIG.parent[name]]))
    return w


def grounded(mesh, w):
    return falls.laid_down(RIG, mesh, w, "Pelvis", ("Chest", "Head", "HemF", "HemB", "ShinF", "ShinB", "UArmR", "LArmR", "HandR")) | {n: w[n] for n in ("Gun", "Gun2")}


def others(mesh):
    """Its other deaths, and the body that each leaves: on its face, or on either side."""
    dry = dict(full=.12, gores="lie")
    first = dying()[0]
    front = [first,
             pose(gores="bleed", pelvis=(0, 400, -30), hips=turn(16, 6), chest=turn(18, 8), head=turn(24), hem_f=turn(-50), hem_b=turn(-34), shin_f=turn(92), shin_b=turn(70), arm=turn(-40, 0, -24), fore=turn(-70), gun=turn(10), full=.8),
             pose(gores="bleed", pelvis=(0, 290, 10), hips=turn(46, 4), chest=turn(18, 4), head=turn(10, 10), hem_f=turn(-60), hem_b=turn(-52), shin_f=turn(80), shin_b=turn(74), arm=turn(-100, 0, -24), fore=turn(-30), gun=turn(14), full=.4),
             grounded(mesh, robe(pose(pelvis=(0, 90, 20), hips=turn(88), chest=turn(3, 4), head=turn(-6, 62), arm=turn(-150, 0, -38), fore=turn(-34), loose=(turn(0, 40), A([190, -30, 250.0])), **dry),
                                 HemF=(.16, -.02, -1), HemB=(-.10, 0, -1), ShinF=(.5, -.02, -.86), ShinB=(.1, 0, -1)))]
    out = [front]
    for k in (-1, 1):  # to its right, to its left
        out.append([first,
                    pose(gores="bleed", pelvis=(k * 30, 420, -40), hips=turn(-6, k * 16, -k * 16), chest=turn(-4, k * 10, -k * 12), head=turn(10, 0, -k * 10), hem_f=turn(-40), hem_b=turn(-30), shin_f=turn(70), shin_b=turn(56), arm=turn(-30, 0, -50), fore=turn(-60), gun=turn(0, 0, -6), full=.8),
                    pose(gores="bleed", pelvis=(k * 70, 250, -30), hips=turn(4, k * 20, -k * 48), chest=turn(2, k * 6, -k * 14), head=turn(12, 0, -k * 8), hem_f=turn(-54), hem_b=turn(-44), shin_f=turn(86), shin_b=turn(74), arm=turn(-60, 0, -40), fore=turn(-50), gun=turn(0, 0, -6), full=.4),
                    grounded(mesh, robe(pose(pelvis=(k * 80, 90, 0), hips=turn(0, 0, -k * 90) @ turn(0, k * 18), chest=turn(8, k * 4), head=turn(16, k * 10), arm=turn(-64, 0, -6 if k > 0 else -2), fore=turn(-50),
                                             loose=(turn(0, 70 * k), A([k * 150, -30, 190.0])), **dry),
                                        HemF=(-k * .74, -.04, .67), HemB=(-k * .9, 0, .42), ShinF=(-k * .86, -.02, -.5), ShinB=(-k * .9, 0, -.42)))])
    ways = [laid_open(kit.play(RIG, stand(), keys, 5)) for keys in out] + [falls.spun(sequences()[4][1], 75)]
    return {4: ways, 3: falls.last_of(ways)}


def sequences():
    return {0: ("idle", [stand(i * np.pi / 4) for i in range(1)]), 1: ("moving", glide()), 2: ("firing", fire()), 3: ("dead (soft)", [lying()] * 4), 4: ("dying (soft)", laid_open(kit.play(RIG, stand(), dying(), 5)))}


# ---- skin ----

TEAL = ramp("000a0c", "001b1f", "00363e", "005560", "007a8b", "0099ae", "1cc0d8", "a8f0fa")
GREEN = ramp("010a05", "031d10", "063b1f", "0a582f", "1a9153", "22a661", "42e092", "bcffdc")
IVORY = ramp("0a0a07", "29271e", "4a4836", "716d54", "8e8969", "aca681", "cbc49e", "f4f0dc")
FLESHY = ramp("0c0008", "250017", "3e0026", "5a0038", "76004a", "92005a", "b01472", "f07cc0")
YELLOW = hunter1.YELLOW
LIGHT = ramp("4a3000", "9a6c00", "e0b000", "ffd818", "fff080")


def shell(p, n, ao, edge):
    """Smooth and hard, light where it faces up and forward."""
    v = .52 + .16 * (noise(p * .02, 1) - .5) + .08 * (noise(p * .1, 2) - .5) + .20 * n[:, 1] + .13 * n[:, 2]
    return np.clip(v + .5 * np.clip(edge - .5, 0, 1), 0, 1) * (.05 + .95 * ao ** 1.8)


def glitter(p, n, ao, edge):
    """Dark silk with a shimmer of bright, upright flecks between thin veins; plain under the belt."""
    wave = p + 22 * np.stack([noise(p * .022, 21) - .5, noise(p * .022, 22) - .5, noise(p * .022, 23) - .5], 1)
    fleck = .62 * noise(wave * [.085, .030, .085], 11) + .38 * noise(wave * [.17, .065, .17], 5)
    broad = noise(p * [.020, .010, .020], 9) - .5
    vein = lambda f, seed, thin: smooth(.2 * thin, thin, np.abs(noise(wave * f, seed) - .5))
    bright = smooth(.40, .56, fleck + .24 * broad) * vein([.070, .026, .070], 3, .075) * vein([.052, .022, .052], 14, .06)
    low = smooth(445, 340, p[:, 1] + 60 * (noise(p * .02, 6) - .5))
    v = .13 + .05 * folds(p) / 8 + (.74 * bright + 1.1 * broad * bright) * low + .06 * n[:, 2]
    return np.clip(v, .04, .88) * (.35 + .65 * ao) * (.2 + .8 * smooth(-.35, -.1, n[:, 1] * -1 + .5))


def mottled(p, n, ao, edge):
    """Blotched living flesh."""
    spots = noise(p * .035, 3)
    v = .37 + .62 * (spots - .5) + .20 * (noise(p * .09, 7) - .5) + .20 * n[:, 1] + .08 * n[:, 2]
    return np.clip(v + .3 * np.clip(edge - .5, 0, 1), 0, 1) * (.08 + .92 * ao ** 1.5)


def bony(p, n, ao, edge):
    v = .72 + .24 * (noise(p * [.10, .02, .10], 4) - .5) + .16 * (noise(p * .05, 1) - .5) + .14 * n[:, 1] + .12 * n[:, 2]
    return np.clip(v + .3 * (edge - .5), 0, 1) * (.08 + .92 * ao ** 1.5)


MATERIALS = [
    Material([TEAL, GREEN], shell, gloss=lambda v: .32 + .3 * v, relief=.25, grain=.4),
    Material([TEAL, GREEN], glitter, gloss=lambda v: .10 + .4 * v, relief=.3, grain=.3, even=True),
    Material([IVORY] * 2, bony, gloss=.3, relief=.4, grain=.4),
    Material([FLESHY] * 2, mottled, gloss=.36, relief=.4, grain=.4),
    Material([TEAL, GREEN], kit.level(kit.plate, 0, .16), gloss=.3),
    Material([YELLOW] * 2, kit.level(kit.wet, .3, .75), gloss=.6, relief=.3, grain=0),
    Material([LIGHT] * 2, kit.level(kit.bright, .3, .7), glow=1, gloss=kit.GLASS, relief=0),
]

if __name__ == "__main__":
    Creature("enforcer", "The first game's Pfhor enforcer", 14, RIG, parts, sequences(), MATERIALS, others=others, first=True, stays="The blood splash (5) stays a sprite.", detail=1.0,
             flash=(SHOT, (.9, .68, .10), 170)).main()
