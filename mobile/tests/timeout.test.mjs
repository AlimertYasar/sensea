import { test } from 'node:test';
import assert from 'node:assert/strict';
import { within } from '../src/lib/timeout.ts';

test('an answer in time comes through, a silent one ends as an error', async () => {
  assert.equal(await within(Promise.resolve(7), 50), 7);
  await assert.rejects(within(Promise.reject(new Error('no')), 50), /no/);
  await assert.rejects(within(new Promise(() => {}), 10), /timeout/);
});
