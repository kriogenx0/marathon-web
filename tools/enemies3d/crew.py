"""The Marathon's crew, modelled after its sprites (Shapes collection 12)."""
import numpy as np

import kit
from kit import A, Burst, Creature, Material, chain, scatter, sides, tear
from people import (GUN_AT, HEAD, Person, Poses, bursting, eyeballs, eyes, falling, hair, hairs, leather, pistol, ribs, ruin, skin,
                    skull, twill)
from rig import Part, turn
from sdf import box, cyl, ellipsoid, place, union

CLOTH, LEATHER, SKIN, HAIR, EYE, STEEL, LENS, GORE, FLASH, BONE = range(10)

MUZZLE = Burst("Flash", 8, GUN_AT + [0, 100, 26], forward=-.1)
WHO = Person(MUZZLE.bones("Gun"))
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
    return place(ellipsoid((9, 9, 3)), at=(36, 622, 52), ry=16)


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
        *MUZZLE.parts(FLASH, 62, 9, voxel=3, keep=.25),
        *kit.gore((0, 590, 10), .8, GORE),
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
    kit.put_away(RIG, w, "Ribs")
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


def remains(yaw=0.0):
    w = pose(**Poses.lying(yaw, .3))
    kit.strew(RIG, w, yaw, .86)
    ruin(RIG, w, yaw)
    return w


def sequences():
    run = [pose(**{**Poses.READY, "hips": turn(5, -4), "chest": turn(7, -8), **legs}) for legs in Poses.stride()]
    kick = {**Poses.AIM, "prop": (-12, 690, 232), "prop_way": (0, .16, 1), "chest": turn(-1, -4)}
    drop = [((-250, 560, 100), (-.5, .6, .5)), ((-280, 470, 100), (-.8, .3, .5)), ((-300, 320, 90), (-.9, -.1, .4)),
            ((-310, 130, 80), (-.9, -.3, .3)), ((-314, 22, 70), (-.9, 0, .4))]
    dead = [pose(**Poses.lying(yaw, knees, arms)) for yaw, knees, arms in ((0, 1.05, 0), (180, 1, 1), (35, .8, 2), (215, .9, 0))]
    burst = bursting(RIG, pose, remains())
    return {0: ("running", run), 1: ("dying", falling(pose, drop)), 2: ("dying (hard)", burst), 3: ("dead", dead),
            4: ("dead (hard)", [remains(), remains(140)]),
            5: ("firing", [pose(**Poses.READY), pose(**kick, flash=1.0), pose(**Poses.AIM)]),
            6: ("standing", [pose(**Poses.READY)]), 9: ("teleporting in", 6),
            10: ("being hit", [pose(**Poses.HIT)]), 11: ("assimilated, exploding", 2)}


MATERIALS = [
    Material(8, twill, gloss=.12, relief=.45),
    Material(0, leather, gloss=.42, relief=.6),
    Material(9, skin, gloss=.34, relief=.4),
    Material(0, hairs, gloss=.30),
    Material(0, eyes, gloss=.95, relief=0),
    Material(0, kit.level(kit.metal, .05, .8), gloss=.7, relief=.5),
    Material(1, kit.level(kit.eye, .1, .9), glow=.1, gloss=1.0),
    Material(3, kit.wet, gloss=.7),
    Material([[(255, 120, 0), (255, 215, 40), (255, 245, 150)]] * 5, kit.bright, glow=1.0, gloss=.1),
    Material(7, kit.horn, gloss=.4),
]

if __name__ == "__main__":
    Creature("crew", "The Marathon's crew", 12, RIG, parts, sequences(), MATERIALS, scale=1.0,
             stays="Teleporting out (8) and the blood splashes (7, 12) stay sprites.", detail=1.3).main()
