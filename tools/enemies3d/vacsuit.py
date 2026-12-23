"""The crew in vacuum suits, modelled after their sprites (Shapes collection 13)."""
import numpy as np

import kit
from kit import A, Burst, Creature, Material, chain, loft_y, scatter, sides, tear
from people import GUN_AT, HEAD, Person, Poses, bursting, eyeballs, eyes, leather, ribs, ruin, skin, skull, twill
from rig import Part, turn, unit
from sdf import both, box, cone, cut, cyl, ellipsoid, place, union

CLOTH, ARMOUR, RUBBER, SKIN, EYE, GUN, LAMP, PACK, GORE, FLASH, BONE, FOAM, GLASS, SLEEVE, BADGE = range(15)

MUZZLE = Burst("Flash", 9, GUN_AT + [0, 122, 24], forward=-.1)
WHO = Person(MUZZLE.bones("Gun") | {"Blood": ("Head", (0, 742, 30))})
RIG, BODY = WHO.rig, WHO.body
H, K, F, S, E, W = WHO.H, WHO.K, WHO.F, WHO.S, WHO.E, WHO.W


# ---- shapes ----

def helmet():
    """A shell around the head, open at the face, with an ear disc on each side."""
    at = HEAD + [0, 4, -4]
    shell = union(ellipsoid((57, 60, 63), at + [0, 8, -4]), loft_y([(at[1] - 58, 45, 44, 2), (at[1] - 30, 54, 55, 0), (at[1], 57, 60, -2)]), k=12)
    face = both(ellipsoid((39, 41, 60), at + [0, -4, 52]), lambda p: at[2] + 8 - p[:, 2])
    hollow = ellipsoid((49, 56, 56), at + [0, 2, 0])
    rim = both(lambda p: np.abs(face(p)) - 4.5, lambda p: np.abs(shell(p)) - 4)
    ridge = both(chain([at + [0, 40, 48], at + [0, 70, 0], at + [0, 46, -50]], [12, 13, 11], 10), lambda p: at[2] - 70 - p[:, 2])
    discs = [place(cyl(20, -6, 6, r=4, axis=0), at=at + [x * 56, -2, -2]) for x in (-1, 1)]
    return union(cut(shell, face, hollow, k=2), rim, ridge, *discs, k=4)


def visor():
    at = HEAD + [0, 4, -4]
    pane = both(lambda p: np.abs(ellipsoid((54, 56, 60), at + [0, 2, 0])(p)) - 2, ellipsoid((37, 13, 60), at + [0, -34, 52]))
    return pane


def lamp():
    return both(ellipsoid((9, 10, 12), HEAD + [0, 74, 22]))


def neck_ring():
    ring = both(loft_y([(660, 60, 56, -8), (684, 53, 50, -4), (704, 46, 45, 0)]), lambda p: np.abs(p[:, 1] - 683) - 20)
    grooves = [lambda p, y=y: np.abs(p[:, 1] - y) - 2 for y in (676, 688)]
    return cut(ring, loft_y([(650, 40, 40, 0), (715, 40, 40, 0)]), *[both(g, lambda p: -(ring(p) + 4)) for g in grooves], k=2)


def pauldron():
    """A wide plate that flares out over the shoulder."""
    plate = place(loft_y([(0, 60, 50), (22, 48, 46), (40, 22, 34)], power=3), at=S + [18, 0, 4], rz=-18)
    under = place(loft_y([(-20, 54, 44), (10, 50, 42), (28, 24, 28)], power=3), at=S + [16, -6, 4], rz=-18)
    lip = place(both(loft_y([(-2, 64, 54), (6, 62, 52)], power=3), lambda p: np.abs(p[:, 1] - 2) - 4), at=S + [18, 0, 4], rz=-18)
    return cut(union(plate, lip, k=3), under, k=2)


def guard():
    """The flared plate on the forearm, standing off towards the elbow."""
    out = unit([1, .35, .1])
    out = unit(out - WHO.body.arm * (out @ WHO.body.arm))
    side = np.cross(WHO.body.arm, out)
    a, o, d = A(WHO.body.arm, np.float32), A(out, np.float32), A(side, np.float32)

    def f(p):
        q = p - A(E, np.float32)
        t, h, w = q @ a, q @ o, q @ d
        high = 25 + .16 * np.maximum(70 - t, 0) - h  # sheet
        bend = np.abs(high + .010 * w * w) - 3.6
        wide = np.abs(w) - (36 - .13 * np.maximum(t, 0))
        return np.maximum(np.maximum(bend * .9, wide), np.abs(t - 40) - 66)
    strut = [cone(E + A(WHO.body.arm) * t, E + A(WHO.body.arm) * t + out * 28, 8, 6) for t in (30, 76)]
    return union(f, *strut, k=3)


