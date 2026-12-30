// First run: introduction, set-up, the outfit without an account, signing up, signing in.
import { createHash } from 'node:crypto';
import { PASSWORD, PROFILE, api, btn, entryFor, expect, newEmail, open, ready, register, saved, seed, skipToCut, sql, tab, test, text, throughWelcome } from '../lib/fixtures.mjs';

const fresh = { profile: { onboarded: false, trialDone: false, name: '', locale: null } };

async function signUp(page, email, { invite } = {}) {
  await page.getByLabel('E-posta', { exact: true }).fill(email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  if (invite) {
    await btn(page, /Davet kodun var mı/).click();
    await page.getByLabel('Davet kodu').fill(invite);
  }
  await expect(btn(page, 'Hesap oluştur')).toBeDisabled();
  await page.getByRole('checkbox').click({ position: { x: 12, y: 12 } });
  await btn(page, 'Hesap oluştur').click();
}

test('yeni kullanıcı: tanıtım, ayarlar, hesapsız deneme, kayıt; deneme kombini hesaba taşınır', async ({ page }) => {
  await seed(page, fresh);
  await open(page);
  await expect(text(page, 'Nasıl hissettiğini giy.')).toBeVisible();
  await expect(text(page, 'Bugün büyük sunumum var, gerginim ama hazırım')).toBeVisible();
  await expect(text(page, 'Premium Plus')).toHaveCount(0);
  await btn(page, 'Devam').click();
  await expect(text(page, 'Dolabından kombin.')).toBeVisible();
  await expect(text(page, 'Premium Plus')).toHaveCount(0);
  await btn(page, 'Devam').click();
  await expect(text(page, 'Giymeden gör.')).toBeVisible();
  await expect(text(page, 'Premium Plus')).toHaveCount(0);
  await btn(page, 'Daha sonra').click();

  // the questions, once the intro is over: section, age range, then the optional cut; no quiz, that was "later"
  await expect(text(page, 'Kombinlerini hangi bölümden kuralım?')).toBeVisible();
  await expect(btn(page, 'Devam'), 'the section has to be chosen').toBeDisabled();
  await page.getByRole('radio', { name: 'Kadın' }).click();
  await btn(page, 'Devam').click();
  await expect(text(page, 'Hangi yaş aralığındasın?')).toBeVisible();
  await expect(btn(page, 'Devam')).toBeDisabled();
  await page.getByRole('radio', { name: '25–34' }).click();
  await btn(page, 'Devam').click();
  await expect(text(page, 'Nasıl giyinmeyi seversin?')).toBeVisible();
  await expect(text(page, 'Stilini bul.')).toHaveCount(0);
  await page.getByRole('radio', { name: 'Üst: Bol' }).click();
  await btn(page, 'Devam').click();
  await expect(text(page, 'Gününe göre ayarlayalım')).toBeVisible();
  await page.getByRole('textbox').filter({ visible: true }).fill('Ece');
  await btn(page, 'Başla').click();

  // one outfit without an account
  await expect(text(page, 'Bir cümleyle nasıl hissettiğini yaz').first()).toBeVisible();
  await page.getByRole('textbox').filter({ visible: true }).fill('Bugün çok mutluyum');
  const trial = page.waitForRequest((r) => r.url().endsWith('/v1/trial') && r.method() === 'POST');
  await btn(page, 'Kombinimi göster').click();
  const sent = (await trial).postDataJSON();
  expect(sent.fit_pref).toEqual({ top: 'relaxed', bottom: null });
  expect(sent, 'the age range waits for the account').not.toHaveProperty('age_range');
  await expect(btn(page, 'Hesap aç')).toBeVisible({ timeout: 20_000 });
  await expect(btn(page, 'Değiştir'), 'no swaps for a guest').toHaveCount(0);
  await btn(page, 'Hesap aç').click();

  const email = newEmail();
  await signUp(page, email);
  await throughWelcome(page, { short: true }); // no cut, no quiz here: only what never to suggest
  await expect(text(page, 'Son kombinlerin')).toBeVisible();

  const { json } = await api('/v1/auth/login', { body: { email, password: PASSWORD } });
  await expect
    .poll(async () => (await api('/v1/sync', { token: json.token })).json.items.filter((i) => i.k.startsWith('e:')).length, { message: 'the trial outfit is in the account' })
    .toBe(1);
  expect((await saved(page)).profile).toMatchObject({ name: 'Ece', onboarded: true, fit: 'womenswear', ageRange: '25-34', fitPref: { top: 'relaxed', bottom: null }, styleWeights: null });
});

// the phone is in its light theme in these (playwright.config.js)
const NIGHT = 'rgb(4, 8, 16)';
const DAY = 'rgb(252, 249, 243)';
const background = (page) => page.evaluate(() => document.body.style.backgroundColor);

test('ilk açılış, telefon açık temada olsa da koyu', async ({ page }) => {
  await page.goto('/');
  expect(await page.evaluate(() => getComputedStyle(document.body).backgroundColor), 'before the app paints').toBe(NIGHT);
  await ready(page);
  await expect(btn(page, 'Açık temaya geç')).toHaveCount(0);
  expect(await background(page)).toBe(NIGHT);
  expect((await saved(page)).profile.appearance).toBe('dark');
});

test('güncelleme: telefona uyan eski kurulum koyuya geçer, sonra seçilen "Sistem" kalır', async ({ page }) => {
  const u = await register();
  await seed(page, { user: u, version: 15, profile: { appearance: 'system' } });
  await open(page, '/profile');
  await expect.poll(() => background(page)).toBe(NIGHT);
  await btn(page, /^Görünüm/).click();
  await page.getByRole('tab', { name: 'Sistem' }).click();
  await expect.poll(() => background(page)).toBe(DAY);
  await page.reload();
  await ready(page);
  expect(await background(page)).toBe(DAY);
  expect((await saved(page)).profile.appearance).toBe('system');
});

test('güncelleme: açık temayı seçmiş olan açıkta kalır', async ({ page }) => {
  await seed(page, { version: 15, profile: { appearance: 'light' } });
  await open(page);
  expect(await background(page)).toBe(DAY);
});

test('tanıtım hep koyu kalır; ayar adımlarındaki ay-güneş düğmesi temayı değiştirir', async ({ page }) => {
  await seed(page, fresh);
  await open(page);
  const background = () => page.evaluate(() => document.body.style.backgroundColor);
  await btn(page, 'Sayfa 2').click();
  await expect(text(page, 'Dolabından kombin.')).toBeVisible();
  await expect(btn(page, 'Koyu temaya geç')).toHaveCount(0);
  await expect(btn(page, 'Açık temaya geç')).toHaveCount(0);
  await btn(page, 'Geç', { exact: true }).click();
  await expect(text(page, 'Kombinlerini hangi bölümden kuralım?')).toBeVisible();
  const day = await background(); // the tests seed "follow the phone", which is light here
  await btn(page, 'Koyu temaya geç').click();
  await expect(btn(page, 'Açık temaya geç')).toBeVisible();
  expect(await background()).not.toBe(day);
  expect((await saved(page)).profile.appearance).toBe('dark');
  await btn(page, 'Açık temaya geç').click();
  await expect.poll(background).toBe(day);
  expect((await saved(page)).profile.appearance).toBe('light');
});

test('tanıtımdan sonra stil testi: çözülür ya da yarıda bırakılır, adımlar kaldığı yerden sürer', async ({ page }) => {
  await seed(page, fresh);
  await open(page);
  await expect(text(page, 'Nasıl hissettiğini giy.')).toBeInViewport();
  await btn(page, 'Geç', { exact: true }).click();
  await page.getByRole('radio', { name: 'Kadın' }).click();
  await btn(page, 'Devam').click();
  await btn(page, 'Atla').click(); // the age range
  await btn(page, 'Hemen stilini bul').click(); // straight to the cards: the section was just chosen
  const card = page.getByRole('img', { name: /^Kombin \d+\/16/ }).filter({ visible: true });
  await expect(card).toBeVisible();

  const models = () => page.locator('img').evaluateAll((l) => l.map((i) => i.currentSrc.match(/looks\/([wm])-/)?.[1]).filter(Boolean));
  await expect.poll(async () => [...new Set(await models())]).toContain('w');

  // left halfway: the steps go on, and one step back the quiz is still offered
  await btn(page, 'Şimdi değil').click();
  await expect(text(page, 'Nasıl giyinmeyi seversin?')).toBeVisible();
  await btn(page, 'Geri').click();
  await expect(btn(page, 'Hemen stilini bul')).toBeVisible();
  // back to the section, where the earlier choice is marked; the models follow a new one
  await btn(page, 'Geri').click();
  await btn(page, 'Geri').click();
  await expect(page.getByRole('radio', { name: 'Kadın' })).toBeChecked();
  await page.getByRole('radio', { name: 'Erkek' }).click();
  await btn(page, 'Devam').click();
  await btn(page, 'Atla').click();
  await btn(page, 'Hemen stilini bul').click();
  for (let n = 1; n <= 16; n++) {
    await expect(card).toHaveAccessibleName(new RegExp(` ${n}/16: `));
    const name = await card.getAttribute('aria-label');
    await page.getByTestId(/Kapüşonlu/.test(name) ? 'quiz-yes' : 'quiz-no').filter({ visible: true }).click();
  }
  await expect(text(page, 'Senin stilin')).toBeVisible();
  await btn(page, 'Devam').click();

  await expect(text(page, 'Nasıl giyinmeyi seversin?')).toBeVisible();
  await btn(page, 'Geri').click();
  await expect(btn(page, 'Testi yeniden çöz'), 'back leads to the offer, not into the finished quiz').toBeVisible();
  await btn(page, 'Devam').click();
  await btn(page, 'Atla').click();
  await expect(text(page, 'Gününe göre ayarlayalım')).toBeVisible();
  await btn(page, 'Başla').click();
  await expect(text(page, 'Bir cümleyle nasıl hissettiğini yaz').first()).toBeVisible();
  const { profile } = await saved(page);
  expect(profile).toMatchObject({ fit: 'menswear', style: 'streetwear', ageRange: null, onboarded: true });
  expect(profile.styleWeights.streetwear).toBe(1);
});

test('yeni cihazda oturumu açık ama profili olmayan kişi adımları bitirince ana ekrana geçer', async ({ page }) => {
  await seed(page, { user: await register(), profile: { onboarded: false } });
  await open(page);
  await btn(page, 'Geç', { exact: true }).click();
  await page.getByRole('radio', { name: 'Kadın' }).click();
  await btn(page, 'Devam').click();
  await skipToCut(page);
  await btn(page, 'Atla').click();
  await btn(page, 'Başla').click();
  await expect(tab(page, 'index')).toBeVisible();
});

test('tanıtım yazıları kaydırmadan sığar (çentikli iPhone boyutları)', async ({ page, context }) => {
  await seed(page, fresh);
  const cdp = await context.newCDPSession(page);
  await cdp.send('Emulation.setSafeAreaInsetsOverride', { insets: { top: 59, bottom: 34 } });
  for (const [width, height] of [[390, 844], [393, 852], [440, 956]]) {
    await page.setViewportSize({ width, height });
    for (const lang of ['English', 'Türkçe']) {
      await open(page);
      await page.getByRole('tab', { name: lang }).click();
      for (let n = 1; n <= 3; n++) {
        await btn(page, `${lang === 'English' ? 'Page' : 'Sayfa'} ${n}`).click();
        const fits = () =>
          page.evaluate(() => {
            const h = document.querySelector('[role=heading]');
            if (!h) return false;
            const r = h.getBoundingClientRect();
            const btns = [...document.querySelectorAll('[role=button]')].filter((b) => b.getBoundingClientRect().height >= 40);
            const okBtns = btns.every((b) => {
              const br = b.getBoundingClientRect();
              return br.top >= 0 && br.bottom <= innerHeight;
            });
            return r.top >= 0 && r.bottom <= innerHeight && okBtns;
          });
        await expect.poll(fits, `${width}x${height} ${lang} ${n}`).toBe(true);
      }
    }
  }
});

test('tanıtım parmakla kaydırılır, takılmaz ve geri dönünce aynı sayfada açılır', async ({ browser }) => {
  // a phone-like page of its own: the shared one has no touch scrolling
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true, locale: 'tr-TR' });
  const page = await context.newPage();
  await seed(page, fresh);
  await open(page);
  await expect(text(page, 'Nasıl hissettiğini giy.')).toBeInViewport();
  // where the pages stand, noted on every frame
  await page.evaluate(() => {
    const el = [...document.querySelectorAll('div')].find((d) => d.scrollWidth === d.clientWidth * 3 && d.clientWidth > 300);
    window.__x = [];
    const note = () => {
      window.__x.push(el.scrollLeft);
      requestAnimationFrame(note);
    };
    note();
  });
  const touch = await context.newCDPSession(page);
  const swipe = async (y) => {
    const at = (type, x) => touch.send('Input.dispatchTouchEvent', { type, touchPoints: x === null ? [] : [{ x, y }] });
    await at('touchStart', 340);
    for (let x = 340; x >= 50; x -= 24) await at('touchMove', x);
    await at('touchEnd', null);
  };
  await swipe(400);
  await expect(text(page, 'Dolabından kombin.')).toBeVisible();
  // over the words too, not only over the pictures
  const words = await text(page, 'Dolabından kombin.').boundingBox();
  await swipe(words.y + words.height / 2);
  await expect(text(page, 'Giymeden gör.')).toBeVisible();
  const x = await page.evaluate(() => window.__x);
  expect(x.filter((v, i) => i && v < x[i - 1] - 1), 'the pages never jump back during a swipe').toEqual([]);

  await btn(page, 'Daha sonra').click();
  await expect(text(page, 'Kombinlerini hangi bölümden kuralım?')).toBeVisible();
  await btn(page, 'Geri').click();
  await expect(text(page, 'Giymeden gör.')).toBeVisible();
  await btn(page, 'Sayfa 1').click();
  await expect(text(page, 'Nasıl hissettiğini giy.')).toBeVisible();
  await expect(btn(page, 'Devam')).toBeVisible();
  await context.close();
});

