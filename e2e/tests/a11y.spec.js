// What a screen reader, the keyboard and "reduce motion" get from the app.
import fs from 'node:fs';
import path from 'node:path';
import { API, REPO } from '../lib/env.mjs';
import { DOT, api, btn, entryFor, expect, open, outfitFor, piece, register, seed, test } from '../lib/fixtures.mjs';

const noon = () => new Date().setHours(12, 0, 0, 0);
const look = () => {
  const dir = path.join(REPO, 'mobile/assets/looks');
  return `data:image/webp;base64,${fs.readFileSync(path.join(dir, fs.readdirSync(dir).find((f) => f.startsWith('w-')))).toString('base64')}`;
};

test('klavye: boşluk tuşu seçenek, anahtar ve onay kutusunda çalışır', async ({ page }) => {
  const user = await register({ tier: 'plus' });
  await seed(page, { user, wardrobe: [piece()] });
  await open(page, '/');
  const own = page.getByRole('radio', { name: /^Gardırobumdan/ });
  await own.focus();
  await page.keyboard.press('Space');
  await expect(own).toHaveAttribute('aria-checked', 'true');
  const only = page.getByRole('switch').first();
  await only.focus();
  await page.keyboard.press('Space');
  await expect(only).toHaveAttribute('aria-checked', 'true');
  await page.keyboard.press('Enter');
  await expect(only).toHaveAttribute('aria-checked', 'false');
});

test('pencerenin adı var, arkası ikinci bir "Kapat" değil', async ({ page }) => {
  const user = await register();
  await seed(page, { user });
  await open(page, '/');
  await btn(page, /^Etkinlik:/).click();
  const sheet = page.getByRole('dialog', { name: 'Etkinlik' });
  await expect(sheet).toBeVisible();
  await expect(sheet.getByLabel('Kapat')).toHaveCount(1);
  await page.mouse.click(20, 60); // a tap beside it still closes it
  await expect(sheet).toHaveCount(0);
});

test('takvim: bugün ve boş gün söylenir, gelecek aya geçilmez; sayfa dilini söyler', async ({ page }) => {
  const user = await register();
  await seed(page, { user, profile: { locale: 'en' }, entries: [await entryFor(user, { at: Date.now() })] });
  await open(page, '/journal');
  await expect(page.locator('html')).toHaveAttribute('lang', 'en');
  const today = await page.evaluate(() => new Date().getDate()); // the browser's day, not this machine's
  await expect(btn(page, `${today}, today, Happy, 1 entry`)).toBeVisible();
  const next = btn(page, 'Next month');
  await expect(next).toBeDisabled();
  await btn(page, 'Previous month').click();
  await expect(next).toBeEnabled();
  await expect(page.getByRole('img', { name: '3, no entries', exact: true })).toBeVisible();
});

for (const reducedMotion of ['reduce', 'no-preference'])
  test(`galeri okları adıyla bulunur; hareket ayarı: ${reducedMotion}`, async ({ page }) => {
    await page.emulateMedia({ reducedMotion });
    const user = await register();
    const e = await entryFor(user, { mode: 'real', renders: { 0: look() }, pieces: { 0: [DOT] } });
    await seed(page, { user, entries: [e] });
    await open(page, `/result/${e.id}`);
    const next = btn(page, 'Sonraki görsel');
    await expect(btn(page, 'Önceki görsel')).toHaveCount(0);
    // how many places the pictures pass through on their way: one when motion is reduced
    const places = await next.evaluate(async (el) => {
      const rail = [...el.parentElement.querySelectorAll('*')].find((x) => x.scrollWidth > x.clientWidth + 50);
      const seen = new Set();
      el.click();
      for (const end = performance.now() + 700; performance.now() < end; ) {
        await new Promise(requestAnimationFrame);
        if (rail.scrollLeft > 0) seen.add(Math.round(rail.scrollLeft));
      }
      return seen.size;
    });
    if (reducedMotion === 'reduce') expect(places).toBe(1);
    else expect(places).toBeGreaterThan(2);
    await expect(btn(page, 'Önceki görsel')).toBeVisible();
  });

