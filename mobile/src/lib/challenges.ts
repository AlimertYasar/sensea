// Weekly challenges: three small goals a week (one easy, one that shows a feature, one about style), worked out from what
// is already in the journal. Pure (no React Native imports) so it can be tested with `node --test`.
//
// The list is chosen once, at the start of the week, and kept in the profile: a changed wardrobe or plan doesn't change it,
// and every device of the account shows the same three. A feeling is never a goal.
import { hasFeeling, isSaved } from './journal.ts';
import { addDays, dateKey, weekStart } from './planner.ts';
import { FAMILIES, familyOf, type Family } from './prefs.ts';
import type { Entry, Tier, WardrobeItem } from './types';

export type ChallengeKey =
  | 'days2' | 'worn2' | 'feedback3'
  | 'askFriend' | 'discoverSave' | 'planAhead' | 'evening3' | 'wardrobe2' | 'tryon'
  | 'newColour' | 'occasions2' | 'season' | 'unworn2';

export type Group = 'easy' | 'explore' | 'style';
export const GROUPS: Record<Group, ChallengeKey[]> = {
  easy: ['days2', 'worn2', 'feedback3'],
  explore: ['askFriend', 'discoverSave', 'planAhead', 'evening3', 'wardrobe2', 'tryon'],
  style: ['newColour', 'occasions2', 'season', 'unworn2'],
};
const ORDER: Group[] = ['easy', 'explore', 'style'];
const PLUS_ONLY: ChallengeKey[] = ['wardrobe2', 'tryon', 'unworn2'];
const GOAL: Record<ChallengeKey, number> = {
  days2: 2, worn2: 2, feedback3: 3,
  askFriend: 1, discoverSave: 1, planAhead: 1, evening3: 3, wardrobe2: 2, tryon: 1,
  newColour: 1, occasions2: 2, season: 1, unworn2: 2,
};
/** Fewer pieces than this don't make an outfit from the wardrobe. */
const WARDROBE_MIN = 4;

export interface Challenge {
  key: ChallengeKey;
  n: number;
  goal: number;
  done: boolean;
}

/** The list of one week, as kept in the profile (synced). */
export interface WeekList {
  week: string; // its Monday, YYYY-MM-DD in local time
  at: number; // when it was chosen
  keys: ChallengeKey[];
  prev: ChallengeKey[]; // the list before it: not asked again right away
  v?: number; // goes up when a goal was replaced after Premium Plus ended
}

/** Last time something was done that leaves no lasting trace in the journal (passed plans are deleted, a try-on may not be saved). */
export type DidAt = Partial<Record<'plan' | 'tryon', number>>;

/** The part of the profile this is about. */
export interface ChallengeState {
  badges: string[];
  challenge: WeekList | null;
  didAt: DidAt;
}

export interface World {
  entries: Entry[];
  wardrobe: Pick<WardrobeItem, 'id'>[];
  plans: unknown[];
  tier: Tier;
  eveningOn: boolean;
  avoidColors: string[];
  tryonsLeft: number | null; // null: not known
  discover: boolean; // false: Discover is closed
  now: Date;
}

// ---------------------------------------------------------------- the week
export const weekId = (now: Date) => dateKey(new Date(weekStart(0, now)));

const localDate = (id: string) => {
  const [y, m, d] = id.split('-').map(Number);
  return new Date(y, m - 1, d);
};

/** Last day of the week. */
export const weekEnd = (id: string) => addDays(localDate(id), 6);

// ---------------------------------------------------------------- badges: "<week>:<challenge>", and "<week>:all" once three were celebrated
const ALL = 'all';
/** Goals of the earlier list that ask for the same thing. */
const SAME: Record<string, string> = { days3: 'days2', worn3: 'worn2', unworn3: 'unworn2' };

/** Older versions wrote the UTC date of Monday 00:00, which is the Sunday before in Türkiye: both mean the same week. */
function readBadge(b: string): { week: string; key: string } {
  const [id, key = ''] = b.split(':');
  const week = localDate(id).getDay() === 0 ? dateKey(addDays(localDate(id), 1)) : id;
  return { week, key: SAME[key] ?? key };
}

const badgeSet = (badges: string[]) =>
  new Set(badges.map((b) => {
    const { week, key } = readBadge(b);
    return `${week}:${key}`;
  }));

