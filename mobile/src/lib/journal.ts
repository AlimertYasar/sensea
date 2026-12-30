// Journal calendar and "Saved" list: pure logic (no React Native imports) so it can be tested with `node --test`.
import type { ClosetGap, EmotionKey, Entry, Occasion, OutfitItem, OutfitMode, Recommendation, Slot, WardrobeItem } from './types';

/** Local calendar day of a timestamp, e.g. "2026-11-9" (month is 0-based, only used as a map key). */
export const dayKey = (ts: number) => {
  const d = new Date(ts);
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
};

type Kind = Pick<Entry, 'tryon' | 'discover'> & { rec?: { plain?: boolean } };

/** An outfit Sensea made for them, with or without a feeling. */
export const isMade = (e: Kind) => !e.tryon && !e.discover;
/** Does this entry record the user's own feeling? Not a try-on, an outfit from Discover, nor one made from the wardrobe without a word. */
export const hasFeeling = (e: Kind) => isMade(e) && !e.rec?.plain;
export const feelingEntries = <E extends Kind>(entries: E[]): E[] => entries.filter(hasFeeling);

/** What the calendar shows: every feeling, and the Discover outfits they said they'd wear that day. */
const inJournal = (e: Entry) => hasFeeling(e) || e.discover?.kind === 'wear';

/** Journal entries grouped by local day, each day newest first (input order is kept: the store is newest first). */
export function groupByDay(entries: Entry[]): Map<string, Entry[]> {
  const m = new Map<string, Entry[]>();
  for (const e of entries.filter(inJournal).sort((a, b) => b.createdAt - a.createdAt)) {
    const k = dayKey(e.createdAt);
    const list = m.get(k);
    if (list) list.push(e);
    else m.set(k, [e]);
  }
  return m;
}

/** The day's colour: the feeling that led most of that day's readings (ties: the larger summed share, then the newest). */
export function dayDominant(all: Entry[]): EmotionKey | null {
  const list = feelingEntries(all);
  if (!list.length) return null;
  const count = new Map<EmotionKey, number>();
  const share = new Map<EmotionKey, number>();
  for (const e of list) {
    count.set(e.rec.dominant, (count.get(e.rec.dominant) ?? 0) + 1);
    const s = e.rec.emotions.find((x) => x.key === e.rec.dominant)?.score ?? 0;
    share.set(e.rec.dominant, (share.get(e.rec.dominant) ?? 0) + s);
  }
  const order = [...new Set(list.map((e) => e.rec.dominant))]; // newest first
  return order.sort((a, b) => count.get(b)! - count.get(a)! || share.get(b)! - share.get(a)!)[0];
}

export interface DayCell {
  day: number;
  ts: number;
  key: string;
  entries: Entry[];
  dominant: EmotionKey | null;
  today: boolean;
  future: boolean;
}

/** Monday-first month grid (rows of 7, null = padding) for `offset` months from `now`. */
export function monthGrid(byDay: Map<string, Entry[]>, offset: number, now = new Date()) {
  const first = new Date(now.getFullYear(), now.getMonth() + offset, 1);
  const daysIn = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
  const lead = (first.getDay() + 6) % 7;
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const cells: (DayCell | null)[] = Array.from({ length: lead }, () => null);
  for (let d = 1; d <= daysIn; d++) {
    const ts = new Date(first.getFullYear(), first.getMonth(), d).getTime();
    const key = dayKey(ts);
    const list = byDay.get(key) ?? [];
    cells.push({ day: d, ts, key, entries: list, dominant: dayDominant(list), today: ts === today, future: ts > today });
  }
  while (cells.length % 7) cells.push(null);
  const rows: (DayCell | null)[][] = [];
  for (let i = 0; i < cells.length; i += 7) rows.push(cells.slice(i, i + 7));
  return { start: first.getTime(), rows };
}

