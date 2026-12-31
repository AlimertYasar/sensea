// Every screen on iPhone 13 and iPhone 17 Pro Max, light and dark, Turkish and English: no text sticks out
// sideways, no errors in the console. Set E2E_SHOTS=<folder> to keep a picture of every screen.
import path from 'node:path';
import { api, btn, entryFor, expect, open, piece, register, seed, sql, test, text } from '../lib/fixtures.mjs';

const SIZES = { iphone13: { width: 390, height: 844 }, 'iphone17-pro-max': { width: 440, height: 956 } };
const { E2E_SHOTS } = process.env;

/** Visible elements that reach past the side of the screen without being inside something that scrolls sideways. */
const sticksOut = (page) =>
  page.evaluate(() => {
    const w = document.documentElement.clientWidth;
    const out = [];
    if (document.documentElement.scrollWidth > w + 1) out.push(`page is ${document.documentElement.scrollWidth}px wide`);
    for (const el of document.querySelectorAll('body *')) {
      if (!(el.innerText || '').trim() || el.children.length) continue;
      if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
      const r = el.getBoundingClientRect();
      if (!r.width || (r.left >= -1 && r.right <= w + 1)) continue;
      let p = el.parentElement;
      while (p && !/auto|scroll/.test(getComputedStyle(p).overflowX)) p = p.parentElement;
      if (!p) out.push(`"${el.innerText.slice(0, 40)}" ${Math.round(r.left)}..${Math.round(r.right)}`);
    }
    return out;
  });

