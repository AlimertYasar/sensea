// What people agree to, and the app without the permission for AI: nothing may be sent before they said yes.
import { readFileSync } from 'node:fs';
import { DOT, PASSWORD, TEXTS, api, btn, entryFor, expect, newEmail, open, photo, piece, register, saved, seed, sql, tab, test, text, throughWelcome, tickBoxes, toFile } from '../lib/fixtures.mjs';

const account = async (u) => (await api('/v1/account', { token: u.token })).json;
/** An account that said no to AI. */
async function refused(over) {
  const u = await register({ ai: false, ...over });
  await api('/v1/account/consent', { token: u.token, body: { ai: false } });
  u.account = { ...u.account, ...(await account(u)) };
  expect(u.account.ai).toBe(false);
  return u;
}
/** An account from before the separate boxes. */
async function old() {
  const u = await register({ ai: false });
  sql('UPDATE users SET legal_v = NULL WHERE id = ?', u.id);
  u.account = { ...u.account, ...(await account(u)) };
  expect(u.account.legal).toBe(false);
  return u;
}
const pageOf = (page, url) => page.waitForRequest((r) => r.url().endsWith(url) && r.method() === 'POST');

test('kayıt: hiçbir kutu işaretli gelmez, ilk üçü zorunlu, yapay zeka izni isteğe bağlı', async ({ page }) => {
  await seed(page);
  await open(page, '/auth?mode=signup');
  const all = page.getByRole('checkbox').filter({ visible: true });
  await expect(all).toHaveCount(4);
  for (const box of await all.all()) await expect(box).not.toBeChecked();

  const email = newEmail();
  await page.getByLabel('E-posta', { exact: true }).fill(email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  let sent = 0;
  page.on('request', (r) => r.url().endsWith('/v1/auth/register') && r.method() === 'POST' && sent++);
  await btn(page, 'Hesap oluştur').click();
  await expect(text(page, 'Devam etmek için ilk üç kutuyu işaretle.')).toBeVisible();
  expect(sent).toBe(0);
  await tickBoxes(page);
  const body = pageOf(page, '/v1/auth/register');
  await btn(page, 'Hesap oluştur').click();
  expect((await body).postDataJSON()).toMatchObject({ terms: true, notice: true, age: true, version: TEXTS });
  expect((await body).postDataJSON().ai ?? false).toBe(false);
  await throughWelcome(page);
  const u = sql('SELECT legal_v, ai_v FROM users WHERE email = ?', email)[0];
  expect(u).toMatchObject({ legal_v: TEXTS, ai_v: null });
});

test('kayıtta verilen izin bir daha sorulmaz; sürümü ve zamanı saklanır', async ({ page }) => {
  await seed(page);
  await open(page, '/auth?mode=signup');
  const email = newEmail();
  await page.getByLabel('E-posta', { exact: true }).fill(email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await tickBoxes(page, { ai: true });
  await btn(page, 'Hesap oluştur').click();
  await throughWelcome(page);
  await page.getByRole('textbox').filter({ visible: true }).fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  await expect(page).toHaveURL(/\/result\//);
  const { id } = sql('SELECT id FROM users WHERE email = ?', email)[0];
  const rows = sql('SELECT kind, version, given, at FROM consents WHERE user_id = ? ORDER BY kind', id);
  expect(rows.map((r) => r.kind)).toEqual(['age', 'ai', 'notice', 'terms']);
  for (const r of rows) expect(r).toMatchObject({ version: TEXTS, given: 1 });
  expect(Date.now() / 1000 - rows[0].at).toBeLessThan(120);
});

test('izin ilk kombinden önce sorulur; "Şimdi değil" ile duygu elle seçilir, not kombine gitmez', async ({ page }) => {
  const u = await register({ ai: false });
  await seed(page, { user: u });
  await open(page);
  let asked = 0;
  page.on('request', (r) => r.url().endsWith('/v1/recommend') && r.method() === 'POST' && asked++);
  const field = page.getByRole('textbox').filter({ visible: true });
  await field.fill('Bugün çok yorgunum');
  await btn(page, 'Kombinimi oluştur').click();
  await expect(text(page, 'Yapay zekaya izin veriyor musun?')).toBeVisible();
  for (const name of ['Anthropic (Claude)', 'fal.ai']) await expect(text(page, name, { exact: true })).toBeVisible();
  expect(asked, 'nothing leaves before the answer').toBe(0);
  await page.getByTestId('ai-later').click();

  await expect(text(page, 'En fazla 3 duygu seç.')).toBeVisible();
  await expect(field, 'what was written stays, as a note').toHaveValue('Bugün çok yorgunum');
  await expect(btn(page, 'Kombinimi oluştur')).toBeDisabled();
  for (const f of ['happy', 'calm', 'tired', 'sad']) await page.getByTestId(`feeling-${f}`).click();
  await expect(page.getByTestId('feeling-sad'), 'three at most').not.toHaveAttribute('aria-selected', 'true');
  const sent = pageOf(page, '/v1/recommend');
  await btn(page, 'Kombinimi oluştur').click();
  expect((await sent).postDataJSON()).toMatchObject({ emotions: ['happy', 'calm', 'tired'] });
  await expect(page.getByTestId('without-ai')).toBeVisible();
  expect((await account(u)).ai).toBe(false);
  await expect.poll(async () => (await saved(page)).entries[0]).toMatchObject({ text: 'Bugün çok yorgunum', picked: ['happy', 'calm', 'tired'] });
});

test('"İzin ver" kaydedilir ve kombin yazıdan yapılır', async ({ page }) => {
  const u = await register({ ai: false });
  await seed(page, { user: u });
  await open(page);
  await page.getByRole('textbox').filter({ visible: true }).fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi oluştur').click();
  await page.getByTestId('ai-allow').click();
  await expect(page).toHaveURL(/\/result\//);
  await expect(page.getByTestId('without-ai')).toHaveCount(0);
  expect(await account(u)).toMatchObject({ ai: true });
});

test('hesapsız deneme de sorar; izin vermeyen duygusunu seçerek dener', async ({ page }) => {
  await seed(page, { profile: { trialDone: false } });
  await open(page, '/trial');
  await page.getByRole('textbox').filter({ visible: true }).fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi göster').click();
  await page.getByTestId('ai-later').click();
  await page.getByTestId('feeling-happy').click();
  const sent = pageOf(page, '/v1/trial');
  await btn(page, 'Kombinimi göster').click();
  const req = await sent;
  expect(req.postDataJSON().emotions).toEqual(['happy']);
  expect(req.headers()['x-ai-consent']).toBeUndefined();
  await expect(page.getByTestId('without-ai')).toBeVisible({ timeout: 20_000 });
});

test('gerçekçi görsel izin ister ve nedenini söyler', async ({ page }) => {
  const u = await refused({ tier: 'premium' });
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  let drawn = 0;
  await page.route('**/v1/render', (r) => (drawn++, r.abort()));
  await open(page, `/result/${e.id}`);
  const asked = page.waitForEvent('dialog');
  const click = btn(page, 'Gerçekçi görsel oluştur').first().click();
  const dialog = await asked;
  expect(dialog.message()).toContain('Gerçekçi görsel için kombinin tarifini yapay zekaya göndermemiz gerekiyor.');
  await dialog.accept();
  await click;
  await expect(text(page, 'Yapay zekaya izin veriyor musun?')).toBeVisible();
  await page.getByTestId('ai-later').click();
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
  await seed(page, { user: u, wardrobe: [piece({ photoUri: DOT })] });
  await open(page, '/privacy');
  const row = btn(page, /Yapay zeka izni/);
  await expect(row).toHaveText(/Yapay zeka izni: Açık \(\d+ \S+ \d{4}\)/);
  page.once('dialog', (d) => d.accept());
  await row.click();
  await expect(text(page, 'Yapay zeka izni kapatıldı.')).toBeVisible();
  await expect(row).toHaveText(/Yapay zeka izni: Kapalı/);
  expect((await account(u)).ai).toBe(false);
  expect(await api('/v1/render', { token: u.token, body: { outfit: (await entryFor(u)).rec.outfits[0], fit: 'unisex', dominant: 'happy', locale: 'tr' } })).toMatchObject({ status: 403, detail: 'AI_CONSENT_REQUIRED' });
  await row.click();
  await page.getByTestId('ai-allow').click();
  await expect(row).toHaveText(/Açık/);
  expect((await account(u)).ai).toBe(true);
});

test('eski hesaba yeni metinler bir kez çıkar', async ({ page }) => {
  const u = await old();
  await seed(page, { user: u });
  await open(page);
  await expect(text(page, 'Gizlilik metinlerimizi yeniledik')).toBeVisible();
  await page.getByTestId('texts-go').click();
  await expect(text(page, 'Devam etmek için ilk üç kutuyu işaretle.')).toBeVisible();
  await tickBoxes(page);
  await page.getByTestId('texts-go').click();
  await expect(btn(page, 'Kombinimi oluştur')).toBeVisible();
  expect(await account(u)).toMatchObject({ legal: true, ai: null });
  await page.reload();
  await expect(btn(page, 'Kombinimi oluştur')).toBeVisible();
  await expect(text(page, 'Gizlilik metinlerimizi yeniledik')).toHaveCount(0);
});

test('yeni metinleri kabul etmeyen verisini indirebilir ve hesabını silebilir', async ({ page }) => {
  const u = await old();
  await seed(page, { user: u });
  await open(page);
  const file = page.waitForEvent('download');
  await btn(page, 'Verilerimi indir').click();
  expect((await file).suggestedFilename()).toBe('sensea-verilerim.zip');
  page.on('dialog', (d) => d.accept());
  await btn(page, 'Hesabı sil').click();
  await expect.poll(() => sql('SELECT id FROM users WHERE id = ?', u.id).length).toBe(0);
});

test('veriler Profil > Gizlilik ekranından indirilir', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u, { text: 'Bugün indirme günü' });
  await api('/v1/sync', { token: u.token, body: { items: [{ k: `e:${e.id}`, v: e, mtime: Date.now() }] } });
  await seed(page, { user: u });
  await open(page, '/profile');
  await btn(page, /^Gizlilik/).click();
  const file = page.waitForEvent('download');
  await btn(page, 'Verilerimi indir').click();
  const zip = readFileSync(await (await file).path());
  expect(zip.subarray(0, 2).toString()).toBe('PK');
  expect(zip.includes(Buffer.from('.json'))).toBe(true);
});
