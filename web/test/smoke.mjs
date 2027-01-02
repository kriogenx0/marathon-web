// Browser smoke test for the web build: loads the page, starts the engine,
// shows the main menu, opens and closes preferences, starts a new game and
// checks the game is running, the weapon in hand is a 3D model, audio is
// playing, the mouse turns the player, releasing the mouse pauses, saved settings survive a reload, reloading continues the
// game in progress, and on a touch
// screen the on-screen controls appear, walk and turn the player, and the
// picture follows a rotation of the screen.
//
//   node web/test/smoke.mjs [url]          (default http://127.0.0.1:8080/)
//
// Needs the playwright package and a Chromium (npx playwright install chromium),
// or CHROME_PATH pointing at an installed Chrome.
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const URL = (process.argv[2] || 'http://127.0.0.1:8080/') + '?game=infinity';
const SHOTS = process.env.SHOT_DIR || 'smoke-screenshots';
mkdirSync(SHOTS, { recursive: true });

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required'],
});
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
// CI's slower machines draw less than one frame a second without a graphics
// card, and a screenshot waits for the frames already under way.
const PATIENCE = 120_000;
page.setDefaultTimeout(PATIENCE);

// The engine's largest indexed draw: only the 3D weapon models
// (web/plugins/3D Weapons) send thousands of vertices at once.
await page.addInitScript(() => {
  window.largestDraw = 0;
  for (const type of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) {
    if (!type) continue;
    const draw = type.prototype.drawElements;
    type.prototype.drawElements = function (mode, count, ...rest) {
      window.largestDraw = Math.max(window.largestDraw, count);
      return draw.call(this, mode, count, ...rest);
    };
  }
});

const problems = [];
// The engine's own log (renderer setup, GL errors), shown if a check fails.
const engineLog = [];
page.on('pageerror', (e) => problems.push(`page error: ${e.message}`));
page.on('console', (m) => {
  engineLog.push(`${m.type()}: ${m.text()}`);
  if (m.type() === 'error' && !/favicon/.test(m.text())) problems.push(`console error: ${m.text()}`);
});
page.on('requestfailed', (r) => problems.push(`request failed: ${r.url()} ${r.failure()?.errorText}`));

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = false;
function check(ok, what) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) failed = true;
}

// A screenshot of a black or blank canvas compresses to almost nothing; a
// rendered menu or level does not.
async function shot(name) {
  return page.screenshot({ path: `${SHOTS}/${name}.png` });
}

// Colour of one pixel of a screenshot, decoded in the page.
async function pixel(png, x, y) {
  return page.evaluate(async ({ b64, x, y }) => {
    const img = new Image();
    img.src = 'data:image/png;base64,' + b64;
    await img.decode();
    const c = document.createElement('canvas');
    c.width = img.width; c.height = img.height;
    const ctx = c.getContext('2d');
    ctx.drawImage(img, 0, 0);
    return Array.from(ctx.getImageData(x, y, 1, 1).data.slice(0, 3));
  }, { b64: png.toString('base64'), x, y });
}

async function waitForReady() {
  await page.waitForFunction(() => !document.getElementById('play').disabled, null, { timeout: 180_000 });
}

