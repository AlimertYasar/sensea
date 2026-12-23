// node --test tests/   Discover: what may leave the phone, feed pages and filters, copies in the user's own outfits
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  addPage, canShare, copyOf, feedQuery, marked, outfitOf, relaxed, savedCopy, saveChange, shareDraft, sharedPhoto, shareFromCopy, startFilter,
  toggled, wearChange, withOwnFeeling, wornToday,
} from '../src/lib/discover.ts';
import { allOutfits, dayDominant, facets, feelingEntries, groupByDay, hasFeeling, isSaved, outfitHref } from '../src/lib/journal.ts';

const it = (slot, type, name, extra = {}) => ({ slot, type, name, color_hex: '#112233', color_name: 'Lacivert', source: 'ai', ...extra });
const entry = (extra = {}, items = [it('top', 'shirt', 'Keten gömlek'), it('bottom', 'jeans', 'Mavi jean')]) => ({
  id: 'e1', createdAt: 1, text: 'GIZLI duygu metni', occasion: 'work', style: 'casual', favorite: null,
  weather: { temp_c: 8, condition: 'rain', lat: 41.01, city: 'Istanbul' },
  rec: {
    dominant: 'happy', mood_summary: 'GIZLI ozet', emotions: [{ key: 'happy', score: 0.8 }, { key: 'calm', score: 0.2 }, { key: 'sad', score: 0 }],
    outfits: [{ title: 'Güneşli Gün', vibe: 'GIZLI vibe', why: 'GIZLI neden', why_colors: 'GIZLI', why_pieces: 'GIZLI', tip: 'GIZLI ipucu', items }],
  },
  ...extra,
});
const OPT = { fit: 'womenswear', styles: ['casual', 'minimal'], locale: 'tr', named: false, cutouts: {} };
const share = (extra = {}) => ({
  id: 's1', created: 10, title: 'Sakin Mavi', author: null, mine: false, emotions: [{ key: 'calm', score: 1 }], styles: ['minimal'], occasion: 'work',
  fit: 'menswear', locale: 'tr', weather: null, season: 'winter', image: 'https://x/m.webp', thumb: 'https://x/t.webp',
  items: [{ slot: 'top', type: 'shirt', name: '', color_hex: '#112233', color_name: 'Lacivert', own: true, image: 'https://x/p0.webp' }],
  likes: 2, saves: 1, wears: 0, liked: false, saved: false, wearing: false, ...extra,
});
const G = { shirt: 'Gömlek' };
const run = (entries, c) => [...(c.add ? [c.add] : []), ...entries.filter((e) => e.id !== c.remove).map((e) => (c.patch?.id === e.id ? c.patch : e))];

test('a share carries only the listed fields: no written text, no reasons, no place', () => {
  const d = shareDraft(entry(), 0, OPT);
  assert.deepEqual(Object.keys(d).sort(), ['emotions', 'fit', 'items', 'kind', 'locale', 'named', 'occasion', 'styles', 'title', 'weather']);
  assert.deepEqual(d.weather, { temp_c: 8, condition: 'rain' });
  assert.deepEqual(Object.keys(d.items[0]).sort(), ['color_hex', 'color_name', 'name', 'own', 'slot', 'type']);
  assert.doesNotMatch(JSON.stringify(d), /GIZLI|Istanbul|41\.01/);
  assert.equal(d.emotions.length, 2);
});

test('try-ons and copies from Discover cannot be shared', () => {
  const tryon = entry({ tryon: { pieces: [] }, renders: { 0: 'file://me.jpg' } });
  assert.equal(canShare(tryon), false);
  assert.equal(shareDraft(tryon, 0, OPT), null);
  assert.equal(sharedPhoto(tryon, 0), null);
  assert.equal(shareDraft(copyOf(share(), 'saved', G, 'c', 1), 0, OPT), null);
});

test('with a wardrobe piece the model photo stays home and the piece goes as its cleaned picture, unnamed', () => {
  const own = [it('top', 'shirt', 'Annemin gömleği', { source: 'wardrobe', wardrobe_id: 'w1' }), it('bottom', 'jeans', 'Mavi jean')];
  const e = entry({ renders: { 0: 'file://model.jpg' }, pieces: { 0: [null, 'file://p1.jpg'] } }, own);
  const d = shareDraft(e, 0, { ...OPT, cutouts: { w1: 'file://w1-cut.png' } });
  assert.equal(d.image, undefined);
  assert.deepEqual([d.items[0].name, d.items[0].own, d.items[0].image], ['', true, 'file://w1-cut.png']);
  assert.equal(d.items[1].image, undefined);
  // never cleaned: drawn, the original photo is not an option
  assert.equal(shareDraft(e, 0, OPT).items[0].image, undefined);
});

test('an outfit without own pieces goes with its photo and product shots', () => {
  const d = shareDraft(entry({ renders: { 0: 'file://m.jpg' }, pieces: { 0: ['file://p0.jpg', null] } }), 0, OPT);
  assert.equal(d.image, 'file://m.jpg');
  assert.equal(d.items[0].image, 'file://p0.jpg');
  assert.equal('image' in d.items[1], false);
});

