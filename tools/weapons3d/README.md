# 3D weapons

Source of the models in `web/plugins/3D Weapons`: the nine weapons in the
player's hands, the gloves and the shell casings. They are modelled in Python
from simple solids, after the original sprites, so no art files are needed.

```sh
pip install numpy scikit-image fast-simplification
cd tools/weapons3d
python3 models.py "../../web/plugins/3D Weapons/models"           # all
python3 models.py "../../web/plugins/3D Weapons/models" magnum    # one
```

- `models.py`: the shapes and materials. `sdf.py`: the solids, meshing, baked
  shading and the `.a1w` file format (read by `RenderMain/WeaponModels.cpp`).
- Placement, recoil, reloads and muzzle flashes are keyframes in
  `web/plugins/3D Weapons/weapons.mml`, which documents its elements. Changing
  them needs no new models.
- `preview.html` draws a model with the engine's own shaders and the MML, so a
  change shows without building the engine. Serve the repository's root
  (`python3 -m http.server`), open `/tools/weapons3d/preview.html` and call
  `draw({...})` from the console; the options are listed in the file.
