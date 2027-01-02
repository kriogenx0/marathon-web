"""The crew in vacuum suits, modelled after their sprites (Shapes collection 13)."""
import numpy as np

import falls
import kit
from kit import A, Burst, Creature, Material, chain, loft_y, noise, scatter, sides, smooth, tear
from people import Figure, Poses, bursting, leather, ribs, ruin
from rig import Part, turn, unit
from sdf import both, box, bump, cone, cut, cyl, ellipsoid, place, union

CLOTH, ARMOUR, RUBBER, SKIN, EYE, GUN, LAMP, PACK, GORE, FLASH, BONE, FOAM, GLASS, LEGS, BADGE, BOOT, BROWN, HIPS = range(18)

GUN_AT = A([560.0, 420, 0])
MUZZLE = Burst("Flash", 9, GUN_AT + [0, 122, 24], forward=-.1)
WHO = Figure(MUZZLE.bones("Gun") | {"Blood": ("Head", (0, 726, 50))}, at=GUN_AT)
RIG, BODY, ARM = WHO.rig, WHO.body, WHO.arm
K, F, S, E, W = (WHO.human.joint[n + "L"] for n in ("Shin", "Foot", "UArm", "LArm", "Hand"))
HEAD = A([0, 763.0, 23])


# ---- shapes ----

def dome():
    at = HEAD
    return union(ellipsoid((46, 54, 60), at + [0, 6, 0]), loft_y([(at[1] - 57, 33, 42, at[2] + 6), (at[1] - 32, 42, 56, at[2] + 6), (at[1], 46, 59, at[2] + 1)]), k=12)


def helmet():
    """A close shell with a guard over the chin, open from the cheekbones to the brow."""
    at = HEAD
    shell = dome()
    face = both(place(box((28, 27, 60), r=16), at=at + [0, -3, 60]), lambda p: at[2] + 8 - p[:, 2])
    hollow = ellipsoid((42, 50, 57), at + [0, 0, 4])
    brow = both(lambda p: np.abs(face(p) - 4) - 4, lambda p: np.abs(shell(p)) - 3.6)
    ridge = both(chain([at + [0, 38, 44], at + [0, 60, 0], at + [0, 40, -47]], [7, 8, 7], 10), lambda p: at[2] - 70 - p[:, 2])
    slits = [box((2.2, 8, 5), at + [x, -44, 60], r=1) for x in (-13, -4.5, 4.5, 13)]
    return union(cut(shell, face, hollow, *slits, k=2), brow, ridge, k=4)


def ears():
    """Grey discs over the ears, and the dark shell that covers the back of the head."""
    at = HEAD
    discs = [union(place(cyl(18, -5, 5, r=4, axis=0), at=at + [x * 48, -2, 0]), place(cyl(9, -7, 7, r=3, axis=0), at=at + [x * 49, -2, 0]), k=1) for x in (-1, 1)]
    shell = dome()
    nape = both(lambda p: shell(p) - 2.6, lambda p: p[:, 2] - at[2] + 20 - .25 * (p[:, 1] - at[1]), lambda p: p[:, 1] - at[1] - 50)
    grooves = [box((2, 60, 40), at + [x, 0, -62], r=1) for x in (-19, 0, 19)]
    return union(cut(nape, *grooves, k=2), *discs, k=2)


def visor():
    """Clear, over the whole face."""
    return both(lambda p: np.abs(ellipsoid((43.5, 52, 61.5), HEAD + [0, 0, 3])(p)) - 1.6, place(box((31, 30, 60), r=16), at=HEAD + [0, -3, 60]))


def lamp():
    return ellipsoid((8, 8, 11), HEAD + [0, 61, 20])


