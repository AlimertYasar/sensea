// "Plan tomorrow": pure logic (no React Native imports) so it can be tested with `node --test`.
// Plans are synced per date under the key `t:<YYYY-MM-DD>`; an outfit is only made when the user presses
// the button (never automatically on a notification or app start, to keep API costs under control).
import type { EmotionKey, Occasion } from './types';

export const ACTIVITIES = ['work', 'school', 'daily', 'dinner', 'sport', 'travel'] as const;
export type Activity = (typeof ACTIVITIES)[number];

export interface Plan {
  date: string; // YYYY-MM-DD, local day
  activity: Activity;
  note?: string;
  mood?: EmotionKey | null;
  /** journal entry made from this plan (the button turns into "see outfit") */
  entryId?: string | null;
  updatedAt: number;
}

/** Monday 00:00 local time, this week or `offsetWeeks` earlier. */
export function weekStart(offsetWeeks = 0, now = new Date()) {
  const d = new Date(now);
  d.setHours(0, 0, 0, 0);
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7) - offsetWeeks * 7);
  return d.getTime();
}

export const MAX_DAYS_AHEAD = 7;
export const NOTE_MAX = 80;

/** Local calendar day as YYYY-MM-DD (not UTC: a plan for "tomorrow" must not shift at night). */
export function dateKey(d: Date): string {
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}

export function addDays(d: Date, n: number): Date {
  const out = new Date(d.getFullYear(), d.getMonth(), d.getDate(), 12); // noon: safe across DST changes
  out.setDate(out.getDate() + n);
  return out;
}

/** Tomorrow and up to seven days ahead. */
export function plannableDates(now: Date): string[] {
  return Array.from({ length: MAX_DAYS_AHEAD }, (_, i) => dateKey(addDays(now, i + 1)));
}

export function isPlannable(date: string, now: Date): boolean {
  return plannableDates(now).includes(date);
}

export function daysBetween(from: string, to: string): number {
  const p = (s: string) => {
    const [y, m, d] = s.split('-').map(Number);
    return Date.UTC(y, m - 1, d);
  };
  return Math.round((p(to) - p(from)) / 86400000);
}

export const OCCASION_FOR: Record<Activity, Occasion> = {
  work: 'work',
  school: 'everyday',
  daily: 'everyday',
  dinner: 'date',
  sport: 'sport',
  travel: 'travel',
};

/** Validates and normalises a plan; returns null when it can't be saved. */
export function makePlan(
  input: { date: string; activity: string; note?: string; mood?: EmotionKey | null },
  now: Date,
): Plan | null {
  if (!isPlannable(input.date, now)) return null;
  if (!(ACTIVITIES as readonly string[]).includes(input.activity)) return null;
  const note = (input.note ?? '').replace(/\s+/g, ' ').trim().slice(0, NOTE_MAX);
  return {
    date: input.date,
    activity: input.activity as Activity,
    ...(note ? { note } : {}),
    mood: input.mood ?? null,
    entryId: null,
    updatedAt: now.getTime(),
  };
}

export function planFor(plans: Plan[], date: string): Plan | undefined {
  return plans.find((p) => p.date === date);
}

/** Drop plans for days that have passed (keep today's). */
export function prune(plans: Plan[], now: Date): Plan[] {
  const today = dateKey(now);
  return plans.filter((p) => p.date >= today);
}

/** Plans that get a morning notification: today (if the time hasn't passed) up to seven days ahead. */
export function upcoming(plans: Plan[], now: Date): Plan[] {
  const today = dateKey(now);
  return plans.filter((p) => p.date >= today && daysBetween(today, p.date) <= MAX_DAYS_AHEAD).sort((a, b) => a.date.localeCompare(b.date));
}

export interface PlanWords {
  activity: Record<Activity, string>;
  moodWord: Record<EmotionKey, string>;
  /** e.g. "Bugün planım: {activity}." */
  today: string;
}

/**
 * The text sent to the outfit engine. With a mood it carries the feeling; without one it only states the
 * plan (activity + note), and the outfit leans on the activity, the weather and the saved style.
 */
export function planText(plan: Plan, w: PlanWords): string {
  const parts = [w.today.replace('{activity}', w.activity[plan.activity])];
  if (plan.mood) parts.push(w.moodWord[plan.mood]);
  if (plan.note) parts.push(plan.note);
  return parts.join(' ').slice(0, 600);
}

/** "Bugünün planı: Toplantı · 8°C" */
export function planLine(label: string, activity: string, tempC: number | null | undefined): string {
  return tempC == null ? `${label}: ${activity}` : `${label}: ${activity} · ${Math.round(tempC)}°C`;
}

/** When the morning notification for a plan fires, or null if that moment has passed. */
export function morningTime(plan: Plan, hour: number, minute: number, now: Date): Date | null {
  const [y, m, d] = plan.date.split('-').map(Number);
  const at = new Date(y, m - 1, d, hour, minute);
  return at.getTime() > now.getTime() ? at : null;
}
