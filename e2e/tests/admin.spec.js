// The owner's panel, in the browser.
import path from 'node:path';
import { ADMIN_KEY, API } from '../lib/env.mjs';
import { api, enterPanel as enter, expect, open, photo, register, saved, seed, sql, test } from '../lib/fixtures.mjs';

/** The activity list shows the busiest accounts; other tests make many, so this one has to stand out. */
const makeBusy = (u) => sql(`INSERT INTO activity (ts, user, kind, ip) WITH RECURSIVE n(i) AS (SELECT 1 UNION SELECT i + 1 FROM n WHERE i < 300) SELECT unixepoch(), ?, 'recommend', '' FROM n`, `u:${u.id}`);
const report = (u, note, reason = 'broken') => api('/v1/report', { token: u.token, body: { target: 'text', reason, note, title: 'Uyumlu Ton', items: ['Tişört'] } });
const go = (page, name) => page.getByRole('tab', { name }).click();
const yes = (page) => page.on('dialog', (d) => d.accept());

/** Opens an account by its address. */
async function find(page, email) {
  await go(page, 'Kullanıcılar');
  await page.locator('#mail').fill(email);
  await page.getByRole('button', { name: 'Ara' }).click();
  await expect(page.locator('#user h2')).toHaveText(email);
  return page.locator('#user');
}

test('yanlış anahtar paneli açmaz', async ({ page }) => {
  await page.goto(`${API}/admin`);
  await expect(page).toHaveTitle('Giriş');
  await page.locator('#key').fill('yanlis');
  await page.getByRole('button', { name: 'Aç' }).click();
  await expect(page.locator('#err')).toHaveText('Olmadı.');
  await expect(page.getByRole('tab')).toHaveCount(0);
});

test('anahtar bir kez girilir, adreste ve cihazda durmaz, çıkışta oturum kapanır', async ({ page, context }) => {
  const seen = [];
  page.on('request', (r) => seen.push(r.url()));
  await page.goto(`${API}/admin`);
  await page.evaluate((k) => localStorage.setItem('sensea-admin', k), ADMIN_KEY); // left by the panel before this one
  await enter(page);
  await page.reload();
  await expect(page.getByRole('tab', { name: 'Kuyruk' })).toBeVisible();
  expect([...seen, page.url()].join(' ')).not.toContain(ADMIN_KEY);
  expect(await page.evaluate(() => JSON.stringify(localStorage) + JSON.stringify(sessionStorage) + document.cookie)).not.toContain(ADMIN_KEY);
  const cookie = (await context.cookies()).find((c) => c.name === 's_session');
  expect(cookie).toMatchObject({ httpOnly: true, secure: true, sameSite: 'Strict', path: '/admin' });
  await page.getByRole('button', { name: 'Çıkış yap' }).click();
  await expect(page.locator('#key')).toBeVisible();
  await page.goto(`${API}/admin`);
  await expect(page.locator('#key')).toBeVisible();
});

test('kuyrukta seçilen bildirimler birlikte kapatılır, geri alınabilir', async ({ page }) => {
  const u = await register();
  const notes = [1, 2, 3].map((i) => `not ${i} ${u.id}`);
  for (const n of notes) await report(u, n);
  sql('UPDATE reports SET created = unixepoch() - 25 * 3600 WHERE note = ?', notes[2]);
  await enter(page);
  const item = (n) => page.locator('#queue [data-item]', { hasText: n });
  await expect(item(notes[2])).toContainText('24 saati geçti');
  await expect(page.locator('#h')).toContainText('bekleyen');
  await expect(page).toHaveTitle(/^\(\d+\) Panel$/);
  for (const n of notes.slice(1)) await item(n).getByRole('checkbox').check();
  await expect(page.locator('#bar').getByRole('button', { name: 'Kaldır', exact: true })).toBeDisabled(); // nothing to take down
  await page.locator('#bar').getByRole('button', { name: 'Sorun yok (2)' }).click();
  await expect(item(notes[1])).toHaveCount(0);
  await expect(item(notes[2])).toHaveCount(0);
  await expect(item(notes[0])).toBeVisible();
  await page.locator('#done summary').click();
  await page.locator('#done tr', { hasText: notes[1] }).getByRole('button', { name: 'Geri al' }).click();
  await expect(item(notes[1])).toBeVisible();
});

