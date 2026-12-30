// What people agree to, and the app without the permission for AI: nothing may be sent before they said yes.
import { readFileSync } from 'node:fs';
import { AI, DOT, PASSWORD, TEXTS, api, btn, entryFor, expect, newEmail, open, photo, piece, register, saved, seed, sql, tab, test, text, throughWelcome, tickBoxes, toFile } from '../lib/fixtures.mjs';

const account = async (u) => (await api('/v1/account', { token: u.token })).json;
/** An account that said no to AI. */
async function refused(over) {
  const u = await register({ ai: false, ...over });
  await api('/v1/account/consent', { token: u.token, body: { ai: false } });
  u.account = { ...u.account, ...(await account(u)) };
  expect(u.account.ai).toBe(false);
  return u;
}
async function signUp(page, email) {
  await page.getByLabel('E-posta', { exact: true }).fill(email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await tickBoxes(page);
  await btn(page, 'Hesap oluştur').click();
}
/** "Download my data" asks who it is first. */
async function prove(page) {
  await btn(page, 'Verilerimi indir').click();
  const field = page.getByRole('dialog').getByLabel('Şifre', { exact: true });
  await field.fill('yanlis-sifre');
  await page.getByTestId('data-go').click();
  await expect(text(page, 'Şifre hatalı.')).toBeVisible();
  await field.fill(PASSWORD);
  await page.getByTestId('data-go').click();
}
const pageOf = (page, url) => page.waitForRequest((r) => r.url().endsWith(url) && r.method() === 'POST');

test('kayıt: yalnızca iki kutu, ikisi de boş gelir ve zorunlu', async ({ page }) => {
  await seed(page);
  await open(page, '/auth?mode=signup');
  const all = page.getByRole('checkbox').filter({ visible: true });
  await expect(all).toHaveCount(2);
  for (const box of await all.all()) await expect(box).not.toBeChecked();

  const email = newEmail();
  await page.getByLabel('E-posta', { exact: true }).fill(email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  let sent = 0;
  page.on('request', (r) => r.url().endsWith('/v1/auth/register') && r.method() === 'POST' && sent++);
  await btn(page, 'Hesap oluştur').click();
  await expect(text(page, 'Devam etmek için iki kutuyu da işaretle.')).toBeVisible();
  expect(sent).toBe(0);
  await tickBoxes(page);
  const body = pageOf(page, '/v1/auth/register');
  await btn(page, 'Hesap oluştur').click();
  expect((await body).postDataJSON()).toMatchObject({ terms: true, notice: true, version: TEXTS });
  expect((await body).postDataJSON().ai ?? false).toBe(false);
  await throughWelcome(page);
  const u = sql('SELECT legal_v, ai_v FROM users WHERE email = ?', email)[0];
  expect(u).toMatchObject({ legal_v: TEXTS, ai_v: null });
});

test('hesapsız denemede verilen izin hesapta bir daha sorulmaz; sürümü ve zamanı saklanır', async ({ page }) => {
  await seed(page, { profile: { guestAi: { on: true, v: AI, at: Date.now() - 60_000 } } });
  await open(page, '/auth?mode=signup');
  const email = newEmail();
  await signUp(page, email);
  await throughWelcome(page);
  await page.getByRole('textbox').filter({ visible: true }).fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  await expect(page).toHaveURL(/\/result\//);
  const { id } = sql('SELECT id FROM users WHERE email = ?', email)[0];
  const rows = sql('SELECT kind, version, given, at FROM consents WHERE user_id = ? ORDER BY kind', id);
  expect(rows.map((r) => r.kind)).toEqual(['ai', 'notice', 'terms']);
  for (const r of rows) expect(r).toMatchObject({ version: r.kind === 'ai' ? AI : TEXTS, given: 1 });
  expect(Date.now() / 1000 - rows[0].at, 'the time it was given as a guest').toBeGreaterThan(55);
});

test('hesapsız denemede "Şimdi değil" diyen, hesap açınca kombin isterken yeniden sorulur', async ({ page }) => {
  await seed(page, { profile: { guestAi: { on: false, v: AI, at: Date.now() } } });
  await open(page, '/auth?mode=signup');
  const email = newEmail();
  await signUp(page, email);
  await throughWelcome(page);
  await expect.poll(() => sql('SELECT ai_off FROM users WHERE email = ?', email)[0].ai_off).toBeTruthy();
  await page.getByRole('textbox').filter({ visible: true }).fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  await expect(text(page, 'Kombin oluşturmak için bu izin gerekiyor.')).toBeVisible();
});

test('izin "Kombinimi oluştur"a basınca sorulur; "Şimdi değil" ile kombin oluşmaz, her basışta yeniden sorulur', async ({ page }) => {
  const u = await register({ ai: false });
  await seed(page, { user: u });
  await open(page);
  let asked = 0;
  page.on('request', (r) => r.url().endsWith('/v1/recommend') && r.method() === 'POST' && asked++);
  const field = page.getByRole('textbox').filter({ visible: true });
  await field.fill('Bugün çok yorgunum');
  const title = text(page, 'Kombinini yapay zeka hazırlasın mı?');
  await expect(title, 'not before the button').toHaveCount(0);
  await btn(page, 'Kombinimi oluştur').click();
  await expect(title).toBeVisible();
  await expect(text(page, /yurt dışındaki Anthropic \(Claude\) ve fal\.ai’ye gönderilir/)).toBeVisible();
  await expect(text(page, 'Ayrıntılar')).toBeVisible();
  await expect(text(page, 'Kombin oluşturmak için bu izin gerekiyor.'), 'only after a no').toHaveCount(0);
  await page.getByTestId('ai-later').click();
  await expect(title).toHaveCount(0);
  await expect(field, 'what was written stays').toHaveValue('Bugün çok yorgunum');
  await expect.poll(async () => (await account(u)).ai).toBe(false);

  await btn(page, 'Kombinimi oluştur').click();
  await expect(text(page, 'Kombin oluşturmak için bu izin gerekiyor.')).toBeVisible();
  expect(asked, 'nothing left before a yes').toBe(0);
  await page.getByTestId('ai-allow').click();
  await expect(page).toHaveURL(/\/result\//);
  expect(asked).toBe(1);
});

test('izinsiz parça değiştirilmez ve kombin yeniden oluşturulmaz; pencere yeniden sorar', async ({ page }) => {
  const u = await refused();
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  const calls = [];
  page.on('request', (r) => /v1\/(swap|recommend)$/.test(r.url()) && r.method() === 'POST' && calls.push(r.url()));
  await open(page, `/result/${e.id}`);
  for (const name of [/Değiştir/, /Yeniden oluştur/]) {
    await btn(page, name).first().click();
    await expect(text(page, 'Kombin oluşturmak için bu izin gerekiyor.')).toBeVisible();
    await page.getByTestId('ai-later').click();
    await expect(page.getByTestId('ai-later')).toHaveCount(0);
  }
  expect(calls).toEqual([]);
});

test('"İzin ver" kaydedilir ve kombin yazıdan yapılır', async ({ page }) => {
  const u = await register({ ai: false });
  await seed(page, { user: u });
  await open(page);
  await page.getByRole('textbox').filter({ visible: true }).fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  await page.getByTestId('ai-allow').click();
  await expect(page).toHaveURL(/\/result\//);
  expect(await account(u)).toMatchObject({ ai: true });
});

test('hesapsız deneme de sorar; izin vermeyene kombin yapılmaz, sonradan verirse yapılır', async ({ page }) => {
  await seed(page, { profile: { trialDone: false } });
  await open(page, '/trial');
  let asked = 0;
  page.on('request', (r) => r.url().endsWith('/v1/trial') && r.method() === 'POST' && asked++);
  await page.getByRole('textbox').filter({ visible: true }).fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi göster').click();
  await page.getByTestId('ai-later').click();
  await expect(page.getByTestId('ai-later')).toHaveCount(0);
  expect(asked).toBe(0);
  const sent = pageOf(page, '/v1/trial');
  await btn(page, 'Kombinimi göster').click();
  await page.getByTestId('ai-allow').click();
  expect((await sent).headers()['x-ai-consent']).toBe(AI);
  await expect(btn(page, 'Hesap aç')).toBeVisible({ timeout: 20_000 });
});

test('gerçekçi görsel izin ister ve nedenini söyler', async ({ page }) => {
  const u = await refused({ tier: 'premium' });
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  let drawn = 0;
  await page.route('**/v1/render', (r) => (drawn++, r.abort()));
  await open(page, `/result/${e.id}`);
  await btn(page, 'Gerçekçi görsel oluştur').first().click();
  await expect(text(page, 'Gerçekçi görsel için kombinin tarifini yapay zekaya göndermemiz gerekiyor.')).toBeVisible();
  await expect(text(page, 'Kombinini yapay zeka hazırlasın mı?')).toBeVisible();
  await page.mouse.click(195, 40); // outside the sheet is "not now" too
  await expect(text(page, 'Kombinini yapay zeka hazırlasın mı?')).toHaveCount(0);
  expect(drawn).toBe(0);
});

test('gardırop: izinsiz eklenen parçanın türü elle seçilir, fotoğraf hiçbir yere gitmez', async ({ page }) => {
  const u = await refused({ tier: 'plus' });
  await seed(page, { user: u });
  const calls = [];
  page.on('request', (r) => /wardrobe\/(tag|product|cutout)/.test(r.url()) && calls.push(r.url()));
  await open(page, '/wardrobe/add');
  const chooser = page.waitForEvent('filechooser');
  await btn(page, /Galeriden seç/).click();
  await (await chooser).setFiles(toFile(await photo(page)));
  await expect(text(page, /Kıyafetini tanımak ve fotoğrafını temizlemek için/)).toBeVisible();
  await btn(page, 'Gardıroba ekle').click();
  await expect.poll(async () => (await saved(page)).wardrobe.length).toBe(1);
  expect(calls).toEqual([]);
});

test('izin Profil > Gizlilik ekranından hesap silmeden geri alınır ve yeniden verilir', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await seed(page, { user: u, wardrobe: [piece({ photoUri: DOT })] });
  await open(page, '/privacy');
  const row = btn(page, /Yapay zeka izni/);
  await expect(row).toHaveText(/Yapay zeka izni: Açık \(\d+ \S+ \d{4}\)/);
  page.once('dialog', (d) => d.accept());
  await row.click();
  await expect(text(page, 'Yapay zeka izni kapatıldı.')).toBeVisible();
  await expect(row).toHaveText(/Yapay zeka izni: Kapalı/);
  expect((await account(u)).ai).toBe(false);
  expect(await api('/v1/render', { token: u.token, body: { outfit: e.rec.outfits[0], fit: 'unisex', dominant: 'happy', locale: 'tr' } })).toMatchObject({ status: 403, detail: 'AI_CONSENT_REQUIRED' });
  await row.click();
  await page.getByTestId('ai-allow').click();
  await expect(row).toHaveText(/Açık/);
  expect((await account(u)).ai).toBe(true);
});

test('ödemeden önce hangi özelliklerin izin istediği yazar; izin verilince kalkar', async ({ page }) => {
  await seed(page, { user: await refused() });
  for (const url of ['/paywall', '/paywall?offer=trial']) {
    await open(page, url);
    await expect(text(page, 'Bu özellikler yapay zeka izni ister')).toBeVisible();
  }
  await btn(page, 'Yapay zekaya izin ver').click();
  await page.getByTestId('ai-allow').click();
  await expect(text(page, 'Bu özellikler yapay zeka izni ister')).toHaveCount(0);
});

test('izni geri alan aboneye aboneliğinin sürdüğü yazılır', async ({ page }) => {
  const u = await register({ tier: 'premium' });
  await seed(page, { user: u, tier: 'premium' });
  await open(page, '/privacy');
  let said = '';
  page.once('dialog', (d) => ((said = d.message()), d.accept()));
  await btn(page, /Yapay zeka izni/).click();
  await expect(text(page, /Mağazadan aldığın abonelik sürer/)).toBeVisible();
  expect(said).toContain('Mağazadan aldığın abonelik sürer');
});

test('var olan hesaba yeni metin ekranı çıkmaz', async ({ page }) => {
  const u = await register({ ai: false });
  sql('UPDATE users SET legal_v = NULL WHERE id = ?', u.id); // from before the separate boxes
  await seed(page, { user: u });
  await open(page);
  await expect(btn(page, 'Kombinimi oluştur')).toBeVisible();
  await expect(page.getByRole('checkbox').filter({ visible: true })).toHaveCount(0);
});

test('veriler Profil > Gizlilik ekranından indirilir', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u, { text: 'Bugün indirme günü' });
  await api('/v1/sync', { token: u.token, body: { items: [{ k: `e:${e.id}`, v: e, mtime: Date.now() }] } });
  await seed(page, { user: u });
  await open(page, '/profile');
  await btn(page, /^Gizlilik/).click();
  const file = page.waitForEvent('download');
  await prove(page);
  const zip = readFileSync(await (await file).path());
  expect(zip.subarray(0, 2).toString()).toBe('PK');
  expect(zip.includes(Buffer.from('.json'))).toBe(true);
});
