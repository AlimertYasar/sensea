// Getting to know a new user who skipped the intro: clothing section, age range, quiz offer, cut, what never to suggest; and
// the style quiz from the settings (the same steps after the intro: onboarding.spec.js).
import path from 'node:path';
import { DAY, PASSWORD, api, btn, expect, makeOutfit, mockWeather, open, ready, register, saved, seed, skipToCut, tab, test, text } from '../lib/fixtures.mjs';

const { E2E_SHOTS } = process.env;
const NEW = { tasteDone: false };
const profileOf = async (page) => (await saved(page)).profile;
const card = (page) => page.getByRole('img', { name: /^(Kombin|Outfit) \d+\/16/ }).filter({ visible: true });

/** Answers the whole quiz; `answer(pieces)` returns yes | maybe | no. */
async function takeQuiz(page, answer) {
  for (let n = 1; n <= 16; n++) {
    await expect(card(page)).toHaveAccessibleName(new RegExp(` ${n}/16: `));
    const name = await card(page).getAttribute('aria-label');
    await page.getByTestId(`quiz-${answer(name)}`).filter({ visible: true }).click();
  }
}

test('yeni hesap bütün adımlardan geçer; tercihler kaydolur, senkronlanır ve isteğe girer', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u, profile: NEW });
  const events = [];
  page.on('request', (r) => r.url().endsWith('/v1/events') && events.push(r.postDataJSON().name));
  await open(page);
  await expect(text(page, 'Kombinlerini hangi bölümden kuralım?')).toBeVisible();
  await expect(page.getByRole('radio'), 'only the two sections').toHaveCount(2);
  await expect(btn(page, 'Devam'), 'has to be chosen').toBeDisabled();
  await page.getByRole('radio', { name: 'Erkek' }).click();
  await btn(page, 'Devam').click();
  await page.getByRole('radio', { name: '45 ve üstü' }).click();
  await btn(page, 'Devam').click();
  await btn(page, 'Daha sonra').click(); // the quiz is optional
  await expect(text(page, 'Nasıl giyinmeyi seversin?')).toBeVisible();

  await page.getByRole('radio', { name: 'Üst: Bol' }).click();
  await page.getByRole('radio', { name: 'Alt: Dar' }).click();
  await btn(page, 'Devam').click();

  await expect(btn(page, 'Etek'), 'only pieces of the chosen section').toHaveCount(0);
  await btn(page, 'Şort').click();
  await btn(page, 'Şapka').click();
  await btn(page, 'Sarı').click();
  await btn(page, 'Devam').click();
  await expect(text(page, 'Hazırız')).toBeVisible();
  await btn(page, 'İlk kombinimi oluştur').click();
  await expect(tab(page, 'index')).toBeVisible();
  await expect.poll(async () => (await profileOf(page)).tasteDone).toBe(true);
  expect(await profileOf(page)).toMatchObject({ styles: ['casual'], styleWeights: null });

  // the quiz, whenever they like, from the style settings
  await open(page, '/settings/style');
  await btn(page, 'Testi çözmeye başla').click();
  await btn(page, 'Devam').click(); // the section, already marked
  // blazers and crisp shirts: classic
  await takeQuiz(page, (name) => (/Blazer|Kaban, Gömlek/.test(name) ? 'yes' : 'no'));
  await expect(text(page, 'Senin stilin')).toBeVisible();
  await expect(text(page, 'Klasik')).toBeVisible();
  const shares = (await text(page, /^%\d+$/).allInnerTexts()).map((x) => Number(x.slice(1)));
  expect(shares.reduce((a, b) => a + b, 0)).toBe(100);

  // back: the last card is open again, and the same answer leads to the same result
  await btn(page, 'Geri').click();
  await expect(card(page)).toHaveAccessibleName(/ 16\/16: /);
  await page.getByTestId('quiz-no').filter({ visible: true }).click();
  await expect(text(page, 'Senin stilin')).toBeVisible();
  await btn(page, 'Geri').click(); // a second time: the card must be there again, not already thrown away
  await expect(page.getByTestId('swipe-card').filter({ visible: true })).toBeInViewport({ ratio: 1 });
  await page.getByTestId('quiz-no').filter({ visible: true }).click();
  await expect(text(page, 'Senin stilin')).toBeVisible();

  // a correction by hand
  await btn(page, 'Düzenle').click();
  await page.getByRole('checkbox', { name: /Minimal/ }).filter({ visible: true }).click();
  await btn(page, 'Bitti').click();
  await expect(text(page, 'Minimal')).toBeVisible();
  await btn(page, 'Kaydet').click();
  await expect(btn(page, 'Testi yeniden çöz')).toBeVisible();

  const p = await profileOf(page);
  expect(p).toMatchObject({ fit: 'menswear', ageRange: '45+', fitPref: { top: 'relaxed', bottom: 'slim' }, avoidTypes: ['shorts', 'cap'], avoidColors: ['yellow'] });
  expect(p.styles[0]).toBe('classic');
  expect(p.styles).toContain('minimal');
  expect(Object.values(p.styleWeights).every((w) => w >= 0 && w <= 1)).toBe(true);
  expect(events).toEqual(expect.arrayContaining(['taste_start', 'taste_fit_done', 'taste_age_done', 'taste_quiz_done', 'taste_fitpref_done', 'taste_avoid_done', 'taste_done']));

  await expect
    .poll(async () => (await api('/v1/sync', { token: u.token })).json.items.find((i) => i.k === 'profile')?.v, { timeout: 15_000 })
    .toMatchObject({ tasteDone: true, fitPref: { top: 'relaxed', bottom: 'slim' }, styleWeights: p.styleWeights });

  await open(page);
  const asked = page.waitForRequest('**/v1/recommend');
  await page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true }).fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  expect((await asked).postDataJSON()).toMatchObject({
    age_range: '45+',
    styles: p.styles, style_weights: p.styleWeights, fit_pref: { top: 'relaxed', bottom: 'slim' }, prefs: { avoid_types: ['shorts', 'cap'], avoid_colors: ['yellow'] },
  });
  await page.waitForURL(/\/result\//, { timeout: 20_000 });
  const types = (await saved(page)).entries[0].rec.outfits.flatMap((o) => o.items.map((i) => i.type));
  expect(types).not.toContain('shorts');
  expect(types).not.toContain('cap');

  await page.goto('/');
  await ready(page);
  await expect(tab(page, 'index'), 'the steps do not come back').toBeVisible();
});

