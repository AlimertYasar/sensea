// The whole service closed or unreachable. Runs alone, after everything else: maintenance closes the API for everybody.
import { ADMIN_KEY } from '../lib/env.mjs';
import { api, btn, expect, open, register, seed, test, text } from '../lib/fixtures.mjs';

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
