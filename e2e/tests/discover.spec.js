// Discover: sharing an outfit, finding it from another account, liking, saving, wearing, reporting and taking it down.
import { randomUUID } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { REPO } from '../lib/env.mjs';
import { DOT, api, btn, enterPanel, entryFor, expect, open, piece, register, saved, seed, sql, tab, test, text } from '../lib/fixtures.mjs';

// letters only: seven digits in a row look like a phone number, which Discover refuses
const word = () => `Deneme ${randomUUID().slice(0, 8).replace(/\d/g, (d) => 'ghijklmnop'[d])}`;
const look = (name) => `data:image/webp;base64,${fs.readFileSync(path.join(REPO, 'mobile/assets/looks', `${name}.webp`)).toString('base64')}`;
const LOOK = fs.readdirSync(path.join(REPO, 'mobile/assets/looks')).find((f) => f.startsWith('w-')).replace('.webp', '');

const ITEMS = [
  { slot: 'top', type: 'shirt', name: 'Keten gömlek', color_hex: '#E9DCC3', color_name: 'Krem', own: false },
  { slot: 'bottom', type: 'trousers', name: 'Bol pantolon', color_hex: '#3B4A3F', color_name: 'Koyu yeşil', own: false },
  { slot: 'shoes', type: 'loafers', name: 'Loafer', color_hex: '#5A3A25', color_name: 'Kahverengi', own: false },
];
/** Shares straight through the server. */
async function put(user, title, extra = {}) {
  const r = await api('/v1/discover/share', {
    token: user.token,
    body: { kind: 'outfit', named: false, title, items: ITEMS, emotions: [{ key: 'happy', score: 1 }], styles: ['casual'], occasion: 'everyday', fit: 'womenswear', locale: 'tr', ...extra },
  });
  expect(r.status, r.text).toBe(201);
  return r.json.id;
}
const card = (page, title) => btn(page, new RegExp(`^${title}`));

/** An outfit of the engine with a title no other test has, and a model photo on the device. */
async function outfit(user, title, extra = {}) {
  const e = await entryFor(user, { text: 'Bugün çok mutluyum, annemle Kadıköydeyim', ...extra });
  e.rec.outfits[0].title = title;
  return e;
}

test('paylaş, başka hesapla bul, beğen, kaydet, giy: sayılar paylaşana döner', async ({ page, browser }) => {
  test.setTimeout(90_000);
  const title = word();
  const owner = await register({ name: 'Deniz' });
  const e = await outfit(owner, title, { mode: 'real', renders: { 0: look(LOOK) } });
  await seed(page, { user: owner, entries: [e], profile: { fit: 'womenswear' } });
  await open(page, `/result/${e.id}`);
  const sent = page.waitForRequest((r) => r.url().endsWith('/v1/discover/share'));
  await btn(page, 'Keşfet’te paylaş').click();
  await expect(page.getByRole('radio', { name: /Anonim paylaş/ })).toHaveAttribute('aria-checked', 'true');
  await btn(page, 'Paylaş', { exact: true }).last().click();
  const body = (await sent).postData();
  expect(body).not.toContain('Kadıköy');
  expect(body).not.toContain('"why');
  await expect(text(page, 'Paylaşıldı. Teşekkürler!')).toBeVisible();
  await btn(page, 'Keşfet’te gör').last().click();
  await expect(text(page, 'Senin paylaşımın')).toBeVisible();

  const context = await browser.newContext();
  const p = await context.newPage();
  const other = await register();
  await seed(p, { user: other, profile: { fit: 'womenswear' } });
  await open(p);
  await btn(p, 'Keşfet’i aç').click();
  await card(p, title).click();
  await expect(text(p, 'Anonim paylaşıldı')).toBeVisible();
  await btn(p, /^Beğen, 0/).click();
  await expect(btn(p, /^Beğen, 1/)).toHaveAttribute('aria-pressed', 'true');
  await btn(p, 'Favorilerime ekle').click();
  await expect(text(p, 'Kombinlerim > Kaydedilenler’e eklendi.')).toBeVisible();
  await expect(btn(p, 'Favorilerinde')).toBeVisible();
  await btn(p, 'Bunu giyeceğim').click();
  await expect(text(p, 'Günlüğünde bugüne eklendi.')).toBeVisible();
  await expect(text(p, '1 kişi bunu giyecek')).toBeVisible();

  // one entry for today: saved, without a feeling, with the photo kept on the device
  await expect.poll(async () => (await saved(p)).entries.map((x) => [x.discover?.kind, x.feedback?.[0], x.text, !!x.renders?.[0]])).toEqual([['wear', 'like', '', true]]);
  await open(p, '/saved?tab=saved');
  await expect(card(p, title)).toHaveAttribute('aria-label', /Keşfet’ten/);
  await open(p, '/journal');
  await expect(text(p, 'Duygu kaydı')).toHaveCount(0); // no feeling was recorded
  await context.close();

  await open(page, '/discover/mine');
  for (const n of ['Beğeni: 1', 'Kaydetme: 1', 'Giyecek: 1']) await expect(page.getByLabel(n).filter({ visible: true })).toBeVisible();
  page.on('dialog', (d) => d.accept());
  await btn(page, `Paylaşımı kaldır: ${title}`).click();
  await expect(text(page, title)).toHaveCount(0);
  expect((await saved(page)).entries[0].published).toEqual({});
});

