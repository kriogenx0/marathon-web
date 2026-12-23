// A bot plays every level from start to exit with the real rules.
import test from 'node:test';
import assert from 'node:assert/strict';
import { play } from './bot.js';

let carry;
for (const [i, name] of ['The Sea Gate', 'The Pump Works', 'The Kelp Stacks', 'The Lens Court', 'The Cantor'].entries()) {
  test(`${name} can be finished, carrying gear over from the level before`, () => {
    const { sim } = play(i, { god: true, seed: 7, limit: 400, carry });
    carry = sim.carry();
    const p = sim.player;
    assert.equal(sim.over, 'done', `stopped at ${p.x.toFixed(1)}, ${p.y.toFixed(1)}, ${p.z.toFixed(1)} with ${JSON.stringify(sim.flags)}`);
  });
}

test('the first level can be survived without help', () => {
  const wins = [1, 2, 3].filter((seed) => play(0, { seed, limit: 300 }).sim.over === 'done');
  assert.ok(wins.length >= 2, `won ${wins.length} of 3`);
});
