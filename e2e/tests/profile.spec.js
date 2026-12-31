// Profile, settings, plans, the account itself and sharing.
import { API } from '../lib/env.mjs';
import { PASSWORD, api, btn, entryFor, expect, grant, open, ready, register, saved, seed, sql, tab, test, text } from '../lib/fixtures.mjs';

test('stil, kesim ve önerilmeyecekler kombine yansır', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page, '/settings/style');
  await page.getByRole('checkbox', { name: /Minimal/ }).click();
  await page.getByRole('checkbox', { name: /Klasik/ }).click();
  await page.getByRole('checkbox', { name: /Sportif/ }).click(); // a fourth: at most three
  await page.getByRole('tab', { name: 'Erkek' }).click();
  await expect.poll(async () => (await saved(page)).profile.fit).toBe('menswear');
  expect((await saved(page)).profile.styles).toHaveLength(3);
  await open(page, '/settings/avoid');
  await btn(page, 'Siyah').or(page.getByRole('checkbox', { name: 'Siyah' })).first().click();
  await expect.poll(async () => (await saved(page)).profile.avoidColors).toHaveLength(1);
  await open(page);
  await page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true }).fill('Mutluyum');
  const asked = page.waitForRequest('**/v1/recommend');
  await btn(page, 'Kombinimi oluştur').click();
  expect((await asked).postDataJSON()).toMatchObject({ fit: 'menswear', prefs: { avoid_colors: ['black'] } });
});

test('dil ve tema değişir, yenileyince kalır', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page, '/profile');
  await btn(page, /^Görünüm/).click();
  await page.getByRole('button', { name: 'Koyu' }).or(page.getByRole('radio', { name: 'Koyu' })).or(page.getByRole('tab', { name: 'Koyu' })).click();
  await expect.poll(async () => (await saved(page)).profile.appearance).toBe('dark');
  await btn(page, /^Dil/).click();
  await page.getByRole('button', { name: 'English' }).or(page.getByRole('radio', { name: 'English' })).or(page.getByRole('tab', { name: 'English' })).click();
  await expect(tab(page, 'journal')).toHaveText('JOURNAL');
  await expect.poll(async () => (await saved(page)).profile.locale).toBe('en');
  await page.reload();
  await ready(page);
  await expect(tab(page, 'journal')).toHaveText('JOURNAL');
  expect((await saved(page)).profile).toMatchObject({ appearance: 'dark', locale: 'en' });
});

test('ad ve şifre değişir', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page, '/settings/account');
  await page.getByLabel('Adın').fill('Umut');
  await page.getByLabel('Adın').blur();
  await expect.poll(async () => (await api('/v1/sync', { token: u.token })).json.items.find((i) => i.k === 'profile')?.v?.name).toBe('Umut');
  await btn(page, /Şifreyi değiştir/).click();
  await page.getByLabel('Mevcut şifre').fill('yanlis-sifre');
  await page.getByLabel('Yeni şifre').fill('yeni-sifre-22');
  await btn(page, 'Kaydet').click();
  await expect(text(page, 'E-posta ya da şifre hatalı.')).toBeVisible();
  await page.getByLabel('Mevcut şifre').fill(PASSWORD);
  await btn(page, 'Kaydet').click();
  await expect(text(page, 'Şifren değişti.')).toBeVisible();
  expect((await api('/v1/auth/login', { body: { email: u.email, password: 'yeni-sifre-22' } })).status).toBe(200);
});

