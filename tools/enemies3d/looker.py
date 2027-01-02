"""The first game's looker: a flying beetle that is all eyes, modelled after its sprites (Shapes collection 3)."""
import numpy as np

import falls
import kit
from fighter import ramp
from kit import A, Creature, Material, mirrored, noise, rest, sides, smooth, tube
from rig import Part, Skeleton, turn, unit
from sdf import both, bump, cone, cut, ellipsoid, place, union

HIDE, CLAW, EYE, SLIME, TORN = range(5)

# ---- bones ----

MIDDLE = A([0, 60, -60], float)
PUPIL = A([0, 68, 120], float)  # the large eye in its mouth
# The left claws: the points they run through, from the root.
CLAWS = {
    "Up": ([(74, 52, 92), (92, 96, 112), (92, 150, 108), (86, 202, 98)], [8, 13, 8, 1.6]),
    "Low": ([(34, 20, 88), (38, -26, 108), (48, -76, 100), (62, -124, 76)], [8, 12, 8, 1.6]),
    "Fore": ([(82, 76, 68), (96, 46, 88), (96, -4, 84), (86, -62, 66)], [12, 18, 12, 1.8]),
    "Mid": ([(114, 66, 40), (134, 36, 50), (136, -10, 46), (124, -72, 32)], [13, 19, 13, 1.8]),
    "Hind": ([(130, 56, -22), (148, 32, -18), (150, -2, -20), (142, -44, -28)], [11, 16, 11, 1.8]),
}
TAIL = [(112, 40, -160), (146, 40, -196), (172, 14, -226), (184, -16, -258), (196, -40, -288), (236, -50, -330)]
CHUNKS = [(1, 1, 1), (-1, 1, 1), (1, 1, -1), (-1, 1, -1), (1, -1, 0), (-1, -1, 0)]  # the pieces it bursts into

BONES = {"Body": (None, tuple(MIDDLE)), "Eye": ("Body", tuple(PUPIL))}
for s, x in (("L", 1), ("R", -1)):
    for name, (path, _) in CLAWS.items():
        BONES[name + s] = ("Body", tuple(A(path[0]) * [x, 1, 1]))
    BONES["Tail" + s] = ("Body", tuple(A(TAIL[0]) * [x, 1, 1]))
    BONES["Tip" + s] = ("Tail" + s, tuple(A(TAIL[3]) * [x, 1, 1]))
AT = [MIDDLE + A(c) * [58, 45, 75] for c in CHUNKS]
BONES |= {f"Bit{i}": (None, tuple(at)) for i, at in enumerate(AT)}
BONES |= {f"Goo{i}": (None, (0, 0, 0)) for i in range(7)}
BONES |= {name + twin: (None, (0, 0, 0)) for name in ("Splash", "Web") for twin in ("", "2")}
SPRAY = kit.Spray(26, 1.25, seed=5, far=.95, seconds=.6, round_=True)
RIG = Skeleton(BONES | SPRAY.bones())

# ---- shapes ----

EYES = [((31, 146, 48), (17, 33, 24), -30), ((66, 172, -14), (16, 18, 22), 0), ((98, 124, 14), (13, 15, 17), 0)]


def half():
    """The left half of its back: a long lobe that flares into a skirt, with a knob in front and a hump behind."""
    lobe = ellipsoid((56, 100, 142), (50, 92, -72))
    skirt = union(ellipsoid((104, 58, 146), (56, 40, -66)), ellipsoid((74, 84, 118), (58, 70, -58)), k=30)
    point = cone((66, 74, -160), (66, 74, -236), 54, 12)
    hump = place(ellipsoid((30, 36, 60), (0, 0, 0)), at=(83, 137, -136), rx=8)
    knob = ellipsoid((23, 25, 22), (60, 112, 60))
    collar = tube([(82, 104, 52), (108, 62, 44), (116, 24, 28)], [13, 16, 12], 4)
    out = union(lobe, skirt, point, k=34)
    out = union(out, hump, k=4)
    out = union(out, knob, collar, k=8)
    keep = both(out, lambda p: 4 - p[:, 0], lambda p: (-6 - p[:, 1] + .12 * np.abs(p[:, 2] + 60) + .30 * np.maximum(-80 - p[:, 2], 0)) * .9)
    return cut(keep, ellipsoid((66, 66, 40), (0, 56, 104)), k=6)


