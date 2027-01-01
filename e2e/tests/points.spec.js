// Points and the new plans, with the panel's switch on. It changes the API for everybody, so these run alone, like service.spec.
import { randomUUID } from 'node:crypto';
import path from 'node:path';
import { ADMIN_KEY } from '../lib/env.mjs';
import { api, btn, enterPanel, entryFor, expect, makeOutfit, open, photo, piece, register, seed, sql, sticksOut, test, text, toFile, used } from '../lib/fixtures.mjs';

const START = { on: true, sell: true, earn: true, budget: 500, cost: 2, normal: 3, hard: 5, weeks: 2 };
const points = (body) => api('/admin/api/points', { headers: { 'X-Admin-Key': ADMIN_KEY }, body });
const pause = () => new Promise((r) => setTimeout(r, 100));
test.beforeEach(async () => expect((await points(START)).status).toBe(200));
test.afterEach(async () => void (await points({ ...START, on: false })));

const person = async (o = {}) => {
  const u = await register(o);
  sql('UPDATE users SET email_verified = 1 WHERE id = ?', u.id);
  return u;
};
/** An account older than its first week. */
const older = (u) => sql('UPDATE users SET created = created - 20 * 86400 WHERE id = ?', u.id);
const give = (u, n, kind = 'gift') =>
  sql('INSERT INTO points (id, user, kind, n, why, created, given) VALUES (?, ?, ?, ?, ?, ?, ?)', randomUUID(), u.id, kind, n, kind === 'gift' ? 'admin' : 'buy', ...Array(2).fill(Math.floor(Date.now() / 1000)));
const balance = async (u) => (await api('/v1/points', { token: u.token, headers: { 'X-Points': '1' } })).json.total;
const draws = (page) => {
  const sent = [];
  page.on('request', (r) => r.url().endsWith('/v1/render') && r.method() === 'POST' && sent.push(r.postDataJSON()));
  return sent;
};

test('yeni kullanıcı üç adımı yapar, 3 puan kazanır ve biriyle görsel yapar', async ({ page }) => {
  test.setTimeout(90_000);
  const u = await person();
  await seed(page, { user: u, profile: { fit: 'womenswear' } });
  await open(page, '/settings/points');
  await expect(text(page, 'Üç adım, üç puan')).toBeVisible();
  await btn(page, /Profilini tamamla/).click(); // section and style: no test needed
  await page.getByRole('checkbox', { name: /^Minimal/ }).filter({ visible: true }).first().click();
  await expect.poll(() => balance(u), { timeout: 20_000 }).toBe(1);

  await open(page);
  await makeOutfit(page);
  const result = page.url();
  await page.route('**/v1/wardrobe/tag', (r) => r.fulfill({ json: { slot: 'top', type: 'shirt', name: 'Mavi gömlek', color_hex: '#2F5D8C', color_name: 'Mavi', warmth: 'medium', needs_review: false, details: '' } }));
  await open(page, '/wardrobe/add');
  const chooser = page.waitForEvent('filechooser');
  await btn(page, /Galeriden seç/).click();
  await (await chooser).setFiles(toFile(await photo(page)));
  await expect(page.getByLabel('Ad', { exact: true })).toHaveValue('Mavi gömlek');
  await page.getByTestId('piece-save').click();
  await expect.poll(() => balance(u), { timeout: 20_000 }).toBe(3);

  await open(page, '/settings/points');
  await expect(text(page, '3 puanın var')).toBeVisible();
  const sent = draws(page);
  await open(page, result);
  await btn(page, /Gerçekçi görsel oluştur.*1 puan/).first().click();
  await expect.poll(() => balance(u), { timeout: 20_000 }).toBe(2);
  expect(sent.map((b) => b.points)).toEqual([true]); // the button said so: nothing more is asked
  await expect(page.getByTestId('spend-yes')).toHaveCount(0);
});

test('hakkı biten abone: puan sormadan harcanmaz', async ({ page }) => {
  const u = await person({ tier: 'premium' });
  older(u);
  give(u, 3);
  used(u, 'render_month', 30);
  const e = await entryFor(await register()); // not theirs: an outfit of their own would finish the week's task
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, 'Gerçekçi görsel oluştur').first().click();
  await expect(text(page, 'Bu ayki görsellerin bitti')).toBeVisible();
  await expect(text(page, '3 puanın var')).toBeVisible();
  await expect(text(page, 'Sonra 2 kalır')).toBeVisible();
  await page.getByTestId('spend-no').click();
  await pause();
  expect(await balance(u)).toBe(3);
  await btn(page, 'Gerçekçi görsel oluştur').first().click();
  await page.getByTestId('spend-yes').click();
  await expect.poll(() => balance(u), { timeout: 20_000 }).toBe(2);
});

