// The level grid: 1 m x 0.5 m x 1 m cells that are either solid or air, plus the
// box collision, ray casts and path search that work on it. No rendering here.

export const CY = 0.5;

// Surface materials, in texture order (see textures.js).
export const MAT = {
  salt: 0, copper: 1, planks: 2, mosaic: 3, iron: 4,
  slate: 5, coral: 6, brass: 7, plaster: 8, porthole: 9,
};

// What a room's floor, walls and ceiling are made of. `sky` leaves the top open.
export const THEMES = [
  { name: 'salt', floor: MAT.slate, wall: MAT.salt, ceil: MAT.salt },
  { name: 'copper', floor: MAT.iron, wall: MAT.copper, ceil: MAT.iron },
  { name: 'hall', floor: MAT.mosaic, wall: MAT.plaster, ceil: MAT.planks },
  { name: 'reef', floor: MAT.coral, wall: MAT.coral, ceil: MAT.coral },
  { name: 'archive', floor: MAT.planks, wall: MAT.plaster, ceil: MAT.planks },
  { name: 'open', floor: MAT.slate, wall: MAT.salt, ceil: MAT.salt, sky: true },
  { name: 'vault', floor: MAT.mosaic, wall: MAT.salt, ceil: MAT.copper },
];
export const themeIndex = (name) => {
  const i = THEMES.findIndex((t) => t.name === name);
  if (i < 0) throw new Error(`Unknown theme ${name}`);
  return i;
};

export class Grid {
  constructor(w, h, d) {
    Object.assign(this, { w, h, d });
    this.solid = new Uint8Array(w * h * d).fill(1);
    this.theme = new Uint8Array(w * h * d);
    this.mat = new Uint8Array(w * h * d).fill(255); // 255: take it from the room
  }

  i(x, y, z) { return x + this.w * (z + this.d * y); }
  inside(x, y, z) { return x >= 0 && y >= 0 && z >= 0 && x < this.w && y < this.h && z < this.d; }
  isSolid(x, y, z) { return !this.inside(x, y, z) || this.solid[this.i(x, y, z)] === 1; }
  solidAt(x, y, z) { return this.isSolid(Math.floor(x), Math.floor(y / CY), Math.floor(z)); }

  fill(x, y, z, w, h, d, solid, value) {
    for (let cy = Math.round(y / CY); cy < Math.round((y + h) / CY); cy++)
      for (let cz = z; cz < z + d; cz++)
        for (let cx = x; cx < x + w; cx++) this.set(cx, cy, cz, solid, value);
  }

  set(cx, cy, cz, solid, value) {
    if (cx < 1 || cy < 1 || cz < 1 || cx >= this.w - 1 || cy >= this.h || cz >= this.d - 1)
      throw new Error(`Cell ${cx},${cy},${cz} is outside the level`);
    const i = this.i(cx, cy, cz);
    this.solid[i] = solid ? 1 : 0;
    if (solid) this.mat[i] = value; else this.theme[i] = value;
  }

  boxHits(x, y, z, r, h) {
    const y1 = Math.floor((y + h - 1e-4) / CY);
    const x0 = Math.floor(x - r), x1 = Math.floor(x + r), z0 = Math.floor(z - r), z1 = Math.floor(z + r);
    for (let cy = Math.floor((y + 1e-4) / CY); cy <= y1; cy++)
      for (let cz = z0; cz <= z1; cz++)
        for (let cx = x0; cx <= x1; cx++) if (this.isSolid(cx, cy, cz)) return true;
    return false;
  }

  // Walks the ray cell by cell. Returns the distance to the first solid cell and
  // the face it hit, or null when nothing is hit within max.
  raycast(ox, oy, oz, dx, dy, dz, max) {
    let cx = Math.floor(ox), cy = Math.floor(oy / CY), cz = Math.floor(oz);
    if (this.isSolid(cx, cy, cz)) return { dist: 0, nx: 0, ny: 1, nz: 0 };
    const sx = Math.sign(dx), sy = Math.sign(dy), sz = Math.sign(dz);
    const ix = sx ? Math.abs(1 / dx) : Infinity, iy = sy ? Math.abs(CY / dy) : Infinity, iz = sz ? Math.abs(1 / dz) : Infinity;
    let tx = sx ? (sx > 0 ? cx + 1 - ox : ox - cx) * ix : Infinity;
    let ty = sy ? (sy > 0 ? cy + 1 - oy / CY : oy / CY - cy) * iy : Infinity;
    let tz = sz ? (sz > 0 ? cz + 1 - oz : oz - cz) * iz : Infinity;
    for (;;) {
      let t, axis;
      if (tx <= ty && tx <= tz) { t = tx; tx += ix; cx += sx; axis = 0; }
      else if (ty <= tz) { t = ty; ty += iy; cy += sy; axis = 1; }
      else { t = tz; tz += iz; cz += sz; axis = 2; }
      if (t > max) return null;
      if (this.isSolid(cx, cy, cz))
        return { dist: t, nx: axis === 0 ? -sx : 0, ny: axis === 1 ? -sy : 0, nz: axis === 2 ? -sz : 0 };
    }
  }
}

// Breadth-first search over the cells a body can stand (or swim) in.
//   from: [cx, cy, cz]   opts.headroom: cells of clear height
//   opts.up: cells it can climb in one move   opts.water(cx,cy,cz): swimmable?
// (a swimmer can haul out one cell higher)
//   opts.blocked(cx,cy,cz): closed door?   opts.links: extra [from, to] moves
// Returns Map cell index -> previous cell index.
export function explore(grid, from, opts) {
  const { headroom = 4, up = 2, water = () => false, blocked = () => false, links = new Map(), limit = Infinity } = opts;
  const clear = (x, y, z) => {
    if (!grid.inside(x, y, z)) return false;
    for (let k = 0; k < headroom; k++) if (grid.isSolid(x, y + k, z) || blocked(x, y + k, z)) return false;
    return true;
  };
  const start = grid.i(...from), prev = new Map([[start, -1]]), queue = [start];
  const push = (x, y, z, p) => {
    const i = grid.i(x, y, z);
    if (!prev.has(i)) { prev.set(i, p); queue.push(i); }
  };
  const plane = grid.w * grid.d;
  for (let q = 0; q < queue.length && q < limit; q++) {
    const i = queue[q], y = Math.floor(i / plane), z = Math.floor((i % plane) / grid.w), x = i % grid.w;
    for (const t of links.get(i) || []) if (!prev.has(t)) { prev.set(t, i); queue.push(t); }
    const wet = water(x, y, z), stands = grid.isSolid(x, y - 1, z);
    if (wet) for (const dy of [1, -1]) if (clear(x, y + dy, z) && (water(x, y + dy, z) || dy < 0)) push(x, y + dy, z, i);
    if (!wet && !stands) { if (clear(x, y - 1, z)) push(x, y - 1, z, i); if (!links.has(i)) continue; }
    for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      for (let k = 0; k <= up + (wet ? 1 : 0); k++) {
        if (k && !clear(x, y + k, z)) break;
        if (!clear(x + dx, y + k, z + dz)) continue;
        push(x + dx, y + k, z + dz, i);
        break;
      }
    }
  }
  return prev;
}
