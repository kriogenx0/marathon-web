// Original creatures, weapons, pickups and furniture, all built from the shapes
// kit. Creatures face -z. Each creature returns its meshes and a pose function.
import * as THREE from 'three';
import { Shape } from './shapes.js';

const C = {
  shell: 0xb8553f, shellDark: 0x6e2f2b, bone: 0xd9cfb0, slime: 0x3f8f86, glow: 0xffa24a, sea: 0x63e6d0, brass: 0xc79a4b, brassDark: 0x7a5a2a,
  iron: 0x39444a, ironDark: 0x1d2528, copper: 0x5d9c88, rust: 0x8a4a2f, ink: 0x1a1524, violet: 0x5b3f78, wood: 0x6b4527, glass: 0x9fd8cc, coral: 0xe0604f, salt: 0xd8d6c6,
};
const TAU = Math.PI * 2, cache = new Map();
const once = (key, make) => { if (!cache.has(key)) cache.set(key, make()); return cache.get(key); };
const shape = (key, build) => once(key, () => { const s = new Shape(); build(s); return s.geometry(); });

function rig(material) {
  const root = new THREE.Group();
  const part = (key, build, parent = root, at = [0, 0, 0]) => { const m = new THREE.Mesh(shape(key, build), material); m.position.set(...at); parent.add(m); return m; };
  return { root, part };
}

