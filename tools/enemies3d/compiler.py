"""The S'pht compiler, modelled after its sprites (Shapes collection 16)."""
import numpy as np

import falls
import kit
from kit import A, Creature, Glow, Material, chain, loft_y, rest, sides, smooth, tube
from rig import Part, Skeleton, noise, turn
from sdf import both, bump, cone, cut, cyl, ellipsoid, place, torus, union

SHELL, ROBE, GEM, EYE, DARK, POT, CHAIN, GLOW, HAZE = range(9)

# ---- bones ----

GEM_AT = A([0, 703, 146.0])
SHOT = Glow("Shot", GEM_AT + [0, 0, 14])
# The robe hangs from the neck and opens in two folds on each side: at its back
# corner, and at its front corner, whose edge curls back in.
RIG = Skeleton({"Body": (None, (0, 720, 0)), "Head": ("Body", (0, 830, -40)), "Braid": ("Head", (0, 952, -52)), "Tail": ("Braid", (0, 800, -128)),
                "SideL": ("Body", (96, 700, -76)), "SideR": ("Body", (-96, 700, -76)),
                "FoldL": ("SideL", (150, 700, 92)), "FoldR": ("SideR", (-150, 700, 92)),
                "Pot": ("Body", (0, 640, 20)), "Shot": (None, tuple(SHOT.at)), "Turn": (None, tuple(SHOT.at))})

# ---- shapes ----

# The helmet from the top down: height, half width, half depth, middle. Its lower
# edge runs from the nape down to a point above the gem.
HELMET = [(971, 5, 5, -6), (962, 24, 27, -4), (940, 50, 58, 0), (908, 78, 90, 4), (878, 97, 107, 5), (852, 90, 112, 14), (826, 68, 86, 43), (798, 38, 42, 91), (776, 14, 17, 116), (765, 4, 5, 122)]


def helmet():
    return loft_y(HELMET, power=2.1)


def eye_spots():
    """Four in a row on each side, climbing to the back."""
    out = []
    for z in (72, 51, 29, 6):
        y = 856 + (72 - z) * .3
        h = A(HELMET[::-1], float)
        wide, deep, mid = (np.interp(y, h[:, 0], h[:, i]) for i in (1, 2, 3))
        out.append((wide * np.sqrt(1 - ((z - mid) / deep) ** 2) + 1, y, z))
    return out


def eyes():
    return union(*[ellipsoid((10.5, 10, 10.5), (s * x, y, z)) for s in (-1, 1) for x, y, z in eye_spots()])


def sockets():
    return union(*[chain([(s * (x - 3), y, z) for x, y, z in eye_spots()], [12] * 4, 3) for s in (-1, 1)])


def collar():
    """A band around the nape whose ends come forward like two bones."""
    bones = []
    for s in (-1, 1):
        bones.append(tube([(0, 838, -92), (s * 60, 840, -78), (s * 108, 858, -46), (s * 109, 850, 14), (s * 96, 818, 70), (s * 74, 782, 112)], [31, 31, 26, 18, 14, 16]))
        bones += [ellipsoid((15, 17, 14), (s * 82, 768, 112)), ellipsoid((15, 16, 14), (s * 60, 772, 121))]
    return union(*bones, k=8)


def shoulder():
    """An egg in a cup with two rims."""
    egg = place(ellipsoid((66, 52, 62)), at=(154, 798, -44), rz=-30)
    rims = [place(torus(r, 7, axis=1), at=at, rz=-30) for r, at in ((56, (147, 778, -44)), (50, (141, 766, -44)))]
    return union(egg, *rims, k=4)


# Full from the shoulders to the waist, where the cloth is gathered, and straight below.
ROBE_LINE = loft_y([(24, 172, 120, 30), (420, 172, 118, 30), (520, 174, 118, 30), (565, 182, 128, 37), (600, 189, 137, 43), (640, 189, 128, 35), (700, 187, 112, 20), (750, 171, 98, 8), (790, 128, 90, -6), (822, 88, 80, -20)], power=2.4)


def cushions(phase):
    """Soft rolls of cloth with a narrow crease between them, 1 to -1."""
    d = np.abs(phase - np.round(phase))
    return 1 - 2 * np.exp(-(d / .17) ** 2)


