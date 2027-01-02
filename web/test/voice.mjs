// Checks the terminal voice's page code in headless Chromium, with the engine
// and the recordings stood in for: clips are fetched only when they are read,
// pages turn in step with the voice, a page turned by hand takes over, and
// nothing sounds or turns in a game without recordings.
//
//   node web/test/voice.mjs [url]   (default http://127.0.0.1:8080/)
//
// Needs the same setup as smoke.mjs.
import { chromium } from 'playwright';

const [url = 'http://127.0.0.1:8080/'] = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH || undefined });
let failed = false;
function check(ok, what) {
  console.log(`${ok ? 'ok  ' : 'FAIL'} ${what}`);
  if (!ok) failed = true;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// A quarter of a second of silence, in place of every clip.
const wav = Buffer.alloc(44 + 2000, 128);
wav.write('RIFF'); wav.writeUInt32LE(2036, 4); wav.write('WAVEfmt ', 8); wav.writeUInt32LE(16, 16);
wav.writeUInt16LE(1, 20); wav.writeUInt16LE(1, 22); wav.writeUInt32LE(8000, 24); wav.writeUInt32LE(8000, 28);
wav.writeUInt16LE(1, 32); wav.writeUInt16LE(8, 34); wav.write('data', 36); wav.writeUInt32LE(2000, 40);

const PARAGRAPHS = ['First paragraph.', 'Second paragraph.', 'Third paragraph.'];
const TEXT = PARAGRAPHS.join('\n\n');
const KEYS = PARAGRAPHS.map((text) => {
  let h = 0x811c9dc5;
  for (const c of text.toLowerCase().replace(/[^a-z0-9]/g, '')) h = Math.imul(h ^ c.charCodeAt(0), 0x01000193) >>> 0;
  return h.toString(16).padStart(8, '0');
});
const SECOND_PAGE = TEXT.indexOf('Third');

// A page with the voice script, where the "engine" shows TEXT on two pages.
async function open(index) {
  const page = await (await browser.newContext()).newPage();
  page.fetched = [];
  await page.route('**/voice/**', (r) => {
    const name = r.request().url().split('/').pop();
    if (name === 'index.json') return r.fulfill({ json: index });
    page.fetched.push(name.replace('.m4a', ''));
    return r.fulfill({ body: wav, contentType: 'audio/wav' });
  });
  await page.goto(`${url}?game=infinity`, { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => window.marathonVoice);
  await page.evaluate(([text, second]) => {
    window.turns = 0;
    window.showPage = (n) => marathonVoice.page(text, n ? second : 0, n ? text.length : second, false);
    window.Module = window.Module || {};
    Module._marathon_terminal_turn = () => { window.turns++; setTimeout(() => showPage(1), 50); };
  }, [TEXT, SECOND_PAGE]);
  await page.mouse.click(5, 5);   // browsers allow sound only after a press
  await sleep(300);
  return page;
}
const clips = Object.fromEntries(KEYS.map((k) => [k, 0.25]));
const turns = (page) => page.evaluate(() => window.turns);

{
  const page = await open(clips);
  check(!page.fetched.length, 'no clip is fetched before a terminal opens');
  await page.evaluate(() => showPage(0));
  await sleep(400);
  check(page.fetched.join() === KEYS[0], 'only the paragraph being read is fetched');
  await sleep(3_000);
  check(page.fetched.join() === KEYS.join(), `every paragraph is read once, in order (${page.fetched})`);
  check(await turns(page) === 1, 'the voice turns the page once, and never leaves the terminal');
  await page.context().close();
}
{
  const page = await open(clips);
  await page.evaluate(() => showPage(0));
  await sleep(150);
  await page.evaluate(() => showPage(1));
  await sleep(2_000);
  check(page.fetched.join() === [KEYS[0], KEYS[2]].join(), 'a page turned by hand is read from its start');
  check(await turns(page) === 0, 'the voice turns no more pages after that');
  await page.context().close();
}
{
  const page = await open(clips);
  await page.evaluate(() => { marathonVoice.paused(true); showPage(0); });
  await sleep(1_000);
  const before = [...page.fetched];
  await page.evaluate(() => marathonVoice.paused(false));
  await sleep(1_500);
  check(before.length <= 1 && page.fetched.length > 1, 'the voice waits while the game is paused, then reads on');
  await page.evaluate(() => marathonVoice.page('', -1, -1, false));
  const left = page.fetched.length;
  await sleep(1_200);
  check(page.fetched.length === left, 'leaving the terminal stops it');
  await page.context().close();
}
{
  // 0 seconds: nothing readable, so it sounds garbled and has no clip.
  const page = await open({ ...clips, [KEYS[0]]: 0 });
  await page.evaluate(() => showPage(0));
  await sleep(2_500);
  check(!page.fetched.includes(KEYS[0]) && page.fetched.filter((f) => f.length < 3).length === 2 && page.fetched.includes(KEYS[1]),
    `an unreadable paragraph plays garbled bursts (${page.fetched})`);
  await page.context().close();
}
{
  const page = await open({});
  await page.evaluate(() => showPage(0));
  await sleep(1_500);
  check(!page.fetched.length && await turns(page) === 0, 'a game without recordings stays silent and turns nothing');
  await page.context().close();
}

await browser.close();
process.exit(failed ? 1 : 0);