test('puansız kişi: görev, davet, paketler ve planlar; istek gitmez', async ({ page }) => {
  const u = await person();
  older(u);
  const e = await entryFor(await register()); // not theirs: an outfit of their own would finish the week's task
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, /Gerçekçi görsel oluştur.*1 puan/).first().click();
  for (const name of [/Bir kombin yap|ayrı gün kombin yap/, 'İkiniz de 1 puan kazanın', '79,99 TL ile başlar', 'Planları gör']) await expect(text(page, name).first()).toBeVisible();
  await expect(page.getByTestId('spend-yes')).toHaveCount(0);
  await expect(text(page, /acele|son şans|kaçırma/i)).toHaveCount(0);
  await btn(page, /Puan al/).click();
  await page.waitForURL('**/settings/points');
});

test('paketler: sunucunun açtıkları, puan başına fiyat mağazadan, radiogroup', async ({ page }) => {
  const u = await person();
  older(u);
  await seed(page, { user: u });
  await open(page, '/settings/points');
  const list = page.getByRole('radiogroup', { name: 'Puan al' });
  await expect(list.getByRole('radio')).toHaveCount(3); // 500 and 1000 are closed
  await expect(list.getByRole('radio', { name: '50 puan, 369,99 TL, Puan başına 7,40 TL' })).toBeVisible();
  await page.getByTestId('pack-50').click();
  await expect(page.getByTestId('pack-50')).toBeChecked();
  await expect(page.getByTestId('points-buy')).toHaveText('50 puan al, 369,99 TL');
  await points({ sell: false });
  await page.waitForTimeout(200);
  await open(page, '/settings/points');
  await expect(text(page, 'Nasıl çalışır')).toBeVisible();
  await expect(list).toHaveCount(0);
});

test('fren: görevde yalnızca rozet, davette puan sözü yok; satın alınan puan harcanır', async ({ page }) => {
  const u = await person();
  older(u);
  await points({ budget: 0 }); // all of the month's gifts are given
  give(u, 1, 'bought');
  await seed(page, { user: u });
  await open(page, '/settings/points');
  await expect(text(page, 'Bu hafta puan yok, tamamlarsan rozet senin')).toBeVisible();
  await expect(text(page, 'İkiniz de 1 puan kazanın')).toHaveCount(0);
  await expect(text(page, '1 puanın var')).toBeVisible();
  const e = await entryFor(await register()); // not theirs: an outfit of their own would finish the week's task
  const sent = await api('/v1/render', { token: u.token, body: { outfit: e.rec.outfits[0], fit: 'unisex', points: true } });
  expect([sent.status, await balance(u)]).toEqual([200, 0]);
});

test('ücretsiz: gardırop açık, 15 parçada yenisi eklenmez, olanlar kalır', async ({ page }) => {
  const u = await person();
  const wardrobe = Array.from({ length: 15 }, (_, i) => piece({ id: `w${i}`, name: `Parça ${i}`, mtime: Date.now() }));
  await seed(page, { user: u, wardrobe });
  await open(page, '/wardrobe');
  await expect(btn(page, 'Parça 3')).toBeVisible();
  await expect.poll(async () => (await api('/v1/wardrobe/room', { token: u.token })).json.left, { timeout: 20_000 }).toBe(0);
  await open(page, '/wardrobe/add');
  await expect(text(page, 'Gardırobun dolu')).toBeVisible();
  await open(page, '/profile');
  await expect(btn(page, /puan/i).first()).toBeVisible();
});

for (const [device, viewport] of Object.entries({ iphone13: { width: 390, height: 844 }, 'iphone17-pro-max': { width: 440, height: 956 } }))
  for (const appearance of ['light', 'dark'])
    test(`görünüm: ${device} ${appearance}`, async ({ browser }) => {
      test.setTimeout(120_000);
      const fresh = await person();
      const [has, none, out] = [await person(), await person(), await person({ tier: 'premium' })];
      for (const u of [has, none, out]) older(u);
      give(has, 3);
      give(out, 3);
      used(out, 'render_month', 30);
      for (const locale of ['tr', 'en'])
        for (const [name, user, url] of [['points-new', fresh, '/settings/points'], ['points', has, '/settings/points'], ['profile', has, '/profile'], ['spend', out, '/spend?what=image'], ['earn', none, '/spend?what=image'], ['studio', has, '/spend?what=studio']]) {
          const page = await (await browser.newContext({ viewport, reducedMotion: 'reduce' })).newPage();
          // the account's copy of the profile would bring the first language back
          await page.route('**/v1/sync', (r) => r.abort());
          await seed(page, { user, profile: { locale, appearance } });
          await open(page, url);
          await page.waitForTimeout(900);
          if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, `${name}-${device}-${appearance}-${locale}.png`) });
          await expect(page.getByText(/\bpuan/i)).toHaveCount(locale === 'en' ? 0 : await page.getByText(/\bpuan/i).count());
          expect(await sticksOut(page), `${name} (${locale})`).toEqual([]);
          await page.context().close();
        }
    });

