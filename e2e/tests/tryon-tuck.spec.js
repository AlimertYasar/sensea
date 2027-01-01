// "Try on a model": the top inside or outside the trousers. The numbers are the owner's scenarios. The drawings are faked
// where what is asked for or what comes back matters; the credits are the real server's (without keys it draws a sample).
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { REPO } from '../lib/env.mjs';
import { api, btn, DOT, entryFor, expect, open, piece, register, saved, seed, test, text } from '../lib/fixtures.mjs';

const { E2E_SHOTS } = process.env;
const LARGE = Number(process.env.EXPO_PUBLIC_TEST_FONT_SCALE) || 1; // the build was made with larger text
const of = (id, slot, type, name, color_hex, more) => piece({ id, slot, type, name, color_hex, ...more });
const TEE = of('w-tee', 'top', 'tshirt', 'Beyaz tişört', '#F4F4F2');
const SHIRT = of('w-shirt', 'top', 'shirt', 'Mavi gömlek', '#8FB0D8');
const JEAN = of('w-jean', 'bottom', 'jeans', 'Mavi kot', '#35507A');
const TROUSERS = of('w-trousers', 'bottom', 'trousers', 'Gri pantolon', '#6B6B6B');
const closet = () => [
  TEE, SHIRT, of('w-knit', 'top', 'knit', 'Gri kazak', '#8A8A8A'), JEAN, TROUSERS,
  of('w-dress', 'one_piece', 'dress', 'Yeşil elbise', '#2E5A3C'), of('w-shoe', 'shoes', 'sneakers', 'Beyaz spor ayakkabı', '#F4F4F2'),
];

const start = async (page, data) => {
  const user = await register({ tier: 'plus' });
  await seed(page, { user, ...data });
  return user;
};
const pick = (page, name) => page.getByRole('checkbox', { name }).click();
const slot = (page, name) => page.getByRole('tab', { name: new RegExp(`^${name}`) }).click();
const radio = (page, name) => page.getByRole('radio', { name, exact: true });
const wear = async (page, ...steps) => {
  for (const [where, name] of steps) {
    await slot(page, where);
    await pick(page, name);
  }
};
const SAVE = 'Kombinlerime kaydet';
const AGAIN = 'Yeniden giydir (1 hak)';
const left = async (user) => (await api('/v1/me', { token: user.token })).json.tryons_left;

/** What each request for a drawing asked for; `fake` answers with a picture named after the choice. */
const watch = async (page, { fake = true } = {}) => {
  const sent = [];
  await page.route('**/v1/wardrobe/tryon', (r) => {
    const b = r.request().postDataJSON();
    sent.push({ tuck: b.tuck, pieces: b.pieces.map((p) => p.id + (p.worn_open ? ':open' : '')) });
    if (!fake) return r.continue();
    return r.fulfill({ json: { image: `${DOT}#${b.tuck ?? 'none'}`, remaining: 60 - sent.length, pieces: b.pieces.map((p) => ({ id: p.id, verdict: 'ok', note: '' })) } });
  });
  return sent;
};
const picture = (page, name) => page.locator(`img[src$="#${name}"]`).filter({ visible: true });

test('20-22, 28-29: seçim kendiliğinden çizdirmez, yeniden giydirmek 1 hak, eski hâle dönmek ücretsiz', async ({ page }) => {
  // a piece saved on a white background sends clean-up requests of its own meanwhile
  const user = await start(page, { wardrobe: [...closet(), of('w-old', 'outer', 'jacket', 'Siyah ceket', '#1C1C1E', { cutoutUri: DOT })] });
  const cutouts = [];
  await page.route('**/v1/wardrobe/cutout', (r) => (cutouts.push(1), r.fulfill({ json: { cutout: null, cutout_failed: false, already_clear: true, remaining: 199 } })));
  const counted = [];
  page.on('request', (r) => r.url().endsWith('/v1/events') && counted.push(r.postDataJSON()));
  const sent = await watch(page, { fake: false });
  await open(page, '/wardrobe?tab=try');
  await wear(page, ['Üst', 'Beyaz tişört'], ['Alt', 'Mavi kot']);
  await expect(radio(page, 'Dışında')).toBeChecked();
  await expect(radio(page, 'İçinde')).not.toBeChecked();
  await btn(page, 'Giydir').click();
  await expect(btn(page, SAVE)).toBeVisible({ timeout: 20_000 });
  expect(sent).toEqual([{ tuck: 'out', pieces: ['w-tee', 'w-jean'] }]);
  expect(await left(user)).toBe(59);

  await radio(page, 'İçinde').click();
  await expect(btn(page, AGAIN), 'the button says what it costs').toBeVisible();
  expect(sent, 'nothing is drawn by itself').toHaveLength(1);
  await btn(page, AGAIN).click();
  await expect(btn(page, SAVE)).toBeVisible({ timeout: 20_000 });
  expect(sent[1].tuck).toBe('in');
  expect(await left(user)).toBe(58);

  await radio(page, 'Dışında').click();
  await expect(btn(page, SAVE), 'drawn before: at once, without the button').toBeVisible();
  await expect(radio(page, 'Dışında')).toBeChecked();
  expect(sent).toHaveLength(2);
  expect(await left(user)).toBe(58);
  await btn(page, 'Geri al').click();
  await expect(radio(page, 'İçinde'), 'undo brings the choice back too').toBeChecked();
  await expect(btn(page, SAVE)).toBeVisible();

  await expect.poll(() => cutouts.length).toBe(1);
  await expect.poll(() => counted.filter((e) => e.name === 'tryon_tuck_change')).toEqual(Array(2).fill({ name: 'tryon_tuck_change' }));
});

