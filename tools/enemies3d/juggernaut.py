"""The juggernaut, modelled after its sprites (Shapes collection 2)."""
import numpy as np

import kit
from kit import A, Burst, Creature, Material, chain, loft_y, rest, sides
from rig import Part, Skeleton, turn, unit
import sdf
from sdf import both, box, cone, cut, ellipsoid, place, torus, union

BODY, DARK, TIP, LIGHT, EYE, TEETH, RING, FLASH = range(8)

# ---- bones ----

HEAD_AT, POD_AT = A([0, 1480, 250]), A([430, 1300, -60])
ARM_AT, DISC_AT, HATCH_AT = A([690, 640, 60]), A([395, 335, -150]), A([700, 1470, -230])
MUZZLES = {s: Burst("Flash" + s, 7, ARM_AT * [k, 1, 1] + [0, -40, 900], fold=(0, 0, 1), forward=-.2) for s, k in (("L", 1), ("R", -1))}
BONES = {"Scrap": (None, (0, 0, 0)), "Trunk": (None, (0, 900, -300)), "Head": ("Trunk", tuple(HEAD_AT))}
for s, k in (("L", 1), ("R", -1)):
    flip = A([k, 1, 1])
    BONES |= {"Pod" + s: ("Trunk", tuple(POD_AT * flip)), "Hatch" + s: ("Pod" + s, tuple(HATCH_AT * flip)), "Arm" + s: ("Trunk", tuple(ARM_AT * flip)),
              "Disc" + s: ("Trunk", tuple(DISC_AT * flip))} | MUZZLES[s].bones("Arm" + s)
RIG = Skeleton(BONES)
sdf.REACH = 1860
VOXEL = 15

# ---- shapes, for the machine's left; the right is mirrored ----


def crest():
    """The long head: from the top of the back over and down to the teeth."""
    line = [(0, 1500, 60), (0, 1580, 330), (0, 1530, 590), (0, 1370, 780), (0, 1160, 865), (0, 990, 850), (0, 900, 800)]
    skull = chain(line, [120, 138, 142, 140, 132, 108, 70], 40)
    mouth = ellipsoid((74, 46, 60), (0, 960, 930))
    sockets = [ellipsoid((26, 26, 30), at) for at in EYES]
    rim = [chain([(x, 1530, 440), (x, 1400, 640), (x, 1180, 735), (x * .8, 1010, 760)], [40, 46, 42, 26], 14) for x in (-120, 120)]
    return cut(union(skull, *rim, k=20), mouth, *sockets, k=10)


EYES = [(-52, 1110, 978), (52, 1110, 978), (0, 1172, 994)]


def eyes():
    return union(*[ellipsoid((24, 24, 24), A(at) + [0, 0, -4]) for at in EYES])


def teeth():
    return union(*[cone((x, 990, 905 - abs(x) * .3), (x, 938, 900 - abs(x) * .3), 13, 6) for x in (-54, -32, -11, 11, 32, 54)],
                 *[cone((x, 922, 876), (x, 952, 890), 10, 5) for x in (-42, -21, 0, 21, 42)], k=3)


def hoses():
    """Ribbed feelers beside the jaw."""
    out = []
    for path in ([(330, 1010, 380), (290, 1120, 560), (200, 1130, 690), (140, 1060, 740)],
                 [(320, 900, 380), (250, 960, 540), (180, 940, 660), (120, 880, 700)]):
        path = A(path)
        t = np.linspace(0, 3, 13)
        dots = np.stack([np.interp(t, range(4), path[:, i]) for i in range(3)], 1)
        out += [chain(path, [20] * 4, 8)] + [ellipsoid((31, 31, 31), d) for d in dots]
    return union(*out, k=6)


POD = lambda: union(ellipsoid((330, 290, 420), (455, 1330, -10)), ellipsoid((230, 300, 290), (380, 1080, 210)), ellipsoid((250, 210, 270), (575, 1460, -190)), k=150)
HATCH = lambda: place(box((150, 260, 210), r=50), at=HATCH_AT + [-40, 60, 60], rz=-24, rx=-22)


def pod():
    """The shoulder, with a bay for a missile under its hatch."""
    bay = place(ellipsoid((120, 210, 170)), at=HATCH_AT + [-70, 40, 60], rz=-24, rx=-22)
    return cut(POD(), HATCH(), bay, k=8)


def hatch():
    skin = POD()
    return both(lambda p: skin(p) - 10, lambda p: -(skin(p) + 42), HATCH())


def missile():
    way = turn(-20, 0, -14) @ A([0, 1, .35])
    foot = HATCH_AT + [-90, -140, 40]
    return chain([foot, foot + way * 150, foot + way * 220, foot + way * 260], [56, 54, 34, 4], 10)


