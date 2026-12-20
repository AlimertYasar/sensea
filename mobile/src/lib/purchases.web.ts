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

export const PRODUCT_PACKS = [
  { id: 'sensea_products_30', shots: 30 },
  { id: 'sensea_products_100', shots: 100 },
] as const;

export interface Pack {
  id: string;
  shots: number;
  price: string;
  product: unknown;
}

/** No store on the web. Local UI checks only: EXPO_PUBLIC_FAKE_PACKS=1 shows sample packs (buying does nothing). */
export async function getPacks(): Promise<Pack[]> {
  if (process.env.EXPO_PUBLIC_FAKE_PACKS !== '1') return [];
  return PRODUCT_PACKS.map((p, i) => ({ id: p.id, shots: p.shots, price: ['49,99 TL', '129,99 TL'][i], product: null }));
}

export async function buyPack(_pack: Pack): Promise<'done' | 'cancel'> {
  return 'cancel';
}

export async function purchasesLogIn(_accountId: string) {}
export async function purchasesLogOut() {}
