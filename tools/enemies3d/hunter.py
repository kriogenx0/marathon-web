"""The Pfhor hunter, modelled after its sprites (Shapes collection 5)."""
import numpy as np

import kit
from kit import A, Biped, Burst, Creature, Material, chain, fold, loft_y, scatter, sides, tear
from rig import Part, Skeleton, turn, unit
from sdf import both, box, cone, cut, cyl, ellipsoid, place, torus, union

ARMOUR, JOINT, SHIELD, SPOT, LENS, GLOVE, GORE, FLASH = range(8)

# ---- bones ----

ARM = unit([.25, -.96, .08])
GUN_AT = A([-104, 880, 34.0])
MUZZLE = Burst("Flash", 11, GUN_AT, fold=(0, 0, 1), forward=-.1)
BODY = Biped(pelvis=(0, 560, 0), chest=(0, 650, -6), head=(0, 850, 4), hip=(62, 530, 0), thigh=235, shin=235,
             shoulder=(146, 796, -20), upper=150, fore=140, fist=36, arm=ARM,
             more=MUZZLE.bones("Chest") | kit.gore_bones((0, 730, -20)))
RIG = Skeleton(BODY.bones)
J = RIG.joint
H, K, F = J["ThighL"], J["ShinL"], J["FootL"]
S, E, W = J["UArmL"], J["LArmL"], J["HandL"]
LEG = fold("ThighL", "ShinL", (0, -1, 0), -K[1] - 30, -K[1] + 30)
TRUNK = fold("Pelvis", "Chest", (0, 1, 0), 590, 670)


def grooved(f, levels, axis=(0, 1, 0), wide=2.6, deep=5.0):
    """Cuts seams around a shape, so that it looks made of bands."""
    way = A(axis, np.float32)
    seams = [both(lambda p, y=y: np.abs(p @ way - y) - wide, lambda p: -(f(p) + deep)) for y in levels]
    return cut(f, *seams, k=3)


# ---- shapes, for the creature's left; the right is mirrored ----

def thigh():
    return union(cone(H + [2, 12, 0], H + [6, -100, 4], 56, 52), cone(H + [6, -100, 4], K + [0, 26, 4], 51, 38), k=14)


def knee():
    return union(ellipsoid((37, 34, 36), K + [0, 8, -4]))


def shin():
    guard = union(cone(K + [0, 8, 8], K + [0, -110, 4], 42, 41), cone(K + [0, -110, 4], F + [0, 40, 0], 40, 32),
                  chain([K + [0, 62, 34], K + [0, 0, 44], K + [0, -120, 34]], [8, 18, 10], 10), k=12)
    return grooved(guard, [F[1] + 62])


def boot():
    upper = union(cone(F + [0, 26, -4], F + [0, -20, -6], 34, 36), cone(F + [0, -22, 0], F + [4, -36, 62], 33, 22), k=16)
    return grooved(cut(upper, box((90, 40, 160), (F[0], -40, F[2]), r=2), k=3), [F[1] + 8])


def upper_arm():
    cap = ellipsoid((64, 66, 66), S + [8, 2, 0])
    sleeve = cone(S + ARM * 30, S + ARM * 122, 54, 41)
    return grooved(union(cap, sleeve, k=14), [S @ ARM + d for d in (22, 58, 94)], ARM, deep=7)


def elbow():
    return ellipsoid((33, 32, 33), E)


def forearm():
    return union(cone(E + ARM * 14, W, 34, 27), ellipsoid((36, 58, 38), E + ARM * 56), k=10)


def fist():
    c = W + ARM * 34
    knuckles = [cone(c + [-12, -14, z], c + [16, -16, z], 11, 10) for z in (-22, -7, 8, 22)]
    return union(ellipsoid((24, 30, 32), c), *knuckles, cone(W - ARM * 6, W + ARM * 14, 24, 22), k=6)


