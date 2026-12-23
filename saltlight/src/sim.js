// The game rules: movement, combat, creatures, doors, lifts and water. It runs at
// a fixed 60 steps a second, knows nothing about drawing or sound, and reports
// what happened through `events`, which the page drains every frame.
import { CY, explore } from './world.js';
import { LEVELS } from './levels.js';
import { WEAPONS, AMMO_MAX, ENEMIES, SHOTS, ITEMS, DIFFICULTY } from './defs.js';

export const STEP = 1 / 60;
const GRAVITY = 17, JUMP = 6.3, STEP_UP = 0.52, AIR = 22;
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const turn = (from, to, max) => {
  const d = Math.atan2(Math.sin(to - from), Math.cos(to - from));
  return from + clamp(d, -max, max);
};
export const freshPlayer = () => ({
  hp: 100, armor: 0, weapon: 0, owned: [true, false, false, false, false],
  ammo: { rivets: 0, grit: 0, charge: 0, bells: 0 }, mags: [0, 0, 0, 0, 0],
});
export const NO_INPUT = { fwd: 0, side: 0, jump: false, fire: false, use: false, walk: false };

export class Sim {
  constructor(index, { carry = freshPlayer(), difficulty = 'swell', seed = 1 } = {}) {
    const L = LEVELS[index]();
    Object.assign(this, { index, level: L, grid: L.grid, difficulty, seed, time: 0, events: [], flags: {}, shots: [], over: null });
    this.rules = DIFFICULTY[difficulty];
    this.doors = L.doors.map((d) => ({ ...d, open: 0, wait: 0, moving: 0 }));
    this.lifts = L.lifts.map((l) => ({ ...l, y: l.y0, target: l.y0, armed: true, pause: 0 }));
    this.waters = L.waters.map((w) => ({ ...w, target: w.level }));
    this.uses = L.uses.map((u) => ({ ...u, done: false }));
    this.items = L.items.map((i) => ({ ...i, taken: false }));
    this.casks = L.props.filter((p) => p.kind === 'cask').map((p) => ({ x: p.x, y: p.y, z: p.z, hp: 18, dead: false }));
    this.crates = L.props.filter((p) => p.kind === 'crate' || p.kind === 'pump');
    this.pillars = L.props.filter((p) => p.kind === 'pillar');
    this.enemies = [];
    for (const e of L.enemies) this.spawn(e.kind, e.x, e.y, e.z);
    this.secrets = L.secrets.map((s) => ({ ...s, found: false }));
    const { x, y, z, yaw } = L.spawn;
    this.player = {
      ...structuredClone(carry), keys: {}, x, y, z, yaw, pitch: 0, vx: 0, vy: 0, vz: 0, r: 0.35, h: 1.7, eye: 1.55,
      grounded: true, air: AIR, swim: false, under: false, cool: 0, reload: 0, dead: false, stride: 0, power: 0,
    };
    this.stats = { kills: 0, foes: L.enemies.length, secrets: 0, secretsAll: L.secrets.length, shots: 0, hits: 0 };
    this.flow = null; this.flowAt = -1; this.lastBell = -1; this.usedHeld = false;
  }

  random() { // mulberry32, so a run can be repeated
    let t = (this.seed = (this.seed + 0x6d2b79f5) | 0);
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  }

  emit(type, data = {}) { this.events.push({ type, ...data }); }

  spawn(kind, x, y, z, awake = false) {
    const def = ENEMIES[kind], hp = def.hp * this.rules.hp;
    const e = { kind, x, y, z, vx: 0, vy: 0, vz: 0, r: def.r, h: def.h, yaw: this.random() * 6.28, hp, max: hp, state: awake ? 'chase' : 'idle', t: 0, cool: 0.6 + this.random(), burst: 0, fuse: 0, hurt: 0, grounded: false, dead: false, id: this.enemies.length, side: this.random() < 0.5 ? -1 : 1, phase: 0 };
    this.enemies.push(e);
    return e;
  }

  // ---- space -------------------------------------------------------------

  waterAt(x, y, z) { // depth below the surface, or 0 when dry
    for (const w of this.waters)
      if (x >= w.x && x < w.x + w.w && z >= w.z && z < w.z + w.d && y >= w.y0 - 0.5 && y < w.level) return w.level - y;
    return 0;
  }

  hitsMover(x, y, z, r, h, ignoreDoors = false) {
    const over = (bx, by, bz, bw, bh, bd) => x + r > bx && x - r < bx + bw && y + h > by && y + 1e-4 < by + bh && z + r > bz && z - r < bz + bd;
    if (!ignoreDoors) for (const d of this.doors) if (d.open < 0.75 && over(d.x, d.y, d.z, d.w, d.h, d.d)) return d;
    for (const l of this.lifts) if (over(l.x, l.y - 0.25, l.z, l.w, 0.25, l.d)) return l;
    for (const c of this.crates) { const s = c.kind === 'pump' ? 1.3 : 0.4; if (over(c.x - s, c.y, c.z - s, 2 * s, c.h || 0.8, 2 * s)) return c; }
    for (const c of this.casks) if (!c.dead && over(c.x - 0.33, c.y, c.z - 0.33, 0.66, 0.95, 0.66)) return c;
    for (const p of this.pillars) if (y < p.y + p.h && y + h > p.y && Math.hypot(clamp(p.x, x - r, x + r) - p.x, clamp(p.z, z - r, z + r) - p.z) < p.r) return p;
    return null;
  }

