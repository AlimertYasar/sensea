// node --test tests/   (Node 22+: TypeScript types are stripped when importing .ts)
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { dayDominant, groupByDay, monthGrid, savedOutfits } from '../src/lib/journal.ts';

const at = (d, h) => new Date(2026, 11, d, h).getTime();
const entry = (id, ts, dominant, score = 0.6, extra = {}) => ({
  id, createdAt: ts, text: '', occasion: 'everyday', style: 'casual', favorite: null,
  rec: { dominant, emotions: [{ key: dominant, score }], outfits: [{ items: [] }, { items: [] }] }, ...extra,
});

test('groups entries by local day, newest first', () => {
  const m = groupByDay([entry('a', at(9, 9), 'calm'), entry('b', at(9, 18), 'happy'), entry('c', at(8, 10), 'sad')]);
  assert.equal(m.size, 2);
  assert.deepEqual(m.get('2026-11-9').map((e) => e.id), ['b', 'a']);
});

test('day colour: most frequent feeling, then larger share', () => {
  assert.equal(dayDominant([entry('a', 1, 'calm'), entry('b', 2, 'happy'), entry('c', 3, 'happy')]), 'happy');
  assert.equal(dayDominant([entry('a', 1, 'calm', 0.4), entry('b', 2, 'tired', 0.9)]), 'tired');
  assert.equal(dayDominant([]), null);
});

test('month grid starts on Monday and marks today, future and entries', () => {
  const byDay = groupByDay([entry('a', at(9, 9), 'excited')]);
  const g = monthGrid(byDay, 0, new Date(2026, 11, 9, 12));
  // 1 Dec 2026 is a Tuesday: one empty cell first
  assert.equal(g.rows[0][0], null);
  assert.equal(g.rows[0][1].day, 1);
  const cells = g.rows.flat().filter(Boolean);
  assert.equal(cells.length, 31);
  const nine = cells.find((c) => c.day === 9);
  assert.equal(nine.today, true);
  assert.equal(nine.dominant, 'excited');
  assert.equal(cells.find((c) => c.day === 10).future, true);
  assert.ok(g.rows.every((r) => r.length === 7));
});

test('saved outfits: one card per saved outfit, newest first', () => {
  const list = savedOutfits([entry('old', at(1, 9), 'calm', 0.5, { favorite: 1 }), entry('new', at(5, 9), 'happy', 0.5, { favorite: 0 }), entry('none', at(6, 9), 'sad')]);
  assert.deepEqual(list.map((x) => [x.entry.id, x.index]), [['new', 0], ['old', 1]]);
});