def belly():
    """Ringed below, dark, narrower than the back."""
    f = union(ellipsoid((82, 62, 128), (0, 14, -62)), ellipsoid((26, 104, 128), (0, 56, -66)), k=16)
    return bump(f, lambda p: 3.2 * np.sin(p[:, 1] * .24) * smooth(-40, -120, p[:, 2]))


def lids():
    """The left petals round its mouth."""
    out = [place(ellipsoid((22, 15, 28), (0, 0, 0)), at=(26, 116, 100), rz=28), place(ellipsoid((15, 21, 25), (0, 0, 0)), at=(52, 88, 96), rz=-10),
           place(ellipsoid((15, 19, 24), (0, 0, 0)), at=(53, 38, 96), rz=14), place(ellipsoid((32, 25, 30), (0, 0, 0)), at=(30, -4, 86), rz=-30),
           ellipsoid((18, 13, 22), (17, -34, 78))]
    return union(*out, k=5)


def maw():
    """Yellow slime that strings from lid to lid around the eye."""
    r = np.random.RandomState(2)
    out = [ellipsoid((54, 64, 32), (0, 58, 74))]
    for i in range(15):
        a = i * 2 * np.pi / 15 + r.uniform(-.1, .1)
        way = A([np.cos(a), np.sin(a), 0])
        far = r.uniform(44, 68)
        out.append(tube([PUPIL * [1, 1, 0] + way * 24 + [0, 0, 96], PUPIL * [1, 1, 0] + way * far * .7 + [0, 0, r.uniform(108, 124)], PUPIL * [1, 1, 0] + way * far + [0, 0, 96]],
                        [9, r.uniform(5, 9), r.uniform(3, 6)], 3))
    return cut(bump(union(*out, k=7), lambda p: 3 * (noise(p * .09, 4) - .5)), ellipsoid((25, 25, 25), PUPIL), k=4)


def claw(name):
    path, fat = CLAWS[name]
    root = ellipsoid((fat[0] + 5,) * 3, path[0])
    return union(tube(path, fat, 6), root, k=5)


def tail(part):
    """Ringed like a rat's."""
    path, fat = (TAIL[:4], [21, 18, 14, 11]) if part == 0 else (TAIL[3:], [11, 8, 3])
    beads = []
    for a, b, one, two in zip(path, path[1:], fat, fat[1:]):
        for t in np.linspace(0, 1, 4)[:-1]:
            beads.append(ellipsoid((one + (two - one) * t,) * 3, A(a) + (A(b) - A(a)) * t))
    return union(tube(path, [f * .76 for f in fat], 5), *beads, k=2)


def body():
    left = half()
    return union(left, mirrored(left), belly(), k=0)


def chunk(i):
    """A piece of the shell, torn all round, with slime on its inside."""
    side = A(CHUNKS[i], float)
    whole = body()

    def torn(p):
        q = (p - MIDDLE) * side
        jag = 34 * (noise(p * .03, 20 + i) - .5) + 16 * (noise(p * .09, 30 + i) - .5)
        far = np.max([10 - q[:, k] for k in range(3) if side[k]], axis=0)
        return far + jag + 6
    ball = ellipsoid((80, 62, 72), AT[i] + side * [18, 10, 20])

    def near(p):
        return ball(p) + 60 * (noise(p * .028, 40 + i) - .5) + 30 * (noise(p * .075, 60 + i) - .5)
    return cut(both(both(whole, torn), near), ellipsoid((62, 52, 104), MIDDLE), k=6)


