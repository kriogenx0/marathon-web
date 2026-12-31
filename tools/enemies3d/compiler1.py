"""The S'pht compiler of the first game, modelled after its sprites (its Shapes collection 16).

A pixel is 5 units. A steel egg of a head on a ribbed throat, grey shoulders, a braid of beads down the back, and a
red robe in two halves that closes over a machine with a green eye. It floats."""
import numpy as np

import kit
from fighter1 import ramp
from kit import A, Creature, Glow, Material, chain, loft_y, noise, rest, sides, smooth, tube
from rig import Part, Skeleton, turn
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, torus, union

STEEL, ROBE, GEM, HORN, DARK, METAL, BEAD, GLOW, HAZE = range(9)

# ---- bones ----

GEM_AT = A([0, 576, 104.0])
SHOT = Glow("Shot", GEM_AT + [0, 10, 6])
# The robe hangs from the shoulders and opens in two folds on each side: at its back corner and at its front corner.
RIG = Skeleton({"Body": (None, (0, 600, 0)), "Head": ("Body", (0, 790, -14)), "Braid": ("Head", (0, 880, -44)), "Tail": ("Braid", (0, 740, -128)),
                "SideL": ("Body", (92, 690, -84)), "SideR": ("Body", (-92, 690, -84)), "FoldL": ("SideL", (116, 690, 86)), "FoldR": ("SideR", (-116, 690, 86)), "HemL": ("FoldL", (0, 60, 40)), "HemR": ("FoldR", (0, 60, 40)),
                "Core": ("Body", (0, 700, 20)), "Shot": (None, tuple(SHOT.at)), "Turn": (None, tuple(SHOT.at))})


# ---- shapes ----

def flow(sections, count=36):
    """loft_y sections with smooth curves between them."""
    at = np.array(sorted(sections), float)
    y = np.linspace(at[0, 0], at[-1, 0], count)
    slopes = np.gradient(at[:, 1:], at[:, 0], axis=0)
    i = np.clip(np.searchsorted(at[:, 0], y, "right") - 1, 0, len(at) - 2)
    h = (at[i + 1, 0] - at[i, 0])[:, None]
    t = ((y - at[i, 0]) / h[:, 0])[:, None]
    a, b, m, n = at[i, 1:], at[i + 1, 1:], slopes[i] * h, slopes[i + 1] * h
    v = (2 * t ** 3 - 3 * t ** 2 + 1) * a + (t ** 3 - 2 * t ** 2 + t) * m + (3 * t ** 2 - 2 * t ** 3) * b + (t ** 3 - t ** 2) * n
    return [(p, *q) for p, q in zip(y, v)]


def helmet():
    f = loft_y(flow([(925.5, 3, 4, -4), (923, 11, 14, -4), (916, 20, 27, -4), (902, 28.5, 38, -3), (880, 34, 45, -1), (856, 35, 45, 0), (836, 31.5, 38, 3), (824, 23, 27, 7), (818, 10, 12, 9)], 40), power=2.0)
    f.haste = 2
    return f


def ribs(p):
    return np.abs(np.sin((p[:, 1] - .3 * p[:, 2] - 742) / 21 * np.pi))


def throat():
    """Five ribs that carry the line of the head on, down to a point."""
    f = loft_y([(856, 27, 18, 17), (832, 31.5, 24, 17), (806, 29, 21, 19), (782, 24, 19, 20), (760, 17, 15, 21), (744, 8, 8, 22)], power=2.0)
    f = bump(f, lambda p: 4.4 * ribs(p) - 2.6)
    f.haste = 2
    return f


def nape():
    """Two pairs of plates behind, with room for the braid between them."""
    out = []
    for s in (-1, 1):
        out += [place(box((13, 25, 9), r=6), at=(s * 19, 868, -42), rx=14, ry=-18 * s), place(box((13, 20, 9), r=6), at=(s * 19, 816, -50), rx=-4, ry=-14 * s)]
    return union(*out, k=1)


def neck():
    return union(cone((0, 860, -12), (0, 740, -18), 27, 40), cone((0, 800, -18), (0, 740, -26), 34, 52), k=20)


def shoulders():
    """A mantle of thick hide: a broad cushion on each shoulder, with a lower one before and behind it that meet in the middle."""
    out = [ellipsoid((104, 62, 48), (0, 730, -36))]
    for s in (-1, 1):
        out += [place(box((58, 60, 50), r=46), at=(s * 81, 751, -40), rz=-5 * s), ellipsoid((60, 40, 40), (s * 58, 722, 16)), place(ellipsoid((62, 48, 34), (0, 0, 0)), at=(s * 56, 708, -62), rz=14 * s)]
    f = union(*out, k=26)
    return bump(cut(f, lambda p: p[:, 1] - 672, k=4), lambda p: 1.5 * (noise(p * .02, 5) - .5))


