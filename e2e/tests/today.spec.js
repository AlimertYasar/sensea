// Bugün and the result: from a sentence to an outfit, and everything one can do with it.
import { DAY, DOT, PASSWORD, PROFILE, api, btn, entryFor, expect, makeOutfit, mockWeather, open, photo, piece, ready, register, saved, seed, tab, test, text, used } from '../lib/fixtures.mjs';

const field = (page) => page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true });

test('duygu yazılır, kombin çıkar, günlüğe düşer', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page);
  await expect(btn(page, 'Kombinimi oluştur')).toBeDisabled();
  await btn(page, 'Yorgun').click();
  await btn(page, 'Kaygılı').click();
  await expect(field(page)).toHaveValue(/^Yorgun.*, .*kayg/i);
  await makeOutfit(page, 'Bugün çok mutluyum');
  await expect(page.getByRole('heading', { name: 'Mutlu' })).toBeVisible();
  await expect(text(page, 'Neden bu kombin')).toBeVisible();
  // the strip shows the colours of the pieces below it, on both sides
  const { outfits } = (await saved(page)).entries[0].rec;
  const strip = () => page.getByLabel('Kombinin renkleri').filter({ visible: true }).locator('[aria-label]').evaluateAll((all) => all.map((e) => e.getAttribute('aria-label')).sort());
  const colours = (o) => [...new Set(o.items.map((i) => i.color_name))].sort();
  expect(await strip()).toEqual(colours(outfits[0]));
  await page.getByRole('tab', { name: 'Moral yükselt' }).click();
  await expect(text(page, 'Ruh Hali Yükselt').first()).toBeVisible();
  expect(await strip()).toEqual(colours(outfits[1]));
  await btn(page, 'Geri').click();
  await expect(field(page)).toHaveValue('');
  await tab(page, 'journal').click();
  await expect(btn(page, /Mutlu, 1 kayıt/)).toBeVisible();
});

test('duygu kutusuna dokununca etrafında çizgi çıkmaz', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page);
  // the field and everything around it: borders and outlines stay as they were
  const edges = () => field(page).evaluate((el) => {
    const all = [];
    for (let e = el, i = 0; e && i < 4; e = e.parentElement, i++) {
      const c = getComputedStyle(e);
      all.push([c.borderColor, c.borderWidth, c.outlineStyle === 'none' ? 'none' : `${c.outlineStyle} ${c.outlineWidth}`, c.boxShadow]);
    }
    return all;
  });
  const before = await edges();
  await field(page).click();
  await expect(field(page)).toBeFocused();
  expect(await edges()).toEqual(before);
});

test('etkinlik ve bugünkü stil isteğe geçer', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page);
  await btn(page, /^Etkinlik/).click();
  await page.getByRole('dialog').getByText('İş / okul').click();
  await btn(page, /^Etkinlik: İş/).waitFor();
  await btn(page, /^Stil/).click();
  await page.getByRole('dialog').getByText('Klasik').click();
  await btn(page, /^Stil: Klasik/).waitFor();
  const asked = page.waitForRequest('**/v1/recommend');
  await makeOutfit(page);
  expect((await asked).postDataJSON()).toMatchObject({ occasion: 'work', style: 'classic' });
  // "make again" asks for the same thing
  const again = page.waitForRequest('**/v1/recommend');
  await btn(page, /Yeniden oluştur/).click();
  expect((await again).postDataJSON()).toMatchObject({ occasion: 'work', style: 'classic', text: 'Bugün çok mutluyum' });
  await expect.poll(async () => (await saved(page)).entries.length).toBe(2);
});

for (const [fit, count] of [['womenswear', 17], ['menswear', 14]]) {
  test(`stil seçiminde her stil bir model fotoğrafıyla görünür (${fit})`, async ({ page }) => {
    const u = await register();
    await seed(page, { user: u, profile: { fit, styles: ['casual', 'minimal'] } });
    await open(page);
    await btn(page, /^Stil/).click();
    const cards = page.getByRole('dialog').getByRole('radio');
    await expect(cards).toHaveCount(count + 1);
    // "Benim stilim" has a photo for each of its styles, every other card has one
    await expect(cards.first().locator('img')).toHaveCount(2);
    for (let i = 1; i <= count; i++) await expect(cards.nth(i).locator('img')).toHaveCount(1);
  });
}