const makers = {
  // A crab-like lamp-stealer: a lit pot carried on six quick legs.
  scuttler(material) {
    const { root, part } = rig(material), body = part('scut-body', (s) => {
      s.spin([[0, 0.05], [0.34, 0.1], [0.44, 0.22], [0.36, 0.36], [0.2, 0.44]], C.shell, { scale: [1, 1, 1.15] });
      s.spin([[0.2, 0.42], [0.25, 0.5], [0.27, 0.62], [0.18, 0.74], [0.08, 0.78], [0, 0.78]], C.brass, { at: [0, 0, 0.1] });
      for (let i = 0; i < 5; i++) { const a = i / 5 * TAU; s.box(0.05, 0.17, 0.05, C.glow, { at: [Math.sin(a) * 0.255, 0.58, 0.1 + Math.cos(a) * 0.255], rot: [0, a, 0], glow: 1 }); }
      for (let i = -2; i <= 2; i++) s.tube(0.05, 0, 0.16, C.bone, { at: [i * 0.13, 0.36, 0.42 - Math.abs(i) * 0.04], rot: [0.9, 0, -i * 0.2], seg: 6 });
      for (const x of [-0.13, 0.13]) { s.path([[x, 0.3, -0.42], [x * 1.3, 0.42, -0.52], [x * 1.4, 0.5, -0.54]], 0.025, C.shellDark, { steps: 5, seg: 5 }); s.ball(0.055, C.sea, { at: [x * 1.4, 0.52, -0.55], glow: 0.9, seg: 8, rings: 6 }); }
      s.box(0.3, 0.05, 0.1, C.shellDark, { at: [0, 0.17, -0.48] });
    }, root, [0, 0.12, 0]);
    const legs = [], claws = [];
    for (const side of [-1, 1]) {
      for (let i = 0; i < 3; i++) legs.push(part(`scut-leg${side}`, (s) => {
        s.path([[0, 0, 0], [side * 0.26, 0.22, 0], [side * 0.46, 0.1, 0], [side * 0.56, -0.28, 0]], 0.042, C.shellDark, { steps: 9, seg: 6 }).ball(0.06, C.shell, { at: [side * 0.27, 0.21, 0], seg: 8, rings: 6 });
      }, body, [side * 0.34, 0.16, -0.18 + i * 0.22]));
      claws.push(part(`scut-claw${side}`, (s) => {
        s.path([[0, 0, 0], [side * 0.14, 0.04, -0.18], [side * 0.05, 0.03, -0.36]], 0.05, C.shellDark, { steps: 6, seg: 6 });
        s.ball(0.12, C.shell, { at: [side * 0.03, 0.03, -0.42], scale: [0.8, 0.6, 1.2] });
        for (const y of [0.05, -0.05]) s.tube(0.055, 0.004, 0.26, C.bone, { at: [0, 0.03 + y, -0.62], rot: [-1.57 - y * 3, 0, 0], seg: 7 });
      }, body, [side * 0.3, 0.18, -0.34]));
    }
    return { root, pose(e, t, pace) {
      legs.forEach((l, i) => { const a = t * 17 + i * 2.1; l.rotation.set(0, (i % 3 - 1) * 0.35 + Math.sin(a) * 0.32 * pace, Math.max(0, Math.cos(a)) * 0.3 * pace * (i < 3 ? -1 : 1)); });
      const s = Math.max(0, 1 - (e.now - (e.strike ?? -9)) * 4);
      claws.forEach((c, i) => { c.rotation.set(s * -0.7 + Math.sin(t * 2 + i) * 0.08, (i ? 1 : -1) * (0.25 - s * 0.5), 0); });
      body.position.y = 0.12 + Math.sin(t * 17) * 0.02 * pace; body.rotation.x = e.grounded ? 0 : 0.35;
    } };
  },
  // A drifting bell with a swallowed lantern and trailing arms.
  drifter(material) {
    const { root, part } = rig(material), bell = part('drift-bell', (s) => {
      s.spin([[0.3, 0.6], [0.46, 0.68], [0.5, 0.85], [0.42, 1.08], [0.22, 1.24], [0, 1.28]], C.violet, { seg: 22 });
      s.spin([[0.3, 0.6], [0.2, 0.72], [0, 0.76]], C.ink, { seg: 22 });
      for (let i = 0; i < 9; i++) { const a = i / 9 * TAU; s.path([[Math.sin(a) * 0.47, 0.7, Math.cos(a) * 0.47], [Math.sin(a) * 0.45, 1.04, Math.cos(a) * 0.45], [Math.sin(a) * 0.12, 1.29, Math.cos(a) * 0.12]], 0.022, C.sea, { glow: 0.55, steps: 6, seg: 5 }); s.ball(0.045, C.coral, { at: [Math.sin(a + 0.35) * 0.49, 0.7, Math.cos(a + 0.35) * 0.49], glow: 0.5, seg: 6, rings: 5 }); }
      s.ball(0.15, C.glow, { at: [0, 0.6, 0], glow: 1 }).ring(0.17, 0.02, C.brass, { at: [0, 0.6, 0], rot: [1.57, 0, 0] }).ring(0.17, 0.02, C.brass, { at: [0, 0.6, 0] });
    });
    const arms = [];
    for (let i = 0; i < 7; i++) { const a = i / 7 * TAU, arm = part(`drift-arm${i % 2}`, (s) => s.path([[0, 0, 0], [0.05, -0.25, 0.03], [-0.04, -0.5, 0], [0.03, -0.8 - (i % 2) * 0.25, 0.05]], 0.028, i % 2 ? C.violet : C.slime, { steps: 10, seg: 5, glow: i % 2 ? 0 : 0.15 }), root, [Math.sin(a) * 0.24, 0.62, Math.cos(a) * 0.24]); arms.push(arm); }
    return { root, pose(e, t) {
      const p = Math.sin(t * 2.6), k = Math.max(0, 1 - (e.now - (e.strike ?? -9)) * 3);
      bell.scale.set(1 + p * 0.06 + k * 0.2, 1 - p * 0.07 - k * 0.12, 1 + p * 0.06 + k * 0.2);
      arms.forEach((a, i) => { a.rotation.set(Math.sin(t * 1.7 + i) * 0.25 + e.pitch * 0.4, 0, Math.cos(t * 1.4 + i * 2) * 0.25); });
    } };
  },
  // A spiny ball with a hot core; it rolls at you and bursts.
  urchin(material) {
    const { root, part } = rig(material), ball = part('urchin', (s) => {
      s.ball(0.3, C.ink).ball(0.305, C.coral, { glow: 0.5, scale: [1, 0.25, 1] }).ball(0.305, C.coral, { glow: 0.5, scale: [0.25, 1, 1] });
      for (let i = 0; i < 46; i++) { const y = 1 - (i + 0.5) / 23, r = Math.sqrt(1 - y * y), a = i * 2.39996, d = new THREE.Vector3(Math.cos(a) * r, y, Math.sin(a) * r), q = new THREE.Euler().setFromQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d)); s.tube(0.035, 0.003, 0.26, i % 3 ? C.violet : C.bone, { at: d.multiplyScalar(0.39).toArray(), rot: [q.x, q.y, q.z], seg: 5 }); }
    }, root, [0, 0.45, 0]);
    return { root, pose(e, t, pace, dt) { ball.rotation.x -= Math.hypot(e.vx, e.vz) * dt * 2.4; const f = e.fuse || 0; ball.scale.setScalar(1 + f * 0.7 + (f ? Math.sin(t * 60) * 0.06 : 0)); } };
  },
  // A tall clockwork wading bird that spits needles.
  wader(material) {
    const { root, part } = rig(material), body = part('wade-body', (s) => {
      s.ball(0.4, C.copper, { at: [0, 0, 0.05], scale: [0.8, 0.75, 1.25] });
      for (let i = 0; i < 4; i++) s.ring(0.33 - Math.abs(i - 1.5) * 0.045, 0.022, C.brass, { at: [0, 0, -0.25 + i * 0.2], scale: [0.98, 0.93, 1] });
      for (const x of [-1, 1]) for (let i = 0; i < 4; i++) s.box(0.03, 0.3 - i * 0.03, 0.5, i % 2 ? C.iron : C.copper, { at: [x * (0.33 + i * 0.012), 0.06 - i * 0.05, 0.2 + i * 0.1], rot: [0.35 + i * 0.08, x * 0.12, x * 0.2] });
      s.tube(0.1, 0.02, 0.5, C.iron, { at: [0, 0.06, 0.65], rot: [1.75, 0, 0] }).ball(0.12, C.glow, { at: [0, -0.02, -0.36], glow: 0.9 }).ring(0.13, 0.03, C.brassDark, { at: [0, -0.02, -0.4] });
    }, root, [0, 1.32, 0]);
    const neck = part('wade-neck', (s) => {
      s.path([[0, 0, 0], [0, 0.22, -0.16], [0, 0.42, 0.02], [0, 0.66, -0.06]], 0.06, C.iron, { steps: 14 });
      for (let i = 1; i < 6; i++) s.ring(0.075, 0.016, C.brass, { at: [0, 0.1 * i + 0.04, [-0.11, -0.12, -0.02, 0.02, 0][i - 1]], rot: [1.57, 0, 0], seg: 10, sides: 5 });
    }, body, [0, 0.14, -0.32]);
    const head = part('wade-head', (s) => {
      s.ball(0.16, C.copper, { scale: [0.8, 0.85, 1.15] }).tube(0.075, 0.012, 0.62, C.bone, { at: [0, -0.03, -0.44], rot: [-1.53, 0, 0], seg: 8 }).tube(0.05, 0.01, 0.5, C.rust, { at: [0, -0.09, -0.38], rot: [-1.6, 0, 0], seg: 8 });
      for (const x of [-1, 1]) s.ring(0.055, 0.02, C.brass, { at: [x * 0.115, 0.03, -0.06], rot: [0, 1.57, 0], seg: 12, sides: 6 }).ball(0.045, C.coral, { at: [x * 0.12, 0.03, -0.06], glow: 1, seg: 8, rings: 6 });
      for (let i = 0; i < 3; i++) s.tube(0.025, 0.004, 0.32, C.coral, { at: [0, 0.13 + i * 0.02, 0.12 + i * 0.06], rot: [0.9 + i * 0.25, 0, 0], seg: 5 });
    }, neck, [0, 0.7, -0.08]);
    const legs = [-1, 1].map((x) => {
      const hip = part('wade-thigh', (s) => s.tube(0.05, 0.075, 0.62, C.iron, { at: [0, -0.3, 0] }).ball(0.085, C.brass), root, [x * 0.2, 1.2, 0.05]);
      const shin = part('wade-shin', (s) => { s.tube(0.03, 0.045, 0.6, C.copper, { at: [0, -0.3, 0] }).ball(0.065, C.brass); for (let i = -1; i <= 1; i++) s.tube(0.03, 0.006, 0.3, C.ironDark, { at: [i * 0.09, -0.58, -0.12], rot: [-1.5, 0, -i * 0.6], seg: 6 }); }, hip, [0, -0.6, 0]);
      return { hip, shin };
    });
    return { root, pose(e, t, pace) {
      const w = t * 6;
      legs.forEach((l, i) => { const a = w + i * Math.PI; l.hip.rotation.x = -0.35 + Math.sin(a) * 0.55 * pace; l.shin.rotation.x = 0.7 + Math.max(0, Math.cos(a)) * 0.7 * pace; });
      body.position.y = 1.3 + Math.abs(Math.sin(w)) * 0.05 * pace; body.rotation.z = Math.sin(w) * 0.05 * pace;
      const k = Math.max(0, 1 - (e.now - (e.strike ?? -9)) * 6);
      neck.rotation.x = Math.sin(t * 1.3) * 0.08 - k * 0.35; head.rotation.x = -neck.rotation.x + (e.pitch || 0) + k * 0.15;
    } };
  },
  // The Cantor: a great chambered shell that opens like a horn when it sings.
  cantor(material) {
    const { root, part } = rig(material);
    const shell = part('cantor-shell', (s) => {
      for (let i = 0; i < 44; i++) {
        const a = i * 0.24, r = 1.75 * Math.exp(-i * 0.052), k = r * 0.62;
        s.ball(k, i % 4 < 2 ? C.salt : C.shell, { at: [0, 0.35 + Math.sin(a + 3.6) * r, 0.75 + Math.cos(a + 3.6) * r * 0.95], scale: [1.05 * (1 - i * 0.004), 1, 0.62], rot: [-a - 3.6, 0, 0], seg: 16, rings: 10 });
        if (i % 4 === 0) s.ring(k * 1.02, 0.05 * (1 - i / 60), C.brass, { at: [0, 0.35 + Math.sin(a + 3.6) * r, 0.75 + Math.cos(a + 3.6) * r * 0.95], rot: [-a - 3.6, 0, 0], scale: [1.05, 1, 1], seg: 22 });
      }
    }, root, [0, 2.2, 0]);
    const heart = part('cantor-heart', (s) => { s.ball(0.62, C.coral, { glow: 0.8, scale: [1, 1, 0.7] }); for (let i = 0; i < 3; i++) s.ring(0.75 + i * 0.12, 0.07, i % 2 ? C.violet : C.coral, { at: [0, 0, 0.12 * i], glow: 0.15 }); }, root, [0, 1.6, -1.55]);
    const lids = [0, 1, 2, 3, 4, 5].map((i) => {
      const pivot = new THREE.Group(); pivot.position.set(0, 1.6, -1.5); pivot.rotation.z = i / 6 * TAU; root.add(pivot);
      return part('cantor-lid', (s) => s.dome(0.62, C.salt, { at: [0, -0.45, 0], rot: [-1.57, 0, 0], scale: [0.78, 0.45, 1.15], arc: 1.5 }).path([[0, 0, -0.05], [0, -0.45, -0.3], [0, -1.05, -0.08]], 0.05, C.brass, { steps: 8 }), pivot, [0, 1.0, 0]);
    });
    const arms = [];
    for (let i = 0; i < 9; i++) {
      const a = i / 9 * TAU, chain = [];
      let parent = root, at = [Math.sin(a) * 0.95, 1.55 + Math.cos(a) * 0.95, -1.3];
      for (let k = 0; k < 5; k++) { const r = 0.15 - k * 0.025, m = part(`cantor-arm${k}`, (s) => { s.tube(r, r * 0.8, 0.5, k % 2 ? C.violet : C.slime, { at: [0, 0, -0.25], rot: [-1.57, 0, 0], seg: 9 }).ball(r, C.violet, { seg: 9, rings: 7 }); for (let q = 0; q < 2; q++) s.ball(0.035, C.sea, { at: [0, -r, -0.15 - q * 0.2], glow: 0.7, seg: 6, rings: 5 }); }, parent, at); chain.push(m); parent = m; at = [0, 0, -0.48]; }
      arms.push({ a, chain });
    }
    return { root, pose(e, t, pace, dt) {
      const want = e.state === 'sing' ? 1 : 0; this.open = (this.open || 0) + (want - (this.open || 0)) * Math.min(1, dt * 5);
      const o = this.open;
      lids.forEach((l) => { l.rotation.x = o * 1.75; });
      heart.scale.setScalar(0.85 + o * (0.25 + Math.sin(t * 22) * 0.06));
      shell.rotation.z = Math.sin(t * 0.8) * 0.06; shell.rotation.x = -o * 0.12;
      arms.forEach(({ a, chain }, i) => chain.forEach((m, k) => m.rotation.set((k ? 0.12 : Math.cos(a) * (0.5 + o * 0.7)) + Math.sin(t * 1.9 + i + k * 0.7) * 0.2, (k ? 0 : -Math.sin(a) * (0.5 + o * 0.7)) + Math.cos(t * 1.6 + i * 2 + k * 0.7) * 0.2, 0)));
    } };
  },
};
export const makeCreature = (kind, material) => makers[kind](material);

