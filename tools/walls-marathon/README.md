# Marathon 1's walls, drawn anew

Every wall of the first Marathon as a real material at 1024 pixels, in place of
the upscaled 128-pixel original: shapes and lettering with clean edges, and
steel, paint, concrete, rock, glass or the aliens' shell between them, with
worn edges and dirt in the corners. Nothing comes from a community pack. The
pictures are code, Bungie's own colours and stains, and two CC0 scans
(`../texture-upscale/detail`).

```sh
SHAPES="data/Scenarios/Marathon/Shapes.shps"
python3 tools/walls-marathon/make.py "$SHAPES" "web/plugins-marathon/HD Textures"            # all, about 2 minutes
python3 tools/walls-marathon/make.py "$SHAPES" "web/plugins-marathon/HD Textures" 18 17:5    # a collection, one wall
WALL_SIZE=512 python3 tools/walls-marathon/make.py "$SHAPES" x 18 --preview sheet.png        # a quick look, next to the originals
```

- `c02.py` (alien ships), `c17.py`, `c18.py`, `c19.py`: a function for each wall, named by its bitmap number. Positions are in the original's pixels, 0 to 128.
- `parts.py`: what several walls share. `wall.py`: shapes, materials, wear, and how they become a colour picture and a relief.
- Each wall gets `cNN_bNNN_albedo.jpg` (1024) and `cNN_bNNN_bump.jpg` (512: normal x, normal y, roughness).
- The normal's y points **up** the wall in `Shaders/bump.frag`. `../texture-upscale/make_material_maps.py` has it the other way round.
- Not drawn here: stars (2:4, 17:24, 18:21), slime and lava (2:30, 2:31, 19:29), and the switches and terminals (collections 8 and 24).
- See it in the game with `tools/survey/shoot.mjs`.
