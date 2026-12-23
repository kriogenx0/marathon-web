// One lighting model for the whole game: baked light + a few moving lights,
// relief from the height in the texture, fog, and ripples of light under water.
import * as THREE from 'three';

export const MAX_LAMPS = 6;

const COMMON = /* glsl */`
  precision highp float; precision highp sampler3D;
  uniform sampler3D lightMap, fromMap; uniform vec3 levelSize, eye, fogColour; uniform float fogDensity, time;
  uniform vec4 lamps[${MAX_LAMPS}]; uniform vec3 lampColours[${MAX_LAMPS}]; uniform vec4 pools[4]; uniform vec2 poolTops[4]; uniform float underwater;
  vec3 baked(vec3 p) { return texture(lightMap, vec3(p.x, p.z, p.y) / levelSize.xzy).rgb; }
  vec3 bakedFrom(vec3 p) { return texture(fromMap, vec3(p.x, p.z, p.y) / levelSize.xzy).rgb * 2.0 - 1.0; }
  float poolDepth(vec3 p) {
    float d = 0.0;
    for (int i = 0; i < 4; i++) { vec4 q = pools[i]; if (p.x > q.x && p.x < q.x + q.z && p.z > q.y && p.z < q.y + q.w && p.y > poolTops[i].x) d = max(d, poolTops[i].y - p.y); }
    return d;
  }
  float ripple(vec3 p) {
    vec2 q = p.xz * 1.7 + p.y * 0.6; float t = time * 0.9;
    float a = sin(q.x + sin(q.y * 1.3 + t)) + sin(q.y * 1.1 - sin(q.x * 0.9 - t * 1.2)) + sin((q.x + q.y) * 0.8 + t * 0.7);
    return pow(1.0 - abs(a) / 3.0, 6.0);
  }
  vec3 finish(vec3 c, vec3 p) {
    float d = distance(p, eye), f = 1.0 - exp(-d * fogDensity * (1.0 + underwater * 4.0));
    c = mix(c, mix(fogColour, vec3(0.01, 0.1, 0.1), underwater), f);
    c = c * (2.51 * c + 0.03) / (c * (2.43 * c + 0.59) + 0.14);
    return pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
  }
`;

const VERT = /* glsl */`
  attribute vec4 tint; varying vec3 vPos, vNorm; varying vec4 vTint;
  uniform float sway, time; uniform mat4 lit;
  void main() {
    vec4 w = modelMatrix * vec4(position, 1.0);
    if (sway > 0.0) { float k = position.y * position.y * 0.05 * sway; w.x += sin(time * 1.1 + w.z + position.y) * k; w.z += cos(time * 0.8 + w.x + position.y) * k; }
    vPos = (lit * w).xyz; vNorm = normalize(mat3(lit) * mat3(modelMatrix) * normal); vTint = tint;
    gl_Position = projectionMatrix * viewMatrix * w;
  }
`;

