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
    """A close shell with a guard over the chin, open from the cheekbones to the brow."""
    at = HEAD + [0, 4, -4]
    shell = union(ellipsoid((49, 56, 58), at + [0, 10, -4]), loft_y([(at[1] - 58, 36, 40, 4), (at[1] - 34, 45, 50, 3), (at[1], 49, 56, -2)]), k=12)
    face = both(place(box((31, 27, 60), r=16), at=at + [0, -2, 60]), lambda p: at[2] + 6 - p[:, 2])
    hollow = ellipsoid((44, 52, 53), at + [0, 4, 0])
    brow = both(lambda p: np.abs(face(p) - 4) - 4, lambda p: np.abs(shell(p)) - 4.5)
    ridge = both(chain([at + [0, 44, 46], at + [0, 66, 0], at + [0, 46, -48]], [9, 10, 9], 10), lambda p: at[2] - 70 - p[:, 2])
    slits = [box((2.5, 8, 20), at + [x, -47, 52], r=1) for x in (-14, -5, 5, 14)]
    return union(cut(shell, face, hollow, *slits, k=2), brow, ridge, k=4)


def ears():
    """Grey discs over the ears, and the dark shell that covers the back of the head."""
    at = HEAD + [0, 4, -4]
    discs = [place(cyl(19, -5, 5, r=4, axis=0), at=at + [x * 48, 0, 0]) for x in (-1, 1)]
    nape = both(ellipsoid((51, 55, 60), at + [0, 0, -5]), lambda p: p[:, 2] - at[2] + 26)
    grooves = [box((2, 60, 40), at + [x, 0, -62], r=1) for x in (-20, 0, 20)]
    return union(cut(nape, *grooves, k=2), *discs, k=2)


def visor():
    """Clear, over the whole face."""
    at = HEAD + [0, 4, -4]
    return both(lambda p: np.abs(ellipsoid((46, 52, 55), at + [0, 8, -1])(p)) - 2, place(box((34, 30, 60), r=16), at=at + [0, -2, 60]))


def lamp():
    return both(ellipsoid((9, 10, 12), HEAD + [0, 74, 22]))


def neck_ring():
    """The thick collar, that comes down to a point on the chest."""
    down = lambda p: p[:, 1] + .30 * np.maximum(p[:, 2], 0) - .0016 * p[:, 0] ** 2
    ring = both(loft_y([(630, 66, 62, -4), (664, 60, 57, -6), (692, 50, 48, -4), (704, 45, 45, 0)]), lambda p: np.abs(down(p) - 688) - 20)
    grooves = [lambda p, y=y: np.maximum(np.abs(down(p) - y) - 2, -(ring(p) + 4)) for y in (682, 694)]
    return cut(ring, loft_y([(610, 40, 40, 0), (715, 40, 40, 0)]), *grooves, k=2)


def strip():
    """The orange light on the collar."""
    return box((19, 3.5, 5), (0, 667, 51), r=2)


def pauldron():
    """A plate over the shoulder that goes on down to the breast."""
    plate = place(loft_y([(-16, 48, 45), (8, 46, 43), (26, 34, 36), (36, 16, 24)], power=2.6), at=S + [6, 4, 2], rz=-24)
    under = place(loft_y([(-40, 43, 40), (4, 40, 38), (22, 26, 28)], power=2.6), at=S + [6, 0, 2], rz=-24)
    return cut(plate, under, k=2)


def glove():
    """Up to the elbow, with rings."""
    a = A(WHO.body.arm)
    shell = cone(E + a * 6, W + a * 4, 26, 18)
    ribs = [both(lambda p, d=d: np.abs((p - A(E, np.float32)) @ A(a, np.float32) - d) - 2.5, lambda p: shell(p) - 2.5) for d in (70, 82)]
    return union(shell, *ribs, k=2)


