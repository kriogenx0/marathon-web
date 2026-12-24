# 3D weapons

Source of the models in `web/plugins/3D Weapons` and `web/plugins-marathon/3D
Weapons`: the weapons in the player's hands, the hands themselves and the shell
casings. The weapons are modelled in Python from simple solids, after the
original sprites. The hands are posed from the rigged hand in `ref/hand` (MIT).

```sh
pip install numpy scipy scikit-image fast-simplification trimesh networkx
cd tools/weapons3d
python3 models.py "../../web/plugins/3D Weapons/models"           # all
python3 models.py "../../web/plugins/3D Weapons/models" magnum    # one
```

- `hand.py`: poses the hand. Each finger curls until it touches the handle it is
  given, and the forearm always runs straight on from the hand. In `models.py`,
  `held()` puts a hand on a gun's grip: hand and arm are one brown suit with
  green panels, with no glove or sleeve edge.
- `models.py`: the shapes and materials. `sdf.py`: the solids, meshing, baked
  shading and the `.a1w` file format (read by `RenderMain/WeaponModels.cpp`).
- Placement, recoil, reloads and muzzle flashes are keyframes in
  `web/plugins/3D Weapons/weapons.mml`, which documents its elements. Changing
  them needs no new models.
- `preview.html` draws a model with the engine's own shaders and the MML, so a
  change shows without building the engine. Serve the repository's root
  (`python3 -m http.server`), open `/tools/weapons3d/preview.html` and call
  `draw({...})` from the console; the options are listed in the file.
