// The gauges, messages and chart drawn over the 3D view.
import { CY } from './world.js';
import { WEAPONS } from './defs.js';

const $ = (id) => document.getElementById(id);
const set = (el, text) => { if (el.textContent !== text) el.textContent = text; };

export class Hud {
  constructor() { this.map = $('chart').getContext('2d'); this.big = false; this.seen = new Map(); this.wounds = []; }

  reset() { this.seen.clear(); this.mapAt = 0; $('messages').replaceChildren(); this.flash = 0; this.boss = null; $('boss').hidden = true; }

  message(text) {
    const p = document.createElement('p');
    p.textContent = text;
    $('messages').append(p);
    while ($('messages').children.length > 3) $('messages').firstChild.remove();
    setTimeout(() => p.classList.add('gone'), 3400); setTimeout(() => p.remove(), 4000);
  }

  on(e) {
    if (e.type === 'message') this.message(e.text);
    else if (e.type === 'pickup') this.message(e.label);
    else if (e.type === 'bell') this.message('The bell remembers you. Progress saved.');
    else if (e.type === 'hurt') { this.flash = Math.min(0.75, (this.flash || 0) + 0.2 + e.damage / 60); if (e.angle !== null) { const a = $('from'); a.style.rotate = `${-e.angle}rad`; a.getAnimations().forEach((x) => x.cancel()); a.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 900, fill: 'both' }); } }
    else if (e.type === 'hit') { const c = $('cross'); c.getAnimations().forEach((x) => x.cancel()); c.animate([{ scale: 1.5, color: '#ff8a6a' }, { scale: 1 }], 140); }
    else if (e.type === 'wake' && e.enemy.kind === 'cantor') this.boss = e.enemy;
  }

  frame(sim, dt) {
    const p = sim.player, w = WEAPONS[p.weapon];
    set($('hp'), String(Math.ceil(p.hp))); $('tide').style.height = `${Math.min(100, p.hp)}%`; $('health').classList.toggle('low', p.hp <= 30);
    set($('armor'), p.armor > 0 ? `Shell ${Math.ceil(p.armor)}` : '');
    set($('gun'), w.name); set($('mag'), !w.ammo ? '' : w.mag ? String(p.mags[p.weapon]) : String(p.ammo[w.ammo])); set($('reserve'), w.mag ? String(p.ammo[w.ammo]) : '');
    $('ammo').classList.toggle('low', !!w.mag && p.mags[p.weapon] <= w.mag * 0.25);
    [...$('slots').children].forEach((s, i) => { s.className = i === p.weapon ? 'on' : p.owned[i] ? (sim.canUse(i) ? 'has' : 'dry') : ''; });
    $('key-brass').hidden = !p.keys.brass; $('key-coral').hidden = !p.keys.coral;
    $('air').hidden = !p.under && p.air > 21.9; $('air').firstElementChild.style.width = `${Math.max(0, p.air / 22 * 100)}%`;
    const u = sim.usable; $('use').hidden = !u; if (u) set($('usetext'), u.kind === 'note' ? `Read: ${u.title}` : u.text); $('usebtn').classList.toggle('ready', !!u);
    this.flash = Math.max(0, (this.flash || 0) - dt * 1.4); $('wound').style.opacity = this.flash; $('drown').style.opacity = p.under ? 1 : 0;
    if (this.boss) { $('boss').hidden = this.boss.dead; $('bosslife').style.width = `${Math.max(0, this.boss.hp / this.boss.max * 100)}%`; }
    if (sim.time > (this.mapAt || 0)) { this.mapAt = sim.time + 0.12; this.chart(sim); }
  }

  // The chart: floor you have been near, drawn by height, turned to your heading.
  chart(sim) {
    const g = sim.grid, p = sim.player, plane = g.w * g.d;
    if (sim.flow && sim.flowAt !== this.flowAt) { this.flowAt = sim.flowAt; for (const i of sim.flow.keys()) { const x = i % g.w, z = Math.floor((i % plane) / g.w), y = Math.floor(i / plane); if (Math.hypot(x - p.x, z - p.z) < 11 && Math.abs(y * CY - p.y) < 5 && g.isSolid(x, y - 1, z)) this.seen.set(i, [x, y * CY, z]); } }
    const c = this.map, el = c.canvas, size = this.big ? Math.min(innerWidth, innerHeight) * 0.86 : 150, dpr = Math.min(2, devicePixelRatio || 1);
    if (el.width !== Math.round(size * dpr)) { el.width = el.height = Math.round(size * dpr); el.style.width = el.style.height = `${size}px`; }
    const s = (this.big ? size / 64 : 4.2) * dpr;
    c.setTransform(1, 0, 0, 1, 0, 0); c.clearRect(0, 0, el.width, el.height);
    c.translate(el.width / 2, el.height / 2); c.rotate(p.yaw); c.scale(s, s); c.translate(-p.x, -p.z);
    const cells = [...this.seen.values()].sort((a, b) => Math.abs(b[1] - p.y) - Math.abs(a[1] - p.y));
    for (const [x, y, z] of cells) { const d = y - p.y; c.fillStyle = Math.abs(d) < 1.6 ? '#9fcfc0' : d > 0 ? '#5d8b86' : '#31585a'; c.fillRect(x - 0.03, z - 0.03, 1.06, 1.06); }
    const dot = (x, z, r, f) => { c.fillStyle = f; c.beginPath(); c.arc(x, z, r, 0, 6.3); c.fill(); };
    for (const d of sim.doors) if (this.near(d, g)) { c.fillStyle = d.key === 'coral' ? '#e0604f' : d.key === 'brass' ? '#f0bd5e' : d.flag && !sim.flags[d.flag] ? '#63e6d0' : '#1d3436'; c.fillRect(d.x, d.z, d.w, d.d); }
    for (const b of sim.level.bells) if (this.seen.has(g.i(Math.floor(b.x), Math.round(b.y / CY), Math.floor(b.z)))) dot(b.x, b.z, 0.6, '#f0bd5e');
    const o = sim.level.goal; if (this.seen.has(g.i(Math.floor(o.x), Math.round(o.y / CY), Math.floor(o.z))) && (!o.flag || sim.flags[o.flag])) dot(o.x, o.z, 0.9, '#fff');
    c.translate(p.x, p.z); c.rotate(-p.yaw); c.fillStyle = '#ff7a5c'; c.beginPath(); c.moveTo(0, -1.3); c.lineTo(0.85, 0.9); c.lineTo(0, 0.45); c.lineTo(-0.85, 0.9); c.fill();
  }
  near(d, g) { const y = Math.round(d.y / CY); for (const [x, z] of [[d.x, d.z], [d.x - 1, d.z], [d.x + d.w, d.z], [d.x, d.z - 1], [d.x, d.z + d.d]]) if (this.seen.has(g.i(x, y, z))) return true; return false; }
  toggle() { this.big = !this.big; $('chart').classList.toggle('big', this.big); this.mapAt = 0; }
}
