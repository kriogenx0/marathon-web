// All sound is synthesised here: effects from noise and oscillators, and a slow
// score that is improvised as you play and tightens when creatures are near.
const rnd = (a, b) => a + Math.random() * (b - a);

export class Audio {
  constructor(settings) { this.settings = settings; this.ctx = null; this.next = 0; this.bar = 0; this.heat = 0; }

  start() { // browsers only allow this after a click or key press
    if (this.ctx) return this.ctx.resume();
    const C = window.AudioContext || window.webkitAudioContext;
    if (!C) return;
    const c = this.ctx = new C(), out = c.createDynamicsCompressor();
    out.connect(c.destination);
    this.master = c.createGain(); this.muffle = c.createBiquadFilter(); this.muffle.type = 'lowpass'; this.muffle.frequency.value = 20000;
    this.fx = c.createGain(); this.score = c.createGain();
    this.fx.connect(this.muffle); this.score.connect(this.muffle); this.muffle.connect(this.master); this.master.connect(out);
    // A stone-hall echo, made from decaying noise.
    const len = c.sampleRate * 2.2, room = c.createBuffer(2, len, c.sampleRate);
    for (let ch = 0; ch < 2; ch++) { const d = room.getChannelData(ch); for (let i = 0; i < len; i++) d[i] = rnd(-1, 1) * (1 - i / len) ** 3; }
    const verb = c.createConvolver(), wet = c.createGain(); verb.buffer = room; wet.gain.value = 0.22;
    this.fx.connect(verb); this.score.connect(verb); verb.connect(wet); wet.connect(this.muffle);
    const n = c.createBuffer(1, c.sampleRate * 2, c.sampleRate), d = n.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = rnd(-1, 1);
    this.noise = n;
    // The sea, always there.
    const sea = c.createBufferSource(), sf = c.createBiquadFilter(), sg = c.createGain(), lfo = c.createOscillator(), lg = c.createGain();
    sea.buffer = n; sea.loop = true; sf.type = 'lowpass'; sf.frequency.value = 260; sg.gain.value = 0.05; lfo.frequency.value = 0.09; lg.gain.value = 0.03;
    sea.connect(sf).connect(sg).connect(this.fx); lfo.connect(lg).connect(sg.gain); sea.start(); lfo.start();
    this.levels();
  }

  levels() {
    if (!this.ctx) return;
    this.master.gain.value = this.settings.volume; this.score.gain.value = this.settings.music * 0.55; this.fx.gain.value = 1;
  }
  pause(on) { if (this.ctx) on ? this.ctx.suspend() : this.ctx.resume(); }
  under(on) { if (this.ctx) this.muffle.frequency.setTargetAtTime(on ? 480 : 20000, this.ctx.currentTime, 0.08); }

  // Where a sound sits relative to the listener.
  place(at, listener) {
    if (!at || !listener) return { gain: 1, pan: 0 };
    const dx = at.x - listener.x, dz = at.z - listener.z, d = Math.hypot(dx, dz, (at.y ?? listener.y) - listener.y);
    const a = Math.atan2(-dx, -dz) - listener.yaw;
    return { gain: 1 / (1 + d * d * 0.02), pan: Math.max(-1, Math.min(1, -Math.sin(a) * Math.min(1, d / 3))) };
  }

  voice(gain, pan, t, attack, hold, to = this.fx) {
    const g = this.ctx.createGain(), p = this.ctx.createStereoPanner();
    g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(gain, t + attack); g.gain.exponentialRampToValueAtTime(0.0001, t + attack + hold);
    p.pan.value = pan; g.connect(p).connect(to);
    return g;
  }
  tone(type, f0, f1, len, gain, w = { gain: 1, pan: 0 }, delay = 0, attack = 0.004) {
    if (!this.ctx || gain * w.gain < 0.003) return;
    const t = this.ctx.currentTime + delay, o = this.ctx.createOscillator();
    o.type = type; o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(Math.max(10, f1), t + len);
    o.connect(this.voice(gain * w.gain, w.pan, t, attack, len)); o.start(t); o.stop(t + len + attack + 0.05);
  }
  hiss(type, f0, f1, len, gain, w = { gain: 1, pan: 0 }, q = 1, delay = 0) {
    if (!this.ctx || gain * w.gain < 0.003) return;
    const t = this.ctx.currentTime + delay, s = this.ctx.createBufferSource(), f = this.ctx.createBiquadFilter();
    s.buffer = this.noise; s.loop = true; f.type = type; f.Q.value = q; f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(Math.max(30, f1), t + len);
    s.connect(f).connect(this.voice(gain * w.gain, w.pan, t, 0.003, len)); s.start(t, rnd(0, 1)); s.stop(t + len + 0.05);
  }
  strike(f, len, gain, w) { for (const [m, g] of [[1, 1], [2.76, 0.5], [5.4, 0.25], [0.5, 0.5]]) this.tone('sine', f * m, f * m * 0.995, len / Math.sqrt(m), gain * g, w); }

