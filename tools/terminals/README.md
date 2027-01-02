# Terminals

The fronts of the computer terminals and save points in the walls, and the
Marathon logos on the page that opens a terminal. The aliens' save terminal in
the first Marathon (24:3) is drawn by `../walls-marathon/switches.py`.

```sh
python3 -m venv venv && venv/bin/pip install pillow numpy scipy fonttools
```

## Fronts

`fronts.py` draws each wall collection's terminal picture again, with every
screen, lens, word and emblem where Bungie has it, because each level shows the
part that fits its recess. It writes the colour, relief and glow textures into
an HD Textures plugin and lists them in its `textures.mml`. Run it after
`texture-upscale/make_plugin.py` and `add_material_maps.py`, which write the
older upscaled ones.

```sh
python3 ../texture-upscale/extract_shapes.py "data/Scenarios/Marathon 2/Shapes.shpA" orig 17,18,19,21
python3 ../texture-upscale/terminal_pictures.py extract "data/Scenarios/Marathon 2/Map.sceA" pics/marathon2
python3 ../texture-upscale/terminal_pictures.py extract "data/Scenarios/Marathon Infinity/Map.sceA" pics/infinity
python3 fronts.py marathon2 orig pics "web/plugins-marathon2/HD Textures"      # ~10 s a front
```

| Game | Collections | Plugin |
| --- | --- | --- |
| `marathon` | 8 (bitmap 0) | `web/plugins-marathon` |
| `marathon2` | 17, 18, 19, 21 (bitmap 4) | `web/plugins-marathon2` |
| `infinity` | 17 to 21 (bitmap 4) | `web/plugins` |

Words that can't be read in Bungie's pictures are filled in with names and
numbers from the terminals' own top and bottom lines. Two are guesses:
"RESTRICTED ACCESS TO AUTHORIZED PERSONNEL" (Marathon) and "Talking are you
tough guy?" (Infinity).

## Logos

`logos.py` draws the SVGs in `logos/` over Bungie's pictures, and `render.mjs`
turns them into the PNGs of the HD Terminal Pictures plugins at twice the size:
`marathon.svg` (Marathon), 1600, 1603, 1605 and 1607 (Marathon 2; Infinity has
the same 1600 and 1605, its 1622 is Marathon 2's 1603, and its own 1603 is
`1603-infinity.svg`).
