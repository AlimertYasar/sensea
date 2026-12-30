import assert from 'node:assert/strict';
import { test } from 'node:test';

import { afterCheck, discoverOpen, DOWN_AFTER_MS, nextCheckIn, serviceText, START } from '../src/lib/service.ts';

const fine = { maintenance: false, message: { tr: '', en: '' } };
const closed = { maintenance: true, message: { tr: 'Bakım', en: '' } };

test('a server that is waking up is not "down"', () => {
  let w = afterCheck(START, 'unreachable', true, 0, 30_000);
  assert.equal(w.service.kind, 'ok');
  assert.ok(nextCheckIn(w) > 0);
  w = afterCheck(w, 'unreachable', true, 38_000, 68_000);
  assert.equal(w.service.kind, 'ok');
  w = afterCheck(w, fine, true, 76_000, 77_000);
  assert.deepEqual(w, START);
  assert.equal(nextCheckIn(w), null);
});

test('a long silence is, and it clears by itself', () => {
  let w = afterCheck(START, 'unreachable', true, 0, 100);
  w = afterCheck(w, 'unreachable', true, DOWN_AFTER_MS, DOWN_AFTER_MS + 100);
  assert.equal(w.service.kind, 'down');
  assert.ok(nextCheckIn(w) > 0);
  assert.equal(afterCheck(w, fine, true, 0, 0).service.kind, 'ok');
});

test('no internet on the phone never blames the server', () => {
  const w = afterCheck({ service: { kind: 'ok' }, failingSince: 0 }, 'unreachable', false, 200_000, 200_100);
  assert.deepEqual(w, START);
  assert.equal(afterCheck({ service: { kind: 'down' }, failingSince: 0 }, 'unreachable', false, 1, 2).service.kind, 'ok');
});

test('maintenance shows at once and stays while the server restarts', () => {
  let w = afterCheck(START, closed, true, 0, 10);
  assert.equal(w.service.kind, 'maintenance');
  w = afterCheck(w, 'unreachable', true, 20_000, 20_010);
  w = afterCheck(w, 'unreachable', true, 200_000, 200_010);
  assert.equal(w.service.kind, 'maintenance');
  assert.equal(afterCheck(w, 'unreachable', false, 0, 0).service.kind, 'maintenance');
});

test('own words when the panel left the text empty', () => {
  const words = { maintenance: 'M', down: 'D' };
  const s = { kind: 'maintenance', message: closed.message };
  assert.equal(serviceText(s, 'tr', words), 'Bakım');
  assert.equal(serviceText(s, 'en', words), 'M');
  assert.equal(serviceText({ kind: 'down' }, 'tr', words), 'D');
});

test('Discover follows the switch; no answer changes nothing, an older API counts as open', () => {
  const message = { tr: '', en: '' };
  assert.equal(discoverOpen(true, { maintenance: false, message, discover: false }), false);
  assert.equal(discoverOpen(false, 'unreachable'), false);
  assert.equal(discoverOpen(false, { maintenance: false, message, discover: true }), true);
  assert.equal(discoverOpen(true, { maintenance: false, message }), true);
});