def neck_ring():
    """The thick collar, that comes down to a point on the chest."""
    down = lambda p: p[:, 1] + .30 * np.maximum(p[:, 2] - 18, 0) - .0016 * p[:, 0] ** 2
    ring = both(loft_y([(640, 70, 60, 16), (674, 62, 55, 14), (702, 51, 48, 16), (714, 45, 46, 20)]), lambda p: np.abs(down(p) - 696) - 20)
    grooves = [lambda p, y=y: np.maximum(np.abs(down(p) - y) - 2, -(ring(p) + 4)) for y in (690, 702)]
    return cut(ring, loft_y([(610, 40, 40, 18), (730, 39, 41, 20)]), *grooves, k=2)


def strip():
    """The orange light on the collar."""
    return box((19, 3.5, 5), (0, 676, 69), r=2)


def pauldron():
    """A plate over the shoulder that goes on down to the breast."""
    plate = place(loft_y([(-20, 45, 47), (6, 45, 46), (24, 35, 39), (35, 15, 25)], power=2.8), at=S + [2, 2, 2], rz=-24)
    under = place(loft_y([(-44, 40, 42), (2, 39, 41), (20, 26, 31)], power=2.8), at=S + [2, -2, 2], rz=-24)
    return cut(plate, under, k=2)


def guard():
    """A plate on the outside of the forearm that flares out past the elbow."""
    out = unit([1, .35, .1])
    out = A(unit(out - ARM * (out @ ARM)), np.float32)
    wide, thin = E - ARM * 30, E + ARM * 62
    shell = both(cone(wide, thin, 41, 30), lambda p: -cone(wide - ARM * 6, thin + ARM * 6, 36.5, 25.5)(p))
    along = lambda p: (p - A(E, np.float32)) @ A(ARM, np.float32)
    return both(shell, lambda p: 4 - (p - A(E, np.float32)) @ out, lambda p: np.abs(along(p) - 16) - 45)


def shin_guard():
    """A flat, ridged plate in front of the shin, held off by a bracket."""
    at = K + [2, -16, 40]
    plate = place(cut(union(box((25, 58, 5), r=3), box((13, 57, 9), r=4), k=5), box((40, 90, 5), (0, 0, -7)), k=1), at=at, rx=-5)
    return union(plate, box((8, 6, 14), at + [0, 24, -12], r=3), box((8, 6, 16), at + [0, -28, -14], r=3), k=3)


def legs():
    """Smooth, ribbed armour close around thigh and shin, open at the groin in a V."""
    x0 = K[0]
    round_ = lambda p: np.arctan2(p[:, 2] - 6, np.abs(p[:, 0]) - x0 + 1e-3)
    ribs_ = lambda p: 3.8 * np.abs(np.sin(round_(p) * 3)) ** .6 * smooth(8, 24, np.abs(p[:, 1] - 247)) - 1.6
    shape = bump(lambda p: WHO.loose(p) - 5.6, ribs_)
    rings = [both(lambda p, y=y: np.abs(p[:, 1] - y) - 3, lambda p: WHO.loose(p) - 7.6) for y in (238, 252)]
    out = both(shape, lambda p: p[:, 1] - 384 - .95 * np.abs(p[:, 0]), lambda p: 120 - p[:, 1], lambda p: np.abs(p[:, 0]) - 125)
    return union(out, *[both(q, lambda p: np.abs(p[:, 0]) - 125) for q in rings], k=1.5)


def boots():
    """Smooth, up over half the shin, with a round toe cap and a sole."""
    foot = A([F[0] * 1.1, 21, 52], np.float32)
    here = lambda p: np.stack([np.abs(p[:, 0]), p[:, 1], p[:, 2]], 1).astype(np.float32)
    toes = lambda p: ellipsoid((29, 23, 40), (0, 0, 0))(here(p) - foot)
    leg = lambda p: WHO.loose(p) - 8.0 - 3 * smooth(80, 0, p[:, 1])
    shape = union(leg, toes, k=12)
    shaft = both(shape, lambda p: p[:, 1] - 152 - .2 * p[:, 2], lambda p: 7 - p[:, 1])
    rim = both(lambda p: np.abs(p[:, 1] - 148 - .2 * p[:, 2]) - 4.5, lambda p: shape(p) - 2.2)
    flat = lambda p: shape(np.stack([p[:, 0], np.full(len(p), 20.0), p[:, 2]], 1)) - 2.4
    return union(shaft, rim, both(flat, lambda p: np.abs(p[:, 1] - 6) - 7), k=1.6)