// ---------------------------------------------------------------- the heart: saved + liked
// One heart per outfit. Filled = the outfit is in "Saved" AND counts as a like for future suggestions.
// It is stored as feedback[idx] = 'like'; `favorite` is kept as "the first saved outfit" for older code and
// older app versions. "Don't suggest this" is feedback[idx] = 'dislike' and takes the heart away.

type Fb = Record<number, 'like' | 'dislike'>;

/** Is outfit `idx` of this entry in "Saved" (heart filled)? */
export const isSaved = (e: Pick<Entry, 'feedback'>, idx: number) => e.feedback?.[idx] === 'like';

const firstLiked = (fb: Fb): number | null => {
  const liked = Object.keys(fb)
    .map(Number)
    .filter((i) => fb[i] === 'like')
    .sort((a, b) => a - b);
  return liked.length ? liked[0] : null;
};

/** Sets outfit `idx`'s signal (null clears it) and keeps `favorite` in step. */
export function withFeedback<E extends Pick<Entry, 'feedback' | 'favorite'>>(e: E, idx: number, v: 'like' | 'dislike' | null): E {
  const fb: Fb = { ...(e.feedback ?? {}) };
  if (v) fb[idx] = v;
  else delete fb[idx];
  return { ...e, feedback: fb, favorite: firstLiked(fb) };
}

/** Heart pressed: saved + liked, or both taken back. */
export const toggleHeart = <E extends Pick<Entry, 'feedback' | 'favorite'>>(e: E, idx: number): E =>
  withFeedback(e, idx, isSaved(e, idx) ? null : 'like');

/**
 * Moves an entry from the old model (a separate `favorite` index and like/dislike feedback) to the heart:
 * an old favourite becomes saved + liked (it wins over a dislike of the same outfit, so nothing saved is lost),
 * an old like is also saved, dislikes stay. Safe to run more than once.
 */
export function normalizeEntry<E extends Pick<Entry, 'feedback' | 'favorite'>>(e: E): E {
  const fb: Fb = { ...(e.feedback ?? {}) };
  if (e.favorite != null && e.favorite >= 0) fb[e.favorite] = 'like';
  const favorite = firstLiked(fb);
  const same = favorite === e.favorite && JSON.stringify(fb) === JSON.stringify(e.feedback ?? {});
  return same ? e : { ...e, feedback: fb, favorite };
}

/** Every saved outfit, newest first: one card per (entry, outfit). */
export function savedOutfits(entries: Entry[]): { entry: Entry; index: number }[] {
  const out: { entry: Entry; index: number }[] = [];
  for (const e of [...entries].sort((a, b) => b.createdAt - a.createdAt))
    e.rec.outfits.forEach((_, i) => {
      if (isSaved(e, i)) out.push({ entry: e, index: i });
    });
  return out;
}

// ---------------------------------------------------------------- "My outfits": every outfit, filters, search
export interface OutfitRef {
  entry: Entry;
  index: number;
}

/** Every outfit of every journal entry (guest trial outfits too), newest first: one card per (entry, outfit). */
export function allOutfits(entries: Entry[]): OutfitRef[] {
  const out: OutfitRef[] = [];
  for (const e of [...entries].sort((a, b) => b.createdAt - a.createdAt)) e.rec.outfits.forEach((_, i) => out.push({ entry: e, index: i }));
  return out;
}

/** The screen that shows an outfit: the result, the try-on, or the Discover page it was copied from. */
export const outfitHref = (r: OutfitRef) =>
  r.entry.discover
    ? ({ pathname: '/discover/[id]', params: { id: r.entry.discover.id, e: r.entry.id } } as const)
    : r.entry.tryon
    ? ({ pathname: '/wardrobe/try', params: { id: r.entry.id } } as const)
    : ({ pathname: '/result/[id]', params: { id: r.entry.id, o: String(r.index) } } as const);

/** Is this piece one of the user's own clothes? (`source` is new; older outfits only carry `wardrobe_id`.) */
export const isOwnPiece = (it: Pick<OutfitItem, 'source' | 'wardrobe_id'>) =>
  it.source ? it.source === 'wardrobe' : !!it.wardrobe_id;

