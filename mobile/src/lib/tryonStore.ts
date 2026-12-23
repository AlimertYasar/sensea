// The look being put together on the "try on a model" tab. In memory only: it survives switching tabs and screens (a
// drawing in progress goes on), and is gone when the app closes. What the user saves goes to "My outfits".
import { create } from 'zustand';

import { ApiError, tryOnPieces, type ApiErrorCode, type TryonWorn } from './api';
import { resizeToBase64, wardrobePhoto } from './media';
import { reportError } from './monitoring';
import { useStore } from './store';
import { lookKey, planStep, type Step, tryonPhoto } from './tryon';
import type { Fit, Locale, TryonVerdict, WardrobeItem } from './types';

export interface Look {
  pieces: WardrobeItem[];
  image: string | null; // null: the bare model
  verdicts: TryonVerdict[];
  fit?: Fit; // whose model it is drawn on; unknown for a look opened from "My outfits"
}

const BARE: Look = { pieces: [], image: null, verdicts: [] };

interface TryonState {
  look: Look;
  past: Look[]; // for "undo"
  made: Record<string, Look>; // by `madeKey`: every look drawn so far, so going back to one is free and instant
  target: WardrobeItem[] | null; // being drawn now
  left: number | null;
  error: ApiErrorCode | null;
  savedId: string | null; // the journal entry of the look on screen
}

const START: TryonState = { look: BARE, past: [], made: {}, target: null, left: null, error: null, savedId: null };
export const useTryon = create<TryonState>()(() => START);

const madeKey = (pieces: WardrobeItem[], fit?: Fit) => `${fit}:${lookKey(pieces)}`;

/** The drawing it takes to get to `to`; null when it was drawn before. A profile change brings the other model: start anew. */
export function stepTo(to: WardrobeItem[], fit: Fit, { look, made }: Pick<TryonState, 'look' | 'made'>): Step<WardrobeItem> | null {
  const otherModel = !!look.fit && look.fit !== fit;
  if (!to.length || made[madeKey(to, fit)] || (!otherModel && lookKey(to) === lookKey(look.pieces))) return null;
  return planStep(otherModel ? [] : look.pieces, to);
}

let run: AbortController | null = null;

export function clearTryon() {
  run?.abort();
  run = null;
  useTryon.setState(START);
}

/** Shows a look that already has its image. */
function show(look: Look, keepPast = true) {
  const s = useTryon.getState();
  useTryon.setState({
    look,
    past: keepPast ? [...s.past, s.look].slice(-30) : s.past,
    made: look.image ? { ...s.made, [madeKey(look.pieces, look.fit)]: look } : s.made,
    error: null,
    savedId: null,
  });
}

export function undo() {
  const { past, target } = useTryon.getState();
  if (!past.length || target) return;
  useTryon.setState({ look: past[past.length - 1], past: past.slice(0, -1), error: null, savedId: null });
}

export function startOver() {
  if (!useTryon.getState().target) show(BARE);
}

/** Goes on from a saved look. */
export function openLook(look: Look, savedId: string) {
  if (useTryon.getState().target) return;
  show(look);
  useTryon.setState({ savedId });
}

export function cancelDress() {
  run?.abort();
  run = null;
  useTryon.setState({ target: null });
}

const plain = (w: WardrobeItem): TryonWorn => ({ slot: w.slot, type: w.type, color_hex: w.color_hex });

/** Dresses the model in exactly `to`. A look drawn before (or the bare model) comes back at once, without a drawing. */
export async function dress(to: WardrobeItem[], fit: Fit, locale: Locale) {
  const { look, made, target } = useTryon.getState();
  if (target) return;
  if (!to.length) return show(BARE);
  const known = made[madeKey(to, fit)];
  const step = stepTo(to, fit, { look, made });
  if (!step) return known && known !== look ? show(known) : undefined;

  const mine = new AbortController();
  run = mine;
  useTryon.setState({ target: to, error: null });
  try {
    const [base, ...photos] = await Promise.all([
      step.over && look.image ? resizeToBase64(look.image, 768, 0.92) : null,
      ...step.add.map((w) => wardrobePhoto(tryonPhoto(w))),
    ]);
    if (mine.signal.aborted) return;
    const r = await tryOnPieces(
      {
        pieces: step.add.map((w, i) => ({ ...plain(w), id: w.id, image_b64: photos[i]!.base64 })),
        base_b64: base?.base64,
        worn: step.worn.map(plain),
        replaced: step.replaced.map(plain),
        fit,
        locale,
      },
      useStore.getState().installId,
      mine.signal,
    );
    if (run !== mine) return; // cancelled, or signed out
    const kept = look.verdicts.filter((v) => step.worn.some((w) => w.id === v.id));
    useTryon.setState({ target: null, left: r.remaining });
    show({ pieces: to, image: r.image, verdicts: [...kept, ...r.pieces], fit: look.fit || !step.over ? fit : undefined });
  } catch (e) {
    if (run !== mine) return;
    const code = e instanceof ApiError ? e.code : 'server';
    useTryon.setState({ target: null, error: code, ...(code === 'quota' ? { left: 0 } : {}) });
    if (!(e instanceof ApiError)) reportError(e);
  }
}
