import { test } from 'node:test';
import assert from 'node:assert/strict';
import { outfitColours, traySeats, wornOrder } from '../src/lib/tray.ts';

const it = (...slots) => slots.map((slot, i) => ({ slot, i }));
const slots = (rows) => rows.map((r) => r.map((s) => [s.main.slot, ...s.extras.map((x) => x.slot)].join('+')));

test('outerwear top left, top beside it, bottom lower left, shoes lower right', () => {
  assert.deepEqual(slots(traySeats(it('shoes', 'bottom', 'top', 'outer'))), [['outer', 'top'], ['bottom', 'shoes']]);
});

test('six pieces: accessories sit above the shoes, seats stay the same', () => {
  const rows = traySeats(it('top', 'accessory', 'outer', 'bottom', 'shoes', 'accessory'));
  assert.deepEqual(slots(rows), [['outer', 'top'], ['bottom', 'shoes+accessory+accessory']]);
});

test('cards show four pieces: accessories go first', () => {
  const rows = traySeats(it('accessory', 'top', 'outer', 'bottom', 'shoes', 'accessory'), 4);
  assert.deepEqual(slots(rows), [['outer', 'top'], ['bottom', 'shoes']]);
});

test('no outerwear: an accessory takes the free seat, otherwise the top stands alone', () => {
  assert.deepEqual(slots(traySeats(it('top', 'bottom', 'shoes', 'accessory'))), [['top', 'accessory'], ['bottom', 'shoes']]);
  assert.deepEqual(slots(traySeats(it('top', 'bottom', 'shoes'))), [['top'], ['bottom', 'shoes']]);
});

test('dress: shoes stay on the right, an accessory takes the place of the bottom', () => {
  assert.deepEqual(slots(traySeats(it('one_piece', 'outer', 'shoes', 'accessory'))), [['outer', 'one_piece'], ['accessory', 'shoes']]);
});

test('no piece is lost, whatever the outfit holds', () => {
  for (const items of [it('accessory'), it('top', 'accessory'), it('one_piece', 'accessory', 'accessory', 'accessory'), it('top', 'outer', 'bottom')]) {
    const n = traySeats(items).flat().reduce((a, s) => a + 1 + s.extras.length, 0);
    assert.equal(n, items.length);
  }
});

test('the list follows the same order and leaves the outfit untouched', () => {
  const items = it('accessory', 'shoes', 'top', 'bottom', 'outer');
  assert.deepEqual(wornOrder(items).map((i) => i.slot), ['outer', 'top', 'bottom', 'shoes', 'accessory']);
  assert.equal(items[0].slot, 'accessory');
});

test('the colour strip shows the colours of the pieces, each once, in the order of the list', () => {
  const p = (slot, color_hex, color_name) => ({ slot, color_hex, color_name });
  const items = [p('top', '#46454F', 'Arduvaz'), p('bottom', '#8A7A66', 'Deve tüyü'), p('outer', '#8a7a66', 'Deve tüyü'), p('shoes', '#F4F2EE', 'Kırık beyaz'), p('accessory', '#5A3A30', 'Koyu kahve')];
  assert.deepEqual(outfitColours(items).map((c) => c.name), ['Deve tüyü', 'Arduvaz', 'Kırık beyaz', 'Koyu kahve']);
});
