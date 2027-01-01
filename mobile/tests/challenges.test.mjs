// node --test tests/   (Node 22+: TypeScript types are stripped when importing .ts)
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'node:test';

import {
  GROUPS, addsTo, badgeStats, challengesOf, cheerBadge, chooseWeek, freshBadges, isCheered, isDue, mergeChallenges, outOfReach, placeOf,
  replaceGoals, weekEnd, weekId,
} from '../src/lib/challenges.ts';
import { FAMILY_SWATCH } from '../src/lib/prefs.ts';

const DAY = 86_400_000;
const MONDAY = new Date(2026, 11, 28, 9); // local
const plus = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n, d.getHours());
const PLUS_KEYS = ['wardrobe2', 'tryon', 'unworn2'];
const EMPTY = { badges: [], challenge: null, didAt: {} };
const world = (over = {}) => ({ entries: [], wardrobe: [], plans: [], wardrobeOpen: false, eveningOn: true, avoidColors: [], tryonsLeft: 60, discover: true, now: MONDAY, ...over });
const wardrobe = (n) => Array.from({ length: n }, (_, i) => ({ id: `w${i}` }));
const outfit = (hexes = ['#1C1C22'], ids = []) => ({ items: hexes.map((color_hex, i) => ({ slot: 'top', color_hex, wardrobe_id: ids[i] })) });
let n = 0;
const entry = (at, over = {}, outfits = [outfit(), outfit()]) => ({
  id: `e${n++}`, createdAt: at.getTime(), occasion: 'everyday', favorite: null, mode: 'drawing', rec: { outfits }, ...over,
});
const listOf = (keys, over = {}) => ({ week: '2026-12-28', at: 1, keys, prev: [], ...over });
const one = (key, entries, { didAt = {}, pieces = [], badges = [] } = {}) => challengesOf(listOf([key]), badges, entries, pieces, didAt)[0];
const often = (over, s = EMPTY, weeks = 60) =>
  new Set(Array.from({ length: weeks }, (_, i) => chooseWeek(world({ ...over, now: plus(over.now ?? MONDAY, 7 * i) }), s).keys).flat());

for (const [name, over] of [['free', {}], ['Plus', { wardrobeOpen: true, wardrobe: wardrobe(8) }]])
  test(`52 weeks: one goal of each group, never last week's again (${name})`, () => {
    let s = { ...EMPTY, badges: Object.values(GROUPS).flat().map((k) => `2020-01-06:${k}`) }; // everything used before
    const seen = new Set();
    for (let i = 0; i < 52; i++) {
      const list = chooseWeek(world({ ...over, now: plus(MONDAY, 7 * i) }), s);
      assert.equal(list.week, weekId(plus(MONDAY, 7 * i)));
      Object.values(GROUPS).forEach((g, j) => assert.ok(g.includes(list.keys[j]), `${list.keys}`));
      for (const k of list.keys) assert.ok(!s.challenge?.keys.includes(k), `${k} twice in a row, week ${i}`);
      list.keys.forEach((k) => seen.add(k));
      s = { ...s, challenge: list };
    }
    const all = Object.values(GROUPS).flat().filter((k) => name === 'Plus' || !PLUS_KEYS.includes(k));
    assert.deepEqual([...seen].sort(), all.sort(), 'every goal comes up in a year');
  });

test('last week’s goal comes back only when its group has nothing else', () => {
  const tried = entry(plus(MONDAY, -30), { worn: 0 }, [outfit(Object.values(FAMILY_SWATCH))]); // no colour left
  const s = { ...EMPTY, challenge: listOf(['worn2', 'planAhead', 'season'], { week: '2026-12-21' }) };
  assert.equal(chooseWeek(world({ entries: [tried] }), s).keys[2], 'occasions2');
  // Sunday, evening question off: "2 days" is out, so one of two is left in "easy"
  const sunday = plus(MONDAY, 6);
  assert.equal(chooseWeek(world({ now: sunday }), s).keys[0], 'feedback3');
});