// ---- weapons in hand: muzzle towards -z ------------------------------------
const GUNS = [
  (s) => { s.tube(0.022, 0.026, 0.95, C.wood, { at: [0, 0.05, -0.2], rot: [-1.2, 0, 0.12] }); for (const k of [0, 1, 2]) s.ring(0.03, 0.008, C.brass, { at: [-0.015 + k * -0.012, 0.1 + k * 0.05, -0.33 - k * 0.12], rot: [0.37, 0, 0], seg: 10 }); s.path([[-0.055, 0.22, -0.62], [-0.06, 0.27, -0.78], [-0.02, 0.2, -0.9], [0.06, 0.1, -0.84], [0.07, 0.09, -0.74]], 0.018, C.iron, { steps: 18 }).tube(0.02, 0.001, 0.14, C.salt, { at: [0.07, 0.095, -0.69], rot: [1.45, 0, 0], seg: 6 }); },
  (s) => {
    // a boiler-like body, so it reads as a machine from behind as well as from the side
    s.spin([[0, -0.02], [0.045, 0], [0.062, 0.03], [0.066, 0.1], [0.066, 0.24], [0.055, 0.29], [0.036, 0.31], [0, 0.31]], C.copper, { at: [0, 0.02, 0.08], rot: [-1.57, 0, 0], seg: 20 }).tube(0.026, 0.021, 0.34, C.iron, { at: [0, 0.03, -0.4], rot: [-1.57, 0, 0] });
    for (const z of [0.03, -0.05, -0.16]) s.ring(0.067, 0.008, C.brass, { at: [0, 0.02, z], seg: 24, sides: 6 });
    for (let i = 0; i < 6; i++) s.ring(0.03 + (i % 2) * 0.006, 0.006, C.brass, { at: [0, 0.03, -0.27 - i * 0.045], seg: 14, sides: 6 });
    s.ring(0.03, 0.01, C.brassDark, { at: [0, 0.03, -0.56], seg: 16 }).ball(0.03, C.brass, { at: [0, 0.02, 0.095], seg: 12 });
    for (let i = 0; i < 8; i++) s.ball(0.007, C.salt, { at: [Math.cos(i * 0.785) * 0.05, 0.02 + Math.sin(i * 0.785) * 0.05, 0.075], seg: 6, rings: 4 });
    s.tube(0.026, 0.026, 0.03, C.brass, { at: [-0.03, 0.095, -0.03], seg: 16 }).tube(0.021, 0.021, 0.032, C.salt, { at: [-0.03, 0.097, -0.03], glow: 0.35, seg: 16 }).box(0.003, 0.034, 0.018, C.coral, { at: [-0.028, 0.098, -0.034], rot: [0, 0.6, 0] }); // pressure gauge
    s.path([[0.06, 0.03, 0.02], [0.095, 0.07, -0.05], [0.09, 0.06, -0.2], [0.025, 0.045, -0.3]], 0.009, C.brass, { steps: 14 });
    s.tube(0.05, 0.05, 0.12, C.brassDark, { at: [0, -0.075, -0.1], rot: [0, 0, 1.57], seg: 18 }); for (const x of [-0.062, 0.062]) { s.ring(0.045, 0.008, C.brass, { at: [x, -0.075, -0.1], rot: [0, 1.57, 0], seg: 18 }); for (let i = 0; i < 6; i++) s.ball(0.009, C.salt, { at: [x, -0.075 + Math.sin(i * 1.047) * 0.028, -0.1 + Math.cos(i * 1.047) * 0.028], seg: 6, rings: 4 }); }
    s.box(0.042, 0.17, 0.06, C.wood, { at: [0, -0.11, 0.05], rot: [0.35, 0, 0] }).box(0.012, 0.04, 0.012, C.salt, { at: [0, 0.075, -0.55] });
  },
  (s) => {
    for (const x of [-0.05, 0.05]) { s.spin([[0.024, 0], [0.028, 0.3], [0.04, 0.42], [0.078, 0.53], [0.074, 0.53], [0.03, 0.4], [0.0, 0.3]], C.brass, { at: [x, 0.03, -0.12], rot: [-1.57, 0, 0] }); for (const z of [-0.2, -0.3, -0.4]) s.ring(0.03, 0.006, C.brassDark, { at: [x, 0.03, z], seg: 14, sides: 6 }); }
    s.spin([[0, 0], [0.05, 0.01], [0.075, 0.05], [0.08, 0.16], [0.06, 0.22], [0, 0.23]], C.iron, { at: [0, 0.02, 0.08], rot: [-1.57, 0, 0], scale: [1.15, 1, 0.8], seg: 20 }).ring(0.08, 0.008, C.brass, { at: [0, 0.02, 0.02], scale: [1.15, 0.8, 1], seg: 24 }).ring(0.08, 0.008, C.brass, { at: [0, 0.02, -0.07], scale: [1.15, 0.8, 1], seg: 24 });
    for (const x of [-0.03, 0.03]) s.path([[x, 0.07, 0.03], [x, 0.115, 0.05], [x * 1.3, 0.12, 0.085]], 0.008, C.salt, { steps: 6, seg: 6 }); // hammers
    s.tube(0.035, 0.028, 0.2, C.wood, { at: [0, -0.025, -0.28], rot: [-1.57, 0, 0], scale: [1.4, 1, 1] }).path([[0, -0.01, 0.06], [0, -0.05, 0.13], [0, -0.14, 0.18]], 0.032, C.wood, { steps: 10, seg: 9 });
    s.path([[-0.08, 0.04, 0.02], [-0.12, 0.1, -0.08], [-0.08, 0.06, -0.2]], 0.009, C.copper, { steps: 10, seg: 6 });
  },
  (s) => {
    s.tube(0.09, 0.09, 0.2, C.glass, { at: [0, 0.0, -0.1], rot: [-1.57, 0, 0], glow: 0.25, seg: 16 }).tube(0.03, 0.03, 0.22, C.sea, { at: [0, 0, -0.1], rot: [-1.57, 0, 0], glow: 1 });
    for (const z of [0.01, -0.21]) s.tube(0.105, 0.105, 0.04, C.brass, { at: [0, 0, z], rot: [-1.57, 0, 0], seg: 24 }).ring(0.1, 0.012, C.brassDark, { at: [0, 0, z + 0.02], seg: 24 });
    s.dome(0.075, C.copper, { at: [0, 0, 0.03], rot: [1.57, 0, 0], scale: [1, 0.5, 1] }).ball(0.02, C.sea, { at: [0, 0, 0.07], glow: 1, seg: 10 }); for (let i = 0; i < 6; i++) s.ball(0.008, C.salt, { at: [Math.cos(i * 1.047) * 0.088, Math.sin(i * 1.047) * 0.088, 0.036], seg: 6, rings: 4 });
    for (let i = 0; i < 6; i++) { const a = i / 6 * TAU; s.tube(0.009, 0.009, 0.22, C.brassDark, { at: [Math.cos(a) * 0.098, Math.sin(a) * 0.098, -0.1], rot: [-1.57, 0, 0], seg: 5 }); }
    for (let i = 0; i < 3; i++) { const a = i / 3 * TAU + 0.52; s.path([[Math.cos(a) * 0.08, Math.sin(a) * 0.08, -0.22], [Math.cos(a) * 0.1, Math.sin(a) * 0.1, -0.38], [Math.cos(a) * 0.03, Math.sin(a) * 0.03, -0.52]], 0.013, C.copper, { steps: 9, seg: 6 }); }
    s.ball(0.032, C.sea, { at: [0, 0, -0.52], glow: 1 }).box(0.055, 0.18, 0.08, C.wood, { at: [0, -0.16, 0.0], rot: [0.3, 0, 0] }).path([[0, -0.08, 0.06], [0.1, -0.16, 0.16], [0.12, -0.4, 0.3]], 0.02, C.ironDark, { steps: 10 });
  },
  (s) => {
    s.spin([[0.055, 0], [0.075, 0.08], [0.085, 0.3], [0.1, 0.38], [0.15, 0.48], [0.14, 0.48], [0.08, 0.36], [0, 0.3]], C.copper, { at: [0, 0.02, -0.08], rot: [-1.57, 0, 0], seg: 22 });
    for (const z of [0.1, 0.24, 0.36]) s.ring(0.092 + (z > 0.3 ? 0.012 : 0), 0.012, C.brass, { at: [0, 0.02, -0.08 - z] });
    s.tube(0.08, 0.08, 0.14, C.iron, { at: [0, 0.02, 0.01], rot: [-1.57, 0, 0], seg: 22 }).dome(0.08, C.brass, { at: [0, 0.02, 0.08], rot: [1.57, 0, 0], scale: [1, 0.45, 1] }).ring(0.03, 0.007, C.brassDark, { at: [0, 0.02, 0.118], seg: 14 }).box(0.06, 0.2, 0.08, C.wood, { at: [0, -0.15, 0.04], rot: [0.3, 0, 0] }).box(0.05, 0.05, 0.2, C.wood, { at: [0, -0.1, -0.28] });
    for (let i = 0; i < 3; i++) s.ball(0.035, C.coral, { at: [0.105, 0.05 - i * 0.055, 0.02], glow: 0.3, seg: 8, rings: 6 });
  },
];
export const makeGun = (i) => shape(`gun${i}`, GUNS[i]);