test('yeniden oluştur gardırop modunu korur', async ({ page }) => {
  const u = await register({ tier: 'plus' });
  const e = await entryFor(u, { mode: 'wardrobe' });
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, /Yeniden oluştur/).click();
  await expect.poll(async () => (await saved(page)).entries.length).toBe(2);
  expect((await saved(page)).entries[0].mode).toBe('wardrobe');
});

test('kalp kaydeder, giydim ve önerme işaretlenir, silinince geri gelmez', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  const now = async () => (await saved(page)).entries[0];
  await btn(page, 'Kaydet').click();
  await expect(btn(page, 'Kaydedildi')).toBeVisible();
  await expect.poll(now).toMatchObject({ favorite: 0, feedback: { 0: 'like' } });
  await btn(page, 'Bunu giydim').click();
  await expect.poll(async () => (await now()).worn).toBe(0);
  await btn(page, 'Daha fazla').click();
  await btn(page, 'Bunu bana önerme').click();
  await expect.poll(now).toMatchObject({ favorite: null, feedback: { 0: 'dislike' } });
  await expect(btn(page, 'Kaydet')).toBeVisible();

  page.on('dialog', (d) => d.accept());
  await btn(page, /Bu girişi sil/).click();
  await expect.poll(async () => (await saved(page)).entries.length).toBe(0);
  await expect.poll(async () => (await api('/v1/sync', { token: u.token })).json.items.find((i) => i.k === `e:${e.id}`)?.v).toBeNull();
  await open(page);
  await page.waitForTimeout(1500); // a sync round
  expect((await saved(page)).entries).toHaveLength(0);
});

test('parça değiştirilir; açıklama ve eski oylama bağlantısı da yenilenir', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  e.shares = { 0: 'eski-baglanti' };
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, 'Değiştir').first().click();
  await expect.poll(async () => JSON.stringify((await saved(page)).entries[0].rec.outfits[0].items)).not.toBe(JSON.stringify(e.rec.outfits[0].items));
  await expect(btn(page, 'Arkadaşlarına sor'), 'friends must vote on the new outfit').toBeVisible();
  expect((await saved(page)).entries[0].shares?.[0]).toBeUndefined();
});

test('açıklama bildirilir', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, /Açıklamayı bildir/).click();
  await page.getByText('Yanlış ya da anlamsız açıklama').click();
  await page.getByLabel(/^Not/).fill('Renkler tutmuyor');
  await btn(page, 'Gönder').click();
  await expect(text(page, /bildirimin bize ulaştı/)).toBeVisible();
});

test('zor bir gün: destek kartı çıkar', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page);
  await makeOutfit(page, 'Yaşamak istemiyorum');
  await expect(text(page, 'Yalnız değilsin')).toBeVisible();
  await expect(btn(page, /112’yi ara/)).toBeVisible();
});