def shin_guard():
    """A plate in front of the shin, held off by a bracket."""
    at = K + [0, -52, 38]
    plate = both(place(cut(cyl(40, -58, 58, r=3, axis=1), cyl(34, -80, 80, r=0, axis=1), k=1), at=at + [0, 0, -30], rx=-3), lambda p: at[2] - 6 - p[:, 2])
    rib = box((7, 100, 8), at + [0, 0, 11], r=3)
    return union(plate, rib, box((18, 14, 26), at + [0, 22, -10], r=3), box((18, 14, 26), at + [0, -26, -12], r=3), k=3)


def shin():
    """The suit's leg goes on down into the boot."""
    return cone(K + [0, 0, 4], F + [0, 40, -2], 30, 25)


def boot():
    shaft = loft_y([(F[1] + 86, 31, 34, -2), (F[1] + 40, 30, 34, -2), (F[1] - 4, 31, 36, 2)], power=2.6)
    shaft = place(shaft, at=(F[0], 0, 0))
    foot = union(ellipsoid((31, 29, 44), F + [0, -14, 10]), ellipsoid((34, 26, 42), F + [2, -22, 58]), k=16)
    sole = both(union(ellipsoid((36, 60, 60), F + [2, -34, 42]), ellipsoid((31, 60, 36), F + [0, -34, -14]), k=14), lambda p: np.abs(p[:, 1] - 8) - 9)
    cuff = both(lambda p: np.abs(p[:, 1] - F[1] - 82) - 7, lambda p: shaft(p) - 4)
    return both(union(union(shaft, foot, k=12), cuff, sole, k=3), lambda p: -p[:, 1])


def groin():
    """The dark plates over the hips, front and back."""
    front = both(ellipsoid((40, 60, 56), (0, 432, 0)), lambda p: .75 * np.abs(p[:, 0]) + (418 - p[:, 1]) - 26)
    back = ellipsoid((52, 44, 30), (0, 428, -32))
    return union(both(front, lambda p: 12 - p[:, 2]), back, k=8)


def breast():
    """Armour over the chest and the back."""
    shell = loft_y([(546, 60, 50, 0), (580, 72, 57, 0), (620, 84, 62, -4), (652, 78, 56, -6), (672, 52, 48, -6)], power=2.5)
    seam = [both(lambda p, a=a: np.abs(a * p[:, 0] - (p[:, 1] - 540) * .55) - 2.2, lambda p: -(shell(p) + 4)) for a in (-1, 1)]
    armholes = [place(cyl(41, -30, 40, axis=0), at=S * [x, 1, 1] + [x * 14, -4, 0]) for x in (-1, 1)]
    return cut(shell, *seam, *armholes, k=3)


def pack():
    """The air supply: a frame with three bottles."""
    frame = union(box((88, 118, 34), (0, 604, -78), r=9), box((56, 26, 40), (0, 536, -70), r=8), k=6)
    return cut(frame, *[box((19, 82, 20), (x, 612, -98), r=3) for x in (-28, 0, 28)], k=2)


def bottles():
    tall = [chain([(x, 580, -88), (x, 642, -88)], [r, r], 2) for x, r in ((-28, 8.5), (0, 9.5), (28, 8.5))]
    return union(*tall, *[cyl(4, 642, 660, center=(x, -88), r=1, axis=1) for x in (-28, 0, 28)])


def badge():
    return place(ellipsoid((3, 16, 16)), at=S + kit.A(WHO.body.arm) * 46 + [27, 8, 0], rz=20)


