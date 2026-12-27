import { test } from 'node:test';
import assert from 'node:assert/strict';
import { recentOutfits, styleRequest } from '../src/lib/prefs.ts';

const outfit = (type) => ({ items: [{ type, name: 'my own words', color_hex: '#111111' }] });
const entry = (createdAt, more = {}) => ({ createdAt, rec: { outfits: [outfit(`a${createdAt}`), outfit(`b${createdAt}`)] }, ...more });
const profile = { style: 'casual', styles: ['casual'], fit: 'womenswear', fitPref: { top: null, bottom: null }, styleWeights: null, coverage: null };

test('the last ten outfits go along, newest first, as types and colours only', () => {
  const entries = [entry(1), entry(9), ...[2, 3, 4, 5, 6].map((n) => entry(n)), entry(10, { tryon: { pieces: [] } }), entry(11, { discover: { id: 'x', kind: 'saved' } })];
  const got = recentOutfits(entries);
  assert.equal(got.length, 10);
  assert.deepEqual(got.slice(0, 3).map((o) => o.pieces[0].type), ['a9', 'b9', 'a6'], 'try-ons and saved Discover outfits were not suggested');
  assert.deepEqual(got[0], { pieces: [{ type: 'a9', color_hex: '#111111' }] });
  assert.deepEqual(recentOutfits([]), []);
});

test('the coverage choice is only sent for the women’s section and only when made', () => {
  assert.equal('coverage' in styleRequest(profile), false);
  assert.equal(styleRequest({ ...profile, coverage: 'covered' }).coverage, 'covered');
  assert.equal('coverage' in styleRequest({ ...profile, coverage: 'covered', fit: 'menswear' }), false);
});