def goo(i):
    """A rope of slime with lumps in it, that tears off as it flies."""
    r = np.random.RandomState(50 + i)
    path = [A([x, 0, 0]) + r.uniform(-34, 34, 3) for x in np.linspace(-130, 130, 6)]
    fat = [3, 12, 9, 19, 25, 12]  # drawn out: thin where it tore off, heavy in front
    out = [tube(path, fat, 5)] + [ellipsoid(r.uniform(14, 27, 3) * [1.5, 1, 1], path[k] + r.uniform(-8, 8, 3)) for k in (3, 4)]
    for k in (1, 3, 4):
        out.append(tube([path[k], path[k] + r.uniform(-50, 50, 3), path[k] + r.uniform(-95, 95, 3)], [13, 8, 2.5], 4))
    return bump(union(*out, k=9), lambda p: 14 * (noise(p * .035, 70 + i) - .5) + 13 * (noise(p * .1, 80 + i) - .5))


def web():
    """The slime of the burst: a wet clot whose tongues reach out to all sides."""
    r = np.random.RandomState(8)
    out = [ellipsoid(r.uniform(44, 74, 3), r.uniform(-46, 46, 3)) for _ in range(6)]
    for i, z in enumerate(np.linspace(-.92, .92, 17)):
        way = A([np.cos(i * 2.4) * np.sqrt(1 - z * z), np.sin(i * 2.4) * np.sqrt(1 - z * z), z])
        far = r.uniform(170, 330)
        bend = r.uniform(-46, 46, 3)
        out += [tube([way * 30, way * far * .55 + bend, way * far], [50, 27, 5], 6), ellipsoid(r.uniform(14, 32, 3), way * far * r.uniform(.45, .85) + bend * .7)]
    return bump(union(*out, k=20), lambda p: 34 * (noise(p * .026, 6) - .5) + 15 * (noise(p * .08, 7) - .5))


def parts():
    out = [*sides(RIG, half(), HIDE, "Body", voxel=5, keep=.4), Part(belly(), HIDE, "Body", voxel=5, keep=.4),
           *sides(RIG, lids(), HIDE, "Body", voxel=4, keep=.35), Part(maw(), SLIME, "Body", voxel=4, keep=.3),
           Part(ellipsoid((27, 27, 27), PUPIL), EYE, "Eye", voxel=3.4, keep=.5),
           *sides(RIG, union(*[place(ellipsoid(r), at=at, rx=lean) for at, r, lean in EYES]), EYE, "Body", voxel=3.2, keep=.4)]
    for name in CLAWS:
        out += sides(RIG, claw(name), CLAW, name, voxel=3.4, keep=.3)
    out += [*sides(RIG, tail(0), HIDE, "Tail", voxel=4, keep=.35), *sides(RIG, tail(1), HIDE, "Tip", voxel=3, keep=.35)]
    out += [Part(chunk(i), TORN, f"Bit{i}", voxel=7, keep=.3, scene=False) for i in range(len(CHUNKS))]
    out += [Part(goo(i), SLIME, f"Goo{i}", voxel=6, keep=.3, scene=False) for i in range(7)]
    out += SPRAY.parts(SLIME)
    return out + [Part(web(), SLIME, kit.twins("Web"), voxel=7, keep=.3, scene=False),
                  Part(kit.splat(1.7, rx=-90), SLIME, kit.twins("Splash"), scene=False)]


# ---- poses ----

SPARE = [*(f"Bit{i}" for i in range(len(CHUNKS))), *(f"Goo{i}" for i in range(7)), "Splash", "Splash2", "Web", "Web2", *SPRAY.names]


