// Website build: subscriptions are only sold through the App Store / Google Play for now,
// so the RevenueCat SDK (~1 MB) is left out of the web bundle. Same API as purchases.ts.
import { DEV_TIER } from './api';
import { useStore } from './store';
import type { Tier } from './types';

export const purchasesAvailable = false;

export interface Plan {
  id: string;
  tier: Exclude<Tier, 'free'>;
  price: string;
  period: 'month' | 'year';
  pkg: unknown;
}

export async function initPurchases(_installId: string) {
  if (DEV_TIER) useStore.getState().setTier(DEV_TIER);
}

export async function getPlans(): Promise<Plan[]> {
  return [];
}

export async function buy(_plan: Plan): Promise<boolean> {
  return false;
}

export async function restore(): Promise<Tier> {
  return useStore.getState().tier;
}

export const manageUrl = 'https://play.google.com/store/account/subscriptions';

export async function purchasesLogIn(_accountId: string) {}
export async function purchasesLogOut() {}
