// The pictures of the store pages (mobile/store): the real app in both languages, framed under a short line.
// Only on request, after `npm run build`: STORE_SHOTS=1 npm test -- store --workers 1
// No prices, no store names; a screen of a paid feature says which plan it needs.
import fs from 'node:fs';
import path from 'node:path';
import { REPO } from '../lib/env.mjs';
import { api, entryFor, expect, mockWeather, open, outfitFor, piece, register, seed, sql, test } from '../lib/fixtures.mjs';

test.skip(!process.env.STORE_SHOTS, 'only for new store pictures');
test.describe.configure({ timeout: 150_000 });

const OUT = path.join(REPO, 'mobile/store');
const SIZES = { 'android-1080x1920': [360, 640], 'android-1080x2400': [360, 800], 'ios-6.9-1320x2868': [440, 956] };
const data = (file, type) => `data:${type};base64,${fs.readFileSync(path.join(REPO, 'mobile', file)).toString('base64')}`;
const look = (id) => data(`assets/looks/${id}.webp`, 'image/webp');
const FONTS = [['Display', 'instrument-sans/400Regular/InstrumentSans_400Regular'], ['Text', 'figtree/400Regular/Figtree_400Regular'], ['Brand', 'nunito-sans/800ExtraBold/NunitoSans_800ExtraBold']]
  .map(([name, file]) => `@font-face{font-family:${name};src:url(${data(`node_modules/@expo-google-fonts/${file}.ttf`, 'font/ttf')})}`).join('');
/** The feelings' light behind everything, as in the app. */
const LIGHT = `background:
  radial-gradient(60% 26% at 18% 4%, #ff7a2f66, transparent 70%), radial-gradient(60% 24% at 88% 10%, #7f8cff55, transparent 70%),
  radial-gradient(70% 20% at 60% 22%, #f2c04a33, transparent 75%), linear-gradient(#02040C, #040810 45%);`;

const TEXT = {
  tr: {
    feeling: 'Uykusuz kalktım ama akşamki konser için çok heyecanlıyım',
    lines: { '1-bugun': ['Nasıl hissettiğini yaz'], '2-kombin': ['Duygunun renginde kombinler'], '3-kesfet': ['Başkalarından ilham al'], '4-gardirop': ['Kendi gardırobunla giyin', 'Premium Plus aboneliğiyle'], '5-gunluk': ['Günlerin renge dönüşsün'], '6-kombinlerim': ['Bütün kombinlerin bir arada'] },
    shares: ['Akşam Işığı', 'Yumuşak Sis', 'Net Çizgi', 'Sakin Pazar', 'Bahar Kahvesi', 'Şehir Turu'],
    pieces: ['Krem triko', 'Mavi gömlek', 'Lacivert blazer', 'Taba trençkot', 'Koyu kot', 'Gri pantolon', 'Kahve loafer', 'Beyaz spor ayakkabı', 'Taba çanta'],
    colours: ['Krem', 'Açık mavi', 'Lacivert', 'Taba', 'Koyu mavi', 'Gri', 'Kahverengi', 'Beyaz', 'Taba'],
    cover: ['Ruh haline göre stil', 'Nasıl hissettiğini yaz, renklerini ve kombinini gör.'],
  },
  en: {
    feeling: 'Slept badly, but so excited about the concert tonight',
    lines: { '1-bugun': ['Write how you feel'], '2-kombin': ['Outfits in the colours of your mood'], '3-kesfet': ['Get ideas from others'], '4-gardirop': ['Dress from your own wardrobe', 'With a Premium Plus subscription'], '5-gunluk': ['See your days in colour'], '6-kombinlerim': ['All your outfits in one place'] },
    shares: ['Evening Light', 'Soft Mist', 'Clean Line', 'Quiet Sunday', 'Spring Coffee', 'City Walk'],
    pieces: ['Cream knit', 'Blue shirt', 'Navy blazer', 'Tan trench coat', 'Dark jeans', 'Grey trousers', 'Brown loafers', 'White sneakers', 'Tan bag'],
    colours: ['Cream', 'Light blue', 'Navy', 'Tan', 'Dark blue', 'Grey', 'Brown', 'White', 'Tan'],
    cover: ['Style for your mood', 'Write how you feel, see your colours and your outfit.'],
  },
};
const PIECES = [
  ['top', 'knit', '#E9DFCB', 'medium'], ['top', 'shirt', '#A9C3DA', 'light'], ['outer', 'blazer', '#26324A', 'medium'], ['outer', 'trench', '#C6A77C', 'medium'],
  ['bottom', 'jeans', '#2F405C', 'medium'], ['bottom', 'trousers', '#8B8D90', 'medium'], ['shoes', 'loafers', '#5B3A26', 'medium'], ['shoes', 'sneakers', '#F1EFEA', 'medium'], ['accessory', 'bag', '#A9744A', 'medium'],
];
const DAYS = [
  [0, 'Uykusuz kalktım ama akşamki konser için çok heyecanlıyım'], [1, 'Sakin ve huzurluyum'], [2, 'Çok mutluyum'], [4, 'Kendime çok güveniyorum'], [5, 'Yorgunum'],
  [7, 'Heyecanlıyım'], [8, 'Mutlu ve sakinim'], [10, 'Biraz üzgünüm'], [11, 'Çok mutluyum'], [13, 'Sakinim'], [15, 'Özgüvenliyim'], [16, 'Heyecanlıyım'], [18, 'Yorgunum ama mutluyum'], [20, 'Sakin bir gün'], [22, 'Çok mutluyum'], [24, 'Heyecanlıyım'],
];

