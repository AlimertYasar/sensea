// The week's challenges: chosen once, the same on every device, each one leads to where it is done, celebrated once.
import path from 'node:path';
import { DAY, PROFILE, api, btn, entryFor, expect, grant, mockWeather, open, piece, register, saved, seed, sql, test, text } from '../lib/fixtures.mjs';

const { E2E_SHOTS } = process.env;
const TR = 3 * 3_600_000; // the page runs in Europe/Istanbul
/** Monday of the page's week, `n` weeks from now. */
const week = (n = 0) => {
  const d = new Date(Date.now() + TR);
  return new Date(d.getTime() - ((d.getUTCDay() + 6) % 7) * DAY + n * 7 * DAY).toISOString().slice(0, 10);
};
const list = (keys, over = {}) => ({ week: week(), at: 1, keys, prev: [], ...over });
const stored = async (user) => (await api('/v1/sync', { token: user.token })).json.items.find((i) => i.k === 'profile')?.v;
const cards = (page) => page.getByRole('button', { name: /\. (Tamamlandı|\d üzerinden \d)$/ }).filter({ visible: true });
const names = (page) => cards(page).evaluateAll((all) => all.map((b) => b.getAttribute('aria-label').split('. ')[0]));
const CHEER = 'Haftanın üç görevi de tamam';

test('liste bir kez seçilir, hesaba yazılır, ikinci cihazda aynısı görünür ve plan değişince değişmez', async ({ page, browser }) => {
  const user = await register();
  const e = await entryFor(user);
  await seed(page, { user, entries: [e] });
  await open(page, '/challenges');
  await expect(cards(page)).toHaveCount(3);
  await expect.poll(async () => (await stored(user))?.challenge?.week).toBe(week());
  const first = (await stored(user)).challenge;
  const seen = await names(page);

  const other = await browser.newContext({ timezoneId: 'Europe/Istanbul', locale: 'tr-TR' });
  await mockWeather(other);
  const p2 = await other.newPage();
  await seed(p2, { user, profile: { eveningOn: true } });
  await open(p2, '/challenges');
  await expect(cards(p2)).toHaveCount(3);
  expect(await names(p2)).toEqual(seen);
  expect((await saved(p2)).profile.challenge).toEqual(first);

  grant(user, 'plus');
  await page.reload();
  await expect(cards(page)).toHaveCount(3);
  await page.waitForTimeout(1500);
  expect(await names(page)).toEqual(seen);
  await other.close();
});

test('yeni haftada yeni liste gelir, geçen haftanın görevleri tekrar etmez', async ({ page }) => {
  const user = await register();
  const old = list(['worn2', 'askFriend', 'season'], { week: week(-1) });
  await seed(page, { user, entries: [await entryFor(user, { daysAgo: 8 })], profile: { challenge: old, badges: [`${week(-1)}:worn2`] } });
  await open(page, '/challenges');
  await expect(cards(page)).toHaveCount(3);
  const now = (await saved(page)).profile;
  expect(now.challenge.week).toBe(week());
  expect(now.challenge.prev).toEqual(old.keys);
  for (const k of old.keys) expect(now.challenge.keys).not.toContain(k);
  await expect(text(page, 'Kazandığın rozet').locator('..')).toContainText('1');
});

