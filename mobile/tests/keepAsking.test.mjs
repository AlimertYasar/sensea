import assert from 'node:assert/strict';
import test from 'node:test';

import { keepAsking, requestKey } from '../src/lib/keepAsking.ts';

const drop = new Error('network');
const dropped = (e) => e === drop;

test('asks again with the same key after a dropped connection', async () => {
  const keys = [];
  const r = await keepAsking(async (k) => {
    keys.push(k);
    if (keys.length < 3) throw drop;
    return 'picture';
  }, dropped, [0, 0]);
  assert.equal(r, 'picture');
  assert.equal(new Set(keys).size, 1);
  assert.match(keys[0], /^[A-Za-z0-9_-]{16,64}$/); // what the server accepts (guard.py)
});

test('gives up after the last wait, and at once when the server said no', async () => {
  let n = 0;
  await assert.rejects(keepAsking(async () => { n++; throw drop; }, dropped, [0, 0]), drop);
  assert.equal(n, 3);
  n = 0;
  await assert.rejects(keepAsking(async () => { n++; throw new Error('quota'); }, dropped, [0, 0]), /quota/);
  assert.equal(n, 1);
});

test('every request has its own key', () => {
  assert.equal(new Set(Array.from({ length: 1000 }, requestKey)).size, 1000);
});
