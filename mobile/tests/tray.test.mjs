import { test } from 'node:test';
import assert from 'node:assert/strict';
import { trayRows } from '../src/lib/tray.ts';

const it = (...slots) => slots.map((slot, i) => ({ slot, i }));
const slots = (rows) => rows.map((r) => r.map((x) => x.slot));

test('four pieces: clothes on top, shoes and accessory below', () => {
  assert.deepEqual(slots(trayRows(it('shoes', 'accessory', 'bottom', 'top'))), [['top', 'bottom'], ['shoes', 'accessory']]);
});

test('six pieces on the result tray: everything shows', () => {
  const [a, b] = trayRows(it('top', 'outer', 'bottom', 'shoes', 'accessory', 'accessory'));
  assert.equal(a.length + b.length, 6);
  assert.deepEqual(slots([a]), [['top', 'outer', 'bottom']]);
});

test('cards cap at four and keep the outer layer and the bottom', () => {
  const [a, b] = trayRows(it('top', 'outer', 'bottom', 'shoes', 'accessory', 'accessory'), 4);
  assert.deepEqual(slots([a, b]), [['outer', 'bottom'], ['shoes', 'accessory']]);
});

test('dress with a coat on a card', () => {
  const [a, b] = trayRows(it('one_piece', 'outer', 'shoes', 'accessory'), 4);
  assert.deepEqual(slots([a, b]), [['one_piece', 'outer'], ['shoes', 'accessory']]);
});

test('no shoes or accessories: both rows still used', () => {
  const [a, b] = trayRows(it('top', 'outer', 'bottom'), 4);
  assert.equal(a.length, 2);
  assert.equal(b.length, 1);
});
