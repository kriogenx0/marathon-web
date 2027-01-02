"""The first game's cyborg leader, modelled after its sprites (its Shapes collection 29): a brain
under glass on a face with three red eyes, a trunk of hoses and ribs, two hands that stand on
cables, and a skirt of hoses that carries it all. It never walks.
"""
import numpy as np

import falls
import kit
from kit import A, Creature, Material, chain, mirrored, noise, rest, smooth, tube
from rig import Part, Skeleton, turn, unit
from sdf import both, bump, cone, cut, cyl, ellipsoid, place, torus, union

HOSE, STEEL, GOLD, BONE, EYE, PALM, BRAIN, SAC, GORE, CHROME, GLASS = range(11)
FLIP = A([-1, 1, 1], float)

# ---- where things are, in world units; the sprite's pixels are 8 of them ----

EYES = [A([33, 832, 98]), A([-33, 832, 98]), A([0, 793, 106])]
SCOPE = A([0, 1050, 0])
KNOB = A([100, 1010, 0])
HAND = A([318, 484, 40])
SAC_AT = A([0, 330, 78])

# The hoses of the skirt, for its left; the right ones are a little different. From the hips to the floor.
SKIRT = [
    [(60, 385, 20), (148, 374, 50), (208, 338, 80), (258, 280, 108), (286, 200, 128), (292, 115, 142), (290, 50, 165), (318, 24, 205), (356, 15, 238)],
    [(40, 352, 60), (112, 320, 108), (172, 290, 138), (228, 255, 165), (260, 200, 180), (266, 130, 188), (258, 62, 206), (268, 18, 262)],
    [(30, 350, 70), (74, 306, 125), (94, 240, 165), (118, 180, 196), (164, 124, 212), (226, 78, 224), (282, 34, 254), (330, 16, 306)],
    [(38, 330, 30), (104, 290, 74), (168, 264, 98), (212, 222, 118), (222, 166, 138), (196, 114, 168), (146, 76, 204), (100, 34, 250), (82, 15, 300)],
    [(24, 344, 80), (62, 288, 142), (74, 214, 184), (52, 150, 216), (4, 100, 238), (-52, 66, 252), (-108, 38, 270), (-156, 15, 312)],
    [(60, 338, -10), (130, 300, -14), (178, 226, 0), (190, 140, 30), (190, 62, 76), (196, 15, 124)],
    [(24, 320, 30), (66, 262, 50), (84, 180, 64), (78, 90, 84), (94, 15, 118)],
    [(60, 364, -20), (160, 344, -52), (232, 284, -84), (266, 190, -104), (274, 90, -126), (322, 15, -166)],
    [(40, 348, -40), (112, 312, -104), (172, 240, -150), (192, 150, -182), (202, 62, -214), (244, 15, -262)],
    [(14, 344, -52), (44, 298, -130), (62, 220, -186), (50, 130, -220), (72, 52, -244), (58, 15, -304)],
]
SKIRT_R = [1.0, .98, 1.0, 1.02, 1.0, .96, .9, 1.0, 1.02, 1.0]


def across(i):
    """The hose of its right that belongs to hose i of its left, moved a little so that they pass each other."""
    r = np.random.RandomState(60 + i)
    line = A(SKIRT[i], float) * FLIP
    shift = np.outer(np.sin(np.linspace(0, np.pi, len(line))), r.uniform(-16, 16, 3) + [0, 0, -34 if i == 4 else 0])
    return line + shift


def drawn(line):
    """The feet stand a little closer than they were drawn: near ones look larger than on the flat sprite."""
    line = A(line, float)
    return line * np.column_stack([1 - .12 * smooth(300, 20, line[:, 1]), np.ones(len(line)), 1 - .24 * smooth(330, 20, line[:, 1])])


HOSES = []  # (points, radii, bones' name): all of the ribbed hoses, for their shape and their skin
for i, line in enumerate(SKIRT):
    n = len(line)
    fat = np.interp(np.linspace(0, 1, n), [0, .2, .8, 1], [23, 20, 17, 13]) * SKIRT_R[i]
    HOSES += [(drawn(line), fat, f"Foot{i}L"), (drawn(across(i)), fat, f"Foot{i}R")]
CHEST = [
    ([(46, 742, 34), (104, 790, 26), (164, 774, 18), (200, 716, 22), (188, 654, 42), (138, 610, 70), (76, 588, 88)], [27, 31, 32, 31, 29, 26, 21]),
    ([(62, 716, 74), (104, 728, 82), (142, 712, 88), (148, 676, 94), (122, 648, 102), (84, 642, 106), (48, 622, 100)], [11, 14, 15, 15, 14, 12, 9]),
    ([(46, 746, -30), (118, 788, -40), (186, 752, -52), (206, 682, -56), (184, 610, -50), (120, 566, -40), (60, 530, -50)], [28, 31, 32, 31, 29, 27, 22]),
    ([(176, 664, -6), (214, 606, 4), (216, 540, 18), (200, 482, 34), (204, 456, 44)], [26, 25, 22, 19, 18]),
    ([(110, 612, 56), (160, 566, 72), (172, 512, 78), (146, 470, 84), (150, 446, 90)], [17, 17, 15, 14, 13]),
    ([(56, 600, 96), (100, 558, 106), (106, 510, 102), (74, 470, 88), (40, 452, 66)], [16, 17, 17, 15, 13]),
    ([(100, 640, -74), (156, 560, -82), (136, 484, -74), (66, 440, -44)], [24, 25, 23, 18]),
    ([(26, 584, 98), (58, 532, 108), (48, 484, 98), (22, 452, 72)], [8, 9, 9, 7.5]),
    ([(26, 700, 44), (30, 742, 34), (34, 790, 24), (40, 840, 0)], [15, 15, 14, 14]),
    ([(28, 700, -40), (34, 748, -44), (44, 800, -50), (48, 850, -48)], [17, 17, 16, 16]),
]
for line, fat in CHEST:
    HOSES += [(A(line, float), A(fat, float), "Trunk"), (A(line, float) * FLIP, A(fat, float), "Trunk")]
