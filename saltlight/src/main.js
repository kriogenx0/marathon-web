import { Sim, STEP, freshPlayer } from './sim.js';
import { View } from './render.js';
import { Audio } from './audio.js';
import { Input } from './input.js';
import { Hud } from './hud.js';
import { LEVEL_NAMES } from './levels.js';
import { DIFFICULTY } from './defs.js';

const $ = (id) => document.getElementById(id);
const store = { // saves live in this browser only; the game still works without them
  get(k) { try { return JSON.parse(localStorage.getItem(`saltlight.${k}`)); } catch { return null; } },
  set(k, v) { try { localStorage.setItem(`saltlight.${k}`, JSON.stringify(v)); return true; } catch { return false; } },
};
const coarse = matchMedia('(pointer: coarse)').matches;
const settings = { mouse: 1, volume: 0.7, music: 0.6, fov: 78, quality: coarse ? 0.7 : 1, invert: false, bob: !matchMedia('(prefers-reduced-motion: reduce)').matches, difficulty: 'swell', ...store.get('settings') };

let sim = null, mode = 'title', left = 0, last = 0, view, hud, input;
const audio = new Audio(settings);

const screens = ['title', 'pause', 'dead', 'done', 'end', 'settings', 'note', 'loading', 'broken'];
function show(name) {
  for (const s of screens) $(s).hidden = s !== name;
  if (name) $(name).scrollTop = 0;
  $('hud').hidden = !!name && name !== 'note';
  document.body.classList.toggle('playing', !name);
  if (name && name !== 'title') $(name).querySelector('button:not([hidden])')?.focus({ preventScroll: true });
}

const act = {
  playing: () => mode === 'play',
  pause() {
    if (mode === 'play') { mode = 'pause'; input.release(); input.unlock(); audio.pause(true); show('pause'); }
    else if (mode === 'note' || mode === 'pause') resume();
  },
  weapon: (i) => sim.select(i), cycle: (d) => sim.cycle(d), reload: () => sim.startReload(), map: () => hud.toggle(),
};

function resume() { mode = 'play'; show(null); audio.start(); audio.pause(false); input.lock(); }

// Lets the page paint "Loading" before the level is built and lit.
function loading(text, work) {
  mode = 'loading'; set('loadtext', text); show('loading');
  requestAnimationFrame(() => setTimeout(work, 30));
}
const set = (id, text) => { $(id).textContent = text; };

function begin(make, title) {
  audio.start();
  loading(title, () => {
    sim = make(); view.load(sim); hud.reset();
    // Draw once before play so shaders are ready and the first step is smooth.
    view.frame(0, look()); last = performance.now(); left = 0;
    resume(); hud.message(sim.level.name);
  });
}
const enter = (index, carry, difficulty) => begin(() => { const s = new Sim(index, { carry, difficulty, seed: Math.random() * 1e9 | 0 }); store.set('save', s.save()); return s; }, LEVEL_NAMES[index]);
const reload = () => { const s = store.get('save'); if (s) begin(() => Sim.restore(s), LEVEL_NAMES[s.index]); else enter(sim.index, freshPlayer(), settings.difficulty); };
const look = () => ({ fov: settings.fov, bob: settings.bob ? 1 : 0 });

function title() {
  mode = 'title'; input.unlock();
  const s = store.get('save');
  $('continue').hidden = !s; if (s) set('continuewhere', LEVEL_NAMES[s.index]);
  sim = new Sim(3); sim.enemies = []; Object.assign(sim.player, { x: 28, y: 5.6, z: 68, yaw: -0.65, pitch: 0.2 });
  view.load(sim); show('title');
}

const clock = (t) => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
function finished() {
  const s = sim.stats;
  mode = 'done'; input.unlock(); input.release();
  const final = sim.index === LEVEL_NAMES.length - 1, box = final ? 'end' : 'done';
  $(`${box}stats`).replaceChildren(...[['Time', clock(sim.time)], ['Creatures', `${s.kills} of ${s.foes}`], ['Hidden places', `${s.secrets} of ${s.secretsAll}`]].flatMap(([k, v]) => { const a = document.createElement('dt'), b = document.createElement('dd'); a.textContent = k; b.textContent = v; return [a, b]; }));
  if (final) { try { localStorage.removeItem('saltlight.save'); } catch { /* storage is off */ } } else { set('donename', sim.level.name); set('nextname', LEVEL_NAMES[sim.index + 1]); }
  show(box);
}

