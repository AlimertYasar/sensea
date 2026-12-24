import fs from 'node:fs';
import { DatabaseSync } from 'node:sqlite';
import { API, DB_FILE } from '../e2e/lib/env.mjs';
const call = async (path, body, token) => {
  const r = await fetch(API + path, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Install-Id': 'ios-check-install-1', ...(token ? { Authorization: `Bearer ${token}` } : {}) }, body: JSON.stringify(body) });
  if (!r.ok) throw new Error(`${path} ${r.status} ${await r.text()}`);
  return r.json();
};
const u = await call('/v1/auth/register', { email: 'ios@example.com', password: 'gecici-sifre-1', name: 'Deniz', consent: true });
const db = new DatabaseSync(DB_FILE);
db.prepare('UPDATE users SET granted_tier = ? WHERE id = ?').run('plus', u.user.id);
db.close();
const pic = (n) => fs.readFileSync(new URL(`../mobile/assets/looks/${n}.webp`, import.meta.url)).toString('base64');
const files = fs.readdirSync(new URL('../mobile/assets/looks/', import.meta.url)).filter((f) => f.startsWith('m-')).map((f) => f.replace('.webp', ''));
const now = Date.now();
const kinds = [['top', 'knit', 'Lacivert kazak'], ['top', 'shirt', 'Ekose gomlek'], ['top', 'tshirt', 'Beyaz tisort'], ['top', 'hoodie', 'Kahve kapusonlu'], ['outer', 'jacket', 'Bomber ceket'], ['bottom', 'jeans', 'Siyah kot'], ['bottom', 'trousers', 'Krem pantolon']];
const items = [{ k: 'profile', mtime: now, v: { name: 'Deniz', style: 'casual', styles: ['casual'], fit: 'menswear', locale: 'tr', useWeather: false, outerwear: true, useWardrobe: true, outfitMode: 'real', avoidColors: [], avoidTypes: [], badges: [], onboarded: true, tasteDone: true, styleWeights: null, fitPref: { top: null, bottom: null } } }];
kinds.forEach(([slot, type, name], i) => {
  items.push({ k: `w:p${i}`, mtime: now, v: { id: `p${i}`, slot, type, name, color_hex: '#1F2A44', color_name: 'Lacivert', warmth: 'medium', createdAt: now - i } });
  items.push({ k: `p:p${i}`, mtime: now, v: { photo: pic(files[i]), cutout: null, clean: null } });
});
for (let i = 0; i < items.length; i += 4) await call('/v1/sync', { items: items.slice(i, i + 4) }, u.token);
console.log('seeded');