def clasp():
    """A pale plate at the top of the boot, in front."""
    return both(lambda p: WHO.loose(p) - 12, lambda p: np.abs(p[:, 1] - 146) - 13, lambda p: 6 - p[:, 2], lambda p: np.abs(np.abs(p[:, 0]) - K[0]) - 17)


def groin():
    """The dark plate over the hips, front and back."""
    shape = lambda p: WHO.loose(p) - 7.5
    return both(shape, lambda p: p[:, 1] - 470, lambda p: 388 + .95 * np.abs(p[:, 0]) - p[:, 1] - 34 * smooth(4, -16, p[:, 2]), lambda p: np.abs(p[:, 0]) - 110)


def waist():
    """Black rubber rings between the breastplate and the belt."""
    shape = lambda p: WHO.loose(p) - 7.5
    rings = lambda p: 2.6 * np.abs(np.cos((p[:, 1] - 500) * np.pi / 19)) - 1.3
    return both(bump(shape, rings), lambda p: np.abs(p[:, 1] - 525) - 38, lambda p: np.abs(p[:, 0]) - 100)


def breast():
    """Armour over the chest and the back, down to a point in front."""
    low = lambda p: 552 + .30 * np.abs(p[:, 0]) - 12 * smooth(10, 50, p[:, 2]) - p[:, 1]
    shell = union(lambda p: WHO.loose(p) - 8.5, ellipsoid((62, 40, 24), (0, 616, 60)), k=16)
    shell = both(shell, low, lambda p: p[:, 1] - 690, lambda p: np.abs(p[:, 0]) - 118)
    edge = both(lambda p: np.abs(low(p) + 4) - 4, lambda p: WHO.loose(p) - 11, lambda p: np.abs(p[:, 0]) - 90)
    seam = [both(lambda p, a=a: np.abs(a * p[:, 0] - (p[:, 1] - 548) * .55) - 1.8, lambda p: 30 - p[:, 2], lambda p: p[:, 1] - 640) for a in (-1, 1)]
    seam = [both(q, lambda p: -(WHO.loose(p) - 5)) for q in seam]
    armholes = [place(cyl(38, -30, 60, axis=0), at=S * [x, 1, 1] + [x * 10, -6, 0]) for x in (-1, 1)]
    return cut(union(shell, edge, k=2), *seam, *armholes, k=3)


def pouches():
    """Brown, on the front of the belt."""
    out = []
    for a in (.55, -.55):
        way = A([np.sin(a), 0, np.cos(a)])
        far = np.linspace(20, 130, 221)
        d = far[np.argmax(WHO.loose(A([0, 484, 10.0]) + far[:, None] * way) > 9)]
        at = A([0, 482, 10.0]) + way * (d + 7)
        out += [place(box((13, 17, 9), r=4), at=at, ry=np.degrees(a)), place(box((14, 6, 10.5), r=2.5), at=at + [0, 11, 0], ry=np.degrees(a))]
    return union(*out, k=1)


def belt():
    shape = lambda p: both(lambda q: WHO.loose(q) - 9.5, lambda q: np.abs(q[:, 0]) - 105)(p)
    return union(both(shape, lambda p: np.abs(p[:, 1] - 484) - 12), box((15, 12, 4), (0, 484, 74), r=3), k=1.6)


def pack():
    """The air supply: a frame with three bottles."""
    frame = union(box((44, 59, 18), (0, 614, -46), r=9), box((28, 13, 20), (0, 546, -38), r=8), k=6)
    return cut(frame, *[box((9.5, 41, 10), (x, 620, -67), r=3) for x in (-28, 0, 28)], k=2)