# Wide over the shoulders, straight below, and drawn back towards the front hem.
ROBE_LINE = loft_y(flow([(40, 112, 62, -34), (150, 117, 90, -10), (290, 120, 107, 5), (430, 122, 109, 7), (520, 136, 111, 7), (595, 151, 112, 5), (645, 150, 107, 2), (670, 146, 98, -3), (692, 140, 84, -9), (714, 131, 71, -15), (745, 114, 55, -23)]), power=2.35)


# The creases as the sprites draw them: before the chest (x, y) and on its side (z, y).
FRONT = [[(0, 668), (50, 675), (100, 673), (150, 688)], [(96, 672), (124, 658), (146, 632)], [(92, 668), (110, 650), (120, 622)], [(112, 668), (134, 645)], [(40, 640), (47, 600), (45, 552), (30, 505)], [(50, 625), (58, 585), (54, 540)],
         [(126, 512), (112, 440), (104, 300)], [(118, 430), (112, 360), (110, 285)]]
SIDE = [[(-22, 682), (-34, 650), (-60, 612)], [(-30, 682), (-52, 655)], [(-66, 600), (-62, 525)], [(-30, 582), (-20, 505)]]


def drawn(u, v, lines, wide):
    """1 on the lines and 0 away from them; they thin out towards their ends."""
    out = np.zeros(len(u))
    for line in lines:
        n = len(line) - 1
        for i, (a, b) in enumerate(zip(line, line[1:])):
            a, b = A(a, float), A(b, float)
            t = np.clip(((u - a[0]) * (b - a)[0] + (v - a[1]) * (b - a)[1]) / ((b - a) @ (b - a)), 0, 1)
            u_ = (i + t) / n
            w = wide * (1 - .7 * u_)
            out = np.maximum(out, np.exp(-(np.hypot(u - a[0] - t * (b - a)[0], v - a[1] - t * (b - a)[1]) / w) ** 2) * (1 - .5 * u_) * smooth(-.12, .14, u_))
    return out


def creases(p, wide=5.0):
    front, x = smooth(30, 60, p[:, 2]), np.abs(p[:, 0])
    return np.maximum(drawn(x, p[:, 1], FRONT, wide) * front, drawn(p[:, 2], p[:, 1], SIDE, wide) * smooth(95, 112, x) * (1 - front))


def folds(p):
    """Broad soft folds that fall from the shoulders."""
    x, y, z = np.abs(p[:, 0]), p[:, 1], p[:, 2]
    s = x + .5 * (110 - z)
    return (.6 * np.sin(s * .055 + .9 * np.sin(s * .019) + .5 * np.sin(y * .007)) + .2 * np.sin(s * .13 + 2 + .5 * np.sin(y * .012))) * smooth(700, 480, y)


def seam(p):
    return np.exp(-(p[:, 0] / 12) ** 2) * smooth(30, 80, p[:, 2])


def top(p):
    """The upper edge: a point at the throat and a wave over each shoulder; behind it dips to the braid."""
    x, front = np.abs(p[:, 0]), smooth(-40, 30, p[:, 2])
    return p[:, 1] - front * (698 + 38 * np.exp(-(x / 34) ** 2)) - (1 - front) * (684 + 22 * smooth(10, 120, x))


def way_round(p):
    """0 at the front seam, 90 at the side, 180 at the middle of the back; the robe leans back towards its hem."""
    low = smooth(260, 50, p[:, 1])
    return np.degrees(np.arctan2(np.maximum(np.abs(p[:, 0]), .01) / 119, (p[:, 2] - 4 + 38 * low) / (108 - 40 * low)))


HEM = flow([(0, 58), (6, 62), (16, 77), (30, 104), (54, 146), (72, 174), (90, 178), (112, 170), (140, 148), (165, 129), (180, 126)], 60)


def hem(p):
    return np.interp(way_round(p), *zip(*HEM)) - p[:, 1]


def even(f, e=2.0):
    """The same edge, with values that are true distances near it."""
    def g(p):
        d = np.stack([f(p + e * a) - f(p - e * a) for a in np.eye(3, dtype=p.dtype)], axis=1) / (2 * e)
        return f(p) / np.maximum(np.linalg.norm(d, axis=1), .7)
    return g


