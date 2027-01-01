import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ASK_EVERY, askIn, onDay, rightsPanel } from '../src/lib/rights.ts';

const NOW = new Date(2027, 0, 1).getTime();
const secs = (d) => d.getTime() / 1000;
const me = (over = {}) => ({
  tier: 'plus', daily_left: null, renders_left: 42, tags_left: 400, products_left: 51, product_credits: 0,
  daily_limit: null, renders_limit: 60, products_limit: 60, renews_at: secs(new Date(2027, 0, 12)), ends_at: null, ...over,
});

test('Plus: images and product photos with the renewal date', () => {
  const p = rightsPanel('plus', me(), false, NOW);
  assert.deepEqual(p.meters, [{ kind: 'images', left: 42, limit: 60, part: 0.7 }, { kind: 'products', left: 51, limit: 60, part: 0.85 }]);
  assert.equal(p.date.kind, 'renews');
});

test('extras count in the number but never take the line past the end', () => {
  const p = rightsPanel('plus', me({ renders_left: 64, products_left: 60, product_credits: 30 }), false, NOW);
  assert.deepEqual(p.meters.map((m) => [m.left, m.part]), [[64, 1], [90, 1]]);
});

test('Premium: images only; free: today and this week, never a date', () => {
  assert.deepEqual(rightsPanel('premium', me({ tier: 'premium', renders_left: 3, renders_limit: 10 }), false, NOW).meters, [{ kind: 'images', left: 3, limit: 10, part: 0.3 }]);
  const free = rightsPanel('free', me({ tier: 'free', daily_left: 0, daily_limit: 3, renders_left: 1, renders_limit: 1 }), false, NOW);
  assert.deepEqual(free.meters.map((m) => [m.kind, m.left, m.part]), [['outfitsToday', 0, 0], ['imagesWeek', 1, 1]]);
  assert.equal(free.date, null);
});

test('a date that is unknown or past is not shown; a cancelled plan ends', () => {
  assert.equal(rightsPanel('plus', me({ renews_at: null }), false, NOW).date, null);
  assert.equal(rightsPanel('plus', me({ renews_at: NOW / 1000 - 5 }), false, NOW).date, null);
  assert.equal(rightsPanel('plus', me({ renews_at: null, ends_at: NOW / 1000 + 5 }), false, NOW).date.kind, 'ends');
});

test('loading keeps the room, a failure hides the numbers, and no 0 is made up', () => {
  const loading = rightsPanel('plus', null, true, NOW);
  assert.ok(loading.loading);
  assert.deepEqual(loading.meters.map((m) => m.left), [null, null]);
  assert.deepEqual(rightsPanel('plus', null, false, NOW), { plan: 'plus', date: null, loading: false, meters: [], points: null });
  const older = { tier: 'plus', daily_left: null, renders_left: 9, tags_left: 1 }; // an older server
  assert.deepEqual(rightsPanel('plus', older, false, NOW).meters, [{ kind: 'images', left: 9, limit: null, part: 0 }]);
});

test('numbers of another plan are never shown under this one', () => {
  assert.deepEqual(rightsPanel('plus', me({ tier: 'free' }), false, NOW).meters, []); // just bought
  assert.equal(rightsPanel('free', me(), false, NOW).plan, 'plus'); // a gift the app hasn't heard of
});

test('asked at most once a minute', () => {
  const t = 1_000_000;
  assert.equal(askIn(0, t, false), 0);
  assert.equal(askIn(t, t + 10_000, false), null);
  assert.equal(askIn(t, t + 10_000, true), ASK_EVERY - 10_000);
  assert.equal(askIn(t, t + ASK_EVERY, false), 0);
  assert.equal(askIn(t, t - 5_000_000, false), 0); // the clock was set back
});

test('the day, with the right Turkish ending', () => {
  assert.equal(onDay(new Date(2027, 0, 12).getTime(), 'tr'), '12 Ocak’ta');
  assert.equal(onDay(new Date(2027, 8, 3).getTime(), 'tr'), '3 Eylül’de');
  assert.equal(onDay(new Date(2027, 0, 12).getTime(), 'en'), '12 January');
});