test('kullanıcı bulunur, plan verilip geri alınır, engellenip açılır', async ({ page }) => {
  const u = await register();
  const tier = async () => (await api('/v1/me', { token: u.token })).json.tier;
  await enter(page);
  yes(page);
  const card = await find(page, u.email);
  await expect(card.locator('#plan')).toContainText('Ücretsiz');
  await card.locator('#tier').selectOption('plus');
  await card.getByRole('button', { name: 'Planı ver' }).click();
  await expect(card.locator('#plan')).toContainText('Premium Plus · hediye');
  expect(await tier()).toBe('plus');
  await card.getByRole('button', { name: 'Hediye planı geri al' }).click();
  await expect(card.locator('#plan')).toContainText('Ücretsiz');
  expect(await tier()).toBe('free');
  await card.getByRole('button', { name: 'Hesabı engelle' }).click();
  await page.getByRole('dialog').getByRole('button', { name: 'Engelle' }).click();
  await expect(card.getByText('engelli', { exact: true })).toBeVisible();
  expect((await api('/v1/account', { token: u.token })).status).toBe(401);
  await card.getByRole('button', { name: 'Engeli kaldır' }).click();
  await expect(card.getByText('engelli', { exact: true })).toHaveCount(0);
  await go(page, 'Güvenlik');
  for (const did of ['Plan verildi · plus · 30 gün', 'Plan geri alındı', 'Hesap engellendi', 'Engel kaldırıldı'])
    await expect(page.locator('#audit tr', { hasText: did }).filter({ hasText: u.email })).toHaveCount(1);
});

test('işlemi olmayan engelli hesap da listede kalır, engeli kaldırılabilir', async ({ page }) => {
  const u = await register();
  sql('UPDATE users SET blocked = 1 WHERE id = ?', u.id);
  sql('DELETE FROM activity WHERE user = ?', `u:${u.id}`);
  await enter(page);
  yes(page);
  await go(page, 'Güvenlik');
  await page.locator(`#act [data-user="${u.id}"]`).getByRole('button', { name: 'Engeli kaldır' }).click();
  await expect.poll(async () => (await api('/v1/auth/login', { body: { email: u.email, password: u.password } })).status).toBe(200);
});

test('mağaza inceleme hesabı kurulur ve girilebilir', async ({ page }) => {
  await enter(page);
  yes(page);
  await go(page, 'Ayarlar');
  await page.getByRole('button', { name: /Oluştur/ }).click();
  const out = page.locator('#revOut b');
  await expect(out).toHaveCount(2);
  const [email, password] = await out.allTextContents();
  const { json } = await api('/v1/auth/login', { body: { email, password } });
  expect((await api('/v1/me', { token: json.token })).json.tier).toBe('plus');
  expect((await api('/v1/sync', { token: json.token })).json.items).toHaveLength(6);
});

test('kullanıcının yazdığı kod panelde çalışmaz', async ({ page }) => {
  // the address pattern allows "<": what a user typed must be shown as text, never run in the owner's browser
  const evil = `<img/src=x/onerror=window.hacked=1>${Date.now()}`;
  const email = `${evil}@example.com`;
  const u = await register({ email });
  makeBusy(u);
  sql('INSERT INTO referrals (invitee, inviter, created, qualified) VALUES (?, ?, 1, 1)', `x-${u.id}`, u.id);
  await report(u, evil);
  await enter(page);
  await expect(page.locator('#queue')).toContainText(evil);
  await go(page, 'Güvenlik');
  await expect(page.locator('#act')).toContainText(email);
  await find(page, email);
  await go(page, 'Özet');
  await expect(page.locator('#sum')).toContainText('Toplam kullanıcı');
  await page.waitForTimeout(300);
  expect(await page.evaluate(() => window.hacked)).toBeUndefined();
});

