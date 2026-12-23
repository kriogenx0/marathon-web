// Plays a level through the real game rules: plans a route over the grid, walks it,
// and fights whatever it can see. Used to prove that every level can be finished.
import { CY, explore } from '../src/world.js';
import { Sim, NO_INPUT, STEP } from '../src/sim.js';
import { WEAPONS, AMMO_MAX } from '../src/defs.js';

const cell = (g, o) => [Math.floor(o.x), Math.round(o.y / CY), Math.floor(o.z)];

export function reach(sim, from) {
  const g = sim.grid, links = new Map();
  for (const l of sim.lifts.filter((k) => !sim.waterAt(k.x + 1.5, k.y0 + 1, k.z + 1.5))) // a flooded lift cannot be stood on
    for (let x = l.x; x < l.x + l.w; x++) for (let z = l.z; z < l.z + l.d; z++)
{ const a = g.i(x, l.y0 / CY, z), b = g.i(x, l.y1 / CY, z); links.set(a, [b]).set(b, [a]); }
  const props = new Set(); // cells whose middle is filled by a prop
  for (const p of sim.pillars) if (p.r >= 0.35) for (let y = p.y / CY; y < (p.y + p.h) / CY; y++) for (const x of [p.x - 0.3, p.x + 0.3]) for (const z of [p.z - 0.3, p.z + 0.3]) props.add(g.i(Math.floor(x), y, Math.floor(z)));
  for (const p of [...sim.crates, ...sim.casks.filter((c) => !c.dead)]) { const r = p.kind === 'pump' ? 1.6 : 0.5; for (let x = Math.floor(p.x - r); x < p.x + r; x++) for (let z = Math.floor(p.z - r); z < p.z + r; z++) for (let y = p.y / CY; y < (p.y + (p.h || 1)) / CY; y++) props.add(g.i(x, y, z)); }
  const shut = sim.doors.filter((d) => !sim.unlocked(d));
  return explore(g, from, {
    headroom: 4, up: 2, links,
    water: (x, y, z) => sim.waterAt(x + 0.5, y * CY + 0.25, z + 0.5) > 0 && sim.waterAt(x + 0.5, y * CY, z + 0.5) > 1,
    blocked: (x, y, z) => props.has(g.i(x, y, z)) || shut.some((d) => x >= d.x && x < d.x + d.w && z >= d.z && z < d.z + d.d && y * CY >= d.y && y * CY < d.y + d.h),
  });
}

function path(sim, seen, to) {
  const g = sim.grid;
  for (const dy of [0, 1, -1, 2, -2]) {
    let i = g.i(to[0], to[1] + dy, to[2]);
    if (!seen.has(i)) continue;
    const out = [];
    while (i >= 0) { out.push(i); i = seen.get(i); }
    return out.reverse();
  }
  return null;
}

export class Bot {
  constructor(sim) { this.sim = sim; this.replan = 0; this.stuck = 0; this.skip = new Set(); }

  goals() {
    const s = this.sim, list = [];
    s.items.forEach((it, i) => { if (!it.taken && !this.skip.has(it) && !(it.kind === 'tonic' && s.player.hp >= 100) && !(it.kind === 'plate' && s.player.armor >= 100) && !(it.kind === 'flask' && s.player.hp >= 150) && !(s.player.ammo[it.kind] >= AMMO_MAX[it.kind])) list.push({ o: it, cost: /^[wk]-/.test(it.kind) ? 0 : 12 }); });
    for (const u of s.uses) if (!u.done && u.kind !== 'note') list.push({ o: u, use: true, cost: 60 });
    const g = s.level.goal;
    if (!g.flag || s.flags[g.flag]) list.push({ o: g, cost: 1000 });
    return list;
  }

  plan() {
    const s = this.sim, p = s.player, g = s.grid;
    let from = [Math.floor(p.x), Math.floor((p.y + 0.1) / CY), Math.floor(p.z)];
    const seen = reach(s, from);
    let best = null;
    for (const goal of this.goals()) {
      const c = cell(g, goal.o);
      const way = path(s, seen, c);
      if (way && (!best || way.length + goal.cost < best.score)) best = { goal, way, score: way.length + goal.cost };
    }
    this.route = best; this.at = 1; this.replan = s.time + 6; this.stuck = 0;
  }