test('Apple ile açılan hesap şifreyi yeniden giriş yaparak belirler', async ({ page, context }) => {
  await context.route(/appleid\.cdn-apple\.com/, (r) => r.fulfill({
    contentType: 'text/javascript',
    body: "window.AppleID = { auth: { init: () => {}, signIn: () => (window.appleCancel ? Promise.reject({ error: 'popup_closed_by_user' }) : Promise.resolve({ authorization: { id_token: 'token-from-apple' } })) } };",
  }));
  const u = await register();
  sql("UPDATE users SET pw='', providers='apple' WHERE id=?", u.id);
  sql('INSERT INTO identities (provider, subject, user_id) VALUES (?, ?, ?)', 'apple', `apple-${u.id}`, u.id);
  expect((await api('/v1/account/password', { token: u.token, body: { password: 'yeni-sifre-22' } })).json.detail).toBe('PROVE_FIRST');
  u.account = (await api('/v1/account', { token: u.token })).json;
  await seed(page, { user: u });
  await open(page, '/settings/account');
  await btn(page, 'Şifre belirle').click();
  await expect(page.getByLabel('Mevcut şifre')).toHaveCount(0);
  await expect(btn(page, 'Kaydet')).toHaveCount(0);
  const apple = btn(page, 'Apple ile devam et');
  await expect(apple).toBeDisabled(); // no password typed yet
  await page.getByLabel('Yeni şifre').fill('yeni-sifre-22');
  await page.evaluate(() => { window.appleCancel = true; });
  await apple.click();
  await expect(apple).toBeEnabled();
  let sent; // the API can't check a made-up token: only what is sent, and what the screen does with a yes
  await page.route('**/v1/account/password', (r) => {
    sent = r.request().postDataJSON();
    return r.fulfill({ status: 204 });
  });
  await page.evaluate(() => { window.appleCancel = false; });
  await apple.click();
  await expect(text(page, 'Şifren değişti.')).toBeVisible();
  expect(sent).toMatchObject({ password: 'yeni-sifre-22', provider: 'apple', id_token: 'token-from-apple' });
  expect(sent.nonce).toBeTruthy();
});

test('çıkış yapınca bu cihazda kayıt kalmaz, hesapta kalır', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  page.on('dialog', (d) => d.accept());
  await open(page, '/settings/account');
  await expect(btn(page, 'Senkron')).toContainText('güncel', { timeout: 15_000 });
  await btn(page, /Çıkış yap/).click();
  await expect(btn(page, 'Giriş yap').first()).toBeVisible();
  await expect.poll(async () => (await saved(page)).entries.length).toBe(0);
  const { json } = await api('/v1/auth/login', { body: { email: u.email, password: PASSWORD } });
  expect((await api('/v1/sync', { token: json.token })).json.items.some((i) => i.k === `e:${e.id}` && i.v)).toBe(true);
});

test('hesap silinir', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u, entries: [await entryFor(u)] });
  page.on('dialog', (d) => d.accept());
  await open(page, '/settings/account');
  await btn(page, /Hesabı sil/).click();
  await expect(btn(page, /^(Giriş yap|Hesap oluştur)$/).first()).toBeVisible();
  expect((await api('/v1/auth/login', { body: { email: u.email, password: PASSWORD } })).status).toBe(401);
  await expect.poll(async () => (await saved(page)).entries.length).toBe(0);
});

test('yardım: sorular açılır, iletişim adresi görünür', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page, '/profile');
  await btn(page, /Yardım ve iletişim/).click();
  await btn(page, /Aboneliğimi nasıl iptal ederim/).click();
  await expect(text(page, /Google Play > Ödemeler ve abonelikler/)).toBeVisible();
  await expect(text(page, 'help@example.com')).toBeVisible();
});

test('gizlilik: veri başvurusu ve destek adresleri ayrı görünür', async ({ page }) => {
  await seed(page, { user: await register() });
  await open(page, '/privacy');
  await expect(text(page, 'kvkk@sensea.style')).toBeVisible();
  await expect(text(page, 'help@example.com')).toBeVisible();
});

