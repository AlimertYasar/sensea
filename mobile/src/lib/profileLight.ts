// The last 30 days as light, at the top of Profile: pure logic (no React Native imports), tested with `node --test`.
import { hasFeeling } from './journal.ts';
import { seeded, type Ribbon } from './moodLight.ts';
import type { EmotionKey, Entry } from './types';

/** Days looked back at, today included. */
export const LIGHT_DAYS = 30;
/** More records than this share the threads out. */
export const MAX_THREADS = 24;
/** Feelings named under the light. */
export const MAX_NAMED = 4;

export type FeltCount = { key: EmotionKey; n: number };
export type LightState = {
  /** never: no feeling was ever recorded; quiet: none in the last 30 days */
  state: 'never' | 'quiet' | 'full';
  /** the most frequent first; equally frequent: the most recent first */
  felt: FeltCount[];
};

type Record30 = Pick<Entry, 'createdAt' | 'tryon' | 'discover'> & { rec: { dominant: EmotionKey; plain?: boolean } };

/** Which feelings the last 30 days held. `entries` are newest first. */
export function feltLately(entries: Record30[], now: Date): LightState {
  const from = new Date(now.getFullYear(), now.getMonth(), now.getDate() - (LIGHT_DAYS - 1)).getTime();
  const counts = new Map<EmotionKey, number>();
  let ever = false;
  for (const e of entries) {
    if (!hasFeeling(e)) continue;
    ever = true;
    if (e.createdAt >= from) counts.set(e.rec.dominant, (counts.get(e.rec.dominant) ?? 0) + 1);
  }
  const felt = [...counts].map(([key, n]) => ({ key, n })).sort((a, b) => b.n - a.n); // stable: the newest stays ahead
  return { state: felt.length ? 'full' : ever ? 'quiet' : 'never', felt };
}

/** Threads for each count: one per record, or at most `max` in the same proportions with at least one for each. */
export function shareThreads(counts: number[], max = MAX_THREADS): number[] {
  const total = counts.reduce((a, b) => a + b, 0);
  if (total <= max) return counts;
  // one each first, then the rest by what is still missing from the exact share
  const out = counts.map(() => 1);
  for (let left = max - counts.length; left > 0; left--) {
    let most = 0;
    counts.forEach((n, i) => {
      if ((n * max) / total - out[i] > (counts[most] * max) / total - out[most]) most = i;
    });
    out[most]++;
  }
  return out;
}

/** The height the threads were drawn for; they keep their size in px when the night is taller or shorter. */
const DRAWN = 364;

/** The threads around `centre` (px from the top of a light `height` px tall). Same input, same threads. */
export function buildThreads(sets: { group: string; color: string; n: number }[], centre: number, height: number, alpha = 0.6): Ribbon[] {
  const rnd = seeded(77);
  const k = DRAWN / height;
  return sets.flatMap(({ group, color, n }) =>
    Array.from({ length: n }, () => ({
      group,
      color,
      base: centre / height + (rnd() - 0.5) * 0.11 * k,
      amp: (0.02 + rnd() * 0.065) * k,
      freq: 0.6 + rnd() * 1.3,
      phase: rnd() * Math.PI * 2,
      speed: (0.0003 + rnd() * 0.0004) / 6,
      width: 0.9 + rnd() * 1.3,
      haze: 14 + rnd() * 28,
      alpha,
      wobble: 0.01 * k,
    })),
  );
}

export type LightWords = {
  lightNever: string;
  lightQuiet: string;
  /** {was} */
  lightMost: string;
  /** {was}, {n} */
  lightTimes: string;
  felt: Record<EmotionKey, string>;
};

/** The sentence under the name: its text and what goes into it (see `fmt`). */
export function lightLine(w: LightWords, { state, felt }: LightState, picked: EmotionKey | null): [string, { was: string; n: number }] {
  const one = felt.find((f) => f.key === picked);
  const shown = one ?? felt[0];
  const vars = { was: shown ? w.felt[shown.key] : '', n: shown?.n ?? 0 };
  return [state === 'never' ? w.lightNever : state === 'quiet' ? w.lightQuiet : one ? w.lightTimes : w.lightMost, vars];
}