  on(e, listener) {
    if (!this.ctx) return;
    const w = this.place(e.enemy || e.item || (e.x !== undefined ? e : null), listener), r = rnd(0.94, 1.06);
    switch (e.type) {
      case 'fire': [
        () => this.hiss('bandpass', 900, 2600, 0.16, 0.25, w, 2),
        () => { this.hiss('highpass', 1800, 700, 0.07, 0.4); this.tone('square', 320 * r, 70, 0.08, 0.2); this.tone('triangle', 2100 * r, 1500, 0.05, 0.12); },
        () => { this.hiss('lowpass', 5200, 250, 0.34, 0.9); this.tone('sine', 150 * r, 38, 0.26, 0.7); this.hiss('bandpass', 1400, 600, 0.12, 0.25, undefined, 3, 0.36); },
        () => { this.hiss('bandpass', rnd(2500, 5200), 1800, 0.08, 0.28, undefined, 5); this.tone('sawtooth', rnd(90, 130), 100, 0.08, 0.16); },
        () => { this.tone('sine', 210 * r, 55, 0.3, 0.7); this.hiss('lowpass', 1200, 200, 0.18, 0.5); this.strike(620 * r, 0.7, 0.08); },
      ][e.weapon](); break;
      case 'impact': this.hiss('bandpass', 3200 * r, 1200, 0.05, 0.12, w, 3); break;
      case 'hit': if (!e.quiet) { this.hiss('lowpass', 1500, 300, 0.09, 0.4, w); this.tone('triangle', 260 * r, 120, 0.08, 0.25, w); } break;
      case 'kill': this.hiss('lowpass', 2200, 120, 0.4, 0.6, w); this.tone('sawtooth', (e.enemy.kind === 'cantor' ? 180 : 420) * r, 45, e.enemy.kind === 'cantor' ? 3 : 0.45, 0.35, w); if (e.enemy.kind === 'cantor') [0, 0.5, 1.1, 1.9].forEach((d, i) => this.tone('sine', 520 / (i + 1), 60, 1.6, 0.4, w, d)); break;
      case 'wake': ({ scuttler: () => { for (let i = 0; i < 4; i++) this.tone('square', 900 * r + i * 130, 500, 0.04, 0.16, w, i * 0.06); }, drifter: () => this.tone('sine', 300 * r, 620, 0.7, 0.3, w, 0, 0.1), urchin: () => this.hiss('bandpass', 400, 2400, 0.4, 0.4, w, 6), wader: () => { this.tone('sawtooth', 210 * r, 130, 0.28, 0.25, w); this.tone('sawtooth', 320 * r, 190, 0.36, 0.25, w, 0.22); }, cantor: () => this.choir(w) }[e.enemy.kind])(); break;
      case 'sing': this.choir(w); break;
      case 'leap': this.tone('square', 500 * r, 1300, 0.14, 0.18, w); break;
      case 'bite': this.hiss('bandpass', 1500, 500, 0.09, 0.5, w, 2); break;
      case 'fuse': for (let i = 0; i < 6; i++) this.tone('square', 700 + i * 140, 700 + i * 140, 0.04, 0.2, w, i * 0.09); break;
      case 'shot': e.kind === 'needle' ? this.hiss('bandpass', 4200, 1400, 0.1, 0.45, w, 4) : e.kind === 'hymn' ? this.tone('sine', rnd(500, 700), 330, 0.4, 0.07, w) : this.tone('sine', 520 * r, 180, 0.24, 0.35, w); break;
      case 'fizz': this.hiss('highpass', 2500, 5000, 0.12, 0.2, w); break;
      case 'clank': this.strike(740 * r, 0.3, 0.16, w); break;
      case 'blast': this.hiss('lowpass', 3000, 60, 0.95, 1.3, w); this.tone('sine', 95, 26, 0.7, 1.1, w); break;
      case 'hurt': this.tone('sawtooth', 190 * r, 90, 0.16, 0.3); this.hiss('lowpass', 900, 200, 0.12, 0.4); break;
      case 'died': this.tone('sawtooth', 200, 40, 1.4, 0.4); this.strike(110, 3, 0.4); break;
      case 'step': e.wet ? this.hiss('bandpass', 700 * r, 1500, 0.13, 0.12, w, 1.5) : this.hiss('lowpass', 420 * r, 160, 0.07, 0.22); break;
      case 'jump': this.hiss('lowpass', 500, 900, 0.09, 0.14); break;
      case 'land': this.hiss('lowpass', 380, 90, 0.14, e.hard ? 0.7 : 0.35); break;
      case 'splash': this.hiss('bandpass', 1600, 400, 0.5, 0.5, w); break;
      case 'surface': this.under(e.under); this.hiss('bandpass', 900, 300, 0.3, 0.25); break;
      case 'pickup': (e.big ? [392, 494, 587, 784] : [587, 784]).forEach((f, i) => this.tone('triangle', f, f, 0.22, 0.2, undefined, i * 0.07)); break;
      case 'select': this.hiss('bandpass', 1900, 900, 0.05, 0.25, undefined, 4); this.tone('triangle', 420, 300, 0.05, 0.15, undefined, 0.06); break;
      case 'reload': for (const d of [0, 0.35, 0.8]) this.hiss('bandpass', 2400 - d * 900, 900, 0.06, 0.3, undefined, 5, d); break;
      case 'empty': this.tone('square', 1300, 900, 0.03, 0.12); break;
      case 'door': this.hiss('bandpass', 220, 420, 0.5, 0.5, { ...w }, 3); this.tone('sawtooth', 62, 48, 0.45, 0.25, w); break;
      case 'locked': this.tone('square', 140, 120, 0.09, 0.2); this.tone('square', 110, 95, 0.12, 0.2, undefined, 0.13); break;
      case 'lift': this.tone('sawtooth', 48, 74, 2.4, 0.2, w, 0, 0.3); break;
      case 'used': this.hiss('bandpass', 700, 300, 0.4, 0.5, undefined, 4); this.strike(196, 1.6, 0.3); break;
      case 'lens': [262, 330, 392, 523, 659].forEach((f, i) => this.tone('sine', f, f, 2.4, 0.16, undefined, i * 0.18, 0.1)); break;
      case 'bell': this.strike(523, 3.2, 0.35, w); break;
      case 'secret': [440, 554, 659, 880, 1109].forEach((f, i) => this.tone('sine', f, f, 0.5, 0.14, undefined, i * 0.09)); break;
      case 'finished': [294, 370, 440, 587].forEach((f, i) => this.tone('triangle', f, f, 1.8, 0.2, undefined, i * 0.14)); break;
    }
  }

