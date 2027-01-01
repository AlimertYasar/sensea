import assert from 'node:assert/strict';
import { test } from 'node:test';

import { moneyLike } from '../src/lib/money.ts';
import { goesUp, planOf, readProduct, sellsYearly, shownPlan, storeDown, yearly } from '../src/lib/plans.ts';

const plan = (tier, period, amount, price) => ({ tier, period, amount, price });
const PM = plan('premium', 'month', 199, '199,00 TL');
const PY = plan('premium', 'year', 1699, '1.699,00 TL');
const XM = plan('plus', 'month', 399, '399,00 TL');
const XY = plan('plus', 'year', 3399, '3.399,00 TL');
const all = [PM, PY, XM, XY];

test('what a year costs a month and saves comes from the store prices', () => {
  assert.deepEqual(yearly(all, 'premium'), { monthly: '141,58 TL', saving: { percent: 28, saved: '689 TL' } });
  assert.deepEqual(yearly(all, 'plus'), { monthly: '283,25 TL', saving: { percent: 29, saved: '1.389 TL' } });
});

test('the percent is rounded down, and each plan has its own', () => {
  const cheap = [PM, plan('premium', 'year', 1680, '1.680,00 TL'), XM, plan('plus', 'year', 4741, '4.741,00 TL')];
  assert.equal(yearly(cheap, 'premium').saving.percent, 29); // 29.65
  assert.equal(yearly(cheap, 'plus').saving, null); // 0.98: "1%" would be a promise too much
  assert.equal(yearly([plan('plus', 'month', 199.99, '$199.99'), plan('plus', 'year', 1799.91, '$1,799.91')], 'plus').saving.percent, 25);
});

test('a year that saves nothing says nothing, and neither does one without a month to compare', () => {
  for (const amount of [2388, 2400]) assert.equal(yearly([PM, plan('premium', 'year', amount, `${amount},00 TL`)], 'premium').saving, null);
  assert.equal(yearly([PY], 'premium').saving, null);
  assert.equal(yearly([PM], 'premium'), null);
  assert.equal(yearly(null, 'premium'), null);
});

test('the choice is there only when the store sells a yearly plan', () => {
  assert.equal(sellsYearly(all), true);
  assert.equal(sellsYearly([PM, XM]), false);
  assert.equal(sellsYearly([PY]), false);
  assert.equal(sellsYearly(null), false);
  assert.equal(shownPlan([PM, PY, XM], 'plus', 'year'), XM); // a tier without a year keeps its month
  assert.equal(shownPlan(all, 'plus', 'year'), XY);
  assert.equal(planOf([], 'plus', 'month'), null);
});

test('a store that gives no products is said, not while it is still asked', () => {
  assert.equal(storeDown(null, true), false);
  assert.equal(storeDown([], true), true);
  assert.equal(storeDown([PM], true), true);
  assert.equal(storeDown([PM, XM], true), false);
  assert.equal(storeDown([], false), false); // web, or a build without a store key
});

test('which change is paid at once', () => {
  const at = (id) => readProduct(id);
  assert.deepEqual(at('sensea_plus_yearly'), { tier: 'plus', period: 'year' });
  assert.deepEqual(at('sensea_premium_monthly:monthly'), { tier: 'premium', period: 'month' });
  assert.equal(goesUp(at('sensea_premium_monthly'), at('sensea_premium_yearly')), true);
  assert.equal(goesUp(at('sensea_premium_yearly'), at('sensea_plus_monthly')), true);
  assert.equal(goesUp(at('sensea_plus_monthly'), at('sensea_plus_yearly')), true);
  assert.equal(goesUp(at('sensea_plus_monthly'), at('sensea_premium_yearly')), false);
  assert.equal(goesUp(at('sensea_premium_yearly'), at('sensea_premium_monthly')), false);
});

test('money is written the way the store writes it', () => {
  assert.equal(moneyLike('₺1.699,00', 141.5833), '₺141,58');
  assert.equal(moneyLike('₺1.699', 141.5833), '₺141,58');
  assert.equal(moneyLike('₺199', 141.5833), '₺141,58');
  assert.equal(moneyLike('$39.99', 1234.5), '$1,234.50');
  assert.equal(moneyLike('1.699,00 TL', 1699, true), '1.699 TL');
  assert.equal(moneyLike('79,99 TL', 79.99, true), '79,99 TL');
  assert.equal(moneyLike('Ücretsiz', 1), null);
});
