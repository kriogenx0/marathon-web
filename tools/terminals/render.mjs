// Draws SVG files as PNGs.  node render.mjs SCALE IN.svg OUT.png [IN.svg OUT.png ...]
// CHROME_PATH: a Chrome to use.
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';

const { chromium } = createRequire(new URL('../../web/test/package.json', import.meta.url))('playwright');
const [scale, ...files] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
for (let i = 0; i < files.length; i += 2) {
  const svg = readFileSync(files[i], 'utf8');
  const [, width, height] = svg.match(/width="(\d+)" height="(\d+)"/).map(Number);
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: +scale });
  await page.setContent(`<style>body{margin:0}svg{display:block}</style>${svg}`);
  await page.screenshot({ path: files[i + 1] });
  await page.close();
}
await browser.close();
