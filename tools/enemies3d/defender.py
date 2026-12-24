"""The S'pht'Kr defender, modelled after its sprites (Shapes collection 10)."""
import numpy as np
from scipy.interpolate import PchipInterpolator

import kit
from kit import A, Burst, Creature, Material, rest, smooth, tube
from rig import Part, Skeleton, noise, turn, unit
from sdf import both, bump, cut, ellipsoid, union

HIDE, GLASS, EYE, SPARK, STORM, FIRE = range(6)

# ---- bones ----

HEAD_AT, EYE_AT = A([-82, 628, 48.0]), A([352, 425, 262.0])
MUZZLE = Burst("Spark", 18, EYE_AT + [0, 0, 40], fold=(0, 0, 1), forward=-.7)
# Films of light that close around the defender when it is hit or dies: radius,
# height of their middle.
FILMS = {"Storm": (468, 469), "Fire": (458, 469), "Embers": (420, 455), "Last": (315, 525)}
RIG = Skeleton({"Body": (None, (60, 520, -100)), "Head": ("Body", tuple(HEAD_AT)), "Tail": ("Body", (92, 400, -125)), "Tip": ("Tail", (92, 90, -20)),
                "Arm": ("Body", (215, 560, -60)), "Claw": ("Body", (-160, 430, -90))}
               | {name: (None, (0, y, 0)) for name, (r, y) in FILMS.items()} | MUZZLE.bones("Arm"))

# ---- shapes ----


def supple(f, deep=5.0):
    """Smooth hide with a few soft dents."""
    return bump(f, lambda p: deep * 2 * (noise(p * .011, 4) - .5))


def collar():
    """The cup that holds the head: high on the left, open to the right."""
    def rim(p):
        x, y, z = p.T
        left = 150 - 1.05 * np.maximum(y - 655, 0)
        right = 150 - 1.2 * (y - 467)
        t = smooth(-190, 60, x)
        return (left * t + right * (1 - t) - z) * .65
    return cut(ellipsoid((215, 215, 215), HEAD_AT), ellipsoid((196, 196, 196), HEAD_AT), rim, lambda p: 752 - p[:, 1], k=12)


def body():
    mass = union(ellipsoid((262, 185, 138), (-8, 572, -82)), ellipsoid((128, 130, 115), (80, 478, -98)), k=50)
    mass = cut(mass, ellipsoid((196, 196, 196), HEAD_AT), k=10)
    ridge = tube([(104, 530, 140), (134, 655, 104), (180, 726, 15), (206, 700, -85), (180, 615, -150)], [40, 48, 50, 48, 34])
    shoulder = ellipsoid((92, 84, 105), (222, 578, -25))
    return supple(union(union(mass, collar(), k=18), ridge, shoulder, k=30))


# The tail, from the hip to the blade's tip: forward, height, half thickness, half width.
TAIL = A([(-118, 480, 88, 128), (-122, 385, 80, 88), (-119, 290, 74, 68), (-97, 200, 68, 74), (-35, 108, 58, 90), (55, 50, 42, 101),
          (150, 28, 34, 99), (240, 23, 28, 90), (325, 25, 22, 70), (385, 68, 12, 36), (437, 130, 3, 3)], float)


def tail(first, last):
    """That part of the tail. From below the hip on it is hollowed towards the front."""
    knots = np.arange(first, last)
    fine = np.linspace(first, last - 1, 8 * (last - first - 1) + 1)
    line = PchipInterpolator(knots, TAIL[knots])(fine)

    def f(p):
        q = np.stack([p[:, 2], p[:, 1]], 1)
        best, thick, wide, off, along = (np.full(len(p), v, float) for v in (np.inf, 1, 1, 0, 0))
        for i, (a, b) in enumerate(zip(line, line[1:])):
            way = b[:2] - a[:2]
            t = np.clip((q - a[:2]) @ way / (way @ way), 0, 1)
            rest_ = q - a[:2] - t[:, None] * way
            d = np.linalg.norm(rest_, axis=1)
            near = d < best
            side = np.sign(way[0] * rest_[:, 1] - way[1] * rest_[:, 0])  # above the blade, before the tail
            best[near], off[near] = d[near], (d * side)[near]
            thick[near], wide[near] = (a[2] + t * (b[2] - a[2]))[near], (a[3] + t * (b[3] - a[3]))[near]
            along[near] = (fine[i] + t * (fine[i + 1] - fine[i]))[near]
        x = (p[:, 0] - 92) / wide
        hollow = .75 * thick * smooth(2.4, 4, along) * np.clip(1 - x * x, 0, 1)
        off = off + np.where(off > 0, hollow, 0)
        return (np.sqrt((off / thick) ** 2 + x ** 2) - 1) * np.minimum(thick, wide) * .7
    return f


def arm():
    """Bent forward at the elbow, with an eye where a hand would be. The eye
    parts the end into two lips."""
    limb = tube([(215, 575, -50), (318, 498, -72), (366, 425, -30), (366, 412, 90), (358, 416, 190), (352, 424, 235)], [92, 92, 97, 94, 88, 76])
    return supple(cut(limb, ellipsoid((105, 53, 78), EYE_AT + [0, 0, 14]), k=7))


