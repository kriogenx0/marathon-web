"""The tick, modelled after its sprites (Shapes collection 3)."""
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator

import falls
import kit
from kit import A, Creature, Material, mirrored, rest, sides, smooth, tube
from rig import Part, Skeleton, aim, noise, turn, unit
from sdf import both, cone, cut, ellipsoid, union

HIDE, PADDLE, INSIDE, STRAND, TORN = range(5)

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
    BONES |= {"Stalk" + name: ("Body", tuple(root)), "Blade" + name: ("Stalk" + name, tuple(root + LEG * STALK))}
FEELERS = ["Hang", "Curl", "Arc"]
BONES |= {f + s: (None, (0, 0, 0)) for f in FEELERS for s in "LR"}
# In death the shell is torn into shreds, each hinged at its foot, and the paddles shrivel.
SHREDS = 7
ROUND = [2 * np.pi * (i + .3) / SHREDS for i in range(SHREDS)]
HINGES = [A([60 * np.sin(a), 24, 60 * np.cos(a)]) for a in ROUND]
BONES |= {f"Shred{i}": (None, tuple(HINGES[i])) for i in range(SHREDS)}
BONES |= {"Rag" + name: (None, (0, 0, 0)) for name in LEGS} | {f"Gore{i}": (None, (0, 200, 0)) for i in range(5)}
SLIME = ["Spray", "Splash", "Splat"]  # each has two bones, see kit.swell()
BONES |= {name + turned: (None, (0, 0, 0)) for name in SLIME for turned in ("", "2")}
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


def shred(i):
    """A strip of the shell, torn to a ragged point, with holes in it."""
    r = np.random.RandomState(40 + i)
    high, lean = r.uniform(330, 470), r.uniform(-.25, .25)
    outer, inner = body(), body(-20)

    def torn(p):
        around = (np.arctan2(p[:, 0], p[:, 2]) - ROUND[i] + np.pi) % (2 * np.pi) - np.pi - lean * smooth(80, 400, p[:, 1])
        far = np.abs(around) * np.maximum(np.hypot(p[:, 0], p[:, 2]), 60)
        jag = 90 * (noise(p * .016, 60 + i) - .5) + 60 * (noise(p * .045, 70 + i) - .5)
        side = far - 1.08 * np.pi / SHREDS * np.maximum(np.hypot(p[:, 0], p[:, 2]), 60) + jag
        tip = (p[:, 1] - high + 1.5 * far + 1.6 * jag) * .5
        holes = (noise(p * .024, 80 + i) - .70) * 150
        return np.maximum(np.maximum(side, tip) * .7, holes)
    return cut(both(outer, torn), inner, k=4)


def rag(i):
    """What is left of a paddle: a crooked, knotted string of skin."""
    r = np.random.RandomState(90 + i)
    path = [LEG * x + A([0, 1, 0]) * y + A([0, 0, 1]) * z for x, y, z in
            zip(np.linspace(0, 430, 9), np.append(0, r.uniform(-24, 24, 8)), np.append(0, r.uniform(-26, 26, 8)))]
    knots = [ellipsoid(r.uniform(12, 24, 3), path[k] + r.uniform(-8, 8, 3)) for k in (4, 5, 6, 7, 8)]
    ends = [cone(path[k], path[k] + r.uniform(-1, 1, 3) * [30, 60, 60], 9, 2) for k in (5, 6, 7, 8)]
    return union(tube(path, [15, 9, 8, 9, 13, 16, 14, 15, 7], 4), *knots, *ends, k=9)


def splat():
    """Slime on the ground, thrown out in streaks and drops."""
    r = np.random.RandomState(17)
    out = [ellipsoid((230, 14, 210), (0, 4, 0))]
    for i in range(22):
        a, far = i * 2.4 + r.uniform(-.2, .2), r.uniform(260, 560)
        way, off = A([np.sin(a), 0, np.cos(a)]), A([np.cos(a), 0, -np.sin(a)]) * r.uniform(-40, 40)
        out.append(tube([way * 120 + [0, 8, 0], way * far * .65 + off * .4 + [0, 7, 0], way * far + off + [0, 6, 0]], [26, r.uniform(8, 14), r.uniform(4, 13)], 4))
        out.append(ellipsoid((r.uniform(8, 16), 7, r.uniform(8, 16)), way * far * r.uniform(1.05, 1.2) + off * 1.3 + [0, 5, 0]))
    return union(*out, k=12)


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
    coils = [ellipsoid((140, 105, 140), (0, 130, 0))]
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
        out += [Part(stalk(at), HIDE, "Stalk" + name, voxel=3.5, keep=.2), Part(paddle(at), PADDLE, "Blade" + name, voxel=4, keep=.24)]
    for name in FEELERS:
        out += [Part(feeler(name), STRAND, name + "L", voxel=4.5, keep=.2, scene=False),
                Part(mirrored(feeler(name)), STRAND, name + "R", voxel=4.5, keep=.2, scene=False)]
    out += [Part(shred(i), TORN, f"Shred{i}", voxel=8, keep=.32, scene=False) for i in range(SHREDS)]
    out += [Part(rag(i), HIDE, "Rag" + name, voxel=4.5, keep=.2, scene=False) for i, name in enumerate(LEGS)]
    slime = {"Spray": (spray(), 5.5), "Splash": (kit.splash(1.7), 9), "Splat": (splat(), 7)}
    out += [Part(shape, STRAND, lambda p, name=name: ([name] * len(p), [name + "2"] * len(p), np.full(len(p), .5)), voxel=v, keep=.16, scene=False)
            for name, (shape, v) in slime.items()]
    return out + kit.lumps((0, 200, 0), 1.2, STRAND)


