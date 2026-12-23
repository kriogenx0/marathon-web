"""The tick, modelled after its sprites (Shapes collection 3)."""
import numpy as np

import kit
from kit import A, Creature, Material, chain, rest, sides
from rig import Part, Skeleton, aim, noise, turn, unit
from sdf import both, cone, cut, ellipsoid, union

HIDE, PADDLE, INSIDE, STRAND = range(4)

# ---- bones ----

HINGE = (0, 150, -190)
LEGS = {"FL": (1, 1), "FR": (-1, 1), "BL": (1, -1), "BR": (-1, -1)}  # front or back, side
LEG = A([1, 0, 0], float)
STALK = 215
ROOT = A([118, 92, 92])
BONES = {"Body": (None, (0, 205, 0)), "ShellL": ("Body", HINGE), "ShellR": ("Body", HINGE)}
for name, (x, z) in LEGS.items():
    root = ROOT * [x, 1, z]
    BONES |= {"Stalk" + name: ("Body", tuple(root)), "Paddle" + name: ("Stalk" + name, tuple(root + LEG * STALK))}
BONES |= {f"Strand{i}": (None, (0, 0, 0)) for i in range(4)} | kit.gore_bones((0, 200, 0))
RIG = Skeleton(BONES)

# ---- shapes ----


def ball(grow=0.0):
    """A little boxy, narrower below."""
    def f(p):
        y = (p[:, 1] - 205) / (200 + grow)
        width = 1 - .22 * np.clip(-y, 0, 1) ** 1.6
        q = np.abs(np.stack([p[:, 0] / ((207 + grow) * width), y, p[:, 2] / ((222 + grow) * width)], 1))
        return ((q ** 2.5).sum(1) ** .4 - 1) * (175 + grow)
    return f


def shell():
    """The left half, hollow; the halves meet in a groove."""
    groove = cone((0, 390, 170), (0, 30, 170), 9, 9)
    seam = chain([(0, 402, 60), (0, 330, 190), (0, 205, 226), (0, 90, 196), (0, 14, 70)], [7] * 5, 2)
    return cut(both(ball(), lambda p: -p[:, 0]), ball(-20), union(groove, seam), k=5)


def insides():
    lumps = [ellipsoid((60, 60, 60), at) for at in ((70, 260, 90), (-70, 240, 100), (20, 130, 120), (-60, 120, 60), (80, 150, 40), (0, 300, 30))]
    return union(ellipsoid((150, 150, 160), (0, 195, -20)), *lumps, k=30)


def stalk(at):
    knots = [ellipsoid((13, 13, 13), at + LEG * d) for d in (40, 85, 130)]
    return union(chain([at - LEG * 10, at + LEG * 60 + [0, 5, 0], at + LEG * STALK], [22, 11, 10], 5), *knots, k=8)


def paddle(at):
    c = at + LEG * (STALK + 118)
    blade = ellipsoid((122, 45, 15), c)
    dish = ellipsoid((100, 31, 14), c + [4, 0, 15])
    vein = cone(at + LEG * (STALK - 6), c + [70, 0, 2], 11, 4)
    return union(cut(blade, dish, k=5), vein, k=6)


def strand(i):
    """A feeler that curls out of the open front."""
    r = np.random.RandomState(i)
    t = np.linspace(0, 1, 7)
    bend = 1 if i % 2 else -1
    path = np.stack([bend * 70 * np.sin(t * 3.6), -190 * t + 60 * np.sin(t * 3), 60 * np.sin(t * 3.1) + 90 * t], 1)
    return chain(path, list(np.linspace(17, 7, 7) + r.uniform(0, 2)), 4)


def parts():
    out = [*sides(RIG, shell(), HIDE, "Shell", voxel=6, keep=.2),
           Part(insides(), INSIDE, "Body", voxel=8, keep=.22)]
    for name in LEGS:
        at = RIG.joint["Stalk" + name]
        out += [Part(stalk(at), HIDE, "Stalk" + name, voxel=4, keep=.2), Part(paddle(at), PADDLE, "Paddle" + name, voxel=4, keep=.24)]
    out += [Part(strand(i), STRAND, f"Strand{i}", voxel=4.5, keep=.25, scene=False) for i in range(4)]
    return out + kit.gore((0, 200, 0), 1.3, STRAND)


# ---- poses ----

