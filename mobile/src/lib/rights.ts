// What is left of the plan (Profile): pure logic (no React Native imports), tested with `node --test`.
import type { Locale, Tier } from './types';

/** GET /v1/me. The optional ones are missing from an older server. */
export interface Me {
  tier: Tier;
  daily_left: number | null;
  /** with the extra images earned by invites */
  renders_left: number;
  tags_left: number;
  products_left?: number;
  product_credits?: number;
  tryons_left?: number;
  daily_limit?: number | null;
  renders_limit?: number | null;
  products_limit?: number | null;
  /** when the plan renews or ends, in seconds; neither when it isn't certain */
  renews_at?: number | null;
  ends_at?: number | null;
  invite_offer?: boolean | null;
  /** points and the new plans are on */
  points_on?: boolean;
  points?: number;
  studio_left?: number;
  /** outfits this month; null = the plan has no such limit */
  outfits_left?: number | null;
  outfits_limit?: number | null;
  /** wardrobe pieces; null = no limit */
  pieces?: number | null;
  pieces_limit?: number | null;
}

/** Profile asks by itself, but never more often than this. */
export const ASK_EVERY = 60_000;

/** How long to wait before asking again (ms, 0 = now); null = what is known is good enough. `stale`: something was used since. */
export function askIn(askedAt: number, now: number, stale: boolean): number | null {
  const left = askedAt + ASK_EVERY - now;
  if (!askedAt || left <= 0 || left > ASK_EVERY) return 0; // (the clock was set back)
  return stale ? left : null;
}

export type MeterKind = 'outfitsToday' | 'imagesWeek' | 'images' | 'products' | 'outfitsMonth';
export type Meter = {
  kind: MeterKind;
  /** null = still loading */
  left: number | null;
  /** of the plan's own right; null = not known, so no line is drawn */
  limit: number | null;
  /** 0..1, never above 1 although extras can take `left` past the limit */
  part: number;
};
export type RightsPanel = {
  plan: Tier;
  /** [] = the numbers couldn't be read: only the plan and its button stay */
  meters: Meter[];
  date: { kind: 'renews' | 'ends'; at: number } | null;
  loading: boolean;
  /** the balance, a row that opens the Points page; null = no such row */
  points: number | null;
};

const KINDS: Record<Tier, MeterKind[]> = { free: ['outfitsToday', 'imagesWeek'], premium: ['images'], plus: ['images', 'products'] };
const NEW_KINDS: Record<Tier, MeterKind[]> = { free: ['outfitsMonth'], premium: ['images', 'products'], plus: ['images', 'products'] };
const RANK: Record<Tier, number> = { free: 0, premium: 1, plus: 2 };

const meter = (kind: MeterKind, me: Me): Meter | null => {
  const [left, limit] =
    kind === 'outfitsToday'
      ? [me.daily_left, me.daily_limit]
      : kind === 'outfitsMonth'
        ? [me.outfits_left, me.outfits_limit]
        : kind === 'products'
          ? [me.products_left === undefined ? null : me.products_left + (me.product_credits ?? 0), me.products_limit]
        : [me.renders_left, me.renders_limit];
  if (left === null || left === undefined) return null; // never a made-up 0
  return { kind, left, limit: limit || null, part: limit ? Math.max(0, Math.min(1, left / limit)) : 0 };
};

/** `tier`: the plan this app knows of (the store tells it first); `waiting`: an answer is on its way. */
export function rightsPanel(tier: Tier, me: Me | null, waiting: boolean, now: number, pointsOn = false): RightsPanel {
  const plan = me && RANK[me.tier] > RANK[tier] ? me.tier : tier;
  // numbers of another plan (just bought, just ended) would be wrong under this one's name
  if (!me || me.tier !== plan) {
    return { plan, date: null, loading: waiting, points: null, meters: waiting ? (pointsOn ? NEW_KINDS : KINDS)[plan].map((kind) => ({ kind, left: null, limit: null, part: 0 })) : [] };
  }
  const at = me.renews_at ?? me.ends_at;
  return {
    plan,
    loading: false,
    meters: (me.points_on ? NEW_KINDS : KINDS)[plan].map((kind) => meter(kind, me)).filter((m) => m !== null),
    // with points off, what somebody still holds can be spent: the row stays for them
    points: me.points !== undefined && (me.points_on || me.points > 0) ? me.points : null,
    date: plan !== 'free' && at && at * 1000 > now ? { kind: me.renews_at ? 'renews' : 'ends', at: at * 1000 } : null,
  };
}

const MONTHS: Record<Locale, string[]> = {
  tr: ['Ocak’ta', 'Şubat’ta', 'Mart’ta', 'Nisan’da', 'Mayıs’ta', 'Haziran’da', 'Temmuz’da', 'Ağustos’ta', 'Eylül’de', 'Ekim’de', 'Kasım’da', 'Aralık’ta'],
  en: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'],
};
/** "12 Ocak’ta" / "12 January", in the phone's own time zone. */
export const onDay = (at: number, locale: Locale) => {
  const d = new Date(at);
  return `${d.getDate()} ${MONTHS[locale][d.getMonth()]}`;
};