def bottles():
    return union(*[box((w, 38, 8), (x, 620, -59), r=5) for x, w in ((-28, 7), (0, 14), (28, 7))], k=0)


def _outward():
    """What faces out from the raised upper arm, in the rest pose."""
    a = unit(A(ARM, float))
    out = BODY.pose(RIG, **READY)["UArmL"][0].T @ A([1, .15, .1], float)
    return unit(out - a * (out @ a))


def badge():
    out = _outward()
    return cyl_along(S + ARM * 62 + out * 27, out, 16, 5)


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
    hang = WHO.hang
    foam = kit.lumps((0, 590, 10), 1.25, FOAM, spread=.8)
    face = both(WHO.head(), lambda p: 26 - p[:, 2], lambda p: 712 - p[:, 1])
    return [
        Part(both(WHO.suit(), lambda p: np.where(np.abs(p[:, 0]) < 105, 565, 300) - p[:, 1]), CLOTH, hang, voxel=3.8, keep=.18),
        Part(legs(), LEGS, hang, voxel=3.0, keep=.2),
        Part(boots(), BOOT, hang, voxel=3.0, keep=.2),
        Part(clasp(), PACK, WHO.human.hang("ShinL", "ShinR"), voxel=2.8, keep=.24),
        *two(shin_guard(), ARMOUR, "Shin", voxel=2.8, keep=.24),
        Part(WHO.gauntlets(), RUBBER, WHO.human.hang("LArmL", "LArmR"), voxel=2.8, keep=.2),
        *[Part(WHO.glove(s), RUBBER, hang, voxel=1.6, keep=.2) for s in "LR"],
        *two(guard(), ARMOUR, "LArm", voxel=3.0, keep=.22),
        *two(pauldron(), ARMOUR, "Chest", voxel=3.4, keep=.2),
        *two(badge(), BADGE, "UArm", voxel=2.6, keep=.4),
        Part(breast(), ARMOUR, "Chest", voxel=3.4, keep=.2),
        Part(waist(), RUBBER, WHO.human.hang("Pelvis", "Chest"), voxel=3.0, keep=.2),
        Part(neck_ring(), RUBBER, "Chest", voxel=3.4, keep=.2),
        Part(belt(), RUBBER, WHO.human.hang("Pelvis", "Chest"), voxel=3.0, keep=.22),
        Part(pouches(), BROWN, WHO.human.hang("Pelvis", "Chest"), voxel=2.6, keep=.24),
        Part(groin(), HIPS, hang, voxel=3.4, keep=.22),
        Part(pack(), PACK, "Chest", voxel=3.6, keep=.2),
        Part(bottles(), GUN, "Chest", voxel=3, keep=.24),
        Part(helmet(), ARMOUR, "Head", voxel=2.6, keep=.18),
        Part(ears(), PACK, "Head", voxel=2.6, keep=.3),
        Part(strip(), LAMP, "Chest", voxel=2.6, keep=.4),
        Part(visor(), GLASS, "Head", voxel=2.4, keep=.22),
        Part(lamp(), LAMP, "Head", voxel=2.6, keep=.3),
        Part(face, SKIN, "Head", voxel=1.5, keep=.17, fine=2.0, scene=False),
        Part(WHO.eyes(), EYE, "Head", voxel=1.3, keep=.3, fine=3.0),
        Part(both(ellipsoid((36, 44, 20), HEAD + [0, -4, 38])), GORE, "Blood", voxel=4, keep=.2, scene=False),
        Part(fusion_pistol(), GUN, "Gun", voxel=2.8, keep=.18),
        *MUZZLE.parts(FLASH, 44, 8, voxel=3, keep=.25),
        *kit.gore((0, 590, 10), .8, GORE, pool=(kit.stains(.45), GORE)), *foam,
        Part(ribs(), BONE, "Ribs", voxel=3.6, keep=.2, scene=False),
    ]