test('kartlar kaydırılır, geri alınır; hepsine "Giymem" casual verir', async ({ page }) => {
  await seed(page, { user: await register(), profile: { styles: ['minimal'], style: 'minimal' } });
  await open(page, '/settings/style');
  await btn(page, 'Testi çözmeye başla').click();
  await page.getByRole('radio', { name: 'Kadın' }).click();
  await btn(page, 'Devam').click();
  await expect(btn(page, 'Geri al')).toHaveCount(0);
  const first = await card(page).getAttribute('aria-label');
  const throwCard = async (dx) => {
    const box = await card(page).boundingBox();
    const [x, y] = [box.x + box.width / 2, box.y + box.height / 2];
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + dx, y, { steps: 8 });
    await page.mouse.up();
  };
  // let go too early: it comes back; while it is held, the card that follows is already showing underneath
  const box = await card(page).boundingBox();
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2 + 60, box.y + box.height / 2, { steps: 6 });
  await expect
    .poll(() => page.evaluate(() => [...document.querySelector('[data-testid=swipe-card]').parentElement.parentElement.querySelectorAll('[aria-hidden=true] img')].filter((i) => i.closest('[style*="opacity: 1"]')).length))
    .toBeGreaterThan(0);
  for (let i = 1; i <= 4; i++) {
    await page.waitForTimeout(60); // slows down before letting go, so it is not a flick
    await page.mouse.move(box.x + box.width / 2 + 60 - i, box.y + box.height / 2);
  }
  await page.mouse.up();
  await expect(card(page)).toHaveAccessibleName(first);
  await expect.poll(async () => Math.round((await card(page).boundingBox()).x)).toBe(Math.round(box.x));
  await throwCard(-160);
  await expect(card(page)).toHaveAccessibleName(/ 2\/16: /);
  await btn(page, 'Geri al').click();
  await expect(card(page)).toHaveAccessibleName(first);
  await throwCard(160);
  await expect(card(page)).toHaveAccessibleName(/ 2\/16: /);
  await btn(page, 'Geri al').click();
  await takeQuiz(page, () => 'no');
  await expect(text(page, '%100')).toBeVisible();
  await expect(text(page, 'Casual')).toBeVisible();
});

