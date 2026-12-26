import assert from 'node:assert/strict';
import test from 'node:test';

import { beatMs, judge, offBeat, scoreTaps } from '../src/utils/beat.js';
import { ago, clock, count, dayLabel, length, localInput } from '../src/utils/format.js';
import { move, nextIndex, removeAt, shuffleAfter } from '../src/utils/queue.js';

const q = ['a', 'b', 'c', 'd'];

test('next track follows repeat settings', () => {
  assert.equal(nextIndex({ queue: q, index: 1, repeat: 'off' }, true), 2);
  assert.equal(nextIndex({ queue: q, index: 3, repeat: 'off' }, true), -1);
  assert.equal(nextIndex({ queue: q, index: 3, repeat: 'all' }, true), 0);
  assert.equal(nextIndex({ queue: q, index: 1, repeat: 'one' }, true), 1);
  assert.equal(nextIndex({ queue: q, index: 1, repeat: 'one' }, false), 2); // pressing Next still moves on
  assert.equal(nextIndex({ queue: [], index: -1, repeat: 'all' }, true), -1);
});
test('shuffle keeps what has played and loses nothing', () => {
  const out = shuffleAfter(q, 1, () => 0);
  assert.deepEqual(out.slice(0, 2), ['a', 'b']);
  assert.deepEqual([...out].sort(), q);
});
test('removing and moving queue items', () => {
  assert.deepEqual(removeAt(q, 2, 0), { queue: ['b', 'c', 'd'], index: 1 });
  assert.deepEqual(removeAt(q, 1, 3), { queue: ['a', 'b', 'c'], index: 1 });
  assert.deepEqual(removeAt(['a'], 0, 0), { queue: [], index: -1 });
  assert.deepEqual(move(q, 0, 2), ['b', 'c', 'a', 'd']);
  assert.deepEqual(move(q, 0, -1), q);
});
test('beat scoring', () => {
  assert.equal(beatMs(120), 500);
  assert.equal(offBeat(490, 120), -10);
  assert.equal(offBeat(1020, 120), 20);
  assert.equal(judge(10).points, 1);
  assert.equal(judge(-200).label, 'Early');
  const perfect = Array.from({ length: 21 }, (_, i) => i * 500);
  assert.equal(scoreTaps(perfect, 120, 0, 10000), 100);
  assert.equal(scoreTaps([], 120, 0, 10000), 0);
  assert.ok(scoreTaps(Array.from({ length: 200 }, (_, i) => i * 50), 120, 0, 10000) < 20); // mashing does not work
});
test('formatting', () => {
  assert.equal(clock(83000), '1:23');
  assert.equal(clock(3723000), '1:02:03');
  assert.equal(length(4_500_000), '1 h 15 min');
  assert.equal(count(1, 'track'), '1 track');
  assert.equal(count(0, 'person', 'people'), '0 people');
  assert.equal(ago('2026-01-01T00:00:00Z', Date.parse('2026-01-01T03:10:00Z')), '3 h ago');
  assert.equal(dayLabel(new Date(2026, 0, 2, 9).toISOString(), new Date(2026, 0, 1, 23)), 'Tomorrow');
  assert.equal(localInput(new Date(2026, 0, 2, 9, 5)), '2026-01-02T09:05');
});
