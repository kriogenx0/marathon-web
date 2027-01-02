// The three.js renderer for the 3D view.
//
// The engine still decides everything that is drawn: its shader renderer
// runs as usual, and GLCapture.cpp records each draw with the OpenGL state it
// would have used. This file draws that recording with three.js, using the
// engine's own GLSL shaders (Source_Files/RenderMain/Shaders), translated
// from desktop GLSL 1.20 to WebGL 2. The engine's canvas, now transparent over
// the 3D view, sits on top with the HUD, menus and terminals.
//
// The frame layout below must match GLCapture.cpp.
import * as THREE from './vendor/three.module.min.js';
import { createFinish } from './marathon3d-finish.js';

const HEADER = 280;
const VERTEX_FLOATS = 22;
const CMD_DRAW = 1, CMD_CLEAR = 2, CMD_WORLD = 3;
const KIND_TRIANGLES = 0;
const H = {
  len: 1, kind: 2, shader: 3,
  blendOn: 4, blendSrc: 5, blendDst: 6, alphaOn: 7, alphaFunc: 8, alphaRef: 9,
  depthTest: 10, depthMask: 11, depthFunc: 12, cullOn: 13, cullMode: 14, frontFace: 15,
  clip0On: 16, clip1On: 17, clip0: 18, clip1: 22,
  tex0: 26, tex2D: 27, tex1: 28, xor: 29,
  mv: 30, p: 46, texMat: 62, color: 78, normal: 82, tex1Const: 85,
  fogColor: 89, fogStart: 93, fogEnd: 94, fogDensity: 95,
  uniforms: 96, mat4: 140, tint: 156, flashAt: 160, flashColor: 164, woundThin: 168, woundThick: 172, wounds: 176, walls: 224,
  mode: 248, count: 249, colorArray: 250, viewport: 251, tex2: 255, around: 256,
};
// Shader::UniformName order in OGL_Shader.h.
const UNIFORMS = ['texture0', 'texture1', 'texture2', 'texture3', 'time', 'pulsate', 'wobble', 'flare',
  'bloomScale', 'bloomShift', 'repeat', 'offsetx', 'offsety', 'pass', 'fogMix', 'visibility',
  'transferFadeOut', 'depth', 'strictDepthMode', 'glow', 'landscapeInverseMatrix', 'scalex', 'scaley',
  'yaw', 'pitch', 'selfLuminosity', 'gammaAdjust', 'logicalWidth', 'logicalHeight', 'pixelWidth',
  'pixelHeight', 'fogMode', 'light', 'fire', 'effect', 'tint', 'poseMix', 'flashAt', 'flashColor', 'woundThin', 'woundThick', 'wounds', 'walls', 'around'];
const VECTORS = ['tint', 'flashAt', 'flashColor', 'woundThin', 'woundThick'];
const WOUND_FLOATS = 48;
const WALL_FLOATS = 24;
const AROUND_FLOATS = 24;
const UNIFORM_INDEX = Object.fromEntries(UNIFORMS.map((n, i) => [n, i]));
const FIXED_FUNCTION = -1;

const GL_BLEND = {
  0: THREE.ZeroFactor, 1: THREE.OneFactor,
  0x300: THREE.SrcColorFactor, 0x301: THREE.OneMinusSrcColorFactor,
  0x302: THREE.SrcAlphaFactor, 0x303: THREE.OneMinusSrcAlphaFactor,
  0x304: THREE.DstAlphaFactor, 0x305: THREE.OneMinusDstAlphaFactor,
  0x306: THREE.DstColorFactor, 0x307: THREE.OneMinusDstColorFactor,
  0x308: THREE.SrcAlphaSaturateFactor,
};
const GL_DEPTH = {
  0x200: THREE.NeverDepth, 0x201: THREE.LessDepth, 0x202: THREE.EqualDepth, 0x203: THREE.LessEqualDepth,
  0x204: THREE.GreaterDepth, 0x205: THREE.NotEqualDepth, 0x206: THREE.GreaterEqualDepth, 0x207: THREE.AlwaysDepth,
};
const GL_WRAP = { 0x2901: THREE.RepeatWrapping, 0x812F: THREE.ClampToEdgeWrapping, 0x8370: THREE.MirroredRepeatWrapping, 0x2900: THREE.ClampToEdgeWrapping, 0x812D: THREE.ClampToEdgeWrapping };
const GL_FILTER = {
  0x2600: THREE.NearestFilter, 0x2601: THREE.LinearFilter,
  0x2700: THREE.NearestMipmapNearestFilter, 0x2701: THREE.LinearMipmapNearestFilter,
  0x2702: THREE.NearestMipmapLinearFilter, 0x2703: THREE.LinearMipmapLinearFilter,
};

