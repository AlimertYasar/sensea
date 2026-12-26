// node --test tests/   (Node 22+: TypeScript types are stripped when importing .ts)
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { dayDominant, fitEntries, groupByDay, isSaved, monthGrid, normalizeEntry, savedOutfits, toggleHeart, withFeedback } from '../src/lib/journal.ts';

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
  const list = savedOutfits([
    entry('old', at(1, 9), 'calm', 0.5, { feedback: { 1: 'like' } }),
    entry('new', at(5, 9), 'happy', 0.5, { feedback: { 0: 'like' } }),
    entry('none', at(6, 9), 'sad', 0.5, { feedback: { 0: 'dislike' } }),
  ]);
  assert.deepEqual(list.map((x) => [x.entry.id, x.index]), [['new', 0], ['old', 1]]);
});

test('heart: saved + liked together, pressed again takes both back', () => {
  let e = { favorite: null, feedback: {} };
  e = toggleHeart(e, 1);
  assert.deepEqual(e, { favorite: 1, feedback: { 1: 'like' } });
  assert.equal(isSaved(e, 1), true);
  e = toggleHeart(e, 0);
  assert.equal(e.favorite, 0);
  e = toggleHeart(e, 0);
  assert.deepEqual(e, { favorite: 1, feedback: { 1: 'like' } });
  e = toggleHeart(e, 1);
  assert.deepEqual(e, { favorite: null, feedback: {} });
});

test("don't suggest this takes the heart away", () => {
  const e = withFeedback(toggleHeart({ favorite: null, feedback: {} }, 0), 0, 'dislike');
  assert.deepEqual(e, { favorite: null, feedback: { 0: 'dislike' } });
});

test('old favourites and likes move to the heart without losing anything', () => {
  // old favourite only -> saved + liked
  assert.deepEqual(normalizeEntry({ favorite: 1, feedback: undefined }), { favorite: 1, feedback: { 1: 'like' } });
  // old like only -> saved
  assert.deepEqual(normalizeEntry({ favorite: null, feedback: { 0: 'like' } }), { favorite: 0, feedback: { 0: 'like' } });
  // favourite of one outfit, dislike of the other -> both kept
  assert.deepEqual(normalizeEntry({ favorite: 0, feedback: { 1: 'dislike' } }), { favorite: 0, feedback: { 0: 'like', 1: 'dislike' } });
  // favourite + dislike of the same outfit -> the saved outfit is kept
  assert.deepEqual(normalizeEntry({ favorite: 0, feedback: { 0: 'dislike' } }), { favorite: 0, feedback: { 0: 'like' } });
  // nothing to move: same object back, and running it twice changes nothing
  const plain = { favorite: null, feedback: { 1: 'dislike' } };
  assert.equal(normalizeEntry(plain), plain);
  const once = normalizeEntry({ favorite: 1, feedback: {} });
  assert.equal(normalizeEntry(once), once);
});

test('a full device keeps the newest and the hearted outfits, and what the account has not received yet', () => {
  const e = (id, createdAt, over = {}) => ({ id, createdAt, favorite: null, rec: { outfits: [{ items: [] }] }, ...over });
  const list = [e('new', 9), e('mid', 5), e('hearted', 2, { feedback: { 0: 'like' } }), e('old', 1)];
  assert.deepEqual(fitEntries(list, 4), { kept: list, dropped: [] });
  const three = fitEntries(list, 3);
  assert.deepEqual([three.kept.map((x) => x.id), three.dropped.map((x) => x.id)], [['new', 'mid', 'hearted'], ['old']]);
  assert.deepEqual(fitEntries(list, 2).kept.map((x) => x.id), ['new', 'hearted']);
  assert.deepEqual(fitEntries(list, 3, (x) => x.id === 'old').kept.map((x) => x.id), ['new', 'hearted', 'old']);
});
