// The look being put together on the "try on a model" tab. In memory only: it survives switching tabs and screens (a
// drawing in progress goes on), and is gone when the app closes. What the user saves goes to "My outfits".
import { create } from 'zustand';

import { paysByPoint } from './access';
import { ApiError, tryOnFixed, tryOnPieces, type ApiErrorCode } from './api';
import { wardrobePhoto } from './media';
import { reportError } from './monitoring';
import { withPoint } from './spend';
import { useStore } from './store';
import { canOpen, followLook, layerOf, lookKey, tryonPhoto, type Tucks, waistTop } from './tryon';
import type { Fit, Locale, TryonVerdict, Tuck, WardrobeItem } from './types';

export interface Look {
  pieces: WardrobeItem[];
  image: string | null; // null: the bare model
  verdicts: TryonVerdict[];
  open?: boolean; // the shirt over a T-shirt hangs open; undefined where that can't be chosen (`canOpen`)
  tuck?: Tuck; // the top inside or outside the trousers; undefined where that can't be chosen, or isn't known (saved earlier)
  fixing?: boolean; // a fault was found: a corrected drawing is on its way and takes this one's place
  imageId?: string | null; // the server's name for the image: a report can bring a free redo
  fit?: Fit; // whose model it is drawn on; unknown for a look opened from "My outfits"
}

const BARE: Look = { pieces: [], image: null, verdicts: [] };

interface TryonState {
  look: Look;
  past: Look[]; // for "undo"
  made: Record<string, Look>; // by `madeKey`: every look drawn so far, so going back to one is free and instant
  target: WardrobeItem[] | null; // being drawn now
  left: number | null;
  points: number | null; // held, as the server last said
  error: ApiErrorCode | null;
  tucks: Tucks; // inside or outside, as chosen for each top
  savedId: string | null; // the journal entry of the look on screen
}

const START: TryonState = { look: BARE, past: [], made: {}, target: null, left: null, points: null, error: null, tucks: {}, savedId: null };
export const useTryon = create<TryonState>()(() => START);

const madeKey = (pieces: WardrobeItem[], fit?: Fit, open?: boolean, tuck?: Tuck) => `${fit}:${lookKey(pieces, open, tuck)}`;

/** Nothing to draw: the bare model, or a look drawn before. A profile change brings the other model, so it asks for a new one. */
export const isDrawn = (to: WardrobeItem[], fit: Fit, { look, made }: Pick<TryonState, 'look' | 'made'>, open?: boolean, tuck?: Tuck) =>
  !to.length || !!made[madeKey(to, fit, open, tuck)] ||
  ((look.fit ?? fit) === fit && lookKey(to, open, tuck) === lookKey(look.pieces, look.open, look.tuck));

let run: AbortController | null = null;
let fixes = new AbortController(); // corrections still being waited for; they outlive a cancelled drawing

export function clearTryon() {
  run?.abort();
  run = null;
  fixes.abort();
  fixes = new AbortController();
  useTryon.setState(START);
}

/** Shows a look that already has its image. */
function show(look: Look) {
  const s = useTryon.getState();
  useTryon.setState({
    look,
    past: [...s.past, s.look].slice(-30),
    made: look.image ? { ...s.made, [madeKey(look.pieces, look.fit, look.open, look.tuck)]: look } : s.made,
    error: null,
    savedId: null,
  });
}

/** Puts the corrected drawing in the place of the first one, wherever that is kept by now: on screen, or a step back. */
async function awaitFix(first: Look, key: string, installId: string) {
  const { signal } = fixes;
  let next: Look = { ...first, fixing: undefined };
  try {
    const r = await tryOnFixed(key, installId, signal);
    next = { ...next, image: r.image, verdicts: r.pieces, imageId: r.image_id ?? first.imageId };
    if (!signal.aborted) useTryon.setState({ left: r.remaining, ...(r.points_left == null ? {} : { points: r.points_left }) });
  } catch (e) {
    if (!(e instanceof ApiError)) reportError(e); // the first drawing stays, with its notes
  }
  if (signal.aborted) return; // signed out
  const swap = (l: Look) => (l === first ? next : l);
  useTryon.setState((s) => ({
    look: swap(s.look),
    past: s.past.map(swap),
    made: Object.fromEntries(Object.entries(s.made).map(([k, l]) => [k, swap(l)])),
  }));
}

export function undo() {
  const { past, target, tucks } = useTryon.getState();
  if (!past.length || target) return;
  const look = past[past.length - 1];
  useTryon.setState({ look, past: past.slice(0, -1), tucks: followLook(tucks, look), error: null, savedId: null });
}

export function startOver() {
  if (!useTryon.getState().target) show(BARE);
}

/** Goes on from a saved look. One saved without `open` has its shirt buttoned. */
export function openLook(look: Look, savedId: string) {
  if (useTryon.getState().target) return;
  const open = canOpen(look.pieces) ? !!look.open : undefined;
  const known = { ...look, open, tuck: waistTop(look.pieces, open) ? look.tuck : undefined };
  show(known);
  useTryon.setState((s) => ({ savedId, tucks: followLook(s.tucks, known) }));
}

export function cancelDress() {
  run?.abort();
  run = null;
  useTryon.setState({ target: null });
}

/**
 * Shows the model in exactly `to` (`open`: with the shirt hanging open over the T-shirt, where it can; `tuck`: the top inside or
 * outside the trousers). Every look is drawn from the pieces' own photos, never over the last drawing: that spoiled what was
 * already on. One drawn before comes back at once. `redraw`: the reported image of this same look, drawn again for free.
 */
export async function dress(to: WardrobeItem[], fit: Fit, locale: Locale, open?: boolean, tuck?: Tuck, redraw?: string) {
  const { look, made, target } = useTryon.getState();
  if (target) return;
  if (!redraw && isDrawn(to, fit, { look, made }, open, tuck)) {
    const known = to.length ? made[madeKey(to, fit, open, tuck)] : BARE;
    if (known && known !== look) show(known);
    return;
  }

  const isOpen = canOpen(to) ? !!open : undefined;
  const state = useStore.getState();
  const { installId } = state;
  const mine = new AbortController();
  run = mine;
  useTryon.setState({ target: to, error: null });
  try {
    const photos = await Promise.all(to.map((w) => wardrobePhoto(tryonPhoto(w))));
    if (mine.signal.aborted) return;
    const input = {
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
        ...(tuck ? { tuck } : {}),
    };
    const send = (more: { points?: boolean; redraw?: string }) => tryOnPieces({ ...input, ...more }, installId, mine.signal);
    const r = redraw ? await send({ redraw }) : await withPoint('image', (points) => send(points ? { points } : {}), paysByPoint(state));
    if (run !== mine) return; // cancelled, or signed out
    useTryon.setState({ target: null, left: r.remaining, points: r.points_left ?? null });
    const drawn: Look = { pieces: to, image: r.image, verdicts: r.pieces, fit, open: isOpen, tuck, imageId: r.image_id, ...(r.fixing ? { fixing: true } : {}) };
    show(drawn);
    useStore.getState().markDid('tryon');
    if (r.fixing) void awaitFix(drawn, r.fixing, installId);
  } catch (e) {
    if (run !== mine) return;
    const code = e instanceof ApiError ? e.code : 'server';
    if (code === 'cancelled') return useTryon.setState({ target: null }); // no point was to be spent
    useTryon.setState({ target: null, error: code, ...(code === 'quota' ? { left: 0 } : {}) });
    if (!(e instanceof ApiError)) reportError(e);
  }
}