export const hasPhoto = (r: OutfitRef) => !!r.entry.renders?.[r.index];
export const fromWardrobe = (r: OutfitRef) => !!r.entry.rec.outfits[r.index]?.items.some(isOwnPiece);

export interface OutfitFilter {
  emotions: EmotionKey[];
  occasions: Occasion[];
  photo: boolean;
  wardrobe: boolean;
}

export const NO_FILTER: OutfitFilter = { emotions: [], occasions: [], photo: false, wardrobe: false };

export const filterActive = (f: OutfitFilter) => f.emotions.length > 0 || f.occasions.length > 0 || f.photo || f.wardrobe;

/** Several chips may be on: any of the chosen feelings AND any of the chosen occasions AND each on/off chip. */
export function filterOutfits(list: OutfitRef[], f: OutfitFilter): OutfitRef[] {
  return list.filter(
    (r) =>
      (!f.emotions.length || (hasFeeling(r.entry) && f.emotions.includes(r.entry.rec.dominant))) &&
      (!f.occasions.length || (!r.entry.tryon && f.occasions.includes(r.entry.occasion))) &&
      (!f.photo || hasPhoto(r)) &&
      (!f.wardrobe || fromWardrobe(r)),
  );
}

/** Lower case without accents, Turkish-aware: "Şık İpek ÇANTA" -> "sik ipek canta", "ı" and "i" both -> "i". */
export function fold(s: string): string {
  return s
    .replace(/İ/g, 'i')
    .replace(/I/g, 'ı')
    .toLowerCase()
    .replace(/[çğıöşü]/g, (c) => ({ ç: 'c', ğ: 'g', ı: 'i', ö: 'o', ş: 's', ü: 'u' })[c] ?? c)
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '');
}

/** Search in the outfit's name and its pieces' names and colour names. Every word of the query must match. */
export function searchOutfits(list: OutfitRef[], query: string): OutfitRef[] {
  const words = fold(query).split(/\s+/).filter(Boolean);
  if (!words.length) return list;
  return list.filter((r) => {
    const o = r.entry.rec.outfits[r.index];
    if (!o) return false;
    const hay = fold([o.title, ...o.items.flatMap((it) => [it.name, it.color_name])].join(' '));
    return words.every((w) => hay.includes(w));
  });
}

/** Feelings and occasions that appear in the list (only these get a chip), most common first. */
export function facets(list: OutfitRef[]): { emotions: EmotionKey[]; occasions: Occasion[]; photo: boolean; wardrobe: boolean } {
  const count = <K extends string>(keys: K[]) => {
    const m = new Map<K, number>();
    keys.forEach((k) => m.set(k, (m.get(k) ?? 0) + 1));
    return [...m.entries()].sort((a, b) => b[1] - a[1]).map(([k]) => k);
  };
  const felt = list.filter((r) => hasFeeling(r.entry));
  return {
    emotions: count(felt.map((r) => r.entry.rec.dominant)),
    occasions: count(list.filter((r) => !r.entry.tryon).map((r) => r.entry.occasion)),
    photo: list.some(hasPhoto),
    wardrobe: list.some(fromWardrobe),
  };
}

export type GridRow =
  | { kind: 'month'; key: string; ts: number }
  | { kind: 'cards'; key: string; cards: OutfitRef[] };

/** Month headers ("December 2026") and rows of `cols` cards, for a FlatList. The list is already newest first. */
export function monthRows(list: OutfitRef[], cols = 2): GridRow[] {
  const rows: GridRow[] = [];
  let month = '';
  let row: OutfitRef[] = [];
  const flush = () => {
    if (row.length) rows.push({ kind: 'cards', key: row.map((r) => `${r.entry.id}:${r.index}`).join('|'), cards: row });
    row = [];
  };
  for (const r of list) {
    const d = new Date(r.entry.createdAt);
    const key = `${d.getFullYear()}-${d.getMonth()}`;
    if (key !== month) {
      flush();
      month = key;
      rows.push({ kind: 'month', key: `m:${key}`, ts: new Date(d.getFullYear(), d.getMonth(), 1).getTime() });
    }
    row.push(r);
    if (row.length === cols) flush();
  }
  flush();
  return rows;
}

