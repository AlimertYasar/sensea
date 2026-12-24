import { test } from 'node:test';
import assert from 'node:assert/strict';
import { unclear } from '../src/lib/unclear.ts';

test('only cleaned pictures not known to be transparent are sent, at most three times', () => {
  const ids = unclear([
    { id: 'white-square', cutoutUri: 'a' },
    { id: 'done', cutoutUri: 'b', clear: true },
    { id: 'original-shown', photoUri: 'c' },
    { id: 'tried-once', cutoutUri: 'd', clearTries: 1 },
    { id: 'given-up', cutoutUri: 'e', clearTries: 3 },
  ]).map((w) => w.id);
  assert.deepEqual(ids, ['white-square', 'tried-once']);
});