def slab(outline, x, thick):
    """A flat lobe: its outline from the side (forward, height), rounded across."""
    outline = A(outline, float)
    a, b = outline, np.roll(outline, -1, axis=0)

    def f(p):
        q = np.stack([p[:, 2], p[:, 1]], 1)
        away, inside = np.full(len(q), np.inf), np.zeros(len(q), bool)
        for one, two in zip(a, b):
            way = two - one
            t = np.clip((q - one) @ way / (way @ way), 0, 1)
            away = np.minimum(away, np.linalg.norm(q - one - t[:, None] * way, axis=1))
            crosses = (one[1] > q[:, 1]) != (two[1] > q[:, 1])
            inside ^= crosses & (q[:, 0] < (two[0] - one[0]) * (q[:, 1] - one[1]) / (two[1] - one[1] + 1e-9) + one[0])
        deep = np.where(inside, away, 0)
        room = thick * np.sqrt(np.clip(1 - (1 - np.clip(deep / thick, 0, 1)) ** 2, 0, 1))
        return np.where(inside, np.abs(p[:, 0] - x) - room, np.hypot(away, np.maximum(np.abs(p[:, 0] - x), 0))) * .6
    return f


def claw():
    """Two prongs that point forward, the outer one a broad fin."""
    outer = slab([(-150, 500), (60, 488), (180, 474), (250, 452), (224, 402), (165, 362), (60, 345), (-60, 345), (-150, 375)], -298, 60)
    inner = tube([(-120, 400, -110), (-95, 338, -20), (-94, 322, 70), (-104, 340, 158)], [80, 58, 44, 6])
    root = ellipsoid((120, 95, 90), (-205, 430, -100))
    return supple(union(union(root, outer, k=26), inner, k=20), 3)


def film(name, seed, share, coarse):
    """A torn film around a ball, its holes drawn out from pole to pole."""
    radius, y = FILMS[name]
    skin = ellipsoid((radius,) * 3, (0, y, 0))

    def holes(p):
        q = globe(p, y)
        return (noise(q * coarse, seed) + .22 * (noise(q * coarse * 3.5, seed + 1) - .5) - share) * 260
    return both(lambda p: np.abs(skin(p)) - 10, holes)


def globe(p, y):
    """Places on a ball, squeezed from pole to pole so that noise runs along its meridians."""
    q = unit_rows(p - [0, y, 0])
    round_ = np.maximum(np.hypot(q[:, 0], q[:, 2]), .32)
    return np.stack([q[:, 0] / round_, np.arcsin(np.clip(q[:, 1], -1, 1)) * .55, q[:, 2] / round_], 1)


def unit_rows(v):
    return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-9)


def parts():
    return [
        Part(body(), HIDE, "Body", voxel=6.5, keep=.24),
        Part(ellipsoid((191, 191, 191), HEAD_AT), GLASS, "Head", voxel=8, keep=.5),
        Part(tail(0, 6), HIDE, kit.fold("Body", "Tail", (0, -1, 0), -470, -380), voxel=6, keep=.24),
        Part(tail(4, 11), HIDE, kit.fold("Tail", "Tip", (0, 0, 1), -90, 0), voxel=4.5, keep=.22),
        Part(arm(), HIDE, "Arm", voxel=6, keep=.24),
        Part(claw(), HIDE, "Claw", voxel=6, keep=.24),
        Part(ellipsoid((82, 47, 62), EYE_AT), EYE, "Arm", voxel=4.5, keep=.4),
        *MUZZLE.parts(SPARK, 62, 7, voxel=4, keep=.12),
        Part(film("Storm", 9, .565, 1.7), STORM, "Storm", voxel=11, keep=.12, scene=False),
        Part(film("Fire", 21, .56, 1.6), FIRE, "Fire", voxel=11, keep=.10, scene=False),
        Part(film("Embers", 33, .50, 2.0), FIRE, "Embers", voxel=11, keep=.10, scene=False),
        Part(film("Last", 45, .44, 2.2), FIRE, "Last", voxel=9, keep=.10, scene=False),
    ]


# ---- poses ----

def pose(flash=0.0, gone=False, films=None, **moves):
    """films: how each film that shows is turned."""
    w = rest(RIG, **moves)
    MUZZLE.place(RIG, w, flash, 0)
    for name in FILMS:
        if name in (films or {}):
            w[name] = (turn(*films[name]), RIG.joint[name])
        else:
            kit.put_away(RIG, w, name)
    if gone:
        kit.put_away(RIG, w, "Body")
    return w


SPINS = [(0, 0), (25, 80), (-35, 200), (50, 290), (15, 140), (40, 20)]


