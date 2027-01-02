// Checks the files that are fetched while the game can already be played
// (web/later.js) in headless Chromium: each game's first level is complete
// without them, a level whose files are late waits, then starts with the
// original walls and gets its own, and the loader at the bottom of the screen
// shows only then, clear of the touch controls.
//
//   node web/test/later.mjs [url] [game ...]     (default http://127.0.0.1:8080/, all three)
//
// Needs the same setup as smoke.mjs.
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const URL_ = process.argv[2] || 'http://127.0.0.1:8080/';
const SHOTS = process.env.SHOT_DIR || 'smoke-screenshots';
const GAMES = process.argv.length > 3 ? process.argv.slice(3) : ['infinity', 'marathon2', 'marathon'];
const LARGEST = 40 * 1024 * 1024;    // what may be downloaded before the game can be played
mkdirSync(SHOTS, { recursive: true });

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required'],
});
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
let failed = false;
function check(ok, what) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) failed = true;
}
async function until(test, what, ms = 120_000) {
  for (const end = Date.now() + ms; Date.now() < end; await sleep(200)) if (await test()) return;
  throw new Error(`timed out waiting for ${what}`);
}

async function play(game) {
  const context = await browser.newContext({ viewport: { width: 844, height: 390 }, isMobile: true, hasTouch: true });
  const page = await context.newPage();
  page.setDefaultTimeout(120_000);
  const problems = [];
  // Only the page in front may hold the mouse, and here the games run side by side.
  page.on('pageerror', (e) => { if (!/pointer lock/.test(e.message)) problems.push(e.message); });
  page.on('console', (m) => { if (/shader compile failed|Can't/.test(m.text())) problems.push(m.text().slice(0, 200)); });
  const requests = [];
  page.on('request', (r) => requests.push(r));

  // Packs wait until the test lets them go.
  let released = null;
  const waiting = [];
  await page.route('**/packs/*.pack', async (route) => {
    const name = route.request().url().split('/').pop();
    if (!released?.(name)) await new Promise((go) => waiting.push({ name, go }));
    await route.continue().catch(() => {});
  });
  const release = (test) => {
    released = test;
    for (const one of waiting.splice(0)) if (test(one.name)) one.go(); else waiting.push(one);
  };
  const loader = () => page.evaluate(() => {
    const el = document.getElementById('loader');
    return { shown: el.classList.contains('shown'), text: el.innerText.trim(), done: Number(document.getElementById('loader-bar').getAttribute('aria-valuenow')) };
  });
  const asked = (kind) => page.evaluate((kind) => window.marathonLater.packs
    .filter((pack) => pack.kind === kind && pack.asked && pack.state !== 'here').map((pack) => pack.pack), kind);
  const inGame = () => page.evaluate(() => Module._marathon_resume_save() === 1);

  await page.goto(`${URL_}?game=${game}`);
  await page.waitForFunction(() => !document.getElementById('play').disabled, null, { timeout: 180_000 });
  let size = 0;
  for (const r of requests) if (!/\.pack$/.test(r.url())) size += (await r.sizes().catch(() => ({ responseBodySize: 0 }))).responseBodySize;
  check(size > 0 && size < LARGEST, `${game}: can be played after ${(size / 1048576).toFixed(1)} MB`);

  await page.tap('#play');
  await until(async () => { await page.keyboard.press('Escape'); return page.isVisible('#mainmenu'); }, 'the main menu');
  await page.tap('#mainmenu button[data-item="1"]');
  await until(async () => { await page.keyboard.press('Enter'); await sleep(500); return inGame(); }, 'the first level');
  await sleep(2_000);
  const missing = [...await asked('art'), ...await asked('light'), ...await asked('sound'), ...await asked('picture'), ...await asked('level')];
  check(missing.length === 0, `${game}: the first level has its own walls, light and sounds from the start${missing.length ? `, but for ${missing.join(', ')}` : ''}`);
  await until(async () => (await loader()).shown, 'the loader');
  const bar = await page.evaluate(() => {
    const box = (el) => el.getBoundingClientRect();
    const at = box(document.getElementById('loader'));
    return [...document.querySelectorAll('#touch .tb, #touch .stick')].map(box)
      .filter((b) => b.width && b.left < at.right && b.right > at.left && b.top < at.bottom && b.bottom > at.top).length;
  });
  check(bar === 0, `${game}: the loader shows while the level's 3D models come, clear of the touch controls`);
  await page.screenshot({ path: `${SHOTS}/40-${game}-loader.png` });
  release((name) => !/^(art|level)-/.test(name));
  await until(async () => !(await loader()).shown, 'the loader to go');
  check(true, `${game}: and goes once they are here`);

  // A later level, with other walls.
  const number = game === 'marathon' ? 8 : 5;
  await page.evaluate(() => Module._marathon_touch_menu());
  await sleep(2_000);
  await page.evaluate(() => Module._marathon_pause_command(5));   // save and exit
  await page.waitForSelector('#mainmenu:not([hidden])');
  await sleep(2_000);                // it listens once it has faded in
  await page.evaluate((n) => {
    const level = JSON.parse(UTF8ToString(Module._marathon_levels()))[n];
    Module._marathon_choose_level(level.number);
    Module._marathon_menu_command(20);
  }, number);
  await page.waitForSelector('#mainmenu', { state: 'hidden' });
  if (game !== 'marathon') {
    await until(async () => (await loader()).text !== '', 'word that the level is downloading');
    await page.screenshot({ path: `${SHOTS}/41-${game}-waiting.png` });
    check(!(await inGame()), `${game}: a level that isn't here yet waits, and says so (${(await loader()).text})`);
    release((name) => !/^art-/.test(name));
  }
  await until(async () => { await page.keyboard.press('Enter'); await sleep(500); return inGame(); }, 'the later level');
  await sleep(2_000);
  const art = await asked('art');
  check(art.length > 0 && (await loader()).shown, `${game}: it starts with the original walls while ${art.length} packs of its own are on their way`);
  await page.screenshot({ path: `${SHOTS}/42-${game}-original-walls.png` });
  release(() => true);
  await until(async () => (await asked('art')).length === 0 && !(await loader()).shown, 'the walls');
  await sleep(4_000);
  await page.screenshot({ path: `${SHOTS}/43-${game}-own-walls.png` });
  const light = await page.evaluate(() => FS.readdir('/game/Light').filter((name) => /[.]jpg$/.test(name) && name !== '00.jpg'));
  check((await asked('light')).length === 0 && light.length > 0, `${game}: and its traced light`);
  check(!(await page.evaluate(() => ABORT)), `${game}: then it gets them, and plays on`);
  check(problems.length === 0, `${game}: no page errors${problems.length ? `: ${problems.join('; ')}` : ''}`);
  await context.close();
}

// On computers the games run side by side; each is mostly waiting.
const results = await Promise.allSettled(GAMES.map(play));
for (const [i, { reason }] of results.entries()) if (reason) check(false, `${GAMES[i]}: ${reason.message}`);
await browser.close();
process.exit(failed ? 1 : 0);