test('goals that can’t be done are not chosen', () => {
  assert.ok(often({}).has('newColour'));
  const all = Object.values(FAMILY_SWATCH);
  const tried = (hexes) => [entry(plus(MONDAY, -30), { feedback: { 1: 'like' } }, [outfit(), outfit(hexes)])];
  assert.ok(!often({ entries: tried(all) }).has('newColour'), 'every colour was picked');
  assert.ok(!often({ entries: tried(all.filter((h) => h !== FAMILY_SWATCH.pink)), avoidColors: ['pink'] }).has('newColour'), 'the last one is avoided');
  assert.ok(often({ entries: [entry(plus(MONDAY, -30), {}, [outfit(all)])] }).has('newColour'), 'only suggested is not picked');

  const used = { ...EMPTY, badges: GROUPS.explore.map((k) => `2020-01-06:${k}`) };
  assert.ok(often({}, used).has('evening3'));
  assert.ok(!often({ eveningOn: false }, used).has('evening3'));

  const own = { wardrobeOpen: true, wardrobe: wardrobe(5) };
  const worn = (k) => [entry(plus(MONDAY, -9), { worn: 0 }, [outfit(Array(k).fill('#1C1C22'), wardrobe(k).map((w) => w.id))])];
  assert.ok(often({ ...own, entries: worn(3) }).has('unworn2'));
  assert.ok(!often({ ...own, entries: worn(4) }).has('unworn2'), 'one unworn piece is too few');
  for (const w of [{ wardrobe: wardrobe(9) }, { wardrobeOpen: false, wardrobe: wardrobe(9) }, { wardrobeOpen: true }])
    for (const k of PLUS_KEYS) assert.ok(!often(w, used).has(k), `${k} ${JSON.stringify(w)}`);
  assert.ok(often(own, used).has('tryon'));
  for (const tryonsLeft of [0, null]) assert.ok(!often({ ...own, tryonsLeft }, used).has('tryon'));
});

test('a list made late in the week has no goal that needs more days than are left', () => {
  const at = (day, over) => often({ now: plus(MONDAY, day), ...over }, { ...EMPTY, badges: GROUPS.explore.map((k) => `2020-01-06:${k}`) });
  assert.ok(at(5).has('days2'));
  assert.ok(!at(6).has('days2'));
  assert.ok(at(4).has('evening3'));
  assert.ok(!at(5).has('evening3'));
  const sat = chooseWeek(world({ now: plus(MONDAY, 6), entries: [entry(plus(MONDAY, 5))] }), { ...EMPTY, challenge: listOf(['worn2', 'planAhead', 'season'], { week: '2026-12-21' }) });
  assert.ok(['days2', 'feedback3'].includes(sat.keys[0]));
});

test('a feature that was never used comes first', () => {
  const s = { ...EMPTY, badges: ['2026-11-02:askFriend'], didAt: { plan: 5 } };
  for (let i = 0; i < 20; i++) {
    const now = plus(MONDAY, 7 * i);
    assert.equal(chooseWeek(world({ now, eveningOn: false }), s).keys[1], 'discoverSave');
    const saved = [entry(plus(MONDAY, -20), { discover: { id: 'x', kind: 'saved' }, feedback: { 0: 'like' } })];
    assert.equal(chooseWeek(world({ now, entries: saved, wardrobeOpen: true, wardrobe: wardrobe(1), eveningOn: false }), s).keys[1], 'tryon');
  }
});

test('the list stays the same all week, whatever changes', () => {
  const list = chooseWeek(world(), EMPTY);
  for (let d = 0; d < 7; d++) assert.equal(isDue(list, plus(MONDAY, d)), false);
  assert.equal(isDue(list, new Date(2027, 0, 3, 23, 59, 59)), false);
  assert.equal(isDue(list, new Date(2027, 0, 4, 0, 0, 0)), true);
  assert.equal(isDue(null, MONDAY), true);
  assert.deepEqual(challengesOf(list, [], [], wardrobe(9), {}).map((c) => c.key), list.keys);
});