  blocked(x, y, z, r, h) { return this.grid.boxHits(x, y, z, r, h) || !!this.hitsMover(x, y, z, r, h); }

  // Slides a body through the level, climbing half-metre steps when it can.
  move(b, dt, climb = true) {
    let hit = false;
    const n = Math.max(1, Math.ceil(Math.max(Math.abs(b.vx), Math.abs(b.vy), Math.abs(b.vz)) * dt / 0.2)), s = dt / n;
    const wasGrounded = b.grounded;
    for (let i = 0; i < n; i++) {
      for (const [axis, v] of [['x', 'vx'], ['z', 'vz']]) {
        const d = b[v] * s;
        if (!d) continue;
        const to = { x: b.x, z: b.z };
        to[axis] += d;
        if (!this.blocked(to.x, b.y, to.z, b.r, b.h)) { b[axis] = to[axis]; continue; }
        if (climb && (wasGrounded || b.swim) && !this.blocked(b.x, b.y + STEP_UP, b.z, b.r, b.h) && !this.blocked(to.x, b.y + STEP_UP, to.z, b.r, b.h)) {
          let y = b.y + STEP_UP;
          while (y - 0.04 > b.y && !this.blocked(to.x, y - 0.04, to.z, b.r, b.h)) y -= 0.04;
          b.y = y; b[axis] = to[axis];
          continue;
        }
        b[v] = 0; hit = true;
      }
      const dy = b.vy * s;
      b.grounded = false;
      if (!this.blocked(b.x, b.y + dy, b.z, b.r, b.h)) b.y += dy;
      else {
        if (dy < 0) {
          b.grounded = true;
          let y = b.y; // settle onto the floor
          for (let k = 0; k < 12 && !this.blocked(b.x, y - 0.02, b.z, b.r, b.h); k++) y -= 0.02;
          b.y = y;
        }
        b.vy = 0;
      }
    }
    return hit;
  }

  cast(ox, oy, oz, dx, dy, dz, max) {
    const g = this.grid.raycast(ox, oy, oz, dx, dy, dz, max);
    let best = g ? { ...g } : null;
    const box = (x0, y0, z0, x1, y1, z1, extra) => {
      let a = 0, b = best ? best.dist : max, n = null;
      for (const [o, d, lo, hi, nx, ny, nz] of [[ox, dx, x0, x1, 1, 0, 0], [oy, dy, y0, y1, 0, 1, 0], [oz, dz, z0, z1, 0, 0, 1]]) {
        if (Math.abs(d) < 1e-9) { if (o < lo || o > hi) return; continue; }
        const t0 = ((d > 0 ? lo : hi) - o) / d, t1 = ((d > 0 ? hi : lo) - o) / d, s = -Math.sign(d);
        if (t0 > a) { a = t0; n = [nx * s, ny * s, nz * s]; }
        b = Math.min(b, t1);
      }
      if (a < b && n) best = { dist: a, nx: n[0], ny: n[1], nz: n[2], ...extra };
    };
    for (const d of this.doors) if (d.open < 0.6) box(d.x, d.y, d.z, d.x + d.w, d.y + d.h, d.z + d.d);
    for (const l of this.lifts) box(l.x, l.y - 0.25, l.z, l.x + l.w, l.y, l.z + l.d);
    for (const c of this.crates) { const s = c.kind === 'pump' ? 1.3 : 0.4; box(c.x - s, c.y, c.z - s, c.x + s, c.y + (c.h || 0.8), c.z + s); }
    for (const p of this.pillars) { const s = p.r * 0.85; box(p.x - s, p.y, p.z - s, p.x + s, p.y + p.h, p.z + s); }
    for (const c of this.casks) if (!c.dead) box(c.x - 0.33, c.y, c.z - 0.33, c.x + 0.33, c.y + 0.95, c.z + 0.33, { cask: c });
    return best;
  }

  sees(a, ay, b, by) {
    const dx = b.x - a.x, dy = by - ay, dz = b.z - a.z, d = Math.hypot(dx, dy, dz);
    return d < 0.01 || !this.cast(a.x, ay, a.z, dx / d, dy / d, dz / d, d);
  }

  foeOnRay(ox, oy, oz, dx, dy, dz, max, pad = 0.08) {
    let best = null, dist = max;
    for (const e of this.enemies) {
      if (e.dead) continue;
      const r = e.r + pad, a = dx * dx + dz * dz, px = ox - e.x, pz = oz - e.z;
      const b = px * dx + pz * dz, c = px * px + pz * pz - r * r;
      let t0 = 0, t1 = dist;
      if (a > 1e-9) {
        const q = b * b - a * c;
        if (q < 0) continue;
        t0 = Math.max(0, (-b - Math.sqrt(q)) / a); t1 = Math.min(t1, (-b + Math.sqrt(q)) / a);
      } else if (c > 0) continue;
      if (Math.abs(dy) > 1e-9) {
        const lo = (e.y - pad - oy) / dy, hi = (e.y + e.h + pad - oy) / dy;
        t0 = Math.max(t0, Math.min(lo, hi)); t1 = Math.min(t1, Math.max(lo, hi));
      } else if (oy < e.y - pad || oy > e.y + e.h + pad) continue;
      if (t0 < t1 && t0 < dist) { best = e; dist = t0; }
    }
    return best && { enemy: best, dist };
  }

  // ---- one step ----------------------------------------------------------

