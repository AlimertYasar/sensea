import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { canOpen, followLook, goesUnder, layerOf, lookKey, MAX_PIECES, SLOTS, slotOf, toggle, tryonEntry, tryonPhoto, tuckDefault, tuckFor, waistTop } from '../src/lib/tryon.ts';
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

const trousers = w('trousers', 'bottom', { type: 'pleated_trousers' });
const skirt = w('skirt', 'bottom', { type: 'skirt' });
const blouse = w('blouse', 'top', { type: 'blouse' });
const BARE = { pieces: [], image: null };
/** What the screen shows for these pieces: the piece the choice is about, and the choice. */
const tucked = (pieces, { open, tucks = {}, look = BARE } = {}) => [waistTop(pieces, open)?.id, tuckFor(pieces, open, tucks, look)];

test('tuck 1: a T-shirt and jeans: the choice is there, outside', () => {
  assert.deepEqual(tucked([tee, jeans]), ['tee', 'out']);
  for (const type of ['joggers', 'leggings', 'shorts', 'tailored_shorts', 'athletic_shorts'])
    assert.deepEqual(tucked([tee, w('b', 'bottom', { type })]), ['tee', 'out'], type);
});

test('tuck 2: a shirt with trousers and a blouse with a skirt start inside', () => {
  assert.deepEqual(tucked([shirt, trousers]), ['shirt', 'in']);
  assert.deepEqual(tucked([blouse, skirt]), ['blouse', 'in']);
  assert.deepEqual(tucked([shirt, jeans]), ['shirt', 'out']);
  assert.deepEqual(tucked([flannel, trousers]), ['flannel', 'out']);
});

test('tuck 3: under an open shirt the choice is about the T-shirt', () => {
  assert.deepEqual(tucked([tee, shirt, trousers], { open: true }), ['tee', 'out']);
  assert.deepEqual(tucked([tee, shirt, trousers, coat], { open: true }), ['tee', 'out']); // a coat changes nothing
});

test('tuck 4: with the shirt buttoned over it the choice is about the shirt', () => {
  assert.deepEqual(tucked([tee, shirt, trousers], { open: false }), ['shirt', 'in']);
  assert.deepEqual(tucked([shirt, trousers], { open: true }), ['shirt', 'in']); // nothing under it: never open
});

test('tuck 5: no choice under a sweater, and nothing of it is kept', () => {
  for (const [slot, type] of [['top', 'knit'], ['top', 'sweatshirt'], ['top', 'waistcoat'], ['outer', 'cardigan'], ['outer', 'kimono']]) {
    const p = [tee, w('m', slot, { type }), jeans];
    assert.deepEqual(tucked(p, { tucks: { tee: 'in' } }), [undefined, undefined], type);
    assert.deepEqual(tryonEntry('e', 1, p, [], 'img', undefined, 'in').tryon, { pieces: [] });
  }
});

test('tuck 6: no choice with a dress, without trousers, or for a top that is never tucked in', () => {
  for (const type of ['dress', 'jumpsuit', 'overalls']) assert.deepEqual(tucked([w('d', 'one_piece', { type }), shoes]), [undefined, undefined], type);
  assert.deepEqual(tucked([tee, coat, shoes]), [undefined, undefined]);
  for (const type of twin.noTuck) assert.deepEqual(tucked([w('t', 'top', { type }), jeans]), [undefined, undefined], type);
  assert.deepEqual(tucked([w('t', 'top', { type: 'bodysuit' }), shirt, jeans], { open: true }), [undefined, undefined]);
});

test('tuck 7: a choice stays when the trousers change; untouched, the default follows them', () => {
  assert.equal(tuckFor([shirt, jeans], undefined, { shirt: 'in' }, BARE), 'in');
  assert.equal(tuckFor([shirt, trousers], undefined, { shirt: 'out' }, BARE), 'out');
  assert.equal(tuckFor([shirt, jeans], undefined, {}, BARE), 'out');
  assert.equal(tuckFor([shirt, trousers], undefined, {}, BARE), 'in');
});

test('tuck 8: another top comes with its own default', () => {
  assert.equal(tuckFor([shirt, trousers], undefined, { tee: 'out' }, BARE), 'in');
  assert.equal(tuckFor([tee, trousers], undefined, { shirt: 'in' }, BARE), 'out');
});

test('tuck 9: the choice is back when the trousers are', () => {
  const tucks = { tee: 'in' };
  assert.equal(tuckFor([tee], undefined, tucks, BARE), undefined);
  assert.equal(tuckFor([tee, jeans], undefined, tucks, BARE), 'in');
});

test('tuck 10: inside and outside are two looks; where it can\'t be chosen the key is the old one', () => {
  assert.equal(lookKey([tee, jeans], undefined, 'in'), 'jeans|tee|in');
  assert.equal(lookKey([tee, jeans], undefined, 'out'), 'jeans|tee|out');
  assert.equal(lookKey([tee, shirt, jeans], true, 'in'), 'jeans|shirt|tee|open|in');
  for (const [p, old] of [[[tee, knit, jeans], 'jeans|knit|tee'], [[dressy, shoes], 'dress|shoes'], [[tee, shoes], 'shoes|tee'], [[tee, shirt], 'shirt|tee|buttoned']])
    assert.equal(lookKey(p, undefined, 'in'), old);
});

test('tuck 11: the lists and the default are the same as on the server', () => {
  // backend/tests/test_tryon.py holds the server to the same file
  const of = (...layers) => Object.keys(twin.layers).filter((x) => layers.includes(twin.layers[x]));
  assert.deepEqual(of('base', 'shirt').filter((type) => !waistTop([w('t', 'top', { type }), jeans])).sort(), twin.noTuck);
  for (const top of of('base', 'shirt'))
    for (const bottom of of('bottom'))
      assert.equal(tuckDefault(top, bottom), twin.tuckIn.tops.includes(top) && twin.tuckIn.bottoms.includes(bottom) ? 'in' : 'out', `${top} ${bottom}`);
});

test('a look saved before the choice existed shows neither, until one is tapped or a piece changes', () => {
  const old = { pieces: [tee, jeans], image: 'img' };
  assert.equal(tuckFor(old.pieces, undefined, {}, old), undefined);
  assert.equal(tuckFor(old.pieces, undefined, { tee: 'out' }, old), 'out');
  assert.equal(tuckFor([...old.pieces, shoes], undefined, {}, old), 'out');
  assert.deepEqual(followLook({ tee: 'in', shirt: 'in' }, old), { shirt: 'in' }); // an earlier choice says nothing about it
});

test('going back to a look brings its choice back, and leaves an untouched default untouched', () => {
  const look = (tuck) => ({ pieces: [tee, jeans], image: 'img', tuck });
  assert.deepEqual(followLook({ tee: 'out' }, look('in')), { tee: 'in' });
  assert.deepEqual(followLook({}, look('in')), { tee: 'in' });
  assert.deepEqual(followLook({}, look('out')), {});
  assert.deepEqual(followLook({ tee: 'in' }, BARE), { tee: 'in' });
});

test('a saved try-on keeps inside or outside', () => {
  assert.deepEqual(tryonEntry('e', 1, [tee, jeans], [], 'img', undefined, 'in').tryon, { pieces: [], tuck: 'in' });
  assert.deepEqual(tryonEntry('e', 1, [tee, shirt, jeans], [], 'img', true, 'out').tryon, { pieces: [], open: true, tuck: 'out' });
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
