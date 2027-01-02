// Checks the page's own menus in headless Chromium: a failed or stalled
// download offers a retry; by touch, a terminal can be read and left, the pause
// screen, settings, level and saved-game lists work, and every button is big
// enough; exiting a game keeps it for CONTINUE; a game controller works the
// menus and changes the hints; another game can be chosen and gone back from;
// captions, fewer flashes and the full screen; a save terminal saves at once, says
// so, and is where CONTINUE and dying go back to.
//
//   node web/test/menus.mjs [url] [part...]   (default http://127.0.0.1:8080/, all parts)
//
// Parts: download, touch, desktop, games, controller, checkpoint. They are
// independent, so they can run side by side. GAME and LEVEL (from 0) pick where
// checkpoint plays. Needs the same setup as smoke.mjs.
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';
import { install, savedGames, useTerminal, watch } from './save-terminal.mjs';

const [url = 'http://127.0.0.1:8080/', ...only] = process.argv.slice(2);
const SHOTS = process.env.SHOT_DIR || 'smoke-screenshots';
mkdirSync(SHOTS, { recursive: true });
const PHONE = { viewport: { width: 844, height: 390 }, deviceScaleFactor: 1, hasTouch: true, isMobile: true };

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required'],
});
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = false;
function check(ok, what) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) failed = true;
}
async function until(what, test, ms = 60_000) {
  for (const end = Date.now() + ms; Date.now() < end; await sleep(250)) if (await test()) return true;
  console.log(`     gave up waiting for: ${what}`);
  return false;
}

async function open(options, init) {
  const context = await browser.newContext(options);
  const page = await context.newPage();
  page.problems = [];
  page.setDefaultTimeout(60_000);
  page.on('pageerror', (e) => page.problems.push(e.message));
  if (init) await page.addInitScript(init);
  await load(page);
  return page;
}
async function load(page, game = 'infinity') {
  await page.goto(`${url}?game=${game}`);
  await page.waitForFunction(() => document.getElementById('play').disabled === false, null, { timeout: 180_000 });
}
const visible = (page, selector) => page.evaluate((s) => !document.querySelector(s).hidden, selector);
const press = (page, selector) => page.evaluate((s) => document.querySelector(s).click(), selector);
const shot = (page, name) => page.screenshot({ path: `${SHOTS}/menus-${name}.png`, timeout: 120_000 }).catch((e) => console.log(`     no screenshot ${name}: ${e.message.split('\n')[0]}`));
const playing = (page) => page.evaluate(() => !document.getElementById('hudweapon').hidden);

// Starts the engine with a Lua script of the test's own, and a new game.
async function newGame(page, lua, level = 0) {
  if (lua) await page.evaluate((lua) => {
    FS.mkdirTree('/game/Plugins/Test');
    FS.writeFile('/game/Plugins/Test/Plugin.xml', '<plugin name="Test" version="1.0" solo_lua="test.lua"/>');
    FS.writeFile('/game/Plugins/Test/test.lua', lua);
  }, lua);
  await press(page, '#play');
  check(await until('the main menu', () => visible(page, '#mainmenu'), 90_000), 'main menu shown');
  await press(page, `#mainmenu button[data-item="${level ? 20 : 1}"]`);
  if (level) {   // the engine's own list by mouse, the page's by touch
    await sleep(1_500);
    for (let i = 0; i < level; i++) { await page.keyboard.press('ArrowDown'); await sleep(60); }
  }
  // Chapter pictures wait for a key.
  return until('a level', async () => {
    if (await playing(page)) return true;
    await page.keyboard.press('Enter');
    await sleep(500);
    return false;
  }, 90_000);
}

// Buttons and other controls on show that a finger could miss.
const tooSmall = (page) => page.evaluate(() => [...document.querySelectorAll('button, select, input, #games a')]
  .map((n) => [n, (n.closest('label') || n).getBoundingClientRect()])
  .filter(([, r]) => r.width && (r.width < 44 || r.height < 44))
  .map(([n, r]) => `${n.ariaLabel || n.textContent || n.type} ${Math.round(r.width)}x${Math.round(r.height)}`));

// Opens the first level's first terminal soon after it starts.
const TERMINALS = `Triggers = {}
local ticks = 0
function Triggers.idle()
  ticks = ticks + 1
  if Level.index == 0 and ticks == 45 then Players[0]:activate_terminal(0) end
end`;

