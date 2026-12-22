import { test } from 'node:test';
import assert from 'node:assert/strict';
import { keepLocal, localKeys, lostKeys } from '../src/lib/syncRepair.ts';

const data = (over = {}) => ({ entries: [{ id: 'e1' }], wardrobe: [{ id: 'w1', photoUri: 'x' }], plans: [{ date: '2026-12-23' }], onboarded: true, ...over });

test('a piece that was synced but is missing here is found; deletions and pending changes are not', () => {
  const have = localKeys(data());
  const known = ['profile', 'e:e1', 'w:w1', 'p:w1', 'w:jacket', 'p:jacket', 'w:old', 'w:justDeleted'];
  assert.deepEqual(lostKeys(known, have, ['w:justDeleted'], ['w:old']), ['w:jacket', 'p:jacket']);
});

test('a piece without its photo counts as missing the photo', () => {
  const have = localKeys(data({ wardrobe: [{ id: 'w1', photoUri: '' }] }));
  assert.deepEqual(lostKeys(['w:w1', 'p:w1'], have, [], []), ['p:w1']);
});

test('our own upload coming back does not replace the sharper local photo', () => {
  const have = localKeys(data());
  assert.equal(keepLocal({ k: 'p:w1', mtime: 5 }, 5, have, []), true);
  assert.equal(keepLocal({ k: 'p:w1', mtime: 6 }, 5, have, []), false); // changed on another device
});

test('a lost piece is taken from the account although its version is known', () => {
  const have = localKeys(data());
  assert.equal(keepLocal({ k: 'w:jacket', mtime: 5 }, 5, have, []), false);
  assert.equal(keepLocal({ k: 'w:gone', mtime: 5 }, 9, have, ['w:gone']), true); // deleted here, not sent yet
  assert.equal(keepLocal({ k: 'w:new', mtime: 5 }, undefined, have, []), false);
});
