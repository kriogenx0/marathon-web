# 3D weapons

Source of the models in `web/plugins/3D Weapons` and `web/plugins-marathon/3D
Weapons`: the weapons in the player's hands, the hands themselves and the shell
casings. The weapons are modelled in Python from simple solids, after the
original sprites. The hands are posed from the rigged hand in `ref/hand` (MIT).

```sh
pip install numpy scipy scikit-image fast-simplification trimesh networkx
cd tools/weapons3d
python3 models.py "../../web/plugins/3D Weapons/models"           # all that its weapons.mml uses
python3 models.py "../../web/plugins/3D Weapons/models" magnum    # one
```

- `hand.py`: poses the hand. Each finger curls until it touches the handle it is
  given, and the forearm always runs straight on from the hand. In `models.py`,
  `held()` puts a hand on a gun's grip. Every gun has the same hand: brown, with
  green on the back, the outside of the thumb and from the wrist on, and the
  same size on screen (`HAND` divided by the gun's scale in `weapons.mml`).
- `models.py`: the shapes and materials. `sdf.py`: the solids, meshing, baked
  shading and the `.a1w` file format (read by `RenderMain/WeaponModels.cpp`).
- `m1_launcher_whole.py`: Marathon 1's rocket launcher from all sides, for the one
  on the ground and on a player's shoulder. The game doesn't use it yet; build it
  by name (`m1_launcher_whole`) to look at it in the preview.
- Placement, recoil, reloads and muzzle flashes are keyframes in
  `web/plugins/3D Weapons/weapons.mml`, which documents its elements. Changing
  them needs no new models. A part's `ammo_roll` turns it with the ammo left in the
  magazine: Marathon's flamethrower has its dial's needle on it. A
  part's `charge_glow` is added to its glow as the weapon's charge goes from
  `charge_from` to `charge_to` (0 to 1): the fusion pistol's red lights. `glitch`
  breaks the whole weapon's picture up for a moment: Marathon's alien weapon as it
  fires. The page's "Reduce screen flashes" setting makes it slower and weaker.
- A `flash` part is either `flash()` (a burst of fire) or `halo()` (a thin glow
  around the whole gun).
- `preview.html` draws a model with the engine's own shaders and the MML, so a
  change shows without building the engine. Serve the repository's root
  (`python3 -m http.server`), open `/tools/weapons3d/preview.html` and call
  `draw({...})` from the console; the options are listed in the file.
