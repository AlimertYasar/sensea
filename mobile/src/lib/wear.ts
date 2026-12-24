import type { WardrobePayload } from './api';
import { type Family, familyOf } from './prefs';
import type { Entry, Slot, WardrobeItem } from './types';

const DAY = 86400000;

export interface WearStat {
  count: number;
  lastWornAt: number | null;
}

/** How often and when each wardrobe piece was worn, from outfits marked "I wore this". */
export function wearStats(entries: Entry[]): Record<string, WearStat> {
  const out: Record<string, WearStat> = {};
  for (const e of entries) {
    if (e.worn === null || e.worn === undefined) continue;
    const o = e.rec.outfits[e.worn];
    if (!o) continue;
    for (const it of o.items) {
      if (!it.wardrobe_id) continue;
      const s = (out[it.wardrobe_id] ??= { count: 0, lastWornAt: null });
      s.count += 1;
      s.lastWornAt = Math.max(s.lastWornAt ?? 0, e.createdAt);
    }
  }
  return out;
}

export function daysSince(ts: number | null, now = Date.now()) {
  return ts === null ? null : Math.max(0, Math.floor((now - ts) / DAY));
}

/** Pieces that deserve a comeback: not worn for 30+ days, or never worn and added 14+ days ago. */
export function forgotten(wardrobe: WardrobeItem[], stats: Record<string, WearStat>, now = Date.now()) {
  return wardrobe
    .filter((w) => {
      const s = stats[w.id];
      if (s?.lastWornAt) return now - s.lastWornAt >= 30 * DAY;
      return now - w.createdAt >= 14 * DAY;
    })
    .sort((a, b) => (stats[a.id]?.lastWornAt ?? a.createdAt) - (stats[b.id]?.lastWornAt ?? b.createdAt));
}

/** The API accepts at most this many pieces per request. */
export const MAX_WARDROBE_SENT = 250;

/**
 * Wardrobe as the API expects it, including wear history so the AI rotates pieces.
 * Big wardrobes are trimmed to MAX_WARDROBE_SENT: anchored pieces first, then the ones
 * not worn for the longest time (never worn counts as longest), so rotation still works.
 */
export function wardrobePayload(wardrobe: WardrobeItem[], entries: Entry[], keep: string[] = []): WardrobePayload[] {
  const stats = wearStats(entries);
  const all = wardrobe.map(({ id, slot, type, name, color_hex, color_name, warmth, cut }) => ({
    id,
    slot,
    type,
    name: name.slice(0, 60),
    color_hex,
    color_name: (color_name || '').slice(0, 30),
    warmth,
    ...(cut ? { cut } : {}),
    days_since_worn: daysSince(stats[id]?.lastWornAt ?? null),
    wear_count: stats[id]?.count ?? 0,
  }));
  if (all.length <= MAX_WARDROBE_SENT) return all;
  const rank = (w: WardrobePayload) => (keep.includes(w.id) ? Infinity : (w.days_since_worn ?? 1e6));
  return [...all].sort((a, b) => rank(b) - rank(a)).slice(0, MAX_WARDROBE_SENT);
}

// ---------------------------------------------------------------- wardrobe analysis (Plus)
const NEUTRALS = new Set(['black', 'white', 'grey', 'navy', 'beige', 'brown', 'denim']);

export type WardrobeTip = 'noTops' | 'noBottoms' | 'noShoes' | 'noOuter' | 'fewNeutrals' | 'fewColours' | 'unused';

export interface WardrobeAnalysis {
  slots: Partial<Record<Slot, number>>;
  colours: { family: Family; n: number }[];
  neutralShare: number; // 0..1
  unused: number; // pieces never worn in an outfit
  tips: WardrobeTip[];
}

/** A deterministic look at the wardrobe: what's there, the colour balance and the gaps worth filling. */
export function analyzeWardrobe(items: WardrobeItem[], stats: Record<string, WearStat>): WardrobeAnalysis {
  const slots: Partial<Record<Slot, number>> = {};
  const fam = new Map<Family, number>();
  for (const it of items) {
    slots[it.slot] = (slots[it.slot] ?? 0) + 1;
    if (it.slot === 'accessory') continue;
    const f = familyOf(it.color_hex);
    fam.set(f, (fam.get(f) ?? 0) + 1);
  }
  const colours = [...fam.entries()].sort((a, b) => b[1] - a[1]).map(([family, n]) => ({ family, n }));
  const clothes = colours.reduce((a, c) => a + c.n, 0);
  const neutral = colours.filter((c) => NEUTRALS.has(c.family)).reduce((a, c) => a + c.n, 0);
  const neutralShare = clothes ? neutral / clothes : 0;
  const unused = items.filter((w) => !stats[w.id]).length;

  const tips: WardrobeTip[] = [];
  if (!slots.top && !slots.one_piece) tips.push('noTops');
  if (!slots.bottom && !slots.one_piece) tips.push('noBottoms');
  if (!slots.shoes) tips.push('noShoes');
  if (!slots.outer && items.length >= 6) tips.push('noOuter');
  if (clothes >= 4 && neutralShare < 0.4) tips.push('fewNeutrals');
  if (clothes >= 4 && neutralShare > 0.85) tips.push('fewColours');
  if (items.length >= 5 && unused / items.length >= 0.5) tips.push('unused');
  return { slots, colours, neutralShare, unused, tips };
}
