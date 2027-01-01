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
import { goesUp, readProduct, type Period } from './plans';
import type { PackInfo } from './points';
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

type Info = { entitlements: { active: Record<string, { periodType?: string; productIdentifier?: string; store?: string } | undefined> } };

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
  amount: number;
  period: Period;
  pkg: unknown;
}

/** The subscription running in this phone's store; null when there is none (a gift, or one bought in the other store). */
export interface Running {
  id: string;
  tier: Exclude<Tier, 'free'>;
  period: Period;
}
export async function getRunning(): Promise<Running | null> {
  if (!rc) return null;
  const { active } = ((await rc.getCustomerInfo()) as Info).entitlements;
  const one = active.plus ?? active.premium;
  if (!one?.productIdentifier || one.store !== (Platform.OS === 'ios' ? 'APP_STORE' : 'PLAY_STORE')) return null;
  return { id: one.productIdentifier, ...readProduct(one.productIdentifier) };
}

export async function getPlans(): Promise<Plan[]> {
  if (!rc) return [];
  const offerings = await rc.getOfferings();
  const pkgs = offerings.current?.availablePackages ?? [];
  return pkgs.map((p) => ({
    id: p.identifier,
    tier: p.product.identifier.includes('plus') ? 'plus' : 'premium',
    price: p.product.priceString,
    amount: p.product.price,
    period: p.packageType === 'ANNUAL' || p.product.subscriptionPeriod === 'P1Y' ? 'year' : 'month',
    pkg: p,
  }));
}

/** Returns true when the purchase went through. */
export async function buy(plan: Plan): Promise<boolean> {
  if (!rc) return false;
  try {
    await asAccount();
    // The App Store changes the plan by itself (one subscription group). Google Play has to be told which one is replaced, or
    // both would run. Up: the full price shown on the button is charged now and the days left are added to the new plan.
    const old = Platform.OS === 'android' ? await getRunning() : null;
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const { STORE_REPLACEMENT_MODE: Mode } = require('react-native-purchases') as typeof import('react-native-purchases');
    const change = old && { oldProductIdentifier: old.id, replacementMode: goesUp(old, plan) ? Mode.CHARGE_FULL_PRICE : Mode.DEFERRED };
    const { customerInfo } = await rc.purchasePackage(plan.pkg as any, null, change);
    applyInfo(customerInfo);
    return true;
  } catch (e: any) {
    if (e?.userCancelled) return false;
    throw e;
  }
}

/**
 * The Premium 3-day free trial the store will really give this user, or null (then show the normal paywall).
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

/** A pack of points as the store sells it here. Which packs there are, and how many points each holds, the server says. */
export interface Pack extends PackInfo {
  /** the store's own text, e.g. "79,99 TL" */
  priceString: string;
  price: number;
  product: unknown;
}

/** The packs the store really sells, with its local prices; [] on the web or before the store is set up. */
export async function getPacks(open: PackInfo[]): Promise<Pack[]> {
  if (!rc || !open.length) return [];
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const { PRODUCT_CATEGORY } = require('react-native-purchases') as typeof import('react-native-purchases');
    const products = await rc.getProducts(open.map((p) => p.id), PRODUCT_CATEGORY.NON_SUBSCRIPTION);
    return open.flatMap((p) => {
      const sp = products.find((x) => x.identifier === p.id);
      return sp ? [{ ...p, priceString: sp.priceString, price: sp.price, product: sp }] : [];
    });
  } catch (e) {
    console.warn('point packs unavailable', e);
    return [];
  }
}

/** Buys a pack. 'done' | 'cancel'; throws on store errors. The caller then asks the server to add the points. */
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