def fly(t):
    """t: 0 to 1, once round. Its claws feel about, the long ones reaching out in turn, and its tails trail."""
    a = 2 * np.pi * t
    moves = {"Body": (turn(2 * np.sin(a)), (0, 6 * np.sin(a), 0)), "Eye": turn(7 * np.sin(a), 13 * np.sin(a + 1))}
    for s, x in (("L", 1), ("R", -1)):
        beat = a + (0 if x > 0 else np.pi)
        moves |= {"Up" + s: turn(48 - 50 * np.sin(beat), 0, 8 * x * np.cos(beat)), "Low" + s: turn(28 + 34 * np.sin(beat), 0, 10 * x * np.sin(beat)),
                  "Fore" + s: turn(9 * np.sin(beat + 1)), "Mid" + s: turn(9 * np.sin(beat + 2), 0, 5 * x * np.sin(beat)), "Hind" + s: turn(9 * np.sin(beat + 3)),
                  "Tail" + s: turn(8 * np.sin(beat), 7 * np.cos(beat)), "Tip" + s: turn(14 * np.sin(beat - 1), 12 * np.cos(beat - 1))}
    w = rest(RIG, **moves)
    kit.put_away(RIG, w, *SPARE)
    return w


def burst(t, seed=3):
    """t: 0 to 1. It swells, slime breaks out of it, and it flies to pieces in the air."""
    if t < .14:
        w = fly(0)
        kit.swell(w, "Splash", "Splash2", MIDDLE + [0, 0, 90], (0, .2, 1), .35 + 3 * t)
        return w
    u = (t - .14) / .86
    w = fly(0)
    kit.put_away(RIG, w, *SPARE, "Body", *(n + s for n in ("Tail", "Tip") for s in "LR"))
    out = 1 - (1 - u) ** 2
    fall = -110 * u * u
    r = np.random.RandomState(seed)
    for i, c in enumerate(CHUNKS):
        way = unit(A(c) + r.uniform(-.45, .45, 3))
        w[f"Bit{i}"] = (turn(*(r.uniform(-190, 190, 3) * u)), AT[i] + way * 330 * out + [0, fall + 60 * u, 0])
    w["Eye"] = (turn(140 * u, -30 * u), PUPIL + A([-120, 130, 120]) * out + [0, fall, 0])
    for name in CLAWS:
        for s, x in (("L", 1), ("R", -1)):
            at = A(CLAWS[name][0][0]) * [x, 1, 1]
            way = unit(at - MIDDLE + r.uniform(-40, 40, 3))
            w[name + s] = (turn(*(r.uniform(-260, 260, 3) * u)), at + way * r.uniform(230, 420) * out + [0, fall, 0])
    if u > .06:
        for i in range(7):
            a = i * 2.4 + .6
            way = A([np.cos(a), .35 * np.sin(2 * a), np.sin(a)])
            w[f"Goo{i}"] = (turn(80 * u * (-1) ** i, np.degrees(-a), 40 * np.sin(a) + 50 * u), MIDDLE + way * (90 + 400 * out) + [0, 60 * u + fall, 0])
    SPRAY.fly(w, u, [(np.eye(3), MIDDLE)] * SPRAY.count)
    wide = 1.05 * np.sin(np.pi * min(.3 + 1.25 * u, 1)) ** .7
    if u < .4:  # the clot in the middle has soon flown apart
        kit.swell(w, "Web", "Web2", MIDDLE + [0, 20 + fall, 0], (0, 0, 1), wide)
    if u < .4:
        kit.swell(w, "Splash", "Splash2", MIDDLE + [0, 20 + .8 * fall, 60 * u], (0, 0, 1), .5 + 1.4 * u)
    if u > .62:  # only slime and scraps of shell are left at the end
        kit.put_away(RIG, w, *(name + s for i, name in enumerate(CLAWS) for s in "LR" if (i + (s == "L")) % 2 or u > .85))
    return w


def others(mesh):
    """It may also fly apart another way."""
    whole = [[burst(t, seed) for t in np.linspace(0, 1, 16)] for seed in (3, 4, 5)]
    return {1: [falls.mirrored(RIG, whole[0]), falls.spun(whole[1], 70, .1), falls.spun(falls.mirrored(RIG, whole[2]), -70, .1)]}


def sequences():
    return {0: ("flying", [fly(t) for t in np.linspace(0, 1, 11)]), 1: ("dying", [burst(t) for t in np.linspace(0, 1, 16)])}


# ---- skin ----

