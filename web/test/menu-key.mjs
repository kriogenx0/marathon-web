// Checks that Alt+M opens the Dance Party Games menu (web/hub.js). Needs no
// build and no browser:
//
//   node web/test/menu-key.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createContext, runInContext } from 'node:vm';

const code = readFileSync(new URL('../hub.js', import.meta.url), 'utf8');

function page(search, framed = true) {
  const sent = [];
  const win = new EventTarget();
  win.parent = framed ? { postMessage: (m, to) => sent.push(`${m.type} ${to}`) } : win;
  win.marathonGames = { id: 'infinity', FIRST: 'infinity' };
  runInContext(code, createContext({
    window: win, location: { search }, URLSearchParams, console, setTimeout, clearTimeout,
    document: { exitPointerLock: () => sent.push('mouse released') },
    addEventListener: win.addEventListener.bind(win), removeEventListener: win.removeEventListener.bind(win),
  }));
  let heard = 0;
  win.addEventListener('keydown', () => { heard++; });
  const press = (keys) => {
    heard = 0;
    win.dispatchEvent(Object.assign(new Event('keydown', { cancelable: true }), { code: 'KeyM', altKey: true, ...keys }));
    return heard === 1;
  };
  return { sent, press };
}

const READY = 'dpg:menu-key https://dancepartygames.com', OPEN = 'dpg:menu https://dancepartygames.com';
const hub = page('?dpg=play');
for (const keys of [{ altKey: false }, { code: 'KeyN' }, { ctrlKey: true }, { repeat: true }]) assert.equal(hub.press(keys), true);
assert.deepEqual(hub.sent, [READY]);
assert.equal(hub.press({}), false);
assert.deepEqual(hub.sent, [READY, 'mouse released', OPEN]);
for (const { sent, press } of [page('?dpg=play', false), page('')]) {
  assert.equal(press({}), true);
  assert.deepEqual(sent, []);
}
console.log('ok   Alt+M opens the menu on Dance Party Games, and nothing else does');
