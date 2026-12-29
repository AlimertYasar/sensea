import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { canOpen, goesUnder, layerOf, lookKey, MAX_PIECES, SLOTS, slotOf, toggle, tryonEntry, tryonPhoto } from '../src/lib/tryon.ts';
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

const twin = JSON.parse(readFileSync(new URL('./tryonLayers.json', import.meta.url)));
const shirt = w('shirt', 'top', { type: 'linen_shirt' });
const flannel = w('flannel', 'top', { type: 'flannel_shirt' });
const cardigan = w('cardigan', 'outer', { type: 'cardigan' });

test('every type sits in the same layer as on the server, and the same tops go under a shirt', () => {
  // backend/tests/test_tryon.py holds the server to the same file
  const slots = { outer: 'outer', bottom: 'bottom', one_piece: 'one_piece', shoes: 'shoes', accessory: 'accessory' };
  for (const [type, layer] of Object.entries(twin.layers)) assert.equal(layerOf({ slot: slots[layer] ?? 'top', type }), layer, type);
  assert.deepEqual(Object.keys(twin.layers).filter(goesUnder).sort(), twin.underShirt);
});

test('a shirt goes over the T-shirt in the same slot; each is swapped or taken off alone', () => {
  let p = [tee, shirt].reduce(toggle, []);
  assert.deepEqual(ids(p), ['tee', 'shirt']);
  assert.deepEqual(ids([shirt, tee].reduce(toggle, [])), ['tee', 'shirt']); // in either order
  assert.deepEqual([slotOf(tee), slotOf(shirt), SLOTS.includes('shirt')], ['base', 'base', false]);
  assert.deepEqual(ids(toggle(p, w('tee2', 'top', { type: 'tank' }))), ['tee2', 'shirt']);
  assert.deepEqual(ids(toggle(p, flannel)), ['tee', 'flannel']);
  assert.deepEqual(ids(toggle(p, shirt)), ['tee']);
  assert.deepEqual(ids(toggle(p, tee)), ['shirt']);
  p = [coat, knit].reduce(toggle, p);
  assert.deepEqual(ids(p), ['tee', 'shirt', 'knit', 'coat']);
});

test('a polo, a rugby shirt, a blouse or a dress takes the shirt\'s place', () => {
  for (const type of ['polo', 'striped_polo', 'rugby_shirt', 'zip_training_top', 'blouse', 'off_shoulder']) {
    const top = w('other', 'top', { type });
    assert.deepEqual(ids(toggle([tee, shirt], top)), ['other'], type);
    assert.deepEqual(ids(toggle([top], shirt)), ['shirt'], type);
  }
  assert.deepEqual(ids(toggle([tee, shirt, jeans], dressy)), ['dress']);
  assert.deepEqual(ids(toggle([dressy], shirt)), ['shirt']);
});

test('the shirt can hang open only over a T-shirt with nothing of the sweater layer on', () => {
  assert.equal(canOpen([tee, shirt, coat]), true);
  assert.equal(canOpen([shirt, coat]), false);
  assert.equal(canOpen([tee, coat]), false);
  for (const [slot, type] of [['top', 'knit'], ['top', 'zip_hoodie'], ['top', 'waistcoat'], ['outer', 'cardigan'], ['outer', 'kimono']])
    assert.equal(canOpen([tee, shirt, w('m', slot, { type })]), false, type);
});

test('open and buttoned are two looks; the key holds what is drawn, not what was chosen', () => {
  assert.notEqual(lookKey([tee, shirt], true), lookKey([tee, shirt], false));
  assert.equal(lookKey([tee, shirt]), lookKey([shirt, tee], false)); // no choice kept: buttoned
  assert.equal(lookKey([tee, shirt, cardigan], true), lookKey([tee, shirt, cardigan], false));
  for (const p of [[tee, jeans], [shirt], [shirt, coat], [tee, knit]]) assert.equal(lookKey(p, true), ids(p).sort().join('|')); // as before
});

test('a saved try-on keeps the open shirt; others carry nothing new', () => {
  const save = (pieces, open) => tryonEntry('e', 1, pieces, [], 'img', open).tryon;
  assert.deepEqual(save([tee, shirt], true), { pieces: [], open: true });
  assert.deepEqual(save([tee, shirt]), { pieces: [], open: false });
  assert.deepEqual(save([tee, jeans], undefined), { pieces: [] });
  assert.deepEqual(save([tee, shirt, knit], undefined), { pieces: [] });
  assert.equal(MAX_PIECES, 6);
});

test('the same pieces are the same look', () => {
  assert.equal(lookKey([tee, jeans]), lookKey([jeans, tee]));
  assert.notEqual(lookKey([jeans]), lookKey([{ ...jeans, cut: 'relaxed' }])); // a corrected cut can be drawn again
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