for (const [device, viewport] of Object.entries(SIZES))
  for (const colorScheme of ['light', 'dark'])
    test.describe(`${device} ${colorScheme}`, () => {
      test.use({ viewport, colorScheme });

      const visit = async (page, name, url, locale) => {
        await open(page, url);
        await page.waitForTimeout(350); // pictures and the light settle
        if (E2E_SHOTS) await page.screenshot({ path: path.join(E2E_SHOTS, `${name}-${device}-${colorScheme}-${locale}.png`) });
        expect(await sticksOut(page), `${name} (${locale})`).toEqual([]);
      };

      for (const locale of ['tr', 'en']) {
        test(`girişten önce (${locale})`, async ({ page, browser }) => {
          await seed(page, { profile: { onboarded: false, trialDone: false, locale } });
          await visit(page, 'intro', '/', locale);
          const en = locale === 'en';
          const shot = async (name) => {
            await page.waitForTimeout(500);
            if (E2E_SHOTS) await page.screenshot({ path: path.join(E2E_SHOTS, `${name}-${device}-${colorScheme}-${locale}.png`) });
            expect(await sticksOut(page), `${name} (${locale})`).toEqual([]);
          };
          // the other steps are the ones of a new account (taste.spec.js)
          await btn(page, en ? 'Skip' : 'Geç', { exact: true }).click();
          await page.getByRole('radio', { name: en ? 'Men' : 'Erkek', exact: true }).click();
          await shot('setup-section');
          await btn(page, en ? 'Continue' : 'Devam').click();
          await shot('setup-quiz-offer');
          await btn(page, en ? 'Later' : 'Daha sonra').click();
          await btn(page, en ? 'Skip' : 'Atla').click();
          await shot('setup-day');
          await expect(btn(page, en ? 'Read the privacy notice' : 'Gizlilik bilgilendirmesini oku').or(page.getByRole('link', { name: en ? 'Read the privacy notice' : 'Gizlilik bilgilendirmesini oku' }))).toBeInViewport();
          for (const [name, profile] of [['trial', { trialDone: false }], ['auth', {}]]) {
            const p = await browser.newPage({ viewport, colorScheme });
            await seed(p, { profile: { ...profile, locale } });
            await visit(p, name, '/', locale);
            await p.close();
          }
        });

        test(`ana ekranlar (${locale})`, async ({ page }) => {
          test.setTimeout(120_000);
          const user = await register({ tier: 'plus' });
          const e = await entryFor(user, { feedback: { 0: 'like' }, favorite: 0, text: 'Yorgunum ama akşam için heyecanlıyım' });
          const wardrobe = [piece(), piece({ slot: 'bottom', type: 'jeans', name: 'Koyu mavi yüksek bel bol paça kot pantolon', color_hex: '#35507A' }), piece({ slot: 'shoes', type: 'boots', name: 'Siyah bot', color_hex: '#1C1C1E' })];
          await seed(page, { user, entries: [e, await entryFor(user, { daysAgo: 1 })], wardrobe, profile: { locale } });
          const screens = {
            today: '/', plan: '/?plan=1', result: `/result/${e.id}`, journal: '/journal', saved: '/saved', wardrobe: '/wardrobe', tryon: '/wardrobe?tab=try',
            add: '/wardrobe/add', piece: `/wardrobe/add?id=${wardrobe[1].id}`, profile: '/profile', capsule: '/capsule', challenges: '/challenges', report: '/report',
            paywall: '/paywall', privacy: '/privacy', account: '/settings/account', style: '/settings/style', avoid: '/settings/avoid',
            invite: '/settings/invite', reminders: '/settings/reminders', help: '/settings/help', discover: '/discover', shares: '/discover/mine', notfound: '/yok',
          };
          for (const [name, url] of Object.entries(screens)) await visit(page, name, url, locale);
        });

        test(`izin ekranları (${locale})`, async ({ page, browser }) => {
          test.setTimeout(60_000);
          const account = async (over) => {
            const u = await register({ ai: false });
            if (over === 'off') await api('/v1/account/consent', { token: u.token, body: { ai: false } });
            u.account = (await api('/v1/account', { token: u.token })).json;
            return u;
          };
          await seed(page, { profile: { locale } });
          await visit(page, 'signup', '/auth?mode=signup', locale);
          for (const box of ['box-terms', 'box-notice']) expect((await page.getByTestId(box).boundingBox()).height).toBeGreaterThanOrEqual(44);
          await page.getByTestId('box-notice').scrollIntoViewIfNeeded();
          if (E2E_SHOTS) await page.screenshot({ path: path.join(E2E_SHOTS, `signup-boxes-${device}-${colorScheme}-${locale}.png`) });
          await visit(page, 'permission', '/permission', locale);
          for (const id of ['ai-allow', 'ai-later']) await expect(page.getByTestId(id)).toBeInViewport({ ratio: 1 });
          const paid = await register({ tier: 'premium', ai: false });
          await api('/v1/account/consent', { token: paid.token, body: { ai: false } });
          paid.account = (await api('/v1/account', { token: paid.token })).json;
          const c2 = await browser.newContext({ viewport, colorScheme });
          const q = await c2.newPage();
          const en = locale === 'en';
          const shot = async (name) => {
            await q.waitForTimeout(400);
            if (E2E_SHOTS) await q.screenshot({ path: path.join(E2E_SHOTS, `${name}-${device}-${colorScheme}-${locale}.png`) });
            expect(await sticksOut(q), `${name} (${locale})`).toEqual([]);
          };
          await seed(q, { user: paid, entries: [await entryFor(paid)], profile: { locale } });
          await visit(q, 'account-age', '/settings/account', locale);
          await btn(q, en ? /Age range/ : /Yaş aralığı/).click();
          await shot('age-sheet');
          await visit(q, 'permission-again', '/permission?why=outfit', locale);
          await visit(q, 'permission-why', '/permission?why=render', locale);
          await visit(q, 'paywall-ai', '/paywall', locale);
          await visit(q, 'privacy-paid', '/privacy', locale);
          await btn(q, en ? 'Download my data' : 'Verilerimi indir').click();
          await shot('export');
          await expect(q.getByTestId('data-go')).toBeInViewport({ ratio: 1 });
          // an account opened with Apple has no password yet: it signs in once more to set one
          sql("UPDATE users SET pw='', providers='apple' WHERE id=?", paid.id);
          paid.account = (await api('/v1/account', { token: paid.token })).json;
          await seed(q, { user: paid, profile: { locale } });
          await open(q, '/settings/account');
          await btn(q, en ? 'Set a password' : 'Şifre belirle').click();
          await q.getByLabel(en ? 'New password' : 'Yeni şifre').fill('yeni-sifre-22');
          await expect(btn(q, en ? 'Continue with Apple' : 'Apple ile devam et')).toBeInViewport({ ratio: 1 });
          await shot('set-password');
          await c2.close();
          // how it really comes up: over Bugün, on the first press
          const c3 = await browser.newContext({ viewport, colorScheme });
          const f = await c3.newPage();
          await seed(f, { user: await register({ ai: false }), profile: { locale } });
          await open(f);
          await f.getByRole('textbox').filter({ visible: true }).fill(en ? 'Tired but calm today' : 'Bugün yorgunum ama sakinim');
          await btn(f, en ? 'Create my outfit' : 'Kombinimi oluştur').click();
          await expect(f.getByTestId('ai-later')).toBeInViewport({ ratio: 1 });
          await f.waitForTimeout(400);
          if (E2E_SHOTS) await f.screenshot({ path: path.join(E2E_SHOTS, `permission-first-${device}-${colorScheme}-${locale}.png`) });
          await c3.close();
          for (const [name, url, over] of [['privacy-off', '/privacy', 'off']]) {
            const context = await browser.newContext({ viewport, colorScheme });
            const p = await context.newPage();
            await seed(p, { user: await account(over), profile: { locale } });
            await visit(p, name, url, locale);
            await context.close();
          }
        });

        // only a free account gets the offer; a paid one sees the normal plans
        test(`deneme teklifi (${locale})`, async ({ page }) => {
          await seed(page, { user: await register(), profile: { locale } });
          await visit(page, 'offer', '/paywall?offer=trial', locale);
          await expect(text(page, locale === 'tr' ? /10 gerçekçi/ : /10 realistic/).first()).toBeVisible();
        });
      }
    });

