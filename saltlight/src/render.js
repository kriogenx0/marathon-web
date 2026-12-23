// Draws a Sim with three.js: level, creatures, water, particles and the weapon.
import * as THREE from 'three';
import { bakeLight } from './light.js';
import { buildLevelMesh } from './mesh.js';
import { makeMaterials, MAX_LAMPS } from './shaders.js';
import { makeTextures } from './textures.js';
import { makeCreature, makeGun, makePickup, makeProp, makeShot } from './models.js';
import { WEAPONS } from './defs.js';

const LAMP = { warm: [1, 0.6, 0.28], sea: [0.25, 0.95, 0.85], coral: [1, 0.35, 0.28], white: [1, 0.9, 0.75] };
const HOLD = [[0.28, -0.26, -0.45], [0.17, -0.165, -0.46], [0.15, -0.165, -0.46], [0.18, -0.17, -0.5], [0.17, -0.18, -0.5]];
const MUZZLE = [0.7, 0.62, 0.68, 0.56, 0.6];
const MAX_BITS = 900;

export class View {
  constructor(canvas, { quality = 1 } = {}) {
    this.gl = new THREE.WebGLRenderer({ canvas, antialias: quality > 0.7, powerPreference: 'high-performance' });
    this.gl.outputColorSpace = THREE.LinearSRGBColorSpace; // the shaders encode colour themselves
    this.gl.autoClear = false;
    this.quality = quality;
    this.camera = new THREE.PerspectiveCamera(75, 1, 0.06, 220);
    this.camera.rotation.order = 'YXZ';
    this.handCam = new THREE.PerspectiveCamera(52, 1, 0.02, 5);
    this.mats = makeMaterials(makeTextures(Math.min(8, this.gl.capabilities.getMaxAnisotropy())));
    this.object = this.mats.object({ gloss: { value: 0.5 } });
    this.kelp = this.mats.object({ sway: { value: 1 } }, { side: THREE.DoubleSide });
    this.bits = this.makeBits();
    this.beamMat = new THREE.MeshBasicMaterial({ color: 0x8ffff0, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false });
    this.makeHands();
    this.resize();
  }

  resize() {
    const c = this.gl.domElement, w = c.clientWidth || innerWidth, h = c.clientHeight || innerHeight;
    this.gl.setPixelRatio(Math.min(devicePixelRatio || 1, 2) * this.quality);
    this.gl.setSize(w, h, false);
    for (const cam of [this.camera, this.handCam]) { cam.aspect = w / h; cam.updateProjectionMatrix(); }
  }

