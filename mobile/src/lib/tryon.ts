// "Try on a model": dressing a model in wardrobe pieces, layer by layer, and how a finished look is kept in "My outfits".
// Pure (no React Native imports) so it can be tested with `node --test`.
import type { Entry, OutfitItem, TryonVerdict, WardrobeItem } from './types';

export type Layer = 'base' | 'mid' | 'outer' | 'bottom' | 'one_piece' | 'shoes' | 'accessory';
/** The order of the picker; also head to toe for a saved look. */
export const LAYERS: Layer[] = ['base', 'mid', 'outer', 'bottom', 'one_piece', 'shoes', 'accessory'];
/** Pieces one drawing can put on (the server's PER_DRAWING): more take a second one. */
export const PER_DRAWING = 3;

type Piece = Pick<WardrobeItem, 'id' | 'slot' | 'type'>;

/** Where a piece sits, so a sweater goes over a T-shirt instead of replacing it. Twin of `tryon_layer` on the server. */
export function layerOf({ slot, type }: Pick<WardrobeItem, 'slot' | 'type'>): Layer {
  if (type === 'knit' || type === 'hoodie' || type === 'cardigan') return 'mid';
  return slot === 'top' ? 'base' : slot;
}

/** The photo sent to be drawn: always the user's own one; the cleaned pictures only if it isn't on this phone. */
export const tryonPhoto = (w: Pick<WardrobeItem, 'photoUri' | 'cutoutUri' | 'cleanUri'>) => w.photoUri || w.cutoutUri || w.cleanUri || '';

const clash = (a: Layer, b: Layer) =>
  a === b || (a === 'one_piece' && (b === 'base' || b === 'bottom')) || (b === 'one_piece' && (a === 'base' || a === 'bottom'));

/** Piece tapped: on it goes (instead of what it can't be worn with: another one of its layer, a dress with trousers), or off again. */
export function toggle<P extends Piece>(list: P[], item: P): P[] {
  if (list.some((p) => p.id === item.id)) return list.filter((p) => p.id !== item.id);
  return [...list.filter((p) => !clash(layerOf(p), layerOf(item))), item].sort((a, b) => LAYERS.indexOf(layerOf(a)) - LAYERS.indexOf(layerOf(b)));
}

/** The same pieces are the same look, in whatever order they were put on. */
export const lookKey = (pieces: Pick<WardrobeItem, 'id'>[]) => pieces.map((p) => p.id).sort().join('|');

export interface Step<P> {
  /** draw over the look so far, or start again from the bare model */
  over: boolean;
  add: P[];
  worn: P[];
  replaced: P[];
  drawings: number;
}

/**
 * How to get from one look to the next. Pieces are added over the current image, a swap in the same layer included. When
 * something comes off without being replaced there, what was under it has to be drawn anew: start from the bare model.
 */
export function planStep<P extends Piece>(from: P[], to: P[]): Step<P> {
  const has = (l: P[], p: P) => l.some((x) => x.id === p.id);
  const add = to.filter((p) => !has(from, p));
  const gone = from.filter((p) => !has(to, p));
  const over = from.length > 0 && add.length > 0 && gone.every((g) => add.some((a) => layerOf(a) === layerOf(g)));
  const put = over ? add : to;
  return { over, add: put, worn: over ? from.filter((p) => has(to, p)) : [], replaced: over ? gone : [], drawings: Math.ceil(put.length / PER_DRAWING) };
}

/**
 * A finished try-on as an entry of "My outfits" (saved = heart on). It carries no feeling: `tryon` keeps it out of the
 * journal, the reports and the challenges.
 */
export function tryonEntry(id: string, now: number, picked: WardrobeItem[], pieces: TryonVerdict[], image: string): Entry {
  const items: OutfitItem[] = picked.map((w) => ({
    slot: w.slot,
    type: w.type,
    name: w.name,
    color_hex: w.color_hex,
    color_name: w.color_name,
    wardrobe_id: w.id,
    source: 'wardrobe',
  }));
  return {
    id,
    createdAt: now,
    text: '',
    occasion: 'everyday',
    style: 'casual',
    favorite: 0,
    feedback: { 0: 'like' },
    renders: { 0: image },
    tryon: { pieces },
    rec: {
      id,
      source: 'ai',
      dominant: 'calm',
      intensity: 0,
      emotions: [],
      mood_summary: '',
      palette: items.map((i) => ({ hex: i.color_hex, name: i.color_name })),
      outfits: [{ title: items.slice(0, 2).map((i) => i.name).join(', '), vibe: '', items, why: '', tip: '' }],
      uses_wardrobe: true,
      wellbeing_concern: false,
    },
  };
}
