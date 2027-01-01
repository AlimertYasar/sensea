// The paywall with a store: monthly or yearly, and every number worked out from the store's prices. The website has no store,
// so the test puts the store's answer in itself (EXPO_PUBLIC_FAKE_PLANS, local builds only).
import path from 'node:path';
import { btn, expect, open, register, seed, sticksOut, test, text } from '../lib/fixtures.mjs';

const plan = (tier, period, amount, price) => ({ id: `sensea_${tier}_${period}ly`, tier, period, amount, price, pkg: null });
const MONTHS = [plan('premium', 'month', 199, '199,00 TL'), plan('plus', 'month', 399, '399,00 TL')];
const YEARS = [plan('premium', 'year', 1699, '1.699,00 TL'), plan('plus', 'year', 3399, '3.399,00 TL')];

async function shop(page, { plans = [...MONTHS, ...YEARS], running, url = '/paywall', tier, ...data } = {}) {
  await page.addInitScript((s) => localStorage.setItem('fake-plans', s), JSON.stringify({ plans, running }));
  await seed(page, { user: await register({ tier }), ...data });
  await open(page, url);
}
const year = (page) => page.getByRole('radio', { name: /^Yıllık/ });
const month = (page) => page.getByRole('radio', { name: 'Aylık', exact: true });
const buy = (page) => page.getByTestId('buy-plan');

test('yıllık seçili gelir; toplam, aylık karşılığı ve kazanç mağaza fiyatından', async ({ page }) => {
  await shop(page);
  await expect(year(page)).toBeChecked();
  await expect(page.getByRole('radio', { name: 'Yıllık, %28 indirim' })).toBeVisible(); // the screen reader says it too
  await expect(page.getByTestId('price-premium')).toHaveText(/^1\.699 TL/);
  await expect(text(page, 'Ayda 141,58 TL’ye gelir')).toBeVisible();
  await expect(text(page, 'Yılda 689 TL kazanırsın')).toBeVisible();
  await expect(buy(page)).toHaveText('Yıllık al, 1.699 TL');
  await expect(text(page, /Her yıl otomatik yenilenir/).first()).toBeVisible();

  await page.getByText('Premium Plus', { exact: true }).click(); // its own ratio
  await expect(page.getByRole('radio', { name: 'Yıllık, %29 indirim' })).toBeVisible();
  await expect(buy(page)).toHaveText('Yıllık al, 3.399 TL');

  await month(page).click();
  await expect(buy(page)).toHaveText('Aylık al, 399 TL');
  await expect(text(page, /Her ay otomatik yenilenir/).first()).toBeVisible();
  await expect(text(page, /kazanırsın|Her yıl/)).toHaveCount(0);
});

test('deneme teklifinden gelende Aylık seçili', async ({ page }) => {
  await shop(page, { url: '/paywall?offer=trial' });
  if (await btn(page, 'Tüm planları gör').count()) await btn(page, 'Tüm planları gör').click();
  await expect(month(page)).toBeChecked();
});

test('yıllık yoksa seçim yok; indirim yoksa etiket ve kazanç yok; fiyat yoksa satın alma yok', async ({ page, browser }) => {
  await shop(page, { plans: MONTHS });
  await page.getByText('Premium Plus', { exact: true }).click(); // (Premium's month offers the trial instead)
  await expect(buy(page)).toHaveText('Aylık al, 399 TL');
  await expect(month(page)).toHaveCount(0);

  const same = await (await browser.newContext()).newPage();
  await shop(same, { plans: [...MONTHS, plan('premium', 'year', 2400, '2.400,00 TL'), plan('plus', 'year', 4788, '4.788,00 TL')] });
  await expect(same.getByRole('radio', { name: 'Yıllık', exact: true })).toBeChecked();
  await expect(buy(same)).toHaveText('Yıllık al, 2.400 TL');
  await expect(text(same, /indirim|kazanırsın/)).toHaveCount(0);

  const none = await (await browser.newContext()).newPage();
  await shop(none, { plans: [], tier: 'premium' }); // (no sample trial)
  await expect(btn(none, 'Tekrar dene')).toBeVisible();
  await expect(buy(none)).toHaveCount(0);
  await expect(text(none, /\d TL/)).toHaveCount(0);
  for (const p of [same, none]) await p.context().close();
});

test('aylık abone aynı planın yıllığına geçebilir, kendi planını yeniden alamaz', async ({ page }) => {
  await shop(page, { tier: 'premium', running: { id: 'sensea_premium_monthly', tier: 'premium', period: 'month' } });
  await page.getByText('Premium', { exact: true }).click();
  await expect(buy(page)).toHaveText('Yıllık al, 1.699 TL');
  await expect(text(page, /Yeni planın hemen başlar/)).toBeVisible();
  await month(page).click();
  await expect(buy(page)).toHaveCount(0);
});

for (const [device, viewport] of Object.entries({ iphone13: { width: 390, height: 844 }, 'iphone17-pro-max': { width: 440, height: 956 } }))
  for (const appearance of ['light', 'dark'])
    test(`görünüm: ${device} ${appearance}`, async ({ browser }) => {
      for (const locale of ['tr', 'en']) {
        const page = await (await browser.newContext({ viewport, reducedMotion: 'reduce' })).newPage();
        await shop(page, { profile: { locale, appearance } });
        await expect(buy(page)).toBeVisible();
        await page.waitForTimeout(350);
        if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, `plans-${device}-${appearance}-${locale}.png`), fullPage: true });
        expect(await sticksOut(page)).toEqual([]);
        await page.context().close();
      }
    });
