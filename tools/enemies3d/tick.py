"""The tick, modelled after its sprites (Shapes collection 3)."""
import numpy as np
from scipy.interpolate import PchipInterpolator

import kit
from kit import A, Creature, Material, mirrored, rest, sides, smooth, tube
from rig import Part, Skeleton, aim, noise, turn, unit
from sdf import both, cone, cut, ellipsoid, union

HIDE, PADDLE, INSIDE, STRAND = range(4)

# ---- bones ----

LEGS = {"FL": (1, 1), "FR": (-1, 1), "BL": (1, -1), "BR": (-1, -1)}  # side, front or back
LEG = A([1, 0, 0], float)
STALK, BLADE = 245, 320
ROOT = A([124, 90, 124])
# The mouth opens around a line from low at the back to high at the front: below
# it the halves part (Lip), above it they only do in death (Top).
LOW, HIGH = A([0, 40, -200], float), A([0, 345, 215], float)
AXIS = unit(HIGH - LOW)
BELOW = unit(np.cross([1, 0, 0], AXIS))
BELOW = BELOW * -np.sign(BELOW[1])
FOOT = A([0, 20, 0], float)  # where the halves hinge in death

BONES = {"Body": (None, (0, 205, 0)), "Flesh": ("Body", (0, 205, 0)), "Guts": ("Body", (0, 205, 0))}
for s in "LR":
    BONES |= {"Lip" + s: ("Body", tuple(HIGH)), "Top" + s: ("Body", tuple(FOOT))}
for name, (x, z) in LEGS.items():
    root = ROOT * [x, 1, z]
    BONES |= {"Stalk" + name: ("Body", tuple(root)), "Paddle" + name: ("Stalk" + name, tuple(root + LEG * STALK))}
FEELERS = ["Hang", "Curl", "Arc"]
BONES |= {f + s: (None, (0, 0, 0)) for f in FEELERS for s in "LR"} | {"Spray": (None, (0, 0, 0))} | kit.gore_bones((0, 200, 0))
RIG = Skeleton(BONES)

# ---- shapes ----

# The body's outline, from the point below to the flat dome: radius, height.
OUTLINE = A([(0, 0), (52, 8), (112, 42), (166, 88), (204, 140), (216, 205), (212, 272), (190, 336), (146, 384), (84, 410), (0, 418)], float)
OUTLINE = np.stack([PchipInterpolator(np.arange(len(OUTLINE)), OUTLINE[:, i])(np.linspace(0, len(OUTLINE) - 1, 41)) for i in (0, 1)], 1)
SQUARE = 2.4


def ring(x, z):
    """Distance from the middle, a little square."""
    return (np.abs(x) ** SQUARE + np.abs(z) ** SQUARE) ** (1 / SQUARE)


def radius(y):
    return np.interp(y, OUTLINE[:, 1], OUTLINE[:, 0])


def body(grow=0.0):
    a, b = OUTLINE[:-1], OUTLINE[1:]

    def f(p):
        q = np.stack([ring(p[:, 0], p[:, 2]), p[:, 1]], 1)
        away = np.full(len(q), np.inf)
        for one, two in zip(a, b):
            way = two - one
            t = np.clip((q - one) @ way / (way @ way), 0, 1)
            away = np.minimum(away, np.linalg.norm(q - one - t[:, None] * way, axis=1))
        inside = (q[:, 1] > 0) & (q[:, 1] < 418) & (q[:, 0] < radius(q[:, 1]))
        return np.where(inside, -away, away) - grow
    return f


def shell():
    """The left half, hollow. The halves overlap a little, so no gap shows."""
    sockets = [ellipsoid((26, 24, 26), ROOT * [1, 1, z] + [22, -10, 22 * z]) for z in (1, -1)]
    return cut(both(body(), lambda p: -p[:, 0] - 5), body(-20), *sockets, k=8)


def shell_bones(p):
    return ["TopL"] * len(p), ["LipL"] * len(p), smooth(-30, 110, (p - HIGH) @ BELOW)


def insides():
    """Wet lumps around a small dark throat."""
    r = np.random.RandomState(3)
    lumps = []
    for a in np.linspace(0, 6.28, 9)[:-1]:
        lumps.append(ellipsoid(r.uniform(24, 40, 3), (62 * np.cos(a), 185 + 70 * np.sin(a), 150)))
    flesh = union(body(-42), *lumps, k=18)
    lip = tube([(24 * np.cos(a), 205 + 24 * np.sin(a), 178) for a in np.linspace(0, 6.28, 9)], [9] * 9, 2)
    return cut(union(flesh, lip, k=8), cone((0, 205, 230), (0, 205, 60), 20, 12), k=6)


