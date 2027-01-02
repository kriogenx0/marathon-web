"""The first game's wasp, modelled after its sprites (its Shapes collection 27): a flying insect
in a shell like bark, with a forked crest, one red eye, two tusks, two arms that end in
blades, four wings and a tail that curls forward below it into a sting.
"""
import numpy as np

import fighter1
import falls
import kit
from kit import A, Creature, Material, chain, mirrored, noise, rest, sides, smooth, tube
from rig import Part, Skeleton, turn, unit
from sdf import both, bump, cone, cut, ellipsoid, place, union

SHELL, HORN, EYE, WING, FLESH, GORE, TORN = range(7)

# ---- bones ----

MIDDLE = A([0, 262, -4])
EYE_AT = A([0, 281, 60])
TUSK = A([50, 226, 40])
ARM, ELBOW, WRIST = A([72, 214, 4]), A([162, 300, 0]), A([170, 150, 2])
WING_AT = {"Up": A([30, 222, -56]), "Low": A([27, 200, -58])}
TAIL = [(0, 186, -64), (0, 160, -78), (0, 131, -87), (0, 102, -84), (0, 76, -68), (0, 55, -44), (0, 38, -14)]
STING = [(0, 30, 4), (0, 20, 36), (0, 17, 66), (0, 26, 97)]
BONES = {"Body": (None, tuple(MIDDLE)), "Eye": ("Body", tuple(EYE_AT)), "Tail": ("Body", TAIL[0]), "Curl": ("Tail", TAIL[3]), "Sting": ("Curl", TAIL[5])}
for s_, x_ in (("L", 1), ("R", -1)):
    side = A([x_, 1, 1])
    BONES |= {"Tusk" + s_: ("Body", tuple(TUSK * side)), "Arm" + s_: ("Body", tuple(ARM * side)), "Blade" + s_: ("Arm" + s_, tuple(ELBOW * side))}
    for n_, at_ in WING_AT.items():
        BONES |= {n_ + s_: ("Body", tuple(at_ * side)), "Rag" + n_ + s_: ("Body", tuple(at_ * side))}
CHUNKS = [(1, 1, 1), (-1, 1, 1), (1, 1, -1), (-1, 1, -1), (1, -1, 1), (-1, -1, 1), (0, -1, -1)]  # the pieces its shell breaks into
AT = [MIDDLE + A(c) * [44, 78, 40] for c in CHUNKS]
BONES |= {f"Bit{i}": (None, tuple(at)) for i, at in enumerate(AT)} | {"Bleed": ("Body", tuple(MIDDLE))}
BONES |= {name + twin: (None, (0, 0, 0)) for name in ("Splash", "Gush", "Puddle") for twin in ("", "2")}
RIG = Skeleton(BONES)


# ---- the shell ----

def horn():
    """The left half of the crest: it rises from the brow, leans out and back and ends in torn points."""
    inner = chain([(17, 326, 18), (17, 372, -12), (27, 410, -42), (46, 444, -72), (62, 468, -94)], [24, 21, 18, 14, 9], 14)
    middle = chain([(37, 328, 10), (39, 374, -22), (57, 414, -52), (80, 446, -80), (94, 468, -98)], [26, 23, 20, 16, 10], 14)
    outer = chain([(50, 342, -12), (50, 374, -30), (71, 412, -56), (97, 438, -80)], [17, 14, 16, 14], 14)
    points = [cone(a, b, one, two) for a, b, one, two in (((96, 436, -80), (124, 448, -96), 13, 3), ((93, 460, -92), (113, 486, -108), 12, 3), ((78, 462, -90), (80, 490, -108), 11, 3), ((60, 460, -88), (56, 484, -104), 9, 3))]
    spike = chain([(56, 334, -6), (72, 325, -8), (86, 321, -10)], [15, 9, 3], 5)
    hollow = place(ellipsoid((23, 62, 20)), at=(65, 418, -88), rz=-28, rx=-34)
    return cut(union(inner, middle, outer, *points, spike, k=11), hollow, k=8)


