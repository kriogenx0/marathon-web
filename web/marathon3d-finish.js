// What happens to the 3D picture between the engine's draws and the screen.
//
// The world is drawn into a picture of its own, together with how far away each
// point is, which way it faces, how polished it is and its bare colour. With
// those this adds light from shots and explosions, which walls and creatures
// block (ShotLights.cpp), reflections, and haze. The gun comes after that. Then
// bright things glow, the eye gets used to the dark and to the light, and what is
// too bright rolls off as on film.
//
// Devices that can't keep up get less of it, step by step (LEVELS).
// ?look=0 to ?look=3 in the address picks a step, for tests and comparisons.
import * as THREE from './vendor/three.module.min.js';

// Each step adds to the one before.
const LEVELS = { plain: 0, glow: 1, lights: 2, reflections: 3 };
const MOST_LIGHTS = 8, AROUND = 128, LIGHT_FLOATS = 7 + AROUND;
const GLOWS = 5; // each half as large as the one before

const VERTEX = `precision highp float;
in vec3 position;
out vec2 uv;
void main() { uv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }`;

const WORLD = `precision highp float;
precision highp sampler2D;
in vec2 uv;
out vec4 result;
uniform sampler2D picture, surfaces, colors, depths, soft, walls;
uniform mat4 unproject, project, toMap;
uniform vec4 view;       // where in the picture the world is, 0 to 1: from x, y; size
uniform vec2 size;       // of the picture, in pixels
uniform int count;       // of lights
uniform vec4 lightAt[${MOST_LIGHTS}];   // as the eye sees it; w: how far it reaches
uniform vec4 lightColor[${MOST_LIGHTS}];
uniform vec3 lightMap[${MOST_LIGHTS}];  // the same place on the map
uniform float hazy;
uniform float mirrors;   // 0 or 1
uniform float turn;      // differs from picture to picture

vec3 place(vec2 at, float depth) {
  vec4 p = unproject * vec4((at - view.xy) / view.zw * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
  return p.xyz / p.w;
}
vec3 facing(vec2 e) {
  e = e * 2.0 - 1.0;
  vec3 n = vec3(e, 1.0 - abs(e.x) - abs(e.y));
  float t = max(-n.z, 0.0);
  n.xy += vec2(n.x >= 0.0 ? -t : t, n.y >= 0.0 ? -t : t);
  return normalize(n);
}
float noise(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
vec3 seenAt(vec3 p) { // where on the picture, and how far
  vec4 c = project * vec4(p, 1.0);
  return vec3((c.xy / c.w * 0.5 + 0.5) * view.zw + view.xy, c.w);
}
float farAt(vec2 at) { return -place(at, textureLod(depths, at, 0.0).r).z; }
bool outside(vec2 at) { return any(lessThan(at, view.xy)) || any(greaterThan(at, view.xy + view.zw)); }

// Do the map's walls let this light come here?
float past_walls(int i, vec3 there) {
  vec2 d = there.xy - lightMap[i].xy;
  float around = fract(atan(d.y, d.x) / 6.2831853) * ${AROUND}.0, first = floor(around);
  float a = texelFetch(walls, ivec2(int(first), i), 0).r, b = texelFetch(walls, ivec2(int(first + 1.0) % ${AROUND}, i), 0).r;
  float far = length(d), wall = abs(a - b) < 400.0 ? mix(a, b, around - first) : (around - first < 0.5 ? a : b);
  return 1.0 - smoothstep(wall + 24.0, wall + 24.0 + 0.05 * far + 20.0, far);
}
// And what stands in the picture?
float past_things(vec3 p, vec3 way, float far, float dither) {
  const int STEPS = 14;
  float reach = min(far * 0.92, 900.0);
  for (int k = 0; k < STEPS; ++k) {
    float t = reach * (float(k) + 0.3 + dither) / float(STEPS);
    vec3 at = seenAt(p + way * t);
    if (at.z < 32.0 || outside(at.xy)) break;
    float behind = at.z - farAt(at.xy);
    if (behind > 10.0 + at.z * 0.006 && behind < 260.0) return 0.15;
  }
  return 1.0;
}

// What a ray meets on the picture. a: how sure that is.
vec4 mirrored(vec3 p, vec3 way, float rough, float dither) {
  float t = 24.0 + p.z * -0.01, last = 0.0;
  for (int k = 0; k < 26; ++k) {
    vec3 at = seenAt(p + way * t * (1.0 + 0.25 * (dither - 0.5)));
    if (at.z < 48.0 || outside(at.xy)) break;
    float behind = at.z - farAt(at.xy);
    if (behind > 0.0 && behind < max((t - last) * 1.6, 60.0)) {
      float near = last, far = t;
      for (int r = 0; r < 5; ++r) {
        float middle = (near + far) * 0.5;
        at = seenAt(p + way * middle);
        if (at.z > farAt(at.xy)) far = middle; else near = middle;
      }
      vec2 edge = min(at.xy - view.xy, view.xy + view.zw - at.xy) / view.zw;
      float sure = smoothstep(0.0, 0.09, min(edge.x, edge.y)) * (1.0 - smoothstep(6000.0, 14000.0, t));
      return vec4(min(textureLod(picture, at.xy, clamp(log2(1.0 + rough * 90.0 * sqrt(far / 1024.0)), 0.0, 5.0)).rgb, 1.2), sure);
    }
    last = t;
    t *= 1.27;
  }
  return vec4(0.0);
}

void main() {
  vec4 here = texture(picture, uv);
  vec3 color = here.rgb;
  float depth = texture(depths, uv).r;
  vec4 surface = texture(surfaces, uv), bare = texture(colors, uv);
  vec3 p = place(uv, depth);
  float far = length(p);
  vec3 eye = -p / far;
  float dither = fract(noise(gl_FragCoord.xy) + turn);
  bool solid = surface.a > 0.5;
  vec3 n = facing(surface.xy);
  float gloss = surface.b;

  if (solid && mirrors > 0.5 && gloss > 0.03) {
    float ndv = max(dot(n, eye), 0.0), edge = 1.0 - ndv;
    float amount = gloss * (0.3 + 0.7 * edge * edge * edge);
    vec4 image = mirrored(p + n * 6.0, reflect(-eye, n), 1.0 - gloss, dither);
    vec3 tinted = image.rgb * mix(vec3(1.0), bare.rgb / max(max(bare.r, max(bare.g, bare.b)), 0.05), 0.6);
    color = sqrt(color * color * (1.0 - 0.6 * amount * image.a) + tinted * tinted * amount * image.a);
  }

  vec3 falls = vec3(0.0), glints = vec3(0.0), floats = vec3(0.0);
  vec3 there = (toMap * vec4(p, 1.0)).xyz;
  for (int i = 0; i < count; ++i) {
    vec3 way = lightAt[i].xyz - p;
    float d = length(way), reach = lightAt[i].w;
    way /= d;
    // Light that the air between here and the eye sends on (the integral of 1 / distance squared).
    float along = dot(lightAt[i].xyz, -eye), off = sqrt(max(dot(lightAt[i].xyz, lightAt[i].xyz) - along * along, 400.0));
    float end = solid || bare.a > 0.01 ? far : 1e5;
    floats += lightColor[i].rgb * (atan((end - along) / off) - atan(-along / off)) / off * (1.0 - smoothstep(0.0, reach, off));
    if (!solid || d > reach) continue;
    float part = d / reach, falloff = (1.0 - part * part) * (1.0 - part * part) / (1.0 + 30.0 * part * part);
    float ndl = clamp(dot(n, way) * 0.9 + 0.1, 0.0, 1.0);
    if (ndl * falloff < 0.002) continue;
    float comes = past_walls(i, there);
    if (comes > 0.01) comes *= past_things(p + n * 8.0, way, d, dither);
    falls += lightColor[i].rgb * falloff * ndl * comes;
    float glint = pow(max(dot(n, normalize(way + eye)), 0.0), mix(12.0, 120.0, gloss));
    glints += lightColor[i].rgb * falloff * comes * glint * (0.03 + 0.5 * gloss);
  }
  color = sqrt(color * color + bare.rgb * bare.rgb * falls * 2.2 + glints);

  // The air takes on the colour of what is around, the more the farther one looks.
  float thick = (1.0 - exp(-far / 30000.0)) * hazy;
  if (bare.a > 0.01) {
    vec3 air = textureLod(soft, uv, 0.0).rgb;
    color = sqrt(mix(color * color, air * air, thick * 0.45));
  }
  color = sqrt(color * color + floats * 1.8 * hazy);
  result = vec4(color, 1.0);
}`;