def guard():
    """A plate on the outside of the forearm that flares out past the elbow."""
    out = unit([1, .35, .1])
    a = A(WHO.body.arm)
    out = A(unit(out - a * (out @ a)), np.float32)
    wide, thin = E - a * 34, E + a * 64
    shell = both(cone(wide, thin, 43, 25), lambda p: -cone(wide - a * 6, thin + a * 6, 38, 20)(p))
    along = lambda p: (p - A(E, np.float32)) @ A(a, np.float32)
    return both(shell, lambda p: 4 - (p - A(E, np.float32)) @ out, lambda p: np.abs(along(p) - 16) - 48)


def shin_guard():
    """A plate in front of the shin, held off by a bracket."""
    at = K + [0, -16, 38]
    plate = both(place(cut(cyl(40, -58, 58, r=3, axis=1), cyl(34, -80, 80, r=0, axis=1), k=1), at=at + [0, 0, -30], rx=-3), lambda p: at[2] - 6 - p[:, 2])
    rib = box((3.5, 50, 4), at + [0, 0, 11], r=3)
    return union(plate, rib, box((9, 7, 13), at + [0, 22, -10], r=3), box((9, 7, 13), at + [0, -26, -12], r=3), k=3)


def leg():
    """Slender and straight, with a seam in front, down into the boot."""
    thigh = union(cone(H + [2, 4, 0], H + [0, -90, 4], 41, 34), cone(H + [0, -90, 4], K + [0, 0, 4], 34, 28), k=14)
    return cut(thigh, chain([H + [6, -20, 46], H + [4, -90, 42], K + [2, 20, 36]], [3.5, 3.5, 3.5], 4), k=5)


def shin():
    return cone(K + [0, 4, 4], F + [0, 40, -2], 28, 24)


def boot():
    shaft = loft_y([(F[1] + 118, 30, 33, -4), (F[1] + 40, 30, 34, -2), (F[1] - 4, 31, 36, 2)], power=2.6)
    shaft = place(shaft, at=(F[0], 0, 0))
    foot = union(ellipsoid((29, 29, 40), F + [0, -14, 8]), ellipsoid((31, 26, 38), F + [2, -22, 50]), k=16)
    sole = both(union(ellipsoid((33, 60, 54), F + [2, -34, 36]), ellipsoid((31, 60, 36), F + [0, -34, -14]), k=14), lambda p: np.abs(p[:, 1] - 8) - 9)
    cuff = both(lambda p: np.abs(p[:, 1] - F[1] - 114) - 6, lambda p: shaft(p) - 4)
    return both(union(union(shaft, foot, k=12), cuff, sole, k=3), lambda p: -p[:, 1])


def groin():
    """The dark plates over the hips, front and back."""
    front = both(ellipsoid((40, 60, 56), (0, 432, 0)), lambda p: .75 * np.abs(p[:, 0]) + (418 - p[:, 1]) - 26)
    back = [ellipsoid((30, 46, 26), (x, 424, -36)) for x in (-24, 24)]
    return union(both(front, lambda p: 12 - p[:, 2]), union(*back, k=10), k=8)


def breast():
    """Armour over the chest and the back."""
    shell = loft_y([(546, 60, 50, 0), (580, 72, 57, 0), (620, 84, 62, -4), (652, 78, 56, -6), (672, 52, 48, -6)], power=2.5)
    seam = [both(lambda p, a=a: np.abs(a * p[:, 0] - (p[:, 1] - 540) * .55) - 2.2, lambda p: -(shell(p) + 4)) for a in (-1, 1)]
    armholes = [place(cyl(41, -30, 40, axis=0), at=S * [x, 1, 1] + [x * 14, -4, 0]) for x in (-1, 1)]
    return cut(shell, *seam, *armholes, k=3)


def pack():
    """The air supply: a frame with three bottles."""
    frame = union(box((44, 59, 17), (0, 604, -66), r=9), box((28, 13, 20), (0, 536, -60), r=8), k=6)
    return cut(frame, *[box((9.5, 41, 10), (x, 610, -86), r=3) for x in (-28, 0, 28)], k=2)


def bottles():
    return union(*[box((w, 38, 8), (x, 610, -78), r=5) for x, w in ((-28, 7), (0, 14), (28, 7))], k=0)


def _outward():
    """What faces out from the raised upper arm, in the rest pose."""
    a = unit(A(WHO.body.arm, float))
    out = BODY.pose(RIG, **READY)["UArmL"][0].T @ A([1, .15, .1], float)
    return unit(out - a * (out @ a))