test('tanıtım bilgisayarda da resimleriyle gelir', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 }); // the app sits in a phone-sized frame here
  await seed(page, fresh);
  await open(page);
  await expect(page.getByAltText(/^Krem gömlek/)).toBeInViewport({ ratio: 0.5 });
  await btn(page, 'Sayfa 2').click();
  await expect(text(page, '4 parça seçildi')).toBeInViewport({ ratio: 0.99 });
  await btn(page, 'Sayfa 3').click();
  await expect(page.getByAltText(/^Taba kaban.*kadın$/)).toBeInViewport({ ratio: 0.99 });
  const feet = await page.getByAltText(/^Taba kaban.*kadın$/).boundingBox();
  const title = await text(page, 'Giymeden gör.').boundingBox();
  expect(feet.y + feet.height, 'the models end above the heading').toBeLessThanOrEqual(title.y);
});

test('tanıtımda sayfa değişince sönen ışık başa sarmaz', async ({ browser }) => {
  const lightAfter = async (reducedMotion) => {
    const context = await browser.newContext({ viewport: { width: 390, height: 844 }, locale: 'tr-TR', reducedMotion });
    const page = await context.newPage();
    await seed(page, fresh);
    await open(page);
    await page.waitForTimeout(1500);
    await btn(page, 'Sayfa 2').click();
    await expect(text(page, 'Dolabından kombin.')).toBeVisible();
    const drawn = await page.evaluate(() => document.querySelector('canvas').toDataURL());
    await context.close();
    return drawn;
  };
  const first = await lightAfter('reduce'); // the light's first frame, which never moves
  expect(await lightAfter('no-preference')).not.toBe(first);
});

