// Chooses the 3D renderer before the engine starts, and loads the three.js
// one (marathon3d-renderer.js) when it is chosen.
//
// The engine asks Module.marathon3d.enabled once, at start-up. With it, the
// engine records the 3D view (GLCapture.cpp) and hands each frame, model
// buffer and shader to this object; until the renderer module has loaded,
// buffers and shaders wait in a queue and frames are dropped.
//
// Choice: ?renderer=three or ?renderer=webgl in the address (remembered),
// else the remembered choice, else three.js.
(function () {
  const KEY = 'marathon.renderer';
  let choice = null;
  try {
    const asked = new URLSearchParams(location.search).get('renderer');
    if (asked === 'three' || asked === 'webgl') localStorage.setItem(KEY, asked);
    choice = localStorage.getItem(KEY);
  } catch (e) { /* storage blocked: use the default */ }
  const enabled = choice !== 'webgl' && 'WebGL2RenderingContext' in window;

  const queue = [];
  const api = {
    enabled,
    renderer: null,
    shader(type, vert, frag) { queue.push(['shader', type, vert, frag]); },
    buffer(id, bytes) { queue.push(['buffer', id, bytes]); },
    frame() {},
  };
  window.Module = window.Module || {};
  Module.marathon3d = api;
  if (!enabled) return;

  // Textures reach the engine's WebGL context through gl4es; the renderer
  // keeps a copy of each one, so the watch starts before the engine does.
  const textures = installTextureWatch();
  // The engine draws screens without a 3D view too (chapter pictures,
  // intermissions): when it keeps drawing for a while and no 3D frame comes,
  // the last 3D picture is blanked once, so it doesn't show through their
  // transparent parts. (Not done per frame: changing the 3D canvas every
  // frame stalled headless Chromium's screenshots.)
  let engineDrew = false, worldDrew = false, without = 0, blanked = false;
  for (const name of ['drawArrays', 'drawElements']) {
    const original = WebGLRenderingContext.prototype[name];
    WebGLRenderingContext.prototype[name] = function (...args) {
      engineDrew = true;
      return original.apply(this, args);
    };
  }
  const watchViews = () => {
    const r = api.renderer;
    if (worldDrew) { without = 0; blanked = false; }
    else if (engineDrew && ++without >= 10 && r && !blanked) { r.blank(); blanked = true; }
    engineDrew = worldDrew = false;
    requestAnimationFrame(watchViews);
  };
  requestAnimationFrame(watchViews);

  import('./marathon3d-renderer.js').then((mod) => {
    const r = mod.createRenderer(Module.canvas || document.getElementById('canvas'), textures);
    api.renderer = r;
    api.shader = (type, vert, frag) => r.shader(type, vert, frag);
    api.buffer = (id, bytes) => r.buffer(id, bytes);
    api.frame = (words, GL) => { worldDrew = true; r.frame(words, GL); };
    for (const [kind, ...args] of queue) api[kind](...args);
    queue.length = 0;
  }).catch((e) => {
    console.error('three.js renderer failed to load', e);
  });

  // Mirrors every texture the engine uploads to its WebGL 1 context (the
  // three.js renderer uses WebGL 2, whose methods are separate).
  function installTextureWatch() {
    const P = WebGLRenderingContext.prototype;
    const map = new WeakMap(); // WebGLTexture -> { width, height, format, type, data, params, version }
    const bound = new WeakMap(); // context -> [unit][target] texture
    const active = new WeakMap();
    const TEXTURE_2D = 0x0DE1;
    const state = (gl) => {
      let s = bound.get(gl);
      if (!s) { s = []; bound.set(gl, s); }
      return s;
    };
    const current = (gl, target) => {
      if (target !== TEXTURE_2D) return null;
      const unit = active.get(gl) || 0;
      return state(gl)[unit] || null;
    };
    const entry = (tex) => {
      let e = map.get(tex);
      if (!e) { e = { width: 0, height: 0, format: 0x1908, type: 0x1401, data: null, params: {}, version: 0 }; map.set(tex, e); }
      return e;
    };
    const wrap = (name, fn) => {
      const original = P[name];
      if (!original) return;
      P[name] = function (...args) { fn(this, args); return original.apply(this, args); };
    };
    wrap('activeTexture', (gl, [unit]) => active.set(gl, unit - 0x84C0));
    wrap('bindTexture', (gl, [target, tex]) => {
      if (target === TEXTURE_2D) state(gl)[active.get(gl) || 0] = tex;
    });
    wrap('texImage2D', (gl, args) => {
      if (args.length < 9 || args[1] !== 0) return; // level 0 from memory only
      const tex = current(gl, args[0]);
      if (!tex) return;
      const [, , , width, height, , format, type, pixels] = args;
      const e = entry(tex);
      Object.assign(e, { width, height, format, type, data: pixels ? pixels.slice() : null });
      e.version++;
    });
    wrap('texSubImage2D', (gl, args) => {
      if (args.length < 9 || args[1] !== 0) return;
      const tex = current(gl, args[0]);
      const e = tex && map.get(tex);
      if (!e || !args[8]) return;
      const [, , x, y, w, h, format, type, pixels] = args;
      if (format !== e.format || type !== e.type) return;
      const bpp = bytesPerPixel(format, type);
      if (!e.data) e.data = new Uint8Array(e.width * e.height * bpp);
      const src = new Uint8Array(pixels.buffer, pixels.byteOffset, w * h * bpp);
      for (let row = 0; row < h; row++)
        e.data.set(src.subarray(row * w * bpp, (row + 1) * w * bpp), ((y + row) * e.width + x) * bpp);
      e.version++;
    });
    wrap('texParameteri', (gl, [target, pname, value]) => {
      const tex = current(gl, target);
      if (tex) { const e = entry(tex); e.params[pname] = value; e.version++; }
    });
    wrap('deleteTexture', (gl, [tex]) => { if (tex) map.delete(tex); });
    return map;
  }

  function bytesPerPixel(format, type) {
    if (type !== 0x1401) return 2; // packed 16-bit types
    switch (format) {
      case 0x1908: return 4; // RGBA
      case 0x1907: return 3; // RGB
      case 0x190A: return 2; // LUMINANCE_ALPHA
      default: return 1;     // ALPHA, LUMINANCE
    }
  }
})();
