import test from 'node:test';
import assert from 'node:assert/strict';
import { Grid, CY } from '../src/world.js';
import { LEVELS, LEVEL_NAMES } from '../src/levels.js';
import { Sim, NO_INPUT, freshPlayer } from '../src/sim.js';
import { ENEMIES, ITEMS } from '../src/defs.js';

const run = (sim, seconds, input = {}) => { for (let t = 0; t < seconds * 60; t++) sim.step({ ...NO_INPUT, ...input }); };
const quiet = (i) => { const s = new Sim(i); s.enemies = []; return s; };
const seen = (sim, type) => sim.events.some((e) => e.type === type);

test('rays stop at walls and report the face', () => {
  const g = new Grid(10, 10, 10);
  g.fill(1, 1, 1, 8, 3, 8, 0, 0);
  const hit = g.raycast(2.5, 2, 2.5, 1, 0, 0, 50);
  assert.ok(Math.abs(hit.dist - 6.5) < 1e-6);
  assert.deepEqual([hit.nx, hit.ny, hit.nz], [-1, 0, 0]);
  assert.equal(g.raycast(2.5, 2, 2.5, 1, 0, 0, 3), null);
});

test('levels: names match, and nothing is placed inside a wall', () => {
  LEVELS.forEach((make, i) => {
    const L = make(), g = L.grid;
    assert.equal(L.name, LEVEL_NAMES[i]);
    for (const e of L.enemies) assert.ok(!g.boxHits(e.x, e.y + 0.02, e.z, ENEMIES[e.kind].r, ENEMIES[e.kind].h), `${L.name}: ${e.kind} at ${e.x},${e.y},${e.z}`);
    for (const it of [...L.items, ...L.uses, ...L.bells, L.goal, L.spawn]) {
      assert.ok(!g.solidAt(it.x, it.y + 0.3, it.z), `${L.name}: ${it.kind || 'marker'} in rock at ${it.x},${it.y},${it.z}`);
      assert.ok(g.solidAt(it.x, it.y - 0.1, it.z), `${L.name}: ${it.kind || 'marker'} floats at ${it.x},${it.y},${it.z}`);
      if (it.kind && L.items.includes(it)) assert.ok(ITEMS[it.kind], it.kind);
    }
    for (const l of L.lights) assert.ok(!g.solidAt(l.x, l.y, l.z), `${L.name}: light in rock at ${l.x},${l.y},${l.z}`);
  });
});

test('the player walks, stops at walls and climbs steps', () => {
  const s = quiet(0), p = s.player;
  run(s, 0.5, { fwd: 1 });
  assert.ok(p.x > 8 && p.grounded);
  Object.assign(p, { x: 25.5, y: 5, z: 39.5, yaw: 0 });
  run(s, 2.2, { fwd: 1 });
  assert.ok(p.y > 8.9, `reached the gallery, y=${p.y}`);
  p.yaw = Math.PI / 2; run(s, 3, { fwd: 1 });
  assert.ok(p.x >= 24.3, 'did not leave through the wall');
});

test('locked doors need their key', () => {
  const s = quiet(0), p = s.player;
  Object.assign(p, { x: 40.5, y: 5, z: 30, yaw: -Math.PI / 2 });
  run(s, 1.5, { fwd: 1 });
  assert.ok(p.x < 42 && seen(s, 'locked'));
  p.keys.brass = true;
  run(s, 1.5, { fwd: 1 });
  assert.ok(p.x > 43);
});

test('water: swimming, drowning and draining', () => {
  const s = quiet(0), p = s.player;
  Object.assign(p, { x: 57, y: 1.2, z: 31 });
  run(s, 1);
  assert.ok(p.swim && p.under);
  run(s, 40, { jump: true });
  assert.ok(!p.dead && !p.under, 'swimming up reaches the air');
  p.vy = 0;
  s.flags.drain = true;
  run(s, 6);
  assert.ok(!p.swim && s.waters[1].level < 1);
  const d = quiet(0); Object.assign(d.player, { x: 57, y: 1.2, z: 31, pitch: -1.4 });
  run(d, 60, { fwd: 1 });
  assert.ok(d.player.dead, 'holding yourself under runs out of air');
});

test('a lift carries the player up', () => {
  const s = quiet(3), p = s.player;
  Object.assign(p, { x: 48.5, y: 5.1, z: 16.5 });
  run(s, 4);
  assert.ok(Math.abs(p.y - 10) < 0.1, `y=${p.y}`);
});

test('weapons hurt, reload and run dry', () => {
  const s = quiet(0), p = s.player;
  p.owned[1] = true; p.weapon = 1; p.mags[1] = 2; p.ammo.rivets = 4;
  const e = s.spawn('wader', 12, 5, p.z);
  p.yaw = -Math.PI / 2;
  run(s, 0.4, { fire: true });
  assert.ok(e.hp < e.max && e.state !== 'idle');
  run(s, 6, { fire: true });
  assert.equal(p.ammo.rivets + p.mags[1], 0);
  assert.equal(p.weapon, 0, 'falls back to the gaff');
});

test('explosions chain through casks and respect walls', () => {
  const s = quiet(0);
  const far = s.spawn('scuttler', 33, 5, 25);
  s.blast(40.5, 5.5, 37.5, 100, 4);
  assert.ok(s.casks.filter((c) => c.dead).length >= 2);
  assert.equal(far.hp, far.max);
});

test('a saved game carries on exactly where it was', () => {
  const s = new Sim(1, { seed: 5 });
  run(s, 3, { fwd: 1 });
  const copy = Sim.restore(JSON.parse(JSON.stringify(s.save())));
  assert.deepEqual(copy.save(), s.save());
  run(copy, 1); assert.ok(copy.time > 3.9);
});

test('what you carry goes on to the next level', () => {
  const s = new Sim(0); s.player.owned[2] = true; s.player.ammo.grit = 9; s.player.hp = 12; s.player.keys.brass = true;
  const n = new Sim(1, { carry: s.carry() });
  assert.ok(n.player.owned[2] && n.player.ammo.grit === 9 && n.player.hp === 60 && !n.player.keys.brass);
  assert.equal(freshPlayer().owned[2], false);
  assert.equal(CY, 0.5);
});
