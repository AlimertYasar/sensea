import { test } from 'node:test';
import assert from 'node:assert/strict';
import { layerOf, lookKey, planStep, toggle, tryonEntry, tryonPhoto } from '../src/lib/tryon.ts';
import { allOutfits, facets, filterOutfits, groupByDay, isSaved, NO_FILTER, outfitHref } from '../src/lib/journal.ts';

const w = (id, slot, over = {}) => ({ id, slot, type: 'x', name: id, color_hex: '#112233', color_name: 'mavi', warmth: 'medium', photoUri: `${id}.jpg`, createdAt: 1, ...over });
const ids = (l) => l.map((p) => p.id);

const tee = w('tee', 'top', { type: 'tshirt' });
const hoodie = w('hoodie', 'top', { type: 'hoodie' });
const knit = w('knit', 'top', { type: 'knit' });
const coat = w('coat', 'outer', { type: 'coat' });
const jeans = w('jeans', 'bottom', { type: 'jeans' });
const dressy = w('dress', 'one_piece', { type: 'dress' });
const shoes = w('shoes', 'shoes', { type: 'sneakers' });

test('a sweater goes over a T-shirt and a coat over both; another sweater replaces the first', () => {
  let p = [tee, hoodie, coat, jeans].reduce(toggle, []);
  assert.deepEqual(ids(p), ['tee', 'hoodie', 'coat', 'jeans']);
  p = toggle(p, knit);
  assert.deepEqual(ids(p), ['tee', 'knit', 'coat', 'jeans']);
  assert.deepEqual(ids(toggle(p, coat)), ['tee', 'knit', 'jeans']); // tapped again: off
  assert.equal(layerOf(w('c', 'outer', { type: 'cardigan' })), 'mid');
});

test('a dress replaces the T-shirt and the trousers, not the sweater or the shoes', () => {
  assert.deepEqual(ids(toggle([tee, knit, jeans, shoes], dressy)), ['knit', 'dress', 'shoes']);
  assert.deepEqual(ids(toggle([dressy, shoes], jeans)), ['jeans', 'shoes']);
});

test('adding or swapping a layer is drawn over the current look', () => {
  assert.deepEqual(planStep([], [tee]), { over: false, add: [tee], worn: [], replaced: [], drawings: 1 });
  assert.deepEqual(planStep([tee], [tee, hoodie]), { over: true, add: [hoodie], worn: [tee], replaced: [], drawings: 1 });
  assert.deepEqual(planStep([tee, hoodie], [tee, knit]), { over: true, add: [knit], worn: [tee], replaced: [hoodie], drawings: 1 });
});

test('taking something off starts again from the bare model', () => {
  const s = planStep([tee, hoodie, jeans], [tee, jeans]);
  assert.equal(s.over, false);
  assert.deepEqual(ids(s.add), ['tee', 'jeans']);
  assert.equal(planStep([dressy], [jeans]).over, false); // the dress covered more than the jeans do
});

test('more than three pieces take two drawings', () => {
  assert.equal(planStep([], [tee, hoodie, jeans]).drawings, 1);
  assert.equal(planStep([], [tee, hoodie, coat, jeans, shoes]).drawings, 2);
});

test('the same pieces are the same look', () => {
  assert.equal(lookKey([tee, jeans]), lookKey([jeans, tee]));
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
