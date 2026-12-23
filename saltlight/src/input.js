// Keyboard, mouse, gamepad and touch, folded into one set of controls.
export class Input {
  constructor(canvas, pad, settings, act) {
    Object.assign(this, { canvas, settings, act, keys: new Set(), mouse: false, dx: 0, dy: 0, stick: null, look: null, held: {}, locked: false, padWas: [] });
    const live = () => this.act.playing();
    addEventListener('keydown', (e) => {
      if (/^(INPUT|SELECT)$/.test(e.target.tagName)) return;
      if (e.code === 'Escape' || e.code === 'KeyP') { if (!e.repeat) act.pause(); return; }
      if (!live()) return;
      if (/^(Space|Arrow|Tab)/.test(e.code)) e.preventDefault();
      if (e.repeat) return;
      this.keys.add(e.code);
      if (/^Digit[1-5]$/.test(e.code)) act.weapon(+e.code[5] - 1);
      if (e.code === 'KeyR') act.reload();
      if (e.code === 'Tab' || e.code === 'KeyM') act.map();
      if (e.code === 'KeyQ') act.cycle(1);
    });
    addEventListener('keyup', (e) => this.keys.delete(e.code));
    addEventListener('blur', () => this.release());
    canvas.addEventListener('mousedown', (e) => { if (!live()) return; if (!this.locked) this.lock(); if (e.button === 0) this.mouse = true; });
    addEventListener('mouseup', () => { this.mouse = false; });
    addEventListener('mousemove', (e) => { if (live() && (this.locked || (this.noLock && e.target === canvas))) { this.dx += e.movementX; this.dy += e.movementY; } });
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());
    canvas.addEventListener('wheel', (e) => { if (live()) { e.preventDefault(); act.cycle(Math.sign(e.deltaY)); } }, { passive: false });
    document.addEventListener('pointerlockchange', () => { const was = this.locked; this.locked = document.pointerLockElement === canvas; if (was && !this.locked && live()) act.pause(); });
    document.addEventListener('pointerlockerror', () => { this.noLock = true; });
    this.touch(pad, live);
  }

  lock() { // where the page may not capture the mouse, moving it still turns the view
    if (this.usingTouch || !this.canvas.requestPointerLock) { this.noLock = true; return; }
    try { this.canvas.requestPointerLock()?.catch?.(() => { this.noLock = true; }); } catch { this.noLock = true; }
  }
  unlock() { if (document.pointerLockElement) document.exitPointerLock(); }
  release() { this.keys.clear(); this.mouse = false; this.held = {}; this.stick = this.look = null; }

  touch(pad, live) {
    const knob = pad.querySelector('.knob'), base = pad.querySelector('.stick');
    const start = (e) => {
      if (!live()) return;
      this.usingTouch = true; document.body.classList.add('touch');
      for (const t of e.changedTouches) {
        const b = t.target.closest?.('[data-hold],[data-tap]');
        if (b) { if (b.dataset.tap) this.act[b.dataset.tap](1); else this.held[b.dataset.hold] = t.identifier; if (b.dataset.hold === 'fire') this.look = { id: t.identifier, x: t.clientX, y: t.clientY }; }
        else if (t.clientX < innerWidth * 0.42 && !this.stick) { this.stick = { id: t.identifier, x: t.clientX, y: t.clientY, fx: 0, fy: 0 }; base.style.translate = `${t.clientX}px ${t.clientY}px`; base.classList.add('on'); }
        else if (!this.look) this.look = { id: t.identifier, x: t.clientX, y: t.clientY };
      }
      e.preventDefault();
    };
    const move = (e) => {
      for (const t of e.changedTouches) {
        if (this.stick?.id === t.identifier) { const x = t.clientX - this.stick.x, y = t.clientY - this.stick.y, l = Math.max(1, Math.hypot(x, y) / 52); this.stick.fx = x / l / 52; this.stick.fy = y / l / 52; knob.style.translate = `${x / l}px ${y / l}px`; }
        else if (this.look?.id === t.identifier) { this.dx += (t.clientX - this.look.x) * 2.4; this.dy += (t.clientY - this.look.y) * 1.8; this.look.x = t.clientX; this.look.y = t.clientY; }
      }
      if (live()) e.preventDefault();
    };
    const end = (e) => { for (const t of e.changedTouches) { if (this.stick?.id === t.identifier) { this.stick = null; base.classList.remove('on'); knob.style.translate = '0 0'; } if (this.look?.id === t.identifier) this.look = null; for (const k in this.held) if (this.held[k] === t.identifier) delete this.held[k]; } };
    for (const el of [this.canvas, pad]) { el.addEventListener('touchstart', start, { passive: false }); el.addEventListener('touchmove', move, { passive: false }); el.addEventListener('touchend', end); el.addEventListener('touchcancel', end); }
  }

  gamepad(dt) {
    const g = [...(navigator.getGamepads?.() || [])].find(Boolean);
    if (!g) return {};
    const dead = (v) => (Math.abs(v) < 0.16 ? 0 : v), b = (i) => !!g.buttons[i]?.pressed, tap = (i) => b(i) && !this.padWas[i];
    this.dx += dead(g.axes[2] || 0) * dt * 1300; this.dy += dead(g.axes[3] || 0) * dt * 900;
    if (tap(5)) this.act.cycle(1); if (tap(4)) this.act.cycle(-1); if (tap(3)) this.act.reload(); if (tap(8)) this.act.map(); if (tap(9)) this.act.pause();
    this.padWas = g.buttons.map((x) => x.pressed);
    return { fwd: -dead(g.axes[1] || 0), side: dead(g.axes[0] || 0), fire: b(7), jump: b(0), use: b(2) };
  }

  // Turns the player and returns what they want to do this frame.
  read(player, dt) {
    const k = (...c) => c.some((x) => this.keys.has(x)), g = this.gamepad(dt), s = this.stick, rate = 0.0022 * this.settings.mouse;
    this.dx += ((k('ArrowRight') ? 1 : 0) - (k('ArrowLeft') ? 1 : 0)) * dt * 1100;
    if (!player.dead) { player.yaw -= this.dx * rate; player.pitch = Math.max(-1.5, Math.min(1.5, player.pitch - this.dy * rate * (this.settings.invert ? -1 : 1))); }
    this.dx = this.dy = 0;
    return {
      fwd: (k('KeyW', 'ArrowUp') ? 1 : 0) - (k('KeyS', 'ArrowDown') ? 1 : 0) - (s?.fy || 0) + (g.fwd || 0),
      side: (k('KeyD') ? 1 : 0) - (k('KeyA') ? 1 : 0) + (s?.fx || 0) + (g.side || 0),
      jump: k('Space') || 'jump' in this.held || !!g.jump, fire: this.mouse || k('ControlLeft', 'KeyF') || 'fire' in this.held || !!g.fire,
      use: k('KeyE', 'Enter') || 'use' in this.held || !!g.use, walk: k('ShiftLeft', 'ShiftRight'),
    };
  }
}
