import assert from 'node:assert/strict';
import { test } from 'node:test';

import { AI_VERSION, NO_BOXES, TEXTS_VERSION, agreed, aiState, boxesDone } from '../src/lib/consent.ts';

const guest = (over) => ({ on: true, v: AI_VERSION, at: 1_767_100_000_500, ...over });
const three = { ...NO_BOXES, terms: true, notice: true, age: true };

test('nothing is ticked beforehand, and AI is not among what is needed', () => {
  assert.deepEqual(Object.values(NO_BOXES), [false, false, false, false]);
  assert.equal(boxesDone(three), true);
  for (const k of ['terms', 'notice', 'age']) assert.equal(boxesDone({ ...three, ai: true, [k]: false }), false);
});

test('a guest who never answered is asked, and asked again for a new text', () => {
  assert.equal(aiState(null, null), 'ask');
  assert.equal(aiState(null, guest()), 'on');
  assert.equal(aiState(null, guest({ on: false })), 'off');
  assert.equal(aiState(null, guest({ v: '2020-01-01' })), 'ask');
});

test('with an account only its own answer counts', () => {
  assert.equal(aiState({ ai: null }, guest()), 'ask');
  assert.equal(aiState({}, guest()), 'ask'); // a session saved by an older version
  assert.equal(aiState({ ai: false }, guest()), 'off');
  assert.equal(aiState({ ai: true }, null), 'on');
});

test('sign-up sends the version of what was read, and AI only when allowed', () => {
  const texts = { terms: true, notice: true, age: true, version: TEXTS_VERSION };
  assert.deepEqual(agreed(three, null), texts);
  assert.deepEqual(agreed({ ...three, ai: true }, null), { ...texts, ai: true, ai_version: AI_VERSION });
  assert.deepEqual(agreed(three, guest({ on: false })), texts);
  // allowed as a guest: not asked again, sent with the time it was given
  assert.deepEqual(agreed(three, guest()), { ...texts, ai: true, ai_version: AI_VERSION, ai_at: 1_767_100_000 });
});
