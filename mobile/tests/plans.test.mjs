import assert from 'node:assert/strict';
import { test } from 'node:test';

import { priceOf, storeDown } from '../src/lib/plans.ts';

const both = [
  { tier: 'premium', period: 'month', price: '$3.99' },
  { tier: 'plus', period: 'month', price: '$7.99' },
];

test('a phone shows only what the store says', () => {
  assert.equal(priceOf(both, 'plus', true, '299 TL'), '$7.99');
  assert.equal(priceOf(null, 'plus', true, '299 TL'), null);
  assert.equal(priceOf([], 'premium', true, '149 TL'), null);
  assert.equal(priceOf([], 'premium', false, '149 TL'), '149 TL'); // the website has no store to ask
});

test('a store that gives no products is said, not while it is still asked', () => {
  assert.equal(storeDown(null, true), false);
  assert.equal(storeDown([], true), true);
  assert.equal(storeDown(both.slice(0, 1), true), true);
  assert.equal(storeDown(both, true), false);
  assert.equal(storeDown([], false), false); // web, or a build without a store key
});
