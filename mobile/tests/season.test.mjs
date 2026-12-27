import { test } from 'node:test';
import assert from 'node:assert/strict';
import { autoSeason, dayFor } from '../src/lib/season.ts';

const on = (month) => new Date(2026, month - 1, 15);
const at = (temp_c, condition = 'clear') => ({ temp_c, condition });

test('the season follows the temperature first', () => {
  assert.equal(autoSeason(at(3), on(12)), 'winter');
  assert.equal(autoSeason(at(18), on(12)), 'autumn', 'a mild December day is not winter');
  assert.equal(autoSeason(at(18), on(2)), 'spring');
  assert.equal(autoSeason(at(10), on(5)), 'spring', 'a cool May morning is not winter');
  assert.equal(autoSeason(at(5), on(5)), 'winter');
  assert.equal(autoSeason(at(21), on(7)), 'summer');
  assert.equal(autoSeason(at(21), on(10)), 'autumn');
  assert.equal(autoSeason(at(27), on(10)), 'summer');
  assert.equal(autoSeason(at(9, 'snow'), on(4)), 'winter');
});

test('without the weather the calendar decides', () => {
  assert.deepEqual([12, 1, 2, 3, 5, 6, 8, 9, 11].map((m) => autoSeason(null, on(m))),
    ['winter', 'winter', 'winter', 'spring', 'spring', 'summer', 'summer', 'autumn', 'autumn']);
});

test('a request carries the picked season or the weather, never both', () => {
  assert.deepEqual(dayFor('spring', at(3), on(12)), { season: 'spring' });
  assert.deepEqual(dayFor(null, at(3), on(12)), { weather: at(3) });
  assert.deepEqual(dayFor(null, null, on(12)), { season: 'winter' });
});
