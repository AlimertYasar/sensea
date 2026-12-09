// node --test tests/   (Node 22+: TypeScript types are stripped when importing .ts)
import assert from 'node:assert/strict';
import { test } from 'node:test';

import {
  ACTIVITIES, OCCASION_FOR, dateKey, isPlannable, makePlan, morningTime, planLine, planText, plannableDates, prune, upcoming,
} from '../src/lib/planner.ts';

const now = new Date(2026, 11, 9, 21, 0); // 9 Dec 2026, 21:00 local
const words = {
  activity: { work: 'İş/toplantı', school: 'Okul', daily: 'Günlük', dinner: 'Akşam yemeği/davet', sport: 'Spor', travel: 'Seyahat' },
  moodWord: { happy: 'mutluyum', excited: 'heyecanlıyım', calm: 'sakinim', confident: 'özgüvenliyim', tired: 'yorgunum', sad: 'üzgünüm', anxious: 'gerginim', angry: 'öfkeliyim' },
  today: 'Bugün planım: {activity}.',
};

test('six activities, each mapped to an occasion', () => {
  assert.deepEqual([...ACTIVITIES], ['work', 'school', 'daily', 'dinner', 'sport', 'travel']);
  for (const a of ACTIVITIES) assert.ok(OCCASION_FOR[a]);
  assert.equal(OCCASION_FOR.work, 'work');
});

test('future dates: tomorrow up to seven days ahead', () => {
  const d = plannableDates(now);
  assert.equal(d.length, 7);
  assert.equal(d[0], '2026-12-10');
  assert.equal(d[6], '2026-12-16');
  assert.ok(!isPlannable('2026-12-09', now), 'today is not "tomorrow"');
  assert.ok(!isPlannable('2026-12-17', now), 'eight days ahead is too far');
  assert.ok(isPlannable('2026-12-16', now));
});

test('month and year boundaries use the local calendar', () => {
  const d = plannableDates(new Date(2026, 11, 30, 23, 30));
  assert.deepEqual(d.slice(0, 3), ['2026-12-31', '2027-01-01', '2027-01-02']);
  assert.equal(dateKey(new Date(2027, 0, 1, 0, 5)), '2027-01-01');
});

test('a plan needs a valid date and activity; note and mood are optional', () => {
  assert.equal(makePlan({ date: '2026-12-20', activity: 'work' }, now), null);
  assert.equal(makePlan({ date: '2026-12-10', activity: 'party' }, now), null);
  const p = makePlan({ date: '2026-12-10', activity: 'work' }, now);
  assert.equal(p.activity, 'work');
  assert.equal(p.mood, null);
  assert.equal('note' in p, false);
  const q = makePlan({ date: '2026-12-11', activity: 'dinner', note: '  Annemlerde\n yemek ' + 'x'.repeat(100), mood: 'happy' }, now);
  assert.equal(q.note.length, 80);
  assert.ok(q.note.startsWith('Annemlerde yemek'));
  assert.equal(q.mood, 'happy');
});

test('the outfit text uses the activity, and the mood and note when given', () => {
  const plain = makePlan({ date: '2026-12-10', activity: 'work' }, now);
  assert.equal(planText(plain, words), 'Bugün planım: İş/toplantı.');
  const full = makePlan({ date: '2026-12-10', activity: 'sport', mood: 'tired', note: 'Akşam koşu' }, now);
  assert.equal(planText(full, words), 'Bugün planım: Spor. yorgunum Akşam koşu');
});

test('"Bugünün planı: Toplantı · 8°C" line, also without weather', () => {
  assert.equal(planLine('Bugünün planı', 'Toplantı', 8.4), 'Bugünün planı: Toplantı · 8°C');
  assert.equal(planLine('Bugünün planı', 'Toplantı', null), 'Bugünün planı: Toplantı');
});

test('past plans are pruned; upcoming plans are sorted and capped at seven days', () => {
  const plans = [
    { date: '2026-12-08', activity: 'work', updatedAt: 1 },
    { date: '2026-12-12', activity: 'sport', updatedAt: 1 },
    { date: '2026-12-09', activity: 'school', updatedAt: 1 },
    { date: '2026-12-30', activity: 'travel', updatedAt: 1 },
  ];
  assert.deepEqual(prune(plans, now).map((p) => p.date), ['2026-12-12', '2026-12-09', '2026-12-30']);
  assert.deepEqual(upcoming(plans, now).map((p) => p.date), ['2026-12-09', '2026-12-12']);
});

test('morning notification time: on the plan day, never in the past', () => {
  const p = makePlan({ date: '2026-12-10', activity: 'work' }, now);
  const at = morningTime(p, 8, 0, now);
  assert.equal(at.getDate(), 10);
  assert.equal(at.getHours(), 8);
  assert.equal(morningTime({ ...p, date: '2026-12-09' }, 8, 0, now), null);
});
