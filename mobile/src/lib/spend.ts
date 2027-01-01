import { router } from 'expo-router';

import { ApiError } from './api';
import { track } from './monitoring';
import { usePoints } from './pointsStore';

// A point is never spent without the person's yes. The server refuses a request that doesn't carry it ("POINTS_NEEDED"); the
// answer is asked for here, on a see-through page (app/spend.tsx), and the same request goes again with it.

export type Spend = 'image' | 'studio';

let waiting: ((yes: boolean) => void) | null = null;

/** Opens the sheet; resolves to whether a point may be spent, once it has closed. */
function askPoint(what: Spend): Promise<boolean> {
  waiting?.(false);
  track('points_ask');
  return new Promise((done) => {
    waiting = done;
    router.push({ pathname: '/spend', params: { what } });
  });
}

/** The sheet has left. */
export function spendClosed(yes: boolean) {
  const done = waiting;
  waiting = null;
  done?.(yes);
}

/**
 * Runs `make`, which sends the request. `agreed`: the button that was tapped already said "1 puan". Throws `cancelled` when
 * the person doesn't want to spend a point, or has none.
 */
export async function withPoint<T>(what: Spend, make: (points: boolean) => Promise<T>, agreed = false): Promise<T> {
  // known to have none: the sheet comes at once, not after the photos have been sent
  if (agreed && usePoints.getState().view?.total === 0 && !(await askPoint(what))) throw new ApiError('cancelled');
  let yes = agreed;
  for (;;) {
    try {
      return await make(yes);
    } catch (e) {
      const code = e instanceof ApiError ? e.code : null;
      if (code !== 'points_needed' && code !== 'no_points') throw e;
      if (!(await askPoint(what))) throw new ApiError('cancelled');
      yes = true;
    }
  }
}