  choir(w) { for (const f of [147, 196, 233, 294]) for (const k of [0.995, 1.006]) this.tone('sawtooth', f * k, f * k * 1.02, 2.6, 0.09, { gain: Math.max(0.4, w.gain), pan: w.pan }, 0, 0.5); }

  // Called every frame; writes the next bar a little ahead of time.
  music(danger, level) {
    if (!this.ctx || this.ctx.state !== 'running' || !this.settings.music) return;
    this.heat += (Math.min(1, danger / 4) - this.heat) * 0.01;
    const c = this.ctx, now = c.currentTime;
    if (this.next < now) this.next = now + 0.1;
    if (this.next > now + 0.4) return;
    const beat = 60 / (58 + this.heat * 34), t0 = this.next, root = [98, 87.3, 92.5, 110, 73.4][level] ?? 98, mode = [0, 2, 3, 5, 7, 9, 10]; // dorian
    const note = (deg) => root * 2 ** ((mode[((deg % 7) + 7) % 7] + 12 * Math.floor(deg / 7)) / 12);
    const play = (type, f, t, len, gain, attack, cut) => { const o = c.createOscillator(), lp = c.createBiquadFilter(); o.type = type; o.frequency.value = f; o.detune.value = rnd(-6, 6); lp.type = 'lowpass'; lp.frequency.value = cut; o.connect(lp).connect(this.voice(gain, rnd(-0.4, 0.4), t, attack, len, this.score)); o.start(t); o.stop(t + attack + len + 0.1); };
    if (this.bar % 2 === 0) { this.chord = [0, 3, 5, -2, 1][Math.floor(Math.random() * 5)]; for (const d of [0, 4, 9]) play('sawtooth', note(this.chord + d) / 2, t0, beat * 8, 0.09, beat * 1.5, 420 + this.heat * 500); }
    if (Math.random() < 0.75) { let deg = 14 + this.chord; for (let i = 0; i < 4; i++) { if (Math.random() < 0.55) play('triangle', note(deg), t0 + i * beat, beat * 2.2, 0.11, 0.03, 2200); deg += [-2, -1, 1, 2, 3][Math.floor(Math.random() * 5)]; } }
    if (this.heat > 0.12) for (let i = 0; i < 8; i++) { const t = t0 + i * beat / 2; if (i % 4 === 0 || Math.random() < this.heat) play('square', note(this.chord) / 2, t, 0.16, 0.16 * this.heat, 0.005, 300); if (i % 4 === 2) play('sine', 55, t, 0.2, 0.5 * this.heat, 0.004, 400); }
    this.next += beat * 4; this.bar++;
  }
}