  step(input = NO_INPUT, dt = STEP) {
    this.time += dt;
    if (this.over) return;
    this.stepMovers(dt);
    this.stepPlayer(input, dt);
    this.stepFlow();
    for (const e of this.enemies) if (!e.dead) this.stepEnemy(e, dt); else e.t += dt;
    this.stepShots(dt);
    if (!this.player.dead) { this.touch(); this.usable = this.findUse(); if (input.use && !this.usedHeld && this.usable) this.use(this.usable); }
    this.usedHeld = input.use;
  }

  near(d, b, reach) {
    const x = clamp(b.x, d.x, d.x + d.w), z = clamp(b.z, d.z, d.z + d.d);
    return Math.hypot(b.x - x, b.z - z) < reach + (b.r || 0) && b.y < d.y + d.h && b.y + b.h > d.y;
  }

  unlocked(d) { return (!d.key || this.player.keys[d.key]) && (!d.flag || this.flags[d.flag]); }

  stepMovers(dt) {
    const p = this.player;
    for (const d of this.doors) {
      const byPlayer = !p.dead && this.near(d, p, 1.7);
      const ok = this.unlocked(d);
      const wanted = ok && (byPlayer || this.enemies.some((e) => !e.dead && e.state === 'chase' && this.near(d, e, 1)));
      if (wanted) { if (d.open === 0) this.emit('door', d); d.wait = 1.8; } else d.wait -= dt;
      if (byPlayer && !ok && !d.told) {
        d.told = true;
        this.emit('message', { text: d.key ? `Locked. It needs the ${d.key} key.` : 'Sealed. Something else opens this.' });
        this.emit('locked', d);
      } else if (!byPlayer) d.told = false;
      d.open = clamp(d.open + (d.wait > 0 ? 2.6 : -2) * dt, 0, 1);
      if (d.wait <= 0 && d.open < 0.8 && d.open > 0) { // never close on a body
        for (const b of [p, ...this.enemies]) if (!b.dead && this.near(d, b, 0)) { d.wait = 0.5; d.open = 0.8; }
      }
    }
    for (const l of this.lifts) {
      const over = p.x > l.x && p.x < l.x + l.w && p.z > l.z && p.z < l.z + l.d;
      const on = over && p.grounded && Math.abs(p.y - l.y) < 0.12;
      const still = l.y === l.target;
      if (on && still && l.armed) { l.pause += dt; if (l.pause > 0.5) { l.target = l.y === l.y0 ? l.y1 : l.y0; l.armed = false; l.pause = 0; this.emit('lift', l); } }
      if (!on && !over) {
        l.pause = 0;
        if (still) {
          l.armed = true;
          const other = l.y === l.y0 ? l.y1 : l.y0;
          if (Math.hypot(p.x - (l.x + l.w / 2), p.z - (l.z + l.d / 2)) < 4.5 && p.grounded && Math.abs(p.y - other) < 1) { l.target = other; this.emit('lift', l); }
        }
      }
      if (l.y !== l.target) {
        const dy = clamp(l.target - l.y, -2.6 * dt, 2.6 * dt);
        for (const b of [p, ...this.enemies]) {
          if (b.dead || b.x + b.r < l.x || b.x - b.r > l.x + l.w || b.z + b.r < l.z || b.z - b.r > l.z + l.d) continue;
          if (b.y >= l.y - 0.15 && b.y <= l.y + Math.max(0.12, dy + 0.05)) { b.y = l.y + dy + 0.002; if (b.vy < 0) b.vy = 0; }
        }
        l.y += dy;
      }
    }
    for (const w of this.waters) {
      if (w.flag && w.to !== undefined && this.flags[w.flag]) w.target = w.to;
      w.level += clamp(w.target - w.level, -0.9 * dt, 0.9 * dt);
    }
  }

  stepPlayer(input, dt) {
    const p = this.player;
    if (p.dead) { p.vx *= 0.9; p.vz *= 0.9; p.vy -= GRAVITY * dt; this.move(p, dt); p.eye = Math.max(0.35, p.eye - dt * 1.6); return; }
    const depth = this.waterAt(p.x, p.y + 0.05, p.z);
    const wasUnder = p.under, wasSwim = p.swim;
    p.swim = depth > 1.05;
    p.under = this.waterAt(p.x, p.y + p.eye, p.z) > 0;
    if (p.swim && !wasSwim) this.emit('splash', { x: p.x, y: p.y + depth, z: p.z });
    if (p.under !== wasUnder) this.emit('surface', { under: p.under });
    if (p.under) {
      p.air -= dt;
      if (p.air <= 0) { p.air = 1.2; this.hurt(10, null, 'drowned'); }
    } else p.air = Math.min(AIR, p.air + dt * 9);

    const len = Math.max(1, Math.hypot(input.fwd, input.side)), f = input.fwd / len, s = input.side / len;
    const sin = Math.sin(p.yaw), cos = Math.cos(p.yaw);
    let speed = input.walk ? 3.2 : 6.6;
    if (p.swim) speed = 4.2; else if (depth > 0.4) speed *= 0.72;
    const flat = p.swim ? Math.cos(p.pitch) : 1;
    const wx = (-sin * f * flat + cos * s) * speed, wz = (-cos * f * flat - sin * s) * speed;
    const grip = p.swim ? 5 : p.grounded ? 12 : 3.2;
    p.vx += (wx - p.vx) * Math.min(1, grip * dt); p.vz += (wz - p.vz) * Math.min(1, grip * dt);
    if (p.swim) {
      let wy = Math.sin(p.pitch) * f * speed;
      if (input.jump) wy = 3.6;
      if (depth < 1.35 && !input.jump && wy > -0.5) wy = clamp((depth - 1.2) * 4, -1, 1); // float at the surface
      p.vy += (wy - p.vy) * Math.min(1, 6 * dt);
      if (input.jump && depth < 1.6) p.vy = 6.8; // haul out onto a ledge
    } else {
      p.vy -= GRAVITY * dt;
      if (input.jump && p.grounded) { p.vy = JUMP; p.grounded = false; this.emit('jump'); }
    }
    const fall = p.vy, was = p.grounded;
    this.move(p, dt);
    if (p.grounded && !was && fall < -6) this.emit('land', { hard: fall < -12 });
    const pace = Math.hypot(p.vx, p.vz);
    if (p.grounded && pace > 1) { p.stride += pace * dt; if (p.stride > 2.4) { p.stride = 0; this.emit('step', { wet: depth > 0 }); } }
    this.stepWeapon(input, dt);
  }

