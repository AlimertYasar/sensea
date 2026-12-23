// Keşfet (Discover): pure logic (no React Native imports), so it can be tested with `node --test`.
// What may be shared, what is sent, the feed's pages and filters, and the copies kept in the user's own outfits.
import { hasFeeling, isOwnPiece, isSaved, withFeedback } from './journal.ts'; // with its ending: `node --test` needs it
import type { EmotionKey, Entry, Fit, Locale, Occasion, Outfit, OutfitItem, Slot, Style, Weather } from './types';

export interface SharedItem {
  slot: Slot;
  type: string;
  name: string; // empty for a piece of the sharer's own wardrobe: the garment's kind is shown instead
  color_hex: string;
  color_name: string;
  own: boolean;
  image?: string | null;
}

export type Season = 'winter' | 'spring' | 'summer' | 'autumn';

export interface Share {
  id: string;
  created: number; // seconds
  title: string;
  author: string | null; // null = anonymous
  mine: boolean;
  emotions: { key: EmotionKey; score: number }[]; // strongest first
  styles: Style[];
  occasion: Occasion;
  fit: Fit;
  locale: Locale;
  weather: Weather | null;
  season: Season;
  image: string | null;
  thumb: string | null;
  items: SharedItem[];
  likes: number;
  saves: number;
  wears: number;
  liked: boolean;
  saved: boolean;
  wearing: boolean;
}

export type ShareStatus = 'live' | 'pending' | 'removed';
export type Mark = 'like' | 'save' | 'wear';
export type Counts = Pick<Share, 'likes' | 'saves' | 'wears'>;

// ---------------------------------------------------------------- what may be shared
const own = (i: OutfitItem) => isOwnPiece(i) || !!i.wardrobe_id;

/**
 * May this outfit be shared at all? Try-ons are drawn from the user's own photos, and a copy that came from Discover
 * is someone else's: neither gets the button (the server refuses try-ons as well).
 */
export const canShare = (e: Pick<Entry, 'tryon' | 'discover'>) => !e.tryon && !e.discover;

/** The model photo may go only when no piece is the user's own: with own pieces it was drawn from their photos. */
export const sharedPhoto = (e: Entry, index: number): string | null =>
  canShare(e) && !e.rec.outfits[index]?.items.some(own) ? (e.renders?.[index] ?? null) : null;

export interface ShareDraft {
  kind: 'outfit';
  named: boolean;
  title: string;
  items: SharedItem[];
  emotions: { key: EmotionKey; score: number }[];
  styles: Style[];
  occasion: Occasion;
  weather?: Weather;
  fit: Fit;
  locale: Locale;
  image?: string;
}

/**
 * Exactly what leaves the phone. Built field by field, never by copying the entry: what the user wrote, the
 * "why this outfit" text and anything about their location have no way in. `image`s are local files here;
 * `lib/publish.ts` turns them into small uploads. A wardrobe piece carries its cleaned picture, never the original.
 */
export function shareDraft(
  e: Entry,
  index: number,
  o: { fit: Fit; styles: Style[]; locale: Locale; named: boolean; cutouts: Record<string, string> },
): ShareDraft | null {
  const outfit = e.rec.outfits[index];
  if (!canShare(e) || !outfit) return null;
  const photo = sharedPhoto(e, index);
  const shots = e.pieces?.[index];
  return {
    kind: 'outfit',
    named: o.named,
    title: outfit.title.trim().slice(0, 60),
    items: outfit.items.slice(0, 8).map((i, n) => {
      const mine = own(i);
      const image = mine ? o.cutouts[i.wardrobe_id ?? ''] : photo ? shots?.[n] : null;
      return {
        slot: i.slot,
        type: i.type,
        name: mine ? '' : i.name.slice(0, 60),
        color_hex: i.color_hex,
        color_name: (i.color_name ?? '').slice(0, 30),
        own: mine,
        ...(image ? { image } : {}),
      };
    }),
    emotions: e.rec.emotions.filter((x) => x.score > 0).slice(0, 8).map((x) => ({ key: x.key, score: x.score })),
    // that day's own style; otherwise the saved blend, unless the lead style has changed since
    styles: (e.todayStyle ? [e.todayStyle] : e.style === o.styles[0] ? o.styles : [e.style]).slice(0, 3),
    occasion: e.occasion,
    ...(e.weather ? { weather: { temp_c: e.weather.temp_c, condition: e.weather.condition } } : {}),
    fit: o.fit,
    locale: o.locale,
    ...(photo ? { image: photo } : {}),
  };
}

