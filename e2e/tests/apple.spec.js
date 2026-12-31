// "Apple ile devam et" on the website. Apple's own window can't be opened here: its script is replaced by a stand-in that
// records how it was called, and the API's answer to the token is the one it gives a returning account.
import { createHash } from 'node:crypto';
import { API, WEB } from '../lib/env.mjs';
import { api, btn, expect, open, register, seed, sql, test, text } from '../lib/fixtures.mjs';

const SCRIPT = `window.appleCalls = [];
window.AppleID = { auth: {
  init: (o) => { window.appleInit = o; },
  signIn: () => {
    window.appleCalls.push({ ...window.appleInit });
    return window.appleCancel ? Promise.reject({ error: 'popup_closed_by_user' }) : Promise.resolve({ authorization: { id_token: 'token-from-apple', code: 'code-from-apple' } });
  },
} };`;
const sha = (s) => createHash('sha256').update(s).digest('hex');

/** The sign-up form is the first one a new visitor sees. */
async function openLogin(page) {
  await open(page, '/auth');
  await btn(page, 'Giriş yap').click();
  await expect(page.getByRole('checkbox')).toHaveCount(0); // the consent box belongs to the sign-up form
}

test.beforeEach(async ({ context }) => {
  await context.route(/appleid\.cdn-apple\.com/, (r) => r.fulfill({ contentType: 'text/javascript', body: SCRIPT }));
});

test('Apple ile giriş: pencere dokunur dokunmaz açılır, iPhone’daki hesap web’de açılır', async ({ page }) => {
  const u = await register({ name: 'Deniz' });
  let sent;
  await page.route('**/v1/auth/apple', (r) => {
    sent = r.request().postDataJSON();
    return r.fulfill({ json: { token: u.token, user: { ...u.account, providers: ['apple'] }, created: false } });
  });
  await seed(page, { profile: { trialDone: true } });
  await openLogin(page);
  await page.waitForFunction(() => window.appleInit);
  // Safari blocks a pop-up that does not open straight from the tap
  const direct = await btn(page, 'Apple ile devam et').evaluate((el) => {
    el.click();
    return window.appleCalls.length;
  });
  expect(direct).toBe(1);
  await expect.poll(() => sent?.id_token).toBe('token-from-apple');
  const [call] = await page.evaluate(() => window.appleCalls);
  expect(call).toMatchObject({ clientId: 'com.alimertyasar.sensea.web', usePopup: true, scope: 'name email' });
  expect(call.redirectURI).toBe(`${new URL(page.url()).origin}/`);
  expect(call.nonce, 'Apple gets the hash, the API gets the nonce').toBe(sha(sent.nonce));
  await expect(btn(page, 'Apple ile devam et')).toHaveCount(0, { timeout: 20_000 });
});

test('Apple penceresi kapatılırsa hata çıkmaz, ikinci deneme yeni bir nonce kullanır', async ({ page }) => {
  await seed(page, { profile: { trialDone: true } });
  await openLogin(page);
  await page.waitForFunction(() => window.appleInit);
  await page.evaluate(() => { window.appleCancel = true; });
  for (const n of [1, 2]) {
    await btn(page, 'Apple ile devam et').click();
    await page.waitForFunction((k) => window.appleCalls.length === k && window.appleInit.nonce !== window.appleCalls[k - 1].nonce, n);
    await expect(btn(page, 'Apple ile devam et')).toBeEnabled();
  }
  const [a, b] = await page.evaluate(() => window.appleCalls);
  expect(a.nonce).not.toBe(b.nonce);
  await expect(text(page, /Bir şeyler ters gitti/)).toHaveCount(0);
});

