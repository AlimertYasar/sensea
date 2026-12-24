import { test } from 'node:test';
import assert from 'node:assert/strict';
import { hasNews, lookOf, photoSig, planPhotos } from '../src/lib/photoSync.ts';

const outfit = (hex = '#111111') => ({ title: 'x', items: [{ type: 'tshirt', color_hex: hex }] });
const entry = (over = {}) => ({ id: 'e', createdAt: 1, favorite: null, rec: { outfits: [outfit()] }, ...over });
const pic = { renders: { 0: 'file:///a/renders/e-0-1.jpg' } };
const remote = (over = {}) => ({ id: 'r1', entry: 'e', index: 0, look: lookOf(outfit()), pieces: [], gone: false, ...over });
const known = (e, over = {}) => ({ 'e:0': { id: 'r1', sig: photoSig(e, 0), look: lookOf(outfit()), ...over } });
const does = (e, r, k = {}) => Object.entries(planPhotos([e], r, k)).flatMap(([what, list]) => (list.length ? [what] : [])).join();

test('a new picture is sent, a known one is left alone', () => {
  const e = entry(pic);
  assert.equal(does(e, []), 'upload');
  assert.equal(hasNews([e], {}), true);
  assert.equal(does(e, [remote()], known(e)), '');
  assert.equal(hasNews([e], known(e)), false);
});

test('a phone without the picture fetches it; an outfit without any does nothing', () => {
  assert.equal(does(entry(), [remote()]), 'download');
  assert.equal(does(entry(), []), '');
  assert.equal(does(entry(), [remote({ gone: true })]), '');
});

test('after the week the picture goes here too, unless it was hearted meanwhile', () => {
  const e = entry(pic);
  assert.equal(does(e, [remote({ gone: true })], known(e)), 'drop');
  assert.equal(does({ ...e, feedback: { 0: 'like' } }, [remote({ gone: true })], known(e)), 'upload');
});

test('drawn again: here it is sent, elsewhere it is fetched', () => {
  const e = entry(pic);
  assert.equal(does(entry({ renders: { 0: 'file:///a/renders/e-0-2.jpg' } }), [remote()], known(e)), 'upload');
  assert.equal(does(e, [remote({ id: 'r2' })], known(e)), 'download');
});

test('a swapped piece: the old picture never comes back', () => {
  const swapped = { rec: { outfits: [outfit('#ff0000')] } };
  assert.equal(does(entry(swapped), [remote()], known(entry(pic))), 'forget');
  // swapped on another phone, our old picture is still here
  assert.equal(does(entry({ ...pic, ...swapped }), [], known(entry(pic))), 'drop');
  assert.equal(does(entry({ ...pic, ...swapped }), [remote({ id: 'r2', look: lookOf(outfit('#ff0000')) })], known(entry(pic))), 'download');
});

test('the same file under another folder (app update) is not a new picture', () => {
  assert.equal(photoSig(entry(pic), 0), photoSig(entry({ renders: { 0: 'file:///b/c/renders/e-0-1.jpg' } }), 0));
});
