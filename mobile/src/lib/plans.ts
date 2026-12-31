// What the paywall may say about prices (no React Native imports, so `node --test` can read it).

interface PlanLike {
  tier: string;
  period: string;
  price: string;
}

/** On a phone only the store knows the price (country, currency), so nothing is written until it answers. */
export function priceOf(plans: PlanLike[] | null, tier: string, phone: boolean, written: string): string | null {
  return plans?.find((p) => p.tier === tier && p.period === 'month')?.price ?? (phone ? null : written);
}

/** The store answered without something we sell, or didn't answer: say so and offer another try. */
export const storeDown = (plans: PlanLike[] | null, sells: boolean): boolean =>
  sells && !!plans && !['premium', 'plus'].every((tier) => plans.some((p) => p.tier === tier));