# What the hands stand on: a cable that comes out of the skirt, and a second one that joins it.
CABLES = [([(318, 462, 40), (332, 424, 42), (346, 384, 48), (350, 318, 60), (336, 266, 74), (292, 236, 92), (250, 222, 104)], [21, 25, 25, 15, 12, 12, 13]),
          ([(346, 350, 52), (312, 330, 60), (266, 302, 84), (232, 276, 110)], [10, 9, 9, 10])]
# Thin leads from the glass to the shoulders.
LEADS = [[(104, 926, 0), (142, 930, -4), (184, 916, -6), (204, 884, -4), (198, 850, 2), (178, 826, 10), (164, 796, 16)]]

BONES = {"Hips": (None, (0, 360, 0)), "Trunk": ("Hips", (0, 430, 0)), "Head": ("Trunk", (0, 760, 0)), "Scope": ("Head", tuple(SCOPE)), "Brain": ("Head", (0, 944, 4)), "Face": ("Head", (0, 820, 40)), "Sac": ("Hips", tuple(SAC_AT))}
for s_, x_ in (("L", 1), ("R", -1)):
    side = A([x_, 1, 1])
    BONES |= {"Hand" + s_: (None, tuple(HAND * side)), "Tips" + s_: ("Hand" + s_, tuple((HAND + [0, 76, 6]) * side)), "Knob" + s_: ("Head", tuple(KNOB * side)), "Lead" + s_: ("Head", tuple(A(LEADS[0][-1]) * side))}
    BONES |= {f"Foot{i}{s_}": (None, tuple(A(line[-3], float) * side)) for i, line in enumerate(SKIRT)}
BONES |= {f"Eye{i}": ("Head", tuple(at)) for i, at in enumerate(EYES)}
SHARDS = [(1, 1, 1), (-1, 1, 1), (1, 1, -1), (-1, 1, -1), (1, -1, 0), (-1, -1, 0)]  # the pieces the glass breaks into
BONES |= {f"Shard{i}": ("Head", tuple(A([0, 942, 6]) + A(c) * [66, 50, 60])) for i, c in enumerate(SHARDS)}
BONES |= {f"Bit{i}": (None, (0, 0, 0)) for i in range(6)} | {"Bleed": ("Trunk", (0, 640, 60)), "Run": ("Trunk", (0, 560, 60)), "Drip": ("Sac", (0, 230, 90)), "Flood": ("Head", (0, 900, 20))}
BONES |= {name + twin: (None, (0, 0, 0)) for name in ("Splash", "Wave") for twin in ("", "2")}
SLIM = A([.93, 1, 1])  # near the viewer it looks wider than the flat sprite did
RIG = Skeleton({n: (above, tuple(A(at, float) * SLIM)) for n, (above, at) in BONES.items()})


# ---- shapes ----

def curve(points, radii, steps=5):
    """The same smooth line that tube() follows: its points, radii and how far along they are."""
    q = np.column_stack([A(points, float), radii])
    ends = np.vstack([2 * q[0] - q[1], q, 2 * q[-1] - q[-2]])
    t = np.arange(steps)[:, None] / steps
    line = [((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3) / 2 for a, b, c, d in zip(ends, ends[1:], ends[2:], ends[3:])]
    line = np.vstack([*line, q[-1:]])
    return line[:, :3], line[:, 3], np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(line[:, :3], axis=0), axis=1))])


def strip(points, wide, thick, lean=0.0, axis=None, ends=None):
    """A flat band that bends round the body: wide across, thick outwards. lean: how far its outside looks up.
    ends: how wide it is at each point, as a share."""
    line, share, _ = curve(points, np.ones(len(points)) if ends is None else ends)
    pieces = []
    for a, b, w in zip(line, line[1:], (share[1:] + share[:-1]) / 2):
        along = b - a
        far = np.linalg.norm(along)
        along = along / far
        mid = (a + b) / 2
        out = A([mid[0], 0, mid[2]], float) if axis is None else A(axis, float)
        out = unit(out) + A([0, lean, 0])
        out = unit(out - along * (out @ along))
        pieces.append((a, along, far, np.cross(out, along), out, wide * w / 2))

    def f(p):
        best = np.full(len(p), 1e9, np.float32)
        for a, along, far, up, out, half in pieces:
            q = p - a
            s = np.clip(q @ along, 0, far)
            x, y, z = q @ along - s, np.abs(q @ up) - half + thick / 2, np.abs(q @ out)
            np.minimum(best, np.sqrt(x * x + np.maximum(y, 0) ** 2 + z * z) - thick / 2, out=best)
        return best
    return f


def pair(f):
    return union(f, mirrored(f))


def trunk():
    """The dark works that the hoses wind round."""
    body = kit.loft_y([(766, 48, 44), (724, 104, 66), (664, 150, 74), (590, 138, 74), (510, 100, 62), (452, 52, 48), (402, 40, 42), (352, 50, 50), (306, 44, 44)], power=2.3)
    return bump(body, lambda p: 7 * (noise(p * .045, 3) - .5))


def ends_():
    """Caps where the hoses of the chest end open."""
    out = []
    for line, fat in (CHEST[3], CHEST[4]):
        a, b = A(line[-2], float), A(line[-1], float)
        way = unit(b - a)
        out.append(cut(cone(b - way * 14, b, fat[-1] + 5, fat[-1] + 5), cone(b + way * 4, b + way * 30, fat[-1] - 4, fat[-1] - 4)))
    return pair(union(*out))


