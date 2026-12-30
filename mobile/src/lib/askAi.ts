import { router } from 'expo-router';

import { saveConsent } from './api';
import { AI_VERSION, aiState, type AiState } from './consent';
import { track } from './monitoring';
import { updateAccount, useSession } from './session';
import { useStore } from './store';

// Nothing is sent to the AI companies before the person allows it. Every way in asks here first; the server refuses on its
// own too (consent.py).

/** What needs AI, for the reason shown to someone who said no. */
export type AiFeature = 'outfit' | 'render' | 'piece' | 'tryon' | 'share';

export const aiNow = (): AiState => aiState(useSession.getState().account, useStore.getState().profile.guestAi);

export function useAi(): AiState {
  const account = useSession((s) => s.account);
  const guest = useStore((s) => s.profile.guestAi);
  return aiState(account, guest);
}

let waiting: ((on: boolean) => void) | null = null;

/** Opens the permission sheet; resolves to whether AI is allowed once it is closed. `why`: the feature that needs it, after a no. */
export function openPermission(why?: AiFeature): Promise<boolean> {
  waiting?.(false);
  return new Promise((done) => {
    waiting = done;
    router.push({ pathname: '/permission', params: why ? { why } : {} });
  });
}

/** The permission sheet has left. */
export function permissionClosed() {
  const done = waiting;
  waiting = null;
  done?.(aiNow() === 'on');
}

/** Whether `feature` may use AI. Asks when it was never answered; after a no it asks again, saying why this needs it. */
export async function needAi(feature: AiFeature): Promise<boolean> {
  const now = aiNow();
  if (now === 'on') return true;
  return openPermission(now === 'off' ? feature : undefined);
}

/**
 * Before an outfit. A feeling is read by AI, so it needs the permission. An outfit from the wardrobe without a feeling is made
 * either way: the question comes once, and after "not now" the server's own rules make it and nothing leaves for the AI companies.
 */
export async function mayMake(feeling: boolean): Promise<boolean> {
  if (feeling) return needAi('outfit');
  if (aiNow() === 'ask') await openPermission();
  return true;
}

/** Writes the answer down: in the account, or on the phone for a guest. Throws when a yes, or taking it back, couldn't be saved. */
export async function answerAi(on: boolean, takenBack = false) {
  const account = useSession.getState().account;
  if (!account) useStore.getState().setProfile({ guestAi: { on, v: AI_VERSION, at: Date.now() } });
  else {
    // "not now" holds here at once, also offline; the other two only once they are on record
    if (!on && !takenBack) await updateAccount({ ...account, ai: false, ai_at: null });
    try {
      await updateAccount((await saveConsent(on ? { ai: true, ai_version: AI_VERSION } : { ai: false })).account);
    } catch (e) {
      if (on || takenBack) throw e;
    }
  }
  track(on ? 'ai_allowed' : takenBack ? 'ai_withdrawn' : 'ai_refused');
}