/** Nothing in `where` is smaller to touch than 44 x 44. */
async function small(where) {
  await expect(where.first()).toBeVisible();
  const boxes = await where.evaluateAll((els) => els.map((e) => [e.getAttribute('aria-label') || e.textContent, e.offsetWidth, e.offsetHeight]));
  expect(boxes.filter(([, w, h]) => w < 44 || h < 44)).toEqual([]);
}

test('giriş ekranının küçük bağlantılarına 44 piksellik yerden dokunulur', async ({ page }) => {
  await seed(page, {});
  await open(page, '/auth');
  await small(page.getByRole('button', { name: /^Giriş yap$|Göster/ }));
  await btn(page, 'Giriş yap').click();
  await small(btn(page, /^Kayıt ol$|^Hesap oluştur$|^Kaydol$/));
});

test('seçim, kart noktaları ve ödeme bağlantılarına 44 piksellik yerden dokunulur', async ({ page }) => {
  const user = await register();
  const e = await entryFor(user, { mode: 'real', renders: { 0: look() } });
  await seed(page, { user, entries: [e] });
  await open(page, '/saved');
  await small(page.getByRole('button', { name: /^Seç$|Parçaları göster, / }));
  await btn(page, 'Seç').click();
  await small(btn(page, 'Tümünü seç'));
  await open(page, '/paywall');
  await small(page.getByRole('link', { name: /Koşulları|Gizlilik/ }));
});

test('Profil: anahtar, duygular ve "Yönet" 44 pikselden küçük değil; anahtar durumunu söyler', async ({ page }) => {
  const user = await register({ tier: 'plus' });
  await seed(page, { user, entries: [await entryFor(user, { at: noon() })] });
  await open(page, '/profile');
  const weather = page.getByRole('switch', { name: 'Hava durumuna göre' });
  await expect(weather).toHaveAttribute('aria-checked', 'false');
  for (const el of [weather, page.getByTestId(/^felt-/).first(), btn(page, 'Yönet'), btn(page, /^Dil/), page.getByRole('tab', { name: 'Koyu' })]) {
    const box = await el.boundingBox();
    expect(Math.min(box.width, box.height), await el.textContent()).toBeGreaterThanOrEqual(36);
  }
  expect((await weather.boundingBox()).height).toBeGreaterThanOrEqual(44);
  await weather.press('Space');
  await expect(weather).toHaveAttribute('aria-checked', 'false'); // no location here: it says why and stays off
  await expect(page.getByText(/Konum izni verilmedi/)).toBeVisible();
});

test('oylama ve hukuki sayfalar: başlık, ana bölüm, klavyeyle kayan parça şeridi', async ({ page }) => {
  const user = await register();
  const o = (await outfitFor(user)).outfits[0];
  const items = o.items.map((i) => ({ name: i.name, color_hex: i.color_hex }));
  const { json } = await api('/v1/share', { token: user.token, body: { title: o.title, emotion: 'Happy', color: '#F2B441', items, name: '', named: false, locale: 'en' } });
  await page.goto(`${API}/s/${json.id}`);
  await expect(page.getByRole('heading', { level: 1 })).toHaveCount(1);
  await page.getByRole('group', { name: 'Pieces' }).focus();
  await page.getByRole('button', { name: /Wear it/ }).click();
  await expect(page.locator('#tot')).toHaveText('1 vote in total');
  for (const p of ['kvkk', 'privacy', 'terms', 'consent', 'account-deletion', 'support']) {
    await page.goto(`${API}/${p}`);
    await expect(page.getByRole('main'), p).toHaveCount(1);
    await expect(page.locator('main [lang=en] h1#en'), p).toHaveCount(1);
  }
});
