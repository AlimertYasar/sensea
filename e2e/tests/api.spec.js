// The server's rules, asked directly: who may do what, and how often. The app can't be trusted to enforce these.
import { randomUUID } from 'node:crypto';
import { test, expect } from '@playwright/test';
import { ADMIN_KEY } from '../lib/env.mjs';
import { DOT, PASSWORD, AI, api, boxes, entryFor, grant, inviteCounts, newEmail, outfitFor, piece, register, sql, used } from '../lib/fixtures.mjs';

const ip = () => `10.${[0, 0, 0].map(() => 1 + Math.floor(Math.random() * 250)).join('.')}`;
const PIC = DOT.split(',')[1].padEnd(200, 'A');
const ASK = { text: 'Bugün çok mutluyum', style: 'casual', fit: 'unisex', locale: 'tr', occasion: 'everyday' };

test.describe('hesap', () => {
  test('kayıt onay, geçerli e-posta ve en az 8 karakter ister', async () => {
    const send = (over) => api('/v1/auth/register', { body: { email: newEmail(), password: PASSWORD, name: '', ...boxes(), ...over } });
    for (const box of ['terms', 'notice']) expect((await send({ [box]: false })).detail, box).toBe('CONSENT_REQUIRED');
    expect((await send({ email: 'yok' })).detail).toBe('EMAIL_INVALID');
    expect((await send({ email: 'bot@mailinator.com' })).detail).toBe('EMAIL_INVALID');
    expect((await send({ password: '1234567' })).detail).toBe('PASSWORD_SHORT');
    const email = newEmail();
    expect((await send({ email })).status).toBe(200);
    expect(await send({ email: email.toUpperCase() })).toMatchObject({ status: 409, detail: 'EMAIL_TAKEN' });
  });

  test('bir ağdan günde en fazla 3 hesap açılır', async () => {
    const net = ip();
    for (let i = 0; i < 3; i++) await register({ ip: net });
    const r = await api('/v1/auth/register', { ip: net, body: { email: newEmail(), password: PASSWORD, name: '', ...boxes() } });
    expect(r.status).toBe(429);
  });

  test('başarısız kayıt denemesi ağın hesap hakkını yemez', async () => {
    const net = ip();
    const { email } = await register();
    for (let i = 0; i < 4; i++) expect((await api('/v1/auth/register', { ip: net, body: { email, password: PASSWORD, name: '', ...boxes() } })).detail).toBe('EMAIL_TAKEN');
    await register({ ip: net });
  });

  test('giriş, çıkış ve yanlış şifre', async () => {
    const u = await register();
    expect(await api('/v1/auth/login', { body: { email: u.email, password: 'yanlis-sifre' } })).toMatchObject({ status: 401, detail: 'LOGIN_FAILED' });
    expect(await api('/v1/auth/login', { body: { email: newEmail(), password: PASSWORD } })).toMatchObject({ status: 401, detail: 'LOGIN_FAILED' });
    const { json } = await api('/v1/auth/login', { body: { email: ` ${u.email.toUpperCase()} `, password: PASSWORD } });
    expect((await api('/v1/account', { token: json.token })).json.email).toBe(u.email);
    expect((await api('/v1/auth/logout', { token: json.token, body: {} })).status).toBe(204);
    expect((await api('/v1/account', { token: json.token })).status).toBe(401);
    expect((await api('/v1/account', { token: u.token })).status, 'the other phone stays signed in').toBe(200);
  });

  test('şifre değişince diğer cihazlardaki oturumlar kapanır', async () => {
    const u = await register();
    const other = (await api('/v1/auth/login', { body: { email: u.email, password: PASSWORD } })).json.token;
    expect(await api('/v1/account/password', { token: u.token, body: { current: 'yanlis-sifre', password: 'yeni-sifre-22' } })).toMatchObject({ detail: 'LOGIN_FAILED' });
    expect((await api('/v1/account/password', { token: u.token, body: { current: PASSWORD, password: 'yeni-sifre-22' } })).status).toBe(204);
    expect((await api('/v1/account', { token: u.token })).status, 'this device').toBe(200);
    expect((await api('/v1/account', { token: other })).status, 'the other device').toBe(401);
    expect((await api('/v1/auth/login', { body: { email: u.email, password: PASSWORD } })).status).toBe(401);
    expect((await api('/v1/auth/login', { body: { email: u.email, password: 'yeni-sifre-22' } })).status).toBe(200);
  });

  test('hesap silinince kişisel veri kalmaz', async () => {
    const u = await register();
    await api('/v1/sync', { token: u.token, body: { items: [{ k: 'profile', v: { name: 'Deniz' }, mtime: 1 }] } });
    await api('/v1/share', { token: u.token, body: { title: 'x', emotion: 'Mutlu', color: '#ffaa00', items: [{ name: 'Tişört', color_hex: '#ffffff' }], name: 'Deniz', locale: 'tr' } });
    await api('/v1/report', { token: u.token, body: { target: 'text', reason: 'other', note: 'not' } });
    expect((await api('/v1/account/delete', { token: u.token, body: {} })).status).toBe(204);
    expect((await api('/v1/account', { token: u.token })).status).toBe(401);
    for (const table of ['user_data', 'shares', 'reports', 'sessions', 'identities'])
      expect(sql(`SELECT COUNT(*) AS n FROM ${table} WHERE user_id = ?`, u.id)[0].n, table).toBe(0);
    expect(sql('SELECT COUNT(*) AS n FROM users WHERE id = ?', u.id)[0].n).toBe(0);
    expect((await api('/v1/auth/login', { body: { email: u.email, password: PASSWORD } })).status).toBe(401);
  });

  test('engellenen hesap giremez ve nedenini öğrenir', async () => {
    const u = await register();
    expect((await api('/admin/api/block', { headers: { 'X-Admin-Key': ADMIN_KEY }, body: { id: u.id, blocked: true } })).status).toBe(200);
    expect((await api('/v1/account', { token: u.token })).status).toBe(401);
    expect(await api('/v1/auth/login', { body: { email: u.email, password: PASSWORD } })).toMatchObject({ status: 403, detail: 'ACCOUNT_BLOCKED' });
  });
});