def badge():
    out = _outward()
    return cyl_along(S + A(WHO.body.arm) * 70 + out * 25, out, 16, 5)


def cyl_along(at, way, radius, half):
    """A disc that faces a way."""
    at, way = A(at, np.float32), A(way, np.float32)

    def f(p):
        t = (p - at) @ way
        return np.maximum(np.linalg.norm(p - at - t[:, None] * way, axis=1) - radius, np.abs(t) - half)
    return f


def fusion_pistol():
    """A thick block with fins and two contacts in front, the barrel along +y."""
    g = GUN_AT
    body = box((18, 52, 34), g + [0, 50, 38], r=5)
    fins = [box((20.5, 3, 32), g + [0, y, 38], r=1.5) for y in (10, 20, 30, 40)]
    rails = [box((20, 50, 5), g + [0, 50, z], r=2) for z in (9, 67)]
    nose = [box((14, 10, 8), g + [0, 104, z], r=2.5) for z in (18, 58)]
    grooves = [box((30, 30, 2.5), g + [0, 74, z], r=1) for z in (24, 38, 52)]
    grip = place(box((9, 13, 27), r=5), at=g + [0, -4, -6], rx=10)
    return union(cut(union(body, *fins, *rails, k=1.5), *[both(c, lambda p: 15 - np.abs(p[:, 0] - g[0])) for c in grooves], k=1), *nose, grip, k=2)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    foam = kit.lumps((0, 590, 10), 1.25, FOAM, spread=.8)
    return [
        *two(leg(), CLOTH, WHO.leg_bones, voxel=4.6, keep=.24),
        *two(shin(), CLOTH, "Shin", voxel=5, keep=.3),
        *two(shin_guard(), ARMOUR, "Shin", voxel=3.4, keep=.22),
        *two(boot(), RUBBER, "Foot", voxel=4, keep=.2),
        *two(WHO.sleeve(), SLEEVE, WHO.arm_bones, voxel=4.2, keep=.24),
        *two(glove(), RUBBER, "LArm", voxel=3.4, keep=.2),
        *two(guard(), ARMOUR, "LArm", voxel=3.2, keep=.22),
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
        Part(ears(), PACK, "Head", voxel=3.2, keep=.2),
        Part(strip(), LAMP, "Chest", voxel=2.6, keep=.4),
        Part(visor(), GLASS, "Head", voxel=2.4, keep=.25),
        Part(lamp(), LAMP, "Head", voxel=2.6, keep=.3),
        Part(both(skull(), lambda p: HEAD[2] - p[:, 2]), SKIN, "Head", voxel=2.4, keep=.17, scene=False),
        Part(eyeballs(), EYE, "Head", voxel=2.2, keep=.35),
        Part(both(ellipsoid((40, 44, 20), HEAD + [0, 0, 40])), GORE, "Blood", voxel=4, keep=.2, scene=False),
        Part(fusion_pistol(), GUN, "Gun", voxel=3, keep=.18),
        *MUZZLE.parts(FLASH, 44, 8, voxel=3, keep=.25),
        *kit.gore((0, 590, 10), .8, GORE, pool=(kit.stains(.45), GORE)), *foam,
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


READY = {**Poses.READY, "prop": (-52, 724, 122), "prop_way": (-.10, .93, .34), "foot_l": (58, 0, -34), "foot_r": (-54, 0, 40), "pelvis": (0, 438, 0),
         "toes_l": turn(0, 10), "toes_r": turn(0, -14)}
AIM = {**Poses.AIM, **{k: READY[k] for k in ("foot_l", "foot_r", "toes_l", "toes_r", "pelvis")}, "prop": (-10, 664, 206)}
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


def die(keys):
    """The pistol falls out of the hand and is lost from sight."""
    out = kit.play(RIG, pose(**READY), keys, 3, gush=(9, 10))
    for w in out[13:]:
        kit.put_away(RIG, w, "Gun")
    return out


def shoot(ticks, at, step=1):
    """The arms come down and out before the shot at a tick, are thrown up by it, and settle."""
    out = []
    for t in np.arange(0, ticks + 1, step):
        level = float(kit.smooth(0, 5.5, t) * kit.smooth(ticks + .5, ticks - 5, t))
        kick = float(kit.smooth(at - 1, at, t) * kit.smooth(at + 6, at + .5, t))
        body = kit.between(READY, AIM, level)
        # Held back for long, a charge makes the pistol tremble.
        shake = 2.2 * max(t - 8, 0) / at * (t < at) if at > 6 else 0
        body["prop"] = body["prop"] + A([shake * np.sin(t * 2.1), 14 * kick + shake * np.sin(t * 3.3), -18 * kick])
        body["prop_way"] = body["prop_way"] + A([0, .2, 0]) * kick
        body["chest"] = turn(-5 * kick) @ body["chest"]
        out.append(pose(**body, flash=1.0 if at <= t <= at + 2 else 0.0))
    return out


def sequences():
    a, b, c, d = Poses.stride()
    lean = {**READY, "hips": turn(7, -4), "chest": turn(9, -8)}
    run = [pose(**{**lean, **legs}) for legs in (a, b, c, d, {**a, "pelvis": (0, 430, 0)})]
    fall = die(dying())
    burst = die(choking() + bursting(RIG, pose, remains(), 7)[1:])
    return {0: ("running", run), 1: ("dying", fall), 2: ("dying (hard)", burst), 3: ("dead", [fall[-1]] * 4),
            4: ("dead (hard)", [burst[-1]] * 2), 5: ("firing", shoot(18, 6)), 6: ("standing", [pose(**READY)]), 9: ("teleporting in", 6),
            10: ("being hit", [pose(**{**Poses.HIT, "prop": (-90, 640, 150), "prop_way": (-.5, .7, .4)})]),
            11: ("assimilated, exploding", burst[12:]), 13: ("firing a charge", shoot(120, 60, 2))}


def emblem(p, n, ao, edge):
    """The Marathon's sign: a ring around a dot, white on blue."""
    out = _outward()
    q = p - (S + A(WHO.body.arm) * 70)
    r = np.linalg.norm(q - (q @ out)[:, None] * out, axis=1)
    return np.where(r > 13.5, .95, np.where((r < 4) | (np.abs(r - 8.5) < 1.8), .95, .35))


MATERIALS = [
    Material(8, kit.level(twill, 0, .5), gloss=.22, relief=.2, grain=.12),
    Material(8, kit.level(kit.lacquer, 0, .66), gloss=lambda v: .30 + .25 * v, relief=.3, grain=.6),
    Material(0, leather, gloss=.42, relief=.5, grain=.6),
    Material(9, skin, gloss=.3, relief=.3, grain=.2),
    Material(0, eyes, gloss=.95, relief=0),
    Material(0, kit.level(kit.metal, .40, .92), gloss=.35, relief=.4, grain=.35),
    Material([[(150, 40, 10), (235, 90, 30), (255, 150, 90)]] * 4, kit.level(kit.eye, .1, .7), glow=.6, gloss=.9, relief=0),
    Material(0, kit.level(kit.metal, .02, .55), gloss=.45, relief=.5),
    Material(3, kit.wet, gloss=.7),
    Material([[(80, 90, 255), (190, 200, 255), (255, 255, 255)]] * 4, kit.bright, glow=1.0, gloss=.1),
    Material(7, kit.horn, gloss=.4),
    Material(0, kit.level(kit.wet, .2, .8), gloss=.35),
    Material(1, kit.level(kit.eye, .1, .6), gloss=1.0, relief=0),
    Material(0, kit.level(twill, 0, .40), gloss=.25, relief=.2, grain=.12),
    Material(1, emblem, gloss=.4, relief=0),
]

if __name__ == "__main__":
    Creature("vacsuit", "The crew in vacuum suits", 13, RIG, parts, sequences(), MATERIALS, scale=1.06,
             stays="Teleporting out (8) and the sparks (7, 12) stay sprites.", detail=1.15,
             flash=(MUZZLE, (1.1, 1.25, 1.9), 280)).main()