test('bölümü kayıttan önce seçen yeni hesap yalnız sevmediklerini görür, kalıp sorulmaz', async ({ page }) => {
  await seed(page, { user: await register(), profile: { ...NEW, fit: 'womenswear' } });
  await open(page);
  await expect(text(page, 'Bunları sana hiç önermeyelim')).toBeVisible();
  await expect(text(page, 'Nasıl giyinmeyi seversin?')).toHaveCount(0);
  await expect(page.getByLabel('Adım 1/1').filter({ visible: true })).toBeVisible();
  await expect(btn(page, 'Geri')).toHaveCount(0);
  await btn(page, 'Atla').click();
  await btn(page, 'İlk kombinimi oluştur').click();
  await expect(tab(page, 'index')).toBeVisible();
  await expect(text(page, /Stilini bul/), 'the quiz is not pushed on the main screen').toHaveCount(0);
  await page.reload();
  await ready(page);
  await expect(tab(page, 'index')).toBeVisible();
});

test('mevcut kullanıcı akışa zorlanmaz; testi ayarlardan çözer, vazgeçer, yeniden çözer', async ({ page }) => {
  await seed(page, { user: await register() }); // saved by the version before the welcome steps
  await open(page);
  await expect(tab(page, 'index')).toBeVisible();
  await open(page, '/settings/style');
  await btn(page, 'Testi çözmeye başla').click();
  // no section chosen in the older version: asked once, then straight to the quiz
  await page.getByRole('radio', { name: 'Kadın' }).click();
  await btn(page, 'Devam').click();
  await btn(page, 'Şimdi değil').click();
  await btn(page, 'Testi çözmeye başla').click();
  await btn(page, 'Devam').click(); // the section, already marked
  await takeQuiz(page, (name) => (/Kapüşonlu/.test(name) ? 'yes' : 'no'));
  await expect(text(page, 'Streetwear')).toBeVisible();
  await btn(page, 'Kaydet').click();
  await expect.poll(async () => (await profileOf(page)).styles[0]).toBe('streetwear');

  await page.getByRole('radio', { name: 'Üst: Normal' }).click();
  await expect.poll(async () => (await profileOf(page)).fitPref).toEqual({ top: 'regular', bottom: null });
  await btn(page, 'Üst: Fark etmez').click();
  await expect.poll(async () => (await profileOf(page)).fitPref).toEqual({ top: null, bottom: null });
  // a style changed by hand keeps the shares in step
  await page.getByRole('checkbox', { name: /Klasik/ }).click();
  await expect.poll(async () => (await profileOf(page)).styleWeights.classic).toBeGreaterThan(0);
  await btn(page, 'Testi yeniden çöz').click();
  await btn(page, 'Devam').click(); // the section, already marked
  await expect(card(page)).toHaveAccessibleName(/ 1\/16: /);
  await takeQuiz(page, () => 'maybe');
  await btn(page, 'Kaydet').click();
  await expect(btn(page, 'Testi yeniden çöz')).toBeVisible();
  await expect.poll(async () => (await profileOf(page)).styles).toEqual(['casual']);
});