test('günlük hak bitince açıklama ve Premium yolu', async ({ page }) => {
  const u = await register();
  used(u, 'recommend_day', 3);
  await seed(page, { user: u });
  await open(page);
  await field(page).fill('Mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  await expect(text(page, /Bugünkü ücretsiz kombin hakkın doldu/)).toBeVisible();
  await expect(field(page), 'the sentence stays').toHaveValue('Mutluyum');
  await btn(page, /Premium’a geç/).click();
  await expect(text(page, 'Sensea Premium')).toBeVisible();
});

test('internet yokken hata açıklanır, yazılan kaybolmaz', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page);
  await page.route('**/v1/recommend', (r) => r.abort());
  await field(page).fill('Mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  await expect(text(page, /Sunucuya ulaşılamadı/)).toBeVisible();
  await expect(field(page)).toHaveValue('Mutluyum');
  await page.unroute('**/v1/recommend');
  await btn(page, 'Kombinimi oluştur').click();
  await page.waitForURL(/\/result\//);
});

test.describe('hava', () => {
  test('izin verilince soğukta mont sorulur ve kombine eklenir', async ({ page, context }) => {
    await context.grantPermissions(['geolocation']);
    await context.setGeolocation({ latitude: 41, longitude: 29 });
    await mockWeather(context, { temp: 3 });
    const u = await register();
    await seed(page, { user: u, profile: { useWeather: true, outerwear: null } });
    await open(page);
    await expect(page.getByLabel(/^Hava: 3°/)).toBeVisible();
    await expect(text(page, /mont ya da ceket ekleyelim mi/)).toBeVisible();
    await btn(page, 'Evet').click();
    const asked = page.waitForRequest('**/v1/recommend');
    await makeOutfit(page);
    expect((await asked).postDataJSON()).toMatchObject({ weather: { temp_c: 3 }, prefs: { outerwear: true } });
    const { entries } = await saved(page);
    expect(entries[0].rec.outfits[0].items.map((i) => i.slot)).toContain('outer');
  });

  test('izin verilmezse kombin havasız üretilir', async ({ page }) => {
    const u = await register();
    await seed(page, { user: u, profile: { useWeather: true, locationAsked: false } });
    await open(page);
    const asked = page.waitForRequest('**/v1/recommend');
    await makeOutfit(page);
    const sent = (await asked).postDataJSON();
    expect(sent.weather ?? null).toBeNull();
    expect(sent.season, 'the calendar says the season instead').toMatch(/^(winter|spring|summer|autumn)$/);
    expect((await saved(page)).profile).toMatchObject({ useWeather: false, locationAsked: true });
  });
});

test('mevsim havaya göre seçili gelir, başka mevsim seçilebilir', async ({ page, context }) => {
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: 41, longitude: 29 });
  await mockWeather(context, { temp: 3 });
  const u = await register();
  await seed(page, { user: u, profile: { useWeather: true, outerwear: true } });
  await open(page);
  await btn(page, 'Mevsim (otomatik): Kış').click();
  await expect(page.getByRole('radio', { name: 'Kış, Bugüne uygun' })).toBeChecked();
  await page.getByRole('radio', { name: 'İlkbahar' }).click();
  await btn(page, 'Mevsim: İlkbahar').waitFor();
  const asked = page.waitForRequest('**/v1/recommend');
  await makeOutfit(page);
  const sent = (await asked).postDataJSON();
  expect(sent.season).toBe('spring');
  expect(sent.weather ?? null, 'the cold outside is left out').toBeNull();
  const { entries } = await saved(page);
  expect(entries[0].season).toBe('spring');
  expect(entries[0].weather ?? null).toBeNull();
  // "make again" and a swap keep the season
  const again = page.waitForRequest('**/v1/recommend');
  await btn(page, /Yeniden oluştur/).click();
  expect((await again).postDataJSON().season).toBe('spring');
  await page.waitForURL((url) => url.pathname.startsWith('/result/') && !url.pathname.endsWith(entries[0].id));
  // back to what suits today
  await btn(page, 'Geri').click();
  await btn(page, 'Mevsim: İlkbahar').click();
  await page.getByRole('radio', { name: 'Kış, Bugüne uygun' }).click();
  await btn(page, 'Mevsim (otomatik): Kış').waitFor();
});

test('akşam sorusu cevaplanır', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  await open(page, '/?ask=1');
  await expect(text(page, 'Bugünkü kombin nasıldı?')).toBeVisible();
  await btn(page, /Çok iyiydi/).click();
  await expect(text(page, 'Teşekkürler, not ettik.')).toBeVisible();
  await expect.poll(async () => (await saved(page)).entries[0]).toMatchObject({ worn: 0, asked: true, feedback: { 0: 'like' } });
});

test('olmayan sayfa ve olmayan kombin çıkmaz sokak değildir', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page, '/boyle-bir-sayfa-yok');
  await btn(page, 'Ana sayfaya dön').click();
  await expect(field(page)).toBeVisible();
  await open(page, '/result/yok');
  await btn(page, 'Kapat').click();
  await expect(field(page)).toBeVisible();
});

