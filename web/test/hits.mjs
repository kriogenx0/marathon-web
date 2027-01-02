// Checks that one sees where bullets hit in the first game, in headless
// Chromium: a script shoots at walls in several rooms, and the hits' yellow must
// show on each. Their flat pictures stand right at the wall, and once sank into
// it. The first wall must still have its bullet hole when the player is back. Then it shoots every kind of creature of the level many times: none of
// those hits may stay in the engine's list of effects, which has room for only
// 128, or later ones don't show.
//
//   node web/test/hits.mjs [url]        (default http://127.0.0.1:8080/)
//
// Needs the same setup as smoke.mjs.
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const URL = (process.argv[2] || 'http://127.0.0.1:8080/') + '?game=marathon';
const SHOTS = process.env.SHOT_DIR || 'smoke-screenshots';
const WALLS = 8;
mkdirSync(SHOTS, { recursive: true });

const SCRIPT = `
Triggers = {}
local WALLS, AHEAD = ${WALLS}, 1.2
local ticks, stage, held, since = 0, 0, false, 0
local walls, kinds, creature = {}, {}, nil
local function find_walls()
  local all = {}
  for q in Polygons() do for l in q:lines() do
    local a, b = l.endpoints[0], l.endpoints[1]
    local x, y = (a.x + b.x) / 2, (a.y + b.y) / 2
    local nx, ny = (a.y - b.y) / l.length, (b.x - a.x) / l.length
    if (q.x - x) * nx + (q.y - y) * ny < 0 then nx, ny = -nx, -ny end
    local side = l.clockwise_side or l.counterclockwise_side
    if l.solid and side and side.primary.transfer_mode.mnemonic ~= "landscape" and l.length > 0.9 and not q.media
      and q.ceiling.height - q.floor.height > 0.9 and q:contains(x + AHEAD * nx, y + AHEAD * ny) then
      all[#all + 1] = { q = q, x = x + AHEAD * nx, y = y + AHEAD * ny, dx = -nx, dy = -ny }
    end
  end end
  for i = 1, WALLS do walls[i] = all[1 + math.floor((i - 1) * #all / WALLS)] end
end
local function shoot(w, from, height)
  local bullet = Projectiles.new(w.x + from * w.dx, w.y + from * w.dy, w.q.floor.height + height, w.q, "rifle bullet")
  bullet.owner = Players[0].monster
  bullet.yaw = math.deg(math.atan2(w.dy, w.dx)) % 360
  bullet.pitch = 0
end
local function effects()
  local n = 0
  for _ in Effects() do n = n + 1 end
  return n
end
function Triggers.idle()
  ticks = ticks + 1
  local p = Players[0]
  p.life = 150
  if ticks == 45 then
    find_walls()
    local seen = {}
    for m in Monsters() do if not m.player then
      if not seen[m.type.index] then seen[m.type.index] = true kinds[#kinds + 1] = m.type end
      m:delete()
    end end
    print("READY FOR HITS")
  end
  if ticks < 46 then return end
  -- The test holds the microphone button until the next part has begun.
  local button = p.action_flags.microphone_button
  since = since + 1
  if button and not held then stage = stage + 1 since = 0 print("HITS PART " .. stage) end
  held = button
  local w = walls[stage >= 1 and stage <= WALLS and stage or 1]
  p:position(w.x, w.y, w.q.floor.height, w.q)
  p.yaw = math.deg(math.atan2(w.dy, w.dx)) % 360
  p.pitch = 0
  if stage >= 1 and stage <= WALLS then shoot(w, 0.5, 0.6) end
  if stage > WALLS + 1 then
    local kind, t = kinds[math.floor(since / 40) + 1], since % 40
    if t == 0 and creature and creature.valid then creature:delete() end
    if kind then
      if t == 0 then creature = Monsters.new(w.x + 0.6 * w.dx, w.y + 0.6 * w.dy, 0, w.q, kind) end
      if creature.valid then
        creature.vitality = 500
        creature:position(w.x + 0.6 * w.dx, w.y + 0.6 * w.dy, w.q.floor.height, w.q)
      end
      if t > 2 and t < 30 then for i = 1, 6 do shoot(w, 0.15, 0.2 + 0.05 * i) end end
    elseif since == 40 * #kinds + 60 then
      print("EFFECTS LEFT " .. effects() .. " AFTER " .. #kinds .. " KINDS")
    end
  end
end`;
const PLUGIN = `<plugin name="ZZ Hit test" version="1.0" minimum_version="20150620">
<solo_lua file="test.lua"><write_access>world</write_access></solo_lua></plugin>`;

