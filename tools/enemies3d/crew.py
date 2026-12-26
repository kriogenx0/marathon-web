"""The Marathon's crew, modelled after its sprites (Shapes collection 12)."""
import numpy as np

import kit
from kit import A, Burst, Creature, Material, chain, scatter, sides, tear
from people import (GUN_AT, HEAD, Person, Poses, bursting, eyeballs, eyes, falling, hair, hairs, leather, pistol, ribs, ruin, skin, spray,
                    skull, twill)
from rig import Part, turn
from sdf import box, cyl, ellipsoid, place, union

CLOTH, LEATHER, SKIN, HAIR, EYE, STEEL, LENS, GORE, FLASH, BONE = range(10)

MUZZLE = Burst("Flash", 14, GUN_AT + [0, 116, 25], forward=-.1)
WHO = Person(MUZZLE.bones("Gun") | {f"Spray{i}": (None, (0, 0, 0)) for i in range(3)})
RIG, BODY = WHO.rig, WHO.body


def headset():
    """The eyepiece over the right eye, its arm, and the ear pieces."""
    at = HEAD
    lens = place(cyl(12, -8, 8, r=3), at=at + [-17, 4, 49], ry=-6)
    arm = chain([at + [-27, 5, 46], at + [-41, 5, 26], at + [-46, 3, -2]], [3.4, 3.4, 4], 3)
    ear = [place(cyl(13, -5, 5, r=3, axis=0), at=at + [x * 46, -1, -4]) for x in (-1, 1)]
    return union(lens, arm, *ear, k=2)


def glass():
    return ellipsoid((9, 9, 4), HEAD + [-18, 4, 57])


def badge():
    return place(ellipsoid((9, 9, 3)), at=(-44, 616, 50), ry=-22)


def parts():
    two = lambda f, m, b, **kw: sides(RIG, f, m, b, **kw)
    return [
        *two(WHO.trousers(), CLOTH, WHO.leg_bones, voxel=4.6, keep=.26),
        *two(WHO.boot(), LEATHER, _boot_bones, voxel=3.4, keep=.17),
        *two(WHO.sleeve(), CLOTH, WHO.arm_bones, voxel=4.2, keep=.26),
        *two(WHO.gauntlet(), LEATHER, "LArm", voxel=3.4, keep=.2),
        *two(WHO.hand(), LEATHER, "Hand", voxel=2.8, keep=.18),
        Part(WHO.torso(), CLOTH, WHO.trunk_bones, voxel=4.6, keep=.26),
        Part(WHO.collar(), CLOTH, "Chest", voxel=3.4, keep=.25),
        Part(WHO.belt(), LEATHER, "Pelvis", voxel=3.2, keep=.2),
        Part(WHO.neck(), SKIN, _neck_bones, voxel=4, keep=.3),
        Part(skull(), SKIN, "Head", voxel=2.2, keep=.17),
        Part(eyeballs(), EYE, "Head", voxel=2.2, keep=.35),
        Part(hair(), HAIR, "Head", voxel=3, keep=.25),
        Part(headset(), STEEL, "Head", voxel=2.4, keep=.2),
        Part(glass(), LENS, "Head", voxel=2, keep=.4),
        Part(badge(), STEEL, "Chest", voxel=2.4, keep=.4),
        Part(pistol(), STEEL, "Gun", voxel=2.6, keep=.2),
        *MUZZLE.parts(FLASH, 30, 6, voxel=3, keep=.25),
        *[Part(spray(i), GORE, f"Spray{i}", voxel=4.4, keep=.2, scene=False) for i in range(3)],
        *kit.gore((0, 590, 10), .7, GORE, pool=(kit.stains(1.1), GORE)),
        Part(ribs(), BONE, "Ribs", voxel=3.6, keep=.2, scene=False),
    ]


def _boot_bones(p):
    ankle = WHO.F[1]
    return ["FootL"] * len(p), ["ShinL"] * len(p), kit.smooth(ankle - 12, ankle + 22, p[:, 1])


