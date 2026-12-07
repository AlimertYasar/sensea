import { type Family, familyOf } from './prefs';
import type { Slot, WardrobeItem } from './types';

/** Capsule wardrobe plan: how many outfits the pieces already make, and which basic would add the most. */
const NEUTRAL = new Set<Family>(['black', 'white', 'grey', 'navy', 'beige', 'brown']);

type Piece = { slot: Slot; family: Family };

export interface Look {
  top?: WardrobeItem; // or a one-piece
  bottom?: WardrobeItem;
  shoes?: WardrobeItem;
  outer?: WardrobeItem;
}

export interface Suggestion {
  key: string; // i18n key of the basic
  slot: Slot;
  hex: string;
  adds: number; // new outfits it unlocks
}

// basics worth having; key → i18n name
const BASICS: { key: string; slot: Slot; hex: string }[] = [
  { key: 'whiteTee', slot: 'top', hex: '#F4F2EE' },
  { key: 'blackTee', slot: 'top', hex: '#1C1C22' },
  { key: 'blueShirt', slot: 'top', hex: '#A9C4E2' },
  { key: 'navyKnit', slot: 'top', hex: '#1F2A44' },
  { key: 'beigeTrousers', slot: 'bottom', hex: '#D8C7A8' },
  { key: 'blackTrousers', slot: 'bottom', hex: '#1C1C22' },
  { key: 'jeans', slot: 'bottom', hex: '#3B4F6B' },
  { key: 'whiteSneakers', slot: 'shoes', hex: '#F4F2EE' },
  { key: 'blackBoots', slot: 'shoes', hex: '#1C1C22' },
  { key: 'navyJacket', slot: 'outer', hex: '#1F2A44' },
  { key: 'beigeTrench', slot: 'outer', hex: '#C9B48F' },
];

/** two colours go together when one is neutral or they're the same family */
function goes(a: Family, b: Family) {
  return a === b || NEUTRAL.has(a) || NEUTRAL.has(b);
}

function count(pieces: Piece[]) {
  const by = (s: Slot) => pieces.filter((p) => p.slot === s);
  const tops = by('top');
  const bottoms = by('bottom');
  const shoes = by('shoes');
  const outers = by('outer');
  let base = 0;
  for (const t of tops) for (const b of bottoms) if (goes(t.family, b.family)) base += 1;
  base += by('one_piece').length;
  if (shoes.length) base *= shoes.length;
  return base * (1 + outers.length);
}

export function capsulePlan(items: WardrobeItem[]) {
  const pieces: Piece[] = items.map((w) => ({ slot: w.slot, family: familyOf(w.color_hex) }));
  const total = count(pieces);

  // which basic adds the most outfits (skip ones that are basically already there)
  const suggestions: Suggestion[] = BASICS.filter(
    (b) => !pieces.some((p) => p.slot === b.slot && p.family === familyOf(b.hex)),
  )
    .map((b) => ({ ...b, adds: count([...pieces, { slot: b.slot, family: familyOf(b.hex) }]) - total }))
    .filter((s) => s.adds > 0)
    .sort((a, b) => b.adds - a.adds)
    .slice(0, 3);

  // a few sample looks, rotating pieces so each shows up
  const by = (s: Slot) => items.filter((w) => w.slot === s);
  const tops = [...by('top'), ...by('one_piece')];
  const bottoms = by('bottom');
  const shoes = by('shoes');
  const outers = by('outer');
  const pairs: { top: WardrobeItem; bottom?: WardrobeItem }[] = [];
  for (const top of tops) {
    if (top.slot === 'one_piece') pairs.push({ top });
    else for (const bottom of bottoms) if (goes(familyOf(top.color_hex), familyOf(bottom.color_hex))) pairs.push({ top, bottom });
  }
  // spread the picks so different tops come first
  pairs.sort((a, b) => tops.indexOf(a.top) - tops.indexOf(b.top));
  const spread = [...pairs.filter((_, i) => i % 2 === 0), ...pairs.filter((_, i) => i % 2 === 1)];
  const looks: Look[] = spread.slice(0, 6).map((p, i) => ({
    ...p,
    shoes: shoes[i % Math.max(1, shoes.length)],
    outer: i % 2 && outers.length ? outers[i % outers.length] : undefined,
  }));
  return { total, suggestions, looks };
}
