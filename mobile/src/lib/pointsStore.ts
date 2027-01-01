// What the server says about points, in memory only, and the store's packs.
import { create } from 'zustand';

import { getPoints, loadPoints } from './api';
import type { PointsView } from './points';
import { getToken, useSession } from './session';

interface PointsState {
  /** the session the rest belongs to; another account starts from nothing */
  token: string | null;
  view: PointsView | null;
  failed: boolean;
}

export const usePoints = create<PointsState>()(() => ({ token: null, view: null, failed: false }));
useSession.subscribe((s) => {
  if (s.token !== usePoints.getState().token) usePoints.setState({ token: s.token, view: null, failed: false });
});

/** Reads everything again; what was known stays when there is no answer. */
export async function readPoints(): Promise<PointsView | null> {
  const token = getToken();
  if (!token) return null;
  const view = await getPoints().catch(() => null);
  if (getToken() !== token) return null;
  usePoints.setState(view ? { token, view, failed: false } : { token, failed: true });
  return view;
}

/** Points that were paid for but not added yet (the app was closed right after paying). Returns how many came. */
export async function collectPoints(): Promise<number> {
  const token = getToken();
  if (!token) return 0;
  const { added } = await loadPoints();
  if (added && getToken() === token) await readPoints();
  return added;
}