def folds(p):
    """In front they fan out from the neck to the waist and fall straight from there, no
    two as wide; at the back the cloth hangs in deep loops."""
    x, y = np.abs(p[:, 0]), p[:, 1]
    fan = np.arctan2(x, np.maximum(840 - y, 20))
    upper = .55 * cushions(fan * 4.1 + .22 * np.sin(y * .017)) + .30 * np.sin(fan * 17 + 1)
    s = x + .4 * (150 - p[:, 2])
    lower = .5 * np.sin(s * .088 + 1.3 * np.sin(s * .027) + .5 * np.sin(y * .009)) + .2 * np.sin(s * .17 + 2 + .6 * np.sin(y * .013))
    waist = smooth(545, 640, y)
    front = (waist * upper + (1 - waist) * lower) * smooth(-50, 40, p[:, 2]) * smooth(800, 740, y)
    loops = cushions((y - 46 * (x / 75) ** 2.0) / 82) * smooth(-10, -60, p[:, 2]) * smooth(145, 95, x) * smooth(210, 380, y) * smooth(800, 740, y)
    return front + .7 * loops


def groove(p):
    """Where the two halves meet in front the cloth turns in."""
    return np.exp(-(p[:, 0] / 15) ** 2) * smooth(60, 110, p[:, 2]) * smooth(740, 640, p[:, 1])


def hem(p):
    """One rounded point, lowest in front."""
    z = np.clip((p[:, 2] + 92) / 243, 0, 1)
    return p[:, 1] - 32 - 60 * (1 - z ** 3) - 24 * (1 - z) ** 2 - .0011 * p[:, 0] ** 2 - 3 * np.sin(p[:, 0] * .035 + 1)


def robe():
    """The left half, thin at the edge. It leaves room for the gem at the top."""
    outer = bump(ROBE_LINE, lambda p: 6 * folds(p) - 13 * groove(p))
    slit = lambda p: 26 * smooth(610, 690, p[:, 1]) + 22 * smooth(690, 740, p[:, 1])
    front = lambda p: np.where(p[:, 2] > 0, slit(p) - p[:, 0], -1.5 - p[:, 0])
    return cut(cut(both(outer, front), lambda p: ROBE_LINE(p) + 15 + 12 * groove(p)), hem, k=3)


def robe_bones(p):
    """Held at the neck and at the middle of the back, freest at the front edge."""
    hangs = smooth(775, 650, p[:, 1])
    first = hangs * smooth(-86, -30, p[:, 2] + .35 * (np.abs(p[:, 0]) - 150)) * smooth(40, 130, p[:, 0] + np.maximum(p[:, 2] + 60, 0))
    second = smooth(650, 560, p[:, 1]) * smooth(30, 125, p[:, 2] - .5 * (p[:, 0] - 150))
    late = second > .001
    return ["SideL" if s else "Body" for s in late], ["FoldL" if s else "SideL" for s in late], np.where(late, second, first)


def gem():
    return ellipsoid((30, 53, 23), GEM_AT)


def frame():
    return lambda p: np.hypot((np.hypot(p[:, 0] / 34, (p[:, 1] - GEM_AT[1]) / 58) - 1) * 40, p[:, 2] - GEM_AT[2] + 3) - 7


def core():
    """The dark body in the robe that carries the gem."""
    trunk = chain([(0, 800, 0), (0, 740, 60), (0, 690, 88), (0, 610, 44), (0, 520, 28)], [66, 58, 50, 32, 22], 20)
    cup = ellipsoid((36, 62, 30), GEM_AT - [0, 6, 18])
    return union(trunk, cup, *[cone((s * 24, 632, 70), (s * 58, 626, 50), 12, 9) for s in (-1, 1)], k=8)


def pot():
    """What hangs inside: a ringed cup with a lid, on two jointed rods."""
    cup = both(ellipsoid((74, 136, 72), (0, 505, 34)), lambda p: p[:, 1] - 505)
    ringed = bump(cup, lambda p: 2.2 * np.sin(p[:, 1] * .42))
    lid = place(cyl(77, -7, 7, r=4), at=(0, 508, 34), rx=90)
    knob = place(cyl(22, -16, 16, r=4), at=(0, 526, 34), rx=90)
    rods = [cone((x, 512, 46), (x, 626, 50), 6.5, 6.5) for x in (-51, 51)]
    joints = [ellipsoid((11.5, 9, 11.5), (x, y, 47)) for x in (-51, 51) for y in (524, 546, 568, 590, 612)]
    return union(ringed, lid, knob, *rods, *joints, k=3)


