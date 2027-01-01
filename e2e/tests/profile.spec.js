// Profile, settings, plans, the account itself and sharing.
import { API } from '../lib/env.mjs';
import { DAY, PASSWORD, api, btn, entryFor, expect, grant, open, ready, register, saved, seed, sql, tab, test, text, used } from '../lib/fixtures.mjs';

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
  await page.getByRole('tab', { name: 'Koyu' }).click();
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

/** What /v1/me answers, on top of a Plus account's plain values. */
const mockMe = (page, over = {}) =>
  page.route(/\/v1\/me$/, (r) => r.fulfill({ json: {
    tier: 'plus', daily_left: null, renders_left: 42, tags_left: 400, products_left: 51, product_credits: 0, tryons_left: 42,
    renders_limit: 60, products_limit: 60, renews_at: new Date(new Date().getFullYear() + 1, 0, 12, 12) / 1000, ends_at: null, invite_offer: true, ...over,
  } }));
const left = (page, kind) => page.getByTestId(`left-${kind}`);

test('profil: bir duyguya dokununca cümle değişir, ışık söner ve aynı yerden geri gelir', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  const felt = ['calm', 'happy', 'calm', 'happy', 'calm', 'angry'];
  const entries = felt.map((dominant, i) => ({ ...e, id: `f${i}`, createdAt: Date.now() - i * DAY, rec: { ...e.rec, dominant } }));
  await seed(page, { user: u, entries });
  await open(page, '/profile');
  await expect(text(page, 'Son 30 günde en çok sakindin')).toBeVisible();
  const light = () => page.locator('canvas').filter({ visible: true }).first().evaluate((c) => c.toDataURL());
  const whole = await light();
  const happy = btn(page, 'Mutlu', { exact: true });
  await happy.click();
  await expect(happy).toHaveAttribute('aria-pressed', 'true');
  await expect(text(page, 'Son 30 günde 2 kez mutluydun')).toHaveAttribute('aria-live', 'polite');
  expect(await light()).not.toBe(whole);
  await btn(page, 'Sinirli', { exact: true }).click();
  await expect(happy).toHaveAttribute('aria-pressed', 'false');
  await expect(text(page, 'Son 30 günde 1 kez sinirliydin')).toBeVisible();
  await btn(page, 'Sinirli', { exact: true }).click();
  await expect(text(page, 'Son 30 günde en çok sakindin')).toBeVisible();
  await expect.poll(light, { message: 'the light was only dimmed, not drawn anew' }).toBe(whole);
});

test('profil: hiç kaydı olmayan ilk ışığını Bugün’de yakar, eski kaydı olan yenisini', async ({ page, browser }) => {
  const u = await register();
  await seed(page, { user: u });
  await open(page, '/profile');
  await expect(text(page, 'Her duygu kaydın buraya bir ışık ekler')).toBeVisible();
  await btn(page, 'İlk ışığını yak').click();
  await expect(page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true })).toBeFocused();

  const p = await (await browser.newContext()).newPage();
  const old = await register();
  await seed(p, { user: old, entries: [await entryFor(old, { daysAgo: 40 })] });
  await open(p, '/profile');
  await expect(text(p, 'Son 30 günde duygu kaydın yok')).toBeVisible();
  await expect(btn(p, 'Yeni bir ışık yak')).toBeVisible();
  await p.context().close();
});

test('profil: ücretsiz planda bugünkü kombin ve haftalık görsel, sunucudan', async ({ page }) => {
  const u = await register();
  used(u, 'recommend_day', 1);
  await seed(page, { user: u });
  await open(page, '/profile');
  await expect(text(page, 'Ücretsiz plan')).toBeVisible();
  await expect(left(page, 'outfitsToday')).toContainText('2kombin, bugün');
  await expect(page.getByRole('progressbar', { name: 'kombin, bugün' })).toHaveAttribute('aria-valuemax', '3');
  await expect(left(page, 'imagesWeek')).toContainText('görsel, bu hafta');
  await expect(text(page, /yenilenir|bitiyor/)).toHaveCount(0);
  await expect(btn(page, /Arkadaşını davet et.*İkiniz de ek görsel kazanın/)).toBeVisible();
  await btn(page, 'Planları gör').click();
  await page.waitForURL('**/paywall');
});