  // ---- weapons -----------------------------------------------------------

  canUse(i) {
    const w = WEAPONS[i], p = this.player;
    return p.owned[i] && (!w.ammo || p.ammo[w.ammo] > 0 || p.mags[i] > 0);
  }

  select(i) {
    const p = this.player;
    if (!p.owned[i] || i === p.weapon || p.dead) return;
    p.weapon = i; p.reload = 0; p.cool = 0.25;
    this.emit('select', { weapon: i });
  }

  cycle(d) {
    for (let k = 1; k <= WEAPONS.length; k++) {
      const i = (this.player.weapon + d * k + WEAPONS.length * k) % WEAPONS.length;
      if (this.canUse(i)) return this.select(i);
    }
  }

  startReload() {
    const p = this.player, w = WEAPONS[p.weapon];
    if (!w.mag || p.reload > 0 || p.mags[p.weapon] >= w.mag || p.ammo[w.ammo] <= 0) return;
    p.reload = w.reload;
    this.emit('reload', { weapon: p.weapon });
  }

  aim() {
    const p = this.player, c = Math.cos(p.pitch);
    return [-Math.sin(p.yaw) * c, Math.sin(p.pitch), -Math.cos(p.yaw) * c];
  }

  stepWeapon(input, dt) {
    const p = this.player, i = p.weapon, w = WEAPONS[i];
    p.cool = Math.max(0, p.cool - dt);
    if (p.reload > 0) {
      p.reload -= dt;
      if (p.reload <= 0) {
        const n = Math.min(w.mag - p.mags[i], p.ammo[w.ammo]);
        p.mags[i] += n; p.ammo[w.ammo] -= n; p.reload = 0;
      }
      return;
    }
    if (w.mag && p.mags[i] === 0 && p.ammo[w.ammo] > 0) return this.startReload();
    if (!input.fire || p.cool > 0) return;
    if (w.ammo && !(w.mag ? p.mags[i] : p.ammo[w.ammo])) {
      this.emit('empty'); p.cool = 0.3;
      const best = [4, 3, 2, 1].filter((k) => k !== i && k !== 4 && this.canUse(k))[0] ?? 0;
      this.select(best);
      return;
    }
    if (w.mag) p.mags[i]--; else if (w.ammo) p.ammo[w.ammo]--;
    p.cool = w.rate;
    this.stats.shots++;
    const [dx, dy, dz] = this.aim(), ox = p.x, oy = p.y + p.eye, oz = p.z;
    this.emit('fire', { weapon: i });
    this.alarm(w.kind === 'melee' ? 6 : 24);
    if (w.kind === 'melee') {
      const foe = this.foeOnRay(ox, oy, oz, dx, dy, dz, w.range, 0.35), wall = this.cast(ox, oy, oz, dx, dy, dz, w.range);
      if (foe && (!wall || foe.dist <= wall.dist)) this.harm(foe.enemy, w.damage, ox + dx * foe.dist, oy + dy * foe.dist, oz + dz * foe.dist);
      else if (wall) this.impact(wall, ox, oy, oz, dx, dy, dz, w.damage);
    } else if (w.kind === 'ray') {
      for (let k = 0; k < w.pellets; k++) {
        const a = this.random() * 6.283, s = Math.sqrt(this.random()) * w.spread;
        const rx = Math.cos(p.yaw), rz = -Math.sin(p.yaw), sx = Math.cos(a) * s, sy = Math.sin(a) * s;
        let x = dx + rx * sx, y = dy + sy, z = dz + rz * sx;
        const l = Math.hypot(x, y, z); x /= l; y /= l; z /= l;
        const wall = this.cast(ox, oy, oz, x, y, z, 80), foe = this.foeOnRay(ox, oy, oz, x, y, z, wall ? wall.dist : 80);
        const dist = foe ? foe.dist : wall ? wall.dist : 80;
        this.emit('tracer', { x: ox + x * dist, y: oy + y * dist, z: oz + z * dist, weapon: i });
        if (foe) this.harm(foe.enemy, w.damage, ox + x * dist, oy + y * dist, oz + z * dist);
        else if (wall) this.impact(wall, ox, oy, oz, x, y, z, w.damage);
      }
    } else if (w.kind === 'beam') this.beam(w, ox, oy, oz, dx, dy, dz);
    else this.shots.push({ kind: 'bell', mine: true, x: ox + dx * 0.5, y: oy + dy * 0.5 - 0.1, z: oz + dz * 0.5, vx: dx * w.speed, vy: dy * w.speed + 1.5, vz: dz * w.speed, t: 0, damage: w.damage, radius: w.radius });
  }