test("styles: that day's own style, the saved blend, or the lead style it was made with", () => {
  assert.deepEqual(shareDraft(entry({ todayStyle: 'sporty' }), 0, OPT).styles, ['sporty']);
  assert.deepEqual(shareDraft(entry(), 0, OPT).styles, ['casual', 'minimal']);
  assert.deepEqual(shareDraft(entry({ style: 'classic' }), 0, OPT).styles, ['classic']);
});

test('filters: the profile section by default, weather as degrees and sky, dropping one', () => {
  assert.equal(startFilter('unisex').fit, null);
  const f = { ...startFilter('menswear'), emotions: toggled([], 'happy'), weather: true };
  assert.deepEqual(feedQuery(f, { temp_c: 3, condition: 'snow', lat: 1 }, 24), {
    emotions: ['happy'], looks: [], occasions: [], fit: 'menswear', weather: { temp_c: 3, condition: 'snow' }, offset: 24,
  });
  assert.equal(feedQuery(f, null, 0).weather, undefined);
  assert.deepEqual(relaxed(f, 'emotions').emotions, []);
  assert.equal(relaxed(f, 'weather').weather, false);
  assert.equal(relaxed(f, 'fit').fit, null);
  assert.deepEqual(toggled(['happy'], 'happy'), []);
});

test('pages never repeat a share', () => {
  assert.deepEqual(addPage(['a', 'b'], [{ id: 'b' }, { id: 'c' }, { id: 'c' }]), ['a', 'b', 'c']);
});

test('a press counts once and never below zero', () => {
  const on = marked(share(), 'like', true);
  assert.deepEqual([on.liked, on.likes], [true, 3]);
  assert.equal(marked(on, 'like', true), on);
  assert.equal(marked(share({ wearing: true }), 'wear', false).wears, 0);
});

test('an unnamed wardrobe piece shows its kind, and points at nobody’s wardrobe', () => {
  const o = outfitOf(share(), G);
  assert.equal(o.items[0].name, 'Gömlek');
  assert.equal(o.items[0].wardrobe_id, undefined);
  assert.equal(o.items[0].source, 'ai');
});

test('saving makes one copy with the heart on; taking it back removes it', () => {
  let l = run([], saveChange([], share(), true, G, 'n1', 5));
  assert.equal(l.length, 1);
  assert.equal(isSaved(l[0], 0), true);
  assert.deepEqual(saveChange(l, share(), true, G, 'n2', 6), {});
  assert.deepEqual(outfitHref({ entry: l[0], index: 0 }), { pathname: '/discover/[id]', params: { id: 's1', e: 'n1' } });
  l = run(l, saveChange(l, share(), false, G, 'n3', 7));
  assert.equal(l.length, 0);
});

test('"I’ll wear this": in today’s journal without a feeling or a colour', () => {
  const now = Date.now();
  const l = run([], wearChange([], share(), true, G, 'n1', now));
  assert.equal(hasFeeling(l[0]), false);
  assert.deepEqual(feelingEntries(l), []);
  const day = [...groupByDay(l).values()][0];
  assert.equal(day.length, 1);
  assert.equal(dayDominant(day), null);
  assert.deepEqual(facets(allOutfits(l)).emotions, []);
  assert.equal(wornToday(l, 's1', now)?.id, 'n1');
  assert.equal(run(l, wearChange(l, share(), false, G, 'n2', now)).length, 0);
});

test('a saved copy moves to today when worn, and is still saved when that is taken back', () => {
  const now = Date.now();
  let l = [{ ...copyOf(share(), 'saved', G, 'old', now - 9 * 864e5), renders: { 0: 'file://m' } }];
  l = run(l, wearChange(l, share(), true, G, 'new', now));
  assert.deepEqual(l.map((e) => [e.id, e.discover.kind, isSaved(e, 0), e.renders[0]]), [['new', 'wear', true, 'file://m']]);
  l = run(l, wearChange(l, share(), false, G, 'x', now));
  assert.deepEqual(l.map((e) => [e.discover.kind, isSaved(e, 0)]), [['saved', true]]);
  assert.equal(groupByDay(l).size, 0);
  assert.equal(savedCopy(l, 's1')?.id, 'new');
});

test('the user’s own feeling is optional and can be taken back', () => {
  const e = copyOf(share(), 'wear', G, 'n', 1);
  const felt = withOwnFeeling(e, 'tired');
  assert.equal(hasFeeling(felt), true);
  assert.equal(felt.rec.dominant, 'tired');
  assert.equal(hasFeeling(withOwnFeeling(felt, 'tired')), false);
  assert.equal(shareFromCopy(felt).emotions[0].key, 'calm'); // the page still shows the sharer's
  assert.equal(withOwnFeeling(copyOf(share(), 'saved', G, 'n', 1), 'sad').discover.felt, undefined);
});