test('model üzerinde deneme paylaşılamaz, gardırop parçası fotoğrafsız gider', async ({ page }) => {
  const user = await register({ tier: 'plus' });
  const shirt = piece({ name: 'Annemin gömleği', cutoutUri: DOT });
  const mine = await outfit(user, word(), { mode: 'wardrobe', renders: { 0: look(LOOK) } });
  mine.rec.outfits[0].items = [{ slot: 'top', type: 'tshirt', name: shirt.name, color_hex: '#F4F4F2', color_name: 'Beyaz', wardrobe_id: shirt.id, source: 'wardrobe' }, ...mine.rec.outfits[0].items.filter((i) => i.slot !== 'top')];
  const tried = await outfit(user, word(), { tryon: { pieces: [] }, renders: { 0: DOT } });
  tried.id = randomUUID();
  await seed(page, { user, entries: [mine, tried], wardrobe: [shirt] });
  await open(page, `/wardrobe/try?id=${tried.id}`);
  await expect(btn(page, 'Keşfet’te paylaş')).toHaveCount(0);
  await open(page, `/result/${mine.id}`);
  await btn(page, 'Keşfet’te paylaş').click();
  await expect(text(page, /model fotoğrafı paylaşılmaz/)).toBeVisible();
  // the server couldn't share it: the message is about sharing, and trying again works
  await page.route('**/v1/discover/share', (r) => r.fulfill({ status: 502, json: { detail: 'SHARE_FAILED' } }), { times: 1 });
  await btn(page, 'Paylaş', { exact: true }).last().click();
  await expect(text(page, 'Kombin paylaşılamadı. Biraz sonra tekrar dene.')).toBeVisible();
  const sent = page.waitForRequest((r) => r.url().endsWith('/v1/discover/share'));
  await btn(page, 'Paylaş', { exact: true }).last().click();
  const body = JSON.parse((await sent).postData());
  expect(body.image).toBeUndefined();
  expect(body.items[0]).toMatchObject({ own: true, name: '' });
  expect(body.items[0].image).toMatch(/^data:image\/png/);
  await expect(text(page, 'Paylaşıldı. Teşekkürler!')).toBeVisible();
  // the server refuses a try-on as well
  const r = await api('/v1/discover/share', { token: user.token, body: { ...body, kind: 'tryon' } });
  expect([r.status, r.detail]).toEqual([422, 'SHARE_OWN_PHOTO']);
});

