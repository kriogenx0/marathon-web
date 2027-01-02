# 3D enemies

Source of the models in `web/plugins/3D Enemies`: all eleven kinds of enemy. They
are modelled in Python from simple solids after the original sprites, with the
solids of `tools/weapons3d/sdf.py`, so no art files are needed.

```sh
pip install numpy scipy scikit-image fast-simplification pillow xatlas
cd tools/enemies3d
python3 trooper.py                                          # writes into the plugin, up to ~1 min
python3 trooper.py --out /tmp/try --look /tmp/look.png      # elsewhere, and a picture of the poses
python3 trooper.py --out /tmp/try --close /tmp/one.png --frame 0.2   # sequence 0, frame 2, up close
python3 trooper.py --poses                                  # only its poses, in seconds: the mesh and the skin stay
```

`--only 0,2` limits `--look` to some of the sequences.

- `rig.py`: skeleton, posing from hand and foot positions, baked skins, and the
  files the engine loads: Dim3 for the bones, and two small binary files
  (described in `Source_Files/ModelView/Dim3_Loader.cpp`) for the shape (`.a1m`)
  and the poses (`.a1p`), because reading those as XML made levels start seconds
  later, and held the game up when a model came while it was being played.
- `kit.py`: what the enemies share: walking, falling, lying, torn limbs, blood,
  flashes, the MML file and the commands above. `shapes.py`: shared solids.
- `human.py`: a real human body for the characters that are people, from
  [MakeHuman](http://www.makehumancommunity.org) (base mesh, shape targets, skeleton
  weights and skin, all CC0; `ref/human` holds the parts used). It is brought into the
  rest pose and turned into a solid, so clothes are shapes a little larger than the body.
  `people.py` dresses it (`Figure`) and has the poses that people share.
- `player.py` writes two models, the player's legs and torso, because the game draws them apart.
- `inhand.py` turns the guns of `items.py` into the ones that the player holds: smaller, and with fewer triangles, because one model may have 21,845 at most. Change a gun there and build `player.py torso` again.
- `fighter1.py`, `looker.py`, `hunter1.py`, `enforcer1.py`, `hulk1.py`, `compiler1.py` (its shot: `bolt1.py`), `juggernaut1.py` (its shot: `missile1.py`), `trooper1.py`, `wasp.py`, `drone1.py`, `leader.py`, `crew1.py`, `player1.py` (two models, like `player.py`), `shots1.py` (what they and the player shoot, like `shots.py`), `bullet1.py` (where their bullets hit, and the faint trail of light a bullet draws: the `<tracer>` element), `smoke1.py`: creatures and people of the first game, which has its own
  art (`Creature(..., first=True)`). They go to `web/plugins-marathon/3D Enemies`, packaged with Marathon 1 only.
- `items.py` has everything that can be picked up, laid out in the pixels of its sprite (`Side`). `items1.py` has the same for the first game; its rocket launcher
  takes its shapes from `../weapons3d/m1_launcher_whole.py`.
- `scenery.py` has what stands and hangs around the levels, also in sprite pixels; ceiling lamps start at the ceiling. `scenery1.py` has the same for the first game.
- One file for each enemy: its bones, shapes, poses and colours. There is one pose
  for each frame of each of the sprite's sequences, in the same order, so the game's
  timing (when a blow lands, how long a death takes) is unchanged; the engine
  blends between them. A sequence can have more poses than the sprite has frames:
  the engine spreads them over the same time, for a death that keeps moving
  (`bursting()` in `hummer.py`).
- `web/plugins/3D Enemies/*.mml`: which sequences each model replaces, and the
  skin of each colour variant.

To add one: list its sequences and frames from the Shapes file, write a file like
`trooper.py`, and add its MML file to `Plugin.xml`. Compare its width with the
sprite's; solids look wider than drawings. The engine counts corners in 16 bits, so
a model can have at most 21,845 triangles (`kit.py` checks; lower `detail`).
A shot lights the creature that fires it: `Creature(flash=(burst, colour, reach))`
writes a `<flash>` element for each frame in which the burst shows, and the shader
lights the body from there. Keep the burst itself small.
Bone names have at most seven letters: the engine compares eight characters, and a
longer name silently never gets its poses (`rig.py` refuses them).
Blood is drops that each fly on their own: `Source_Files/GameWorld/blood.cpp` lets them
leave the wound in strands that tear, fall, splatter on floors, walls and ceilings and
run down the walls. It is only there to be seen, and dries up after 40 seconds.
`blood.py` gives each creature its colour, from `kit.BLOOD`, and the `<blood>` element that
says how many strands leave a hit and the shot that kills. It also makes the `<sparks>` of a
hit on armour, a small model in a few kinds; the engine (`spill_blood()` in
`Source_Files/GameWorld/ephemera.cpp`) picks one at random. A new creature needs a line in
the tables `LATER` or `FIRST`.
Where a shot lands it leaves a splat on the body (`struct Wound` in `blood.h`). The
renderer looks for the place on the model in the pose it is in (`ModelPoses::find_place()`)
and keeps it as a place on the model at rest, so the splat moves with the skin, also when
the body falls. `bled()` in `lit_model.frag` paints it, in the thin and thick colours of the
creature's strip of blood. Armour that sparks gets its splat from the shot that kills.
Splashes in liquids are made of the same flying drops: `splash_up()` in `blood.cpp` throws
strands from the surface and, for a large splash, a crown of liquid whose rim points fall
together. They replace the game's splash sprites and are drawn after the surface, so the
liquid shows through them. `DEEP` and `THROUGH` in `blood.py` hold each liquid's colours and
how clear it is. A `-surface.jpg` has to be as large as the skin beside it: the engine drops
it without a word if it isn't.
`kit.play()` turns a few key poses into a moving death, one pose for each tick, with
flying drops and a spreading puddle. The game picks any of the sprite's corpses for
the body that stays, so every corpse pose has to equal the one the death ends in.
Every creature has more than one way to die: `Creature(..., others=)` gets the mesh and
gives other poses for a death's sequence, and as many, in the same order, for the bodies
that they end in. `falls.py` makes them: bodies that fall forward, to a side or another way on
their back (`laid_down()` lays a body on the ground by its own mesh, so that it neither
sinks in nor floats), parts that land elsewhere, drones that come down turned. They stand
behind the sprite's own sequences in the `.a1p` file, each with a `<seq_map other="true">`
in the MML file that says which sequence it stands in for. The engine picks by the creature's place in its
list of objects (`ModelPoses::way_to_show()`), which the body keeps, also in a saved game.
Timing, and where the body lies, are the game's.
Between two actions the body moves from how it was last seen to the next pose, bone by
bone (`Source_Files/RenderMain/ModelMotion.cpp`), and turns as smoothly: the sprites jump
there. So a pose may differ from the one before as much as Bungie's does, such as the
fighter's staff, which is on one side while it runs and on the other when it strikes.
`web/test/enemies.mjs` fails when a fighter jumps, or when five that die leave the same body.
A `Material` with `gloss=kit.GLASS` is see-through; with `glow=1` as well it is a soft
ball of light or gas.
Drawing is in `Source_Files/RenderMain/LitModels.cpp`.