// ---- pickups ---------------------------------------------------------------
const PICKUPS = {
  tonic: (s) => s.spin([[0, 0], [0.13, 0], [0.14, 0.05], [0.14, 0.22], [0.05, 0.31], [0.05, 0.4], [0.065, 0.41], [0, 0.42]], C.coral, { glow: 0.35 }).tube(0.045, 0.04, 0.06, C.wood, { at: [0, 0.44, 0] }).tube(0.143, 0.143, 0.1, C.salt, { at: [0, 0.13, 0] }),
  flask: (s) => { s.ball(0.2, C.glow, { at: [0, 0.22, 0], glow: 0.8 }).tube(0.06, 0.05, 0.16, C.brass, { at: [0, 0.46, 0] }).ring(0.2, 0.018, C.brass, { at: [0, 0.22, 0] }).ring(0.2, 0.018, C.brass, { at: [0, 0.22, 0], rot: [0, 1.57, 0] }).tube(0.12, 0.1, 0.04, C.brass, { at: [0, 0.02, 0] }); },
  plate: (s) => { for (let i = 0; i < 4; i++) s.dome(0.3 - i * 0.045, i % 2 ? C.salt : C.copper, { at: [0, 0.12 + i * 0.09, 0.02 * i], rot: [0.2, 0, 0], scale: [1, 0.55, 0.8] }); },
  rivets: (s) => { s.box(0.36, 0.18, 0.24, C.copper, { at: [0, 0.09, 0] }).box(0.38, 0.03, 0.26, C.brass, { at: [0, 0.17, 0] }); for (let i = 0; i < 8; i++) s.tube(0.022, 0.022, 0.1, C.salt, { at: [-0.13 + (i % 4) * 0.086, 0.22, i < 4 ? -0.05 : 0.05], seg: 7 }).ball(0.032, C.brass, { at: [-0.13 + (i % 4) * 0.086, 0.27, i < 4 ? -0.05 : 0.05], seg: 7, rings: 5 }); },
  grit: (s) => s.spin([[0, 0], [0.17, 0.01], [0.19, 0.1], [0.14, 0.24], [0.06, 0.3], [0.1, 0.38], [0, 0.36]], C.bone).ring(0.065, 0.018, C.rust, { at: [0, 0.3, 0], rot: [1.57, 0, 0] }),
  charge: (s) => s.tube(0.13, 0.13, 0.3, C.glass, { at: [0, 0.18, 0], glow: 0.2, seg: 14 }).tube(0.05, 0.05, 0.32, C.sea, { at: [0, 0.18, 0], glow: 1 }).tube(0.15, 0.15, 0.05, C.brass, { at: [0, 0.03, 0] }).tube(0.15, 0.13, 0.06, C.brass, { at: [0, 0.35, 0] }).ball(0.04, C.brass, { at: [0, 0.42, 0] }),
  bells: (s) => { for (const [x, z] of [[-0.12, 0.05], [0.12, 0.05], [0, -0.12]]) s.spin([[0.13, 0], [0.1, 0.06], [0.08, 0.2], [0.03, 0.26], [0, 0.26]], C.copper, { at: [x, 0.02, z] }).ball(0.035, C.coral, { at: [x, 0.3, z], glow: 0.6, seg: 8, rings: 6 }); },
};
for (const k of ['brass', 'coral']) PICKUPS[`k-${k}`] = (s) => { const c = k === 'brass' ? C.brass : C.coral; s.ring(0.12, 0.03, c, { at: [0, 0.5, 0], glow: 0.4 }).tube(0.025, 0.025, 0.36, c, { at: [0, 0.22, 0], glow: 0.4 }); for (const y of [0.08, 0.16]) s.box(0.12, 0.035, 0.03, c, { at: [0.06, y, 0], glow: 0.4 }); };
['rivet', 'horn', 'arc', 'bell'].forEach((id, i) => { PICKUPS[`w-${id}`] = GUNS[i + 1]; });
export const makePickup = (kind) => shape(`item-${kind}`, PICKUPS[kind]);

