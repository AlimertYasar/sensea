// Website build: subscriptions are only sold through the App Store / Google Play for now,
// so the RevenueCat SDK (~1 MB) is left out of the web bundle. Same API as purchases.ts.
import { DEV_TIER } from './api';
import type { Period } from './plans';
import type { PackInfo } from './points';
import { useStore } from './store';
import type { Tier } from './types';

// Local UI checks only (EXPO_PUBLIC_FAKE_PLANS=1): a test puts the store's answer here, {plans, running}.
const sample = (): { plans: Plan[]; running?: Running } | null =>
  process.env.EXPO_PUBLIC_FAKE_PLANS === '1' ? JSON.parse(globalThis.localStorage?.getItem('fake-plans') ?? 'null') : null;

export const purchasesAvailable = !!sample();

export interface Plan {
  id: string;
  tier: Exclude<Tier, 'free'>;
  price: string;
  amount: number;
  period: Period;
  pkg: unknown;
}

export interface Running {
  id: string;
  tier: Exclude<Tier, 'free'>;
  period: Period;
}
export async function getRunning(): Promise<Running | null> {
  return sample()?.running ?? null;
}

export async function initPurchases(_installId: string) {
  if (DEV_TIER) useStore.getState().setTier(DEV_TIER);
}

export async function getPlans(): Promise<Plan[]> {
  return sample()?.plans ?? [];
}

export async function buy(_plan: Plan): Promise<boolean> {
  return false;
}

export async function restore(): Promise<Tier> {
  return useStore.getState().tier;
}

export const manageUrl = 'https://play.google.com/store/account/subscriptions';

export interface Pack extends PackInfo {
  priceString: string;
  price: number;
  product: unknown;
}

const SAMPLE: Record<string, [string, number]> = { sensea_points_10: ['79,99 TL', 79.99], sensea_points_50: ['369,99 TL', 369.99], sensea_points_100: ['699,99 TL', 699.99] };
/** No store on the web. Local UI checks only: EXPO_PUBLIC_FAKE_PACKS=1 shows sample prices (buying does nothing). */
export async function getPacks(open: PackInfo[]): Promise<Pack[]> {
  if (process.env.EXPO_PUBLIC_FAKE_PACKS !== '1') return [];
  return open.flatMap((p) => (SAMPLE[p.id] ? [{ ...p, priceString: SAMPLE[p.id][0], price: SAMPLE[p.id][1], product: null }] : []));
}

export async function buyPack(_pack: Pack): Promise<'done' | 'cancel'> {
  return 'done';
}

export async function purchasesLogIn(_accountId: string) {}
export async function purchasesLogOut() {}
