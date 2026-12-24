// The journal, Kombinlerim, the monthly report, weekly challenges and planning ahead.
import fs from 'node:fs';
import path from 'node:path';
import { REPO } from '../lib/env.mjs';
import { DAY, api, btn, entryFor, expect, open, register, saved, seed, tab, test, text } from '../lib/fixtures.mjs';

const noon = (daysAgo) => new Date().setHours(12, 0, 0, 0) - daysAgo * DAY;
const field = (page) => page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true });

async function account({ tier = 'premium' } = {}) {
  const user = await register({ tier });
  return {
    user,
    happy: await entryFor(user, { text: 'Çok mutluyum', at: noon(0) }),
    tired: await entryFor(user, { text: 'Yorgunum', at: noon(0) - 3_600_000, occasion: 'work' }),
    calm: await entryFor(user, { text: 'Sakinim', at: noon(40), feedback: { 0: 'like' }, favorite: 0 }),
  };
}

test('takvim: günün kayıtları açılır, seçilen silinir, eski aya gidilir', async ({ page }) => {
  const { user, happy, tired, calm } = await account();
  await seed(page, { user, entries: [happy, tired, calm] });
  await open(page, '/journal');
  await btn(page, /, 2 kayıt/).click();
  await expect(text(page, /Yorgun/).last()).toBeVisible();
  await btn(page, 'Seç').click();
  await page.getByRole('checkbox', { name: /Yorgun/ }).click();
  page.once('dialog', (d) => d.accept());
  await btn(page, 'Sil (1)').click();
  await expect.poll(async () => (await saved(page)).entries.map((e) => e.id)).toEqual([happy.id, calm.id]);
  await expect(btn(page, /Mutlu, 1 kayıt/)).toBeVisible();
  await btn(page, /Mutlu, 1 kayıt/).click();
  await page.waitForURL(`**/result/${happy.id}*`);
  await btn(page, 'Geri').click();
  for (let i = 0; i < 2 && !(await btn(page, /Sakin, 1 kayıt/).count()); i++) await btn(page, 'Önceki ay').click();
  await expect(btn(page, /Sakin, 1 kayıt/)).toBeVisible();
});

test('kombinlerim: sekmeler, filtre, arama ve toplu işlemler', async ({ page }) => {
  const { user, happy, tired, calm } = await account();
  await seed(page, { user, entries: [happy, tired, calm] });
  await open(page, '/saved');
  await expect(page.getByRole('tab', { name: 'Tümü 6' })).toBeVisible();
  await btn(page, 'Yorgun', { exact: true }).click();
  await expect(text(page, '2 kombin')).toBeVisible();
  await btn(page, 'Temizle').click();
  await page.getByLabel('Kombin, parça ya da renk ara').fill('MUTLU YOK BÖYLE');
  await expect(text(page, 'Bu arama ya da filtrelere uyan kombin yok.')).toBeVisible();
  const word = happy.rec.outfits[0].items[0].name.toLocaleUpperCase('tr');
  await page.getByLabel('Kombin, parça ya da renk ara').fill(word);
  await expect(btn(page, /Uyumlu Ton, Mutlu/)).toBeVisible();
  await page.getByLabel('Kombin, parça ya da renk ara').fill('');

  await btn(page, 'Seç').click();
  await btn(page, 'Tümünü seç').click();
  await btn(page, 'Kaydet (5)').click();
  await expect(page.getByRole('tab', { name: 'Kaydedilenler 6' })).toBeVisible();
  await page.getByRole('tab', { name: /Kaydedilenler/ }).click();
  await btn(page, 'Seç').click();
  await btn(page, 'Tümünü seç').click();
  await btn(page, 'Kaydedilenlerden çıkar (6)').click();
  await expect(text(page, /Henüz kaydettiğin kombin yok/)).toBeVisible();
  expect((await saved(page)).entries).toHaveLength(3);
});

const LOOK = `data:image/webp;base64,${fs.readFileSync(path.join(REPO, 'mobile/assets/looks/w-old-knit.webp')).toString('base64')}`;

/** Swipes with a finger, from one point to another. */
async function swipe(page, from, dx) {
  const cdp = await page.context().newCDPSession(page);
  const at = (x) => [{ x, y: from.y }];
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: at(from.x) });
  for (let i = 1; i <= 10; i++) {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: at(from.x + (dx * i) / 10) });
    await page.waitForTimeout(16);
  }
  await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
}

