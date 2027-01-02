"""Other ways to die: the same hit, but the body falls forward or to a side, or lies
another way on its back. The engine picks one for each creature (others, in
LitModels.h), and the body on the ground is the last pose of the same fall.

Falls are given for a Biped as the arguments of a creature's own pose(), from the
measures of its body, and are then laid on the ground by the mesh itself, so that
nothing sinks in or floats, whatever it wears."""
import numpy as np

import kit
from kit import A, AWAY, there
from rig import turn, unit

FLIP = np.diag([-1.0, 1, 1])


# ---- any poses ----

def mirror(rig, world):
    """The same pose seen in a mirror: what the left limbs did, the right ones do."""
    out = {}
    for name in rig.names:
        twin = name[:-1] + {"L": "R", "R": "L"}.get(name[-1], name[-1])
        r, at = world[twin if twin in world else name]
        out[name] = (FLIP @ r @ FLIP, FLIP @ at) if there((r, at)) else AWAY
    return out


def spun(poses, yaw, late=.15, about=(0, 0, 0), pitch=0.0, roll=0.0):
    """The body turns while it falls, by yaw degrees in all. about, pitch, roll: for one that dies in the air."""
    out, last = [], max(len(poses) - 1, 1)
    for i, world in enumerate(poses):
        u = float(kit.smooth(late, .95, i / last))
        q = turn(pitch * u, yaw * u, roll * u)
        out.append({n: (q @ r, A(about, float) + q @ (at - about)) if there((r, at)) else (r, at) for n, (r, at) in world.items()})
    return out


def mirrored(rig, poses):
    return [mirror(rig, w) for w in poses]


TORN = ("Head", "LArmL", "UArmR", "ShinL", "ThighR", "Gore0", "Gore1", "Gore2", "Gore3", "Gore4")  # by kit.burst()


def flung(rig, poses, far=1.35, seed=0, names=TORN, yaw=50):
    """What comes off in a burst lands elsewhere: farther out or nearer, and up to yaw degrees further round."""
    rng = np.random.default_rng(seed)
    how = {n: (rng.uniform(1.6 - .6 * far, far), rng.uniform(-yaw, yaw)) for n in names if n in rig.names}
    out, last = [], max(len(poses) - 1, 1)
    for i, world in enumerate(poses):
        u = float(kit.smooth(.3, 1, i / last))
        w = dict(world)
        for n, (wide, yaw) in how.items():
            root = w[n][1]
            if not there(w[n]):
                continue
            q = turn(yaw=yaw * u)
            to = q @ (root * [1 + (wide - 1) * u, 1, 1 + (wide - 1) * u])
            for part in kit.family(rig, n):
                r, at = w[part]
                if there((r, at)):
                    w[part] = (q @ r, to + q @ (at - root))
        out.append(w)
    return out


def scattered(rig, poses, names=TORN, even=True, far=1.3):
    """Three other ways for a body to burst. even: whether its pieces look the same in a mirror."""
    twin = mirrored(rig, poses) if even else spun(poses, 150, 0)
    return [spun(flung(rig, poses, far, 1, names), 55), flung(rig, twin, far, 2, names), spun(flung(rig, twin, far, 3, names), -70)]


def in_the_air(rig, poses, height):
    """Three other ways for one that hangs in the air and leaves no body. height: of its middle."""
    twin, at = mirrored(rig, poses), (0, height, 0)
    return [twin, spun(poses, 34, 0, at, -8, 15), spun(twin, -46, 0, at, 10, -12)]


def turned_over(rig, finish, keys, yaw=40):
    """A death by its keys, to the other side. It starts from the same pose, as both hands may hold a gun."""
    return spun(finish([mirror(rig, w) for w in keys]), yaw)


def last_of(ways, rig=None, *gone):
    """The bodies that they leave, without the smoke and fire, whose names begin with gone."""
    out = [dict(way[-1]) for way in ways]
    for w in out:
        for name in [n for n in w if n.startswith(gone)] if gone else ():
            kit.put_away(rig, w, name)
    return [[w] for w in out]


