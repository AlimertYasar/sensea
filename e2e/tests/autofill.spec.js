// A field the browser filled in (saved name, e-mail, password) keeps the app's colours in every mix of phone and app theme.
import { btn, expect, open, register, seed, test } from '../lib/fixtures.mjs';

const LOOK = {
  light: { ink: 'rgb(19, 17, 15)', field: 'rgb(245, 241, 233)' },
  dark: { ink: 'rgb(237, 233, 225)', field: 'rgb(8, 14, 24)' },
};

/** Puts every input in the state Chrome gives a field it filled in. */
async function autofilled(page) {
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('DOM.enable');
  await cdp.send('CSS.enable');
  const { root } = await cdp.send('DOM.getDocument');
  const { nodeIds } = await cdp.send('DOM.querySelectorAll', { nodeId: root.nodeId, selector: 'input' });
  for (const nodeId of nodeIds) await cdp.send('CSS.forcePseudoState', { nodeId, forcedPseudoClasses: ['autofill', '-webkit-autofill'] });
}

const look = (field) =>
  field.evaluate((el) => {
    const s = getComputedStyle(el);
    return { filled: el.matches(':autofill'), ink: s.webkitTextFillColor, cover: s.boxShadow };
  });

for (const phone of ['light', 'dark'])
  for (const app of ['light', 'dark'])
    test(`otomatik doldurulan alan uygulamanın renginde kalır (telefon ${phone}, uygulama ${app})`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: phone });
      if (app === 'dark') await page.setViewportSize({ width: 440, height: 956 });
      await seed(page, { profile: { trialDone: true, appearance: app } });
      await open(page, '/auth?mode=signup');
      const email = page.getByLabel('E-posta', { exact: true });
      await email.fill('ornek@example.com');
      await page.getByLabel('Şifre', { exact: true }).fill('gecici-sifre-1');
      await autofilled(page);
      for (const field of [email, page.getByLabel('Şifre', { exact: true })]) {
        const now = await look(field);
        expect(now.filled).toBe(true);
        expect(now.ink).toBe(LOOK[app].ink);
        expect(now.cover).toContain(LOOK[app].field);
        expect(now.cover).toContain('inset');
      }
      if (process.env.E2E_SHOTS) await page.screenshot({ path: `${process.env.E2E_SHOTS}/autofill-${phone}-${app}.png` });
    });

test('hesapsız denemedeki duygu alanına kayıtlı ad önerilmez', async ({ page }) => {
  await seed(page, { profile: { trialDone: false } });
  await open(page, '/trial');
  await expect(page.getByLabel('Bir cümleyle nasıl hissettiğini yaz')).toHaveAttribute('autocomplete', 'off');
});

test('giriş ekranında kayıtlı e-posta ve şifre önerisi durur', async ({ page }) => {
  await seed(page, { profile: { trialDone: true } });
  await open(page, '/auth?mode=signup');
  await btn(page, 'Giriş yap').click();
  await expect(page.getByLabel('E-posta', { exact: true })).toHaveAttribute('autocomplete', 'email');
  await expect(page.getByLabel('Şifre', { exact: true })).toHaveAttribute('autocomplete', 'current-password');
});

test('Bugün ekranındaki duygu alanına kayıtlı ad önerilmez', async ({ page }) => {
  await seed(page, { user: await register() });
  await open(page);
  await expect(page.getByRole('textbox').filter({ visible: true })).toHaveAttribute('autocomplete', 'off');
});