/** Badges in total, and weeks with all three. */
export function badgeStats(badges: string[]) {
  const all = badgeSet(badges);
  const weeks = new Map<string, number>();
  let total = 0;
  for (const b of all) {
    const [week, key] = b.split(':');
    if (key !== ALL) total++;
    weeks.set(week, (weeks.get(week) ?? 0) + (key === ALL ? 3 : 1));
  }
  return { total, weeks: [...weeks.values()].filter((n) => n >= 3).length };
}

export const isCheered = (badges: string[], week: string) => badges.includes(`${week}:${ALL}`);
export const cheerBadge = (week: string) => `${week}:${ALL}`;

// ---------------------------------------------------------------- progress
const isLooked = (e: Entry, i: number) => e.worn === i || isSaved(e, i);
/** When it was marked; entries from before that was kept count on the day they were made. */
const wornAt = (e: Entry) => e.wornAt ?? e.createdAt;
const fedAt = (e: Entry, i: number) => e.fedAt?.[i] ?? e.createdAt;

/** Colour families of the outfits they wore or liked, as far as `when` lets them count. */
function families(entries: Entry[], when: (at: number) => boolean): Set<Family> {
  const out = new Set<Family>();
  for (const e of entries)
    e.rec.outfits.forEach((o, i) => {
      if (!isLooked(e, i)) return;
      const at = Math.min(e.worn === i ? wornAt(e) : Infinity, isSaved(e, i) ? fedAt(e, i) : Infinity);
      if (when(at)) for (const it of o.items) if (it.slot !== 'accessory') out.add(familyOf(it.color_hex));
    });
  return out;
}

function wornPieces(entries: Entry[], when: (at: number) => boolean): Set<string> {
  const out = new Set<string>();
  for (const e of entries)
    if (e.worn != null && when(wornAt(e))) for (const it of e.rec.outfits[e.worn]?.items ?? []) if (it.wardrobe_id) out.add(it.wardrobe_id);
  return out;
}

const days = (list: Entry[]) => new Set(list.map((e) => dateKey(new Date(e.createdAt))));

function progress(key: ChallengeKey, all: Entry[], wardrobe: World['wardrobe'], didAt: DidAt, start: number): number {
  const own = all.filter(hasFeeling);
  const week = own.filter((e) => e.createdAt >= start);
  const since = (at: number) => at >= start;
  const before = (at: number) => at < start;
  switch (key) {
    case 'days2':
      return days(week).size;
    case 'worn2':
      return own.filter((e) => e.worn != null && since(wornAt(e))).length;
    case 'feedback3':
      return own.reduce((n, e) => n + Object.keys(e.feedback ?? {}).filter((i) => since(fedAt(e, Number(i)))).length, 0);
    case 'askFriend':
      return all.filter((e) => (e.sharedAt ? since(e.sharedAt) : since(e.createdAt) && Object.keys(e.shares ?? {}).length > 0)).length;
    case 'discoverSave':
      return all.filter((e) => e.discover && isSaved(e, 0) && since(fedAt(e, 0))).length;
    case 'planAhead':
      return since(didAt.plan ?? 0) ? 1 : 0;
    case 'evening3':
      return days(week.filter((e) => e.asked)).size;
    case 'wardrobe2':
      return week.filter((e) => e.mode === 'wardrobe').length;
    case 'tryon':
      return since(didAt.tryon ?? 0) || all.some((e) => e.tryon && since(e.createdAt)) ? 1 : 0;
    case 'newColour': {
      const old = families(own, before);
      return [...families(own, since)].filter((f) => !old.has(f)).length;
    }
    case 'occasions2':
      return new Set(week.map((e) => e.occasion)).size;
    case 'season':
      return week.filter((e) => e.seasonPicked).length;
    case 'unworn2': {
      const old = wornPieces(own, before);
      const owned = new Set(wardrobe.map((w) => w.id));
      return [...wornPieces(own, since)].filter((id) => !old.has(id) && owned.has(id)).length;
    }
  }
}

/** The week's goals with how far each has come. One that earned its badge stays done, also when its outfit is deleted. */
export function challengesOf(list: WeekList, badges: string[], entries: Entry[], wardrobe: World['wardrobe'], didAt: DidAt): Challenge[] {
  const have = badgeSet(badges);
  const start = localDate(list.week).getTime();
  return list.keys.map((key) => {
    const goal = GOAL[key];
    const n = have.has(`${list.week}:${key}`) ? goal : Math.min(goal, progress(key, entries, wardrobe, didAt, start));
    return { key, n, goal, done: n >= goal };
  });
}