def spine():
    """A column of steel links: in front between breast and belly, behind from the neck to the hips."""
    front = [place(union(ellipsoid((21 - 1.5 * i, 11, 14), (0, 0, 0)), *[cone((k * 12, 2, -2), (k * (34 - 3 * i), 9, -14), 8, 3) for k in (1, -1)], k=5), at=(0, 598 - 27 * i, 102 - 5 * i)) for i in range(5)]
    links = [union(ellipsoid((23, 13, 20), (0, 0, 0)), cone((0, 2, -6), (0, -8, -34), 8, 3), *[cone((k * 14, 0, 0), (k * 34, 6, -8), 8, 4) for k in (1, -1)], k=5) for _ in range(1)]
    path = [(744, -66), (706, -84), (668, -94), (630, -98), (592, -96), (554, -90), (516, -80), (478, -68), (440, -58), (404, -52)]
    back = [place(links[0], at=(0, y, z), scale=1.05 - .03 * i) for i, (y, z) in enumerate(path)]
    return union(*front, *back)


def neck():
    """The bones that carry the head; without it they stick out."""
    steps = [ellipsoid((19 - .6 * i, 11, 18), (0, 742 + 19 * i, 0)) for i in range(5)]
    return union(*steps, ellipsoid((21, 19, 20), (0, 836, 0)), k=5)


SLATS = [[(190, 716, -92), (244, 732, -62), (262, 722, -8), (246, 686, 52), (212, 636, 92), (184, 592, 104)],
         [(176, 640, -104), (240, 662, -72), (266, 652, -16), (252, 612, 44), (218, 560, 86), (190, 514, 98)],
         [(150, 566, -100), (220, 590, -74), (250, 582, -22), (240, 544, 34), (210, 492, 72), (184, 452, 82)]]
RIBS = [[(24, 470, 80), (74, 456, 74), (116, 436, 42), (124, 428, -4), (92, 434, -50), (26, 446, -72)],
        [(22, 432, 78), (70, 418, 72), (108, 400, 42), (116, 392, -4), (86, 398, -48), (24, 410, -66)]]


def slats():
    """Curved plates round the outside, like the ribs of a cage: high outside, lower towards the breast."""
    return pair(union(*[strip([A(q) * [1.05, 1, 1.05] for q in line], 60 - 5 * i, 12, lean=.42, ends=[.45, .85, 1.1, 1.15, 1, .6]) for i, line in enumerate(SLATS)]))


def ribs():
    return pair(union(*[strip(line, 21, 12, lean=.35, ends=[.8, 1, 1, 1, 1, .8]) for line in RIBS]))


def collar():
    """A crescent of upright folds below the chin, deepest in front."""
    a = np.radians(np.linspace(-96, 96, 13))
    band = strip([(82 * np.sin(q), 734 - 26 * np.cos(q), 26 + 72 * np.cos(q)) for q in a], 72, 13, lean=-.12, ends=[.3, .5, .7, .84, .94, 1, 1.02, 1, .94, .84, .7, .5, .3])
    return bump(band, lambda p: 11 * np.abs(np.sin(np.arctan2(p[:, 0], p[:, 2] - 26) * 7)) ** .55 - 7)


def spikes():
    """Golden thorns on its shoulders, two in front and one behind."""
    one = [tube([(204, 780, 20), (228, 820, 18), (248, 854, 14), (264, 884, 10)], [19, 14, 8, 1.6], 5),
           tube([(230, 744, 16), (254, 760, 18), (274, 780, 20), (286, 800, 22)], [16, 11, 6.5, 1.6], 5),
           tube([(200, 772, -60), (222, 804, -74), (236, 836, -90)], [17, 11, 1.6], 5)]
    return pair(union(*one))


def buckle():
    """A golden beast with horns, arms and legs that holds two red stones."""
    body = union(ellipsoid((30, 19, 14), (0, 448, 96)), ellipsoid((21, 15, 14), (0, 422, 100)), ellipsoid((36, 17, 15), (0, 398, 98)), ellipsoid((23, 24, 15), (0, 372, 98)), k=8)
    limbs = [chain([(18, 458, 96), (36, 476, 98), (42, 498, 104), (54, 508, 108)], [9, 7, 5, 2], 4), chain([(28, 402, 98), (58, 392, 98), (84, 376, 96), (100, 380, 98)], [10, 8, 6, 2.5], 4),
             chain([(16, 372, 98), (36, 360, 102), (50, 340, 108)], [8, 6, 2.5], 4)]
    seats = [cyl(17, 100, 116, (0, y), 2) for y in (422, 378)]
    holes = [ellipsoid((12, 12, 12), (0, y, 118)) for y in (422, 378)]
    return cut(union(body, pair(union(*limbs)), *seats, k=4), *holes, k=1.5)


def stones():
    return union(*[ellipsoid((13, 13, 11), (0, y, 110)) for y in (422, 378)])


def ball():
    return ellipsoid((22, 22, 20), (0, 636, 122))


def cuff():
    """What a hand stands in."""
    return union(cyl(30, 434, 478, (318, 40), 9, axis=1), cyl(34, 448, 462, (318, 40), 5, axis=1))


def rods():
    return pair(union(cone((262, 600, 24), (254, 560, 34), 13, 12), cyl(9, 540, 620, (258, 30), 3, axis=1)))


def palm():
    """A broad, flayed palm that looks forward, hollow in the middle."""
    x, y, z = HAND
    pad = union(ellipsoid((56, 46, 25), (x, y + 44, z)), ellipsoid((44, 26, 23), (x, y + 12, z)), ellipsoid((24, 36, 23), (x - 38, y + 44, z + 10)), ellipsoid((22, 34, 22), (x + 40, y + 36, z + 8)),
                *[ellipsoid((16, 20, 17), (x + k, y + h, z + 6)) for k, h in ((-24, 80), (18, 86), (46, 72))], k=9)
    hollow = ellipsoid((26, 28, 15), (x, y + 42, z + 29))
    cords = [tube([(x + a, y + 4, z + 18), (x + .6 * a + .4 * b, y + 36, z + 17), (x + b, y + 74, z + 22)], [6, 5, 6], 4) for a, b in ((-10, -24), (0, 16), (10, 44))]
    return union(cut(pad, hollow, k=7), *cords, k=4)