CORD = A([(0, 952, -62), (0, 930, -92), (0, 890, -116), (0, 830, -128), (0, 760, -134), (0, 684, -138)], float)


def braid():
    """A string of beads."""
    t = np.linspace(0, 5, 19)
    line = np.stack([np.interp(t, range(6), CORD[:, i]) for i in range(3)], 1)
    return union(ellipsoid((18, 18, 18), (0, 951, -50)), *[ellipsoid((12, 10, 12), at) for at in line])


def plug():
    """The cord ends in a plug with prongs."""
    prongs = [cone((x, 648, z), (x * 1.35, 596, z * 1.0 - 2), 5, 3.4) for x, z in ((-9, -144), (9, -144), (0, -130))]
    return union(place(cyl(17, -19, 19, r=6), at=(0, 664, -139), rx=90), *prongs, k=3)


def lamps():
    return union(*[ellipsoid((5, 5, 5), (x, 662, z)) for x, z in ((-16, -145), (16, -145), (0, -157))])


def cord_bones(p):
    return ["Braid"] * len(p), ["Tail"] * len(p), smooth(850, 740, p[:, 1])


def parts():
    return [
        Part(helmet(), SHELL, "Head", voxel=4.6, keep=.24),
        Part(sockets(), DARK, "Head", voxel=3.4, keep=.2),
        Part(eyes(), EYE, "Head", voxel=2.6, keep=.25),
        Part(collar(), SHELL, "Body", voxel=4.4, keep=.22),
        *sides(RIG, shoulder(), SHELL, "Body", voxel=4.6, keep=.22),
        *sides(RIG, robe(), ROBE, robe_bones, voxel=5, keep=.2),
        Part(gem(), GEM, "Body", voxel=3.4, keep=.25),
        Part(frame(), SHELL, "Body", voxel=3.4, keep=.22),
        Part(core(), DARK, "Body", voxel=5.4, keep=.16),
        Part(pot(), POT, "Pot", voxel=3.4, keep=.25),
        Part(braid(), CHAIN, cord_bones, voxel=3.4, keep=.14),
        Part(plug(), CHAIN, "Tail", voxel=3, keep=.2),
        Part(lamps(), EYE, "Tail", voxel=2, keep=.2),
        *[Part(ellipsoid((r, r, r), SHOT.at), m, lambda p: (["Shot"] * len(p), ["Turn"] * len(p), np.full(len(p), .5)), voxel=r / 11, keep=.3, scene=False)
          for r, m in ((40, GLOW), (78, HAZE))],
    ]


# ---- poses ----

def pose(open_=0.0, shot=0.0, sway=0.0, **moves):
    """open_: 0 shut, 1 spread wide. shot: how much the gem shines."""
    o = open_
    out, curl = 84 * smooth(0, 1, o), 20 * smooth(.1, 1, o)
    w = rest(RIG, **{
        "SideL": (turn(2 * sway, 60 * o, 2 * o), (out, 0, 0)), "SideR": (turn(2 * sway, -60 * o, -2 * o), (-out, 0, 0)),
        "FoldL": turn(3 * sway, 26 * o * o - 8 * o, -curl), "FoldR": turn(3 * sway, 8 * o - 26 * o * o, curl),
        "Braid": turn(3 * sway), "Tail": turn(5 * sway), "Pot": turn(-4 * sway), **moves})
    if shot > 0:
        at = w["Body"][1] + w["Body"][0] @ (A(SHOT.at) - RIG.joint["Body"])
        kit.swell(w, "Shot", "Turn", at, (0, 1, 0), shot)
    else:
        kit.put_away(RIG, w, "Shot", "Turn")
    return w


