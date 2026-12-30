// Inviting a friend: the invite screen, the link's page, the code at sign-up and later, the confirmed address, and the panel.
// Set E2E_SHOTS=<folder> to keep a picture of every state (both phones, both themes).
import path from 'node:path';
import { createHash, randomUUID } from 'node:crypto';
import { PASSWORD, api, btn, entryFor, expect, inviteCounts, newEmail, open, register, seed, sql, test, text, throughWelcome, tickBoxes, used } from '../lib/fixtures.mjs';

const { E2E_SHOTS } = process.env;
const HOW = 'Arkadaşın iki farklı gün kombin oluşturunca davetin sayılır.';
const IMAGES = 'İlk 10 davetin her birinde ikiniz de 2 ek görsel kazanırsınız.';
const PROMISE = 'İki farklı gün kombin oluşturursan 2 ek görsel kazanırsın. Arkadaşının ilk 10 daveti için geçerlidir.';

const invite = async (u, headers) => (await api('/v1/invite', { token: u.token, headers })).json;
const me = async (u) => (await api('/v1/me', { token: u.token })).json;
/** n friends of `host` whose invites counted. */
async function counted(host, n) {
  const { code } = await invite(host);
  const out = [];
  for (let i = 0; i < n; i++) {
    out.push(await register({ invite: code }));
    await inviteCounts(out[i]);
  }
  return out;
}
const field = (page) => page.getByLabel('Davet kodu (isteğe bağlı)');

test('davet ekranı: kod kopyalanır, paylaşım yazısında kod ve bağlantı var', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await context.addInitScript(() => Object.defineProperty(Navigator.prototype, 'share', { value: undefined, configurable: true }));
  const u = await register();
  const { code } = await invite(u);
  await seed(page, { user: u });
  await open(page, '/profile');
  await btn(page, 'Arkadaşlarını davet et').click();
  await expect(page.getByRole('heading', { name: 'Sen de kazan, arkadaşın da' })).toBeVisible();
  await expect(text(page, `${HOW} ${IMAGES}`)).toBeVisible();
  await expect(text(page, 'Sıradaki ödül: 1 ay Premium')).toBeVisible();
  await expect(text(page, '0 / 3')).toBeVisible();
  await btn(page, 'Kopyala').click();
  await expect(text(page, 'Kopyalandı')).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(code);
  await btn(page, 'Paylaş').click();
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText())).toMatch(new RegExp(`Davet kodum: ${code}\\. Bağlantı: .*/\\?ref=${code}$`));
});

test('davetlerin durumu ve nedeni görünür, arkadaşın kim olduğu görünmez', async ({ page }) => {
  const host = await register();
  const { code } = await invite(host);
  const [done] = await counted(host, 1);
  const none = await register({ invite: code });
  const one = await register({ invite: code });
  sql('UPDATE referrals SET days = 1 WHERE invitee = ?', one.id);
  const mail = await register({ invite: code });
  sql('UPDATE referrals SET days = 2 WHERE invitee = ?', mail.id);
  const net = await register({ invite: code });
  sql('UPDATE referrals SET days = 2 WHERE invitee = ?', net.id);
  sql('UPDATE users SET email_verified = 1 WHERE id = ?', net.id);
  const no = await register({ invite: code });
  sql('UPDATE referrals SET days = 2, refused = 1 WHERE invitee = ?', no.id);
  await seed(page, { user: host });
  await open(page, '/settings/invite');
  for (const line of [
    'İkiniz de 2 ek görsel kazandınız.', 'Henüz kombin oluşturmadı.', 'Başka bir gün bir kombin daha oluşturunca sayılacak.', 'E-postasını doğrulayınca sayılacak.',
    'Aynı ağdan günde bir davet sayılır. Bu, sırası gelince sayılacak.', 'Bu davet sayılma koşullarını karşılamıyor.', '2 ek görselin var. Normal hakkın bitince kullanılır, süresi dolmaz.',
  ]) await expect(text(page, line)).toBeVisible();
  await expect(text(page, 'Sayıldı', { exact: true })).toHaveCount(1);
  await expect(text(page, 'Katıldı', { exact: true })).toHaveCount(5);
  const all = await page.locator('body').innerText();
  for (const f of [done, none, one, mail, net, no]) expect(all).not.toContain(f.email);
});