def guts():
    """What the flesh bursts into: a heap of coils over the open shell."""
    r = np.random.RandomState(12)
    coils = [ellipsoid((120, 62, 120), (0, 165, 0))]
    for i in range(11):
        a, far = i * 2.4, r.uniform(50, 130)
        path = []
        for t in np.linspace(0, 1, 6):
            swing = a + 1.9 * t + .8 * np.sin(5 * t + i)
            out_ = far + 45 * np.sin(4 * t + 2 * i)
            path.append((out_ * np.cos(swing), 175 + 75 * (1 - out_ / 175) + 28 * np.sin(6 * t + i), out_ * np.sin(swing)))
        coils.append(tube(path, [16, 24, 21, 25, 20, 12], 4))
    return union(*coils, k=5)


def stalk(at):
    """Thin as a wire, thicker at both ends, with a joint before the paddle."""
    return union(tube([at - LEG * 14, at + LEG * 60 + [0, 6, 0], at + LEG * 160 + [0, 6, 0], at + LEG * STALK], [17, 9, 8, 11], 5),
                 ellipsoid((17, 13, 13), at + LEG * (STALK - 8)), k=8)


def paddle(at):
    """A long leaf on a neck, hollowed on its upper side."""
    foot = at + LEG * STALK
    c = foot + LEG * (BLADE * .60)
    blade = ellipsoid((BLADE * .41, 66, 14), c)
    dish = ellipsoid((BLADE * .36, 52, 13), c + [4, 0, 15])
    neck = tube([foot, foot + LEG * 50 + [0, 6, 0], foot + LEG * 120, c + LEG * 60], [11, 16, 12, 3], 4)
    return union(cut(blade, dish, k=6), neck, k=10)


# The feelers of the left side, seen from the front with the body at rest.
PATHS = {
    "Hang": [(22, 120, 160), (52, 185, 205), (34, 110, 232), (30, 30, 240), (58, -55, 236)],
    "Curl": [(24, 100, 150), (52, 58, 205), (98, 76, 235), (92, 128, 240), (58, 168, 240), (66, 232, 240), (118, 240, 244), (138, 160, 250), (122, 60, 248), (100, 0, 236)],
    "Arc": [(28, 120, 150), (40, 62, 205), (84, 22, 240), (146, 46, 252), (176, 130, 256), (166, 220, 262), (112, 296, 268)],
}


def feeler(name):
    path = PATHS[name]
    return tube(path, list(np.linspace(15, 10, len(path))), 5)


def spray():
    """Slime thrown up by the burst: threads that end in drops."""
    r = np.random.RandomState(4)
    out = [ellipsoid((60, 40, 60), (0, 0, 0))]
    for i in range(9):
        a = i * 2.4
        out_, high = r.uniform(60, 170), r.uniform(340, 600)
        way = A([np.cos(a), 0, np.sin(a)])
        path = [way * 20, way * out_ * .7 + [0, high * .4, 0], way * out_ * .75 + [0, high * .75, 0], way * out_ + [0, high, 0]]
        out += [tube(path, [18, 9, 7, 9], 4), ellipsoid((16, 32, 16), path[-1])]
    return union(*out, k=6)


def parts():
    out = [*sides(RIG, shell(), HIDE, shell_bones, voxel=6, keep=.5),
           Part(insides(), INSIDE, "Flesh", voxel=7, keep=.3),
           Part(guts(), INSIDE, "Guts", voxel=7, keep=.3, scene=False)]
    for name in LEGS:
        at = RIG.joint["Stalk" + name]
        out += [Part(stalk(at), HIDE, "Stalk" + name, voxel=3.5, keep=.2), Part(paddle(at), PADDLE, "Paddle" + name, voxel=4, keep=.24)]
    for name in FEELERS:
        out += [Part(feeler(name), STRAND, name + "L", voxel=4.5, keep=.2, scene=False),
                Part(mirrored(feeler(name)), STRAND, name + "R", voxel=4.5, keep=.2, scene=False)]
    out.append(Part(spray(), STRAND, "Spray", voxel=4.5, keep=.2, scene=False))
    return out + kit.gore((0, 200, 0), 1.3, STRAND)


# ---- poses ----

def around(axis, degrees):
    x, y, z = axis
    k, a = A([[0, -z, y], [z, 0, -x], [-y, x, 0]]), np.radians(degrees)
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


# Turning the left lip this way moves it to the left.
OPENS = np.sign((around(AXIS, 5) @ BELOW)[0])


