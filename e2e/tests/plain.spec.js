// Premium Plus: an outfit from the wardrobe without writing a feeling, and with own pieces only.
import path from 'node:path';
import { api, btn, expect, open, piece, register, saved, seed, sql, tab, test, text } from '../lib/fixtures.mjs';

const TOP = piece({ id: 'w-top' });
const KNIT = piece({ id: 'w-knit', type: 'knit', name: 'Lacivert kazak', color_hex: '#1F2A44', color_name: 'Lacivert', warmth: 'warm' });
const JEANS = piece({ id: 'w-jean', slot: 'bottom', type: 'jeans', name: 'Mavi kot', color_hex: '#35507A', color_name: 'Mavi', warmth: 'medium' });
const CHINOS = piece({ id: 'w-chino', slot: 'bottom', type: 'chinos', name: 'Bej chino', color_hex: '#C9B79A', color_name: 'Bej', warmth: 'medium' });
const SHORTS = piece({ id: 'w-short', slot: 'bottom', type: 'shorts', name: 'Bej şort', color_hex: '#C9B79A', color_name: 'Bej' });
const SHOES = piece({ id: 'w-shoe', slot: 'shoes', type: 'sneakers', name: 'Beyaz spor ayakkabı', warmth: 'medium' });
const DRESS = piece({ id: 'w-dress', slot: 'one_piece', type: 'dress', name: 'Siyah elbise', color_hex: '#1C1C22', color_name: 'Siyah' });
const SHOTS = process.env.E2E_SHOTS;