def trunk():
    back = union(ellipsoid((420, 560, 420), (0, 1010, -470)), ellipsoid((330, 420, 330), (0, 1240, -150)), ellipsoid((330, 420, 250), (0, 620, -560)), k=160)
    neck = cone((0, 1420, 0), (0, 1080, 300), 220, 150)
    channel = ellipsoid((168, 690, 120), (0, 980, -915))
    return cut(union(back, neck, k=80), channel, k=24)


def flanks():
    """Long folds down both sides of the back."""
    return union(*[chain([(x, 1470, -540), (x * 1.35, 1150, -760), (x * 1.2, 760, -800), (x * .7, 420, -720)], [40, 66, 60, 34], 20) for x in (200, 300)], k=24)


def belly():
    spine = chain([(0, 980, 120), (0, 760, 20), (0, 520, -110), (0, 330, -230)], [130, 120, 100, 80], 40)
    ribs = [chain([(x * w, y + 26, z - 60), (x * w * .6, y, z + 40), (0, y - 12, z + 70)], [24, 32, 34], 14)
            for y, z, w in ((720, 90, 270), (600, 20, 250), (480, -50, 220)) for x in (-1, 1)]
    return union(spine, *ribs, k=14)


def strip():
    return both(ellipsoid((140, 640, 130), (0, 950, -790)), lambda p: p[:, 2] + 730)


ARM_LINE = [ARM_AT + [0, 20, -260], ARM_AT + [0, 0, -60], ARM_AT + [0, -20, 260], ARM_AT + [-6, -40, 560], ARM_AT + [-10, -48, 690]]


def arm():
    hull = chain(ARM_LINE, [90, 150, 146, 122, 104], 40)
    strut = chain([ARM_AT + [-20, 100, 60], ARM_AT + [-90, 260, 120], ARM_AT + [-210, 380, 90]], [58, 50, 90], 24)
    joint = ellipsoid((130, 120, 140), ARM_AT + [-190, 260, 160])
    return union(cut(hull, torus(108, 12, ARM_AT + [-10, -46, 680], axis=2), k=8), strut, joint, k=30)


def tip():
    return chain([ARM_AT + [-10, -48, 680], ARM_AT + [-10, -48, 780], ARM_AT + [-10, -46, 900], ARM_AT + [-10, -44, 985]], [100, 88, 48, 8], 14)


FACE = turn(28)  # the discs look forward and a little down


def disc():
    """A thruster: a round shell, hollow in front."""
    shell = ellipsoid((335, 335, 400), (0, 0, -60))
    front = lambda p: p[:, 2] - 40
    hollow = ellipsoid((292, 292, 210), (0, 0, 60))
    return place_in(cut(both(shell, front), hollow, k=14))


def place_in(f):
    r = FACE.astype(np.float32)
    at = DISC_AT.astype(np.float32)
    return lambda p: f((p - at) @ r)


def vanes():
    blades = [chain([(0, 0, -110), (np.sin(a) * 150, np.cos(a) * 150, -70), (np.sin(a) * 285, np.cos(a) * 285, 10)], [54, 26, 12], 12)
              for a in np.radians((200, 235, 160))]
    return place_in(union(*blades, ellipsoid((80, 80, 60), (0, 0, -110)), k=16))


def ring():
    return place_in(torus(288, 13, (0, 0, 30)))


def scrap(seed):
    """What is left of it: a heap of bent plates and struts."""
    r = np.random.RandomState(seed)
    out = []
    for i in range(24):
        a, far = r.uniform(0, 6.28), r.uniform(0, 1) ** .7
        at = (np.cos(a) * far * 560, 30 + (1 - far) * r.uniform(60, 330), np.sin(a) * far * 460)
        spin = dict(rx=r.uniform(-70, 70), ry=r.uniform(0, 180), rz=r.uniform(-70, 70))
        if i % 3:
            curve = ellipsoid((r.uniform(110, 210), 30, r.uniform(80, 170)))
            out.append(place(cut(curve, ellipsoid((230, 30, 200), (0, -22, 0)), k=4), at=at, **spin))
        else:
            out.append(place(cone((-r.uniform(90, 230), 0, 0), (r.uniform(90, 230), 0, 0), 26, 15), at=at, **spin))
    mound = ellipsoid((430, 120, 350), (0, 0, 0))
    return both(union(*out, *([mound] if seed == 1 else []), k=8), lambda p: 2 - p[:, 1])


