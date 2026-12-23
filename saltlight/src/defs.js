// Tuning tables for weapons, creatures and pickups.

export const WEAPONS = [
  { id: 'gaff', name: 'Gaff hook', kind: 'melee', damage: 34, range: 2.4, rate: 0.45, auto: true },
  { id: 'rivet', name: 'Rivet driver', kind: 'ray', damage: 14, pellets: 1, spread: 0.012, rate: 0.15, auto: true, ammo: 'rivets', mag: 16, reload: 1.1 },
  { id: 'horn', name: 'Scatterhorn', kind: 'ray', damage: 10, pellets: 10, spread: 0.075, rate: 0.8, auto: true, ammo: 'grit', mag: 5, reload: 1.5 },
  { id: 'arc', name: 'Arc lamp', kind: 'beam', damage: 9, range: 15, rate: 0.07, auto: true, ammo: 'charge', chain: 5.5 },
  { id: 'bell', name: 'Bell mortar', kind: 'lob', damage: 110, radius: 4.2, speed: 17, rate: 0.95, auto: true, ammo: 'bells', mag: 3, reload: 1.7 },
];
export const AMMO_MAX = { rivets: 160, grit: 40, charge: 240, bells: 15 };

export const ENEMIES = {
  scuttler: { name: 'Scuttler', hp: 32, r: 0.45, h: 0.8, speed: 4.4, sight: 22, melee: 9, reach: 1.25, rate: 0.9, leap: true, pain: 0.5 },
  drifter: { name: 'Drifter', hp: 45, r: 0.5, h: 1.3, speed: 2.4, sight: 26, flies: true, shot: 'spore', damage: 9, range: 20, near: 6, rate: 1.9, pain: 0.35 },
  urchin: { name: 'Urchin', hp: 24, r: 0.45, h: 0.9, speed: 6.6, sight: 20, fuse: 1.7, damage: 30, radius: 3.2, pain: 0 },
  wader: { name: 'Wader', hp: 150, r: 0.5, h: 2.3, speed: 2.9, sight: 30, shot: 'needle', burst: 3, damage: 8, range: 26, near: 7, rate: 2.1, melee: 16, reach: 1.7, pain: 0.15 },
  cantor: { name: 'The Cantor', hp: 2100, r: 2, h: 4, speed: 2.2, sight: 80, flies: true, boss: true, damage: 12, range: 60, near: 9, rate: 1.6, pain: 0 },
};

export const SHOTS = {
  spore: { speed: 9, r: 0.16, life: 4 },
  needle: { speed: 21, r: 0.06, life: 3 },
  hymn: { speed: 8, r: 0.24, life: 6 },
  bell: { speed: 17, r: 0.14, life: 2.6, gravity: 12, bounce: 0.45 },
};

const ammo = (kind, n, label) => ({ ammo: kind, n, label });
export const ITEMS = {
  tonic: { hp: 25, label: 'Tonic' },
  flask: { hp: 100, over: 150, label: 'Lamp-keeper\'s flask' },
  plate: { armor: 50, label: 'Shell plate' },
  rivets: ammo('rivets', 32, 'Rivets'),
  grit: ammo('grit', 8, 'Salt grit'),
  charge: ammo('charge', 60, 'Charge jar'),
  bells: ammo('bells', 3, 'Bell shells'),
  'w-rivet': { weapon: 1, label: 'Rivet driver' },
  'w-horn': { weapon: 2, label: 'Scatterhorn' },
  'w-arc': { weapon: 3, label: 'Arc lamp' },
  'w-bell': { weapon: 4, label: 'Bell mortar' },
  'k-brass': { key: 'brass', label: 'Brass key' },
  'k-coral': { key: 'coral', label: 'Coral key' },
};

export const DIFFICULTY = {
  calm: { name: 'Calm water', taken: 0.5, hp: 0.8 },
  swell: { name: 'Rising swell', taken: 1, hp: 1 },
  storm: { name: 'Storm surge', taken: 1.6, hp: 1.25 },
};
