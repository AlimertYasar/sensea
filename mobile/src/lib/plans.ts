// What the paywall may say about prices (no React Native imports, so `node --test` can read it). Every number comes from the
// store or is worked out from its prices; none is written in the app.
import { moneyLike } from './money.ts';

export type Period = 'month' | 'year';
export interface PlanLike {
  tier: string;
  period: Period;
  /** the store's own text */
  price: string;
  amount: number;
}

export const planOf = <P extends PlanLike>(plans: P[] | null, tier: string, period: Period): P | null =>
  plans?.find((p) => p.tier === tier && p.period === period) ?? null;

/** The plan a card stands for: a tier without a yearly plan keeps its monthly one. */
export const shownPlan = <P extends PlanLike>(plans: P[] | null, tier: string, period: Period): P | null =>
  planOf(plans, tier, period) ?? planOf(plans, tier, 'month');

/** The choice is there only when the store sells a yearly plan (and the monthly one to compare it with). */
export const sellsYearly = (plans: PlanLike[] | null) => ['premium', 'plus'].some((tier) => !!planOf(plans, tier, 'year') && !!planOf(plans, tier, 'month'));

export interface Saving {
  /** whole percent, rounded down: never more than it is */
  percent: number;
  /** a year of monthly payments minus the yearly price */
  saved: string;
}

/** What a year costs a month, and what it saves next to twelve monthly payments (null when it saves nothing). */
export function yearly(plans: PlanLike[] | null, tier: string): { monthly: string | null; saving: Saving | null } | null {
  const year = planOf(plans, tier, 'year');
  if (!year || !(year.amount > 0)) return null;
  const month = planOf(plans, tier, 'month');
  const full = month ? Math.round(month.amount * 1200) : 0; // in cents: 199.99 * 12 isn't exact
  const less = full - Math.round(year.amount * 100);
  const percent = full > 0 ? Math.floor((less * 100) / full) : 0;
  const saved = less > 0 ? moneyLike(year.price, less / 100, true) : null;
  return { monthly: moneyLike(year.price, year.amount / 12), saving: percent > 0 && saved ? { percent, saved } : null };
}

/** The store answered without something we sell, or didn't answer: say so and offer another try. */
export const storeDown = (plans: PlanLike[] | null, sells: boolean): boolean =>
  sells && !!plans && !['premium', 'plus'].every((tier) => planOf(plans, tier, 'month') || planOf(plans, tier, 'year'));

/** Up in the order the stores put the plans in (Plus over Premium, a year over a month): the change is made and paid at once.
 * Down: it starts when what is paid now ends. */
const level = (tier: string, period: Period) => (tier === 'plus' ? 2 : 0) + (period === 'year' ? 1 : 0);
export const goesUp = (from: { tier: string; period: Period }, to: { tier: string; period: Period }) =>
  level(to.tier, to.period) > level(from.tier, from.period);

/** Tier and period from a product's name ("sensea_plus_yearly"). */
export const readProduct = (id: string): { tier: 'premium' | 'plus'; period: Period } => ({
  tier: id.includes('plus') ? 'plus' : 'premium',
  period: /year|annual/i.test(id) ? 'year' : 'month',
});