const SMALLER = `precision highp float;
in vec2 uv;
out vec4 result;
uniform sampler2D from;
uniform vec2 texel;
uniform float first;
vec3 get(vec2 o) { return min(texture(from, uv + o * texel).rgb, 4.0); }
void main() {
  if (first > 0.5) { // only what is brighter than white glows
    vec3 all = vec3(0.0);
    for (int y = 0; y < 2; ++y) for (int x = 0; x < 2; ++x) { vec3 one = get(vec2(x, y) - 0.5); all += one * smoothstep(0.9, 1.3, max(one.r, max(one.g, one.b))); }
    result = vec4(all * 0.25, 1.0);
    return;
  }
  vec3 c = get(vec2(0.0)) * 0.25 + (get(vec2(-1.0)) + get(vec2(1.0)) + get(vec2(-1.0, 1.0)) + get(vec2(1.0, -1.0))) * 0.125
    + (get(vec2(0.0, -1.5)) + get(vec2(0.0, 1.5)) + get(vec2(-1.5, 0.0)) + get(vec2(1.5, 0.0))) * 0.0625;
  result = vec4(c, 1.0);
}`;
// The whole picture, blurred.
const SOFTER = `precision highp float;
in vec2 uv;
out vec4 result;
uniform sampler2D from;
void main() {
  vec3 sum = vec3(0.0);
  float all = 0.0;
  for (int y = -3; y <= 3; ++y) for (int x = -3; x <= 3; ++x) {
    float counts = exp(-float(x * x + y * y) * 0.18);
    sum += min(texture(from, uv + vec2(x, y) * 0.011).rgb, 1.0) * counts;
    all += counts;
  }
  result = vec4(sum / all, 1.0);
}`;
const LARGER = `precision highp float;
in vec2 uv;
out vec4 result;
uniform sampler2D from, same;
uniform vec2 texel;
vec3 get(vec2 o) { return texture(from, uv + o * texel).rgb; }
void main() {
  vec3 c = get(vec2(0.0)) * 0.25 + (get(vec2(1.0, 0.0)) + get(vec2(-1.0, 0.0)) + get(vec2(0.0, 1.0)) + get(vec2(0.0, -1.0))) * 0.125
    + (get(vec2(1.0)) + get(vec2(-1.0)) + get(vec2(1.0, -1.0)) + get(vec2(-1.0, 1.0))) * 0.0625;
  result = vec4(mix(texture(same, uv).rgb, c, 0.7), 1.0);
}`;
// How bright the picture is, as the eye is used to it by now.
const USED_TO = `precision highp float;
in vec2 uv;
out vec4 result;
uniform sampler2D from, before;
uniform float passed;  // seconds; less than 0 to start anew
void main() {
  float sum = 0.0, all = 0.0;
  for (int y = 0; y < 6; ++y) for (int x = 0; x < 8; ++x) {
    vec2 at = (vec2(x, y) + 0.5) / vec2(8.0, 6.0);
    float counts = 1.0 - 0.6 * length(at - 0.5);
    sum += counts * log(max(dot(texture(from, at).rgb, vec3(0.3, 0.6, 0.1)), 0.004));
    all += counts;
  }
  float now = sum / all, last = texture(before, vec2(0.5)).r;
  // It takes longer to get used to the dark.
  float speed = now > last ? 2.6 : 0.8;
  result = vec4(passed < 0.0 ? now : mix(last, now, 1.0 - exp(-passed * speed)), 0.0, 0.0, 1.0);
}`;
const LAST = `precision highp float;
in vec2 uv;
out vec4 result;
uniform sampler2D picture, glow, used;
uniform vec4 view;
uniform float strength, turn;
void main() {
  vec3 color = texture(picture, uv).rgb;
  vec3 spread = texture(glow, uv).rgb;
  color = sqrt(color * color + spread * spread * 4.0 * strength);
  float eye = clamp(exp((log(0.11) - texture(used, vec2(0.5)).r) * 0.22), 0.94, 1.3);
  color *= mix(1.0, eye, strength);
  // Like film: bright light rolls off instead of being cut.
  vec3 over = max(color - 0.86, 0.0);
  color = min(color, 0.86) + 0.14 * (1.0 - exp(-over / 0.14));
  vec2 from = (uv - view.xy) / view.zw - 0.5;
  color *= 1.0 - 0.2 * strength * dot(from, from);
  float grain = fract(sin(dot(gl_FragCoord.xy + turn * 211.0, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;
  result = vec4(color + grain * (1.0 / 255.0 + 0.012 * strength * (1.0 - color)), 1.0);
}`;