for (const [device, viewport] of [['iphone13', { width: 390, height: 844 }], ['iphone17promax', { width: 440, height: 956 }]])
  for (const colorScheme of ['light', 'dark'])
    test.describe(`kombin kartı, ${device} ${colorScheme}`, () => {
      test.use({ viewport, colorScheme });
      test('gerçekçi kombin kaydırılır: önce fotoğraf, sonra parçalar', async ({ page }) => {
        const { user, happy, tired, calm } = await account();
        const real = { ...happy, mode: 'real', renders: { 0: LOOK, 1: LOOK } };
        await seed(page, { user, entries: [real, { ...tired, mode: 'real', renders: { 0: LOOK } }, calm] });
        await open(page, '/saved');
        const shot = async (name) => {
          await page.waitForTimeout(700);
          if (process.env.E2E_SHOTS) await page.screenshot({ path: path.join(process.env.E2E_SHOTS, `kart-${name}-${device}-${colorScheme}.png`) });
        };
        // three outfits have a photo, the other three only their pieces: nothing to swipe there
        const toPieces = btn(page, /^Parçaları göster/);
        await expect(toPieces).toHaveCount(3);
        const card = btn(page, /, Mutlu, /).first();
        const box = await card.boundingBox();
        await shot('foto');
        await swipe(page, { x: box.x + box.width * 0.8, y: box.y + box.height * 0.3 }, -box.width * 0.7);
        await expect(btn(page, /^Fotoğrafı göster/)).toHaveCount(1);
        expect(page.url()).toContain('/saved'); // a swipe is not a tap
        await shot('parca');
        await btn(page, /^Fotoğrafı göster/).click();
        await expect(toPieces).toHaveCount(3);
        // a tap on the photo picks the outfit while selecting, and opens it otherwise
        await btn(page, 'Seç').click();
        await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height * 0.3);
        await expect(page.getByRole('checkbox', { checked: true })).toHaveCount(1);
        await btn(page, 'Bitti').click();
        await page.touchscreen.tap(box.x + box.width / 2, box.y + box.height * 0.3);
        await page.waitForURL(`**/result/${happy.id}*`);
      });
    });

test('boş hesap: her ekran ne yapılacağını söyler', async ({ page }) => {
  const user = await register();
  await seed(page, { user });
  await open(page, '/journal');
  await expect(text(page, /Bu ay kayıt yok|Henüz kayıt yok/)).toBeVisible();
  await tab(page, 'saved').click();
  await expect(text(page, /Henüz kombinin yok/)).toBeVisible();
  await btn(page, 'Kombin oluştur').click();
  await expect(field(page)).toBeVisible();
  await open(page, '/report');
  await expect(text(page, /Bu ay henüz okuma yok/)).toBeVisible();
});

test('aylık rapor ve haftanın görevleri kayıtları sayar', async ({ page }) => {
  const { user, happy, tired } = await account();
  happy.worn = 0;
  await seed(page, { user, entries: [happy, tired] });
  await open(page, '/report');
  await expect(text(page, /ayında en çok/)).toBeVisible();
  await expect(text(page, 'Okuma').locator('..')).toContainText('2');
  await open(page, '/challenges');
  await expect(text(page, /^Bu hafta \d\/3$/)).toBeVisible();
});

test.describe('plan', () => {
  test('yarın planlanır, düzenlenir, silinir ve hesaba yazılır', async ({ page }) => {
    const user = await register();
    await seed(page, { user });
    await open(page);
    await btn(page, /Yarını planla/).click();
    const sheet = page.getByRole('dialog');
    await expect(sheet.getByRole('button', { name: 'Planı kaydet' })).toBeDisabled();
    await sheet.getByRole('button', { name: 'İş/toplantı' }).click();
    await sheet.getByLabel(/^Kısa not/).fill('Saat 10’da sunum');
    await sheet.getByRole('button', { name: 'Planı kaydet' }).click();
    await expect(text(page, /Yarın: İş\/toplantı/)).toBeVisible();
    const stored = async () => (await api('/v1/sync', { token: user.token })).json.items.filter((i) => i.k.startsWith('t:') && i.v);
    await expect.poll(async () => (await stored())[0]?.v).toMatchObject({ activity: 'work', note: 'Saat 10’da sunum' });
    await btn(page, /İş\/toplantı/).first().click();
    await page.getByRole('dialog').getByRole('button', { name: 'Planı sil' }).click();
    await expect(btn(page, /Yarını planla/)).toBeVisible();
    await expect.poll(stored).toHaveLength(0);
  });

  test('bugünün planı: kombin yalnızca düğmeyle ve bir kez oluşur', async ({ page }) => {
    const user = await register();
    const d = new Date();
    const date = new Intl.DateTimeFormat('en-CA', { timeZone: 'Europe/Istanbul' }).format(d);
    await seed(page, { user, plans: [{ date, activity: 'work', mood: 'confident', entryId: null, updatedAt: Date.now() }] });
    let asked = 0;
    page.on('request', (r) => r.url().endsWith('/v1/recommend') && r.method() === 'POST' && asked++);
    await open(page);
    await expect(text(page, /Bugünün planı: İş\/toplantı/)).toBeVisible();
    await page.waitForTimeout(500);
    expect(asked).toBe(0);
    await btn(page, 'Kombinimi oluştur').first().click();
    await page.waitForURL(/\/result\//);
    await btn(page, 'Geri').click();
    await btn(page, /Kombinini gör/).click();
    await page.waitForURL(/\/result\//);
    expect(asked).toBe(1);
    expect((await saved(page)).entries[0].occasion).toBe('work');
  });
});