def digit(points, fat):
    """A long, bony finger: thick at its joints, with a nail."""
    p = [A(q, float) + HAND for q in points]
    out = [cone(a, b, fat * .80, fat * .74) for a, b in zip(p, p[1:-1])] + [ellipsoid((fat * .94, fat * .9, fat * .94), q) for q in p[1:-1]]
    way = unit(p[-1] - p[-2])
    return union(*out, cone(p[-2], p[-1], fat * .76, fat * .6), cone(p[-1] - way * 6 + [0, 0, -3], p[-1] + way * 14, fat * .56, 2.4), k=4)


def fingers():
    return union(digit([(-24, 78, 6), (-27, 108, 16), (-23, 134, 24), (-20, 154, 34)], 15), digit([(18, 84, 6), (22, 116, 14), (23, 142, 22), (21, 162, 32)], 15), digit([(46, 72, 6), (54, 98, 14), (57, 118, 22), (55, 134, 32)], 14))


def thumb():
    """And the spur on the other side."""
    return union(digit([(-46, 34, 14), (-66, 58, 24), (-78, 78, 32), (-80, 96, 42)], 16), digit([(40, 22, 6), (58, 24, 12), (74, 25, 18), (86, 28, 26)], 12))


def face():
    """A drawn face without a nose: eye sockets, high cheekbones, and a jaw like two tongs."""
    skull = union(ellipsoid((55, 58, 60), (0, 826, 34)), *[ellipsoid((22, 17, 28), (k * 36, 804, 66)) for k in (1, -1)], ellipsoid((30, 26, 26), (0, 786, 78)), k=12)
    brow = [chain([(k * 6, 856, 98), (k * 32, 864, 94), (k * 54, 850, 78)], [9, 11, 8], 6) for k in (1, -1)]
    bridge = chain([(0, 858, 98), (0, 826, 110), (0, 814, 110)], [9, 7, 9], 6)
    jaw = [tube([(k * 36, 800, 82), (k * 35, 776, 92), (k * 31, 748, 92), (k * 25, 722, 86)], [14, 11, 11, 6], 4) for k in (1, -1)]
    made = union(skull, *brow, bridge, *jaw, k=8)
    return union(cut(made, *[ellipsoid((18, 17, 20), e + [0, 0, 2]) for e in EYES], ellipsoid((17, 34, 40), (0, 746, 100)), k=4))


def eyes(i):
    return ellipsoid((16, 16, 15), EYES[i] + [0, 0, -2])


def hood():
    """Steel round the face: cheek plates, a point between the eyes and the ring that the glass sits in."""
    egg = lambda t: kit.loft_y([(904, 107 - t, 101 - t, 4), (880, 104 - t, 99 - t, 5), (854, 98 - t, 94 - t, 7), (828, 89 - t, 87 - t, 9), (802, 75 - t, 76 - t, 11), (778, 55 - t, 60 - t, 12), (758, 36 - t, 44 - t, 10)], power=2.2)
    shell = cut(egg(0), egg(11))
    open_ = union(ellipsoid((54, 58, 90), (0, 812, 108)), ellipsoid((40, 80, 60), (0, 740, 80)), k=10)
    shell = both(cut(shell, open_, k=3), lambda p: p[:, 1] - 880, lambda p: 778 - p[:, 1] - .3 * p[:, 2])
    point = chain([(0, 884, 98), (0, 862, 112), (0, 842, 118)], [22, 13, 4], 6)
    seat = [torus(98, 8, (0, 880, 4), axis=1)]
    bolts = [ellipsoid((9, 9, 9), (103 * np.sin(a), 880, 4 + 103 * np.cos(a))) for a in np.radians(np.arange(8) * 45 + 22.5)]
    plugs = [cyl(17, 92, 122, (926, 0), 4, axis=0)]
    return union(shell, point, *seat, *bolts, pair(union(*plugs)), k=3)


def scope():
    """The round-headed cylinder on top, sunk through the glass into the brain."""
    tube_ = union(cone((0, 990, 0), (0, 1108, 0), 35, 35), cyl(39, 1040, 1056, (0, 0), 3, axis=1), cyl(46, 1028, 1040, (0, 0), 3, axis=1))
    # It runs out in a point over the front of the glass.
    tube_ = union(tube_, both(chain([(0, 1058, 20), (0, 1036, 56), (0, 1002, 86), (0, 962, 106), (0, 926, 114)], [33, 31, 26, 16, 4], 8), lambda p: 4 - bell(p), lambda p: bell(p) - 22), k=8)
    return cut(tube_, torus(37, 3.5, (0, 1096, 0), axis=1), torus(41, 3, (0, 1066, 0), axis=1))


def knob():
    """The stub at the side of the glass."""
    f = union(cyl(20, -30, 26, (0, 0), 7, axis=1), cyl(24, 8, 18, (0, 0), 3, axis=1), cone((-20, -16, 0), (-40, -30, 0), 13, 12))
    return place(f, at=KNOB, rz=-14)


GYRI = lambda p: 8 * (np.abs(np.sin(p[:, 1] * .085 + 11 * noise(p * .030, 5) + 2.4 * np.sin(p[:, 2] * .05 + np.abs(p[:, 0]) * .07))) ** .7 - .55)


def brain():
    halves = [ellipsoid((44, 78, 80), (k * 39, 948, 2)) for k in (1, -1)]
    folds = bump(union(*halves, k=3), GYRI)
    return union(folds, bump(ellipsoid((48, 30, 40), (0, 890, -24)), lambda p: 3 * np.sin(p[:, 1] * .5)), k=5)


def bell(p):
    return both(ellipsoid((107, 130, 101), (0, 924, 4)), lambda p: 872 - p[:, 1])(p)