def fusion_pistol():
    """A thick block with fins and two contacts in front, the barrel along +y."""
    g = GUN_AT
    body = box((42, 116, 66), g + [0, 52, 40], r=6)
    fins = [box((50, 7, 58), g + [0, y, 40], r=2) for y in (14, 30, 46)]
    rails = [box((48, 104, 7), g + [0, 54, z], r=2) for z in (22, 58)]
    nose = [box((30, 26, 12), g + [0, 112, z], r=3) for z in (22, 56)]
    top = box((24, 70, 12), g + [0, 34, 76], r=4)
    grip = place(box((20, 28, 60), r=6), at=g + [0, -2, -6], rx=10)
    slot = box((60, 34, 16), g + [0, 82, 40], r=3)
    return union(cut(union(body, *fins, *rails, top, k=1.5), slot, k=2), *nose, grip, k=2)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    foam = kit.lumps((0, 590, 10), 1.25, FOAM, spread=.8)
    return [
        *two(WHO.trousers(), CLOTH, WHO.leg_bones, voxel=4.6, keep=.24),
        *two(shin(), CLOTH, "Shin", voxel=5, keep=.3),
        *two(shin_guard(), ARMOUR, "Shin", voxel=3.4, keep=.22),
        *two(boot(), RUBBER, "Foot", voxel=4, keep=.2),
        *two(WHO.sleeve(), SLEEVE, WHO.arm_bones, voxel=4.2, keep=.24),
        *two(guard(), ARMOUR, "LArm", voxel=3.4, keep=.22),
        *two(WHO.hand(), RUBBER, "Hand", voxel=3, keep=.16),
        *two(pauldron(), ARMOUR, "Chest", voxel=3.6, keep=.2),
        *two(badge(), BADGE, "UArm", voxel=2.6, keep=.4),
        Part(WHO.torso(.94), CLOTH, WHO.trunk_bones, voxel=5, keep=.24),
        Part(breast(), ARMOUR, "Chest", voxel=4, keep=.2),
        Part(neck_ring(), RUBBER, "Chest", voxel=3.6, keep=.2),
        Part(WHO.belt(), RUBBER, "Pelvis", voxel=3.4, keep=.16),
        Part(groin(), RUBBER, "Pelvis", voxel=4, keep=.24),
        Part(pack(), PACK, "Chest", voxel=3.6, keep=.2),
        Part(bottles(), GUN, "Chest", voxel=3, keep=.24),
        Part(helmet(), ARMOUR, "Head", voxel=3, keep=.2),
        Part(visor(), GLASS, "Head", voxel=2.4, keep=.25),
        Part(lamp(), LAMP, "Head", voxel=2.6, keep=.3),
        Part(both(skull(), lambda p: HEAD[2] - p[:, 2]), SKIN, "Head", voxel=2.4, keep=.17, scene=False),
        Part(eyeballs(), EYE, "Head", voxel=2.2, keep=.35),
        Part(both(ellipsoid((40, 44, 20), HEAD + [0, 0, 40])), GORE, "Blood", voxel=4, keep=.2, scene=False),
        Part(fusion_pistol(), GUN, "Gun", voxel=3, keep=.18),
        *MUZZLE.parts(FLASH, 90, 13, voxel=3, keep=.25),
        *kit.gore((0, 590, 10), .8, GORE), *foam,
        Part(ribs(), BONE, "Ribs", voxel=3.6, keep=.2, scene=False),
    ]


# ---- poses ----

def pose(flash=0.0, gores=None, apart=(), blood=False, **body):
    w = BODY.pose(RIG, **body)
    if blood:
        kit.carry(RIG, w, "Blood")
    else:
        kit.put_away(RIG, w, "Blood")
    MUZZLE.place(RIG, w, flash, 14)
    kit.put_away(RIG, w, "Ribs")
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


READY = {**Poses.READY, "prop": (-52, 706, 122), "prop_way": (-.12, .90, .42)}
AIM = {**Poses.AIM, "prop": (-10, 660, 206)}
GONE = dict(foot_l=(56, 0, 6), foot_r=(-52, 0, -18), toes_l=turn(0, 16), toes_r=turn(0, -14), knee_l=(.2, 0, 1), knee_r=(-.2, 0, 1),
            elbow_l=(1, -.8, -.2), elbow_r=(-1, -.8, -.2))


def choking():
    """The gun falls, the hands go to the throat."""
    return [
        pose(**{**GONE, "pelvis": (0, 430, 0), "chest": turn(-3), "prop": (-60, 430, 170), "prop_way": (-.2, .3, .9), "hand_l": (64, 700, 120),
                "hand_r": (-40, 640, 130)}),
        pose(**{**GONE, "pelvis": (0, 428, 0), "chest": turn(-4), "prop": (-52, 200, 180), "prop_way": (-.1, -.7, .6), "hand_l": (62, 720, 90),
                "hand_r": (-62, 700, 100)}),
        pose(blood=True, **{**GONE, "pelvis": (0, 424, -4), "chest": turn(2), "head": turn(6), "prop": (-40, 36, 190), "prop_way": (.9, .0, .4),
                            "hand_l": (56, 740, 70), "hand_r": (-56, 734, 74)}),
        pose(blood=True, **{**GONE, "pelvis": (0, 402, -20), "hips": turn(14), "chest": turn(22, 6), "head": turn(34), "prop": (-40, 26, 190),
                            "prop_way": (.9, 0, .4), "hand_l": (40, 520, 100), "hand_r": (-50, 510, 100), "foot_l": (86, 0, 30)}),
    ]


