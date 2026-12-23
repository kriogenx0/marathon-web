// The five levels, built from boxes. Units are metres; y goes in half-metre steps.
import { Grid, CY, MAT, themeIndex } from './world.js';

class Level {
  constructor(name, w, h, d, look) {
    this.name = name;
    this.grid = new Grid(w, h / CY, d);
    this.look = { ambient: [0.03, 0.05, 0.055], fog: [0.02, 0.06, 0.065], fogDensity: 0.022, ...look };
    for (const k of ['rooms', 'doors', 'lifts', 'waters', 'uses', 'lights', 'props', 'enemies', 'items', 'bells', 'secrets']) this[k] = [];
  }

  room(x, y, z, w, h, d, theme, opts = {}) {
    this.grid.fill(x, y, z, w, h, d, 0, themeIndex(theme));
    this.rooms.push({ x, y, z, w, h, d, theme, ...opts });
    return this;
  }

  block(x, y, z, w, h, d, mat = 'salt') { this.grid.fill(x, y, z, w, h, d, 1, MAT[mat]); return this; }

  round(cx, y, cz, r, h, theme) {
    for (let x = Math.floor(cx - r); x < cx + r; x++)
      for (let z = Math.floor(cz - r); z < cz + r; z++)
        if (Math.hypot(x + 0.5 - cx, z + 0.5 - cz) < r) this.grid.fill(x, y, z, 1, h, 1, 0, themeIndex(theme));
    return this;
  }

  // A stair: n steps of half a metre, rising towards dir from the low end x, z.
  // Inside a room it fills the steps in; through rock it cuts the passage.
  stairs(x, y, z, dir, n, width, { cut, mat = 'slate' } = {}) {
    const [dx, dz] = { e: [1, 0], w: [-1, 0], s: [0, 1], n: [0, -1] }[dir];
    for (let i = 0; i < n; i++) {
      const sx = x + dx * i, sz = z + dz * i, top = y + CY * (i + 1);
      const w = dx ? 1 : width, d = dx ? width : 1;
      if (cut) this.grid.fill(sx, top, sz, w, 3.5, d, 0, themeIndex(cut));
      else this.block(sx, y, sz, w, top - y, d, mat);
    }
    return this;
  }

  // A doorway through a wall of the given thickness. `axis` is the way you walk.
  door(x, y, z, axis, { width = 2, height = 3, thick = 1, key, flag } = {}) {
    const w = axis === 'x' ? thick : width, d = axis === 'x' ? width : thick;
    this.grid.fill(x, y, z, w, height, d, 0, themeIndex('salt'));
    const mid = Math.floor(thick / 2);
    this.doors.push({ x: axis === 'x' ? x + mid : x, y, z: axis === 'x' ? z : z + mid, w: axis === 'x' ? 1 : width, h: height, d: axis === 'x' ? width : 1, axis, key, flag });
    return this;
  }

  lift(x, z, w, d, y0, y1) { this.lifts.push({ x, z, w, d, y0, y1 }); return this; }
  water(x, z, w, d, y0, level, { flag, to } = {}) { this.waters.push({ x, z, w, d, y0, level, flag, to }); return this; }
  lever(id, x, y, z, text) { this.uses.push({ kind: 'lever', id, x, y, z, text }); return this; }
  valve(id, x, y, z, text) { this.uses.push({ kind: 'valve', id, x, y, z, text }); return this; }
  note(x, y, z, title, body) { this.uses.push({ kind: 'note', x, y, z, title, body }); return this; }
  light(x, y, z, colour = 'lamp', power = 1, r = 11, prop = 'lantern') {
    const c = { lamp: [1, 0.72, 0.42], sea: [0.25, 0.85, 0.8], coral: [1, 0.32, 0.28], moon: [0.55, 0.7, 0.85], white: [1, 0.93, 0.82] }[colour];
    this.lights.push({ x, y, z, c, power, r, prop });
    return this;
  }
  prop(kind, x, y, z, opts = {}) { this.props.push({ kind, x, y, z, ...opts }); return this; }
  pillars(xs, zs, y, h, r = 0.5) { for (const x of xs) for (const z of zs) this.prop('pillar', x, y, z, { h, r }); return this; }
  foe(kind, ...at) { for (const [x, y, z] of at) this.enemies.push({ kind, x, y, z }); return this; }
  item(kind, ...at) { for (const [x, y, z] of at) this.items.push({ kind, x, y, z }); return this; }
  bell(x, y, z) { this.bells.push({ x, y, z }); return this; }
  secret(x, y, z, w, h, d) { this.secrets.push({ x, y, z, w, h, d }); return this; }
  start(x, y, z, yaw) { this.spawn = { x, y, z, yaw }; return this; }
  exit(x, y, z, flag) { this.goal = { x, y, z, flag }; return this; }
}