test('duygu ve hava filtresi, boş sonuçta gevşetme önerisi', async ({ page }) => {
  const title = word();
  await put(await register(), title, { emotions: [{ key: 'angry', score: 1 }], occasion: 'night_out', fit: 'menswear', weather: { temp_c: 21, condition: 'clear' } });
  await page.context().grantPermissions(['geolocation']);
  await page.context().setGeolocation({ latitude: 41, longitude: 29 });
  await seed(page, { user: await register(), profile: { fit: 'menswear' } });
  await open(page, '/discover');
  await btn(page, 'Duygu', { exact: true }).click();
  await btn(page, 'Sinirli', { exact: true }).click();
  await btn(page, 'Bitti').click();
  await expect(text(page, 'Bugün sinirli hissedenler ne giydi?')).toBeVisible();
  await btn(page, 'Bugünün havasına uygun').click();
  await expect(card(page, title)).toBeVisible();
  await btn(page, 'Etkinlik', { exact: true }).click();
  await btn(page, 'Spor', { exact: true }).click();
  await btn(page, 'Bitti').click();
  await expect(text(page, 'Bu filtrelere uyan kombin yok.')).toBeVisible();
  await btn(page, /^Etkinliği kaldır/).click();
  await expect(card(page, title)).toBeVisible();
});

test('daha az göster, engelle ve bildir; üç bildirimde gizlenir', async ({ page }) => {
  const [a, b] = [word(), word()];
  const named = await register({ name: `Ada ${randomUUID().slice(0, 5)}` });
  const quiet = await register();
  const [id, id3, more] = [await put(await register(), a), await put(quiet, word()), word()];
  const id4 = await put(quiet, more);
  const id2 = await put(named, b, { named: true });
  await seed(page, { user: await register(), profile: { fit: 'womenswear' } });
  page.on('dialog', (d) => d.accept());
  await open(page, `/discover/${id}`);
  await btn(page, 'Daha fazla').click();
  await btn(page, 'Bildir').click();
  await btn(page, 'Bozuk görsel').click();
  await btn(page, 'Gönder').click();
  await expect(text(page, /Teşekkürler, bildirimin/)).toBeVisible();
  for (let i = 0; i < 2; i++) await api(`/v1/discover/${id}/report`, { token: (await register()).token, body: { reason: 'spam' } });
  expect(sql('SELECT status FROM discover_shares WHERE id = ?', id)[0].status).toBe('pending');
  await open(page, `/discover/${id}`);
  await expect(text(page, 'Bu kombin artık Keşfet’te değil.')).toBeVisible();

  await open(page, `/discover/${id2}`);
  await btn(page, 'Daha fazla').click();
  await btn(page, 'Kullanıcıyı engelle').click();
  await open(page, '/discover/mine');
  await expect(text(page, named.account.name)).toBeVisible();
  await btn(page, 'Engeli kaldır').click();
  await expect(text(page, named.account.name)).toHaveCount(0);

  // anonymous: the person's other anonymous outfit leaves the open feed as well, the list doesn't say who it is
  for (let i = 0; i < 3; i++) await api(`/v1/discover/${id4}/wear`, { token: (await register()).token, body: { on: true } }); // to the top of the feed
  await open(page, '/discover');
  await expect(card(page, more)).toBeVisible();
  await page.evaluate((to) => { history.pushState(null, '', to); dispatchEvent(new PopStateEvent('popstate')); }, `/discover/${id3}`);
  await btn(page, 'Daha fazla').click();
  await btn(page, 'Kullanıcıyı engelle').click();
  await expect(card(page, more)).toHaveCount(0);
  await open(page, '/discover/mine');
  await expect(text(page, /^Anonim · /)).toBeVisible();
  await btn(page, 'Engeli kaldır').click();
  await expect(text(page, /^Anonim · /)).toHaveCount(0);
});

