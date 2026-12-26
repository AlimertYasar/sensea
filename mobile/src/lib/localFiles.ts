// Pictures kept on the phone are saved in the app's data by their full address. On iOS that address changes when the
// app is updated or restored (the app's folder gets a new name), so it is put right every time the app opens.
// Pure (tests/localFiles.test.mjs).
import type { Entry, WardrobeItem } from './types';

const OURS = /^file:\/\/.*\/((?:wardrobe|renders)\/[^/]+)$/;

/** The same picture under today's documents folder; anything else (inline pictures, web addresses) as it is. */
export function relocate(uri: string, documents: string): string {
  const m = OURS.exec(uri);
  return m ? `${documents.replace(/\/+$/, '')}/${m[1]}` : uri;
}

export function relocateAll<D extends { entries?: Entry[]; wardrobe?: WardrobeItem[] }>(data: D, documents: string): D {
  const fix = <U extends string | null | undefined>(uri: U) => (uri ? relocate(uri, documents) : uri) as U;
  const { entries, wardrobe } = data;
  // a list that is not there stays out: written as undefined it would replace the app's empty list on a new phone
  return {
    ...data,
    ...(entries && {
      entries: entries.map((e) => ({
        ...e,
        ...(e.renders ? { renders: Object.fromEntries(Object.entries(e.renders).map(([i, uri]) => [i, fix(uri)])) } : {}),
        ...(e.pieces ? { pieces: Object.fromEntries(Object.entries(e.pieces).map(([i, list]) => [i, list.map(fix)])) } : {}),
      })),
    }),
    ...(wardrobe && {
      wardrobe: wardrobe.map((w) => ({
        ...w,
        photoUri: fix(w.photoUri),
        ...(w.cutoutUri ? { cutoutUri: fix(w.cutoutUri) } : {}),
        ...(w.cleanUri ? { cleanUri: fix(w.cleanUri) } : {}),
      })),
    }),
  };
}

/** Names of saved pictures ("renders/x.jpg") that nothing in the saved data points at any more. */
export function strayPictures(files: string[], data: unknown): string[] {
  const used = new Set(JSON.stringify(data).match(/(?:wardrobe|renders)\/[^/"\\]+/g) ?? []);
  return files.filter((f) => !used.has(f));
}
