// "Try on a model": dressing a model in wardrobe pieces, layer by layer, and how a finished look is kept in "My outfits".
// Pure (no React Native imports) so it can be tested with `node --test`.
import { basic } from './garmentTypes.ts';
import type { Entry, OutfitItem, TryonVerdict, WardrobeItem } from './types';

export type Layer = 'base' | 'shirt' | 'mid' | 'outer' | 'bottom' | 'one_piece' | 'shoes' | 'accessory';
/** Inside out, then head to toe: the order of the pieces of a look. */
export const LAYERS: Layer[] = ['base', 'shirt', 'mid', 'outer', 'bottom', 'one_piece', 'shoes', 'accessory'];
/** The slots on screen: a shirt is picked in the "top" slot, over the T-shirt or alone. */
export const SLOTS: Layer[] = LAYERS.filter((l) => l !== 'shirt');
/** The server takes no more (`TryOnRequest`). */
export const MAX_PIECES = 6;

// Shirts go over the thin tops in UNDER; any other top (a polo, a blouse) takes the shirt's place. Twins of SHIRTS and
// UNDER_SHIRT on the server (schemas.py); tests/tryonLayers.json holds both sides to the same lists.
const OVER = ['shirt', 'camp_shirt', 'denim_shirt', 'linen_shirt', 'flannel_shirt'];
const UNDER = [
  'tshirt', 'oversize_tee', 'crop_tee', 'jersey', 'tank', 'longsleeve', 'henley', 'layered_tee', 'camisole', 'lace_cami', 'bodysuit',
  'high_neck_tank',
];
export const goesUnder = (type: string) => UNDER.includes(type);
type Piece = Pick<WardrobeItem, 'id' | 'slot' | 'type'>;

/** Where a piece sits, so a sweater goes over a T-shirt instead of replacing it. Twin of `tryon_layer` on the server. */
export function layerOf({ slot, type }: Pick<WardrobeItem, 'slot' | 'type'>): Layer {
  if (type === 'waistcoat' || ['knit', 'hoodie', 'cardigan'].includes(basic(type))) return 'mid';
  if (OVER.includes(type)) return 'shirt';
  return slot === 'top' ? 'base' : slot;
}

export const slotOf = (p: Pick<WardrobeItem, 'slot' | 'type'>): Layer => (layerOf(p) === 'shirt' ? 'base' : layerOf(p));

/** The photo sent to be drawn: always the user's own one; the cleaned pictures only if it isn't on this phone. */
export const tryonPhoto = (w: Pick<WardrobeItem, 'photoUri' | 'cutoutUri' | 'cleanUri'>) => w.photoUri || w.cutoutUri || w.cleanUri || '';

const UNDER_DRESS: Layer[] = ['base', 'shirt', 'bottom'];
function clash(p: Piece, q: Piece): boolean {
  const [a, b] = [layerOf(p), layerOf(q)];
  if (a === b) return true;
  if (a === 'one_piece' || b === 'one_piece') return UNDER_DRESS.includes(a) || UNDER_DRESS.includes(b);
  return (a === 'shirt' && b === 'base' && !goesUnder(q.type)) || (b === 'shirt' && a === 'base' && !goesUnder(p.type));
}

/** A shirt over a T-shirt. */
export const isLayered = (pieces: Pick<WardrobeItem, 'slot' | 'type'>[]) => ['base', 'shirt'].every((l) => pieces.some((p) => layerOf(p) === l));
/** Whether that shirt may hang open: with anything of the sweater layer over it, it is always drawn buttoned. */
export const canOpen = (pieces: Pick<WardrobeItem, 'slot' | 'type'>[]) => isLayered(pieces) && !pieces.some((p) => layerOf(p) === 'mid');

/** Piece tapped: on it goes (instead of what it can't be worn with: another one of its layer, a dress with trousers), or off again. */
export function toggle<P extends Piece>(list: P[], item: P): P[] {
  if (list.some((p) => p.id === item.id)) return list.filter((p) => p.id !== item.id);
  return [...list.filter((p) => !clash(p, item)), item].sort((a, b) => LAYERS.indexOf(layerOf(a)) - LAYERS.indexOf(layerOf(b)));
}

/**
 * The same pieces are the same look, in whatever order they were put on. A corrected cut is worth a new drawing, and so is a
 * shirt opened or buttoned over a T-shirt: the key holds how it is drawn, not what was chosen (`canOpen`).
 */
export const lookKey = (pieces: Pick<WardrobeItem, 'id' | 'cut' | 'slot' | 'type'>[], open?: boolean) => {
  const key = pieces.map((p) => (p.cut ? `${p.id}:${p.cut}` : p.id)).sort().join('|');
  return isLayered(pieces) ? `${key}|${open && canOpen(pieces) ? 'open' : 'buttoned'}` : key;
};

/**
 * A finished try-on as an entry of "My outfits" (saved = heart on). It carries no feeling: `tryon` keeps it out of the
 * journal, the reports and the challenges.
 */
export function tryonEntry(id: string, now: number, picked: WardrobeItem[], pieces: TryonVerdict[], image: string, open?: boolean): Entry {
  const items: OutfitItem[] = picked.map((w) => ({
    slot: w.slot,
    type: w.type,
    name: w.name,
    color_hex: w.color_hex,
    color_name: w.color_name,
    wardrobe_id: w.id,
    source: 'wardrobe',
    ...(w.cut ? { cut: w.cut } : {}),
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
    tryon: canOpen(picked) ? { pieces, open: !!open } : { pieces },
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