def sequences():
    whole = pose()
    writhe = [dict(Tail=turn(-10, 0, 8), Claw=turn(0, 10, -14)), dict(Tail=turn(-4, 0, -10), Arm=turn(-8, 8)), dict(Tail=turn(-6), Claw=turn(10, 0, 12), Arm=turn(10))]
    dying = [pose(films={"Storm": SPINS[0]}, **writhe[0]),
             pose(films={"Storm": SPINS[1], "Embers": SPINS[0]}, Tail=turn(-12), Tip=turn(-14), Arm=turn(16)),
             pose(films={"Storm": SPINS[2], "Fire": SPINS[0]}, Tail=turn(-20), Tip=turn(-20), Arm=turn(24), Claw=turn(20)),
             pose(films={"Fire": SPINS[1], "Embers": SPINS[3]}, gone=True), pose(films={"Embers": SPINS[4]}, gone=True), pose(films={"Last": SPINS[5]}, gone=True)]
    return {0: ("moving", [whole]), 2: ("firing", [whole, pose(1, Arm=turn(-3))]),
            3: ("being hit", [pose(films={"Storm": SPINS[i]}, **writhe[i]) for i in range(3)]), 6: ("dying", dying), 8: ("teleporting", [whole, whole])}


# ---- skin ----

def hide(p, n, ao, edge):
    """Dark, wet skin: lighter above, with pale veins on the back and fine glints."""
    x, y, z = p.T
    v = .30 + .20 * smooth(-.3, .8, n[:, 1]) + .14 * (noise(p * .02, 1) - .5) + .10 * (noise(p * .09, 2) - .5)
    vein = np.abs(noise(p * .012, 5) - .5) + .35 * np.abs(noise(p * .03, 6) - .5)
    v = v + .55 * smooth(.075, .0, vein) * smooth(-60, -130, z) * smooth(330, 420, y)
    v = v + .30 * smooth(.80, .88, noise(p * .10, 8)) * smooth(0, .6, n[:, 1])
    blade = smooth(270, 235, y) * smooth(-.1, .5, n[:, 1] + n[:, 2]) * (x > 0)
    v = v + .16 * blade + .30 * np.clip(edge - .45, 0, 1)
    return .82 * np.clip(v, 0, 1) ** 1.2 * (.38 + .62 * smooth(-.7, .3, n[:, 1])) * (.06 + .94 * ao ** 1.5)


def glass(p, n, ao, edge):
    """A dark ball, with a soft glare above and something murky in its lower half."""
    q = unit_rows(p - HEAD_AT)
    glare = np.clip(q @ unit([.03, .62, .60]), 0, 1)
    murk = np.clip(noise(q * 3.2, 3) - .5, 0, 1) * smooth(.15, -.35, q[:, 1]) * (q[:, 2] > 0)
    v = .05 + .10 * smooth(-.2, .7, q[:, 1]) + .24 * glare ** 7 + .42 * glare ** 28 + .55 * murk
    return np.clip(v, 0, 1)


def pupil(p, n, ao, edge):
    """Dark green below, brighter upwards, with a pale glint on top."""
    up = (p[:, 1] - EYE_AT[1]) / 47
    return .28 + .26 * smooth(-1, 1, up)


def lightning(p, n, ao, edge):
    """White forks with dark edges over blue and pale sheets."""
    q = globe(p, FILMS["Storm"][1])
    fork = np.abs(noise(q * 2.1, 61) - .5) + .10 * np.abs(noise(q * 6, 62) - .5)
    sheet = noise(q * 1.7, 63) + .20 * (noise(q * 6, 64) - .5)
    v = np.where(sheet > .60, .84, np.where(sheet > .54, .66, .22 + .34 * smooth(.30, .50, sheet)))
    v = np.where(sheet < .60, v * (.2 + .8 * smooth(.03, .10, fork)), v)
    return np.maximum(v, smooth(.055, .022, fork))


def blaze(p, n, ao, edge):
    q = globe(p, 480) * 1.5
    v = noise(q, 71) + .35 * (noise(q * 2.7, 72) - .5) + .2 * (noise(q * 7, 73) - .5)
    return .12 + .72 * smooth(.38, .80, v)


LIGHTNING = [(0, 0, 0), (4, 0, 70), (8, 0, 170), (10, 0, 245), (90, 95, 240), (163, 172, 238), (235, 236, 242), (255, 255, 255)]

MATERIALS = [
    Material(2, hide, gloss=.45, relief=.6),
    Material(1, glass, gloss=.8, relief=0),
    Material(3, pupil, glow=.12, gloss=.9),
    Material(3, kit.level(kit.bright, 0, .95), glow=1.0, gloss=.1),
    Material([LIGHTNING] * 8, lightning, glow=.75, gloss=.1, relief=0),
    Material(0, blaze, glow=.7, gloss=.1, relief=0),
]

if __name__ == "__main__":
    Creature("defender", "The S'pht'Kr defender", 10, RIG, parts, sequences(), MATERIALS, stays="Its shot (4), its burst (5) and the sparks (7) stay sprites.", detail=1.0,
             flash=(MUZZLE, (.12, 1.8, .22), 520)).main()