def shard(i):
    """A piece of the glass, torn all round."""
    way = A(SHARDS[i], float)

    def torn(p):
        q = (p - [0, 942, 6]) * way
        return np.max([5 - q[:, k] for k in range(3) if way[k]], axis=0) + 26 * (noise(p * .035, 20 + i) - .5) + 12 * (noise(p * .1, 30 + i) - .5)
    wall = cut(ellipsoid((110, 114, 104), (0, 942, 4)), ellipsoid((101, 105, 95), (0, 942, 4)))
    piece = ellipsoid((62, 62, 62), RIG.joint[f"Shard{i}"] / SLIM + unit(way) * 24)
    return both(wall, torn, lambda p: 878 - p[:, 1], lambda p: piece(p) + 40 * (noise(p * .04, 40 + i) - .5))


def sac():
    """A drop of flesh that hangs between the hoses."""
    drop_ = union(cone((0, 338, 74), (0, 296, 88), 9, 22), ellipsoid((41, 46, 34), (0, 252, 96)), k=16)
    return bump(drop_, lambda p: 5 * (noise(p * .06, 2) - .5) + 3.5 * (noise(p * .15, 6) - .5))


def cup():
    """What the drop sits in."""
    bowl = both(cut(ellipsoid((52, 48, 45), (0, 238, 96)), ellipsoid((43, 46, 36), (0, 246, 97))), lambda p: p[:, 1] - 232)
    stalk = tube([(0, 196, 96), (0, 170, 90), (0, 150, 60), (0, 180, 20)], [18, 15, 14, 14], 5)
    arms = pair(tube([(48, 230, 92), (62, 262, 70), (54, 306, 40)], [10, 9, 9], 5))
    return union(bowl, stalk, arms, k=5)


# ---- what is left of it ----

def bleed():
    """What ran down from its neck, over the shoulders, the breast and the belly."""
    runs = [([(0, 806, 14), (6, 760, 60), (0, 716, 108), (-4, 668, 122), (4, 620, 142), (0, 560, 128), (-6, 500, 112), (0, 448, 112)], [24, 28, 24, 20, 24, 19, 15, 10]),
            ([(10, 776, 20), (62, 806, 34), (118, 826, 30), (172, 800, 30), (214, 740, 40), (218, 676, 60), (190, 620, 80)], [22, 20, 18, 16, 16, 13, 7]),
            ([(-10, 776, 20), (-56, 802, 34), (-110, 822, 34), (-166, 806, 28), (-206, 758, 34), (-222, 700, 50), (-206, 650, 70), (-182, 590, 92)], [22, 22, 20, 18, 17, 15, 11, 6]),
            ([(20, 740, 84), (62, 712, 104), (96, 660, 112), (100, 604, 116), (92, 560, 120)], [20, 19, 18, 14, 7]),
            ([(-20, 740, 84), (-56, 700, 104), (-72, 650, 110), (-116, 610, 108), (-100, 556, 120), (-70, 510, 114), (-60, 462, 98)], [22, 24, 22, 20, 17, 14, 7]),
            ([(0, 780, -20), (30, 760, -66), (60, 780, -66), (120, 806, -66), (180, 770, -80)], [22, 18, 17, 15, 9]),
            ([(-6, 776, -20), (-20, 720, -90), (-30, 660, -112), (-20, 590, -118), (-34, 530, -104)], [20, 18, 15, 11, 7])]
    lines = [tube(p, f, 6) for p, f in runs]
    blots = [ellipsoid((58, 26, 50), (0, 770, 26)), ellipsoid((46, 24, 20), (0, 716, 108)), ellipsoid((34, 20, 24), (134, 806, 30)), ellipsoid((36, 22, 26), (-140, 806, 30)), ellipsoid((30, 38, 20), (126, 690, 100)), ellipsoid((40, 34, 24), (-36, 690, 104))]
    wide = bump(union(*lines, *blots, k=10), lambda p: 6 + 50 * (noise(p * .036, 4) - .5) + 20 * (noise(p * .08, 9) - .5))
    under = [tube(line, fat, 5) for line, fat in CHEST]
    body = union(*under, *[mirrored(f) for f in under], trunk(), collar(), spine(), neck(), ball(), k=6)
    film = both(wide, lambda p: body(p) - 9 - 5 * (noise(p * .06, 14) - .5))
    drops = [tube([(x, y, z), (x + 2, y - 26, z + 3), (x, y - 52, z + 2)], [9, 6, 3], 4) for x, y, z in ((66, 590, 122), (-70, 596, 122), (30, 676, 118), (-120, 586, 96), (150, 604, 92))]
    return union(film, *drops, k=5)


def drip():
    """Gathers below the drop of flesh."""
    f = union(ellipsoid((46, 30, 40), (0, 226, 98)), tube([(-30, 246, 112), (-10, 226, 134), (24, 240, 122)], [12, 14, 8], 5), chain([(-6, 200, 118), (-8, 168, 120), (-6, 148, 120)], [14, 8, 3], 5), chain([(22, 206, 116), (24, 184, 116)], [10, 4], 4), k=8)
    return bump(f, lambda p: 4 * (noise(p * .07, 4) - .5))


def flood():
    """Blood that fills the glass and bursts out over the face."""
    f = union(ellipsoid((50, 84, 40), (4, 950, 60)), ellipsoid((44, 40, 30), (-22, 896, 82)), chain([(0, 880, 100), (8, 850, 122), (-6, 812, 128), (4, 770, 116), (0, 736, 104)], [20, 13, 15, 13, 8], 8),
              chain([(-40, 890, 90), (-52, 850, 98), (-44, 826, 100)], [14, 9, 4], 6), ellipsoid((40, 14, 26), (0, 730, 96)), k=12)
    return bump(f, lambda p: 12 * (noise(p * .04, 7) - .5) + 6 * (noise(p * .1, 8) - .5))


def bit(i):
    """A lump of brain."""
    r = np.random.RandomState(12 + i)
    return bump(ellipsoid(r.uniform(15, 27, 3)), lambda p: 6 * (noise(p * .09, i) - .5) + 3 * np.sin(p[:, 1] * .4 + p[:, 0] * .2))


# ---- the parts ----