test('üç görev bitince bir kez kutlanır, öbür cihazda yeniden çıkmaz', async ({ page, browser }) => {
  const user = await register();
  const e = await entryFor(user);
  // two done already; planning tomorrow is the last one
  const did = [`${week()}:days2`, `${week()}:season`];
  await seed(page, { user, entries: [e], profile: { challenge: list(['days2', 'planAhead', 'season']), badges: did } });
  await open(page, '/challenges');
  await expect(text(page, 'Bu hafta 2/3')).toBeVisible();
  await btn(page, 'Yarını planla. 1 üzerinden 0').click();
  const sheet = page.getByRole('dialog');
  await sheet.getByRole('button', { name: 'İş/toplantı' }).click();
  await sheet.getByRole('button', { name: 'Planı kaydet' }).click();
  await expect(text(page, 'Bu haftanın rozeti senin.')).toBeVisible();
  await btn(page, 'Tamam', { exact: true }).click();
  await expect(text(page, 'Bu haftanın rozeti senin.')).toHaveCount(0);
  await expect(btn(page, /Haftanın görevleri · 3\/3/)).toContainText(CHEER);
  await expect.poll(async () => [...((await stored(user))?.badges ?? [])].sort()).toEqual([`${week()}:all`, `${week()}:planAhead`, ...did].sort());

  await page.goto('/challenges');
  await expect(text(page, 'Bu hafta 3/3')).toBeVisible();
  await expect(cards(page).first()).toHaveAccessibleName(/Tamamlandı$/);
  await expect(text(page, 'Haftalık rozet', { exact: true }).locator('..')).toContainText('1');
  await page.waitForTimeout(1500);
  await expect(text(page, 'Bu haftanın rozeti senin.')).toHaveCount(0);

  const other = await browser.newContext({ timezoneId: 'Europe/Istanbul', locale: 'tr-TR' });
  await mockWeather(other);
  const p2 = await other.newPage();
  await seed(p2, { user });
  await open(p2, '/challenges');
  await expect(text(p2, 'Bu hafta 3/3')).toBeVisible();
  await p2.waitForTimeout(1500);
  await expect(text(p2, 'Bu haftanın rozeti senin.')).toHaveCount(0);
  await other.close();
});

test('karta dokununca görevin yapıldığı yer açılır', async ({ page }) => {
  test.setTimeout(90_000);
  const user = await register({ tier: 'plus' });
  const e = await entryFor(user);
  await seed(page, { user, entries: [e], wardrobe: [piece()], profile: { challenge: list(['worn2', 'discoverSave', 'season']) } });
  const go = async (keys, name) => {
    await page.evaluate(([k, w]) => new Promise((ok, no) => {
      const req = indexedDB.open('sensea');
      req.onsuccess = () => {
        const kv = req.result.transaction('kv', 'readwrite').objectStore('kv');
        kv.get('sensea-v2').onsuccess = (ev) => {
          const v = JSON.parse(ev.target.result);
          v.state.profile.challenge = { week: w, at: 0, keys: k, prev: [], v: Date.now() }; // newer than what the account has
          kv.put(JSON.stringify(v), 'sensea-v2').onsuccess = () => { req.result.close(); ok(); };
        };
      };
      req.onerror = no;
    }), [keys, week()]);
    await open(page, '/challenges');
    await btn(page, name).click();
  };
  await open(page, '/challenges');
  await go(['worn2', 'discoverSave', 'season'], /^2 kombini/);
  await expect(page).toHaveURL(new RegExp(`/result/${e.id}`));
  await expect(btn(page, 'Bunu giydim')).toBeVisible();
  await go(['worn2', 'discoverSave', 'season'], /^Keşfet’ten/);
  await expect(page).toHaveURL(/\/discover$/);
  await go(['worn2', 'discoverSave', 'season'], /^Başka bir mevsim/);
  const sheet = page.getByRole('dialog');
  await sheet.getByRole('radio').last().or(sheet.getByRole('button', { name: /Sonbahar/ })).first().click();
  await expect(sheet).toHaveCount(0);
  await go(['worn2', 'tryon', 'occasions2'], /^2 farklı etkinlik/);
  await expect(page.getByRole('dialog').getByText('Spor')).toBeVisible();
  await go(['worn2', 'tryon', 'occasions2'], /^Bir kombini model/);
  await expect(btn(page, 'Giydir')).toBeVisible();
  await go(['days2', 'wardrobe2', 'unworn2'], /^Hiç giymediğin/);
  await expect(btn(page, 'Parça ekle').first()).toBeVisible();
  await go(['days2', 'wardrobe2', 'unworn2'], /^Gardırobundan 2/);
  await expect.poll(async () => (await saved(page)).profile.outfitMode).toBe('wardrobe');
  await go(['days2', 'wardrobe2', 'unworn2'], /^2 farklı gün/);
  await expect(page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true })).toBeFocused();
});

