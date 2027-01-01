// What the Points page says: pure logic (no React Native imports), tested with `node --test`. The rules live on the server
// (backend points_rules.py): nothing here decides what is earned or spent, only how it is written.
import type { Ribbon } from './moodLight.ts';
import { moneyLike } from './money.ts';
import { buildThreads } from './profileLight.ts';

export type Step = { key: 'profile' | 'outfit' | 'piece'; done: boolean };
/** This week's task. `weeks`: completed weeks until the next point, this one included; 0 = a badge only. */
export type Task = { need: number; days: number; done: boolean; weeks: number; bonus: number; days_left: number; hard: boolean };
export type Move = { why: string; kind: 'gift' | 'bought'; n: number; at: number };
export type PackInfo = { id: string; points: number };

/** GET /v1/points */
export interface PointsView {
  on: boolean;
  gift: number;
  bought: number;
  total: number;
  /** earned, but held back: the gifts are full, or the person isn't confirmed yet */
  waiting: number;
  cap: number;
  /** studio photos brought by a point, still unused */
  studio: number;
  studio_per_point: number;
  proven: boolean;
  first_steps: { steps: Step[]; points: number; ends_at: number } | null;
  task: Task | null;
  calm: boolean;
  /** days the easier week asks for */
  calm_days: number;
  packs: PackInfo[];
  history: Move[];
  invite_offer: boolean;
}

export type PointWords = {
  /** {n} */
  pointsHave: string;
  pointsNone: string;
  /** {n}, {m} */
  pointsWorth: string;
  /** {n} */
  pointsStudio: string;
  pointsLight: string;
  taskOne: string;
  /** {n} */
  taskDays: string;
  taskBadge: string;
  taskLast: string;
  taskWeek: string;
  taskTwo: string;
  /** {n} */
  taskMore: string;
  taskDone: string;
  taskDoneBadge: string;
  /** {n} */
  taskDoneMore: string;
  /** {n} */
  taskBonus: string;
};

type Line = [string, Record<string, number>?];

/** The sentence at the top and the line under it. */
export function headline(w: PointWords, p: Pick<PointsView, 'total' | 'studio' | 'studio_per_point'>): { title: Line; lines: Line[] } {
  const extra: Line[] = p.studio > 0 ? [[w.pointsStudio, { n: p.studio }]] : [];
  return p.total > 0
    ? { title: [w.pointsHave, { n: p.total }], lines: [[w.pointsWorth, { n: p.total, m: p.total * p.studio_per_point }], ...extra] }
    : { title: [w.pointsNone], lines: [[w.pointsLight], ...extra] };
}

export const taskTitle = (w: PointWords, t: Task): Line => (t.need === 1 ? [w.taskOne] : [w.taskDays, { n: t.need }]);

/** What the task brings, said the way the server promised it on Monday. */
export function taskReward(w: PointWords, t: Task): Line {
  if (t.done) return t.weeks === 0 ? [w.taskDoneBadge] : t.weeks === 1 ? [w.taskDone] : [w.taskDoneMore, { n: t.weeks - 1 }];
  if (t.weeks === 0) return [w.taskBadge];
  if (t.weeks === 1) return t.need - t.days === 1 && t.need > 1 ? [w.taskLast] : [w.taskWeek];
  return t.weeks === 2 ? [w.taskTwo] : [w.taskMore, { n: t.weeks }];
}

/** What one point costs in this pack, in the store's own way of writing money. */
export const perPoint = (priceString: string, price: number, points: number): string | null =>
  price > 0 && points > 0 ? moneyLike(priceString, price / points) : null;

const KNOWN = ['welcome', 'invite', 'task', 'streak', 'admin', 'image', 'studio', 'buy', 'refund', 'moved_images', 'moved_credits'] as const;
export type Why = (typeof KNOWN)[number];
/** A kind of movement this version doesn't know yet has no name of its own. */
export const whyOf = (why: string): Why | null => (KNOWN as readonly string[]).includes(why) ? (why as Why) : null;
/** "+1", "−1" */
export const signed = (n: number) => (n < 0 ? `\u2212${-n}` : `+${n}`);

export const MAX_LIGHTS = 10;
const GOLD = '#FFC93C';
const UNLIT = '#5B6B80';

/** One golden thread for each point, at most ten; before the first one a single faint thread. */
export const pointLights = (total: number, centre: number, height: number): Ribbon[] =>
  total > 0
    ? buildThreads([{ group: 'point', color: GOLD, n: Math.min(total, MAX_LIGHTS) }], centre, height)
    : buildThreads([{ group: 'point', color: UNLIT, n: 1 }], centre, height, 0.5);