def hung(top, foot, low, high):
    """From the hips to the foot, which stays where it is while the body moves."""
    return lambda p: ([top] * len(p), [foot] * len(p), smooth(high, low, p[:, 1]))


def slim(f):
    return lambda p: f((p / SLIM).astype(np.float32)) * SLIM[0]


def parts():
    out = [Part(trunk(), HOSE, "Trunk", voxel=9, keep=.16)]
    for line, fat, bone in HOSES:
        thin = fat.max() < 18
        out.append(Part(tube(line, fat, 5), HOSE, bone if bone == "Trunk" else hung("Hips", bone, 90, 330), voxel=5 if thin else 6.5, keep=.13 if thin else .115))
    out += [Part(ends_(), STEEL, "Trunk", voxel=4.4, keep=.16), Part(spine(), STEEL, "Trunk", voxel=5, keep=.16), Part(neck(), STEEL, "Trunk", voxel=5, keep=.2),
            Part(slats(), STEEL, "Trunk", voxel=5, keep=.13, hard=40), Part(ribs(), STEEL, "Trunk", voxel=4.6, keep=.14, hard=40), Part(collar(), STEEL, "Trunk", voxel=4, keep=.3),
            Part(spikes(), GOLD, "Trunk", voxel=4.6, keep=.16), Part(ball(), GOLD, "Trunk", voxel=4.6, keep=.4), Part(buckle(), GOLD, "Trunk", voxel=3.4, keep=.2), Part(stones(), EYE, "Trunk", voxel=3, keep=.3),
            Part(rods(), CHROME, "Trunk", voxel=4.4, keep=.2), Part(sac(), SAC, "Sac", voxel=5, keep=.3, fine=1.5), Part(cup(), HOSE, "Hips", voxel=5, keep=.18),
            Part(face(), BONE, "Face", voxel=3.4, keep=.26, fine=1.6), Part(hood(), STEEL, "Face", voxel=4.4, keep=.22, hard=40, fine=1.3), Part(scope(), STEEL, "Scope", voxel=4.4, keep=.2, hard=40, fine=1.3),
            Part(brain(), BRAIN, "Brain", voxel=4.4, keep=.26, fine=1.4)]
    out += [Part(eyes(i), EYE, f"Eye{i}", voxel=3, keep=.4, fine=1.6) for i in range(3)]
    for s, k in (("L", 1), ("R", -1)):
        own = (lambda f: f) if k > 0 else mirrored
        out += [Part(own(palm()), PALM, "Hand" + s, voxel=4.6, keep=.28), Part(own(fingers()), BONE, "Tips" + s, voxel=3.4, keep=.42), Part(own(thumb()), BONE, "Hand" + s, voxel=3.4, keep=.42),
                Part(own(cuff()), CHROME, "Hand" + s, voxel=4, keep=.4), Part(own(knob()), STEEL, "Knob" + s, voxel=4.4, keep=.2, hard=40),
                Part(own(union(*[tube(line, fat, 5) for line, fat in CABLES])), STEEL, hung("Hand" + s, "Hips", 250, 420), voxel=5, keep=.13),
                Part(own(tube(LEADS[0], [11, 9, 8.5, 8.5, 8.5, 9, 11], 5)), HOSE, "Lead" + s, voxel=3.6, keep=.2)]
    out += [Part(bell, GLASS, "Face", voxel=6, keep=.12, scene=False)]
    out += [Part(shard(i), GLASS, f"Shard{i}", voxel=6, keep=.12, scene=False) for i in range(len(SHARDS))]
    out += [Part(both(bleed(), lambda p: 632 - p[:, 1] - 30 * noise(p * .05, 21)), GORE, "Bleed", voxel=6.5, keep=.17, scene=False), Part(both(bleed(), lambda p: p[:, 1] - 668), GORE, "Run", voxel=6.5, keep=.19, scene=False), Part(drip(), GORE, "Drip", voxel=5, keep=.2, scene=False), Part(flood(), GORE, "Flood", voxel=6, keep=.2, scene=False)]
    out += [Part(bit(i), BRAIN, f"Bit{i}", voxel=5, keep=.22, scene=False) for i in range(6)]
    for part in out:
        if part.material != GORE or part.bones in ("Bleed", "Run", "Drip", "Flood"):
            part.shape = slim(part.shape)
    return out + [Part(kit.splat(1.5, rx=-90), GORE, kit.twins("Splash"), scene=False), Part(kit.splat(1.15, 9, rx=-90), GORE, kit.twins("Wave"), scene=False)]


# ---- moves ----

DEAD = ["Bleed", "Run", "Drip", "Flood", *(f"Bit{i}" for i in range(6)), *(f"Shard{i}" for i in range(len(SHARDS))), *(n + t for n in ("Splash", "Wave") for t in ("", "2"))]


def pose(shift=(0, 0, 0), lean=turn(), head=turn(), hands=0.0, grip=0.0, **more):
    """shift: how the body moves over its feet. hands: how far they turn out; grip: how far the fingers close."""
    shift = A(shift, float)
    moves = {"Hips": (turn(), shift), "Trunk": lean, "Head": head}
    for s, k in (("L", 1), ("R", -1)):
        moves |= {"Hand" + s: (turn(0, 0, -k * hands), shift * .6), "Tips" + s: turn(grip)}
    w = rest(RIG, **(moves | more))
    kit.put_away(RIG, w, *DEAD)
    return w


# Where the pieces of its head come down: the turn, the place, how high they are thrown, and for how many ticks they fly.
LAND = {"Scope": (turn(-84, 40, 8), (-216, 40, 330), 60, 11.5), "KnobL": (turn(96, 0, 30), (330, 24, 268), 90, 10.5), "KnobR": (turn(60, 70, 0), (-384, 24, 176), 110, 11), "Eye0": (turn(0, 60), (232, 14, 364), 70, 9.5),
        "Eye1": (turn(-60, 0), (-96, 14, 396), 130, 10.5), "Eye2": (turn(20, -40), (72, 14, 430), 30, 9)}