/** The app's own fabric photo in a colour, without a background: what a cleaned wardrobe photo looks like. */
const garment = (page, type, color) =>
  page.evaluate(async ([cloth, light, c]) => {
    const load = async (src) => { const i = new Image(); i.src = src; await i.decode(); return i; };
    const [a, b] = [await load(cloth), await load(light)];
    const el = Object.assign(document.createElement('canvas'), { width: a.width, height: a.height });
    const g = el.getContext('2d');
    g.drawImage(a, 0, 0);
    g.globalCompositeOperation = 'source-in';
    g.fillStyle = c;
    g.fillRect(0, 0, el.width, el.height);
    g.globalCompositeOperation = 'source-over';
    g.drawImage(b, 0, 0);
    return el.toDataURL('image/webp', 0.92);
  }, [data(`assets/garments/${type}-cloth.webp`, 'image/webp'), data(`assets/garments/${type}-light.webp`, 'image/webp'), color]);

for (const locale of ['tr', 'en'])
  for (const [size, [w, h]] of Object.entries(SIZES)) {
    const head = Math.round(h * 0.155);
    const frame = Math.round(w * 0.86);
    const tall = h - head - Math.round(w * 0.07);
    test.describe(`${locale} ${size}`, () => {
      test.use({ viewport: { width: 400, height: Math.round((tall * 400) / frame) }, deviceScaleFactor: 3, colorScheme: 'dark', locale: locale === 'tr' ? 'tr-TR' : 'en-GB', permissions: ['geolocation'], geolocation: { latitude: 41, longitude: 29 } });
      test('mağaza görselleri', async ({ page, context }) => {
        const T = TEXT[locale];
        await mockWeather(context, { temp: 14 });
        await page.goto('/icons/icon-192.png');
        const [user, others] = [await register({ tier: 'plus', name: 'Deniz' }), await Promise.all([register(), register(), register()])];
        const wardrobe = [];
        for (const [i, [slot, type, color, warmth]] of PIECES.entries())
          wardrobe.push(piece({ slot, type, warmth, name: T.pieces[i], color_hex: color, color_name: T.colours[i], cutoutUri: await garment(page, type, color), clear: true }));
        const entries = [];
        for (const [daysAgo, text] of DAYS) {
          const e = await entryFor(user, { daysAgo, text });
          if (!daysAgo) e.text = T.feeling;
          e.rec = await outfitFor(user, text, { locale, fit: 'womenswear', style: ['old_money', 'minimal', 'casual'][entries.length % 3], weather: { temp_c: 14, condition: 'clear' } });
          entries.push({ ...e, id: e.rec.id, weather: { temp_c: 14, condition: 'clear' }, ...(daysAgo % 3 ? {} : { feedback: { 0: 'like' }, favorite: 0 }) });
        }
        // only this run's outfits in the open feed (so one at a time); asking for it once makes its tables
        await api('/v1/discover/mine', { token: user.token });
        sql("UPDATE discover_shares SET status = 'removed'");
        const looks = ['w-old-knit', 'w-classic-trench', 'w-chic-tweed', 'm-old-polo', 'w-minimal-white', 'w-stockholm-wide'];
        for (const [i, title] of T.shares.entries()) {
          const r = await api('/v1/discover/share', { token: others[i % 3].token, body: {
            kind: 'outfit', named: false, title, styles: [['old_money', 'classic', 'minimal'][i % 3]], occasion: 'everyday', fit: 'womenswear', locale, image: look(looks[i]),
            emotions: [{ key: ['calm', 'happy', 'confident', 'excited'][i % 4], score: 1 }],
            items: [{ slot: 'top', type: 'knit', name: T.pieces[0], color_hex: '#E9DFCB', color_name: T.colours[0], own: false }, { slot: 'bottom', type: 'trousers', name: T.pieces[5], color_hex: '#8B8D90', color_name: T.colours[5], own: false }, { slot: 'shoes', type: 'loafers', name: T.pieces[6], color_hex: '#5B3A26', color_name: T.colours[6], own: false }],
          } });
          expect(r.status, r.text).toBe(201);
          for (const o of others.slice(0, 1 + (i % 3))) await api(`/v1/discover/${r.json.id}/like`, { token: o.token, body: { on: true } });
        }
        await seed(page, { user, entries, wardrobe, profile: { locale, fit: 'womenswear', style: 'old_money', styles: ['old_money', 'minimal', 'casual'], appearance: 'dark', useWeather: true } });

        const shots = { '1-bugun': '/', '2-kombin': `/result/${entries[0].id}`, '3-kesfet': '/discover', '4-gardirop': '/wardrobe', '5-gunluk': '/journal', '6-kombinlerim': '/saved' };
        const canvas = await context.browser().newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 3 });
        const dir = path.join(OUT, 'screenshots', locale, size);
        fs.rmSync(dir, { recursive: true, force: true });
        fs.mkdirSync(dir, { recursive: true });
        for (const [name, url] of Object.entries(shots)) {
          await open(page, url);
          if (name === '1-bugun') {
            await expect(page.getByText(/14°C/).first()).toBeVisible();
            await page.locator('textarea').first().fill(T.feeling);
            await page.evaluate(() => document.activeElement?.blur());
          }
          if (name === '4-gardirop') await page.getByRole('button', { name: new RegExp(T.pieces[0]) }).first().evaluate((el) => el.scrollIntoView({ block: 'center' }));
          await page.waitForLoadState('networkidle');
          await page.waitForTimeout(1200);
          const png = (await page.screenshot()).toString('base64');
          const [line, note] = T.lines[name];
          await canvas.setContent(`<style>${FONTS}*{box-sizing:border-box}body{margin:0;width:${w}px;height:${h}px;${LIGHT}overflow:hidden;text-align:center;color:#EFEBE2}
            header{height:${head}px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:4px;padding:6px 14px 0}
            h1{font:400 ${Math.round(w * 0.067)}px/1.22 Display;letter-spacing:-.035em;margin:0;text-wrap:balance}p{font:400 ${Math.round(w * 0.037)}px/1.4 Text;color:#EDB980;margin:0}
            img{width:${frame}px;height:${tall}px;border-radius:${Math.round(w * 0.075)}px;box-shadow:0 0 0 1px #2C3643,0 0 0 5px #0b111b,0 0 0 6px #2C3643;display:block;margin:0 auto}</style>
            <header><h1>${line}</h1>${note ? `<p>${note}</p>` : ''}</header><img src="data:image/png;base64,${png}">`);
          await canvas.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map((i) => i.decode())]));
          await canvas.screenshot({ path: path.join(dir, `${name}.jpg`), type: 'jpeg', quality: 92 });
        }

        if (size.startsWith('ios')) {
          await canvas.close();
          const cover = await context.browser().newPage({ viewport: { width: 1024, height: 500 }, deviceScaleFactor: 1 });
          const seats = [2, 0, 5, 6].map((i) => wardrobe[i].cutoutUri);
          await cover.setContent(`<style>${FONTS}body{margin:0;width:1024px;height:500px;display:flex;align-items:center;justify-content:space-between;padding:0 72px;box-sizing:border-box;color:#EFEBE2;
            background:radial-gradient(40% 70% at 78% 30%,#ff7a2f88,transparent 72%),radial-gradient(36% 70% at 98% 85%,#7f8cff77,transparent 72%),radial-gradient(34% 60% at 56% 100%,#f2c04a44,transparent 75%),#02040C}
            b{font:800 26px Brand;letter-spacing:.14em}h1{font:400 58px/1.22 Display;letter-spacing:-.035em;margin:22px 0 14px;text-wrap:balance}p{font:400 21px/1.45 Text;color:#A9B2BE;margin:0;text-wrap:balance}
            section{width:440px}div{width:360px;height:404px;border-radius:32px;background:radial-gradient(#1B2431,#0E1520);box-shadow:0 0 0 1px #2C3643,0 24px 60px #0008;display:grid;grid-template:1fr 1fr/1fr 1fr;padding:22px;gap:10px;box-sizing:border-box}
            img{width:100%;height:100%;object-fit:contain;min-height:0}</style><section><b>SENSEA</b><h1>${T.cover[0]}</h1><p>${T.cover[1]}</p></section><div>${seats.map((s) => `<img src="${s}">`).join('')}</div>`);
          await cover.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map((i) => i.decode())]));
          await cover.screenshot({ path: path.join(OUT, `play-feature-graphic-${locale}.png`) });
        }
      });
    });
  }
