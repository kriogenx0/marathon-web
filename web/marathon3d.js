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
  //
  // Each texture is kept in as few places as it can be, because a phone closes
  // and reloads a page that takes too much memory. The engine's own context
  // gets a texture only once it draws with it, which it doesn't for the 3D
  // view's; and the copy kept here goes once three.js has given the texture to
  // the graphics card (release), from where it can still be read back.
  function installTextureWatch() {
    const P = WebGLRenderingContext.prototype;
    const original = {};
    const map = new WeakMap(); // WebGLTexture -> what entry() makes
    const bound = new WeakMap(); // context -> [unit] 2D texture
    const active = new WeakMap();
    const alignment = new WeakMap();
    const TEXTURE_2D = 0x0DE1, TEXTURE0 = 0x84C0, UNPACK_ALIGNMENT = 0x0CF5;
    const RGBA = 0x1908, UNSIGNED_BYTE = 0x1401;
    const KEEP = 64 * 1024; // bytes: smaller copies aren't worth reading back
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
      if (!e) {
        e = { width: 0, height: 0, format: RGBA, type: UNSIGNED_BYTE, data: null, params: {}, version: 0,
          align: 4, waiting: false, mipmaps: false };
        map.set(tex, e);
      }
      return e;
    };
    // fn returns true when the engine's context doesn't get the call.
    const wrap = (name, fn) => {
      original[name] = P[name];
      P[name] = function (...args) { if (!fn(this, args)) return original[name].apply(this, args); };
    };
    // The texture's pixels, back from three.js if the copy here has gone.
    const pixelsOf = (tex, e) => {
      if (!e.data && e.released) { e.data = api.renderer.read(tex); e.released = false; }
      return e.data;
    };
    // Gives the engine's context the textures that wait and are bound for a draw.
    const deliver = (gl, tex) => {
      const e = tex && map.get(tex);
      if (!e || !e.waiting) return;
      e.waiting = false;
      const unit = active.get(gl) || 0, before = state(gl)[unit] || null;
      const align = alignment.get(gl) || 4;
      original.bindTexture.call(gl, TEXTURE_2D, tex);
      original.pixelStorei.call(gl, UNPACK_ALIGNMENT, e.align);
      original.texImage2D.call(gl, TEXTURE_2D, 0, e.format, e.width, e.height, 0, e.format, e.type, pixelsOf(tex, e));
      if (e.mipmaps) original.generateMipmap.call(gl, TEXTURE_2D);
      original.pixelStorei.call(gl, UNPACK_ALIGNMENT, align);
      original.bindTexture.call(gl, TEXTURE_2D, before);
    };
    const deliverBound = (gl) => { for (const tex of state(gl)) deliver(gl, tex); };

    wrap('activeTexture', (gl, [unit]) => { active.set(gl, unit - TEXTURE0); });
    wrap('bindTexture', (gl, [target, tex]) => {
      if (target === TEXTURE_2D) state(gl)[active.get(gl) || 0] = tex;
    });
    wrap('pixelStorei', (gl, [name, value]) => { if (name === UNPACK_ALIGNMENT) alignment.set(gl, value); });
    wrap('texImage2D', (gl, args) => {
      const tex = args.length >= 9 && current(gl, args[0]);
      if (!tex) return false;
      const e = entry(tex);
      const [, level, , width, height, , format, type, pixels] = args;
      if (level !== 0) {
        // Made from the first level instead, when that is given.
        if (e.waiting) e.mipmaps = true;
        return e.waiting;
      }
      Object.assign(e, { width, height, format, type, data: pixels ? pixels.slice() : null,
        align: alignment.get(gl) || 4, waiting: !!pixels, mipmaps: false, released: false });
      e.version++;
      return e.waiting;
    });
    wrap('generateMipmap', (gl, [target]) => {
      const tex = current(gl, target);
      const e = tex && map.get(tex);
      if (!e || !e.waiting) return false;
      e.mipmaps = true;
      return true;
    });
    wrap('texSubImage2D', (gl, args) => {
      if (args.length < 9 || args[1] !== 0) return false;
      const tex = current(gl, args[0]);
      const e = tex && map.get(tex);
      if (!e || !args[8]) return false;
      const [, , x, y, w, h, format, type, pixels] = args;
      if (format !== e.format || type !== e.type) { deliver(gl, tex); return false; }
      const bpp = bytesPerPixel(format, type);
      if (!pixelsOf(tex, e)) e.data = new Uint8Array(e.width * e.height * bpp);
      const src = new Uint8Array(pixels.buffer, pixels.byteOffset, w * h * bpp);
      for (let row = 0; row < h; row++)
        e.data.set(src.subarray(row * w * bpp, (row + 1) * w * bpp), ((y + row) * e.width + x) * bpp);
      e.version++;
      return e.waiting;
    });
    wrap('texParameteri', (gl, [target, pname, value]) => {
      const tex = current(gl, target);
      const e = tex && entry(tex);
      if (e && e.params[pname] !== value) { e.params[pname] = value; e.version++; }
    });
    wrap('framebufferTexture2D', (gl, args) => { deliver(gl, args[3]); });
    for (const name of ['drawArrays', 'drawElements']) wrap(name, deliverBound);
    wrap('deleteTexture', (gl, [tex]) => {
      if (!tex) return;
      map.delete(tex);
      if (api.renderer) api.renderer.forget(tex);
    });
    return {
      get: (tex) => map.get(tex),
      pixels: (tex) => pixelsOf(tex, map.get(tex)),
      // three.js has the texture now.
      release(tex, version) {
        const e = map.get(tex);
        if (!e || e.version !== version || e.format !== RGBA || e.type !== UNSIGNED_BYTE || !e.data || e.data.length < KEEP) return;
        e.data = null;
        e.released = true;
      },
    };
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
