// Makes the picture that links to the site show (og:image in web/shell.html):
// stages a scene in the running game, photographs it and puts the title on it.
//
//   node tools/link-preview/make.mjs URL [OUT.jpg]     (default web/dpg/link-preview.jpg)
//
// URL: the site, live or local. CHROME_PATH: a Chrome to use. SCENE=file.png:
// use that picture instead of staging one. KEEP=dir: save 40 staged pictures there,
// to pick one where a gun flashes and give it as SCENE.
import { createRequire } from 'node:module';
import { mkdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const { chromium } = createRequire(new URL('../../web/test/package.json', import.meta.url))('playwright');
const here = fileURLToPath(new URL('.', import.meta.url));
const [url, out = join(here, '../../web/dpg/link-preview.jpg')] = process.argv.slice(2);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--autoplay-policy=no-user-gesture-required', '--disable-audio-output', '--enable-gpu', '--ignore-gpu-blocklist'],
});

async function stage() {
  const page = await browser.newPage({ viewport: { width: 2400, height: 1260 } });   // twice the size, for smooth edges
  await page.route(/analytics\.homecloud/, (r) => r.abort());                        // not a visitor
  await page.addInitScript(() => { Element.prototype.requestPointerLock = () => {}; });
  await page.goto(`${url}?game=marathon2`);
  await page.waitForFunction(() => typeof FS !== 'undefined' && !document.getElementById('play').disabled, null, { timeout: 90_000 });
  await page.addStyleTag({ content: '#aimhint { display: none !important }' });
  await page.evaluate((lua) => {
    FS.mkdirTree('/game/Plugins/ZZ Link preview');
    FS.writeFile('/game/Plugins/ZZ Link preview/Plugin.xml', '<plugin name="ZZ Link preview" version="1.0" minimum_version="20150620"><solo_lua file="stage.lua"><write_access>world</write_access></solo_lua></plugin>');
    FS.writeFile('/game/Plugins/ZZ Link preview/stage.lua', lua);
    FS.writeFile('/game/Plugins/Overlay HUD/hud.lua', 'Triggers = {}\nfunction Triggers.draw() end\n');
  }, readFileSync(join(here, 'stage.lua'), 'utf8'));
  let staged = false;
  page.on('console', (m) => { if (m.text().includes('LINK PREVIEW STAGED')) staged = true; });
  await page.click('#play');
  for (let i = 0; i < 80 && !(await page.isVisible('#mainmenu')); i++) { await page.keyboard.press('Escape'); await sleep(400); }
  await page.click('#mainmenu button[data-item="20"]');                              // choose a level
  await sleep(1500);
  for (let i = 0; i < 3; i++) { await page.keyboard.press('ArrowDown'); await sleep(60); }
  for (let i = 0; !staged && i < 80; i++) { await page.keyboard.press('Enter'); await sleep(500); }
  if (!staged) throw new Error('the scene was never staged');
  await sleep(4000);                                                                 // the 3D models come after the start
  let shot;
  if (process.env.KEEP) mkdirSync(process.env.KEEP, { recursive: true });
  for (let i = 0; i < (process.env.KEEP ? 40 : 1); i++) {
    shot = await page.screenshot(process.env.KEEP ? { path: join(process.env.KEEP, `${i}.png`) } : {});
    await sleep(40);
  }
  await page.close();
  return shot;
}

try {
  const scene = process.env.SCENE ? readFileSync(process.env.SCENE) : await stage();
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 } });
  await page.goto(new URL('title.html', import.meta.url).href);
  await page.evaluate(async (src) => {
    const image = document.getElementById('scene');
    image.src = src;
    await image.decode();
  }, `data:image/png;base64,${scene.toString('base64')}`);
  await page.screenshot({ path: out, type: 'jpeg', quality: 88 });
  console.log(`wrote ${out}`);
} finally {
  await browser.close();
}