def pose(up=0.0, legs=(), gape=0.0, strands=None, gores=None, sink=0.0, roll=turn()):
    """legs: for the front and the back pair, the height of the stalk's way (its
    slope) and of the paddle's. gape: how far the front stands open, in degrees."""
    w = rest(RIG, Body=(roll, (0, up - sink, 0)), ShellL=turn(0, gape, -gape * .25), ShellR=turn(0, -gape, gape * .25))
    r, at = w["Body"]
    for name, (x, z) in LEGS.items():
        slope, tilt = (legs[0] if z > 0 else legs[1])[:2]
        flat = unit([x * .78, 0, z * .62])
        one, two = unit(flat + [0, slope, 0]), unit(flat + [0, tilt, 0])
        root = at + r @ (RIG.joint["Stalk" + name] - RIG.joint["Body"])
        w["Stalk" + name] = (aim(LEG, [0, 1, 0], one, [0, 1, .01]), root)
        w["Paddle" + name] = (aim(LEG, [0, 0, 1], two, [0, 1, .01] if tilt < 1 else -flat), root + one * STALK)
    for i in range(4):
        if strands is None:
            kit.put_away(RIG, w, f"Strand{i}")
        else:
            wave = 16 * np.sin(strands * 1.05 + i * 1.7)
            w[f"Strand{i}"] = (turn(-10 + wave, (i - 1.5) * 16, wave * .7), at + r @ A([(i - 1.5) * 44, 10 + 24 * (i % 2), 150.0]))
    if isinstance(gores, tuple):
        kit.scatter(RIG, w, list(gores))
    else:
        kit.put_away(RIG, w, "Splash", "Puddle", *(f"Gore{i}" for i in range(5)))
        if gores == "bleed":
            w["Splash"] = (turn(-40), at + [0, 40, 40])
        elif gores == "lie":
            w["Puddle"] = (turn(), A([0, 0, 40.0]))
    return w


UP = ((.62, 2.6), (.62, 2.6))


def move():
    low, mid, high = ((.12, .5), (.12, .5)), ((-.52, -.5), (-.12, -.22)), ((-1.0, -1.1), (-.6, -.8))
    return [pose(20, low), pose(130, mid), pose(230, high), pose(130, mid)]


STANCE = ((-.55, -.5), (-.1, -.2))


def feed():
    return [pose(150, STANCE, gape=g, strands=s) for g, s in ((8, None), (11, 0), (13, 1), (15, 2), (15, 3), (12, 4))]


def die():
    return [pose(130, ((.1, .5), (.7, 2)), 10, gores="bleed", roll=turn(-8, 0, 10)),
            pose(110, ((-.1, .1), (.8, 2.4)), 26, gores="bleed", roll=turn(-14)),
            pose(60, ((.5, 1.6), (.8, 2.6)), 44, strands=2, gores="bleed", roll=turn(-20)),
            pose(20, ((.7, 2.2), (.9, 2.8)), 58, strands=4, gores="bleed", roll=turn(-20))]


def corpse(i):
    w = pose(0, ((.02, -.05), (.3, .9)) if i % 2 else ((.1, .6), (.02, -.04)), 62 + 6 * (i % 3), strands=i, gores="lie", sink=(-70, -90, -60)[i % 3], roll=turn(-24))
    q = turn(yaw=60 * i)
    return {n: (q @ r, q @ at) if at[0] < 1e5 else (r, at) for n, (r, at) in w.items()}


def sequences():
    return {0: ("idle", [pose(0, UP)]), 1: ("moving", move()), 2: ("feeding", feed()), 3: ("dying", die()), 5: ("dead", [corpse(i) for i in range(6)]),
            6: ("hitting the ground", [pose(10, ((.7, 2.2), (.9, 2.8)), 60, strands=5, gores="bleed", roll=turn(-20))])}


# Dark spots: x (both sides), y, z, radius.
SPOTS = [(60, 212, 215, 40), (150, 330, 130, 46), (52, 352, 165, 38), (48, 72, 175, 40), (150, 80, 110, 44), (195, 212, 90, 34),
         (56, 270, -205, 40), (56, 165, -205, 40), (0, 385, -110, 34), (0, 40, -150, 34)]


def spotted(p, n, ao, edge):
    v = .70 + .24 * (noise(p * .03, 1) - .5) + .16 * (noise(p * .16, 3) - .5)
    q = np.abs(p[:, :1])
    far = np.min([np.linalg.norm(np.concatenate([q, p[:, 1:]], 1) - A(s[:3]), axis=1) / s[3] for s in SPOTS], axis=0)
    band = np.maximum(np.abs(p[:, 1] - 212) / 34, (np.abs(p[:, 2] + 55) - 80) / 34)
    far = np.where(np.abs(p[:, 0]) > 120, np.minimum(far, band), far)
    v = v * (.20 + .80 * kit.smooth(.75, 1.15, far))
    centre = np.linalg.norm(np.concatenate([q, p[:, 1:]], 1) - A(SPOTS[0][:3]), axis=1)
    v = v + .20 * np.exp(-((centre - 58) / 13) ** 2) + .12 * np.exp(-(centre / 34) ** 2)
    return .80 * v * (.10 + .90 * ao ** 1.6)


MATERIALS = [
    Material(0, spotted, gloss=.35),
    Material(0, kit.level(kit.lacquer, .05, .92), gloss=.3),
    Material(3, kit.level(kit.wet, 0, .9), gloss=.7),
    Material(5, kit.level(kit.wet, .15, 1.05), gloss=.8),
]

if __name__ == "__main__":
    Creature("tick", "The tick", 3, RIG, parts, sequences(), MATERIALS, size=512, stays="Its fireball (4) stays a sprite.", detail=1.1).main()
