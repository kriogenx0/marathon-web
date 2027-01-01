// Writes web/first-level.json: what the first level of each game asks for, which
// the data packages keep so that it looks and sounds complete from the start.
// Run it after changing which pictures, sounds or guns there are:
//
//   FIRST_LEVEL=none web/package-data.sh <game>      (for each game)
//   node web/test/first-level.mjs [url]              (default http://127.0.0.1:8080/)
import { chromium } from 'playwright';
import { writeFileSync } from 'node:fs';

const URL_ = process.argv[2] || 'http://127.0.0.1:8080/';
const browser = await chromium.launch({
  executablePath: process.env.CHROME_PATH || undefined,
  args: ['--use-gl=angle', '--enable-unsafe-swiftshader', '--enable-gpu', '--ignore-gpu-blocklist', '--disable-audio-output',
    '--autoplay-policy=no-user-gesture-required'],
});
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

async function asked(game) {
  const page = await (await browser.newContext({ viewport: { width: 1280, height: 800 } })).newPage();
  await page.addInitScript(() => { Element.prototype.requestPointerLock = () => {}; });
  await page.goto(`${URL_}?game=${game}`);
  await page.waitForFunction(() => !document.getElementById('play').disabled, null, { timeout: 120_000 });
  await page.evaluate(() => {
    const told = window.marathonPlaying;
    window.marathonPlaying = (on) => { window.played ||= on; told(on); };
  });
  await page.click('#play');
  while (!(await page.isVisible('#mainmenu'))) { await page.keyboard.press('Escape'); await sleep(300); }
  await page.click('#mainmenu button[data-item="1"]');
  while (!(await page.evaluate(() => window.played))) { await sleep(1000); await page.keyboard.press('Enter'); }
  await sleep(5000);
  // The weapons the player starts with: fists and a pistol.
  for (let i = 0; i < 2; i++) { await page.keyboard.press('z'); await sleep(2500); }
  const packs = await page.evaluate(() => window.marathonLater.packs.filter((pack) => pack.asked));
  await page.context().close();
  const of = (kind) => packs.filter((pack) => pack.kind === kind);
  return {
    collections: of('art').map((pack) => Number(pack.pack.split('-')[1])),
    guns: of('gun').map((pack) => pack.files[0][0].split('/').pop()).sort(),
    sounds: of('sound').map((pack) => pack.sound).sort((a, b) => a - b),
    resources: of('picture').map((pack) => pack.resource),
    music: of('music').map((pack) => pack.files[0][0].split('/').pop()),
  };
}

const games = ['infinity', 'marathon2', 'marathon'];
const found = await Promise.all(games.map(asked));
await browser.close();
const lines = games.map((game, i) => `  "${game}": {\n` +
  Object.entries(found[i]).map(([key, list]) => `    "${key}": ${JSON.stringify(list)}`).join(',\n') + '\n  }');
writeFileSync(new URL('../first-level.json', import.meta.url), `{\n${lines.join(',\n')}\n}\n`);
for (const [i, game] of games.entries()) console.log(game, Object.entries(found[i]).map(([key, list]) => `${list.length} ${key}`).join(', '));
