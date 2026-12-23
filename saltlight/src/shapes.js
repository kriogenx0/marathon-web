// A small modelling kit: coloured primitives merged into single meshes.
import * as THREE from 'three';

export class Shape {
  constructor() { this.pos = []; this.nor = []; this.tint = []; this.idx = []; }

  // colour is a hex number; glow (0..1) makes it shine by itself.
  add(geo, colour, { at = [0, 0, 0], rot = [0, 0, 0], scale = [1, 1, 1], glow = 0 } = {}) {
    const m = new THREE.Matrix4().compose(new THREE.Vector3(...at), new THREE.Quaternion().setFromEuler(new THREE.Euler(...rot)), new THREE.Vector3(...(Array.isArray(scale) ? scale : [scale, scale, scale])));
    const nm = new THREE.Matrix3().getNormalMatrix(m), p = geo.attributes.position, n = geo.attributes.normal, v = new THREE.Vector3(), start = this.pos.length / 3;
    const c = new THREE.Color(colour); // stored linear
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(m); this.pos.push(v.x, v.y, v.z);
      v.fromBufferAttribute(n, i).applyMatrix3(nm).normalize(); this.nor.push(v.x, v.y, v.z);
      this.tint.push(c.r, c.g, c.b, glow);
    }
    const flip = m.determinant() < 0;
    const index = geo.index ? geo.index.array : Array.from({ length: p.count }, (_, i) => i);
    for (let i = 0; i < index.length; i += 3) this.idx.push(start + index[i], start + index[i + (flip ? 2 : 1)], start + index[i + (flip ? 1 : 2)]);
    return this;
  }
  box(w, h, d, colour, o) { return this.add(new THREE.BoxGeometry(w, h, d), colour, o); }
  ball(r, colour, o = {}) { return this.add(new THREE.SphereGeometry(r, o.seg || 14, o.rings || 10), colour, o); }
  dome(r, colour, o = {}) { return this.add(new THREE.SphereGeometry(r, 18, 9, 0, 6.2832, 0, o.arc || 1.57), colour, o); }
  tube(r0, r1, h, colour, o = {}) { return this.add(new THREE.CylinderGeometry(r1, r0, h, o.seg || 12, 1, !!o.open), colour, o); }
  ring(r, t, colour, o = {}) { return this.add(new THREE.TorusGeometry(r, t, o.sides || 8, o.seg || 20, o.arc || 6.2832), colour, o); }
  spin(points, colour, o = {}) { return this.add(new THREE.LatheGeometry(points.map(([x, y]) => new THREE.Vector2(x, y)), o.seg || 18), colour, o); }
  path(points, r, colour, o = {}) { return this.add(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map((p) => new THREE.Vector3(...p))), o.steps || 14, r, o.seg || 7), colour, o); }
  geometry() {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(this.pos, 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute(this.nor, 3));
    g.setAttribute('tint', new THREE.Float32BufferAttribute(this.tint, 4));
    g.setIndex(this.idx);
    return g;
  }
}