def head():
    """The face: broad cheeks round the eye, a brow that hangs over it in a tooth, and a chin that juts out."""
    face = kit.loft_y([(182, 34, 34, 2), (206, 62, 52, 6), (232, 76, 70, 10), (262, 72, 72, 4), (300, 68, 64, -2), (340, 58, 48, -10), (366, 40, 32, -20)], power=2.3)
    chin = chain([(0, 226, 62), (0, 214, 84), (0, 208, 95)], [20, 10, 3], 8)
    cheeks = [ellipsoid((22, 40, 34), (k * 48, 262, 38)) for k in (1, -1)]
    return union(face, chin, *cheeks, k=12)


def shell_form():
    """Crest, head and the ringed hump of its back in one."""
    left = horn()
    furrow = place(ellipsoid((5, 62, 15)), at=(0, 386, 8), rx=-41)
    f = cut(union(union(left, mirrored(left), k=2), head(), k=16), furrow, k=9)
    hump = bump(ellipsoid((62, 66, 52), (0, 288, -44)), lambda p: 3.6 * np.abs(np.sin(p[:, 1] * .135)) - 1.8)
    socket = place(ellipsoid((25, 58, 26)), at=EYE_AT + [0, 0, 3], rx=-19)
    tooth = chain([(0, 356, 34), (0, 338, 52), (0, 318, 67)], [13, 9, 3], 6)
    lids = [chain([(k * 22, 330, 46), (k * 29, 290, 64), (k * 24, 244, 82)], [7, 7, 5], 6) for k in (1, -1)]
    return union(cut(union(f, hump, *lids, k=6), socket, k=4), tooth, k=5)


FORM = shell_form()


def shell():
    """Rough as bark: ridges that run down it, knobs and pits."""
    def rough(p):
        calm = 1 - .6 * smooth(-20, 30, p[:, 2] + .9 * (p[:, 1] - 340)) * smooth(300, 330, p[:, 1])  # the slope of crest and brow is smoother
        return calm * (6 * (noise(p * [.05, .018, .05], 3) - .5) + 5 * (noise(p * .085, 4) - .5) + 3 * (noise(p * .2, 5) - .5))
    ears = [ellipsoid((22, 30, 26), (k * 66, 214, -8)) for k in (1, -1)]  # where the arms are rooted
    return bump(union(FORM, *ears, k=9), rough)


def eye():
    return place(ellipsoid((22, 54, 23)), at=EYE_AT, rx=-19)


def meat():
    """The bare flesh between the plates: the waist, the roots of arms and wings, and the tongue."""
    waist = union(ellipsoid((40, 24, 38), (0, 186, -56)), ellipsoid((44, 30, 44), (0, 204, -14)), k=12)
    lumps = [ellipsoid((17, 22, 20), (k * x, y, z)) for k in (1, -1) for x, y, z in ((60, 236, -48), (52, 196, 16), (36, 208, 52), (22, 196, 58))]
    tongue = chain([(0, 206, 56), (3, 176, 66), (0, 146, 62)], [13, 9, 6], 6)
    return bump(union(waist, *lumps, tongue, k=6), lambda p: 3 * np.sin(p[:, 1] * .35 + p[:, 0] * .06))


def tusk():
    """Thick and smooth, out and forward from beside the mouth, then in to a fine point."""
    path = [TUSK + [-6, 8, -8], (68, 196, 62), (84, 146, 78), (87, 96, 78), (79, 54, 68), (62, 18, 58)]
    return union(tube(path, [19, 21, 17, 11.5, 6.5, 1.6], 8), ellipsoid((21, 20, 20), TUSK), k=8)


def arm():
    return union(tube([ARM + [-8, 0, 0], (108, 230, 8), (140, 262, 6), ELBOW], [15, 12, 11, 12], 7), ellipsoid((15, 15, 14), ELBOW), k=6)