// 44 px is the aim (CLAUDE.md); the small pills ("Değiştir") are 36 on purpose
test('dokunma alanları en az 36 piksel', async ({ page }) => {
  const user = await register({ tier: 'plus' });
  const e = await entryFor(user);
  await seed(page, { user, entries: [e] });
  for (const url of ['/', `/result/${e.id}`, '/saved', '/profile']) {
    await open(page, url);
    const small = await btn(page, /.*/).evaluateAll((all) =>
      all.map((b) => ({ name: b.getAttribute('aria-label') || b.innerText, h: b.getBoundingClientRect().height })).filter((b) => b.h && b.h < 36).map((b) => `${b.name}: ${b.h}`),
    );
    expect(small, url).toEqual([]);
  }
});

// the owner's phone, 2026-12-24: the summary faded into the page, the outfit was below the first screen, and Ö lost its dots
for (const [device, viewport] of Object.entries(SIZES))
  test(`sonuç: özet koyu zeminde, parçalar ilk ekranda, başlıklar kesilmiyor (${device})`, async ({ page }) => {
    await page.setViewportSize(viewport);
    const user = await register();
    const e = await entryFor(user);
    e.rec.mood_summary = 'Kendinden emin olduğun belli; bu özgüven bugün işinde de seninle olsun, akşam da böyle sürsün.';
    await seed(page, { user, entries: [e] });
    await open(page, `/result/${e.id}`);
    const summary = await page.getByText(e.rec.mood_summary).filter({ visible: true }).boundingBox();
    const night = await page.locator('canvas').filter({ visible: true }).first().boundingBox();
    expect(summary.y + summary.height).toBeLessThanOrEqual(night.y + night.height - 56);
    const title = await page.getByText(e.rec.outfits[0].title).filter({ visible: true }).first().boundingBox();
    expect(title.y + title.height).toBeLessThan(viewport.height * 0.6);
    for (const url of [`/result/${e.id}`, '/journal', '/saved', '/settings/help']) {
      await open(page, url);
      const tight = await page.getByRole('heading').filter({ visible: true }).evaluateAll((all) =>
        all.map((h) => [h.innerText, parseFloat(getComputedStyle(h).lineHeight) / parseFloat(getComputedStyle(h).fontSize)]).filter(([, ratio]) => ratio < 1.22),
      );
      expect(tight, url).toEqual([]);
    }
  });

// the feeling's name stands large on one line: every one of them must fit
for (const [device, viewport] of Object.entries(SIZES))
  test(`sonuç: bütün duygu adları kısalmadan sığar (${device})`, async ({ page }) => {
    test.setTimeout(90_000);
    await page.setViewportSize(viewport);
    const user = await register();
    const EMOTIONS = ['happy', 'excited', 'calm', 'confident', 'tired', 'sad', 'anxious', 'angry'];
    for (const locale of ['tr', 'en']) {
      const base = await entryFor(user, { locale });
      const entries = EMOTIONS.map((k, i) => ({
        ...base, id: `${locale}-${k}`, createdAt: Date.now() - i * 1000,
        rec: { ...base.rec, dominant: k, emotions: [{ key: k, score: 0.7 }, { key: EMOTIONS[(i + 1) % EMOTIONS.length], score: 0.3 }] },
      }));
      const p = await (await page.context().browser().newContext({ viewport, locale: locale === 'tr' ? 'tr-TR' : 'en-GB' })).newPage();
      await seed(p, { user, entries, profile: { locale } });
      for (const e of entries) {
        await open(p, `/result/${e.id}`);
        const name = p.getByRole('heading').filter({ visible: true }).first();
        const [size, cut] = await name.evaluate((h) => [parseFloat(getComputedStyle(h).fontSize), h.scrollWidth > h.clientWidth + 1]);
        expect(size, 'the large name').toBeGreaterThanOrEqual(40);
        expect(cut, `${e.id} is cut off`).toBe(false);
        expect(await sticksOut(p), e.id).toEqual([]);
      }
      await p.context().close();
    }
  });