test('planlar: ödeme ekranında koşullar ve geri yükleme var; plan değişince açılır', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page, '/wardrobe');
  await btn(page, /Premium Plus’a geç/).click();
  await expect(text(page, /otomatik yenilenir/).first()).toBeVisible();
  await expect(page.getByRole('link', { name: 'Kullanım Koşulları' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Gizlilik' })).toBeVisible();
  const answer = page.waitForEvent('dialog');
  void btn(page, 'Satın alımları geri yükle').click();
  const dialog = await answer;
  expect(dialog.message()).toBe('Geri yüklenecek aktif bir abonelik bulunamadı.');
  await dialog.accept();
  await btn(page, 'Kapat').click();
  await page.waitForURL('**/wardrobe'); // closing goes back in the history; a reload before that is lost
  grant(u, 'plus');
  await page.reload();
  await ready(page);
  await expect(text(page, /Henüz parça yok/)).toBeVisible({ timeout: 15_000 });
});

test('ödeme ekranı yenilenince de kapatılabilir', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u });
  for (const path of ['/paywall', '/paywall?offer=trial', '/privacy']) {
    await open(page, path);
    await btn(page, 'Kapat').click();
    await expect(tab(page, 'index'), path).toBeVisible();
  }
});

test('arkadaşlara sor: bağlantı açılır, oy verilir, sonuç uygulamada görünür', async ({ page, context, browser }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  const u = await register();
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, 'Arkadaşlarına sor').click();
  await expect(text(page, 'Kopyalandı')).toBeVisible();
  const url = await page.evaluate(() => navigator.clipboard.readText());
  expect(url).toMatch(new RegExp(`^${API}/s/`));

  for (const [vote, net] of [['Giysin', '10.9.0.1'], ['Bence olmamış', '10.9.0.2']]) {
    const friend = await browser.newContext({ extraHTTPHeaders: { 'True-Client-IP': net } });
    const p = await friend.newPage();
    await p.goto(url);
    await expect(p.getByText('Deniz bugün')).toBeVisible();
    await expect(p.getByText(e.rec.outfits[0].title), 'the title is not shown on purpose').toHaveCount(0);
    await p.getByRole('button', { name: vote }).click();
    await expect(p.getByText('Oyun iletildi, teşekkürler!')).toBeVisible();
    await expect(p.getByRole('link', { name: 'Sen de dene' })).toHaveAttribute('href', /\?ref=/);
    await p.reload();
    await expect(p.locator('#res'), 'one vote each: the result opens at once').toBeVisible();
    await friend.close();
  }
  await page.reload();
  await ready(page);
  await expect(page.getByLabel(/Giysin %50, 1 oy\. Bence olmamış %50, 1 oy/)).toBeVisible();
});

test('süresi dolmuş oylama bağlantısı yenisiyle değişir', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  const u = await register();
  const e = { ...(await entryFor(u)), shares: { 0: 'silinmis1' } };
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, /Arkadaşlarına sor|Tekrar paylaş/).click();
  await expect(text(page, 'Kopyalandı')).toBeVisible();
  const url = await page.evaluate(() => navigator.clipboard.readText());
  expect((await fetch(url)).status).toBe(200);
});

test('iki cihaz: birinde yapılan diğerinde görünür', async ({ page, browser }) => {
  const u = await register();
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, 'Kaydet').click();
  await expect.poll(async () => (await api('/v1/sync', { token: u.token })).json.items.find((i) => i.k === `e:${e.id}`)?.v?.favorite).toBe(0);

  const phone2 = await (await browser.newContext()).newPage();
  await seed(phone2, { user: u });
  await open(phone2, '/saved');
  await expect(phone2.getByRole('tab', { name: 'Kaydedilenler 1' })).toBeVisible({ timeout: 15_000 });
  phone2.on('dialog', (d) => d.accept());
  await open(phone2, `/result/${e.id}`);
  await btn(phone2, /Bu girişi sil/).click();
  await expect.poll(async () => (await api('/v1/sync', { token: u.token })).json.items.find((i) => i.k === `e:${e.id}`)?.v).toBeNull();

  await open(page, '/saved');
  await expect(text(page, /Henüz kombinin yok/), 'deleted on the other phone').toBeVisible({ timeout: 15_000 });
  await phone2.context().close();
});