test('Plus bitince yapılamayan görev değişir, başlanmış olan kalır', async ({ page }) => {
  const user = await register({ tier: 'plus' });
  const e = await entryFor(user, { mode: 'wardrobe' });
  await seed(page, { user, entries: [e], wardrobe: [piece()], profile: { challenge: list(['worn2', 'wardrobe2', 'unworn2']) } });
  await open(page, '/challenges');
  await expect(btn(page, /^Hiç giymediğin 2 parçayı giy/)).toBeVisible();
  sql('UPDATE users SET granted_tier = NULL WHERE id = ?', user.id);
  await page.reload();
  await expect(btn(page, /^Hiç giymediğin 2 parçayı giy/)).toHaveCount(0);
  await expect(btn(page, 'Gardırobundan 2 kombin oluştur. 2 üzerinden 1')).toBeVisible();
  await expect(cards(page)).toHaveCount(3);
});

test('eski sürümün rozetleri korunur, geçiş haftasında aynı görev ikinci rozet vermez', async ({ page }) => {
  const user = await register();
  const sunday = new Date(Date.parse(week()) - DAY).toISOString().slice(0, 10);
  const badges = ['2026-11-01:days3', '2026-11-01:worn3', '2026-11-01:askFriend', `${sunday}:feedback3`, `${sunday}:days3`, `${sunday}:worn3`];
  const { challenge: _c, didAt: _d, ...old } = PROFILE;
  await seed(page, { user, entries: [await entryFor(user)], version: 16, profile: { ...old, badges, challenge: undefined, didAt: undefined } });
  await open(page, '/challenges');
  await expect(cards(page)).toHaveCount(3);
  await expect(cards(page).first()).toHaveAccessibleName(/Tamamlandı$/); // done under the old list
  await expect(text(page, 'Kazandığın rozet').locator('..')).toContainText('6');
  await expect(text(page, 'Haftalık rozet', { exact: true }).locator('..')).toContainText('2');
  expect((await saved(page)).profile.badges).toEqual(expect.arrayContaining(badges));
});

for (const [device, viewport] of Object.entries({ iphone13: { width: 390, height: 844 }, 'iphone17-pro-max': { width: 440, height: 956 } }))
  for (const appearance of ['light', 'dark'])
    test(`görünüm: liste ve kutlama (${device} ${appearance})`, async ({ page }) => {
      await page.setViewportSize(viewport);
      const user = await register({ tier: 'plus' });
      const shot = async (name) => E2E_SHOTS && page.screenshot({ path: path.join(E2E_SHOTS, `${name}-${device}-${appearance}.png`) });
      const keys = ['feedback3', 'tryon', 'newColour'];
      await seed(page, { user, entries: [await entryFor(user, { feedback: { 0: 'dislike' } })], profile: { appearance, challenge: list(keys), badges: [`${week()}:tryon`] } });
      await open(page, '/challenges');
      await expect(cards(page)).toHaveCount(3);
      await shot('gorevler');
      await open(page, '/');
      await expect(btn(page, /Haftanın görevleri · 1\/3/)).toBeVisible();
      await btn(page, /Haftanın görevleri · 1\/3/).scrollIntoViewIfNeeded();
      await shot('bugun');
      await btn(page, /Haftanın görevleri · 1\/3/).click();
      const e2 = (await saved(page)).entries[0];
      await page.goto(`/result/${e2.id}`);
      await btn(page, 'Bunu giydim').click(); // black and the rest are new colours
      await page.goto('/challenges');
      await expect(text(page, 'Bu hafta 2/3')).toBeVisible();
      await page.evaluate((w) => new Promise((ok) => {
        const req = indexedDB.open('sensea');
        req.onsuccess = () => {
          const kv = req.result.transaction('kv', 'readwrite').objectStore('kv');
          kv.get('sensea-v2').onsuccess = (ev) => {
            const v = JSON.parse(ev.target.result);
            v.state.profile.badges.push(`${w}:feedback3`);
            kv.put(JSON.stringify(v), 'sensea-v2').onsuccess = () => { req.result.close(); ok(); };
          };
        };
      }), week());
      await page.reload();
      await expect(text(page, 'Bu haftanın rozeti senin.')).toBeVisible();
      await page.waitForTimeout(400);
      await shot('kutlama');
    });