test('22: önceki hâlin kendi görseli geri gelir', async ({ page }) => {
  await start(page, { wardrobe: closet() });
  await watch(page);
  await open(page, '/wardrobe?tab=try');
  await wear(page, ['Üst', 'Beyaz tişört'], ['Alt', 'Mavi kot']);
  await btn(page, 'Giydir').click();
  await expect(picture(page, 'out')).toBeVisible();
  await radio(page, 'İçinde').click();
  await expect(picture(page, 'out'), 'the drawing stays until a new one is asked for').toBeVisible();
  await btn(page, AGAIN).click();
  await expect(picture(page, 'in')).toBeVisible();
  await radio(page, 'Dışında').click();
  await expect(picture(page, 'out')).toBeVisible();
});

test('23, 25: kazakta ve elbisede seçim yok; kazak çıkınca önceki seçim geri gelir', async ({ page }) => {
  await start(page, { wardrobe: closet() });
  const sent = await watch(page);
  await open(page, '/wardrobe?tab=try');
  await pick(page, 'Beyaz tişört');
  await expect(page.getByRole('radio'), 'no trousers yet').toHaveCount(0);
  await wear(page, ['Alt', 'Mavi kot']);
  await radio(page, 'İçinde').click();
  await wear(page, ['Kazak', 'Gri kazak']);
  await expect(page.getByRole('radio')).toHaveCount(0);
  await btn(page, 'Giydir').click();
  await expect(btn(page, SAVE)).toBeVisible();
  expect(sent).toEqual([{ tuck: undefined, pieces: ['w-tee', 'w-knit', 'w-jean'] }]);
  await pick(page, 'Gri kazak'); // off again
  await expect(radio(page, 'İçinde')).toBeChecked();
  await wear(page, ['Alt', 'Gri pantolon']);
  await expect(radio(page, 'İçinde'), 'other trousers: the choice stays').toBeChecked();
  await wear(page, ['Elbise', 'Yeşil elbise']);
  await expect(page.getByRole('radio')).toHaveCount(0);
});

/** Both choices: in one place, each under the name of its piece, nothing cut off or sticking out. */
const inPlace = async (page, names, options, dress) => {
  const { width } = page.viewportSize();
  const boxes = [];
  for (const [n, key] of ['front', 'tuck'].entries()) {
    const box = page.getByTestId(`choice-${key}`);
    await expect(box).toBeInViewport({ ratio: 1 });
    await expect(box).toHaveAttribute('aria-label', names[n]);
    const [b, caption] = [await box.boundingBox(), await box.locator('xpath=preceding-sibling::*').boundingBox()];
    await expect(box.locator('xpath=preceding-sibling::*')).toHaveText(names[n]);
    expect(b.x).toBeGreaterThanOrEqual(0);
    expect(b.x + b.width).toBeLessThanOrEqual(width);
    expect(caption.y + caption.height, 'its piece is named right above it').toBeLessThanOrEqual(b.y);
    expect(b.y - caption.y - caption.height).toBeLessThan(8);
    expect(b.height).toBeGreaterThanOrEqual(44);
    boxes.push(b);
  }
  const button = await btn(page, dress).boundingBox();
  if (LARGE > 1) expect(boxes[0].y + boxes[0].height, 'large text: one above the other').toBeLessThan(boxes[1].y);
  else expect(boxes[0].y, 'side by side').toBe(boxes[1].y);
  expect(boxes[1].y + boxes[1].height).toBeLessThanOrEqual(button.y);
  expect(button.y - boxes[1].y - boxes[1].height, 'right above the button').toBeLessThan(16);
  for (const label of options) {
    const cut = await radio(page, label).evaluate((el) => [...el.querySelectorAll('*'), el].some((x) => x.scrollWidth > x.clientWidth + 1));
    expect(cut, `"${label}" is readable whole`).toBe(false);
  }
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width);
};