test.describe('kombin ve sınırlar', () => {
  test('hesapsız istek kabul edilmez, sahte plan başlığı işe yaramaz', async () => {
    expect((await api('/v1/recommend', { body: ASK })).status).toBe(401);
    const u = await register();
    const me = await api('/v1/me', { token: u.token, headers: { 'X-Dev-Tier': 'plus' } });
    expect(me.json.tier).toBe('free');
  });

  test('ücretsiz günde 3 kombin', async () => {
    const u = await register();
    for (const left of [2, 1, 0]) {
      await outfitFor(u);
      expect((await api('/v1/me', { token: u.token })).json.daily_left).toBe(left);
    }
    expect(await api('/v1/recommend', { token: u.token, body: ASK })).toMatchObject({ status: 429, detail: 'DAILY_LIMIT' });
    grant(u, 'premium');
    expect((await api('/v1/recommend', { token: u.token, body: ASK })).status, 'Premium goes on').toBe(200);
  });

  test('misafir denemesi: kurulum ve ağ başına günde 1', async () => {
    const [net, install] = [ip(), randomUUID()];
    const body = { text: 'Bugün çok mutluyum', locale: 'tr' };
    const headers = { 'X-Ai-Consent': AI };
    expect(await api('/v1/trial', { ip: net, install, body }), 'no permission, nothing used up').toMatchObject({ status: 403, detail: 'AI_CONSENT_REQUIRED' });
    const first = await api('/v1/trial', { ip: net, install, body, headers });
    expect(first.json.outfits).toHaveLength(1);
    expect((await api('/v1/trial', { ip: net, install })).json.eligible).toBe(false);
    expect(await api('/v1/trial', { ip: ip(), install, body, headers })).toMatchObject({ status: 429, detail: 'TRIAL_USED' });
    expect(await api('/v1/trial', { ip: net, body, headers }), 'another phone on the same network').toMatchObject({ status: 429, detail: 'TRIAL_USED' });
    expect((await api('/v1/trial', { ip: ip(), body: { ...body, text: 'a'.repeat(201) } })).status).toBe(422);
  });

  test('görsel hakkı: ücretsiz haftada 1, Premium ayda 30, Plus ayda 60', async () => {
    const u = await register();
    const rec = await outfitFor(u);
    const draw = () => api('/v1/render', { token: u.token, body: { outfit: rec.outfits[0], fit: 'unisex', dominant: rec.dominant, locale: 'tr' } });
    expect((await draw()).json.remaining).toBe(0);
    expect(await draw()).toMatchObject({ status: 429, detail: 'RENDER_LIMIT' });
    grant(u, 'premium');
    expect((await draw()).json.remaining).toBe(29);
    grant(u, 'plus');
    expect((await draw()).json.remaining).toBe(58);
    used(u, 'render_month', 60);
    expect((await draw()).detail).toBe('RENDER_LIMIT');
  });

  test('gardırop uç noktaları sadece Plus', async () => {
    const u = await register({ tier: 'premium' });
    const rec = await outfitFor(u);
    for (const [path, body] of [
      ['/v1/wardrobe/tag', { image_b64: PIC, locale: 'tr' }],
      ['/v1/wardrobe/product', { image_b64: PIC, type: 'tshirt', color_hex: '#ffffff', color_name: 'Beyaz' }],
      ['/v1/wardrobe/cutout', { image_b64: PIC }],
    ])
      expect(await api(path, { token: u.token, body }), path).toMatchObject({ status: 402, detail: 'PLUS_REQUIRED' });
    expect(rec.uses_wardrobe).toBeFalsy();
  });

  test('zor bir dönem anlatan metinde destek kartı istenir', async () => {
    const u = await register();
    expect((await outfitFor(u, 'Yaşamak istemiyorum')).wellbeing_concern).toBe(true);
    expect((await outfitFor(u, 'Bugün çok mutluyum')).wellbeing_concern).toBe(false);
  });

  test('her duygu, etkinlik ve stil geçerli iki kombin verir', async () => {
    const u = await register({ tier: 'plus' });
    const feelings = { happy: 'Çok mutluyum', excited: 'Heyecanlıyım', calm: 'Sakinim', confident: 'Özgüvenliyim', tired: 'Yorgunum', sad: 'Üzgünüm', anxious: 'Kaygılıyım', angry: 'Sinirliyim' };
    for (const [key, words] of Object.entries(feelings)) {
      const rec = await outfitFor(u, words);
      expect(rec.dominant, words).toBe(key);
      expect(rec.outfits).toHaveLength(2);
    }
    for (const occasion of ['everyday', 'work', 'date', 'sport', 'night_out', 'travel'])
      for (const style of ['casual', 'sporty', 'old_money', 'classic', 'minimal', 'streetwear'])
        for (const outfit of (await outfitFor(u, 'Mutluyum', { occasion, style, styles: [style] })).outfits) {
          const slots = outfit.items.map((i) => i.slot);
          expect(slots, `${occasion}/${style}`).toContain('shoes');
          expect(slots.includes('one_piece') || (slots.includes('top') && slots.includes('bottom')), `${occasion}/${style}: ${slots}`).toBe(true);
        }
  });

  test('hava kuralları: soğukta dış giyim, sıcakta mont yok', async () => {
    const u = await register({ tier: 'plus' });
    const at = (temp_c, extra) => outfitFor(u, 'Mutluyum', { weather: { temp_c, condition: 'clear' }, ...extra });
    for (const o of (await at(2, { prefs: { outerwear: true } })).outfits) expect(o.items.map((i) => i.slot)).toContain('outer');
    for (const o of (await at(2, { prefs: { outerwear: false } })).outfits) expect(o.items.map((i) => i.slot)).not.toContain('outer');
    for (const o of (await at(32, { prefs: { outerwear: true } })).outfits) expect(o.items.map((i) => i.slot)).not.toContain('outer');
  });

  test('gardırop öncelikli kombin kendi parçalarını kullanır', async () => {
    const u = await register({ tier: 'plus' });
    const mine = [piece({ id: 'w-top' }), piece({ id: 'w-jean', slot: 'bottom', type: 'jeans', name: 'Kot', color_hex: '#35507A', color_name: 'Mavi' }), piece({ id: 'w-shoe', slot: 'shoes', type: 'sneakers', name: 'Spor ayakkabı' })]
      .map(({ photoUri, createdAt, ...w }) => w);
    const rec = await outfitFor(u, 'Mutluyum', { wardrobe: mine });
    const own = rec.outfits[0].items.filter((i) => i.source === 'wardrobe').map((i) => i.wardrobe_id);
    expect(own.sort()).toEqual(['w-jean', 'w-shoe', 'w-top']);
  });
});

