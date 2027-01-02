// Photographs a level's rooms, skies, liquids and control panels in the running game.
//
//   node tools/survey/shoot.mjs URL OUT_DIR GAME LEVEL [PLUGIN_DIR ...]
//
// GAME: infinity, marathon2 or marathon. LEVEL: its number, from 0.
// Each PLUGIN_DIR replaces the packaged plugin of the same name, so new art can
// be looked at without packaging the game again.
// ONLY=liquid: just that kind of view. ONLY=terminal: computer terminals, from
// in front and from the side. LOGONS=3: the opening page of the first 3 terminals.
// BURST=8: that many pictures of each, 4
// ticks apart, to see things move. SPLASH=1: something falls into each liquid.
// PITCH=28: look that many degrees up (or down, if negative) in every view.
// SWITCHES=1: also one of each switch, both on and off (ONLY=switch for just those).
// PREFS=file: start with these saved preferences of the engine.
// QUERY='&renderer=webgl': more for the address. CHROME_PATH: a Chrome to use. W and H: the size of the pictures.
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, mkdirSync, statSync } from 'node:fs';
import { basename, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const { chromium } = createRequire(new URL('../../web/test/package.json', import.meta.url))('playwright');
const [url, out, game, level, ...plugins] = process.argv.slice(2);
const here = fileURLToPath(new URL('.', import.meta.url));
mkdirSync(out, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// No sound device: the engine keeps time by the sound it plays, and a Mac whose
// screen is off stops its sound devices, which would stop the game.
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--autoplay-policy=no-user-gesture-required', '--disable-audio-output', '--enable-gpu', '--ignore-gpu-blocklist'],
});
const page = await browser.newPage({ viewport: { width: +process.env.W || 1280, height: +process.env.H || 800 } });
const wanted = [];
let done = false, started = false;
page.on('pageerror', (e) => console.log('page error:', e.message));
page.on('console', (m) => {
  const t = m.text();
  const s = t.match(/SURVEY SHOT (\S+)/);
  if (s) wanted.push(s[1]);
  if (/SURVEY VIEWS/.test(t)) started = true;
  if (/SURVEY DONE/.test(t)) done = true;
  if (process.env.VERBOSE || /SURVEY (VIEWS|ERROR)|shader compile|lua.*error|survey\.lua/i.test(t)) console.log(t.slice(0, 300));
});
await page.addInitScript(() => { Element.prototype.requestPointerLock = () => {}; });
await page.goto(`${url}?game=${game}${process.env.QUERY || ''}`);
await page.waitForFunction(() => typeof FS !== 'undefined' && !document.getElementById('play').disabled, null, { timeout: 90_000 });

// The packs that web/later.js fetches meanwhile must not put the packaged files back.
await page.evaluate((ours) => {
  const write = window.surveyWrite = FS.writeFile.bind(FS);
  FS.writeFile = (path, ...rest) => (ours.some((dir) => path.startsWith(dir)) ? undefined : write(path, ...rest));
}, plugins.map((dir) => `/game/Plugins/${basename(dir)}/`));
const write = (path, bytes) => page.evaluate(({ path, b64 }) => {
  FS.mkdirTree(path.slice(0, path.lastIndexOf('/')));
  window.surveyWrite(path, Uint8Array.from(atob(b64), (c) => c.charCodeAt(0)));
}, { path, b64: Buffer.from(bytes).toString('base64') });
const walk = (d) => readdirSync(d).flatMap((f) => (statSync(join(d, f)).isDirectory() ? walk(join(d, f)) : [join(d, f)]));
for (const dir of plugins) for (const f of walk(dir)) await write(`/game/Plugins/${basename(dir)}/${relative(dir, f)}`, readFileSync(f));
await write('/game/Plugins/ZZ Survey/Plugin.xml', '<plugin name="ZZ Survey" version="1.0" minimum_version="20150620"><solo_lua file="survey.lua"><write_access>world</write_access></solo_lua></plugin>');
await write('/game/Plugins/ZZ Survey/survey.lua', [
  process.env.ONLY && `SURVEY_ONLY = ${JSON.stringify(process.env.ONLY)}`,
  process.env.LOGONS && `SURVEY_LOGONS = ${+process.env.LOGONS}`,
  process.env.BURST && `SURVEY_BURST = ${+process.env.BURST}`,
  process.env.PITCH && `SURVEY_PITCH = ${+process.env.PITCH}`,
  process.env.SWITCHES && 'SURVEY_SWITCHES = true',
  process.env.SPLASH && 'SURVEY_SPLASH = true',
  readFileSync(join(here, 'survey.lua'), 'utf8')].filter(Boolean).join('\n'));

if (process.env.PREFS) {
  const name = { marathon: 'Marathon', marathon2: 'Marathon 2', infinity: 'Marathon Infinity' }[game];
  await write(`/home/web_user/.alephone/${name} Preferences`, readFileSync(process.env.PREFS));
}
await page.click('#play');
for (let i = 0; i < 80 && !(await page.isVisible('#mainmenu')); i++) { await page.keyboard.press('Escape'); await sleep(400); }
await page.click('#mainmenu button[data-item="20"]');
await sleep(1500);
for (let i = 0; i < +level; i++) { await page.keyboard.press('ArrowDown'); await sleep(60); }
await page.keyboard.press('Enter');
for (let i = 0; !started && i < 80; i++) { await page.keyboard.press('Enter'); await sleep(500); }   // chapter pictures
for (const end = Date.now() + 60_000; !done && Date.now() < end; await sleep(40)) {
  while (wanted.length) {
    const name = wanted.shift();
    if (/^logon/.test(name)) await sleep(150);      // for it to be drawn
    await page.screenshot({ path: join(out, `${name}.png`) });
    if (/^logon/.test(name)) await page.keyboard.press('Escape');
  }
}
if (!done) { console.log('timed out'); await page.screenshot({ path: join(out, 'timeout.png') }); }
await browser.close();
