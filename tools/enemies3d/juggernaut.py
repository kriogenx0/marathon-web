"""The juggernaut, modelled after its sprites (Shapes collection 2)."""
import numpy as np

import kit
from kit import A, Creature, Glow, Material, chain, rest, sides, tube
from rig import Part, Skeleton, noise, turn, unit
import sdf
from sdf import both, box, bump, cone, cut, ellipsoid, place, torus, union

BODY, DARK, TIP, LIGHT, EYE, TEETH, RING, SHADE, STRUT, NECK = range(10)

# ---- bones ----

HEAD_AT, POD_AT = A([0, 1480, 250]), A([430, 1300, -60])
ARM_AT, DISC_AT, HATCH_AT = A([690, 640, 60]), A([385, 335, -120]), A([700, 1470, -230])
GLOW = Glow("Glow", (0, 560, 460))
BONES = GLOW.bones() | {"Scrap": (None, (0, 0, 0)), "Trunk": (None, (0, 900, -300)), "Head": ("Trunk", tuple(HEAD_AT))}
for s, k in (("L", 1), ("R", -1)):
    flip = A([k, 1, 1])
    BONES |= {"Pod" + s: ("Trunk", tuple(POD_AT * flip)), "Hatch" + s: ("Pod" + s, tuple(HATCH_AT * flip)), "Lid" + s: ("Pod" + s, tuple(HATCH_AT * flip)),
              "Arm" + s: ("Trunk", tuple(ARM_AT * flip)),
              "Disc" + s: ("Trunk", tuple(DISC_AT * flip))}
RIG = Skeleton(BONES)
sdf.REACH = 1860
VOXEL = 15

# ---- shapes, for the machine's left; the right is mirrored ----


CREST = [(0, 1500, -120), (0, 1590, 80), (0, 1580, 330), (0, 1490, 590), (0, 1360, 735), (0, 1200, 820), (0, 1010, 850), (0, 860, 795), (0, 745, 680)]
WIDE = A([.5, 1, 1], np.float32)


LINE = tube(A(CREST) * WIDE, [48, 58, 64, 67, 67, 64, 58, 46, 24])


def skull(p):
    """Twice as wide as it is deep: a long shield, bent over forwards."""
    return LINE(p * WIDE)


def crest():
    """The long head: from the top of the back over and down to the jaw."""
    mouth = ellipsoid((78, 62, 40), (0, 962, 922))
    sockets = [ellipsoid((25, 28, 30), at) for at in EYES]
    chin = ellipsoid((70, 60, 70), (0, 860, 800))
    return cut(union(skull, chin, k=30), mouth, *sockets, k=8)


EYES = [(-50, 1128, 884), (50, 1128, 884), (0, 1186, 876)]


def eyes():
    return union(*[ellipsoid((21, 24, 22), A(at) + [0, 0, -4]) for at in EYES])


def throat():
    """What the head hides: a black web between it and the body."""
    return tube([(0, 1500, 330), (0, 1390, 560), (0, 1210, 680), (0, 1040, 720), (0, 890, 680)], [96, 106, 100, 80, 50])


def teeth():
    """Two rows of pegs."""
    front = lambda x: 850 + 60 * np.sqrt(1 - (x / 125) ** 2) - 12
    return [cone((x, y, front(x)), (x * .97, 962 + 5 * np.sign(y - 962), front(x) + 4), 11, 9) for x in (-62, -37, -12, 12, 37, 62) for y in (1008, 918)]


def hoses():
    """Ribbed feelers beside the jaw."""
    out = []
    for path in ([(310, 1030, 500), (300, 1110, 610), (225, 1125, 710), (120, 1050, 770)],
                 [(270, 790, 480), (255, 865, 600), (195, 890, 690), (100, 850, 740)]):
        t = np.linspace(0, 3, 10)
        dots = np.stack([np.interp(t, range(4), A(path)[:, i]) for i in range(3)], 1)
        out += [chain(path, [13] * 4, 8)] + [ellipsoid((31, 31, 31), d) for d in dots]
    return union(*out, k=2)