def blade():
    """The forearm: a flat, toothed blade that hangs from the elbow and sweeps in and back to its point."""
    path = [ELBOW + [-2, 6, 0], (166, 250, 0), (171, 196, 2), (171, 146, 0), (150, 96, -26), (116, 48, -62), (76, 6, -96)]
    core = tube(path, [13, 15, 19, 22, 17, 10, 1.8], 8)
    flat = lambda f: lambda p: f(A([170, 170, 0]) + (p - A([170, 170, 0])) * A([1.0, 1, .74]))  # broader seen from its side
    hook = chain([ELBOW + [-4, 4, 0], ELBOW + [-10, 24, 0], ELBOW + [-24, 34, 2]], [11, 8, 2], 6)
    teeth = [cone(a, b, one, 1.6) for a, b, one in (((182, 164, 2), (213, 212, 4), 15), ((182, 128, -4), (207, 162, -4), 13), ((164, 98, -22), (193, 128, -18), 12), ((158, 142, 0), (142, 160, 2), 9), ((138, 92, -30), (128, 114, -26), 7))]
    return union(flat(core), hook, *teeth, k=5)


# ---- the tail ----

def ring(i):
    """One ring of the tail: a cup that the next one sticks out of."""
    a, b = A(TAIL[i], float), A(TAIL[i + 1], float)
    fat = [35, 35, 32, 28, 25, 23][i]
    way = unit(b - a)
    lean = np.degrees(np.arctan2(way[2], -way[1]))
    cup = place(ellipsoid((fat, 21, fat * .94)), at=(a + b) / 2, rx=-lean)
    rim = place(ellipsoid((fat * 1.06, 6, fat)), at=a + (b - a) * .92, rx=-lean)
    return union(cup, rim, k=6)


def tail(which):
    return union(*[ring(i) for i in which], k=2)


def sting():
    """The last ring swells into a bulb with a spur below, and runs out forward into a hooked sting."""
    body = tube([A(TAIL[5]), *STING], [23, 25, 19, 10, 1.6], 8)
    spur = chain([(0, 14, 6), (0, -6, 10), (0, -13, 14)], [13, 6, 2], 6)
    side_ = [chain([(k * 16, 34, 4), (k * 25, 40, 14), (k * 30, 48, 20)], [11, 6, 2], 5) for k in (1, -1)]
    notch = [ellipsoid((30, 6, 5), (0, 46, z)) for z in (16, 32)]
    return bump(cut(union(body, spur, *side_, k=7), *notch, k=4), lambda p: 2 * (noise(p * .1, 8) - .5))


# ---- wings ----

LONG = {"Up": 318.0, "Low": 286.0}
SWEEP = 25  # how far they point back at rest


def leaf(name, ragged=0.0):
    """A long thin membrane with a wavy edge, along x. ragged: how much of it is torn away."""
    far = LONG[name]
    at = np.array([-6, 0, 30, 80, 150, 220, 270, 300, 318, 326]) * far / 318
    half = np.array([0, 8, 11, 21, 31, 33, 29, 21, 8, 0]) * (1.0 if name == "Up" else .88)

    def f(p):
        x, y, z = p[:, 0], p[:, 1], p[:, 2]
        edge = np.interp(x, at, half) * (1 + .3 * ragged) + 3 * np.sin(x * .055 + (y > 0) * 1.7) * smooth(40, 120, x) * smooth(300, 220, x)
        out = np.maximum(np.abs(y) - edge, np.maximum(-6 - x, x - far * 1.02)) * .8
        if ragged:
            holes = (noise(np.stack([x * .02, y * .06, 0 * x], 1), 11 + len(name)) - .66 + .12 * smooth(60, far, x)) * 70
            spine = np.abs(y - 6 * np.sin(x * .03)) - 5 + 7 * smooth(.8 * far, far, x)  # holds the shreds together
            out = np.maximum(out, np.minimum(holes, spine))
        vein = np.min([np.abs(y - a * x * .12 - 7 * np.sin(x * .02 + a)) for a in (-1.3, 0, 1.2)], axis=0)
        thick = 2.6 + 1.6 * smooth(4, 1.5, vein) * smooth(300, 60, x) + 5 * smooth(40, 0, x)
        return np.maximum(out, np.abs(z + 5 * np.sin(x * .01)) - thick)
    return f


def wing(name, ragged=0.0):
    return place(leaf(name, ragged), at=WING_AT[name], ry=SWEEP)


# ---- what is left of it ----