/** The draft as it will look in the feed (the preview before sharing). */
export function previewOf(d: ShareDraft, author: string | null, now = Date.now()): Share {
  const lead = [...d.emotions].sort((a, b) => b.score - a.score);
  return {
    id: 'preview',
    created: Math.round(now / 1000),
    title: d.title,
    author: d.named ? author : null,
    mine: true,
    emotions: lead,
    styles: d.styles,
    occasion: d.occasion,
    fit: d.fit,
    locale: d.locale,
    weather: d.weather ?? null,
    season: 'winter', // not drawn on the card
    image: d.image ?? null,
    thumb: d.image ?? null,
    items: d.items,
    likes: 0,
    saves: 0,
    wears: 0,
    liked: false,
    saved: false,
    wearing: false,
  };
}

// ---------------------------------------------------------------- the feed
export interface FeedFilter {
  emotions: EmotionKey[];
  styles: Style[];
  occasions: Occasion[];
  weather: boolean;
  fit: Fit | null; // null = everyone
}

/** The default: the clothing section of the profile and nothing else. */
export const startFilter = (fit: Fit): FeedFilter => ({ emotions: [], styles: [], occasions: [], weather: false, fit: fit === 'unisex' ? null : fit });

export const toggled = <T>(list: T[], v: T): T[] => (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]);

/** The filter as the server takes it. The weather goes as degrees and sky only. */
export const feedQuery = (f: FeedFilter, weather: Weather | null, offset: number) => ({
  emotions: f.emotions,
  looks: f.styles,
  occasions: f.occasions,
  ...(f.fit ? { fit: f.fit } : {}),
  ...(f.weather && weather ? { weather: { temp_c: weather.temp_c, condition: weather.condition } } : {}),
  offset,
});

export type Drop = 'weather' | 'occasions' | 'styles' | 'emotions' | 'fit';

/** "Nothing here: try without the weather" pressed. */
export const relaxed = (f: FeedFilter, drop: Drop): FeedFilter => ({
  ...f,
  ...(drop === 'weather' ? { weather: false } : drop === 'fit' ? { fit: null } : { [drop]: [] }),
});

/** Adds a page to the list; the feed moves while it is read, so a share already there isn't added twice. */
export function addPage(ids: string[], page: { id: string }[]): string[] {
  const have = new Set(ids);
  return [...ids, ...page.map((s) => s.id).filter((id) => !have.has(id) && have.add(id))];
}

const FIELD = { like: ['liked', 'likes'], save: ['saved', 'saves'], wear: ['wearing', 'wears'] } as const;

/** A press shown at once, before the server answers. Pressing twice the same way changes nothing. */
export function marked(s: Share, kind: Mark, on: boolean): Share {
  const [flag, count] = FIELD[kind];
  if (s[flag] === on) return s;
  return { ...s, [flag]: on, [count]: Math.max(0, s[count] + (on ? 1 : -1)) };
}

export const isMarked = (s: Share, kind: Mark) => s[FIELD[kind][0]];

// ---------------------------------------------------------------- copies in the user's own outfits
/** A shared outfit in the app's own shape. Nothing in it points at anyone's wardrobe. */
export const outfitOf = (s: Pick<Share, 'title' | 'items'>, garment: Record<string, string>): Outfit => ({
  title: s.title,
  vibe: '',
  why: '',
  tip: '',
  items: s.items.map((i) => ({
    slot: i.slot,
    type: i.type,
    name: i.name || garment[i.type] || i.type,
    color_hex: i.color_hex,
    color_name: i.color_name,
    source: 'ai',
  })),
});

/** A copy for "My outfits" (heart on) or for today's journal. It carries no feeling of the user's: see `hasFeeling`. */
export function copyOf(s: Share, kind: 'saved' | 'wear', garment: Record<string, string>, id: string, now: number): Entry {
  const mood = s.emotions[0]?.key ?? 'calm';
  const e: Entry = {
    id,
    createdAt: now,
    text: '',
    occasion: s.occasion,
    style: s.styles[0] ?? 'casual',
    ...(s.weather ? { weather: s.weather } : {}),
    favorite: null,
    discover: { id: s.id, kind, mood },
    rec: {
      id,
      source: 'ai',
      dominant: mood,
      intensity: 0,
      emotions: [],
      mood_summary: '',
      palette: [],
      outfits: [outfitOf(s, garment)],
      wellbeing_concern: false,
    },
  };
  return kind === 'saved' ? withFeedback(e, 0, 'like') : e;
}

