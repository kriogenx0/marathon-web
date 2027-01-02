"""The juggernaut of the first game, modelled after its sprites (Shapes collection 21).

A pixel is 14 units. A floating war machine: a pitted blue-grey hull of heavy shells with two domes on its
shoulders, a long skull that hangs before the chest, two pods with rotary guns at its sides, and two black
spheres that carry it."""
import numpy as np

import falls
import kit
from kit import A, Creature, Glow, Material, chain, loft_y, noise, put_away, rest, sides, smooth, tube
from rig import Part, Skeleton, turn, unit
import sdf
from sdf import both, box, bump, cone, cut, ellipsoid, place, union

HULL, PLAIN, CLAW, FACE, TOOTH, DARK, SPHERE, BONE, EYE, LAMP, MARK, GUN, GOO, VOLT, FLASH, FIRE, SMOKE = range(17)
sdf.REACH = 1860

# ---- bones ----

HEAD_AT, DOME_AT, ARM_AT, BALL_AT = A([0, 1130, 385.0]), A([352, 1276, 352.0]), A([592, 720, 90.0]), A([415, 330, -230.0])
DRUM_AT, MUZZLE = A([656, 318, 146.0]), A([616, 105, 130.0])  # the guns: where they start and end while they hang
AXIS = unit(MUZZLE - DRUM_AT)
ACROSS = unit(np.cross(AXIS, [0, 0, 1.0]))
OVER = np.cross(AXIS, ACROSS)
PRONGS = [("Gun1", 0), ("Lamp1", 90), ("Gun2", 180), ("Lamp2", 270)]
GLOW = Glow("Glow", (0, 720, 860))
BLASTS = [((520, 1330, 330), 1, .62), ((-330, 820, 420), 5, .5), ((-640, 760, 120), 8, .62), ((90, 1480, 160), 11, .7), ((420, 520, 60), 14, .5)]
PUFFS = 2 * len(BLASTS)
ARCS = 6


def around(angle, far):
    a = np.radians(angle)
    return (ACROSS * np.cos(a) + OVER * np.sin(a)) * far


BONES = GLOW.bones() | {"Trunk": (None, (0, 900, 0)), "Head": ("Trunk", tuple(HEAD_AT)), "Coil": ("Trunk", (430, 1330, 330)), "Goo": ("Trunk", (0, 900, 0)), "Rest": (None, (0, 0, 0))}
for s, k in (("L", 1), ("R", -1)):
    flip = A([k, 1, 1])
    BONES |= {"Dome" + s: ("Trunk", tuple(DOME_AT * flip)), "Ball" + s: ("Trunk", tuple(BALL_AT * flip)), "Arm" + s: ("Trunk", tuple(ARM_AT * flip)), "Horn" + s: ("Arm" + s, tuple(A([802, 1000, 130]) * flip)),
              "Goo" + s: ("Arm" + s, tuple(ARM_AT * flip)), "Drum" + s: ("Arm" + s, tuple(DRUM_AT * flip))}
    BONES |= {name + s: ("Drum" + s, tuple((DRUM_AT + around(a, 78)) * flip)) for name, a in PRONGS}
    BONES |= {f"Fire{i}{s}": (None, (0, 0, 0)) for i in range(4)}  # two flashes, each on a pair of bones (see kit.swell)
BONES |= {f"{half}{i}": (None, (0, 0, 0)) for i in range(PUFFS) for half in ("Puff", "Turn")}
BONES |= {f"Arc{i}": ("Head", tuple(HEAD_AT)) for i in range(ARCS)}
RIG = Skeleton(BONES)

# ---- shapes, for its left; the right is mirrored ----


def spindle(rows, power=2.0, count=40):
    """A solid along y through sections (y, middle x, half width, middle z, half depth)."""
    at = np.array(kit.flow(rows, count), float)
    y = at[:, 0]

    def f(p):
        cx, hx, cz, hz = (np.interp(p[:, 1], y, at[:, i]) for i in range(1, 5))
        hx, hz = np.maximum(hx, 2), np.maximum(hz, 2)
        d = ((np.abs((p[:, 0] - cx) / hx) ** power + np.abs((p[:, 2] - cz) / hz) ** power) ** (1 / power) - 1) * np.minimum(hx, hz) * .8
        return np.maximum(d, np.maximum(p[:, 1] - y[-1], y[0] - p[:, 1])).astype(np.float32)
    return f


def dome():
    return ellipsoid((172, 170, 172), DOME_AT)


def rim(p):
    """Where the upper shell ends: low in the middle, before and behind, and high at the sides."""
    x, z = np.abs(p[:, 0]), p[:, 2]
    behind = 935 + 400 * smooth(40, 440, x)
    before = 960 + 230 * smooth(60, 420, x)
    side = smooth(-330, -170, z)
    return (behind * (1 - side) + np.minimum(before, 1135 + 60 * smooth(0, 250, z)) * side).astype(np.float32)