POD = tube([(420, 1050, 370), (490, 1240, 130), (530, 1395, -170), (535, 1430, -350)], [190, 268, 254, 190])
# The hatch, as seen from the front: its corners, in order.
PANEL = A([[742, 1455], [628, 1296], [340, 1505], [432, 1612]], float)


def panel(grow=0.0):
    """Everything behind that outline, on the upper side of the shoulder."""
    sides_ = []
    for a, b in zip(PANEL, np.roll(PANEL, -1, 0)):
        d = unit(b - a)
        sides_.append((a, A([-d[1], d[0]])))
    inside = np.sign((PANEL.mean(0) - sides_[0][0]) @ sides_[0][1])
    planes = lambda p: np.stack([-inside * ((p[:, :2] - a) @ n) for a, n in sides_])

    def f(p):
        d = planes(p)
        soft = 14 * np.log(np.exp(np.clip(d / 14, -40, 40)).sum(0))
        return np.maximum(soft - grow, 150 - 1.2 * (p[:, 1] - 1302) - p[:, 2])
    return f


def pod():
    """The shoulder, with a bay for a missile under its hatch."""
    seat = both(panel(6), lambda p: -(POD(p) + 40))
    hole = place(ellipsoid((120, 200, 170)), at=HATCH_AT + [-130, -10, 90], rz=-24, rx=-22)
    bay = both(hole, both(panel(-14), lambda p: -(POD(p) + 200)))
    return cut(POD, seat, bay, k=12)


def hatch():
    outline = panel(-3)
    return cut(lambda p: POD(p) - 12, lambda p: POD(p) + 34, lambda p: -outline(p), k=16)


def lobe():
    """A smaller swelling below, that carries the arm on a strut."""
    return union(ellipsoid((165, 128, 165), (405, 905, 350)), cone((500, 880, 370), (585, 700, 330), 44, 34), k=14)


def lid():
    """The hatch when it stands open: a broad plate that rises behind the bay and
    curls forwards above it."""
    across = A([-.8, .6, 0], np.float32)
    line = A([[600, 1480, -150], [645, 1590, -205], [700, 1700, -185], [752, 1780, -80], [792, 1830, 90], [820, 1850, 290]])
    narrow = lambda q: q - np.outer(q @ across, across) * (5 / 6)
    curve = tube(narrow(line), [34, 32, 28, 25, 21, 12])

    def f(p):
        off = (p - line[2]) @ across
        return curve(narrow(p) - np.outer(off ** 2 * .0011, [0, 0, 1]).astype(np.float32))
    return f


def missile():
    return tube([(490, 1400, 20), (505, 1520, 70), (522, 1620, 112), (534, 1700, 142)], [56, 54, 36, 5])


def ridges(p):
    """Long grooves around the light in its back."""
    e = np.hypot(p[:, 0], (p[:, 1] - 940) * .27)
    return -sum(deep * np.exp(-((e - at) / 13) ** 2) for at, deep in ((205, 20), (262, 20), (345, 24))) * kit.smooth(-420, -600, p[:, 2])


def trunk():
    back = union(ellipsoid((500, 580, 440), (0, 960, -480)), ellipsoid((330, 420, 330), (0, 1210, -190)), ellipsoid((330, 400, 250), (0, 620, -560)), k=160)
    return bump(back, ridges)


def neck():
    """The broad front behind the head, flat on its sides."""
    return lambda p: ((np.abs((p - A([0, 1185, 250], np.float32)) / A([256, 385, 300], np.float32)) ** 2.7).sum(1) ** (1 / 2.7) - 1) * 230