  makeHands() {
    this.handScene = new THREE.Scene();
    this.hand = new THREE.Group();
    this.handMat = this.mats.object({ gloss: { value: 0.9 } });
    this.guns = WEAPONS.map((_, i) => { const m = new THREE.Mesh(makeGun(i), this.handMat); m.visible = false; m.scale.setScalar(0.8); this.hand.add(m); return m; });
    this.handScene.add(this.hand);
    this.flare = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, uniforms: { power: { value: 0 }, tint: { value: new THREE.Vector3() }, turn: { value: 0 } },
      vertexShader: 'varying vec2 p; void main() { p = position.xy * 2.0; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
      fragmentShader: 'varying vec2 p; uniform float power, turn; uniform vec3 tint; void main() { float r = length(p), a = atan(p.y, p.x) + turn; float s = (0.35 + 0.65 * pow(abs(cos(a * 2.5)), 3.0)); float v = pow(max(0.0, 1.0 - r / s), 2.0) + pow(max(0.0, 1.0 - r), 4.0); gl_FragColor = vec4(mix(tint, vec3(1.0), v * 0.6), 1.0) * v * power; }',
    }));
    this.hand.add(this.flare);
    this.kick = 0; this.swing = 0; this.raise = 0; this.sway = [0, 0];
  }

  makeBits() { // one draw call for every spark, bubble and puff
    const g = new THREE.BufferGeometry(), a = { pos: new Float32Array(MAX_BITS * 3), look: new Float32Array(MAX_BITS * 4), size: new Float32Array(MAX_BITS) };
    g.setAttribute('position', new THREE.BufferAttribute(a.pos, 3)); g.setAttribute('look', new THREE.BufferAttribute(a.look, 4)); g.setAttribute('size', new THREE.BufferAttribute(a.size, 1));
    const m = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, uniforms: { scale: { value: 500 } },
      vertexShader: 'attribute vec4 look; attribute float size; varying vec4 v; uniform float scale; void main() { v = look; vec4 p = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * p; gl_PointSize = min(size * scale / -p.z, 400.0); }',
      fragmentShader: 'varying vec4 v; void main() { float r = length(gl_PointCoord - 0.5) * 2.0; float a = pow(max(0.0, 1.0 - r), 1.4); gl_FragColor = vec4(v.rgb * a, a * v.a); }', // alpha 0 adds light, 1 covers
    });
    const points = new THREE.Points(g, m);
    points.frustumCulled = false;
    return { points, ...a, live: [] };
  }

  bit(x, y, z, o) { if (this.bits.live.length < MAX_BITS) this.bits.live.push({ x, y, z, vx: 0, vy: 0, vz: 0, t: 0, life: 0.5, size: 0.1, grow: 0, c: LAMP.warm, a: 0, drag: 1, g: 0, ...o }); }
  burst(n, x, y, z, speed, o) { for (let i = 0; i < n; i++) { const u = Math.random() * 2 - 1, a = Math.random() * 6.283, r = Math.sqrt(1 - u * u), s = speed * (0.3 + Math.random() * 0.7); this.bit(x, y, z, { vx: Math.cos(a) * r * s, vy: u * s, vz: Math.sin(a) * r * s, ...o, life: o.life * (0.6 + Math.random() * 0.6) }); } }

  // ---- level setup -------------------------------------------------------

  load(sim) {
    this.sim = sim;
    if (this.scene) this.scene.traverse((o) => { if (o.userData.own) o.geometry.dispose(); });
    for (const m of [this.mats.shared.lightMap.value, this.mats.shared.fromMap.value]) m?.dispose();
    const L = sim.level, s = this.mats.shared, scene = this.scene = new THREE.Scene();
    const baked = bakeLight(L);
    s.lightMap.value = baked.light; s.fromMap.value = baked.from; s.levelSize.value.copy(baked.size);
    s.fogColour.value.setRGB(...L.look.fog); s.fogDensity.value = L.look.fogDensity;
    const walls = buildLevelMesh(L, this.mats.tiled);
    walls.traverse((o) => { o.userData.own = !!o.geometry; o.matrixAutoUpdate = false; });
    scene.add(walls, this.bits.points);
    this.sky = null;
    if (L.rooms.some((r) => r.theme === 'open') || ['The Cantor'].includes(L.name)) { this.sky = new THREE.Mesh(new THREE.SphereGeometry(150, 32, 16), this.mats.sky); this.sky.renderOrder = -1; scene.add(this.sky); }
    const put = (geo, x, y, z, mat = this.object) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); scene.add(m); return m; };
    this.casks = [];
    for (const { kind, x, y, z, ...o } of L.props) { const m = put(makeProp(kind, o), x, y, z, kind === 'kelp' ? this.kelp : this.object); if (kind === 'crate') m.rotation.y = 0; if (kind === 'cask') this.casks.push(m); if (kind === 'lens') this.lens = m; }
    for (const l of L.lights) if (l.prop !== 'none') put(makeProp(l.prop), l.x, l.y, l.z);
    this.bellMeshes = L.bells.map((b) => put(makeProp('bell'), b.x, b.y, b.z));
    this.items = sim.items.map((i) => { const m = put(makePickup(i.kind), i.x, i.y, i.z); if (i.kind.startsWith('w-')) m.scale.setScalar(1.5); return m; });
    this.uses = sim.uses.map((u) => {
      const m = put(makeProp(u.kind === 'lever' ? 'lever' : u.kind === 'valve' ? 'wheelpost' : 'note'), u.x, u.y, u.z);
      let hand = null;
      if (u.kind !== 'note') { hand = new THREE.Mesh(makeProp(u.kind === 'lever' ? 'leverarm' : 'wheel'), this.object); hand.position.y = u.kind === 'lever' ? 1.15 : 1.25; m.add(hand); }
      return { u, m, hand, v: u.done ? 1 : 0 };
    });
    this.goal = put(makeProp('goal'), L.goal.x, L.goal.y, L.goal.z);
    this.doors = sim.doors.map((d) => {
      const g = new THREE.Group(), span = d.axis === 'x' ? d.d : d.w, leaf = makeProp('doorleaf', { w: span / 2, h: d.h, lock: d.key || (d.flag ? 'flag' : '') });
      const a = new THREE.Mesh(leaf, this.object), b = new THREE.Mesh(leaf, this.object);
      b.rotation.y = Math.PI;
      g.add(a, b, new THREE.Mesh(makeProp('frame', { w: span, h: d.h, d: 1 }), this.object));
      g.position.set(d.x + d.w / 2, d.y, d.z + d.d / 2);
      if (d.axis === 'x') g.rotation.y = Math.PI / 2;
      scene.add(g);
      return { d, a, b, span };
    });
    this.lifts = sim.lifts.map((l) => ({ l, m: put(makeProp('lift', { w: l.w, d: l.d }), l.x + l.w / 2, l.y, l.z + l.d / 2) }));
    this.waters = []; this.creatures = new Map(); this.shots = new Map(); this.beams = []; this.flashes = [];
    this.shake = 0; this.eyeY = null; this.raise = 1;
  }

  // ---- events from the rules ---------------------------------------------

  flash(x, y, z, c, r, life, power = 1) { this.flashes.push({ x, y, z, c, r, life, t: 0, power }); }

  on(e) {
    const p = this.sim.player;
    if (e.type === 'fire') {
      this.kick = [0, 0.5, 1.3, 0.25, 1.4][e.weapon]; if (e.weapon === 0) this.swing = 1;
      if (e.weapon) { const [dx, dy, dz] = this.sim.aim(); this.flash(p.x + dx, p.y + p.eye + dy, p.z + dz, e.weapon === 3 ? LAMP.sea : LAMP.warm, 9, 0.09, e.weapon === 2 ? 3 : 1.8); this.flareT = 1; this.flare.material.uniforms.turn.value = Math.random() * 6; }
    } else if (e.type === 'impact') {
      this.burst(5, e.x + e.nx * 0.05, e.y + e.ny * 0.05, e.z + e.nz * 0.05, 3, { life: 0.3, size: 0.05, g: 9, c: LAMP.warm });
      this.bit(e.x + e.nx * 0.1, e.y + e.ny * 0.1, e.z + e.nz * 0.1, { life: 0.5, size: 0.25, grow: 0.7, c: [0.12, 0.13, 0.12], a: 0.5, vy: 0.4 });
    } else if (e.type === 'tracer') {
      const [ax, ay, az] = this.muzzle(e.weapon), n = 3;
      for (let i = 1; i <= n; i++) { const k = i / (n + 1); this.bit(ax + (e.x - ax) * k, ay + (e.y - ay) * k, az + (e.z - az) * k, { life: 0.07, size: 0.07, c: LAMP.warm }); }
    } else if (e.type === 'hit') this.burst(e.quiet ? 2 : 6, e.x, e.y, e.z, 2.6, { life: 0.45, size: 0.11, g: 7, c: e.enemy.kind === 'wader' ? [0.9, 0.6, 0.2] : [0.1, 0.42, 0.38], a: e.enemy.kind === 'wader' ? 0 : 0.7 });
    else if (e.type === 'kill') { this.burst(26, e.enemy.x, e.enemy.y + e.enemy.h / 2, e.enemy.z, 4, { life: 0.8, size: 0.16, g: 6, c: [0.12, 0.45, 0.42], a: 0.7 }); this.flash(e.enemy.x, e.enemy.y + 1, e.enemy.z, LAMP.sea, 6, 0.3); }
    else if (e.type === 'blast') {
      this.flash(e.x, e.y, e.z, LAMP.warm, e.radius * 3.5, 0.45, 4);
      this.burst(34, e.x, e.y, e.z, e.radius * 2.2, { life: 0.55, size: 0.7, grow: 1.2, drag: 5, c: [1, 0.5, 0.18] });
      this.burst(18, e.x, e.y, e.z, e.radius, { life: 1.3, size: 1, grow: 1.6, drag: 3, c: [0.05, 0.06, 0.06], a: 0.7, g: -1 });
      this.burst(20, e.x, e.y, e.z, e.radius * 4, { life: 0.8, size: 0.08, g: 9, c: LAMP.warm });
      this.shake = Math.max(this.shake, Math.min(1, 6 / (1 + Math.hypot(p.x - e.x, p.y - e.y, p.z - e.z))));
    } else if (e.type === 'fizz') { this.burst(8, e.x, e.y, e.z, 2, { life: 0.35, size: 0.14, c: e.kind === 'hymn' ? LAMP.sea : LAMP.coral }); this.flash(e.x, e.y, e.z, e.kind === 'hymn' ? LAMP.sea : LAMP.coral, 4, 0.15); }
    else if (e.type === 'splash') this.burst(30, e.x, e.y, e.z, 3.4, { life: 0.7, size: 0.13, g: 9, c: [0.35, 0.55, 0.52], a: 0.4 });
    else if (e.type === 'pickup') this.burst(12, e.item.x, e.item.y + 0.4, e.item.z, 1.6, { life: 0.5, size: 0.09, c: LAMP.sea });
    else if (e.type === 'beam') { this.beams.forEach((b) => this.scene.remove(b)); this.beams = this.bolt([this.muzzle(3), ...e.points]); this.beamT = 0.08; const q = e.points[0]; this.flash(...q, LAMP.sea, 6, 0.08, 1.5); this.burst(2, ...q, 2, { life: 0.25, size: 0.1, c: LAMP.sea }); }
    else if (e.type === 'select') this.raise = 1;
    else if (e.type === 'hurt') this.shake = Math.max(this.shake, Math.min(0.6, e.damage / 30));
    else if (e.type === 'cask') this.casks[e.index].visible = false;
  }

  muzzle(i) {
    const p = this.sim.player, [dx, dy, dz] = this.sim.aim(), rx = Math.cos(p.yaw), rz = -Math.sin(p.yaw);
    return [p.x + dx * MUZZLE[i] + rx * 0.17, p.y + p.eye + dy * MUZZLE[i] - 0.14, p.z + dz * MUZZLE[i] + rz * 0.17];
  }

  bolt(points) {
    const out = [];
    for (let i = 1; i < points.length; i++) {
      const a = new THREE.Vector3(...points[i - 1]), b = new THREE.Vector3(...points[i]), len = a.distanceTo(b), n = Math.max(2, Math.ceil(len * 1.6)), way = [];
      for (let k = 0; k <= n; k++) { const q = a.clone().lerp(b, k / n), j = k && k < n ? 0.13 : 0; way.push(q.add(new THREE.Vector3((Math.random() - 0.5) * j, (Math.random() - 0.5) * j, (Math.random() - 0.5) * j).multiplyScalar(2))); }
      const m = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(way), n * 2, 0.018, 4), this.beamMat);
      m.userData.own = true; this.scene.add(m); out.push(m);
    }
    return out;
  }

  // ---- one frame ---------------------------------------------------------

  frame(dt, look) {
    const sim = this.sim, p = sim.player, s = this.mats.shared, t = sim.time;
    s.time.value = t; s.underwater.value = p.under ? 1 : 0;
    const eye = p.y + p.eye;
    this.eyeY = this.eyeY === null || Math.abs(eye - this.eyeY) > 1.2 ? eye : this.eyeY + (eye - this.eyeY) * Math.min(1, dt * 18); // smooth over steps
    this.shake *= Math.exp(-dt * 5);
    const pace = p.grounded ? Math.min(1, Math.hypot(p.vx, p.vz) / 6) : 0;
    this.walk = (this.walk || 0) + pace * dt * 9.5;
    const j = () => (Math.random() - 0.5) * this.shake * 0.12, cam = this.camera;
    cam.position.set(p.x, this.eyeY + Math.sin(this.walk) * 0.035 * pace * look.bob, p.z);
    cam.rotation.set(p.pitch + j(), p.yaw + j(), (p.dead ? 0.5 : 0) + j() + (p.swim ? Math.sin(t * 0.9) * 0.012 : 0));
    if (cam.fov !== look.fov) { cam.fov = look.fov; cam.updateProjectionMatrix(); }
    s.eye.value.copy(cam.position);
    if (this.sky) this.sky.position.copy(cam.position);

    this.syncWater(); this.syncCreatures(dt, t); this.syncShots();
    this.items.forEach((m, i) => { const it = sim.items[i]; m.visible = !it.taken; if (m.visible) { m.position.y = it.y + 0.12 + Math.sin(t * 2 + i) * 0.06 + (it.kind.startsWith('w-') ? 0.4 : 0); m.rotation.y = t * 1.2 + i; } });
    for (const { d, a, b, span } of this.doors) { const k = d.open * d.open * (3 - 2 * d.open) * (span / 2 - 0.02); a.position.x = k; b.position.x = -k; }
    for (const { l, m } of this.lifts) m.position.y = l.y;
    for (const u of this.uses) if (u.hand) { u.v += ((u.u.done ? 1 : 0) - u.v) * Math.min(1, dt * 3); if (u.u.kind === 'lever') u.hand.rotation.z = 0.6 - u.v * 1.2; else u.hand.rotation.y = u.v * 9; }
    this.casks.forEach((m, i) => { m.visible = !sim.casks[i].dead; });
    this.goal.visible = !sim.level.goal.flag || !!sim.flags[sim.level.goal.flag];
    if (this.goal.visible && Math.random() < dt * 20) { const a = Math.random() * 6.28; this.bit(this.goal.position.x + Math.cos(a) * 0.7, this.goal.position.y + 0.1, this.goal.position.z + Math.sin(a) * 0.7, { vy: 1.4, life: 1.6, size: 0.08, c: LAMP.sea }); }
    // Dust in the air, or bubbles under water.
    if (Math.random() < dt * 14) { const a = Math.random() * 6.28, r = 1.5 + Math.random() * 6; this.bit(p.x + Math.cos(a) * r, eye + (Math.random() - 0.5) * 3, p.z + Math.sin(a) * r, p.under ? { vy: 0.8, life: 2, size: 0.05, c: [0.3, 0.5, 0.48] } : { vx: 0.1, vy: 0.05, life: 3, size: 0.025, c: [0.25, 0.22, 0.16] }); }
    this.stepBits(dt); this.syncLamps(dt);
    if (this.beams.length && (this.beamT -= dt) <= 0) { for (const b of this.beams) { this.scene.remove(b); b.geometry.dispose(); } this.beams = []; }

    this.gl.clear();
    this.gl.render(this.scene, cam);
    if (!p.dead && !look.bare) this.drawHand(dt, p, pace);
  }

  syncWater() {
    const list = this.sim.waters, s = this.mats.shared;
    while (this.waters.length < list.length) { const w = list[this.waters.length], m = new THREE.Mesh(new THREE.PlaneGeometry(w.w, w.d), this.mats.water); m.rotation.x = -Math.PI / 2; m.position.set(w.x + w.w / 2, w.level, w.z + w.d / 2); m.renderOrder = 2; m.userData.own = true; this.scene.add(m); this.waters.push(m); }
    this.waters.forEach((m, i) => { m.position.y = list[i].level; m.visible = list[i].level > list[i].y0 + 0.02; });
    for (let i = 0; i < 4; i++) { const w = list[i]; if (w) { s.pools.value[i].set(w.x, w.z, w.w, w.d); s.poolTops.value[i].set(w.y0 - 0.6, w.level); } else s.poolTops.value[i].set(0, -99); }
  }

  syncCreatures(dt, t) {
    const p = this.sim.player;
    for (const e of this.sim.enemies) {
      let c = this.creatures.get(e.id);
      if (!c) {
        if (e.dead && e.t > 1) continue;
        const material = this.mats.object({ gloss: { value: 0.6 } });
        c = { material, ...makeCreature(e.kind, material), yaw: e.yaw };
        this.scene.add(c.root); this.creatures.set(e.id, c);
      }
      if (e.dead) { // fold up and sink away
        const k = Math.min(1, e.t / 0.9);
        if (k >= 1) { this.scene.remove(c.root); c.material.dispose(); this.creatures.delete(e.id); continue; }
        c.root.scale.set(1 + k * 0.4, 1 - k * 0.9, 1 + k * 0.4); c.root.rotation.z = k * 0.6; c.material.uniforms.flash.value = Math.max(0, 0.5 - k); continue;
      }
      c.root.position.set(e.x, e.y, e.z); c.root.rotation.y = e.yaw;
      e.now = t; e.pitch = Math.atan2(p.y + 1.2 - e.y - e.h * 0.8, Math.hypot(p.x - e.x, p.z - e.z)) * (e.state === 'idle' ? 0 : 1);
      c.pose(e, t + e.id * 1.7, Math.min(1, Math.hypot(e.vx, e.vz) / 2.5), dt);
      c.material.uniforms.flash.value = e.hurt > 0 ? 0.55 : e.fuse > 0 ? Math.abs(Math.sin(t * 30)) * 0.6 : 0;
    }
  }

  syncShots() {
    const live = new Set(this.sim.shots);
    for (const s of live) {
      let m = this.shots.get(s);
      if (!m) { m = new THREE.Mesh(makeShot(s.kind), this.object); this.scene.add(m); this.shots.set(s, m); }
      m.position.set(s.x, s.y, s.z);
      if (s.kind === 'needle') m.lookAt(s.x - s.vx, s.y - s.vy, s.z - s.vz); else m.rotation.set(s.t * 5, s.t * 7, 0);
      if (Math.random() < 0.4) this.bit(s.x, s.y, s.z, { life: 0.35, size: 0.16, c: s.kind === 'hymn' ? [0.12, 0.4, 0.38] : [0.45, 0.17, 0.1] });
    }
    for (const [s, m] of this.shots) if (!live.has(s)) { this.scene.remove(m); this.shots.delete(s); }
  }

  syncLamps(dt) {
    const s = this.mats.shared, p = this.sim.player, near = (o) => Math.hypot(o.x - p.x, o.y - p.y, o.z - p.z);
    this.flashes = this.flashes.filter((f) => (f.t += dt) < f.life);
    const all = this.flashes.map((f) => ({ x: f.x, y: f.y, z: f.z, r: f.r, c: f.c, k: f.power * (1 - f.t / f.life), rank: near(f) - 20 }));
    for (const q of this.sim.shots) all.push({ x: q.x, y: q.y, z: q.z, r: 4, c: q.kind === 'hymn' ? LAMP.sea : LAMP.coral, k: 0.9, rank: near(q) });
    for (const e of this.sim.enemies) if (!e.dead && near(e) < 24) all.push({ x: e.x, y: e.y + e.h * 0.7, z: e.z, r: e.kind === 'cantor' ? 14 : 3.6, c: e.kind === 'wader' || e.kind === 'urchin' ? LAMP.coral : e.kind === 'cantor' ? LAMP.sea : LAMP.warm, k: 0.8, rank: near(e) + (e.kind === 'cantor' ? -30 : 4) });
    all.push({ x: p.x, y: p.y + 1.6, z: p.z, r: 9, c: LAMP.white, k: 0.34, rank: -50 }); // the player's own small lamp
    all.sort((a, b) => a.rank - b.rank);
    for (let i = 0; i < MAX_LAMPS; i++) { const l = all[i]; if (l) { s.lamps.value[i].set(l.x, l.y, l.z, l.r); s.lampColours.value[i].set(...l.c).multiplyScalar(l.k); } else s.lamps.value[i].set(0, 0, 0, 0); }
  }

  stepBits(dt) {
    const b = this.bits, g = b.points.geometry;
    b.live = b.live.filter((q) => (q.t += dt) < q.life);
    b.live.forEach((q, i) => {
      const drag = Math.exp(-q.drag * dt), k = 1 - q.t / q.life;
      q.vx *= drag; q.vy = q.vy * drag - q.g * dt; q.vz *= drag; q.x += q.vx * dt; q.y += q.vy * dt; q.z += q.vz * dt;
      b.pos.set([q.x, q.y, q.z], i * 3); b.look.set([q.c[0] * k, q.c[1] * k, q.c[2] * k, q.a * k], i * 4); b.size[i] = q.size + q.grow * q.t;
    });
    g.setDrawRange(0, b.live.length);
    for (const n of ['position', 'look', 'size']) g.attributes[n].needsUpdate = true;
    b.points.material.uniforms.scale.value = this.gl.domElement.height / (2 * Math.tan(this.camera.fov * Math.PI / 360));
  }

  drawHand(dt, p, pace) {
    const i = p.weapon, w = WEAPONS[i], h = this.hand, ease = Math.min(1, dt * 12);
    this.guns.forEach((g, k) => { g.visible = k === i; });
    this.kick += (0 - this.kick) * ease; this.swing = Math.max(0, this.swing - dt / 0.36); this.raise = Math.max(0, this.raise - dt * 4);
    const turn = p.yaw - (this.lastYaw ?? p.yaw), tilt = p.pitch - (this.lastPitch ?? p.pitch);
    this.lastYaw = p.yaw; this.lastPitch = p.pitch;
    this.sway[0] += (Math.max(-0.06, Math.min(0.06, turn * 0.5)) - this.sway[0]) * ease; this.sway[1] += (Math.max(-0.05, Math.min(0.05, tilt * 0.5)) - this.sway[1]) * ease;
    const reload = p.reload > 0 ? Math.sin(Math.min(1, p.reload / w.reload) * Math.PI) : 0, sw = Math.sin((1 - this.swing) * Math.PI) * (this.swing > 0 ? 1 : 0), narrow = Math.min(1, this.handCam.aspect);
    h.position.set(HOLD[i][0] * narrow + this.sway[0] + Math.sin(this.walk * 0.5) * 0.012 * pace - sw * 0.25, HOLD[i][1] - Math.abs(Math.cos(this.walk * 0.5)) * 0.014 * pace - this.raise * 0.3 - reload * 0.2 - this.sway[1] + sw * 0.1, HOLD[i][2] + this.kick * 0.07 - sw * 0.25);
    h.rotation.set(this.kick * 0.09 - reload * 0.7 - sw * 0.9, this.sway[0] * 1.5 + 0.03 + sw * 0.5, reload * 0.5 + sw * 0.3);
    this.flareT = Math.max(0, (this.flareT || 0) - dt * 14);
    this.flare.position.set(0, 0.024, -MUZZLE[i] * 0.8); this.flare.scale.setScalar([0, 0.3, 0.6, 0.25, 0.4][i]);
    this.flare.material.uniforms.power.value = this.flareT; this.flare.material.uniforms.tint.value.set(...(i === 3 ? LAMP.sea : LAMP.warm));
    // The weapon has its own camera, but takes its light from where the player stands.
    this.handMat.uniforms.lit.value.copy(this.camera.matrixWorld);
    this.gl.clearDepth();
    this.gl.render(this.handScene, this.handCam);
  }
}