test('Plus ended: goals out of reach are replaced, one that was begun stays', () => {
  const list = listOf(['days2', 'wardrobe2', 'unworn2'], { prev: ['worn2', 'planAhead', 'season'] });
  const s = { ...EMPTY, challenge: list };
  const none = outOfReach(list, challengesOf(list, [], [], wardrobe(9), {}), { plus: false, discover: true });
  assert.deepEqual(none, ['wardrobe2', 'unworn2']);
  const next = replaceGoals(list, none, world({ now: plus(MONDAY, 2) }), s);
  assert.equal(next.keys[0], 'days2');
  assert.ok(GROUPS.explore.includes(next.keys[1]) && GROUPS.style.includes(next.keys[2]));
  for (const k of next.keys) assert.ok(!PLUS_KEYS.includes(k) && !list.prev.includes(k), k);
  const begun = [entry(plus(MONDAY, 1), { mode: 'wardrobe' })];
  assert.deepEqual(outOfReach(list, challengesOf(list, [], begun, wardrobe(9), {}), { plus: false, discover: true }), ['unworn2']);
  // the other device still has the first list: the replaced one wins on both
  assert.deepEqual(mergeChallenges({ challenge: list }, { challenge: next }).challenge, next);
  assert.deepEqual(mergeChallenges({ challenge: next }, { challenge: list }).challenge, next);
});

test('Discover closed: its goal is never chosen, and one on the list is replaced', () => {
  for (let i = 0; i < 52; i++) assert.ok(!chooseWeek(world({ discover: false, now: plus(MONDAY, i * 7) }), EMPTY).keys.includes('discoverSave'));
  const list = listOf(['days2', 'discoverSave', 'season'], { prev: [] });
  const goals = challengesOf(list, [], [], [], {});
  assert.deepEqual(outOfReach(list, goals, { plus: false, discover: true }), []);
  const out = outOfReach(list, goals, { plus: true, discover: false });
  assert.deepEqual(out, ['discoverSave']);
  const next = replaceGoals(list, out, world({ discover: false }), { ...EMPTY, challenge: list });
  assert.ok(GROUPS.explore.includes(next.keys[1]) && next.keys[1] !== 'discoverSave');
});

test('two devices: one list, and nobody’s badges are lost', () => {
  const phone = { badges: ['2026-12-28:days2'], challenge: listOf(['days2', 'planAhead', 'season'], { at: 10 }), didAt: { plan: 7 } };
  const web = { badges: ['2026-12-28:worn2', '2026-12-27:days3'], challenge: listOf(['worn2', 'askFriend', 'occasions2'], { at: 20 }), didAt: { plan: 3, tryon: 4 } };
  const a = mergeChallenges(phone, web);
  const b = mergeChallenges(web, phone);
  assert.deepEqual(a.challenge, phone.challenge, 'the one chosen first');
  assert.deepEqual(b.challenge, a.challenge);
  assert.deepEqual([...a.badges].sort(), [...b.badges].sort());
  assert.equal(a.badges.length, 3);
  assert.deepEqual([a.didAt, b.didAt], [{ plan: 7, tryon: 4 }, { plan: 7, tryon: 4 }]);
  assert.ok(addsTo(a, web) && addsTo(b, phone));
  assert.ok(!addsTo(mergeChallenges(a, b), b), 'then both are done sending');
  const newWeek = { ...web, challenge: listOf(['feedback3', 'askFriend', 'season'], { week: '2027-01-04', at: 99 }) };
  assert.equal(mergeChallenges(phone, newWeek).challenge.week, '2027-01-04');
  // a profile from a version that didn't have any of this
  assert.deepEqual(mergeChallenges(EMPTY, {}), EMPTY);
  assert.ok(!addsTo(EMPTY, {}));
  assert.ok(addsTo(phone, { badges: phone.badges }));
});