def bleed():
    """Blood that runs in branches over crest, brow and cheeks once the shell has cracked."""
    paths = [[(20, 206, 74), (34, 236, 86), (40, 280, 74), (30, 322, 52), (34, 366, 14), (48, 410, -24), (70, 450, -64)], [(30, 322, 52), (56, 344, 22), (76, 390, -18), (96, 430, -58)],
             [(40, 280, 74), (62, 262, 60), (82, 246, 34)], [(34, 236, 86), (56, 214, 60), (78, 206, 30)], [(20, 206, 74), (6, 190, 70), (14, 170, 62)]]
    fat = [[17, 15, 13, 11, 10, 8, 5], [8, 8, 7, 4], [10, 9, 5], [11, 9, 6], [12, 11, 7]]
    runs = union(*[tube(p, f, 5) for p, f in zip(paths, fat)], k=5)
    other = union(*[tube([A(q) * [-1, 1, 1] + [0, 9 * (-1) ** i, 0] for i, q in enumerate(p)], f, 5) for p, f in zip(paths, fat)], k=5)
    drips = [chain([(k * 18, 190, 62), (k * 20, 160, 66), (k * 16, 138, 66)], [9, 6, 3], 5) for k in (1, -1)]
    near = lambda p: FORM(p) - 7
    return union(both(union(runs, other), near), *drips, k=5)


def chunk(i):
    """A piece of the shell, torn all round, with blood on its inside."""
    way = A(CHUNKS[i], float)

    def torn(p):
        q = (p - MIDDLE) * way
        jag = 30 * (noise(p * .03, 20 + i) - .5) + 16 * (noise(p * .09, 30 + i) - .5)
        return np.max([4 - q[:, k] for k in range(3) if way[k]], axis=0) + jag
    ball = ellipsoid((74, 104, 70), AT[i] + way * [10, 34, 6])
    near = lambda p: ball(p) + 50 * (noise(p * .028, 40 + i) - .5) + 26 * (noise(p * .075, 60 + i) - .5)
    inside = union(ellipsoid((42, 68, 46), MIDDLE + [0, -6, 6]), *[chain([(k * 30, 300, 2), (k * 46, 350, -22), (k * 64, 410, -58)], [30, 21, 12], 9) for k in (1, -1)], k=12)
    return cut(both(union(FORM, meat(), k=4), torn, near), inside, k=6)


def gush():
    """Blood thrown up where it hits the ground, as a mesh: tongues that are thick where they leave the pool, fan out all round,
    bend over and run out into threads, with drops ahead of them."""
    r = np.random.RandomState(14)
    out = [kit.closed([np.stack([np.cos(q) * wide, np.full(16, y), np.sin(q) * wide], 1) for q in [np.arange(16) * np.pi / 8]
                       for y, wide in ((-6, 96), (5, 104), (16, 70))], A([0, -8, 0]), A([0, 22, 0]))]
    for i in range(26):
        a = i * 2.4
        steep = r.uniform(.25, 1)
        far, high = 330 - 210 * steep + r.uniform(-40, 40), 60 + 260 * steep * r.uniform(.6, 1)
        way, side = A([np.cos(a), 0, np.sin(a)]), A([-np.sin(a), 0, np.cos(a)])
        u = np.linspace(0, 1, 8)
        line = way * (34 + 40 * (1 - steep) + far * u ** 1.25)[:, None] + side * (r.uniform(-34, 34) * np.sin(u * 2.6))[:, None]
        line = line + A([0, high, 0]) * np.sin(u * r.uniform(1.7, 2.35))[:, None]
        fat = r.uniform(15, 25) * (1 - u) ** 1.5 + r.uniform(3, 5.5) * (1 - .6 * u)
        fat[4:7] *= r.uniform(.75, 1.7, 3)
        out.append(kit.tongue(line, fat, 6))
        for _ in range(2):
            v, n, t = kit.bead(r, r.uniform(3, 8), r.uniform(8, 18))
            out.append((v + line[-1] + (line[-1] - line[-2]) * r.uniform(.3, 1.4) + r.normal(size=3) * 14, n, t))
    return kit.joined(out)


