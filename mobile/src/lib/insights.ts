import { EMOTIONS } from './catalog';
import { hasFeeling } from './journal';
import { type Family, familyOf } from './prefs';
import type { EmotionKey, Entry } from './types';

const DAY = 86400000;
const POSITIVE: EmotionKey[] = ['happy', 'excited', 'calm', 'confident'];

export interface WeekSummary {
  start: number; // Monday 00:00
  end: number;
  readings: number;
  days: number; // distinct days with a reading
  worn: number;
  mix: { key: EmotionKey; share: number }[]; // averaged emotion shares, sorted
  top: EmotionKey | null;
  positive: number; // 0..1 share of pleasant emotions
  colors: Family[]; // most worn / chosen colour families
}

export function weekStart(offsetWeeks = 0, now = new Date()) {
  const d = new Date(now);
  d.setHours(0, 0, 0, 0);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7) - offsetWeeks * 7);
  return d.getTime();
}

export function summarizeWeek(entries: Entry[], offsetWeeks = 0, now = new Date()): WeekSummary {
  const start = weekStart(offsetWeeks, now);
  const end = start + 7 * DAY;
  const list = entries.filter((e) => hasFeeling(e) && e.createdAt >= start && e.createdAt < end);
  const sums = Object.fromEntries(EMOTIONS.map((k) => [k, 0])) as Record<EmotionKey, number>;
  for (const e of list) for (const x of e.rec.emotions) sums[x.key] = (sums[x.key] ?? 0) + x.score;
  const n = Math.max(1, list.length);
  const mix = EMOTIONS.map((key) => ({ key, share: sums[key] / n }))
    .filter((m) => m.share > 0)
    .sort((a, b) => b.share - a.share);

  // Colours: what was actually worn first, then hearted/liked, then the in-tune outfit.
  const fam = new Map<Family, number>();
  for (const e of list) {
    const idx = e.worn ?? e.favorite ?? Number(Object.keys(e.feedback ?? {}).find((k) => e.feedback?.[Number(k)] === 'like') ?? 0);
    const weight = e.worn !== null && e.worn !== undefined ? 3 : e.favorite !== null ? 2 : 1;
    for (const it of e.rec.outfits[idx]?.items ?? []) {
      if (it.slot === 'accessory') continue;
      const f = familyOf(it.color_hex);
      fam.set(f, (fam.get(f) ?? 0) + weight);
    }
  }
  const colors = [...fam.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4).map(([f]) => f);

  return {
    start,
    end,
    readings: list.length,
    days: new Set(list.map((e) => new Date(e.createdAt).toDateString())).size,
    worn: list.filter((e) => e.worn !== null && e.worn !== undefined).length,
    mix,
    top: mix[0]?.key ?? null,
    positive: list.length ? POSITIVE.reduce((a, k) => a + sums[k], 0) / n : 0,
    colors,
  };
}

// ---------------------------------------------------------------- monthly report
export interface MonthReport {
  start: number;
  end: number;
  readings: number;
  days: number;
  streak: number; // most days in a row with a reading
  feelings: { key: EmotionKey; days: number }[]; // main feeling of each day, counted
  top: EmotionKey | null;
  positive: number; // 0..1
  prevPositive: number | null;
  worn: Family[]; // colours chosen most
  happyColors: Family[]; // colours chosen on pleasant days
}

function chosenFamilies(list: Entry[]): Family[] {
  const fam = new Map<Family, number>();
  for (const e of list) {
    const idx = e.worn ?? e.favorite ?? 0;
    const weight = e.worn != null ? 3 : e.favorite != null ? 2 : 1;
    for (const it of e.rec.outfits[idx]?.items ?? []) {
      if (it.slot === 'accessory') continue;
      const f = familyOf(it.color_hex);
      fam.set(f, (fam.get(f) ?? 0) + weight);
    }
  }
  return [...fam.entries()].sort((a, b) => b[1] - a[1]).map(([f]) => f);
}

function positiveShare(list: Entry[]) {
  if (!list.length) return 0;
  let p = 0;
  for (const e of list) for (const x of e.rec.emotions) if (POSITIVE.includes(x.key)) p += x.score;
  return p / list.length;
}

export function summarizeMonth(entries: Entry[], offsetMonths = 0, now = new Date()): MonthReport {
  const first = new Date(now.getFullYear(), now.getMonth() + offsetMonths, 1);
  const next = new Date(first.getFullYear(), first.getMonth() + 1, 1);
  const prevFirst = new Date(first.getFullYear(), first.getMonth() - 1, 1);
  const list = entries.filter((e) => hasFeeling(e) && e.createdAt >= first.getTime() && e.createdAt < next.getTime());
  const prev = entries.filter((e) => hasFeeling(e) && e.createdAt >= prevFirst.getTime() && e.createdAt < first.getTime());

  // one main feeling per day: the newest reading of that day (entries are newest first)
  const byDay = new Map<string, Entry>();
  for (const e of list) {
    const k = new Date(e.createdAt).toDateString();
    if (!byDay.has(k)) byDay.set(k, e);
  }
  const counts = new Map<EmotionKey, number>();
  for (const e of byDay.values()) counts.set(e.rec.dominant, (counts.get(e.rec.dominant) ?? 0) + 1);
  const feelings = [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([key, days]) => ({ key, days }));

  // longest run of consecutive days
  const dayNums = [...byDay.keys()].map((k) => Math.floor(new Date(k).getTime() / DAY)).sort((a, b) => a - b);
  let streak = 0;
  let run = 0;
  dayNums.forEach((d, i) => {
    run = i > 0 && d - dayNums[i - 1] === 1 ? run + 1 : 1;
    streak = Math.max(streak, run);
  });

  const pleasant = list.filter((e) => POSITIVE.includes(e.rec.dominant));
  return {
    start: first.getTime(),
    end: next.getTime(),
    readings: list.length,
    days: byDay.size,
    streak,
    feelings,
    top: feelings[0]?.key ?? null,
    positive: positiveShare(list),
    prevPositive: prev.length ? positiveShare(prev) : null,
    worn: chosenFamilies(list).slice(0, 5),
    happyColors: chosenFamilies(pleasant).slice(0, 4),
  };
}
