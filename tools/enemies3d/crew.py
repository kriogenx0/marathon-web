"""The Marathon's crew, modelled after its sprites (Shapes collection 12)."""
import numpy as np

import falls
import kit
from kit import A, Burst, Creature, Material, chain, scatter, tear
from people import Figure, Poses, bursting, falling, hairs, leather, pistol, ribs, ruin, spray
from rig import Part, turn, unit
from sdf import cyl, ellipsoid, place, union

CLOTH, LEATHER, SKIN, HAIR, EYE, STEEL, LENS, GORE, FLASH, BONE, CUFF = range(11)

GUN_AT = A([560.0, 420, 0])
MUZZLE = Burst("Flash", 14, GUN_AT + [0, 116, 25], forward=-.1)
WHO = Figure(MUZZLE.bones("Gun") | {f"Spray{i}": (None, (0, 0, 0)) for i in range(3)}, at=GUN_AT)
RIG, EYE_AT = WHO.rig, WHO.eye


def headset():
    """The eyepiece over the right eye, its arm, and the ear pieces."""
    x, y, z = EYE_AT
    lens = place(cyl(8.5, -5, 5, r=2), at=(-x - 1, y + .5, z + 15), ry=-5)
    ears = [WHO.human.v[np.argmax(WHO.human.v[:, 0] * k * (np.abs(WHO.human.v[:, 1] - 752) < 12))] for k in (-1, 1)]
    arm = chain([A([-x - 8, y + 1, z + 13]), A([-x - 22, y + 2, z - 2]), ears[0] + [-3, 4, 4]], [2.1, 2.1, 2.6], 2)
    pads = [place(cyl(10, -3.5, 3.5, r=2, axis=0), at=e + [k * 1.5, 0, 2]) for e, k in zip(ears, (-1, 1))]
    return union(lens, arm, *pads, k=1.5)


def glass():
    x, y, z = EYE_AT
    return ellipsoid((6.6, 6.6, 3), (-x - 1.4, y + .5, z + 20.5))


def badge():
    front = np.linspace(20, 130, 221)
    z = front[np.argmax(WHO.loose(np.stack([0 * front - 46, 0 * front + 600, front], 1)) > 4.2)]
    return place(ellipsoid((8, 8, 2.4)), at=(-46, 600, z + .5), ry=-16)


def parts():
    hang = WHO.hang
    return [
        Part(WHO.suit(), CLOTH, hang, voxel=3.4, keep=.24),
        Part(WHO.boots(), LEATHER, hang, voxel=3.0, keep=.2),
        Part(WHO.gauntlets(), CUFF, WHO.human.hang("LArmL", "LArmR"), voxel=2.6, keep=.22),
        Part(WHO.buckles(), STEEL, hang, voxel=1.8, keep=.3),
        *[Part(WHO.glove(s), LEATHER, hang, voxel=1.5, keep=.2) for s in "LR"],
        Part(WHO.belt(), LEATHER, WHO.human.hang("Pelvis", "Chest"), voxel=2.8, keep=.22),
        Part(WHO.collar(), CLOTH, hang, voxel=2.6, keep=.25),
        Part(WHO.head(), SKIN, hang, voxel=1.5, keep=.2, fine=2.2),
        Part(WHO.eyes(), EYE, "Head", voxel=1.2, keep=.3, fine=3.5),
        Part(WHO.hair(), HAIR, "Head", voxel=2.2, keep=.25),
        Part(headset(), STEEL, "Head", voxel=1.6, keep=.22),
        Part(glass(), LENS, "Head", voxel=1.4, keep=.4),
        Part(badge(), STEEL, "Chest", voxel=1.8, keep=.4),
        Part(pistol(GUN_AT), STEEL, "Gun", voxel=2.2, keep=.2),
        *MUZZLE.parts(FLASH, 30, 6, voxel=3, keep=.25),
        *[Part(spray(i), GORE, f"Spray{i}", voxel=4.4, keep=.15, scene=False) for i in range(3)],
        *kit.gore((0, 590, 10), .7, GORE, pool=(kit.stains(1.1), GORE)),
        Part(ribs(), BONE, "Ribs", voxel=3.6, keep=.2, scene=False),
    ]


def pose(flash=0.0, gores=None, apart=(), **body):
    w = WHO.pose(**body)
    MUZZLE.place(RIG, w, flash, 10)
    kit.put_away(RIG, w, "Spray0", "Spray1", "Spray2")
    kit.put_away(RIG, w, "Ribs")
    scatter(RIG, w, gores)
    tear(RIG, w, apart)
    return w


def remains(yaw=0.0):
    w = pose(**Poses.human_lying(yaw, .3))
    kit.strew(RIG, w, yaw, .86)
    ruin(RIG, w, yaw, kept=())  # one skin covers the whole body, so it goes as a whole
    return w