def robe():
    """The left half, thin at its edge, with a pointed opening for the eye."""
    outer = bump(ROBE_LINE, lambda p: 5 * folds(p) - 5 * seam(p) - 2.6 * creases(p, 7) - .5 * np.maximum(-p[:, 0], 0))
    lens = lambda y: 40 * np.clip(1 - ((y - 578) / np.where(y > 578, 84, 76)) ** 2, 0, 1) ** 1.4
    side = even(lambda p: np.where(p[:, 2] > 0, lens(p[:, 1]) - 1, -7) - p[:, 0])
    upper, lower = even(top), even(hem)
    f = cut(both(outer, side, upper, lower), lambda p: ROBE_LINE(p) + 13 + 5 * seam(p))
    f.haste = 2
    return f


def robe_bones(p):
    """Held at the middle of the back; at the throat too, from where the front falls aside like a curtain."""
    round_ = way_round(p)
    front, back = round_ < 48, round_ > 102
    held = 1 - smooth(29, 1, round_) * np.clip((p[:, 1] - 490) / 235, 0, 1) ** .9
    low = front & (p[:, 1] < 490)  # the tip of the front can be lifted
    return (["FoldL" if d else "Body" if f or b else "SideL" for f, b, d in zip(front, back, low)], ["HemL" if d else "SideL" if b else "FoldL" for b, d in zip(back, low)],
            np.where(low, np.clip(1 - round_ / 50, 0, 1) * smooth(480, 80, p[:, 1]), np.where(front, held, np.where(back, smooth(174, 102, round_), smooth(102, 48, round_)))))


def gem():
    return ellipsoid((28, 28, 25), GEM_AT)


def bezel():
    ring = place(torus(31, 5, axis=2), at=GEM_AT - [0, 0, 4])
    return union(ring, place(cyl(33, -16, 10, r=5), at=GEM_AT - [0, 0, 22]), k=3)


def works():
    """The machine in the robe: a knotted spine, side plates round the eye, a neck of rims and a ringed bowl."""
    r = np.random.RandomState(2)
    spine = [place(box((11, 9, 12), r=4), at=(x + r.uniform(-3, 3), y + r.uniform(-3, 3), 34 + r.uniform(-7, 9)), rz=r.uniform(-12, 12)) for y in range(636, 712, 17) for x in (-33, -11, 11, 33)]
    plates = [both(place(cyl(56, -22, 22, r=5), at=(0, 602, 40)), lambda p, s=s: 30 - s * p[:, 0]) for s in (-1, 1)]
    hub = place(cyl(38, -40, 28, r=5), at=(0, 584, 50))
    rims = [place(cyl(a, -5, 5, r=3), at=(0, y, 34), rx=90) for y, a in ((545, 30), (534, 40), (523, 34))]
    bowl = loft_y([(512, 50, 48, 34), (508, 63, 60, 34), (494, 65, 62, 34), (491, 58, 56, 34), (487, 58, 56, 34), (484, 63, 60, 34), (458, 49, 47, 34), (428, 28, 27, 34), (405, 11, 11, 34), (393, 4, 4, 34)])
    rods = [cone((s * 46, 520, 34), (s * 46, 640, 30), 6, 6) for s in (-1, 1)]
    return union(union(*spine, k=1), *plates, hub, *rims, bowl, *rods, k=2)


def backing():
    """The dark behind the eye."""
    return ellipsoid((41, 86, 9), (0, 582, 64))


def stem():
    return union(cone((0, 730, 0), (0, 560, 10), 34, 22), cone((0, 640, 10), (0, 640, 34), 26, 26), k=10)


def pendant():
    return chain([(0, 394, 34), (0, 372, 34), (0, 350, 34), (0, 326, 34)], [4, 8, 7, 2], 6)


CORD = A([(0, 884, -44), (0, 868, -66), (0, 838, -92), (0, 800, -114), (0, 758, -127), (0, 700, -133), (0, 630, -135), (0, 560, -135)], float)


def beads(red):
    """A braid of beads: two of red glass, then one of bone."""
    far = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(CORD, axis=0), axis=1))])
    out = []
    for i, s in enumerate(np.arange(5, far[-1], 13.0)):
        if (i % 3 != 2) == red:
            at, on = (A([np.interp(s + d, far, CORD[:, k]) for k in range(3)]) for d in (0, 5))
            out.append(cone(at * 1.5 - on * .5, on * .5 + at * .5, 9.5 if red else 10.5, 9.5 if red else 10.5))
    return union(*out)


def plug():
    """The braid ends in a claw of three prongs."""
    prongs = [chain([(x * .6, 546, -135 + z * .6), (x * 1.15, 526, -135 + z * 1.15), (x, 508, -135 + z)], [8, 7, 3.5], 3) for x, z in ((-15, 0), (15, 0), (0, -15))]
    return union(ellipsoid((16, 15, 16), (0, 556, -135)), *prongs, k=3)


