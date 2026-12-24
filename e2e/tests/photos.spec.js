// Realistic outfit pictures live in the account: a new device shows them, and without a heart they go after a week.
import fs from 'node:fs';
import path from 'node:path';
import { DB_FILE, REPO } from '../lib/env.mjs';
import { PASSWORD, PROFILE, api, btn, entryFor, expect, open, piece, register, saved, seed, sql, tab, test, text } from '../lib/fixtures.mjs';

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

const stored = (id) => sql('SELECT id FROM look_photos WHERE entry_id = ?', id).map((r) => fs.existsSync(path.join(`${DB_FILE}.media`, 'photos', r.id, 'model.webp')));
/** Another device of the same person, with nothing on it yet. */
async function secondDevice(browser, user, url = '/saved') {
  const p = await (await browser.newContext()).newPage();
  await seed(p, { user });
  await open(p, url);
  return p;
}
async function signIn(page, user) {
  await page.getByLabel('E-posta', { exact: true }).fill(user.email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await btn(page, 'Giriş yap').click();
  await expect(tab(page, 'index')).toBeVisible({ timeout: 20_000 });
}

test('parça değişince eski görsel hesaptan ve diğer cihazdan gider', async ({ page, browser }) => {
  const user = await register({ tier: 'premium' });
  const e = await entryFor(user, { mode: 'real', renders: { 0: LOOK }, feedback: { 0: 'like' }, favorite: 0 });
  await seed(page, { user, entries: [e] });
  await open(page, `/result/${e.id}`);
  await expect.poll(async () => (await inAccount(user)).length, { timeout: 20_000 }).toBe(1);
  const phone = await secondDevice(browser, user);
  await expect.poll(() => pictures(phone), { timeout: 20_000 }).toEqual([1]);

  await btn(page, 'Değiştir').first().click();
  await expect.poll(() => pictures(page)).toEqual([0]);
  const items = JSON.stringify((await saved(page)).entries[0].rec.outfits[0].items);
  await expect.poll(async () => JSON.stringify((await api('/v1/sync', { token: user.token })).json.items.find((i) => i.k === `e:${e.id}`)?.v.rec.outfits[0].items), { timeout: 15_000 }).toBe(items);
  await open(page, '/saved');
  await expect.poll(() => inAccount(user), { timeout: 20_000 }).toEqual([]);
  // the other device had the old picture: it must neither show it nor send it back
  await open(phone, '/saved');
  await expect.poll(() => pictures(phone), { timeout: 20_000 }).toEqual([0]);
  await phone.waitForTimeout(1500);
  expect(await inAccount(user)).toEqual([]);
  await phone.context().close();
});

test('silinen kombinin görseli hesapta da kalmaz', async ({ page, browser }) => {
  const user = await register({ tier: 'premium' });
  const e = await entryFor(user, { mode: 'real', renders: { 0: LOOK }, feedback: { 0: 'like' }, favorite: 0 });
  await seed(page, { user, entries: [e] });
  await open(page, `/result/${e.id}`);
  await expect.poll(() => stored(e.id), { timeout: 20_000 }).toEqual([true]);
  const [{ id }] = sql('SELECT id FROM look_photos WHERE entry_id = ?', e.id);
  page.on('dialog', (d) => d.accept());
  await btn(page, /Bu girişi sil/).click();
  await expect.poll(() => stored(e.id), { timeout: 15_000 }).toEqual([]);
  expect(fs.existsSync(path.join(`${DB_FILE}.media`, 'photos', id, 'model.webp')), 'the file is gone too').toBe(false);
  const phone = await secondDevice(browser, user);
  await expect(text(phone, /Henüz kombinin yok/)).toBeVisible();
  await phone.context().close();
});

test('çıkıştan sonra başka hesap görselleri görmez; sahibi girince geri gelir', async ({ page }) => {
  test.setTimeout(90_000);
  const [owner, other] = [await register({ tier: 'premium' }), await register({ tier: 'premium' })];
  await api('/v1/sync', { token: other.token, body: { items: [{ k: 'profile', v: { ...PROFILE, tasteDone: true }, mtime: Date.now() }] } });
  const e = await entryFor(owner, { mode: 'real', renders: { 0: LOOK }, feedback: { 0: 'like' }, favorite: 0 });
  await seed(page, { user: owner, entries: [e] });
  page.on('dialog', (d) => d.accept());
  // straight out: the picture is still on its way and must get there first
  await open(page, '/settings/account');
  await btn(page, /Çıkış yap/).click();
  await expect(btn(page, 'Giriş yap').first()).toBeVisible({ timeout: 20_000 });
  expect((await saved(page)).entries).toEqual([]);

  await signIn(page, other);
  await tab(page, 'saved').click();
  await expect(text(page, /Henüz kombinin yok/)).toBeVisible();
  await page.waitForTimeout(1500);
  expect(await inAccount(other)).toEqual([]);
  await open(page, '/settings/account');
  await btn(page, /Çıkış yap/).click();
  await expect(btn(page, 'Giriş yap').first()).toBeVisible({ timeout: 20_000 });

  await signIn(page, owner);
  await tab(page, 'saved').click();
  await expect.poll(() => pictures(page), { timeout: 20_000 }).toEqual([1]);
  await expect(swipes(page)).toHaveCount(1);
});

test('görsel o an saklanamazsa cihazda kalır, sonraki açılışta gider', async ({ page }) => {
  const user = await register({ tier: 'premium' });
  const e = await entryFor(user, { mode: 'real', renders: { 0: LOOK } });
  await seed(page, { user, entries: [e] });
  let refused = 0;
  await page.route('**/v1/photos', (r) => (r.request().method() === 'POST' ? (refused++, r.fulfill({ status: 502, json: { detail: 'PHOTO_FAILED' } })) : r.continue()));
  await open(page, '/saved');
  await expect.poll(() => refused, { timeout: 20_000 }).toBeGreaterThan(0);
  expect(await pictures(page)).toEqual([1]);
  await page.unroute('**/v1/photos');
  await open(page, '/saved');
  await expect.poll(() => stored(e.id), { timeout: 20_000 }).toEqual([true]);
  expect(await pictures(page)).toEqual([1]);
});

test('kaydedilen model denemesinin görseli yeni cihaza gelir', async ({ page, browser }) => {
  const user = await register({ tier: 'plus' });
  const e = await entryFor(user, { tryon: { pieces: [] }, renders: { 0: LOOK }, feedback: { 0: 'like' }, favorite: 0 });
  const shirt = piece();
  const { slot, type, name, color_hex, color_name } = shirt;
  e.rec.outfits = [{ ...e.rec.outfits[0], items: [{ slot, type, name, color_hex, color_name, wardrobe_id: shirt.id, source: 'wardrobe' }] }];
  await seed(page, { user, entries: [e], wardrobe: [shirt] });
  await open(page, '/saved');
  await expect.poll(() => stored(e.id), { timeout: 20_000 }).toEqual([true]);
  const phone = await secondDevice(browser, user);
  await expect.poll(() => pictures(phone), { timeout: 20_000 }).toEqual([1]);
  await open(phone, `/wardrobe/try?id=${e.id}`);
  await expect(text(phone, 'Bu denemenin görseli artık yok.')).toHaveCount(0);
  await expect(btn(phone, 'Bununla devam et')).toBeVisible();
  await phone.context().close();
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