test('profil: Plus panelinde iki hak ve tarih; süresiz hediyede tarih yok', async ({ page, browser }) => {
  const u = await register({ tier: 'plus' });
  await mockMe(page, { renders_left: 64 });
  await seed(page, { user: u });
  await open(page, '/profile');
  await expect(text(page, '12 Ocak’ta yenilenir')).toBeVisible();
  await expect(left(page, 'images')).toContainText('64görsel hakkın kaldı');
  await expect(page.getByRole('progressbar', { name: 'görsel hakkın kaldı' }), 'extras never pass the end').toHaveAttribute('aria-valuenow', '60');
  await expect(left(page, 'products')).toContainText('51stüdyo fotoğrafı kaldı');
  await btn(page, 'Yönet').click();
  await page.waitForURL('**/paywall');

  const p = await (await browser.newContext()).newPage(); // the real answer
  await seed(p, { user: u });
  await open(p, '/profile');
  await expect(left(p, 'images')).toContainText('60');
  await expect(text(p, /yenilenir|bitiyor/)).toHaveCount(0);
  await p.context().close();
});

test('profil: davet ödülü yoksa söz verilmez', async ({ page }) => {
  await mockMe(page, { invite_offer: false });
  await seed(page, { user: await register({ tier: 'plus' }) });
  await open(page, '/profile');
  await expect(left(page, 'images')).toContainText('42');
  await expect(btn(page, 'Arkadaşını davet et', { exact: true })).toBeVisible();
  await expect(text(page, 'İkiniz de ek görsel kazanın')).toHaveCount(0);
});

test('profil: haklar okunamazsa plan ve düğme kalır, rakam uydurulmaz; sekmeye dönünce her seferinde sorulmaz', async ({ page }) => {
  let asked = 0;
  await page.route(/\/v1\/me$/, (r) => {
    asked++;
    return r.fulfill({ status: 500, json: { detail: 'x' } });
  });
  await seed(page, { user: await register({ tier: 'plus' }) });
  await open(page, '/profile');
  await expect(page.getByTestId('rights')).toHaveText('Premium PlusYönet');
  await expect(text(page, 'İkiniz de ek görsel kazanın')).toHaveCount(0);
  const before = asked;
  await tab(page, 'journal').click();
  await tab(page, 'profile').click();
  await expect(btn(page, 'Yönet')).toBeVisible();
  await page.waitForTimeout(500);
  expect(asked).toBe(before);
});

test('profil: stil testi açılır, vazgeçince Profil’e döner', async ({ page }) => {
  await seed(page, { user: await register(), profile: { fit: 'menswear' } });
  await open(page, '/profile');
  await btn(page, /Stilini bul/).click();
  await expect(text(page, 'Kombinlerini hangi bölümden kuralım?')).toBeVisible();
  await btn(page, 'Devam').click();
  for (let i = 0; i < 16; i++) {
    const was = await page.getByRole('img', { name: /./ }).first().getAttribute('aria-label').catch(() => null);
    await page.getByRole('button', { name: 'Giyerim' }).click();
    if (i < 15) await expect.poll(() => page.getByRole('img', { name: /./ }).first().getAttribute('aria-label')).not.toBe(was);
  }
  await expect(text(page, 'Senin stilin')).toBeVisible();
  await btn(page, 'Kaydet').click();
  await expect(tab(page, 'profile')).toHaveCount(1); // not a second menu over the first
  await expect(tab(page, 'profile')).toBeVisible();
  await expect(btn(page, /Stilini bul/)).toHaveCount(0);
  await expect.poll(async () => (await saved(page)).profile.styles.length).toBe(3);
  await page.getByTestId(/^style-/).first().click();
  await page.waitForURL('**/settings/style');
});

test('geçmiş Hesap ekranından, onayla temizlenir', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u, entries: [await entryFor(u)] });
  await open(page, '/profile');
  await expect(btn(page, /Geçmişi temizle/)).toHaveCount(0);
  await btn(page, 'Hesap', { exact: true }).click();
  page.once('dialog', (d) => d.dismiss());
  await btn(page, 'Geçmişi temizle').click();
  expect((await saved(page)).entries).toHaveLength(1);
  page.once('dialog', (d) => d.accept());
  await btn(page, 'Geçmişi temizle').click();
  await expect.poll(async () => (await saved(page)).entries.length).toBe(0);
  await expect(btn(page, 'Geçmişi temizle')).toBeDisabled();
});