def parts():
    out = [Part(shell(), SHELL, "Body", voxel=4.6, keep=.42), Part(eye(), EYE, "Eye", voxel=3.4, keep=.45), Part(meat(), FLESH, "Body", voxel=4.6, keep=.3),
           *sides(RIG, tusk(), HORN, "Tusk", voxel=3.4, keep=.3), *sides(RIG, arm(), SHELL, "Arm", voxel=3.6, keep=.3), *sides(RIG, blade(), SHELL, "Blade", voxel=3.4, keep=.34),
           Part(tail((0, 1, 2)), HORN, "Tail", voxel=4, keep=.32), Part(tail((3, 4)), HORN, "Curl", voxel=4, keep=.32), Part(sting(), SHELL, "Sting", voxel=3.4, keep=.34)]
    for name in WING_AT:
        out += [*sides(RIG, wing(name), WING, name, voxel=3.6, keep=.22), *sides(RIG, wing(name, 1.0), WING, "Rag" + name, voxel=3.6, keep=.3, scene=False)]
    out += [Part(bleed(), GORE, "Bleed", voxel=4.2, keep=.3, scene=False)]
    out += [Part(chunk(i), TORN, f"Bit{i}", voxel=6, keep=.3, scene=False) for i in range(len(CHUNKS))]
    return out + [Part(gush(), GORE, kit.twins("Gush"), scene=False), Part(kit.splat(1.2, rx=-90), GORE, kit.twins("Splash"), scene=False),
                  Part(fighter1.pool(), GORE, kit.twins("Puddle"), voxel=8, keep=.14, scene=False)]


# ---- moves ----

SPARE = [*(f"Bit{i}" for i in range(len(CHUNKS))), "Bleed", "Splash", "Splash2", "Gush", "Gush2", "Puddle", "Puddle2", *("Rag" + n + s for n in WING_AT for s in "LR")]


def beat(a):
    """The turns of the four wings: twice in each round the pairs clap together and spread to a cross,
    first with the upper pair stretched out, then with the lower one."""
    spread = np.tanh(2.2 * np.cos(2 * a)) / np.tanh(2.2)  # it dwells on each
    twist = 28 * np.sin(2 * a)
    out = {}
    for s, k in (("L", 1), ("R", -1)):
        for name, up, back in (("Up", 23 + 21 * spread, 9 * (1 - np.cos(a)) - 4), ("Low", -26 - 19 * spread, 9 * (1 + np.cos(a)) - 4)):
            twisted = 34 * (.5 + .5 * spread) + (twist if name == "Up" else -twist)
            out[name + s] = turn(0, 0, k * up) @ turn(yaw=k * (SWEEP + back)) @ turn(twisted) @ turn(yaw=-k * SWEEP)
        fold = 24 * (.5 + .5 * spread)  # the arms rise and close with the wings
        out |= {"Arm" + s: k * fold, "Blade" + s: -k * fold}
    return out


def pose(a, at=(0, 0, 0), lean=turn(), arms=0.0, reach=0.0, tail=(0, 0, 0), tusks=0.0, flap=1.0, **more):
    """a: where the beat of the wings is. arms: degrees they spread; reach: how far the blades swing forward.
    tail: how far its three joints swing forward."""
    wings = beat(a)
    moves = {"Body": (lean, at), "Tail": turn(-tail[0]), "Curl": turn(-tail[1]), "Sting": turn(-tail[2]), **wings}
    for s, k in (("L", 1), ("R", -1)):
        moves |= {"Arm" + s: turn(-reach * .4, 0, k * arms + flap * wings["Arm" + s]), "Blade" + s: turn(-reach, 0, k * arms * .5 + flap * wings["Blade" + s]), "Tusk" + s: turn(0, 0, k * tusks)}
    w = rest(RIG, **(moves | more))
    kit.put_away(RIG, w, *SPARE)
    return w


def fly(t):
    a = 2 * np.pi * t
    return pose(a, (0, 5 * np.cos(a), 0), turn(1.5 * np.sin(a)), arms=0, reach=4 * np.cos(a), tail=(3 * np.sin(a), 4 * np.sin(a - .8), 5 * np.sin(a - 1.6)), tusks=2 * np.sin(a))