// yaw 0 looks north (-z), and grows to the left.
const EAST = -Math.PI / 2, NORTH = 0;

function landing() {
  const L = new Level('The Sea Gate', 78, 16, 50);
  // Arrival hall with the tide pool and, under it, a flooded secret.
  L.room(4, 5, 24, 12, 5.5, 12, 'salt', { ribs: 4 }).start(6.5, 5, 29.5, EAST);
  L.room(5, 2, 32, 6, 3, 3, 'reef').room(7, 2, 35, 2, 2.5, 5, 'reef').room(5, 2, 40, 6, 6, 5, 'reef');
  L.block(5, 2, 43, 6, 2.5, 2, 'coral').water(5, 32, 6, 13, 2, 4.8);
  L.item('flask', [8, 4.5, 44]).item('grit', [6, 4.5, 44]).secret(5, 4, 40, 6, 4, 5).light(8, 7, 42.5, 'coral', 0.8, 8, 'coral');
  L.light(8, 3, 33.5, 'sea', 0.9, 7, 'none').light(10, 9, 29, 'lamp', 1.2);
  L.item('w-rivet', [11.5, 5, 29.5]).item('rivets', [13, 5, 26]);
  L.note(14.2, 5, 25, 'Keeper\'s book, first page', 'The light went out at the third bell. We sent two up the stair to mend it and only the tide came down.\n\nIf you are the relief, take the driver off the bench. The small ones hop before they bite.');
  L.prop('crate', 5, 5, 25).prop('crate', 6, 5, 25).prop('cask', 14.5, 5, 34.5).prop('kelp', 6, 2, 33).prop('kelp', 9.5, 2, 34);
  // Passage to the great hall.
  L.door(16, 5, 28, 'x', { width: 3 }).room(17, 5, 28, 7, 3.5, 3, 'copper', { ribs: 3 }).light(20.5, 8, 29.5, 'lamp', 0.8, 8);
  L.foe('scuttler', [21, 5, 29.5]);
  // Great hall, with a gallery reached by the west stair.
  L.room(24, 5, 20, 18, 9, 20, 'hall', { ribs: 6 }).pillars([29.5, 36.5], [27, 33, 38], 5, 9, 0.55);
  L.stairs(24, 5, 38, 'n', 8, 3).block(24, 8.5, 24, 3, 0.5, 7, 'planks').block(24, 8.5, 20, 18, 0.5, 4, 'planks');
  L.pillars([31, 38], [23.5], 5, 3.5, 0.3);
  L.light(33, 12, 30, 'lamp', 2, 16, 'chandelier').light(39, 7.4, 21, 'sea', 0.8, 8, 'sconce').light(27.5, 7.4, 21, 'sea', 0.8, 8, 'sconce').light(33, 12, 22, 'lamp', 0.9, 9);
  L.foe('scuttler', [33, 5, 24], [38, 5, 30], [35, 5, 36], [30, 9, 22]).foe('drifter', [39, 7, 25]);
  L.item('rivets', [40.5, 5, 38.5], [28.5, 5, 21.5]).item('tonic', [40.5, 5, 21.5], [40.5, 9, 21]).prop('cask', 40.5, 5, 36.5).prop('cask', 39.6, 5, 38.7).prop('crate', 27.5, 5, 38.5);
  L.bell(28.5, 5, 36);
  // Storeroom with the key.
  L.door(33, 9, 19, 'z').room(30, 9, 10, 8, 4, 9, 'archive').light(34, 12, 14, 'lamp', 1.1, 10);
  L.item('k-brass', [34, 9, 11.5]).item('w-horn', [31.5, 9, 13]).item('grit', [31.5, 9, 15]).foe('scuttler', [36.5, 9, 13], [36, 9, 16]);
  L.prop('crate', 36.5, 9, 10.7).prop('crate', 37.3, 9, 11.5).prop('crate', 30.7, 9, 10.7);
  // The well: swim across, drain it, leave by the bottom.
  L.door(42, 5, 29, 'x', { key: 'brass' }).room(43, 5, 28, 7, 3.5, 4, 'copper', { ribs: 3 }).light(46.5, 8, 30, 'lamp', 0.8, 8).foe('drifter', [47, 6, 30]);
  L.room(50, 1, 22, 12, 9, 14, 'vault').block(50, 1, 28, 3, 4, 4, 'salt').block(56, 1, 22, 4, 4, 2, 'salt');
  L.water(50, 22, 12, 14, 1, 4.8, { flag: 'drain', to: 0.9 }).valve('drain', 58, 5, 22.35, 'Turn the drain wheel');
  L.light(56, 9, 29, 'lamp', 1.3, 13).light(59, 2.5, 34, 'sea', 1, 9, 'sconce').light(52, 2.2, 24, 'sea', 0.8, 8, 'none');
  L.foe('drifter', [57, 7, 32]).foe('scuttler', [54, 1, 34], [59, 1, 26]).item('grit', [51, 1, 23]).item('rivets', [60.5, 1, 34.5]).prop('kelp', 54, 1, 24).prop('kelp', 60, 1, 32).prop('kelp', 52, 1, 34.5);
  L.note(51, 5, 31.4, 'Chalk on the wall', 'The way down is under the water. The wheel is on the far ledge.\n\nHold your breath, not your nerve.');
  L.door(62, 1, 29, 'x', { flag: 'drain' }).room(63, 1, 28, 4, 3.5, 4, 'copper').room(67, 1, 24, 8, 5, 12, 'salt', { ribs: 4 });
  L.light(71, 5, 30, 'lamp', 1.2).foe('scuttler', [70, 1, 26], [72, 1, 33]).foe('urchin', [73, 1, 30]).item('tonic', [68, 1, 25]).exit(73, 1, 30);
  return L;
}

