# Saltlight

An original first-person shooter in plain JavaScript, drawn in true 3D with
[three.js](https://threejs.org). You go down into a drowned lighthouse: five
levels, five weapons, four kinds of creature and a boss. It is separate from the
Marathon port in the rest of this repository and shares no code, maps, art or
sound with it.

Levels, models, textures, sounds and music are all made by code when the page
loads, so there are no asset files. three.js is the only library, and nothing is
bundled.

## Run it

    npm install
    npm start          # http://localhost:5173

    npm test           # rules, plus a bot that plays every level to its exit
    npm run build      # copies the game into dist/, ready for any static host
    npm run e2e        # plays dist/ in headless Chromium (run build first)

## Where things are

| File | What it does |
| --- | --- |
| `src/world.js` | The level grid: solid and air cells, collision, rays, path search |
| `src/levels.js` | The five levels, as rooms, stairs, doors, lifts, water and creatures |
| `src/defs.js` | Numbers for weapons, creatures, pickups and difficulty |
| `src/sim.js` | All the rules, at 60 fixed steps a second. Draws nothing, reports events |
| `src/light.js`, `src/shaders.js` | Light baked into a 3D map at load, and the shader that reads it |
| `src/mesh.js`, `src/textures.js`, `src/models.js` | Walls and trim, surfaces, creatures, weapons and furniture |
| `src/render.js`, `src/hud.js`, `src/audio.js`, `src/input.js` | Picture, gauges and chart, sound, controls |
| `src/main.js` | Menus, saving and the frame loop |
| `test/bot.js` | The automatic player used by the tests |

Rooms can sit above one another, because the grid is fully 3D. After changing a
level, run `npm test`: it checks that nothing is inside a wall and that the level
can still be finished.

Progress is kept in the browser's local storage: at the start of each level and
at every bell. Controls are listed on the title screen; a gamepad and touch also
work.
