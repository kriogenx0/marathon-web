# Marathon Infinity in the browser

This fork of [Aleph One](https://github.com/Aleph-One-Marathon/alephone) builds
the engine to WebAssembly with Emscripten and serves it with the Marathon
Infinity scenario, which Bungie released for free distribution, as a static site.
Everything for the web build lives in `web/`; engine changes are small and
guarded by `__EMSCRIPTEN__` or harmless on native builds (see below).

## What works

- Single-player: menus, chapter screens, music and sound, and the software
  renderer, verified up to starting and moving through the first level.
- Saved games, quick saves, films and preferences live in `~/.alephone` in the
  browser's virtual file system, mounted on IndexedDB and synced every 10 s,
  when the tab is hidden and when it closes.
- The 58 MB of game data downloads once and is then cached in IndexedDB.
- Touch screens: while the player is in control, an overlay gives a movement
  stick (left half; push to the edge to run), drag to turn and look (right
  half), and buttons for fire, second trigger, use, previous and next weapon,
  map and the game menu. Menus and dialogs take taps. A mouse click switches
  back to mouse controls.

Not yet: network play (browsers have no UDP/TCP sockets; the network code is
compiled in but finds no sockets), the OpenGL renderer (the engine uses
desktop OpenGL, not WebGL), film export, and typing text (such as saved game
names) on a phone without a keyboard.

## Build

Needs Emscripten 4.0.x (`emcc`, `emcmake` on `PATH`), CMake, Python 3, git,
curl and xz.

```sh
git submodule update --init --depth 1 "data/Scenarios/Marathon Infinity"
web/build-deps.sh                 # once, ~5 min: OpenAL Soft, libsndfile, Boost, asio -> build-web/deps
make -f web/Makefile -j4          # engine -> build-web/alephone.{js,wasm}
web/package-data.sh               # game data -> build-web/game.data{,.js}
cp web/shell.html build-web/index.html
cd build-web && python3 -m http.server 8080   # open http://localhost:8080/
```

Or build the same image CI deploys: `docker build -t marathon-web .` and
`docker run -p 8080:80 marathon-web`.

## Screenshots for dancepartygames.com

`web/dpg/` is served at `/dpg/`: `screenshot-640` and `screenshot-1280`, each as
`.webp` and `.jpg` (16:10, 640x400 and 1280x800). The Dance Party Games site
loads its picture of the game from there, so keep the names when replacing them.

## Test

`web/test/smoke.mjs` plays the build in headless Chromium: the page loads, the
main menu renders, audio runs, a new game starts with the HUD showing, walking
changes the view, the mouse turns the player, releasing the mouse pauses the
game with the controls shown, and preferences survive a reload, with no page
errors.

```sh
cd web/test && npm ci && npx playwright install chromium
node smoke.mjs http://localhost:8080/
```

CI (`.github/workflows/web.yml`) runs Aleph One's native unit tests on Linux,
builds the Docker image, runs the smoke test against it, publishes it to GHCR
and deploys it with Coolify to https://marathon.dancepartygames.com (details
in `deployment.yaml`). Upstream's native release builds
(`ci-build.yml`) run on demand only.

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
  controls; clicking the game resumes it.
- `Input/mouse_sdl.cpp`, `Misc/vbl.cpp`: touch controls. The page calls the
  exported `marathon_touch_buttons`, `marathon_touch_look` and
  `marathon_touch_menu`; held buttons become action flags (independent of key
  bindings) and drags feed mouse look without pointer lock. The engine tells
  the page when the player is in control with `window.marathonPlaying`.

## Updating from upstream

```sh
git remote add upstream https://github.com/Aleph-One-Marathon/alephone.git
git fetch upstream && git merge upstream/master
```

## Legal

Aleph One is GPL 3. Marathon® is a trademark of Bungie, Inc.; the scenario data
is Bungie's, distributed by the Aleph One project with Bungie's permission.