test('bağlantı sayfası: kod görünür, kayıtta dolu gelir, davet sayılır', async ({ page }) => {
  const host = await register();
  const { code } = await invite(host);
  await seed(page);
  await open(page, `/?ref=${code}`);
  await expect(page.getByRole('heading', { name: 'Arkadaşın seni Sensea’ya davet etti' })).toBeVisible();
  await expect(text(page, code, { exact: true })).toBeVisible();
  await expect(text(page, PROMISE)).toBeVisible();
  await expect(btn(page, 'Kopyala')).toBeVisible();
  await expect(btn(page, /App Store|Google Play/), 'not in the stores yet').toHaveCount(0);
  await btn(page, 'Tarayıcıda devam et').click();
  await expect(field(page)).toHaveValue(code);
  await expect(text(page, PROMISE)).toBeVisible();
  await page.getByLabel('E-posta', { exact: true }).fill(newEmail());
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await tickBoxes(page);
  await btn(page, 'Hesap oluştur').click();
  await throughWelcome(page);
  expect((await invite(host)).friends).toMatchObject([{ n: 1, counted: false, why: 'none' }]);
});

test('geçersiz kod kaydı engellemez; mesaj hangi koddan olursa olsun aynı', async ({ page }) => {
  const gone = await register();
  const { code } = await invite(gone);
  expect((await api('/v1/account/delete', { token: gone.token, body: {} })).status).toBe(204);
  await seed(page);
  await open(page);
  for (const dead of [code, 'ZZZZZZ']) {
    await field(page).fill(dead);
    await expect(text(page, 'Bu davet kodu artık geçerli değil. Kayda devam edebilirsin.')).toBeVisible();
    await field(page).fill('');
    await expect(text(page, 'Bu davet kodu artık geçerli değil. Kayda devam edebilirsin.')).toHaveCount(0);
  }
  await field(page).fill(code);
  await page.getByLabel('E-posta', { exact: true }).fill(newEmail());
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await tickBoxes(page);
  await btn(page, 'Hesap oluştur').click();
  await throughWelcome(page);
});

test('silinmiş kodun bağlantısı: söylenir, vaat yok, devam edilir', async ({ page }) => {
  await seed(page);
  await open(page, '/?ref=ZZZZZZ');
  await expect(text(page, 'Bu davet kodu artık geçerli değil.')).toBeVisible();
  await expect(text(page, 'ek görsel')).toHaveCount(0);
  await btn(page, 'Tarayıcıda devam et').click();
  await expect(field(page)).toBeVisible();
});

test('Yapıştır yalnızca basınca okur; bütün mesajdan kodu alır', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  const { code } = await invite(await register());
  await seed(page);
  await page.addInitScript(() => {
    window.reads = 0;
    const real = navigator.clipboard.readText.bind(navigator.clipboard);
    navigator.clipboard.readText = () => (window.reads++, real());
  });
  await open(page);
  await page.evaluate((c) => navigator.clipboard.writeText(`Davet kodum: ${c}. Bağlantı: sensea.style/?ref=${c}`), code);
  await expect(field(page)).toHaveValue('');
  expect(await page.evaluate(() => window.reads)).toBe(0);
  await btn(page, 'Yapıştır').click();
  await expect(field(page)).toHaveValue(code);
  await page.evaluate(() => navigator.clipboard.writeText('yarın görüşelim mi?'));
  await btn(page, 'Yapıştır').click();
  await expect(text(page, 'Kodu yapıştıramadık. Elle yazabilirsin.')).toBeVisible();
  await expect(field(page)).toHaveValue(code);
});

test('unutulan kod ilk 7 günde bir kez eklenir', async ({ page }) => {
  const host = await register();
  const { code } = await invite(host);
  const u = await register();
  const own = (await invite(u)).code;
  await seed(page, { user: u });
  await open(page, '/settings/invite');
  await expect(text(page, 'Bir davet kodun mu var? 7 gün içinde ekleyebilirsin.')).toBeVisible();
  await btn(page, 'Kodu ekle').click();
  await field(page).fill(own);
  await btn(page, 'Kodu ekle').click();
  await expect(text(page, 'Bu senin kodun. Arkadaşının kodunu yaz.')).toBeVisible();
  await field(page).fill(code);
  await btn(page, 'Kodu ekle').click();
  await expect(text(page, 'Kod eklendi.')).toBeVisible();
  await expect(btn(page, 'Kodu ekle')).toHaveCount(0);
  expect((await invite(host)).invited).toBe(1);

  const late = await register();
  sql('UPDATE users SET created = created - 700000 WHERE id = ?', late.id);
  expect((await api('/v1/invite/code', { token: late.token, body: { code } })).detail).toBe('INVITE_LATE');
});