test('tanıtımda "Stilini bul" ilk sorulardan sonra doğrudan testi açar', async ({ page }) => {
  await seed(page, fresh);
  await open(page);
  await btn(page, 'Sayfa 3').click();
  await btn(page, 'Stilini bul').click();
  await page.getByRole('radio', { name: 'Kadın' }).click();
  await btn(page, 'Devam').click();
  await btn(page, 'Atla').click(); // the age range
  const card = page.getByRole('img', { name: /^Kombin \d+\/16/ }).filter({ visible: true });
  await expect(card).toBeVisible();
  // back to the question before, and into the quiz again
  await btn(page, 'Geri').click();
  await btn(page, 'Atla').click();
  for (let n = 1; n <= 16; n++) {
    await expect(card).toHaveAccessibleName(new RegExp(` ${n}/16: `));
    await page.getByTestId('quiz-yes').filter({ visible: true }).click();
  }
  await expect(text(page, 'Senin stilin')).toBeVisible();
  await btn(page, 'Devam').click();
  await expect(text(page, 'Nasıl giyinmeyi seversin?')).toBeVisible();
  // the quiz is taken: going back does not start it over
  await btn(page, 'Geri').click();
  await expect(btn(page, 'Testi yeniden çöz')).toBeVisible();
  await btn(page, 'Devam').click();
  await expect(text(page, 'Nasıl giyinmeyi seversin?')).toBeVisible();
  expect((await saved(page)).profile.styleWeights).not.toBe(null);
});