  beam(w, ox, oy, oz, dx, dy, dz) {
    const wall = this.cast(ox, oy, oz, dx, dy, dz, w.range), reach = wall ? wall.dist : w.range;
    const foe = this.foeOnRay(ox, oy, oz, dx, dy, dz, reach, 0.3), end = foe ? foe.dist : reach;
    const points = [[ox + dx * end, oy + dy * end, oz + dz * end]];
    if (foe) {
      const done = new Set();
      let from = foe.enemy, damage = w.damage;
      for (let k = 0; k < 3 && from; k++) {
        done.add(from);
        const wet = this.waterAt(from.x, from.y + 0.1, from.z) > 0; // water carries the charge
        const cx = from.x, cy = from.y + from.h / 2, cz = from.z;
        if (k) points.push([cx, cy, cz]);
        const at = from;
        this.harm(from, damage * (wet ? 1.8 : 1), cx, cy, cz, true);
        damage *= 0.7;
        from = this.enemies.find((e) => !e.dead && !done.has(e) && Math.hypot(e.x - cx, e.y - at.y, e.z - cz) < w.chain && this.sees(at, cy, e, e.y + e.h / 2));
      }
    } else if (wall?.cask) this.pop(wall.cask);
    this.emit('beam', { points });
  }

  impact(hit, ox, oy, oz, dx, dy, dz, damage) {
    if (hit.cask) { hit.cask.hp -= damage; if (hit.cask.hp <= 0) this.pop(hit.cask); }
    this.emit('impact', { x: ox + dx * hit.dist, y: oy + dy * hit.dist, z: oz + dz * hit.dist, nx: hit.nx, ny: hit.ny, nz: hit.nz });
  }

  pop(cask) {
    if (cask.dead) return;
    cask.dead = true;
    this.emit('cask', { index: this.casks.indexOf(cask) });
    this.blast(cask.x, cask.y + 0.5, cask.z, 70, 3.8);
  }

  blast(x, y, z, damage, radius, from = null) {
    this.emit('blast', { x, y, z, radius });
    const at = { x, z };
    for (const e of this.enemies) {
      if (e.dead || e === from) continue;
      const d = Math.max(0, Math.hypot(e.x - x, e.y + e.h / 2 - y, e.z - z) - e.r);
      if (d < radius && this.sees(at, y, e, e.y + e.h / 2)) this.harm(e, damage * (1 - d / radius * 0.7), e.x, e.y + e.h / 2, e.z);
    }
    for (const c of this.casks) if (!c.dead && Math.hypot(c.x - x, c.y + 0.5 - y, c.z - z) < radius * 0.8) this.pop(c);
    const p = this.player, d = Math.hypot(p.x - x, p.y + 0.8 - y, p.z - z);
    if (d < radius && this.sees(at, y, p, p.y + 0.8)) {
      this.hurt(damage * (from ? 1 : 0.45) * (1 - d / radius * 0.7), at, 'blast');
      const k = 5 * (1 - d / radius) / Math.max(0.4, d);
      p.vx += (p.x - x) * k; p.vz += (p.z - z) * k;
    }
  }

  harm(e, damage, x, y, z, quiet = false) {
    if (e.dead) return;
    const def = ENEMIES[e.kind];
    if (def.boss && e.state !== 'sing') damage *= 0.55; // shell closed
    e.hp -= damage; e.hurt = 0.12; this.stats.hits++;
    this.emit('hit', { enemy: e, x, y, z, quiet });
    if (e.state === 'idle') this.wake(e);
    if (e.hp <= 0) {
      e.dead = true; e.t = 0; this.stats.kills++;
      this.emit('kill', { enemy: e });
      if (e.kind === 'urchin') this.blast(e.x, e.y + 0.4, e.z, def.damage, def.radius, e);
      if (def.boss) { this.flags.silence = true; for (const o of this.enemies) if (!o.dead) this.harm(o, 999, o.x, o.y, o.z); this.emit('message', { text: 'Silence. The way out is lit.' }); }
    } else if (this.random() < def.pain && e.state !== 'pain') { e.state = 'pain'; e.t = 0.28; }
  }

  hurt(damage, from, cause = 'hit') {
    const p = this.player;
    if (p.dead || this.over || this.god) return;
    damage *= this.rules.taken;
    if (cause !== 'drowned') { const soak = Math.min(p.armor, damage * 0.5); p.armor -= soak; damage -= soak; }
    p.hp -= damage;
    this.emit('hurt', { damage, angle: from ? Math.atan2(-(from.x - p.x), -(from.z - p.z)) - p.yaw : null, cause });
    if (p.hp <= 0) { p.hp = 0; p.dead = true; this.emit('died', { cause }); }
  }

  // ---- creatures ---------------------------------------------------------

  alarm(range) {
    const p = this.player;
    for (const e of this.enemies)
      if (!e.dead && e.state === 'idle' && Math.hypot(e.x - p.x, (e.y - p.y) * 2, e.z - p.z) < range && this.flow?.has(this.cellOf(e))) this.wake(e);
  }

  wake(e) { e.state = 'chase'; e.t = 0; this.emit('wake', { enemy: e }); }

  cellOf(b) {
    let y = Math.floor((b.y + 0.1) / CY);
    const x = Math.floor(b.x), z = Math.floor(b.z);
    if (ENEMIES[b.kind]?.flies) for (let k = 0; k < 16 && !this.grid.isSolid(x, y - 1, z); k++) y--;
    return this.grid.i(x, y, z);
  }