test('hediyesi bekleyen arkadaş e-postasını doğrular', async ({ page }) => {
  const host = await register();
  const friend = await register({ invite: (await invite(host)).code });
  sql('UPDATE referrals SET days = 2 WHERE invitee = ?', friend.id);
  // the test server has no mail key, so the row is switched on here and the code is written into the table
  await page.route('**/v1/account', async (route) => {
    const r = await route.fetch();
    await route.fulfill({ response: r, json: { ...(await r.json()), verify_email: true } });
  });
  await page.route('**/v1/account/email', async (route) => {
    if (route.request().postDataJSON()?.code) return route.continue();
    sql('INSERT OR REPLACE INTO resets (email, code, expires, tries) VALUES (?, ?, ?, 0)', `verify:${friend.id}`, createHash('sha256').update('123456').digest('hex'), Math.floor(Date.now() / 1000) + 600);
    return route.fulfill({ json: { account: { ...friend.account, verify_email: true } } });
  });
  await seed(page, { user: friend });
  await open(page, '/profile');
  await btn(page, 'Davet hediyen için e-postanı doğrula').click();
  await expect(text(page, 'Sana 6 haneli bir kod gönderdik.')).toBeVisible();
  await page.getByLabel('6 haneli kod').fill('999999');
  await btn(page, 'Doğrula', { exact: true }).click();
  await expect(text(page, 'Kod yanlış ya da süresi dolmuş.')).toBeVisible();
  await page.getByLabel('6 haneli kod').fill('123456');
  await btn(page, 'Doğrula', { exact: true }).click();
  await expect(text(page, 'E-postan doğrulandı.')).toBeVisible();
  expect((await me(friend)).extra_images).toBe(2);
  expect((await invite(host)).qualified).toBe(1);
});

test('haftalık görsel bitince küçük davet satırı çıkar; ek görsel varsa çizilir', async ({ page }) => {
  const u = await register();
  used(u, 'render_week', 1);
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, 'Gerçekçi görsel oluştur').click();
  await btn(page, 'Arkadaşını davet et, ikiniz de 2 ek görsel kazanın').click();
  await expect(page.getByRole('heading', { name: 'Sen de kazan, arkadaşın da' })).toBeVisible();
  await open(page, '/paywall');
  await expect(text(page, 'Arkadaşını davet et, ikiniz')).toHaveCount(0);

  await counted(u, 1);
  await open(page, `/result/${e.id}`);
  await btn(page, 'Gerçekçi görsel oluştur').click();
  await expect(text(page, '1 ek görselin kaldı')).toBeVisible();
  expect((await me(u)).extra_images).toBe(1);
});

test('aynı telefon bir kez, davet edenin telefonu hiç sayılmaz; cihaz yalnızca davet ekranında gider', async ({ page }) => {
  const mine = randomUUID();
  const theirs = randomUUID();
  const host = await register();
  await page.addInitScript((v) => localStorage.setItem('sensea.test.device', v), mine);
  const sent = [];
  page.on('request', (r) => r.headers()['x-device-id'] && sent.push(new URL(r.url()).pathname));
  await seed(page, { user: host });
  await open(page, '/settings/invite');
  await expect(text(page, 'Sıradaki ödül')).toBeVisible();
  await open(page, '/profile');
  expect(new Set(sent)).toEqual(new Set(['/v1/invite']));
  const { code } = await invite(host);
  for (const device of [mine, theirs, theirs]) {
    const r = await api('/v1/auth/register', { headers: { 'X-Device-Id': device }, body: { email: newEmail(), password: PASSWORD, name: '', terms: true, notice: true, ai: true, version: '2027-01-01', ai_version: '2026-12-30', invite: code } });
    await inviteCounts({ id: r.json.user.id, token: r.json.token, account: r.json.user });
  }
  expect((await invite(host)).friends.map((f) => f.why)).toEqual(['no', null, 'no']);
});

