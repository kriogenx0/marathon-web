# 3D enemies

Source of the models in `web/plugins/3D Enemies`: so far the Pfhor fighter. They
are modelled in Python from simple solids after the original sprites, with the
solids of `tools/weapons3d/sdf.py`, so no art files are needed.

```sh
pip install numpy scipy scikit-image fast-simplification pillow xatlas
cd tools/enemies3d
python3 fighter.py "../../web/plugins/3D Enemies/models"                  # ~10 s
python3 fighter.py /tmp/try --look /tmp/look.png                          # and a picture of the poses
```

- `rig.py`: skeleton, posing from hand and foot positions, baked skins, and the
  Dim3 files Aleph One loads by itself.
- `fighter.py`: the fighter's bones, shapes, poses and colours. There is one pose
  for each frame of each of the sprite's sequences, in the same order, so the game's
  timing (when a blow lands, how long a death takes) is unchanged; the engine
  blends between them.
- `web/plugins/3D Enemies/fighter.mml`: which sequences the model replaces, and
  the skin of each colour variant.

To add an enemy: list its sequences and frames from the Shapes file, write a file
like `fighter.py`, and add its MML file to `Plugin.xml`. Drawing is in
`Source_Files/RenderMain/LitModels.cpp`.