def belly():
    """Black, with three broad slats that only show when the shots light them."""
    broad = [ellipsoid((w, 40, 105), (0, y, z)) for y, z, w in ((640, 130, 270), (462, 45, 255), (304, 0, 235))]
    return union(ellipsoid((250, 400, 190), (0, 520, -130)), ellipsoid((230, 150, 200), (0, 790, 140)), *broad, k=16)


def slats():
    """Pale edges that catch the light between the thrusters."""
    return [cone((112, y - 14, z), (240, y + 12, z - 40), 13, 17) for y, z in ((470, 105), (312, 60))] + [cone((130, 760, 330), (205, 800, 330), 20, 30)]


def strip():
    """The green light: a long leaf let into the back."""
    leaf = lambda p: (np.hypot(p[:, 0] / 142, (p[:, 1] - 940) / 625) - 1) * 120
    skin = trunk()
    return both(lambda p: skin(p) - 16, lambda p: -(skin(p) + 30), leaf, lambda p: p[:, 2] + 400)


ARM_LINE = [ARM_AT + [62, 14, -240], ARM_AT + [48, 6, -80], ARM_AT + [30, 0, 180], ARM_AT + [12, -8, 430], ARM_AT + [0, -14, 600]]


def arm():
    hull = tube(ARM_LINE, [96, 142, 146, 124, 98])
    inner = ellipsoid((130, 104, 210), ARM_AT + [-90, 30, 90])
    return both(union(hull, inner, k=50), lambda p: p[:, 2] - ARM_AT[2] - 602)


def tip():
    """A red cone that points inwards."""
    return both(tube([ARM_AT + [2, -13, 560], ARM_AT + [-26, -16, 720], ARM_AT + [-90, -20, 860], ARM_AT + [-160, -24, 965]], [96, 82, 50, 7]),
                lambda p: ARM_AT[2] + 590 - p[:, 2])


FACE = turn(34)  # the discs look forward and a little down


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
    """Pale struts inside, and a scoop on the outer side."""
    fin = cone((30, -200, -10), (20, 0, -70), 62, 6)
    strut = tube([(10, 190, -90), (-30, 40, -100), (-120, -80, -50), (-230, -130, 0)], [30, 34, 28, 14])
    return place_in(union(fin, strut, k=4))


def scoop():
    """A pale cowl on the thruster's outer side."""
    shell = ellipsoid((364, 364, 430), (0, 0, -60))
    core = lambda p: -ellipsoid((312, 312, 376), (0, 0, -60))(p)
    outline = cone((330, 120, -40), (330, -60, -330), 30, 170)
    return place_in(cut(shell, lambda p: -core(p), lambda p: -outline(p), k=22))


def ring():
    return place_in(torus(300, 14, (0, 0, 38)))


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
        Part(crest(), BODY, "Head", voxel=10, keep=.3),
        Part(throat(), SHADE, "Head", voxel=14, keep=.2),
        Part(eyes(), EYE, "Head", voxel=6, keep=.3),
        *[Part(tooth, TEETH, "Head", voxel=7) for tooth in teeth()],
        *two(hoses(), BODY, "Head", voxel=8, keep=.4),
        *two(pod(), BODY, "Pod", voxel=9, keep=.32),
        *two(hatch(), BODY, "Hatch", voxel=8, keep=.5),
        *two(lobe(), BODY, "Pod", keep=.3),
        *two(lid(), BODY, "Lid", voxel=13, keep=.3, scene=False),
        *two(missile(), TEETH, "Lid", voxel=12, keep=.3, scene=False),
        Part(trunk(), DARK, "Trunk", voxel=15, keep=.2),
        Part(neck(), NECK, "Trunk", voxel=16, keep=.2),
        Part(belly(), SHADE, "Trunk", keep=.2),
        *[part for slat in slats() for part in two(slat, STRUT, "Trunk", voxel=13)],
        Part(strip(), LIGHT, "Trunk", keep=.4),
        *two(arm(), BODY, "Arm", keep=.26),
        *two(tip(), TIP, "Arm", voxel=11, keep=.24),
        *two(disc(), DARK, "Disc", keep=.24),
        *two(vanes(), STRUT, "Disc", voxel=11, keep=.3),
        *two(scoop(), STRUT, "Disc", voxel=12, keep=.6),
        *two(ring(), RING, "Disc", voxel=9, keep=.24),
    ]
    out += [Part(scrap(1), DARK, "Scrap", voxel=15, keep=.09, scene=False), Part(scrap(2), BODY, "Scrap", voxel=13, keep=.09, scene=False)]
    return out