test('panel: bildirilen paylaşım kaldırılır, kişi men edilir', async ({ page }) => {
  const title = word();
  const owner = await register();
  const id = await put(owner, title);
  await api(`/v1/discover/${id}/report`, { token: (await register()).token, body: { reason: 'inappropriate' } });
  await enterPanel(page);
  page.on('dialog', (d) => d.accept());
  const row = page.locator('#queue [data-item]', { hasText: title });
  await expect(row).toBeVisible();
  if (process.env.E2E_SHOTS) await page.locator('#queue').screenshot({ path: path.join(process.env.E2E_SHOTS, 'admin-discover.png') });
  await row.getByRole('button', { name: /Kaldır/ }).first().click();
  await expect.poll(() => sql('SELECT status FROM discover_shares WHERE id = ?', id)[0]?.status).toBe('removed');

  // the ban hides the rest of that person's shares
  const other = word();
  const kept = await put(owner, other);
  await page.reload();
  await page.locator('#recent summary').click();
  await page.locator('#recent [data-share]', { hasText: other }).getByRole('button', { name: 'Men et' }).click();
  await expect(page.locator('#bans')).toContainText(owner.email);
  const reader = (await register()).token;
  expect((await api(`/v1/discover/${kept}`, { token: reader })).status).toBe(404);
});

test('paylaşılamayan kombinde neden söylenir, düğme yeniden denenebilir', async ({ page }) => {
  const user = await register();
  const e = await outfit(user, word());
  await seed(page, { user, entries: [e] });
  await open(page, `/result/${e.id}`);
  await btn(page, 'Keşfet’te paylaş').click();
  let answer;
  await page.route('**/v1/discover/share', (r) => r.fulfill({ status: answer[0], json: { detail: answer[1] } }));
  for (const [status, detail, says] of [
    [422, 'SHARE_REJECTED_IMAGE', /Bu görselde bir sorun fark ettik/],
    [422, 'SHARE_REJECTED_TEXT', /yazılarında paylaşamayacağımız/],
    [429, 'SHARE_LIMIT', /Bugünlük paylaşım sınırına ulaştın/],
    [403, 'SHARE_BANNED', /paylaşımın kapatıldı/],
    [503, 'SHARING_OFF', /Paylaşım şu an kapalı/],
    [502, 'SHARE_FAILED', /Kombin paylaşılamadı/],
  ]) {
    answer = [status, detail];
    await btn(page, 'Paylaş', { exact: true }).last().click();
    await expect(text(page, says), detail).toBeVisible();
  }
  await page.unroute('**/v1/discover/share');
  await btn(page, 'Paylaş', { exact: true }).last().click();
  await expect(text(page, 'Paylaşıldı. Teşekkürler!')).toBeVisible();
});

test('paylaşılan kombinin parçası değişince yeni hali ayrıca paylaşılır', async ({ page }) => {
  const user = await register();
  const e = await outfit(user, word());
  await seed(page, { user, entries: [e] });
  await open(page, `/result/${e.id}`);
  const share = async () => {
    await btn(page, 'Keşfet’te paylaş').click();
    await btn(page, 'Paylaş', { exact: true }).last().click();
    await expect(text(page, 'Paylaşıldı. Teşekkürler!')).toBeVisible();
  };
  await share();
  await open(page, `/result/${e.id}`);
  await expect(btn(page, 'Keşfet’te gör')).toBeVisible();
  await btn(page, 'Değiştir').first().click();
  await share();
  expect(sql("SELECT status FROM discover_shares WHERE user_id = ?", user.id).map((r) => r.status)).toEqual(['live', 'live']);
});

test('akış kaydırdıkça sürer, aynı kombin iki kez gelmez; açılamazsa yeniden denenir', async ({ page }) => {
  // a style no other test uses keeps their shares out
  const styles = ['old_money'];
  const titles = [];
  for (let i = 0; i < 30; i++) {
    if (i % 10 === 0) titles.owner = await register();
    const t = word();
    titles.push(t);
    await put(titles.owner, t, { styles, items: ITEMS.map((x, n) => (n ? x : { ...x, color_hex: `#${(0x203040 + i * 4097).toString(16)}` })) });
  }
  await seed(page, { user: await register(), profile: { fit: 'womenswear' } });
  await page.route('**/v1/discover/feed', (r) => r.abort(), { times: 1 });
  await open(page, '/discover');
  await expect(text(page, 'Keşfet şu an açılamadı.')).toBeVisible();
  await btn(page, 'Tekrar dene').click();
  await expect(btn(page, /^Beğen,/).first()).toBeVisible();
  await btn(page, 'Stil', { exact: true }).click();
  await btn(page, 'Old Money', { exact: true }).click();
  await btn(page, 'Bitti').click();
  const seen = new Set();
  await page.mouse.move(195, 600);
  await expect
    .poll(async () => {
      const now = await btn(page, /^Deneme /).evaluateAll((all) => all.map((b) => b.getAttribute('aria-label') ?? ''));
      expect(new Set(now).size, 'no card twice').toBe(now.length);
      for (const n of now) for (const t of titles) if (n.startsWith(t)) seen.add(t);
      await page.mouse.wheel(0, 700);
      return seen.size;
    }, { timeout: 25_000, intervals: [250] })
    .toBe(30);
});

