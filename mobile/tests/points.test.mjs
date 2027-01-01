import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';

import { headline, perPoint, pointLights, signed, taskReward, taskTitle, whyOf } from '../src/lib/points.ts';
import { rightsPanel } from '../src/lib/rights.ts';
import { pointsOn } from '../src/lib/service.ts';

// i18n.ts needs the app around it, so the texts are read out of the file
const src = fs.readFileSync(new URL('../src/lib/i18n.ts', import.meta.url), 'utf8');
const [tr, en] = [...src.matchAll(/^ {2}pointsTitle: [\s\S]*?(?=^ {2}stepsHead)/gm)].map((m) => new Function(`return {${m[0]}}`)());
const fill = ([s, v = {}]) => s.replace(/\{(\w)\}/g, (_, k) => v[k]);
const task = (over = {}) => ({ need: 3, days: 0, done: false, weeks: 2, bonus: 0, days_left: 5, hard: false, ...over });

test('the reward is said the way it is really given', () => {
  const say = (over) => fill(taskReward(tr, task(over)));
  assert.equal(say({}), 'Bu haftayı ve gelecek haftayı tamamla, 1 puan senin');
  assert.equal(say({ weeks: 1, days: 2 }), 'Bir gün daha, 1 puan senin');
  assert.match(say({ weeks: 4 }), /4/); // the gifts are halved
  assert.doesNotMatch(say({ weeks: 0 }), /puan senin/); // a badge only: no point is promised
  assert.doesNotMatch(say({ weeks: 0, done: true }), /puan senin|kazandın.*puan/);
  for (const t of [tr, en]) for (const need of [1, 3, 5]) assert.ok(fill(taskTitle(t, task({ need }))));
});

test('the balance, and a line for each point up to ten', () => {
  assert.match(fill(headline(tr, { total: 3, studio: 0, studio_per_point: 3 }).lines[0]), /3.*9/);
  assert.equal(headline(tr, { total: 0, studio: 2, studio_per_point: 3 }).lines.length, 2);
  for (const [n, lines] of [[0, 1], [1, 1], [3, 3], [10, 10], [64, 10]]) assert.equal(pointLights(n, 200, 300).length, lines);
  assert.notEqual(pointLights(0, 200, 300)[0].color, pointLights(1, 200, 300)[0].color);
});

test('the price of a point is worked out from the store price', () => {
  assert.equal(perPoint('369,99 TL', 369.99, 50), '7,40 TL');
  assert.equal(perPoint('$9.99', 9.99, 10), '$1.00');
  assert.equal(perPoint('', 0, 10), null);
});

test('a movement this version does not know is not guessed', () => {
  assert.equal(whyOf('invite'), 'invite');
  assert.equal(whyOf('birthday'), null);
  assert.equal(signed(-1), '−1');
  assert.equal(signed(3), '+3');
});

test('the rights on Profile: outfits of the month and points', () => {
  const me = { tier: 'free', daily_left: 8, renders_left: 0, tags_left: 30, points_on: true, points: 3, outfits_left: 82, outfits_limit: 100 };
  const p = rightsPanel('free', me, false, Date.now());
  assert.deepEqual(p.meters, [{ kind: 'outfitsMonth', left: 82, limit: 100, part: 0.82 }]);
  assert.equal(p.points, 3);
  assert.equal(rightsPanel('free', { ...me, points_on: false, points: 0, daily_limit: 3, renders_limit: 1 }, false, Date.now()).points, null);
});

test('the switch is read from the server, and kept while it cannot be reached', () => {
  assert.equal(pointsOn(true, 'unreachable'), true);
  assert.equal(pointsOn(true, {}), false);
  assert.equal(pointsOn(false, { points: true }), true);
});