for i, (at, high, long) in enumerate((((286, 6, 392), 80, 9.5), ((-300, 6, 340), 100, 10.5), ((330, 6, -200), 90, 10), ((-310, 6, -240), 70, 11), ((420, 6, 90), 60, 9), ((-430, 6, 30), 80, 10))):
    way = unit(A(SHARDS[i], float) * [66, 50, 60])  # it lies with its hollow side down
    LAND[f"Shard{i}"] = (turn(0, 50 * i) @ kit.about(np.cross(way, [0, 1, 0]), np.degrees(np.arccos(way[1]))), A(at, float) - [0, 6, 0], high, long)
LAND |= {f"Bit{i}": (turn(60 * i, 40 * i), (310 * np.sin(a), 14, 60 + 330 * np.cos(a)), 60 + 34 * (i % 3), 8.5 + .5 * (i % 4)) for i, a in enumerate((.4, -.5, 1.3, -1.2, 2.3, -2.1))}
BURST = 4  # ticks until the glass gives way


def killed(t):
    """t: ticks since the last blow. The glass fills with blood and bursts; the pieces fly, and what is left of it bleeds."""
    since = t - BURST
    kick = smooth(-1, .6, since) * smooth(9, 1.5, since)
    shake = 0 if since > 0 else smooth(0, 1, t) * (-1) ** int(t)
    limp = smooth(3, 10, since)
    w = pose((5 * shake, -14 * kick - 8 * limp - 10 * abs(shake), -16 * kick), turn(-6 * kick + 3 * limp, 0, 1.2 * shake), turn(3 * shake, 5 * shake), hands=14 * kick + 9 * limp - 3 * shake, grip=-22 * kick + 34 * limp + 8 * shake)
    top = {n: w[n] for n in kit.family(RIG, "Head")}
    if since < 0:
        kit.carry(RIG, w, "Flood")
        return w
    neck_ = w["Trunk"][1] + w["Trunk"][0] @ A([0, 470, 24])
    kit.put_away(RIG, w, "Face", "Brain", "Flood")
    for name, (q, at, high, long) in LAND.items():
        if name.startswith("Bit"):
            from_ = (turn(), neck_ + [40 * np.sin(float(name[3:]) * 2), 20, 30])
        else:
            from_ = top[name] if name[:5] != "Shard" else (w["Trunk"][0], w["Trunk"][1] + w["Trunk"][0] @ (RIG.joint[name] - RIG.joint["Trunk"]))
        u = min((since + .5) / (long + .5), 1.0)
        a, b = from_[1], A(at, float)
        spot = a + (b - a) * [u ** .8, u * u, u ** .8] + [0, 4 * high * u * (1 - u), 0]
        r_ = np.random.RandomState(sum(map(ord, name)))
        spin = turn(*(r_.uniform(-260, 260, 3) * u * (1 - u)))
        w[name] = (spin @ kit.between({"a": from_[0]}, {"a": q}, u)["a"], spot)
    for s, k in (("L", 1), ("R", -1)):  # the leads whip back over its shoulders
        kit.carry(RIG, w, "Lead" + s, by="Trunk", turned=turn(-150 * smooth(-.5, 5, since), 0, -k * 20 * smooth(-.5, 5, since)))
    if since < 7:
        kit.swell(w, "Splash", "Splash2", neck_ + [0, 20 - 7 * since - 2.2 * since ** 2, 60], (0, 0, 1), .45 + .62 * smooth(-1, 2.2, since) - .6 * smooth(4, 7, since))
    if since < 9:
        kit.swell(w, "Wave", "Wave2", neck_ + [0, -20 - 9 * since - 1.4 * since ** 2, 10], (.5, .5, .7), .4 + .6 * smooth(0, 3, since) - .6 * smooth(6, 9, since))
    if since >= 2:
        kit.carry(RIG, w, "Bleed")
    if since >= 6:
        kit.carry(RIG, w, "Run")
    if since >= 9:
        kit.carry(RIG, w, "Drip")
    return w


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    whole = sequences()[2][1]
    twin = falls.mirrored(RIG, whole)
    ways = [falls.flung(RIG, twin, 1.3, 1, LAND, 75), falls.spun(falls.flung(RIG, whole, 1.3, 2, LAND, 75), 38), falls.spun(falls.flung(RIG, twin, 1.3, 3, LAND, 75), -52)]
    return {2: ways, 3: falls.last_of(ways)}


def sequences():
    still = pose()
    falls = [killed(t) for t in range(17)]
    return {0: ("idle", [still, still]), 1: ("jolted", [pose((8, -30, 0), turn(2, 0, -1.5), turn(4, 3, 2), 5, 16), pose((-8, -14, 0), turn(-1.5, 0, 1.5), turn(-3, -4, -2), -4, 6)]),
            2: ("dying", falls), 3: ("dead", [falls[-1]] * 2)}


# ---- skin ----

RINGS = {1: 17, 4: 9999, 5: 15, 7: 9999}  # how long the rings are of some of the hoses on its chest; the longest have none
LINES = [(*curve(line, fat, 5), k, next((ring for i, ring in RINGS.items() if bone == "Trunk" and k - 2 * len(SKIRT) in (2 * i, 2 * i + 1)), 25 if bone == "Trunk" else 46)) for k, (line, fat, bone) in enumerate(HOSES)]