/** Badges for goals that are done and have none yet this week, also not one of the earlier list for the same thing. */
export function freshBadges(list: WeekList, done: Challenge[], badges: string[]): string[] {
  const have = badgeSet(badges);
  return done.filter((c) => c.done).map((c) => `${list.week}:${c.key}`).filter((b) => !have.has(b));
}

// ---------------------------------------------------------------- choosing
/** Can it still be done this week, by this person? */
function possible(key: ChallengeKey, w: World): boolean {
  if (PLUS_ONLY.includes(key) && w.tier !== 'plus') return false;
  const own = w.entries.filter(hasFeeling);
  const daysLeft = 7 - ((w.now.getDay() + 6) % 7); // today included
  const today = dateKey(w.now);
  const enoughDays = (done: Set<string>) => done.size + daysLeft - (done.has(today) ? 1 : 0) >= GOAL[key];
  const week = own.filter((e) => e.createdAt >= weekStart(0, w.now));
  switch (key) {
    case 'days2':
      return enoughDays(days(week));
    case 'evening3':
      return w.eveningOn && enoughDays(days(week.filter((e) => e.asked)));
    case 'discoverSave':
      return w.discover;
    case 'wardrobe2':
      return w.wardrobe.length >= WARDROBE_MIN;
    case 'tryon':
      return w.wardrobe.length > 0 && (w.tryonsLeft ?? 0) > 0;
    case 'newColour': {
      const tried = families(own, () => true);
      return FAMILIES.some((f) => !tried.has(f) && !w.avoidColors.includes(f));
    }
    case 'unworn2': {
      const worn = wornPieces(own, () => true);
      return w.wardrobe.length >= WARDROBE_MIN && w.wardrobe.filter((p) => !worn.has(p.id)).length >= GOAL.unworn2;
    }
    default:
      return true;
  }
}

/** Was the feature behind this goal ever used? */
function everUsed(key: ChallengeKey, w: World, s: ChallengeState): boolean {
  if (s.badges.some((b) => readBadge(b).key === key)) return true;
  switch (key) {
    case 'askFriend':
      return w.entries.some((e) => !!e.sharedAt || Object.keys(e.shares ?? {}).length > 0);
    case 'discoverSave':
      return w.entries.some((e) => e.discover && isSaved(e, 0));
    case 'planAhead':
      return !!s.didAt.plan || w.plans.length > 0;
    case 'evening3':
      return w.entries.some((e) => e.asked);
    case 'wardrobe2':
      return w.entries.some((e) => e.mode === 'wardrobe');
    case 'tryon':
      return !!s.didAt.tryon || w.entries.some((e) => e.tryon);
    default:
      return true;
  }
}

/** A number that looks random but is the same on every device (FNV-1a). */
function hash(s: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 0x01000193) >>> 0;
  // without this, texts that differ only at the end come out in nearly the same order
  h = Math.imul(h ^ (h >>> 15), 0x85ebca6b) >>> 0;
  return (h ^ (h >>> 13)) >>> 0;
}

function pick(group: Group, week: string, skip: ChallengeKey[], w: World, s: ChallengeState): ChallengeKey | undefined {
  const can = GROUPS[group].filter((k) => possible(k, w));
  const other = can.filter((k) => !skip.includes(k));
  const pool = other.length ? other : can;
  const unused = group === 'explore' ? pool.filter((k) => !everUsed(k, w, s)) : [];
  return (unused.length ? unused : pool)
    .map((k) => [k, hash(`${week}:${k}`)] as const)
    .sort((a, b) => a[1] - b[1])[0]?.[0];
}

/** Is a new list due? One from a week ahead (made on a device further east) is kept. */
export const isDue = (list: WeekList | null | undefined, now: Date) => !list || list.week < weekId(now);

export function chooseWeek(w: World, s: ChallengeState): WeekList {
  const week = weekId(w.now);
  const prev = s.challenge?.keys ?? [];
  return { week, at: w.now.getTime(), keys: ORDER.map((g) => pick(g, week, prev, w, s)!), prev };
}

