// Realistic outfit pictures live in the account: a new device shows them, and without a heart they go after a week.
import fs from 'node:fs';
import path from 'node:path';
import { REPO } from '../lib/env.mjs';
import { api, btn, entryFor, expect, open, register, saved, seed, sql, test, text } from '../lib/fixtures.mjs';

const LOOK = `data:image/webp;base64,${fs.readFileSync(path.join(REPO, 'mobile/assets/looks/w-old-knit.webp')).toString('base64')}`;
const inAccount = async (u) => (await api('/v1/photos', { token: u.token })).json.photos;
const swipes = (page) => btn(page, /^Parçaları göster/);
const pictures = async (page) => (await saved(page)).entries.map((e) => Object.keys(e.renders ?? {}).length);

test('görsel hesapta kalır: yeni cihazda gelir, kalpsiz olan bir hafta sonra silinir', async ({ page, browser }) => {
  const user = await register({ tier: 'premium' });
  const loved = await entryFor(user, { text: 'Çok mutluyum', mode: 'real', renders: { 0: LOOK }, pieces: { 0: [LOOK, null] }, feedback: { 0: 'like' }, favorite: 0 });
  const plain = await entryFor(user, { text: 'Yorgunum', daysAgo: 1, mode: 'real', renders: { 0: LOOK } });
  await seed(page, { user, entries: [loved, plain] });
  await open(page, '/saved');
  await expect.poll(async () => (await inAccount(user)).length, { timeout: 20_000 }).toBe(2);

  // another device: same account, nothing on it
  const ctx = await browser.newContext();
  const phone = await ctx.newPage();
  await seed(phone, { user });
  await open(phone, '/saved');
  await expect(swipes(phone)).toHaveCount(2, { timeout: 20_000 });
  await expect.poll(() => pictures(phone)).toEqual([1, 1]);
  const [first] = (await saved(phone)).entries;
  expect(first.pieces[0].map(Boolean)).toEqual([true, false]);

  // the week passes: the outfit without a heart loses its picture everywhere, and stays itself
  sql('UPDATE look_photos SET seen = seen - 700000 WHERE user_id = ?', user.id);
  for (const p of [page, phone]) {
    await open(p, '/saved');
    await expect(swipes(p)).toHaveCount(1, { timeout: 20_000 });
    await expect(p.getByRole('tab', { name: 'Tümü 4' })).toBeVisible();
    await expect.poll(() => pictures(p)).toEqual([1, 0]);
  }
  expect((await inAccount(user)).map((x) => [x.entry, x.gone]).sort()).toEqual([[loved.id, false], [plain.id, true]].sort());
  await ctx.close();
});

for (const [device, viewport] of [['iphone13', { width: 390, height: 844 }], ['iphone17promax', { width: 440, height: 956 }]])
  for (const colorScheme of ['light', 'dark'])
    test.describe(`görsel notu, ${device} ${colorScheme}`, () => {
      test.use({ viewport, colorScheme });
      test('kalpsiz görselde süre yazar, kalple kalkar', async ({ page }) => {
        const user = await register({ tier: 'premium' });
        const e = await entryFor(user, { mode: 'real', renders: { 0: LOOK } });
        await seed(page, { user, entries: [e] });
        await open(page, `/result/${e.id}`);
        const note = text(page, 'Görsel 1 hafta sonra silinir. Saklamak için kalbe dokun.');
        await note.scrollIntoViewIfNeeded();
        await page.waitForTimeout(500);
        if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, `not-${device}-${colorScheme}.png`) });
        await btn(page, 'Kaydet').first().click();
        await expect(note).toHaveCount(0);
      });
    });
