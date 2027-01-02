# Marathon, Marathon 2 and Marathon Infinity in the browser

This fork of [Aleph One](https://github.com/Aleph-One-Marathon/alephone) builds
the engine to WebAssembly with Emscripten and serves it with the three Marathon
games, which Bungie released for free distribution, as a static site.
Everything for the web build lives in `web/`; engine changes are small and
guarded by `__EMSCRIPTEN__` or harmless on native builds (see below).

## The three games

One page and one engine play all three (`games.js`). The page loads the game in
`?game=marathon`, `?game=marathon2` or `?game=infinity`, or else the one played
last in that browser. A first visit, or `?choose`, asks which. OTHER GAMES on the
pause screen and the main menu saves the game in progress and goes back to that
choice.

| | Marathon | Marathon 2 | Marathon Infinity |
| --- | --- | --- | --- |
| Data package (`package-data.sh`) | `marathon.data` | `marathon2.data` | `game.data` |
| Its own plugins | `plugins-marathon` | `plugins-marathon2` | `plugins` |
| 3D enemies, people and objects | yes, its own | yes, same as Infinity's | yes |
| 3D weapons | yes, its own (`plugins-marathon/3D Weapons`) | yes, same as Infinity's | yes |
| Kept in the browser as | `marathon.marathon.*` | `marathon.marathon2.*` | `marathon.*` |

Marathon 1's files are in older formats, which the engine converts as it loads
them. Its art is numbered differently, so nothing made for the other two may be
packaged with it. Marathon 2 shares Infinity's creatures, weapons and most
sprites, but none of its walls or skies.

## What works

- Single-player: menus, chapter screens, music and sound, and the OpenGL
  renderer on WebGL (through gl4es), verified up to starting and moving through
  the first level.
- 3D weapons in the player's hands (`plugins/3D Weapons`; models made by
  `tools/weapons3d`). Marathon 1 has its own set, shaped after its own sprites
  (`plugins-marathon/3D Weapons`). A weapon without a model, or the plugin
  switched off in the engine's plugin list, shows the original sprites.
- Sharper terminals: drawn at twice the resolution of their 640x480 layout,
  with the text in JetBrains Mono (`fonts/`, SIL Open Font License) and, in
  Marathon 2 and Infinity, the pictures upscaled 2x
  (`plugins-marathon2/HD Terminal Pictures` and
  `plugins-infinity/HD Terminal Pictures`, made by
  `tools/texture-upscale/terminal_pictures.py`). The words and the layout are
  Bungie's. The Marathon logos that open a terminal are vector drawings
  (`tools/terminals`); Marathon 1's, a shape in the game, is replaced by
  picture 1600 of `plugins-marathon/HD Terminal Pictures`.