# ---- poses ----

def pose(flash=0.0, gores=None, apart=(), blood=False, **body):
    w = WHO.pose(**body)
    if blood:
        kit.carry(RIG, w, "Blood")
    else:
        kit.put_away(RIG, w, "Blood")
    MUZZLE.place(RIG, w, flash, 14)
    kit.put_away(RIG, w, "Ribs")
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


READY = {**Poses.HUMAN_READY, "prop": (-66, 716, 134), "prop_way": (-.14, .95, .30), "foot_l": (62, 0, -34), "foot_r": (-58, 0, 40),
         "toes_l": turn(0, 10), "toes_r": turn(0, -14)}
AIM = {**Poses.HUMAN_AIM, **{k: READY[k] for k in ("foot_l", "foot_r", "toes_l", "toes_r", "pelvis")}, "prop": (-10, 690, 262)}
GONE = dict(foot_l=(56, 0, 6), foot_r=(-52, 0, -18), toes_l=turn(0, 16), toes_r=turn(0, -14), knee_l=(.2, 0, 1), knee_r=(-.2, 0, 1),
            elbow_l=(1, -.8, -.2), elbow_r=(-1, -.8, -.2))


def choking():
    """The gun falls, the hands go to the throat."""
    return [
        pose(**{**GONE, "pelvis": (0, 430, -26), "chest": turn(-3), "prop": (-60, 430, 170), "prop_way": (-.2, .3, .9), "hand_l": (64, 700, 120),
                "hand_r": (-40, 640, 130)}),
        pose(**{**GONE, "pelvis": (0, 428, -26), "chest": turn(-4), "prop": (-52, 200, 180), "prop_way": (-.1, -.7, .6), "hand_l": (62, 720, 90),
                "hand_r": (-62, 700, 100)}),
        pose(blood=True, **{**GONE, "pelvis": (0, 424, -30), "chest": turn(2), "head": turn(6), "prop": (-40, 36, 190), "prop_way": (.9, .0, .4),
                            "hand_l": (56, 740, 70), "hand_r": (-56, 734, 74)}),
        pose(blood=True, **{**GONE, "pelvis": (0, 402, -46), "hips": turn(14), "chest": turn(22, 6), "head": turn(34), "prop": (-40, 26, 190),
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
    stoop = pose(blood=True, **{**GONE, "pelvis": (0, 330, -86), "hips": turn(44), "chest": turn(66), "head": turn(70), "prop": (-60, 26, 190),
                                "prop_way": (.9, 0, .4), "hand_l": (120, 200, 120), "hand_r": (-120, 190, 130), "foot_l": (96, 0, 30),
                                "foot_r": (-90, 0, 0)})
    return choking() + [stoop, curled()]


def choked(mesh):
    """Other ways to choke to death: it topples off its knees to either side, or falls on its face."""
    body = falls.Body(RIG, mesh, BODY, pose, loose=["Blood"])
    gun = {"prop": (-40, 26, 190), "prop_way": (.9, 0, .4)}
    throat = lambda at, q: {"hand_l": at + q @ A([44, -18, 72]), "hand_r": at + q @ A([-46, -26, 72]), "elbow_l": q @ A([.45, -.9, .7]), "elbow_r": q @ A([-.45, -.9, .7])}

    def held(args):
        """With both hands at its throat still."""
        r, at = pose(**args)["Head"]
        return {**args, **throat(at, r)}

    start = {"gores": "bleed", **GONE}
    kneel = held({k: v for k, v in body.forward(start, {})[2].items() if not k.startswith(("hand", "elbow"))} | {"chest": turn(16, 6), "head": turn(8, 10)})
    out = []
    for side, tuck in ((-1, 1.0), (1, .3)):
        last = held(body.settle(**{**GONE, **body.on_side(side, 74 if side < 0 else 62, yaw=-14 * side, tuck=tuck)}))
        both = set(kneel) & set(last) - {"gores"}
        mid = kit.between({k: kneel[k] for k in both}, last, .45)
        mid["pelvis"] = mid["pelvis"] * [1, 1.15, 1]
        out.append(choking()[:3] + [pose(blood=True, **{**key, **gun, "gores": "lie" if key is last else "bleed"}) for key in (kneel, mid, last)])
    last = body.settle(**{**GONE, **body.prone(-1, 50, 1)})
    lunge = body.forward(start, {})[3]
    out.append(choking()[:3] + [pose(blood=True, **{**key, **gun}) for key in (kneel, lunge, last)])
    return [body.above_ground(die(keys)) for keys in out]


def others(mesh):
    """Its other deaths, and the body that each leaves."""
    ways = choked(mesh) + [falls.spun(die(choking() + [dying()[4], curled(0, -1)]), 50)]
    burst = falls.scattered(RIG, sequences()[2][1])
    return {1: ways, 3: falls.last_of(ways), 2: burst, 4: falls.last_of(burst)}


def remains(yaw=0.0):
    w = pose(**Poses.human_lying(yaw, .3))
    kit.strew(RIG, w, yaw, .86)
    ruin(RIG, w, yaw, kept=())
    return w


def die(keys):
    """The pistol falls out of the hand and is lost from sight."""
    out = kit.play(RIG, pose(**READY), keys, 3, gush=(9, 10))
    for w in out[13:]:
        kit.put_away(RIG, w, "Gun")
    return out


def shoot(ticks, at, step=1):
    """The arms come down and out, the shot goes off level at a tick, and its recoil throws
    the pistol up and back, through the arms into the shoulders. Then they settle."""
    out = []
    for t in np.arange(0, ticks + 1, step):
        level = float(kit.smooth(0, 5.5, t) * kit.smooth(ticks + .5, ticks - 4, t))
        since = t - at - 1
        kick = float(kit.smooth(0, 2, since) * np.exp(-max(since - 2, 0) / 5.0)) if since > 0 else 0.0
        body = kit.between(READY, AIM, level)
        # Held back for long, a charge makes the pistol tremble.
        shake = 2.2 * max(t - 8, 0) / at * (t < at) if at > 6 else 0
        body["prop"] = body["prop"] + A([shake * np.sin(t * 2.1), 30 * kick + shake * np.sin(t * 3.3), -46 * kick])
        body["prop_way"] = unit(body["prop_way"]) + A([0, .46, 0]) * kick
        body["chest"] = turn(-9 * kick) @ body["chest"]
        body["head"] = turn(-5 * kick) @ body["head"]
        body["hips"] = turn(-3 * kick) @ body["hips"]
        body["pelvis"] = body["pelvis"] + A([0, -3, -9]) * kick
        out.append(pose(**body, flash=1.0 if at <= t <= at + 1 else 0.0))
    return out


def sequences():
    a, b, c, d = Poses.stride()
    lean = {**READY, "hips": turn(7, -4), "chest": turn(9, -8)}
    run = [pose(**{**lean, **legs}) for legs in (a, b, c, d, {**a, "pelvis": (0, 430, -26)})]
    fall = die(dying())
    burst = die(choking() + bursting(RIG, pose, remains(), 7, kept=())[1:])
    return {0: ("running", run), 1: ("dying", fall), 2: ("dying (hard)", burst), 3: ("dead", [fall[-1]] * 4),
            4: ("dead (hard)", [burst[-1]] * 2), 5: ("firing", shoot(18, 6)), 6: ("standing", [pose(**READY)]), 9: ("teleporting in", 6),
            10: ("being hit", [pose(**{**Poses.HIT, "prop": (-90, 640, 150), "prop_way": (-.5, .7, .4)})]),
            11: ("assimilated, exploding", burst[12:]), 13: ("firing a charge", shoot(120, 60, 2))}


def emblem(p, n, ao, edge):
    """The Marathon's sign: a ring around a dot, white on blue."""
    out = _outward()
    q = p * np.where(p[:, :1] < 0, A([[-1, 1, 1]]), 1) - (S + ARM * 62)
    r = np.linalg.norm(q - (q @ out)[:, None] * out, axis=1)
    return np.where(r > 13.5, .95, np.where((r < 4) | (np.abs(r - 8.5) < 1.8), .95, .35))


def plate(p, n, ao, edge):
    """Smooth enamelled armour, paler on its edges, a few scuffs."""
    v = .50 + .10 * (noise(p * .02, 1) - .5) + .06 * (noise(p * .35, 2) - .5)
    return (v + .45 * np.clip(edge - .45, 0, 1)) * (.25 + .75 * ao ** 1.2)


def ridged(p, n, ao, edge):
    """The same, dark in the grooves between the ribs of the legs."""
    groove = 1 - np.abs(np.sin(np.arctan2(p[:, 2] - 6, np.abs(p[:, 0]) - K[0] + 1e-3) * 3)) ** .5
    return plate(p, n, ao, edge) * (1 - .75 * groove * smooth(8, 24, np.abs(p[:, 1] - 247)))


# A fair skin, from shadow to shine.
SKIN_TONES = [[(38, 16, 13), (96, 50, 40), (152, 92, 74), (196, 134, 110), (224, 170, 146), (244, 206, 186)]] * 4

MATERIALS = [
    Material(0, kit.level(WHO.cloth, 0, .55), gloss=.2, relief=.3, grain=.08),
    Material(8, kit.level(plate, 0, .68), gloss=lambda v: .34 + .25 * v, relief=.3, grain=.4),
    Material(0, leather, gloss=.42, relief=.4, grain=.3),
    Material(SKIN_TONES, WHO.skin, glow=kit.HUMAN, gloss=.25, relief=.15, grain=.05),
    Material(0, WHO.iris, glow=kit.HUMAN, gloss=.95, relief=0),
    Material(0, kit.level(kit.metal, .40, .92), gloss=.35, relief=.4, grain=.35),
    Material([[(150, 40, 10), (235, 90, 30), (255, 150, 90)]] * 4, kit.level(kit.eye, .1, .7), glow=.6, gloss=.9, relief=0),
    Material(0, kit.level(kit.metal, .06, .62), gloss=.45, relief=.5),
    Material([kit.BLOOD[c] for c in ("red", "red", "red", "yellow")], kit.level(kit.wet, .1, .9), gloss=.7),
    Material([[(80, 90, 255), (190, 200, 255), (255, 255, 255)]] * 4, kit.bright, glow=1.0, gloss=.1),
    Material(7, kit.horn, gloss=.4),
    Material(0, kit.level(kit.wet, .2, .8), gloss=.35),
    Material([[(120, 130, 135), (190, 200, 205), (240, 245, 250)]] * 4, kit.level(kit.eye, .1, .6), gloss=kit.GLASS, relief=0),
    Material(8, kit.level(ridged, 0, .95), gloss=lambda v: .30 + .25 * v, relief=.3, grain=.3),
    Material(1, emblem, gloss=.4, relief=0),
    Material(8, kit.level(plate, 0, .42), gloss=.4, relief=.4, grain=.4),
    Material([[(12, 8, 3), (52, 36, 16), (98, 72, 38), (150, 118, 72)]] * 4, leather, gloss=.3, relief=.4, grain=.3),
    Material(0, kit.level(kit.metal, .04, .34), gloss=.35, relief=.4, grain=.3),
]

if __name__ == "__main__":
    Creature("vacsuit", "The crew in vacuum suits", 13, RIG, parts, sequences(), MATERIALS, others=others, scale=1.06,
             stays="Teleporting out (8) and the sparks (7, 12) stay sprites.", detail=1.09,
             flash=(MUZZLE, (1.1, 1.25, 1.9), 280)).main()
