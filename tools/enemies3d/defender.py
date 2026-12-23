"""The S'pht'Kr defender, modelled after its sprites (Shapes collection 10)."""
import numpy as np

import kit
from kit import A, Burst, Creature, Material, chain, rest
from rig import Part, Skeleton, noise, turn, unit
from sdf import both, box, bump, cone, cut, ellipsoid, place, union

HIDE, GLASS, EYE, SPARK, BOLT, HAZE, FIRE = range(7)

# ---- bones ----

HEAD_AT, EYE_AT = A([-80, 632, 60.0]), A([352, 425, 285.0])
MUZZLE = Burst("Spark", 16, EYE_AT, fold=(0, 0, 1), forward=-.7)
RIG = Skeleton({"Body": (None, (60, 520, -100)), "Head": ("Body", tuple(HEAD_AT)), "Tail": ("Body", (95, 400, -170)), "Tip": ("Tail", (95, 90, -60)),
                "Arm": ("Body", (170, 570, -50)), "Claw": ("Body", (-110, 520, -20)), "Storm": (None, (0, 460, 0)), "Fire": (None, (0, 460, 0))}
               | MUZZLE.bones("Arm"))

# ---- shapes ----


def creased(f, deep=9.0):
    """Leathery folds."""
    return bump(f, lambda p: deep * (np.abs(noise(p * .011, 4) - .5) * 4 - .8) + 3 * (noise(p * .05, 5) - .5))


def body():
    hood = cut(ellipsoid((215, 205, 200), (-50, 625, 0)), ellipsoid((186, 186, 186), HEAD_AT), lambda p: 60 - p[:, 2] - .35 * (p[:, 1] - 620), k=16)
    mass = union(ellipsoid((180, 150, 120), (70, 580, -110)), ellipsoid((95, 90, 95), (185, 650, -60)), ellipsoid((130, 150, 100), (95, 450, -150)), k=60)
    ridge = chain([(20, 770, -10), (120, 750, -10), (195, 690, 20)], [40, 46, 36], 20)
    return creased(union(hood, mass, ridge, k=30))


def tail():
    line = [(95, 470, -165), (95, 330, -190), (95, 200, -155), (95, 110, -80)]
    return creased(chain(line, [92, 80, 72, 62], 40), 6)


def tip():
    """A curled blade, hollow in front."""
    t = np.linspace(0, 1, 8)
    path = np.stack([np.full(8, 95.0), 110 - 330 * t * (1 - t) * .9 + 25 * t ** 3, -80 + 510 * t], 1)

    def f(p):
        s = np.clip((p[:, 2] + 80) / 510, 0, 1)
        y = np.interp(p[:, 2], path[:, 2], path[:, 1])
        wide = np.interp(s, [0, .25, .5, .8, 1], [62, 92, 98, 52, 4])
        x = p[:, 0] - 95
        cup = 22 * (x / 98) ** 2
        thick = np.interp(s, [0, .3, 1], [52, 26, 5]) * np.sqrt(np.clip(1 - (x / wide) ** 2, .02, 1))
        return np.maximum(np.maximum(np.abs(x) - wide, np.abs(p[:, 1] - y - cup) - thick), np.maximum(-90 - p[:, 2], p[:, 2] - 430)) * .6
    return f


def arm():
    line = [(120, 600, -70), (235, 585, -40), (325, 480, 20), (350, 428, 130), (352, 425, 262)]
    socket = ellipsoid((82, 56, 60), EYE_AT + [0, 0, 6])
    return creased(cut(chain(line, [92, 98, 90, 88, 76], 40), socket, k=6), 7)


def claw():
    two = [chain([(-250, 440, 80), (-315, 424 + d, 130), (-335, 414 + 1.6 * d, 190)], [50, 40, 8], 12) for d in (18, -22)]
    small = chain([(-80, 480, -10), (-100, 400, 30), (-95, 362, 100), (-90, 350, 150)], [60, 46, 38, 8], 20)
    return creased(union(chain([(-60, 560, -50), (-170, 490, 10), (-260, 436, 80)], [95, 62, 54], 30), *two, small, k=18), 5)


def bolts():
    """Lightning around a ball."""
    r = np.random.RandomState(3)
    out = []
    for i in range(7):
        a, up = i * .9, 1.0
        line = []
        for k in range(9):
            up = 1 - k / 4
            a += r.uniform(-.55, .55)
            d = np.sqrt(max(1 - up * up, .01))
            line.append(A([np.cos(a) * d, up, np.sin(a) * d]) * 440 + [0, 462, 0])
        out.append(chain(line, list(r.uniform(8, 17, 9)), 3))
    return union(*out, k=4)


