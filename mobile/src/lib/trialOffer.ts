// Premium 7-day free trial offer, shown when a free user's weekly realistic images run out.
// Pure logic (no React Native imports) so it can be tested with `node --test`.
//
// We never promise a trial the store won't give:
// - iOS: the product needs a free 7-day introductory offer AND RevenueCat must say the user is ELIGIBLE
//   (UNKNOWN counts as not eligible, as RevenueCat recommends).
// - Android: Google Play only lists "new customer acquisition" offers the user is eligible for, so a free
//   7-day phase in `subscriptionOptions` is the signal. Offers tagged `rc-ignore-offer` are skipped.

export const TRIAL_DAYS = 7;

export type Platform = 'ios' | 'android' | 'web';
/** Mirrors RevenueCat's INTRO_ELIGIBILITY_STATUS values. */
export const ELIGIBLE = 2;

interface PeriodLike {
  unit: string;
  value: number;
}
interface PhaseLike {
  billingPeriod: PeriodLike;
  price: { amountMicros: number };
}
export interface OptionLike {
  id: string;
  isBasePlan: boolean;
  tags: string[];
  freePhase: PhaseLike | null;
}
export interface PackageLike {
  identifier: string;
  packageType?: string;
  product: {
    identifier: string;
    priceString: string;
    subscriptionPeriod?: string | null;
    introPrice: { price: number; periodUnit: string; periodNumberOfUnits: number; cycles?: number } | null;
    subscriptionOptions: OptionLike[] | null;
  };
}

export interface TrialOffer {
  packageId: string;
  productId: string;
  /** Android subscription option to buy (base plan + offer); null on iOS. */
  optionId: string | null;
  /** Price after the trial, as the store formats it. */
  price: string;
  days: number;
}

export function isSevenDays(unit: string, n: number): boolean {
  return (unit === 'DAY' && n === TRIAL_DAYS) || (unit === 'WEEK' && n === 1);
}

const isPremiumMonthly = (p: PackageLike) =>
  !p.product.identifier.toLowerCase().includes('plus') &&
  (p.packageType ? p.packageType === 'MONTHLY' : p.product.subscriptionPeriod === 'P1M');

/**
 * The Premium monthly package with a free 7-day trial the user can actually get, or null.
 * `iosEligibility` maps product id → RevenueCat intro eligibility status (iOS only).
 */
export function findTrialOffer(
  pkgs: PackageLike[],
  platform: Platform,
  iosEligibility: Record<string, number> = {},
): TrialOffer | null {
  for (const p of pkgs.filter(isPremiumMonthly)) {
    if (platform === 'ios') {
      const ip = p.product.introPrice;
      if (ip && ip.price === 0 && isSevenDays(ip.periodUnit, ip.periodNumberOfUnits) && (ip.cycles ?? 1) === 1 &&
        iosEligibility[p.product.identifier] === ELIGIBLE) {
        return { packageId: p.identifier, productId: p.product.identifier, optionId: null, price: p.product.priceString, days: TRIAL_DAYS };
      }
    } else if (platform === 'android') {
      const opt = (p.product.subscriptionOptions ?? []).find(
        (o) => !o.isBasePlan && !o.tags.includes('rc-ignore-offer') && o.freePhase && o.freePhase.price.amountMicros === 0 &&
          isSevenDays(o.freePhase.billingPeriod.unit, o.freePhase.billingPeriod.value),
      );
      if (opt) {
        return { packageId: p.identifier, productId: p.product.identifier, optionId: opt.id, price: p.product.priceString, days: TRIAL_DAYS };
      }
    }
  }
  return null;
}

/** ISO week key, e.g. "2026-W50" (local time). */
export function weekKey(d: Date = new Date()): string {
  const t = new Date(d.getFullYear(), d.getMonth(), d.getDate(), 12);
  const day = (t.getDay() + 6) % 7; // Monday = 0
  t.setDate(t.getDate() - day + 3); // Thursday of this week decides the year
  const firstThu = new Date(t.getFullYear(), 0, 4, 12);
  const week = 1 + Math.round(((t.getTime() - firstThu.getTime()) / 86400000 - 3 + ((firstThu.getDay() + 6) % 7)) / 7);
  return `${t.getFullYear()}-W${String(week).padStart(2, '0')}`;
}

/** Only free users who just hit the weekly image limit, at most once a week. */
export function shouldOfferTrial(o: { tier: string; code: string; lastWeek?: string | null; now?: Date }): boolean {
  return o.tier === 'free' && o.code === 'quota' && o.lastWeek !== weekKey(o.now);
}

/**
 * Follows a store trial to its end so conversions can be counted.
 * `periodType` is the active entitlement's period type from RevenueCat (TRIAL, NORMAL, INTRO...), null when none is active.
 */
export function trialTransition(
  wasInTrial: boolean,
  periodType: string | null,
): { inTrial: boolean; event: 'trial_converted' | 'trial_expired' | null } {
  if (periodType === 'TRIAL') return { inTrial: true, event: null };
  if (!wasInTrial) return { inTrial: false, event: null };
  return { inTrial: false, event: periodType ? 'trial_converted' : 'trial_expired' };
}