test.describe('gerçekçi görsel', () => {
  test('ücretsiz haftada 1; bitince 3 gün deneme teklifi, bir kez', async ({ page }) => {
    const u = await register();
    const e = await entryFor(u);
    await seed(page, { user: u, entries: [e] });
    await open(page, `/result/${e.id}`);
    await btn(page, /Gerçekçi görsel oluştur/).click();
    await expect.poll(async () => Object.keys((await saved(page)).entries[0].renders ?? {})).toEqual(['0']);
    await page.getByRole('tab', { name: 'Moral yükselt' }).click();
    await btn(page, /Gerçekçi görsel oluştur/).click();
    await expect(text(page, 'Bu haftaki ücretsiz görselin bitti.')).toBeVisible();
    await expect(btn(page, '3 gün ücretsiz başla')).toBeVisible();
    await expect(text(page, /ödeme yöntemi ister. 3 gün ücret alınmaz, sonra .*otomatik yenilenir/)).toBeVisible();
    await btn(page, 'Kapat').click();
    await btn(page, /Gerçekçi görsel oluştur/).click();
    await expect(text(page, 'Sensea Premium'), 'the offer comes once a week').toBeVisible();
  });

  test('Gerçekçi modunda ilk kombin kendiliğinden çekilir, ikincisi çekilmez', async ({ page }) => {
    const u = await register({ tier: 'premium' });
    await seed(page, { user: u });
    await open(page);
    await page.getByRole('radio', { name: /Gerçekçi/ }).click();
    await makeOutfit(page);
    await expect(text(page, /Bu ay 29 görsel hakkın kaldı/)).toBeVisible({ timeout: 20_000 });
    await btn(page, 'Parçaları göster').click();
    await btn(page, 'Fotoğrafı göster').click();
    await page.getByRole('tab', { name: 'Moral yükselt' }).click();
    await expect(btn(page, /Gerçekçi görsel oluştur/)).toBeVisible();
    expect(Object.keys((await saved(page)).entries[0].renders)).toEqual(['0']);
    await page.reload();
    await ready(page);
    await expect(btn(page, 'Parçaları göster'), 'the photo is still there, no new one is made').toBeVisible();
    expect((await api('/v1/me', { token: u.token })).json.renders_left).toBe(29);
  });

  test('gardırop parçasında model, ekranda görünen temiz fotoğraftan çizilir', async ({ page }) => {
    const u = await register({ tier: 'plus' });
    const e = await entryFor(u, { mode: 'wardrobe' });
    const own = piece({ photoUri: await photo(page), cutoutUri: DOT });
    e.rec.outfits[0].items[0] = { ...e.rec.outfits[0].items[0], wardrobe_id: own.id, source: 'wardrobe' };
    await seed(page, { user: u, entries: [e], wardrobe: [own] });
    await open(page, `/result/${e.id}`);
    const asked = page.waitForRequest('**/v1/render');
    await btn(page, /Gerçekçi görsel oluştur/).click();
    const { refs } = (await asked).postDataJSON();
    expect(refs.map((r) => r.wardrobe_id)).toEqual([own.id]);
    expect(refs[0].image_b64.replace(/^data:.*,/, ''), 'a PNG, so the cutout, not the photo').toMatch(/^iVBOR/);
    await expect.poll(async () => (await saved(page)).entries[0].pieces?.[0]?.map(Boolean)).toEqual(e.rec.outfits[0].items.map((_, i) => i > 0));
  });

  test('görsel çıkmazsa neden söylenir, kombin parçalarıyla kalır ve yeniden denenir', async ({ page }) => {
    const u = await register();
    const e = await entryFor(u);
    await seed(page, { user: u, entries: [e] });
    await open(page, `/result/${e.id}`);
    let answer = { status: 503, json: { detail: 'FREE_RENDERS_PAUSED' } };
    await page.route('**/v1/render', (r) => r.fulfill(answer));
    await btn(page, /Gerçekçi görsel oluştur/).click();
    await expect(text(page, /Bugünkü ücretsiz görseller doldu/)).toBeVisible();
    answer = { status: 502, json: { detail: 'RENDER_FAILED' } };
    await btn(page, /Gerçekçi görsel oluştur/).click();
    await expect(text(page, /Bugünkü ücretsiz görseller doldu/)).toHaveCount(0);
    await expect(text(page, /Tekrar dene\./)).toBeVisible();
    await expect(btn(page, 'Değiştir').first()).toBeEnabled();
    await page.unroute('**/v1/render');
    await btn(page, /Gerçekçi görsel oluştur/).click();
    await expect.poll(async () => Object.keys((await saved(page)).entries[0].renders ?? {})).toEqual(['0']);
  });

  test('bağlantı kopunca hazır görsel kaybolmaz ve ikinci hak gitmez', async ({ page }) => {
    const u = await register({ tier: 'premium' });
    const e = await entryFor(u);
    await seed(page, { user: u, entries: [e] });
    await open(page, `/result/${e.id}`);
    let asked = 0;
    await page.route('**/v1/render', async (r) => {
      asked += 1;
      if (asked > 1) return r.continue();
      await r.fetch(); // the server draws it, and the phone never hears about it
      return r.abort('connectionreset');
    });
    await btn(page, /Gerçekçi görsel oluştur/).click();
    await expect.poll(async () => Object.keys((await saved(page)).entries[0].renders ?? {})).toEqual(['0']);
    expect(asked).toBe(2);
    expect((await api('/v1/me', { token: u.token })).json.renders_left).toBe(29);
  });
});

