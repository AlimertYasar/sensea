// What the app knows about the server: fine, closed for maintenance, or out of reach. Pure logic; see serviceWatch.ts.

export type Service =
  | { kind: 'ok' }
  | { kind: 'maintenance'; message: { tr: string; en: string } }
  | { kind: 'down' };

/** `discover`: false = closed from the admin panel; `points`: the points system is on. An older API says neither. */
export type Answer = { maintenance: boolean; message: { tr: string; en: string }; discover?: boolean; points?: boolean } | 'unreachable';

/** Is Discover open? No answer changes nothing. */
export const discoverOpen = (was: boolean, answer: Answer) => (answer === 'unreachable' ? was : answer.discover !== false);

/** Are points on? No answer changes nothing. */
export const pointsOn = (was: boolean, answer: Answer) => (answer === 'unreachable' ? was : answer.points === true);

export interface Watch {
  service: Service;
  failingSince: number | null; // when the first of the failed checks in a row began
}

export const START: Watch = { service: { kind: 'ok' }, failingSince: null };

/** A sleeping server needs about a minute to wake and a new release restarts it: only a longer silence counts as down. */
export const DOWN_AFTER_MS = 90_000;
const RETRY_MS = 8_000;
const POLL_MS = 20_000; // while a screen is up: how soon the app comes back by itself

/** The state after a check. `online`: the phone's own internet works (only matters when the server didn't answer). */
export function afterCheck(w: Watch, answer: Answer, online: boolean, startedAt: number, now: number): Watch {
  if (answer !== 'unreachable') {
    return { service: answer.maintenance ? { kind: 'maintenance', message: answer.message } : { kind: 'ok' }, failingSince: null };
  }
  // The person's own connection is the problem: never blame the server. A known maintenance stays on the screen.
  if (!online) return { service: w.service.kind === 'down' ? { kind: 'ok' } : w.service, failingSince: null };
  const failingSince = w.failingSince ?? startedAt;
  if (w.service.kind === 'maintenance') return { service: w.service, failingSince };
  return { service: now - failingSince >= DOWN_AFTER_MS ? { kind: 'down' } : w.service, failingSince };
}

/** When to check again, or null when nothing is wrong. */
export function nextCheckIn(w: Watch): number | null {
  if (w.service.kind !== 'ok') return POLL_MS;
  return w.failingSince === null ? null : RETRY_MS;
}

export function serviceText(s: Service, locale: 'tr' | 'en', words: { maintenance: string; down: string }): string {
  if (s.kind === 'maintenance') return s.message[locale]?.trim() || words.maintenance;
  return words.down;
}