// ---------------------------------------------------------------- how it looks
const SIZES = { iphone13: { width: 390, height: 844 }, 'iphone17-pro-max': { width: 440, height: 956 } };
for (const [device, viewport] of Object.entries(SIZES))
  for (const colorScheme of ['light', 'dark'])
    test.describe(`görünüm ${device} ${colorScheme}`, () => {
      test.use({ viewport, colorScheme });
      test('Keşfet ekranları', async ({ page }) => {
        test.setTimeout(90_000);
        const shot = async (name) => {
          await page.waitForTimeout(900);
          if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, `${name}-${device}-${colorScheme}.png`) });
          expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1), name).toBe(true);
        };
        const looks = fs.readdirSync(path.join(REPO, 'mobile/assets/looks')).filter((f) => f.startsWith('w-')).map((f) => f.replace('.webp', ''));
        const others = [await register({ name: 'Ada' }), await register(), await register()];
        const moods = ['excited', 'calm', 'confident', 'happy', 'tired', 'sad'];
        const names = ['Akşam Işığı', 'Yumuşak Sis', 'Net Çizgi', 'Portakal Sabah', 'Sakin Pazar', 'Gri Gökyüzü'];
        const ids = [];
        // the last ones come first in the feed: leave a mix of photos and drawn outfits on top
        for (let i = 0; i < 6; i++)
          ids.push(await put(others[i % 3], names[i], {
            named: i % 3 === 0, emotions: [{ key: moods[i], score: 0.7 }, { key: moods[(i + 1) % 6], score: 0.3 }], styles: [['casual', 'minimal', 'classic'][i % 3]],
            weather: { temp_c: 8, condition: 'rain' }, ...(i % 3 === 1 ? {} : { image: look(looks[i * 2]) }),
          }));
        const user = await register({ tier: 'plus', name: 'Deniz' });
        await api(`/v1/discover/${ids[0]}/like`, { token: others[1].token, body: { on: true } });
        const own = await outfit(user, 'Güneşli Gün', { mode: 'real', renders: { 0: look(looks[5]) } });
        await seed(page, { user, entries: [own], profile: { fit: 'womenswear' } });
        await open(page, '/discover');
        await expect(btn(page, /^Beğen,/).first()).toBeVisible();
        await expect(page.locator('canvas:visible'), 'no feeling light over the pieces').toHaveCount(0);
        await shot('kesfet');
        await btn(page, 'Duygu', { exact: true }).click();
        await btn(page, 'Heyecanlı', { exact: true }).click();
        await shot('kesfet-duygu');
        await btn(page, 'Bitti').click();
        await shot('kesfet-secili');
        await btn(page, 'Stil', { exact: true }).click();
        await shot('kesfet-stil');
        await open(page, `/discover/${ids[0]}`);
        await expect(text(page, 'Ada paylaştı')).toBeVisible();
        await shot('detay');
        await page.getByRole('heading', { name: 'Parçalar', exact: true }).scrollIntoViewIfNeeded();
        await btn(page, 'Bunu giyeceğim').click();
        await expect(text(page, 'Günlüğünde bugüne eklendi.')).toBeVisible();
        await shot('detay-giyecegim');
        await open(page, `/discover/${ids[1]}`);
        await btn(page, 'Daha fazla').click();
        await expect(page.locator('canvas:visible'), 'no feeling light over the pieces').toHaveCount(0);
        await shot('detay-cizim');
        await open(page, `/result/${own.id}`);
        await btn(page, 'Keşfet’te paylaş').scrollIntoViewIfNeeded();
        await shot('sonuc');
        await btn(page, 'Keşfet’te paylaş').click();
        await shot('paylas');
        await btn(page, 'Paylaş', { exact: true }).last().click();
        await expect(text(page, 'Paylaşıldı. Teşekkürler!')).toBeVisible();
        await open(page, '/discover/mine');
        await expect(text(page, 'Güneşli Gün')).toBeVisible();
        await shot('paylasimlarim');
        await open(page, '/');
        await shot('bugun');
        await open(page, '/saved');
        await shot('kombinlerim');
      });
    });

