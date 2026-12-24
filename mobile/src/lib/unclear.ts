import type { WardrobeItem } from './types';

const MAX_TRIES = 3;

/** Pieces whose cleaned picture may still have its white backdrop. Pure (tests/unclear.test.mjs). */
export const unclear = (wardrobe: WardrobeItem[]) => wardrobe.filter((w) => w.cutoutUri && !w.clear && (w.clearTries ?? 0) < MAX_TRIES);
