// node --test tests/   The feeling drawn as light: ribbon counts, seeds, colours (src/lib/moodLight.ts)
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';

import {
  buildRibbons, CALM_MOODS, frameDue, glowColor, MAX_FPS, monthMoods, moodsOf, normalizeMoods, ribbonCount, ribbonPoints,
  ribbonY, seedOf, seeded,
} from '../src/lib/moodLight.ts';

test('ribbons per feeling: share x 10, at least two', () => {
  assert.equal(ribbonCount(0.5), 5);
  assert.equal(ribbonCount(0.04), 2);
  assert.equal(ribbonCount(1), 10);
  const r = buildRibbons([{ color: '#FF7A2F', share: 0.7 }, { color: '#A39FB0', share: 0.3 }], 11, 0.6);
  assert.equal(r.filter((x) => x.color === '#FF7A2F').length, 7);
  assert.equal(r.filter((x) => x.color === '#A39FB0').length, 3);
});

test('same seed, same light; another seed, another light', () => {
  const m = [{ color: '#FFC93C', share: 1 }];
  assert.deepEqual(buildRibbons(m, 3, 0.6), buildRibbons(m, 3, 0.6));
  assert.notDeepEqual(buildRibbons(m, 3, 0.6), buildRibbons(m, 4, 0.6));
  const a = seeded(9);
  const b = seeded(9);
  assert.equal(a(), b());
  assert.equal(seedOf('entry-1'), seedOf('entry-1'));
  assert.notEqual(seedOf('entry-1'), seedOf('entry-2'));
  assert.ok(seedOf('') > 0);
});

test('stronger feelings glow brighter and sit lower in the sky by share', () => {
  const r = buildRibbons([{ color: '#a', share: 0.8 }, { color: '#b', share: 0.2 }], 5, 0.6);
  const alpha = (c) => r.find((x) => x.color === c).alpha;
  assert.ok(alpha('#a') > alpha('#b'));
  for (const x of r) assert.ok(x.alpha <= 1 && x.alpha > 0);
});

test('moods: top four, shares add up to one, empty and negative dropped', () => {
  const m = normalizeMoods([
    { key: 'a', share: 4 }, { key: 'b', share: 3 }, { key: 'c', share: 2 }, { key: 'd', share: 1 }, { key: 'e', share: 0.5 },
    { key: 'z', share: 0 }, { key: 'n', share: -1 },
  ]);
  assert.deepEqual(m.map((x) => x.key), ['a', 'b', 'c', 'd']);
  assert.ok(Math.abs(m.reduce((n, x) => n + x.share, 0) - 1) < 1e-9);
  assert.deepEqual(normalizeMoods([]), []);
  assert.deepEqual(moodsOf([{ key: 'excited', score: 0.5 }, { key: 'tired', score: 0.5 }]).map((x) => x.share), [0.5, 0.5]);
  assert.equal(CALM_MOODS.length, 2);
});

test('a month: every entry in the range, scores summed', () => {
  const at = (d) => new Date(2026, 11, d, 12).getTime();
  const e = (d, emotions) => ({ createdAt: at(d), rec: { emotions } });
  const list = [
    e(14, [{ key: 'calm', score: 1 }]),
    e(19, [{ key: 'excited', score: 0.5 }, { key: 'calm', score: 0.5 }]),
    e(2, [{ key: 'sad', score: 1 }]), // before the range
  ];
  const m = monthMoods(list, at(10), at(31));
  assert.deepEqual(m.map((x) => x.key), ['calm', 'excited']);
  assert.ok(Math.abs(m[0].share - 0.75) < 1e-9);
});

test('dark feelings are lifted to glow, bright ones kept', () => {
  assert.equal(glowColor('#FFC93C'), '#FFC93C');
  const lifted = glowColor('#5A5470');
  assert.notEqual(lifted, '#5A5470');
  const lum = (h) => {
    const f = (v) => { const s = v / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(parseInt(h.slice(1, 3), 16)) + 0.7152 * f(parseInt(h.slice(3, 5), 16)) + 0.0722 * f(parseInt(h.slice(5, 7), 16));
  };
  assert.ok(lum(lifted) >= 0.2 && lum(lifted) < 0.23);
});

test('the curve moves slowly and stays near its base', () => {
  const [r] = buildRibbons([{ color: '#a', share: 1 }], 7, 0.6);
  const y0 = ribbonY(r, 0.5, 0);
  const y1 = ribbonY(r, 0.5, 1000 / MAX_FPS);
  assert.ok(Math.abs(y1 - y0) < 0.01, 'one frame barely moves it');
  for (let u = 0; u <= 1; u += 0.1) assert.ok(Math.abs(ribbonY(r, u, 5000) - r.base) <= r.amp + 0.013);
  const pts = ribbonPoints(r, 390, 300, 0);
  assert.equal(pts[0][0], -20);
  assert.ok(pts.at(-1)[0] >= 390);
});

test('frames are capped at 30 per second', () => {
  assert.equal(frameDue(0, 10), false);
  assert.equal(frameDue(0, 34), true);
  assert.equal(frameDue(20_000, 0), true, 'the clock starts again at 0 after a pause');
});

test("the light never uses Skia's usePathValue: it re-runs itself on every screen refresh, even when stopped", () => {
  const src = fs.readFileSync(new URL('../src/components/MoodLight.tsx', import.meta.url), 'utf8');
  assert.doesNotMatch(src, /usePathValue\(/);
  assert.doesNotMatch(src, /useFrameCallback\(/);
});