def _neck_bones(p):
    return ["Chest"] * len(p), ["Head"] * len(p), kit.smooth(672, 706, p[:, 1])


def pose(flash=0.0, gores=None, apart=(), **body):
    w = BODY.pose(RIG, **body)
    MUZZLE.place(RIG, w, flash, 10)
    kit.put_away(RIG, w, "Spray0", "Spray1", "Spray2")
    kit.put_away(RIG, w, "Ribs")
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


def remains(yaw=0.0):
    w = pose(**Poses.lying(yaw, .3))
    kit.strew(RIG, w, yaw, .86)
    ruin(RIG, w, yaw)
    return w


def die(keys):
    """The chest bursts open and the pistol is gone from the hand: it is there to be picked up."""
    out = kit.play(RIG, pose(**Poses.READY), keys, 3)
    for tick, w in enumerate(out[1:], 1):
        kit.put_away(RIG, w, "Gun")
        r, at = w["Chest"]
        if tick < 15:
            # Out of the breast, but upright: the blood falls.
            w[f"Spray{(tick > 4) + (tick > 9)}"] = (turn(), at + r @ A([0, 80, 52]) + [0, 0, 14])
    return out


def shoot():
    """One pose a tick: the arms come down and out, the shot throws them up, and they settle."""
    out = []
    for t in range(19):
        level = float(kit.smooth(0, 5.5, t) * kit.smooth(18.5, 13, t))
        kick = float(kit.smooth(5, 6, t) * kit.smooth(11, 6.5, t))
        body = kit.between(Poses.READY, Poses.AIM, level)
        body["prop"] = body["prop"] + A([0, 16, -18]) * kick
        body["prop_way"] = body["prop_way"] + A([0, .2, 0]) * kick
        body["chest"] = turn(-5 * kick) @ body["chest"]
        out.append(pose(**body, flash=1.0 if 6 <= t <= 8 else 0.0))
    return out


def sequences():
    run = [pose(**{**Poses.READY, "hips": turn(5, -4), "chest": turn(7, -8), **legs}) for legs in Poses.stride()]
    ready = pose(**Poses.READY)
    fall = die(falling(pose, [(GUN_AT, (0, 1, 0))] * 5))
    burst = die(bursting(RIG, pose, remains()))
    return {0: ("running", run), 1: ("dying", fall),
            2: ("dying (hard)", burst), 3: ("dead", [fall[-1]] * 4),
            4: ("dead (hard)", [burst[-1]] * 2), 5: ("firing", shoot()),
            6: ("standing", [ready]), 9: ("teleporting in", 6),
            10: ("being hit", [pose(**Poses.HIT)]), 11: ("assimilated, exploding", 2)}


MATERIALS = [
    Material(8, twill, gloss=.12, relief=.2, grain=.12),
    Material(0, leather, gloss=.42, relief=.5, grain=.6),
    Material(9, skin, gloss=.3, relief=.3, grain=.2),
    Material(0, hairs, gloss=.16, grain=.3),
    Material(0, eyes, gloss=.95, relief=0),
    Material(0, kit.level(kit.metal, .05, .8), gloss=.7, relief=.5),
    Material(1, kit.level(kit.eye, .1, .9), glow=.1, gloss=1.0),
    Material(3, kit.wet, gloss=.7),
    Material([[(230, 170, 0), (255, 215, 20), (255, 245, 120)]] * 5, kit.bright, glow=1.0, gloss=.1),
    Material(7, kit.horn, gloss=.4),
]

if __name__ == "__main__":
    Creature("crew", "The Marathon's crew", 12, RIG, parts, sequences(), MATERIALS, scale=1.0,
             stays="Teleporting out (8) and the blood splashes (7, 12) stay sprites.", detail=1.3,
             flash=(MUZZLE, (1.5, 1.15, .1), 230)).main()