test.describe('hesap silinince Apple bağlantısı', () => {
  /** An account made with Apple, on a server that can end the link. */
  async function appleAccount(page, ends = true) {
    const u = await register();
    sql("INSERT INTO identities (provider, subject, user_id) VALUES ('apple', ?, ?)", u.id, u.id);
    sql("UPDATE users SET providers = 'password,apple' WHERE id = ?", u.id);
    u.account = { ...u.account, providers: ['apple'] };
    await page.route('**/v1/auth/config', async (r) => {
      const res = await r.fetch();
      return r.fulfill({ json: { ...(await res.json()), apple_ends: ends } });
    });
    await seed(page, { user: u });
    return u;
  }
  const gone = async (u) => (await api('/v1/account', { token: u.token })).status;

  test('silmeden önce Apple ile yeniden giriş istenir ve kodu gider', async ({ page }) => {
    const u = await appleAccount(page);
    const said = [];
    page.on('dialog', (d) => (said.push(d.message()), d.accept()));
    let sent;
    await page.route('**/v1/account/delete', (r) => {
      sent = r.request().postDataJSON();
      return r.fulfill({ json: { apple_ended: true } });
    });
    await open(page, '/settings/account');
    await page.waitForFunction(() => window.appleInit);
    await btn(page, /Hesabı sil/).click();
    await expect(btn(page, /^(Giriş yap|Hesap oluştur)$/).first()).toBeVisible();
    expect(sent).toMatchObject({ apple_token: 'token-from-apple', apple_code: 'code-from-apple' });
    expect(sent.apple_nonce).toBeTruthy();
    expect(said).toHaveLength(1);
    expect(said[0]).toMatch(/Apple’ın penceresi bir kez daha açılacak/);
    expect(u.id).toBeTruthy();
  });

  test('Apple penceresi kapatılırsa sorulur, hesap yine silinir ve elle kaldırma yolu yazar', async ({ page }) => {
    const u = await appleAccount(page);
    const said = [];
    page.on('dialog', (d) => (said.push(d.message()), said.length === 2 ? d.dismiss() : d.accept()));
    await open(page, '/settings/account');
    await page.waitForFunction(() => window.appleInit);
    await page.evaluate(() => { window.appleCancel = true; });
    await btn(page, /Hesabı sil/).click();
    await expect.poll(() => said.length).toBe(2);
    expect(await gone(u), 'said no the second time').toBe(200);
    await btn(page, /Hesabı sil/).click();
    await expect.poll(() => said.length).toBe(5);
    expect(said[3]).toMatch(/yine de silinebilir/);
    expect(said[4]).toMatch(/Apple ile Giriş Yap bölümünü aç/);
    await expect.poll(() => gone(u)).toBe(401);
  });

  test('sunucu bağlantıyı kaldıramıyorsa pencere açılmaz, yol söylenir', async ({ page }) => {
    const u = await appleAccount(page, false);
    const said = [];
    page.on('dialog', (d) => (said.push(d.message()), d.accept()));
    await open(page, '/settings/account');
    await btn(page, /Hesabı sil/).click();
    await expect.poll(() => said.length).toBe(2);
    expect(said[1]).toMatch(/Apple ile Giriş Yap bölümünü aç/);
    expect(await page.evaluate(() => window.appleCalls?.length ?? 0)).toBe(0);
    await expect.poll(() => gone(u)).toBe(401);
  });
});

// Apple refuses a return address it doesn't know: each domain must send its own, with the slash at the end.
test.describe('iki alan adı', () => {
  test.use({ serviceWorkers: 'block' }); // outside localhost the site starts its service worker, which skips the stand-ins below
  for (const site of ['https://sensea.style', 'https://sensea-web.onrender.com'])
    test(`Apple dönüş adresi sitenin kendi adresidir: ${site}`, async ({ page }) => {
      await page.route(`${site}/**`, async (r) => r.fulfill({ response: await r.fetch({ url: r.request().url().replace(site, WEB) }) }));
      await page.route(`${API}/**`, async (r) => r.fulfill({ response: await r.fetch() }));
      await seed(page, { profile: { trialDone: true } });
      await open(page, `${site}/auth`);
      await page.waitForFunction(() => window.appleInit);
      expect(await page.evaluate(() => window.appleInit)).toMatchObject({ clientId: 'com.alimertyasar.sensea.web', redirectURI: `${site}/` });
    });
});

for (const [name, size, theme] of [['13', [390, 844], 'light'], ['13', [390, 844], 'dark'], ['17', [440, 956], 'light'], ['17', [440, 956], 'dark']])
  test(`Apple düğmesi görünür: iPhone ${name}, ${theme}`, async ({ page }) => {
    await page.setViewportSize({ width: size[0], height: size[1] });
    await seed(page, { profile: { trialDone: true, appearance: theme } });
    for (const mode of ['login', 'signup']) {
      if (mode === 'login') await openLogin(page);
      else await open(page, '/auth');
      await expect(btn(page, 'Apple ile devam et')).toBeInViewport();
      if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/apple-${mode}-${name}-${theme}.png` });
    }
  });