def parts():
    two = lambda f, m, b, voxel=VOXEL, **kw: sides(RIG, f, m, b, voxel=voxel, **kw)
    out = [
        Part(crest(), BODY, "Head", voxel=12, keep=.26),
        Part(eyes(), EYE, "Head", voxel=7, keep=.3),
        Part(teeth(), TEETH, "Head", voxel=6, keep=.24),
        *two(hoses(), BODY, "Head", voxel=11, keep=.3),
        *two(pod(), BODY, "Pod", keep=.24),
        *two(hatch(), BODY, "Hatch", voxel=12, keep=.24),
        *two(missile(), TEETH, "Pod", voxel=12, keep=.3),
        Part(trunk(), DARK, "Trunk", voxel=18, keep=.24),
        *two(flanks(), DARK, "Trunk", keep=.24),
        Part(belly(), DARK, "Trunk", keep=.28),
        Part(strip(), LIGHT, "Trunk", keep=.2),
        *two(arm(), BODY, "Arm", keep=.26),
        *two(tip(), TIP, "Arm", voxel=11, keep=.24),
        *two(disc(), DARK, "Disc", keep=.24),
        *two(vanes(), BODY, "Disc", voxel=13, keep=.28),
        *two(ring(), RING, "Disc", voxel=9, keep=.24),
    ]
    out += [Part(scrap(1), DARK, "Scrap", voxel=15, keep=.12, scene=False), Part(scrap(2), BODY, "Scrap", voxel=13, keep=.12, scene=False)]
    for burst in MUZZLES.values():
        out += burst.parts(FLASH, 260, 34, voxel=8, keep=.25)
    return out


# ---- poses ----

def pose(flash=0.0, whole=(turn(), (0, 0, 0)), **moves):
    w = rest(RIG, Trunk=whole, **moves)
    for burst in MUZZLES.values():
        burst.place(RIG, w, flash, 80)
    kit.put_away(RIG, w, "Scrap")
    return w


def open_(t):
    """The hatches swing up and out on their outer edge."""
    return {"HatchL": (turn(-38 * t, 0, -74 * t), (150 * t, 210 * t, -60 * t)), "HatchR": (turn(-38 * t, 0, 74 * t), (-150 * t, 210 * t, -60 * t))}


def dying():
    return [pose(whole=(turn(4, 16, 5), (0, -20, 0)), ArmL=turn(10), ArmR=turn(-6)),
            pose(whole=(turn(10, 30, -9), (0, -60, 0)), ArmL=turn(16), ArmR=turn(12), Head=turn(6)),
            pose(whole=(turn(16, 44, 12), (0, -110, 0)), ArmL=turn(24, 0, 8), ArmR=turn(18), Head=turn(12), DiscL=turn(0, 0, 14))]


def blast():
    return pose(whole=(turn(20, 50, 14), (0, -160, 0)), Head=(turn(-30, 10), (0, 190, 170)), PodL=(turn(-10, 20, -40), (240, 130, 0)), PodR=(turn(-20, -10, 50), (-260, 190, -40)),
                ArmL=(turn(40, 30, -30), (210, -90, 140)), ArmR=(turn(-20, -40, 60), (-240, 60, 80)), DiscL=(turn(50, 30), (130, -40, 40)),
                DiscR=(turn(-40, -20, 30), (-120, -20, -80)))


def wreck(yaw=0.0):
    w = pose()
    kit.put_away(RIG, w, "Trunk")
    w["Scrap"] = (turn(yaw=yaw), A([0, 0, 0], float))
    return w


def sequences():
    whole = pose()
    return {0: ("idle", [whole]), 1: ("firing", [pose(), pose(1.0, ArmL=(turn(), (0, 0, -40)), ArmR=(turn(), (0, 0, -40)))]),
            2: ("missile shot", [pose(**open_(.45)), pose(**open_(1)), pose(**open_(1), whole=(turn(-3), (0, 0, -16)))]),
            5: ("dying", dying()), 6: ("exploding", [blast()]), 7: ("teleporting", [whole, whole]), 8: ("dead", [wreck(), wreck(150)])}


def big(surface):
    """The grain of a surface, twice as coarse: it is twice as tall as the others."""
    return lambda p, n, ao, edge: surface(p * .4, n, ao, edge)


MATERIALS = [
    Material(1, kit.level(big(kit.lacquer), .02, 1.12), gloss=lambda v: .25 + .35 * v),
    Material(1, kit.level(big(kit.lacquer), 0, .52), gloss=lambda v: .15 + .5 * v),
    Material(2, kit.level(big(kit.lacquer), .2, 1.1), glow=.25, gloss=.7),
    Material(3, kit.level(big(kit.lacquer), .45, 1.15), glow=.9, gloss=.5),
    Material(2, kit.eye, glow=.5, gloss=.9),
    Material(1, kit.level(kit.horn, .3, 1.1), gloss=.7),
    Material(3, kit.level(kit.bright, 0, .5), glow=.5, gloss=.4),
    Material(0, kit.bright, glow=1.0, gloss=.1),
]

if __name__ == "__main__":
    Creature("juggernaut", "The juggernaut", 2, RIG, parts, sequences(), MATERIALS, stays="Its shots and their flashes (3, 4) stay sprites.", detail=0.9).main()