function pumps() {
  const L = new Level('The Pump Works', 72, 18, 62, { fog: [0.03, 0.055, 0.045] });
  L.room(4, 6, 28, 8, 4, 8, 'copper', { ribs: 4 }).start(6, 6, 32, EAST).light(8, 9.5, 32, 'lamp', 1).item('rivets', [10, 6, 29]).item('tonic', [5, 6, 35]);
  L.note(10.8, 6, 34.5, 'Duty slate', 'Pump one: running. Pump two: running. Pump three: singing.\n\nDo not stand under pump three.');
  L.door(12, 6, 31, 'x').room(13, 6, 30, 7, 3.5, 4, 'copper', { ribs: 3 }).foe('urchin', [17, 6, 32]).light(16.5, 9, 32, 'coral', 0.9, 7);
  // The shaft: a flooded pit below, a walkway half way up, a second near the top.
  L.room(20, 1, 22, 20, 16, 20, 'copper');
  for (const [y, sides] of [[5.5, 'nsew'], [10.5, 'nse']]) {
    if (sides.includes('n')) L.block(20, y, 22, 20, 0.5, 3, 'iron');
    if (sides.includes('s')) L.block(20, y, 39, 20, 0.5, 3, 'iron');
    if (sides.includes('w')) L.block(20, y, 25, 3, 0.5, 14, 'iron');
    if (sides.includes('e')) L.block(37, y, 25, 3, 0.5, 14, 'iron');
  }
  L.grid.fill(20, 5.5, 22, 3, 0.5, 3, 0, themeIndex('copper')); // the lift passes through this corner
  L.grid.fill(20, 10.5, 22, 3, 0.5, 3, 0, themeIndex('copper'));
  L.lift(20, 22, 3, 3, 1, 11).water(20, 22, 20, 20, 1, 5.8, { flag: 'pumped', to: 0.9 });
  L.prop('pump', 30, 1, 32, { h: 13 });
  L.light(30, 16, 26, 'lamp', 2.6, 19, 'chandelier').light(30, 16, 38, 'lamp', 2.2, 19, 'chandelier').light(38.6, 8.4, 40.5, 'coral', 0.9, 9, 'sconce').light(21.5, 8.4, 40.5, 'sea', 0.8, 9, 'sconce').light(26, 2.5, 38, 'sea', 1, 10, 'none').light(35, 2.5, 26, 'sea', 1, 10, 'none');
  L.foe('drifter', [30, 9, 27], [34, 12, 36]).foe('scuttler', [38.5, 6, 27], [30, 6, 40.5], [25, 11, 40.5]).foe('wader', [35, 1, 35]).foe('scuttler', [25, 1, 28]);
  L.item('grit', [38.5, 6, 40.5]).item('rivets', [38.5, 6, 23.5]).item('charge', [24, 1, 40]).item('tonic', [38.5, 1, 40.5]).bell(24.5, 6, 23.5);
  // Pump room: drain wheel and arc lamp.
  L.door(40, 6, 30, 'x', { width: 3 }).room(41, 6, 24, 16, 6, 16, 'copper', { ribs: 4 }).pillars([46, 52], [29, 35], 6, 6, 0.6);
  L.light(49, 11, 32, 'lamp', 1.5, 14, 'chandelier').light(55.5, 8, 25.5, 'sea', 0.7, 8, 'sconce');
  L.valve('pumped', 56.6, 6, 32, 'Start the big pump').item('w-arc', [54, 6, 32]).item('charge', [55, 6, 26], [55, 6, 38]).item('plate', [42.5, 6, 38.5]);
  L.foe('wader', [53, 6, 36]).foe('scuttler', [46, 6, 26], [48, 6, 38], [52, 6, 27]).foe('urchin', [50, 6, 25]).prop('cask', 47, 6, 24.8).prop('cask', 48, 6, 24.8).prop('cask', 55.8, 6, 39.2);
  // Sump behind the shaft floor: coral key.
  L.door(29, 1, 21, 'z', { flag: 'pumped' }).room(24, 1, 8, 14, 5, 13, 'reef').light(31, 5, 13, 'coral', 1.3, 12, 'coral').light(26, 3, 18, 'sea', 0.8, 8, 'coral').light(36, 3, 10, 'sea', 0.8, 8, 'coral');
  L.foe('drifter', [28, 3, 11], [34, 3, 12]).foe('urchin', [26, 1, 14], [36, 1, 17]).item('k-coral', [31, 1, 9.5]).item('grit', [36, 1, 9.5]).item('flask', [25.5, 1, 9.5]);
  // Top walkway to the way out.
  L.door(30, 11, 42, 'z', { key: 'coral' }).room(29, 11, 43, 4, 3.5, 6, 'copper', { ribs: 3 }).room(24, 11, 49, 14, 5, 9, 'salt', { ribs: 4 });
  L.light(31, 14, 46, 'lamp', 0.8, 8).light(31, 15, 53, 'lamp', 1.2, 12).foe('wader', [27, 11, 55]).foe('scuttler', [35, 11, 52]).item('rivets', [25, 11, 50]).exit(36, 11, 56);
  L.secret(21, 11, 39, 3, 3, 3).item('bells', [21.5, 11, 40.5]);
  return L;
}

