import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { buildThreads, feltLately, lightLine, shareThreads } from '../src/lib/profileLight.ts';
import { ribbonY } from '../src/lib/moodLight.ts';

const NOW = new Date(2027, 0, 1, 15, 0);
const at = (daysAgo, hour = 12) => new Date(2027, 0, 1 - daysAgo, hour).getTime();
const felt = (dominant, daysAgo, over = {}) => ({ createdAt: at(daysAgo), rec: { dominant, ...over.rec }, ...over.entry });
const sum = (a) => a.reduce((x, y) => x + y, 0);

test('the last 30 days count by calendar day, today included', () => {
  const first = { createdAt: new Date(2026, 11, 3, 0, 5).getTime(), rec: { dominant: 'sad' } };
  const before = { createdAt: new Date(2026, 11, 2, 23, 55).getTime(), rec: { dominant: 'sad' } };
  assert.deepEqual(feltLately([felt('calm', 0), first, before], NOW), { state: 'full', felt: [{ key: 'calm', n: 1 }, { key: 'sad', n: 1 }] });
});

test('only recorded feelings count: no try-on, no Discover outfit, none made without a word', () => {
  const others = [
    felt('happy', 1, { entry: { tryon: {} } }),
    felt('happy', 1, { entry: { discover: {} } }),
    felt('happy', 1, { rec: { plain: true } }),
  ];
  assert.deepEqual(feltLately(others, NOW), { state: 'never', felt: [] });
  assert.equal(feltLately([...others, felt('happy', 31)], NOW).state, 'quiet');
  assert.equal(feltLately([], NOW).state, 'never');
});

test('the most frequent first; equally frequent, the most recent first', () => {
  const list = [felt('tired', 0), felt('calm', 1), felt('happy', 2), felt('calm', 3), felt('happy', 4)];
  assert.deepEqual(feltLately(list, NOW).felt.map((f) => f.key), ['calm', 'happy', 'tired']);
});

test('threads: one per record up to 24, then the same proportions', () => {
  assert.deepEqual(shareThreads([1]), [1]);
  assert.deepEqual(shareThreads([8, 5, 3, 2]), [8, 5, 3, 2]); // 18
  assert.deepEqual(shareThreads([40, 25, 15, 10]), [10, 7, 4, 3]); // 90
  for (const counts of [[83, 1, 1, 1, 1, 1, 1, 1], [60, 30], [90], [12, 12, 12, 12, 12, 12, 12, 6], [25]]) {
    const out = shareThreads(counts);
    assert.equal(sum(out), 24, `${counts}`);
    assert.ok(out.every((n) => n >= 1), `${counts} -> ${out}`);
    assert.ok(out.every((n, i) => i === 0 || n <= out[i - 1]), `${counts} -> ${out}`);
  }
});

test('threads keep their size in px and their feeling, whatever the height', () => {
  const sets = [{ group: 'calm', color: '#A9D3E6', n: 2 }, { group: 'happy', color: '#FFC93C', n: 1 }];
  const a = buildThreads(sets, 233, 364);
  const b = buildThreads(sets, 186, 317);
  assert.deepEqual(a.map((r) => r.group), ['calm', 'calm', 'happy']);
  a.forEach((r, i) => assert.ok(Math.abs((ribbonY(r, 0.3, 900) * 364 - 233) - (ribbonY(b[i], 0.3, 900) * 317 - 186)) < 1e-6));
  assert.deepEqual(a, buildThreads(sets, 233, 364)); // the same light every time
});

// i18n.ts needs the app around it, so the texts are read out of the file
const src = readFileSync(new URL('../src/lib/i18n.ts', import.meta.url), 'utf8');
const all = (key) => [...src.matchAll(new RegExp(`^  ${key}: '(.*)',$`, 'gm'))].map((m) => m[1]);
const wordsOf = [...src.matchAll(/^ {2}felt: \{([^}]*)\}/gm)].map((m) => Object.fromEntries([...m[1].matchAll(/(\w+): '([^']*)'/g)].map((x) => [x[1], x[2]])));
const [TR, EN] = [0, 1].map((i) => ({
  ...Object.fromEntries(['lightNever', 'lightQuiet', 'lightMost', 'lightTimes'].map((k) => [k, all(k)[i]])),
  felt: wordsOf[i],
}));
const fmt = (s, vars) =>
  s.replace(/\{(\w+)\|([^|}]*)\|([^}]*)\}/g, (_, k, one, many) => (Number(vars[k]) === 1 ? one : many)).replace(/\{(\w+)\}/g, (_, k) => String(vars[k]));
const say = (w, light, pick = null) => fmt(...lightLine(w, light, pick));

test('the sentence, for all eight feelings in both languages', () => {
  const KEYS = ['happy', 'excited', 'calm', 'confident', 'tired', 'sad', 'anxious', 'angry'];
  for (const w of [TR, EN]) assert.deepEqual(Object.keys(w.felt).sort(), [...KEYS].sort());
  const light = { state: 'full', felt: [{ key: 'calm', n: 8 }, { key: 'happy', n: 5 }, { key: 'angry', n: 1 }] };
  assert.equal(say(TR, light), 'Son 30 günde en çok sakindin');
  assert.equal(say(TR, light, 'happy'), 'Son 30 günde 5 kez mutluydun');
  assert.equal(say(EN, light), 'Mostly calm in the last 30 days');
  assert.equal(say(EN, light, 'happy'), 'Felt happy 5 times in the last 30 days');
  assert.equal(say(EN, light, 'angry'), 'Felt angry 1 time in the last 30 days');
  assert.equal(say(TR, { state: 'never', felt: [] }), 'Her duygu kaydın buraya bir ışık ekler');
  assert.equal(say(TR, { state: 'quiet', felt: [] }), 'Son 30 günde duygu kaydın yok');
});
