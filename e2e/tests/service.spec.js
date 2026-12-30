// The whole service closed or unreachable. Runs alone, after everything else: maintenance closes the API for everybody.
import { ADMIN_KEY } from '../lib/env.mjs';
import { api, btn, enterPanel, entryFor, expect, open, register, seed, tab, test, text } from '../lib/fixtures.mjs';

const maintenance = (on, tr = '') => api('/admin/api/maintenance', { headers: { 'X-Admin-Key': ADMIN_KEY }, body: { on, tr, en: '' } });
test.afterEach(() => maintenance(false));

test('bakım: ekran kapanır, yazılan kaybolmaz, bitince kendiliğinden açılır', async ({ page }) => {
  test.setTimeout(90_000);
  const user = await register();
  await seed(page, { user });
  await open(page);
  const field = page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true });
  await field.fill('Mutluyum');
  await maintenance(true, 'Yarım saate buradayız.');
  await btn(page, 'Kombinimi oluştur').click();
  await expect(text(page, 'Yarım saate buradayız.')).toBeVisible({ timeout: 15_000 });
  expect((await api('/v1/me', { token: user.token })).detail).toBe('MAINTENANCE');
  expect((await api('/health')).status).toBe(200);
  await maintenance(false);
  await expect(text(page, 'Yarım saate buradayız.')).toHaveCount(0, { timeout: 45_000 });
  await expect(field).toHaveValue('Mutluyum');
});

test('sunucuya ulaşılamıyor: 90 saniye sonra söylenir, kayıtlara yine girilir', async ({ page }) => {
  const user = await register();
  await seed(page, { user });
  await page.clock.install();
  await open(page);
  await page.route('**/127.0.0.1:8123/**', (r) => r.abort());
  await page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true }).fill('Mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  const down = text(page, /Şu an Sensea’ya ulaşamıyoruz/);
  await expect(text(page, /Sunucuya ulaşılamadı/)).toBeVisible();
  await expect(down).toHaveCount(0);
  // small steps: the clock stands still for the page while its real requests are answered
  for (let i = 0; i < 40 && !(await down.count()); i++) {
    await page.clock.runFor(4_000);
    await page.waitForTimeout(150);
  }
  await expect(down).toBeVisible();
  await btn(page, 'Yine de uygulamayı aç').click();
  await expect(down).toHaveCount(0);
});

test('Keşfet panelden kapanır: girişler ve uç noktalar kapanır, açılınca geri gelir', async ({ page, browser }) => {
  const user = await register();
  const e = await entryFor(user);
  await seed(page, { user, entries: [e] });
  const panel = await browser.newPage();
  panel.on('dialog', (d) => d.accept());
  await enterPanel(panel);
  await panel.getByRole('tab', { name: 'Ayarlar' }).click();
  const card = panel.locator('#dsw');
  await expect(card).toContainText('açık');
  try {
    await card.getByRole('button').click();
    await expect(card).toContainText('kapalı');
    expect((await api('/v1/discover/feed', { token: user.token, body: {} })).detail).toBe('DISCOVER_CLOSED');
    await open(page);
    await expect(btn(page, 'Kombinimi oluştur')).toBeVisible();
    await expect(btn(page, 'Keşfet’i aç')).toHaveCount(0);
    await expect(text(page, 'Keşfet', { exact: true })).toHaveCount(0);
    await tab(page, 'profile').click();
    await expect(btn(page, 'Paylaşımlarım')).toHaveCount(0);
    await open(page, `/result/${e.id}`);
    await expect(btn(page, 'Arkadaşlarına sor')).toBeVisible();
    await expect(btn(page, 'Keşfet’te paylaş')).toHaveCount(0);
    for (const url of ['/discover', '/discover/mine', '/discover/yok']) {
      await open(page, url);
      await expect(text(page, /Keşfet şu an kapalı/)).toBeVisible();
    }
  } finally {
    await api('/admin/api/discover/switch', { headers: { 'X-Admin-Key': ADMIN_KEY }, body: { on: true } });
  }
  await open(page);
  await expect(btn(page, 'Keşfet’i aç')).toBeVisible();
  await panel.close();
});

test('panel: ödüller duraklatılır ve açılır; duraklatılınca uygulamada vaat görünmez', async ({ page }) => {
  const user = await register();
  await enterPanel(page);
  page.on('dialog', (d) => d.accept());
  await expect(page.locator('body')).toContainText('Davetler');
  await page.getByRole('tab', { name: 'Ayarlar' }).click();
  await page.getByRole('button', { name: 'Yeni davet ödüllerini duraklat' }).click();
  await expect(page.locator('#isw')).toContainText('duraklatıldı');
  try {
    const paused = (await api('/v1/invite', { token: user.token })).json;
    expect(paused.offer).toBe(false);
  } finally {
    await page.getByRole('button', { name: 'Davet ödüllerini aç' }).click();
  }
  await expect(page.locator('#isw')).toContainText('açık');
  expect((await api('/v1/invite', { token: user.token })).json.offer).toBe(true);
});