  // Every creature follows one shared search that spreads out from the player.
  stepFlow() {
    if (this.time < this.flowAt || this.player.dead) return;
    this.flowAt = this.time + 0.35;
    const p = this.player, x = Math.floor(p.x), z = Math.floor(p.z);
    let y = Math.floor((p.y + 0.1) / CY);
    for (let k = 0; k < 30 && !this.grid.isSolid(x, y - 1, z); k++) y--;
    const shut = this.doors.filter((d) => d.open < 0.6 && !this.unlocked(d));
    this.flow = explore(this.grid, [x, y, z], {
      headroom: 3, up: 1, limit: 3500,
      blocked: (cx, cy, cz) => shut.some((d) => cx >= d.x && cx < d.x + d.w && cz >= d.z && cz < d.z + d.d && cy * CY >= d.y && cy * CY < d.y + d.h),
    });
  }

  stepEnemy(e, dt) {
    const def = ENEMIES[e.kind], p = this.player;
    e.hurt = Math.max(0, e.hurt - dt); e.cool -= dt;
    const dx = p.x - e.x, dz = p.z - e.z, dist = Math.hypot(dx, dz), eye = e.y + e.h * 0.8, py = p.y + 1.1;
    if (def.boss) return this.stepCantor(e, def, dt, dx, dz, dist);
    if ((e.look = (e.look || 0) - dt) <= 0) {
      e.look = 0.15 + this.random() * 0.1;
      e.sees = !p.dead && dist < def.sight && this.sees(e, eye, p, py);
    }
    let wx = 0, wz = 0, wy = 0;
    if (e.state === 'idle') {
      const facing = Math.cos(Math.atan2(-dx, -dz) - e.yaw);
      if (e.sees && (facing > -0.2 || dist < 5)) this.wake(e);
      else e.yaw += Math.sin(this.time * 0.4 + e.id) * 0.3 * dt;
    } else if (e.state === 'pain') {
      if ((e.t -= dt) <= 0) e.state = 'chase';
    } else if (!p.dead) {
      e.t += dt;
      let tx = dx, tz = dz, level = Math.abs(p.y - e.y) < 0.6;
      if (!e.sees || (!def.flies && !level && dist > 1)) {
        const next = this.flow?.get(this.cellOf(e));
        if (next >= 0) {
          const g = this.grid, plane = g.w * g.d;
          tx = (next % g.w) + 0.5 - e.x; tz = Math.floor((next % plane) / g.w) + 0.5 - e.z;
          if (def.flies) wy = clamp(Math.floor(next / plane) * CY + 1.4 - e.y, -1, 1) * 1.5;
        } else if (!e.sees) tx = tz = 0;
      }
      let go = 1;
      const shoots = def.shot && e.sees;
      if (shoots && dist < def.near) go = -0.6;
      else if (shoots && dist < def.near * 1.8) go = 0;
      const tl = Math.hypot(tx, tz) || 1;
      const strafe = shoots && go <= 0 ? e.side * 0.7 : 0;
      wx = (tx / tl * go - tz / tl * strafe) * def.speed; wz = (tz / tl * go + tx / tl * strafe) * def.speed;
      if (def.flies && e.sees) wy = clamp(p.y + 1.6 + Math.sin(this.time * 1.3 + e.id) * 0.6 - e.y, -1, 1) * 1.4;
      e.yaw = turn(e.yaw, e.sees ? Math.atan2(-dx, -dz) : Math.atan2(-tx, -tz), 5 * dt);
      // Attacks.
      const gap = Math.max(0, p.y - (e.y + e.h), e.y - (p.y + p.h));
      if (def.fuse) {
        if (dist < 2.3 && gap < 1 && e.sees) { e.fuse += dt; if (!e.lit) { e.lit = true; this.emit('fuse', { enemy: e }); } if (e.fuse > 0.55) return this.harm(e, 999, e.x, e.y, e.z); } else e.fuse = Math.max(0, e.fuse - dt);
      } else if (def.melee && dist < def.reach + p.r && gap < 0.7 && e.cool <= 0 && e.sees) {
        e.cool = def.rate; e.strike = this.time; this.hurt(def.melee, e); this.emit('bite', { enemy: e });
      } else if (def.leap && e.grounded && level && e.sees && dist > 2 && dist < 5 && e.cool <= 0) {
        e.cool = 1.6; e.vy = 5; e.vx = dx / dist * 8; e.vz = dz / dist * 8; e.air = true; this.emit('leap', { enemy: e });
      } else if (shoots && dist < def.range && e.cool <= 0) {
        if (!e.burst) e.burst = def.burst || 1;
        e.strike = this.time; this.shoot(e, def.shot, def.damage, def.burst ? 0.05 : 0.02);
        e.cool = --e.burst > 0 ? 0.16 : def.rate * (0.8 + this.random() * 0.5);
        if (!e.burst && this.random() < 0.5) e.side = -e.side;
      }
      for (const o of this.enemies) { // keep a little room between bodies
        if (o === e || o.dead) continue;
        const ox = e.x - o.x, oz = e.z - o.z, od = Math.hypot(ox, oz), min = e.r + o.r + 0.15;
        if (od < min && od > 0.01 && Math.abs(e.y - o.y) < 1.5) { wx += ox / od * 2.5; wz += oz / od * 2.5; }
      }
    }
    const grip = def.flies ? 3 : e.grounded ? 9 : 0.4;
    e.vx += (wx - e.vx) * Math.min(1, grip * dt); e.vz += (wz - e.vz) * Math.min(1, grip * dt);
    if (def.flies) e.vy += (wy - e.vy) * Math.min(1, 3 * dt); else e.vy -= GRAVITY * dt;
    this.move(e, dt);
  }

