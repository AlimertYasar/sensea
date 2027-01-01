// Outfits from the wardrobe without a feeling, and with own pieces only.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

import { challengesOf } from '../src/lib/challenges.ts';
import { closetKind, closetText } from '../src/lib/closet.ts';
import { canShare } from '../src/lib/discover.ts';
import {
  allOutfits, closetGaps, dayDominant, facets, feelingEntries, filterOutfits, groupByDay, hasFeeling, isMade, monthGrid, NO_FILTER,
} from '../src/lib/journal.ts';
import { recentOutfits } from '../src/lib/prefs.ts';
import { traySeats } from '../src/lib/tray.ts';

const NOW = new Date(2026, 11, 30, 12);
const DAY = 86_400_000;
const own = (id, slot, type = 'jeans') => ({ slot, type, color_hex: '#1F2A44', name: id, color_name: '', wardrobe_id: id, source: 'wardrobe' });
const entry = (id, over = {}, rec = {}) => ({
  id, createdAt: NOW.getTime(), text: 'x', occasion: 'everyday', style: 'casual', favorite: null, mode: 'wardrobe',
  rec: { dominant: 'happy', emotions: [{ key: 'happy', score: 1 }], outfits: [{ title: id, items: [own('t', 'top'), own('b', 'bottom')] }], ...rec }, ...over,
});
const plain = (id, over = {}) => entry(id, { text: '', occasion: 'work', ...over }, { plain: true, dominant: 'calm', emotions: [] });

test('an outfit without a feeling stays out of the calendar and the feelings', () => {
  const all = [plain('p'), entry('f')];
  assert.equal(hasFeeling(all[0]), false);
  assert.equal(isMade(all[0]), true);
  assert.deepEqual(feelingEntries(all).map((e) => e.id), ['f']);
  assert.deepEqual([...groupByDay(all).values()].flat().map((e) => e.id), ['f']);
  assert.equal(dayDominant([all[0]]), null);
  assert.equal(monthGrid(groupByDay([all[0]]), 0, NOW).rows.flat().some((c) => c?.dominant || c?.entries.length), false);
});

test('it is in My outfits, under its occasion and "from my wardrobe", but under no feeling', () => {
  const list = allOutfits([plain('p'), entry('f')]);
  assert.equal(list.length, 2);
  const f = facets(list);
  assert.deepEqual(f.emotions, ['happy']);
  assert.deepEqual([...f.occasions].sort(), ['everyday', 'work']);
  const ids = (filter) => filterOutfits(list, { ...NO_FILTER, ...filter }).map((r) => r.entry.id);
  assert.deepEqual(ids({ occasions: ['work'] }), ['p']);
  assert.deepEqual(ids({ wardrobe: true }).sort(), ['f', 'p']);
  assert.deepEqual(ids({ emotions: ['calm'] }), []);
});

test('it can’t be shared to Discover and counts for the wardrobe challenge', () => {
  assert.equal(canShare(plain('p')), false);
  assert.equal(canShare(entry('f')), true);
  const list = { week: '2026-12-28', at: 1, keys: ['wardrobe2'], prev: [] };
  assert.equal(challengesOf(list, [], [plain('a'), plain('b')], [], {})[0].done, true);
});

test('the last outfits say which own pieces they were and when they were worn', () => {
  const [o] = recentOutfits([plain('p', { worn: 0, wornAt: NOW.getTime() - 3 * DAY })], NOW.getTime());
  assert.deepEqual(o, { pieces: [{ type: 'jeans', color_hex: '#1F2A44', id: 't' }, { type: 'jeans', color_hex: '#1F2A44', id: 'b' }], worn_days: 3 });
  assert.equal('worn_days' in recentOutfits([plain('p')], NOW.getTime())[0], false);
});

test('gap notes: gone when the outfit has the piece or one was added since', () => {
  const rec = { gaps: [{ slot: 'shoes', why: 'none' }, { slot: 'outer', why: 'weather' }] };
  assert.equal(closetGaps(rec, [own('t', 'top')], []).length, 2);
  assert.deepEqual(closetGaps(rec, [own('t', 'top')], [{ slot: 'shoes' }, { slot: 'outer' }]).map((g) => g.slot), ['outer'], 'an unsuitable coat is still unsuitable');
  assert.deepEqual(closetGaps(rec, [own('s', 'shoes'), own('c', 'outer')], []), []);
  assert.deepEqual(closetGaps({}, [], []), [], 'an older entry');
});

test('no empty seat on the tray without shoes', () => {
  const seats = (items) => traySeats(items).map((r) => r.map((s) => s.main.name));
  assert.deepEqual(seats([own('t', 'top'), own('b', 'bottom')]), [['t'], ['b']]);
  assert.deepEqual(seats([own('d', 'one_piece')]), [['d'], []]); // an empty row isn't drawn (TraySeats)
  assert.deepEqual(seats([own('t', 'top'), own('b', 'bottom'), own('w', 'accessory')]), [['t'], ['b', 'w']]);
});

// the sentences, from the app's own dictionaries (i18n.ts needs React, so the lines are read from the file)
const source = readFileSync(new URL('../src/lib/i18n.ts', import.meta.url), 'utf8');
const dict = (from) => {
  const at = source.indexOf('closetTitle:', from);
  const block = source.slice(at, source.indexOf('closetAdd:', at)).replace(/ as Record<[^>]+>/g, '');
  return new Function(`return { ${block} }`)();
};
const TR = dict(0);
const EN = dict(source.indexOf('closetTitle:') + 20);

test('warnings, in both languages', () => {
  const say = (t, why, over = {}) => closetText({ why, occasion: 'sport', fit: 'womenswear', ...over }, t).body;
  const missing = (...m) => ({ code: 'WARDROBE_MISSING', missing: m });
  const unfit = (slot, why) => ({ code: 'WARDROBE_UNFIT', slot, why });
  assert.equal(say(TR, missing('bottom')), 'Kombin için bir alt giyim gerekiyor.');
  assert.equal(say(TR, missing('top')), 'Kombin için bir üst giyim gerekiyor.');
  assert.equal(say(TR, missing('top', 'bottom')), 'Kombin için bir üst ve bir alt giyim ya da bir elbise gerekiyor.');
  assert.equal(say(TR, missing('top', 'bottom'), { fit: 'menswear' }), 'Kombin için bir üst ve bir alt giyim gerekiyor.');
  assert.equal(say(TR, unfit('bottom', 'thin')), 'Alt giyimlerin bu hava için ince.');
  assert.equal(say(TR, unfit('one_piece', 'warm'), { season: 'summer' }), 'Elbiselerin yaz için kalın.');
  assert.equal(say(TR, unfit('bottom', 'occasion'), { season: 'summer' }), 'Alt giyimlerin spor için uygun değil.');
  assert.equal(say(EN, unfit('bottom', 'thin'), { season: 'winter' }), 'Your bottoms are too thin for winter.');
  assert.equal(say(EN, unfit('bottom', 'occasion')), 'Your bottoms aren’t right for a workout.');
  assert.equal(say(EN, missing('top', 'bottom')), 'An outfit needs a top and a bottom, or a dress.');
  assert.equal(closetKind(unfit('top', 'occasion')), 'occasion');
  assert.equal(closetKind(unfit('top', 'warm')), 'weather');
});
