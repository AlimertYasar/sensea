// What must not go wrong when things go wrong: sessions that end, networks that stall, screens left half-way, midnight.
import { PASSWORD, api, btn, entryFor, expect, makeOutfit, open, ready, register, saved, seed, sql, test, text } from '../lib/fixtures.mjs';

const live = (u) => sql("SELECT k FROM user_data WHERE user_id = ? AND k LIKE 'e:%' AND v IS NOT NULL", u.id).map((r) => r.k);
const field = (page) => page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true });

test('oturumu kendiliğinden kapanan cihazda başkası girince önceki günlük onun hesabına geçmez', async ({ page }) => {
  const [first, second] = [await register(), await register()];
  const e = await entryFor(first);
  await seed(page, { user: first, entries: [e] });
  await open(page);
  await expect.poll(() => live(first)).toEqual([`e:${e.id}`]);
  await api('/v1/auth/logout', { token: first.token, body: {} });
  await page.reload();
  await ready(page);
  await expect(btn(page, /^(Giriş yap|Hesap oluştur)$/).first()).toBeVisible({ timeout: 20_000 });
  if (!(await text(page, 'Tekrar hoş geldin').count())) await btn(page, 'Giriş yap').click();
  await expect(text(page, 'Tekrar hoş geldin')).toBeVisible();
  await page.getByLabel('E-posta').fill(second.email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await btn(page, 'Giriş yap').click();
  await expect(field(page)).toBeVisible({ timeout: 20_000 });
  await expect.poll(async () => (await saved(page)).entries.length).toBe(0);
  await expect.poll(() => sql("SELECT k FROM user_data WHERE user_id = ? AND k = 'profile'", second.id).length).toBe(1); // it has synced
  expect(live(second)).toEqual([]);
  expect(live(first), 'the first account keeps its own').toEqual([`e:${e.id}`]);
});

test('eşitleme sürerken silinen hesabın kayıtları cihaza geri yazılmaz', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await api('/v1/sync', { token: u.token, body: { items: [{ k: `e:${e.id}`, v: e, mtime: 5 }] } });
  let sent = false;
  await page.route(/\/v1\/sync\?/, async (route) => {
    const res = await route.fetch();
    await new Promise((r) => setTimeout(r, 4000));
    sent = true;
    await route.fulfill({ response: res }).catch(() => {});
  });
  await seed(page, { user: u });
  page.on('dialog', (d) => d.accept());
  await open(page, '/settings/account');
  await btn(page, /Hesabı sil/).click();
  await expect(btn(page, /^(Giriş yap|Hesap oluştur)$/).first()).toBeVisible();
  await expect.poll(() => sent, { timeout: 10_000 }).toBe(true);
  await page.waitForTimeout(500);
  expect((await saved(page)).entries).toHaveLength(0);
});

test('gönderilemeyen değişiklik varken çıkış uyarır; vazgeçince hiçbir şey kaybolmaz', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  await page.route(/\/v1\/sync/, (r) => r.abort());
  const asked = [];
  let answer = false;
  page.on('dialog', (d) => {
    asked.push(d.message());
    return asked.length === 1 || answer ? d.accept() : d.dismiss();
  });
  await open(page, '/settings/account');
  await btn(page, /Çıkış yap/).click();
  await expect.poll(() => asked.length).toBe(2);
  expect(asked[1]).toContain('hesabına gönderilemedi');
  await expect(btn(page, /Çıkış yap/)).toBeEnabled();
  expect((await saved(page)).entries).toHaveLength(1);
  answer = true;
  await btn(page, /Çıkış yap/).click();
  await expect(btn(page, /^(Giriş yap|Hesap oluştur)$/).first()).toBeVisible({ timeout: 20_000 });
});

test('cihaz dolunca en eski kombin hesaptan silinmez', async ({ page }) => {
  test.setTimeout(90_000);
  const u = await register();
  const one = await entryFor(u);
  const entries = Array.from({ length: 300 }, (_, i) => ({ ...one, id: `eski${i}`, createdAt: Date.now() - (i + 1) * 3_600_000 }));
  await seed(page, { user: u, entries });
  await open(page);
  await expect.poll(() => live(u).length, { timeout: 30_000 }).toBe(300);
  await makeOutfit(page);
  await expect.poll(() => live(u).length, { timeout: 15_000 }).toBe(301);
  await page.waitForTimeout(3500); // a deletion would go with this round
  expect(live(u)).toContain('e:eski299');
  expect((await saved(page)).entries).toHaveLength(300);
  await page.reload();
  await ready(page);
  await page.waitForTimeout(3500);
  expect(live(u)).toHaveLength(301);
});