/** Goals not begun that can't be reached any more: Plus ones when the plan ended, Discover's while it is closed. They are replaced. */
export function outOfReach(list: WeekList, now: Challenge[], left: { plus: boolean; discover: boolean }): ChallengeKey[] {
  return list.keys.filter((k) => ((!left.plus && PLUS_ONLY.includes(k)) || (!left.discover && k === 'discoverSave')) && now.find((c) => c.key === k)?.n === 0);
}

export function replaceGoals(list: WeekList, gone: ChallengeKey[], w: World, s: ChallengeState): WeekList {
  const keys = list.keys.map((k) => {
    if (!gone.includes(k)) return k;
    const group = ORDER.find((g) => GROUPS[g].includes(k))!;
    return pick(group, list.week, [...list.prev, k], w, s) ?? k;
  });
  return { ...list, keys, v: (list.v ?? 0) + 1 };
}

// ---------------------------------------------------------------- two devices
/** Which of two lists counts: the later week; then the one a goal was replaced in; then the one chosen first. */
function laterList(a: WeekList | null, b: WeekList | null): WeekList | null {
  if (!a || !b) return a ?? b;
  if (a.week !== b.week) return a.week > b.week ? a : b;
  if ((a.v ?? 0) !== (b.v ?? 0)) return (a.v ?? 0) > (b.v ?? 0) ? a : b;
  if (a.at !== b.at) return a.at < b.at ? a : b;
  return a.keys.join() <= b.keys.join() ? a : b;
}

type Loose = { badges?: string[] | null; challenge?: WeekList | null; didAt?: DidAt | null };

/** Both devices' challenges together: the profile is written whole, and the last writer must not take the other's badges away. */
export function mergeChallenges(mine: Loose, theirs: Loose): ChallengeState {
  const didAt: DidAt = { ...theirs.didAt };
  for (const [k, at] of Object.entries(mine.didAt ?? {}) as [keyof DidAt, number][]) didAt[k] = Math.max(at, didAt[k] ?? 0);
  return {
    badges: [...new Set([...(theirs.badges ?? []), ...(mine.badges ?? [])])],
    challenge: laterList(mine.challenge ?? null, theirs.challenge ?? null),
    didAt,
  };
}

/** Does `s` hold something `theirs` doesn't? Then it has to be sent. */
export function addsTo(s: ChallengeState, theirs: Loose): boolean {
  const c = theirs.challenge;
  return (
    s.badges.length > new Set(theirs.badges ?? []).size ||
    `${s.challenge?.week}|${s.challenge?.at}|${s.challenge?.keys}` !== `${c?.week}|${c?.at}|${c?.keys}` ||
    (s.didAt.plan ?? 0) > (theirs.didAt?.plan ?? 0) ||
    (s.didAt.tryon ?? 0) > (theirs.didAt?.tryon ?? 0)
  );
}

// ---------------------------------------------------------------- where each is done
/** The outfit to open: the newest one still without the mark (of the last few), else the newest. */
function outfitFor(entries: Entry[], open: (e: Entry) => boolean): string {
  const last = entries.filter(hasFeeling).sort((a, b) => b.createdAt - a.createdAt).slice(0, 5);
  const e = last.find(open) ?? last[0];
  return e ? `/result/${e.id}` : '/?focus=1';
}

export function placeOf(key: ChallengeKey, entries: Entry[], now: Date): string {
  switch (key) {
    case 'days2':
    case 'newColour':
      return '/?focus=1';
    case 'worn2':
      return outfitFor(entries, (e) => e.worn == null);
    case 'feedback3':
      return outfitFor(entries, (e) => !Object.keys(e.feedback ?? {}).length);
    case 'askFriend':
      return outfitFor(entries, () => true);
    case 'discoverSave':
      return '/discover';
    case 'planAhead':
      return '/?plan=1';
    case 'evening3':
      return entries.some((e) => hasFeeling(e) && dateKey(new Date(e.createdAt)) === dateKey(now)) ? '/?ask=1' : '/?focus=1';
    case 'wardrobe2':
      return '/?look=wardrobe';
    case 'tryon':
      return `/wardrobe?tab=try&at=${now.getTime()}`;
    case 'occasions2':
      return '/?pick=occasion';
    case 'season':
      return '/?pick=season';
    case 'unworn2':
      return `/wardrobe?tab=pieces&at=${now.getTime()}`;
  }
}
