// Pure rules that keep this device from losing pieces it already synced once.
//
// The device remembers how far it has read the account (`rev`), so an item it lost locally (the browser's storage
// was full, a save failed) was never read again. Such items are noticed here and the account is read from the start.
import type { Entry, WardrobeItem } from './types';
import type { Plan } from './planner';

export type LocalData = { entries: Entry[]; wardrobe: WardrobeItem[]; plans: Plan[]; onboarded: boolean };

/** Is the item behind a sync key on this device? (`p:` = the piece's photo) */
export function localKeys(s: LocalData): Set<string> {
  const keys = new Set<string>();
  if (s.onboarded) keys.add('profile');
  s.entries.forEach((e) => keys.add(`e:${e.id}`));
  s.plans.forEach((p) => keys.add(`t:${p.date}`));
  s.wardrobe.forEach((w) => {
    keys.add(`w:${w.id}`);
    if (w.photoUri || w.cutoutUri) keys.add(`p:${w.id}`);
  });
  return keys;
}

/** Synced before, not deleted, and yet not here. `gone` = known deletions; `dirty` = changes waiting to be sent. */
export function lostKeys(known: string[], have: ReadonlySet<string>, dirty: string[], gone: string[]): string[] {
  const skip = new Set([...dirty, ...gone]);
  return known.filter((k) => !have.has(k) && !skip.has(k));
}

/**
 * Should an item read from the account be ignored? Yes when ours is newer, and also when it is the very version we
 * have: the account only keeps small copies of photos, and taking our own upload back would replace the sharp one.
 */
export function keepLocal(it: { k: string; mtime: number }, local: number | undefined, have: ReadonlySet<string>, dirty: string[]) {
  if (local === undefined) return false;
  if (dirty.includes(it.k) && local > it.mtime) return true;
  return have.has(it.k) && local >= it.mtime;
}