  shoot(e, kind, damage, spread, yawOff = 0) {
    const p = this.player, s = SHOTS[kind], y = e.y + e.h * (e.kind === 'wader' ? 0.86 : 0.55);
    const d = Math.hypot(p.x - e.x, p.z - e.z), lead = Math.min(0.5, d / s.speed * 0.4);
    const tx = p.x + p.vx * lead - e.x, tz = p.z + p.vz * lead - e.z, ty = p.y + 1.1 - y;
    const a = Math.atan2(tx, tz) + yawOff + (this.random() - 0.5) * 2 * spread, h = Math.hypot(tx, tz), l = Math.hypot(h, ty) || 1;
    const vx = Math.sin(a) * h / l, vy = ty / l, vz = Math.cos(a) * h / l;
    this.shots.push({ kind, x: e.x + vx * e.r, y, z: e.z + vz * e.r, vx: vx * s.speed, vy: vy * s.speed, vz: vz * s.speed, t: 0, damage });
    this.emit('shot', { enemy: e, kind });
  }

  // The Cantor circles with its shell shut, then stops, opens and sings rings of
  // shots. Below two thirds it floods the court; below a third it calls for help.
  stepCantor(e, def, dt, dx, dz, dist) {
    if (this.player.dead) return;
    if (e.state === 'idle') { if (dist < 26 || e.hp < e.max) { this.wake(e); e.t = 3; this.emit('message', { text: 'The Cantor' }); } return; }
    e.yaw = turn(e.yaw, Math.atan2(-dx, -dz), 1.8 * dt);
    const third = e.hp < e.max / 3 ? 2 : e.hp < e.max * 2 / 3 ? 1 : 0;
    if (third > e.phase) {
      e.phase = third;
      this.emit('phase', { phase: third });
      if (third === 1) { this.waters.push({ x: 6, z: 6, w: 44, d: 44, y0: 5, level: 5, target: 5.8 }); this.emit('water'); this.emit('message', { text: 'The sea is coming in. Get up on the plinths.' }); }
    }
    e.t -= dt;
    if (e.state === 'sing') {
      if (e.cool <= 0) {
        e.cool = third === 2 ? 0.5 : 0.7;
        const n = 9 + third * 2;
        e.side = -e.side;
        for (let k = 0; k < n; k++) this.shoot(e, 'hymn', def.damage, 0, (k - (n - 1) / 2) * 0.17 + e.side * 0.04);
      }
      if (e.t <= 0) { e.state = 'chase'; e.t = 5 - third; e.cool = 1; if (third && this.enemies.filter((o) => !o.dead).length < 6) this.summon(third); }
      e.vx *= 0.94; e.vz *= 0.94; e.vy = Math.sin(this.time * 2) * 0.2;
    } else {
      const a = Math.atan2(e.z - 28, e.x - 28) + 0.5, tx = 28 + Math.cos(a) * 11 - e.x, tz = 28 + Math.sin(a) * 11 - e.z, tl = Math.hypot(tx, tz) || 1;
      e.vx += (tx / tl * (3 + third) - e.vx) * dt * 2; e.vz += (tz / tl * (3 + third) - e.vz) * dt * 2;
      e.vy = clamp(7.4 + Math.sin(this.time) * 0.8 - e.y, -1, 1) * 1.5;
      if (e.cool <= 0) { e.cool = def.rate - third * 0.3; for (const k of [-1, 0, 1]) this.shoot(e, 'spore', def.damage, 0.02, k * 0.12); }
      if (e.t <= 0) { e.state = 'sing'; e.t = 4.2; e.cool = 0.8; this.emit('sing', { enemy: e }); }
    }
    this.grid.boxHits(e.x, e.y, e.z, e.r, e.h) ? (e.x += (28 - e.x) * dt, e.z += (28 - e.z) * dt) : null;
    e.x += e.vx * dt; e.y += e.vy * dt; e.z += e.vz * dt; // it drifts over pillars
  }

  summon(third) {
    for (let k = 0; k <= third; k++) {
      const a = this.random() * 6.283, x = 28.5 + Math.cos(a) * 17, z = 28.5 + Math.sin(a) * 17, kind = ['scuttler', 'drifter', 'urchin'][k];
      if (!this.blocked(x, 5.6, z, 0.5, 1.4)) { this.spawn(kind, x, 5.6, z, true); this.stats.foes++; this.emit('splash', { x, y: 6, z }); }
    }
  }