test.describe('senkron', () => {
  test('hesaplar birbirinin verisini göremez', async () => {
    const [a, b] = [await register(), await register()];
    const e = await entryFor(a);
    await api('/v1/sync', { token: a.token, body: { items: [{ k: `e:${e.id}`, v: e, mtime: Date.now() }] } });
    expect((await api('/v1/sync', { token: a.token })).json.items.map((i) => i.k)).toEqual([`e:${e.id}`]);
    expect((await api('/v1/sync', { token: b.token })).json.items).toEqual([]);
    expect((await api('/v1/sync')).status).toBe(401);
  });

  test('son yazan kazanır, eski kayıt yenisini ezmez, geçersiz anahtar reddedilir', async () => {
    const u = await register();
    const put = (name, mtime) => api('/v1/sync', { token: u.token, body: { items: [{ k: 'profile', v: { name }, mtime }] } });
    await put('yeni', 2000);
    await put('eski', 1000);
    expect((await api('/v1/sync', { token: u.token })).json.items[0].v.name).toBe('yeni');
    expect((await api('/v1/sync', { token: u.token, body: { items: [{ k: 'users', v: 1, mtime: 1 }] } })).status).toBe(422);
  });
});

test.describe('davet', () => {
  test('3 davet 1 ay Premium, 10 davet Plus kazandırır; iki farklı gün kombin şart', async () => {
    const host = await register();
    const { code } = (await api('/v1/invite', { token: host.token })).json;
    const tier = async () => (await api('/v1/me', { token: host.token })).json.tier;
    const friends = [];
    for (let i = 0; i < 3; i++) friends.push(await register({ invite: code }));
    expect(await tier(), 'signing up alone does not count').toBe('free');
    for (const f of friends) await outfitFor(f);
    expect(await tier(), 'one day is not enough').toBe('free');
    for (const f of friends) await inviteCounts(f);
    expect(await tier()).toBe('premium');
    for (let i = 0; i < 7; i++) await inviteCounts(await register({ invite: code }));
    expect(await tier()).toBe('plus');
  });
});

