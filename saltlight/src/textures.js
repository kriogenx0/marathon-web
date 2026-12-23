// Every surface is painted by code at start-up: RGB is colour, alpha is height
// (the shader turns height into relief). Each tile covers 2 m x 2 m and repeats.
import * as THREE from 'three';

const N = 256;

function noise(seed) {
  const table = new Float32Array(4096);
  let s = seed * 7919 + 17;
  for (let i = 0; i < table.length; i++) { s = (Math.imul(s, 1103515245) + 12345) & 0x7fffffff; table[i] = (s >> 8 & 0xffff) / 65535; }
  const at = (x, y, p) => table[(((y % p + p) % p) * 61 + ((x % p + p) % p) * 13 + p * 7) & 4095];
  const one = (x, y, p) => { // repeats every p cells
    const xi = Math.floor(x), yi = Math.floor(y), a = x - xi, b = y - yi, u = a * a * (3 - 2 * a), v = b * b * (3 - 2 * b);
    return (at(xi, yi, p) * (1 - u) + at(xi + 1, yi, p) * u) * (1 - v) + (at(xi, yi + 1, p) * (1 - u) + at(xi + 1, yi + 1, p) * u) * v;
  };
  return (u, v, p, oct = 4) => { let t = 0, a = 0.5, q = p; for (let k = 0; k < oct; k++) { t += a * one(u * q, v * q, q); q *= 2; a /= 2; } return t / (1 - 2 ** -oct); };
}