def patches(radius, seed, share, coarse):
    """A torn film around a ball."""
    skin = ellipsoid((radius,) * 3, (0, 462, 0))
    return both(lambda p: np.abs(skin(p)) - 5, lambda p: (share - noise(p * coarse, seed) - .25 * (noise(p * coarse * 3, seed + 1) - .5)) * 90)


def parts():
    return [
        Part(body(), HIDE, "Body", voxel=7, keep=.22),
        Part(ellipsoid((180, 180, 180), HEAD_AT), GLASS, "Head", voxel=9, keep=.3),
        Part(tail(), HIDE, kit.fold("Body", "Tail", (0, -1, 0), -470, -380), voxel=7, keep=.24),
        Part(tip(), HIDE, kit.fold("Tail", "Tip", (0, 0, 1), -90, 0), voxel=5, keep=.2),
        Part(arm(), HIDE, "Arm", voxel=6.4, keep=.22),
        Part(claw(), HIDE, "Claw", voxel=6, keep=.24),
        Part(ellipsoid((76, 50, 44), EYE_AT + [0, 0, -4]), EYE, "Arm", voxel=4.5, keep=.3),
        *MUZZLE.parts(SPARK, 190, 11, voxel=4, keep=.25),
        Part(bolts(), BOLT, "Storm", voxel=8, keep=.14, scene=False),
        Part(patches(426, 9, .56, .007), HAZE, "Storm", voxel=9, keep=.1, scene=False),
        Part(patches(415, 21, .54, .009), FIRE, "Fire", voxel=9, keep=.1, scene=False),
    ]


# ---- poses ----

def pose(flash=0.0, storm=None, fire=None, gone=False, **moves):
    w = rest(RIG, **moves)
    MUZZLE.place(RIG, w, flash, 0)
    for name, spin in (("Storm", storm), ("Fire", fire)):
        if spin is None:
            kit.put_away(RIG, w, name)
        else:
            w[name] = (turn(*spin), RIG.joint[name])
    if gone:
        kit.put_away(RIG, w, "Body")
    return w


SPINS = [(0, 0), (30, 80), (-40, 200), (70, 290), (15, 140), (50, 20)]


def sequences():
    whole = pose()
    writhe = [dict(Tail=turn(-10, 0, 8), Claw=turn(0, 10, -14)), dict(Tail=turn(-4, 0, -10), Arm=turn(-8, 8)), dict(Tail=turn(-6), Claw=turn(10, 0, 12), Arm=turn(10))]
    dying = [pose(storm=SPINS[0], **writhe[0]), pose(storm=SPINS[1], Tail=turn(-12), Tip=turn(-14), Arm=turn(16)),
             pose(storm=SPINS[2], fire=SPINS[0], Tail=turn(-20), Tip=turn(-20), Arm=turn(24), Claw=turn(20)),
             pose(storm=SPINS[3], fire=SPINS[1], Tail=turn(-24), Tip=turn(-24), Arm=turn(30), Claw=turn(24)),
             pose(fire=SPINS[4], gone=True), pose(fire=SPINS[5], gone=True)]
    return {0: ("moving", [whole]), 2: ("firing", [pose(.7, Arm=turn(3)), pose(1, Arm=turn(-3))]),
            3: ("being hit", [pose(storm=SPINS[i], **writhe[i]) for i in range(3)]), 6: ("dying", dying), 8: ("teleporting", [whole, whole])}


def hide(p, n, ao, edge):
    return kit.level(kit.flesh, .02, .62)(p, n, ao, edge)


def glass(p, n, ao, edge):
    return .10 + .16 * noise(p * .02, 3) * np.clip(-n[:, 1] + .2, 0, 1) + .16 * np.clip(n[:, 1], 0, 1) ** 2


MATERIALS = [
    Material(2, hide, gloss=.35),
    Material(1, glass, gloss=1.0),
    Material(3, kit.level(kit.eye, .35, .95), glow=.6, gloss=.9),
    Material(3, kit.level(kit.bright, 0, .8), glow=1.0, gloss=.1),
    Material(9, kit.bright, glow=1.0, gloss=.1),
    Material(8, lambda p, n, ao, edge: .35 + .6 * noise(p * .02, 2), glow=.9, gloss=.1),
    Material(0, lambda p, n, ao, edge: .15 + .9 * noise(p * .014, 6), glow=1.0, gloss=.1),
]

if __name__ == "__main__":
    Creature("defender", "The S'pht'Kr defender", 10, RIG, parts, sequences(), MATERIALS, stays="Its shot (4), its burst (5) and the sparks (7) stay sprites.", detail=1.1).main()