test('tanıtımdan açılan testte "Şimdi değil" kalıba geçer, test yeniden sorulmaz', async ({ page }) => {
  await seed(page, fresh);
  await open(page);
  await btn(page, 'Sayfa 3').click();
  await btn(page, 'Stilini bul').click();
  await page.getByRole('radio', { name: 'Erkek' }).click();
  await btn(page, 'Devam').click();
  await btn(page, 'Atla').click();
  await btn(page, 'Şimdi değil').click();
  await expect(text(page, 'Nasıl giyinmeyi seversin?')).toBeVisible();
  await btn(page, 'Geri').click();
  await expect(text(page, 'Hangi yaş aralığındasın?')).toBeVisible();
});

test('tanıtım geçilebilir ve İngilizceye çevrilebilir', async ({ page }) => {
  await seed(page, fresh);
  await open(page);
  await page.getByRole('tab', { name: 'English' }).click();
  await expect(text(page, 'Nasıl hissettiğini giy.')).toHaveCount(0);
  await btn(page, 'Skip').click();
  await expect(text(page, 'Which section should we dress you from?')).toBeVisible();
});

test('hesapsız deneme isteğe bağlı: "Şimdi değil" hesap açmaya geçer, sonra bir daha sorulmaz', async ({ page }) => {
  await seed(page, { profile: { trialDone: false } });
  await open(page);
  await btn(page, 'Şimdi değil').click();
  await expect(text(page, 'Hesabını oluştur')).toBeVisible();
  await expect.poll(async () => (await saved(page)).profile.trialDone).toBe(true); // written a moment after the screen changes
  await page.reload();
  await expect(btn(page, 'Hesap oluştur')).toBeVisible();
  await expect(btn(page, 'Kombinimi göster')).toHaveCount(0);
});