- A voice reads the terminals, a paragraph at a time, and turns the page when
  it gets past the end; turning a page by hand takes over for the rest of that
  terminal, and the voice never closes one. "Read terminals aloud" in settings,
  there once a game has recordings (its `index.json` is `{}` until then), turns
  it off. The clips are in `web/voice/<m1|m2|inf>/<key>.m4a`, named by a
  hash of the paragraph's letters and digits, so `terminal-voice.js` finds them
  from the text on screen (`web_terminal_page` in `page.cpp`). They are
  recorded by `tools/terminal-voice` (Chatterbox, MIT licence, voice 3 in the
  steady-resolve tone Alex chose) and fetched only when a terminal is read.
  Scrambled text (Infinity's `^` codes, hex) and paragraphs of machine
  garbage aren't read as words: a garbled burst of the voice plays for each
  (`web/voice/garble/glitch`, made by `tools/terminal-voice/garble.py`);
  `GARBLE = 'static'` in `terminal-voice.js` swaps in radio static instead.
- 3D enemies: all eleven kinds, in all their colours (`plugins/3D Enemies`;
  models made by `tools/enemies3d`). Anything without a model, or everything
  with the plugin switched off, shows the original sprites.
- Saved games, quick saves, films and preferences live in `~/.alephone` in the
  browser's virtual file system, mounted on IndexedDB and synced every 10 s,
  when the tab is hidden and when it closes.
- Opened from https://dancepartygames.com, the game in progress and the saved
  games follow the player to any device (see "Saved progress on Dance Party
  Games").
- A game can be played after 18 to 24 MB, of up to 160 MB: the engine, and what
  its first level needs (`packages.js`). The page fetches the rest while the
  game is played, what the current level asks for first (`later.js`, packed by
  `pack-later.py`): 3D models, new art, sounds, music, terminal pictures and the
  later levels. Until they are there, or if they can't be fetched, the original
  sprites and art show; only a level's map has to be there before it starts. A
  thin bar at the bottom shows what is still to come of the level being played,
  and nothing shows for later levels. The browser keeps everything until it
  changes.
- `web/first-level.json` lists what each first level needs. After a change to
  the art, sounds or guns there, package the games with `FIRST_LEVEL=none` and
  run `web/test/first-level.mjs`, which writes it, then package them again.
- Phones and tablets: iOS reloads a page that takes too much memory, so there
  the page (`marathonSaveMemory` in `shell.html`) draws at most two pixels to a
  point, loads only the level's files, and has the engine shrink large
  textures. Computers get everything at full size.
- CHOOSE LEVEL on the main menu starts on any level, as holding keys while
  choosing New Game does on the desktop.
- Touch screens: while the player is in control, an overlay gives a movement
  stick (left half; push to the edge to run), drag to turn and look (right
  half), and buttons for fire, second trigger, use, previous and next weapon,
  map and pause. At a terminal, a tap reads on and buttons page back and leave.
  A mouse click switches back to mouse controls. The picture takes the shape of
  the screen (4:3 on an upright phone).
- The page's own menus (`menus.js`): the pause screen, settings, the controls
  for what the player is using (touch, keys, or an Xbox, PlayStation or
  Nintendo controller), and on touch screens the level and saved-game lists. A
  controller works them all.
- SAVE AND EXIT keeps the game, and CONTINUE on the main menu goes back to it.
  The game in progress is also saved every 30 seconds, on pausing and on
  leaving the page.
- A save terminal saves at once and says "Checkpoint saved" (`marathonGameSaved`
  in `shell.html`, called by `web/page.cpp`). It makes a new saved game, never
  replacing one; dying goes back to it, and CONTINUE has it from that moment. As in
  the original, a second use within 2 s does nothing.
- Accessibility settings: fewer screen flashes (on by default when the system
  asks for reduced motion), captions for what the crew say (what they mean, not
  their words), and motion sensor contacts with a shape for each kind.
- A download that fails or stalls says so and offers a retry.

Not yet: network play (browsers have no UDP/TCP sockets; the network code is
compiled in but finds no sockets), film export, and typing text (such as saved game
names) on a phone without a keyboard. The menu entries for network games are
hidden.

## Build

Needs Emscripten 4.0.x (`emcc`, `emcmake` on `PATH`), CMake, Python 3, git,
curl and xz.

```sh
git submodule update --init --depth 1
web/build-deps.sh                 # once, ~5 min: OpenAL Soft, libsndfile, Boost, asio -> build-web/deps
make -f web/Makefile -j4          # engine -> build-web/alephone.{js,wasm}
for g in marathon marathon2 infinity; do web/package-data.sh $g; done   # -> build-web/*.data{,.js}
cp web/shell.html build-web/index.html
cp web/games.js web/analytics.js web/packages.js web/hub.js web/later.js web/menus.js web/terminal-voice.js web/hud-weapons.js web/marathon3d*.js web/icons/* build-web/
cp -R web/vendor build-web/
cd build-web && python3 -m http.server 8080   # open http://localhost:8080/
```

Or build the same image CI deploys: `docker build -t marathon-web .` and
`docker run -p 8080:80 marathon-web`.

## Screenshots for dancepartygames.com

`web/dpg/` is served at `/dpg/`: `screenshot-640` and `screenshot-1280`, each as
`.webp` and `.jpg` (16:10, 640x400 and 1280x800). The Dance Party Games site
loads its picture of the game from there, so keep the names when replacing them.

## The picture on shared links

`web/dpg/link-preview.jpg` (1200x630, `og:image` in `web/shell.html`) is what chats
and social sites show with a link to the game. `tools/link-preview/make.mjs`
stages it in the running game and puts the title on it:

```sh
KEEP=shots node tools/link-preview/make.mjs https://marathon.dancepartygames.com/
SCENE=shots/3.png node tools/link-preview/make.mjs -     # the one you like best
```

Those sites keep the old picture for days under the same address. Give a new
picture a new file name to have it shown at once.

## Test

`web/test/smoke.mjs` plays the build in headless Chromium: the page loads, the
main menu renders, audio runs, a new game starts with the HUD and a 3D weapon showing, walking
changes the view, the mouse turns the player, releasing the mouse pauses the
game, and preferences survive a reload, with no page
errors.

```sh
cd web/test && npm ci && npx playwright install chromium
node smoke.mjs http://localhost:8080/
node menus.mjs http://localhost:8080/   # downloads that fail, terminals and menus by touch, pausing, exiting, a controller, a save terminal
node look.mjs http://localhost:8080/    # the mouse turns and looks up, and walking leaves the view alone
node enemies.mjs http://localhost:8080/ # a 3D enemy stands, fights and dies
node hits.mjs http://localhost:8080/    # bullets leave marks that show, on walls and creatures, and holes that stay
node games.mjs http://localhost:8080/   # Marathon and Marathon 2, and the choice of game
node later.mjs http://localhost:8080/   # what is fetched while playing: the first level is complete, later ones wait or fill in, the loader
node hub.mjs http://localhost:8080/     # saved progress, with a stand-in hub
```

To look at new art without packaging the game again, `tools/survey/shoot.mjs`
photographs a level's rooms, skies, liquids and switches from the same spots
each time, with any plugin folder put in place of the packaged one.

CI (`.github/workflows/web.yml`) runs Aleph One's native unit tests on Linux,
builds the Docker image and runs the browser tests against it. It runs on
release branches, release tags and pull requests, and by hand on any branch:
`gh workflow run web.yml --ref <branch>`. Pushes to main run nothing, so run
the tests before pushing. Upstream's native release builds (`ci-build.yml`) run
on demand only.

The image compiles the engine in a layer of its own, built only from
`Source_Files` and the compile files in `web/`, so a change to the page, the
plugins or the tests builds without recompiling it. If the engine starts to
need another file, add it to that layer's `COPY` in the `Dockerfile`.

## Release

Work lands on `main`, which never deploys. https://marathon.dancepartygames.com
changes only on a release, cut only when Alex says to release. Versions are
semver and belong to this web build, not to Aleph One. Pick the next one (patch
for fixes, minor for features) and cut a release branch from main:

```sh
git ls-remote --tags origin 'v*'     # released versions
git fetch origin main
git push origin origin/main:refs/heads/release/X.Y.Z
```

CI tests that branch, publishes the image to GHCR as `vX.Y.Z`, creates the
`vX.Y.Z` tag, pins the Coolify app to it, deploys, checks the live site and
creates the GitHub Release. Pushing a `vX.Y.Z` tag on main does the same.

- If CI fails before the tag exists, commit the fix to the release branch and
  push it. After that, release the next patch version.
- Watch the run until it passes. Then bring any fixes made on the release branch
  back to main (fast-forward or cherry-pick) and delete the branch
  (`git push origin --delete release/X.Y.Z`). The tag keeps the release.
- To roll back, set the Coolify app's image tag to an older `vX.Y.Z` and
  redeploy. The app and server are in `deployment.yaml`.

## How the port works

| Piece | Web build |
| --- | --- |
| Build | `web/Makefile`; `web/sources.py` reads the source lists from the automake `Makefile.am` files, so upstream additions are picked up |
| Config | `web/config.h` and `web/confpaths.h` stand in for configure's output; game data is at `/game` |
| Main loop | `-sASYNCIFY`: the engine's sleeps and `yield()` call `emscripten_sleep`, handing control back to the browser |
| Audio | OpenAL Soft 1.23.1 rendered through SDL audio with `ALC_SOFT_loopback`, as on desktop (linked by path; `-lopenal` would pick Emscripten's JS OpenAL, which lacks loopback) |
| Decoding | libsndfile with Ogg Vorbis (FLAC and Opus are built because libsndfile requires them for Ogg) |
| Exceptions | `-fexceptions` (JS-based; Asyncify can't unwind native wasm exceptions) |
| Threads | none: asio built with `ASIO_DISABLE_THREADS`, OpenAL Soft's event thread skipped |

Engine changes for the browser:

- `CSeries/csmisc_sdl.cpp`: sleeps and `yield()` hand control to the browser.
- `Misc/interface.cpp`, `XML/XML_LevelScript.cpp`, `RenderOther/fades.cpp`:
  loops that wait for a music fade or screen fade call `yield()`, because the
  fade advances in the audio callback, which can't run inside a busy loop on a
  single thread.
- `Misc/alephversion.h`: platform name "Web".
- `Input/mouse_sdl.cpp`, `shell.cpp`: mouse look uses pointer lock (SDL's
  warp emulation can't capture a browser cursor), motion without the lock is
  ignored so the view never follows the cursor, and losing the lock (the
  browser takes Escape for that) pauses the game while `shell.html` shows the
  pause screen.
- `Input/mouse_sdl.cpp`, `Misc/vbl.cpp`: touch controls. The page calls the
  exported `marathon_touch_buttons`, `marathon_touch_look` and
  `marathon_touch_menu`; held buttons become action flags (independent of key
  bindings) and drags feed mouse look without pointer lock. The engine tells
  the page when the player is in control with `window.marathonPlaying`.

- `web/page.cpp`: the engine's side of the page's menus: settings, pause
  commands, level and saved-game lists, terminal page turns, captions. Requests
  from the page run from the main loop (`web_page_idle`). Called from
  `Input/mouse_sdl.cpp`, `RenderOther/computer_interface.cpp`,
  `RenderOther/fades.cpp`, `GameWorld/monsters.cpp` and `shell.cpp`.
- `RenderOther/screen.cpp`: the picture follows the page's shape
  (`web_follow_canvas_shape`).
- `RenderOther/computer_interface.cpp`, `screen.cpp`, `FontHandler.cpp`,
  `images.cpp`: terminals drawn at `terminal_render_scale` (2 in the browser):
  layout rectangles, insets, the terminal font and Bungie's pictures scale
  with it, and a plugin's PNG or JPEG picture is taken as already at that
  size. `OverheadMapRenderer.cpp`: a terminal's checkpoint map one zoom step
  larger, without that step's labels. Marathon 1's opening logo is a plugin's
  picture 1600 when there is one.
- `Misc/preferences.cpp`: 60 frames a second by default. The game itself still
  runs at 30 ticks a second.
- Looking around:
  - `RenderOther/ViewControl.cpp`: 90° across a 16:9 screen instead of 80° (a
    setting on the page). Wider screens see a little more to the sides instead
    of much less above and below (`View_GetHalfAngleTangents`).
  - `RenderMain/OGL_Setup.cpp`, `render.cpp`: looking up and down tilts the
    view instead of sliding the picture as the software renderer did, and what
    is visible is worked out for the tilted picture.
  - `Misc/preferences.cpp`: walking no longer levels the view. This and the
    tilt are also turned on once for players with older saved preferences.
  - `GameWorld/interpolated_world.cpp`: the picture follows the mouse and touch
    on the next frame, not after the next game tick or two. The game itself
    gets the same motion at the same time as before.
  - `GameWorld/physics.cpp`: looking up and down goes to 55° instead of the 30°
    in the physics files (`look_further` in `CSeries/FilmProfile.h`). Older
    films keep 30°, so they still play back as recorded.
  - `RenderMain/RenderSortPoly.cpp`: the engine finds what is visible in an upright
    cone, and a steep picture with a wide view reaches past it, straight up or
    down and behind. `add_polygons_past_cone` walks through the openings in the
    picture itself and adds what the cone missed.
  - `RenderMain/Shaders/landscape*.frag`: above its picture the sky fades into the
    even colour of the picture's edge, and past 30° it moves with the walls.
  - `Misc/vbl.cpp`: the glance left and right keys do nothing until quick looks
    are turned on (a setting on the page).

- `RenderMain/WeaponModels.cpp`: draws the weapons in the player's hands from
  3D models named in MML (`<opengl><weapon_model>`), in the shader renderer.
  `GameWorld/weapons.cpp` passes it how far each weapon's animation is.
  A part can follow the ammo left in the magazine (`ammo_roll`), for dials, and
  glow as the weapon charges up (`charge_glow`), for the fusion pistol's lights.
  With `finish` a sequence's keys play to their end even when the game goes back
  to the weapon at rest sooner, as the first Marathon does halfway a punch.

- `RenderMain/LitModels.cpp`: draws the models Aleph One can show in place of
  sprites (`<opengl><model>` in MML) from vertex buffers with light that follows
  their shape, if they say `lit="true"`. Without it the engine poses every
  vertex on the CPU and uploads it again each frame (about 1.2 MB per creature).
  `RenderMain/OGL_Setup.cpp`: models are always on in the browser, because
  Marathon Infinity's default preferences turn them off.

## Saved progress on Dance Party Games

The hub opens the game in a frame with `?dpg=…&dpg_player=<id>` and keeps one
save per player, up to 64 KB of JSON
([developer guide](https://dancepartygames.com/developers), "Save progress").
`web/hub.js` packs and sends the save; `shell.html` decides what goes in it.

- **What is saved:** the game in progress, the saved game the player goes back
  to when they die, then the newest other saved games that fit. Preferences
  stay in the browser. The hub shows the level's name as the progress line.
- **When:** every 30 s while playing, on using a save terminal, and when the game pauses, the tab is
  hidden or the game quits. The hub can't hear a frame that is already closing,
  so closing the page can lose up to 30 s on other devices.
- **Size:** a save is about 330 to 620 KB, nearly all of it the level, which
  the game's map file already has. Each save is XORed with its level's records
  in the map and gzipped: 8 KB for Infinity's first level, 18 KB for its
  biggest. A save therefore needs the same map file; its checksum is stored and
  checked.
- **Three games, one save:** each game has its own part of the save, and saving
  one carries the others' parts along. When they don't all fit, the games in
  progress go before saved games.
- **Loading:** the hub's save replaces the browser's copy unless that copy is
  of the same save. Until the hub's save has been read, and if it can't be,
  nothing is sent, so it is never replaced unseen.
- **Shared browsers:** on the hub, the browser's copy (localStorage and
  IndexedDB) is kept per `dpg_player`, and only in memory without one. Progress
  made at marathon.dancepartygames.com directly stays separate.

## Visitor counts

See [docs/features/visitor_counts.md](../docs/features/visitor_counts.md).

## Updating from upstream

```sh
git remote add upstream https://github.com/Aleph-One-Marathon/alephone.git
git fetch upstream && git merge upstream/master
```

## Legal

Aleph One is GPL 3. Marathon® is a trademark of Bungie, Inc.; the scenario data
is Bungie's, distributed by the Aleph One project with Bungie's permission.