test('24: tişört + açık gömlekte iki seçim aynı yerde, parça adıyla', async ({ page }) => {
  await start(page, { wardrobe: closet() });
  const sent = await watch(page);
  await open(page, '/wardrobe?tab=try');
  await wear(page, ['Üst', 'Beyaz tişört'], ['Üst', 'Mavi gömlek'], ['Alt', 'Gri pantolon']);
  await inPlace(page, ['Gömlek', 'Tişört'], ['Önü açık', 'İlikli', 'İçinde', 'Dışında'], 'Giydir');
  await expect(radio(page, 'Dışında')).toBeChecked();
  await radio(page, 'İçinde').click();
  await btn(page, 'Giydir').click();
  await expect(btn(page, SAVE)).toBeVisible();
  // buttoned: the choice is about the shirt now, with its own default
  await radio(page, 'İlikli').click();
  await inPlace(page, ['Gömlek', 'Gömlek'], ['Önü açık', 'İlikli', 'İçinde', 'Dışında'], AGAIN);
  await expect(radio(page, 'İçinde')).toBeChecked();
  await radio(page, 'Dışında').click();
  await btn(page, AGAIN).click();
  await expect.poll(() => sent).toEqual([
    { tuck: 'in', pieces: ['w-tee', 'w-shirt:open', 'w-trousers'] }, { tuck: 'out', pieces: ['w-tee', 'w-shirt', 'w-trousers'] }]);
});

test('26: kaydedilen seçim "Bununla devam et" ile döner', async ({ page }) => {
  await start(page, { wardrobe: closet() });
  const sent = await watch(page);
  await open(page, '/wardrobe?tab=try');
  await wear(page, ['Üst', 'Beyaz tişört'], ['Alt', 'Mavi kot']);
  await radio(page, 'İçinde').click();
  await btn(page, 'Giydir').click();
  await btn(page, SAVE).click();
  await expect.poll(async () => (await saved(page)).entries.find((e) => e.tryon)?.tryon.tuck).toBe('in');
  await page.reload(); // nothing is left in memory
  await open(page, '/saved');
  await btn(page, /tişört/i).first().click();
  await btn(page, 'Bununla devam et').click();
  await expect(radio(page, 'İçinde')).toBeChecked();
  await expect(btn(page, 'Kombinlerimde'), 'nothing to draw').toBeVisible();
  expect(sent).toHaveLength(1);
});

/** A try-on saved before the choice existed. */
const older = async (user, id, ws) => {
  const e = await entryFor(user, {});
  const item = (w) => ({ slot: w.slot, type: w.type, name: w.name, color_hex: w.color_hex, color_name: w.color_name, wardrobe_id: w.id, source: 'wardrobe' });
  return { ...e, id, tryon: { pieces: [] }, renders: { 0: DOT }, feedback: { 0: 'like' }, favorite: 0,
    rec: { ...e.rec, id, emotions: [], outfits: [{ ...e.rec.outfits[0], title: id, items: ws.map(item) }] } };
};

test('27: eski kayıt seçimsiz gelir; dokununca "Yeniden giydir" çıkar', async ({ page }) => {
  const user = await register({ tier: 'plus' });
  await seed(page, { user, wardrobe: closet(), entries: [await older(user, 'eski', [SHIRT, TROUSERS])] });
  const sent = await watch(page);
  await open(page, '/wardrobe/try?id=eski');
  await btn(page, 'Bununla devam et').click();
  await expect(page.getByRole('radio')).toHaveCount(2);
  for (const name of ['İçinde', 'Dışında']) await expect(radio(page, name)).not.toBeChecked();
  await expect(btn(page, 'Kombinlerimde'), 'no new drawing is asked for').toBeVisible();
  await radio(page, 'İçinde').click(); // even what would be the default: how it was drawn isn't known
  await expect(btn(page, AGAIN)).toBeVisible();
  expect(sent).toHaveLength(0);
  await btn(page, AGAIN).click();
  await expect(btn(page, SAVE)).toBeVisible();
  expect(sent[0].tuck).toBe('in');
  await btn(page, 'Geri al').click();
  await expect(radio(page, 'İçinde'), 'back at the old one: neither again').not.toBeChecked();
});