const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=no-user-gesture-required'],
});
const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
page.setDefaultTimeout(120_000);                              // CI's machines are slow without a graphics card
const problems = [];
page.on('pageerror', (e) => problems.push(e.message));
await page.addInitScript(() => { Element.prototype.requestPointerLock = () => {}; });
let failed = 0;
function check(ok, what) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) failed++;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const said = (words) => page.waitForEvent('console', (m) => m.text().includes(words)).then((m) => m.text());

async function nextPart(part) {
  const heard = said(`HITS PART ${part}`);
  await page.keyboard.down('Backquote');                     // the microphone button
  await heard;
  await page.keyboard.up('Backquote');
}

// How many pixels around the middle of a picture are the yellow of a hit.
const yellow = (png) => page.evaluate(async (b64) => {
  const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${b64}`)).blob());
  const canvas = new OffscreenCanvas(300, 300), context = canvas.getContext('2d');
  context.drawImage(image, -(image.width - 300) / 2, -(image.height - 300) / 2);
  const { data } = context.getImageData(0, 0, 300, 300);
  let n = 0;
  for (let i = 0; i < data.length; i += 4) if (data[i] > 200 && data[i + 1] > 170 && data[i + 2] < 110) n++;
  return n;
}, png.toString('base64'));

// How many pixels in the middle of a picture are much darker than before.
const darker = (before, after) => page.evaluate(async (pictures) => {
  const [a, b] = await Promise.all(pictures.map(async (b64) => {
    const image = await createImageBitmap(await (await fetch(`data:image/png;base64,${b64}`)).blob());
    const context = new OffscreenCanvas(160, 160).getContext('2d');
    context.drawImage(image, -(image.width - 160) / 2, -(image.height - 160) / 2);
    return context.getImageData(0, 0, 160, 160).data;
  }));
  const bright = (d, i) => d[i] + d[i + 1] + d[i + 2];
  let n = 0;
  for (let i = 0; i < a.length; i += 4) if (bright(b, i) < 0.55 * bright(a, i)) n++;
  return n;
}, [before.toString('base64'), after.toString('base64')]);

try {
  await page.goto(URL);
  await page.waitForFunction(() => !document.getElementById('play').disabled, null, { timeout: 180_000 });
  await page.evaluate(({ script, plugin }) => {
    FS.mkdirTree('/game/Plugins/ZZ Hit test');
    FS.writeFile('/game/Plugins/ZZ Hit test/Plugin.xml', plugin);
    FS.writeFile('/game/Plugins/ZZ Hit test/test.lua', script);
  }, { script: SCRIPT, plugin: PLUGIN });
  await page.click('#play');
  for (let i = 0; i < 80 && !(await page.isVisible('#mainmenu')); i++) { await page.keyboard.press('Escape'); await sleep(400); }
  await page.waitForSelector('#mainmenu button[data-item="1"]', { state: 'visible' });
  let ready = false;
  const begun = said('READY FOR HITS').then(() => { ready = true; });
  await page.click('#mainmenu button[data-item="1"]');
  for (let i = 0; i < 120 && !ready; i++) { await page.keyboard.press('Enter'); await sleep(1_000); }   // chapter pictures
  await begun;

  await sleep(1_000);
  const whole = await page.screenshot();
  const shows = [];
  for (let wall = 1; wall <= WALLS; wall++) {
    await nextPart(wall);
    await sleep(1_000);
    const picture = await page.screenshot({ path: `${SHOTS}/20-hit-on-wall-${wall}.png` });
    shows.push(await yellow(picture));
  }
  check(shows.every((n) => n > 150), `hits show on every wall (yellow pixels: ${shows.join(', ')})`);

  await nextPart(WALLS + 1);                                 // back at the first wall, and no more shots
  await sleep(2_000);
  const holed = await darker(whole, await page.screenshot({ path: `${SHOTS}/21-bullet-hole.png` }));
  check(holed > 12 && holed < 1_500, `a bullet hole stays on the wall (${holed} darker pixels)`);

  const left = said('EFFECTS LEFT');
  await nextPart(WALLS + 2);
  const words = await left;
  check(/EFFECTS LEFT 0 /.test(words), `no hit on a creature stays behind (${words.trim().toLowerCase()})`);
  check(!(await page.evaluate(() => ABORT)), 'engine still running');
} catch (e) {
  check(false, `exception: ${e.message}`);
}
check(problems.length === 0, `no page errors${problems.length ? `: ${problems.join('; ')}` : ''}`);
await browser.close();
process.exit(failed ? 1 : 0);