def dying(count=13):
    """The robe is torn open, the gem flares and the head is thrown back until it bursts."""
    out = []
    for t in np.linspace(0, 1, count):
        jerk = np.sin(t * 9) * (1 - t)
        out.append(pose(.14 + .86 * smooth(0, .75, t) + .12 * smooth(.75, 1, t), smooth(.2, .85, t) + .001 * (t > .2), sway=2 * jerk,
                        Body=(turn(-9 * smooth(0, .8, t), 5 * jerk, 4 * jerk), (0, 24 * t, -20 * t)), Head=turn(-22 * smooth(.1, .9, t), 10 * jerk),
                        Tail=turn(-26 * t), Pot=turn(18 * t, 0, 12 * jerk)))
    return out


def attack():
    """One pose a tick. Light gathers in the gem while the robe opens; on the 12th
    tick it leaves as the bolt (bolt.py); an afterglow stays while the robe is wide."""
    out = []
    for t in range(25):
        wide = smooth(0, 11, t) * smooth(24, 17, t)
        light = smooth(2, 11, t) if t <= 12 else .62 * smooth(20, 16, t)
        out.append(pose(.06 + .94 * wide, light if light > .03 else 0, sway=-np.cos(t / 24 * 2 * np.pi) * (1 - wide)))
    return out


def others(mesh):
    """It may also fall apart leaning another way."""
    return {2: falls.in_the_air(RIG, dying(), 500)}


def sequences():
    return {0: ("idle", [pose()]), 1: ("attacking", attack()),
            2: ("dying", dying()),
            3: ("moving", [pose(sway=1), pose(sway=-1)]), 7: ("being hit", [pose(.16, sway=-1, Head=turn(-12, 10))])}


# ---- skin ----

def steel(p, n, ao, edge):
    """Speckled grey metal, dark where plates meet."""
    grains = .20 * (noise(p * .33, 3) - .5) + .22 * (noise(p * .1, 2) - .5)
    v = .60 + .20 * n[:, 1] + .10 * n[:, 2] + grains
    return np.clip(v + .25 * np.clip(edge - .5, 0, 1), .05, 1) * (.08 + .92 * ao ** 1.7)


def silk(p, n, ao, edge):
    """Bright on the folds' ridges, nearly black in between and inside."""
    gather = .20 * np.exp(-((p[:, 1] - 606) / 26) ** 2) * smooth(0, 90, p[:, 2])
    outside = smooth(-11, -5, ROBE_LINE(p))
    lining = .12 + .42 * smooth(560, 120, p[:, 1])
    cloth = .50 + .30 * np.clip(folds(p), -1, 1) - .4 * groove(p) + gather
    v = lining + (cloth - lining) * outside + .20 * (noise(p * [.012, .005, .012], 1) - .5) + .04 * (noise(p * .25, 3) - .5)
    return np.clip(v, .06, 1) * (.10 + .90 * ao ** 1.5)


def deep(p, n, ao, edge):
    """Green glass: dark at its edge, bright in the middle above."""
    q = (p - GEM_AT) / [30, 53, 23]
    return np.clip(.30 + .55 * smooth(1.0, .1, np.hypot(q[:, 0] + .15, q[:, 1] - .28)) + .14 * (noise(p * .09, 2) - .5), 0, 1)


MATERIALS = [
    Material(0, steel, gloss=.5, relief=.25, grain=.5),
    Material(4, silk, gloss=.16, relief=.25, grain=.35),
    Material(3, deep, glow=.35, gloss=.85, relief=0),
    Material(2, kit.level(kit.eye, .35, .95), glow=.6, gloss=.7, relief=0),
    Material(0, kit.level(kit.metal, 0, .16), gloss=.3, relief=.4),
    Material(0, kit.level(kit.lacquer, .25, 1.15), gloss=.6, relief=.5),
    Material(0, kit.level(kit.metal, .2, .95), gloss=.6),
    Material(5, kit.level(kit.bright, .85, .95), glow=1, gloss=kit.GLASS, relief=0),
    Material(5, kit.level(kit.bright, 0, .24), glow=1, gloss=kit.GLASS, relief=0),
]

if __name__ == "__main__":
    Creature("compiler", "The S'pht compiler", 16, RIG, parts, sequences(), MATERIALS, others=others, stays="Its bolts (4), their trail (5) and burst (6) are bolt.mml.", detail=1.2,
             flash=(SHOT, (1.25, 1.2, .1), 210)).main()