try {
  await page.goto(URL);
  await waitForReady();
  check(true, 'engine and game data downloaded');

  await page.click('#play');
  await sleep(12_000);
  await shot('1-main-menu');
  const menuItems = await page.evaluate(() =>
    [...document.querySelectorAll('#mainmenu button')].filter((b) => !b.hidden).map((b) => b.dataset.item));
  check(await page.isVisible('#mainmenu') && ['1', '2', '5'].every((i) => menuItems.includes(i)),
    `main menu shown with its items (${menuItems.join(', ')})`);

  const audio = await page.evaluate(() => Module.SDL2?.audioContext?.state ?? 'none');
  check(audio === 'running', `audio running (${audio})`);

  // The engine's own preferences dialog, from the page's settings, opens with
  // the menu hidden; Escape closes it and the menu comes back.
  await page.click('#mainmenu button[data-item="5"]');
  await page.click('#sheet .more button');
  await sleep(2_000);
  await shot('1b-preferences');
  check(await page.isHidden('#mainmenu'), 'the menu hides while preferences are open');
  await page.keyboard.press('Escape');
  await sleep(2_000);
  check(await page.isVisible('#mainmenu'), 'the menu returns after closing preferences');

  // New Game, then accept the default difficulty.
  await page.click('#mainmenu button[data-item="1"]');
  await sleep(3_000);
  check(await page.isHidden('#mainmenu'), 'the menu hides once a game starts');
  // The "Prologue" picture stands still and whole in the middle, black below it.
  // One that is too large for its 640x480 screen scrolls for most of a minute.
  const chapter = await shot('1c-chapter');
  const [art] = await pixel(chapter, 400, 400);
  const [below] = await pixel(chapter, 400, 700);
  check(art > 150 && below < 20, `the chapter picture fits its screen (brightness ${art}, below it ${below})`);
  await page.keyboard.press('Enter');
  await sleep(15_000);
  await page.waitForFunction(() => (Module.marathon3d?.renderer?.stats.frames ?? 10) >= 10);
  // In a level the game view fills the screen and the overlay HUD
  // (web/plugins/Overlay HUD) draws a red health bar with a blue oxygen bar
  // under it, right of the motion sensor in the bottom-left corner (positions for the 1280x800 viewport).
  const level = await shot('2-in-game');
  const [r1, g1, b1] = await pixel(level, 300, 766);
  const [r2, g2, b2] = await pixel(level, 300, 780);
  check(r1 > 150 && r1 > 2 * g1 && r1 > 2 * b1 && b2 > 150 && b2 > r2 + 80,
    `level running with overlay HUD (health bar rgb ${r1},${g1},${b1}; oxygen bar rgb ${r2},${g2},${b2})`);
  // With WebGL 2 the 3D view is drawn by the three.js renderer
  // (web/marathon3d-renderer.js) from what the engine records each frame.
  const three = await page.evaluate(() => ({
    webgl2: !!document.createElement('canvas').getContext('webgl2'),
    stats: Module.marathon3d?.renderer?.stats ?? null,
  }));
  check(!three.webgl2 || three.stats?.draws > 10,
    `3D view drawn by the three.js renderer (${three.webgl2 ? `${three.stats?.draws ?? 0} draws a frame` : 'no WebGL 2, OpenGL used'})`);
  const largestDraw = await page.evaluate(() => window.largestDraw);
  check(largestDraw > 5_000, `weapon in hand drawn as a 3D model (largest draw ${largestDraw} indices)`);
  // The page draws the weapon picture as vector art (web/hud-weapons.js)
  // over the canvas, in the bottom-right corner.
  const weapon = await page.evaluate(() => {
    const el = document.getElementById('hudweapon');
    const r = el.getBoundingClientRect();
    // A fullscreen canvas would hide everything the page draws over it.
    const fs = document.fullscreenElement;
    return { shown: !el.hidden && !!el.querySelector('svg') && fs !== document.getElementById('canvas'),
             x: r.left, y: r.top, w: r.width, h: r.height, fullscreen: fs ? (fs.id || fs.tagName) : null };
  });
  check(weapon.shown && weapon.w > 40 && weapon.h > 20 && weapon.x > 640 && weapon.y > 400,
    `vector weapon picture over the HUD (${JSON.stringify(weapon)})`);

  // Walk forward a moment; the engine must keep running.
  // A slow machine can take longer than that over one picture, and a key that is
  // down and up again within it is never seen, so it stays down for a few pictures.
  const drawn = await page.evaluate(() => Module.marathon3d?.renderer?.stats.frames ?? 0);
  await page.keyboard.down('w');
  await sleep(1_500);
  await page.waitForFunction((n) => (Module.marathon3d?.renderer?.stats.frames ?? n) >= n, drawn + 5);
  await page.keyboard.up('w');
  const moved = await shot('3-after-move');
  check(!moved.equals(level), 'view changed after walking forward');
  check(!(await page.evaluate(() => ABORT)), 'engine still running after input');

  // Mouse look: with the pointer captured, horizontal motion turns the player
  // and the view stays turned. Headless Chromium reports no movementX for
  // synthetic mouse moves under pointer lock, so the events are dispatched.
  const ui = () => page.evaluate(() => ({
    locked: document.pointerLockElement === document.getElementById('canvas'),
    paused: !document.getElementById('pause').hidden,
  }));
  await page.mouse.click(640, 300);
  await sleep(1_500);
  check((await ui()).locked, 'clicking the game captures the mouse');
  const viewArea = { x: 0, y: 0, width: 1280, height: 520 };
  const beforeTurn = await page.screenshot({ clip: viewArea });
  for (let i = 0; i < 40; i++) {
    await page.evaluate(() => document.getElementById('canvas').dispatchEvent(
      new MouseEvent('mousemove', { movementX: 12, clientX: 640, clientY: 300, bubbles: true })));
    await sleep(15);
  }
  await sleep(1_500);
  const afterTurn = await page.screenshot({ clip: viewArea, path: `${SHOTS}/4-after-turn.png` });
  check(!afterTurn.equals(beforeTurn), 'moving the mouse sideways turns the player');

  // Escape releases the pointer lock in the browser: the game pauses and shows
  // its menu, and RESUME captures the mouse again.
  await page.evaluate(() => document.exitPointerLock());
  await sleep(1_000);
  await shot('5-paused');
  check((await ui()).paused, 'releasing the mouse pauses the game and shows the pause screen');
  await sleep(1_500);   // Chrome won't capture it again right after letting it go
  await page.click('#resume');
  await sleep(1_500);
  const resumed = await ui();
  check(resumed.locked && !resumed.paused, 'RESUME resumes the game and captures the mouse');

  // Preferences are written to ~/.alephone and kept in IndexedDB.
  await page.evaluate(() => new Promise((r) => FS.syncfs(false, r)));
  await page.reload();
  await waitForReady();
  const files = await page.evaluate(() => FS.readdir('/home/web_user/.alephone'));
  check(files.some((f) => /Preferences/.test(f)), `preferences kept after reload (${files.join(', ')})`);

  // The reload left a game in progress, so the page offers to continue it
  // and goes straight back into the level.
  const offer = await page.evaluate(() => ({
    button: document.getElementById('play').textContent,
    kept: Object.keys(localStorage).filter((k) => k.startsWith('marathon.resume.')).sort().join(', '),
    size: (localStorage.getItem('marathon.resume.game') || '').length,
  }));
  check(offer.button === 'CONTINUE' && offer.kept === 'marathon.resume.game, marathon.resume.revert',
    `reload offers to continue the game (button ${offer.button}; kept ${offer.kept || 'nothing'}, ${offer.size} chars)`);
  await page.click('#play');
  await sleep(15_000);
  // It comes back paused, waiting for a click on the game.
  await shot('6-continued-paused');
  const pausedOnContinue = (await ui()).paused;
  if (pausedOnContinue) await page.click('#resume'); else await page.mouse.click(640, 300);
  await sleep(1_500);
  const continued = await shot('6-continued');
  // The overlay HUD's health and oxygen bars, as checked after starting the level.
  const [cr1, cg1, cb1] = await pixel(continued, 300, 766);
  const [cr2, cg2, cb2] = await pixel(continued, 300, 780);
  check(cr1 > 150 && cr1 > 2 * cg1 && cr1 > 2 * cb1 && cb2 > 150 && cb2 > cr2 + 80,
    `continuing goes straight back into the level, ${pausedOnContinue ? 'paused until RESUME' : 'running'} (health bar rgb ${cr1},${cg1},${cb1}; oxygen bar rgb ${cr2},${cg2},${cb2})`);

  // Touch controls, in a touch-screen browser: tapping the menu starts a
  // game, the overlay appears, the movement stick walks and dragging turns.
  const phone = await browser.newContext({ viewport: { width: 1280, height: 800 }, hasTouch: true });
  const tp = await phone.newPage();
  tp.setDefaultTimeout(PATIENCE);
  tp.on('pageerror', (e) => problems.push(`touch page error: ${e.message}`));
  await tp.goto(URL);
  await tp.waitForFunction(() => !document.getElementById('play').disabled, null, { timeout: 180_000 });
  await tp.tap('#play');
  await sleep(12_000);
  await tp.tap('#mainmenu button[data-item="1"]');
  await sleep(3_000);
  await tp.keyboard.press('Enter');
  await sleep(15_000);
  check(await tp.evaluate(() => !document.getElementById('touch').hidden), 'touch controls shown in a game on a touch screen');
  await tp.screenshot({ path: `${SHOTS}/7-touch-controls.png` });
  // On touch screens the vector gun sits at the bottom centre (the motion
  // sensor moves to the top left, clear of the stick and buttons).
  const tgun = await tp.evaluate(() => {
    const el = document.getElementById('hudweapon'); const r = el.getBoundingClientRect();
    return { shown: !el.hidden, cx: r.left + r.width / 2, bottom: r.bottom, vw: innerWidth, vh: innerHeight };
  });
  check(tgun.shown && Math.abs(tgun.cx - tgun.vw / 2) < tgun.vw * 0.05 && tgun.bottom > tgun.vh * 0.85,
    `vector gun at the bottom centre on a touch screen (${JSON.stringify(tgun)})`);
  // Synthetic touches, as Playwright has no multi-touch drag.
  // Synthetic touches (Playwright has no multi-touch drag). Each finger is a
  // Touch with its own identifier; every event lists all fingers still down.
  await tp.evaluate(() => {
    const el = document.getElementById('touch');
    const down = new Map();
    const fire = (type, changed) => el.dispatchEvent(new TouchEvent(type, {
      touches: [...down.values()], targetTouches: [...down.values()], changedTouches: changed,
      bubbles: true, cancelable: true }));
    const touch = (id, x, y) => new Touch({ identifier: id, target: document.elementFromPoint(x, y) || el, clientX: x, clientY: y });
    window.finger = {
      down(id, x, y) { const t = touch(id, x, y); down.set(id, t); fire('touchstart', [t]); },
      // A moving finger keeps the target it landed on, as on a real screen.
      move(id, x, y) { down.set(id, new Touch({ identifier: id, target: down.get(id).target, clientX: x, clientY: y })); fire('touchmove', [down.get(id)]); },
      up(id) { const t = down.get(id); down.delete(id); fire('touchend', [t]); },
    };
  });
  const touchDrag = (x0, y0, dx, dy, steps, holdMs) => tp.evaluate(async ({ x0, y0, dx, dy, steps, holdMs }) => {
    finger.down(7, x0, y0);
    for (let i = 1; i <= steps; i++) { finger.move(7, x0 + dx * i / steps, y0 + dy * i / steps); await new Promise((r) => setTimeout(r, 15)); }
    await new Promise((r) => setTimeout(r, holdMs));
    finger.up(7);
  }, { x0, y0, dx, dy, steps, holdMs });
  const touchView = { x: 0, y: 0, width: 1280, height: 520 };
  let before = await tp.screenshot({ clip: touchView });
  await touchDrag(200, 400, 0, -70, 5, 1_500);
  await sleep(500);
  check(!(await tp.screenshot({ clip: touchView })).equals(before), 'the touch stick walks forward');
  before = await tp.screenshot({ clip: touchView });
  await touchDrag(800, 300, 250, 0, 25, 0);
  await sleep(1_000);
  const turned = await tp.screenshot({ clip: touchView, path: `${SHOTS}/8-touch-turn.png` });
  check(!turned.equals(before), 'dragging on the right half turns the player');
  check(!(await tp.evaluate(() => ABORT)), 'engine still running after touch input');
  // Several fingers at once: holding the stick forward, then pressing fire,
  // then dragging a third finger to look must all register together.
  const multi = await tp.evaluate(async () => {
    const wait = (ms) => new Promise((r) => setTimeout(r, ms));
    const sent = [], looks = [];
    const buttons = Module._marathon_touch_buttons, lookFn = Module._marathon_touch_look;
    Module._marathon_touch_buttons = (b) => { sent.push(b); buttons(b); };
    Module._marathon_touch_look = (x, y) => { looks.push(x); lookFn(x, y); };
    const f = document.querySelector('#touch .fire').getBoundingClientRect();
    finger.down(1, 200, 400); finger.move(1, 200, 330); await wait(50);
    finger.down(2, f.x + f.width / 2, f.y + f.height / 2); await wait(50);
    finger.down(3, 800, 300);
    for (let i = 1; i <= 5; i++) { finger.move(3, 800 + 20 * i, 300); await wait(15); }
    const all = sent[sent.length - 1];
    finger.up(3); finger.up(2); finger.up(1); await wait(50);
    Module._marathon_touch_buttons = buttons; Module._marathon_touch_look = lookFn;
    return { all, looked: looks.length, after: sent[sent.length - 1] };
  });
  check((multi.all & 33) === 33 && multi.looked > 0 && multi.after === 0,
    `stick, fire and a look drag register together (buttons ${multi.all}, look moves ${multi.looked}, after release ${multi.after})`);
  // Browser gestures stay off: a double tap doesn't zoom the page.
  await tp.touchscreen.tap(900, 200);
  await sleep(80);
  await tp.touchscreen.tap(900, 200);
  await sleep(800);
  const zoom = await tp.evaluate(() => window.visualViewport.scale);
  check(zoom === 1, `double tap doesn't zoom the page (scale ${zoom})`);
  // Rotating the phone: the engine draws at the page's new shape, and the
  // gun picture moves with it.
  // Playwright can't resize a fullscreen page, and iPhones have no fullscreen.
  await tp.evaluate(() => document.fullscreenElement && document.exitFullscreen());
  await sleep(500);
  const rotate = async (width, height, name) => {
    await tp.setViewportSize({ width, height });
    await sleep(1_500);
    await tp.screenshot({ path: `${SHOTS}/${name}.png` });
    return tp.evaluate(() => {
      const c = document.getElementById('canvas');
      const g = document.getElementById('hudweapon').getBoundingClientRect();
      return { canvas: [c.width, c.height], page: [innerWidth, innerHeight], dpr: devicePixelRatio,
               gun: [g.left, g.top, g.right, g.bottom].map(Math.round) };
    });
  };
  const fits = ({ canvas, page, dpr }) => canvas.every((n, i) => Math.abs(n - page[i] * dpr) <= dpr);
  for (const [width, height, name] of [[500, 800, '9-portrait'], [800, 500, '10-landscape']]) {
    const at = await rotate(width, height, name);
    check(fits(at) && at.gun[0] >= 0 && at.gun[1] >= 0 && at.gun[2] <= width && at.gun[3] <= height,
      `the game follows a rotation to ${width}x${height} (${JSON.stringify(at)})`);
  }
  await phone.close();
} catch (e) {
  check(false, `exception: ${e.message}`);
  // Whether the page still answers and the game still draws, for a stall.
  const state = await Promise.race([
    page.evaluate(async () => {
      const r = Module.marathon3d?.renderer;
      const before = r?.stats?.frames ?? 0;
      // How long the three.js renderer takes per frame, and the rest of the frame.
      const times = [];
      if (r) {
        const draw = Module.marathon3d.frame;
        Module.marathon3d.frame = (...args) => {
          const t = performance.now();
          draw(...args);
          times.push(Math.round(performance.now() - t));
        };
      }
      await new Promise((done) => setTimeout(done, 4_000));
      const gl = document.createElement('canvas').getContext('webgl2');
      const info = gl?.getExtension('WEBGL_debug_renderer_info');
      return { renderer: Module.marathon3d?.enabled ? 'three' : 'webgl', stats: r?.stats ?? null,
        framesIn4s: (r?.stats?.frames ?? 0) - before, msPerThreeFrame: times, hidden: document.hidden,
        cores: navigator.hardwareConcurrency, gl: info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : null };
    }),
    sleep(20_000).then(() => 'the page did not answer in 20 s'),
  ]).catch((err) => `could not ask the page: ${err.message}`);
  console.log(`page state after the exception: ${JSON.stringify(state)}`);
}

check(problems.length === 0, `no page errors${problems.length ? ':\n  ' + problems.join('\n  ') : ''}`);
await browser.close();
if (failed) console.log(`\nEngine log (last 80 lines):\n  ${engineLog.slice(-80).join('\n  ')}`);
process.exit(failed ? 1 : 0);