OUT = unit(np.cross(ARM, [0, 0, 1])) * -1  # away from the body
OUT = OUT if OUT[0] > 0 else -OUT
MIDDLE = E + ARM * 62 + OUT * 66


def leaf(half, wide, thick, middle, bow=420.0):
    """A pointed, bowed blade along the forearm."""
    def f(p):
        q = p - A(middle, np.float32)
        u, v, w = q @ ARM, q[:, 2], q @ OUT
        edge = np.abs(v) - wide * np.clip(1 - np.abs(u / half) ** 1.9, -.3, 1)
        flat = np.abs(w + v * v / bow + u * u / 2600) - thick * np.clip(1.15 - (v / wide) ** 2, .25, 1)
        return np.maximum(edge * .75, flat * .8)
    return f


def shield():
    """Bolted to the forearm, longer below the hand than above the elbow."""
    blade = leaf(286, 92, 11, MIDDLE)
    stud = [cone(E + ARM * d, MIDDLE + ARM * (d - 62), 14, 12) for d in (30, 92)]
    ribs = [both(lambda p, d=d: np.abs((p - A(MIDDLE, np.float32)) @ A(ARM, np.float32) + d + np.abs(p[:, 2] - MIDDLE[2]) * .6) - 4,
                 lambda p: -(blade(p) + 5)) for d in (60, 110, 160)]
    return cut(union(blade, *stud, k=4), *ribs, k=3)


def spots():
    big = leaf(286, 92, 14.5, MIDDLE)
    at = lambda u, r: both(big, ellipsoid((60, r, r * .8), MIDDLE + ARM * u), lambda p: -((p - A(MIDDLE, np.float32)) @ A(OUT, np.float32) + 24))
    return union(*[at(u, r) for u, r in ((66, 36), (122, 25), (164, 20), (200, 15))])


def torso():
    hips = loft_y([(520, 70, 56, 0), (560, 96, 66, 0), (610, 88, 62, 0), (650, 92, 64, -2)])
    ribs = loft_y([(630, 94, 66, -2), (700, 112, 78, -10), (780, 124, 88, -18), (840, 104, 80, -22), (880, 50, 50, -20)], power=2.3)
    breast = [ellipsoid((60, 48, 34), (x, 774, 52)) for x in (-52, 52)]
    belly = ellipsoid((60, 62, 30), (0, 640, 46))
    body = union(hips, ribs, *breast, belly, cone((-120, 800, -20), (120, 800, -20), 50, 50), k=14)
    return grooved(body, (584, 628, 672, 716, 742), deep=7)


def groin():
    return union(loft_y([(452, 20, 26, 8), (490, 42, 44, 6), (560, 74, 58, 2)]), ellipsoid((92, 30, 64), (0, 556, 0)), k=10)


def flank():
    return ellipsoid((16, 62, 40), (92, 640, -8))


def tail():
    """The plate that hangs behind."""
    cloth = place(loft_y([(382, 20, 7), (420, 46, 10), (500, 56, 12), (585, 50, 14)]), at=(0, 0, -72))
    grooves = [lambda p, y=y: np.maximum(np.abs(p[:, 1] - y + np.abs(p[:, 0]) * .7) - 4, -(cloth(p) + 5)) for y in (430, 480, 530)]
    return cut(cloth, *grooves, k=3)


def helm():
    crown = union(ellipsoid((58, 62, 66), (0, 902, 14)), ellipsoid((44, 72, 46), (0, 862, 38)), k=16)
    ridge = cone((0, 940, 66), (0, 812, 80), 8, 7)
    cheek = [chain([(x, 916, 62), (x * .8, 860, 74), (x * .2, 806, 76)], [8, 9, 7], 8) for x in (-40, 40)]
    slit = [place(box((24, 5, 20), r=2), at=(x, 892, 78), rz=x * .5) for x in (-26, 26)]
    spikes = [chain([(x, 940 + y, -14), (x * 1.5, 982 + y, -26), (x * 2.0, 1016 + y, -30)], [9, 6, 1.5], 4)
              for x, y in ((0, 6), (-22, 2), (22, 2), (-40, -14), (40, -14))]
    return union(cut(union(crown, ridge, *cheek, k=9), *slit, k=3), *spikes, cone((0, 800, 0), (0, 880, 6), 44, 44), k=6)