function stacks() {
  const L = new Level('The Kelp Stacks', 76, 17, 56, { fog: [0.03, 0.06, 0.05], ambient: [0.035, 0.05, 0.045] });
  L.room(4, 5, 29, 9, 4, 7, 'archive', { ribs: 3 }).start(5.5, 5, 32.5, EAST).light(8.5, 8.5, 32.5, 'lamp', 1).item('charge', [11, 5, 30]);
  L.note(11.8, 5, 34.8, 'Index card', 'WEATHER, by year.\nWRECKS, by name.\nVOICES HEARD IN THE WATER, see gallery, locked. Key with the binder, below.');
  // Reading room: shelves below, a balcony above, and a crypt under the floor.
  L.door(13, 5, 31, 'x', { width: 3 }).room(14, 5, 20, 24, 10, 26, 'archive', { ribs: 6 });
  for (const z of [27, 31, 35, 39]) L.block(18, 5, z, 6, 2.5, 1, 'planks').block(26, 5, z, 6, 2.5, 1, 'planks').prop('books', 21, 5, z + 0.5, { w: 6 }).prop('books', 29, 5, z + 0.5, { w: 6 });
  L.stairs(15, 5, 43, 'e', 10, 3, { mat: 'planks' }).block(25, 9.5, 43, 13, 0.5, 3, 'planks').block(34, 9.5, 20, 4, 0.5, 23, 'planks').block(14, 9.5, 20, 20, 0.5, 4, 'planks');
  L.pillars([34.5], [24.5, 34, 42.5], 5, 4.5, 0.35).pillars([18, 26], [23.5], 5, 4.5, 0.35);
  L.light(25, 14, 33, 'lamp', 2.2, 18, 'chandelier').light(16, 7.4, 21, 'sea', 0.8, 9, 'sconce').light(36.5, 7.4, 44.5, 'sea', 0.8, 9, 'sconce').light(36, 13, 22, 'lamp', 1, 10);
  L.foe('scuttler', [25, 5, 29], [17, 5, 37], [33, 5, 33], [25, 5, 41]).foe('drifter', [30, 11, 30], [20, 12, 34]).foe('wader', [36, 10, 30], [20, 10, 21.5]);
  L.item('grit', [33, 5, 29], [36.5, 5, 21]).item('rivets', [15, 5, 24], [36, 10, 44.5]).item('tonic', [16, 5, 40], [15, 10, 21]).bell(36, 5, 36).prop('kelp', 15, 5, 22).prop('kelp', 33, 5, 41);
  // Bindery, and the stair that doubles back under the reading room.
  L.door(38, 5, 30, 'x').room(39, 5, 26, 15, 5, 12, 'archive', { ribs: 4 }).pillars([44, 49], [32], 5, 5, 0.4).light(46.5, 9, 29, 'lamp', 1.3, 13).light(52.5, 7, 36.5, 'sea', 0.6, 7, 'sconce');
  L.foe('urchin', [47, 5, 35], [51, 5, 28]).foe('wader', [51, 5, 33]).item('plate', [40.5, 5, 36.5]).item('grit', [52.5, 5, 27]).prop('cask', 40.3, 5, 27).prop('crate', 41.3, 5, 27).prop('crate', 52.8, 5, 36.8);
  L.room(44, 5, 38, 3, 3.5, 4, 'salt').stairs(36, 1, 39, 'e', 8, 3, { cut: 'salt' }).room(32, 1, 39, 4, 3, 3, 'salt').light(45.5, 8, 40.5, 'sea', 0.7, 7).light(34.5, 3.6, 40.5, 'coral', 0.8, 7);
  L.room(18, 1, 24, 14, 3, 18, 'reef').pillars([22, 28], [28, 33, 38], 1, 3, 0.5).water(18, 24, 14, 18, 1, 1.7);
  L.light(25, 3.6, 26, 'sea', 1, 10, 'coral').light(20, 3.6, 36, 'coral', 0.9, 9, 'coral').light(30, 3.6, 34, 'sea', 0.7, 8, 'coral');
  L.foe('scuttler', [21, 1, 30], [29, 1, 36], [25, 1, 31]).foe('drifter', [25, 1.5, 27]).item('k-brass', [19.5, 1, 25.5]).item('w-bell', [30.5, 1, 25.5]).item('bells', [30.5, 1, 27.5]).item('charge', [19.5, 1, 40.5]);
  // Locked gallery on the balcony.
  L.door(24, 10, 19, 'z', { key: 'brass' }).room(18, 10, 8, 24, 5, 11, 'hall', { ribs: 4 }).pillars([24, 30, 36], [13.5], 10, 5, 0.45).light(27, 14, 13, 'lamp', 1.2, 12).light(38, 14, 13, 'lamp', 1.2, 12);
  L.foe('wader', [37, 10, 11], [35, 10, 16]).foe('drifter', [32, 12, 10]).foe('urchin', [30, 10, 16], [40, 10, 9]).lever('gate', 41.5, 10, 13.5, 'Pull the gate lever').item('flask', [40.5, 10, 17.5]).item('rivets', [19.5, 10, 9.5]).item('bells', [40.5, 10, 9.5]);
  L.note(28, 10, 8.3, 'Voices heard in the water', 'Year 9: a hum, at slack tide.\nYear 14: a hum, at every tide.\nYear 15: it knows the bell code. It has begun to answer us.\n\nWe have called it the Cantor.');
  // Way out.
  L.door(54, 5, 31, 'x', { flag: 'gate' }).room(55, 5, 30, 6, 3.5, 4, 'salt', { ribs: 3 }).room(61, 5, 26, 11, 6, 12, 'salt', { ribs: 4 }).light(66.5, 10, 32, 'lamp', 1.2, 12).light(58, 8, 32, 'lamp', 0.6, 7);
  L.foe('scuttler', [64, 5, 28], [65, 5, 36]).foe('drifter', [68, 7, 32]).item('tonic', [62, 5, 37]).exit(70, 5, 32);
  // Behind the last shelf of the bindery.
  L.room(48, 5, 21, 4, 3, 4, 'reef').room(49, 5, 25, 1, 2.5, 1, 'reef').secret(48, 5, 21, 4, 3, 4).item('charge', [51, 5, 22]).item('grit', [49, 5, 22]).light(50, 7.4, 23, 'coral', 0.7, 6, 'coral');
  return L;
}