// Desktop GLSL 1.20 with the fixed-function built-ins, as Aleph One writes
// it, becomes GLSL ES 3.00: the built-ins turn into attributes and uniforms
// that each draw fills from its recorded OpenGL state.
const VERTEX_PRELUDE = `precision highp float;
precision highp int;
in vec3 position;
in vec4 aTex0;
in vec4 aTex1;
in vec4 aTex2;
in vec3 aNormal;
in vec4 aColor;
uniform mat4 uMV;
uniform mat4 uP;
uniform mat4 uMVInv;
uniform mat3 uNormalMatrix;
uniform mat4 uTexMat[1];
uniform vec4 uColor;
uniform float uColorArray;
struct M3DFog { vec4 color; float start; float end; float density; float scale; };
uniform M3DFog uFog;
out vec4 vTexCoord0;
out vec4 vClipVertex;
#define attribute in
#define varying out
#define gl_Vertex vec4(position, 1.0)
#define gl_MultiTexCoord0 aTex0
#define gl_MultiTexCoord1 aTex1
#define gl_MultiTexCoord2 aTex2
#define gl_Normal aNormal
#define gl_Color (uColorArray > 0.5 ? aColor : uColor)
#define gl_ModelViewMatrix uMV
#define gl_ProjectionMatrix uP
#define gl_ModelViewProjectionMatrix (uP * uMV)
#define gl_ModelViewMatrixInverse uMVInv
#define gl_NormalMatrix uNormalMatrix
#define gl_TextureMatrix uTexMat
#define gl_ClipVertex vClipVertex
#define gl_Fog uFog
#define texture2D texture
`;
const FRAGMENT_PRELUDE = `precision highp float;
precision highp int;
struct M3DFog { vec4 color; float start; float end; float density; float scale; };
uniform M3DFog uFog;
uniform vec4 uClip0;
uniform vec4 uClip1;
uniform vec2 uClipOn;
uniform vec3 uAlpha; // test on, function, reference
in vec4 vTexCoord0;
in vec4 vClipVertex;
layout(location = 0) out vec4 m3dFragColor;
#define varying in
#define gl_FragColor m3dFragColor
#define gl_Fog uFog
#define texture2D texture
`;
// Only for what marathon3d-finish.js goes on with: without it, slow machines are spared the work.
const FINISHED = `// What marathon3d-finish.js goes by: which way the surface faces and how polished it is, and its bare colour.
layout(location = 1) out vec4 m3dSurface;
layout(location = 2) out vec4 m3dBare;
#define FINISHED
uniform float relief; // 0: walls are flat
uniform vec3 eyeAt;   // on the map
#ifdef RAISED
// A wall whose picture stands out of it. What is drawn is the box that its highest parts reach;
// where a ray that enters the box meets the wall is found here.
uniform mat4 uMV, uP, uTexMat[1];
uniform vec3 boxAt, boxAlong, boxOut; // a corner of the wall, and which way it goes and faces
uniform vec4 boxEnds;                 // from and to along it, and from and to upward
uniform float boxHigh;
uniform vec2 boxUv, boxUvAlong, boxUvUp;
#endif
void finish(vec3 n, float polish, vec3 bare, float covers) {
  n /= abs(n.x) + abs(n.y) + abs(n.z);
  vec2 e = n.z >= 0.0 ? n.xy : (1.0 - abs(n.yx)) * vec2(n.x >= 0.0 ? 1.0 : -1.0, n.y >= 0.0 ? 1.0 : -1.0);
  m3dSurface = vec4(e * 0.5 + 0.5, polish, covers);
  m3dBare = vec4(bare, covers);
}
`;
const BOX = { boxAt: THREE.Vector3, boxAlong: THREE.Vector3, boxOut: THREE.Vector3, boxEnds: THREE.Vector4, boxHigh: null, boxUv: THREE.Vector2, boxUvAlong: THREE.Vector2, boxUvUp: THREE.Vector2 };
const BOX_VERTICES = 30;
const FIXED_VERTEX = `varying vec4 vertexColor;
void main(void) {
  gl_Position = gl_ModelViewProjectionMatrix * gl_Vertex;
  gl_TexCoord[0] = gl_TextureMatrix[0] * gl_MultiTexCoord0;
  vertexColor = gl_Color;
}`;
const FIXED_FRAGMENT = `uniform sampler2D texture0;
uniform float uTextured;
varying vec4 vertexColor;
void main(void) {
  vec4 c = vertexColor;
  if (uTextured > 0.5) c *= texture2D(texture0, gl_TexCoord[0].xy);
  gl_FragColor = c;
}`;

function translate(source, stage, finished, raised) {
  let s = source
    .replace(/#version[^\n]*\n/g, '')
    .replace(/gl_TexCoord\s*\[\s*0\s*\]/g, 'vTexCoord0')
    .replace(/\bround\s*\(/g, 'm3d_round(') // a built-in in GLSL ES 3.00
    .replace(/\bvoid\s+main\s*\(\s*(void)?\s*\)/, 'void m3d_main()');
  if (stage === 'vertex') {
    return VERTEX_PRELUDE + s + `
void main() {
  vTexCoord0 = vec4(0.0, 0.0, 0.0, 1.0);
  vClipVertex = uMV * vec4(position, 1.0);
  m3d_main();
}`;
  }
  return (raised ? '#define RAISED\n' : '') + FRAGMENT_PRELUDE + (finished ? FINISHED : '') + s + `
bool m3d_alpha(float a) {
  int f = int(uAlpha.y + 0.5) - 512; // GL_NEVER
  if (f == 0) return false;
  if (f == 1) return a < uAlpha.z;
  if (f == 2) return a == uAlpha.z;
  if (f == 3) return a <= uAlpha.z;
  if (f == 4) return a > uAlpha.z;
  if (f == 5) return a != uAlpha.z;
  if (f == 6) return a >= uAlpha.z;
  return true;
}
void main() {
${finished ? '  m3dSurface = m3dBare = vec4(0.0);' : ''}
  if (uClipOn.x > 0.5 && dot(uClip0, vClipVertex) < 0.0) discard;
  if (uClipOn.y > 0.5 && dot(uClip1, vClipVertex) < 0.0) discard;
  m3d_main();
  if (uAlpha.x > 0.5 && !m3d_alpha(m3dFragColor.a)) discard;
}`;
}

function uniformsOf(source) {
  const names = new Set();
  for (const m of source.matchAll(/uniform\s+\w+\s+(\w+)\s*(?:\[\w+\])?\s*;/g)) names.add(m[1]);
  return names;
}

// Works out how high a wall stands at each place from which way its map says that it faces, and
// puts that in the map's alpha, 255 for the highest. The pictures repeat, so a Fourier
// transform finds the heights that fit best (Frankot and Chellappa).
const HEIGHTS = 256;
function fourier(re, im, n, step, from, back) {
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      const a = from + i * step, b = from + j * step;
      [re[a], re[b]] = [re[b], re[a]];
      [im[a], im[b]] = [im[b], im[a]];
    }
  }
  for (let size = 2; size <= n; size <<= 1) {
    const angle = (back ? 2 : -2) * Math.PI / size, half = size >> 1;
    for (let k = 0; k < half; k++) {
      const c = Math.cos(angle * k), s = Math.sin(angle * k);
      for (let i = k; i < n; i += size) {
        const a = from + i * step, b = a + half * step;
        const x = re[b] * c - im[b] * s, y = re[b] * s + im[b] * c;
        re[b] = re[a] - x; im[b] = im[a] - y; re[a] += x; im[a] += y;
      }
    }
  }
}
function withHeights(map, width, height) {
  const n = HEIGHTS;
  if (width < n || height < n || width % n || height % n) return { map, heights: null };
  const out = new Uint8Array(map), bx = width / n, by = height / n;
  // The slopes along x and y, as the two parts of one number.
  const re = new Float32Array(n * n), im = new Float32Array(n * n);
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const p = (y * width + x) * 4, q = Math.floor(y / by) * n + Math.floor(x / bx);
    const nx = map[p] / 127.5 - 1, ny = map[p + 1] / 127.5 - 1, nz = Math.sqrt(Math.max(0.05, 1 - nx * nx - ny * ny));
    re[q] -= nx / nz; im[q] += ny / nz;
  }
  for (let y = 0; y < n; y++) fourier(re, im, n, 1, y * n, false);
  for (let x = 0; x < n; x++) fourier(re, im, n, n, x, false);
  const hr = new Float32Array(n * n), hi = new Float32Array(n * n);
  // The engine keeps some pictures lying on their side. Real heights tell which: going round
  // any loop on them ends at the height it started from.
  const fit = [0, 0];
  for (const heights of [false, true]) for (let v = 0; v < n; v++) for (let u = 0; u < n; u++) {
    const fu = u < n / 2 ? u : u - n, fv = v < n / 2 ? v : v - n, q = v * n + u, m = ((n - v) % n) * n + (n - u) % n;
    const all = fu * fu + fv * fv;
    if (all < 6) continue; // broad swells would only bend the wall
    // Take the two transforms apart again.
    const pr = (re[q] + re[m]) / 2, pi = (im[q] - im[m]) / 2, qr = (im[q] + im[m]) / 2, qi = (re[m] - re[q]) / 2;
    if (!heights) {
      fit[0] += ((fv * pr - fu * qr) ** 2 + (fv * pi - fu * qi) ** 2) / all;
      fit[1] += ((fv * qr - fu * pr) ** 2 + (fv * qi - fu * pi) ** 2) / all;
      continue;
    }
    const lies = fit[1] < fit[0];
    const a = lies ? fu * qr + fv * pr : fu * pr + fv * qr, b = lies ? fu * qi + fv * pi : fu * pi + fv * qi;
    const soft = Math.exp(-all / 2600) / all; // without the grain, which would fray the edges
    hr[q] = b * soft; hi[q] = -a * soft; // divided by i
  }
  for (let y = 0; y < n; y++) fourier(hr, hi, n, 1, y * n, true);
  for (let x = 0; x < n; x++) fourier(hr, hi, n, n, x, true);
  const sorted = hr.slice().sort(), low = sorted[Math.floor(n * n * 0.02)], high = Math.max(sorted[Math.floor(n * n * 0.9)], low + 1e-6);
  for (let y = 0; y < height; y++) for (let x = 0; x < width; x++) {
    const fx = (x + 0.5) / bx - 0.5 + n, fy = (y + 0.5) / by - 0.5 + n, x0 = Math.floor(fx), y0 = Math.floor(fy), ax = fx - x0, ay = fy - y0;
    const at = (i, j) => hr[((y0 + j) % n) * n + (x0 + i) % n];
    const h = (at(0, 0) * (1 - ax) + at(1, 0) * ax) * (1 - ay) + (at(0, 1) * (1 - ax) + at(1, 1) * ax) * ay;
    out[(y * width + x) * 4 + 3] = Math.max(0, Math.min(255, (h - low) / (high - low) * 255));
  }
  // The same heights for the page to look up.
  const kept = new Uint8Array(n * n);
  for (let q = 0; q < n * n; q++) kept[q] = Math.max(0, Math.min(255, (hr[q] - low) / (high - low) * 255));
  return { map: out, heights: kept };
}