test('kısa süreli istek sınırı kaç dakika bekleneceğini söyler', async ({ page }) => {
  await seed(page, { user: await register() });
  await page.route(/\/v1\/recommend$/, (route) => route.fulfill({ status: 429, json: { detail: 'RATE_LIMITED' } }));
  await open(page);
  await page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true }).fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  await expect(text(page, 'Kısa sürede çok fazla istek gönderdin. 10 dakika sonra tekrar dene.')).toBeVisible();
});

// The light once kept drawing under every other tab, which made phones hot.
test.describe('the light', () => {
  test.use({ contextOptions: { reducedMotion: 'no-preference' } });

  test('moves on the open screen and rests under the others', async ({ page }) => {
    const user = await register();
    await page.addInitScript(() => {
      window.__strokes = 0;
      const stroke = CanvasRenderingContext2D.prototype.stroke;
      CanvasRenderingContext2D.prototype.stroke = function (...a) {
        window.__strokes++;
        return stroke.apply(this, a);
      };
    });
    await seed(page, { user, entries: [await entryFor(user)] });
    await open(page);
    const drawn = async () => {
      const before = await page.evaluate(() => window.__strokes);
      await page.waitForTimeout(1000);
      return (await page.evaluate(() => window.__strokes)) - before;
    };
    await expect.poll(drawn).toBeGreaterThan(0);
    await tab(page, 'journal').click(); // has a light of its own
    await expect.poll(drawn).toBeGreaterThan(0);
    await tab(page, 'profile').click(); // so has this one: one thread of 4 strokes, 30 times a second, and nothing from the others
    await expect.poll(drawn).toBeGreaterThan(0);
    expect(await drawn()).toBeLessThanOrEqual(4 * 33);
    await page.getByText(/^Sensea \d/).scrollIntoViewIfNeeded(); // out of sight
    await expect.poll(drawn).toBe(0);
    await tab(page, 'saved').click();
    await expect.poll(drawn).toBe(0);
    await tab(page, 'index').click();
    await expect.poll(drawn).toBeGreaterThan(0);
  });
});

/** The model photos on the open sheet: "w-…" women, "m-…" men. */
const models = (page) =>
  page.getByRole('dialog').locator('img').evaluateAll((all) => all.map((i) => /\/([wm])-[^/]*$/.exec(i.src)?.[1] ?? i.src));

