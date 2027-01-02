## Game

- **Dimensions:** 3D (first-person shooter on the Aleph One engine).
- **Art style:** Realistic. Alex chose it on 2026-12-23 ("go with photorealistic"), so every visual change follows `docs/rules/game-realistic-3d.md`.
- **What stays the same:** Alex also asked for "Marathon exactly how it is, on a new render engine". Maps, movement, weapons' behaviour, enemies' behaviour, sounds and level layouts stay as Bungie made them. Only the look changes. Where a game rule would change how the game plays, the game stays as it is and the gap is listed for Alex instead.
- **Reference:** the original Marathon art (the game's own Shapes and textures) is the starting point; realistic versions keep each surface recognisable.
- **Games:** Marathon Infinity, plus Marathon 1 and 2 (see web/README.md).

- **View:** slightly wider than the original (90° on a 16:9 screen) and with true perspective when looking up and down, and it stays where the player looks (Alex, 2027-01-01: field of view and looking around "slightly" better). Aiming limits, turning speed and the guns on screen are unchanged.
- **Save terminals are checkpoints** (Alex, 2027-01-02: "perhaps they are just checkpoints"): using one saves at once, without a dialog or a file name, and the screen says "Checkpoint saved". Each use makes a new saved game, so none is ever replaced; dying and CONTINUE go back to it.
- **Quick looks** (the glance left/right keys, Q and E or the D-pad) are off until turned on in Settings (Alex, 2027-01-02).

### Realistic look so far

- Walls and sprites: 2x AI-upscaled from the game's own textures (web/plugins/HD Textures).
- Walls of all three games: material maps (normal, roughness, scanned wear) from `tools/texture-upscale/make_material_maps.py`, drawn by `Source_Files/RenderMain/Shaders/bump.frag` with lighting that responds to view angle, a rough-metal highlight from the player's light, and slow variation that breaks up repeating tiles. `add_material_maps.py` adds them to a game's plugin; it keeps the lit screens of switches and terminals as drawn.
- Marathon 1's walls: drawn anew as real materials at 1024 pixels by `tools/walls-marathon` (Alex, 2027-01-01: "the wall textures could be remastered more for marathon 1"). Same layout, colours and lettering as Bungie's; terminals, recharge stations, stars, slime and lava are not part of it.
- Switches, chip slots and breakable wire panels of all three games: drawn anew the same way by `tools/walls-marathon/switches.py` (Alex, 2027-01-02: "Switches need remastering too"). On and off differ as in Bungie's pictures. Lit ones glow softly (`glow()` there; not Marathon 2's coll. 17 and 18, which Alex wants left as they are): a `_glow.png` that the game adds to the picture.
- Terminals and save points in the walls: redrawn by `tools/terminals/fronts.py` with everything where Bungie has it: casings in relief, domed lenses, and dark glass with sharp lit marks that also show in the dark. Bungie's illegible dashes are real names and numbers from the terminals' top and bottom lines. Marathon's steel one is embossed like Bungie's, lit from the top left (Alex, 2027-01-02: "this is embossed"). The aliens' save terminal in Marathon 1 (24:3) is drawn by `tools/walls-marathon/switches.py`. Its figures keep Bungie's uneven strokes and shading, not ruled lines and true circles (Alex, 2027-01-02, of the original: "this feels more like a drawing and i like that").
- The Marathon logos that open a terminal: vector drawings over Bungie's (`tools/terminals/logos`; Alex, 2027-01-02).
- Skies: new pictures drawn by `tools/skies` (2048x1024, everything where Bungie's has it); Marathon 1's star tile too.
- Liquids: `Source_Files/RenderMain/Shaders/liquid.frag` gives water, sewage, goo and Jjaro liquid moving waves, rings from splashes and waders, reflections of the sky or ceiling, kept soft (Alex, 2026-12-31: the highlight was too strong), and depth; lava has a cooling crust (`tools/liquids/lava.py`). Splashes are flying drops and a crown of liquid in 3D instead of the old pictures (`Source_Files/GameWorld/blood.cpp`). Height, currents and swimming are untouched.
- See-through walls: smooth outlines, rounded bars and material maps from `tools/texture-upscale/grilles.py`. Marathon 2's stone one (18:9) is redrawn as carved, open windows by `windows.py` (Alex, 2026-12-31).
- On-screen display: a glass-fronted motion sensor and lit health and oxygen tubes, drawn by `tools/hud/hud.py`. The sensor sits in the bottom-left corner with the tubes beside it (Alex, 2026-12-31); same readings.
- Bullets in Marathon 1: Bungie's can't be seen in flight, and from behind the gun their hits are only a few pixels wide. Alex, 2027-01-02: "i cant see bullets in marathon 1". So each draws a streak of light from the gun to where it hits, which lingers a moment, and the hit glows and throws 3D sparks (`trace_bullet()` and `light_hit()` in `Source_Files/GameWorld/blood.cpp`, `tools/enemies3d/bullet1.py`; the `<tracer>` in `bullet.mml` turns the streak and the glow on). Speed, aim and damage are untouched.
- Bullet holes: bullets leave holes in walls, floors, ceilings and doors, and these stay (Alex, 2027-01-01: "itd be cool if bullet holes stuck around even though that wasnt a thing either"). The newest 300 in a level are kept; they are not saved with the game. `pierce()` in `Source_Files/GameWorld/blood.cpp` places them, `Shaders/bullet_hole.frag` draws them, and `holes.mml` in each game's 3D Enemies plugin sets how many and how large. Fists, energy weapons and explosions leave none, nor do bullets in creatures, scenery, liquids, skies, screens and switches.
- Guns and enemies: 3D models (web/plugins/3D Weapons, 3D enemies).
- Creatures beside a wall: a 3D body reaches farther than the flat picture that the game was made for, so it is drawn a little off the wall, and limbs that still reach it are held back (`keep_off_walls` in `Source_Files/RenderMain/LitModels.cpp`, `Shaders/lit_model.vert`; Alex, 2027-01-01: "Make sure characters arent in the wall"). Only the drawing moves: where a creature is, walks and can be hit stays Bungie's.
- Creatures' moves: from one action to the next, such as a fighter's staff going from one side to the other as it strikes, a 3D body moves there instead of jumping as the sprites do (`Source_Files/RenderMain/ModelMotion.cpp`; Alex, 2027-01-02: "all enemy movements should animate"). When a blow lands stays Bungie's.
- Deaths: four or five for each creature and person, and the player, each ending in its own body on the ground (`tools/enemies3d/falls.py`; Alex, 2027-01-02: "add variance to the bodies on the ground", "and possibly the deaths"). How long a death takes and where the body lies stay Bungie's.

### Known gaps against the realistic rules

- Base textures (other than Marathon 1's walls) still carry the original painted-in shading, and lights come from the engine's per-surface light levels, not placed lamps, so there are no cast shadows or bounced light.
- Level geometry is the original blocky map geometry, kept on purpose.
- Water, sewage and the alien liquids still show the original patterns, upscaled, under the new waves and reflections.
- The liquids' surfaces stay flat planes; waves are in the light, not the shape, so the waterline on a wall is straight.
