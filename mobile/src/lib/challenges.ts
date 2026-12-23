import { weekStart } from './insights';
import { hasFeeling } from './journal';
import { type Family, familyOf } from './prefs';
import type { Entry, Tier, WardrobeItem } from './types';

/** Weekly style challenges: three small goals a week, worked out from what's already in the journal. */
export type ChallengeKey =
  | 'days3'
  | 'worn3'
  | 'newColour'
  | 'feedback3'
  | 'occasions2'
  | 'askFriend'
  | 'unworn3'
  | 'wardrobe2'
  | 'evening3';

export interface Challenge {
  key: ChallengeKey;
  n: number;
  goal: number;
  done: boolean;
}

const PLUS_ONLY: ChallengeKey[] = ['unworn3', 'wardrobe2'];
const POOL: ChallengeKey[] = ['days3', 'worn3', 'newColour', 'feedback3', 'occasions2', 'askFriend', 'evening3', 'unworn3', 'wardrobe2'];

function chosen(e: Entry) {
  return e.rec.outfits[e.worn ?? e.favorite ?? 0];
}

function families(list: Entry[]): Set<Family> {
  const out = new Set<Family>();
  for (const e of list) for (const it of chosen(e)?.items ?? []) if (it.slot !== 'accessory') out.add(familyOf(it.color_hex));
  return out;
}

function progress(key: ChallengeKey, week: Entry[], before: Entry[], wardrobe: WardrobeItem[]): [number, number] {
  switch (key) {
    case 'days3':
      return [new Set(week.map((e) => new Date(e.createdAt).toDateString())).size, 3];
    case 'worn3':
      return [week.filter((e) => e.worn != null).length, 3];
    case 'newColour': {
      // a colour family you hadn't picked before this week
      const old = families(before);
      const fresh = [...families(week.filter((e) => e.worn != null || e.favorite != null))].filter((f) => !old.has(f));
      return [Math.min(1, fresh.length), 1];
    }
    case 'feedback3':
      return [week.filter((e) => e.feedback && Object.keys(e.feedback).length > 0).length, 3];
    case 'occasions2':
      return [new Set(week.map((e) => e.occasion)).size, 2];
    case 'askFriend':
      return [Math.min(1, week.filter((e) => e.shares && Object.keys(e.shares).length > 0).length), 1];
    case 'evening3':
      return [week.filter((e) => e.asked && e.worn != null).length, 3];
    case 'wardrobe2':
      return [week.filter((e) => e.mode === 'wardrobe').length, 2];
    case 'unworn3': {
      const wornBefore = new Set<string>();
      for (const e of before) if (e.worn != null) for (const it of chosen(e)?.items ?? []) if (it.wardrobe_id) wornBefore.add(it.wardrobe_id);
      const now = new Set<string>();
      for (const e of week) if (e.worn != null) for (const it of chosen(e)?.items ?? []) if (it.wardrobe_id && !wornBefore.has(it.wardrobe_id)) now.add(it.wardrobe_id);
      const owned = new Set(wardrobe.map((w) => w.id));
      return [[...now].filter((id) => owned.has(id)).length, 3];
    }
  }
}

/** This week's three challenges. The same three all week (picked from the week's date), different each week. */
export function weeklyChallenges(entries: Entry[], wardrobe: WardrobeItem[], tier: Tier, now = new Date()) {
  const start = weekStart(0, now);
  const week = entries.filter((e) => hasFeeling(e) && e.createdAt >= start);
  const before = entries.filter((e) => hasFeeling(e) && e.createdAt < start);
  const plusReady = tier === 'plus' && wardrobe.length >= 4;
  const pool = POOL.filter((k) => plusReady || !PLUS_ONLY.includes(k));
  // a simple shuffle seeded by the week number, so everyone's list is stable for the whole week
  let seed = Math.floor(start / (7 * 86400000));
  const order = [...pool].sort((a, b) => {
    seed = (seed * 9301 + 49297) % 233280;
    return a.length - b.length + (seed / 233280 - 0.5) * 20;
  });
  // with a wardrobe, always one wardrobe challenge in the mix
  const picks = order.slice(0, 3);
  if (plusReady && !picks.some((k) => PLUS_ONLY.includes(k))) picks[2] = order.find((k) => PLUS_ONLY.includes(k))!;
  const list: Challenge[] = picks.map((key) => {
    const [n, goal] = progress(key, week, before, wardrobe);
    return { key, n: Math.min(n, goal), goal, done: n >= goal };
  });
  const id = new Date(start).toISOString().slice(0, 10);
  return { start, id, list };
}