test('panel: görev, bütçe, paketler ve kişiye puan', async ({ page }) => {
  const u = await person();
  const asked = [];
  page.on('dialog', (d) => (asked.push(d.message()), d.accept()));
  await enterPanel(page);
  await page.getByRole('tab', { name: 'Puan', exact: true }).click();
  const on = page.locator('#pt-on');
  await expect(on).toContainText('açık');
  await on.getByRole('button', { name: 'Kapat' }).click();
  await expect(on).toContainText('kapalı');
  expect((await points()).json.on).toBe(false);
  await on.getByRole('button', { name: 'Aç' }).click();
  await expect(on).toContainText('açık');
  expect(asked).toHaveLength(2);

  await page.getByLabel('Aylık bütçe (TL)').fill('800');
  await page.locator('#pt-money button').click();
  await expect(page.locator('#pt-brake')).toContainText('/ 800,00');
  await page.getByLabel('Normal hafta').selectOption('2');
  await page.locator('#pt-task button').click();
  await expect.poll(async () => (await points()).json.normal).toBe(2);
  const big = page.locator('#pt-packs tr').filter({ hasText: 'sensea_points_500' });
  await expect(big).toContainText('kapalı');
  await big.getByRole('button', { name: 'Aç' }).click();
  await expect(big.getByRole('button', { name: 'Kapat' })).toBeVisible();
  await big.getByRole('button', { name: 'Kapat' }).click();
  await expect(big).toContainText('kapalı');
  for (const [name, width, height] of [['13', 390, 844], ['max', 440, 956]]) {
    for (const scheme of ['light', 'dark']) {
      await page.setViewportSize({ width, height });
      await page.emulateMedia({ colorScheme: scheme });
      expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
      if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, `panel-puan-${name}-${scheme}.png`), fullPage: true });
    }
  }

  await page.getByRole('tab', { name: 'Kullanıcılar' }).click();
  await page.locator('#mail').fill(u.email);
  await page.getByRole('button', { name: 'Ara' }).click();
  await page.getByLabel('Verilecek puan').selectOption('3');
  await page.getByRole('button', { name: 'Puan ver' }).click();
  await page.locator('#askI').fill('Hata için özür');
  await page.locator('#askY').click();
  await expect(page.locator('#upoints')).toContainText(/Hediye\s*3/);
  expect(await balance(u)).toBe(3);
  await page.getByRole('tab', { name: 'Güvenlik' }).click();
  await expect(page.locator('#audit')).toContainText('Puan verildi · 3 puan · Hata için özür');
});

test('ödeme ekranı, gizlilik ve hesap silme puanı doğru anlatır', async ({ page }) => {
  const u = await person();
  give(u, 7, 'bought');
  await seed(page, { user: u });
  await open(page, '/paywall');
  await expect(text(page, 'Ayda 50 gerçekçi görsel ya da model üzerinde deneme')).toBeVisible();
  await expect(text(page, 'Gardırobunda 50 parça, arka planları kendiliğinden temizlenir')).toBeVisible();
  await expect(text(page, /ayda 60\)/)).toHaveCount(0);
  await expect.poll(() => sticksOut(page)).toEqual([]);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, 'paywall-puan.png') });

  await open(page, '/privacy');
  await expect(text(page, /Kalan puanların, satın aldıkların dahil/)).toBeVisible();
  await expect(text(page, /yalnızca aynı hediyenin yeniden verilmesini önler/)).toBeVisible();
  await expect(text(page, /Premium Plus/)).toHaveCount(0);

  await open(page, '/settings/account');
  await pause();
  let said = '';
  page.on('dialog', (d) => ((said = d.message()), d.dismiss()));
  await expect(async () => {
    await btn(page, /Hesabı sil/).click();
    expect(said).toContain('Satın aldığın 7 puan da silinir');
  }).toPass({ timeout: 15_000 });

  await points({ ...START, on: false }); // and as before without points
  await open(page, '/paywall');
  await expect(text(page, /Dijital gardırop: kıyafetlerini fotoğrafla/)).toBeVisible();
  await expect(text(page, /Ayda 50 gerçekçi/)).toHaveCount(0);
});
