import type { Account } from './session';

// What people agree to. The same two values are in the API's consent.py (compared in backend/tests/test_legal_texts.py):
// changing the meaning of a text means a new date in both, and everyone is asked again.

/** Terms of Use, the KVKK notice and the age statement. */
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

/** The boxes on the sign-up form and on the page for existing accounts. None starts ticked. */
export interface Boxes {
  terms: boolean;
  notice: boolean;
  age: boolean;
  /** optional */
  ai: boolean;
}
export const NO_BOXES: Boxes = { terms: false, notice: false, age: false, ai: false };
export const boxesDone = (b: Boxes) => b.terms && b.notice && b.age;

export interface Agreed {
  terms: boolean;
  notice: boolean;
  age: boolean;
  version: string;
  ai?: true;
  ai_version?: string;
  ai_at?: number; // seconds
}

/** What sign-up sends. Someone who allowed AI as a guest isn't asked again: that answer, with its own time, goes along. */
export function agreed(b: Boxes, guest: GuestAi | null): Agreed {
  const texts = { terms: b.terms, notice: b.notice, age: b.age, version: TEXTS_VERSION };
  if (guest && aiState(null, guest) === 'on') return { ...texts, ai: true, ai_version: guest.v, ai_at: Math.floor(guest.at / 1000) };
  return b.ai ? { ...texts, ai: true, ai_version: AI_VERSION } : texts;
}
