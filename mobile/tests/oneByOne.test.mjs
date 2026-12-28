import assert from 'node:assert/strict';
import { test } from 'node:test';

import { oneByOne } from '../src/lib/oneByOne.ts';

test('never two at a time, in order, and a failure does not stop the rest', async () => {
  let open = 0;
  let most = 0;
  const seen = [];
  const run = oneByOne(async (n) => {
    most = Math.max(most, ++open);
    await new Promise((r) => setTimeout(r, 5));
    open -= 1;
    seen.push(n);
    if (n === 2) throw new Error('unreadable');
    return n * 10;
  });
  const done = await Promise.allSettled([1, 2, 3].map((n) => run(n)));
  assert.equal(most, 1);
  assert.deepEqual(seen, [1, 2, 3]);
  assert.deepEqual(done.map((d) => d.value ?? d.reason.message), [10, 'unreadable', 30]);
});