for (const [name, width, height] of [['iphone-13', 390, 844], ['iphone-17-pro-max', 440, 956]]) {
  for (const colorScheme of ['light', 'dark']) {
    test(`görünüm: ${name} ${colorScheme}`, async ({ page }) => {
      await page.setViewportSize({ width, height });
      await page.emulateMedia({ colorScheme });
      const u = await register();
      makeBusy(u);
      await report(u, `Açıklamada benimle ilgisi olmayan uzun bir cümle vardı ${u.id}`);
      await report(u, `Yanlış renk ${u.id}`, 'other');
      sql('UPDATE reports SET created = unixepoch() - 26 * 3600 WHERE note LIKE ?', `Açıklamada%${u.id}`);
      const used = { srv_recommend: 40, srv_render_full: 9, tryon_done: 6, product_cheap: 12, active_user: 30, trial_outfit: 12, trial_signup: 5 };
      for (let d = 0; d < 30; d++)
        for (const [k, n] of Object.entries(used))
          sql(`INSERT INTO events (day, name, tier, n) VALUES (date('now', ?), ?, 'x', ?) ON CONFLICT DO NOTHING`, `-${d} day`, k, Math.round(n * (1 + Math.sin(d))));
      await enter(page);
      const names = ['Kuyruk', 'Özet', 'Maliyet', 'Kullanıcılar', 'Güvenlik', 'Ayarlar'];
      for (const [i, t] of names.entries()) {
        if (t === 'Kullanıcılar') await find(page, u.email);
        else await go(page, t);
        const open = page.locator('section:not([hidden])');
        await expect(open.locator('.card').first()).toBeVisible();
        await page.waitForLoadState('networkidle');
        if (t === 'Ayarlar') await expect(page.locator('#mTr')).toBeVisible();
        await page.evaluate(() => document.querySelectorAll('section:not([hidden]) details').forEach((x) => { x.open = true; }));
        // nothing is wider than the phone, and everything to tap is at least 44 px high
        expect(await page.evaluate(() => document.documentElement.scrollWidth), t).toBeLessThanOrEqual(width);
        const low = await page.evaluate(() => [...document.querySelectorAll('button, select, input:not([type=checkbox]), summary, label.c')]
          .filter((b) => b.offsetParent && b.getBoundingClientRect().height < 44).map((b) => b.outerHTML.slice(0, 80)));
        expect(low, t).toEqual([]);
        await page.evaluate(() => document.querySelectorAll('section:not([hidden]) details').forEach((x) => { x.open = false; }));
        if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, `admin-${i}-${name}-${colorScheme}.png`), fullPage: true });
      }
    });
  }
}

test('eski gardırop fotoğrafı panelden gizli depoya taşınır; cihazlar aynı fotoğrafı görmeye devam eder', async ({ page, context }) => {
  test.setTimeout(150_000); // the server moves photos once a minute
  const user = await register({ tier: 'plus' });
  const raw = (await photo(page)).split(',')[1];
  const value = JSON.stringify({ photo: raw, cutout: null, clean: null });
  sql("INSERT INTO user_data (user_id, k, v, mtime, rev) VALUES (?, 'p:eski', ?, 1, 2)", user.id, value);
  await api('/v1/sync', { token: user.token, body: { items: [{ k: 'w:eski', v: { id: 'eski', name: 'Eski kazak', type: 'knit', colorHex: '#2F5D8C', createdAt: 1 }, mtime: 1 }] } });
  await enter(page);
  yes(page);
  await go(page, 'Maliyet');
  await expect(page.locator('[data-limit=d1_size]')).toContainText('/ 500 MB');
  await expect(page.locator('[data-limit=r2_size]')).toBeVisible();
  for (const [width, height] of [[390, 844], [440, 956]]) for (const scheme of ['light', 'dark']) {
    await page.setViewportSize({ width, height });
    await page.emulateMedia({ colorScheme: scheme });
    if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, `panel-doluluk-${width}-${scheme}.png`), fullPage: true });
  }
  await go(page, 'Ayarlar');
  await expect(page.locator('#mov')).toContainText('veritabanında');
  if (process.env.E2E_SHOTS) await page.locator('#mov').screenshot({ path: path.join(process.env.E2E_SHOTS, 'panel-tasima.png') });
  await page.getByRole('button', { name: 'Fotoğrafları taşı' }).click();
  await expect(page.locator('#mov')).toContainText('taşınıyor');
  const row = () => sql("SELECT v FROM user_data WHERE user_id=? AND k='p:eski'", user.id)[0].v;
  await expect.poll(row, { timeout: 90_000, intervals: [2000] }).toMatch(/^@/);
  const phone = await context.newPage();
  await seed(phone, { user });
  await open(phone, '/wardrobe');
  await expect.poll(async () => (await saved(phone)).wardrobe.find((w) => w.id === 'eski')?.photoUri?.endsWith(raw)).toBe(true);
});