// ---------------------------------------------------------------- wardrobe gaps on the result screen
const GAP_SLOTS: Slot[] = ['top', 'bottom', 'one_piece', 'shoes', 'outer'];

/**
 * "You have no T-shirts · Add": a suggested piece filled a place because the wardrobe has nothing of that kind
 * (no piece in that slot at all). 'empty' when the wardrobe is empty; null when nothing is missing.
 */
export function wardrobeGap(
  items: Pick<OutfitItem, 'slot' | 'source' | 'wardrobe_id'>[],
  wardrobe: Pick<WardrobeItem, 'slot'>[],
): Slot | 'empty' | null {
  if (!wardrobe.length) return 'empty';
  const owned = new Set(wardrobe.map((w) => w.slot));
  const gap = items.find((it) => !isOwnPiece(it) && GAP_SLOTS.includes(it.slot) && !owned.has(it.slot));
  return gap ? gap.slot : null;
}

/** The notes under an outfit of own pieces only: what it goes without, unless a piece for it was added since. */
export function closetGaps(rec: Pick<Recommendation, 'gaps'>, items: Pick<OutfitItem, 'slot'>[], wardrobe: Pick<WardrobeItem, 'slot'>[]): ClosetGap[] {
  return (rec.gaps ?? []).filter(
    (g) => !items.some((i) => i.slot === g.slot) && !(g.why === 'none' && wardrobe.some((w) => w.slot === g.slot)),
  );
}

/** What the wardrobe still needs before a whole outfit can come from it. Empty = head to toe is there. */
export function missingSlots(wardrobe: Pick<WardrobeItem, 'slot'>[]): Slot[] {
  const has = (slot: Slot) => wardrobe.some((w) => w.slot === slot);
  const body: Slot[] = has('one_piece') ? [] : ['top', 'bottom'];
  return [...body, 'shoes' as const].filter((slot) => !has(slot));
}

// ---------------------------------------------------------------- what the result screen shows for one outfit
/**
 * photo: the model photo; waiting: it is being made; pieces: the board;
 * offer: the board plus "create realistic image", for an outfit of a realistic/wardrobe entry that has no photo
 * (only the first outfit is photographed by itself, and photos stay on the device that made them).
 */
export type PlateView = 'photo' | 'waiting' | 'pieces' | 'offer';

export function plateView(o: { mode?: OutfitMode; photo: boolean; rendering: boolean; showPieces: boolean }): PlateView {
  if (!o.mode || o.mode === 'drawing') return 'pieces';
  if (!o.photo && !o.rendering) return 'offer';
  if (o.showPieces) return 'pieces';
  return o.rendering ? 'waiting' : 'photo';
}

/** Outfits kept on one device; the account keeps them all. */
export const MAX_ENTRIES = 300;

/**
 * The newest outfits that fit on the device. Over the limit the oldest without a heart make room first; `must` are
 * kept whatever their age (changes the account has not received yet). `dropped` ones are still in the account.
 */
export function fitEntries(entries: Entry[], max = MAX_ENTRIES, must: (e: Entry) => boolean = () => false): { kept: Entry[]; dropped: Entry[] } {
  if (entries.length <= max) return { kept: entries, dropped: [] };
  const rank = (e: Entry) => (must(e) ? 2 : e.rec.outfits.some((_, i) => isSaved(e, i)) ? 1 : 0);
  const byWorth = [...entries].sort((a, b) => rank(b) - rank(a) || b.createdAt - a.createdAt);
  const keep = new Set([...byWorth.slice(0, max), ...byWorth.slice(max).filter(must)]);
  return { kept: entries.filter((e) => keep.has(e)), dropped: entries.filter((e) => !keep.has(e)) };
}