def stab(t):
    """Its arms open wide, the tail draws back and thrusts the sting forward as the whole body lunges."""
    a = 2 * np.pi * t
    draw = smooth(0, .2, t) * smooth(.48, .3, t)
    hit = smooth(.32, .52, t) * smooth(1, .7, t)
    open_ = smooth(0, .22, t) * smooth(1, .74, t)
    return pose(a, (0, -10 * draw - 26 * hit, -12 * draw + 66 * hit), turn(-5 * draw - 13 * hit), arms=18 * open_, flap=1 - open_, reach=-6 * draw + 20 * hit,
                tail=(-16 * draw + 24 * hit, -16 * draw + 22 * hit, -10 * draw + 6 * hit), tusks=9 * open_)


def reel(t):
    return pose(2 * np.pi * t, (0, 10, 42 * np.sin(np.pi * t) ** .6), turn(12 - 16 * t, 0, 7 * np.sin(np.pi * t)), arms=16, flap=0, reach=-10, tail=(-8, -10, -8), tusks=8)


def ragged(w, a, up):
    """The torn wings, streaming."""
    r, _ = w["Body"]
    for s, k in (("L", 1), ("R", -1)):
        for i, name in enumerate(WING_AT):
            q = a + 1.7 * i + (0 if k > 0 else 2.1)
            kit.put_away(RIG, w, name + s)
            kit.carry(RIG, w, "Rag" + name + s, turned=turn(yaw=k * SWEEP) @ turn(0, 0, k * (up - 40 * i + 11 * np.sin(q))) @ turn(24 * np.sin(q + 1)) @ turn(yaw=-k * SWEEP))


DROP = -56.0  # it hangs lower in the air once it is dead


def fall(t):
    """Blood runs over its cracked shell, the wings are torn and stream above it, and it swings about as it drops."""
    a = 2 * np.pi * t
    w = pose(0, (0, DROP, 0), turn(5 * np.cos(2 * a), 42 * np.sin(a), 6 * np.sin(a + .6)), arms=8 + 6 * np.sin(2 * a), flap=0, reach=-8, tail=(20 + 5 * np.sin(a), 26, 14), tusks=6)
    ragged(w, 3 * a, 72)
    kit.carry(RIG, w, "Bleed")
    return w


# How everything lies in the pool: the turn and the place of each piece.
FLAT = {k: turn(yaw=-k * SWEEP) for k in (1, -1)}  # undoes the sweep of a wing
LIE = {"Bit0": (turn(-64, 34, 4), (74, 30, 6)), "Bit1": (turn(-60, -40, -8), (-84, 32, -8)), "Bit2": (turn(98, 50, 0), (158, 18, -50)), "Bit3": (turn(100, -64, 10), (-176, 20, -46)),
       "Bit4": (turn(-88, 10, 24), (120, 22, 64)), "Bit5": (turn(-86, -30, -20), (-110, 20, 74)), "Bit6": (turn(20, 80, 80), (10, 40, -84)),
       "Eye": (turn(-78, 62, 0), (-26, 18, 104)), "TuskL": (turn(-80, 120, 10), (60, 14, 108)), "TuskR": (turn(-84, 40, 6), (-70, 12, 128)),
       "ArmL": (turn(0, 20, -58), (150, 20, 20)), "ArmR": (turn(0, -20, 34), (-196, 6, 10)), "BladeL": (turn(8, -20, 102), (128, 104, 0)), "BladeR": (turn(86, -60, 0), (-140, 12, 60)),
       "Tail": (turn(76, 26, 0), (-40, 30, -40)), "Curl": (turn(100, 60, 10), (62, 24, -96)), "Sting": (turn(0, 140, 86), (-130, 22, 78)),
       "RagUpL": (turn(0, 14, 62) @ FLAT[1], (-30, -92, -50)), "RagLowR": (turn(0, 24, 4) @ turn(86) @ FLAT[-1], (-70, 14, 10)),
       "RagLowL": (turn(88) @ FLAT[1], (0, -60, -20)), "RagUpR": (turn(88) @ FLAT[-1], (0, -60, -20))}


