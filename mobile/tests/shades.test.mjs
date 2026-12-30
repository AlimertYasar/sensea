// The shades offered beside a wardrobe piece's colour: only what the light in a photo can mix up.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';

const { SHADES, isShade, nearShades } = await import('../src/lib/shades.ts');
const near = (hex) => nearShades(hex).map(([k]) => k);

test('a sweater read as black can be navy or another very dark colour, never a bright or light one', () => {
  for (const hex of ['#1C1C1E', '#101114', '#1A1C22']) {
    const got = near(hex);
    for (const k of ['black', 'charcoal', 'midnight', 'navy', 'darkblue', 'forest', 'burgundy', 'espresso']) assert.ok(got.includes(k), `${hex} ${k}`);
    for (const k of ['yellow', 'mustard', 'red', 'blue', 'white', 'beige', 'pink', 'green']) assert.ok(!got.includes(k), `${hex} ${k}`);
  }
});

test('blue offers the blues, navy also black; no other colour', () => {
  assert.deepEqual(near('#3A6FD8'), ['darkblue', 'denim', 'blue', 'steel', 'sky']);
  const navy = near('#1F2A44');
  for (const k of ['black', 'midnight', 'darkblue', 'denim', 'blue']) assert.ok(navy.includes(k), k);
  for (const k of ['burgundy', 'espresso', 'forest', 'yellow', 'red']) assert.ok(!navy.includes(k), k);
});

test('every shade has a few neighbours, itself among them, and a name in both languages', () => {
  const src = fs.readFileSync(new URL('../src/lib/i18n.ts', import.meta.url), 'utf8');
  const blocks = src.split('shadeNames: {').slice(1).map((b) => b.split('}')[0]);
  assert.equal(blocks.length, 2);
  for (const [k, hex] of SHADES) {
    const got = near(hex);
    assert.ok(got.includes(k) && got.length >= 3 && got.length <= 16, `${k}: ${got}`);
    for (const b of blocks) assert.match(b, new RegExp(`\\b${k}: '`), k);
  }
});

test('any measured colour gets something to choose from', () => {
  for (let r = 0; r < 256; r += 51) for (let g = 0; g < 256; g += 51) for (let b = 0; b < 256; b += 51) {
    const hex = '#' + [r, g, b].map((v) => v.toString(16).padStart(2, '0')).join('').toUpperCase();
    assert.ok(near(hex).length >= 3, `${hex}: ${near(hex)}`);
  }
});

test('the colours in the row under "Renk" count as picked by hand too', () => {
  const src = fs.readFileSync(new URL('../src/app/wardrobe/add.tsx', import.meta.url), 'utf8').split('const PRESETS')[1].split('];')[0];
  const presets = src.match(/#[0-9A-F]{6}/g);
  assert.ok(presets.length >= 13 && presets.every(isShade), presets.filter((h) => !isShade(h)).join());
  assert.ok(isShade('#1f2a44') && !isShade('#1B2436'));
});
