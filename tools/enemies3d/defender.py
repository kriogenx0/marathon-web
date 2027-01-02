"""The S'pht'Kr defender, modelled after its sprites (Shapes collection 10)."""
import numpy as np
from scipy.interpolate import PchipInterpolator

import falls
import kit
from kit import A, Creature, Glow, Material, rest, smooth, tube
from rig import Part, Skeleton, noise, turn, unit
from sdf import bump, both, bump, cut, ellipsoid, union

HIDE, GLASS, EYE, SPARK, STORM, FIRE, FACE, NOSE, SPECK, SPRAY, HAZE = range(11)

# ---- bones ----

HEAD_AT, EYE_AT = A([-82, 628, 48.0]), A([352, 425, 262.0])
SHOT = Glow("Shot", EYE_AT + [0, 0, 45])
# Films of light that close around the defender when it is hit or dies: radius,
# height of their middle. Each has two bones, see pose().
FILMS = {"Storm": (468, 469), "Sheet": (454, 469), "Fire": (440, 469), "Embers": (420, 455), "Last": (315, 525)}
RIG = Skeleton({"Body": (None, (60, 520, -100)), "Head": ("Body", tuple(HEAD_AT)), "Tail": ("Body", (92, 400, -125)), "Tip": ("Tail", (92, 90, -20)),
                "Arm": ("Body", (215, 560, -60)), "Claw": ("Body", (-160, 430, -90))}
               | {name + half: (None, (0, y, 0)) for name, (r, y) in FILMS.items() for half in ("", "2")} | SHOT.bones() | {"Shot2": (None, SHOT.at)})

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


def on_face(x, y, out=.80):
    """A place on the face: right and up as seen from the front, in shares of the ball."""
    return HEAD_AT + 191 * A([x, y, np.sqrt(max(out * out - x * x - y * y, 0))])


# Where the sprites show an eye on each side, far round the head.
SOCKETS = [HEAD_AT + 191 * A([side * .74, -.17, .22]) for side in (-1, 1)]


def face():
    """What looks out of the glass: a heavy brow, round cheeks and an open mouth."""
    skull = ellipsoid((158, 158, 156), HEAD_AT + [0, 0, -6])
    skull = cut(skull, *[ellipsoid((30, 17, 20), on_face(x, -.25, .84)) for x in (-.33, .40)], k=10)
    brows = [tube([on_face(s * .10 + .05, -.02, .81), on_face(s * .34 + .03, -.07, .815), on_face(s * .60, -.12, .82)], [10, 15, 8]) for s in (-1, 1)]
    cheeks = [ellipsoid((49, 46, 40), on_face(-.37, -.50, .76)), ellipsoid((32, 32, 30), on_face(.47, -.50, .78))]
    skull = union(union(skull, *brows, k=26), *cheeks, k=16)
    mouth = tube([on_face(.05, -.58, .80), on_face(.20, -.60, .80), on_face(.34, -.70, .82)], [22, 31, 22])
    skull = cut(skull, mouth, *[ellipsoid((30, 27, 36), s) for s in SOCKETS], k=9)
    return union(skull, ellipsoid((15, 17, 17), on_face(.15, -.68, .74)), *[ellipsoid((17, 14, 17), HEAD_AT + (s - HEAD_AT) * .88) for s in SOCKETS], k=3)


BURNING = "Fire", "Embers", "Last"