function lens() {
  const L = new Level('The Lens Court', 84, 22, 84, { fog: [0.05, 0.085, 0.095], fogDensity: 0.014, ambient: [0.07, 0.095, 0.115] });
  L.room(38, 5, 75, 8, 4, 7, 'salt', { ribs: 3 }).start(42, 5, 80, NORTH).light(42, 8.5, 78, 'lamp', 1).item('rivets', [39, 5, 76]).item('bells', [45, 5, 76]);
  L.note(45.2, 5, 80, 'Order of the watch', 'Three levers wake the lens: west, east and north. All three, then the tower opens.\n\nNo one goes up alone.');
  // Courtyard under the night sky, with the lamp tower in the middle.
  L.door(41, 5, 74, 'z').room(20, 5, 30, 44, 16, 44, 'open').block(36, 5, 46, 12, 12, 12, 'salt').room(38, 5, 48, 8, 9, 8, 'vault');
  L.door(41, 5, 56, 'z', { thick: 2, flag: 'lens' }).prop('lens', 42, 17, 52);
  for (const [x, z, w, d, h] of [[26, 62, 6, 2, 2], [52, 64, 2, 6, 2.5], [24, 38, 2, 7, 2.5], [54, 38, 6, 2, 2], [30, 50, 2, 4, 1.5], [52, 50, 2, 4, 1.5], [38, 38, 8, 1, 1.5]]) L.block(x, 5, z, w, h, d, 'slate');
  L.light(42, 19.4, 52, 'white', 3, 30, 'none').light(28, 12, 66, 'moon', 1.2, 22, 'none').light(56, 12, 36, 'moon', 1.2, 22, 'none').light(28, 12, 38, 'moon', 1.2, 22, 'none').light(56, 12, 66, 'moon', 1.2, 22, 'none');
  for (const [x, z] of [[40, 58.6], [44, 58.6], [21, 53.5], [63, 53.5], [38.5, 31], [45.5, 31]]) L.light(x, 7.5, z, 'lamp', 0.9, 9, 'post');
  L.foe('scuttler', [30, 5, 66], [54, 5, 60], [26, 5, 46], [58, 5, 46], [42, 5, 41]).foe('drifter', [34, 9, 60], [50, 9, 42], [28, 10, 34]).foe('wader', [50, 5, 68], [34, 5, 36]).foe('urchin', [60, 5, 34], [22, 5, 70]);
  L.item('tonic', [27, 5, 65], [58, 5, 37]).item('grit', [55, 5, 69], [23, 5, 40]).item('charge', [62, 5, 71]).item('rivets', [22, 5, 31.5]).item('plate', [42, 5, 44]).bell(42, 5, 63).prop('cask', 32.5, 5, 61.5).prop('cask', 53, 5, 62.5).prop('cask', 56, 5, 41);
  // West: the bone store.
  L.door(19, 5, 51, 'x', { width: 3 }).room(5, 5, 44, 14, 7, 16, 'reef').block(5, 5, 44, 4, 1, 16, 'coral').block(5, 5, 50, 3, 2, 4, 'coral').light(12, 11, 52, 'coral', 1.4, 14, 'coral').light(7, 9, 46, 'sea', 0.8, 9, 'coral').light(7, 9, 58, 'sea', 0.8, 9, 'coral');
  L.foe('urchin', [10, 5, 47], [11, 5, 57], [7, 6, 58]).foe('drifter', [12, 8, 46], [9, 8, 56]).lever('west', 5.5, 7, 52, 'Pull the west lever').item('grit', [17, 5, 45.5]).item('tonic', [17, 5, 58.5]);
  // East: the lever is on the floor of a flooded cistern.
  L.door(64, 5, 51, 'x', { width: 3 }).room(65, 5, 43, 15, 6, 18, 'vault').room(69, 0.5, 46, 10, 4.5, 12, 'vault').water(69, 46, 10, 12, 0.5, 4.8).lever('east', 78.5, 0.5, 52, 'Pull the east lever');
  L.light(72, 10, 52, 'lamp', 1.4, 14, 'chandelier').light(74, 2.5, 52, 'sea', 1.2, 9, 'none').foe('drifter', [74, 7, 48], [74, 7, 56]).foe('scuttler', [67, 5, 45], [67, 5, 59]).item('charge', [79, 5, 44]).item('flask', [70, 0.5, 47]).prop('kelp', 71, 0.5, 50).prop('kelp', 75, 0.5, 56).prop('kelp', 77, 0.5, 47.5);
  // North: a lift to the upper gallery.
  L.door(41, 5, 29, 'z').room(32, 5, 10, 20, 11, 19, 'hall', { ribs: 5 }).block(32, 5, 10, 20, 5, 5, 'salt').lift(47, 15, 3, 3, 5, 10).pillars([37, 47], [21, 26], 5, 11, 0.6);
  L.light(42, 15, 20, 'lamp', 2, 16, 'chandelier').light(33.5, 12.4, 11, 'sea', 0.8, 9, 'sconce').foe('wader', [36, 5, 18], [40, 10, 12]).foe('scuttler', [44, 5, 20], [35, 5, 24], [49, 5, 26]).foe('drifter', [42, 12, 22]);
  L.lever('north', 34, 10, 10.5, 'Pull the north lever').item('bells', [50.5, 10, 11.5]).item('rivets', [33, 5, 27.5]).item('grit', [50.5, 5, 27.5]);
  L.light(42, 13, 52, 'white', 1.4, 12, 'none').foe('wader', [42, 5, 50]).exit(42, 5, 49.5);
  return L;
}