def ribbed(p, n, ao, edge):
    """Black rubber hoses with close rings, grey where they catch the light."""
    p = p / SLIM
    best, along, own, long = np.full(len(p), 1e9), np.zeros(len(p)), np.zeros(len(p)), np.ones(len(p))
    for line, fat, far, k, ring in LINES:
        low, high = line.min(0) - 60, line.max(0) + 60
        here = np.flatnonzero(np.all((p > low) & (p < high), axis=1))
        if not len(here):
            continue
        q = p[here]
        for a, b, ra, rb, s in zip(line, line[1:], fat, fat[1:], far):
            way = b - a
            length = np.linalg.norm(way)
            t = np.clip((q - a) @ way / length ** 2, 0, 1)
            d = np.linalg.norm(q - a - t[:, None] * way, axis=1) - ra - (rb - ra) * t
            nearer = d < best[here]
            best[here[nearer]], along[here[nearer]], own[here[nearer]], long[here[nearer]] = d[nearer], s + length * t[nearer], k, ring
    on = np.abs(best) < 15
    rings = np.where(on, .5 + .5 * np.cos(along * 2 * np.pi / long), .5) ** (15 / long)
    v = .012 + rings * np.where(long == 46, .82, 1) * (.24 + .19 * n[:, 1] + .15 * n[:, 2] + .22 * (noise(p * .03, 1) - .5))
    v = np.where(on, v * (1 + .22 * np.sin(own * 2.1)), .05 + .10 * noise(p * .06, 3))
    return np.clip(v, 0, .8) * (.05 + .95 * ao ** 1.5)


def steel(p, n, ao, edge):
    """Lavender-grey steel: brushed, bright along its edges, grimy in the corners."""
    v = kit.metal(p, n, ao, edge) + .12 * n[:, 1] * ao + .06 * n[:, 2]
    cable = (np.abs(p[:, 0]) > 225) & (p[:, 1] < 446)  # what carries the hands is darker, with rings
    return np.clip(np.where(cable, v * (.42 + .22 * np.cos(p[:, 1] * .42)), v), 0, .97)


def gold(p, n, ao, edge):
    v = .66 + .16 * n[:, 1] + .10 * n[:, 2] + .16 * (noise(p * .05, 1) - .5) + .5 * np.clip(edge - .5, 0, 1)
    return np.clip(v, 0, .98) * (.10 + .90 * ao ** 1.5)


def skin(p, n, ao, edge):
    """Old bone and skin, dark round the eyes and in the folds, dirty at the fingers' joints."""
    v = .56 + .24 * (noise(p * .035, 1) - .5) + .18 * (noise(p * [.16, .05, .16], 2) - .5) + .10 * (noise(p * .3, 3) - .5) + .10 * n[:, 1] + .8 * np.clip(edge - .45, 0, 1)
    socket = np.min([np.linalg.norm(p - e, axis=1) for e in EYES], axis=0)
    mouth = np.linalg.norm((p - [0, 744, 96]) / [24, 46, 60], axis=1)
    return np.clip(v, 0, .97) * (.04 + .96 * ao ** 1.9) * (.10 + .90 * smooth(17, 31, socket)) * (.08 + .92 * smooth(.6, 1.1, mouth))


def gaze(p, n, ao, edge):
    return np.clip(.46 + .22 * n[:, 1] + .20 * -n[:, 0], .08, .95) * (.35 + .65 * ao)


def flayed(p, n, ao, edge):
    """Dark, wet flesh: red cords in the palm, black round the edge and behind."""
    q = np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1) - HAND
    front = smooth(-.1, .7, n[:, 2]) * smooth(64, 34, np.abs(q[:, 0])) * smooth(-2, 26, q[:, 1])
    v = .03 + front * (.08 + .28 * (noise(p * [.12, .03, .12], 3) - .5) + .24 * (noise(p * .16, 4) - .5) + .4 * np.clip(edge - .45, 0, 1)) + .06 * noise(p * .1, 5)
    return np.clip(v, 0, .9) * (.15 + .85 * ao ** 1.2)


def folds(p, n, ao, edge):
    """Brown in the furrows, ochre and pale on top."""
    v = .46 + .062 * GYRI(p) + .22 * (noise(p * .05, 1) - .5) + .14 * (noise(p * .16, 2) - .5) + .08 * n[:, 1] + .5 * np.clip(edge - .5, 0, 1)
    return np.clip(v, .06, .95) * (.10 + .90 * ao ** 1.3)


OWN = kit.Collection(29, kit.MARATHON).ramps(0)
SPOTTED = [np.vstack([OWN[4], OWN[6][4:]])]
CUT = len(OWN[4]) / len(SPOTTED[0])


def spotted(p, n, ao, edge):
    """Ochre flesh with purple veins and spots."""
    v = .62 + .30 * (noise(p * .04, 1) - .5) + .24 * (noise(p * .12, 2) - .5) + .12 * n[:, 1]
    spots = (noise(p * .085, 11) > .72) | (np.abs(noise(p * .03, 12) - .5) < .018)
    return np.where(spots, CUT + .02 + (1 - CUT) * .5 * (.4 + .6 * noise(p * .1, 5)) * (.3 + .7 * ao), np.clip(v, .05, .97) * (.15 + .85 * ao) * (CUT - .03))


MATERIALS = [
    Material(0, ribbed, gloss=lambda v: .30 + .30 * v, relief=.8, grain=.12),
    Material(1, steel, gloss=lambda v: .34 + .34 * v, relief=.3, grain=.6),
    Material(3, gold, gloss=.62, relief=.25, grain=.5),
    Material(5, skin, gloss=.26, relief=.5, grain=.6),
    Material(2, gaze, glow=.16, gloss=.9, relief=0),
    Material(2, flayed, gloss=.62, relief=.5, grain=.2),
    Material(4, folds, gloss=.5, relief=.7, grain=.1),
    Material(SPOTTED, spotted, gloss=.5, relief=.35, grain=.1, inks=[(0, CUT - .03), (CUT + .02, 1)]),
    Material(3, kit.level(kit.wet, .55, .98), gloss=.6, relief=.3, grain=0),
    Material(0, lambda *a: .30 + .9 * kit.metal(*a), gloss=.8, relief=.15, grain=.3),
    Material(0, lambda p, *a: np.full(len(p), .98), gloss=kit.GLASS, relief=0),
]

if __name__ == "__main__":
    Creature("leader", "The first game's cyborg leader", 29, RIG, parts, sequences(), MATERIALS, others=others, first=True, stays="Its blood splash (4) stays a sprite.", detail=1.25, size=1024).main()
