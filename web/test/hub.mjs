// Browser test for saved progress on Dance Party Games (web/hub.js): plays the
// game in a frame of a stand-in hub that keeps saves the way the real one does
// (https://dancepartygames.com/developers), and checks that a game continues on
// another device, that players sharing a browser stay apart, that the three
// games keep each other's progress in the one save, that a save terminal sends the
// game at once, and that a save that can't be read is never replaced.
//
//   node web/test/hub.mjs [url]            (default http://127.0.0.1:8080/)
//
// Needs the same setup as smoke.mjs. Nothing reaches the real hub: its address
// is answered here.
import { chromium } from 'playwright';
import { install, useTerminal, watch } from './save-terminal.mjs';

const URL_ = process.argv[2] || 'http://127.0.0.1:8080/';
const HUB = 'https://dancepartygames.com/';
const MAX_BYTES = 64 * 1024;
const QUICK = '/home/web_user/.alephone/Quick Saves/Marathon Infinity/1.sgaA';

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  // The stand-in hub is a public address with the game on this machine.
  args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required',
    '--disable-features=LocalNetworkAccessChecks'],
});

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const problems = [];
let failed = false;
function check(ok, what) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) failed = true;
}
async function until(test, what, ms = 45_000) {
  for (const end = Date.now() + ms; Date.now() < end; await sleep(250)) if (await test()) return;
  throw new Error(`timed out waiting for ${what}`);
}

// The hub's side: one save per player.
const saves = new Map();
let clock = 0;
const UNREACHABLE = 'dan';   // the player for whom the hub is down
function answer(player, message) {
  if (player === UNREACHABLE) return { ok: false, data: null, error: 'Hub is down.' };
  if (message.type === 'dpg:load') return { ok: true, data: null, progress: null, savedAt: null, ...saves.get(player) };
  if (message.type !== 'dpg:save') return { ok: false, error: `Unexpected ${message.type}` };
  if (Buffer.byteLength(JSON.stringify(message.data)) > MAX_BYTES) return { ok: false, error: 'Too big.' };
  const save = { data: message.data, progress: message.progress, savedAt: new Date(++clock * 1000).toISOString() };
  saves.set(player, save);
  return { ok: true, progress: save.progress, savedAt: save.savedAt };
}

const device = () => browser.newContext({ viewport: { width: 1280, height: 800 } });

// Opens the game from the hub and waits until it can be played.
async function open(context, player, id = 'infinity') {
  const page = await context.newPage();
  page.on('pageerror', (e) => problems.push(`page error: ${e.message}`));
  await page.exposeFunction('hubAnswer', (message) => answer(player, message));
  await page.route(`${HUB}**`, (route) => route.fulfill({
    contentType: 'text/html',
    body: `<!doctype html><style>body{margin:0}iframe{border:0;width:100vw;height:100vh}</style>
      <iframe src="${URL_}?dpg=play&game=${id}&dpg_name=Test${player ? `&dpg_player=${player}` : ''}" allow="autoplay; fullscreen"></iframe>
      <script>addEventListener('message', async (e) => {
        if (e.origin !== ${JSON.stringify(new URL(URL_).origin)}) return;
        e.source.postMessage({ ...await hubAnswer(e.data), id: e.data.id }, e.origin);
      });</script>`,
  }));
  await page.goto(HUB);
  const game = await (await page.waitForSelector('iframe')).contentFrame();
  await game.waitForFunction(() => document.getElementById('play')?.disabled === false, null, { timeout: 180_000 });
  return { page, game, button: await game.textContent('#play'), notice: await game.textContent('#notice') };
}
const files = (player) => (saves.get(player)?.data.files ?? []).map((f) => f.name);
// marathon_resume_save answers 1 only while a game is running.
const inGame = (game) => until(() => game.evaluate(() => Module._marathon_resume_save() === 1), 'a game in progress');
const hide = (game) => game.evaluate(() => window.dispatchEvent(new Event('pagehide')));

async function play() {
  const one = await device();
  const a = await open(one, 'ann');
  check(a.button === 'PLAY' && !a.notice, 'a first visit starts fresh');
  await a.game.click('#play');
  await sleep(10_000);
  await a.page.keyboard.press('n');
  await sleep(2_000);
  await a.page.keyboard.press('Enter');
  await inGame(a.game);
  // A saved game, as from a pattern buffer.
  await a.game.evaluate((path) => FS.writeFile(path, FS.readFile('/resume/game.sgaA')), QUICK);
  // No event: the game in progress is sent while it's played.
  await until(() => files('ann').length === 3, 'a save during play');
  const save = saves.get('ann');
  check(save.progress === 'Ne Cede Malis', `the hub shows the level (${save.progress})`);
  check(files('ann').includes('Quick Saves/Marathon Infinity/1.sgaA'), `the hub keeps ${files('ann').join(', ')}`);
  console.log(`     ${Buffer.byteLength(JSON.stringify(save.data))} bytes of ${MAX_BYTES}`);
  const original = await a.game.evaluate((path) => Array.from(FS.readFile(path)), QUICK);
  await a.page.close();

  const other = await open(one, 'bob');
  const bobs = await other.game.evaluate((path) => FS.analyzePath(path).exists, QUICK);
  check(other.button === 'PLAY' && !bobs, 'another player in the same browser doesn’t get the first one’s progress');
  await other.page.close();

  const two = await device();
  const b = await open(two, 'ann');
  check(b.button === 'CONTINUE', 'another device offers to continue');
  const copy = await b.game.evaluate((path) => Array.from(FS.readFile(path)), QUICK);
  check(copy.length === original.length && copy.every((x, i) => x === original[i]), `the saved game arrives unchanged (${copy.length} bytes)`);
  await b.game.click('#play');
  await inGame(b.game);
  check(true, 'and the game continues there');
  await b.page.close();

  // A game opened from a saved game goes back to it when the player dies, so
  // that saved game goes along even when newer ones come first.
  const c = await open(two, 'ann');
  await c.game.evaluate((path) => {
    FS.writeFile(path.replace('1.sgaA', '2.sgaA'), FS.readFile(path));
    FS.utime(path, 1000, 1000);
    const start = Module.callMain;
    Module.callMain = () => start(['/game', path]);
  }, QUICK);
  await c.game.click('#play');
  await inGame(c.game);
  await hide(c.game);
  await until(() => files('ann').length === 4, 'the save with both saved games');
  check(files('ann')[2].endsWith('/1.sgaA'), 'the saved game the player goes back to is kept first');
  await two.close();
  await one.close();
}

