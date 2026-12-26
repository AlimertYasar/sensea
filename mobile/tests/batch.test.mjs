import { test } from 'node:test';
import assert from 'node:assert/strict';
import { canRetry, dueRows, newRow, processRow } from '../src/lib/batch.ts';

const TAG = { slot: 'top', type: 'tshirt', name: 'Tişört', color_hex: '#112233', color_name: 'mavi', warmth: 'light', needs_review: false };
const fail = (code) => async () => {
  throw Object.assign(new Error(code), { code });
};

function setup(over = {}, start = {}) {
  const calls = [];
  const log = (name, fn) => async (...a) => {
    calls.push(name);
    return fn(...a);
  };
  const deps = {
    resize: log('resize', over.resize ?? (async (uri) => ({ uri, base64: 'b64' }))),
    tag: log('tag', over.tag ?? (async () => TAG)),
    product: log('product', over.product ?? (async () => 'shot')),
    cutout: log('cutout', over.cutout ?? (async () => 'cut')),
  };
  const box = { row: { ...newRow('a', 'file:a'), ...start } };
  const ctrl = new AbortController();
  const limits = over.limits ?? { product: null };
  const run = () => processRow(box.row, deps, limits, ctrl.signal, (p) => (box.row = { ...box.row, ...p }));
  return { box, calls, ctrl, limits, run };
}

test('photo is tagged, then becomes a product shot', async () => {
  const s = setup();
  await s.run();
  assert.deepEqual(s.calls, ['resize', 'tag', 'product']);
  assert.equal(s.box.row.stage, 'done');
  assert.equal(s.box.row.madeKind, 'product');
});

test('failed product shot falls back to background removal and can be retried without tagging again', async () => {
  let n = 0;
  const s = setup({ product: async () => (n++ ? 'shot' : null) });
  await s.run();
  assert.deepEqual([s.box.row.stage, s.box.row.madeKind, s.box.row.note], ['done', 'bg', 'failed']);
  await s.run();
  assert.deepEqual(s.calls, ['resize', 'tag', 'product', 'cutout', 'product']);
  assert.deepEqual([s.box.row.madeKind, s.box.row.made, s.box.row.note], ['product', 'shot', null]);
});

test('used-up shots: the rest of the batch stops asking and only cleans backgrounds', async () => {
  for (const [code, note] of [['product_daily', 'day'], ['quota', 'month']]) {
    const s = setup({ product: fail(code) });
    await s.run();
    assert.equal(s.box.row.note, note);
    assert.equal(s.limits.product, note);
    const next = setup({ limits: s.limits });
    await next.run();
    assert.deepEqual(next.calls, ['resize', 'tag', 'cutout']);
    assert.deepEqual([next.box.row.stage, next.box.row.madeKind, next.box.row.note], ['done', 'bg', note]);
  }
});

test('not a garment or no connection: the row fails, nothing is converted', async () => {
  const s = setup({ tag: fail('not_garment') });
  await s.run();
  assert.deepEqual([s.box.row.stage, s.box.row.error], ['error', 'not_garment']);
  assert.deepEqual(s.calls, ['resize', 'tag']);
});

test('no product shot and no cutout: the original photo is still usable', async () => {
  const s = setup({ product: fail('network'), cutout: fail('network') });
  await s.run();
  assert.deepEqual([s.box.row.stage, s.box.row.madeKind, s.box.row.made], ['done', null, null]);
});

test('a removed photo stops before its product shot and changes nothing', async () => {
  const s = setup();
  s.ctrl.abort();
  await s.run();
  assert.equal(s.box.row.stage, 'wait');
  assert.ok(!s.calls.includes('product'));
});

test('only the card on screen and the next two are prepared', () => {
  const rows = ['a', 'b', 'c', 'd', 'e'].map((k) => newRow(k, k));
  const keys = (i, started) => dueRows(rows, i, new Set(started)).map((r) => r.key);
  assert.deepEqual(keys(0, []), ['a', 'b', 'c']);
  assert.deepEqual(keys(1, ['a', 'b', 'c']), ['d']);
  assert.deepEqual(keys(4, ['a', 'b', 'c', 'd', 'e']), []);
});

test('retry is offered only when it can help', () => {
  const r = (p) => canRetry({ ...newRow('a', ''), ...p });
  assert.equal(r({ stage: 'error', error: 'network' }), true);
  assert.equal(r({ stage: 'error', error: 'not_garment' }), false);
  assert.equal(r({ stage: 'done', note: null }), true);
  assert.equal(r({ stage: 'done', note: 'failed' }), true);
  assert.equal(r({ stage: 'done', note: 'day' }), false);
  assert.equal(r({ stage: 'product' }), false);
});

test('"try again" asks for the stronger model, and a failed one keeps the shot that was there', async () => {
  const asked = [];
  const s = setup({ product: async (b64, tag, signal, again) => (asked.push(again), asked.length === 1 ? 'shot' : null) });
  await s.run();
  s.box.row = { ...s.box.row, again: true };
  await s.run();
  assert.deepEqual(asked, [false, true]);
  assert.deepEqual([s.box.row.made, s.box.row.madeKind, s.box.row.note], ['shot', 'product', 'failed']);
  assert.ok(!s.calls.includes('cutout'));
});
