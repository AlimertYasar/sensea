// A closed account: what its owner sees in the app, and the panel's part.
import path from 'node:path';
import { randomUUID } from 'node:crypto';
import { PASSWORD, api, btn, enterPanel, expect, newEmail, open, register, seed, sql, test, text, tickBoxes } from '../lib/fixtures.mjs';

const { E2E_SHOTS } = process.env;
const CLOSED = 'Hesabın kapatıldı. İtiraz için destek@sensea.style. Verilerinin silinmesini kvkk@sensea.style adresinden isteyebilirsin.';
const NOTE = /Hesap güvenliği için cihaz kimliğinin özeti saklanır\. Ayrıntılar/;

/** Only a phone has a device ID; the test build lets a browser stand in for one. */
const asPhone = (page, id) => page.addInitScript((v) => localStorage.setItem('sensea.test.device', v), id);
/** An account whose owner used the app on that phone. */
const onPhone = async (id, ip) => {
  const email = newEmail();
  const r = await api('/v1/auth/register', { ip, headers: { 'X-Device-Id': id }, body: { email, password: PASSWORD, name: '', terms: true, notice: true, version: '2027-01-01' } });
  expect(r.status, r.text).toBe(200);
  return { email, token: r.json.token, id: r.json.user.id };
};
const openUser = async (page, email) => {
  await page.getByRole('tab', { name: 'Kullanıcılar' }).click();
  await page.locator('#mail').fill(email);
  await page.getByRole('button', { name: 'Ara' }).first().click();
  await expect(page.locator('#user h2')).toHaveText(email);
  return page.locator('#user');
};
const sure = (page) => page.on('dialog', (d) => d.accept());
const logIn = async (page, email) => {
  await page.getByLabel('E-posta', { exact: true }).fill(email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await btn(page, 'Giriş yap').click();
};

test('engellenen kişi giriş yapamaz, aynı telefonda yeni hesap açamaz ve deneyemez; engel kalkınca girer', async ({ page, browser }) => {
  const phone = randomUUID();
  const u = await onPhone(phone);
  const owner = await (await browser.newContext()).newPage();
  sure(owner);
  await enterPanel(owner);
  const card = await openUser(owner, u.email);
  await card.getByRole('button', { name: 'Hesabı engelle' }).click();
  await owner.getByRole('dialog').getByRole('textbox').fill('Spam paylaşım');
  await owner.getByRole('dialog').getByRole('button', { name: 'Engelle' }).click();
  await expect(card.locator('#blk')).toContainText('Sebep: Spam paylaşım');

  await asPhone(page, phone);
  await seed(page, { profile: { trialDone: false } });
  await open(page);
  await expect(text(page, 'Hesapsız deneme bu cihazda kullanılamıyor.')).toBeVisible();
  await btn(page, /Hesap aç/).click();
  await page.getByLabel('E-posta', { exact: true }).fill(newEmail());
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await tickBoxes(page);
  await btn(page, 'Hesap oluştur').click();
  await expect(text(page, 'Bu bilgilerle yeni hesap açılamıyor. Yardım için destek@sensea.style')).toBeVisible();
  await btn(page, 'Giriş yap').click();
  await logIn(page, u.email);
  await expect(text(page, CLOSED)).toBeVisible();

  await card.getByRole('button', { name: 'Engeli kaldır' }).click();
  await expect(card.locator('#blk')).toHaveCount(0);
  await btn(page, 'Giriş yap').click();
  await expect(page.getByTestId('tab-index').or(text(page, 'Kombinlerini hangi bölümden kuralım?')).first()).toBeVisible({ timeout: 20_000 });
  await owner.context().close();
});

test('mağaza aboneliği süren kapatılmış hesaba iptal etmesi söylenir', async ({ page }) => {
  const u = await register();
  sql("UPDATE users SET blocked = 1, store_tier = 'plus', store_until = unixepoch() + 86400 WHERE id = ?", u.id);
  await seed(page);
  await open(page, '/auth?mode=login');
  await btn(page, 'Giriş yap').click();
  await logIn(page, u.email);
  await expect(text(page, /Mağaza aboneliğin sürüyor/)).toContainText(CLOSED);
});

test('cihaz kimliği gönderilen yerde bunu söyleyen satır var, web’de yok', async ({ page, browser }) => {
  await asPhone(page, randomUUID());
  await seed(page, { profile: { trialDone: false } });
  const sent = page.waitForRequest((r) => r.url().endsWith('/v1/trial'));
  await open(page);
  expect((await sent).headers()['x-device-id']).toBeTruthy();
  await btn(page, NOTE).click();
  await expect(text(page, /Kimliğin kendisi saklanmaz/)).toBeVisible();
  await btn(page, 'Kapat').click();
  await btn(page, 'Şimdi değil').click();
  await expect(btn(page, NOTE)).toBeVisible();

  const web = await (await browser.newContext()).newPage();
  await web.route(/\/v1\/weather$/, (r) => r.abort());
  await seed(web, { profile: { trialDone: false } });
  const plain = web.waitForRequest((r) => r.url().endsWith('/v1/trial'));
  await open(web);
  expect((await plain).headers()['x-device-id']).toBeUndefined();
  await expect(btn(web, 'Kombinimi göster')).toBeVisible();
  await expect(btn(web, NOTE)).toHaveCount(0);
  await web.context().close();
});

test('panelde bağlantılı hesaplar görünür, seçilenler engellenir, cihaz tek başına açılır', async ({ page }) => {
  const phone = randomUUID();
  const ip = `81.${Date.now() % 250}.${Math.floor(Math.random() * 250)}.9`;
  const [a, b, neighbour] = [await onPhone(phone, ip), await onPhone(phone), await onPhone(randomUUID(), ip)];
  await enterPanel(page);
  sure(page);
  const card = await openUser(page, a.email);
  const links = card.locator('#links');
  await expect(links).toContainText('Şüpheli: aynı ağdan bağlanmış');
  await links.getByRole('checkbox', { name: b.email }).check();
  await expect(links.getByRole('checkbox', { name: neighbour.email })).not.toBeChecked();
  await links.getByRole('button', { name: 'Seçilenleri engelle' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Vazgeç' }).click();
  expect(sql('SELECT blocked FROM users WHERE id = ?', b.id)[0].blocked).toBeFalsy();
  await links.getByRole('button', { name: 'Seçilenleri engelle' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Engelle' }).click();
  await expect(links.getByRole('checkbox', { name: b.email })).toBeDisabled();
  expect(sql('SELECT blocked FROM users WHERE id = ?', neighbour.id)[0].blocked).toBeFalsy();
  await openUser(page, b.email);
  await card.locator('#devices').getByRole('button', { name: 'Cihaz engelini kaldır' }).click();
  await expect(card.locator('#devices')).toContainText('Engeli kaldırıldı');
  await expect(card.locator('#blk')).toBeVisible();
});

test('panelden hesap ancak SİL yazınca silinir, kalan iz itirazda kaldırılır', async ({ page }) => {
  const u = await onPhone(randomUUID());
  await enterPanel(page);
  sure(page);
  const card = await openUser(page, u.email);
  await card.getByRole('button', { name: 'Hesabı engelle' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Engelle' }).click();
  await card.getByRole('button', { name: 'Hesabı sil' }).click();
  const yes = page.getByRole('dialog').getByRole('button', { name: 'Hesabı sil' });
  await expect(yes).toBeDisabled();
  await page.getByRole('dialog').getByRole('textbox').fill('sil');
  await yes.click();
  await expect(card).toContainText('Hesap silindi');
  expect(sql('SELECT id FROM users WHERE id = ?', u.id)).toEqual([]);
  expect((await api('/v1/auth/register', { body: { email: u.email, password: PASSWORD, name: '', terms: true, notice: true, version: '2027-01-01' } })).detail).toBe('SIGNUP_REFUSED');
  await page.getByRole('tab', { name: 'Güvenlik' }).click();
  await expect(page.locator('#audit')).toContainText('Hesap silindi');
  await page.locator('#trMail').fill(u.email);
  await page.locator('#trMail + button').click();
  await expect(page.locator('#trOut')).toContainText('Silinmiş hesap');
  await page.locator('#trOut').getByRole('button', { name: 'İzi kaldır' }).click();
  await expect(page.locator('#trOut')).not.toContainText('Silinmiş hesap');
  await register({ email: u.email });
});

for (const [device, viewport] of [['iphone13', { width: 390, height: 844 }], ['iphone17promax', { width: 440, height: 956 }]])
  for (const appearance of ['light', 'dark'])
    test(`görünüm: kapatılan hesap, ${device}, ${appearance}`, async ({ browser }) => {
      const phone = randomUUID();
      const ip = `82.${Date.now() % 250}.${Math.floor(Math.random() * 250)}.9`;
      const u = await onPhone(phone, ip);
      await onPhone(phone);
      await onPhone(randomUUID(), ip);
      const context = await browser.newContext({ viewport, colorScheme: appearance, deviceScaleFactor: E2E_SHOTS ? 2 : 1, hasTouch: true, reducedMotion: 'reduce' });
      const page = await context.newPage();
      const shot = async (name, on = page) => E2E_SHOTS && on.screenshot({ path: path.join(E2E_SHOTS, `${name}-${device}-${appearance}.png`) });
      const fits = async (on = page) => expect(await on.evaluate(() => document.documentElement.scrollWidth - innerWidth), 'nothing sticks out sideways').toBeLessThanOrEqual(0);
      const panel = await context.newPage();
      sure(panel);
      await enterPanel(panel);
      const card = await openUser(panel, u.email);
      await card.getByRole('button', { name: 'Hesabı engelle' }).click();
      await shot('panel-sebep', panel);
      await panel.getByRole('dialog').getByRole('textbox').fill('Aynı kişi, spam paylaşım');
      await panel.getByRole('dialog').getByRole('button', { name: 'Engelle' }).click();
      await expect(card.locator('#devices')).toBeVisible();
      await fits(panel);
      if (E2E_SHOTS) await panel.screenshot({ path: path.join(E2E_SHOTS, `panel-kullanici-${device}-${appearance}.png`), fullPage: true });

      await page.route(/\/v1\/weather$/, (r) => r.abort());
      sql("UPDATE users SET store_tier = 'plus', store_until = unixepoch() + 86400 WHERE id = ?", u.id);
      await asPhone(page, phone);
      await seed(page, { profile: { trialDone: false, appearance } });
      await open(page);
      await expect(text(page, 'Hesapsız deneme bu cihazda kullanılamıyor.')).toBeVisible();
      await expect(btn(page, NOTE)).toBeVisible();
      await fits();
      await shot('deneme');
      await btn(page, /Hesap aç/).click();
      await page.getByLabel('E-posta', { exact: true }).fill(newEmail());
      await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
      await tickBoxes(page);
      await btn(page, 'Hesap oluştur').click();
      await text(page, /Bu bilgilerle yeni hesap açılamıyor/).scrollIntoViewIfNeeded();
      await shot('kayit');
      await btn(page, 'Giriş yap').click();
      await logIn(page, u.email);
      await expect(text(page, /Mağaza aboneliğin sürüyor/)).toBeVisible();
      await fits();
      await shot('giris');
      await btn(page, NOTE).click();
      await text(page, /Kimliğin kendisi saklanmaz/).scrollIntoViewIfNeeded();
      await shot('ayrintilar');
      await context.close();
    });