test.describe('yönetim', () => {
  test('panel verisi anahtarsız ya da yanlış anahtarla 404 döner', async () => {
    const gets = ['/admin/api/stats', '/admin/api/activity', '/admin/api/reports', '/admin/api/maintenance', '/v1/stats'];
    for (const path of gets) {
      expect((await api(path)).status, path).toBe(404);
      expect((await api(path, { headers: { 'X-Admin-Key': 'yanlis' } })).status, path).toBe(404);
      expect((await api(path, { headers: { 'X-Admin-Key': ADMIN_KEY } })).status, path).toBe(200);
    }
    const posts = { '/admin/api/block': { id: 'x', blocked: true }, '/admin/api/reports/resolve': { id: 'x' }, '/admin/api/maintenance': { on: true }, '/admin/api/review-account': {} };
    for (const [path, body] of Object.entries(posts)) expect((await api(path, { body })).status, path).toBe(404);
    expect((await api('/v1/status')).json.maintenance ?? null, 'still open').toBeFalsy();
  });

  test('bildirim giriş ister ve günde 20 ile sınırlı', async () => {
    const body = { target: 'text', reason: 'other' };
    expect((await api('/v1/report', { body })).status).toBe(401);
    const u = await register();
    used(u, 'report_day', 19);
    expect((await api('/v1/report', { token: u.token, body })).status).toBe(201);
    expect((await api('/v1/report', { token: u.token, body })).status).toBe(429);
  });

  test('herkese açık sayfalar açılıyor', async () => {
    for (const path of ['/kvkk', '/privacy', '/terms', '/consent', '/account-deletion', '/admin', '/docs', '/health'])
      expect((await api(path)).status, path).toBe(200);
    expect((await api('/s/yok')).status).toBe(404);
  });
});