def film(name, seed, share, coarse):
    """A torn film around a ball, its holes drawn out from pole to pole."""
    radius, y = FILMS[name]
    skin = ellipsoid((radius,) * 3, (0, y, 0))
    if name in BURNING:  # the shader tears these, see kit.CLOUD
        return bump(skin, lambda p: 30 * (noise(p * .012, seed) - .5) + 14 * (noise(p * .03, seed + 1) - .5))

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
        Part(face(), FACE, "Head", voxel=5.5, keep=.17),
        Part(tube([on_face(.05, .26, .795), on_face(.05, .04, .795), on_face(.05, -.20, .785)], [9, 14, 19]), NOSE, "Head", voxel=5, keep=.25),
        *[Part(ellipsoid((5, 5, 5), on_face(x, y, .885)), SPECK, "Head", voxel=3, keep=.3) for x, y in ((-.05, -.03), (.15, -.03))],
        Part(tail(0, 6), HIDE, kit.fold("Body", "Tail", (0, -1, 0), -470, -380), voxel=6, keep=.24),
        Part(tail(4, 11), HIDE, kit.fold("Tail", "Tip", (0, 0, 1), -90, 0), voxel=4.5, keep=.22),
        Part(arm(), HIDE, "Arm", voxel=6, keep=.24),
        Part(claw(), HIDE, "Claw", voxel=6, keep=.24),
        Part(ellipsoid((82, 47, 62), EYE_AT), EYE, "Arm", voxel=4.5, keep=.4),
        *[Part(film(name, seed, share, coarse), m, lambda p, name=name: ([name] * len(p), [name + "2"] * len(p), np.full(len(p), .5)), voxel=11, keep=.11, scene=False)
          for name, m, seed, share, coarse in (("Storm", STORM, 9, .565, 1.7), ("Sheet", STORM, 14, .60, 1.9), ("Fire", FIRE, 21, .56, 1.6),
                                               ("Embers", FIRE, 33, .50, 2.0), ("Last", FIRE, 45, .44, 2.2))],
        Part(ellipsoid((191, 191, 191), HEAD_AT), GLASS, "Head", voxel=12, keep=.4, scene=False),
        *[Part(ellipsoid((size, size, size), SHOT.at), m, lambda p: (["Shot"] * len(p), ["Shot2"] * len(p), np.full(len(p), .5)), voxel=size / 11, keep=.3, scene=False)
          for size, m in ((62, SPARK), (118, HAZE), (105, SPRAY), (150, SPRAY))],
    ]


# ---- poses ----

def pose(flash=0.0, gone=False, films=None, **moves):
    """films: how each film that shows is turned, and how wide it is open: 0 to 1.
    Bones can't scale, so the film's corners lie halfway between two bones, and
    turning those apart draws it in towards its poles."""
    w = rest(RIG, **moves)
    if flash > 0:
        at, to = w["Arm"]
        kit.swell(w, "Shot", "Shot2", to + at @ (A(SHOT.at) - RIG.joint["Arm"]), (0, 0, 1), flash)
    else:
        kit.put_away(RIG, w, "Shot", "Shot2")
    for name in FILMS:
        if name in (films or {}):
            nod, yaw, wide = films[name]
            half = np.degrees(np.arccos(np.clip(wide, 0, 1)))
            for bone, way in ((name, -half), (name + "2", half)):
                w[bone] = (turn(nod) @ turn(yaw=yaw + way), RIG.joint[bone])
        else:
            kit.put_away(RIG, w, name, name + "2")
    if gone:
        kit.put_away(RIG, w, "Body")
    return w


def struck(t, much=1.0):
    """How it writhes at a tick."""
    a = t * 1.1
    return dict(Tail=turn(-8 * much + 7 * np.sin(a) * much, 0, 10 * np.sin(a + 2) * much), Tip=turn(-9 * much * np.sin(a + 1)),
                Arm=turn(5 * np.sin(a + .6) * much, (4 * np.sin(a) - 24) * much), Claw=turn(5 * np.sin(a + 4) * much, 5 * np.cos(a) * much, 6 * np.sin(a + 3) * much))


def storm(t):
    """The shield's two layers at a tick, turning against each other."""
    return {"Storm": (12 + 3 * t, 16 * t, smooth(-3, 1.5, t)), "Sheet": (-25 - 2 * t, 150 - 21 * t, smooth(-1.5, 3, t))}


def being_hit():
    """The shield springs up around it, crackles and closes: a pose for each tick."""
    out = []
    for t in range(10):
        shut = smooth(11, 8, t)
        out.append(pose(films={name: (nod, yaw, wide * shut) for name, (nod, yaw, wide) in storm(t).items() if wide * shut > .1}, **struck(t, shut)))
    return out