def crash(t):
    """t: 0 to 1. It hits the ground and bursts: the pieces fly up in a fan of blood and drop into the pool."""
    w = {n: kit.AWAY for n in RIG.names}
    start = fall(0)
    kit.carry(RIG, start, "Eye")
    for name, (q, at) in LIE.items():
        r = np.random.RandomState(sum(map(ord, name)))
        if name.startswith("Bit"):
            i = int(name[3:])
            from_ = (np.eye(3), AT[i] + [0, DROP - 60, 0])
        else:
            from_ = (start[name][0], start[name][1] - [0, 60, 0])
        u = min(t / r.uniform(.62, .95), 1)
        lift = r.uniform(70, 210) * (1.3 if "Rag" in name else 1)
        way = A(at, float) + [0, 0 if "Rag" in name else 17, 0]
        far = 1 - (1 - u) ** 2.2  # flung out fast, then settling
        spot = from_[1] * [1 - far, 1 - u * u, 1 - far] + way * [far, u * u, far] + [0, 4 * lift * u * (1 - u), 0]
        spin = turn(*(r.uniform(-150, 150, 3) * (1 - u) * u * 2))
        from scipy.spatial.transform import Rotation, Slerp
        both_ = Slerp([0, 1], Rotation.from_matrix(np.stack([from_[0], q])))(u).as_matrix()
        w[name] = (spin @ both_, spot)
    if t < .75:  # the two bones turned apart around x press it flat: it leaps up and falls back into the pool
        flat = np.degrees(np.arccos(min(1, .62 + .4 * smooth(0, .15, t)) * (1 - smooth(.22, .72, t) ** 1.4)))
        w["Gush"], w["Gush2"] = (turn(-flat), A([0, 4, 0.0])), (turn(flat), A([0, 4, 0.0]))
    if t < .3:
        kit.swell(w, "Splash", "Splash2", (0, 120, 30), (0, 0, 1), .6 + 1.3 * t)
    kit.swell(w, "Puddle", "Puddle2", (0, 0, 0), (0, 1, 0), .5 + .55 * smooth(0, .8, t))
    return w


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    down, hit = sequences()[5][1], sequences()[7][1]
    down2, hit2 = falls.mirrored(RIG, down), falls.mirrored(RIG, hit)
    ways = [hit2, falls.spun(falls.flung(RIG, hit, 1.25, 1, LIE), 140, 0), falls.spun(falls.flung(RIG, hit2, 1.25, 2, LIE), -95, 0)]
    return {5: [down2, down, down2], 7: ways, 8: falls.last_of(ways)}


def sequences():
    down = [crash(t) for t in np.linspace(0, 1, 11)]
    return {0: ("flying", [fly(t) for t in np.linspace(0, 1, 13)]), 1: ("stinging", [stab(t) for t in np.linspace(0, 1, 13)]), 4: ("being hit", [reel(t) for t in np.linspace(0, 1, 5)]),
            5: ("falling", [fall(t) for t in np.linspace(0, 1, 17)]), 7: ("hitting the ground", down), 8: ("dead", [down[-1]] * 2)}


# ---- skin ----

def bark(p, n, ao, edge):
    """Rough and mottled, light along the ridges, sooty in the furrows."""
    front = smooth(-30, 40, p[:, 2] + .9 * (p[:, 1] - 340)) * smooth(296, 336, p[:, 1])  # the crest's front is smooth and ochre
    v = .53 + .13 * front + (1 - .55 * front) * (.30 * (noise(p * [.045, .016, .045], 1) - .5) + .26 * (noise(p * .11, 2) - .5) + .18 * (noise(p * .3, 3) - .5)) + .10 * n[:, 1] + .10 * n[:, 2]
    v = v - .20 * smooth(312, 262, p[:, 1]) * smooth(196, 214, p[:, 1]) * (np.abs(p[:, 0]) < 96)  # sooty cheeks
    v = v + .5 * np.clip(edge - .46, 0, 1) - .3 * np.clip(.42 - edge, 0, .42) - .16 * smooth(120, 20, p[:, 1])
    return np.clip(v, 0, .95) * (.05 + .95 * ao ** 1.8)


