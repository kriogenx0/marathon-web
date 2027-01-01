// Checks the 3D enemies (web/plugins/3D Enemies) in headless Chromium: a script
// puts a Pfhor fighter in front of the player, and it must be drawn as a 3D
// model while it stands and after it dies, without sending it to the graphics
// card again every frame. The models come after the game has started (see
// web/models.js): until the fighter's does, its sprites must show.
//
//   node web/test/enemies.mjs [url]        (default http://127.0.0.1:8080/)
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const URL = (process.argv[2] || 'http://127.0.0.1:8080/') + '?game=infinity';
const SHOTS = process.env.SHOT_DIR || 'smoke-screenshots';
mkdirSync(SHOTS, { recursive: true });

const SCRIPT = `
Triggers = {}
local ticks, fighter, x, y = 0, nil, 0, 0
function Triggers.idle()
  ticks = ticks + 1
  local p = Players[0]
  p.life = 450
  if ticks == 1 then MonsterTypes["minor fighter"].enemies["player"] = false end
  if ticks == 45 then
    for m in Monsters() do if not m.player then m:delete() end end
    -- The level has several starts, and at some a wall is right ahead: turn to
    -- where the fighter has room.
    local a, x, y
    for turn = 0, 350, 10 do
      a = math.rad(p.yaw + turn)
      x, y = p.x + 0.9 * math.cos(a), p.y + 0.9 * math.sin(a)
      if p.polygon:contains(p.x + 1.3 * math.cos(a), p.y + 1.3 * math.sin(a)) then break end
    end
    p.yaw = math.deg(a) % 360
    p.pitch = 0
    fighter = Monsters.new(x, y, 0, p.polygon, "minor fighter")
    fighter.active = false
    fighter.yaw = (p.yaw + 180) % 360
  end
  if ticks == 600 then fighter:damage(500, "fists") end
  -- The blow can throw the body to any side: keep looking at it.
  if ticks > 600 then
    if fighter.valid then x, y = fighter.x, fighter.y end
    local dx, dy = x - p.x, y - p.y
    p.yaw = math.deg(math.atan(dy, dx)) % 360
    p.pitch = math.max(-30, -math.deg(math.atan(0.5, math.sqrt(dx * dx + dy * dy))))
  end
end`;
const PLUGIN = `<plugin name="ZZ Enemy test" version="1.0" minimum_version="20150620">
<solo_lua file="test.lua"><write_access>world</write_access></solo_lua></plugin>`;

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required'],
});
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
// CI's slower machines draw less than one frame a second without a graphics
// card, and a screenshot waits for the frames already under way.
page.setDefaultTimeout(120_000);
const problems = [];
page.on('pageerror', (e) => problems.push(e.message));

// Counts indexed draws by size, and bytes uploaded.
await page.addInitScript(() => {
  // Headless Chromium swamps itself with empty mouse events while the mouse is
  // captured, and the game crawls. Nothing here needs the mouse.
  Element.prototype.requestPointerLock = () => {};
  window.draws = {};
  window.uploaded = 0;
  for (const type of [window.WebGLRenderingContext, window.WebGL2RenderingContext]) {
    if (!type) continue;
    const { drawElements, bufferData } = type.prototype;
    type.prototype.drawElements = function (mode, count, ...rest) {
      window.draws[count] = (window.draws[count] || 0) + 1;
      return drawElements.call(this, mode, count, ...rest);
    };
    type.prototype.bufferData = function (target, data, ...rest) {
      window.uploaded += rest[2] || data?.byteLength || 0;
      return bufferData.call(this, target, data, ...rest);
    };
  }
});