def die(keys):
    """The chest bursts open and the pistol is gone from the hand: it is there to be picked up."""
    out = kit.play(RIG, pose(**Poses.HUMAN_READY), keys, 3)
    for i, w in enumerate(out[1:], 1):
        kit.put_away(RIG, w, "Gun")
        r, at = w["Chest"]
        tick = i * 18 / (len(out) - 1)
        if tick < 15:
            # Out of the breast, but upright: the blood falls.
            w[f"Spray{(tick > 4) + (tick > 9)}"] = (turn(), at + r @ A([0, 80, 52]) + [0, 0, 14])
    return out


def shoot():
    """One pose a tick: the arms come down and out, the shot goes off level, and its recoil
    throws the pistol up and back, through the arms into the shoulders. Then they settle."""
    out = []
    for t in range(19):
        level = float(kit.smooth(0, 5, t) * kit.smooth(19.5, 15.5, t))
        since = t - 7
        # Up within two ticks, down again slowly.
        kick = float(kit.smooth(0, 2, since) * np.exp(-max(since - 2, 0) / 5.5)) if since > 0 else 0.0
        body = kit.between(Poses.HUMAN_READY, Poses.HUMAN_AIM, level)
        body["prop"] = body["prop"] + A([0, 34, -44]) * kick
        body["prop_way"] = unit(body["prop_way"]) + A([0, .5, 0]) * kick
        body["chest"] = turn(-9 * kick) @ body["chest"]
        body["head"] = turn(-5 * kick) @ body["head"]
        body["hips"] = turn(-3 * kick) @ body["hips"]
        body["pelvis"] = body["pelvis"] + A([0, -3, -9]) * kick
        out.append(pose(**body, flash=1.0 if 6 <= t <= 7 else 0.0))
    return out


def fall():
    return falling(pose, [(GUN_AT, (0, 1, 0))] * 5, Poses.human_lying())


def others(mesh):
    ways = falls.Body(RIG, mesh, WHO.body, pose, loose=["Spray", "Ribs"]).ways(Poses.REEL, die) + [falls.turned_over(RIG, die, fall())]
    burst = falls.scattered(RIG, sequences()[2][1])
    return {1: ways, 3: falls.last_of(ways), 2: burst, 4: falls.last_of(burst)}


def sequences():
    run = [pose(**{**Poses.HUMAN_READY, "hips": turn(5, -4), "chest": turn(7, -8), **legs}) for legs in Poses.stride()]
    ready = pose(**Poses.HUMAN_READY)
    down = die(fall())
    burst = die(bursting(RIG, pose, remains(), kept=()))
    return {0: ("running", run), 1: ("dying", down),
            2: ("dying (hard)", burst), 3: ("dead", [down[-1]] * 4),
            4: ("dead (hard)", [burst[-1]] * 2), 5: ("firing", shoot()),
            6: ("standing", [ready]), 9: ("teleporting in", 6),
            10: ("being hit", [pose(**Poses.HIT)]), 11: ("assimilated, exploding", 2)}


# From shadow to shine, out of the painted skin.
SKIN_TONES = [[(14, 7, 5), (52, 28, 18), (98, 56, 36), (138, 84, 56), (178, 118, 84), (214, 160, 124)]] * 5

MATERIALS = [
    Material(8, WHO.cloth, gloss=.12, relief=.3, grain=.05),
    Material(0, leather, gloss=.42, relief=.4, grain=.22),
    Material(SKIN_TONES, WHO.skin, glow=kit.HUMAN, gloss=.25, relief=.15, grain=.05),
    Material(0, hairs, gloss=.16, grain=.3),
    Material(0, WHO.iris, glow=kit.HUMAN, gloss=.95, relief=0),
    Material(0, kit.level(kit.metal, .05, .8), gloss=.7, relief=.5),
    Material(1, kit.level(kit.eye, .1, .9), glow=.1, gloss=1.0),
    Material([kit.BLOOD[c] for c in ("red", "red", "red", "yellow", "grey")], kit.level(kit.wet, .1, .9), gloss=.7),
    Material([[(230, 170, 0), (255, 215, 20), (255, 245, 120)]] * 5, kit.bright, glow=1.0, gloss=.1),
    Material(7, kit.horn, gloss=.4),
    Material(0, kit.level(leather, .10, .95), gloss=.45, relief=.4, grain=.22),
]

if __name__ == "__main__":
    Creature("crew", "The Marathon's crew", 12, RIG, parts, sequences(), MATERIALS, others=others, scale=1.0,
             stays="Teleporting out (8) and the blood splashes (7, 12) stay sprites.", detail=1.12,
             flash=(MUZZLE, (1.3, 1.0, .1), 170)).main()