# ---- poses ----

def around(axis, degrees):
    x, y, z = axis
    k, a = A([[0, -z, y], [z, 0, -x], [-y, x, 0]]), np.radians(degrees)
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


# Turning the left lip this way moves it to the left.
OPENS = np.sign((around(AXIS, 5) @ BELOW)[0])


def pose(up=0.0, legs=(), gape=0.0, feelers=None, roll=turn()):
    """legs: for the front and the back pair, how many degrees the stalk and the
    paddle rise. gape: how far the mouth's halves stand open, in degrees."""
    w = rest(RIG, Body=(roll, (0, up, 0)))
    r, at = w["Body"]
    kit.put_away(RIG, w, "Guts", *(f"Shred{i}" for i in range(SHREDS)), *("Rag" + name for name in LEGS),
                 *(f"Gore{i}" for i in range(5)), *(name + turned for name in SLIME for turned in ("", "2")))
    for s, x in (("L", 1), ("R", -1)):
        foot = at + r @ (FOOT - RIG.joint["Body"])
        w["Top" + s] = (r, foot)
        w["Lip" + s] = (r @ around(AXIS, x * OPENS * gape), foot + r @ (HIGH - FOOT))
    for name, (x, z) in LEGS.items():
        rise, tilt = legs[0] if z > 0 else legs[1]
        flat = unit([x, 0, z])
        one, two = [r @ (flat * np.cos(np.radians(a)) + A([0, 1, 0]) * np.sin(np.radians(a))) for a in (rise, tilt)]
        root = at + r @ (RIG.joint["Stalk" + name] - RIG.joint["Body"])
        w["Stalk" + name] = (aim(LEG, [0, 1, 0], one, [0, 1, .01]), root)
        w["Blade" + name] = (aim(LEG, [0, 0, 1], two, [0, 1, .01] if tilt < 45 else -flat), root + one * STALK)
    for name in FEELERS:
        for s in "LR":
            if name == feelers:
                w[name + s] = (r, at - r @ RIG.joint["Body"])
            else:
                kit.put_away(RIG, w, name + s)
    return w


# Degrees that the stalk and the paddle rise, front and back.
UP = A([(32, 65), (32, 65)], float)
STANCE = A([(-35, -23), (-10, -10)], float)
BEAT = A([((-15, 27), (-11, 29)), ((-35, -23), (-10, -10)), ((-48, -33), (-33, -23)), ((-35, -23), (-10, -10))], float)


def move():
    """The wings beat, their paddles trailing: down through the stance and up again.
    One pose for each of the 12 ticks; the end meets the start."""
    stroke = CubicSpline(np.arange(5) / 4, np.concatenate([BEAT, BEAT[:1]]), bc_type="periodic")
    out = []
    for t in np.linspace(0, 1, 13):
        legs = stroke(t).copy()
        legs[:, 1] = stroke(t - .10)[:, 1] + 14 * np.sin(2 * np.pi * t)
        out.append(pose(6 - 24 * np.cos(2 * np.pi * (t - .04)), legs))
    return out


def hover():
    return [pose(5 * np.sin(a), UP + 9 * np.sin(a) * A([(1, .4), (1, .4)]) + 12 * np.sin(a - .9) * A([(0, 1), (0, 1)])) for a in np.linspace(0, 2 * np.pi, 11)]


def feed():
    """The mouth opens and the feelers feel about. One pose for each of the 36 ticks."""
    out = []
    for t in np.linspace(0, 6, 37):
        flutter = 7 * np.sin(2 * np.pi * t / 1.5)
        name = [None, "Hang", "Curl", "Curl", "Curl", "Arc", "Arc"][int(t)]
        out.append(pose(-40, STANCE + flutter * A([(1, 1.8), (1, 1.8)]), np.interp(t, range(7), [4, 24, 31, 37, 35, 39, 30]) + 2 * np.sin(5 * t), name))
    return out