// The fighter's model fails to download at first, and then waits for release().
const fighter = {};
fighter.asked = new Promise((resolve) => { fighter.tell = resolve; });
fighter.released = new Promise((resolve) => { fighter.release = resolve; });
await page.route('**/models/fighter-*.pack', async (route) => {
  if (!fighter.failed) {
    fighter.failed = true;
    const name = route.request().url().split('/').pop();
    await route.abort();
    const files = await page.evaluate((name) => JSON.parse(FS.readFile('/game/Plugins/3D Enemies/packs.json', { encoding: 'utf8' }))
      .find(({ pack }) => pack === name).files, name);
    return fighter.tell({ files, url: route.request().url() });
  }
  await fighter.released;
  return route.continue();
});

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let failed = false;
function check(ok, what) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) failed = true;
}
// What was drawn and uploaded while the model was drawn a few times: two
// seconds, or longer where the graphics are emulated slowly.
async function watch(indices) {
  await page.evaluate(() => { window.draws = {}; window.uploaded = 0; });
  await sleep(2_000);
  await page.waitForFunction((n) => window.draws[n] > 5, indices, { timeout: 60_000 }).catch(() => {});
  return page.evaluate(() => ({ draws: window.draws, uploaded: window.uploaded }));
}

try {
  await page.goto(URL);
  await page.waitForFunction(() => !document.getElementById('play').disabled, null, { timeout: 180_000 });
  check((await page.evaluate(() => window.marathonModels.left)) > 50, 'the game can be played before its models are here');
  await page.evaluate(({ script, plugin }) => {
    FS.mkdirTree('/game/Plugins/ZZ Enemy test');
    FS.writeFile('/game/Plugins/ZZ Enemy test/Plugin.xml', plugin);
    FS.writeFile('/game/Plugins/ZZ Enemy test/test.lua', script);
    window.playing = false;
    const told = window.marathonPlaying;
    window.marathonPlaying = (on) => { window.playing ||= !!on; return told?.(on); };
  }, { script: SCRIPT, plugin: PLUGIN });
  // A model's triangles, counted in its file, tell its draws from the weapon's:
  // the third number there is how many corners they have.
  const { files, url } = await fighter.asked;
  const at = files.slice(0, files.findIndex(([name]) => name.endsWith('fighter.a1m'))).reduce((sum, [, size]) => sum + size, 0);
  const indices = Buffer.from(await (await fetch(url)).arrayBuffer()).readUInt32LE(at + 8);

  await page.click('#play');
  await page.waitForSelector('#mainmenu button[data-item="1"]', { state: 'visible', timeout: 60_000 });
  await sleep(2_000);
  await page.click('#mainmenu button[data-item="1"]');
  await sleep(2_000);
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => window.playing, null, { timeout: 120_000 });
  const started = Date.now();
  await page.waitForFunction(() => window.marathonModels.left === 1, null, { timeout: 120_000 });
  await sleep(3_000);
  await page.screenshot({ path: `${SHOTS}/10-enemy-before-its-model.png` });
  check(!(await page.evaluate((n) => window.draws[n], indices)), 'the fighter shows its sprites until its model is here');
  fighter.release();
  await page.waitForFunction((n) => window.draws[n] > 0, indices, { timeout: 120_000 });
  check(true, `then it is drawn as a 3D model (${indices / 3} triangles), though its first download failed`);
  await sleep(1_000);
  const standing = await watch(indices);
  await page.screenshot({ path: `${SHOTS}/11-enemy-standing.png` });
  check(standing.draws[indices] > 5 && standing.uploaded < 1_000_000,
    `it stays on the graphics card (${standing.draws[indices]} draws, ${standing.uploaded} bytes sent)`);
  await sleep(Math.max(0, started + 25_000 - Date.now()));   // it dies 20 s into the level
  const dead = await watch(indices);
  await page.screenshot({ path: `${SHOTS}/12-enemy-dead.png` });
  check(dead.draws[indices] > 5, `its body is a 3D model too (${dead.draws[indices] || 0} draws)`);
  check(!(await page.evaluate(() => ABORT)), 'engine still running');
} catch (e) {
  check(false, `exception: ${e.message}`);
}
check(problems.length === 0, `no page errors${problems.length ? `: ${problems.join('; ')}` : ''}`);
await browser.close();
process.exit(failed ? 1 : 0);