test('progress counts what was done this week, also on an older outfit', () => {
  const old = plus(MONDAY, -10);
  const t = plus(MONDAY, 1);
  const now = t.getTime();
  assert.equal(one('days2', [entry(MONDAY), entry(MONDAY), entry(t)]).n, 2);
  assert.equal(one('days2', [entry(MONDAY), entry(old)]).n, 1);
  assert.equal(one('worn2', [entry(old, { worn: 0, wornAt: now }), entry(old, { worn: 0 }), entry(t, { worn: 1 })]).n, 2);
  assert.equal(one('feedback3', [entry(old, { feedback: { 0: 'like', 1: 'dislike' }, fedAt: { 1: now } }), entry(t, { feedback: { 0: 'like', 1: 'like' } })]).n, 3);
  assert.equal(one('askFriend', [entry(old, { shares: { 0: 's' } })]).n, 0);
  assert.ok(one('askFriend', [entry(old, { shares: { 0: 's' }, sharedAt: now })]).done);
  assert.ok(one('discoverSave', [entry(t, { discover: { id: 'x', kind: 'saved' }, feedback: { 0: 'like' } })]).done);
  assert.equal(one('discoverSave', [entry(t, { discover: { id: 'x', kind: 'wear' } })]).n, 0);
  assert.equal(one('discoverSave', [entry(t, { discover: { id: 'x', kind: 'wear' }, feedback: { 0: 'like' }, fedAt: { 0: old.getTime() } })]).n, 0, 'saved earlier');
  assert.ok(one('planAhead', [], { didAt: { plan: now } }).done);
  assert.equal(one('planAhead', [], { didAt: { plan: old.getTime() } }).n, 0);
  assert.equal(one('evening3', [entry(MONDAY, { asked: true }), entry(t, { asked: true }), entry(t, { asked: true })]).n, 2);
  assert.ok(one('wardrobe2', [entry(t, { mode: 'wardrobe' }), entry(t, { mode: 'wardrobe' })]).done);
  assert.ok(one('tryon', [], { didAt: { tryon: now } }).done, 'without saving it');
  assert.ok(one('occasions2', [entry(t), entry(t, { occasion: 'work' })]).done);
  assert.equal(one('season', [entry(t, { season: 'winter' })]).n, 0, 'the calendar’s own season');
  assert.ok(one('season', [entry(t, { season: 'summer', seasonPicked: true })]).done);

  const red = outfit([FAMILY_SWATCH.red]);
  assert.equal(one('newColour', [entry(t, {}, [red])]).n, 0, 'only suggested');
  assert.ok(one('newColour', [entry(t, { feedback: { 1: 'like' } }, [outfit(), red])]).done);
  assert.equal(one('newColour', [entry(old, { worn: 0 }, [red]), entry(t, { worn: 0 }, [red])]).n, 0);

  const pieces = wardrobe(5);
  const wear = (at, ids) => entry(at, { worn: 0 }, [outfit(ids.map(() => '#1C1C22'), ids)]);
  assert.equal(one('unworn2', [wear(old, ['w0']), wear(t, ['w0', 'w1', 'gone'])], { pieces }).n, 1);
  assert.ok(one('unworn2', [wear(t, ['w1', 'w2'])], { pieces }).done);
});

test('a try-on or an outfit from Discover is no feeling, and doesn’t count as an outfit', () => {
  const t = plus(MONDAY, 1);
  const extra = { worn: 0, feedback: { 0: 'like' }, mode: 'wardrobe' };
  const l = [entry(MONDAY, { ...extra, tryon: { pieces: [] } }), entry(t, { ...extra, discover: { id: 'x', kind: 'wear' }, occasion: 'work' })];
  for (const k of ['days2', 'worn2', 'feedback3', 'newColour', 'occasions2', 'wardrobe2', 'unworn2']) assert.equal(one(k, l, { pieces: wardrobe(4) }).n, 0, k);
});

test('a badge is given once, stays when the outfit is deleted, and the week is celebrated once', () => {
  const list = listOf(['days2', 'planAhead', 'season']);
  const l = [entry(MONDAY), entry(plus(MONDAY, 1), { seasonPicked: true })];
  const now = challengesOf(list, [], l, [], { plan: plus(MONDAY, 1).getTime() });
  const badges = freshBadges(list, now, []);
  assert.deepEqual(badges, ['2026-12-28:days2', '2026-12-28:planAhead', '2026-12-28:season']);
  assert.deepEqual(freshBadges(list, now, badges), []);
  assert.ok(challengesOf(list, badges, [], [], {}).every((c) => c.done));
  assert.deepEqual(badgeStats(badges), { total: 3, weeks: 1 });
  assert.equal(isCheered(badges, list.week), false);
  const after = [...badges, cheerBadge(list.week)];
  assert.equal(isCheered(after, list.week), true);
  assert.equal(isCheered(after, '2027-01-04'), false);
  assert.deepEqual(badgeStats(after), { total: 3, weeks: 1 }, 'the mark itself is no fourth badge');
  // the other device, which has not shown it: the mark arrives with the badges
  assert.ok(isCheered(mergeChallenges({ badges }, { badges: after }).badges, list.week));
});