test('giriş yapınca stil penceresi hesabın bölümünün modellerini gösterir', async ({ page }) => {
  const u = await register();
  const profile = { ...PROFILE, fit: 'womenswear', styles: ['minimal', 'classic', 'streetwear'], style: 'minimal', tasteDone: true };
  await api('/v1/sync', { token: u.token, body: { items: [{ k: 'profile', v: profile, mtime: Date.now() - DAY }] } });
  // the account's profile takes a while to arrive
  await page.route(/\/v1\/sync/, async (route) => {
    await new Promise((r) => setTimeout(r, 3000));
    await route.continue();
  });
  await seed(page, { profile: { name: '' } });
  await open(page, '/auth');
  await btn(page, 'Giriş yap').first().click();
  await page.getByLabel('E-posta', { exact: true }).fill(u.email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await btn(page, 'Giriş yap').last().click();
  await btn(page, /^Stil/).click({ timeout: 20_000 });
  await expect(page.getByRole('dialog').locator('img').first()).toBeVisible();
  expect(new Set(await models(page))).toEqual(new Set(['w']));
  expect((await saved(page)).profile.fit).toBe('womenswear');
});

test('bölüm Kadın olunca erkek stilleri ve modelleri kalmaz', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u, profile: { fit: 'menswear', style: 'starboy', styles: ['starboy', 'clean'] } });
  await open(page, '/settings/style');
  await page.getByRole('tab', { name: 'Kadın' }).or(page.getByRole('radio', { name: 'Kadın' })).click();
  await expect.poll(async () => (await saved(page)).profile.styles).toEqual(['clean']);
  await page.goto('/');
  await ready(page);
  await btn(page, /^Stil/).click();
  await expect(page.getByRole('dialog').getByRole('radio')).toHaveCount(18);
  expect(new Set(await models(page))).toEqual(new Set(['w']));
});

test('yaş ana ekranda sorulmaz; Hesap ekranında "Belirtilmedi" durur ve istenirse seçilir', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u, entries: [await entryFor(u)] });
  await open(page);
  await expect(btn(page, 'Kombinimi oluştur')).toBeVisible();
  await expect(text(page, /yaş aralığı/i)).toHaveCount(0);
  await open(page, '/settings/account');
  const row = btn(page, /Yaş aralığı/);
  const kept = async () => (await api('/v1/sync', { token: u.token })).json.items.find((i) => i.k === 'profile')?.v.age;
  await expect(row).toContainText('Belirtilmedi');
  await row.click();
  await btn(page, '25–34').click();
  await expect(row).toContainText('25–34');
  await expect.poll(kept, { timeout: 15_000 }).toBe('25-34');
  await open(page);
  const sent = page.waitForRequest((r) => r.url().endsWith('/v1/recommend') && r.method() === 'POST');
  await makeOutfit(page);
  expect((await sent).postData(), 'never part of a request for an outfit').not.toContain('25-34');
  await open(page, '/settings/account');
  await row.click();
  await btn(page, 'Belirtilmedi').last().click();
  await expect(row).toContainText('Belirtilmedi');
  await expect.poll(kept, { timeout: 15_000 }).toBe(null);
});

test('eski sürümün başka amaçla sorduğu yaş hesaptan silinir, profile taşınmaz', async ({ page }) => {
  const u = await register();
  const { age: _, ...old } = PROFILE;
  await api('/v1/sync', { token: u.token, body: { items: [{ k: 'profile', v: { ...old, ageRange: '25-34' }, mtime: Date.now() - 1000 }] } });
  await seed(page, { user: u, profile: { age: undefined, ageRange: '25-34' }, version: 19 });
  await open(page, '/settings/account');
  await expect(btn(page, /Yaş aralığı/)).toContainText('Belirtilmedi');
  await expect.poll(async () => JSON.stringify((await api('/v1/sync', { token: u.token })).json.items.find((i) => i.k === 'profile')?.v), { timeout: 15_000 }).not.toContain('ageRange');
  expect(JSON.stringify((await saved(page)).profile)).not.toContain('25-34');
});
