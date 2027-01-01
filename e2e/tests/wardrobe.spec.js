// Premium Plus: the wardrobe, adding pieces (one or many), product photos, trying pieces on a model.
// The photo services are not reached from here: without keys the server answers "failed", and the answers of a
// working service are put in by the test.
import { DOT, api, btn, entryFor, expect, makeOutfit, open, photo, piece, ready, register, saved, seed, sql, tab, test, text, toFile, used } from '../lib/fixtures.mjs';

const closet = () => [
  piece({ id: 'w-top' }),
  piece({ id: 'w-knit', type: 'knit', name: 'Lacivert kazak', color_hex: '#1F2A44', color_name: 'Lacivert', warmth: 'warm' }),
  piece({ id: 'w-jean', slot: 'bottom', type: 'jeans', name: 'Mavi kot', color_hex: '#35507A', color_name: 'Mavi', warmth: 'medium' }),
  piece({ id: 'w-shoe', slot: 'shoes', type: 'sneakers', name: 'Beyaz spor ayakkabı', warmth: 'medium' }),
];

const TAG = { slot: 'top', type: 'shirt', name: 'Mavi gömlek', color_hex: '#2F5D8C', color_name: 'Mavi', warmth: 'medium', needs_review: false, details: 'plain blue shirt' };

/** The photo services answering well: a tag, then a product shot. Counts the calls (not the background clean-up of saved shots). */
async function photoService(page, { product = () => ({ product_image: DOT, product_failed: false, remaining: 149, credits: 0 }) } = {}) {
  const calls = { tag: 0, product: 0, cutout: 0 };
  await page.route('**/v1/wardrobe/tag', (r) => (calls.tag++, r.fulfill({ json: TAG })));
  await page.route('**/v1/wardrobe/product', (r) => {
    calls.product++;
    const a = product(calls.product);
    return r.fulfill(a.status ? { status: a.status, json: { detail: a.detail } } : { json: a });
  });
  await page.route('**/v1/wardrobe/cutout', (r) => (calls.cutout += r.request().postDataJSON().shot ? 0 : 1, r.fulfill({ json: { cutout: DOT, cutout_failed: false } })));
  return calls;
}

async function choose(page, button, files) {
  const chooser = page.waitForEvent('filechooser');
  await button.click();
  await (await chooser).setFiles(files);
}

async function start(page, { user, ...data } = {}) {
  user ??= await register({ tier: 'plus' });
  await seed(page, { user, ...data });
  return user;
}

test('ücretsiz hesapta gardırop kilitli, gardırop modu ödeme ekranını açar', async ({ page }) => {
  const user = await register();
  await seed(page, { user });
  await open(page, '/wardrobe');
  await expect(text(page, 'Kendi kıyafetlerinle kombin')).toBeVisible();
  await tab(page, 'index').click();
  await page.getByRole('radio', { name: /Gardırobumdan/ }).click();
  await expect(text(page, 'Sensea Premium')).toBeVisible();
});

test('parça eklenir: ürün fotoğrafı seçilir, düzenlenir, silinir', async ({ page }) => {
  await start(page);
  const calls = await photoService(page);
  await open(page, '/wardrobe');
  await btn(page, 'Parça ekle').first().click();
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await expect(page.getByTestId('product-compare')).toBeVisible();
  await page.getByTestId('product-use').click();
  await expect(page.getByLabel('Ad', { exact: true })).toHaveValue('Mavi gömlek');
  await btn(page, 'Gardıroba ekle').click();
  await expect(btn(page, 'Mavi gömlek')).toBeVisible();
  expect(calls).toEqual({ tag: 1, product: 1, cutout: 0 });

  // the original photo and back again, without asking the service
  await btn(page, 'Mavi gömlek').click();
  await page.getByTestId('use-original').click();
  await expect.poll(async () => (await saved(page)).wardrobe[0]).toMatchObject({ cleanUri: expect.any(String) });
  await page.getByTestId('use-clean').click();
  await expect.poll(async () => (await saved(page)).wardrobe[0].cutoutUri).toBeTruthy();
  await page.getByLabel('Ad', { exact: true }).fill('Keten gömlek');
  await btn(page, 'Kaydet').click();
  await expect(btn(page, 'Keten gömlek')).toBeVisible();
  expect(calls.product).toBe(1);

  await btn(page, 'Keten gömlek').click();
  page.once('dialog', (d) => d.accept());
  await btn(page, /Parçayı sil/).click();
  await expect(text(page, /Henüz parça yok/)).toBeVisible();
});

test('kalıp: fotoğraftan gelen tahmin değiştirilir, tişörtte ayrı adlarla, ayakkabıda yok', async ({ page }) => {
  await start(page);
  await photoService(page);
  await page.route('**/v1/wardrobe/tag', (r) =>
    r.fulfill({ json: { ...TAG, slot: 'bottom', type: 'jeans', name: 'Mavi kot', cut: 'slim' } }));
  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await page.getByTestId('product-use').click();
  const kind = (name) => page.getByRole('radio', { name, exact: true });
  const cut = (name) => page.getByTestId('piece-cut').getByRole('radio', { name, exact: true });
  await expect(cut('Slim')).toBeChecked();
  await expect(text(page, /Fotoğraftan tahmin ettik/)).toBeVisible();
  await cut('Baggy').click();
  await btn(page, 'Gardıroba ekle').click();
  await expect(btn(page, 'Mavi kot')).toBeVisible();
  expect((await saved(page)).wardrobe[0]).toMatchObject({ type: 'jeans', cut: 'relaxed' });

  await btn(page, 'Mavi kot').click();
  await expect(cut('Baggy')).toBeChecked();
  await btn(page, 'Ayakkabı', { exact: true }).click(); // kinds are listed by place
  await kind('Sneaker').click();
  await expect(page.getByTestId('piece-cut')).toHaveCount(0);
  await btn(page, 'Üst', { exact: true }).click();
  await kind('Tişört').click();
  await expect(cut('Oversize')).not.toBeChecked(); // said about the trousers, not about a top
  await btn(page, 'Kaydet').click();
  await expect.poll(async () => (await saved(page)).wardrobe[0]).toMatchObject({ type: 'tshirt', cut: null });
});