BROWN = ramp("140a04", "2e1909", "4c2c11", "6b411a", "8a5822", "a8702f", "c48f4c", "e6c08a")
GREEN = ramp("050c09", "0e1e17", "1b3427", "2a4c39", "3b674d", "528565", "78ab88", "b6dcc0")
RED = ramp("200000", "560000", "8c0000", "bd0008", "e80a14", "ff3c3c", "ff9c94", "ffffff")
YELLOW = ramp("2c2800", "544e00", "7e7500", "a89c08", "cfbf10", "f0dd18", "fff25a", "ffffc8")


def hide(p, n, ao, edge):
    """Leathery: pale on top, dark in the folds and below, with fine wrinkles and pores."""
    v = .50 + .26 * (noise(p * .016, 1) - .5) + .20 * (noise(p * [.10, .04, .05], 2) - .5) + .13 * (noise(p * .24, 3) - .5)
    v = v + .20 * n[:, 1] + .22 * np.clip(edge - .45, 0, 1) - .30 * np.clip(.42 - edge, 0, .42)
    v = 1.08 * v * (.34 + .66 * smooth(-40, 110, p[:, 1])) * (.70 + .30 * smooth(0, 22, np.abs(p[:, 0]) + 12 * (p[:, 2] > 60)))
    return np.clip(v, 0, 1) * (.10 + .90 * ao ** 1.4)


def torn(p, n, ao, edge):
    """Hide outside, slime where it broke."""
    inside = smooth(-5, -13, body()(p))
    return hide(p, n, np.maximum(ao, .7), edge) * (1 - inside) * .49 + inside * (.53 + .34 * np.clip(kit.wet(p, n, ao, edge), 0, 1) * (.3 + .7 * ao))


def eye(p, n, ao, edge):
    """Blood red, darker at the rim; the large one has a pupil."""
    v = .36 + .16 * n[:, 1] + .12 * n[:, 2] + .10 * (noise(p * .08, 5) - .5)
    pupil = np.linalg.norm(p - PUPIL - [0, 0, 27], axis=1)
    return v * (1 - .93 * smooth(10, 7, pupil))


def slime(p, n, ao, edge):
    v = .50 + .34 * (noise(p * .035, 2) - .5) + .16 * (noise(p * .13, 3) - .5) + .12 * n[:, 1]
    return np.clip(v, 0, .9) * (.35 + .65 * ao)


def horn(p, n, ao, edge):
    """Dark green, paler along the ridge."""
    v = .34 + .24 * n[:, 2] + .14 * n[:, 1] + .22 * (noise(p * [.16, .03, .16], 4) - .5) + .2 * np.clip(edge - .4, 0, 1)
    return np.clip(v, 0, 1) * (.25 + .75 * ao)


# The second rank: a paler hide, violet eyes and green slime.
BROWN2 = ramp("1c0f04", "3e230c", "613a14", "835220", "a36a2e", "bf8644", "d8a868", "f0d2a0")
GREEN2 = ramp("0e0908", "241815", "3c2a26", "54403a", "6b4f4b", "856863", "a98d86", "d6c4bc")
RED2 = ramp("14000c", "33001f", "570036", "7a004c", "a00866", "c83c8c", "ec90c0", "ffffff")
YELLOW2 = ramp("011208", "053a1f", "0b6737", "138049", "22a661", "2fc877", "6cf0a6", "d8ffe8")
MATERIALS = [
    Material([BROWN, BROWN2], hide, gloss=.34, relief=.6, grain=.6),
    Material([GREEN, GREEN2], horn, gloss=lambda v: .35 + .3 * v, relief=.5, grain=.5),
    Material([RED, RED2], eye, glow=.10, gloss=.85, relief=0),
    Material([YELLOW, YELLOW2], slime, gloss=.8, relief=.4, grain=0),
    Material([np.vstack([BROWN, YELLOW]), np.vstack([BROWN2, YELLOW2])], torn, gloss=.5, relief=.4, grain=0),
]

if __name__ == "__main__":
    Creature("looker", "The first game's looker", 3, RIG, parts, sequences(), MATERIALS, others=others, first=True, detail=1.0).main()