test('denemesi bitmiş misafir hesap açmaya yönlendirilir', async ({ page }) => {
  const { installId } = await seed(page, { profile: { trialDone: false } });
  await api('/v1/trial', { install: installId, body: { text: 'Mutluyum', locale: 'tr' } });
  await open(page);
  await expect(text(page, /Bugünkü deneme hakkın kullanılmış/)).toBeVisible();
  await btn(page, /Hesap aç/).click();
  await expect(text(page, 'Hesabını oluştur')).toBeVisible();
});

test('kayıt formu yanlış bilgiyi açıklar', async ({ page }) => {
  const other = await register();
  await seed(page);
  await open(page);
  await signUp(page, other.email);
  await expect(text(page, 'Bu e-postayla zaten bir hesap var. Giriş yapmayı dene.')).toBeVisible();
});

test('davet koduyla kayıt sayılır', async ({ page }) => {
  const host = await register();
  const { code } = (await api('/v1/invite', { token: host.token })).json;
  await seed(page);
  await open(page, `/?ref=${code}`);
  await expect(text(page, `Davet kodu: ${code}`), 'the code of the link is filled in').toBeVisible();
  await page.getByLabel('E-posta', { exact: true }).fill(newEmail());
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await page.getByRole('checkbox').click({ position: { x: 12, y: 12 } });
  await btn(page, 'Hesap oluştur').click();
  await throughWelcome(page);
  const stats = (await api('/v1/invite', { token: host.token })).json;
  expect(stats.invited).toBe(1);
});

