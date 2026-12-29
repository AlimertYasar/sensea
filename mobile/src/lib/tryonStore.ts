// The look being put together on the "try on a model" tab. In memory only: it survives switching tabs and screens (a
// drawing in progress goes on), and is gone when the app closes. What the user saves goes to "My outfits".
import { create } from 'zustand';

import { ApiError, tryOnPieces, type ApiErrorCode } from './api';
import { wardrobePhoto } from './media';
import { reportError } from './monitoring';
import { useStore } from './store';
import { canOpen, layerOf, lookKey, tryonPhoto } from './tryon';
import type { Fit, Locale, TryonVerdict, WardrobeItem } from './types';

export interface Look {
  pieces: WardrobeItem[];
  image: string | null; // null: the bare model
  verdicts: TryonVerdict[];
  open?: boolean; // the shirt over a T-shirt hangs open; undefined where that can't be chosen (`canOpen`)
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

const madeKey = (pieces: WardrobeItem[], fit?: Fit, open?: boolean) => `${fit}:${lookKey(pieces, open)}`;

/** Nothing to draw: the bare model, or a look drawn before. A profile change brings the other model, so it asks for a new one. */
export const isDrawn = (to: WardrobeItem[], fit: Fit, { look, made }: Pick<TryonState, 'look' | 'made'>, open?: boolean) =>
  !to.length || !!made[madeKey(to, fit, open)] || ((look.fit ?? fit) === fit && lookKey(to, open) === lookKey(look.pieces, look.open));

let run: AbortController | null = null;

export function clearTryon() {
  run?.abort();
  run = null;
  useTryon.setState(START);
}

/** Shows a look that already has its image. */
function show(look: Look) {
  const s = useTryon.getState();
  useTryon.setState({
    look,
    past: [...s.past, s.look].slice(-30),
    made: look.image ? { ...s.made, [madeKey(look.pieces, look.fit, look.open)]: look } : s.made,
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

/** Goes on from a saved look. One saved without `open` has its shirt buttoned. */
export function openLook(look: Look, savedId: string) {
  if (useTryon.getState().target) return;
  show({ ...look, open: canOpen(look.pieces) ? !!look.open : undefined });
  useTryon.setState({ savedId });
}

export function cancelDress() {
  run?.abort();
  run = null;
  useTryon.setState({ target: null });
}

/**
 * Shows the model in exactly `to` (`open`: with the shirt hanging open over the T-shirt, where it can). Every look is drawn from the pieces' own photos, never over the last drawing: that spoiled
 * what was already on. One drawn before comes back at once.
 */
export async function dress(to: WardrobeItem[], fit: Fit, locale: Locale, open?: boolean) {
  const { look, made, target } = useTryon.getState();
  if (target) return;
  if (isDrawn(to, fit, { look, made }, open)) {
    const known = to.length ? made[madeKey(to, fit, open)] : BARE;
    if (known && known !== look) show(known);
    return;
  }

  const isOpen = canOpen(to) ? !!open : undefined;
  const mine = new AbortController();
  run = mine;
  useTryon.setState({ target: to, error: null });
  try {
    const photos = await Promise.all(to.map((w) => wardrobePhoto(tryonPhoto(w))));
    if (mine.signal.aborted) return;
    const r = await tryOnPieces(
      {
        pieces: to.map((w, i) => ({
          id: w.id,
          slot: w.slot,
          type: w.type,
          color_hex: w.color_hex,
          image_b64: photos[i].base64,
          ...(w.cut ? { cut: w.cut } : {}),
          ...(isOpen && layerOf(w) === 'shirt' ? { worn_open: true } : {}),
        })),
        fit,
        locale,
      },
      useStore.getState().installId,
      mine.signal,
    );
    if (run !== mine) return; // cancelled, or signed out
    useTryon.setState({ target: null, left: r.remaining });
    show({ pieces: to, image: r.image, verdicts: r.pieces, fit, open: isOpen });
  } catch (e) {
    if (run !== mine) return;
    const code = e instanceof ApiError ? e.code : 'server';
    useTryon.setState({ target: null, error: code, ...(code === 'quota' ? { left: 0 } : {}) });
    if (!(e instanceof ApiError)) reportError(e);
  }
}
