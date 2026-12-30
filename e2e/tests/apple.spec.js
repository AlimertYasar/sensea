// "Apple ile devam et" on the website. Apple's own window can't be opened here: its script is replaced by a stand-in that
// records how it was called, and the API's answer to the token is the one it gives a returning account.
import { createHash } from 'node:crypto';
import { API, WEB } from '../lib/env.mjs';
import { btn, expect, open, register, seed, test, text } from '../lib/fixtures.mjs';

const SCRIPT = `window.appleCalls = [];
window.AppleID = { auth: {
  init: (o) => { window.appleInit = o; },
  signIn: () => {
    window.appleCalls.push({ ...window.appleInit });
    return window.appleCancel ? Promise.reject({ error: 'popup_closed_by_user' }) : Promise.resolve({ authorization: { id_token: 'token-from-apple' } });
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
