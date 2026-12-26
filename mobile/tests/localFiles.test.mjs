import { test } from 'node:test';
import assert from 'node:assert/strict';
import { relocate, relocateAll, strayPictures } from '../src/lib/localFiles.ts';

const OLD = 'file:///var/mobile/Containers/Data/Application/AAAA-1/Documents';
const NOW = 'file:///var/mobile/Containers/Data/Application/BBBB-2/Documents/';
const now = (p) => `file:///var/mobile/Containers/Data/Application/BBBB-2/Documents/${p}`;

test('after an app update a saved picture is found in the new folder', () => {
  assert.equal(relocate(`${OLD}/renders/e1-0-x.jpg`, NOW), now('renders/e1-0-x.jpg'));
  assert.equal(relocate(now('renders/e1-0-x.jpg'), NOW), now('renders/e1-0-x.jpg'));
});

test('inline pictures, web addresses and other files are left alone', () => {
  for (const uri of ['data:image/png;base64,AAAA', 'https://x.test/renders/a.jpg', 'file:///tmp/ImagePicker/a.jpg'])
    assert.equal(relocate(uri, NOW), uri);
});

test('model photos, piece photos and wardrobe photos all move; nothing else changes', () => {
  const data = {
    tier: 'plus',
    entries: [
      { id: 'e1', renders: { 0: `${OLD}/renders/a.jpg` }, pieces: { 0: [`${OLD}/renders/p.jpg`, null] } },
      { id: 'e2' },
    ],
    wardrobe: [{ id: 'w1', photoUri: `${OLD}/wardrobe/w1.jpg`, cutoutUri: `${OLD}/wardrobe/w1-cut.png` }, { id: 'w2', photoUri: '' }],
  };
  assert.deepEqual(relocateAll(data, NOW), {
    tier: 'plus',
    entries: [{ id: 'e1', renders: { 0: now('renders/a.jpg') }, pieces: { 0: [now('renders/p.jpg'), null] } }, { id: 'e2' }],
    wardrobe: [{ id: 'w1', photoUri: now('wardrobe/w1.jpg'), cutoutUri: now('wardrobe/w1-cut.png') }, { id: 'w2', photoUri: '' }],
  });
});

test('a first opening, with nothing saved yet, gains no empty fields that would replace the defaults', () => {
  assert.deepEqual(Object.keys(relocateAll({}, 'file:///now/Documents/')), []);
  assert.deepEqual({ entries: [], wardrobe: [], ...relocateAll({}, 'file:///now/Documents/') }, { entries: [], wardrobe: [] });
});

test('pictures nothing points at any more are found; the ones in use stay', () => {
  const data = {
    entries: [{ renders: { 0: 'file:///var/A/Documents/renders/e1-0.webp' }, pieces: { 0: [null, 'file:///old/renders/e1-0-p1.jpg'] } }],
    wardrobe: [{ photoUri: 'file:///var/A/Documents/wardrobe/w1.jpg', cleanUri: 'file:///var/A/Documents/wardrobe/w1-cut.png' }],
  };
  const files = ['renders/e1-0.webp', 'renders/e1-0-p1.jpg', 'renders/deleted.jpg', 'wardrobe/w1.jpg', 'wardrobe/w1-cut.png', 'wardrobe/w0.jpg'];
  assert.deepEqual(strayPictures(files, data), ['renders/deleted.jpg', 'wardrobe/w0.jpg']);
});