test('28: çizim servisi hata verince hak düşmez', async ({ page }) => {
  const user = await start(page, { wardrobe: closet() });
  await page.route('**/v1/wardrobe/tryon', (r) => r.fulfill({ status: 502, json: { detail: 'TRYON_FAILED' } }));
  await open(page, '/wardrobe?tab=try');
  await wear(page, ['Üst', 'Beyaz tişört'], ['Alt', 'Mavi kot']);
  await radio(page, 'İçinde').click();
  await btn(page, 'Giydir').click();
  await expect(text(page, /Bu sefer iyi bir görsel çıkmadı/)).toBeVisible();
  await expect(radio(page, 'İçinde'), 'the choice is kept for the next try').toBeChecked();
  await expect(btn(page, 'Giydir')).toBeEnabled();
  expect(await left(user)).toBe(60);
});

// the demo is off for users: E2E_ONE_BY_ONE=1 for both `npm run build` and `npm test -- tryon-tuck -g "tek tek"`
test('tek tek giydirme demosu aynı kuralları kullanır', async ({ page }) => {
  test.skip(!process.env.E2E_ONE_BY_ONE, 'needs the demo build');
  await start(page, { wardrobe: closet() });
  const sent = await watch(page);
  await open(page, '/wardrobe?tab=try');
  await pick(page, 'Mavi gömlek');
  await expect.poll(() => sent.length).toBe(1);
  await wear(page, ['Alt', 'Gri pantolon']);
  await expect.poll(() => sent.at(-1)).toEqual({ tuck: 'in', pieces: ['w-shirt', 'w-trousers'] });
  await expect(page.getByRole('checkbox', { name: 'Gri pantolon' })).toBeEnabled();
  await radio(page, 'Dışında').click();
  await expect.poll(() => sent.at(-1)).toEqual({ tuck: 'out', pieces: ['w-shirt', 'w-trousers'] });
  await expect(picture(page, 'out')).toBeVisible();
  await radio(page, 'İçinde').click();
  await expect(picture(page, 'in')).toBeVisible();
  expect(sent).toHaveLength(3);
});

/** With the folds of the app's own garment picture, so a screenshot shows pieces instead of dots. */
const pictured = (p) => ({ ...p, photoUri: `data:image/webp;base64,${readFileSync(path.join(REPO, 'mobile/assets/garments', `${p.type}-light.webp`)).toString('base64')}` });
const SIZES = { iphone13: { width: 390, height: 844 }, 'iphone17-pro-max': { width: 440, height: 956 } };
const WORDS = {
  tr: { names: ['Gömlek', 'Tişört'], options: ['Önü açık', 'İlikli', 'İçinde', 'Dışında'], slots: ['Üst', 'Alt'], dress: 'Giydir' },
  en: { names: ['Shirt', 'T-shirt'], options: ['Open', 'Buttoned', 'Tucked in', 'Untucked'], slots: ['Top', 'Bottom'], dress: 'Try it on' },
};
for (const [device, viewport] of Object.entries(SIZES))
  for (const colorScheme of ['light', 'dark'])
    for (const [locale, w] of Object.entries(WORDS))
      test(`iki seçim ${device} ${colorScheme} ${locale}`, async ({ page }) => {
        await page.setViewportSize(viewport);
        await page.emulateMedia({ colorScheme });
        await seed(page, { user: await register({ tier: 'plus' }), wardrobe: closet().map(pictured), profile: { locale } });
        await open(page, '/wardrobe?tab=try');
        const shot = async (name) => E2E_SHOTS && page.screenshot({ path: path.join(E2E_SHOTS, `icinde-${name}-${device}-${colorScheme}-${locale}${LARGE > 1 ? `-yazi${LARGE}` : ''}.png`) });
        await wear(page, [w.slots[0], 'Beyaz tişört'], [w.slots[1], 'Mavi kot']);
        const card = await page.getByRole('checkbox', { name: 'Mavi kot' }).boundingBox();
        const one = await page.getByTestId('choice-tuck').boundingBox();
        if (LARGE === 1) expect(card.y + card.height, 'covers no piece').toBeLessThanOrEqual(one.y);
        await shot('tek');
        await wear(page, [w.slots[0], 'Mavi gömlek']);
        await page.waitForTimeout(350); // pictures settle
        await shot('iki');
        await inPlace(page, w.names, w.options, w.dress);
        if (LARGE === 1) {
          const tee = await page.getByRole('checkbox', { name: 'Beyaz tişört', exact: true }).boundingBox();
          const front = await page.getByTestId('choice-front').locator('xpath=preceding-sibling::*').boundingBox();
          expect(tee.y + tee.height, 'covers no piece').toBeLessThanOrEqual(front.y);
        }
      });