test('uygunsuz adla paylaşılamaz; anonim paylaşılır, "Arkadaşlarına sor" da aynı', async ({ page }) => {
  const u = await register({ name: 'Sensea Destek' });
  const e = await outfit(u, word());
  await seed(page, { user: u, entries: [e], profile: { name: 'Sensea Destek' } });
  await open(page, `/result/${e.id}`);
  await btn(page, 'Keşfet’te paylaş').click();
  await page.getByRole('radio', { name: /Adımla paylaş/ }).click();
  await btn(page, 'Paylaş', { exact: true }).last().click();
  await expect(text(page, 'Bu adla paylaşılamıyor. Adını değiştir ya da anonim paylaş.')).toBeVisible();
  await page.getByRole('radio', { name: /Anonim paylaş/ }).click();
  await btn(page, 'Paylaş', { exact: true }).last().click();
  await expect(text(page, 'Paylaşıldı. Teşekkürler!')).toBeVisible();
  await open(page, `/result/${e.id}`);
  await btn(page, 'Arkadaşlarına sor').click();
  await expect(text(page, 'Bu adla paylaşılamıyor. Adını değiştir ya da anonim paylaş.')).toBeVisible();
  const sent = page.waitForRequest((r) => r.url().endsWith('/v1/share') && r.method() === 'POST');
  await btn(page, 'Anonim paylaş').click();
  expect((await sent).postDataJSON().named).toBe(false);
  await expect(btn(page, 'Tekrar paylaş')).toBeVisible();
});

test('"Uygunsuz ad" yalnızca adla paylaşımda bildirilir; panelden ad gizlenince anonim olur', async ({ page, browser }) => {
  const owner = await register({ name: 'Deniz' });
  const [withName, without] = [word(), word()];
  const id = await put(owner, withName, { named: true });
  const other = await put(owner, without, { items: ITEMS.map((i) => ({ ...i, color_hex: '#101010' })) });
  await seed(page, { user: await register() });
  await open(page, `/discover/${other}`);
  await btn(page, 'Daha fazla').click();
  await btn(page, 'Bildir').click();
  await expect(btn(page, 'Uygunsuz görsel')).toBeVisible();
  await expect(btn(page, 'Uygunsuz ad')).toHaveCount(0);
  await open(page, `/discover/${id}`);
  await btn(page, 'Daha fazla').click();
  await btn(page, 'Bildir').click();
  await btn(page, 'Uygunsuz ad').click();
  await btn(page, 'Gönder').click();
  await expect(text(page, /Teşekkür/)).toBeVisible();

  const p = await browser.newPage();
  p.on('dialog', (d) => d.accept());
  await enterPanel(p);
  const item = p.locator('#queue [data-item]', { hasText: withName });
  await expect(item).toContainText('uygunsuz ad');
  await item.getByRole('button', { name: 'Adı gizle' }).click();
  await expect.poll(() => sql('SELECT name_hidden FROM users WHERE id = ?', owner.id)[0].name_hidden).toBeTruthy();
  await open(page, `/discover/${id}`);
  await expect(text(page, 'Anonim paylaşıldı')).toBeVisible();
  await p.close();
});