function handle(e) {
  view.on(e); audio.on(e, sim.player); hud.on(e);
  if (e.type === 'bell') store.set('save', sim.save());
  else if (e.type === 'note') { set('notetitle', e.title); set('notebody', e.body); mode = 'note'; input.release(); input.unlock(); show('note'); }
  else if (e.type === 'finished') setTimeout(finished, 500);
  else if (e.type === 'died') { set('deadtext', e.cause === 'drowned' ? 'The water kept you.' : 'The light goes on without you.'); setTimeout(() => { if (sim.player.dead && mode === 'play') { mode = 'dead'; input.unlock(); show('dead'); } }, 1500); }
}

function tick(now) {
  requestAnimationFrame(tick);
  const dt = Math.max(0, Math.min(0.1, (now - last) / 1000)); last = now;
  if (!sim || mode === 'loading' || mode === 'broken') return;
  if (mode === 'title') { sim.time += dt; sim.player.yaw += dt * 0.025; view.frame(dt, { fov: 70, bob: 0, bare: true }); return; }
  if (mode === 'play') {
    const want = input.read(sim.player, dt);
    for (left += dt; left >= STEP; left -= STEP) sim.step(want);
    for (const e of sim.events.splice(0)) handle(e);
    hud.frame(sim, dt);
    audio.music(sim.enemies.filter((e) => !e.dead && e.state !== 'idle').length, sim.index);
  } else if (mode === 'dead') sim.step();
  if (mode !== 'pause' && mode !== 'settings') view.frame(dt, look());
}

function bindSettings() {
  for (const el of $('settings').querySelectorAll('[name]')) {
    const k = el.name;
    if (el.type === 'checkbox') el.checked = settings[k]; else el.value = settings[k];
    el.addEventListener('input', () => {
      settings[k] = el.type === 'checkbox' ? el.checked : el.type === 'range' ? +el.value : k === 'quality' ? +el.value : el.value;
      store.set('settings', settings); audio.levels();
      if (k === 'quality') { view.quality = settings.quality; view.resize(); }
    });
  }
}

function boot() {
  try { view = new View($('view'), { quality: settings.quality }); } catch (err) { console.error(err); mode = 'broken'; show('broken'); return; }
  hud = new Hud(); input = new Input($('view'), $('pad'), settings, act);
  if (coarse) document.body.classList.add('touch');
  bindSettings();
  let from = 'title';
  const click = (id, fn) => $(id).addEventListener('click', fn);
  for (const b of $('levels').querySelectorAll('button')) b.addEventListener('click', () => { settings.difficulty = b.dataset.difficulty; store.set('settings', settings); enter(0, freshPlayer(), settings.difficulty); });
  for (const b of $('levels').querySelectorAll('button')) b.firstChild.textContent = DIFFICULTY[b.dataset.difficulty].name;
  click('continue', reload); click('again', reload); click('retry', reload); click('resume', resume); click('noteclose', resume);
  click('next', () => enter(sim.index + 1, sim.carry(), sim.difficulty));
  for (const id of ['quit', 'deadquit', 'endquit']) click(id, title);
  for (const id of ['titlesettings', 'pausesettings']) click(id, () => { from = id === 'titlesettings' ? 'title' : 'pause'; show('settings'); });
  click('settingsback', () => show(from));
  addEventListener('resize', () => view.resize());
  document.addEventListener('visibilitychange', () => { if (document.hidden && mode === 'play') act.pause(); });
  $('view').addEventListener('webglcontextlost', (e) => { e.preventDefault(); mode = 'broken'; show('broken'); });
  title(); last = performance.now(); requestAnimationFrame(tick);
  window.saltlight = { get sim() { return sim; }, get mode() { return mode; }, view, enter, input }; // for tests and tinkering
}
set('loadtext', 'Lighting the lamps'); show('loading');
requestAnimationFrame(() => setTimeout(boot, 30));