test('yeni cihazda giriş yapan eski kullanıcı akışı görmez, yarım bırakan yeni kullanıcı görür', async ({ page, browser }) => {
  const login = async (p, u) => {
    await seed(p);
    await open(p);
    await btn(p, 'Giriş yap').click();
    await p.getByLabel('E-posta', { exact: true }).fill(u.email);
    await p.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
    await btn(p, 'Giriş yap').click();
  };
  const old = await register();
  const v = { name: 'Eda', style: 'minimal', styles: ['minimal'], fit: 'womenswear', locale: 'tr', avoidColors: [], avoidTypes: [], onboarded: true };
  await api('/v1/sync', { token: old.token, body: { items: [{ k: 'profile', v, mtime: Date.now() - DAY }] } });
  await login(page, old);
  await expect(tab(page, 'index')).toBeVisible({ timeout: 20_000 });
  await expect.poll(async () => (await profileOf(page)).tasteDone).toBe(true);
  await expect(tab(page, 'index')).toBeVisible();

  const half = await register();
  await api('/v1/sync', { token: half.token, body: { items: [{ k: 'profile', v: { ...v, tasteDone: false }, mtime: Date.now() - DAY }] } });
  const other = await browser.newPage({ locale: 'tr-TR' });
  await login(other, half);
  await expect(text(other, 'Bunları sana hiç önermeyelim')).toBeVisible({ timeout: 20_000 });
  await other.close();
});

test('dekolte ve etek boyu tercihi: tanışmada ve ayarlarda seçilir, isteğe girer, kombin ona uyar', async ({ page }) => {
  await mockWeather(page, { temp: 27 });
  await seed(page, { user: await register(), profile: NEW });
  await open(page);
  await page.getByRole('radio', { name: 'Kadın' }).click();
  await btn(page, 'Devam').click();
  await skipToCut(page);
  await page.getByRole('radio', { name: 'Dekolte ve etek boyu: Ölçülü' }).click();
  await expect(text(page, /kollu üstler/)).toBeVisible();
  await btn(page, 'Devam').click();
  await expect.poll(async () => (await profileOf(page)).coverage).toBe('covered');
  await btn(page, 'Devam').click();
  await btn(page, 'İlk kombinimi oluştur').click();

  const first = page.waitForRequest('**/v1/recommend');
  await makeOutfit(page, 'Bugün çok mutluyum');
  expect((await first).postDataJSON()).toMatchObject({ coverage: 'covered', recent: [] });
  const outfits = (await saved(page)).entries[0].rec.outfits;
  const types = outfits.flatMap((o) => o.items.map((i) => i.type));
  for (const t of ['tank', 'camisole', 'crop_tee', 'mini_skirt', 'mini_dress', 'slip_dress', 'shorts', 'denim_shorts']) expect(types).not.toContain(t);

  // the same sentence again: the last outfits go along, and the new ones are others
  const again = page.waitForRequest('**/v1/recommend');
  await btn(page, /Yeniden oluştur/).click();
  expect((await again).postDataJSON().recent.map((o) => o.pieces.length)).toEqual(outfits.map((o) => o.items.length));
  await expect.poll(async () => (await saved(page)).entries.length).toBe(2);
  const main = (o) => o.items.filter((i) => ['top', 'bottom', 'one_piece'].includes(i.slot)).map((i) => i.type).join('+');
  const now = (await saved(page)).entries.sort((a, b) => b.createdAt - a.createdAt)[0].rec.outfits.map(main);
  for (const o of outfits.filter((x) => x.items.every((i) => i.slot !== 'one_piece'))) expect(now).not.toContain(main(o));

  await open(page, '/settings/style');
  await page.getByRole('radio', { name: 'Dekolte ve etek boyu: İddialı' }).click();
  await expect.poll(async () => (await profileOf(page)).coverage).toBe('bold');
  await btn(page, 'Dekolte ve etek boyu: Duyguma göre').click();
  await expect.poll(async () => (await profileOf(page)).coverage).toBe(null);
  await page.getByRole('radio', { name: 'Erkek' }).or(page.getByRole('tab', { name: 'Erkek' })).click();
  await expect(text(page, 'Dekolte ve etek boyu'), 'only in the women’s section').toHaveCount(0);
});

test('yaş aralığı: ayarlardan seçilir ve kaldırılır; 13–17 için "İddialı" sunulmaz', async ({ page }) => {
  await seed(page, { user: await register(), profile: { fit: 'womenswear', coverage: 'bold' } });
  await open(page, '/settings/style');
  const bold = page.getByRole('radio', { name: 'Dekolte ve etek boyu: İddialı' });
  await expect(bold).toBeChecked();
  await btn(page, '13–17').click();
  await expect.poll(async () => (await profileOf(page)).ageRange).toBe('13-17');
  await expect(bold).toHaveCount(0);
  await expect(page.getByRole('radio', { name: 'Dekolte ve etek boyu: Dengeli' })).toBeChecked();
  await btn(page, '13–17').click();
  await expect.poll(async () => (await profileOf(page)).ageRange).toBe(null);
  await expect(bold).toBeChecked();
});

