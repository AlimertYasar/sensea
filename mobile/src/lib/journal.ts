// Journal calendar and "Saved" list: pure logic (no React Native imports) so it can be tested with `node --test`.
import type { EmotionKey, Entry } from './types';

/** Local calendar day of a timestamp, e.g. "2026-11-9" (month is 0-based, only used as a map key). */
export const dayKey = (ts: number) => {
  const d = new Date(ts);
  return `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;
};

/** Entries grouped by local day, each day newest first (input order is kept: the store is newest first). */
export function groupByDay(entries: Entry[]): Map<string, Entry[]> {
  const m = new Map<string, Entry[]>();
  for (const e of [...entries].sort((a, b) => b.createdAt - a.createdAt)) {
    const k = dayKey(e.createdAt);
    const list = m.get(k);
    if (list) list.push(e);
    else m.set(k, [e]);
  }
  return m;
}

/** The day's colour: the feeling that led most of that day's readings (ties: the larger summed share, then the newest). */
export function dayDominant(list: Entry[]): EmotionKey | null {
  if (!list.length) return null;
  const count = new Map<EmotionKey, number>();
  const share = new Map<EmotionKey, number>();
  for (const e of list) {
    count.set(e.rec.dominant, (count.get(e.rec.dominant) ?? 0) + 1);
    const s = e.rec.emotions.find((x) => x.key === e.rec.dominant)?.score ?? 0;
    share.set(e.rec.dominant, (share.get(e.rec.dominant) ?? 0) + s);
  }
  const order = [...new Set(list.map((e) => e.rec.dominant))]; // newest first
  return order.sort((a, b) => count.get(b)! - count.get(a)! || share.get(b)! - share.get(a)!)[0];
}

export interface DayCell {
  day: number;
  ts: number;
  key: string;
  entries: Entry[];
  dominant: EmotionKey | null;
  today: boolean;
  future: boolean;
}

/** Monday-first month grid (rows of 7, null = padding) for `offset` months from `now`. */
export function monthGrid(byDay: Map<string, Entry[]>, offset: number, now = new Date()) {
  const first = new Date(now.getFullYear(), now.getMonth() + offset, 1);
  const daysIn = new Date(first.getFullYear(), first.getMonth() + 1, 0).getDate();
  const lead = (first.getDay() + 6) % 7;
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const cells: (DayCell | null)[] = Array.from({ length: lead }, () => null);
  for (let d = 1; d <= daysIn; d++) {
    const ts = new Date(first.getFullYear(), first.getMonth(), d).getTime();
    const key = dayKey(ts);
    const list = byDay.get(key) ?? [];
    cells.push({ day: d, ts, key, entries: list, dominant: dayDominant(list), today: ts === today, future: ts > today });
  }
  while (cells.length % 7) cells.push(null);
  const rows: (DayCell | null)[][] = [];
  for (let i = 0; i < cells.length; i += 7) rows.push(cells.slice(i, i + 7));
  return { start: first.getTime(), rows };
}

/** Is outfit `idx` of this entry in "Saved"? */
export const isSaved = (e: Entry, idx: number) => e.favorite === idx;

/** Every saved outfit, newest first: one card per (entry, outfit). */
export function savedOutfits(entries: Entry[]): { entry: Entry; index: number }[] {
  const out: { entry: Entry; index: number }[] = [];
  for (const e of [...entries].sort((a, b) => b.createdAt - a.createdAt))
    e.rec.outfits.forEach((_, i) => {
      if (isSaved(e, i)) out.push({ entry: e, index: i });
    });
  return out;
}