// Starts a new game and waits until it's running, past any chapter pictures.
async function start({ page, game }) {
  await game.click('#play');
  await until(async () => {
    if (await game.isVisible('#mainmenu')) return true;
    await page.keyboard.press('Escape');
    return false;
  }, 'the main menu');
  await game.click('#mainmenu button[data-item="1"]');
  await until(async () => {
    await page.keyboard.press('Enter');
    return game.evaluate(() => Module._marathon_resume_save() === 1);
  }, 'a game in progress');
}

// One player, three games, one save.
async function threeGames() {
  const one = await device();
  // A save as they were before there was a choice of games: no stamp.
  const i = await open(one, 'eve');
  await start(i);
  await hide(i.game);
  await until(() => files('eve').length === 2, 'the save of Infinity');
  await i.page.close();
  delete saves.get('eve').data.stamp;
  const infinity = JSON.stringify(saves.get('eve').data.files);

  const progress = { marathon: 'Marathon: Arrival', marathon2: 'Marathon 2: Waterloo Waterpark' };
  for (const id in progress) {
    const m = await open(one, 'eve', id);
    check(m.button === 'PLAY' && !m.notice, `${id} starts fresh beside Infinity’s progress`);
    await start(m);
    await hide(m.game);
    await until(() => saves.get('eve').data.games?.[id]?.files.length === 2, `the save of ${id}`);
    const save = saves.get('eve');
    check(save.progress === progress[id], `the hub shows the game and level (${save.progress})`);
    check(JSON.stringify(save.data.files) === infinity, `saving ${id} leaves Infinity’s part alone`);
    console.log(`     ${Buffer.byteLength(JSON.stringify(save.data.games[id]))} bytes for ${id}, ${Buffer.byteLength(JSON.stringify(save.data))} of ${MAX_BYTES} in all`);
    await m.page.close();
  }
  await one.close();

  const two = await device();
  for (const id of ['infinity', 'marathon', 'marathon2']) {
    const m = await open(two, 'eve', id);
    check(m.button === 'CONTINUE' && !m.notice, `another device offers to continue ${id}`);
    await m.game.click('#play');
    await inGame(m.game);
    await m.page.close();
  }
  check(true, 'and all three continue there');
  await two.close();
}

// Using a save terminal sends the game and its saved game right away, and
// another device continues from there.
async function checkpoint() {
  const one = await device(), two = await device();
  const a = await open(one, 'fay');
  const spot = watch(a.page);
  await install(a.game);
  await start(a);
  await until(() => spot.ready, 'the save terminal');
  const before = clock;
  await useTerminal(a.page, a.game);
  await until(() => clock > before && files('fay').length === 3, 'the save from the terminal', 8_000);
  check(true, `a save terminal saves to the hub at once (${files('fay').join(', ')})`);
  const sent = structuredClone(saves.get('fay'));
  await a.page.close();
  saves.set('fay', sent);   // not what closing the page sent
  const b = await open(two, 'fay');
  const where = watch(b.page);
  await install(b.game);
  check(b.button === 'CONTINUE', 'another device offers to continue from it');
  await b.game.click('#play');
  await until(async () => where.away !== null && where.away < 0.3, 'the save terminal on the other device');
  check(true, 'and starts at the save terminal');
  await one.close();
  await two.close();
}

async function trouble() {
  const context = await device();
  saves.set('cat', { data: { v: 99 }, progress: 'Later', savedAt: 'then' });
  const c = await open(context, 'cat');
  check(c.button === 'PLAY' && /couldn’t be opened/.test(c.notice), `an unreadable save is reported (${c.notice})`);
  await c.game.click('#play');
  await sleep(10_000);
  await c.page.keyboard.press('n');
  await sleep(2_000);
  await c.page.keyboard.press('Enter');
  await inGame(c.game);
  await hide(c.game);
  await sleep(2_000);
  check(saves.get('cat').data.v === 99, 'and is never replaced');
  await c.page.close();

  const g = await open(context, '');
  check(g.button === 'PLAY', 'without a player id nothing kept in the browser is offered');
  await g.page.close();

  const d = await open(context, UNREACHABLE);
  check(d.button === 'PLAY' && d.notice === 'Hub is down.', 'the game can be played when the hub can’t load, and says so');
  await context.close();
}

// Each part has its own players, so they run at once.
const attempt = (steps) => steps().catch((e) => check(false, `exception: ${e.message}`));
await Promise.all([attempt(async () => { await play(); await trouble(); }), attempt(threeGames), attempt(checkpoint)]);
check(problems.length === 0, `no page errors${problems.length ? ':\n  ' + problems.join('\n  ') : ''}`);
await browser.close();
process.exit(failed ? 1 : 0);