def pose(up=0.0, legs=(), gape=0.0, feelers=None, burst=0.0, gores=None, spray=False, sink=0.0, roll=turn()):
    """legs: for the front and the back pair, the slope of the stalk and of the
    paddle. gape: how far the mouth's halves stand open and burst: how far the
    whole shell does, in degrees. sink: how far the flesh lies down in it,
    burst itself once it does."""
    w = rest(RIG, Body=(roll, (0, up, 0)))
    r, at = w["Body"]
    kit.put_away(RIG, w, "Guts" if sink == 0 else "Flesh")
    w["Flesh" if sink == 0 else "Guts"] = (r, at - [0, sink, 0])
    for s, x in (("L", 1), ("R", -1)):
        split = turn(0, 0, -x * burst)
        foot = at + r @ (FOOT - RIG.joint["Body"])
        w["Top" + s] = (r @ split, foot)
        w["Lip" + s] = (r @ split @ around(AXIS, x * OPENS * (gape + burst * .5)), foot + r @ split @ (HIGH - FOOT))
    for name, (x, z) in LEGS.items():
        slope, tilt = legs[0] if z > 0 else legs[1]
        flat = unit([x, 0, z])
        one, two = unit(flat + [0, slope, 0]), unit(flat + [0, tilt, 0])
        root = at + r @ (RIG.joint["Stalk" + name] - RIG.joint["Body"])
        w["Stalk" + name] = (aim(LEG, [0, 1, 0], one, [0, 1, .01]), root)
        w["Paddle" + name] = (aim(LEG, [0, 0, 1], two, [0, 1, .01] if tilt < 1 else -flat), root + one * STALK)
    for name in FEELERS:
        for s in "LR":
            if name == feelers:
                w[name + s] = (r, at - r @ RIG.joint["Body"])
            else:
                kit.put_away(RIG, w, name + s)
    kit.put_away(RIG, w, "Spray")
    if spray:
        w["Spray"] = (turn(), at + [0, 30, 0])
    if isinstance(gores, tuple):
        kit.scatter(RIG, w, list(gores))
    else:
        kit.put_away(RIG, w, "Splash", "Puddle", *(f"Gore{i}" for i in range(5)))
        if gores == "bleed":
            w["Splash"] = (turn(-40), at + [0, 20, 40])
        elif gores == "lie":
            w["Puddle"] = (turn(), A([0, 0, 40.0]))
    return w


UP = ((.62, 2.1), (.62, 2.1))
STANCE = ((-.70, -.42), (-.18, -.18))


def move():
    low, high = ((-.26, .50), (-.20, .56)), ((-1.12, -.66), (-.66, -.42))
    return [pose(-16, low), pose(0, STANCE), pose(30, high), pose(0, STANCE)]


def feed():
    return [pose(-40, STANCE, gape=g, feelers=f)
            for g, f in ((17, None), (27, "Hang"), (33, "Curl"), (38, "Curl"), (36, "Curl"), (38, "Arc"))]


def die():
    return [pose(20, ((-.3, .5), (.5, 1.6)), 20, burst=8, gores="bleed", roll=turn(-8, 0, 10)),
            pose(20, ((-.2, .1), (.7, 2.0)), 24, burst=20, gores="bleed", sink=50, roll=turn(-10)),
            pose(20, ((.6, 1.8), (.8, 2.4)), 24, burst=30, gores="bleed", spray=True, sink=80, roll=turn(-8)),
            pose(10, ((.8, 2.2), (.9, 2.6)), 24, burst=34, gores="bleed", spray=True, sink=80, roll=turn(-8))]


def corpse(i):
    legs = ((.12, .02), (.9, .3)) if i % 2 else ((.7, -.35), (.10, .06))
    w = pose((-40, -50, -30)[i % 3], legs, 26, "Arc" if i % 3 else "Hang", burst=40 + 5 * (i % 3), gores="lie", sink=70, roll=turn(-6))
    q = turn(yaw=60 * i)
    return {n: (q @ r, q @ at) if at[0] < 1e5 else (r, at) for n, (r, at) in w.items()}


def sequences():
    return {0: ("idle", [pose(0, UP)]), 1: ("moving", move()), 2: ("feeding", feed()), 3: ("dying", die()), 5: ("dead", [corpse(i) for i in range(6)]),
            6: ("hitting the ground", [pose(0, ((.8, 2.2), (.9, 2.6)), 28, burst=44, gores="bleed", spray=True, sink=80, roll=turn(-20))])}


# ---- skin ----