def laid_down(rig, mesh, world, root, limbs, sink=4.0, rounds=24, stiff=.5):
    """Any body at rest on the ground: the root as low as it goes, and each limb turned in its joint until it
    touches the floor. limbs: the bones that can turn, from the root outwards."""
    main = [b[0] if b[2] < .5 or not b[1] else b[1] for b in mesh.bones]
    of = {n: np.array([m == n for m in main]) for n in (root, *limbs)}
    w = dict(world)

    def move(name, r, lift):
        """Turned by r about its joint, and lifted, with all that hangs on it."""
        pivot = w[name][1]
        for n in kit.family(rig, name):
            if there(w[n]):
                w[n] = (r @ w[n][0], pivot + r @ (w[n][1] - pivot) + [0, lift, 0])

    for _ in range(rounds):
        v = mesh.posed(rig, w)[0]
        move(root, np.eye(3), -.8 * (np.percentile(v[of[root], 1], .5) + sink))
        for n in limbs:
            spot = mesh.posed(rig, w)[0][of[n]]
            low = np.percentile(spot[:, 1], .5)
            far = (spot[spot[:, 1].argmin()] - w[n][1]) * [1, 0, 1]
            lever = np.linalg.norm(far)
            if lever < 30:
                continue
            move(n, about(unit(np.cross(far, [0, 1, 0])), float(np.clip(-stiff * (low + sink) / max(lever, 90), -.15, .15))), 0)
    return w


# ---- a body on two legs ----

CLOTH = ("Cloak", "Gown", "Flap")  # may lie partly under it, or sink into the floor


