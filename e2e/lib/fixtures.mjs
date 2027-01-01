// Shared building blocks: accounts, saved app data, weather, and a page that fails the test on any page error.
import { test as base, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';
import { DatabaseSync } from 'node:sqlite';
import { ADMIN_KEY, API, DB_FILE } from './env.mjs';

export { expect };
export const PASSWORD = 'gecici-sifre-1';
export const DAY = 86_400_000;

// ---------------------------------------------------------------- the server
/** Calls the API like the app does. `ip` stands for the visitor's network (limits per network only count with it). */
export async function api(path, { token, body, ip, install = randomUUID(), method, headers } = {}) {
  const res = await fetch(API + path, {
    method: method ?? (body === undefined ? 'GET' : 'POST'),
    headers: {
      'Content-Type': 'application/json',
      'X-Install-Id': install,
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...(ip ? { 'True-Client-IP': ip } : {}),
      ...headers,
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const text = await res.text();
  let json = null;
  try {
    json = JSON.parse(text);
  } catch {}
  return { status: res.status, json, text, detail: json?.detail, headers: res.headers };
}

export function sql(query, ...args) {
  const db = new DatabaseSync(DB_FILE);
  try {
    db.exec('PRAGMA busy_timeout = 5000');
    return /^\s*select/i.test(query) ? db.prepare(query).all(...args) : db.prepare(query).run(...args);
  } finally {
    db.close();
  }
}

export const newEmail = () => `e2e-${randomUUID().slice(0, 12)}@example.com`;

/** Same values as the app's consent.ts. */
export const TEXTS = '2027-01-07';
export const AI = '2026-12-30';
/** What the sign-up form sends; `ai: false` is an account that didn't allow AI (and was not asked yet). */
export const boxes = (ai = true) => ({ terms: true, notice: true, version: TEXTS, ...(ai ? { ai: true, ai_version: AI } : {}) });

export async function register({ tier, invite, ip, email = newEmail(), password = PASSWORD, name = '', ai = true } = {}) {
  const r = await api('/v1/auth/register', { ip, body: { email, password, name, ...boxes(ai), ...(invite ? { invite } : {}) } });
  if (r.status !== 200) throw new Error(`register: ${r.status} ${r.text}`);
  const user = { email, password, token: r.json.token, account: r.json.user, id: r.json.user.id };
  if (tier) grant(user, tier);
  return user;
}

/** Gives a plan by hand, as the admin does. */
export function grant(user, tier) {
  sql('UPDATE users SET granted_tier = ?, granted_until = NULL WHERE id = ?', tier, user.id);
  user.account = { ...user.account, granted_tier: tier };
}

export const PROFILE = {
  name: 'Deniz', style: 'casual', styles: ['casual'], fit: 'unisex', locale: 'tr',
  useWeather: false, locationAsked: true, outerwear: true, trialDone: true, onboarded: true, appearance: 'system',
  plannerOn: false, plannerHour: 21, plannerMinute: 0, trialOfferWeek: null, inTrial: false, useWardrobe: true,
  outfitMode: 'drawing', ownOnly: false, avoidColors: [], avoidTypes: [], reminderOn: false, reminderHour: 8, reminderMinute: 0,
  weeklyOn: false, eveningOn: false, badges: [], challenge: null, didAt: {}, styleWeights: null, fitPref: { top: null, bottom: null }, coverage: null, age: null, tasteDone: null, guestAi: null,
};

export async function outfitFor(user, text = 'Bugün çok mutluyum', extra = {}) {
  if (user.account.ai !== true) user = await register(); // made while AI was still allowed: without it the server makes none
  const r = await api('/v1/recommend', { token: user.token, body: { text, style: 'casual', fit: 'unisex', locale: 'tr', occasion: 'everyday', ...extra } });
  if (r.status !== 200) throw new Error(`recommend: ${r.status} ${r.text}`);
  return r.json;
}

/** An invited friend with a confirmed address makes the outfit of their second day, so the invite counts. */
export async function inviteCounts(friend) {
  sql('UPDATE users SET email_verified = 1 WHERE id = ?', friend.id);
  sql("UPDATE referrals SET days = 1, last_day = '2026-01-01' WHERE invitee = ? AND qualified = 0", friend.id);
  await outfitFor(friend);
}

/** A journal entry with a real answer of the server's engine. */
export async function entryFor(user, { text, daysAgo = 0, at, occasion = 'everyday', ...extra } = {}) {
  const rec = await outfitFor(user, text, { occasion });
  return { id: rec.id, createdAt: at ?? Date.now() - daysAgo * DAY, text: text ?? 'Bugün çok mutluyum', occasion, style: 'casual', rec, favorite: null, ...extra };
}

/** Puts `n` uses on a counter (e.g. "render_week") so a limit can be reached without using it up for real. */
export function used(user, kind, n) {
  sql('DELETE FROM usage WHERE user = ? AND kind = ?', `u:${user.id}`, kind);
  sql('INSERT INTO usage (user, kind, period, n) VALUES (?, ?, ?, ?)', `u:${user.id}`, kind, period(kind), n);
}

// ---------------------------------------------------------------- pictures
/** A plain coloured photo with a darker garment-like block, as a data URI. Made in the page, so no image files are kept. */
export const photo = (page, color = '#2F5D8C', size = 240) =>
  page.evaluate(([c, s]) => {
    const el = document.createElement('canvas');
    el.width = el.height = s;
    const g = el.getContext('2d');
    g.fillStyle = '#eeeeee';
    g.fillRect(0, 0, s, s);
    g.fillStyle = c;
    g.fillRect(s * 0.2, s * 0.15, s * 0.6, s * 0.7);
    return el.toDataURL('image/jpeg', 0.9);
  }, [color, size]);

export const toFile = (uri, name = 'photo.jpg') => ({ name, mimeType: 'image/jpeg', buffer: Buffer.from(uri.split(',')[1], 'base64') });

// 1x1 png, enough where only "there is a picture" matters
export const DOT = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==';

export const piece = (over = {}) => ({
  id: randomUUID(), slot: 'top', type: 'tshirt', name: 'Beyaz tişört', color_hex: '#F4F4F2', color_name: 'Beyaz',
  warmth: 'light', photoUri: DOT, createdAt: Date.now(), ...over,
});

// ---------------------------------------------------------------- the app
/** The API's weather answer: without Apple's key it has none. */
export async function mockWeather(target, { temp = 21, condition = 'clear' } = {}) {
  await target.route(/\/v1\/weather$/, (route) => {
    const days = Array.from({ length: 9 }, (_, i) => new Date(Date.now() + i * DAY).toISOString().slice(0, 10));
    const sky = { temp_c: temp, condition };
    return route.fulfill({ json: { now: sky, days: Object.fromEntries(days.map((d) => [d, sky])) } });
  });
}

/** Fails later (see the `page` fixture) if the page throws or logs an error the test did not announce. */
function watch(page, problems, allowed) {
  page.on('pageerror', (e) => problems.push(`page error: ${e.message}`));
  page.on('console', (m) => {
    if (m.type() !== 'error') return;
    if (/Failed to load resource/.test(m.text())) return; // the browser's own note about a 4xx answer; asserted on screen
    if (!allowed.some((re) => re.test(m.text()))) problems.push(`console: ${m.text()}`);
  });
}

export const test = base.extend({
  /** Messages a test expects in the console, e.g. allowed.push(/offline/). */
  allowed: async ({}, use) => use([]),
  context: async ({ context }, use) => {
    await mockWeather(context);
    await context.route(/appleid\.cdn-apple\.com/, (r) => r.abort()); // apple.spec.js puts a stand-in here
    await use(context);
  },
  page: async ({ page, allowed }, use) => {
    const problems = [];
    watch(page, problems, allowed);
    await use(page);
    expect(problems, 'errors in the page').toEqual([]);
  },
});

/** What the app writes today (store.ts, `version`); an older number runs its migrations over the seeded data. */
const VERSION = 21;

/** Starts the app with this data on the device; signed in when `user` is given. Reloads keep what the app saved itself. */
export async function seed(page, { user, profile = {}, entries = [], wardrobe = [], plans = [], tier, version = VERSION } = {}) {
  const state = {
    installId: randomUUID(), profile: { ...PROFILE, ...profile }, entries, wardrobe, plans,
    tier: tier ?? user?.account.granted_tier ?? 'free',
  };
  await page.addInitScript(
    ([st, session, v]) => {
      if (sessionStorage.getItem('e2e-seeded')) return;
      sessionStorage.setItem('e2e-seeded', '1');
      localStorage.setItem('sensea-v2', JSON.stringify({ state: st, version: v }));
      localStorage.setItem('sensea-install-hint-dismissed', '1');
      if (session) localStorage.setItem('sensea.session', JSON.stringify(session));
    },
    [state, user ? { token: user.token, account: user.account } : null, version],
  );
  return state;
}

/** Opens a page and waits until the opening logo is gone. */
export async function open(page, path = '/') {
  await page.goto(path);
  await ready(page);
}
export const ready = (page) => expect(page.locator('#boot')).toHaveCount(0, { timeout: 15_000 });

/** What the app saved on the device (IndexedDB). */
export const saved = (page) =>
  page.evaluate(
    () =>
      new Promise((resolve, reject) => {
        const req = indexedDB.open('sensea');
        req.onerror = () => reject(req.error);
        req.onsuccess = () => {
          const get = req.result.transaction('kv').objectStore('kv').get('sensea-v2');
          get.onsuccess = () => {
            req.result.close();
            resolve(JSON.parse(get.result).state);
          };
          get.onerror = () => reject(get.error);
        };
      }),
  );

/** Only what is on the open screen: other tabs stay mounted underneath. */
export const btn = (page, name, opts = {}) => page.getByRole('button', { name, ...opts }).filter({ visible: true });
/** The two boxes every account needs. */
export async function tickBoxes(page) {
  for (const b of ['terms', 'notice']) await page.getByTestId(`box-${b}`).filter({ visible: true }).click({ position: { x: 12, y: 20 } });
}
export const text = (page, t, opts = {}) => page.getByText(t, opts).filter({ visible: true });
export const tab = (page, key) => page.getByTestId(`tab-${key}`);

export async function makeOutfit(page, words = 'Bugün çok mutluyum') {
  await page.getByLabel('Bugün nasıl hissediyorsun?').filter({ visible: true }).fill(words);
  await btn(page, 'Kombinimi oluştur').click();
  await page.waitForURL(/\/result\//, { timeout: 20_000 });
}

/** The shortest way through the welcome steps of a new account. */
/** `short`: the section was chosen in the intro. */
/** From the quiz offer to the cut, answering nothing. */
export async function skipToCut(page) {
  await expect(text(page, 'Stilini bul.')).toBeVisible();
  await btn(page, 'Daha sonra').click();
  await expect(text(page, 'Nasıl giyinmeyi seversin?')).toBeVisible();
}

export async function throughWelcome(page, { short } = {}) {
  if (!short) {
    await expect(text(page, 'Kombinlerini hangi bölümden kuralım?')).toBeVisible({ timeout: 20_000 });
    await page.getByRole('radio', { name: 'Kadın' }).click();
    await btn(page, 'Devam').click();
    await skipToCut(page);
    await btn(page, 'Atla').click();
  }
  await expect(text(page, 'Bunları sana hiç önermeyelim')).toBeVisible({ timeout: 20_000 });
  await btn(page, 'Atla').click();
  await btn(page, 'İlk kombinimi oluştur').click();
  await expect(tab(page, 'index')).toBeVisible();
}

function period(kind) {
  const now = new Date();
  const day = now.toISOString().slice(0, 10);
  if (kind.endsWith('_day')) return day;
  if (kind.endsWith('_month')) return day.slice(0, 7);
  const d = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  d.setUTCDate(d.getUTCDate() + 4 - (d.getUTCDay() || 7));
  const week = Math.ceil(((d - Date.UTC(d.getUTCFullYear(), 0, 1)) / DAY + 1) / 7);
  return `${d.getUTCFullYear()}-W${String(week).padStart(2, '0')}`;
}

/** Signs in to the owner's panel. */
export async function enterPanel(page) {
  await page.goto(`${API}/admin`);
  await page.locator('#key').fill(ADMIN_KEY);
  await page.getByRole('button', { name: 'Aç' }).click();
  await expect(page.getByRole('tab', { name: 'Kuyruk' })).toBeVisible();
}

/** Visible elements that reach past the side of the screen without being inside something that scrolls sideways. */
export const sticksOut = (page) =>
  page.evaluate(() => {
    const w = document.documentElement.clientWidth;
    const out = [];
    if (document.documentElement.scrollWidth > w + 1) out.push(`page is ${document.documentElement.scrollWidth}px wide`);
    for (const el of document.querySelectorAll('body *')) {
      if (!(el.innerText || '').trim() || el.children.length) continue;
      if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) continue;
      const r = el.getBoundingClientRect();
      if (!r.width || (r.left >= -1 && r.right <= w + 1)) continue;
      let p = el.parentElement;
      while (p && !/auto|scroll/.test(getComputedStyle(p).overflowX)) p = p.parentElement;
      if (!p) out.push(`"${el.innerText.slice(0, 40)}" ${Math.round(r.left)}..${Math.round(r.right)}`);
    }
    return out;
  });