test('old badges: the Sunday date means the week after it, nothing is lost or counted twice', () => {
  const old = ['2026-12-06:days3', '2026-12-06:worn3', '2026-12-06:askFriend', '2026-12-13:newColour', '2026-12-14:evening3'];
  assert.deepEqual(badgeStats(old), { total: 5, weeks: 1 });
  // the week of the change: done under the old list, asked again by the new one
  const before = ['2026-12-27:days3', '2026-12-27:newColour', '2026-12-27:unworn3'];
  const list = listOf(['days2', 'planAhead', 'newColour']);
  const now = challengesOf(list, before, [], [], { plan: MONDAY.getTime() });
  assert.deepEqual(now.map((c) => c.done), [true, true, true]);
  assert.deepEqual(freshBadges(list, now, before), ['2026-12-28:planAhead']);
  const all = [...before, '2026-12-28:planAhead', cheerBadge('2026-12-28')];
  assert.deepEqual(badgeStats(all), { total: 4, weeks: 1 });
  // an old version on another device writes the same goal under its own date
  assert.deepEqual(badgeStats(['2026-12-28:days2', '2026-12-27:days3']), { total: 1, weeks: 0 });
});

test('the week is the local Monday to Sunday, in every time zone', () => {
  const code = `
    import { weekId, weekEnd, badgeStats, chooseWeek, isDue } from ${JSON.stringify(new URL('../src/lib/challenges.ts', import.meta.url).href)};
    import { dateKey } from ${JSON.stringify(new URL('../src/lib/planner.ts', import.meta.url).href)};
    const out = [weekId(new Date(2026, 11, 27, 23, 59)), weekId(new Date(2026, 11, 28, 0, 0)), weekId(new Date(2027, 0, 3, 23, 59)), weekId(new Date(2027, 0, 4))];
    out.push(dateKey(weekEnd('2026-12-28')), dateKey(weekEnd('2027-03-22')), dateKey(weekEnd('2026-10-19')));
    out.push(weekId(new Date(2027, 2, 28, 12)), weekId(new Date(2026, 10, 1, 12)));
    console.log(out.join());`;
  for (const TZ of ['Europe/Istanbul', 'UTC', 'America/Los_Angeles', 'Pacific/Auckland', 'Europe/Berlin']) {
    const out = execFileSync(process.execPath, ['--no-warnings', '--input-type=module', '-e', code], { env: { ...process.env, TZ } });
    assert.equal(String(out).trim(), '2026-12-21,2026-12-28,2026-12-28,2027-01-04,2027-01-03,2027-03-28,2026-10-25,2027-03-22,2026-10-26', TZ);
  }
  assert.ok(isDue(listOf([]), new Date(2027, 0, 4)) && !isDue(listOf([], { week: '2027-01-04' }), new Date(2027, 0, 3)));
  assert.equal(weekEnd('2026-12-28').getDay(), 0);
});

test('every goal leads somewhere; an outfit goal opens the newest outfit still without the mark', () => {
  for (const k of Object.values(GROUPS).flat()) assert.match(placeOf(k, [], MONDAY), /^\/(\?|discover|wardrobe)/);
  const l = [entry(plus(MONDAY, -2)), entry(MONDAY, { worn: 0, feedback: { 0: 'like' } })];
  assert.equal(placeOf('worn2', l, MONDAY), `/result/${l[0].id}`);
  assert.equal(placeOf('askFriend', l, MONDAY), `/result/${l[1].id}`);
  assert.equal(placeOf('evening3', l, MONDAY), '/?ask=1');
  assert.equal(placeOf('evening3', l, new Date(MONDAY.getTime() + 2 * DAY)), '/?focus=1');
});