def facets(p):
    """The chest: folded like a sail between the domes and the middle."""
    x, y = np.abs(p[:, 0]), p[:, 1]
    ridge = lambda ax, ay, bx, by, wide, high: high * np.exp(-(np.abs((x - ax) * (by - ay) - (y - ay) * (bx - ax)) / np.hypot(bx - ax, by - ay) / wide) ** 1.2) * smooth(-.15, .1, t(ax, ay, bx, by)) * smooth(1.15, .9, t(ax, ay, bx, by))
    t = lambda ax, ay, bx, by: ((x - ax) * (bx - ax) + (y - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)
    return (ridge(0, 1270, 190, 1480, 60, 46) + ridge(0, 1260, 400, 1190, 55, 40) + ridge(0, 1270, 0, 950, 70, 30) - 26) * smooth(150, 330, p[:, 2])


def shell():
    """The upper shell: a broad back with shoulders that carry the domes, hollow behind the neck."""
    body = union(ellipsoid((450, 330, 350), (0, 1195, 60)), ellipsoid((462, 352, 366), STERN), *[ellipsoid((215, 215, 370), (k * 335, 1300, 50)) for k in (1, -1)], ellipsoid((285, 262, 300), (0, 1275, 168)), k=90)
    body = bump(body, facets)
    hollow = ellipsoid((200, 90, 210), (-30, 1560, -170))
    seats = [ellipsoid((184, 182, 184), DOME_AT * [k, 1, 1]) for k in (1, -1)]
    return cut(body, lambda p: (p[:, 1] - rim(p)) * .8, hollow, *seats, k=26)


STERN = (0, 980, -190)


def stern():
    """The lower shell behind, with two pads low on its back."""
    pads = [ellipsoid((180, 95, 80), (k * 195, 800, -402)) for k in (1, -1)]
    return union(ellipsoid((432, 330, 336), STERN), *pads, k=50)


def keel():
    """The lower shell in front: a bowl under the skull, open before the chest, with a broad pale lip."""
    bowl = ellipsoid((430, 380, 350), (0, 925, 60))
    edge = lambda p: np.abs(p[:, 0]) - 105 - .62 * (p[:, 1] - 560)
    lip = lambda p: 38 * np.exp(-((edge(p) - 66) / 58) ** 2) * smooth(60, 200, p[:, 2])
    return cut(bump(bowl, lip), lambda p: np.maximum(edge(p) * .8, 292 - p[:, 2]), k=22)


def ribs():
    """Plates that overlap at its sides."""
    return union(place(ellipsoid((70, 150, 240)), at=(446, 1130, -20), rz=-8), place(ellipsoid((70, 140, 220)), at=(446, 990, 0), rz=6), place(ellipsoid((64, 130, 190)), at=(414, 850, 0), rz=24), k=5)


def hinge():
    """The joint that carries the pod."""
    return union(ellipsoid((88, 134, 116), (536, 950, 60)), cone((570, 930, 80), (720, 850, 110), 62, 66), k=24)


def inside():
    """Black works between the shells, and the axles of the spheres."""
    return union(ellipsoid((440, 340, 320), (0, 980, -20)), ellipsoid((250, 210, 330), (0, 560, -110)), ellipsoid((150, 200, 150), (0, 540, 200)),
                 *[cone((k * 120, 500, -190), (k * 400, 345, -230), 80, 60) for k in (1, -1)], k=40)


def chin():
    return ellipsoid((156, 140, 144), (0, 352, 262))


def fin():
    """The small keel below the chin."""
    return spindle([(300, 0, 50, 205, 60), (235, 0, 52, 200, 62), (150, 0, 62, 188, 66), (60, 0, 56, 178, 56), (0, 0, 42, 188, 38), (-45, 0, 20, 206, 14)], 2.2)


def strut():
    """The tail: a flat arm that bends down between the spheres to a broad foot."""
    line = [(0, 700, -330), (0, 590, -450), (0, 430, -585), (0, 280, -668), (0, 185, -690)]
    narrow = A([.5, 1, 1], np.float32)
    arm = tube(A(line) * narrow, [36, 36, 34, 33, 30])
    return union(lambda p: arm(p * narrow), ellipsoid((98, 62, 40), (0, 190, -690)), k=24)


SKULL = [(1190, 7, 10, 400), (1165, 32, 38, 409), (1080, 50, 56, 455), (960, 55, 64, 501), (840, 61, 70, 542), (740, 80, 78, 567), (640, 108, 84, 578), (560, 86, 78, 578), (480, 74, 78, 575), (420, 64, 70, 565), (360, 38, 46, 547), (336, 9, 12, 539)]
EYES = [((0, 748, 618), 42), ((-62, 632, 622), 38), ((62, 632, 622), 38)]


def skull():
    """The long shield of the face, with sockets, slits for a nose and an open mouth."""
    face = loft_y(kit.flow(SKULL, 50), power=1.7)
    brow = [ellipsoid((60, 26, 36), (k * 66, 684, 615)) for k in (1, -1)]
    cheek = [ellipsoid((34, 60, 44), (k * 78, 560, 589)) for k in (1, -1)]
    sockets = [ellipsoid((r * 1.02, r * 1.02, r * 1.1), at) for at, r in EYES]
    slits = [ellipsoid((9, 58, 50), (k * 16, 538, 648)) for k in (1, -1)]
    f = cut(union(face, *brow, *cheek, k=22), ellipsoid((66, 44, 66), (0, 402, 622)), *sockets, *slits, k=7)
    f.haste = 2.5
    return f


def eyes():
    return [ellipsoid((r * .92, r * .92, r * .92), at) for at, r in EYES]


def lamps():
    return union(ellipsoid((15, 18, 14), (0, 1108, 489)), ellipsoid((15, 18, 14), (0, 1022, 528)))


def teeth():
    front = lambda x: 612 - 24 * (x / 62) ** 2
    return union(*[cone((x, 446, front(x) - 8), (x * .95, 414, front(x)), 10.5, 9) for x in (-50, -30, -10, 10, 30, 50)], *[cone((x, 358, front(x) - 22), (x * .97, 382, front(x) - 12), 8.5, 8) for x in (-40, -20, 0, 20, 40)])


def scales():
    """A row of knuckles down each side of the skull."""
    z = lambda y: float(np.interp(y, [r[0] for r in SKULL[::-1]], [r[3] for r in SKULL[::-1]]))
    return union(*[place(ellipsoid((r, 62, 50)), at=(x, y, z(y) - 40), rz=-7, rx=16) for x, y, r in ((76, 1092, 26), (92, 1000, 31), (102, 906, 33), (112, 814, 33), (120, 730, 28))], k=2)


def hoses():
    """Ribbed feelers that loop back from the jaw."""
    out = []
    for path in ([(78, 700, 539), (170, 706, 500), (212, 620, 500), (170, 552, 539), (90, 540, 586)],
                 [(68, 430, 586), (138, 420, 539), (190, 474, 461), (184, 580, 406), (146, 660, 383)]):
        line = tube(path, [12] * 5)
        q = np.vstack([A(path[0]), A(path)])
        t = np.linspace(0, len(path) - 1, 13)
        dots = np.stack([np.interp(t, range(len(path)), A(path)[:, i]) for i in range(3)], 1)
        out += [line] + [ellipsoid((19, 19, 19), d) for d in dots]
    return union(*out, k=3)


def web():
    """Dark cables between the skull and the chest."""
    return tube([(0, 1150, 345), (0, 1000, 420), (0, 840, 465), (0, 660, 490), (0, 480, 490)], [84, 100, 96, 86, 56])


POD = [(1238, 814, 11, 118, 31), (1164, 814, 17, 120, 103), (1054, 816, 46, 122, 151), (950, 804, 98, 126, 190), (840, 754, 154, 128, 210), (740, 694, 208, 128, 223), (640, 664, 232, 128, 228), (520, 664, 218, 132, 223), 
       (430, 668, 184, 138, 202), (350, 664, 160, 142, 175), (296, 658, 136, 146, 147), (262, 654, 108, 146, 118)]


def pod():
    """A gun pod: a claw-shaped shell with a lip along its front edge, open below where the guns stick out."""
    body = spindle(POD)
    lip = lambda p: -7 * np.exp(-((p[:, 2] - np.interp(p[:, 1], [430, 640, 950, 1230], [330, 330, 286, 196])) / 20) ** 2) * smooth(760, 960, p[:, 1]) * smooth(1210, 1090, p[:, 1])
    f = cut(bump(body, lip), ellipsoid((112, 90, 126), DRUM_AT + [0, -48, 0]), k=16)
    f.haste = 3
    return f


def drum():
    """What holds the guns, with fins between them."""
    out = [cone(DRUM_AT + AXIS * -40, DRUM_AT + AXIS * 50, 96, 62), cone(DRUM_AT, DRUM_AT + AXIS * 120, 34, 18)]
    for a in (45, 135, 225, 315):
        out.append(cone(DRUM_AT + around(a, 84) + AXIS * -10, DRUM_AT + around(a, 52) + AXIS * 116, 18, 8))
    return union(*out, k=6)


def gun(angle):
    """One barrel, which leans in towards the others while the pod hangs."""
    root, end = DRUM_AT + around(angle, 78), DRUM_AT + around(angle, 40) + AXIS * 178
    way = unit(end - root)
    rings = [cone(root + way * d, root + way * (d + 12), r, r) for d, r in ((56, 42), (96, 39), (150, 31))]
    bore = cone(end - way * 40, end + way * 30, 17, 17)
    return cut(union(cone(root - way * 20, end, 37, 27), *rings, k=5), bore, k=3)


def pointer(angle):
    root, end = DRUM_AT + around(angle, 80), DRUM_AT + around(angle, 40) + AXIS * 158
    return union(cone(root - AXIS * 20, end, 29, 10), cone(root, root + AXIS * 60, 33, 27), k=5)


def bulb(angle):
    return ellipsoid((18, 18, 18), DRUM_AT + around(angle, 98) + AXIS * 62)


def mark():
    """The purple sign on its left dome: a steep triangle."""
    ball = dome()

    def f(p):
        x, y = p[:, 0] - 394, p[:, 1] - 1186
        half = np.interp(y, [0, 14, 40, 78, 92], [44, 42, 22, 10, 6])
        region = np.maximum(np.abs(x) - half, np.maximum(-y, y - 92)) * .7
        return np.maximum(np.maximum(np.abs(ball(p) - 1) - 8, region), 420 - p[:, 2])
    return f


def coil():
    """A spring that bursts out from behind the dome when it dies."""
    a = np.linspace(0, 2 * np.pi * 5, 56)
    ring = np.stack([575 + .16 * a * 5 + 84 * np.cos(a), 1190 + 9.2 * a, 250 + 84 * np.sin(a)], 1)
    return union(tube(ring, [23] * len(ring)), cone((400, 1200, 230), ring[0], 30, 24), cone((560, 1200, 250), (580, 1500, 250), 26, 22), k=5)


def trickle(surface, path, wide, deep=9):
    """Goo that runs down over a surface: a line, seen from the front, laid on it."""
    path = A(path, float)
    drops = [(q, wide * 1.7) for q in path[1::2]]

    def f(p):
        d = np.full(len(p), 1e6)
        for a, b in zip(path, path[1:]):
            t = np.clip(((p[:, :2] - a) @ (b - a)) / ((b - a) @ (b - a)), 0, 1)
            d = np.minimum(d, np.linalg.norm(p[:, :2] - a - t[:, None] * (b - a), axis=1) - wide)
        for q, r in drops:
            d = np.minimum(d, np.linalg.norm(p[:, :2] - q, axis=1) - r)
        return np.maximum(np.maximum(d * .8, np.abs(surface(p)) - deep), -p[:, 2])
    return f


def arc(seed):
    """A jagged spark over the skull."""
    r = np.random.RandomState(20 + seed)
    y = np.linspace(1090 - 60 * (seed % 3), 420 + 70 * (seed % 2), 15)
    z = np.interp(y, [q[0] for q in SKULL[::-1]], [q[3] + q[2] for q in SKULL[::-1]])
    side = (-1) ** seed
    x = side * np.interp(y, [360, 480, 640, 840, 1160], [66, 84, 104, 66, 34]) * r.uniform(.25, 1.1, 15) + r.uniform(-14, 14, 15)
    line = np.stack([x, y, z + r.uniform(-8, 14, 15)], 1)
    fork = [line[6]]
    for _ in range(4):
        fork.append(fork[-1] + A([side * r.uniform(20, 60), r.uniform(-60, 30), r.uniform(-50, 10)]))
    return union(*[cone(a, b, 6.5, 6.5) for a, b in zip(line, line[1:])], *[cone(a, b, 6, 4.5) for a, b in zip(fork, fork[1:])])


def flare():
    """The fire at a muzzle: longest along y."""
    r = np.random.RandomState(3)
    return union(ellipsoid((78, 112, 78)), *[ellipsoid((48, 60, 48), unit(r.normal(size=3)) * [66, 88, 66]) for _ in range(11)], k=26)


def puff(i):
    r = np.random.RandomState(40 + i)
    out = [ellipsoid((190, 220, 190))] + [ellipsoid(r.uniform(90, 150, 3), unit(r.normal(size=3)) * 150) for _ in range(6)]
    return union(*out, k=60)


def rubble():
    """All that is left in the end: a few bits of plate."""
    r = np.random.RandomState(5)
    out = []
    for i in range(7):
        a, far = r.uniform(0, 6.28), r.uniform(20, 170)
        curve = ellipsoid((r.uniform(22, 46), 10, r.uniform(16, 34)))
        out.append(place(cut(curve, ellipsoid((50, 10, 44), (0, -8, 0)), k=2), at=(np.cos(a) * far, 12, np.sin(a) * far), rx=r.uniform(-30, 30), ry=r.uniform(0, 180), rz=r.uniform(-30, 30)))
    return union(*out)


TEAR = lambda p: (p[:, 1] + 110 * (noise(p * .016, 5) - .5) + 60 * (noise(p * .06, 6) - .5) + .25 * (np.abs(p[:, 0]) - 752) > 925).astype(int)


def parts():
    two = lambda f, m, b, voxel=14, **kw: sides(RIG, f, m, b, voxel=voxel, **kw)
    out = [
        Part(shell(), HULL, "Trunk", voxel=13, keep=.24),
        Part(stern(), HULL, "Trunk", voxel=15, keep=.2),
        Part(keel(), HULL, "Trunk", voxel=15, keep=.2),
        Part(inside(), DARK, "Trunk", voxel=17, keep=.16),
        Part(chin(), PLAIN, "Trunk", voxel=12, keep=.24),
        Part(fin(), HULL, "Trunk", voxel=9, keep=.3),
        Part(ellipsoid((13, 13, 13), (14, 22, 226)), LAMP, "Trunk", voxel=5, keep=.4),
        Part(strut(), PLAIN, "Trunk", voxel=10, keep=.26),
        *two(ribs(), HULL, "Trunk", voxel=12, keep=.26),
        *two(hinge(), HULL, "Trunk", voxel=12, keep=.2),
        *two(dome(), PLAIN, "Dome", voxel=12, keep=.24),
        Part(mark(), MARK, "DomeL", voxel=5, keep=.3, scene=False),
        *two(ellipsoid((330, 330, 330), BALL_AT), SPHERE, "Ball", voxel=16, keep=.3),
        Part(skull(), FACE, "Head", voxel=6.5, keep=.26, fine=1.5),
        *[Part(eye, EYE, "Head", voxel=6, keep=.4) for eye in eyes()],
        Part(lamps(), LAMP, "Head", voxel=5, keep=.4),
        Part(teeth(), TOOTH, "Head", voxel=4.5, keep=.4),
        *two(scales(), FACE, "Head", voxel=8, keep=.3),
        *two(hoses(), BONE, "Head", voxel=7, keep=.34),
        Part(web(), DARK, "Head", voxel=14, keep=.2),
        *[Part(pod() if k > 0 else kit.mirrored(pod()), [CLAW, CLAW], [f"Arm{s}", f"Horn{s}"], voxel=9.5, keep=.22, split=TEAR) for s, k in (("L", 1), ("R", -1))],
        *two(spindle([(1010, 798, 40, 130, 140), (930, 788, 74, 130, 170), (800, 732, 130, 130, 190), (640, 664, 190, 130, 200)]), DARK, "Arm", voxel=16, keep=.14, scene=False),
        *two(drum(), GUN, "Drum", voxel=8, keep=.3),
    ]
    for name, a in PRONGS:
        if name.startswith("Gun"):
            out += two(gun(a), GUN, name, voxel=5.5, keep=.3)
        else:
            out += two(pointer(a), GUN, name, voxel=6, keep=.3) + two(bulb(a), LAMP, name, voxel=5, keep=.4)
    out += [
        Part(coil(), BONE, "Coil", voxel=10, keep=.3, scene=False),
        Part(trickle(shell(), [(300, 1235), (430, 1215), (545, 1225), (560, 1160), (500, 1090), (470, 1010)], 13), GOO, "Goo", voxel=7, keep=.3, scene=False),
        Part(trickle(shell(), [(-60, 1330), (-64, 1250), (-50, 1180), (-56, 1130)], 8), GOO, "Goo", voxel=7, keep=.3, scene=False),
        Part(trickle(pod(), [(742, 980), (642, 800), (624, 700), (642, 610), (624, 500)], 13), GOO, "GooL", voxel=7, keep=.3, scene=False),
        Part(kit.mirrored(union(trickle(pod(), [(742, 940), (740, 880), (775, 850), (850, 815), (885, 760), (872, 715)], 13), trickle(pod(), [(728, 905), (690, 850), (704, 790), (670, 750)], 9))), GOO, "GooR", voxel=7, keep=.3, scene=False),
        Part(rubble(), GUN, "Rest", voxel=6, keep=.4, scene=False),
        *[Part(arc(i), VOLT, f"Arc{i}", voxel=5.5, keep=.3, scene=False) for i in range(ARCS)],
        *[Part(flare(), FLASH, lambda p, a=f"Fire{i}{s}", b=f"Fire{i + 2}{s}": ([a] * len(p), [b] * len(p), np.full(len(p), .5)), voxel=11, keep=.3, scene=False) for s in "LR" for i in (0, 1)],
        *[Part(puff(i), FIRE if i < len(BLASTS) else SMOKE, lambda p, i=i: ([f"Puff{i}"] * len(p), [f"Turn{i}"] * len(p), np.full(len(p), .5)), voxel=26, keep=.2, scene=False) for i in range(PUFFS)],
    ]
    return out


# ---- poses ----

def pose(raised=0.0, spin=0.0, flash=0.0, whole=(turn(), (0, 0, 0)), broken=False, **moves):
    """raised: 0 the pods hang, 1 they point forwards. spin: of the guns, in degrees. flash: the size of the fire at the muzzles."""
    moves = {s: moves.get(s, turn(-90 * raised)) for s in ("ArmL", "ArmR")} | {k: v for k, v in moves.items() if k[:3] != "Arm"}
    lean = 13 * raised
    for s, k in (("L", 1), ("R", -1)):
        flip = A([k, 1, 1])
        axis, across, over = AXIS * flip, ACROSS * flip, OVER * flip
        moves["Drum" + s] = kit.about(axis, spin * k)
        for name, a in PRONGS:
            out = around(a, 1) * flip
            moves[name + s] = kit.about(np.cross(axis, out), lean)
    w = rest(RIG, Trunk=whole, **moves)
    GLOW.place(RIG, w, bool(flash > .3))
    for s, k in (("L", 1), ("R", -1)):
        for i, (name, a) in enumerate((PRONGS[0], PRONGS[2])):
            r, at = w[name + s]
            end = (DRUM_AT + around(a, 40) + AXIS * 178) * [k, 1, 1]
            tip = at + r @ (end - RIG.joint[name + s])
            way = r @ unit(end - (DRUM_AT + around(a, 78)) * [k, 1, 1])
            if flash > .05:
                kit.swell(w, f"Fire{i}{s}", f"Fire{i + 2}{s}", tip + way * 40 * flash, way, min(flash, 1))
            else:
                put_away(RIG, w, f"Fire{i}{s}", f"Fire{i + 2}{s}")
    put_away(RIG, w, "Rest", *[f"{half}{i}" for i in range(PUFFS) for half in ("Puff", "Turn")], *[f"Arc{i}" for i in range(ARCS)])
    if not broken:
        put_away(RIG, w, "Coil", "Goo", "GooL", "GooR")
    else:
        put_away(RIG, w, "HornR")
    return w


def firing(ticks=6):
    """The guns turn a quarter for each frame of the sprite; the fire flickers."""
    return [pose(1, 90 * t / 3, .78 + .22 * np.cos(t * 2 * np.pi / 3), whole=(turn(-.6 * (1 - np.cos(t * 2 * np.pi / 3))), (0, 0, -7 * (1 - np.cos(t * 2 * np.pi / 3)))))
            for t in range(ticks + 1)]


def launching(ticks=20):
    """A missile leaves at the 10th tick: it braces itself, is thrown back and swings home."""
    out = []
    for t in range(ticks + 1):
        ready, kick = smooth(2, 9, t) * smooth(13, 10, t), smooth(9.5, 11, t) * smooth(20, 11.5, t)
        out.append(pose(whole=(turn(4 * ready - 7 * kick), (0, -14 * ready + 10 * kick, 16 * ready - 46 * kick)), DomeL=(turn(), (0, 0, -34 * kick)), DomeR=(turn(), (0, 0, -34 * kick)), Head=turn(-4 * ready + 6 * kick),
                        ArmL=turn(6 * kick), ArmR=turn(6 * kick)))
    return out


def dying(ticks=20):
    """Torn open and leaking, it lurches as it comes down, with fire and sparks. The game repeats this until it hits the
    ground, so the end meets the start."""
    out, r = [], np.random.RandomState(9)
    for t in range(ticks + 1):
        a = 2 * np.pi * t / ticks
        sway, nod = np.sin(a), 1 - np.cos(a)
        whole = turn(5 + 5 * nod + 2 * np.sin(5 * a), 9 * sway, 5 + 6 * np.sin(a + .6) + 1.5 * np.sin(7 * a))
        w = pose(whole=(whole, (0, -20 * nod, 0)), broken=True, Head=(turn(-4 + 4 * nod, 6 * np.sin(2 * a), -12 + 3 * sway), (30, 0, 10)),
                 DomeL=(turn(-34 + 3 * sway, 12, -20 + 2 * np.sin(3 * a)), (26, 34, 24)), DomeR=(turn(6, 0, 10), (-10, -8, 0)),
                 ArmL=turn(-10 + 6 * nod, 0, -9 + 4 * sway), ArmR=(turn(-10 + 4 * nod, 0, 56 + 5 * np.sin(2 * a)), (-70, -60, 40)))
        for i in r.permutation(ARCS)[:3]:
            m, at = w["Head"]
            w[f"Arc{i}"] = (m, at)
        m, at = w["Trunk"]
        for i, (where, start, size) in enumerate(BLASTS):
            spot = at + m @ (A(where, float) - RIG.joint["Trunk"])
            age = t - start
            if 0 <= age < 7:
                burn = smooth(-1, 2, age) * smooth(7, 3, age)
                if burn > .08:
                    kit.swell(w, f"Puff{i}", f"Turn{i}", spot + [0, 14 * age, 0], (.2, 1, .1), size * burn)
            if 2 <= age and t < ticks:
                drift = smooth(1, 5, age) * smooth(ticks - .2, ticks - 6, t)
                if drift > .08:
                    j = i + len(BLASTS)
                    kit.swell(w, f"Puff{j}", f"Turn{j}", spot + [0, 60 + 50 * age, -8 * age], (0, 1, .1 * (i % 3 - 1)), .85 * drift)
        out.append(w)
    return out


def left():
    w = pose()
    put_away(RIG, w, "Trunk")
    w["Rest"] = (turn(), A([0, 0, 0], float))
    return w


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    down = falls.mirrored(RIG, dying())
    return {5: [down, dying(), down], 6: [falls.spun([w, w], yaw)[1:] for w, yaw in ((falls.mirror(RIG, left()), 95), (left(), 190), (falls.mirror(RIG, left()), 280))]}


def sequences():
    return {0: ("idle", [pose()]), 1: ("firing", firing()), 2: ("missile shot", launching()), 5: ("dying", dying()), 6: ("exploding", [left()])}


# ---- skin ----

BLUE = [(0, 0, 0), (18, 18, 22), (36, 37, 44), (60, 62, 73), (84, 87, 102), (109, 111, 132), (133, 136, 161), (157, 161, 190), (193, 198, 234)]
GREY = [(0, 0, 0), (15, 15, 15), (30, 30, 30), (45, 45, 45), (75, 75, 75), (120, 120, 120), (180, 180, 180), (240, 240, 240)]
RED = [(20, 0, 1), (59, 0, 4), (118, 0, 8), (196, 0, 14), (255, 0, 18), (255, 150, 150)]
PURPLE = [(50, 0, 31), (111, 0, 69), (161, 0, 100)]
YELLOW = [(40, 36, 4), (118, 107, 10), (196, 178, 17), (254, 234, 58), (254, 244, 149), (255, 255, 230)]
GREEN = [(0, 20, 0), (0, 59, 0), (0, 118, 0), (0, 177, 0), (90, 230, 90)]


def hull(p, n, ao, edge, crease=True):
    """Dull metal, pitted, light above and nearly black where the shells meet and below."""
    light = smooth(-.62, .92, .82 * n[:, 1] + .36 * np.abs(n[:, 2]) + .36 * np.abs(n[:, 0]))
    old = .22 * (noise(p * .007, 3) - .5) + .14 * (noise(p * .03, 5) - .5) + .06 * (noise(p * .11, 4) - .5)
    pits = smooth(.70, .82, noise(p * .021, 11)) * smooth(.50, .66, noise(p * .006, 12)) + .8 * smooth(.76, .86, noise(p * .052, 13)) * smooth(.45, .62, noise(p * .008, 14))
    v = .05 + .84 * light * (1 + old) - .20 * pits
    # The pods blacken towards the guns.
    scorched = smooth(455, 330, p[:, 1]) * smooth(460, 520, np.abs(p[:, 0])) * smooth(-150, -110, p[:, 2])
    hidden = smooth(330, 190, np.abs(p[:, 0])) * smooth(180, 260, p[:, 2]) * smooth(1000, 900, p[:, 1]) * smooth(470, 560, p[:, 1]) * (p[:, 2] < 470)
    v = v * (1 - .5 * hidden)
    if crease:  # the shells throw black shadows on what lies below their edges
        below = rim(p) - p[:, 1]
        lip = np.abs(p[:, 0]) - 171 - .62 * (p[:, 1] - 560)
        v = v + .20 * np.exp(-(lip / 40) ** 2) * smooth(120, 220, p[:, 2]) * smooth(530, 580, p[:, 1]) * smooth(980, 900, p[:, 1]) * (p[:, 2] < 460)
        v = v * (1 - .85 * smooth(-6, 8, below) * smooth(190, 20, below) * smooth(560, 700, p[:, 1]))
        v = v * (1 - .8 * smooth(140, 205, p[:, 1]) * smooth(330, 280, p[:, 1]) * smooth(90, 60, np.abs(p[:, 0])))
    return np.clip(v + .30 * np.clip(edge - .55, 0, 1), 0, 1) * (.06 + .94 * ao ** 1.7) * (1 - .88 * scorched)


def claw(p, n, ao, edge):
    """The pods: paler, and darker at the mouth."""
    light = smooth(-1.0, .8, .45 * n[:, 1] + .30 * n[:, 2] + .55 * np.abs(n[:, 0]))
    old = .22 * (noise(p * .007, 3) - .5) + .12 * (noise(p * .03, 5) - .5)
    pits = smooth(.70, .82, noise(p * .021, 11)) * smooth(.50, .66, noise(p * .006, 12))
    v = .04 + .72 * light * (1 + old) - .18 * pits
    return np.clip(v + .30 * np.clip(edge - .55, 0, 1), 0, 1) * (.12 + .88 * ao ** 1.3) * (1 - .6 * smooth(380, 275, p[:, 1]))


def face(p, n, ao, edge):
    """The skull: dark metal with a pale ridge down the middle, black lines beside it and a black mouth."""
    x = np.abs(p[:, 0])
    wide = np.interp(p[:, 1], [q[0] for q in SKULL[::-1]], [q[1] for q in SKULL[::-1]])
    light = smooth(-.5, .95, .55 * n[:, 1] + .62 * n[:, 2] - .10 * n[:, 0])
    ridge = np.exp(-(x / (.34 * wide + 4)) ** 2) * smooth(660, 760, p[:, 1])
    line = np.exp(-((x - .60 * wide) / 8) ** 2) * smooth(700, 780, p[:, 1])
    v = .08 + .66 * light + .50 * ridge * light + .07 * (noise(p * .04, 5) - .5)
    mouth = smooth(470, 452, p[:, 1]) * smooth(338, 352, p[:, 1]) * smooth(88, 70, x)
    return np.clip(v + .34 * np.clip(edge - .5, 0, 1), 0, 1) * (1 - .85 * line) * (1 - .92 * mouth) * (.05 + .95 * ao ** 1.4)


def orb(p, n, ao, edge):
    return .16 + .14 * n[:, 1] + .02 * (noise(p * .012, 3) - .5)


def spent(p, n, ao, edge):
    v = .34 + .34 * n[:, 1] + .30 * (noise(p * .04, 2) - .5)
    return np.clip(v + .5 * np.clip(edge - .45, 0, 1), .03, 1) * (.08 + .92 * ao ** 1.4)


def billow(p, n, ao, edge):
    return .62 + .9 * (noise(p * .012, 6) - .5) + .5 * (noise(p * .04, 7) - .5)


MATERIALS = [
    Material([BLUE], hull, gloss=lambda v: .12 + .18 * v, relief=.25, grain=.3),
    Material([BLUE], lambda p, *a: hull(p, *a, crease=False) * (.62 + .38 * smooth(480, 560, p[:, 1])) * (1 - .3 * smooth(-150, -260, p[:, 2])), gloss=lambda v: .12 + .30 * v, relief=.25, grain=.3),
    Material([BLUE], claw, gloss=lambda v: .22 + .22 * v, relief=.25, grain=.3),
    Material([BLUE], face, gloss=.45, relief=.3, grain=.4),
    Material([GREY], kit.level(kit.horn, .3, 1.1), gloss=.6, relief=.1, grain=0),
    Material([BLUE], lambda *a: hull(*a) * .16, gloss=.25, relief=.4),
    Material([GREY], orb, gloss=.76, relief=0, grain=0),
    Material([GREY], kit.level(kit.horn, .0, .72), gloss=.55, relief=.3, grain=.4),
    Material([RED], kit.level(kit.eye, 0, .46), glow=.06, gloss=.8, relief=0),
    Material([RED], kit.level(kit.eye, .3, .75), glow=.3, gloss=.6, relief=0),
    Material([PURPLE], kit.level(kit.bright, 0, .9), gloss=.3, relief=0),
    Material([GREY], spent, gloss=.45, relief=.4, grain=.6),
    Material([GREEN], kit.level(kit.wet, .05, .5), glow=0, gloss=.7, relief=.2, grain=0),
    Material([[(90, 60, 0), (150, 110, 2), (204, 154, 8), (236, 186, 30)]], kit.level(kit.bright, 0, .5), glow=1, gloss=.3, relief=0),
    Material([[(70, 54, 0), (150, 120, 0), (222, 182, 0), (246, 208, 10)]], kit.level(billow, .3, 1), glow=kit.LASTING, gloss=kit.CLOUD),
    Material([[(40, 0, 0), (190, 30, 0), (255, 130, 10), (255, 225, 110), (255, 255, 220)]], billow, glow=1, gloss=kit.CLOUD),
    Material([[(0, 0, 0), (60, 60, 64), (150, 150, 156)]], kit.level(billow, .45, .8), glow=1, gloss=kit.CLOUD),
]

if __name__ == "__main__":
    Creature("juggernaut", "The first game's juggernaut", 21, RIG, parts, sequences(), MATERIALS, others=others, first=True, scale=.93, stays="Its sparks (3) and its missile (4) are missile.mml.", detail=.8,
             flash=(GLOW, (.46, .37, .02), 330)).main()