// Tells the page how far the player looks away from where they walk.
const GLANCE = `Triggers = {}
function Triggers.idle()
  local p = Players[0]
  print(string.format("GLANCE %.1f", math.abs((p.head_direction - p.direction + 180) % 360 - 180)))
end`;

const parts = {
  async download() {
    // Blocked: an error and a retry that works once the network is back.
    const context = await browser.newContext({ viewport: { width: 800, height: 600 } });
    const page = await context.newPage();
    await page.route('**/game.data', (r) => r.abort());
    await page.goto(`${url}?game=infinity`);
    const offered = () => page.evaluate(() => {
      const b = document.getElementById('play');
      return !b.disabled && b.textContent === 'RETRY' && document.getElementById('status').classList.contains('error');
    });
    check(await until('an error', offered, 10_000), 'a failed download says so and offers a retry');
    await shot(page, 'download-failed');
    // Hanging: the same, after a while.
    await page.unroute('**/game.data');
    await page.route('**/game.data', () => {});
    await page.reload();
    await sleep(3_000);
    check(!(await offered()), 'a slow download is given time');
    check(await until('an error', offered, 30_000), 'a stalled download offers a retry');
    await page.unroute('**/game.data');
    await press(page, '#play');
    await page.waitForFunction(() => document.getElementById('play')?.textContent === 'PLAY', null, { timeout: 90_000 });
    check(true, 'retrying downloads the game');
    await context.close();
  },

  async touch() {
    const page = await open(PHONE);
    // As if this game had a recording.
    await page.route('**/voice/inf/index.json', (r) => r.fulfill({ json: { '00000000': 1 } }));
    check(!(await tooSmall(page)).length, `start page buttons are 44 px or more (${await tooSmall(page)})`);
    check(await newGame(page, TERMINALS), 'a game starts by touch');
    check(await until('the terminal', () => visible(page, '#terminal')), 'a terminal shows its own buttons');
    check(!(await visible(page, '#touch')) && !(await playing(page)), 'the game controls and weapon picture hide while reading');
    check(!(await tooSmall(page)).length, `terminal buttons are 44 px or more (${await tooSmall(page)})`);
    await sleep(2_500);   // the terminal's opening picture
    await shot(page, 'terminal-1');
    const read = () => page.locator('#canvas').screenshot({ timeout: 120_000 });
    const first = await read();
    await page.touchscreen.tap(400, 180);
    await sleep(1_500);
    const second = await read();
    await shot(page, 'terminal-2');
    check(!second.equals(first), 'a tap turns the page');
    await page.touchscreen.tap(...await page.evaluate(() => {
      const r = document.querySelector('#terminal .leave').getBoundingClientRect();
      return [r.x + r.width / 2, r.y + r.height / 2];
    }));
    check(await until('the game', async () => !(await visible(page, '#terminal')) && await visible(page, '#touch'), 15_000),
      'the close button leaves the terminal and the game controls return');
    check(!(await tooSmall(page)).length, `game buttons are 44 px or more (${await tooSmall(page)})`);
    await shot(page, 'touch-level');
    // The engine draws at the screen's shape, so there are no black bars: the
    // HUD hands the page its own size along with the weapon picture.
    const shape = await page.evaluate(() => new Promise((done) => {
      const original = window.marathonHudWeapon;
      window.marathonHudWeapon = (...args) => {
        const shown = original(...args);
        if (args[0] >= 0) { window.marathonHudWeapon = original; done([args[5] / args[6], innerWidth / innerHeight]); }
        return shown;
      };
    }));
    check(Math.abs(shape[0] - shape[1]) < 0.02, `the picture fills a wide phone screen (${shape.map((n) => n.toFixed(2)).join(' of ')})`);

    await page.evaluate(() => Module._marathon_touch_menu());
    check(await until('the pause screen', () => visible(page, '#pause'), 10_000), 'the menu button pauses');
    check(await until('it to hide', async () => !(await playing(page)), 5_000), 'the weapon picture hides behind the pause screen');
    check(!(await tooSmall(page)).length, `pause buttons are 44 px or more (${await tooSmall(page)})`);
    await shot(page, 'touch-pause');
    await press(page, '#pause-controls');
    const controls = await page.textContent('#sheet-body');
    check(/Touch screen/.test(controls) && !/Mouse|Ctrl/.test(controls), 'the list of controls is the touch one');
    await shot(page, 'touch-controls');
    await press(page, '#sheet-back');
    await press(page, '#pause-settings');
    check(await until('the voice setting', () => page.evaluate(() => /aloud/.test(document.getElementById('sheet-body').textContent)), 5_000),
      'reading aloud can be turned off once there are recordings');
    check(!(await tooSmall(page)).length, `settings are 44 px or more (${await tooSmall(page)})`);
    await shot(page, 'touch-settings');
    await press(page, '#sheet-back');
    await press(page, '#resume');
    check(await until('the game', () => visible(page, '#touch'), 10_000), 'RESUME goes back to the game');

    await page.evaluate(() => Module._marathon_touch_menu());
    await until('the pause screen', () => visible(page, '#pause'), 10_000);
    await press(page, '#pause-exit');
    check(await until('the main menu', () => visible(page, '#mainmenu'), 30_000), 'SAVE AND EXIT returns to the main menu');
    check(!(await tooSmall(page)).length, `main menu buttons are 44 px or more (${await tooSmall(page)})`);
    await shot(page, 'touch-mainmenu');
    await press(page, '#mainmenu button[data-item="20"]');
    const levels = await page.evaluate(() => [...document.querySelectorAll('#sheet-body button')].map((b) => b.textContent));
    check(levels.length > 20 && !(await tooSmall(page)).length, `the level list fits a finger (${levels.length} levels, ${levels[1]})`);
    await shot(page, 'touch-levels');
    await page.evaluate(() => document.querySelectorAll('#sheet-body button')[1].click());
    await until('the menu to go', async () => !(await visible(page, '#mainmenu')), 10_000);
    check(await until('the level', async () => { await page.keyboard.press('Enter'); await sleep(500); return visible(page, '#touch'); }), 'picking a level starts it');
    check(await until('a save', () => page.evaluate(() => Module._marathon_resume_save() === 1), 20_000), 'the new game can be saved');
    const started = await page.evaluate(() => new TextDecoder('macintosh').decode(FS.readFile('/resume/game.sgaA')));
    await shot(page, 'touch-level-2');
    check(started.includes(levels[1]), `it is the level picked (${levels[1]})`);
    check(!page.problems.length, `no page errors (${page.problems})`);
    await page.context().close();
  },

  async desktop() {
    const page = await open({ viewport: { width: 1280, height: 800 } });
    let glance = null;
    page.on('console', (m) => { const t = m.text().match(/GLANCE (\S+)/); if (t) glance = Math.max(glance, +t[1]); });
    check(await newGame(page, GLANCE), 'a game starts');
    const items = await page.evaluate(() => [...document.querySelectorAll('#mainmenu button')].map((b) => b.textContent).join());
    check(!/NETWORK/.test(items), 'no network games are offered');
    const get = (id) => page.evaluate((id) => Module._marathon_get_setting(id), id);
    check(await get(3) === 60, `60 frames a second by default (${await get(3)})`);
    check(await get(7) === 90, `a field of view of 90° by default (${await get(7)})`);

    // Q looks left only once quick looks are turned on.
    const pressQ = async () => {
      glance = null;
      await page.keyboard.down('q');
      const looked = await until('a quick look', () => glance > 5, 3_000);
      await page.keyboard.up('q');
      return looked;
    };
    const looks = (on) => page.evaluate((on) => Module._marathon_set_setting(8, on), on).then(() => sleep(500));
    check(await get(8) === 0 && !(await pressQ()) && glance !== null, 'Q leaves the view alone by default');
    await looks(1);
    check(await pressQ(), 'with quick looks on, Q looks to the side');
    await looks(0);

    await page.keyboard.press('Escape');
    check(await until('the pause screen', () => visible(page, '#pause'), 10_000), 'Escape pauses');
    const listed = async () => {
      await press(page, '#pause-controls');
      const text = await page.textContent('#sheet-body');
      await press(page, '#sheet-back');
      return /Quick look/.test(text);
    };
    check(!(await listed()), 'quick looks are not listed while off');
    check(await page.evaluate(() => document.activeElement.id) === 'resume', 'RESUME has the keyboard');
    await shot(page, 'desktop-pause');
    // The voice is offered only in a game with recordings.
    const voiceRow = () => page.evaluate(() => [...document.querySelectorAll('.setting')].some((r) => r.textContent.includes('aloud')));
    await press(page, '#pause-settings');
    await sleep(500);
    const recorded = await page.evaluate(() => marathonVoice.recorded());
    check(await voiceRow() === recorded, `reading aloud is offered only with recordings (${recorded})`);
    await page.evaluate(() => {
      const row = (name) => [...document.querySelectorAll('.setting')].find((r) => r.textContent.includes(name)).querySelector('input, select');
      const set = (name, value) => { const n = row(name); n.type === 'checkbox' ? n.checked = value : n.value = value; n.dispatchEvent(new Event(n.type === 'range' ? 'input' : 'change')); };
      set('Sound volume', 12); set('Look speed', 200); set('Field of view', 100); set('Quick looks', true); set('Captions', true); set('flashes', true); set('Frames', 120);
    });
    const set = async () => await get(0) === 12 && await get(4) === 200 && await get(3) === 120 && await get(7) === 100 && await get(8) === 1;
    check(await until('the settings', set, 10_000),
      `settings reach the engine (${[await get(0), await get(4), await get(3), await get(7), await get(8)]})`);
    await shot(page, 'desktop-settings');
    await page.evaluate(() => marathonCaption('BOB: (talks)'));
    check(/talks/.test(await page.textContent('#captions')), 'captions show once turned on');
    await page.keyboard.press('Escape');
    check(!(await visible(page, '#sheet')) && await visible(page, '#pause'), 'Escape leaves the settings');
    check(await listed(), 'quick looks are listed once on');
    // The engine's own dialog comes back to the pause screen.
    await press(page, '#pause-settings');
    await page.evaluate(() => [...document.querySelectorAll('#sheet .more button')].find((b) => b.textContent === 'GRAPHICS').click());
    check(await until('the dialog', async () => !(await visible(page, '#pause')), 10_000), 'the full graphics settings open');
    await sleep(1_000);
    await shot(page, 'desktop-graphics');
    await page.keyboard.press('Escape');
    check(await until('the pause screen', () => visible(page, '#pause'), 10_000), 'closing them returns to the pause screen');

    // Leaving fullscreen puts Emscripten's old canvas size back.
    await page.evaluate(() => { document.getElementById('canvas').width = 300; document.getElementById('canvas').height = 150; document.dispatchEvent(new Event('fullscreenchange')); });
    await sleep(800);
    check(await page.evaluate(() => document.getElementById('canvas').width) === 1280, 'the picture is sharp again after leaving fullscreen');

    // Resizing the window after leaving fullscreen doesn't go back to it.
    await page.evaluate(async () => {
      if (document.fullscreenElement) await document.exitFullscreen();
      window.asked = 0;
      const root = document.documentElement, original = root.requestFullscreen;
      root.requestFullscreen = function (...args) { window.asked++; return original.apply(this, args); };
    });
    await sleep(1_000);
    await page.setViewportSize({ width: 1000, height: 500 });
    await sleep(1_000);
    await page.keyboard.press('Shift');   // browsers only allow it from a click or key
    await sleep(1_000);
    check(await page.evaluate(() => window.asked === 0 && !document.fullscreenElement), 'resizing the window stays out of fullscreen');

    // Exit keeps the game; CONTINUE opens it; a reload still offers it.
    await press(page, '#pause-exit');
    check(await until('the main menu', () => visible(page, '#mainmenu'), 30_000), 'SAVE AND EXIT returns to the main menu');
    await sleep(500);
    const first = () => page.evaluate(() => [...document.querySelectorAll('#mainmenu button')].find((b) => b.getClientRects().length).dataset.item);
    check(await first() === '21', 'the main menu offers to continue');
    await shot(page, 'desktop-mainmenu');
    await press(page, '#mainmenu button[data-item="21"]');
    check(await until('the game', async () => await visible(page, '#pause') || await playing(page)), 'CONTINUE goes back into the game');
    if (await visible(page, '#pause')) await press(page, '#resume');
    check(await until('the game', () => playing(page), 10_000), 'and it plays');
    // Saved while playing, without pausing or leaving.
    await page.evaluate(() => localStorage.removeItem('marathon.resume.game'));
    check(await until('a save', () => page.evaluate(() => !!localStorage.getItem('marathon.resume.game')), 40_000), 'the game in progress is saved every 30 seconds');
    check(!page.problems.length, `no page errors (${page.problems})`);
    await page.context().close();
  },

  // From a game in progress to another game and back, by way of the pause
  // screen and then the main menu, without losing anything.
  async games() {
    const page = await open(PHONE);
    const size = await page.evaluate(() => [innerWidth, innerHeight].join());
    const loaded = (id) => page.waitForFunction((id) => window.marathonGames?.id === id &&
      document.getElementById('play')?.disabled === false, id, { timeout: 180_000 });
    const choosing = () => page.waitForFunction(() => window.marathonGames?.id === null && document.querySelectorAll('#games a').length === 3);
    const paused = async () => {
      await page.evaluate(() => Module._marathon_touch_menu());
      return until('the pause screen', () => visible(page, '#pause'), 10_000);
    };
    check(await newGame(page), `a game starts (${size})`);
    check(await until('a save', () => page.evaluate(() => Module._marathon_resume_save() === 1), 20_000), 'there is a game to keep');
    await paused();

    // Storage that is full: nothing is lost without asking.
    await page.evaluate(() => {
      window.setItem = Storage.prototype.setItem;
      Storage.prototype.setItem = () => { throw new Error('full'); };
    });
    await page.tap('#pause-games');
    check(await until('a warning', () => page.evaluate(() => /could not be saved/.test(document.getElementById('notice').textContent)), 15_000) &&
      await visible(page, '#pause') && await page.isEnabled('#pause-games'), 'a game that can’t be saved isn’t left without asking');
    await shot(page, 'games-warning');
    await page.evaluate(() => { Storage.prototype.setItem = window.setItem; });

    await page.tap('#pause-games');
    await choosing();
    check(true, 'OTHER GAMES on the pause screen goes to the choice of games');
    await shot(page, 'games-choice');
    await page.tap('#games a[data-game="marathon"]');
    await loaded('marathon');
    check(await page.textContent('#play') === 'PLAY', 'another game loads from there, with nothing to continue');
    await press(page, '#play');
    await until('the main menu', async () => { await page.keyboard.press('Escape'); await sleep(500); return visible(page, '#mainmenu'); }, 90_000);
    check(/Marathon 2, Infinity/.test(await page.textContent('#othergames')), 'its main menu names the other two');
    await shot(page, 'games-mainmenu');
    await page.tap('#othergames');
    await choosing();
    await page.tap('#games a[data-game="infinity"]');
    await loaded('infinity');
    check(await page.textContent('#play') === 'CONTINUE', 'going back to the first game offers to continue it');
    await press(page, '#play');
    check(await until('the game', async () => await visible(page, '#pause') || await playing(page), 90_000), 'and it continues');
    check(!page.problems.length, `no page errors (${page.problems})`);
    await page.context().close();
  },

  async controller() {
    // A stand-in PlayStation controller; pads.press() taps a button.
    const page = await open({ viewport: { width: 1280, height: 800 } }, () => {
      const pad = { id: 'DualSense Wireless Controller (STANDARD GAMEPAD Vendor: 054c Product: 0ce6)', index: 0, connected: true,
        mapping: 'standard', timestamp: 0, axes: [0, 0, 0, 0], buttons: Array.from({ length: 17 }, () => ({ pressed: false, touched: false, value: 0 })) };
      navigator.getGamepads = () => window.padOn ? [pad] : [];
      window.pads = {
        connect() { window.padOn = true; const e = new Event('gamepadconnected'); e.gamepad = pad; window.dispatchEvent(e); },
        async press(i, hold = 0) {
          const set = (on) => { pad.buttons[i] = { pressed: on, touched: on, value: on ? 1 : 0 }; pad.timestamp = performance.now(); };
          // The menus look once a frame, however slowly those come, and a
          // direction held for long repeats: count frames, not time.
          const frames = async (n) => { while (n--) await new Promise((r) => requestAnimationFrame(r)); };
          set(true);
          await frames(2);
          await new Promise((r) => setTimeout(r, hold));
          set(false);
          await frames(2);
        },
      };
    });
    check(await newGame(page, TERMINALS), 'a game starts');
    const tap = (i, hold) => page.evaluate(([i, hold]) => pads.press(i, hold), [i, hold]);
    await page.evaluate(() => pads.connect());
    await tap(4);
    check(await page.evaluate(() => marathonInputDevice) === 3, 'the controller is recognized as a PlayStation one');
    await until('the terminal', () => page.evaluate(() => marathonReading()), 20_000);
    await sleep(3_000);
    await shot(page, 'controller-terminal');
    await tap(1, 300);   // the engine hears this one
    check(await until('the terminal closing', async () => !(await page.evaluate(() => marathonReading())), 10_000), 'Circle leaves a terminal');
    // Escape and Start don't pause during the game's first second after a
    // terminal, which takes longer than a second on a slow machine: press again.
    for (let i = 0; i < 4 && !(await visible(page, '#pause')); i++) {
      await sleep(1_200);
      await tap(9, 300);
      await until('the pause screen', () => visible(page, '#pause'), 3_000);
    }
    check(await visible(page, '#pause'), 'Options pauses');
    await sleep(300);
    await tap(13);
    await tap(13);
    await tap(0);
    const listed = async () => {
      const controls = await page.textContent('#sheet-body');
      return /PlayStation/.test(controls) && /R2/.test(controls) && /Options/.test(controls) && !/Mouse/.test(controls);
    };
    check(await until('the list of controls', listed, 10_000), 'the list of controls names its buttons');
    await shot(page, 'controller-controls');
    await tap(1);
    check(!(await visible(page, '#sheet')) && await visible(page, '#pause'), 'Circle goes back');
    await tap(9);
    check(await until('the game', async () => !(await visible(page, '#pause')), 10_000), 'Options resumes');
    await sleep(1_500);
    check(!(await visible(page, '#pause')), 'and the game keeps running');
    check(!page.problems.length, `no page errors (${page.problems})`);
    await page.context().close();
  },
  // A save terminal in the game itself, then CONTINUE in a new visit and dying.
  async checkpoint() {
    const game = process.env.GAME || 'infinity', level = +(process.env.LEVEL || 0);
    const near = (spot) => spot.away !== null && spot.away < 0.3;
    const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
    const visit = async (options) => {
      const page = await context.newPage();
      page.problems = [];
      page.on('pageerror', (e) => page.problems.push(e.message));
      await page.addInitScript(() => { Element.prototype.requestPointerLock = () => {}; });
      await load(page, game);
      await install(page, options);
      return [page, watch(page)];
    };
    const [page, spot] = await visit({ awayAfter: 240, dies: true });
    check(await newGame(page, null, level), `a game of ${game} starts`);
    check(await until('the save terminal', () => spot.ready) && near(spot), 'the player stands at a save terminal');
    check(!(await savedGames(page)).length, 'nothing is saved yet');
    const sign = () => page.evaluate(() => { const s = document.getElementById('saved'); return s.classList.contains('shown') ? s.textContent : ''; });
    check(!(await sign()), 'and nothing says so');
    // Only the terminal may keep the game: no visit ends and no 30 s pass.
    await page.evaluate(() => { for (const k of Object.keys(localStorage)) if (/resume/.test(k)) localStorage.removeItem(k); });
    await useTerminal(page);
    check(await until('the sign', async () => await sign() === 'Checkpoint saved', 5_000), 'using it says that it saved');
    await shot(page, `checkpoint-${game}`);
    const [saved, ...others] = await savedGames(page);
    check(saved && !others.length, `there is one saved game (${saved})`);
    const kept = () => page.evaluate(() => Object.keys(localStorage).filter((k) => /resume/.test(k)).join());
    check(await until('the game to be kept', async () => /game/.test(await kept()), 5_000), `CONTINUE has it at once (${await kept()})`);
    await page.evaluate(() => { Storage.prototype.setItem = () => {}; });   // as if the visit ended here
    check(await until('the sign to go', async () => !(await sign()), 10_000), 'the sign goes away by itself');

    check(await until('dying', () => spot.dead, 30_000) && !near(spot), 'the player dies somewhere else');
    check(await until('the checkpoint', async () => { await useTerminal(page); await sleep(700); return !spot.dead && near(spot); }, 60_000),
      'and goes back to the save terminal');
    check((await savedGames(page)).includes(saved), 'the saved game is still there');
    check(!page.problems.length, `no page errors (${page.problems})`);
    await page.close();

    const [again, where] = await visit();
    check(await again.textContent('#play') === 'CONTINUE', 'the next visit offers to continue');
    check((await savedGames(again)).includes(saved), 'and has the saved game');
    await press(again, '#play');
    check(await until('the game', async () => {
      if (await visible(again, '#pause')) await press(again, '#resume');
      return near(where);
    }, 90_000), 'CONTINUE starts at the save terminal');
    check(!again.problems.length, `no page errors (${again.problems})`);
    await context.close();
  },
};

for (const [name, run] of Object.entries(parts)) {
  if (only.length && !only.includes(name)) continue;
  console.log(`-- ${name}`);
  try { await run(); } catch (e) { check(false, `${name}: ${e.message}`); }
}
await browser.close();
process.exit(failed ? 1 : 0);