const FRAG = /* glsl */`
  ${COMMON}
  uniform sampler2D map; uniform float flash, gloss, alpha; uniform vec3 glow;
  varying vec3 vPos, vNorm; varying vec4 vTint;
  void main() {
    vec3 n = normalize(vNorm), base = vTint.rgb; float shine = gloss;
    #ifdef TILED
      vec3 a = abs(n); vec2 uv; vec3 tx, ty;
      if (a.y > a.x && a.y > a.z) { uv = vPos.xz; tx = vec3(1, 0, 0); ty = vec3(0, 0, 1); }
      else if (a.x > a.z) { uv = vPos.zy; tx = vec3(0, 0, 1); ty = vec3(0, 1, 0); }
      else { uv = vPos.xy; tx = vec3(1, 0, 0); ty = vec3(0, 1, 0); }
      uv *= 0.5;
      vec4 t = texture2D(map, uv); float e = 1.0 / 200.0;
      vec2 g = vec2(texture2D(map, uv + vec2(e, 0)).a - t.a, texture2D(map, uv + vec2(0, e)).a - t.a);
      float fade = 1.0 / (1.0 + distance(vPos, eye) * 0.12);
      n = normalize(n - (tx * g.x + ty * g.y) * 2.6 * fade);
      base *= pow(t.rgb, vec3(2.2)) * (0.65 + 0.5 * t.a); shine *= t.a;
    #endif
    vec3 at = vPos + normalize(vNorm) * vec3(0.5, 0.26, 0.5), view = normalize(eye - vPos);
    vec3 light = baked(at), from = normalize(bakedFrom(at) + vec3(0.0, 0.001, 0.0));
    float k = dot(n, from), spec = pow(max(dot(n, normalize(from + view)), 0.0), 28.0);
    vec3 c = base * light * (0.5 + 0.62 * max(k, 0.0) + 0.12 * k) + light * spec * shine * 0.7;
    for (int i = 0; i < ${MAX_LAMPS}; i++) {
      vec3 l = lamps[i].xyz - vPos; float d = length(l), r = lamps[i].w; if (r <= 0.0 || d > r) continue;
      l /= d; float f = 1.0 - d / r; f *= f;
      c += lampColours[i] * f * (base * (0.25 + max(dot(n, l), 0.0)) + shine * pow(max(dot(n, normalize(l + view)), 0.0), 24.0) * 0.6);
    }
    float depth = poolDepth(vPos);
    if (depth > 0.0) { c = c * vec3(0.55, 0.85, 0.85) + base * vec3(0.25, 0.7, 0.65) * ripple(vPos) * (dot(light, vec3(0.4)) + 0.06) * (0.4 + max(n.y, 0.0)); }
    c += base * vTint.a * 2.6 + glow * base;
    c = mix(c, vec3(1.0, 0.85, 0.7), flash);
    gl_FragColor = vec4(finish(c, vPos), alpha);
  }
`;

const WATER_FRAG = /* glsl */`
  ${COMMON}
  varying vec3 vPos;
  float wave(vec2 p) { return sin(p.x * 1.3 + time * 0.9) * 0.4 + sin(p.y * 1.7 - time * 1.1 + p.x * 0.6) * 0.35 + sin((p.x + p.y) * 3.1 + time * 1.9) * 0.12 + sin(p.x * 5.3 - p.y * 4.1 + time * 2.3) * 0.07; }
  void main() {
    vec2 p = vPos.xz; float e = 0.05, h = wave(p);
    vec3 n = normalize(vec3(-(wave(p + vec2(e, 0)) - h) / e * 0.09, 1.0, -(wave(p + vec2(0, e)) - h) / e * 0.09));
    vec3 v = normalize(eye - vPos); if (v.y < 0.0) n = -n;
    vec3 light = baked(vPos + vec3(0, 0.5, 0)), from = normalize(bakedFrom(vPos + vec3(0, 0.5, 0)) + 0.001);
    float fres = 0.08 + 0.92 * pow(1.0 - max(dot(n, v), 0.0), 4.0), spec = pow(max(dot(n, normalize(from + v)), 0.0), 90.0);
    vec3 sky = baked(vPos + reflect(-v, n) * 3.0) * 0.5;
    vec3 c = mix(vec3(0.015, 0.16, 0.15) * (light + 0.15), sky, fres) + light * spec * 2.5;
    for (int i = 0; i < ${MAX_LAMPS}; i++) { vec3 l = lamps[i].xyz - vPos; float d = length(l), r = lamps[i].w; if (r > 0.0 && d < r) c += lampColours[i] * pow(1.0 - d / r, 2.0) * (0.1 + pow(max(dot(n, normalize(l / d + v)), 0.0), 60.0)); }
    gl_FragColor = vec4(finish(c, vPos), v.y < 0.0 ? 0.55 : mix(0.6, 0.94, fres));
  }
`;

