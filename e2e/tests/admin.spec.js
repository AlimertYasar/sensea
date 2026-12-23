// The owner's panel, in the browser.
import { ADMIN_KEY, API } from '../lib/env.mjs';
import { api, expect, register, sql, test } from '../lib/fixtures.mjs';

/** The activity list shows the busiest accounts; other tests make many, so this one has to stand out. */
const makeBusy = (u) => sql(`INSERT INTO activity (ts, user, kind, ip) WITH RECURSIVE n(i) AS (SELECT 1 UNION SELECT i + 1 FROM n WHERE i < 300) SELECT unixepoch(), ?, 'recommend', '' FROM n`, `u:${u.id}`);

async function enter(page) {
  await page.goto(`${API}/admin`);
  await page.locator('#key').fill(ADMIN_KEY);
  await page.getByRole('button', { name: 'Aç' }).click();
  await expect(page.locator('#out')).toContainText('Toplam kullanıcı');
}

test('yanlış anahtar paneli açmaz', async ({ page }) => {
  await page.goto(`${API}/admin`);
  await page.locator('#key').fill('yanlis');
  await page.getByRole('button', { name: 'Aç' }).click();
  await expect(page.locator('#err')).toHaveText('Anahtar yanlış ya da panel kapalı.');
  await expect(page.locator('#out')).toBeEmpty();
});

test('bildirim çözülür, hesap engellenir ve engeli kalkar', async ({ page }) => {
  const u = await register();
  makeBusy(u);
  await api('/v1/report', { token: u.token, body: { target: 'text', reason: 'broken', note: `not ${u.id}`, title: 'Uyumlu Ton', items: ['Tişört'] } });
  await enter(page);
  page.on('dialog', (d) => d.accept());
  const report = page.locator('#rep tr', { hasText: `not ${u.id}` });
  await report.getByRole('button', { name: 'Çözüldü' }).click();
  await expect(report.getByRole('button', { name: 'Geri al' })).toBeVisible();
  const row = page.locator('#act tr', { hasText: u.email });
  await row.getByRole('button', { name: 'Engelle' }).click();
  await expect(row.getByText('engelli')).toBeVisible();
  expect((await api('/v1/account', { token: u.token })).status).toBe(401);
  await row.getByRole('button', { name: 'Engeli kaldır' }).click();
  await expect(row.getByText('engelli')).toHaveCount(0);
});

test('işlemi olmayan engelli hesap da listede kalır, engeli kaldırılabilir', async ({ page }) => {
  const u = await register();
  sql('UPDATE users SET blocked = 1 WHERE id = ?', u.id);
  sql('DELETE FROM activity WHERE user = ?', `u:${u.id}`);
  await enter(page);
  page.on('dialog', (d) => d.accept());
  await page.locator('#act tr', { hasText: u.email }).getByRole('button', { name: 'Engeli kaldır' }).click();
  await expect.poll(async () => (await api('/v1/account', { token: u.token })).status).toBe(200);
});

test('mağaza inceleme hesabı kurulur ve girilebilir', async ({ page }) => {
  await enter(page);
  page.on('dialog', (d) => d.accept());
  await page.getByRole('button', { name: /Oluştur/ }).click();
  const out = page.locator('#revOut b');
  await expect(out).toHaveCount(2);
  const [email, password] = await out.allTextContents();
  const { json } = await api('/v1/auth/login', { body: { email, password } });
  expect((await api('/v1/me', { token: json.token })).json.tier).toBe('plus');
  expect((await api('/v1/sync', { token: json.token })).json.items).toHaveLength(6);
});

test('e-posta adresine yazılan kod panelde çalışmaz', async ({ page }) => {
  // the address pattern allows "<": what a user typed must be shown as text, never run in the owner's browser
  const email = `<img/src=x/onerror=window.hacked=1>${Date.now()}@example.com`;
  const u = await register({ email });
  makeBusy(u);
  sql('INSERT INTO referrals (invitee, inviter, created, qualified) VALUES (?, ?, 1, 1)', `x-${u.id}`, u.id);
  await enter(page);
  await expect(page.locator('#act')).toContainText(email);
  await page.waitForTimeout(300);
  expect(await page.evaluate(() => window.hacked)).toBeUndefined();
});