  input() {
    const s = this.sim, p = s.player, g = s.grid, out = { ...NO_INPUT };
    if (!this.route || s.time > this.replan || this.route.goal.o.taken || this.route.goal.o.done) this.plan();
    const foe = s.enemies.filter((e) => !e.dead && e.state !== 'idle' && Math.hypot(e.x - p.x, e.z - p.z) < 26 && s.sees(p, p.y + p.eye, e, e.y + e.h / 2)).sort((a, b) => Math.hypot(a.x - p.x, a.z - p.z) - Math.hypot(b.x - p.x, b.z - p.z))[0];
    let tx = 0, tz = 0, ty = 0;
    if (this.route) {
      const { way, goal } = this.route, plane = g.w * g.d;
      const pos = (i) => [(i % g.w) + 0.5, Math.floor(i / plane) * CY, Math.floor((i % plane) / g.w) + 0.5];
      while (this.at < way.length - 1) { const [x, y, z] = pos(way[this.at]); if (Math.hypot(x - p.x, z - p.z) < 0.45 && Math.abs(y - p.y) < (p.swim ? 0.6 : 0.8)) this.at++; else break; }
      let [x, y, z] = this.at < way.length ? pos(way[this.at]) : [goal.o.x, goal.o.y, goal.o.z];
      if (this.at >= way.length - 1) { x = goal.o.x; z = goal.o.z; }
      tx = x - p.x; tz = z - p.z; ty = y - p.y;
      const lift = s.lifts.find((l) => p.x > l.x - 0.1 && p.x < l.x + l.w + 0.1 && p.z > l.z - 0.1 && p.z < l.z + l.d + 0.1);
      if (lift && Math.abs(ty) > 1.4 && !p.swim) { tx = lift.x + 1.5 - p.x; tz = lift.z + 1.5 - p.z; if (Math.hypot(tx, tz) < 0.4) tx = tz = 0; this.replan = Math.max(this.replan, s.time + 1); }
      if (goal.use && Math.hypot(goal.o.x - p.x, goal.o.z - p.z) < 1.9 && Math.abs(goal.o.y - p.y) < 1.7) { p.yaw = Math.atan2(-(goal.o.x - p.x), -(goal.o.z - p.z)); out.use = Math.floor(s.time * 6) % 2 === 0; return out; }
    }
    const move = Math.hypot(tx, tz), want = Math.atan2(-tx, -tz);
    if (foe) {
      const ex = foe.x - p.x, ez = foe.z - p.z, d = Math.hypot(ex, ez);
      p.yaw = Math.atan2(-ex, -ez); p.pitch = Math.atan2(foe.y + foe.h / 2 - p.y - p.eye, d);
      const pick = (d > 6 ? [4, 1, 3, 2] : [2, 3, 1]).find((i) => s.canUse(i) && (i !== 3 || d < 14) && (i !== 4 || foe.kind === 'cantor' || foe.kind === 'wader')) ?? 0;
      if (p.weapon !== pick) s.select(pick);
      out.fire = d < 26;
      if (pick === 0 && d > 2) { out.fwd = 1; return out; }
    } else {
      if (move > 0.05) p.yaw = want;
      p.pitch = 0;
      if (WEAPONS[p.weapon].mag && p.mags[p.weapon] < 3) s.startReload();
    }
    if (move > 0.05 && !(foe && Math.hypot(foe.x - p.x, foe.z - p.z) < 12 && foe.kind !== 'cantor')) {
      const k = Math.min(1, move * 3); out.fwd = Math.cos(want - p.yaw) * k; out.side = -Math.sin(want - p.yaw) * k;
    } else if (foe) out.side = Math.sin(s.time * 1.7) > 0 ? 1 : -1;
    if (p.swim) { if (ty > 0.2) out.jump = true; else if (ty < -0.2) { p.pitch = -1.2; out.fwd = 1; } }
    else if (p.grounded && (ty > 0.7 || this.stuck > 0.5) && move < 1.3) out.jump = true;
    const v = Math.hypot(p.vx, p.vz) + Math.abs(p.vy);
    this.stuck = v < 0.4 && !foe ? this.stuck + STEP : 0;
    if (this.stuck > 2.5) this.plan();
    return out;
  }
}

export function play(index, { limit = 600, god = false, seed = 7, difficulty = 'swell', carry } = {}) {
  const sim = new Sim(index, { seed, difficulty, carry });
  sim.god = god;
  const bot = new Bot(sim);
  while (sim.time < limit && !sim.over && !sim.player.dead) { sim.step(bot.input()); sim.events.length = 0; }
  return { sim, bot };
}