def dying():
    """The same shield, but fire spreads under it, eats what is inside and burns out."""
    out = []
    for t in range(25):
        films = {name: at for name, at in storm(t).items() if t < 13 and at[2] > .1}
        if 4 <= t < 17:
            films["Fire"] = (20 + 2 * t, 9 * t, smooth(2.5, 8, t))
        if 12 <= t < 22:
            films["Embers"] = (40 - 2 * t, 200 - 11 * t, smooth(10, 14, t))
        if t >= 19:
            films["Last"] = (30 + 2 * t, 14 * t, smooth(27, 21, t))
        out.append(pose(films=films, gone=t >= 9, **struck(t, 1 + .06 * t)))
    return out


def others(mesh):
    """It may also fall apart leaning another way."""
    return {6: falls.in_the_air(RIG, dying(), 420)}


def sequences():
    whole = pose()
    return {0: ("moving", [whole]), 2: ("firing", [pose(shine, Arm=turn(-4 * shine)) for shine in (0, .3, .6, 1, .9, .6, 0)]),
            3: ("being hit", being_hit()), 6: ("dying", dying()), 8: ("teleporting", [whole, whole])}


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
    return np.full(len(p), .24)


def flesh(p, n, ao, edge):
    """Murky and mottled, lost in the dark at the back and in the hollows."""
    q = (p - HEAD_AT) / 191
    v = .40 + .22 * (noise(p * .028, 41) - .5) + .2 * (noise(p * .08, 42) - .5) + .35 * np.clip(edge - .35, 0, 1)
    v = v + .4 * smooth(.27, .08, np.linalg.norm(q[:, :2] - [-.37, -.50], axis=1)) + .3 * smooth(.20, .06, np.linalg.norm(q[:, :2] - [.47, -.50], axis=1))
    v = v + .25 * smooth(.10, .03, np.abs(q[:, 1] + .02 + .16 * np.abs(q[:, 0]))) * smooth(.62, .40, np.abs(q[:, 0])) - .2 * smooth(.09, .03, np.abs(q[:, 1] + .27)) * smooth(.75, .5, np.abs(q[:, 0]))
    v = v * (1 - .85 * smooth(.20, .09, np.linalg.norm((q[:, :2] - [.17, -.62]) * [.75, 1.25], axis=1)) * smooth(.80, .76, np.linalg.norm(q, axis=1)))
    return np.clip(v, .03, 1) * (.12 + .88 * ao ** 1.7) * smooth(-.35, .25, q[:, 2])


def nose(p, n, ao, edge):
    """Pale at the bridge, brown below."""
    return .14 + .36 * smooth(-.12, .16, (p[:, 1] - HEAD_AT[1]) / 191) * (.4 + .6 * ao)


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


def spray(p, n, ao, edge):
    """Sparks, and nothing between them."""
    q = p - A(SHOT.at)
    size = np.linalg.norm(q, axis=1, keepdims=True)
    return .95 * smooth(.63, .70, noise(q / size * 17 + size * .1, 5))


MATERIALS = [
    Material(2, hide, gloss=.45, relief=.6),
    Material(1, glass, gloss=kit.GLASS, relief=0),
    Material(3, pupil, glow=.12, gloss=.9),
    Material(3, kit.level(kit.bright, 0, .95), glow=1, gloss=kit.GLASS, relief=0),
    Material([LIGHTNING] * 8, lightning, glow=.75, gloss=.1, relief=0),
    Material(0, blaze, glow=1, gloss=kit.CLOUD),
    Material((1, 4), flesh, glow=.1, gloss=.3),
    Material(5, nose, glow=.1, gloss=.3),
    Material(6, glass, glow=.8, gloss=.3),
    Material(3, spray, glow=1, gloss=kit.GLASS, relief=0),
    Material(3, kit.level(kit.bright, 0, .27), glow=1, gloss=kit.GLASS, relief=0),
]

if __name__ == "__main__":
    Creature("defender", "The S'pht'Kr defender", 10, RIG, parts, sequences(), MATERIALS, others=others, stays="Its shot (4), its burst (5) and the sparks (7) stay sprites.", detail=1.0,
             flash=(SHOT, (.12, 1.8, .22), 520)).main()