# ---- poses ----

def pose(flash=False, opened=False, whole=(turn(), (0, 0, 0)), **moves):
    """flash: whether its shots light it, or from where."""
    w = rest(RIG, Trunk=whole, **moves)
    GLOW.place(RIG, w, flash)
    kit.put_away(RIG, w, "Scrap")
    for side in "LR":
        w[("Hatch" if opened else "Lid") + side] = kit.AWAY
    return w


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
    return {0: ("idle", [whole]), 1: ("firing", [pose(), pose(True, ArmL=(turn(), (0, 0, -40)), ArmR=(turn(), (0, 0, -40)))]),
            2: ("missile shot", [pose(opened=True), pose(opened=True), pose((0, 1790, 140), opened=True)]),
            5: ("dying", dying()), 6: ("exploding", [blast()]), 7: ("teleporting", [whole, whole]), 8: ("dead", [wreck(), wreck(150)])}


def big(surface):
    """The grain of a surface, twice as coarse: it is twice as tall as the others."""
    return lambda p, n, ao, edge: surface(p * .4, n, ao, edge)


def hull(low, high):
    """Dull metal, light above and in front and nearly black below and behind."""
    def f(p, n, ao, edge):
        light = kit.smooth(-.30, .75, .72 * n[:, 1] + .50 * n[:, 2])
        worn = .16 * (noise(p * .010, 3) - .5) + .08 * (noise(p * .05, 5) - .5)
        v = low + (high - low) * light * (.82 + worn * 1.6)
        # Black inside the thrusters.
        q = (p * [1, 1, 1] - DISC_AT * np.stack([np.sign(p[:, 0]), *np.ones((2, len(p)))], 1)) @ FACE
        inside = (np.linalg.norm(q / [300, 300, 260], axis=1) < 1.03) * (q[:, 2] > -190) * (p[:, 1] < 640) * (np.abs(p[:, 0]) > 60)
        return (v + .35 * np.clip(edge - .5, 0, 1)) * (.15 + .85 * ao ** 1.4) * (1 - .8 * inside)
    return f


MATERIALS = [
    Material(1, hull(.09, .72), gloss=lambda v: .22 + .30 * v, relief=.4),
    Material(1, hull(.10, .34), gloss=.3, relief=.5),
    Material(2, kit.level(big(kit.lacquer), .3, 1.1), glow=.15, gloss=.5, relief=.3),
    Material(3, kit.level(big(kit.lacquer), .6, 1.1), glow=.9, gloss=.4, relief=.2),
    Material(2, kit.level(kit.eye, 0, .7), glow=.3, gloss=.8),
    Material(1, kit.level(kit.horn, .3, 1.1), gloss=.6),
    Material(3, kit.level(kit.bright, 0, .24), glow=.3, gloss=.3),
    Material(1, hull(.03, .12), gloss=.35, relief=.4),
    Material(1, kit.level(big(kit.lacquer), .1, .6), gloss=.4, relief=.3),
    Material(1, hull(.22, 1.2), gloss=.35, relief=.4),
]

if __name__ == "__main__":
    Creature("juggernaut", "The juggernaut", 2, RIG, parts, sequences(), MATERIALS, stays="Its shots and their flashes (3, 4) stay sprites.", detail=0.6,
             flash=(GLOW, (4.5, .45, .05), {1: 520, 2: 800})).main()