# Dark spots on both sides: x, height, front or back, radius.
SPOTS = [(44, 340, 1, 36), (142, 306, 1, 40), (76, 392, 1, 50), (44, 98, 1, 38), (134, 116, 1, 44),
         (48, 270, -1, 45), (48, 138, -1, 45), (0, 398, -1, 36), (0, 62, -1, 32)]
EYE_SPOT, HORSESHOE = (88, 208, 1), (0, 398, -1)


def from_spot(p, x, y, z):
    """How far points of the hide are from a spot, the same on both sides."""
    deep = (max(radius(y) ** SQUARE - x ** SQUARE, 0)) ** (1 / SQUARE)
    return np.linalg.norm(np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1) - A([x, y, z * deep]), axis=1)


def spotted(p, n, ao, edge):
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    round_ = np.degrees(np.arctan2(x, z))  # 0 in front, 180 behind
    side = smooth(50, 85, round_) * smooth(150, 120, round_)
    v = .52 + .22 * (noise(p * .02, 1) - .5) + .12 * (noise(p * .09, 2) - .5) + .10 * (noise(p * .30, 3) - .5)
    v = v + .34 * side * np.exp(-((y - 335) / 62) ** 2) + .12 * side * np.exp(-((y - 128) / 40) ** 2)
    v = v - .17 * smooth(140, 170, round_)
    v = v * (.35 + .65 * smooth(20, 120, y)) * (1 - .50 * smooth(310, 390, y) * smooth(80, 45, round_))
    around_eye = from_spot(p, *EYE_SPOT)
    v = v + .30 * np.exp(-((around_eye - 58) / 15) ** 2)
    v = v + .42 * np.exp(-((from_spot(p, *HORSESHOE) - 74) / 26) ** 2) * smooth(-10, -60, z)
    v = v + .26 * np.exp(-((y - 204) / 11) ** 2) * smooth(82, 66, x) * (z < 0)
    v = v - .30 * smooth(9, 4, x + 5 * np.abs(noise(p * .05, 5) - .5)) * smooth(110, 140, y) * smooth(335, 300, y) * (z > 0)
    dark = lambda v, share, tone: v + (tone + .5 * (v - .5) * tone - v) * share
    ragged = 9 * (noise(p * .06, 7) - .5)
    band = 46 * np.sqrt(np.clip((round_ - 46) / 26, 0, 1)) * smooth(166, 150, round_)
    v = dark(v, smooth(7, -7, np.abs(y - 205) - band + ragged) * (band > 3), .20)
    v = dark(v, smooth(40, 30, around_eye + ragged), .27)
    for *at, size in SPOTS:
        far = from_spot(p, *at)
        v = dark(v, smooth(size + 5, size - 7, far + ragged), .11 + .10 * smooth(.5, 0, far / size))
    for end in (1, -1):
        far = np.linalg.norm(np.stack([x, y, z], 1) - ROOT * [1, 1, end], axis=1)
        v = v + .22 * np.exp(-((far - 50) / 12) ** 2)
    return .92 * np.clip(v, .03, 1) ** 1.35 * (.30 + .70 * ao ** 1.3)


def leaf(p, n, ao, edge):
    """Pale with darker blotches, a little darker below, with a pale rim."""
    above = smooth(-.2, .4, n[:, 2])
    v = .68 + .22 * above + .34 * (noise(p * .022, 4) - .5) + .14 * (noise(p * .10, 2) - .5) - .12 * smooth(10, 40, p[:, 1] - ROOT[1]) * (1 - above)
    return .86 * np.clip(v + .40 * np.clip(edge - .4, 0, 1), 0, 1) ** 1.25 * (.25 + .75 * ao)


def flesh(p, n, ao, edge):
    """Green with wet white glints, and a black throat."""
    v = .50 + .35 * (noise(p * .05, 2) - .5) + .30 * np.clip(edge - .4, 0, 1)
    glint = smooth(.60, .72, noise(p * .055, 9)) * smooth(260, 200, p[:, 1])
    hole = smooth(26, 17, np.hypot(p[:, 0], p[:, 1] - 205)) * (p[:, 2] > 0)
    return (v + .5 * glint) * (1 - .97 * hole)


MATERIALS = [
    Material((0, 0, 2), spotted, gloss=.35, relief=.45),
    Material((0, 0, 2), leaf, gloss=.3, relief=.6),
    Material(3, flesh, gloss=.8, relief=.7),
    Material(5, kit.level(kit.wet, .25, .95), gloss=.8, relief=.3),
]

if __name__ == "__main__":
    Creature("tick", "The tick", 3, RIG, parts, sequences(), MATERIALS, size=1024, stays="Its fireball (4) stays a sprite.", detail=1.1).main()
