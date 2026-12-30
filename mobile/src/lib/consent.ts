import type { Account } from './session';

// What people agree to. The same two values are in the API's consent.py (compared in backend/tests/test_legal_texts.py):
// changing the meaning of a text means a new date in both, and everyone is asked again.

/** Terms of Use and the KVKK notice. */
export const TEXTS_VERSION = '2026-12-30';
/** The explicit consent to AI (the /consent page). */
export const AI_VERSION = '2026-12-30';

/** A guest's answer, kept on the phone until there is an account. */
export interface GuestAi {
  on: boolean;
  v: string;
  at: number;
}

/** on: allowed. off: refused or taken back. ask: never answered. */
export type AiState = 'on' | 'off' | 'ask';

/** With an account only the account's answer counts, whatever was allowed on this phone before. */
export function aiState(account: Pick<Account, 'ai'> | null, guest: GuestAi | null): AiState {
  if (account) return account.ai === true ? 'on' : account.ai === false ? 'off' : 'ask';
  if (!guest || (guest.on && guest.v !== AI_VERSION)) return 'ask';
  return guest.on ? 'on' : 'off';
}

/** The two boxes on the sign-up form and on the page for existing accounts. Neither starts ticked; AI is asked apart (askAi.ts). */
export interface Boxes {
  terms: boolean;
  notice: boolean;
}
export const NO_BOXES: Boxes = { terms: false, notice: false };
export const boxesDone = (b: Boxes) => b.terms && b.notice;

export interface Agreed extends Boxes {
  version: string;
  ai?: true;
  ai_version?: string;
  ai_at?: number; // seconds
  ai_refused?: true;
}

/** What sign-up sends. What someone answered about AI as a guest goes along (a yes with its own time), so it isn't asked again. */
export function agreed(b: Boxes, guest: GuestAi | null): Agreed {
  const texts = { ...b, version: TEXTS_VERSION };
  if (guest && aiState(null, guest) === 'on') return { ...texts, ai: true, ai_version: guest.v, ai_at: Math.floor(guest.at / 1000) };
  return guest?.on === false ? { ...texts, ai_refused: true } : texts;
}
