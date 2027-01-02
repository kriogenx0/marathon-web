// Looking around: with settings saved by an older version, the mouse turns the
// player and looks up, and walking leaves the view where the player looks.
// Looking up as far as it goes stops at 55 degrees, without springing back.
//
//   node web/test/look.mjs [url]          (default http://127.0.0.1:8080/)
//
// CHROME_PATH: a Chrome to use.
import { chromium } from 'playwright';

const URL = (process.argv[2] || 'http://127.0.0.1:8080/') + '?game=infinity';
const OLD_PREFERENCES = '<mara_prefs version="20261114"><graphics ogl_flags="27545" scmode_fov="0" fps_target="60" web_fps_default_is_60="true"/><input modifiers="1"/></mara_prefs>';
// Tells the page where the player looks, each tick.
const LUA = `Triggers = {}
function Triggers.idle()
  local p = Players[0]
  p.life, p.oxygen = 450, 10800
  if Game.ticks % 5 == 0 then print(string.format("LOOK %.2f %.2f %.3f %.3f", p.yaw, p.pitch, p.x, p.y)) end
end`;

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required', '--disable-audio-output'],
});
const page = await browser.newPage({ viewport: { width: 640, height: 400 } });
page.setDefaultTimeout(120_000);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = false, look = null;
function check(ok, what) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) failed = true;
}
page.on('pageerror', (e) => check(false, `page error: ${e.message}`));
page.on('console', (m) => {
  const t = m.text().match(/LOOK (\S+) (\S+) (\S+) (\S+)/);
  if (t) look = { yaw: +t[1], pitch: +t[2], x: +t[3], y: +t[4] };
});
async function until(test, ms) {
  for (const end = Date.now() + ms; Date.now() < end; await sleep(200)) if (await test()) return true;
  return false;
}
// Headless Chromium reports no movement for synthetic moves under pointer lock.
const move = (x, y) => page.evaluate(({ x, y }) => document.getElementById('canvas').dispatchEvent(
  new MouseEvent('mousemove', { movementX: x, movementY: y, clientX: 320, clientY: 200, bubbles: true })), { x, y });

try {
  await page.goto(URL);
  await page.waitForFunction(() => typeof FS !== 'undefined' && !document.getElementById('play').disabled);
  // The button comes on before the engine has its memory.
  await until(() => page.evaluate(() => { try { FS.writeFile('/tmp/ready', 'yes'); return true; } catch { return false; } }), 60_000);
  await page.evaluate(({ prefs, lua }) => {
    FS.mkdirTree('/home/web_user/.alephone');
    FS.writeFile('/home/web_user/.alephone/Marathon Infinity Preferences', prefs);
    FS.mkdirTree('/game/Plugins/ZZ Look');
    FS.writeFile('/game/Plugins/ZZ Look/Plugin.xml', '<plugin name="ZZ Look" version="1.0" minimum_version="20150620"><solo_lua file="look.lua"><write_access>world</write_access></solo_lua></plugin>');
    FS.writeFile('/game/Plugins/ZZ Look/look.lua', lua);
  }, { prefs: OLD_PREFERENCES, lua: LUA });
  await page.click('#play');
  check(await until(async () => { await page.keyboard.press('Escape'); return page.isVisible('#mainmenu'); }, 90_000), 'the main menu shows');
  await page.click('#mainmenu button[data-item="1"]');
  check(await until(async () => { if (!look) await page.keyboard.press('Enter'); return look; }, 90_000), 'a game starts');
  await page.mouse.click(320, 150);
  check(await until(() => page.evaluate(() => document.pointerLockElement?.id === 'canvas'), 10_000), 'the game has the mouse');
  await sleep(1_500);

  const before = look;
  for (let i = 0; i < 20; i++) { await move(4, -4); await sleep(20); }
  await sleep(1_500);
  const turned = look;
  check(turned.pitch > before.pitch + 5 && Math.abs(turned.yaw - before.yaw) > 5,
    `the mouse turns and looks up (${before.yaw}, ${before.pitch} to ${turned.yaw}, ${turned.pitch})`);

  await page.keyboard.down('w');
  await sleep(4_000);
  await page.keyboard.up('w');
  await sleep(1_000);
  check(Math.hypot(look.x - turned.x, look.y - turned.y) > 0.1, 'the player walks');
  check(Math.abs(look.pitch - turned.pitch) < 1, `walking leaves the view where it was (${turned.pitch} to ${look.pitch})`);
  check(await page.evaluate(() => Module._marathon_get_setting(7)) === 90, 'the field of view is 90°');

  // How far up each drawn picture looks, from its view matrix (marathon3d-renderer.js).
  await page.evaluate(() => {
    window.drawn = [];
    const api = Module.marathon3d, frame = api.frame;
    api.frame = (words, GL) => {
      const u = new Uint32Array(words), f = new Float32Array(u.buffer), views = {};
      let world = null;
      for (let i = 0; i < u.length && u[i + 1]; i += u[i + 1]) {
        if (u[i] !== 1) continue;
        const projection = f.subarray(i + 46, i + 62).join();
        world ??= projection;
        if (projection === world) { const v = f.subarray(i + 30, i + 46).join(); views[v] = (views[v] || 0) + 1; }
      }
      const view = Object.entries(views).sort((a, b) => b[1] - a[1])[0]?.[0].split(',').map(Number);
      if (view) drawn.push(Math.asin(-view[10] / Math.hypot(view[2], view[6], view[10])) * 180 / Math.PI);
      frame(words, GL);
    };
  });
  for (const way of [-1, 1]) {
    await page.evaluate(() => { drawn.length = 0; });
    for (let i = 0; i < 60; i++) { await move(0, 10 * way); await sleep(20); }
    await sleep(1_500);
    const seen = await page.evaluate(() => drawn.slice());
    const end = seen.at(-1), furthest = way < 0 ? Math.max(...seen) : Math.min(...seen);
    check(seen.length > 5 && Math.abs(end) > 54 && Math.abs(furthest - end) < 0.1,
      `looking ${way < 0 ? 'up' : 'down'} stops at the limit (furthest ${furthest.toFixed(2)}, then ${end.toFixed(2)})`);
  }
} catch (e) {
  check(false, e.message);
}
await browser.close();
process.exit(failed ? 1 : 0);
