// Adding several wardrobe photos at once: the steps for one photo (tag -> product shot -> background removal)
// and a small queue that works on a few photos at a time. Pure: the API calls are passed in, so it can be tested.
import type { Slot, Warmth } from './types';

/** Photos per batch: the same as the server's daily product shot attempts. */
export const BATCH_MAX = 20;
/** Photos worked on at the same time. */
export const BATCH_PARALLEL = 3;

export type BatchTag = {
  slot: Slot;
  type: string;
  name: string;
  color_hex: string;
  color_name: string;
  warmth: Warmth;
  needs_review: boolean;
  details?: string | null;
};
export type BatchPhoto = { uri: string; base64: string };
export type BatchStage = 'wait' | 'tag' | 'product' | 'bg' | 'done' | 'error';
/** Why there is no product shot: it failed (can be retried), or today's / this month's shots are used up. */
export type BatchNote = 'failed' | 'day' | 'month' | null;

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
  use: 'made' | 'photo'; // which picture goes into the wardrobe
};

export type BatchDeps = {
  resize: (uri: string) => Promise<BatchPhoto>;
  tag: (b64: string, signal: AbortSignal) => Promise<BatchTag>;
  product: (b64: string, tag: BatchTag, signal: AbortSignal) => Promise<string | null>;
  cutout: (b64: string, signal: AbortSignal) => Promise<string | null>;
};
/** Shared by the whole batch: once the server says the shots are used up, the other photos don't ask again. */
export type BatchLimits = { product: 'day' | 'month' | null };

export const newRow = (key: string, source: string): BatchRow => ({
  key, source, stage: 'wait', error: null, photo: null, tag: null, made: null, madeKind: null, note: null, use: 'made',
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

  let note: BatchNote = limits.product;
  if (!limits.product) {
    set({ stage: 'product', error: null, note: null });
    try {
      const shot = await deps.product(photo.base64, tag, signal);
      if (shot) return set({ stage: 'done', made: shot, madeKind: 'product', note: null, use: 'made' });
      note = 'failed';
    } catch (e) {
      const code = codeOf(e);
      if (code === 'product_daily') note = limits.product = 'day';
      else if (code === 'quota') note = limits.product = 'month';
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
  set({ stage: 'done', note, made: cut, madeKind: cut ? 'bg' : null, use: cut ? 'made' : 'photo' });
}

/** Works through jobs in order, at most `parallel` at a time. New jobs (retries) can be added while it runs. */
export function createQueue(parallel = BATCH_PARALLEL) {
  const waiting: (() => Promise<void>)[] = [];
  let active = 0;
  const next = () => {
    while (active < parallel && waiting.length) {
      const job = waiting.shift()!;
      active++;
      job()
        .catch(() => {})
        .finally(() => {
          active--;
          next();
        });
    }
  };
  return {
    add(job: () => Promise<void>) {
      waiting.push(job);
      next();
    },
  };
}

export const isWorking = (r: BatchRow) => r.stage !== 'done' && r.stage !== 'error';

export function batchCounts(rows: BatchRow[]) {
  const ready = rows.filter((r) => r.stage === 'done').length;
  const working = rows.filter(isWorking).length;
  return { ready, working, failed: rows.length - ready - working, total: rows.length };
}