def curled(yaw=0.0, side=1, low=0.0):
    """On its knees and folded over, the head on the ground."""
    q = turn(yaw=yaw)
    at = lambda x, y, z: q @ A([x * side, y, z], float)
    return pose(blood=True, gores="lie", pelvis=at(0, 150 - low, -60), hips=q @ turn(92, 0, 10 * side), chest=q @ turn(124, 0, 8 * side),
                head=q @ turn(150, 14 * side), foot_l=at(86 * side, 44, -190), foot_r=at(-70 * side, 40, -200), toes_l=q @ turn(80), toes_r=q @ turn(84),
                knee_l=q @ A([.5, -.5, 1]), knee_r=q @ A([-.4, -.5, 1]), prop=at(-210, 26, 150), prop_way=q @ A([.9, 0, .4]),
                hand_l=at(150 * side, 22, 150), hand_r=at(-150 * side, 22, 120), elbow_l=q @ A([1, .4, -.2]), elbow_r=q @ A([-1, .4, -.2]))


def dying():
    stoop = pose(blood=True, **{**GONE, "pelvis": (0, 330, -60), "hips": turn(44), "chest": turn(66), "head": turn(70), "prop": (-60, 26, 190),
                                "prop_way": (.9, 0, .4), "hand_l": (120, 200, 120), "hand_r": (-120, 190, 130), "foot_l": (96, 0, 30),
                                "foot_r": (-90, 0, 0)})
    return choking() + [stoop, curled()]


def remains(yaw=0.0):
    w = pose(**Poses.lying(yaw, .3))
    kit.strew(RIG, w, yaw, .86)
    ruin(RIG, w, yaw)
    return w


def sequences():
    a, b, c, d = Poses.stride()
    lean = {**READY, "hips": turn(7, -4), "chest": turn(9, -8)}
    run = [pose(**{**lean, **legs}) for legs in (a, b, c, d, {**a, "pelvis": (0, 430, 0)})]
    burst = bursting(RIG, pose, remains(), 7)[1:]
    kick = {**AIM, "prop": (-10, 676, 194), "prop_way": (0, .16, 1), "chest": turn(-2, -4)}
    dead = [curled(0), curled(180, -1), curled(60, 1, 8), curled(240, -1, 8)]
    return {0: ("running", run), 1: ("dying", dying()), 2: ("dying (hard)", choking() + burst), 3: ("dead", dead),
            4: ("dead (hard)", [remains(), remains(140)]),
            5: ("firing", [pose(**READY), pose(**kick, flash=1.0), pose(**AIM)]), 6: ("standing", [pose(**READY)]), 9: ("teleporting in", 6),
            10: ("being hit", [pose(**{**Poses.HIT, "prop": (-90, 640, 150), "prop_way": (-.5, .7, .4)})]), 11: ("assimilated, exploding", burst),
            13: ("firing a charge", [pose(**AIM), pose(**kick, flash=1.3)])}


def emblem(p, n, ao, edge):
    q = p - (S + kit.A(WHO.body.arm) * 46 + [27, 8, 0])
    r = np.hypot(q[:, 1], q[:, 2])
    return np.where(r > 12.5, .25, np.where(np.abs(r - 7) < 1.8, .35, .9))


MATERIALS = [
    Material(8, kit.level(twill, 0, .72), gloss=.22, relief=.45),
    Material(8, kit.lacquer, gloss=lambda v: .45 + .3 * v, relief=.4),
    Material(0, leather, gloss=.45, relief=.5),
    Material(9, skin, gloss=.34, relief=.4),
    Material(0, eyes, gloss=.95, relief=0),
    Material(0, kit.level(kit.metal, .28, 1), gloss=.55, relief=.5),
    Material(3, kit.level(kit.eye, .3, 1), glow=.7, gloss=.9, relief=0),
    Material(0, kit.level(kit.metal, .02, .55), gloss=.45, relief=.5),
    Material(3, kit.wet, gloss=.7),
    Material([[(80, 90, 255), (190, 200, 255), (255, 255, 255)]] * 4, kit.bright, glow=1.0, gloss=.1),
    Material(7, kit.horn, gloss=.4),
    Material(0, kit.level(kit.wet, .2, .8), gloss=.35),
    Material(1, kit.level(kit.eye, .1, .6), gloss=1.0, relief=0),
    Material(0, kit.level(twill, 0, .26), gloss=.25, relief=.45),
    Material(1, emblem, gloss=.4, relief=0),
]

if __name__ == "__main__":
    Creature("vacsuit", "The crew in vacuum suits", 13, RIG, parts, sequences(), MATERIALS, scale=1.06,
             stays="Teleporting out (8) and the sparks (7, 12) stay sprites.", detail=1.15).main()
