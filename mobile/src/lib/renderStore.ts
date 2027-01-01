import { create } from 'zustand';

import { paysByPoint, wardrobeOpen } from './access';
import { ApiError, renderOutfit, type ApiErrorCode } from './api';
import { pictureForServer, saveJpeg } from './media';
import { reportError, track } from './monitoring';
import { lookOf } from './photoSync';
import { withPoint } from './spend';
import { useStore } from './store';
import type { Locale } from './types';

// Realistic photos being made. Kept outside the Result screen: a photo takes about a minute, and leaving the screen and
// coming back must show it still being made, not offer (and charge for) a second one.

/** What the last try ended with, for the line under the outfit. */
export type RenderNote = { left: number; extra: number; points: number | null } | { error: ApiErrorCode } | { changed: true };

interface RenderState {
  busy: Record<string, boolean>;
  notes: Record<string, RenderNote | undefined>;
}

export const useRenders = create<RenderState>()(() => ({ busy: {}, notes: {} }));
export const renderKey = (entryId: string, index: number) => `${entryId}:${index}`;

const running = new Map<string, Promise<ApiErrorCode | null>>();

/**
 * Makes the photo of one outfit; asked again meanwhile, it is the same photo. Resolves to what went wrong, or null.
 * `redraw`: the reported photo this one replaces for free.
 */
export function renderLook(entryId: string, index: number, locale: Locale, redraw?: string): Promise<ApiErrorCode | null> {
  const key = renderKey(entryId, index);
  const now = running.get(key);
  if (now) return now;
  const note = (n?: RenderNote) => useRenders.setState((s) => ({ notes: { ...s.notes, [key]: n } }));
  useRenders.setState((s) => ({ busy: { ...s.busy, [key]: true } }));
  note();
  const job = make(entryId, index, locale, redraw)
    .then((n) => {
      note(n);
      return null;
    })
    .catch((e) => {
      const code = e instanceof ApiError ? e.code : 'server';
      if (code !== 'cancelled') note({ error: code }); // no point was to be spent: nothing to say
      if (code === 'server') reportError(e);
      return code;
    })
    .finally(() => {
      running.delete(key);
      useRenders.setState((s) => ({ busy: { ...s.busy, [key]: false } }));
    });
  running.set(key, job);
  return job;
}

const find = (id: string) => useStore.getState().entries.find((e) => e.id === id);

async function make(entryId: string, index: number, locale: Locale, redraw?: string): Promise<RenderNote | undefined> {
  const state = useStore.getState();
  const { profile, installId, wardrobe } = state;
  const entry = find(entryId);
  const outfit = entry?.rec.outfits[index];
  if (!entry || !outfit) return undefined;
  let refs: { wardrobe_id: string; image_b64: string }[] | undefined;
  if (wardrobeOpen(state) && (entry.mode === 'wardrobe' || entry.rec.uses_wardrobe)) {
    // the picture the gallery shows of the piece: the model is drawn from it, so the two can't differ
    const photos = new Map(wardrobe.map((w) => [w.id, w.cutoutUri || w.photoUri]));
    const owned = outfit.items.filter((i) => i.wardrobe_id && photos.get(i.wardrobe_id));
    refs = [];
    for (const i of owned) refs.push({ wardrobe_id: i.wardrobe_id!, image_b64: await pictureForServer(photos.get(i.wardrobe_id!)!) });
    if (!refs.length) refs = undefined;
  }
  // after a swap the other pieces' shots are still right: only the model and the changed piece are redrawn
  const kept = entry.pieces?.[index];
  const missing = kept && kept.length === outfit.items.length && kept.some(Boolean)
    ? outfit.items.map((_, i) => i).filter((i) => !kept[i])
    : undefined;
  const input = { outfit, fit: profile.fit, dominant: entry.rec.dominant, locale, refs, pieces: true, piece_indexes: missing };
  const r = redraw
    ? await renderOutfit({ ...input, redraw }, installId)
    : await withPoint('image', (points) => renderOutfit(points ? { ...input, points } : input, installId), paysByPoint(state));
  const after = find(entryId);
  if (!after) return undefined; // deleted, or signed out meanwhile
  // a piece was changed meanwhile (here or on another device): this photo shows the outfit as it was
  if (lookOf(after.rec.outfits[index]) !== lookOf(outfit)) return { changed: true };
  const stamp = Date.now().toString(36);
  const shots = outfit.items.map((_, i) => {
    const p = r.pieces?.[i];
    return p ? saveJpeg('renders', `${entryId}-${index}-p${i}-${stamp}`, p) : (missing ? (kept?.[i] ?? null) : null);
  });
  useStore.getState().setRender(entryId, index, saveJpeg('renders', `${entryId}-${index}-${stamp}`, r.image), shots, r.image_id);
  track('render');
  return { left: r.remaining, extra: r.extra ?? 0, points: r.points_left ?? null };
}