function cantor() {
  const L = new Level('The Cantor', 56, 22, 70, { fog: [0.05, 0.045, 0.06], fogDensity: 0.016, ambient: [0.05, 0.055, 0.07] });
  L.room(24, 5, 57, 8, 4, 9, 'vault', { ribs: 3 }).start(28, 5, 64, NORTH).light(28, 8.5, 61, 'lamp', 1.1);
  L.item('plate', [25, 5, 58.5]).item('flask', [31, 5, 58.5]).item('rivets', [25, 5, 60]).item('grit', [31, 5, 60]).item('charge', [25, 5, 61.5]).item('bells', [31, 5, 61.5]).bell(26, 5, 64);
  L.note(31.2, 5, 64, 'Last page', 'It is not cruel. It is only very loud, and we were very near.\n\nWhen it opens its shell to sing, it cannot hear you. That is the time.');
  L.door(27, 5, 56, 'z').room(26, 5, 50, 4, 4, 6, 'vault', { ribs: 3 }).round(28, 5, 28, 22, 15, 'open').room(26, 5, 47, 4, 4, 3, 'vault');
  for (let i = 0; i < 6; i++) {
    const a = (i + 0.5) * Math.PI / 3, x = Math.round(28 + Math.cos(a) * 12), z = Math.round(28 + Math.sin(a) * 12);
    L.block(x - 1, 5, z - 1, 3, 1, 3, 'slate').prop('pillar', x + 0.5, 6, z + 0.5, { h: i % 2 ? 6 : 3.5, r: 0.75, broken: true });
    L.light(28.5 + Math.cos(a + 0.5) * 18, 7.5, 28.5 + Math.sin(a + 0.5) * 18, i % 2 ? 'coral' : 'lamp', 1.2, 12, 'post');
    L.item(['grit', 'rivets', 'bells', 'tonic', 'charge', 'tonic'][i], [28 + Math.cos(a + 0.5) * 16, 5, 28 + Math.sin(a + 0.5) * 16]);
  }
  L.light(28, 17, 28, 'moon', 2.2, 28, 'none');
  L.foe('cantor', [28, 7, 18]).exit(28, 5, 28, 'silence');
  return L;
}

export const LEVELS = [landing, pumps, stacks, lens, cantor];
export const LEVEL_NAMES = ['The Sea Gate', 'The Pump Works', 'The Kelp Stacks', 'The Lens Court', 'The Cantor'];
