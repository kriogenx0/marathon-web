// Checks the choice between the three games in headless Chromium: the start
// page offers them, Marathon and Marathon 2 each load their own data and start
// on a level, the level chooser works, and each game keeps its own progress.
//
//   node web/test/games.mjs [url]          (default http://127.0.0.1:8080/)
//
// Needs the same setup as smoke.mjs, which plays Marathon Infinity in detail.
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const URL_ = process.argv[2] || 'http://127.0.0.1:8080/';
const SHOTS = process.env.SHOT_DIR || 'smoke-screenshots';
mkdirSync(SHOTS, { recursive: true });

const GAMES = {
  marathon: { title: 'MARATHON', first: 'Arrival', second: 'Bigger Guns Nearby' },
  marathon2: { title: 'MARATHON 2', first: 'Waterloo Waterpark', second: 'The Slings & Arrows of Outrageous Fortune' },
};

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

const ready = (page) =>
  page.waitForFunction(() => document.getElementById('play').disabled === false, null, { timeout: 180_000 });
const text = (page, selector) => page.textContent(selector);

// Waits for the main menu, skipping the intro pictures.
async function menu(page) {
  for (const end = Date.now() + 90_000; Date.now() < end; await sleep(500)) {
    if (await page.isVisible('#mainmenu')) return;
    await page.keyboard.press('Escape');
  }
  throw new Error('the main menu never came');
}

// The name of the level being played, from the save the page makes of it.
const level = (page) => page.evaluate(() => {
  if (Module._marathon_resume_save() !== 1) return null;
  const save = FS.readFile('/resume/game.sgaA');
  for (let i = 128; i < save.length - 34; i++) {
    if (String.fromCharCode(...save.subarray(i, i + 4)) !== 'Minf') continue;
    const name = save.subarray(i + 16 + 18, i + 16 + 18 + 66);   // map_info's level name
    return new TextDecoder('macintosh').decode(name.subarray(0, name.indexOf(0)));
  }
  return null;
});
// Skips chapter pictures until the player is on a level.
async function onLevel(page) {
  for (const end = Date.now() + 90_000; Date.now() < end; await sleep(700)) {
    const name = await level(page);
    if (name) return name;
    await page.keyboard.press('Enter');
  }
  return 'no level';
}

async function play(id) {
  const { title, first, second } = GAMES[id];
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const problems = [];
  const page = await context.newPage();
  // CI's slower machines draw less than one frame a second without a graphics
  // card, and a screenshot waits for the frames already under way.
  page.setDefaultTimeout(120_000);
  page.on('pageerror', (e) => problems.push(`page error: ${e.message}`));
  page.on('console', (m) => {
    // Effects drawn with a shader the browser rejects are missing in the game.
    if (/shader compile failed/.test(m.text())) problems.push(m.text().slice(0, 200));
  });
  await page.addInitScript(() => { Element.prototype.requestPointerLock = () => {}; });

  // A stand-in for Umami (analytics.js): only what the page tells it.
  await page.route('https://analytics.homecloud.one/script.js', (route) => route.fulfill({
    contentType: 'application/javascript',
    body: 'window.counted = []; window.umami = { track: (name, data) => counted.push([name, data]) };',
  }));

  await page.goto(`${URL_}?utm_source=forum&utm_campaign=test`);
  const offered = await page.$$eval('#games a', (links) => links.map((a) => a.dataset.game));
  check(offered.join() === 'marathon,marathon2,infinity' && await page.isHidden('#play') &&
    !(await page.$('script[src$=".data.js"]')), `${id}: the first visit asks which game, and downloads none yet`);
  if (id === 'marathon') await page.screenshot({ path: `${SHOTS}/20-choose-game.png` });
  await page.click(`#games a[data-game="${id}"]`);
  await ready(page);
  check(await text(page, '#title') === title && await text(page, '#play') === 'PLAY', `${id}: loads after choosing it`);
  await page.screenshot({ path: `${SHOTS}/21-${id}-ready.png` });

  const sent = await page.evaluate(() => marathonBeforeSend('event',
    { url: '/?game=infinity&dpg=1&dpg_player=someone&utm_source=forum', referrer: '' }));
  check(!/dpg/.test(sent.url) && /game=infinity&utm_source=forum/.test(sent.url), `${id}: the player isn't sent with a visit`);
  await page.click('#play');
  const counted = JSON.stringify(await page.evaluate(() => window.counted));
  check(counted === JSON.stringify([['play', { game: id, source: 'forum' }]]), `${id}: a start is counted for the post (${counted})`);
  await menu(page);
  check(await text(page, '#mainmenu-title') === title, `${id}: its main menu`);
  await page.click('#mainmenu button[data-item="1"]');
  let at = await onLevel(page);
  check(at === first, `${id}: a new game starts on ${at}`);
  await sleep(4_000);
  await page.screenshot({ path: `${SHOTS}/22-${id}-level.png` });
  const gun = await page.evaluate(() => !document.getElementById('hudweapon').hidden);
  check(gun, `${id}: the page draws its gun picture`);
  // Marathon has no 3D models, so nothing else sets up drawing for its walls.
  const three = await page.evaluate(() => ({
    webgl2: !!document.createElement('canvas').getContext('webgl2'),
    draws: Module.marathon3d?.renderer?.stats?.draws ?? 0,
  }));
  check(!three.webgl2 || three.draws > 10,
    `${id}: its 3D view drawn by the three.js renderer (${three.webgl2 ? `${three.draws} draws a frame` : 'no WebGL 2, OpenGL used'})`);

  // Without a game in the address the page goes back to the one played last,
  // and the other games know nothing of its progress.
  await page.goto('about:blank');
  await page.goto(URL_);
  await ready(page);
  check(await text(page, '#title') === title && await text(page, '#play') === 'CONTINUE',
    `${id}: the next visit offers to continue it`);
  const keys = await page.evaluate(() => Object.keys(localStorage).sort().join(', '));
  check(keys === `marathon.last, marathon.${id}.resume.game, marathon.${id}.resume.revert`,
    `${id}: its progress is kept under its own name (${keys})`);
  await page.click('#play');
  at = await onLevel(page);
  check(at === first, `${id}: continuing goes back to ${at}`);

  // A fresh start with the level chooser: the second level in its list.
  await page.goto(`${URL_}?game=${id}`);
  await ready(page);
  await page.click('#fresh');
  await menu(page);
  await page.click('#mainmenu button[data-item="20"]');
  await sleep(2_000);
  await page.screenshot({ path: `${SHOTS}/23-${id}-choose-level.png` });
  await page.keyboard.press('ArrowDown');
  await sleep(300);
  await page.keyboard.press('Enter');
  at = await onLevel(page);
  check(at === second, `${id}: the level chooser starts ${at}`);
  check(!(await page.evaluate(() => ABORT)), `${id}: engine still running`);
  check(problems.length === 0, `${id}: no page errors${problems.length ? ':\n  ' + problems.join('\n  ') : ''}`);
  await context.close();
}

// Both at once: they're separate browsers' worth of storage.
await Promise.all(Object.keys(GAMES).map((id) => play(id).catch((e) => check(false, `${id}: exception: ${e.message}`))));
await browser.close();
process.exit(failed ? 1 : 0);
