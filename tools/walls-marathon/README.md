# Marathon 1's walls and all three games' switches, drawn anew

Every wall of the first Marathon, and every switch, chip slot and breakable
wire panel of Marathon, Marathon 2 and Infinity, as a real material at 1024 pixels, in place of
the upscaled 128-pixel original: shapes and lettering with clean edges, and
steel, paint, concrete, rock, glass or the aliens' shell between them, with
worn edges and dirt in the corners. Nothing comes from a community pack. The
pictures are code, Bungie's own colours and stains, and two CC0 scans
(`../texture-upscale/detail`).

```sh
SHAPES="data/Scenarios/Marathon/Shapes.shps"
python3 tools/walls-marathon/make.py "$SHAPES" "web/plugins-marathon/HD Textures"            # all, about 2 minutes
python3 tools/walls-marathon/make.py "data/Scenarios/Marathon 2/Shapes.shpA" "web/plugins-marathon2/HD Textures" --game marathon2
python3 tools/walls-marathon/make.py "data/Scenarios/Marathon Infinity/Shapes.shpA" "web/plugins/HD Textures" --game infinity
python3 tools/walls-marathon/make.py "$SHAPES" "web/plugins-marathon/HD Textures" 18 17:5    # a collection, one wall
WALL_SIZE=512 python3 tools/walls-marathon/make.py "$SHAPES" x 18 --preview sheet.png        # a quick look, next to the originals
```

- `c02.py` (alien ships), `c17.py`, `c18.py`, `c19.py`: a function for each wall, named by its bitmap number. Positions are in the original's pixels, 0 to 128.
- `switches.py`: the switches, and the aliens' save terminal (24:3), whose lit marks also get a `_glow.png`. A pair of pictures, on and off, is drawn by one function, so only what the switch moves or lights differs. On and off must stay as easy to tell apart as in the originals. Lights are deep in colour, not pale, and raised with bevelled edges; brickwork, dents and wear must not be smoothed away (Alex's comments, 2027-01-02).
- `upscaled/`: the pictures the switches and the alien save terminal had before, upscaled from Bungie's. `switches.py` takes their brickwork, dents and scratches (`old`, `weather`).
- `parts.py`: what several walls share. `wall.py`: shapes, materials, wear, and how they become a colour picture and a relief.
- Each wall gets `cNN_bNNN_albedo.jpg` (1024) and `cNN_bNNN_bump.jpg` (512: normal x, normal y, roughness).
- The normal's y points **up** the wall in `Shaders/bump.frag`. `../texture-upscale/make_material_maps.py` has it the other way round.
- Not drawn here: stars (2:4, 17:24, 18:21), slime and lava (2:30, 2:31, 19:29), terminals (8:0, 8:7; bitmap 4 in the later games; see `../terminals`) and recharge stations (8:3, 8:4, 24:1, 24:2; bitmaps 2 and 3).
- `WALL_JOBS=4` draws fewer at once, for a computer short of memory.
- See it in the game with `tools/survey/shoot.mjs`; `SWITCHES=1 ONLY=switch` photographs each switch on and off.