def cord_bones(p):
    return ["Braid"] * len(p), ["Tail"] * len(p), smooth(800, 700, p[:, 1])


def parts():
    return [
        Part(helmet(), STEEL, "Head", voxel=4, keep=.5),
        Part(throat(), STEEL, "Head", voxel=2.6, keep=.6),
        Part(nape(), STEEL, "Head", voxel=3.4, keep=.22),
        Part(neck(), DARK, "Body", voxel=6, keep=.2),
        Part(shoulders(), HORN, "Body", voxel=5, keep=.32),
        *sides(RIG, robe(), ROBE, robe_bones, voxel=4.5, keep=.42),
        Part(gem(), GEM, "Core", voxel=3, keep=.3),
        Part(bezel(), METAL, "Core", voxel=3, keep=.24),
        Part(works(), METAL, "Core", voxel=3.6, keep=.22),
        Part(backing(), DARK, "Core", voxel=4, keep=.24),
        Part(stem(), DARK, "Core", voxel=6, keep=.2),
        Part(pendant(), GEM, "Core", voxel=2.6, keep=.3),
        Part(beads(True), BEAD, cord_bones, voxel=3, keep=.14),
        Part(beads(False), HORN, cord_bones, voxel=3, keep=.14),
        Part(plug(), HORN, "Tail", voxel=2.6, keep=.22),
        *[Part(ellipsoid((r, r, r * .5), SHOT.at), m, lambda p: (["Shot"] * len(p), ["Turn"] * len(p), np.full(len(p), .5)), voxel=r / 11, keep=.3, scene=False)
          for r, m in ((36, GLOW), (66, HAZE))],
    ]


# ---- poses ----

def pose(open_=0.0, shot=0.0, sway=0.0, **moves):
    """open_: 0 shut, 1 spread wide like two wings. shot: how much the eye shines."""
    o = open_
    side, front = 71 * o ** 1.3, 72 * o ** 2  # how far the sides and the front have turned outwards
    w = rest(RIG, **{
        "SideL": (turn(2 * sway, side, 0), (8 * o, 0, 14 * o)), "SideR": (turn(2 * sway, -side, 0), (-8 * o, 0, 14 * o)),
        "FoldL": turn(3 * sway, front - side), "FoldR": turn(3 * sway, side - front),
        "HemL": (None, (0, 110 * o * o, 30 * o * o)), "HemR": (None, (0, 110 * o * o, 30 * o * o)),
        "Braid": turn(2.5 * sway), "Tail": turn(5 * sway), "Core": turn(-2 * sway), **moves})
    if shot > 0:
        r, at = w["Core"]
        kit.swell(w, "Shot", "Turn", at + r @ (A(SHOT.at) - RIG.joint["Core"]), (0, 0, 1), shot)
    else:
        kit.put_away(RIG, w, "Shot", "Turn")
    return w


def attack():
    """One pose a tick. Light gathers in the eye while the robe spreads; on the 12th tick it leaves as the bolt; an afterglow stays while the robe is wide."""
    out = []
    for t in range(25):
        wide = .78 * smooth(0, 6, t) * smooth(24, 18, t) + .22 * smooth(8, 12, t) * smooth(20, 16, t)  # half open, wide, half open
        light = smooth(2, 11, t) if t <= 12 else .62 * smooth(20, 16, t)
        out.append(pose(wide, light if light > .25 else 0, sway=-np.cos(t / 24 * 2 * np.pi) * (1 - wide)))
    return out


def dying(count=13):
    """The robe is torn open, the eye flares and the head is thrown back, while the whole body dissolves in static."""
    out = []
    for t in np.linspace(0, 1, count):
        jerk = np.sin(t * 9) * (1 - t)
        out.append(pose(smooth(0, .8, t), smooth(.2, .85, t) + .001 * (t > .2), sway=2 * jerk, Body=(turn(-8 * smooth(0, .8, t), 5 * jerk, 4 * jerk), (0, 20 * t, -18 * t)),
                        Head=turn(-20 * smooth(.1, .9, t), 10 * jerk), Tail=turn(-24 * t), Core=turn(10 * t, 0, 10 * jerk)))
    return out


def sequences():
    return {0: ("idle", [pose()]), 1: ("attacking", attack()), 2: ("dying", dying()), 3: ("moving", [pose(sway=1), pose(sway=-1)]), 7: ("being hit", [pose(.12, sway=-1, Head=turn(-12, 10))])}


# ---- skin ----

