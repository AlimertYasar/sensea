// node --test tests/   "My outfits": flattening, filters, search, month rows, wardrobe gaps (src/lib/journal.ts)
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  allOutfits, facets, filterActive, filterOutfits, fold, fromWardrobe, isOwnPiece, monthRows, NO_FILTER, plateView, searchOutfits,
  wardrobeGap,
} from '../src/lib/journal.ts';

const it = (name, color_name, extra = {}) => ({ slot: 'top', type: 'tshirt', name, color_hex: '#111111', color_name, ...extra });
const entry = (id, ts, dominant, outfits, extra = {}) => ({
  id, createdAt: ts, text: '', occasion: 'everyday', style: 'casual', favorite: null,
  rec: { dominant, emotions: [{ key: dominant, score: 1 }], outfits }, ...extra,
});
const at = (m, d) => new Date(2026, m, d, 12).getTime();

const A = entry('a', at(11, 9), 'happy', [
  { title: 'Güneşli Gün', items: [it('Keten gömlek', 'Hardal sarısı'), it('Jean', 'Mavi', { slot: 'bottom', wardrobe_id: 'w1' })] },
  { title: 'Hafif Enerji', items: [it('İpek bluz', 'Şeftali')] },
], { occasion: 'work', renders: { 1: 'file://x.jpg' } });
const B = entry('b', at(10, 20), 'calm', [{ title: 'Sakin Mavi', items: [it('Örgü hırka', 'Açık mavi', { source: 'ai' })] }], { trial: true });
const C = entry('c', at(11, 1), 'sad', [{ title: 'Yumuşak', items: [it('Şal', 'Gri', { source: 'wardrobe', wardrobe_id: 'w9' })] }]);

test('every outfit of every entry, trial ones too, newest first', () => {
  const l = allOutfits([B, A, C]);
  assert.deepEqual(l.map((r) => `${r.entry.id}:${r.index}`), ['a:0', 'a:1', 'c:0', 'b:0']);
});

test('own pieces: source wins, older outfits fall back to wardrobe_id', () => {
  assert.equal(isOwnPiece({ wardrobe_id: 'x' }), true);
  assert.equal(isOwnPiece({ wardrobe_id: null }), false);
  assert.equal(isOwnPiece({ source: 'ai', wardrobe_id: 'x' }), false);
  assert.equal(isOwnPiece({ source: 'wardrobe' }), true);
  const l = allOutfits([A, B, C]);
  assert.deepEqual(l.filter(fromWardrobe).map((r) => `${r.entry.id}:${r.index}`), ['a:0', 'c:0']);
});

test('filters: any chosen feeling, any chosen occasion, photo and wardrobe chips; several at once', () => {
  const l = allOutfits([A, B, C]);
  const ids = (f) => filterOutfits(l, { ...NO_FILTER, ...f }).map((r) => `${r.entry.id}:${r.index}`);
  assert.deepEqual(ids({ emotions: ['happy', 'sad'] }), ['a:0', 'a:1', 'c:0']);
  assert.deepEqual(ids({ occasions: ['work'] }), ['a:0', 'a:1']);
  assert.deepEqual(ids({ photo: true }), ['a:1']);
  assert.deepEqual(ids({ wardrobe: true }), ['a:0', 'c:0']);
  assert.deepEqual(ids({ emotions: ['happy'], wardrobe: true }), ['a:0']);
  assert.deepEqual(ids({ emotions: ['calm'], photo: true }), []);
  assert.equal(filterActive(NO_FILTER), false);
  assert.equal(filterActive({ ...NO_FILTER, photo: true }), true);
});

test('search: title, piece and colour names; case and Turkish letters do not matter', () => {
  const l = allOutfits([A, B, C]);
  const ids = (q) => searchOutfits(l, q).map((r) => `${r.entry.id}:${r.index}`);
  assert.equal(fold('ŞIK İpek ÇANTA ğü ö'), 'sik ipek canta gu o');
  assert.deepEqual(ids('gunesli'), ['a:0']);
  assert.deepEqual(ids('IPEK'), ['a:1']);
  assert.deepEqual(ids('hardal'), ['a:0']);
  assert.deepEqual(ids('acik MAVI'), ['b:0']);
  assert.deepEqual(ids('mavi'), ['a:0', 'b:0']);
  assert.deepEqual(ids('  '), ['a:0', 'a:1', 'c:0', 'b:0']);
  assert.deepEqual(ids('yok böyle'), []);
});

test('facets list only what is there, most common first', () => {
  const f = facets(allOutfits([A, B, C]));
  assert.deepEqual(f.emotions, ['happy', 'sad', 'calm']);
  assert.deepEqual(f.occasions, ['work', 'everyday']);
  assert.equal(f.photo, true);
  assert.equal(f.wardrobe, true);
});

test('month rows: a header per month, then rows of two cards', () => {
  const rows = monthRows(allOutfits([A, B, C]));
  assert.deepEqual(rows.map((r) => (r.kind === 'month' ? new Date(r.ts).getMonth() : r.cards.length)), [11, 2, 1, 10, 1]);
  assert.equal(new Set(rows.map((r) => r.key)).size, rows.length); // keys are unique
  assert.deepEqual(monthRows([]), []);
});

test('wardrobe gap: the first suggested piece in a slot the wardrobe has nothing of', () => {
  const items = [it('a', 'x', { slot: 'top', source: 'wardrobe' }), it('b', 'x', { slot: 'bottom', source: 'ai' }),
    it('c', 'x', { slot: 'shoes', source: 'ai' }), it('d', 'x', { slot: 'accessory', source: 'ai' })];
  assert.equal(wardrobeGap(items, []), 'empty');
  assert.equal(wardrobeGap(items, [{ slot: 'top' }, { slot: 'shoes' }]), 'bottom');
  assert.equal(wardrobeGap(items, [{ slot: 'top' }, { slot: 'bottom' }, { slot: 'shoes' }]), null); // ai by choice, not a gap
  assert.equal(wardrobeGap([it('d', 'x', { slot: 'accessory' })], [{ slot: 'top' }]), null); // accessories never nag
});

test('an outfit without a photo opens on its pieces, whatever the mode', () => {
  const v = (mode, photo, rendering = false, showPieces = false) => plateView({ mode, photo, rendering, showPieces });
  for (const mode of ['real', 'wardrobe']) {
    assert.equal(v(mode, true), 'photo');
    assert.equal(v(mode, false), 'offer'); // the second outfit: pieces + "create realistic image"
    assert.equal(v(mode, false, false, true), 'offer');
    assert.equal(v(mode, false, true), 'waiting');
    assert.equal(v(mode, true, true), 'waiting');
    assert.equal(v(mode, true, false, true), 'pieces');
  }
  assert.equal(v('drawing', true), 'pieces');
  assert.equal(v(undefined, false), 'pieces');
});
