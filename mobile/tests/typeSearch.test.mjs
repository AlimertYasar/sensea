// "Tümünü gör" on the add-a-piece screen: finding a garment type by what people call it.
import { test } from 'node:test';
import assert from 'node:assert/strict';

const { searchTypes, typeRows } = await import('../src/lib/typeSearch.ts');
const { GARMENT_SLOTS } = await import('../src/lib/catalog.ts');
const { wardrobeTypes } = await import('../src/lib/styleQuiz.ts');

const all = Object.keys(GARMENT_SLOTS);
const NAMES = {
  knit: 'Triko', half_zip: 'Yarım fermuarlı kazak', cable_knit: 'Saç örgülü kazak', sweater_vest: 'Süveter', flannel_shirt: 'Oduncu gömleği',
  shirt: 'Gömlek', chelsea: 'Chelsea bot', boots: 'Bot', bodysuit: 'Bodysuit', turtleneck: 'Balıkçı yaka', vneck_knit: 'V yaka triko',
};
const PLACES = { top: 'Üst', shoes: 'Ayakkabı' };
const find = (q, types = all) => searchTypes(types, q, NAMES, PLACES);

test('kazak finds every sweater, named ones first, and not the sleeveless vest', () => {
  const got = find('kazak');
  assert.deepEqual(got.slice(0, 2).sort(), ['cable_knit', 'half_zip']);
  for (const t of ['knit', 'turtleneck', 'vneck_knit']) assert.ok(got.includes(t), t);
  assert.ok(!got.includes('sweater_vest'));
});

test('case, accents, softened endings and unfinished words are fine', () => {
  assert.deepEqual(find('SÜVETER'), ['sweater_vest']);
  assert.deepEqual(find('suve'), ['sweater_vest']);
  assert.ok(find('gömlek').includes('flannel_shirt'));
  assert.deepEqual(find('fermuarlı kaz'), ['half_zip']);
});

test('a place finds its pieces; nonsense finds none; an empty search keeps all', () => {
  assert.equal(find('ayakkabı').length >= all.filter((g) => GARMENT_SLOTS[g] === 'shoes').length, true);
  assert.deepEqual(find('qwerty'), []);
  assert.equal(find('  '), all);
});

test('rows: a title per place while browsing, none while searching', () => {
  const men = ['top', 'outer', 'bottom', 'one_piece', 'shoes', 'accessory'].flatMap((s) => wardrobeTypes(s, 'menswear', null));
  const rows = typeRows(men, 4, false);
  assert.deepEqual(rows.filter((r) => r.title).map((r) => r.title), ['top', 'outer', 'bottom', 'shoes', 'accessory']);
  assert.deepEqual(rows.flatMap((r) => r.types ?? []), men);
  assert.ok(rows.every((r) => (r.types?.length ?? 1) <= 4));
  assert.equal(new Set(rows.map((r) => r.key)).size, rows.length);
  assert.ok(typeRows(['knit', 'boots'], 4, true).every((r) => !r.title));
});