class Body:
    """Measures a creature by its mesh, and lays it on the ground."""

    def __init__(self, rig, mesh, biped, pose, props=(), loose=(), on=None):
        """props: bones of what it holds. loose: bones that may hang through the floor,
        as gas and blood do. on: bones that are part of another one, for one that bursts."""
        self.rig, self.mesh, self.biped, self.pose = rig, mesh, biped, pose
        self.leg, self.arm = biped.thigh + biped.shin, biped.upper + biped.fore + biped.fist
        main = [b[0] if b[2] < .5 or not b[1] else b[1] for b in mesh.bones]
        main = [(on or {}).get(n, n) for n in main]
        self.of = {n: np.array([m == n for m in main]) for n in rig.names}
        self.props = [p for p in props if self.of[p].any()]
        gone = {n for n in rig.names if n.startswith(("Gore", "Splash", "Puddle", *loose))}
        limbs = {"Head", *self.props}
        for s in "LR":
            limbs |= {n + s for n in ("Thigh", "Shin", "Foot", "UArm", "LArm", "Hand")}
        group = lambda *names: np.any([self.of[n] for n in names], axis=0)
        # Cloth and the like goes with what it hangs on.
        rest = [n for n in rig.names if n not in limbs | gone | {"Pelvis", "Chest"} and self.of[n].any()]
        self.groups = {"Pelvis": group("Pelvis"), "Chest": group("Chest"), "Head": group("Head", *kit.family(rig, "Head")[1:])}
        for s in "LR":
            self.groups |= {"Foot" + s: group("Foot" + s), "Hand" + s: group("Hand" + s, "LArm" + s), "Leg" + s: group("Thigh" + s, "Shin" + s),
                            "UArm" + s: group("UArm" + s)}
        self.rest = group(*rest) if rest else np.zeros(len(mesh.v), bool)
        self.solid = group(*[n for n in rig.names if n not in gone and n not in self.props and not n.startswith(CLOTH)])
        for p in self.props:
            self.groups[p] = self.of[p]
        v = mesh.v[self.groups["Chest"]]
        self.half = float(np.percentile(np.abs(v[:, 0]), 97))
        self.hip = abs(rig.joint["ThighL"][0])
        self.up = float(rig.joint["Pelvis"][1])
        self.trunk = float(rig.joint["Head"][1] - rig.joint["Pelvis"][1])

    def lows(self, world):
        v = self.mesh.posed(self.rig, world)[0]
        return v, {k: float(np.percentile(v[g, 1], .5)) if g.any() else 0.0 for k, g in self.groups.items()}

    def settle(self, rounds=14, sink=3.0, **args):
        """The arguments with the body resting on the ground."""
        args = {k: (A(v, float) if k.startswith(("foot", "hand", "pelvis", "prop")) and v is not None else v) for k, v in args.items()}
        for _ in range(rounds):
            world = self.pose(**args)
            v, low = self.lows(world)
            args["pelvis"] = args["pelvis"] - [0, .8 * (low["Pelvis"] + sink), 0]
            for name, group in (("chest", "Chest"), ("head", "Head")):
                r, at = world[group]
                spot = v[self.groups[group]]
                far = spot[spot[:, 1].argmin()] - at
                far = far * [1, 0, 1]
                lever = np.linalg.norm(far)
                if lever < 40:
                    continue
                axis = unit(np.cross(far, [0, 1, 0]))
                angle = np.clip(-.7 * (low[group] + sink) / max(lever, 90), -.12, .12)
                args[name] = about(axis, angle) @ args.get(name, r)
                if name == "chest":  # the back is stiff: the hips come along a little
                    args["hips"] = about(axis, angle * .35) @ args["hips"]
            for s in "lr":
                args["foot_" + s] = args["foot_" + s] - [0, .8 * (low["Foot" + s.upper()] + sink), 0]
                if args.get("hand_" + s) is not None:
                    args["hand_" + s] = args["hand_" + s] - [0, .8 * (low["Hand" + s.upper()] + sink), 0]
            if self.props and "prop" in args:
                args["prop"] = args["prop"] - [0, .9 * (low[self.props[0]] + 1), 0]
        return args

    def above_ground(self, poses, settled=True):
        """Lifts a falling body where a part of it would dip into the floor."""
        need = []
        for w in poses:
            v = self.mesh.posed(self.rig, w)[0][self.solid]
            need.append(max(-4 - np.percentile(v[np.abs(v).max(1) < 1e5][:, 1], .3), 0))
        need = np.array(need)
        if settled:
            need[-1] = 0
        # No jerk: it rises before and comes down after the deepest dip.
        wide = np.array([max(need[max(i - 1, 0):i + 2]) for i in range(len(need))])
        need = np.maximum(need, (np.roll(wide, 1) + wide + np.roll(wide, -1)) / 3)
        need[0] = 0
        if settled:  # and comes to rest softly
            need *= 1 - kit.smooth(len(need) - 5, len(need) - 1, np.arange(len(need)))
        out = []
        for w, y in zip(poses, need):
            out.append({n: (r, at + [0, y, 0]) if there((r, at)) and not n.startswith("Puddle") and n not in self.props else (r, at) for n, (r, at) in w.items()})
        for w in out:
            for p in self.props:
                v = self.mesh.posed(self.rig, w)[0][self.of[p]]
                dip = -v[:, 1].min()
                if there(w[p]) and dip > 0:
                    w[p] = (w[p][0], w[p][1] + [0, dip, 0])
        return out

    # How it may end up. Sizes are shares of its own limbs.

    def prone(self, bent=1, face=60, arms=0, yaw=0.0):
        """On its front, head towards where it faced, one knee drawn up to the side."""
        t = lambda x, y, z: turn(yaw=yaw) @ A([x, y, z], float)
        q, leg, arm = turn(yaw=yaw), self.leg, self.arm
        z = -.10 * leg
        sh = z + self.trunk * .8
        reach = [((self.half + .42 * arm, 30, sh + .42 * arm), (-self.half - .18 * arm, 30, sh - .78 * arm)),
                 ((self.half + .30 * arm, 30, sh + .62 * arm), (-self.half - .40 * arm, 30, sh + .30 * arm))][arms]
        straight, drawn = (self.hip * 1.3, 30, z - .96 * leg), (self.hip + .48 * leg, 30, z - .62 * leg)
        k = bent
        feet = {"l": drawn if k > 0 else straight, "r": A(straight if k > 0 else drawn) * [-1, 1, 1]}
        hands = dict(zip("lr", reach if k > 0 else [A(h) * [-1, 1, 1] for h in reach[::-1]]))
        return dict(gores="lie", pelvis=t(0, 90, z), hips=q @ turn(88), chest=q @ turn(90), head=q @ turn(84) @ turn(yaw=face * k),
                    foot_l=t(*feet["l"]), foot_r=t(*feet["r"]), toes_l=q @ turn(142, 0) @ turn(yaw=-34 if k > 0 else -12), toes_r=q @ turn(142, 0) @ turn(yaw=12 if k > 0 else 34),
                    knee_l=t(1, .12, .25 if k > 0 else 0), knee_r=t(-1, .12, 0 if k > 0 else .25),
                    hand_l=t(*hands["l"]), hand_r=t(*hands["r"]), elbow_l=t(1, .35, 0), elbow_r=t(-1, .35, 0))

    def on_side(self, side=-1, roll=72.0, yaw=0.0, tuck=1.0):
        """On its side as it toppled over: side -1 is its right. Knees drawn up, arms before it."""
        q, leg, arm, k = turn(yaw=yaw), self.leg, self.arm, side
        t = lambda x, y, z: q @ A([x * -k, y, z], float)  # written for falling to its right
        # Its head points to -x, its face to where it faced, turned up a little.
        flat = q @ turn(roll=-k * 90) @ turn(yaw=k * (90 - roll))
        x = -.30 * leg
        sh = x - self.trunk * .85
        under, over = ("r", "l") if k < 0 else ("l", "r")
        return {"gores": "lie", "pelvis": t(x, self.hip + 50, 0), "hips": flat, "chest": flat @ turn(8), "head": flat @ turn(14),
                "foot_" + under: t(x + leg * (.80 - .12 * tuck), 30, leg * (.02 - .10 * tuck)), "foot_" + over: t(x + leg * (.62 - .10 * tuck), 40, leg * (.30 - .06 * tuck)),
                "toes_" + under: flat @ turn(24), "toes_" + over: flat @ turn(18),
                "knee_" + under: t(-.2, .1, 1), "knee_" + over: t(-.3, .25, 1),
                "hand_" + under: t(sh + .10 * arm, 30, .72 * arm), "hand_" + over: t(sh + .62 * arm, 40, .58 * arm),
                "elbow_" + under: t(-.6, .1, .2), "elbow_" + over: t(.1, .8, .5)}

    # And how it gets there.

    def forward(self, reel, last, prop=None):
        """Its knees give way, it kneels a moment and falls on its face."""
        up, leg, half, arm, b = self.up, self.leg, self.half, self.arm, self.biped
        knee = b.thigh * .93 + 34
        base = self.free(reel)
        kneel = dict(foot_l=(self.hip * 1.5, 46, -.72 * b.shin), foot_r=(-self.hip * 1.7, 46, -.62 * b.shin), toes_l=turn(72, 6), toes_r=turn(72, -8),
                     knee_l=(.25, -.4, 1), knee_r=(-.3, -.4, 1))
        hang = lambda f, z, y: dict(hand_l=(half + .22 * arm, y, z), hand_r=(-half - .26 * arm, y * 1.04, z - 20), elbow_l=(.6, 0, -1), elbow_r=(-.6, 0, -1))
        keys = [dict(reel),
                {**base, "gores": "bleed", "pelvis": (0, .80 * up, -10), "hips": turn(6, 4), "chest": turn(14, 8), "head": turn(30, 6), "foot_l": (self.hip * 1.5, 0, 30), "foot_r": (-self.hip * 1.7, 0, -40),
                 "toes_l": turn(0, 10), "toes_r": turn(0, -14), "knee_l": (.3, 0, 1), "knee_r": (-.3, 0, 1), **hang(0, 60, .80 * up + .12 * self.trunk)},
                {**base, "gores": "bleed", "pelvis": (0, knee, -10), "hips": turn(8, 2), "chest": turn(24, 6), "head": turn(46, 8), **kneel, **hang(0, 40, knee * .62)},
                {**base, "gores": "bleed", "pelvis": (0, knee * .78, 10), "hips": turn(46), "chest": turn(56, -2), "head": turn(50, 10), **kneel,
                 "hand_l": (half + .30 * arm, 60, .62 * self.trunk + .5 * arm), "hand_r": (-half - .28 * arm, 90, .30 * self.trunk + .2 * arm), "elbow_l": (1, .3, -.5), "elbow_r": (-1, .3, -.5)},
                last]
        return self.dropping(keys, prop)

    def sideways(self, reel, last, side=-1, prop=None):
        """The hit turns it, a leg gives way and it topples over to that side."""
        up, leg, half, arm, k = self.up, self.leg, self.half, self.arm, side
        base = self.free(reel)
        m = lambda x, y, z: (x * -k, y, z)  # written for falling to its right
        under, over = ("r", "l") if k < 0 else ("l", "r")
        lean = lambda roll, pitch, yaw: turn(pitch, yaw * -k, roll * k)
        keys = [dict(reel),
                {**base, "gores": "bleed", "pelvis": m(-.10 * leg, .88 * up, -.06 * leg), "hips": lean(-14, -6, -16), "chest": lean(-24, -4, -26), "head": lean(-34, 8, -20),
                 "foot_" + under: m(-self.hip * 1.4, 0, -.06 * leg), "foot_" + over: m(self.hip * 1.8, 0, .10 * leg), "toes_l": turn(0, 10), "toes_r": turn(0, -10),
                 "knee_" + under: m(-.5, 0, 1), "knee_" + over: m(.2, 0, 1),
                 "hand_" + under: m(-half - .55 * arm, .88 * up + .10 * self.trunk, .10 * arm), "hand_" + over: m(half + .05 * arm, .9 * up + .5 * self.trunk, .55 * arm),
                 "elbow_" + under: m(-1, -.2, -.5), "elbow_" + over: m(1, -.5, 0)},
                {**base, "gores": "bleed", "pelvis": m(-.24 * leg, .56 * up, -.04 * leg), "hips": lean(-44, 0, -12), "chest": lean(-56, 2, -18), "head": lean(-62, 14, -10),
                 "foot_" + under: m(.06 * leg, 20, -.16 * leg), "foot_" + over: m(.34 * leg, 10, .10 * leg), "toes_l": lean(-30, 20, 0), "toes_r": lean(-40, 24, 0),
                 "knee_" + under: m(-.6, 0, 1), "knee_" + over: m(0, .2, 1),
                 "hand_" + under: m(-.24 * leg - .9 * self.trunk - .35 * arm, 60, .42 * arm), "hand_" + over: m(-.24 * leg - .5 * self.trunk, .5 * up, .7 * arm),
                 "elbow_" + under: m(-.5, .6, -.3), "elbow_" + over: m(.3, .4, .6)},
                last]
        return self.dropping(keys, prop)

    def ways(self, reel, finish, face=60, roll=72.0, **extra):
        """Three other ways to fall: forward, and to either side. reel: the arguments of the
        pose as it is hit. finish: the poses of a death from its keys. extra: arguments for all
        that lies on the ground."""
        base = {**self.free(reel), **extra}
        half, arm, leg = self.half, self.arm, self.leg
        drop = lambda at, way: self.rest_prop(at, way) if self.props else None
        keys = [self.forward(reel, self.settle(**{**base, **self.prone(face=face)}), drop((-half - .5 * arm, 0, .35 * self.trunk), (-.3, .02, 1))),
                self.sideways(reel, self.settle(**{**base, **self.on_side(-1, roll)}), -1, drop((-.5 * leg, 0, .62 * leg), (-1, .02, .25))),
                self.sideways(reel, self.settle(**{**base, **self.on_side(1, roll - 12, tuck=.4)}), 1, drop((.5 * leg, 0, .66 * leg), (.8, .02, .6)))]
        return [self.above_ground(finish([self.pose(**k) for k in way])) for way in keys]

    def free(self, reel):
        """The arguments of a pose that only its clothes and the like keep."""
        known = {"gores", "apart", "pelvis", "hips", "chest", "head", "prop", "prop_way", "prop_side", "flash", "trigger"}
        ends = ("foot", "hand", "elbow", "knee", "toes", "grip", "hold")
        return {k: v for k, v in reel.items() if k not in known and not k.startswith(ends)}

    def dropping(self, keys, to):
        """What it held falls beside it. to: the arguments of where it ends up, from rest_prop()."""
        if to:
            kept = {k: v for k, v in keys[0].items() if k in to}
            for key, u in zip(keys[1:], (.34, .88, 1, 1)):
                key.update(to if u == 1 else {k: A(kept.get(k, v), float) * (1 - u) + A(v, float) * u for k, v in to.items()})
        return keys

    def rest_prop(self, at, way, side=(0, 1, 0)):
        """Lays what it held on the ground."""
        args = dict(prop=A(at, float), prop_way=way, prop_side=side)
        for _ in range(4):
            args["prop"] = args["prop"] - [0, self.lows(self.pose(**{**self.prone(), **args}))[1][self.props[0]], 0]
        return args

def about(axis, angle):
    from scipy.spatial.transform import Rotation
    return Rotation.from_rotvec(A(axis, float) * angle).as_matrix()