  stepShots(dt) {
    const p = this.player;
    this.shots = this.shots.filter((s) => {
      const def = SHOTS[s.kind];
      s.t += dt;
      if (def.gravity) s.vy -= def.gravity * dt;
      const v = Math.hypot(s.vx, s.vy, s.vz) || 1e-6, dx = s.vx / v, dy = s.vy / v, dz = s.vz / v, d = v * dt;
      const wall = this.cast(s.x, s.y, s.z, dx, dy, dz, d + def.r);
      if (s.mine) {
        const foe = this.foeOnRay(s.x, s.y, s.z, dx, dy, dz, d, def.r);
        if (foe || s.t > def.life) { this.blast(s.x, s.y, s.z, s.damage, s.radius); return false; }
        if (wall) {
          for (const [n, k] of [['nx', 'vx'], ['ny', 'vy'], ['nz', 'vz']]) { if (wall[n]) s[k] *= -def.bounce; else s[k] *= 0.8; }
          if (v > 2) this.emit('clank', { x: s.x, y: s.y, z: s.z });
          return true;
        }
      } else {
        const px = p.x - s.x, pz = p.z - s.z, t = clamp(px * dx + pz * dz, 0, d), cx = s.x + dx * t, cy = s.y + dy * t, cz = s.z + dz * t;
        if (!p.dead && Math.hypot(p.x - cx, p.z - cz) < p.r + def.r && cy > p.y - def.r && cy < p.y + p.h + def.r) {
          this.hurt(s.damage, { x: s.x - dx * 5, z: s.z - dz * 5 }); this.emit('fizz', { x: cx, y: cy, z: cz, kind: s.kind }); return false;
        }
        if (wall || s.t > def.life) { this.emit('fizz', { x: s.x, y: s.y, z: s.z, kind: s.kind }); return false; }
      }
      s.x += dx * d; s.y += dy * d; s.z += dz * d;
      return true;
    });
  }

  // ---- things to touch and use -------------------------------------------

  touch() {
    const p = this.player;
    for (const it of this.items) {
      if (it.taken || Math.hypot(it.x - p.x, it.z - p.z) > 1 || Math.abs(it.y + 0.5 - (p.y + 0.8)) > 1.3) continue;
      if (this.take(ITEMS[it.kind])) { it.taken = true; this.emit('pickup', { item: it, label: ITEMS[it.kind].label, big: /^[wk]-/.test(it.kind) }); }
    }
    this.level.bells.forEach((b, i) => {
      if (i !== this.lastBell && Math.hypot(b.x - p.x, b.z - p.z) < 1.8 && Math.abs(b.y - p.y) < 1.5) { this.lastBell = i; this.emit('bell', b); }
    });
    for (const s of this.secrets)
      if (!s.found && p.x > s.x && p.x < s.x + s.w && p.z > s.z && p.z < s.z + s.d && p.y + 1 > s.y && p.y < s.y + s.h) { s.found = true; this.stats.secrets++; this.emit('secret'); this.emit('message', { text: 'You found a hidden place' }); }
    const g = this.level.goal;
    if ((!g.flag || this.flags[g.flag]) && Math.hypot(g.x - p.x, g.z - p.z) < 1.2 && Math.abs(g.y - p.y) < 1.5) { this.over = 'done'; this.emit('finished'); }
  }

  take(def) {
    const p = this.player;
    if (def.hp) { const top = def.over || 100; if (p.hp >= top) return false; p.hp = Math.min(top, p.hp + def.hp); }
    else if (def.armor) { if (p.armor >= 100) return false; p.armor = Math.min(100, p.armor + def.armor); }
    else if (def.ammo) { if (p.ammo[def.ammo] >= AMMO_MAX[def.ammo]) return false; p.ammo[def.ammo] = Math.min(AMMO_MAX[def.ammo], p.ammo[def.ammo] + def.n); }
    else if (def.key) p.keys[def.key] = true;
    else if (def.weapon) {
      const w = WEAPONS[def.weapon], first = !p.owned[def.weapon];
      p.owned[def.weapon] = true;
      p.ammo[w.ammo] = Math.min(AMMO_MAX[w.ammo], p.ammo[w.ammo] + (w.mag ? w.mag * 2 : 80));
      if (first) { if (w.mag) p.mags[def.weapon] = w.mag; this.select(def.weapon); }
    }
    return true;
  }

  findUse() {
    const p = this.player, [dx, , dz] = this.aim();
    let best = null, score = 2.4;
    for (const u of this.uses) {
      if (u.done) continue;
      const x = u.x - p.x, z = u.z - p.z, d = Math.hypot(x, z);
      if (d > 2.4 || Math.abs(u.y - p.y) > 1.8 || (d > 0.7 && (x * dx + z * dz) / d < 0.3)) continue;
      if (d < score) { best = u; score = d; }
    }
    return best;
  }

  use(u) {
    if (u.kind === 'note') return this.emit('note', u);
    u.done = true; this.flags[u.id] = true;
    this.emit('used', u);
    if (['west', 'east', 'north'].includes(u.id)) {
      const left = ['west', 'east', 'north'].filter((k) => !this.flags[k]).length;
      if (!left) { this.flags.lens = true; this.emit('lens'); }
      this.emit('message', { text: left ? `The lens stirs. ${left} to go.` : 'The lens is awake. The tower door is open.' });
    } else this.emit('message', { text: u.kind === 'valve' ? 'The water is going down.' : 'A gate opens somewhere.' });
  }

  carry() {
    const { hp, armor, weapon, owned, ammo, mags } = this.player;
    return structuredClone({ hp: Math.max(hp, 60), armor, weapon, owned, ammo, mags });
  }

  // ---- saving ------------------------------------------------------------

  save() {
    const pick = ['index', 'difficulty', 'seed', 'time', 'flags', 'player', 'enemies', 'items', 'uses', 'doors', 'lifts', 'waters', 'casks', 'secrets', 'stats', 'lastBell'];
    return JSON.parse(JSON.stringify(Object.fromEntries(pick.map((k) => [k, this[k]]))));
  }

  static restore(data) {
    const sim = new Sim(data.index, { difficulty: data.difficulty });
    Object.assign(sim, structuredClone(data));
    sim.flowAt = -1;
    return sim;
  }
}