const SKY_FRAG = /* glsl */`
  ${COMMON}
  varying vec3 vPos;
  float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5); }
  float vn(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
  void main() {
    vec3 d = normalize(vPos - eye); vec2 p = d.xz / max(d.y + 0.12, 0.05);
    float c = vn(p * 1.2 + time * 0.02) * 0.5 + vn(p * 2.7 - time * 0.03) * 0.3 + vn(p * 6.0) * 0.2;
    float moon = max(dot(d, normalize(vec3(-0.35, 0.75, -0.5))), 0.0);
    vec3 col = mix(vec3(0.02, 0.06, 0.075), vec3(0.16, 0.24, 0.25), smoothstep(0.35, 0.8, c));
    col += vec3(0.7, 0.75, 0.65) * (pow(moon, 40.0) * 0.35 * (0.4 + c) + smoothstep(0.9985, 0.9992, moon) * (1.0 - smoothstep(0.45, 0.7, c)));
    vec2 s = d.xz / (d.y + 0.3) * 60.0, sc = floor(s); float sh = hash(sc); col += smoothstep(0.12, 0.02, length(fract(s) - 0.5 - (vec2(hash(sc + 7.0), hash(sc + 3.0)) - 0.5) * 0.7)) * step(0.93, sh) * (sh - 0.9) * 9.0 * (1.0 - smoothstep(0.35, 0.5, c));
    float flashAt = step(0.985, hash(vec2(floor(time * 0.9), 3.0))) * fract(-time * 0.9); col += vec3(0.4, 0.5, 0.5) * flashAt * c;
    col = mix(vec3(0.05, 0.085, 0.095), col, smoothstep(0.0, 0.35, d.y));
    gl_FragColor = vec4(pow(col * 1.2, vec3(1.0 / 2.2)), 1.0);
  }
`;
const PLAIN_VERT = 'varying vec3 vPos; void main() { vec4 w = modelMatrix * vec4(position, 1.0); vPos = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }';

export function makeMaterials(textures) {
  const blank = () => new THREE.Vector4(0, 0, 0, 0);
  const shared = {
    lightMap: { value: null }, fromMap: { value: null }, levelSize: { value: new THREE.Vector3(1, 1, 1) }, eye: { value: new THREE.Vector3() },
    fogColour: { value: new THREE.Color() }, fogDensity: { value: 0.02 }, time: { value: 0 }, underwater: { value: 0 },
    lamps: { value: Array.from({ length: MAX_LAMPS }, blank) }, lampColours: { value: Array.from({ length: MAX_LAMPS }, () => new THREE.Vector3()) },
    pools: { value: Array.from({ length: 4 }, blank) }, poolTops: { value: Array.from({ length: 4 }, () => new THREE.Vector2(0, -99)) },
  };
  const own = (o = {}) => ({ ...shared, map: { value: null }, flash: { value: 0 }, gloss: { value: 0.25 }, alpha: { value: 1 }, sway: { value: 0 }, glow: { value: new THREE.Vector3() }, lit: { value: new THREE.Matrix4() }, ...o });
  const solid = (o, more = {}) => new THREE.ShaderMaterial({ vertexShader: VERT, fragmentShader: FRAG, uniforms: own(o), ...more });
  return {
    shared,
    tiled: textures.map((map, i) => solid({ map: { value: map }, gloss: { value: [0.25, 0.5, 0.15, 0.6, 0.4, 0.35, 0.2, 0.9, 0.15, 0.8][i] } }, { defines: { TILED: 1 } })),
    object: (o, more) => solid(o, more),
    water: new THREE.ShaderMaterial({ vertexShader: PLAIN_VERT, fragmentShader: WATER_FRAG, uniforms: shared, transparent: true, side: THREE.DoubleSide, depthWrite: false }),
    sky: new THREE.ShaderMaterial({ vertexShader: PLAIN_VERT, fragmentShader: SKY_FRAG, uniforms: shared, side: THREE.BackSide, depthWrite: false }),
  };
}
