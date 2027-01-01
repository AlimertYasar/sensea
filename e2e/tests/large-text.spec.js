// The phone's text size turned up to 150%: no button, tab or explanation may be cut, and no word broken in the middle.
// Needs its own build: E2E_LARGE_TEXT=1 for both `npm run build` and `npm test -- large-text`.
import { btn, entryFor, expect, mockWeather, open, piece, register, seed, test, text } from '../lib/fixtures.mjs';

test.skip(!process.env.E2E_LARGE_TEXT, 'needs the large text build');

/** Texts inside controls (or under `also`) that end in "…" or have a word split over two lines. */
const cutTexts = (page, also = '') =>
  page.evaluate((extra) => {
    const bad = [];
    for (const el of document.querySelectorAll(`[role=button],[role=tab],[role=radio],[role=checkbox]${extra && `,${extra}`}`)) {
      if (!el.checkVisibility() || !el.getBoundingClientRect().width) continue;
      const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      for (let n = walk.nextNode(); n; n = walk.nextNode()) {
        const box = n.parentElement;
        const css = getComputedStyle(box);
        if (/feather/i.test(css.fontFamily)) continue;
        if (css.textOverflow === 'ellipsis' && box.scrollWidth > box.clientWidth + 1) bad.push(n.data);
        if (css.webkitLineClamp !== 'none' && box.scrollHeight > box.clientHeight + 2) bad.push(n.data);
        for (const m of n.data.matchAll(/[^\s/-]{3,}/g)) {
          const word = document.createRange();
          word.setStart(n, m.index);
          word.setEnd(n, m.index + m[0].length);
          if (new Set([...word.getClientRects()].map((r) => Math.round(r.top))).size > 1) bad.push(m[0]);
        }
      }
    }
    return [...new Set(bad)];
  }, also);

test('büyük yazıda düğmeler, sekmeler ve açıklamalar kesilmez', async ({ page }) => {
  await mockWeather(page.context());
  const user = await register({ tier: 'plus' });
  const entry = await entryFor(user);
  const closet = [piece({ id: 'w1' }), piece({ id: 'w2', slot: 'bottom', type: 'jeans', name: 'Mavi kot' }), piece({ id: 'w3', slot: 'outer', type: 'coat', name: 'Siyah kaban' }), piece({ id: 'w4', slot: 'shoes', type: 'sneakers', name: 'Spor ayakkabı' })];
  await seed(page, { user, entries: [entry], wardrobe: closet, profile: { fit: 'womenswear' } });

  for (const path of ['/', '/journal', '/wardrobe', '/wardrobe?tab=try', '/settings/invite', '/settings/avoid', '/settings/style', '/settings/account', '/profile', `/result/${entry.id}`]) {
    await open(page, path);
    await page.waitForTimeout(300);
    expect(await cutTexts(page), path).toEqual([]);
  }

  await open(page, '/settings/reminders');
  const hint = text(page, 'Plan yaptığın günlerin sabahı planını hatırlatır.');
  await expect(hint).toBeVisible();
  expect(await hint.evaluate((e) => e.scrollHeight <= e.clientHeight + 2), 'the whole explanation').toBe(true);

  await open(page, '/settings/style');
  await btn(page, /Testi/).click();
  await expect(page.getByRole('radio', { name: 'Kadın' })).toBeVisible(); // the section is asked first, already chosen
  await btn(page, 'Devam').click();
  await expect(page.getByTestId('quiz-maybe')).toBeVisible();
  expect(await cutTexts(page), 'quiz answers').toEqual([]);
});
