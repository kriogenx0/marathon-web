// Plays the built game in a real browser: menus, moving, shooting, reading,
// saving, dying, touch. Usage: node e2e/smoke.mjs [folder to save pictures in]
import assert from 'node:assert/strict';
import { chromium } from 'playwright';
import { serve } from '../scripts/serve.mjs';

const out = process.argv[2], server = await serve(0, 'dist'), url = `http://localhost:${server.address().port}/`;
const browser = await chromium.launch();
const problems = [];

async function open(options) {
  const context = await browser.newContext(options), page = await context.newPage();
  // The web fonts are optional, so a blocked font is not a failure.
  await page.route(/fonts\.(googleapis|gstatic)\.com/, (r) => r.fulfill({ status: 200, contentType: 'text/css', body: '' }));
  page.on('console', (m) => { if (m.type() === 'error') problems.push(m.text()); });
  page.on('pageerror', (e) => problems.push(e.stack));
  await page.goto(url);
  await page.waitForFunction(() => window.saltlight?.mode === 'title', null, { timeout: 60000 });
  return page;
}
const playing = (page) => page.waitForFunction(() => window.saltlight.mode === 'play', null, { timeout: 60000 });
const player = (page) => page.evaluate(() => { const { x, y, z, hp, yaw, mags, weapon } = window.saltlight.sim.player; return { x, y, z, hp, yaw, mags: [...mags], weapon }; });
const until = (page, fn, arg) => page.waitForFunction(fn, arg, { timeout: 30000 });
const picture = async (page, name) => { if (out) await page.screenshot({ path: `${out}/${name}.png` }); };

try {
  const page = await open({ viewport: { width: 900, height: 560 } });
  assert.ok(await page.locator('#continue').isHidden(), 'nothing to continue yet');
  await page.click('#titlesettings'); await page.fill('#settings [name=fov]', '90'); await page.click('#settingsback');
  await picture(page, 'title');
  await page.click('[data-difficulty=swell]'); await playing(page);
  await page.evaluate(() => { window.saltlight.sim.god = true; });

  const a = await player(page);
  await page.keyboard.down('KeyW'); await until(page, (x) => window.saltlight.sim.player.x > x + 3 && window.saltlight.sim.player.owned[1], a.x); await page.keyboard.up('KeyW'); // walks onto the driver
  const b = await player(page);
  assert.equal(b.weapon, 1);
  await page.keyboard.down('KeyF'); await until(page, (m) => window.saltlight.sim.player.mags[1] < m, b.mags[1]); await page.keyboard.up('KeyF');
  await page.keyboard.down('ArrowLeft'); await until(page, (y) => window.saltlight.sim.player.yaw > y + 0.2, b.yaw); await page.keyboard.up('ArrowLeft');
  await picture(page, 'play');

  await page.evaluate(() => Object.assign(window.saltlight.sim.player, { x: 13, y: 5, z: 25, yaw: -Math.PI / 2 }));
  await until(page, () => window.saltlight.sim.usable?.kind === 'note');
  await page.keyboard.press('KeyE', { delay: 400 }); await page.waitForSelector('#note:not([hidden])');
  await page.click('#noteclose'); await playing(page);

  await page.evaluate(() => Object.assign(window.saltlight.sim.player, { x: 28.5, y: 5, z: 35 })); // the bell saves
  await until(page, () => window.saltlight.sim.lastBell === 0);
  await page.keyboard.press('Escape'); await page.waitForSelector('#pause:not([hidden])');
  await page.reload(); await until(page, () => window.saltlight?.mode === 'title');
  await page.click('#continue'); await playing(page);
  const c = await player(page);
  assert.ok(Math.abs(c.x - 28.5) < 1.5 && c.weapon === 1, `continued at ${JSON.stringify(c)}`);

  await page.evaluate(() => { window.saltlight.sim.god = false; window.saltlight.sim.hurt(9999, null); });
  await page.waitForSelector('#dead:not([hidden])'); await page.click('#retry'); await playing(page);
  assert.ok((await player(page)).hp > 0);

  await page.evaluate(() => { const s = window.saltlight.sim, g = s.level.goal; s.god = true; Object.assign(s.player, { x: g.x, y: g.y, z: g.z }); });
  await page.waitForSelector('#done:not([hidden])'); await picture(page, 'done');
  await page.click('#next'); await playing(page);
  assert.equal(await page.evaluate(() => window.saltlight.sim.index), 1);
  await page.context().close();

  const phone = await open({ viewport: { width: 780, height: 360 }, hasTouch: true, isMobile: true });
  assert.ok(await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'no sideways scroll');
  await phone.tap('[data-difficulty=calm]'); await playing(phone);
  await phone.evaluate(() => { window.saltlight.sim.god = true; });
  const from = await player(phone), cdp = await phone.context().newCDPSession(phone);
  const touch = (type, ...points) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: points.map(([x, y, id]) => ({ x, y, id })) });
  await touch('touchStart', [150, 220, 1]); await touch('touchMove', [150, 160, 1]);
  await until(phone, (x) => window.saltlight.sim.player.x > x + 2, from.x);
  await touch('touchStart', [150, 160, 1], [520, 120, 2]); await touch('touchMove', [150, 160, 1], [430, 120, 2]);
  await until(phone, (y) => Math.abs(window.saltlight.sim.player.yaw - y) > 0.2, from.yaw);
  await picture(phone, 'phone');
  await touch('touchEnd');
  await touch('touchStart', [43, 40, 3]); await touch('touchEnd'); await phone.waitForSelector('#pause:not([hidden])');
  assert.deepEqual(problems, [], 'no errors on the page');
  console.log('Browser test passed');
} finally { await browser.close(); server.close(); }