const plus = async (page, { ai, profile, ...data } = {}) => {
  const user = await register({ tier: 'plus', ai });
  // the real weather is off: the season of the calendar would change what fits, so each test picks one
  await seed(page, { user, profile: { outfitMode: 'wardrobe', fit: 'womenswear', ownOnly: true, ...profile }, ...data });
  return user;
};
const season = async (page, name) => {
  await btn(page, /^Mevsim|^Bugünün mevsimi|Mevsim/).first().click();
  await page.getByRole('radio', { name: new RegExp(`^${name}`) }).click();
};
const make = (page) => btn(page, 'Kombinimi oluştur').click();
const uses = (user) => sql("SELECT n FROM usage WHERE user = ? AND kind = 'recommend_day'", `u:${user.id}`)[0]?.n ?? 0;
const onResult = (page) => expect(page).toHaveURL(/\/result\//, { timeout: 20_000 });

test('duygu yalnızca Gardırop modunda isteğe bağlı', async ({ page }) => {
  await plus(page, { wardrobe: [TOP, JEANS], profile: { outfitMode: 'drawing' } });
  await open(page);
  const field = page.getByRole('textbox').filter({ visible: true });
  for (const mode of [/Parçalar|Sadece parçalar/, /Gerçekçi/]) {
    await page.getByRole('radio', { name: mode }).first().click();
    await expect(btn(page, 'Kombinimi oluştur')).toBeDisabled();
    await expect(text(page, 'Yalnızca kendi parçalarım')).toHaveCount(0);
  }
  await page.getByRole('radio', { name: /Gardırobumdan/ }).click();
  await expect(btn(page, 'Kombinimi oluştur')).toBeEnabled();
  await expect(field).toHaveAttribute('placeholder', 'İstersen nasıl hissettiğini yaz');
});

test('gardırop kur, duygu yazmadan oluştur, ayakkabısız sonucu gör, "Ekle" ile parça ekle', async ({ page }) => {
  const user = await plus(page, { wardrobe: [TOP, KNIT, JEANS, CHINOS], profile: { ownOnly: false } });
  await open(page);
  const only = page.getByRole('switch', { name: 'Yalnızca kendi parçalarım' });
  await expect(text(page, 'Eksik parçalar öneriyle tamamlanır.')).toBeVisible();
  await only.click();
  await expect(text(page, 'Kombine öneri parça eklenmez.')).toBeVisible();
  await season(page, 'İlkbahar');
  const sent = page.waitForRequest((r) => r.url().endsWith('/v1/recommend') && r.method() === 'POST');
  await make(page);
  expect((await sent).postDataJSON()).toMatchObject({ text: '', own_only: true });
  await onResult(page);

  await expect(text(page, 'Günlük kombin')).toBeVisible();
  await expect(text(page, /^Gardırobundan, /)).toBeVisible();
  await expect(text(page, 'Casual · İlkbahar')).toBeVisible();
  await expect(page.getByRole('radio', { name: '2. kombin' }).or(btn(page, '2. kombin')).or(page.getByRole('tab', { name: '2. kombin' })).first()).toBeVisible();
  for (const no of ['Uyumlu', 'Moral yükselt', 'Öneri', 'Kaynaklar', 'Keşfet’te paylaş']) await expect(text(page, no, { exact: true })).toHaveCount(0);
  await expect(page.getByLabel(/^Duygu karışımı/)).toHaveCount(0);

  // it is remembered, and stays out of the journal
  const st = await saved(page);
  expect(st.profile.ownOnly).toBe(true);
  expect(st.entries[0].rec).toMatchObject({ plain: true, own_only: true, emotions: [], gaps: [{ slot: 'shoes', why: 'none' }] });
  expect(st.entries[0].rec.outfits.flatMap((o) => o.items).every((i) => i.source === 'wardrobe')).toBe(true);
  expect(uses(user)).toBe(1);

  await btn(page, /Gardırobunda ayakkabı yok/).click();
  await expect(page).toHaveURL(/\/wardrobe\/add/);
  await expect(btn(page, /Galeriden seç/)).toBeVisible();
});

test('duygusuz kombin Kombinlerim’de ve filtrelerinde var, günlükte ve duygu filtresinde yok', async ({ page }) => {
  await plus(page, { wardrobe: [TOP, JEANS, SHOES] });
  await open(page);
  await season(page, 'İlkbahar');
  await make(page);
  await onResult(page);
  await open(page, '/saved');
  await expect(page.getByLabel(/, Gardırobundan, /).first()).toBeVisible();
  await expect(btn(page, 'Gardırobumdan').or(page.getByRole('checkbox', { name: 'Gardırobumdan' })).first()).toBeVisible();
  await expect(btn(page, 'Günlük').or(page.getByRole('checkbox', { name: 'Günlük' })).first()).toBeVisible();
  await expect(btn(page, 'Sakin').or(page.getByRole('checkbox', { name: 'Sakin' }))).toHaveCount(0);
  await tab(page, 'journal').click();
  await expect(page.getByLabel(/kayıt/)).toHaveCount(0);
  await open(page, '/report');
  await expect(text(page, /%|Sakin/)).toHaveCount(0);
});

test('alt giyim yok: hak düşmeden söylenir, "Parça ekle" ve "Eksikleri öneriyle tamamla" çalışır', async ({ page }) => {
  const user = await plus(page, { wardrobe: [TOP, SHOES] });
  await open(page);
  await season(page, 'İlkbahar');
  await make(page);
  await expect(text(page, 'Kombin için bir alt giyim gerekiyor.')).toBeVisible();
  expect(uses(user)).toBe(0);
  await btn(page, 'Parça ekle').click();
  await expect(page).toHaveURL(/\/wardrobe\/add/);
  await page.goBack();
  await make(page);
  await btn(page, 'Eksikleri öneriyle tamamla').click();
  await onResult(page);
  expect(uses(user)).toBe(1);
  const st = await saved(page);
  expect(st.profile.ownOnly, 'the switch stays as it was').toBe(true);
  expect(st.entries[0].rec.own_only).toBe(false);
});

test('şort kışa uymuyor: ayrı söylenir; mevsim değişir ya da yine de oluşur, "Yeniden oluştur" aynı ayarla çalışır', async ({ page }) => {
  const user = await plus(page, { wardrobe: [TOP, KNIT, SHORTS] });
  await open(page);
  await season(page, 'Kış');
  await make(page);
  await expect(text(page, 'Alt giyimlerin kış için ince.')).toBeVisible();
  await btn(page, 'Mevsimi değiştir').click();
  await expect(text(page, 'Kombin hangi mevsim için?')).toBeVisible();
  await page.getByRole('radio', { name: /^Kış/ }).click();
  await make(page);
  expect(uses(user)).toBe(0);
  await btn(page, 'Yine de oluştur').click();
  await onResult(page);
  const first = page.url();
  const sent = page.waitForRequest((r) => r.url().endsWith('/v1/recommend') && r.method() === 'POST');
  await btn(page, 'Yeniden oluştur').click();
  expect((await sent).postDataJSON()).toMatchObject({ text: '', own_only: true, anyway: true, season: 'winter' });
  await expect.poll(() => page.url()).not.toBe(first);
});

test('etkinliğe uymayan parça ve yalnızca elbise', async ({ page }) => {
  await plus(page, { wardrobe: [TOP, JEANS, DRESS] });
  await open(page, '/?pick=occasion');
  await page.getByRole('radio', { name: 'Spor' }).click();
  await make(page);
  await expect(text(page, 'Alt giyimlerin spor için uygun değil.')).toBeVisible();
  await btn(page, 'Etkinliği değiştir').click();
  await page.getByRole('radio', { name: 'Buluşma' }).click();
  await season(page, 'Yaz');
  await make(page);
  await onResult(page);
  await expect(text(page, 'Buluşma kombini')).toBeVisible();
});

test('değiştir: yalnızca kendi parçaların gelir, başka parça yoksa söylenir', async ({ page }) => {
  await plus(page, { wardrobe: [TOP, JEANS, CHINOS] });
  await open(page);
  await season(page, 'İlkbahar');
  await make(page);
  await onResult(page);
  const items = async () => (await saved(page)).entries[0].rec.outfits[0].items;
  const before = (await items()).find((i) => i.slot === 'bottom').wardrobe_id;
  await btn(page, 'Değiştir').nth(1).click();
  await expect.poll(async () => (await items()).find((i) => i.slot === 'bottom').wardrobe_id).not.toBe(before);
  await btn(page, 'Değiştir').first().click();
  await expect(text(page, 'Gardırobunda buraya uyan başka parça yok.')).toBeVisible();
  expect((await items()).every((i) => i.source === 'wardrobe')).toBe(true);
});

test('izin: bir kez sorulur, "Şimdi değil" ile duygusuz kombin yine oluşur; duygu yazınca izin gerekir', async ({ page }) => {
  await plus(page, { ai: false, wardrobe: [TOP, JEANS, SHOES] });
  await open(page);
  await season(page, 'İlkbahar');
  await make(page);
  await page.getByTestId('ai-later').click();
  await onResult(page);
  await expect(btn(page, 'Gerçekçi görsel oluştur')).toBeVisible();
  await expect(page.getByTestId('ai-later'), 'not asked again for a photo they did not ask for').toHaveCount(0);
  await open(page);
  await make(page);
  await onResult(page);
  await expect(page.getByTestId('ai-later')).toHaveCount(0);
  await open(page);
  await page.getByRole('textbox').filter({ visible: true }).fill('Bugün çok yorgunum');
  await make(page);
  await expect(text(page, 'Kombin oluşturmak için bu izin gerekiyor.')).toBeVisible();
});

test('sunucu: boş yazı gardıropsuz ve Plus olmadan kabul edilmez; eski uygulama aynı çalışır', async () => {
  const user = await register({ tier: 'plus' });
  const free = await register();
  const body = { style: 'casual', fit: 'unisex', locale: 'tr', occasion: 'everyday', season: 'spring' };
  const wardrobe = [TOP, JEANS].map(({ id, slot, type, name, color_hex, color_name, warmth }) => ({ id, slot, type, name, color_hex, color_name, warmth }));
  const ask = (u, more) => api('/v1/recommend', { token: u.token, body: { ...body, ...more } });
  expect((await ask(user, { text: '' })).status).toBe(422);
  expect((await ask(free, { text: '', wardrobe })).status).toBe(402);
  const old = await ask(user, { text: 'Bugün mutluyum', wardrobe });
  expect(old.json).toMatchObject({ plain: false, own_only: false });
  expect(old.json.emotions.length).toBeGreaterThan(0);
});

// ---------------------------------------------------------------- how it looks: two phones, two themes, two languages
const SIZES = { iphone13: { width: 390, height: 844 }, promax: { width: 440, height: 956 } };
for (const [device, viewport] of Object.entries(SIZES))
  for (const appearance of ['light', 'dark'])
    for (const locale of ['tr', 'en'])
      test(`görünüm: ${device} ${appearance} ${locale}`, async ({ page }) => {
        await page.setViewportSize(viewport);
        const shot = async (name) => {
          await page.waitForTimeout(500);
          expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), `${name} is not wider than the screen`).toBeLessThanOrEqual(0);
          if (SHOTS) await page.screenshot({ path: path.join(SHOTS, `plain-${name}-${device}-${appearance}-${locale}.png`) });
        };
        const en = locale === 'en';
        await plus(page, { wardrobe: [TOP, KNIT, SHORTS], profile: { appearance, locale } });
        await open(page, '/?pick=season');
        await page.getByRole('radio', { name: en ? /^Winter/ : /^Kış/ }).click();
        const row = text(page, en ? 'No suggested pieces are added.' : 'Kombine öneri parça eklenmez.');
        const create = btn(page, en ? 'Create my outfit' : 'Kombinimi oluştur');
        const [a, b] = [await row.boundingBox(), await create.boundingBox()];
        expect(a.y + a.height, 'the switch is seen without scrolling').toBeLessThanOrEqual(b.y);
        await shot('home');
        await create.click();
        await expect(page.getByTestId('closet-warning')).toBeVisible();
        await shot('warning');
        await btn(page, en ? 'Create it anyway' : 'Yine de oluştur').click();
        await onResult(page);
        await shot('result');
        await text(page, en ? 'Show pieces' : 'Parçaları göster').click();
        await text(page, en ? 'Show photo' : 'Fotoğrafı göster').evaluate((el) => el.scrollIntoView({ block: 'end' }));
        await shot('board');
        await text(page, en ? /^No shoes in your wardrobe|^No coat/ : /^Gardırobunda ayakkabı yok/).first().scrollIntoViewIfNeeded();
        await shot('result-pieces');
      });