def ruin(up, legs, open_, sink=0.0, roll=turn(), spray=0.0, splash=0.0, splat=0.0, lumps=None, limp=None):
    """The shell in shreds. open_: how many degrees they stand apart. The slime is
    given by how wide it has spread. limp: the way each shrivelled paddle lies."""
    w = pose(up, legs, roll=roll)
    r, at = w["Body"]
    base = at - r @ RIG.joint["Body"]
    kit.put_away(RIG, w, "TopL", "TopR", "LipL", "LipR", "Flesh")
    w["Guts"] = (r, at - [0, sink, 0])
    twist = np.random.RandomState(6).uniform(-1, 1, (SHREDS, 2))
    for i, a in enumerate(ROUND):
        out = A([np.cos(a), 0, -np.sin(a)])  # leaning this way round takes the tip outwards
        bend = r @ around(out, open_ * (1 + .55 * twist[i, 0])) @ around([0, 1, 0], open_ * .35 * twist[i, 1])
        w[f"Shred{i}"] = (bend, base + r @ (HINGES[i] * [1 + open_ / 90, 1, 1 + open_ / 90]))
    if limp is not None:
        for name, way in limp.items():
            root = w["Stalk" + name][1]
            kit.put_away(RIG, w, "Stalk" + name, "Blade" + name)
            w["Rag" + name] = (aim(LEG, [0, 1, 0], unit(way), [0, 1, .01]), root)
    for name, wide, y in (("Spray", spray, base[1] + 60), ("Splash", splash, at[1]), ("Splat", splat, 0)):
        if wide > .03:
            kit.swell(w, name, name + "2", A([0, y, 0]), (0, 1, 0), wide)
    if lumps is not None:
        for i in range(5):
            away = A([np.sin(i * 2.4 + 1), 0, np.cos(i * 2.4 + 1)])
            w[f"Gore{i}"] = (turn(50 * i + 240 * lumps, 70 * i, 160 * lumps), at + away * (120 + 430 * lumps) + [0, 90 + 330 * lumps - 620 * lumps ** 2, 0])
    return w


SWEPT = A([(38, 66), (42, 69)], float)  # how the wings trail in the fall


def fall():
    """It bursts at once, and its shreds, wings and slime trail behind as it drops."""
    out = []
    for t in range(17):
        k = smooth(0, 9, t)
        whip = 16 * np.sin(1.1 * t) * smooth(16, 2, t) * A([(1, 1), (-1, 1)])
        out.append(ruin(20, STANCE + (SWEPT - STANCE) * k + whip, 5 + 24 * smooth(0, 5, t) + 5 * np.sin(1.3 * t) * smooth(0, 4, t), 60 * k,
                        turn(-10 * k + 4 * np.sin(.9 * t), 0, 9 * np.sin(.6 * t)),
                        spray=smooth(3, 9, t) * (.8 + .15 * np.sin(t)), splash=smooth(-1, 3, t) * smooth(9, 4, t), lumps=t / 14 if t < 14 else None))
    return out


LIMP = {"FL": (1, -.12, .7), "FR": (-.9, 1.15, .3), "BL": (.8, .95, -.6), "BR": (-1, -.10, -.6)}
DOWN = 22.0  # how much lower than in flight the body lies


def land():
    """It hits the ground: slime spurts out, the shreds flop apart and the wings crumple.
    The last pose is the corpse. One for each of the 10 ticks."""
    out = []
    for t in range(11):
        k = smooth(0, 7, t)
        thud = np.sin(min(t, 6) / 6 * np.pi)
        limp = None
        if t >= 4:
            settle = smooth(3, 9, t)
            limp = {name: unit(A(way) + A([0, .8 * (1 - settle), 0])) for name, way in LIMP.items()}
        out.append(ruin(20 + (DOWN - 20) * smooth(0, 3, t), SWEPT - A([(60, 95), (60, 95)]) * smooth(0, 5, t), 29 + 12 * k + 22 * thud, 60 + 10 * k,
                        turn(-10 * (1 - k)), spray=.9 * smooth(6, 1, t), splash=thud * .9 if t < 6 else 0, splat=smooth(-1, 6, t),
                        lumps=.25 + t / 12 if t < 8 else None, limp=limp))
    return out


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    down, hit = fall(), land()
    down2, hit2 = falls.mirrored(RIG, down), falls.mirrored(RIG, hit)
    ways = [hit2, falls.spun(hit, 110, 0), falls.spun(hit2, -80, 0)]
    return {3: [down2, down, down2], 6: ways, 5: falls.last_of(ways)}


def sequences():
    landing = land()
    return {0: ("idle", hover()), 1: ("moving", move()), 2: ("feeding", feed()), 3: ("dying", fall()), 5: ("dead", [landing[-1]] * 6),
            6: ("hitting the ground", landing)}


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


def torn(p, n, ao, edge):
    """The shell's spots outside, raw and wet inside, with pale torn rims."""
    outside = smooth(-18, -4, body()(p))
    v = .14 + .95 * spotted(p, n, np.maximum(ao, .8), edge)
    raw = .30 + .5 * (noise(p * .03, 31) - .5) + .3 * (noise(p * .11, 32) - .5)
    return np.clip(raw + (v - raw) * outside + .5 * np.clip(edge - .45, 0, 1), .03, 1)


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
    Material((0, 0, 2), torn, gloss=.45, relief=.6),
]

if __name__ == "__main__":
    Creature("tick", "The tick", 3, RIG, parts, sequences(), MATERIALS, others=others, size=1024, stays="Its fireball (4) stays a sprite.", detail=1.0).main()