def horny(p, n, ao, edge):
    """Smooth and light where it is thick, nearly black at the points."""
    v = .66 + .18 * (noise(p * [.12, .02, .12], 1) - .5) + .10 * (noise(p * .2, 2) - .5) + .14 * n[:, 1] + .10 * np.sign(p[:, 0]) * n[:, 0]
    tip = smooth(204, 104, p[:, 1]) * (np.abs(p[:, 0]) > 40)
    return np.clip(v * (1 - .78 * tip), 0, .97) * (.04 + .96 * ao ** 1.8)


def gaze(p, n, ao, edge):
    """Glossy, bright on its right, with a dark spot low down."""
    v = .56 + .34 * -n[:, 0] + .16 * n[:, 1]
    spot = smooth(9, 6, np.linalg.norm((p - [0, 250, 90]) * [1, 1, .3], axis=1))
    return np.clip(v, .06, .95) * (1 - .8 * spot) * (.3 + .7 * ao)


def membrane(p, n, ao, edge):
    """Grey, mottled cells with rust-red veins that fork. The first half of the ramp is grey, the second red."""
    x = np.abs(p[:, 0])
    v = .58 + .26 * (noise(p * .10, 5) - .5) + .30 * (noise(p * .24, 6) - .5)
    out = np.full(len(p), 1e9)
    for name, at in WING_AT.items():
        t = np.radians(SWEEP)
        q = np.stack([x, p[:, 1], p[:, 2]], 1) - at
        along, across = q[:, 0] * np.cos(t) - q[:, 2] * np.sin(t), q[:, 1]
        for a in (-1.3, 0, 1.2):
            for fork in (0, .07):
                line = np.abs(across - a * along * .12 - 7 * np.sin(along * .02 + a) - fork * np.maximum(along - 90, 0) * np.sign(a + .1))
                out = np.minimum(out, line + 1.5 * smooth(40, 230, along) + 9 * smooth(215 + 40 * a * (1 if fork else -1), 235 + 40 * a * (1 if fork else -1), along))
    vein = smooth(3.1, 2.1, out)
    return np.where(vein > .5, .53 + .34 * (.5 + .4 * (v - .6)), np.clip(v, .05, .98) * .48)


def raw(p, n, ao, edge):
    v = .36 + .30 * (noise(p * [.05, .12, .05], 3) - .5) + .16 * (noise(p * .2, 4) - .5) + .2 * n[:, 1]
    return np.clip(v, 0, .9) * (.08 + .92 * ao ** 1.4)


def broken(p, n, ao, edge):
    """Bark outside, blood where it broke."""
    inside = smooth(-4, -11, union(FORM, meat(), k=4)(p))
    return bark(p, n, np.maximum(ao, .7), edge) * (1 - inside) * .49 + inside * (.53 + .40 * np.clip(kit.wet(p, n, ao, edge), 0, 1))


OWN = [kit.Collection(27, kit.MARATHON).ramps(i) for i in range(3)]
joined = lambda a, b: [np.vstack([r[a], r[b]]) for r in OWN]
PINK = [kit.BLOOD["pink"]] * 3
MATERIALS = [
    Material(0, bark, gloss=lambda v: .20 + .20 * v, relief=.7, grain=.7),
    Material(0, horny, gloss=lambda v: .24 + .22 * v, relief=.35, grain=.4),
    Material(1, gaze, glow=.12, gloss=.88, relief=0),
    Material(joined(2, 3), membrane, glow=.14, gloss=.3, relief=.35, grain=.1),
    Material(3, raw, gloss=.5, relief=.4, grain=.1),
    Material(PINK, kit.level(kit.wet, .1, .9), gloss=.55, relief=.3, grain=0),
    Material([np.vstack([r[0], blood]) for r, blood in zip(OWN, PINK)], broken, gloss=.4, relief=.5, grain=.3),
]

if __name__ == "__main__":
    Creature("wasp", "The first game's wasp", 27, RIG, parts, sequences(), MATERIALS, others=others, first=True, stays="Its venom (2, 3) and the blood splash (6) stay sprites.", detail=1.0).main()