// ---------------------------------------------------------------- how every step looks
const SIZES = { iphone13: { width: 390, height: 844 }, 'iphone17-pro-max': { width: 440, height: 956 } };
for (const [device, viewport] of Object.entries(SIZES))
  for (const colorScheme of ['light', 'dark'])
    for (const locale of ['tr', 'en'])
      test(`görünüm: ${device} ${colorScheme} ${locale}`, async ({ browser }) => {
        const page = await browser.newPage({ viewport, colorScheme, deviceScaleFactor: E2E_SHOTS ? 2 : 1 });
        await seed(page, { user: await register(), profile: { ...NEW, locale } });
        const en = locale === 'en';
        const look = async (name) => {
          await page.waitForTimeout(450); // the pictures and the light settle
          if (E2E_SHOTS) await page.screenshot({ path: path.join(E2E_SHOTS, `taste-${name}-${device}-${colorScheme}-${locale}.png`) });
          const out = await page.evaluate(() => {
            const w = document.documentElement.clientWidth;
            return [...document.querySelectorAll('body *')]
              .filter((el) => !el.children.length && (el.innerText || '').trim() && el.checkVisibility({ opacityProperty: true, visibilityProperty: true }))
              .filter((el) => el.getBoundingClientRect().right > w + 1 || el.scrollWidth > el.clientWidth + 1)
              .map((el) => el.innerText);
          });
          expect(out, `${name}: text cut off or outside the screen`).toEqual([]);
        };
        const next = () => btn(page, en ? 'Continue' : 'Devam').click();
        await open(page);
        await page.getByRole('radio', { name: en ? 'Women' : 'Kadın' }).click();
        await look('1-section');
        await next();
        await page.getByRole('radio', { name: '25–34' }).click();
        await look('1b-age');
        await expect(page.getByRole('radio').last(), 'every range without scrolling').toBeInViewport({ ratio: 1 });
        await next();
        await look('1c-quiz-offer');
        await expect(text(page, en ? 'Optional, about 1 minute' : 'İsteğe bağlı, yaklaşık 1 dakika')).toBeInViewport({ ratio: 1 });
        await btn(page, en ? 'Later' : 'Daha sonra').click();
        await page.getByRole('radio', { name: en ? 'Top: Relaxed' : 'Üst: Bol' }).click();
        await look('2-cut');
        await next();
        await btn(page, en ? 'Skirt' : 'Etek', { exact: true }).click();
        await btn(page, en ? 'Yellow' : 'Sarı').click();
        await look('3-avoid');
        await next();
        await expect(text(page, en ? 'We’re ready' : 'Hazırız')).toBeVisible();
        await look('4-ready');
        await btn(page, en ? 'Create my first outfit' : 'İlk kombinimi oluştur').click();
        await expect(tab(page, 'index')).toBeVisible();
        await open(page, '/settings/style');
        await look('5-settings');
        await btn(page, en ? /^Neckline and skirt length: / : /^Dekolte ve etek boyu: /).scrollIntoViewIfNeeded();
        await look('5b-coverage');
        await btn(page, en ? 'Start the quiz' : 'Testi çözmeye başla').click();
        await next();
        await expect(card(page)).toBeVisible();
        await look('6-quiz');
        for (const id of ['quiz-no', 'quiz-maybe', 'quiz-yes']) await expect(page.getByTestId(id)).toBeInViewport({ ratio: 1 });
        await expect(card(page)).toBeInViewport({ ratio: 1 });
        await takeQuiz(page, (name) => (/Kaban|Blazer|Coat/.test(name) ? 'yes' : /Triko|Knit/.test(name) ? 'maybe' : 'no'));
        await expect(text(page, en ? 'Your style' : 'Senin stilin')).toBeVisible();
        await look('7-result');
        await btn(page, en ? 'Edit' : 'Düzenle').click();
        await look('8-edit');
        await page.close();
      });
