import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canTryOn, togglePick, tryonEntry, tryonPhoto } from '../src/lib/tryon.ts';
import { allOutfits, facets, filterOutfits, groupByDay, isSaved, NO_FILTER, outfitHref } from '../src/lib/journal.ts';

const w = (id, slot, over = {}) => ({ id, slot, type: 'x', name: id, color_hex: '#112233', color_name: 'mavi', warmth: 'medium', photoUri: `${id}.jpg`, createdAt: 1, ...over });
const ids = (l) => l.map((p) => p.id);

test('one piece per place: a second top replaces the first, tapping again takes it off', () => {
  let p = togglePick([], w('t1', 'top'));
  p = togglePick(p, w('s1', 'shoes'));
  p = togglePick(p, w('b1', 'bottom'));
  assert.deepEqual(ids(p), ['t1', 'b1', 's1']); // head to toe
  p = togglePick(p, w('t2', 'top'));
  assert.deepEqual(ids(p), ['t2', 'b1', 's1']);
  assert.deepEqual(ids(togglePick(p, w('b1', 'bottom'))), ['t2', 's1']);
});

test('a dress replaces the top and the bottom, and the other way round', () => {
  const p = togglePick([w('t', 'top'), w('b', 'bottom'), w('s', 'shoes')], w('d', 'one_piece'));
  assert.deepEqual(ids(p), ['d', 's']);
  assert.deepEqual(ids(togglePick(p, w('b2', 'bottom'))), ['b2', 's']);
});

test('at most four pieces, but a swap in a taken place still works', () => {
  const four = [w('t', 'top'), w('o', 'outer'), w('b', 'bottom'), w('s', 'shoes')];
  assert.equal(togglePick(four, w('a', 'accessory')), four);
  assert.deepEqual(ids(togglePick(four, w('s2', 'shoes'))), ['t', 'o', 'b', 's2']);
});

test('the card needs photos for two different places', () => {
  assert.equal(canTryOn([w('a', 'top'), w('b', 'top')]), false);
  assert.equal(canTryOn([w('a', 'top'), w('b', 'one_piece')]), false);
  assert.equal(canTryOn([w('a', 'top'), w('b', 'shoes', { photoUri: '' })]), false);
  assert.equal(canTryOn([w('a', 'top'), w('b', 'shoes')]), true);
});

test('the original photo is sent, not the product shot', () => {
  assert.equal(tryonPhoto(w('a', 'top', { cutoutUri: 'cut.png' })), 'a.jpg');
  assert.equal(tryonPhoto(w('a', 'top', { photoUri: '', cutoutUri: 'cut.png' })), 'cut.png');
});

test('a saved try-on is in "My outfits" but not in the journal or the feeling filters', () => {
  const e = tryonEntry('e1', 1000, [w('t', 'top'), w('b', 'bottom')], [{ id: 't', verdict: 'ok' }], 'img');
  const list = allOutfits([e]);
  assert.equal(list.length, 1);
  assert.equal(isSaved(e, 0), true);
  assert.equal(outfitHref(list[0]).pathname, '/wardrobe/try');
  assert.equal(groupByDay([e]).size, 0);
  assert.deepEqual(facets(list), { emotions: [], occasions: [], photo: true, wardrobe: true });
  assert.equal(filterOutfits(list, { ...NO_FILTER, emotions: ['calm'] }).length, 0);
  assert.equal(filterOutfits(list, { ...NO_FILTER, occasions: ['everyday'] }).length, 0);
  assert.equal(filterOutfits(list, { ...NO_FILTER, wardrobe: true }).length, 1);
});