const mix = (a, b, t) => a + (b - a) * t;
const mix3 = (a, b, t) => [mix(a[0], b[0], t), mix(a[1], b[1], t), mix(a[2], b[2], t)];
const step = (a, b, x) => // also runs downhill when a > b
  { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const hex = (h) => [(h >> 16 & 255) / 255, (h >> 8 & 255) / 255, (h & 255) / 255];

// Distance in from the edge of a brick in a cols x rows bond, plus its number.
function brick(u, v, cols, rows, shift = 0.5) {
  const y = v * rows, r = Math.floor(y), x = u * cols + (r % 2) * shift, c = Math.floor(x) % cols;
  const fx = x - Math.floor(x), fy = y - r;
  return { edge: Math.min(Math.min(fx, 1 - fx) / cols, Math.min(fy, 1 - fy) / rows), id: (c * 37 + r * 91) % 17 / 17, fx, fy };
}

const PAINT = [
  function salt(u, v, n) {
    const b = brick(u, v, 2, 4), g = n(u, v, 6, 5), crust = step(0.55, 0.72, n(v, u, 5, 4));
    const seam = step(0.004, 0.016, b.edge), c = mix3(hex(0x8f9a90), hex(0xc9c8b4), g * 0.8 + b.id * 0.3);
    return [...mix3(mix3(hex(0x3f4b47), c, seam), hex(0xe9e6d8), crust * 0.55), seam * 0.6 + g * 0.3 + crust * 0.12];
  },
  function copper(u, v, n) {
    const b = brick(u, v, 2, 2, 0), g = n(u, v, 5, 5), run = n(u, v * 0.25 + 0.3, 12, 3), seam = step(0.004, 0.012, b.edge);
    const rx = Math.min(b.fx, 1 - b.fx) - 0.07, k = (b.fy * 8) % 1 - 0.5, rivet = 1 - step(0.018, 0.032, Math.hypot(rx, k / 8));
    const c = mix3(hex(0x7a4630), hex(0x5fa08c), step(0.38, 0.62, g * 0.6 + run * 0.45));
    return [...mix3(hex(0x1d2523), mix3(c, hex(0xb98a63), rivet * 0.6), seam), seam * 0.5 + g * 0.12 + rivet * 0.4];
  },
  function planks(u, v, n) {
    const x = u * 8, i = Math.floor(x), f = x - i, off = (i * 0.37) % 1, joint = Math.abs(((v + off) % 1) - 0.5) * 2;
    const grain = n(u * 1, v * 0.125, 32, 3), seam = step(0.02, 0.09, Math.min(f, 1 - f)) * step(0.004, 0.014, joint);
    return [...mix3(hex(0x17100c), mix3(hex(0x4a3120), hex(0x8a6440), grain * 0.8 + (i * 5 % 7) / 24), seam), seam * 0.6 + grain * 0.25];
  },
  function mosaic(u, v, n) {
    const x = u * 16, y = v * 16, i = Math.floor(x), j = Math.floor(y), fx = x - i - 0.5, fy = y - j - 0.5;
    const seam = 1 - step(0.4, 0.47, Math.max(Math.abs(fx), Math.abs(fy)));
    const cx = (i % 8) - 3.5, cy = (j % 8) - 3.5, ring = Math.round(Math.hypot(cx, cy)), t = ((i * 73 + j * 31) % 11) / 11;
    const c = ring === 3 ? hex(0x2f7f7a) : ring <= 1 ? hex(0xc96a4a) : hex(0xd8cfb4), g = n(u, v, 6, 4);
    return [...mix3(hex(0x4b5048), mix3(c, hex(0x59625a), t * 0.35 + g * 0.25), seam), seam * 0.45 + g * 0.15];
  },
  function iron(u, v, n) {
    const x = (u * 8) % 1, y = (v * 8) % 1, bar = Math.max(step(0.3, 0.38, Math.abs(x - 0.5)), step(0.3, 0.38, Math.abs(y - 0.5)));
    const g = n(u, v, 6, 5), c = mix3(hex(0x39423f), hex(0x7c5440), step(0.5, 0.7, g));
    return [...mix3(hex(0x0b1010), c, bar), bar * 0.8 + g * 0.15];
  },
  function slate(u, v, n) {
    const b = brick(u, v, 2, 3, 0.33), g = n(u, v, 5, 5), seam = step(0.004, 0.018, b.edge);
    return [...mix3(hex(0x1c2526), mix3(hex(0x46565a), hex(0x7f8c86), g * 0.7 + b.id * 0.4), seam), seam * 0.5 + g * 0.35];
  },
  function coral(u, v, n) {
    const a = n(u, v, 4, 5), b = n(v, u, 9, 4), ridge = 1 - Math.abs(a * 2 - 1) * 1.8, pit = step(0.56, 0.66, b);
    const c = mix3(mix3(hex(0x3c3340), hex(0xa85a55), step(0.2, 0.9, ridge)), hex(0x4f8f83), step(0.55, 0.75, n(u, v, 3, 3)) * 0.7);
    return [...mix3(c, hex(0x1f1a22), pit * 0.7), Math.max(0, ridge) * 0.8 - pit * 0.4 + 0.2];
  },
  function brass(u, v, n) {
    const g = n(u, v, 8, 4), line = step(0.42, 0.46, Math.abs(((v * 4) % 1) - 0.5));
    return [...mix3(mix3(hex(0x8a6a35), hex(0xd3ab62), g), hex(0x4a3a20), line * 0.7), 0.5 + g * 0.1 - line * 0.3];
  },
  function plaster(u, v, n) {
    const g = n(u, v, 5, 5), damp = step(0.5, 0.68, n(u, v * 0.5, 8, 3));
    // A stamped wave pattern, worn away where the damp has got in.
    const row = Math.floor(v * 8), x = ((u * 8 + (row % 2) * 0.5) % 1) - 0.5, y = (v * 8) % 1, r = Math.hypot(x, y);
    const line = (step(0.05, 0.02, Math.abs(r - 0.46)) + step(0.05, 0.02, Math.abs(r - 0.3)) * 0.7) * (1 - damp * 0.8);
    return [...mix3(mix3(mix3(hex(0x2b524d), hex(0x4d7a6e), g), hex(0x86a08c), line * 0.45), hex(0x8b9384), damp * 0.4), 0.45 + g * 0.15 + line * 0.12 - damp * 0.05];
  },
  function porthole(u, v, n) {
    return [...mix3(hex(0x2f7f7a), hex(0x7fd0c0), n(u, v, 4, 3)), 0.5];
  },
];

export function makeTextures(anisotropy = 4) {
  return PAINT.map((paint, k) => {
    const n = noise(k + 3), data = new Uint8Array(N * N * 4);
    for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
      const c = paint((x + 0.5) / N, (y + 0.5) / N, n), i = (y * N + x) * 4;
      for (let q = 0; q < 4; q++) data[i + q] = Math.max(0, Math.min(255, c[q] * 255));
    }
    const t = new THREE.DataTexture(data, N, N);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.magFilter = THREE.LinearFilter; t.minFilter = THREE.LinearMipmapLinearFilter;
    t.generateMipmaps = true; t.anisotropy = anisotropy; t.needsUpdate = true;
    return t;
  });
}