def cannon():
    """The lens on the right shoulder."""
    tube = both(cyl(42, -76, 36, GUN_AT[:2], r=6))
    rim = torus(37, 8, GUN_AT + [0, 0, 2])
    return union(cut(tube, cyl(32, 18, 80, GUN_AT[:2], r=2), k=2), rim, ellipsoid((30, 34, 40), GUN_AT + [6, -34, -46]), k=6)


def lens():
    dimples = [ellipsoid((4.5, 4.5, 9), GUN_AT + [x, y, 0]) for x in (-18, -6, 6, 18) for y in (-18, -6, 6, 18)]
    return cut(both(ellipsoid((34, 34, 22), GUN_AT + [0, 0, -22])), *dimples, k=2)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(thigh(), ARMOUR, "Thigh", voxel=5, keep=.24),
        *two(knee(), JOINT, "Shin", voxel=5, keep=.4),
        *two(shin(), ARMOUR, "Shin", voxel=4.6, keep=.22),
        *two(boot(), ARMOUR, "Foot", voxel=4.6, keep=.24),
        *two(upper_arm(), ARMOUR, "UArm", voxel=4.6, keep=.2),
        *two(elbow(), JOINT, "LArm", voxel=5, keep=.4),
        *two(forearm(), ARMOUR, "LArm", voxel=5, keep=.24),
        *two(fist(), GLOVE, "Hand", voxel=4, keep=.18),
        *two(shield(), SHIELD, "LArm", voxel=4.4, keep=.2),
        *two(spots(), SPOT, "LArm", voxel=3.6, keep=.2),
        Part(torso(), ARMOUR, TRUNK, voxel=5, keep=.26),
        Part(groin(), ARMOUR, "Pelvis", voxel=5, keep=.24),
        *two(flank(), JOINT, "Chest", voxel=5, keep=.3),
        Part(tail(), SHIELD, "Pelvis", voxel=4.6, keep=.24),
        Part(helm(), ARMOUR, "Head", voxel=3.8, keep=.2),
        Part(cannon(), ARMOUR, "Chest", voxel=4, keep=.24),
        Part(lens(), LENS, "Chest", voxel=3.4, keep=.25),
        *MUZZLE.parts(FLASH, 150, 15, voxel=3, keep=.25),
        *kit.gore((0, 730, -20), 1.25, GORE, spread=1.2),
    ]


# ---- poses ----

def pose(flash=0.0, gores=None, apart=(), **body):
    w = BODY.pose(RIG, **{"pelvis": (0, 540, 0), **body})
    MUZZLE.place(RIG, w, flash, 20)
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


STAND = dict(pelvis=(0, 548, -14), chest=turn(3), head=turn(2), foot_l=(150, 0, 8), foot_r=(-150, 0, -16), toes_l=turn(0, 22), toes_r=turn(0, -22),
             knee_l=(.35, 0, 1), knee_r=(-.35, 0, 1), hand_l=(208, 486, 24), hand_r=(-208, 486, 24),
             elbow_l=(1, 0, -.5), elbow_r=(-1, 0, -.5))


def run():
    frames = []
    # Each arm swings against the leg of its side.
    for legs, swing in zip(kit.stride(1.06, 1.3), (1, .15, -1, -.15)):
        lean = 14
        frames.append(pose(**{**legs, "hips": turn(8, -8 * swing), "chest": turn(lean, 14 * swing), "head": turn(4),
                              "hand_l": (170, 540 + 50 * abs(swing), 70 - 190 * swing), "hand_r": (-170, 540 + 50 * abs(swing), 70 + 190 * swing),
                              "elbow_l": (.45, -.3, -1), "elbow_r": (-.45, -.3, -1)}))
    return frames


