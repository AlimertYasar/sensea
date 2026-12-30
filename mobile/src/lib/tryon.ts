// "Try on a model": dressing a model in wardrobe pieces, layer by layer, and how a finished look is kept in "My outfits".
// Pure (no React Native imports) so it can be tested with `node --test`.
import { basic } from './garmentTypes.ts';
import type { Entry, OutfitItem, TryonVerdict, Tuck, WardrobeItem } from './types';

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

// Never tucked in: too short, closed under the crotch, or made to hang over the waist. Twins of NO_TUCK, TUCK_TOPS and
// TUCK_BOTTOMS on the server, held to the same file as the lists above.
const NO_TUCK = ['crop_tee', 'bodysuit', 'peplum_top', 'zip_training_top'];
const TUCK_TOPS = ['shirt', 'denim_shirt', 'linen_shirt', 'blouse', 'ruffle_blouse', 'camisole'];

/** How a top is worn until the user says otherwise: shirts and blouses go inside trousers and skirts. */
export const tuckDefault = (top: string, bottom: string): Tuck =>
  TUCK_TOPS.includes(top) && ['trousers', 'skirt'].includes(basic(bottom)) ? 'in' : 'out';

/**
 * The top whose hem is seen at the waist, so it can be worn inside or outside: the T-shirt under an open shirt, otherwise the
 * outer one of the two. None with a dress, without trousers or a skirt, or under anything of the sweater layer.
 */
export function waistTop<P extends Pick<WardrobeItem, 'slot' | 'type'>>(pieces: P[], open?: boolean): P | undefined {
  const at = (l: Layer) => pieces.find((p) => layerOf(p) === l);
  if (at('mid') || at('one_piece') || !at('bottom')) return undefined;
  const top = (!(open && canOpen(pieces)) && at('shirt')) || at('base');
  return top && !NO_TUCK.includes(top.type) ? top : undefined;
}

/** What the user chose for each top, by piece id; kept while the app is open. */
export type Tucks = Record<string, Tuck>;
type Worn<P> = { pieces: P[]; image: string | null; open?: boolean; tuck?: Tuck };
type Keyed = Pick<WardrobeItem, 'id' | 'cut' | 'slot' | 'type'>;

/**
 * Inside or outside for these pieces: the user's choice, else the default. Undefined where it can't be chosen, and for a look
 * saved before the choice existed: nobody knows how that one was drawn, so neither is shown as chosen until one is tapped.
 */
export function tuckFor<P extends Keyed>(pieces: P[], open: boolean | undefined, tucks: Tucks, look: Worn<P>): Tuck | undefined {
  const top = waistTop(pieces, open);
  if (!top) return undefined;
  if (tucks[top.id]) return tucks[top.id];
  if (look.image && !look.tuck && lookKey(pieces, open) === lookKey(look.pieces, look.open)) return undefined;
  return tuckDefault(top.type, pieces.find((p) => layerOf(p) === 'bottom')!.type);
}

/** The choices after going back to a look: they say what that look shows. One that already does stays untouched. */
export function followLook<P extends Keyed>(tucks: Tucks, look: Worn<P>): Tucks {
  const top = waistTop(look.pieces, look.open);
  if (!top || tuckFor(look.pieces, look.open, tucks, look) === look.tuck) return tucks;
  const { [top.id]: _, ...rest } = tucks;
  return look.tuck ? { ...rest, [top.id]: look.tuck } : rest;
}

/** Piece tapped: on it goes (instead of what it can't be worn with: another one of its layer, a dress with trousers), or off again. */
export function toggle<P extends Piece>(list: P[], item: P): P[] {
  if (list.some((p) => p.id === item.id)) return list.filter((p) => p.id !== item.id);
  return [...list.filter((p) => !clash(p, item)), item].sort((a, b) => LAYERS.indexOf(layerOf(a)) - LAYERS.indexOf(layerOf(b)));
}

/**
 * The same pieces are the same look, in whatever order they were put on. A corrected cut is worth a new drawing, and so is a
 * shirt opened or buttoned over a T-shirt, or a top tucked in or left out: the key holds how it is drawn, not what was
 * chosen (`canOpen`, `waistTop`).
 */
export const lookKey = (pieces: Keyed[], open?: boolean, tuck?: Tuck) => {
  const key = pieces.map((p) => (p.cut ? `${p.id}:${p.cut}` : p.id)).sort().join('|');
  const front = isLayered(pieces) ? `|${open && canOpen(pieces) ? 'open' : 'buttoned'}` : '';
  return key + front + (tuck && waistTop(pieces, open) ? `|${tuck}` : '');
};

/**
 * A finished try-on as an entry of "My outfits" (saved = heart on). It carries no feeling: `tryon` keeps it out of the
 * journal, the reports and the challenges.
 */
export function tryonEntry(id: string, now: number, picked: WardrobeItem[], pieces: TryonVerdict[], image: string, open?: boolean, tuck?: Tuck): Entry {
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
    tryon: { pieces, ...(canOpen(picked) ? { open: !!open } : {}), ...(tuck && waistTop(picked, open) ? { tuck } : {}) },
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
