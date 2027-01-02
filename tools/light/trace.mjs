// Traces the light in a game's levels (Source_Files/RenderMain/TracedLight.cpp)
// and keeps it in web/light/GAME, where web/package-data.sh finds it.
//
//   node tools/light/trace.mjs URL GAME [FIRST [LAST]]
//
// URL: where the built game runs, as for tools/survey. GAME: infinity, marathon2
// or marathon. FIRST and LAST: places in the list of levels, from 0; all if left
// out. Run it again when a map, its lights or TracedLight.cpp changes. A level
// takes about half a minute. CHROME_PATH: a Chrome to use. Needs Python's Pillow.
import { createRequire } from 'node:module';
import { execFileSync } from 'node:child_process';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

// The walls that are lamps, by collection and number, and how bright: 1 for most.
const LAVA = 0.25;
const LAMPS = {
  marathon: { '17:6': 1, '17:12': 1, '17:21': 1, '18:14': 1, '19:4': 1, '19:9': 1, '19:26': 1, '19:29': LAVA },
  marathon2: {
    '17:9': 1, '17:10': 1, '17:15': 1, '17:25': 1, '18:10': 1, '18:12': LAVA, '18:25': 1, '19:20': 1, '19:22': 1,
    '21:11': 1, '21:12': 1, '21:19': 1,
  },
  infinity: {
    '17:8': 1, '17:9': 1, '17:10': 1, '17:15': 1, '17:16': 1, '17:25': 1, '17:27': 1, '18:9': 1, '18:10': 1, '18:12': LAVA,
    '18:21': 1, '18:25': 1, '19:9': 1, '19:20': 1, '19:22': 1, '19:29': 1, '20:17': 1, '20:20': 1, '20:22': 1, '20:29': 1,
    '20:32': 1, '21:12': 1, '21:19': 1, '21:24': 1,
  },
};

const require = createRequire(new URL('../../web/test/package.json', import.meta.url));
const { chromium } = require('playwright');
const [url, game, first = 0, last = 99] = process.argv.slice(2);
const out = fileURLToPath(new URL(`../../web/light/${game}/`, import.meta.url));
mkdirSync(out, { recursive: true });
const lamps = Object.entries(LAMPS[game]).map(([wall, strength]) => `${wall.replace(':', ' ')} ${strength}\n`).join('');
writeFileSync(out + 'lamps.txt', lamps);
const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const jpeg = `
import sys
from PIL import Image
raw = open(sys.argv[1], 'rb').read()
light = Image.frombytes('RGBA', (1024, len(raw) // 4096), raw)
both = Image.new('RGB', (light.width, light.height * 2))
both.paste(light.convert('RGB'), (0, 0))
both.paste(light.getchannel('A').convert('RGB'), (0, light.height))
both.save(sys.argv[2], quality=88, subsampling=0, optimize=True)
`;

async function trace(place) {
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH || undefined,
    args: ['--autoplay-policy=no-user-gesture-required', '--disable-audio-output', '--enable-gpu', '--use-angle=metal', '--ignore-gpu-blocklist'],
  });
  try {
    const page = await browser.newPage({ viewport: { width: 640, height: 400 } });
    page.on('pageerror', (e) => console.log(`${game} ${place}: page error: ${e.message}`));
    await page.addInitScript(() => { Element.prototype.requestPointerLock = () => {}; });
    await page.goto(`${url}?game=${game}`);
    await page.waitForFunction(() => typeof FS !== 'undefined' && !document.getElementById('play').disabled, null, { timeout: 90_000 });
    await page.evaluate((lamps) => {
      Module.marathonTraceLight = true;
      FS.mkdirTree('/game/Light');
      FS.writeFile('/game/Light/lamps.txt', lamps);
    }, lamps);
    await page.click('#play');
    for (let i = 0; i < 80 && !(await page.isVisible('#mainmenu')); i++) { await page.keyboard.press('Escape'); await sleep(400); }
    await page.click('#mainmenu button[data-item="20"]');
    await sleep(1500);
    for (let i = 0; i < place; i++) { await page.keyboard.press('ArrowDown'); await sleep(60); }
    let name;
    for (const end = Date.now() + 240_000; !name && Date.now() < end; await sleep(500)) {
      page.keyboard.press('Enter').catch(() => {});      // chapter pictures
      name = await page.evaluate(() => FS.readdir('/game/Light').find((file) => file.endsWith('.light')));
    }
    if (!name) throw new Error('no light after four minutes');
    const raw = await page.evaluate((file) => {
      const bytes = FS.readFile(`/game/Light/${file}`);
      let text = '';
      for (let i = 0; i < bytes.length; i += 32768) text += String.fromCharCode(...bytes.subarray(i, i + 32768));
      return btoa(text);
    }, name);
    writeFileSync(out + name, Buffer.from(raw, 'base64'));
    const number = name.slice(0, -'.light'.length);
    execFileSync('python3', ['-c', jpeg, out + name, `${out}${number}.jpg`]);
    rmSync(out + name);
    return number;
  } finally {
    await browser.close();
  }
}

let before;
for (let place = +first; place <= +last; place++) {
  const start = Date.now();
  const number = await trace(place).catch(async (e) => { console.log(`${game} ${place}: ${e.message}; again`); return trace(place); });
  if (number === before) break;       // the list ended
  console.log(`${game} ${place}: level ${number}, ${Math.round((Date.now() - start) / 1000)} s`);
  before = number;
}
