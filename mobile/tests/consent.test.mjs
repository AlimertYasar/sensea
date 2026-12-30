import assert from 'node:assert/strict';
import { test } from 'node:test';

import { AI_VERSION, NO_BOXES, TEXTS_VERSION, agreed, aiState, boxesDone } from '../src/lib/consent.ts';

const guest = (over) => ({ on: true, v: AI_VERSION, at: 1_767_100_000_500, ...over });
const both = { terms: true, notice: true };

test('two boxes, neither ticked beforehand, both needed', () => {
  assert.deepEqual(Object.values(NO_BOXES), [false, false]);
  assert.equal(boxesDone(both), true);
  for (const k of ['terms', 'notice']) assert.equal(boxesDone({ ...both, [k]: false }), false);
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

test('sign-up sends the version of what was read, and AI only when allowed as a guest', () => {
  const texts = { terms: true, notice: true, version: TEXTS_VERSION };
  assert.deepEqual(agreed(both, null), texts);
  assert.deepEqual(agreed(both, guest({ on: false })), { ...texts, ai_refused: true });
  // allowed as a guest: not asked again, sent with the time it was given
  assert.deepEqual(agreed(both, guest()), { ...texts, ai: true, ai_version: AI_VERSION, ai_at: 1_767_100_000 });
});