const sameDay = (a: number, b: number) => new Date(a).toDateString() === new Date(b).toDateString();

export const savedCopy = (entries: Entry[], shareId: string) =>
  entries.find((e) => e.discover?.id === shareId && e.discover.kind !== 'remix' && isSaved(e, 0));
export const wornToday = (entries: Entry[], shareId: string, now = Date.now()) =>
  entries.find((e) => e.discover?.id === shareId && e.discover.kind === 'wear' && sameDay(e.createdAt, now));

/** The changes a press on "save" or "I'll wear this" makes to the user's entries. */
export interface CopyChange {
  add?: Entry;
  patch?: Entry;
  remove?: string;
}

/** One card per shared outfit: saving something already in the journal just fills that entry's heart. */
export function saveChange(entries: Entry[], s: Share, on: boolean, garment: Record<string, string>, id: string, now = Date.now()): CopyChange {
  const copy = savedCopy(entries, s.id);
  if (!on) return !copy ? {} : copy.discover!.kind === 'saved' ? { remove: copy.id } : { patch: withFeedback(copy, 0, null) };
  if (copy) return {};
  const worn = entries.find((e) => e.discover?.id === s.id && e.discover.kind === 'wear');
  return worn ? { patch: withFeedback(worn, 0, 'like') } : { add: copyOf(s, 'saved', garment, id, now) };
}

/** Wearing it moves a saved copy to today (the heart stays); taking it back leaves the saved copy. */
export function wearChange(entries: Entry[], s: Share, on: boolean, garment: Record<string, string>, id: string, now = Date.now()): CopyChange {
  const today = wornToday(entries, s.id, now);
  if (!on) {
    if (!today) return {};
    return isSaved(today, 0) ? { patch: unfelt({ ...today, discover: { ...today.discover!, kind: 'saved' } }) } : { remove: today.id };
  }
  if (today) return {};
  const saved = entries.find((e) => e.discover?.id === s.id && e.discover.kind === 'saved');
  const fresh = { ...copyOf(s, 'wear', garment, id, now), ...(saved?.renders ? { renders: saved.renders, pieces: saved.pieces } : {}) };
  return saved ? { add: withFeedback(fresh, 0, 'like'), remove: saved.id } : { add: fresh };
}

const unfelt = (e: Entry): Entry => ({
  ...e,
  discover: { ...e.discover!, felt: undefined },
  rec: { ...e.rec, dominant: e.discover!.mood, emotions: [] },
});

/** "How do you feel today?" on an outfit they'll wear: optional, and pressed again it is taken back. */
export function withOwnFeeling(e: Entry, k: EmotionKey): Entry {
  if (!e.discover || e.discover.kind !== 'wear') return e;
  if (hasFeeling(e) && e.rec.dominant === k) return unfelt(e);
  return { ...e, discover: { ...e.discover, felt: true }, rec: { ...e.rec, dominant: k, emotions: [{ key: k, score: 1 }] } };
}

/** The shared outfit from the copy on this device, when it can no longer be read from the server. */
export function shareFromCopy(e: Entry): Share {
  const o = e.rec.outfits[0];
  return {
    id: e.discover!.id,
    created: Math.round(e.createdAt / 1000),
    title: o.title,
    author: null,
    mine: false,
    emotions: [{ key: e.discover!.mood, score: 1 }],
    styles: [e.style],
    occasion: e.occasion,
    fit: 'unisex',
    locale: 'tr',
    weather: e.weather ?? null,
    season: 'winter',
    image: e.renders?.[0] ?? null,
    thumb: e.renders?.[0] ?? null,
    items: o.items.map((i, n) => ({
      slot: i.slot, type: i.type, name: i.name, color_hex: i.color_hex, color_name: i.color_name, own: false, image: e.pieces?.[0]?.[n] ?? null,
    })),
    likes: 0,
    saves: 0,
    wears: 0,
    liked: false,
    saved: isSaved(e, 0),
    wearing: e.discover!.kind === 'wear',
  };
}