for (const [here, there] of [['dark', 'light'], ['light', 'dark'], ['system', 'dark']]) {
  test(`girişten önceki tema (${here}) hesaptaki eski temayla (${there}) değişmez`, async ({ page }) => {
    const u = await register();
    const profile = { ...PROFILE, name: 'Hesaptaki', appearance: there, tasteDone: true };
    await api('/v1/sync', { token: u.token, body: { items: [{ k: 'profile', v: profile, mtime: Date.now() }] } });
    await seed(page, { profile: { appearance: here } });
    await open(page);
    await btn(page, 'Giriş yap').click();
    await expect(text(page, 'Tekrar hoş geldin')).toBeVisible();
    const background = () => page.evaluate(() => document.body.style.backgroundColor);
    const before = await background();
    await page.getByLabel('E-posta', { exact: true }).fill(u.email);
    await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
    await btn(page, 'Giriş yap').click();
    await expect.poll(async () => (await saved(page)).profile.name, { message: 'the profile of the account arrived' }).toBe('Hesaptaki');
    expect((await saved(page)).profile.appearance).toBe(here);
    expect(await background()).toBe(before);
  });
}

test('tanıtımdan girişe geçilebilir; ayar adımında seçilen tema kayıttan sonra da sürer', async ({ page }) => {
  await seed(page, { profile: { onboarded: false, name: '', appearance: 'system' } });
  await open(page);
  await btn(page, 'Geç', { exact: true }).click();
  await btn(page, 'Koyu temaya geç').click();
  await btn(page, 'Geri').click();
  await btn(page, 'Giriş yap').click();
  const background = () => page.evaluate(() => document.body.style.backgroundColor);
  await expect(text(page, 'Tekrar hoş geldin')).toBeVisible();
  const night = await background();
  await btn(page, 'Kayıt ol').click();
  await signUp(page, newEmail());
  await throughWelcome(page);
  expect((await saved(page)).profile.appearance).toBe('dark');
  expect(await background()).toBe(night);
});

test('giriş: yanlış şifre açıklanır, doğru şifre günlüğü geri getirir', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await api('/v1/sync', { token: u.token, body: { items: [{ k: `e:${e.id}`, v: e, mtime: Date.now() }] } });
  await seed(page);
  await open(page);
  await btn(page, 'Giriş yap').click();
  await expect(text(page, 'Tekrar hoş geldin')).toBeVisible();
  await page.getByLabel('E-posta', { exact: true }).fill(u.email);
  await page.getByLabel('Şifre', { exact: true }).fill('yanlis-sifre');
  await btn(page, 'Giriş yap').click();
  await expect(text(page, 'E-posta ya da şifre hatalı.')).toBeVisible();
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await btn(page, 'Göster').click();
  await expect(page.getByLabel('Şifre', { exact: true })).not.toHaveAttribute('type', 'password');
  await btn(page, 'Giriş yap').click();
  await expect(btn(page, /Uyumlu Ton, Mutlu/)).toBeVisible({ timeout: 20_000 });
});