test('erkek bölümünde kadın parçaları tür listesinde yok; kadın bölümünde var', async ({ page }) => {
  await start(page, { profile: { fit: 'menswear' } });
  await photoService(page);
  await page.route('**/v1/wardrobe/tag', (r) => r.fulfill({ json: { ...TAG, type: 'half_zip', name: 'Çizgili fermuarlı kazak' } }));
  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await page.getByTestId('product-use').click();
  const kind = (name) => page.getByRole('radio', { name, exact: true });
  await expect(kind('Yarım fermuarlı kazak')).toBeChecked();
  await expect(kind('Süveter')).toHaveCount(1);
  for (const name of ['Bluz', 'Askılı üst', 'Dantelli askılı üst', 'Bodysuit', 'Omuzları açık üst', 'Fırfırlı bluz']) await expect(kind(name)).toHaveCount(0);
  await expect(btn(page, 'Elbise / tulum')).toHaveCount(0);
  if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/erkek-tur.png` });
  await open(page, '/settings/avoid');
  await expect(text(page, 'Gömlek')).toBeVisible();
  await expect(text(page, 'Elbise', { exact: true })).toHaveCount(0);
});

test('tümünü gör: tür aranır, seçilen tür kaydedilir', async ({ page }) => {
  await start(page, { profile: { fit: 'menswear' }, wardrobe: [piece({ id: 'w-top', type: 'sweater_vest', name: 'Çizgili kazak' })] });
  await open(page, '/wardrobe/add?id=w-top');
  await page.getByTestId('type-all').click();
  const list = page.getByTestId('type-list');
  const kind = (name) => list.getByRole('radio', { name, exact: true });
  await expect(kind('Süveter')).toBeChecked();
  await page.getByTestId('type-search').fill('bluz'); // women's piece, men's section
  await expect(text(page, 'Bu aramaya uyan tür yok.')).toBeVisible();
  await page.getByTestId('type-search').fill('KAZAK');
  await expect(kind('Triko')).toBeVisible();
  await expect(kind('Süveter')).toHaveCount(0);
  await kind('Yarım fermuarlı kazak').click();
  await expect(list).toHaveCount(0);
  await expect(page.getByRole('radio', { name: 'Yarım fermuarlı kazak', exact: true })).toBeChecked();
  await page.getByTestId('type-all').click();
  await page.getByTestId('type-search').fill('postal');
  await kind('Postal').click();
  await expect(btn(page, 'Ayakkabı', { exact: true })).toHaveAttribute('aria-pressed', 'true');
  await btn(page, 'Kaydet').click();
  await expect.poll(async () => (await saved(page)).wardrobe[0]).toMatchObject({ type: 'work_boots', slot: 'shoes' });
});

test('yakın tonlar: siyah okunan kazak lacivert yapılır, sarı önerilmez', async ({ page }) => {
  await start(page, { wardrobe: [piece({ id: 'w-top', type: 'knit', name: 'Kazak', color_hex: '#16171A', color_name: 'Siyah' })] });
  await open(page, '/wardrobe/add?id=w-top');
  await expect(page.getByTestId('shades')).toHaveCount(0);
  await page.getByTestId('shades-btn').click();
  const shade = (name) => page.getByTestId('shades').getByRole('radio', { name, exact: true });
  for (const name of ['Sarı', 'Kırmızı', 'Beyaz']) await expect(shade(name)).toHaveCount(0);
  await shade('Bordo').click();
  await shade('Lacivert').click(); // the same shades stay while trying them
  await expect(shade('Lacivert')).toBeChecked();
  await expect(text(page, 'Renk: Lacivert')).toBeVisible();
  await btn(page, 'Kaydet').click();
  await expect.poll(async () => (await saved(page)).wardrobe[0]).toMatchObject({ color_hex: '#1F2A44', color_name: 'Lacivert' });
});

test('toplu eklemede kalıp kartta seçilir, seçmeden de eklenir', async ({ page }) => {
  await start(page);
  await photoService(page);
  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), [toFile(await photo(page), 'a.jpg'), toFile(await photo(page, '#8C2F2F'), 'b.jpg')]);
  await page.getByTestId('piece-cut').getByRole('radio', { name: 'Oversize' }).click();
  await page.getByTestId('product-use').click();
  await expect(page.getByTestId('batch-progress')).toHaveText('2 / 2');
  await page.getByTestId('product-use').click();
  await expect(page.getByTestId('batch-finished')).toBeVisible();
  const cuts = (await saved(page)).wardrobe.map((w) => w.cut ?? null);
  expect(cuts).toEqual([null, 'relaxed']);
});

test('ayakkabısı olmayan dolu gardırop boş görünmez, eksiği söylenir', async ({ page }) => {
  const [top, knit, jean] = closet();
  await start(page, { wardrobe: [top, knit, jean] });
  await open(page, '/wardrobe');
  await expect(text(page, '3 parça')).toBeVisible();
  await expect(text(page, /Henüz parça yok/)).toHaveCount(0);
  await btn(page, /Gardırobunda ayakkabı yok/).click();
  await expect(btn(page, /Galeriden seç/)).toBeVisible();
});

test('fotoğraf servisi çalışmasa da parça elle eklenir', async ({ page }) => {
  await start(page);
  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await expect(page.getByTestId('product-note')).toHaveText(/Stüdyo fotoğrafı hazırlanamadı/, { timeout: 20_000 });
  await page.getByRole('radio', { name: 'Gömlek', exact: true }).click();
  await page.getByLabel('Ad', { exact: true }).fill('İş gömleği');
  await btn(page, 'Gardıroba ekle').click();
  await expect(btn(page, 'İş gömleği'), 'opened by a link, so it closes to the wardrobe').toBeVisible();
  expect((await saved(page)).wardrobe[0]).toMatchObject({ slot: 'top', type: 'shirt' });
});

test('günlük hak bitince neden askılı kaldığı söylenir; tekrar deneme eldeki fotoğrafı kaybettirmez', async ({ page }) => {
  await start(page);
  const calls = await photoService(page, {
    product: (n) => (n === 1 ? { product_image: DOT, product_failed: false, remaining: 100, credits: 0, today: 1 } : { status: 429, detail: 'PRODUCT_DAILY_LIMIT' }),
  });
  const sent = [];
  page.on('request', (r) => r.url().endsWith('/v1/wardrobe/product') && r.method() === 'POST' && sent.push(!!r.postDataJSON().again));
  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await expect(page.getByTestId('product-left')).toContainText('bugün 1');
  await page.getByTestId('product-retry').click();
  await expect(page.getByTestId('product-note')).toHaveText(/hakkın bitti/);
  await expect(page.getByTestId('product-use'), 'the first shot is still there').toBeVisible();
  await expect(page.getByTestId('product-retry')).toHaveCount(0);
  expect(sent).toEqual([false, true]);
  expect(calls.cutout).toBe(0);

  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await expect(page.getByTestId('product-note')).toHaveText(/sadece arka planı silindi/);
  await btn(page, 'Gardıroba ekle').click();
  await expect(btn(page, 'Mavi gömlek')).toBeVisible();
});

test('"Bunu kullan"a basmadan kaydedince hazır ürün fotoğrafı kaybolmaz', async ({ page }) => {
  await start(page, { wardrobe: closet().slice(0, 1) });
  const calls = await photoService(page);
  let release;
  const held = new Promise((ok) => (release = ok));
  await page.route('**/v1/wardrobe/product', async (r) => (await held, r.fallback()));
  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await expect(page.getByTestId('product-cancel')).toBeVisible();
  await expect(page.getByTestId('piece-save'), 'the shot is still being made').toBeDisabled();
  release();
  await expect(page.getByTestId('product-compare')).toBeVisible();
  await page.getByTestId('piece-save').click();
  await expect(btn(page, 'Mavi gömlek')).toBeVisible();
  const added = async () => (await saved(page)).wardrobe.find((w) => w.name === 'Mavi gömlek');
  await expect.poll(async () => (await added())?.cutoutUri).toBeTruthy();

  // the same on a saved piece that still shows its raw photo
  await btn(page, 'Beyaz tişört').click();
  await page.getByTestId('product-btn').click();
  await expect(page.getByTestId('product-compare')).toBeVisible();
  await page.getByTestId('piece-save').click();
  await expect.poll(async () => (await saved(page)).wardrobe.find((w) => w.id === 'w-top').cutoutUri).toBeTruthy();
  expect(calls.product).toBe(2);
});

test('parça tanınamazsa tişört denmez, tekrar denenir', async ({ page }) => {
  await start(page);
  const calls = await photoService(page);
  let busy = true;
  await page.route('**/v1/wardrobe/tag', (r) => (busy ? r.fulfill({ status: 503, json: { detail: 'TAG_BUSY' } }) : r.fallback()));
  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await expect(text(page, /Parça şu an tanınamadı/)).toBeVisible();
  expect(calls.product, 'no product shot of an unknown piece').toBe(0);
  busy = false;
  await page.getByTestId('tag-retry').click();
  await page.getByTestId('product-use').click();
  await expect(page.getByLabel('Ad', { exact: true })).toHaveValue('Mavi gömlek');
});

test('kıyafet olmayan fotoğraf ve biten hak açıklanır; paket satılmaz', async ({ page }) => {
  await start(page, { wardrobe: closet() });
  await photoService(page, { product: () => ({ status: 429, detail: 'PRODUCT_LIMIT' }) });
  await open(page, '/wardrobe/add?id=w-top');
  await page.getByTestId('product-btn').click();
  await expect(page.getByTestId('product-note')).toBeVisible();
  await expect(page.getByTestId(/^pack-/)).toHaveCount(0); // points took their place
  await page.route('**/v1/wardrobe/tag', (r) => r.fulfill({ status: 422, json: { detail: 'NOT_A_GARMENT' } }));
  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await expect(text(page, /Fotoğrafta bir kıyafet bulunamadı/)).toBeVisible();
});

test('toplu ekleme: ekle, atla, geri al, bitir', async ({ page }) => {
  await start(page);
  const calls = await photoService(page);
  await open(page, '/wardrobe/add');
  const files = [];
  for (const [i, c] of ['#2F5D8C', '#8C2F2F', '#2F8C4A', '#888888', '#D8C7A8'].entries()) files.push(toFile(await photo(page, c), `p${i}.jpg`));
  await choose(page, btn(page, /Galeriden seç/), files);
  const at = page.getByTestId('batch-progress');
  await expect(at).toHaveText('1 / 5');
  await page.getByTestId('product-use').click();
  await expect(at).toHaveText('2 / 5');
  await expect(page.getByTestId('product-use')).toBeVisible();
  expect(calls.product, 'only the open photo and the next two are prepared').toBeLessThanOrEqual(4);
  await page.getByTestId('batch-skip').click();
  await expect(at).toHaveText('3 / 5');
  await page.getByTestId('batch-undo').click();
  await expect(at).toHaveText('2 / 5');
  await page.getByTestId('product-original').click();
  await expect(at).toHaveText('3 / 5');

  // leaving half-way asks first
  page.once('dialog', (d) => d.dismiss());
  await btn(page, 'Kapat').click();
  await expect(at).toHaveText('3 / 5');
  for (const n of [4, 5]) {
    await page.getByTestId('batch-skip').click();
    await expect(at).toHaveText(`${n} / 5`);
  }
  await page.getByTestId('batch-skip').click();
  await expect(page.getByTestId('batch-finished')).toContainText('2 parça gardırobuna eklendi');
  await page.getByTestId('batch-back').click();
  await expect(btn(page, 'Mavi gömlek')).toHaveCount(2);
});

test('toplu ekleme: üç büyük fotoğraf küçültülüp gönderilir, seçilen dosya tam boy gösterilmez', async ({ page }) => {
  // 28 Dec 2026: three full-size iPhone photos at once used up the memory and the app closed
  await start(page);
  await photoService(page);
  const sent = [];
  page.on('request', (r) => r.url().endsWith('/v1/wardrobe/tag') && r.method() === 'POST' && sent.push(r.postDataJSON().image_b64));
  await open(page, '/wardrobe/add');
  await page.evaluate(() => {
    window.widest = 0;
    document.addEventListener('load', (e) => { if (e.target.tagName === 'IMG') window.widest = Math.max(window.widest, e.target.naturalWidth); }, true);
  });
  const big = [];
  for (const [i, c] of ['#2F5D8C', '#8C2F2F', '#888888'].entries()) big.push(toFile(await photo(page, c, 3000), `buyuk${i}.jpg`));
  await choose(page, btn(page, /Galeriden seç/), big);
  for (const n of [1, 2, 3]) {
    await expect(page.getByTestId('batch-progress')).toHaveText(`${n} / 3`);
    await page.getByTestId('product-use').click();
  }
  await expect(page.getByTestId('batch-finished')).toContainText('3 parça');
  expect(sent).toHaveLength(3);
  const sizes = await page.evaluate((all) => Promise.all(all.map(async (b) => {
    const im = new Image();
    im.src = b.startsWith('data:') ? b : `data:image/jpeg;base64,${b}`;
    await im.decode();
    return Math.max(im.naturalWidth, im.naturalHeight);
  })), sent);
  expect(sizes).toEqual([1024, 1024, 1024]);
  expect(await page.evaluate(() => window.widest)).toBeLessThanOrEqual(1024);
});

test('galeriden fotoğraflar gelene kadar beklendiği yazar, gelmezse söylenir', async ({ page }) => {
  await start(page);
  await photoService(page);
  await open(page, '/wardrobe/add');
  const picking = page.waitForEvent('filechooser');
  await btn(page, /Galeriden seç/).click();
  const chooser = await picking;
  await expect(page.getByTestId('photos-fetching')).toContainText('Fotoğrafların hazırlanıyor');
  // closed without choosing: the button is back
  await page.locator('input[type=file]').dispatchEvent('cancel');
  await expect(btn(page, /Galeriden seç/)).toBeVisible();
  expect(chooser.isMultiple()).toBe(true);
  // the photos can't be read
  await page.evaluate(() => { FileReader.prototype.readAsDataURL = function () { setTimeout(() => this.onerror?.(new Event('error')), 0); }; URL.createObjectURL = () => { throw new Error('gone'); }; });
  await choose(page, btn(page, /Galeriden seç/), [toFile(await photo(page), 'a.jpg'), toFile(await photo(page), 'b.jpg')]);
  await expect(text(page, /Fotoğraflar alınamadı/)).toBeVisible();
  await expect(btn(page, /Galeriden seç/)).toBeVisible();
});

test('gardırop kombini: kendi parçaların etiketlenir, eksik yer söylenir', async ({ page }) => {
  await start(page, { wardrobe: closet().filter((w) => w.slot !== 'shoes') });
  await open(page);
  // in winter the coat would be the first missing piece
  await btn(page, /^Mevsim/).click();
  await page.getByRole('radio', { name: /İlkbahar/ }).click();
  await page.getByRole('radio', { name: /Gardırobumdan/ }).click();
  await makeOutfit(page);
  await expect(text(page, 'Gardırobundan').first()).toBeVisible();
  await expect(text(page, 'Öneri').first()).toBeVisible();
  await btn(page, /Gardırobunda ayakkabı yok/).click();
  await expect(text(page, 'Parça ekle').first()).toBeVisible();
});

test('seçilen parçayla kombin: parça iki kombinde de var, yeniden oluşturunca da', async ({ page }) => {
  await start(page, { wardrobe: closet() });
  await open(page, '/wardrobe');
  await btn(page, 'Lacivert kazak').click();
  await btn(page, /Bununla kombin oluştur/).click();
  await expect(text(page, 'Bu parçayı giymek istiyorum')).toBeVisible();
  await makeOutfit(page);
  await btn(page, /Yeniden oluştur/).click();
  await expect.poll(async () => (await saved(page)).entries.length).toBe(2);
  for (const e of (await saved(page)).entries)
    for (const o of e.rec.outfits) expect(o.items.map((i) => i.wardrobe_id)).toContain('w-knit');
});

test('kapsül plan ve gardırop fotoğrafları ikinci cihaza gelir', async ({ page, browser }) => {
  const user = await start(page);
  await photoService(page);
  await open(page, '/wardrobe/add');
  await choose(page, btn(page, /Galeriden seç/), toFile(await photo(page)));
  await page.getByTestId('product-use').click();
  await btn(page, 'Gardıroba ekle').click();
  await expect.poll(async () => (await api('/v1/sync', { token: user.token })).json.items.map((i) => i.k[0]).sort().join('')).toMatch(/pp?.*w/);
  const other = await (await browser.newContext()).newPage();
  await seed(other, { user });
  await open(other, '/wardrobe');
  await expect(btn(other, 'Mavi gömlek')).toBeVisible({ timeout: 15_000 });
  await expect.poll(async () => (await saved(other)).wardrobe[0]?.photoUri, { message: 'with its photo' }).toMatch(/^data:image/);
  await other.context().close();
  await open(page, '/capsule');
  await expect(text(page, 'Kapsül plan')).toBeVisible();
});

test.describe('model üzerinde dene', () => {
  test('parçalar seçilir, giydirilir, kaydedilir; duygu günlüğüne karışmaz', async ({ page }) => {
    const user = await start(page, { wardrobe: closet() });
    await open(page, '/wardrobe');
    await page.getByRole('tab', { name: 'Model üzerinde dene' }).click();
    await expect(btn(page, 'Giydir')).toBeDisabled();
    await page.getByRole('checkbox', { name: 'Beyaz tişört' }).click();
    await page.getByRole('tab', { name: 'Alt', exact: true }).click();
    await page.getByRole('checkbox', { name: 'Mavi kot' }).click();
    await btn(page, 'Giydir').click();
    await btn(page, 'Kombinlerime kaydet').click({ timeout: 20_000 });
    await expect(btn(page, 'Kombinlerimde')).toBeVisible();
    await btn(page, 'Geri al').click();
    expect((await api('/v1/me', { token: user.token })).json).toMatchObject({ tryons_left: 59, renders_left: 59 });
    await tab(page, 'saved').click();
    await expect(page.getByRole('tab', { name: 'Kaydedilenler 1' })).toBeVisible();
    await tab(page, 'journal').click();
    await expect(btn(page, /kayıt/)).toHaveCount(0);
    await tab(page, 'saved').click();
    await btn(page, /23|Model|tişört/i).first().click();
    await btn(page, 'Bununla devam et').click();
    await expect(btn(page, 'Baştan başla')).toBeEnabled();
  });

  test('hak bitince söylenir, başarısız çizim haktan düşmez', async ({ page }) => {
    const user = await start(page, { wardrobe: closet() });
    await page.route('**/v1/wardrobe/tryon', (r) => r.fulfill({ status: 502, json: { detail: 'TRYON_FAILED' } }));
    await open(page, '/wardrobe?tab=try');
    await page.getByRole('checkbox', { name: 'Beyaz tişört' }).click();
    await btn(page, 'Giydir').click();
    await expect(text(page, /Bu sefer iyi bir görsel çıkmadı/)).toBeVisible();
    await page.unroute('**/v1/wardrobe/tryon');
    used(user, 'render_month', 60);
    await btn(page, 'Giydir').click();
    await expect(text(page, /Hakkın bitti/).first()).toBeVisible();
    expect(sql("SELECT n FROM usage WHERE user = ? AND kind = 'render_month'", `u:${user.id}`)[0].n).toBe(60);
  });

  test('hatalı ilk çizim hemen görünür, düzeltilen hâli yerine geçer', async ({ page }) => {
    await start(page, { wardrobe: closet() });
    const BETTER = `${DOT}#b`; // the same dot, told apart by its address
    let release;
    const held = new Promise((r) => (release = r));
    const of = (r, verdict, image, more) => {
      const b = r.request().postDataJSON();
      return { image, remaining: 59, pieces: (b.pieces ?? [{ id: 'x' }]).map((p) => ({ id: p.id, verdict, note: verdict === 'ok' ? '' : 'Rengi farklı' })), ...more };
    };
    await page.route('**/v1/wardrobe/tryon', (r) => r.fulfill({ json: of(r, 'wrong', DOT, { fixing: 'k'.repeat(24) }) }));
    await page.route('**/v1/wardrobe/tryon/fixed', async (r) => {
      expect(r.request().postDataJSON()).toEqual({ fixing: 'k'.repeat(24) });
      await held;
      await r.fulfill({ json: of(r, 'ok', BETTER) });
    });
    await open(page, '/wardrobe?tab=try');
    await page.getByRole('checkbox', { name: 'Beyaz tişört' }).click();
    await btn(page, 'Giydir').click();
    await expect(text(page, /Bir hata düzeltiliyor/)).toBeVisible();
    await expect(btn(page, 'Kombinlerime kaydet'), 'not saved with its mistake').toBeDisabled();
    await expect(btn(page, 'Geri al')).toBeEnabled();
    await btn(page, 'Geri al').click();
    await expect(text(page, /Bir hata düzeltiliyor/)).toHaveCount(0);
    release();
    await page.getByRole('checkbox', { name: 'Beyaz tişört' }).click();
    await btn(page, 'Giydir').click(); // drawn before: free, and by now corrected
    await btn(page, 'Kombinlerime kaydet').click();
    await expect.poll(async () => (await saved(page)).entries.find((e) => e.tryon)?.renders?.[0]).toContain('#b');
  });

  /** A wardrobe with a shirt to put over the T-shirt; the drawings are faked and what was asked for is kept. */
  const layered = async (page) => {
    const of = (id, slot, type, name, color_hex) => piece({ id, slot, type, name, color_hex });
    const user = await start(page, { wardrobe: [
      of('w-tee', 'top', 'tshirt', 'Beyaz tişört', '#F4F4F2'), of('w-tee2', 'top', 'tank', 'Siyah atlet', '#1C1C1E'),
      of('w-shirt', 'top', 'flannel_shirt', 'Oduncu gömleği', '#7A2E2E'), of('w-polo', 'top', 'polo', 'Yeşil polo', '#2E5A3C'),
      of('w-knit', 'top', 'knit', 'Gri kazak', '#8A8A8A'), of('w-coat', 'outer', 'jacket', 'Siyah ceket', '#1C1C1E'),
      of('w-jean', 'bottom', 'jeans', 'Mavi kot', '#35507A'), of('w-shoe', 'shoes', 'sneakers', 'Beyaz spor ayakkabı', '#F4F4F2'),
      of('w-hat', 'accessory', 'cap', 'Lacivert şapka', '#1F2A44'),
    ] });
    const sent = [];
    await page.route('**/v1/wardrobe/tryon', (r) => {
      const b = r.request().postDataJSON();
      sent.push(b.pieces.map((p) => p.id + (p.worn_open ? ':open' : '')));
      return r.fulfill({ json: { image: DOT, remaining: 60 - sent.length, pieces: b.pieces.map((p) => ({ id: p.id, verdict: 'ok', note: '' })) } });
    });
    const pick = (name) => page.getByRole('checkbox', { name }).click();
    const slot = (name) => page.getByRole('tab', { name: new RegExp(`^${name}`) }).click();
    return { user, sent, pick, slot };
  };

  test('görselde çıkmayan parça kaydırmadan, düğmenin hemen üstünde söylenir', async ({ page }) => {
    const { pick, slot } = await layered(page);
    await page.route('**/v1/wardrobe/tryon', (r) => {
      const told = { 'w-knit': ['wrong', 'Görselde çıkmadı'], 'w-shirt': ['minor', 'Yakası farklı'] };
      const pieces = r.request().postDataJSON().pieces.map((p) => ({ id: p.id, verdict: told[p.id]?.[0] ?? 'ok', note: told[p.id]?.[1] ?? '' }));
      return r.fulfill({ json: { image: DOT, remaining: 59, pieces } });
    });
    await open(page, '/wardrobe?tab=try');
    await pick('Beyaz tişört');
    await pick('Oduncu gömleği');
    await slot('Kazak');
    await pick('Gri kazak');
    await expect(text(page, /gömlek ilikli çizilir/)).toBeVisible();
    await btn(page, 'Giydir').click();
    const lost = text(page, 'Gri kazak: Görselde çıkmadı');
    await expect(lost).toHaveCount(1);
    await expect(lost).toBeInViewport({ ratio: 1 });
    await expect(text(page, /gömlek ilikli çizilir/), 'one line at a time').toHaveCount(0);
    await expect(text(page, 'Oduncu gömleği: Yakası farklı')).toHaveCount(1);
    if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/kazak-cikmadi.png` });
    await pick('Gri kazak'); // another choice: the note was about the picture before
    await expect(lost).toHaveCount(0);
  });

  test('gömlek tişörtün üstüne gelir: önü açık ya da ilikli, her hâli bir çizim', async ({ page }) => {
    const { sent, pick } = await layered(page);
    const front = (name) => page.getByRole('radio', { name });
    await open(page, '/wardrobe?tab=try');
    await expect(page.getByRole('tab', { name: 'Gömlek' }), 'no slot of its own').toHaveCount(0);
    await pick('Oduncu gömleği');
    await expect(front('Önü açık'), 'a shirt alone is buttoned').toHaveCount(0);
    await pick('Beyaz tişört');
    await expect(page.getByRole('checkbox', { name: 'Oduncu gömleği, Üstte' })).toBeChecked();
    await expect(page.getByRole('checkbox', { name: 'Beyaz tişört', exact: true })).toBeChecked();
    await expect(page.getByRole('tab', { name: 'Üst: Beyaz tişört, Oduncu gömleği' })).toBeVisible();
    await expect(front('Önü açık')).toBeChecked();
    for (const name of ['Önü açık', 'İlikli']) {
      const [cap, label] = [await front(name).boundingBox(), await text(page, name).boundingBox()];
      expect(label.width, `"${name}" is readable whole`).toBeGreaterThan(20);
      expect(cap.width).toBeGreaterThan(label.width);
      const [card, dress] = [await page.getByRole('checkbox', { name: 'Beyaz tişört', exact: true }).boundingBox(), await btn(page, 'Giydir').boundingBox()];
      expect(cap.y, 'below the pieces, covering none').toBeGreaterThanOrEqual(card.y + card.height);
      expect(cap.y + cap.height, 'right above the button').toBeLessThanOrEqual(dress.y);
    }
    await btn(page, 'Giydir').click();
    await expect(btn(page, 'Kombinlerime kaydet')).toBeVisible();
    await front('İlikli').click();
    await btn(page, 'Yeniden giydir (1 hak)').click();
    await expect.poll(() => sent).toEqual([['w-tee', 'w-shirt:open'], ['w-tee', 'w-shirt']]);
    await expect(btn(page, 'Kombinlerime kaydet')).toBeVisible();
    await front('Önü açık').click();
    await expect(btn(page, 'Kombinlerime kaydet'), 'drawn before: free and at once').toBeVisible();
    expect(sent).toHaveLength(2);
    await pick('Siyah atlet');
    await expect(page.getByRole('tab', { name: 'Üst: Siyah atlet, Oduncu gömleği' })).toBeVisible();
    await pick('Yeşil polo');
    await expect(page.getByRole('tab', { name: 'Üst: Yeşil polo', exact: true })).toBeVisible();
  });

  test('kazak varken gömlek ilikli çizilir; yedinci parça alınmaz', async ({ page }) => {
    const { sent, pick, slot } = await layered(page);
    await open(page, '/wardrobe?tab=try');
    await pick('Beyaz tişört');
    await pick('Oduncu gömleği');
    await slot('Kazak');
    await pick('Gri kazak');
    await expect(text(page, /gömlek ilikli çizilir/)).toBeVisible();
    await expect(page.getByRole('radio')).toHaveCount(0);
    for (const [s, name] of [['Dış giyim', 'Siyah ceket'], ['Alt', 'Mavi kot'], ['Ayakkabı', 'Beyaz spor ayakkabı'], ['Aksesuar', 'Lacivert şapka']]) {
      await slot(s);
      await pick(name);
    }
    await expect(text(page, /En fazla 6 parça/)).toBeVisible();
    await expect(page.getByRole('checkbox', { name: 'Lacivert şapka' })).not.toBeChecked();
    await btn(page, 'Giydir').click();
    await expect.poll(() => sent).toEqual([['w-tee', 'w-shirt', 'w-knit', 'w-coat', 'w-jean', 'w-shoe']]);
  });

  test('kaydedilen açık gömlek açık döner; eski kayıtlar yeni alan olmadan açılır', async ({ page }) => {
    const { sent, pick } = await layered(page);
    await open(page, '/wardrobe?tab=try');
    await pick('Beyaz tişört');
    await pick('Oduncu gömleği');
    await btn(page, 'Giydir').click();
    await btn(page, 'Kombinlerime kaydet').click();
    const entry = (await saved(page)).entries.find((e) => e.tryon);
    expect(entry.tryon.open).toBe(true);
    await open(page, `/wardrobe/try?id=${entry.id}`);
    await btn(page, 'Bununla devam et').click();
    await expect(page.getByRole('radio', { name: 'Önü açık' })).toBeChecked();
    await expect(btn(page, 'Kombinlerimde'), 'nothing to draw').toBeVisible();
    expect(sent).toHaveLength(1);
  });

  test('yeni alandan önce kaydedilen deneme açılır, gömleği ilikli sayılır', async ({ page }) => {
    const user = await register({ tier: 'plus' });
    const tee = piece({ id: 'w-tee' });
    const shirt = piece({ id: 'w-shirt', type: 'shirt', name: 'Mavi gömlek', color_hex: '#8FB0D8' });
    const old = await entryFor(user, {});
    const item = (w) => ({ slot: w.slot, type: w.type, name: w.name, color_hex: w.color_hex, color_name: w.color_name, wardrobe_id: w.id, source: 'wardrobe' });
    const tryon = (id, ws) => ({ ...old, id, tryon: { pieces: [] }, renders: { 0: DOT }, feedback: { 0: 'like' }, favorite: 0,
      rec: { ...old.rec, id, emotions: [], outfits: [{ ...old.rec.outfits[0], title: id, items: ws.map(item) }] } });
    await seed(page, { user, wardrobe: [tee, shirt], entries: [tryon('eski-tek', [shirt]), tryon('eski-cift', [tee, shirt])] });
    await open(page, '/wardrobe/try?id=eski-tek');
    await btn(page, 'Bununla devam et').click();
    await expect(page.getByRole('radio')).toHaveCount(0);
    await page.getByRole('checkbox', { name: 'Beyaz tişört' }).click();
    await expect(page.getByRole('radio', { name: 'Önü açık' }), 'a T-shirt added now: open is the default').toBeChecked();
    await open(page, '/wardrobe/try?id=eski-cift');
    await btn(page, 'Bununla devam et').click();
    await expect(page.getByRole('radio', { name: 'İlikli' })).toBeChecked();
  });

  // the demo is off for users: E2E_ONE_BY_ONE=1 for both `npm run build` and `npm test -- wardrobe -g "tek tek"`
  test('tek tek giydirme demosu aynı kuralları kullanır', async ({ page }) => {
    test.skip(!process.env.E2E_ONE_BY_ONE, 'needs the demo build');
    const { sent, pick, slot } = await layered(page);
    await open(page, '/wardrobe?tab=try');
    await pick('Beyaz tişört');
    await expect(page.getByRole('checkbox', { name: 'Beyaz tişört' })).toBeEnabled();
    await pick('Oduncu gömleği');
    await expect(page.getByRole('radio', { name: 'Önü açık' })).toBeChecked();
    await page.getByRole('radio', { name: 'İlikli' }).click();
    await expect.poll(() => sent).toEqual([['w-tee'], ['w-tee', 'w-shirt:open'], ['w-tee', 'w-shirt']]);
    await slot('Kazak');
    await pick('Gri kazak');
    await expect.poll(() => sent.at(-1)).toEqual(['w-tee', 'w-shirt', 'w-knit']);
  });

  test('kalıbı düzeltilen parça yeniden çizilir; aynı parçalara dönmek ücretsizdir', async ({ page }) => {
    await start(page, { wardrobe: closet() });
    const sent = [];
    await page.route('**/v1/wardrobe/tryon', (r) => {
      const b = r.request().postDataJSON();
      sent.push(b.pieces.map((p) => [p.id, p.cut ?? null]));
      return r.fulfill({ json: { image: DOT, remaining: 60 - sent.length, pieces: b.pieces.map((p) => ({ id: p.id, verdict: p.cut ? 'ok' : 'minor', note: p.cut ? '' : 'Paça daha dar çizildi' })) } });
    });
    const jean = () => page.getByRole('checkbox', { name: 'Mavi kot' });
    await open(page, '/wardrobe?tab=try');
    await page.getByRole('tab', { name: 'Alt', exact: true }).click();
    await jean().click();
    await btn(page, 'Giydir').click();
    await expect(text(page, 'Mavi kot: Paça daha dar çizildi'), 'what came out different is told').toBeVisible();
    // taken off and put on again: known already
    await jean().click();
    await btn(page, 'Giydir').click();
    await expect(btn(page, 'Geri al')).toBeEnabled();
    await jean().click();
    await btn(page, 'Giydir').click();
    await expect(btn(page, 'Kombinlerime kaydet')).toBeVisible();
    expect(sent).toHaveLength(1);

    await page.getByRole('tab', { name: 'Parçalarım' }).click();
    await btn(page, 'Mavi kot').click();
    await page.getByTestId('piece-cut').getByRole('radio', { name: 'Baggy' }).click();
    await btn(page, 'Kaydet').click();
    await page.getByRole('tab', { name: 'Model üzerinde dene' }).click();
    await btn(page, 'Baştan başla').click();
    await page.getByRole('tab', { name: /^Alt/ }).click();
    await jean().click();
    await btn(page, 'Giydir').click();
    await expect.poll(() => sent).toEqual([[['w-jean', null]], [['w-jean', 'relaxed']]]);
    await expect(text(page, /Paça daha dar/)).toHaveCount(0);
  });
});

test('Plus biten hesapta gardırop kilitlenir ama kombinler kalır', async ({ page }) => {
  const user = await register({ tier: 'plus' });
  const e = await entryFor(user, { mode: 'wardrobe' });
  sql('UPDATE users SET granted_until = 1 WHERE id = ?', user.id);
  await seed(page, { user, entries: [e], wardrobe: closet(), profile: { outfitMode: 'wardrobe' } });
  await open(page);
  await expect.poll(async () => (await saved(page)).tier).toBe('free');
  await expect(page.getByRole('radio', { name: 'Parçalar' })).toBeChecked();
  await tab(page, 'wardrobe').click();
  await expect(text(page, 'Kendi kıyafetlerinle kombin')).toBeVisible();
  expect((await saved(page)).wardrobe, 'nothing is deleted').toHaveLength(4);
  await page.reload();
  await ready(page);
  await tab(page, 'saved').click();
  await expect(page.getByRole('tab', { name: 'Tümü 2' })).toBeVisible();
});

for (const [colorScheme, family] of [['light', 'white'], ['dark', 'black']])
  test(`renk çubuğunda zemine karışan renk çerçeveyle ayrılır (${colorScheme})`, async ({ page }) => {
    await page.emulateMedia({ colorScheme });
    await seed(page, {
      user: await register({ tier: 'plus' }),
      wardrobe: [...closet(), piece({ slot: 'shoes', type: 'boots', name: 'Siyah bot', color_hex: '#1C1C1E', color_name: 'Siyah' })],
    });
    await open(page, '/wardrobe');
    const rim = (f) => page.getByTestId(`colour-${f}`).evaluate((el) => getComputedStyle(el).borderTopColor);
    expect(await rim(family)).not.toBe('rgba(0, 0, 0, 0)');
    expect(await rim('blue')).toBe('rgba(0, 0, 0, 0)');
  });

test('beyaz fonla kaydedilmiş parça gardırop açılınca saydam olur', async ({ page }) => {
  const [white, clear] = [piece({ id: 'w-white', cutoutUri: DOT }), piece({ id: 'w-clear', name: 'Lacivert kazak', color_hex: '#1F2A44', cutoutUri: DOT })];
  await start(page, { wardrobe: [white, clear] });
  const asked = [];
  await page.route('**/v1/wardrobe/cutout', (r) => {
    const b = r.request().postDataJSON();
    asked.push(b);
    const light = b.color_hex === white.color_hex;
    return r.fulfill({ json: { cutout: light ? `${DOT.slice(0, -4)}AAAA` : null, cutout_failed: false, already_clear: !light, remaining: 199 } });
  });
  await open(page, '/wardrobe');
  await expect.poll(async () => (await saved(page)).wardrobe.map((w) => w.clear)).toEqual([true, true]);
  const now = (await saved(page)).wardrobe;
  expect(now.find((w) => w.id === 'w-white').cutoutUri).not.toBe(DOT);
  expect(now.find((w) => w.id === 'w-clear').cutoutUri).toBe(DOT);
  expect(asked.map((b) => b.shot)).toEqual([true, true]);
});

test('saydam yapılamayan parça olduğu gibi kalır, üç denemeden sonra bir daha sorulmaz', async ({ page }) => {
  const user = await start(page, { wardrobe: [piece({ id: 'w-white', cutoutUri: DOT })] });
  const e = await entryFor(user);
  let asked = 0;
  await page.route('**/v1/wardrobe/cutout', (r) => (asked++, r.fulfill({ json: { cutout: null, cutout_failed: true, already_clear: false, remaining: 200 } })));
  const tries = async () => (await saved(page)).wardrobe[0].clearTries;
  // the result screen asks as well as the wardrobe
  await api('/v1/sync', { token: user.token, body: { items: [{ k: `e:${e.id}`, v: e, mtime: Date.now() }] } });
  for (const [n, url] of ['/wardrobe', '/wardrobe', `/result/${e.id}`].entries()) {
    await open(page, url);
    await expect.poll(tries, { timeout: 15_000 }).toBe(n + 1);
  }
  await open(page, '/wardrobe');
  await expect(btn(page, 'Beyaz tişört')).toBeVisible();
  await page.waitForTimeout(800);
  expect(asked).toBe(3);
  expect((await saved(page)).wardrobe[0].cutoutUri).toBe(DOT);
});

test('Plus olmayan hesapta parçalar arka planda işlenmez', async ({ page }) => {
  await seed(page, { user: await register({ tier: 'premium' }), wardrobe: [piece({ cutoutUri: DOT })] });
  let asked = 0;
  await page.route('**/v1/wardrobe/cutout', (r) => (asked++, r.fulfill({ status: 402, json: { detail: 'PLUS_REQUIRED' } })));
  await open(page, '/wardrobe');
  await expect(text(page, 'Kendi kıyafetlerinle kombin')).toBeVisible();
  await page.waitForTimeout(800);
  expect(asked).toBe(0);
});

test('seçilen kalıp kombin isteğine ve ikinci cihaza gider', async ({ page, browser }) => {
  const [top, , jean, shoe] = closet();
  const user = await start(page, { wardrobe: [top, jean, shoe] });
  await open(page, '/wardrobe');
  await btn(page, 'Mavi kot').click();
  await page.getByTestId('piece-cut').getByRole('radio', { name: 'Baggy' }).click();
  await btn(page, 'Kaydet').click();
  await tab(page, 'index').click();
  await page.getByRole('radio', { name: /Gardırobumdan/ }).click();
  const asked = page.waitForRequest('**/v1/recommend');
  await makeOutfit(page);
  const sent = Object.fromEntries((await asked).postDataJSON().wardrobe.map((w) => [w.id, w.cut ?? null]));
  expect(sent).toEqual({ 'w-top': null, 'w-jean': 'relaxed', 'w-shoe': null });
  await expect.poll(async () => (await api('/v1/sync', { token: user.token })).json.items.find((i) => i.k === 'w:w-jean')?.v.cut, { timeout: 15_000 }).toBe('relaxed');
  const other = await (await browser.newContext()).newPage();
  await seed(other, { user });
  await open(other, '/wardrobe');
  await expect(btn(other, 'Mavi kot')).toBeVisible({ timeout: 15_000 });
  await btn(other, 'Mavi kot').click();
  await expect(other.getByTestId('piece-cut').getByRole('radio', { name: 'Baggy' })).toBeChecked();
  // tapped again: no cut
  await other.getByTestId('piece-cut').getByRole('radio', { name: 'Baggy' }).click();
  await btn(other, 'Kaydet').click();
  await expect.poll(async () => (await saved(other)).wardrobe.find((w) => w.id === 'w-jean').cut).toBeNull();
  await other.context().close();
});
