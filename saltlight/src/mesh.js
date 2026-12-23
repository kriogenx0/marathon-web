// Turns the level grid into geometry: large merged faces per material, in chunks
// so off-screen parts are skipped, plus skirtings, cornices, ribs and arches.
import * as THREE from 'three';
import { CY, MAT, THEMES } from './world.js';

const CHUNK = 24;

class Faces {
  constructor() { this.sets = new Map(); }
  quad(chunk, mat, corners, normal) {
    const key = `${chunk}|${mat}`;
    if (!this.sets.has(key)) this.sets.set(key, { pos: [], nor: [], idx: [], mat });
    const s = this.sets.get(key), n = s.pos.length / 3;
    for (const c of corners) { s.pos.push(...c); s.nor.push(...normal); }
    const [a, b, c] = corners, u = b.map((v, i) => v - a[i]), v = c.map((q, i) => q - a[i]);
    const facing = (u[1] * v[2] - u[2] * v[1]) * normal[0] + (u[2] * v[0] - u[0] * v[2]) * normal[1] + (u[0] * v[1] - u[1] * v[0]) * normal[2];
    s.idx.push(...(facing > 0 ? [n, n + 1, n + 2, n, n + 2, n + 3] : [n, n + 2, n + 1, n, n + 3, n + 2]));
  }
  box(chunk, mat, x0, y0, z0, x1, y1, z1) {
    this.quad(chunk, mat, [[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0]], [0, 0, -1]);
    this.quad(chunk, mat, [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], [0, 0, 1]);
    this.quad(chunk, mat, [[x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]], [-1, 0, 0]);
    this.quad(chunk, mat, [[x1, y0, z0], [x1, y0, z1], [x1, y1, z1], [x1, y1, z0]], [1, 0, 0]);
    this.quad(chunk, mat, [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]], [0, -1, 0]);
    this.quad(chunk, mat, [[x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], [0, 1, 0]);
  }
}

export function buildLevelMesh(level, tiled) {
  const g = level.grid, dims = [g.w, g.h, g.d], scale = [1, CY, 1], faces = new Faces();
  const chunkOf = (x, z) => Math.floor(x / CHUNK) + 16 * Math.floor(z / CHUNK);
  // The material seen on the side of air cell `a` that touches solid cell `s`.
  const surface = (ax, ay, az, sx, sy, sz, axis, sign) => {
    const theme = THEMES[g.theme[g.i(ax, ay, az)]];
    if (axis === 1 && sign > 0 && theme.sky && (sy >= g.h || ay * CY > 15)) return -1;
    if (g.inside(sx, sy, sz)) { const own = g.mat[g.i(sx, sy, sz)]; if (own !== 255) return own; }
    return axis === 1 ? (sign < 0 ? theme.floor : theme.ceil) : theme.wall;
  };
  for (let axis = 0; axis < 3; axis++) {
    const u = axis === 0 ? 2 : 0, v = axis === 1 ? 2 : 1;
    for (const sign of [-1, 1]) for (let s = 0; s < dims[axis]; s++) {
      const mask = new Int16Array(dims[u] * dims[v]).fill(-1), at = [0, 0, 0];
      at[axis] = s;
      for (at[v] = 0; at[v] < dims[v]; at[v]++) for (at[u] = 0; at[u] < dims[u]; at[u]++) {
        if (g.solid[g.i(...at)]) continue;
        const b = [...at]; b[axis] += sign;
        if (g.isSolid(...b)) mask[at[v] * dims[u] + at[u]] = surface(...at, ...b, axis, sign);
      }
      for (let j = 0; j < dims[v]; j++) for (let i = 0; i < dims[u]; i++) {
        const m = mask[j * dims[u] + i];
        if (m < 0) continue;
        const endU = Math.min(dims[u], (Math.floor(i / CHUNK) + 1) * CHUNK), endV = v === 1 ? dims[v] : Math.min(dims[v], (Math.floor(j / CHUNK) + 1) * CHUNK);
        let w = 1, h = 1;
        while (i + w < endU && mask[j * dims[u] + i + w] === m) w++;
        grow: while (j + h < endV) { for (let k = 0; k < w; k++) if (mask[(j + h) * dims[u] + i + k] !== m) break grow; h++; }
        for (let q = 0; q < h; q++) mask.fill(-1, (j + q) * dims[u] + i, (j + q) * dims[u] + i + w);
        const corner = (a, b) => { const p = [0, 0, 0]; p[axis] = (s + (sign > 0 ? 1 : 0)) * scale[axis]; p[u] = a * scale[u]; p[v] = b * scale[v]; return p; };
        const normal = [0, 0, 0]; normal[axis] = -sign;
        const c = [0, 0, 0]; c[axis] = s; c[u] = i; c[v] = j;
        faces.quad(chunkOf(c[0], c[2]), m, [corner(i, j), corner(i + w, j), corner(i + w, j + h), corner(i, j + h)], normal);
      }
    }
  }
  trims(level, faces, chunkOf);
  ribs(level, faces, chunkOf);
  const group = new THREE.Group();
  for (const s of faces.sets.values()) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(s.pos, 3));
    geo.setAttribute('normal', new THREE.Float32BufferAttribute(s.nor, 3));
    geo.setAttribute('tint', new THREE.Float32BufferAttribute(new Float32Array(s.pos.length / 3 * 4).map((_, i) => (i % 4 === 3 ? 0 : 1)), 4));
    geo.setIndex(s.idx);
    group.add(new THREE.Mesh(geo, tiled[s.mat]));
  }
  return group;
}