test('hesap silme onayında davetin de biteceği yazar', async ({ page }) => {
  await seed(page, { user: await register() });
  await open(page, '/settings/account');
  let said = '';
  page.once('dialog', (d) => {
    said = d.message();
    return d.dismiss();
  });
  await btn(page, 'Hesabı sil').click();
  await expect.poll(() => said).toContain('Davet kodun hemen geçersiz olur. Davetlerin, ek görsellerin ve bekleyen ödüllerin silinir; yeniden hesap açarsan geri gelmez.');
});

// The states of the screen, as pictures and for text that sticks out
const SIZES = { iphone13: { width: 390, height: 844 }, 'iphone17-pro-max': { width: 440, height: 956 } };
for (const [device, viewport] of Object.entries(SIZES))
  for (const appearance of ['light', 'dark'])
    test(`davet görünümleri: ${device} ${appearance}`, async ({ browser }) => {
      test.setTimeout(180_000);
      for (const locale of ['tr', 'en']) {
        const start = await register();
        const { code } = await invite(start);
        const busy = await register();
        await counted(busy, 2);
        const more = async (sets) => {
          const f = await register({ invite: (await invite(busy)).code });
          for (const [k, v] of Object.entries(sets)) sql(`UPDATE referrals SET ${k} = ? WHERE invitee = ?`, v, f.id);
        };
        await more({ days: 1 });
        await more({ days: 2 });
        const full = await register({ tier: 'plus' });
        await counted(full, 10);
        const spent = await register();
        used(spent, 'render_week', 1);
        const e = await entryFor(spent);
        const shot = async (name, opts, url, then) => {
          const context = await browser.newContext({ viewport, reducedMotion: 'reduce', hasTouch: true, deviceScaleFactor: E2E_SHOTS ? 2 : 1 });
          const page = await context.newPage();
          await seed(page, { ...opts, profile: { ...opts.profile, locale, appearance } });
          await open(page, url);
          await then?.(page);
          await page.waitForTimeout(500);
          if (E2E_SHOTS) await page.screenshot({ path: path.join(E2E_SHOTS, `${name}-${device}-${appearance}-${locale}.png`) });
          expect(await page.evaluate(() => document.documentElement.scrollWidth), name).toBeLessThanOrEqual(viewport.width + 1);
          await context.close();
        };
        const tr = locale === 'tr';
        await shot('yeni', { user: start }, '/settings/invite', (p) => btn(p, tr ? 'Kodu ekle' : 'Add code').click());
        await shot('liste', { user: busy }, '/settings/invite', (p) => expect(text(p, '2 / 3')).toBeVisible());
        await shot('bitti', { user: full }, '/settings/invite', (p) => expect(text(p, tr ? 'Bekleyen ödülün var' : 'A reward is waiting').first()).toBeVisible());
        await shot('baglanti', {}, `/?ref=${code}`, (p) => expect(text(p, tr ? 'İki farklı gün' : 'Make outfits')).toBeVisible());
        await shot('kayit', {}, '/auth', async (p) => {
          const f = p.getByLabel(tr ? 'Davet kodu (isteğe bağlı)' : 'Invite code (optional)');
          await f.fill(code);
          await expect(text(p, tr ? 'İki farklı gün' : 'Make outfits')).toBeVisible();
          await f.scrollIntoViewIfNeeded();
        });
        await shot('gorsel-bitti', { user: spent, entries: [e] }, '/paywall?images=out', (p) => expect(text(p, tr ? 'Arkadaşını davet et, ikiniz' : 'Invite a friend and you both')).toBeVisible());
        await shot('dogrulama', { user: { ...start, account: { ...start.account, verify_email: true } } }, '/profile', async (p) => {
          await p.route('**/v1/account', async (route) => {
            const r = await route.fetch();
            await route.fulfill({ response: r, json: { ...(await r.json()), verify_email: true } });
          });
          await p.route('**/v1/account/email', (route) => route.fulfill({ json: { account: { ...start.account, verify_email: true } } }));
          await p.reload();
          await btn(p, tr ? /Davet hediyen/ : /Confirm your email/).click();
          await expect(text(p, tr ? 'Sana 6 haneli' : 'We’ve sent you')).toBeVisible();
        });
      }
    });
