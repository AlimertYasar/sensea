// In-app subscriptions via RevenueCat (wraps Apple App Store + Google Play billing).
// Digital subscriptions MUST go through the stores' billing on both platforms.
//
// Setup: create products in App Store Connect / Play Console,
// add them to RevenueCat with entitlements "premium" and "plus", then set
// EXPO_PUBLIC_RC_IOS_KEY / EXPO_PUBLIC_RC_ANDROID_KEY.
// Purchases don't work in Expo Go or on web; use a development build.

import Constants, { ExecutionEnvironment } from 'expo-constants';
import { Platform } from 'react-native';

import { track } from './analytics';
import { DEV_TIER } from './api';
import { useSession } from './session';
import { useStore } from './store';
import { findTrialOffer, type PackageLike, type TrialOffer, trialTransition } from './trialOffer';
import type { Tier } from './types';

const KEY = Platform.select({
  ios: process.env.EXPO_PUBLIC_RC_IOS_KEY,
  android: process.env.EXPO_PUBLIC_RC_ANDROID_KEY,
  default: undefined,
});

export const purchasesAvailable =
  Platform.OS !== 'web' && !!KEY && Constants.executionEnvironment !== ExecutionEnvironment.StoreClient;

type RC = typeof import('react-native-purchases').default;
let rc: RC | null = null;

type Info = { entitlements: { active: Record<string, { periodType?: string } | undefined> } };

function tierFrom(info: Info): Tier {
  if (info.entitlements.active.plus) return 'plus';
  if (info.entitlements.active.premium) return 'premium';
  return 'free';
}

/** Applies the tier and counts a store trial turning into a paid plan (or ending), once. */
function applyInfo(info: Info) {
  const st = useStore.getState();
  st.setTier(tierFrom(info));
  const active = info.entitlements.active.plus ?? info.entitlements.active.premium;
  const next = trialTransition(!!st.profile.inTrial, active ? (active.periodType ?? 'NORMAL').toUpperCase() : null);
  if (next.inTrial !== !!st.profile.inTrial) st.setProfile({ inTrial: next.inTrial });
  if (next.event) track(next.event);
}

/** Starts as the signed-in account: starting as the device first said "free" for a moment at every launch. */
export async function initPurchases(installId: string) {
  if (DEV_TIER) {
    useStore.getState().setTier(DEV_TIER);
    return;
  }
  if (!purchasesAvailable) return;
  try {
    // Loaded lazily: the native module doesn't exist in Expo Go / on the web, and a static import would crash there.
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    rc = require('react-native-purchases').default as RC;
    rc.configure({ apiKey: KEY!, appUserID: useSession.getState().account?.id ?? installId });
    rc.addCustomerInfoUpdateListener(applyInfo);
    applyInfo(await rc.getCustomerInfo());
  } catch (e) {
    console.warn('RevenueCat init failed', e);
  }
}

/** What is bought belongs to the account: if tying them at sign-in failed (offline), it is done now or nothing is sold. */
async function asAccount() {
  const id = useSession.getState().account?.id;
  if (rc && id && (await rc.getAppUserID()) !== id) await rc.logIn(id);
}

export interface Plan {
  id: string;
  tier: Exclude<Tier, 'free'>;
  price: string;
  period: 'month' | 'year';
  pkg: unknown;
}

export async function getPlans(): Promise<Plan[]> {
  if (!rc) return [];
  const offerings = await rc.getOfferings();
  const pkgs = offerings.current?.availablePackages ?? [];
  return pkgs.map((p) => ({
    id: p.identifier,
    tier: p.product.identifier.includes('plus') ? 'plus' : 'premium',
    price: p.product.priceString,
    period: p.packageType === 'ANNUAL' ? 'year' : 'month',
    pkg: p,
  }));
}

/** Returns true when the purchase went through. */
export async function buy(plan: Plan): Promise<boolean> {
  if (!rc) return false;
  try {
    await asAccount();
    const { customerInfo } = await rc.purchasePackage(plan.pkg as any);
    applyInfo(customerInfo);
    return true;
  } catch (e: any) {
    if (e?.userCancelled) return false;
    throw e;
  }
}

