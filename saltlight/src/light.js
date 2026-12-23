// Baked light. Every lamp is traced to the cells around it once, when a level
// loads, giving a 3D map of light colour and one of the direction it comes from.
// Everything in the level, moving or not, is lit by looking up these maps.
import * as THREE from 'three';
import { CY } from './world.js';

export function bakeLight(level) {
  const g = level.grid, { w, h, d } = g, n = w * h * d;
  const col = new Float32Array(n * 3), dir = new Float32Array(n * 3);
  for (const l of level.lights) {
    const r = l.r;
    for (let y = Math.max(0, Math.floor((l.y - r) / CY)); y <= Math.min(h - 1, (l.y + r) / CY); y++)
      for (let z = Math.max(0, Math.floor(l.z - r)); z <= Math.min(d - 1, l.z + r); z++)
        for (let x = Math.max(0, Math.floor(l.x - r)); x <= Math.min(w - 1, l.x + r); x++) {
          const i = g.i(x, y, z);
          if (g.solid[i]) continue;
          const dx = l.x - x - 0.5, dy = l.y - (y + 0.5) * CY, dz = l.z - z - 0.5, dist = Math.hypot(dx, dy, dz);
          if (dist >= r) continue;
          if (dist > 0.8 && g.raycast(x + 0.5, (y + 0.5) * CY, z + 0.5, dx / dist, dy / dist, dz / dist, dist - 0.3)) continue;
          const f = 1 - dist / r, p = l.power * f * f * 2.2 / (1 + dist * 0.12);
          for (let k = 0; k < 3; k++) col[i * 3 + k] += l.c[k] * p;
          const q = p / Math.max(dist, 0.5);
          dir[i * 3] += dx * q; dir[i * 3 + 1] += dy * q; dir[i * 3 + 2] += dz * q;
        }
  }
  // One soft bounce: spread light into neighbouring air, and a little into the
  // surfaces, whose remaining darkness reads as contact shadow in the corners.
  const out = new Float32Array(n * 3), near = [1, -1, w, -w, w * d, -w * d];
  for (let pass = 0; pass < 3; pass++) {
    for (let i = 0; i < n; i++) {
      const solid = g.solid[i];
      for (let k = 0; k < 3; k++) {
        let t = 0, c = 0;
        for (const o of near) { const j = i + o; if (j >= 0 && j < n && !g.solid[j]) { t += col[j * 3 + k]; c++; } }
        out[i * 3 + k] = solid ? (c ? t / c * 0.45 : 0) : c ? col[i * 3 + k] * 0.72 + t / c * 0.34 : col[i * 3 + k];
      }
    }
    col.set(out);
  }
  const light = new Uint16Array(n * 4), from = new Uint8Array(n * 4), half = THREE.DataUtils.toHalfFloat;
  for (let i = 0; i < n; i++) {
    for (let k = 0; k < 3; k++) light[i * 4 + k] = half(Math.min(col[i * 3 + k] + level.look.ambient[k] * (g.solid[i] ? 0.5 : 1), 60));
    light[i * 4 + 3] = half(1);
    const x = dir[i * 3], y = dir[i * 3 + 1], z = dir[i * 3 + 2], l = Math.hypot(x, y, z) || 1;
    from[i * 4] = (x / l * 0.5 + 0.5) * 255; from[i * 4 + 1] = (y / l * 0.5 + 0.5) * 255; from[i * 4 + 2] = (z / l * 0.5 + 0.5) * 255; from[i * 4 + 3] = 255;
  }
  const make = (data, type) => {
    const t = new THREE.Data3DTexture(data, w, d, h); // depth is up
    t.format = THREE.RGBAFormat; t.type = type; t.magFilter = t.minFilter = THREE.LinearFilter; t.unpackAlignment = 1; t.needsUpdate = true;
    return t;
  };
  return { light: make(light, THREE.HalfFloatType), from: make(from, THREE.UnsignedByteType), size: new THREE.Vector3(w, h * CY, d) };
}