export function createRenderer(engineCanvas, textureMirror) {
  const canvas = document.createElement('canvas');
  canvas.id = 'canvas3d';
  canvas.setAttribute('aria-hidden', 'true');
  Object.assign(canvas.style, {
    position: 'absolute', inset: '0', width: '100%', height: '100%', objectFit: 'contain',
    // On phones the picture has fewer pixels than the screen: smooth it.
    imageRendering: window.marathonSaveMemory ? 'auto' : 'pixelated', pointerEvents: 'none', background: '#000',
  });
  engineCanvas.parentNode.insertBefore(canvas, engineCanvas);
  engineCanvas.style.position = 'relative';
  engineCanvas.style.background = 'transparent';

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: 'high-performance' });
  renderer.setPixelRatio(1);
  renderer.autoClear = false;
  renderer.sortObjects = false;
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  const finish = createFinish(renderer);
  const camera = new THREE.Camera();
  const scene = new THREE.Scene();
  scene.matrixWorldAutoUpdate = false;

  const shaders = new Map();     // engine shader type -> { vert, frag, uniforms }
  const materials = new Map();   // state key -> material
  const textures = new Map();    // WebGLTexture -> { texture, version }
  const buffers = new Map();     // buffer id -> { bytes, views: Map(type -> typed array), shared: Map(key -> what three.js uploads) }
  const bufferGeometries = new Map();
  const meshes = [];
  const triGeometries = [];
  let vertexData = new Float32Array(VERTEX_FLOATS * 4096);
  let vertexBuffer = makeVertexBuffer(vertexData);
  let stats = { draws: 0, segments: 0, frames: 0 };
  let frames = 0; // 3D frames drawn since the start
  const errors = new Set();

  // What WebGL reads from a unit with no usable texture: opaque black. A model
  // with no glow map must not glow.
  const black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
  black.needsUpdate = true;

  function makeVertexBuffer(data) {
    const ib = new THREE.InterleavedBuffer(data, VERTEX_FLOATS);
    ib.setUsage(THREE.DynamicDrawUsage);
    return {
      ib,
      attributes: {
        position: new THREE.InterleavedBufferAttribute(ib, 3, 0),
        aTex0: new THREE.InterleavedBufferAttribute(ib, 4, 3),
        aTex1: new THREE.InterleavedBufferAttribute(ib, 4, 7),
        aTex2: new THREE.InterleavedBufferAttribute(ib, 4, 11),
        aNormal: new THREE.InterleavedBufferAttribute(ib, 3, 15),
        aColor: new THREE.InterleavedBufferAttribute(ib, 4, 18),
      },
    };
  }

  function triGeometry(i) {
    let g = triGeometries[i];
    if (!g || g.userData.buffer !== vertexBuffer) {
      g = new THREE.BufferGeometry();
      for (const [name, attr] of Object.entries(vertexBuffer.attributes)) g.setAttribute(name, attr);
      g.userData.buffer = vertexBuffer;
      triGeometries[i] = g;
    }
    return g;
  }

  function shader(type, vert, frag) {
    shaders.set(type, { vert, frag, bends: /LIES_ON_RAISED_WALLS/.test(vert), uniforms: new Set([...uniformsOf(vert), ...uniformsOf(frag)]) });
    for (const [key, m] of materials) if (m.userData.shaderType === type) { m.dispose(); materials.delete(key); }
  }

  function buffer(id, bytes) {
    if (buffers.has(id)) for (const [key, g] of bufferGeometries) if (g.userData.ids.includes(id)) {
      // three.js frees what the geometry holds. Other geometries still use its other buffers.
      for (const name of Object.keys(g.attributes)) if (g.userData.from[name] !== id) g.deleteAttribute(name);
      if (g.userData.indexId !== id) g.setIndex(null);
      g.dispose();
      bufferGeometries.delete(key);
    }
    if (bytes) buffers.set(id, { bytes, views: new Map(), shared: new Map() });
    else buffers.delete(id);
  }

  function material(f, i, shaderType, raised) {
    const finished = finish.level > 0;
    const side = raised || !f.u32[i + H.cullOn] ? THREE.DoubleSide
      : ((f.u32[i + H.frontFace] === 0x900) === (f.u32[i + H.cullMode] === 0x405)) ? THREE.BackSide : THREE.FrontSide;
    const blendOn = f.u32[i + H.blendOn];
    const key = [shaderType, blendOn, blendOn ? f.u32[i + H.blendSrc] : 0, blendOn ? f.u32[i + H.blendDst] : 0,
      f.u32[i + H.depthTest], f.u32[i + H.depthMask], f.u32[i + H.depthFunc], side, finished, raised].join('|');
    let m = materials.get(key);
    if (m) return m;

    const src = shaders.get(shaderType) || { vert: FIXED_VERTEX, frag: FIXED_FRAGMENT, uniforms: new Set(['texture0']) };
    const uniforms = {
      uMV: { value: new THREE.Matrix4() }, uP: { value: new THREE.Matrix4() },
      uMVInv: { value: new THREE.Matrix4() }, uNormalMatrix: { value: new THREE.Matrix3() },
      uTexMat: { value: [new THREE.Matrix4()] }, uColor: { value: new THREE.Vector4(1, 1, 1, 1) },
      uColorArray: { value: 0 }, uTextured: { value: 0 },
      uFog: { value: { color: new THREE.Vector4(), start: 0, end: 1, density: 0, scale: 1 } },
      uClip0: { value: new THREE.Vector4() }, uClip1: { value: new THREE.Vector4() },
      uClipOn: { value: new THREE.Vector2() }, uAlpha: { value: new THREE.Vector3() },
      relief: { value: 0 }, eyeAt: { value: new THREE.Vector3() },
    };
    if (raised) for (const [name, Type] of Object.entries(BOX)) uniforms[name] = { value: Type ? new Type() : 0 };
    for (const name of src.uniforms) {
      if (name === 'texture0' || name === 'texture1' || name === 'texture2') uniforms[name] = { value: black };
      else if (name === 'landscapeInverseMatrix') uniforms[name] = { value: new THREE.Matrix4() };
      else if (VECTORS.includes(name)) uniforms[name] = { value: new THREE.Vector4() };
      else if (name === 'wounds') uniforms[name] = { value: new Float32Array(WOUND_FLOATS) };
      else if (name === 'walls') uniforms[name] = { value: new Float32Array(WALL_FLOATS) };
      else if (name === 'around') uniforms[name] = { value: new Float32Array(AROUND_FLOATS) };
      else if (name in UNIFORM_INDEX) uniforms[name] = { value: 0 };
    }
    m = new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: translate(src.vert, 'vertex'),
      fragmentShader: translate(src.frag, 'fragment', finished, raised),
      uniforms,
      transparent: true, // one draw list, kept in the engine's order
      depthTest: !!f.u32[i + H.depthTest],
      depthWrite: !!f.u32[i + H.depthMask],
      depthFunc: GL_DEPTH[f.u32[i + H.depthFunc]] ?? THREE.LessDepth,
      side,
    });
    if (blendOn) {
      m.blending = THREE.CustomBlending;
      m.blendEquation = THREE.AddEquation;
      m.blendSrc = GL_BLEND[f.u32[i + H.blendSrc]] ?? THREE.OneFactor;
      m.blendDst = GL_BLEND[f.u32[i + H.blendDst]] ?? THREE.ZeroFactor;
    } else {
      m.blending = THREE.NoBlending;
    }
    m.defaultAttributeValues = { aTex0: [0, 0, 0, 1], aTex1: [0, 0, 0, 1], aTex2: [0, 0, 0, 1], aNormal: [0, 0, 1], aColor: [1, 1, 1, 1] };
    m.userData.shaderType = shaderType;
    m.userData.raised = finish.level >= 3 && src.uniforms.has('texture2'); // only walls have both pictures
    m.userData.uniformNames = [...src.uniforms].filter((n) => n in UNIFORM_INDEX);
    materials.set(key, m);
    return m;
  }

  function threeTexture(GL, name, raised) {
    if (!name) return black;
    const glTex = GL.textures[name];
    if (!glTex) return black;
    const e = textureMirror.get(glTex);
    if (!e || !e.width) return black;
    const t = textures.get(glTex);
    if (t && t.version === e.version) return t.texture;
    const data = textureMirror.pixels(glTex);
    if (!data) return black;
    if (t) t.texture.dispose();
    const { map, heights } = raised ? withHeights(toRGBA(e), e.width, e.height) : { map: toRGBA(e), heights: null };
    const tex = new THREE.DataTexture(map, e.width, e.height, THREE.RGBAFormat, THREE.UnsignedByteType);
    tex.wrapS = GL_WRAP[e.params[0x2802]] ?? THREE.RepeatWrapping;
    tex.wrapT = GL_WRAP[e.params[0x2803]] ?? THREE.RepeatWrapping;
    tex.magFilter = GL_FILTER[e.params[0x2800]] ?? THREE.LinearFilter;
    tex.minFilter = GL_FILTER[e.params[0x2801]] ?? THREE.NearestMipmapLinearFilter;
    tex.generateMipmaps = tex.minFilter !== THREE.NearestFilter && tex.minFilter !== THREE.LinearFilter;
    tex.unpackAlignment = 1;
    tex.flipY = false;
    tex.needsUpdate = true;
    const version = e.version;
    // Once the graphics card has it, the copies in the page's memory can go.
    tex.onUpdate = () => {
      tex.onUpdate = null;
      tex.image.data = null;
      textureMirror.release(glTex, version);
    };
    textures.set(glTex, { texture: tex, version, heights });
    return tex;
  }

  // The engine deleted a texture.
  function forget(glTex) {
    const t = textures.get(glTex);
    if (!t) return;
    t.texture.dispose();
    textures.delete(glTex);
  }

  // The pixels of a texture that only the graphics card still has.
  let readFrom = null;
  function read(glTex) {
    const t = textures.get(glTex);
    const webglTexture = t && renderer.properties.get(t.texture).__webglTexture;
    if (!webglTexture) return null;
    const { width, height } = t.texture.image;
    const gl = renderer.getContext();
    const pixels = new Uint8Array(width * height * 4);
    readFrom ??= gl.createFramebuffer();
    const before = gl.getParameter(gl.READ_FRAMEBUFFER_BINDING);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, readFrom);
    gl.framebufferTexture2D(gl.READ_FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, webglTexture, 0);
    gl.readPixels(0, 0, width, height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
    gl.framebufferTexture2D(gl.READ_FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, null, 0);
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, before);
    return pixels;
  }

  // Everything becomes 8-bit RGBA, as WebGL 2 dropped luminance formats.
  function toRGBA(e) {
    const n = e.width * e.height, src = e.data;
    if (e.format === 0x1908 && e.type === 0x1401) return src;
    const out = new Uint8Array(n * 4);
    if (e.type !== 0x1401) {
      const v = new Uint16Array(src.buffer, src.byteOffset, n);
      for (let p = 0; p < n; p++) {
        const x = v[p], q = p * 4;
        if (e.type === 0x8033) { out[q] = (x >> 12) * 17; out[q + 1] = ((x >> 8) & 15) * 17; out[q + 2] = ((x >> 4) & 15) * 17; out[q + 3] = (x & 15) * 17; }
        else if (e.type === 0x8034) { out[q] = (x >> 11) * 255 / 31; out[q + 1] = ((x >> 6) & 31) * 255 / 31; out[q + 2] = ((x >> 1) & 31) * 255 / 31; out[q + 3] = (x & 1) * 255; }
        else { out[q] = (x >> 11) * 255 / 31; out[q + 1] = ((x >> 5) & 63) * 255 / 63; out[q + 2] = (x & 31) * 255 / 31; out[q + 3] = 255; }
      }
      return out;
    }
    for (let p = 0; p < n; p++) {
      const q = p * 4;
      switch (e.format) {
        case 0x1907: out[q] = src[p * 3]; out[q + 1] = src[p * 3 + 1]; out[q + 2] = src[p * 3 + 2]; out[q + 3] = 255; break;
        case 0x190A: out[q] = out[q + 1] = out[q + 2] = src[p * 2]; out[q + 3] = src[p * 2 + 1]; break;
        case 0x1909: out[q] = out[q + 1] = out[q + 2] = src[p]; out[q + 3] = 255; break;
        default: out[q + 3] = src[p]; // ALPHA
      }
    }
    return out;
  }

  function bufferView(id, glType) {
    const b = buffers.get(id);
    if (!b) return null;
    let v = b.views.get(glType);
    if (!v) {
      const bytes = b.bytes;
      const Type = glType === 0x1402 ? Int16Array : glType === 0x1403 ? Uint16Array : glType === 0x1401 ? Uint8Array : glType === 0x1400 ? Int8Array : Float32Array;
      v = new Type(bytes.buffer, bytes.byteOffset, Math.floor(bytes.byteLength / Type.BYTES_PER_ELEMENT));
      b.views.set(glType, v);
    }
    return v;
  }

  // One buffer serves many draws, each with its own attributes. three.js gives
  // the graphics card one copy for each object it is handed, so they share it.
  function shared(id, key, make) {
    const { shared: made } = buffers.get(id);
    if (!made.has(key)) made.set(key, make());
    return made.get(key);
  }

  // A draw whose vertices and indices are in buffer objects (3D models).
  function modelGeometry(f, i) {
    const d = i + HEADER;
    const parts = [];
    for (let a = 0; a < 6; a++) parts.push(Array.from(f.u32.subarray(d + a * 6, d + a * 6 + 6)));
    const indexBuffer = f.u32[d + 36], indexType = f.u32[d + 37], indexCount = f.u32[d + 38], indexOffset = f.u32[d + 39];
    const key = JSON.stringify([parts, indexBuffer, indexType]);
    let g = bufferGeometries.get(key);
    if (!g) {
      g = new THREE.BufferGeometry();
      const names = ['position', 'aNormal', 'aColor', 'aTex0', 'aTex1', 'aTex2'];
      const from = {};   // attribute -> buffer id
      for (let a = 0; a < 6; a++) {
        const [on, id, size, type, stride, offset] = parts[a];
        if (!on) continue;
        const view = bufferView(id, type);
        if (!view) return null;
        const bpe = view.BYTES_PER_ELEMENT;
        const items = a === 1 ? 3 : size;
        const strideEl = stride ? stride / bpe : items;
        const normalized = a === 2 && type !== 0x1406;
        const ib = shared(id, `${type}/${strideEl}`, () => new THREE.InterleavedBuffer(view, strideEl));
        g.setAttribute(names[a], new THREE.InterleavedBufferAttribute(ib, items, offset / bpe, normalized));
        from[names[a]] = id;
      }
      const index = bufferView(indexBuffer, indexType);
      if (!index) return null;
      g.setIndex(shared(indexBuffer, `index/${indexType}`, () => new THREE.BufferAttribute(index, 1)));
      g.userData.from = from;
      g.userData.indexId = indexBuffer;
      g.userData.ids = [indexBuffer, ...Object.values(from)];
      bufferGeometries.set(key, g);
    }
    const bpe = indexType === 0x1403 ? 2 : indexType === 0x1401 ? 1 : 4;
    g.setDrawRange(indexOffset / bpe, indexCount);
    return g;
  }

  const mvTmp = new THREE.Matrix4();

  function setUniforms(m, f, i, GL, box) {
    const u = m.uniforms;
    if (box) for (const name of Object.keys(BOX)) if (BOX[name]) u[name].value.copy(box[name]); else u[name].value = box[name];
    u.uMV.value.fromArray(f.f32, i + H.mv);
    u.uP.value.fromArray(f.f32, i + H.p);
    u.uMVInv.value.copy(u.uMV.value).invert();
    u.uNormalMatrix.value.getNormalMatrix(u.uMV.value);
    u.uTexMat.value[0].fromArray(f.f32, i + H.texMat);
    u.uColor.value.fromArray(f.f32, i + H.color);
    u.uColorArray.value = f.u32[i + H.colorArray];
    u.uTextured.value = f.u32[i + H.tex2D];
    const fog = u.uFog.value;
    fog.color.fromArray(f.f32, i + H.fogColor);
    fog.start = f.f32[i + H.fogStart];
    fog.end = f.f32[i + H.fogEnd];
    fog.density = f.f32[i + H.fogDensity];
    fog.scale = 1 / Math.max(1e-6, fog.end - fog.start);
    u.uClip0.value.fromArray(f.f32, i + H.clip0);
    u.uClip1.value.fromArray(f.f32, i + H.clip1);
    u.uClipOn.value.set(f.u32[i + H.clip0On], f.u32[i + H.clip1On]);
    u.relief.value = m.userData.raised && finish.level >= 3 ? 1 : 0;
    u.eyeAt.value.setFromMatrixPosition(u.uMVInv.value);
    u.uAlpha.value.set(f.u32[i + H.alphaOn], f.u32[i + H.alphaFunc], f.f32[i + H.alphaRef]);
    for (const name of m.userData.uniformNames) {
      if (name === 'texture0') u.texture0.value = threeTexture(GL, f.u32[i + H.tex0]);
      else if (name === 'texture1') u.texture1.value = threeTexture(GL, f.u32[i + H.tex1], m.userData.raised);
      else if (name === 'texture2') u.texture2.value = threeTexture(GL, f.u32[i + H.tex2]);
      else if (name === 'landscapeInverseMatrix') u[name].value.fromArray(f.f32, i + H.mat4);
      else if (VECTORS.includes(name)) u[name].value.fromArray(f.f32, i + H[name]);
      else if (name === 'wounds') u[name].value.set(f.f32.subarray(i + H.wounds, i + H.wounds + WOUND_FLOATS));
      else if (name === 'walls') u[name].value.set(f.f32.subarray(i + H.walls, i + H.walls + WALL_FLOATS));
      else if (name === 'around') u[name].value.set(f.f32.subarray(i + H.around, i + H.around + AROUND_FLOATS));
      else u[name].value = f.f32[i + H.uniforms + UNIFORM_INDEX[name]];
    }
    if (u.texture0 && !m.userData.uniformNames.includes('texture0')) u.texture0.value = threeTexture(GL, f.u32[i + H.tex0]);
    m.uniformsNeedUpdate = true;
  }

  function onBeforeRender(r, s, c, g, m) {
    setUniforms(m, this.userData.f, this.userData.i, this.userData.GL, this.userData.box);
  }

  function mesh(n) {
    let me = meshes[n];
    if (!me) {
      me = new THREE.Mesh();
      me.frustumCulled = false;
      me.matrixAutoUpdate = false;
      me.onBeforeRender = onBeforeRender;
      meshes[n] = me;
    }
    return me;
  }

  function ensureVertexCapacity(floats) {
    if (floats <= vertexData.length) return;
    let n = vertexData.length;
    while (n < floats) n *= 2;
    vertexData = new Float32Array(n);
    vertexBuffer = makeVertexBuffer(vertexData);
  }

  // The box that a wall's raised parts reach, if the draw is such a wall (see RAISED). Its
  // triangles go into vertexData from `to`.
  const eye = new THREE.Vector3(), inv = new THREE.Matrix4();
  function boxOf(f, i, to) {
    const d = i + HEADER, { f32, u32 } = f, high = f32[d + 10] - 1;
    if (!(high > 0) || u32[i + H.count] !== 6 || finish.level < 3) return null;
    // The wall's corners: its ends, and its lowest and highest points.
    const vertex = (k) => f32.subarray(d + k * VERTEX_FLOATS, d + (k + 1) * VERTEX_FLOATS);
    const out = new THREE.Vector3(f32[d + 15], f32[d + 16], 0), along = new THREE.Vector3(f32[d + 7], f32[d + 8], 0);
    eye.setFromMatrixPosition(inv.fromArray(f32, i + H.mv).invert());
    const at = new THREE.Vector3(...vertex(0).subarray(0, 3)), to_ = new THREE.Vector3().subVectors(eye, at);
    if (out.dot(to_) < 0) out.negate();
    if (out.dot(to_) < high * 1.5 || to_.length() > 9000) return null;
    const corners = { };
    let s0 = Infinity, s1 = -Infinity, z0 = Infinity, z1 = -Infinity;
    const places = [];
    for (let k = 0; k < 6; k++) {
      const v = vertex(k), s = (v[0] - at.x) * along.x + (v[1] - at.y) * along.y;
      s0 = Math.min(s0, s), s1 = Math.max(s1, s), z0 = Math.min(z0, v[2]), z1 = Math.max(z1, v[2]);
      places.push([s, v[2], v]);
    }
    if (s1 - s0 < 1 || z1 - z0 < 1) return null;
    for (const [s, z, v] of places) corners[`${s - s0 < 0.5 ? 0 : 1}${z - z0 < 0.5 ? 0 : 1}`] = v;
    const a = corners['00'], b = corners['10'], c = corners['01'];
    if (!a || !b || !c || !corners['11']) return null;
    const uvAlong = new THREE.Vector2((b[3] - a[3]) / (s1 - s0), (b[4] - a[4]) / (s1 - s0));
    const uvUp = new THREE.Vector2((c[3] - a[3]) / (z1 - z0), (c[4] - a[4]) / (z1 - z0));
    at.set(a[0], a[1], a[2]);
    const wide = s1 - s0, tall = z1 - z0;
    let n = 0;
    const put = (s, z, h) => {
      const from = corners[`${s}${z}`], o = to + n++ * VERTEX_FLOATS;
      vertexData.set(from, o);
      vertexData[o] += out.x * high * h;
      vertexData[o + 1] += out.y * high * h;
    };
    const face = (p, q, r, t) => { put(...p); put(...q); put(...r); put(...p); put(...r); put(...t); };
    const faceIf = (seen, ...points) => { if (seen) face(...points); };
    const s = (eye.x - at.x) * along.x + (eye.y - at.y) * along.y, z = eye.z - at.z;
    face([0, 0, 1], [1, 0, 1], [1, 1, 1], [0, 1, 1]);
    faceIf(s < 0, [0, 0, 0], [0, 0, 1], [0, 1, 1], [0, 1, 0]);
    faceIf(s > wide, [1, 0, 0], [1, 0, 1], [1, 1, 1], [1, 1, 0]);
    faceIf(z < 0, [0, 0, 0], [0, 0, 1], [1, 0, 1], [1, 0, 0]);
    faceIf(z > tall, [0, 1, 0], [0, 1, 1], [1, 1, 1], [1, 1, 0]);
    return { count: n, boxAt: at, boxAlong: along, boxOut: out, boxEnds: new THREE.Vector4(0, wide, 0, tall), boxHigh: high,
      boxUv: new THREE.Vector2(a[3], a[4]), boxUvAlong: uvAlong, boxUvUp: uvUp };
  }

  // Bullet holes are flat squares on the flat wall. Those on raised walls are cut into small
  // pieces that lie on the shape the wall has there, as boxHeight in bump.frag works it out.
  const PIECES = 8, HOLE_VERTICES = 6 * PIECES * PIECES;
  function heightAt(box, s, z) {
    const u = box.boxUv.x + box.boxUvAlong.x * s + box.boxUvUp.x * z, v = box.boxUv.y + box.boxUvAlong.y * s + box.boxUvUp.y * z;
    const t = box.texMat, n = HEIGHTS, h = box.heights;
    const x = (t[0] * u + t[4] * v + t[12]) * n - 0.5, y = (t[1] * u + t[5] * v + t[13]) * n - 0.5;
    const x0 = Math.floor(x), y0 = Math.floor(y), ax = x - x0, ay = y - y0, at = (i, j) => h[((y0 + j) & (n - 1)) * n + ((x0 + i) & (n - 1))] / 255;
    const high = (at(0, 0) * (1 - ax) + at(1, 0) * ax) * (1 - ay) + (at(0, 1) * (1 - ax) + at(1, 1) * ax) * ay;
    const e = Math.max(0, Math.min(1, (high - 0.22) / 0.4));
    return (high * 0.15 + e * e * (3 - 2 * e) * 0.85) * box.boxHigh;
  }
  // Which box each hole of a draw is on, or null if none is on any.
  function holesOn(f, i, boxes) {
    if (!boxes.length) return null;
    const d = i + HEADER, { u32 } = f, view = bufferView(u32[d + 1], 0x1406);
    if (!view || u32[d + 3] !== 0x1406 || u32[d + 38] % 6) return null;
    const stride = u32[d + 4] / 4, from = u32[d + 5] / 4, uv = u32[d + 3 * 6 + 5] / 4, count = u32[d + 38] / 6, on = [];
    let any = false;
    for (let k = 0; k < count; k++) {
      const a = from + k * 4 * stride, c = a + 2 * stride; // opposite corners
      const x = (view[a] + view[c]) / 2, y = (view[a + 1] + view[c + 1]) / 2, z = (view[a + 2] + view[c + 2]) / 2;
      const box = boxes.find((b) => {
        const dx = x - b.boxAt.x, dy = y - b.boxAt.y, s = dx * b.boxAlong.x + dy * b.boxAlong.y, h = z - b.boxAt.z;
        return Math.abs(dx * b.boxOut.x + dy * b.boxOut.y) < 4 && s >= 0 && s <= b.boxEnds.y && h >= 0 && h <= b.boxEnds.w;
      });
      on.push(box ?? null);
      any ||= !!box;
    }
    return any ? { on, view, stride, from, uv, id: u32[d + 1] } : null;
  }
  function bend({ on, view, stride, from, uv, id }, to) {
    // Worked out once for as long as the walls stay where they are.
    const { shared: made } = buffers.get(id), same = on.map((b) => b ? b.key : '').join();
    let bent = made.get('bent');
    if (bent?.same !== same) {
      const out = new Float32Array(on.length * HOLE_VERTICES * VERTEX_FLOATS);
      let o = 0;
      on.forEach((box, k) => {
        const at = (c, n) => view[from + (k * 4 + c) * stride + n], tex = (c, n) => view[uv + (k * 4 + c) * stride + n];
        const put = (a, b) => {
          const p = [0, 1, 2].map((n) => at(0, n) + (at(1, n) - at(0, n)) * a + (at(3, n) - at(0, n)) * b);
          if (box) {
            const dx = p[0] - box.boxAt.x, dy = p[1] - box.boxAt.y;
            const s = Math.max(0, Math.min(box.boxEnds.y, dx * box.boxAlong.x + dy * box.boxAlong.y));
            const high = heightAt(box, s, p[2] - box.boxAt.z);
            p[0] += box.boxOut.x * high; p[1] += box.boxOut.y * high;
          }
          out.set(p, o);
          out[o + 3] = tex(0, 0) + (tex(1, 0) - tex(0, 0)) * a + (tex(3, 0) - tex(0, 0)) * b;
          out[o + 4] = tex(0, 1) + (tex(1, 1) - tex(0, 1)) * a + (tex(3, 1) - tex(0, 1)) * b;
          out[o + 6] = 1;
          // The way it faces tells the shader that it is on a wall.
          if (box) { out[o + 15] = box.boxOut.x; out[o + 16] = box.boxOut.y; } else out[o + 17] = 1;
          o += VERTEX_FLOATS;
        };
        for (let y = 0; y < PIECES; y++) for (let x = 0; x < PIECES; x++) {
          const a = x / PIECES, b = y / PIECES, c = (x + 1) / PIECES, e = (y + 1) / PIECES;
          put(a, b); put(c, b); put(c, e); put(a, b); put(c, e); put(a, e);
        }
      });
      made.set('bent', bent = { same, out });
    }
    vertexData.set(bent.out, to);
    return bent.out.length / VERTEX_FLOATS;
  }

  // The engine can finish frames faster than the screen shows them. Only the
  // newest one is drawn, once per animation frame: drawing every one queued
  // more work than a software GPU could do, until the page stopped answering.
  let pending = null;
  let room = new Uint32Array(0); // for the newest frame; a new one for each would be much for a phone to clear away
  function frame(words, GL) {
    // Copy now: the engine reuses its memory as soon as this returns.
    if (!pending) requestAnimationFrame(drawPending);
    if (room.length < words.length) room = new Uint32Array(Math.ceil(words.length * 1.5));
    room.set(words);
    pending = { u32: room.subarray(0, words.length), GL };
  }

  function drawPending() {
    const { u32, GL } = pending;
    pending = null;
    draw(u32, GL);
  }

  function draw(u32, GL) {
    const width = engineCanvas.width, height = engineCanvas.height;
    if (canvas.width !== width || canvas.height !== height) renderer.setSize(width, height, false);

    const f = { u32, f32: new Float32Array(u32.buffer, 0, u32.length), i32: new Int32Array(u32.buffer, 0, u32.length) };

    // Pass 1: gather the triangles of every draw into one vertex buffer.
    const f32 = f.f32;
    let floats = 0;
    for (let i = 0; i < u32.length && u32[i + 1]; i += u32[i + 1])
      if (u32[i] === CMD_DRAW && u32[i + H.kind] === KIND_TRIANGLES) floats += Math.max(u32[i + H.count], f32[i + HEADER + 10] > 1 ? BOX_VERTICES : 0) * VERTEX_FLOATS;
    const bends = new Map(); // draws of bullet holes, which may lie on raised walls
    if (finish.level >= 3) for (let i = 0; i < u32.length && u32[i + 1]; i += u32[i + 1])
      if (u32[i] === CMD_DRAW && u32[i + H.kind] !== KIND_TRIANGLES && shaders.get(f.i32[i + H.shader])?.bends) {
        bends.set(i, null);
        floats += u32[i + HEADER + 38] / 6 * HOLE_VERTICES * VERTEX_FLOATS;
      }
    ensureVertexCapacity(floats);
    const offsets = new Map(), boxes = new Map();
    let used = 0;
    for (let i = 0; i < u32.length && u32[i + 1]; i += u32[i + 1]) {
      if (u32[i] !== CMD_DRAW || u32[i + H.kind] !== KIND_TRIANGLES) continue;
      let count = u32[i + H.count];
      const box = f32[i + HEADER + 10] > 1 ? boxOf(f, i, used) : null;
      if (box) {
        boxes.set(i, box); count = box.count;
        const glTex = GL.textures[u32[i + H.tex1]];
        box.heights = glTex && textures.get(glTex)?.heights;
        box.texMat = f32.subarray(i + H.texMat, i + H.texMat + 16);
        box.key = [...box.boxAt, ...box.boxOut, ...box.boxUv, ...box.texMat, box.boxHigh, u32[i + H.tex1]].map((n) => Math.round(n * 1000)).join(' ');
      }
      else vertexData.set(f.f32.subarray(i + HEADER, i + HEADER + count * VERTEX_FLOATS), used);
      offsets.set(i, used / VERTEX_FLOATS);
      used += count * VERTEX_FLOATS;
    }
    const walls = [...boxes.values()].filter((b) => b.heights);
    for (const i of bends.keys()) {
      const holes = holesOn(f, i, walls);
      if (!holes) continue;
      offsets.set(i, used / VERTEX_FLOATS);
      const count = bend(holes, used);
      bends.set(i, count);
      used += count * VERTEX_FLOATS;
    }
    vertexBuffer.ib.clearUpdateRanges();
    vertexBuffer.ib.addUpdateRange(0, Math.max(used, VERTEX_FLOATS));
    vertexBuffer.ib.needsUpdate = true;

    let n = 0, segmentStart = 0, viewport = null;
    let seen = -1;
    for (let i = 0; i < u32.length && u32[i + 1]; i += u32[i + 1]) if (u32[i] === CMD_WORLD) seen = i;
    let target = finish.begin(width, height, f.f32, seen), started = false;
    renderer.setRenderTarget(target);
    const setViewport = () => {
      if (!viewport) return;
      if (target) { target.viewport.set(...viewport.map((n) => n * finish.scale)); renderer.setRenderTarget(target); }
      else renderer.setViewport(...viewport);
    };
    stats = { draws: 0, segments: 0, frames: ++frames };
    const flush = () => {
      scene.children.length = 0;
      for (let k = segmentStart; k < n; k++) scene.children.push(meshes[k]);
      if (n > segmentStart) {
        renderer.render(scene, camera);
        stats.segments++;
      }
      segmentStart = n;
    };

    for (let i = 0; i < u32.length;) {
      const cmd = u32[i], len = u32[i + 1];
      if (!len) break;
      if (cmd === CMD_CLEAR) {
        flush();
        const mask = u32[i + 2];
        if (started && target && !(mask & 0x4000)) {
          // What is drawn after this is the gun, before the world.
          const next = finish.worldDone(viewport);
          if (next) target = next;
          setViewport();
        }
        started = true;
        renderer.setScissorTest(false);
        renderer.setClearColor(new THREE.Color(f.f32[i + 3], f.f32[i + 4], f.f32[i + 5]), target ? 0 : 1);
        renderer.clear(!!(mask & 0x4000), !!(mask & 0x100), false);
      } else if (cmd === CMD_DRAW) {
        const vp = f.i32.subarray(i + H.viewport, i + H.viewport + 4);
        if (!viewport || vp[0] !== viewport[0] || vp[1] !== viewport[1] || vp[2] !== viewport[2] || vp[3] !== viewport[3]) {
          flush();
          viewport = Array.from(vp);
          setViewport();
        }
        const shaderType = f.i32[i + H.shader];
        let geometry;
        if (u32[i + H.kind] === KIND_TRIANGLES) {
          geometry = triGeometry(n);
          geometry.setDrawRange(offsets.get(i), boxes.get(i)?.count ?? u32[i + H.count]);
        } else if (bends.get(i)) {
          geometry = triGeometry(n);
          geometry.setDrawRange(offsets.get(i), bends.get(i));
        } else {
          geometry = modelGeometry(f, i);
        }
        if (geometry) {
          let mat;
          try {
            mat = material(f, i, shaderType === -1 ? FIXED_FUNCTION : shaderType, boxes.has(i));
          } catch (e) {
            if (!errors.has(shaderType)) { errors.add(shaderType); console.error('marathon3d material', shaderType, e); }
          }
          if (mat) {
            const me = mesh(n++);
            me.geometry = geometry;
            me.material = mat;
            me.userData.f = f;
            me.userData.i = i;
            me.userData.GL = GL;
            me.userData.box = boxes.get(i);
            stats.draws++;
          }
        }
      }
      i += len;
    }
    flush();
    scene.children.length = 0;
    finish.end(viewport);
  }

  // An empty picture, for screens the engine draws without a 3D view.
  function blank() {
    renderer.setRenderTarget(null);
    renderer.setClearColor(0x000000, 0);
    renderer.clear();
  }

  // The layout is for the tests, which read what was drawn.
  return { layout: { ...H, end: HEADER }, shader, buffer, frame, blank, forget, read, renderer, canvas, get look() { return finish.level; }, get stats() { return stats; } };
}