/**
 * The Premium 7-day free trial the store will really give this user, or null (then show the normal paywall).
 * iOS asks RevenueCat for intro eligibility; Google Play only lists offers the user is eligible for.
 */
export async function getTrialOffer(): Promise<TrialOffer | null> {
  if (!rc || (Platform.OS !== 'ios' && Platform.OS !== 'android')) return null;
  try {
    const pkgs = (await rc.getOfferings()).current?.availablePackages ?? [];
    let elig: Record<string, number> = {};
    if (Platform.OS === 'ios') {
      const ids = pkgs.map((p) => p.product.identifier);
      const res = ids.length ? await rc.checkTrialOrIntroductoryPriceEligibility(ids) : {};
      elig = Object.fromEntries(Object.entries(res).map(([k, v]) => [k, v.status as number]));
    }
    return findTrialOffer(pkgs as unknown as PackageLike[], Platform.OS, elig);
  } catch (e) {
    console.warn('trial offer check failed', e);
    return null;
  }
}

/** Starts the trial. 'done' | 'cancel'; throws on store errors. */
export async function buyTrial(offer: TrialOffer): Promise<'done' | 'cancel'> {
  if (!rc) return 'cancel';
  try {
    await asAccount();
    const pkgs = (await rc.getOfferings()).current?.availablePackages ?? [];
    const pkg = pkgs.find((p) => p.identifier === offer.packageId);
    if (!pkg) throw new Error('trial package missing');
    const opt = offer.optionId ? pkg.product.subscriptionOptions?.find((o) => o.id === offer.optionId) : null;
    const { customerInfo } = opt ? await rc.purchaseSubscriptionOption(opt) : await rc.purchasePackage(pkg);
    applyInfo(customerInfo);
    return 'done';
  } catch (e: any) {
    if (e?.userCancelled) return 'cancel';
    throw e;
  }
}

export async function restore(): Promise<Tier> {
  if (!rc) return useStore.getState().tier;
  await asAccount();
  const info = await rc.restorePurchases();
  applyInfo(info);
  return tierFrom(info);
}

export const manageUrl = Platform.select({
  ios: 'https://apps.apple.com/account/subscriptions',
  default: 'https://play.google.com/store/account/subscriptions',
});

// Extra product shot packs (consumables, Plus only, bought once the month's shots are used up). The server credits
// them from RevenueCat (POST /v1/wardrobe/credits); the ids must match SENSEA_PRODUCT_PACKS on the API.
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

/** Packs the store really sells here, with its local price; [] on the web or before the store is set up. */
export async function getPacks(): Promise<Pack[]> {
  if (!rc) return [];
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const { PRODUCT_CATEGORY } = require('react-native-purchases') as typeof import('react-native-purchases');
    const products = await rc.getProducts(PRODUCT_PACKS.map((p) => p.id), PRODUCT_CATEGORY.NON_SUBSCRIPTION);
    return PRODUCT_PACKS.flatMap((p) => {
      const sp = products.find((x) => x.identifier === p.id);
      return sp ? [{ id: p.id, shots: p.shots, price: sp.priceString, product: sp }] : [];
    });
  } catch (e) {
    console.warn('product packs unavailable', e);
    return [];
  }
}

/** Buys a pack. 'done' | 'cancel'; throws on store errors. The caller then asks the server to credit it. */
export async function buyPack(pack: Pack): Promise<'done' | 'cancel'> {
  if (!rc) return 'cancel';
  try {
    await asAccount();
    await rc.purchaseStoreProduct(pack.product as any);
    return 'done';
  } catch (e: any) {
    if (e?.userCancelled) return 'cancel';
    throw e;
  }
}

/** Tie purchases to the signed-in account, so a subscription follows it to other devices. */
export async function purchasesLogIn(accountId: string) {
  if (!rc) return;
  try {
    const { customerInfo } = await rc.logIn(accountId);
    applyInfo(customerInfo);
  } catch (e) {
    console.warn('RevenueCat logIn failed', e);
  }
}

export async function purchasesLogOut() {
  if (!rc) return;
  try {
    await rc.logOut();
  } catch {}
}
