import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ELIGIBLE, findTrialOffer, shouldOfferTrial, trialTransition, weekKey } from '../src/lib/trialOffer.ts';

const iosPkg = (id, intro, type = 'MONTHLY') => ({
  identifier: `$rc_${id}`,
  packageType: type,
  product: { identifier: id, priceString: '149,99 TL', introPrice: intro, subscriptionOptions: null },
});
const free7 = { price: 0, periodUnit: 'DAY', periodNumberOfUnits: 7, cycles: 1 };
const phase = (unit, value, micros = 0) => ({ billingPeriod: { unit, value }, price: { amountMicros: micros } });
const option = (id, free, extra = {}) => ({ id, isBasePlan: false, tags: [], freePhase: free, ...extra });
const androidPkg = (id, options, type = 'MONTHLY') => ({
  identifier: `$rc_${id}`,
  packageType: type,
  product: { identifier: `${id}:monthly`, priceString: '149,99 TL', introPrice: null, subscriptionOptions: options },
});

test('iOS: offer only when the store says ELIGIBLE', () => {
  const pkgs = [iosPkg('sensea_premium_monthly', free7)];
  assert.equal(findTrialOffer(pkgs, 'ios', { sensea_premium_monthly: ELIGIBLE }).productId, 'sensea_premium_monthly');
  for (const status of [0, 1, 3]) assert.equal(findTrialOffer(pkgs, 'ios', { sensea_premium_monthly: status }), null);
  assert.equal(findTrialOffer(pkgs, 'ios', {}), null); // unknown → no promise
});

test('iOS: needs a free 7-day intro, not a paid or longer one', () => {
  const e = { sensea_premium_monthly: ELIGIBLE };
  assert.equal(findTrialOffer([iosPkg('sensea_premium_monthly', null)], 'ios', e), null);
  assert.equal(findTrialOffer([iosPkg('sensea_premium_monthly', { ...free7, price: 9.99 })], 'ios', e), null);
  assert.equal(findTrialOffer([iosPkg('sensea_premium_monthly', { ...free7, periodNumberOfUnits: 14 })], 'ios', e), null);
  const week = { price: 0, periodUnit: 'WEEK', periodNumberOfUnits: 1, cycles: 1 };
  assert.ok(findTrialOffer([iosPkg('sensea_premium_monthly', week)], 'ios', e));
});

test('only Premium monthly, never Plus or annual', () => {
  const e = { sensea_plus_monthly: ELIGIBLE, sensea_premium_annual: ELIGIBLE };
  assert.equal(findTrialOffer([iosPkg('sensea_plus_monthly', free7)], 'ios', e), null);
  assert.equal(findTrialOffer([iosPkg('sensea_premium_annual', free7, 'ANNUAL')], 'ios', e), null);
});

test('Android: free 7-day offer option is picked with its id', () => {
  const pkgs = [androidPkg('sensea_premium_monthly', [
    { id: 'monthly', isBasePlan: true, tags: [], freePhase: null },
    option('monthly:free-7d', phase('DAY', 7)),
  ])];
  const o = findTrialOffer(pkgs, 'android');
  assert.equal(o.optionId, 'monthly:free-7d');
  assert.equal(o.price, '149,99 TL');
});

test('Android: no free phase, wrong length or rc-ignore-offer → no offer', () => {
  assert.equal(findTrialOffer([androidPkg('sensea_premium_monthly', [{ id: 'monthly', isBasePlan: true, tags: [], freePhase: null }])], 'android'), null);
  assert.equal(findTrialOffer([androidPkg('sensea_premium_monthly', [option('m:o', phase('DAY', 3))])], 'android'), null);
  assert.equal(findTrialOffer([androidPkg('sensea_premium_monthly', [option('m:o', phase('WEEK', 1, 990000))])], 'android'), null);
  assert.equal(findTrialOffer([androidPkg('sensea_premium_monthly', [option('m:o', phase('WEEK', 1), { tags: ['rc-ignore-offer'] })])], 'android'), null);
  assert.equal(findTrialOffer([], 'android'), null);
});

test('web never gets an offer', () => {
  assert.equal(findTrialOffer([iosPkg('sensea_premium_monthly', free7)], 'web', { sensea_premium_monthly: ELIGIBLE }), null);
});

test('offer shows to free users on the image limit, once a week', () => {
  const now = new Date(2026, 11, 9, 10);
  assert.equal(shouldOfferTrial({ tier: 'free', code: 'quota', lastWeek: null, now }), true);
  assert.equal(shouldOfferTrial({ tier: 'free', code: 'quota', lastWeek: weekKey(now), now }), false);
  assert.equal(shouldOfferTrial({ tier: 'free', code: 'quota', lastWeek: weekKey(new Date(2026, 11, 1)), now }), true);
  assert.equal(shouldOfferTrial({ tier: 'premium', code: 'quota', lastWeek: null, now }), false);
  assert.equal(shouldOfferTrial({ tier: 'free', code: 'network', lastWeek: null, now }), false);
});

test('ISO week keys', () => {
  assert.equal(weekKey(new Date(2026, 11, 9)), '2026-W50');
  assert.equal(weekKey(new Date(2026, 11, 7)), '2026-W50'); // Monday
  assert.equal(weekKey(new Date(2026, 11, 13)), '2026-W50'); // Sunday
  assert.equal(weekKey(new Date(2027, 0, 1)), '2026-W53');
  assert.equal(weekKey(new Date(2025, 11, 29)), '2026-W01');
});

test('trial conversion is counted once', () => {
  assert.deepEqual(trialTransition(false, 'TRIAL'), { inTrial: true, event: null });
  assert.deepEqual(trialTransition(true, 'TRIAL'), { inTrial: true, event: null });
  assert.deepEqual(trialTransition(true, 'NORMAL'), { inTrial: false, event: 'trial_converted' });
  assert.deepEqual(trialTransition(false, 'NORMAL'), { inTrial: false, event: null });
  assert.deepEqual(trialTransition(true, null), { inTrial: false, event: 'trial_expired' });
  assert.deepEqual(trialTransition(false, null), { inTrial: false, event: null });
});