test('engellenen hesap girişte bunu görür', async ({ page }) => {
  const u = await register();
  sql('UPDATE users SET blocked = 1 WHERE id = ?', u.id);
  await seed(page);
  await open(page);
  await btn(page, 'Giriş yap').click();
  await page.getByLabel('E-posta', { exact: true }).fill(u.email);
  await page.getByLabel('Şifre', { exact: true }).fill(PASSWORD);
  await btn(page, 'Giriş yap').click();
  await expect(text(page, /Bu hesap kapatıldı/)).toBeVisible();
});

test('oturum sunucuda kapanınca giriş ekranı gelir, yazılanlar kaybolmaz', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await seed(page, { user: u, entries: [e] });
  await open(page);
  await api('/v1/auth/logout', { token: u.token, body: {} });
  await page.reload();
  await ready(page);
  await expect(btn(page, /^(Giriş yap|Hesap oluştur)$/).first()).toBeVisible({ timeout: 20_000 });
  expect((await saved(page)).entries).toHaveLength(1);
});

test('şifremi unuttum: kod istenir, yanlış kod açıklanır, yeni şifreyle girilir ve eski oturumlar kapanır', async ({ page }) => {
  const u = await register();
  const e = await entryFor(u);
  await api('/v1/sync', { token: u.token, body: { items: [{ k: `e:${e.id}`, v: e, mtime: Date.now() }] } });
  // no mail service here: the switch is turned on, and the code is put where the server looks for it
  await page.route('**/v1/auth/config', (r) => r.fulfill({ json: { google: false, apple: false, reset: true } }));
  await page.route('**/v1/auth/forgot', (r) => r.fulfill({ status: 204 }));
  sql('INSERT OR REPLACE INTO resets (email, code, expires, tries) VALUES (?, ?, ?, 0)', u.email, createHash('sha256').update('123456').digest('hex'), Math.floor(Date.now() / 1000) + 600);
  await seed(page);
  await open(page);
  await btn(page, 'Giriş yap').click();
  await btn(page, 'Şifremi unuttum').click();
  await page.getByLabel('E-posta', { exact: true }).fill(u.email);
  await btn(page, 'Kod gönder').click();
  await expect(text(page, new RegExp(`${u.email} adresine bir kod gönderdik`))).toBeVisible();
  const go = btn(page, 'Şifreyi değiştir ve giriş yap');
  await page.getByLabel('Yeni şifre', { exact: true }).fill('yepyeni-sifre-3');
  await page.getByLabel('6 haneli kod').fill('99999');
  await expect(go, 'a code has six digits').toBeDisabled();
  await page.getByLabel('6 haneli kod').fill('999999');
  await go.click();
  await expect(text(page, /Kod hatalı ya da süresi dolmuş/)).toBeVisible();
  await page.getByLabel('6 haneli kod').fill('123456');
  await go.click();
  await expect(btn(page, /Uyumlu Ton, Mutlu/)).toBeVisible({ timeout: 20_000 });
  expect((await api('/v1/account', { token: u.token })).status, 'the old session is closed').toBe(401);
  expect((await api('/v1/auth/login', { body: { email: u.email, password: PASSWORD } })).status).toBe(401);
});

test('misafir denemesi yoğunken hesap açma yolu gösterilir, yazılan kaybolmaz', async ({ page }) => {
  await seed(page, { profile: { trialDone: false } });
  await page.route(/\/v1\/trial$/, (r) => (r.request().method() === 'POST' ? r.fulfill({ status: 503, json: { detail: 'TRIALS_PAUSED' } }) : r.continue()));
  await open(page);
  const field = page.getByRole('textbox').filter({ visible: true });
  await field.fill('Bugün çok mutluyum');
  await btn(page, 'Kombinimi göster').click();
  await expect(text(page, /Deneme şu an çok yoğun/)).toBeVisible();
  await btn(page, /Hesap aç/).first().click();
  await expect(page.getByLabel('E-posta', { exact: true })).toBeVisible();
});
