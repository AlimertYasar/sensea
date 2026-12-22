// "Try on a model": which wardrobe pieces may be worn together and how a finished try-on is kept in "My outfits".
// Pure (no React Native imports) so it can be tested with `node --test`.
import type { Entry, OutfitItem, Slot, TryonVerdict, WardrobeItem } from './types';

export const TRYON_MIN = 2;
/** The image model takes at most four reference photos. */
export const TRYON_MAX = 4;
export const TRYON_SLOTS: Slot[] = ['top', 'outer', 'bottom', 'one_piece', 'shoes', 'accessory'];

/** The photo sent to be drawn: always the user's own one; the cleaned pictures only if it isn't on this phone. */
export const tryonPhoto = (w: Pick<WardrobeItem, 'photoUri' | 'cutoutUri' | 'cleanUri'>) => w.photoUri || w.cutoutUri || w.cleanUri || '';

const clash = (a: Slot, b: Slot) =>
  a === b || (a === 'one_piece' && (b === 'top' || b === 'bottom')) || (b === 'one_piece' && (a === 'top' || a === 'bottom'));

/**
 * Piece tapped: picks it, or takes it off again. One piece per place on the body, so a second top replaces the first
 * and a dress replaces the top and the bottom. Returns the same list when four pieces are on and nothing makes room.
 */
export function togglePick<W extends Pick<WardrobeItem, 'id' | 'slot'>>(picked: W[], item: W): W[] {
  if (picked.some((p) => p.id === item.id)) return picked.filter((p) => p.id !== item.id);
  const rest = picked.filter((p) => !clash(p.slot, item.slot));
  if (rest.length >= TRYON_MAX) return picked;
  return [...rest, item].sort((a, b) => TRYON_SLOTS.indexOf(a.slot) - TRYON_SLOTS.indexOf(b.slot));
}

/** Are there pieces for at least two places on the body? (Otherwise there is nothing to try on together.) */
export function canTryOn(wardrobe: Pick<WardrobeItem, 'id' | 'slot' | 'photoUri' | 'cutoutUri' | 'cleanUri'>[]): boolean {
  const usable = wardrobe.filter(tryonPhoto);
  return usable.some((a) => usable.some((b) => !clash(a.slot, b.slot)));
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