// ---- furniture ---------------------------------------------------------------
const PROPS = {
  pillar: (s, { h, r, broken }) => {
    s.tube(r * 1.25, r * 1.25, 0.18, C.salt, { at: [0, 0.09, 0], seg: 20 }).ring(r * 1.05, r * 0.16, C.salt, { at: [0, 0.24, 0], rot: [1.57, 0, 0], seg: 20 }).tube(r, r * 0.9, h - 0.5, 0xb5b4a2, { at: [0, h / 2, 0], seg: 20 });
    for (let i = 0; i < 10; i++) { const a = i / 10 * TAU; s.tube(r * 0.07, r * 0.07, h - 0.7, 0x8b9288, { at: [Math.cos(a) * r * 0.95, h / 2, Math.sin(a) * r * 0.95], seg: 5 }); }
    if (broken) for (let i = 0; i < 5; i++) s.box(r * 0.7, 0.4, r * 0.7, C.salt, { at: [Math.cos(i * 1.3) * r * 0.5, h - 0.2 + (i % 3) * 0.12, Math.sin(i * 1.3) * r * 0.5], rot: [i, i * 2, i * 0.7] });
    else s.ring(r * 0.95, r * 0.14, C.brass, { at: [0, h - 0.4, 0], rot: [1.57, 0, 0], seg: 20 }).tube(r * 0.95, r * 1.4, 0.3, C.salt, { at: [0, h - 0.18, 0], seg: 20 });
  },
  crate: (s) => { s.box(0.74, 0.74, 0.74, C.wood, { at: [0, 0.4, 0] }); for (const y of [0.06, 0.74]) for (const z of [-1, 1]) s.box(0.8, 0.12, 0.06, 0x8a6238, { at: [0, y, z * 0.37] }).box(0.06, 0.12, 0.8, 0x8a6238, { at: [z * 0.37, y, 0] }); for (const x of [-1, 1]) for (const z of [-1, 1]) s.box(0.09, 0.8, 0.09, C.iron, { at: [x * 0.365, 0.4, z * 0.365] }); },
  cask: (s) => { s.spin([[0, 0.02], [0.26, 0.02], [0.33, 0.3], [0.34, 0.48], [0.33, 0.66], [0.26, 0.93], [0, 0.93]], C.rust); for (const y of [0.14, 0.48, 0.82]) s.ring(y === 0.48 ? 0.345 : 0.3, 0.02, C.ironDark, { at: [0, y, 0], rot: [1.57, 0, 0] }); for (let i = 0; i < 3; i++) s.box(0.11, 0.2, 0.02, C.glow, { at: [Math.sin(i * 2.09) * 0.335, 0.62, Math.cos(i * 2.09) * 0.335], rot: [0, i * 2.09, 0], glow: 0.7 }); },
  kelp: (s) => { for (let i = 0; i < 7; i++) { const a = i * 2.4, r = 0.1 + i * 0.05, x = Math.cos(a) * r, z = Math.sin(a) * r, h = 1.6 + (i * 37 % 10) / 7; s.path([[x, 0, z], [x + 0.1, h * 0.35, z - 0.08], [x - 0.08, h * 0.7, z + 0.06], [x + 0.05, h, z]], 0.02, C.slime, { steps: 9, seg: 4 }); for (let k = 1; k < 6; k++) s.ball(0.1, k % 2 ? 0x4f8a3e : 0x2f6b4a, { at: [x + Math.cos(k * 2 + i) * 0.1, h * k / 6, z + Math.sin(k * 2 + i) * 0.1], scale: [1, 1.6, 0.18], rot: [0.4, k * 2 + i, 0.5], seg: 6, rings: 5 }); } },
  books: (s, { w }) => { const hues = [0x7a2f2b, 0x2f5b55, 0x8a6a35, 0x43385e, 0x55606a, 0x6b4527]; for (const z of [-1, 1]) for (const y of [0.15, 0.95, 1.7]) { s.box(w, 0.06, 0.12, C.wood, { at: [0, y - 0.05, z * 0.55] }); let x = -w / 2 + 0.1; for (let i = 0; x < w / 2 - 0.15; i++) { const t = 0.07 + (i * 7 % 5) * 0.02, h = 0.4 + (i * 11 % 7) * 0.03; if ((i * 13 + y * 10 | 0) % 9 > 0) s.box(t, h, 0.1, hues[(i * 5 + (y * 10 | 0)) % 6], { at: [x + t / 2, y + h / 2, z * 0.54], rot: [0, 0, (i * 17 % 11) ? 0 : 0.12] }); x += t + 0.012; } } },
  pump: (s, { h }) => { s.tube(1.25, 1.1, 1.2, C.iron, { at: [0, 0.6, 0], seg: 24 }).tube(0.7, 0.7, h - 1, C.copper, { at: [0, h / 2 + 0.5, 0], seg: 22 }); for (let y = 1.4; y < h; y += 1.6) s.ring(0.74, 0.09, C.brass, { at: [0, y, 0], rot: [1.57, 0, 0], seg: 24 }); for (let i = 0; i < 4; i++) { const a = i * 1.57 + 0.78; s.path([[Math.cos(a) * 1, 1, Math.sin(a) * 1], [Math.cos(a) * 1.25, 3, Math.sin(a) * 1.25], [Math.cos(a) * 0.8, h - 1, Math.sin(a) * 0.8]], 0.13, i % 2 ? C.rust : C.brass, { steps: 16, seg: 9 }); } },
  lens: (s) => { s.tube(2.2, 1.8, 0.5, C.brass, { at: [0, 0.25, 0], seg: 28 }); for (let i = 0; i < 8; i++) { const a = i / 8 * TAU; s.tube(0.09, 0.09, 3.6, C.brassDark, { at: [Math.cos(a) * 1.7, 2.2, Math.sin(a) * 1.7], seg: 7 }); } for (let i = 0; i < 7; i++) s.ring(1.5 - Math.abs(i - 3) * 0.16, 0.13, C.glass, { at: [0, 1 + i * 0.4, 0], rot: [1.57, 0, 0], glow: 0.35, seg: 28 }); s.ball(0.5, 0xfff0d0, { at: [0, 2.2, 0], glow: 1 }).dome(2, C.copper, { at: [0, 4, 0], scale: [1, 0.7, 1] }).tube(0.12, 0.02, 1.4, C.brass, { at: [0, 6, 0] }); },
  // lamp housings, hung at the light itself
  lantern: (s) => { s.tube(0.17, 0.17, 0.3, C.glow, { at: [0, 0, 0], glow: 1 }).tube(0.24, 0.08, 0.16, C.brass, { at: [0, 0.23, 0] }).tube(0.1, 0.22, 0.08, C.brass, { at: [0, -0.19, 0] }).tube(0.012, 0.012, 0.5, C.ironDark, { at: [0, 0.55, 0], seg: 5 }); for (let i = 0; i < 6; i++) s.tube(0.012, 0.012, 0.34, C.brassDark, { at: [Math.cos(i * 1.047) * 0.19, 0, Math.sin(i * 1.047) * 0.19], seg: 5 }); },
  chandelier: (s) => { s.ring(1.1, 0.05, C.brass, { rot: [1.57, 0, 0], seg: 32 }).ring(0.6, 0.04, C.brass, { at: [0, 0.35, 0], rot: [1.57, 0, 0], seg: 26 }).tube(0.04, 0.04, 1.5, C.ironDark, { at: [0, 0.75, 0] }); for (let i = 0; i < 8; i++) { const a = i / 8 * TAU; s.path([[Math.cos(a) * 1.1, 0, Math.sin(a) * 1.1], [Math.cos(a) * 0.6, 0.35, Math.sin(a) * 0.6], [0, 1, 0]], 0.022, C.brassDark, { steps: 6, seg: 5 }).ball(0.12, 0xffcf8a, { at: [Math.cos(a) * 1.1, 0.14, Math.sin(a) * 1.1], glow: 1, seg: 10, rings: 8 }); } },
  sconce: (s) => { for (let i = 0; i < 5; i++) { const a = i / 5 * TAU; s.ball(0.1 + (i % 2) * 0.05, C.sea, { at: [Math.cos(a) * 0.16, (i % 3) * 0.1 - 0.1, Math.sin(a) * 0.16], glow: 0.8, seg: 9, rings: 7 }); } s.tube(0.03, 0.2, 0.2, C.copper, { at: [0, -0.26, 0] }); },
  coral: (s) => { for (let i = 0; i < 9; i++) { const a = i * 2.4, r = 0.12 + i * 0.03; s.path([[0, 0.25, 0], [Math.cos(a) * r, 0, Math.sin(a) * r], [Math.cos(a) * r * 2.4, -0.3 - (i % 3) * 0.12, Math.sin(a) * r * 2.4]], 0.045, i % 3 ? C.coral : C.glow, { glow: 0.7, steps: 6, seg: 6 }); } },
  post: (s) => { s.tube(0.09, 0.05, 2.4, C.iron, { at: [0, -1.3, 0] }).tube(0.24, 0.12, 0.2, C.ironDark, { at: [0, -2.4, 0] }).ball(0.2, C.glow, { glow: 1 }).ring(0.21, 0.02, C.brass, {}).ring(0.21, 0.02, C.brass, { rot: [0, 1.57, 0] }).tube(0.05, 0.14, 0.08, C.brass, { at: [0, -0.2, 0] }); },
  // working parts
  bell: (s) => { s.tube(0.4, 0.34, 0.2, C.salt, { at: [0, 0.1, 0] }); for (const x of [-1, 1]) s.tube(0.04, 0.04, 1.7, C.brassDark, { at: [x * 0.36, 1, 0] }); s.tube(0.05, 0.05, 0.85, C.brass, { at: [0, 1.85, 0], rot: [0, 0, 1.57] }).spin([[0.27, 0], [0.2, 0.1], [0.16, 0.34], [0.07, 0.46], [0, 0.47]], C.brass, { at: [0, 1.32, 0] }).ball(0.07, C.sea, { at: [0, 1.32, 0], glow: 0.8 }); },
  lever: (s) => { s.box(0.5, 1.1, 0.4, C.iron, { at: [0, 0.55, 0] }).box(0.56, 0.1, 0.46, C.brass, { at: [0, 1.1, 0] }).box(0.07, 0.06, 0.3, C.ironDark, { at: [0, 1.16, 0] }).ball(0.05, C.coral, { at: [0.17, 0.85, 0.2], glow: 0.9, seg: 8, rings: 6 }).ball(0.05, C.coral, { at: [0.17, 0.85, -0.2], glow: 0.9, seg: 8, rings: 6 }); },
  leverarm: (s) => s.tube(0.03, 0.025, 0.6, C.brass, { at: [0, 0.3, 0] }).ball(0.075, C.coral, { at: [0, 0.62, 0], glow: 0.4 }),
  wheelpost: (s) => s.tube(0.2, 0.13, 1, C.iron, { at: [0, 0.5, 0] }).tube(0.05, 0.05, 0.3, C.brass, { at: [0, 1.1, 0] }),
  wheel: (s) => { s.ring(0.34, 0.04, C.coral, { rot: [1.57, 0, 0], glow: 0.15 }).ball(0.08, C.brass); for (let i = 0; i < 5; i++) s.tube(0.02, 0.02, 0.34, C.brass, { at: [Math.cos(i * 1.257) * 0.17, 0, Math.sin(i * 1.257) * 0.17], rot: [1.57, 0, -i * 1.257 + 1.57], seg: 6 }); },
  note: (s) => s.box(0.44, 0.95, 0.34, C.wood, { at: [0, 0.48, 0] }).box(0.52, 0.05, 0.42, 0x8a6238, { at: [0, 0.98, 0], rot: [0.25, 0, 0] }).box(0.36, 0.03, 0.28, 0xf2e8c8, { at: [0, 1.03, 0], rot: [0.25, 0, 0], glow: 0.25 }),
  goal: (s) => { s.tube(0.9, 0.8, 0.12, C.brass, { at: [0, 0.06, 0], seg: 28 }).ring(0.7, 0.05, C.sea, { at: [0, 0.14, 0], rot: [1.57, 0, 0], glow: 1, seg: 32 }); for (let i = 0; i < 3; i++) { const a = i / 3 * TAU; s.path([[Math.cos(a) * 0.85, 0, Math.sin(a) * 0.85], [Math.cos(a) * 0.95, 1.4, Math.sin(a) * 0.95], [Math.cos(a) * 0.2, 2.5, Math.sin(a) * 0.2]], 0.05, C.brass, { steps: 12 }); } s.ball(0.2, C.sea, { at: [0, 2.5, 0], glow: 1 }); },
  lift: (s, { w, d }) => { s.box(w - 0.06, 0.12, d - 0.06, C.iron, { at: [0, -0.06, 0] }); for (const x of [-1, 1]) s.box(0.1, 0.16, d - 0.02, C.brass, { at: [x * (w / 2 - 0.06), -0.08, 0] }).box(w - 0.02, 0.16, 0.1, C.brass, { at: [0, -0.08, x * (d / 2 - 0.06)] }); s.ring(Math.min(w, d) * 0.3, 0.04, C.glow, { at: [0, -0.02, 0], rot: [1.57, 0, 0], glow: 0.7, seg: 28 }); },
  doorleaf: (s, { w, h, lock }) => { // one half; centre line at x = 0, spans to +x
    const metal = lock === 'coral' ? C.coral : lock === 'brass' ? C.brass : lock ? C.sea : C.copper;
    s.box(w, h, 0.3, C.iron, { at: [w / 2, h / 2, 0] });
    for (const z of [-0.17, 0.17]) { for (let i = 0; i < 3; i++) s.box(w - 0.14, h / 3 - 0.14, 0.05, i === 1 ? C.copper : 0x4a5a5c, { at: [w / 2, h * (i + 0.5) / 3, z] }); s.box(0.06, h, 0.06, C.brass, { at: [0.03, h / 2, z] }); s.ring(0.24, 0.04, metal, { at: [0, h / 2, z * 1.15], rot: [0, 0, -1.5708], arc: Math.PI, glow: lock ? 0.8 : 0.1, seg: 16 }); }
  },
  frame: (s, { w, h, d }) => { for (const x of [-1, 1]) s.box(0.22, h + 0.2, d + 0.16, C.brassDark, { at: [x * (w / 2 + 0.02), h / 2 + 0.05, 0] }); s.box(w + 0.4, 0.26, d + 0.2, C.brassDark, { at: [0, h + 0.05, 0] }); for (const z of [-1, 1]) s.dome(0.24, C.brass, { at: [0, h + 0.05, z * (d / 2 + 0.1)], rot: [z * 1.57, 0, 0], scale: [1, 0.4, 1] }); },
};
export const makeProp = (kind, opts = {}) => shape(`prop-${kind}-${JSON.stringify(opts)}`, (s) => PROPS[kind](s, opts));

export const makeShot = (kind) => shape(`shot-${kind}`, {
  spore: (s) => s.ball(0.15, C.coral, { glow: 1 }).ring(0.17, 0.03, C.glow, { glow: 1, seg: 12 }),
  needle: (s) => s.tube(0.035, 0.004, 0.6, C.glow, { rot: [-1.57, 0, 0], glow: 1, seg: 6 }),
  hymn: (s) => s.ball(0.2, C.sea, { glow: 1 }).ring(0.28, 0.025, 0xc9a6ff, { glow: 1, seg: 16 }),
  bell: (s) => s.spin([[0.15, -0.12], [0.11, 0], [0.09, 0.12], [0, 0.17]], C.copper).ball(0.05, C.coral, { at: [0, -0.1, 0], glow: 1 }),
}[kind]);
export { C as COLOURS };
