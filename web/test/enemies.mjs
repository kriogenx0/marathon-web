// Checks the 3D enemies (web/plugins/3D Enemies) in headless Chromium: a script
// puts a Pfhor fighter in front of the player, and it must be drawn as a 3D
// model while it stands and after it dies, without sending it to the graphics
// card again every frame. The models come after the game has started (see
// web/later.js): until the fighter's does, its sprites must show. Beside a
// wall it must be drawn a little off it, as its limbs would reach into it.
// It must move from one action to the next instead of jumping there, and five
// that die side by side must not all leave the same body.
//
//   node web/test/enemies.mjs [url]        (default http://127.0.0.1:8080/)
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const URL = (process.argv[2] || 'http://127.0.0.1:8080/') + '?game=infinity';
const SHOTS = process.env.SHOT_DIR || 'smoke-screenshots';
mkdirSync(SHOTS, { recursive: true });

const SCRIPT = `
Triggers = {}
local ticks, stage, held, fighter, x, y = 0, 0, false, nil, 0, 0
local beside_wall, room, row = nil, nil, {}
-- In the widest room, with the player 0.9 world units away and looking at it,
-- and both with space around them. Some of the level's starts are close to walls.
local function in_the_open()
  local most = 0
  for q in Polygons() do
    local free = math.huge
    for l in q:lines() do
      local a, b = l.endpoints[0], l.endpoints[1]
      free = math.min(free, math.abs((q.x - a.x) * (b.y - a.y) - (q.y - a.y) * (b.x - a.x)) / l.length)
    end
    if free > most and q.type.mnemonic == "normal" and not q.media and q.ceiling.height - q.floor.height > 1
      and q.floor.transfer_mode.mnemonic ~= "landscape" then
      most, room = free, q
    end
  end
  for m in Monsters() do if not m.player then m:delete() end end
  local p = Players[0]
  p:position(room.x - 0.65, room.y, room.floor.height, room)
  p.yaw = 0
  p.pitch = 0
  fighter = Monsters.new(room.x + 0.25, room.y, 0, room, "minor fighter")
  fighter.active = false
  fighter.yaw = 180
  print(string.format("IN THE OPEN, %.2f to the nearest wall", most - 0.25))
end
-- As close to a long wall as the game lets a creature come, and the player
-- where that wall is right ahead, one world unit from the fighter.
local function beside_a_wall()
  local longest = 0
  for q in Polygons() do for l in q:lines() do
    local a, b = l.endpoints[0], l.endpoints[1]
    local x, y = (a.x + b.x) / 2, (a.y + b.y) / 2
    local nx, ny = (a.y - b.y) / l.length, (b.x - a.x) / l.length
    if (q.x - x) * nx + (q.y - y) * ny < 0 then nx, ny = -nx, -ny end
    local side = l.clockwise_side or l.counterclockwise_side
    if l.solid and side and side.primary.transfer_mode.mnemonic ~= "landscape" and l.length > longest and not q.media and q.ceiling.height - q.floor.height > 1
      and q:contains(x + 0.25 * nx, y + 0.25 * ny) and q:contains(x + 1.5 * nx, y + 1.5 * ny) then
      longest = l.length
      beside_wall = { q = q, x = x, y = y, nx = nx, ny = ny }
    end
  end end
  for m in Monsters() do if not m.player then m:delete() end end
  local w = beside_wall
  fighter = Monsters.new(w.x + 0.25 * w.nx, w.y + 0.25 * w.ny, 0, w.q, "minor fighter")
  fighter.active = false
  print("BESIDE A WALL")
end
-- Five in a row in that room, all alike.
local function side_by_side()
  for m in Monsters() do if not m.player then m:delete() end end
  beside_wall = nil
  Players[0]:position(room.x - 0.65, room.y, room.floor.height, room)
  Players[0].yaw = 0
  for i = 1, 5 do
    row[i] = Monsters.new(room.x + 0.4, room.y + (i - 3) * 0.35, 0, room, "minor fighter")
    row[i].active = false
    row[i].yaw = 180
  end
  print("SIDE BY SIDE")
end
function Triggers.idle()
  ticks = ticks + 1
  local p = Players[0]
  p.life = 450
  if ticks == 1 then MonsterTypes["minor fighter"].enemies["player"] = false end
  if ticks == 45 then in_the_open() end
  -- The test holds the microphone button, which does nothing else here, until
  -- the next part has begun: a slow machine gets the time it needs.
  local button = p.action_flags.microphone_button
  if button and not held then
    stage = stage + 1
    if stage == 1 then
      fighter:damage(500, "fists")
      print("IT DIES")
    end
    if stage == 2 then beside_a_wall() end
    if stage == 3 then side_by_side() end
    if stage == 4 then
      row[3]:damage(6, "projectile")
      print("ONE IS HIT")
    end
    if stage == 5 then
      for _, m in ipairs(row) do m.life = 1; m:damage(6, "projectile") end
      print("ALL DIE")
    end
  end
  held = button
  if beside_wall then
    local w = beside_wall
    p:position(w.x + 1.25 * w.nx, w.y + 1.25 * w.ny, w.q.floor.height, w.q)
    p.yaw = math.deg(math.atan2(-w.ny, -w.nx)) % 360
    p.pitch = 0
    fighter.yaw = (p.yaw - 45) % 360     -- its staff reaches into the wall
  end
  -- The blow can throw the body to any side: keep looking at it.
  if stage == 1 then
    if fighter.valid then x, y = fighter.x, fighter.y end
    local dx, dy = x - p.x, y - p.y
    p.yaw = math.deg(math.atan2(dy, dx)) % 360
    p.pitch = math.max(-30, -math.deg(math.atan2(0.5, math.sqrt(dx * dx + dy * dy))))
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
// Tells the level's script to go on, and waits until it says that it has.
async function nextPart(said) {
  const heard = page.waitForEvent('console', (m) => m.text().includes(said));
  await page.keyboard.down('Backquote');                     // the microphone button
  await heard;
  await page.keyboard.up('Backquote');
}

// Counts indexed draws by size, and bytes uploaded.
await page.addInitScript(() => {
  // Headless Chromium swamps itself with empty mouse events while the mouse is
  // captured, and the game crawls. Nothing here needs the mouse.
  Element.prototype.requestPointerLock = () => {};
  window.draws = {};
  window.uploaded = 0;
  // The game's clock, which holdClock() stops and step() moves on. Afterwards
  // it goes on from there.
  const real = performance.now.bind(performance), start = Date.now() - real();
  let held = null, behind = 0;
  performance.now = () => held ?? real() - behind;
  Date.now = () => Math.floor(start + performance.now());
  window.holdClock = (on) => {
    if (on) held = performance.now(); else { behind = real() - held; held = null; }
  };
  window.step = (ms) => { held += ms; };
  // What the level's script has said.
  window.said = '';
  for (const kind of ['log', 'info', 'warn', 'error']) {
    const tell = console[kind].bind(console);
    console[kind] = (...words) => { window.said += `${words.join(' ')}\n`; tell(...words); };
  }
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
await page.route('**/packs/fighter-*.pack', async (route) => {
  if (!fighter.failed) {
    fighter.failed = true;
    const name = route.request().url().split('/').pop();
    await route.abort();
    const files = await page.evaluate((name) => window.marathonLater.packs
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

// How far ahead of the eyes the fighter's middle is drawn, in world units, from the
// view matrix of its draws (marathon3d-renderer.js has their layout).
async function ahead(indices) {
  await page.evaluate((n) => {
    window.ahead = [];
    const api = Module.marathon3d, H = api.renderer.layout;
    const frame = api.original ??= api.frame;
    api.frame = (words, GL) => {
      const u = new Uint32Array(words), f = new Float32Array(u.buffer);
      for (let i = 0; i < u.length && u[i + 1]; i += u[i + 1]) if (u[i] === 1 && u[i + H.count] === n) window.ahead.push(-f[i + H.mv + 14] / 1024);
      frame(words, GL);
    };
  }, indices);
  await page.waitForFunction(() => window.ahead.length > 5, null, { timeout: 60_000 });
  return page.evaluate(() => window.ahead.at(-1));
}

// Keeps every model that goes to the graphics card, to work out where its
// corners are drawn.
function keepModels() {
  const api = Module.marathon3d, { buffer, frame } = api, models = new Map();
  api.buffer = (id, bytes) => {
    if (bytes) models.set(id, new Int16Array(bytes.slice().buffer)); else models.delete(id);
    buffer(id, bytes);
  };
  window.pictures = 0;
  window.others = [];
  api.frame = (words, GL) => {
    frame(words, GL);
    window.pictures++;
    if (!window.shapesOf) return;
    const u = new Uint32Array(words), f = new Float32Array(u.buffer);
    window.shapes = [];
    const H = api.renderer.layout;
    for (let i = 0; i < u.length && u[i + 1]; i += u[i + 1]) {
      if (u[i] !== 1 || u[i + H.count] !== window.shapesOf) continue;
      // Two poses and how far it is from the one to the other (GLCapture.cpp).
      const d = i + H.end, mix = f[i + H.uniforms + 36], view = f.slice(i + H.mv, i + H.mv + 16);
      const from = models.get(u[d + 1]), to = u[d + 24] ? models.get(u[d + 25]) : from;
      const stride = u[d + 4] / 2, a = u[d + 5] / 2, b = u[d + 24] ? u[d + 29] / 2 : a;
      // Its glow is the same model, drawn once more. An earlier body is none of these.
      if ([...window.shapes, ...window.others].some((one) => [12, 13, 14].every((k) => Math.abs(one.view[k] - view[k]) < 1))) continue;
      // The view also holds the model's size.
      const size = Math.hypot(view[0], view[1], view[2]);
      for (let k = 0; k < 12; k++) view[k] /= size;
      const shape = new Float32Array(Math.floor(from.length / stride) * 3);
      for (let v = 0; v < shape.length; v++) {
        const at = Math.floor(v / 3) * stride + v % 3;
        // A part that a pose doesn't show is sent as far away as it goes.
        const hidden = Math.max(Math.abs(from[at + a]), Math.abs(to[at + b])) > 32766;
        shape[v] = hidden ? NaN : size * (from[at + a] + (to[at + b] - from[at + a]) * mix);
      }
      window.shapes.push({ shape, view });
    }
  };
}
// Tells the level's script to go on, and draws pictures about a sixtieth of a
// second apart until `count` after it says that it has. Gives the farthest that
// any corner of a fighter moved from one to the next, in world units, leaving
// out the hundredth part that moved the most. The game's clock stands still
// before and after, so a slow machine misses nothing.
async function farthestMove(said, count) {
  await page.evaluate(() => window.holdClock(true));
  await page.keyboard.down('Backquote');
  const farthest = await page.evaluate(async ({ said, count }) => {
    const where = ({ shape, view: m }) => shape.map((_, i) => {
      const v = i - i % 3, k = i % 3;
      return m[k] * shape[v] + m[4 + k] * shape[v + 1] + m[8 + k] * shape[v + 2] + m[12 + k];
    });
    let most = 0, before = null;
    for (let n = 0, after = 0; after < count; n++) {
      if (n > count + 300) throw new Error(`the level never said ${said}`);
      if (window.said.includes(said)) after++;
      // The game draws once its clock has moved on.
      const last = window.pictures;
      window.step(17);
      while (window.pictures === last) await new Promise((r) => setTimeout(r, 1));
      const now = window.shapes.map((one) => ({ at: where(one), middle: one.view.slice(12, 15) }));
      for (const one of now) {
        const away = (other) => Math.hypot(...one.middle.map((x, k) => x - other.middle[k]));
        const last = before?.sort((a, b) => away(a) - away(b))[0];
        if (!last) continue;
        const moves = [];
        for (let v = 0; v < one.at.length; v += 3) moves.push(Math.hypot(one.at[v] - last.at[v], one.at[v + 1] - last.at[v + 1], one.at[v + 2] - last.at[v + 2]));
        most = Math.max(most, moves.filter((move) => move >= 0).sort((a, b) => a - b).at(-moves.length / 100));
      }
      before = now;
    }
    return most / 1024;
  }, { said, count });
  await page.keyboard.up('Backquote');
  return farthest;
}
// How much the two least alike of the bodies differ, in world units.
function leastAlike() {
  return page.evaluate(() => {
    let most = 0;
    window.shapes.forEach((a, i) => window.shapes.slice(i + 1).forEach((b) => {
      let sum = 0, seen = 0;
      for (let v = 0; v < a.shape.length; v += 3) {
        const apart = Math.hypot(a.shape[v] - b.shape[v], a.shape[v + 1] - b.shape[v + 1], a.shape[v + 2] - b.shape[v + 2]);
        if (apart >= 0) { sum += apart; seen++; }
      }
      most = Math.max(most, sum / seen / 1024);
    }));
    return { bodies: window.shapes.length, most };
  });
}

try {
  await page.goto(URL);
  await page.waitForFunction(() => !document.getElementById('play').disabled, null, { timeout: 180_000 });
  check((await page.evaluate(() => window.marathonLater.left)) > 50, 'the game can be played before its models are here');
  await page.evaluate(({ script, plugin }) => {
    FS.mkdirTree('/game/Plugins/ZZ Enemy test');
    FS.writeFile('/game/Plugins/ZZ Enemy test/Plugin.xml', plugin);
    FS.writeFile('/game/Plugins/ZZ Enemy test/test.lua', script);
    window.playing = false;
    const told = window.marathonPlaying;
    window.marathonPlaying = (on) => { window.playing ||= !!on; return told?.(on); };
  }, { script: SCRIPT, plugin: PLUGIN });
  await page.evaluate(keepModels);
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
  await page.waitForFunction(() => window.marathonLater.left === 1, null, { timeout: 120_000 });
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
  const open = await ahead(indices);
  check(Math.abs(open - 0.9) < 0.02, `with room around it, it is drawn where it stands (${open.toFixed(3)} ahead)`);
  await nextPart('IT DIES');
  await sleep(5_000);                                        // it falls
  const dead = await watch(indices);
  await page.screenshot({ path: `${SHOTS}/12-enemy-dead.png` });
  check(dead.draws[indices] > 5, `its body is a 3D model too (${dead.draws[indices] || 0} draws)`);
  await nextPart('BESIDE A WALL');
  await sleep(1_000);
  const beside = await ahead(indices);
  await page.screenshot({ path: `${SHOTS}/13-enemy-beside-a-wall.png` });
  check(beside > 0.7 && beside < 0.97, `beside a wall it is drawn a little off it (${beside.toFixed(3)} ahead instead of 1)`);
  // Many pictures follow: small ones, for machines without a graphics card.
  await page.evaluate(async () => { if (document.fullscreenElement) await document.exitFullscreen(); });
  await sleep(1_000);
  await page.setViewportSize({ width: 400, height: 250 });
  await nextPart('SIDE BY SIDE');
  await sleep(2_000);
  await page.evaluate((n) => { window.shapesOf = n; }, indices);
  await page.waitForFunction(() => window.shapes?.length >= 5);
  // The one that died first may lie in view: only those that stand count.
  await page.evaluate(() => {
    const height = ({ shape }) => shape.reduce((top, at, i) => (i % 3 === 2 && at > top ? at : top), 0);
    window.others = window.shapes.filter((one) => height(one) < 512);
  });
  const hit = await farthestMove('ONE IS HIT', 40);
  check(hit > 0.02 && hit < 0.25, `hit, it moves there instead of jumping (at most ${hit.toFixed(2)} from one picture to the next)`);
  await page.evaluate(() => window.holdClock(false));
  await sleep(1_000);
  const dying = await farthestMove('ALL DIE', 150);
  check(dying > 0.02 && dying < 0.25, `it falls, and lies still, without a jump (at most ${dying.toFixed(2)})`);
  await page.screenshot({ path: `${SHOTS}/14-five-bodies.png` });
  const { bodies, most } = await leastAlike();
  check(bodies === 5 && most > 0.05, `five that die side by side don't all leave the same body (${bodies}, up to ${most.toFixed(2)} apart)`);
  await page.evaluate(() => { window.holdClock(false); window.shapesOf = 0; });
  check(!(await page.evaluate(() => ABORT)), 'engine still running');
} catch (e) {
  check(false, `exception: ${e.message}`);
}
check(problems.length === 0, `no page errors${problems.length ? `: ${problems.join('; ')}` : ''}`);
await browser.close();
process.exit(failed ? 1 : 0);
