import assert from 'node:assert/strict';
import fs from 'node:fs';
import { test } from 'node:test';

import { cleanCode, codeFrom, friendText, howText, plain, promiseText, rewardText, wholeCode } from '../src/lib/invite.ts';

// i18n.ts needs the app around it, so the invite texts are read out of the file
const src = fs.readFileSync(new URL('../src/lib/i18n.ts', import.meta.url), 'utf8');
const [tr, en] = [...src.matchAll(/^ {2}inviteTitle: [\s\S]*?(?=^ {2}inviteField)/gm)].map((m) => new Function(`return {${m[0]}}`)());
const info = { images: 2, image_invites: 10, offer: true, goals: [{ need: 3, tier: 'premium', days: 30 }, { need: 10, tier: 'plus', days: 14 }] };

test('a pasted code, link or whole message gives the code', () => {
  assert.equal(codeFrom(' abc234 \n'), 'ABC234');
  assert.equal(codeFrom('sensea.style/?ref=abc234'), 'ABC234');
  for (const t of [tr, en]) assert.equal(codeFrom(plain(t.inviteMessage, { code: 'ABC234', link: 'sensea.style/?ref=ABC234' })), 'ABC234');
  for (const t of [tr, en]) assert.equal(codeFrom(plain(t.inviteMessage, { code: 'ABC234', link: '' })), 'ABC234');
  for (const no of ['', 'merhaba nasılsın', 'https://sensea.style', '!!']) assert.equal(codeFrom(no), null);
  assert.equal(cleanCode('ab-c 23ç4'), 'ABC234');
  assert.ok(!wholeCode('ABC23') && wholeCode('ABC234'));
});

test('the numbers come from the server', () => {
  assert.equal(howText(tr, info), 'Arkadaşın iki farklı gün kombin oluşturunca davetin sayılır. İlk 10 davetin her birinde ikiniz de 2 ek görsel kazanırsınız.');
  assert.match(howText(en, { ...info, images: 1, image_invites: 5 }), /first 5 invites, you both get 1 extra image\.$/);
  assert.equal(rewardText(tr, 'premium', info), '1 ay Premium');
  assert.equal(rewardText(tr, 'plus', info), '14 gün Premium Plus');
});

test('nothing is promised once the images are used up or paused', () => {
  assert.equal(howText(tr, { ...info, offer: false }), tr.inviteHow);
});

test('every reason has a sentence that blames nobody', () => {
  for (const t of [tr, en]) {
    for (const why of ['none', 'one', 'email', 'network', 'no']) assert.ok(friendText(t, { counted: false, why, images: 0 }));
    assert.doesNotMatch(friendText(t, { counted: false, why: 'no', images: 0 }), /hile|sahte|fake|fraud|cheat|cihaz|device/i);
  }
  assert.equal(friendText(tr, { counted: true, why: null, images: 2 }), 'İkiniz de 2 ek görsel kazandınız.');
  assert.equal(friendText(tr, { counted: true, why: null, images: 0 }), 'Davetin sayıldı.');
});

test('with points on, a code promises points and not images', () => {
  const words = { invitePromise: '{n} görsel, {m} davet', invitePromisePoints: '{n} puan, {m} davet' };
  assert.equal(promiseText(words, { points: 1, images: 0, invites: 10 }), '1 puan, 10 davet');
  assert.equal(promiseText(words, { points: 0, images: 2, invites: 10 }), '2 görsel, 10 davet');
  assert.equal(promiseText(words, { points: 0, images: 0, invites: 10 }), null); // the brake: nothing is promised
});