def fire(flash):
    return pose(**{**STAND, "chest": turn(2 - 6 * flash, 4 * flash), "flash": flash})


HIT = dict(pelvis=(0, 530, -24), hips=turn(-4, 6), chest=turn(-14, 10), head=turn(-20), foot_l=(60, 0, 40), foot_r=(-70, 30, -80), toes_r=turn(36),
           hand_l=(226, 600, 130), hand_r=(-226, 600, 120), elbow_l=(1, -.2, -.6), elbow_r=(-1, -.2, -.6))
REEL = dict(gores="bleed", pelvis=(0, 500, -50), hips=turn(-12), chest=turn(-28, -10), head=turn(-40), foot_l=(60, 120, 100), toes_l=turn(-24), foot_r=(-50, 0, -30),
            hand_l=(300, 720, 40), hand_r=(-300, 700, 60), elbow_l=(.6, -.7, -.4), elbow_r=(-.6, -.7, -.4))


def lying(yaw=0.0, knees=1.0, arms=0):
    legs = kit.lying(yaw, knees, arms, 1.1, 84)
    q = turn(yaw=yaw)
    for name in ("prop", "prop_way", "grip_r"):
        del legs[name]
    return pose(**{**legs, "hand_r": q @ A([-330, 40, -140.0])})


def dying_soft():
    return [
        pose(**REEL),
        pose(gores="bleed", pelvis=(0, 290, -110), hips=turn(-34), chest=turn(-44, -8), head=turn(-20, 12), foot_l=(110, 0, 100), foot_r=(-90, 0, 70),
             hand_l=(300, 330, -120), hand_r=(-310, 300, -60), elbow_l=(.5, -.8, -.3), elbow_r=(-.5, -.8, -.3)),
        lying(0, 1.1, 0),
    ]


def dying_hard():
    out = [pose(**REEL)]
    for t, y, lean in ((.25, 470, -26), (.5, 340, -46), (.75, 190, -66)):
        gores, apart = kit.burst(t, 1.12)
        out.append(pose(**{**REEL, "pelvis": (0, y, -70), "hips": turn(lean), "chest": turn(lean - 14), "foot_l": (100, 0, 40),
                           "foot_r": (-100, 0, -20), "toes_l": turn(), "gores": gores, "apart": apart}))
    out.append(remains())
    return out


def remains(yaw=0.0):
    w = lying(yaw, .3)
    kit.strew(RIG, w, yaw, 1.2)
    return w


def sequences():
    return {0: ("running", run()), 1: ("standing", [pose(**STAND)]), 2: ("firing", [fire(0), fire(0.0), fire(1.0)]),
            3: ("dying (hard)", dying_hard()), 6: ("dead (hard)", [remains(), remains(140)]), 7: ("being hit", [pose(**HIT)]),
            9: ("dying (soft)", dying_soft()), 10: ("dead (soft)", [lying(0, 1.1), lying(180, .8)])}


MATERIALS = [
    Material(2, kit.lacquer, gloss=lambda v: .35 + .35 * v),
    Material(1, kit.level(kit.flesh, .1, .7), gloss=.3),
    Material(3, kit.level(kit.plate, 0, .72), gloss=.45),
    Material(1, kit.level(kit.eye, .1, .7), gloss=.8),
    Material(4, kit.level(kit.crystal, .2, 1), glow=.6, gloss=.9),
    Material(2, kit.level(kit.plate, 0, .3), gloss=.2),
    Material(3, kit.level(kit.wet, .2, 1), gloss=.6),
    Material(3, kit.bright, glow=1.0, gloss=.1),
]

if __name__ == "__main__":
    Creature("hunter", "The Pfhor hunter", 5, RIG, parts, sequences(), MATERIALS,
             stays="The bolt (5), its explosion (4) and the sparks (8) stay sprites.", detail=1.25).main()
