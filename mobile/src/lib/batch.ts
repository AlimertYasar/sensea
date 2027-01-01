// Adding several wardrobe photos at once: the steps for one photo (tag -> product shot -> background removal)
// and which photos to prepare next. Pure: the API calls are passed in, so it can be tested.
import type { Cut, Slot, Warmth } from './types';

/** Photos per batch. */
export const BATCH_MAX = 20;
/** Photos prepared at a time: the one on screen and the next two. Later ones wait, so leaving early doesn't use up shots. */
export const BATCH_AHEAD = 3;

export type BatchTag = {
  slot: Slot;
  type: string;
  name: string;
  color_hex: string;
  color_name: string;
  warmth: Warmth;
  cut?: Cut | null;
  needs_review: boolean;
  details?: string | null;
};
export type BatchPhoto = { uri: string; base64: string };
export type BatchStage = 'wait' | 'tag' | 'product' | 'bg' | 'done' | 'error';
/** Why there is no product shot: it failed (can be retried), today's / this month's shots are used up, or the plan doesn't clean photos. */
export type BatchNote = 'failed' | 'day' | 'month' | 'plan' | null;

export type BatchRow = {
  key: string;
  source: string; // the picked file
  stage: BatchStage;
  error: string | null; // error code when stage is 'error'
  photo: BatchPhoto | null;
  tag: BatchTag | null;
  made: string | null; // product shot, or the photo without its background
  madeKind: 'product' | 'bg' | null;
  note: BatchNote;
  again?: boolean; // "try again" on a shot the user didn't like: the server starts with the stronger model
};

export type BatchDeps = {
  resize: (uri: string) => Promise<BatchPhoto>;
  tag: (b64: string, signal: AbortSignal) => Promise<BatchTag>;
  product: (b64: string, tag: BatchTag, signal: AbortSignal, again: boolean) => Promise<string | null>;
  cutout: (b64: string, signal: AbortSignal) => Promise<string | null>;
};
/** Shared by the whole batch: once the server says the shots are used up, the other photos don't ask again. */
export type BatchLimits = { product: 'day' | 'month' | 'plan' | null };

export const newRow = (key: string, source: string): BatchRow => ({
  key, source, stage: 'wait', error: null, photo: null, tag: null, made: null, madeKind: null, note: null,
});

const codeOf = (e: unknown): string => {
  const code = (e as { code?: unknown } | null)?.code;
  return typeof code === 'string' ? code : 'server';
};

/** Runs one photo through every step. A retry keeps what an earlier run already finished (photo, tag). */
export async function processRow(
  row: BatchRow,
  deps: BatchDeps,
  limits: BatchLimits,
  signal: AbortSignal,
  patch: (p: Partial<BatchRow>) => void,
): Promise<void> {
  const set = (p: Partial<BatchRow>) => {
    if (!signal.aborted) patch(p);
  };
  let photo = row.photo;
  let tag = row.tag;
  try {
    if (!photo || !tag) {
      set({ stage: 'tag', error: null });
      photo ??= await deps.resize(row.source);
      set({ photo });
      if (signal.aborted) return;
      tag = await deps.tag(photo.base64, signal);
      set({ tag });
    }
  } catch (e) {
    return set({ stage: 'error', error: codeOf(e) });
  }
  if (signal.aborted) return;

  if (limits.product === 'plan') return set({ stage: 'done', note: 'plan' }); // the piece keeps its own photo
  let note: BatchNote = limits.product;
  if (!limits.product) {
    set({ stage: 'product', error: null, note: null });
    try {
      const shot = await deps.product(photo.base64, tag, signal, !!row.again);
      if (shot) return set({ stage: 'done', made: shot, madeKind: 'product', note: null });
      note = 'failed';
    } catch (e) {
      const code = codeOf(e);
      if (code === 'product_daily') note = limits.product = 'day';
      else if (code === 'quota' || code === 'points_needed' || code === 'no_points') note = limits.product = 'month';
      else note = 'failed';
    }
  }
  if (signal.aborted) return;
  // no product shot: clean the background instead (a retry keeps the one it already has)
  if (row.made) return set({ stage: 'done', note });
  set({ stage: 'bg' });
  let cut: string | null = null;
  try {
    cut = await deps.cutout(photo.base64, signal);
  } catch {}
  set({ stage: 'done', note, made: cut, madeKind: cut ? 'bg' : null });
}

export const isWorking = (r: BatchRow) => r.stage !== 'done' && r.stage !== 'error';

/** Rows to start now: not started yet and at most BATCH_AHEAD from the card on screen. */
export const dueRows = (rows: BatchRow[], index: number, started: ReadonlySet<string>) =>
  rows.slice(index, index + BATCH_AHEAD).filter((r) => !started.has(r.key));

/** What can be done with a card: retry only when another try can help. */
export const canRetry = (r: BatchRow) =>
  r.stage === 'error' ? !['not_garment', 'quota', 'full'].includes(r.error ?? '') : r.stage === 'done' && !['day', 'month', 'plan'].includes(r.note ?? '');