export function createFinish(renderer) {
  const gl = renderer.getContext();
  const float = gl.getExtension('EXT_color_buffer_float') || gl.getExtension('EXT_color_buffer_half_float');
  const info = gl.getExtension('WEBGL_debug_renderer_info');
  const emulated = /swiftshader|llvmpipe|software/i.test(info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : '');
  const asked = new URLSearchParams(location.search).get('look');
  const fixed = asked !== null && /^[0-3]$/.test(asked);
  let level = fixed ? Number(asked) : !float || emulated ? LEVELS.plain : window.marathonSaveMemory ? LEVELS.lights : LEVELS.reflections;

  const camera = new THREE.Camera(), scene = new THREE.Scene();
  const triangle = new THREE.BufferGeometry();
  triangle.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  const full = new THREE.Mesh(triangle);
  full.frustumCulled = false;
  scene.add(full);
  const pass = (fragmentShader, uniforms) => new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERTEX, fragmentShader,
    uniforms: Object.fromEntries(Object.entries(uniforms).map(([name, value]) => [name, { value }])),
    depthTest: false, depthWrite: false, blending: THREE.NoBlending });
  const vectors = (n, Type) => Array.from({ length: n }, () => new Type());

  const wallData = new Float32Array(AROUND * MOST_LIGHTS);
  const walls = new THREE.DataTexture(wallData, AROUND, MOST_LIGHTS, THREE.RedFormat, THREE.FloatType);
  const world = pass(WORLD, { picture: null, surfaces: null, colors: null, depths: null, soft: null, walls,
    unproject: new THREE.Matrix4(), project: new THREE.Matrix4(), toMap: new THREE.Matrix4(), view: new THREE.Vector4(0, 0, 1, 1), size: new THREE.Vector2(),
    count: 0, lightAt: vectors(MOST_LIGHTS, THREE.Vector4), lightColor: vectors(MOST_LIGHTS, THREE.Vector4), lightMap: vectors(MOST_LIGHTS, THREE.Vector3),
    hazy: 1, mirrors: 1, turn: 0 });
  const smaller = pass(SMALLER, { from: null, texel: new THREE.Vector2(), first: 0 });
  const softer = pass(SOFTER, { from: null });
  const larger = pass(LARGER, { from: null, same: null, texel: new THREE.Vector2() });
  const usedTo = pass(USED_TO, { from: null, before: null, passed: -1 });
  const last = pass(LAST, { picture: null, glow: null, used: null, view: world.uniforms.view.value, strength: 1, turn: 0 });

  const options = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, depthBuffer: false };
  let made = null; // the pictures, for one size and level
  const used = [0, 1].map(() => new THREE.WebGLRenderTarget(1, 1, { ...options, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }));
  let usedNow = 0, before = 0, frames = 0;

  function make(width, height) {
    if (made && made.width === width && made.height === height && made.level === level) return;
    if (made) for (const target of made.all) target.dispose();
    const rich = level >= LEVELS.lights;
    const first = new THREE.WebGLRenderTarget(width, height, { ...options, depthBuffer: true, count: rich ? 3 : 1,
      depthTexture: new THREE.DepthTexture(width, height, THREE.UnsignedIntType) });
    if (rich) for (const texture of first.textures.slice(1)) {
      texture.type = THREE.UnsignedByteType;
      texture.minFilter = texture.magFilter = THREE.NearestFilter;
    }
    if (level >= LEVELS.reflections) {
      first.textures[0].generateMipmaps = true;
      first.textures[0].minFilter = THREE.LinearMipmapLinearFilter;
    }
    const second = new THREE.WebGLRenderTarget(width, height, { ...options, depthBuffer: true });
    const sized = (k) => new THREE.WebGLRenderTarget(Math.max(1, width >> k), Math.max(1, height >> k), options);
    const down = [], up = [];
    for (let k = 1; k <= GLOWS; k++) down.push(sized(k));
    for (let k = 1; k < GLOWS; k++) up.push(sized(k));
    const soft = sized(3);
    made = { soft, width, height, level, first, second, down, up, all: [first, second, soft, ...down, ...up] };
    before = 0;
  }

  function run(material, target) {
    full.material = material;
    renderer.setRenderTarget(target);
    renderer.render(scene, camera);
  }

  const white = new THREE.DataTexture(new Uint8Array(4), 1, 1); // nothing
  white.needsUpdate = true;
  const inverse = new THREE.Matrix4(), matrix = new THREE.Matrix4(), point = new THREE.Vector3();

  // Steps down when pictures keep coming late.
  const waits = [];
  let lastDraw = 0;
  function keepUp(wanted) {
    const now = performance.now(), wait = now - lastDraw;
    lastDraw = now;
    if (fixed || level === LEVELS.plain || wait > 250 || document.hidden) { if (wait > 250) waits.length = 0; return; }
    waits.push(wait);
    if (waits.length < 120) return;
    const usual = waits.sort((a, b) => a - b)[60];
    waits.length = 0;
    if (usual > 1000 / Math.min(wanted || 60, 60) * 1.4) {
      level--;
      console.info(`marathon3d: pictures take ${usual.toFixed(0)} ms, so they get less finish (${level})`);
    }
  }

  let state = null; // of the picture being drawn
  return {
    get level() { return level; },
    // Where the world is to be drawn: null is the screen. seen: where GLCapture's World starts in f32.
    begin(width, height, f32, seen) {
      if (seen < 0) { state = null; return null; }
      keepUp(f32[seen + 36]);
      if (level === LEVELS.plain) { state = null; return null; }
      make(width, height);
      state = { f32, seen, plain: f32[seen + 34] > 0, world: true };
      return made.first;
    },
    // The world is drawn; what comes now is in front of it. Gives where that goes.
    worldDone(viewport) {
      if (!state?.world) return null;
      state.world = false;
      const { f32, seen, plain } = state, counts = new Uint32Array(f32.buffer, f32.byteOffset, f32.length), u = world.uniforms, { width, height, first, second } = made;
      u.picture.value = first.textures[0];
      u.surfaces.value = first.textures[1] ?? white;
      u.colors.value = first.textures[2] ?? white;
      u.depths.value = first.depthTexture;
      u.soft.value = before ? made.soft.texture : white;
      const at = viewport ?? [0, 0, width, height];
      u.view.value.set(at[0] / width, at[1] / height, at[2] / width, at[3] / height);
      u.size.value.set(width, height);
      matrix.fromArray(f32, seen + 2);
      u.toMap.value.copy(matrix).invert();
      u.project.value.fromArray(f32, seen + 18);
      u.unproject.value.copy(u.project.value).invert();
      const count = plain || level < LEVELS.lights ? 0 : Math.min(counts[seen + 37], MOST_LIGHTS);
      for (let k = 0; k < count; k++) {
        const o = seen + 38 + k * LIGHT_FLOATS;
        u.lightMap.value[k].fromArray(f32, o);
        point.fromArray(f32, o).applyMatrix4(matrix);
        u.lightAt.value[k].set(point.x, point.y, point.z, f32[o + 3]);
        u.lightColor.value[k].set(f32[o + 4], f32[o + 5], f32[o + 6], 0);
        wallData.set(f32.subarray(o + 7, o + 7 + AROUND), k * AROUND);
      }
      if (count) walls.needsUpdate = true;
      u.count.value = count;
      u.hazy.value = plain || f32[seen + 35] > 0 || !before ? 0 : 1; // a liquid has a fog of its own
      u.mirrors.value = plain || level < LEVELS.reflections ? 0 : 1;
      u.turn.value = (frames * 0.61803) % 1;
      run(world, second);
      return second;
    },
    end(viewport) {
      if (!state) return;
      if (state.world) this.worldDone(viewport);
      const { second, down, up } = made, now = performance.now();
      softer.uniforms.from.value = second.texture;
      run(softer, made.soft);
      let from = second.texture;
      for (const target of down) {
        smaller.uniforms.first.value = from === second.texture ? 1 : 0;
        smaller.uniforms.from.value = from;
        smaller.uniforms.texel.value.set(1 / from.image.width, 1 / from.image.height);
        run(smaller, target);
        from = target.texture;
      }
      usedTo.uniforms.from.value = made.soft.texture;
      usedTo.uniforms.before.value = used[usedNow].texture;
      usedTo.uniforms.passed.value = before && now - before < 2000 ? (now - before) / 1000 : -1;
      usedNow = 1 - usedNow;
      run(usedTo, used[usedNow]);
      for (let k = up.length - 1; k >= 0; k--) {
        larger.uniforms.from.value = from;
        larger.uniforms.same.value = down[k].texture;
        larger.uniforms.texel.value.set(1 / from.image.width, 1 / from.image.height);
        run(larger, up[k]);
        from = up[k].texture;
      }
      last.uniforms.picture.value = second.texture;
      last.uniforms.glow.value = from;
      last.uniforms.used.value = used[usedNow].texture;
      last.uniforms.strength.value = state.plain ? 0 : 1;
      last.uniforms.turn.value = (frames++ * 0.61803) % 1;
      before = now;
      run(last, null);
      state = null;
    },
  };
}