GREY = ramp("0a0a0a", "1e1e1e", "3c3c3c", "5a5a5a", "878787", "b4b4b4", "e1e1e1", "ffffff")
BONE = ramp("14140f", "29271e", "3d3b2d", "66624b", "8e8969", "b7b087", "dad5b4", "f4f1df")
RED = ramp("130300", "390900", "5f0e00", "841400", "aa1a00", "d01f00", "f62500", "ff7a5c")
VIOLET = ramp("0c0008", "250017", "3e0026", "570036", "7c004d", "95005c", "a10064", "e070b4")
GREEN = ramp("001400", "003b00", "006200", "009d00", "00d800", "00ff00", "a0ffa0", "ffffff")
YELLOW = ramp("141202", "3b3505", "625908", "9d8e0e", "d8c313", "ffe716", "fff6a0", "ffffff")


def steel(p, n, ao, edge):
    v = .70 + .22 * n[:, 1] + .12 * n[:, 2] + (.16 - .7 * (1 - smooth(.05, .5, ribs(p)))) * (p[:, 1] < 822) * (p[:, 2] > 2) + .08 * (noise(p * .3, 3) - .5) + .12 * (noise(p * .06, 2) - .5)
    return np.clip(v + .25 * np.clip(edge - .5, 0, 1), .04, 1) * (.06 + .94 * ao ** 1.8)


def plain(p, n, ao, edge):
    """Bare metal, bright on its edges."""
    v = .66 + .28 * n[:, 1] + .16 * n[:, 2] + .10 * (noise(p * .05, 2) - .5) + .5 * np.clip(edge - .45, 0, 1)
    return np.clip(v, .04, 1) * (.05 + .95 * ao ** 1.6)


def cloth(p, n, ao, edge):
    """Bright on the ridges of the folds, dark in between and nearly black inside."""
    outside = np.maximum(smooth(-10, -4, ROBE_LINE(p)), smooth(590, 640, p[:, 1]) * smooth(50, 34, way_round(p)))  # the front turns inside out when it falls aside
    v = .55 + .16 * np.clip(folds(p), -1.4, 1.4) - .5 * seam(p) * (p[:, 2] > 40) - .42 * creases(p) + .05 * n[:, 1] + .10 * (noise(p * [.012, .005, .012], 1) - .5) + .04 * (noise(p * .3, 3) - .5)
    lining = .07 + .06 * smooth(560, 140, p[:, 1])
    return np.clip(lining + (v - lining) * outside, .04, .9) * (.12 + .88 * ao ** 1.4)


def mantle(p, n, ao, edge):
    v = .40 + .20 * n[:, 1] + .08 * n[:, 2] + .10 * (noise(p * .02, 4) - .5) + .04 * (noise(p * .14, 7) - .5)
    beads_ = (p[:, 2] < -100) | (p[:, 1] > 828)
    return np.where(beads_, .82 * (.3 + .7 * ao), np.clip(v, .03, .8) * (.08 + .92 * ao ** 1.7))


def deep(p, n, ao, edge):
    """Green glass, brightest above its middle and dark at the rim."""
    q = (p - GEM_AT) / 28
    d = np.where(p[:, 1] > 450, np.hypot(q[:, 0] - .2, q[:, 1] - .3), .6)
    return np.clip(.10 + .50 * smooth(1.1, 0, d) + .08 * (noise(p * .09, 2) - .5), 0, 1)


MATERIALS = [
    Material([GREY] * 2, steel, gloss=.55, relief=.2, grain=.4),
    Material([RED, VIOLET], cloth, gloss=.14, relief=.12, grain=.12),
    Material([GREEN, YELLOW], deep, glow=.05, gloss=.8, relief=0),
    Material([BONE] * 2, mantle, gloss=.3, relief=.06, grain=.25),
    Material([GREY] * 2, kit.level(kit.metal, 0, .14), gloss=.3, relief=.4),
    Material([GREY] * 2, plain, gloss=.6, relief=.15),
    Material([RED, VIOLET], kit.level(kit.eye, .3, .85), gloss=.6, relief=.1),
    Material([GREEN, YELLOW], kit.level(kit.bright, .55, .66), glow=1, gloss=kit.GLASS, relief=0),
    Material([GREEN, YELLOW], kit.level(kit.bright, 0, .30), glow=1, gloss=kit.GLASS, relief=0),
]

if __name__ == "__main__":
    Creature("compiler", "The first game's S'pht compiler", 16, RIG, parts, sequences(), MATERIALS, first=True, stays="Its bolt, trail and burst (4 to 6) are bolt.mml.", detail=1.2,
             flash=(SHOT, (0, 1.1, .12), 165)).main()