test('görsel hazırlanırken çıkıp dönünce ikinci kez istenmez, parça değiştirilemez', async ({ page }) => {
  const u = await register({ tier: 'premium' }); // (free has one picture a week: a second charge wouldn't show)
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  let asked = 0;
  await page.route('**/v1/render', async (route) => {
    asked++;
    await new Promise((r) => setTimeout(r, 4000));
    await route.continue();
  });
  await open(page, '/saved');
  await btn(page, new RegExp(e.rec.outfits[0].title)).first().click();
  await btn(page, /Gerçekçi görsel oluştur/).click();
  await expect(btn(page, 'Değiştir').first()).toBeDisabled();
  await btn(page, 'Geri').click();
  await btn(page, new RegExp(e.rec.outfits[0].title)).first().click();
  await expect(text(page, /hazırlanıyor|çekiliyor/i).first()).toBeVisible();
  await expect(btn(page, 'Değiştir').first()).toBeDisabled();
  await expect.poll(async () => Object.keys((await saved(page)).entries[0].renders ?? {}), { timeout: 15_000 }).toEqual(['0']);
  expect(asked).toBe(1);
  expect((await api('/v1/me', { token: u.token })).json.renders_left).toBe(29);
});

test('plandan yapılan kombin silinince düğme yeniden "oluştur" der', async ({ page }) => {
  const user = await register();
  const date = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Istanbul' }).format(new Date());
  await seed(page, { user, plans: [{ date, activity: 'work', mood: null, entryId: 'silinmis', updatedAt: Date.now() }] });
  await open(page);
  await expect(text(page, /Bugünün planı/)).toBeVisible();
  await expect(btn(page, /Kombinini gör/)).toHaveCount(0);
});

test('uygulama gece açık kalınca yarının planı bugünün planı olur', async ({ page }) => {
  const user = await register();
  const day = (n) => new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Istanbul' }).format(new Date(Date.now() + n * 86_400_000));
  await page.clock.install({ time: new Date(`${day(0)}T23:58:00+03:00`) });
  await seed(page, { user, plans: [{ date: day(1), activity: 'dinner', mood: null, entryId: null, updatedAt: Date.now() }] });
  await page.goto('/');
  for (let i = 0; i < 20; i++) await page.clock.runFor(500);
  await expect(text(page, /Yarın: /)).toBeVisible();
  await expect(text(page, /Bugünün planı/)).toHaveCount(0);
  for (let i = 0; i < 13; i++) await page.clock.runFor(10_000);
  await expect(text(page, /Bugünün planı/)).toBeVisible();
});

test('hava servisi yanıt vermezse kombin yine gelir', async ({ page, context }) => {
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: 41, longitude: 29 });
  await seed(page, { user: await register(), profile: { useWeather: true } });
  await page.route(/open-meteo\.com/, () => {}); // never answers
  await open(page);
  await makeOutfit(page);
});

test('sunucu yerine başka bir sayfa yanıt verirse bağlantı sorunu denir', async ({ page }) => {
  await seed(page, { user: await register() });
  await page.route(/\/v1\/recommend$/, (r) => r.fulfill({ status: 200, contentType: 'text/html', body: '<html>Wi-Fi girişi</html>' }));
  await open(page);
  await field(page).fill('Mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  await expect(text(page, /Sunucuya ulaşılamadı/)).toBeVisible();
});

test('kombin hazırlanırken klavye kapanır', async ({ page }) => {
  await seed(page, { user: await register() });
  await open(page);
  let asked = false;
  await page.route(/\/v1\/recommend$/, () => void (asked = true)); // still being made
  await field(page).fill('Bugün mutluyum');
  // on a phone a button leaves the text field focused, and the keyboard open; a browser's own click would move the focus
  await btn(page, 'Kombinimi oluştur').first().evaluate((el) => el.click());
  await expect.poll(() => asked).toBe(true);
  expect(await page.evaluate(() => document.activeElement?.tagName)).not.toBe('TEXTAREA');
});
