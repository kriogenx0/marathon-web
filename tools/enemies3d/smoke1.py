"""The smoke that the first game's rockets and grenades trail (its Shapes collection 4). A pixel is 8 units; the shapes are smoke.py's."""
import kit
from kit import A, Creature, Material
from rig import Part, Skeleton
from smoke import billow, halves, streaks

RIG = Skeleton({name: (None, (0, 0, 0)) for name in ("Puff", "Puff2", "Fire", "Fire2", "Red", "Red2", "Wisp", "Wisp2")})


def parts():
    return [
        # Two layers each, or it is too thin for smoke that is gone so soon.
        Part(billow(215, 7, 12), 0, halves("Puff"), voxel=13, keep=.2),
        Part(billow(262, 9, 3), 0, halves("Puff"), voxel=13, keep=.3),
        Part(billow(150, 6, 5), 1, halves("Fire"), voxel=9, keep=.3),
        Part(billow(108, 7, 14), 0, halves("Wisp"), voxel=8, keep=.2),
        Part(billow(136, 9, 21), 0, halves("Wisp"), voxel=8, keep=.3),
        Part(billow(112, 5, 19), 2, halves("Red"), voxel=7, keep=.3),
    ]


def trail(ticks, smoke, fire, burns, first=1.0):
    """A lick of fire that turns to smoke. One pose for each tick. first: how big the fire begins."""
    out = []
    for t in range(ticks + 1):
        w = {n: kit.AWAY for n in RIG.names}
        if t >= burns:
            kit.swell(w, smoke, smoke + "2", A([0, 6 * t, 0], float), (0, 1, 0), .8 + .2 * kit.smooth(0, 3, t))
        if t < burns:
            kit.swell(w, fire, fire + "2", HERE, (0, 1, 0), first + (1 - first) * min(t, 1) - .25 * max(t - 1, 0))
        out.append(w)
    return out


HERE = A([0, 0, 0], float)
MATERIALS = [
    Material([[(20, 20, 20), (112, 112, 112), (190, 190, 190), (255, 255, 255)]], kit.level(streaks, .2, 1), glow=kit.LASTING, gloss=kit.CLOUD),
    Material([[(200, 40, 0), (255, 130, 10), (255, 220, 90), (255, 255, 230)]], kit.level(streaks, .3, .95), glow=1, gloss=kit.CLOUD),
    Material([[(40, 0, 0), (110, 0, 0), (190, 8, 0), (240, 60, 6), (255, 130, 20)]], kit.level(streaks, .2, .9), glow=1, gloss=kit.CLOUD),
]

if __name__ == "__main__":
    Creature("smoke", "The first game's smoke", 4, RIG, parts, {2: ("trail of a rocket", trail(8, "Puff", "Fire", 1)), 4: ("trail of a grenade", trail(6, "Wisp", "Red", 2, .72))}, MATERIALS, size=512,
             first=True, stays="The rockets and explosions are shot-rocket.mml.").main()