const TRIM = { salt: MAT.slate, copper: MAT.brass, hall: MAT.planks, reef: -1, archive: MAT.planks, open: MAT.slate, vault: MAT.brass };

// Skirting where a tall wall meets the floor, cornice where it meets the ceiling.
function trims(level, faces, chunkOf) {
  const g = level.grid;
  for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
    const lenAxis = dx ? 'z' : 'x', A = dx ? g.w : g.d, B = dx ? g.d : g.w;
    for (let y = 1; y < g.h; y++) for (let a = 1; a < A - 1; a++) {
      const kind = (b) => {
        if (b >= B - 1) return 0;
        const x = dx ? a : b, z = dx ? b : a;
        if (g.isSolid(x, y, z) || !g.isSolid(x + dx, y, z + dz)) return 0;
        const mat = TRIM[THEMES[g.theme[g.i(x, y, z)]].name];
        if (mat < 0) return 0;
        const tall = (d) => g.isSolid(x + dx, y + d, z + dz) && g.isSolid(x + dx, y + 2 * d, z + dz) && !g.isSolid(x, y + d, z);
        if (g.isSolid(x, y - 1, z) && tall(1)) return 1 + mat * 2;
        if (y < g.h - 1 && g.isSolid(x, y + 1, z) && tall(-1)) return 2 + mat * 2;
        return 0;
      };
      for (let b = 1; b < B - 1; b++) {
        const k = kind(b);
        if (!k) continue;
        let e = b + 1;
        while (e % CHUNK && kind(e) === k) e++;
        const floor = k % 2 === 1, mat = (k - (floor ? 1 : 2)) / 2, t = floor ? 0.07 : 0.14, h = floor ? 0.24 : 0.2;
        const y0 = floor ? y * CY : (y + 1) * CY - h, face = a + ((dx || dz) > 0 ? 1 : 0), in0 = (dx || dz) > 0 ? face - t : face, in1 = in0 + t;
        const args = lenAxis === 'z' ? [in0, y0, b, in1, y0 + h, e] : [b, y0, in0, e, y0 + h, in1];
        faces.box(chunkOf(dx ? a : b, dx ? b : a), mat, ...args);
        b = e - 1;
      }
    }
  }
}

// Ribs: a pair of pilasters and a beam at intervals along a room.
function ribs(level, faces, chunkOf) {
  const g = level.grid;
  for (const r of level.rooms) {
    if (!r.ribs) continue;
    const alongX = r.w >= r.d, len = alongX ? r.w : r.d, span = alongX ? r.d : r.w, mat = { copper: MAT.iron, hall: MAT.planks, archive: MAT.planks, vault: MAT.brass }[r.theme] ?? MAT.salt;
    const count = Math.max(1, Math.round(len / r.ribs)), top = r.y + r.h, x0 = r.x, z0 = r.z;
    for (let k = 0; k <= count; k++) {
      const at = Math.max(0.2, Math.min(len - 0.2, k * len / count)), cell = Math.min(len - 1, Math.floor(at));
      const cx = alongX ? x0 + cell : x0, cz = alongX ? z0 : z0 + cell, chunk = chunkOf(cx, cz);
      const put = (s0, y0, s1, y1, hw) => alongX ? faces.box(chunk, mat, x0 + at - hw, y0, z0 + s0, x0 + at + hw, y1, z0 + s1) : faces.box(chunk, mat, x0 + s0, y0, z0 + at - hw, x0 + s1, y1, z0 + at + hw);
      put(0, top - 0.34, span, top, 0.17);
      for (const far of [0, 1]) {
        const sx = alongX ? cx : far ? x0 + span : x0 - 1, sz = alongX ? (far ? z0 + span : z0 - 1) : cz, ax = alongX ? cx : far ? x0 + span - 1 : x0, az = alongX ? (far ? z0 + span - 1 : z0) : cz;
        let ok = true; // only where the wall is whole, and nothing is built against it
        for (let y = Math.round(r.y / CY); y < Math.round(top / CY); y++) for (const o of [0, at % 1 < 0.2 && cell > 0 ? -1 : 0]) if (!g.isSolid(sx + (alongX ? o : 0), y, sz + (alongX ? 0 : o)) || g.isSolid(ax, y, az)) ok = false;
        if (ok) { const a = far ? span - 0.2 : 0, b = far ? span : 0.2; put(a, r.y, b, top, 0.24); put(far ? span - 0.55 : 0, top - 0.7, far ? span : 0.55, top - 0.34, 0.14); }
      }
    }
  }
}
