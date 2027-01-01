import type { RemotePhoto } from './photoSync';
import { Platform } from 'react-native';

import type {
  ClosetWarning,
  Cut,
  Fit,
  Coverage,
  FitPref,
  Locale,
  Occasion,
  Outfit,
  OutfitItem,
  Recommendation,
  Slot,
  Style,
  Tier,
  TryonVerdict,
  Tuck,
  Warmth,
  Season,
  Weather,
} from './types';
import type { Counts, Drop, feedQuery, Mark, Share, ShareDraft, ShareStatus } from './discover';
import { TYPES_VERSION } from './garmentTypes';
import { keepAsking } from './keepAsking';
import type { PointsView } from './points';
import type { Me } from './rights';
import type { Agreed } from './consent';
import { deviceId } from './deviceId';
import { aiRefused, clearSession, getToken, type Account } from './session';

// Set EXPO_PUBLIC_API_URL in .env (see .env.example). For the Android emulator with
// a local backend use http://10.0.2.2:8000, for a real phone use your PC's LAN IP.
const DEFAULT_URL = Platform.OS === 'android' ? 'http://10.0.2.2:8000' : 'http://localhost:8000';
const RAW_URL = (process.env.EXPO_PUBLIC_API_URL || DEFAULT_URL).replace(/\/$/, '');
// Render's blueprint passes just the host name (sensea-api.onrender.com): add https:// when no scheme is given.
export const API_URL = /^https?:\/\//.test(RAW_URL) ? RAW_URL : `https://${RAW_URL}`;
const APP_KEY = process.env.EXPO_PUBLIC_APP_KEY;
// Development only: lets you test Premium/Plus before store products exist.
// Works only if the backend runs with SENSEA_DEV_TIERS=1. Never set this in production builds.
export const DEV_TIER = (process.env.EXPO_PUBLIC_DEV_TIER || '') as Tier | '';

export type ApiErrorCode =
  | 'network' | 'rate' | 'daily' | 'quota' | 'premium' | 'plus' | 'invalid' | 'not_garment' | 'server' | 'auth' | 'paused'
  | 'points_needed' | 'no_points' | 'no_redraw' | 'month' | 'full' // points and the new plans
  | 'closet' | 'no_own' | 'trial_used' | 'cancelled' | 'product_daily' | 'tryon_daily' | 'render_daily'
  // sign-in errors (from the server's detail codes)
  | 'LOGIN_FAILED' | 'PROVE_FIRST' | 'EMAIL_TAKEN' | 'EMAIL_INVALID' | 'PASSWORD_SHORT' | 'PASSWORD_LONG' | 'CODE_INVALID'
  | 'TOKEN_INVALID' | 'PROVIDER_NOT_CONFIGURED' | 'PROVIDER_UNREACHABLE' | 'EMAIL_NOT_CONFIGURED' | 'EMAIL_FAILED' | 'CONSENT_REQUIRED'
  | 'ACCOUNT_BLOCKED' | 'SIGNUP_REFUSED' | 'TRIAL_REFUSED' | 'TEXTS_CHANGED' | 'NOT_YOUR_ACCOUNT'
  | 'AI_CONSENT_REQUIRED'
  // sharing to Discover
  | 'DISCOVER_CLOSED' | 'NAME_NOT_ALLOWED' | 'NAME_HIDDEN' | 'SHARE_OWN_PHOTO' | 'NAME_MISSING' | 'SHARE_REJECTED_IMAGE' | 'SHARE_REJECTED_TEXT' | 'IMAGE_INVALID' | 'SHARE_BANNED'
  | 'SHARE_REMOVED' | 'SHARING_OFF' | 'SHARE_LIMIT' | 'SHARE_FAILED'
  // invite codes
  | 'INVITE_LATE' | 'INVITE_GONE' | 'INVITE_OWN' | 'INVITE_USED'
  | 'gone'; // an expired "ask friends" page, a removed share

export class ApiError extends Error {
  /** `subscription`: a closed account whose store subscription still renews. `closet`: why the wardrobe can't make an outfit */
  constructor(public code: ApiErrorCode, public subscription = false, public closet?: ClosetWarning) {
    super(code);
  }
}

const AUTH_CODES = new Set([
  'LOGIN_FAILED', 'PROVE_FIRST', 'EMAIL_TAKEN', 'EMAIL_INVALID', 'PASSWORD_SHORT', 'PASSWORD_LONG', 'CODE_INVALID',
  'TOKEN_INVALID', 'PROVIDER_NOT_CONFIGURED', 'PROVIDER_UNREACHABLE', 'EMAIL_NOT_CONFIGURED', 'EMAIL_FAILED',
  'ACCOUNT_BLOCKED', 'SIGNUP_REFUSED', 'TRIAL_REFUSED', 'CONSENT_REQUIRED', 'TEXTS_CHANGED', 'NOT_YOUR_ACCOUNT',
  'INVITE_LATE', 'INVITE_GONE', 'INVITE_OWN', 'INVITE_USED',
]);

const CLOSET_CODES = new Set(['WARDROBE_MISSING', 'WARDROBE_UNFIT']);

const SHARE_CODES = new Set([
  'SHARE_OWN_PHOTO', 'NAME_MISSING', 'SHARE_REJECTED_IMAGE', 'SHARE_REJECTED_TEXT', 'IMAGE_INVALID', 'SHARE_BANNED', 'SHARE_REMOVED',
  'SHARING_OFF', 'SHARE_LIMIT', 'SHARE_FAILED', 'NAME_NOT_ALLOWED', 'NAME_HIDDEN',
]);

/** Told when a request finds the server unreachable, failing or closed for maintenance (lib/serviceWatch.ts looks closer). */
let onTrouble: () => void = () => {};
export const setTroubleListener = (cb: () => void) => {
  onTrouble = cb;
};

// Something that uses up a right was asked for: what Profile shows is out of date (rightsStore.ts).
let onSpent: () => void = () => {};
export const whenSpent = (cb: () => void) => {
  onSpent = cb;
};

/** Told when Discover was closed from the admin panel (it opens again when the app next asks for the status). */
let onDiscoverClosed: () => void = () => {};
export const setDiscoverClosedListener = (cb: () => void) => {
  onDiscoverClosed = cb;
};

/** Tells the server that this version knows points: without it an app gets "update the app" instead (main._knows_points). */
export const KNOWS_POINTS = { 'X-Points': '1' };

async function call<T>(path: string, installId: string, body?: unknown, timeoutMs = 45000, signal?: AbortSignal, key?: string, extra?: Record<string, string>): Promise<T> {
  const token = getToken();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  if (signal) {
    if (signal.aborted) controller.abort();
    else signal.addEventListener('abort', () => controller.abort(), { once: true });
  }
  let res: Response;
  let raw = '';
  try {
    res = await fetch(`${API_URL}${path}`, {
      method: body === undefined ? 'GET' : 'POST',
      headers: {
        'Content-Type': 'application/json',
        'X-Install-Id': installId,
        ...KNOWS_POINTS,
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(APP_KEY ? { 'X-Sensea-Key': APP_KEY } : {}),
        ...(DEV_TIER ? { 'X-Dev-Tier': DEV_TIER } : {}),
        ...(key ? { 'X-Request-Key': key } : {}),
        ...extra,
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    // inside the time limit too: a connection can stop halfway through a big answer
    if (res.status !== 204) raw = await res.text();
  } catch {
    if (!signal?.aborted) onTrouble();
    throw new ApiError(signal?.aborted ? 'cancelled' : 'network');
  } finally {
    clearTimeout(timer);
  }
  if (res.status === 204) return undefined as T;
  let data: any;
  try {
    data = JSON.parse(raw);
  } catch {}
  if (res.ok) {
    if (data === undefined) throw new ApiError('network'); // not our server's answer (e.g. a café's sign-in page)
    return data as T;
  }
  const detail = data?.detail ?? '';
  if (typeof detail === 'string' && SHARE_CODES.has(detail)) throw new ApiError(detail as ApiErrorCode); // the server answered: no trouble
  if (detail === 'DISCOVER_CLOSED') {
    onDiscoverClosed();
    throw new ApiError(detail);
  }
  if (detail === 'MAINTENANCE' || res.status === 502 || res.status === 504 || (res.status === 503 && !detail)) onTrouble();
  if (typeof detail === 'string' && AUTH_CODES.has(detail)) throw new ApiError(detail as ApiErrorCode, data?.subscription === true);
  if (res.status === 401 && detail === 'AUTH_REQUIRED') {
    // (an answer to an earlier session must not end the one signed in since)
    if (token && getToken() === token) await clearSession(); // the session ended (signed out elsewhere, password reset, account deleted)
    throw new ApiError('auth');
  }
  if (detail === 'AI_CONSENT_REQUIRED') {
    aiRefused(); // taken back on another device: this one asks again before the next try
    throw new ApiError(detail);
  }
  if (detail === 'POINTS_NEEDED') throw new ApiError('points_needed');
  if (detail === 'NO_POINTS') throw new ApiError('no_points');
  if (detail === 'NO_REDRAW') throw new ApiError('no_redraw');
  if (detail === 'WARDROBE_FULL') throw new ApiError('full');
  if (detail === 'MONTHLY_LIMIT') throw new ApiError('month');
  if (res.status === 429 && detail === 'TRIAL_USED') throw new ApiError('trial_used');
  if (res.status === 503 && detail === 'TRIALS_PAUSED') throw new ApiError('paused');
  if (res.status === 429 && detail === 'PRODUCT_DAILY_LIMIT') throw new ApiError('product_daily');
  if (res.status === 429 && detail === 'RENDER_DAILY_LIMIT') throw new ApiError('render_daily');
  if (res.status === 429 && detail === 'TRYON_DAILY_LIMIT') throw new ApiError('tryon_daily');
  if (res.status === 429) throw new ApiError(detail === 'DAILY_LIMIT' ? 'daily' : String(detail).endsWith('_LIMIT') ? 'quota' : 'rate');
  if (res.status === 503 && detail === 'FREE_RENDERS_PAUSED') throw new ApiError('paused');
  if (res.status === 402) throw new ApiError(detail === 'PLUS_REQUIRED' ? 'plus' : 'premium');
  if (res.status === 409 && CLOSET_CODES.has(detail?.code)) throw new ApiError('closet', false, detail as ClosetWarning);
  if (res.status === 422 && detail === 'NO_OWN_ALTERNATIVE') throw new ApiError('no_own');
  if (res.status === 422) throw new ApiError(detail === 'NOT_A_GARMENT' ? 'not_garment' : 'invalid');
  if (res.status === 404 && detail === 'NOT_FOUND') throw new ApiError('gone');
  throw new ApiError('server');
}

/** For what is slow and counted: a dropped connection doesn't lose the answer (keepAsking.ts, guard.py on the server). */
const callKept = <T>(path: string, installId: string, body: unknown, timeoutMs: number, signal?: AbortSignal) =>
  keepAsking(
    (key) => call<T>(path, installId, body, timeoutMs, signal, key),
    (e) => e instanceof ApiError && e.code === 'network',
  ).finally(() => onSpent());

export interface WardrobePayload {
  id: string;
  slot: Slot;
  type: string;
  name: string;
  color_hex: string;
  color_name: string;
  warmth: Warmth;
  cut?: Cut | null;
  days_since_worn?: number | null;
  wear_count?: number;
}

export type Prefs = {
  avoid_colors: string[];
  avoid_types: string[];
  liked_colors: string[];
  disliked_colors: string[];
  liked_types: string[];
  disliked_types: string[];
};

export type RecentOutfit = { pieces: { type: string; color_hex: string; id?: string }[]; worn_days?: number };

export interface RecommendInput {
  text: string; // empty: no feeling, only with a wardrobe
  style: Style;
  styles?: Style[];
  style_weights?: Partial<Record<Style, number>>;
  fit_pref?: FitPref;
  coverage?: Coverage;
  all_types?: boolean;
  types_version?: number;
  patterns?: boolean;
  fit: Fit;
  occasion: Occasion;
  locale: Locale;
  weather?: Weather;
  season?: Season;
  wardrobe?: WardrobePayload[];
  anchor_ids?: string[];
  prefs?: Prefs;
  /** the last outfits suggested, newest first: the new ones don't repeat them */
  recent?: RecentOutfit[];
  /** only the user's own pieces, no suggested one */
  own_only?: boolean;
  /** with own_only: wear them although they don't suit the weather or the occasion */
  anyway?: boolean;
}

/** Guest trial before sign-up: one drawing-mode outfit a day per device and network (decided by the server). */
export interface TrialInput {
  text: string;
  style: Style;
  styles: Style[];
  style_weights?: Partial<Record<Style, number>>;
  fit_pref?: FitPref;
  coverage?: Coverage;
  fit: Fit;
  locale: Locale;
  weather?: Weather;
}
/** `refused`: this phone belongs to a closed account */
export const trialStatus = async (installId: string) =>
  call<{ eligible: boolean; refused?: boolean }>('/v1/trial', installId, undefined, 60000, undefined, undefined, await fromDevice());
/** `aiVersion`: the consent text this guest allowed; without it the server doesn't use AI. */
export const tryOutfit = async (input: TrialInput, installId: string, aiVersion?: string) =>
  call<Recommendation>('/v1/trial', installId, input, 90000, undefined, undefined, {
    ...(aiVersion ? { 'X-Ai-Consent': aiVersion } : {}),
    ...(await fromDevice()),
  });

export const recommend = (input: RecommendInput, installId: string) =>
  callKept<Recommendation>('/v1/recommend', installId, input, 90000); // room for a sleeping server to wake up

export interface RenderInput {
  outfit: Outfit;
  fit: Fit;
  dominant: string;
  locale: Locale;
  refs?: { wardrobe_id: string; image_b64: string }[];
  /** also make a white-background product shot of each piece */
  pieces?: boolean;
  /** only these pieces (the app keeps its earlier shots of the others) */
  piece_indexes?: number[];
  /** the person agreed to spend a point */
  points?: boolean;
  /** the reported image this one replaces for free */
  redraw?: string;
}

export const renderOutfit = (input: RenderInput, installId: string) =>
  callKept<{ image: string; provider: string; remaining: number; extra?: number; points_left?: number | null; image_id?: string | null; pieces: (string | null)[] }>('/v1/render', installId, input, 150000);

export interface TagResult {
  slot: Slot;
  type: string;
  name: string;
  color_hex: string;
  color_name: string;
  warmth: Warmth;
  cut?: Cut | null;
  needs_review: boolean;
  cutout?: string | null; // PNG data URI with the background removed
  cutout_failed?: boolean; // removal was tried but gave no clean cutout (offer "try again")
  details?: string | null; // English: pattern, logo, notable details (sent back with a product shot request)
  product_image?: string | null;
  product_failed?: boolean;
  product_limit?: boolean;
  product_daily_limit?: boolean;
  product_remaining?: number | null;
  product_credits?: number | null;
}

export interface ProductInput {
  image_b64: string;
  type: string;
  color_hex: string;
  color_name?: string;
  details?: string | null;
  again?: boolean; // the user didn't like the last shot: start with the stronger model
  colour_chosen?: boolean; // picked by hand: the server doesn't read it from the photo again
  points?: boolean; // the person agreed to spend a point
}

export interface ProductResult {
  product_image: string | null;
  product_failed: boolean;
  remaining: number;
  credits?: number;
  today?: number | null; // tries left today
  studio_left?: number | null; // brought by a point, or a gift
  points_left?: number | null;
}

/** Wardrobe photo -> white-background shop product shot (own monthly limit, then points; a failed shot isn't counted). */
export const productGarment = (input: ProductInput, installId: string, signal?: AbortSignal) =>
  callKept<ProductResult>('/v1/wardrobe/product', installId, input, 180000, signal);

export interface TryonInput {
  pieces: { id: string; slot: Slot; type: string; color_hex: string; image_b64: string; cut?: Cut | null; worn_open?: boolean }[]; // all the model wears, one per layer
  fit: Fit;
  locale: Locale;
  tuck?: Tuck; // the top seen at the waist, inside or outside the trousers
  points?: boolean; // the person agreed to spend a point
  redraw?: string; // the reported image this one replaces for free
}

export interface TryonResult {
  image: string;
  provider: string;
  pieces: TryonVerdict[];
  remaining: number;
  points_left?: number | null;
  image_id?: string | null;
  /** a fault was found: this image is being corrected, `tryOnFixed` waits for the better one */
  fixing?: string | null;
}

/** The model nothing is worn on yet. No clothing section chosen: the man, as on the server. */
export const tryonModelUrl = (fit: Fit) => `${API_URL}/v1/tryon/model/${fit === 'womenswear' ? fit : 'menswear'}`;

/** The model wearing the user's wardrobe pieces, drawn from their own photos. */
export const tryOnPieces = (input: TryonInput, installId: string, signal?: AbortSignal) =>
  callKept<TryonResult>('/v1/wardrobe/tryon', installId, { ...input, early: true }, 240000, signal);

/** The corrected drawing, once it is ready. Uses no right. */
export const tryOnFixed = (fixing: string, installId: string, signal?: AbortSignal) =>
  callKept<TryonResult>('/v1/wardrobe/tryon/fixed', installId, { fixing }, 180000, signal);

/** What the person has, what they can earn and buy. */
export const getPoints = () => call<PointsView>('/v1/points', '', undefined, 20000);
/** Points bought in the store: the server asks RevenueCat and adds each purchase once. */
export const loadPoints = () => call<{ added: number; total: number }>('/v1/points/load', '', {}, 20000).finally(() => onSpent());
/** Three days a week instead of five, from next week on. */
export const calmPoints = (calm: boolean) => call<{ calm: boolean }>('/v1/points/calm', '', { calm });
/** How many more pieces fit in the wardrobe of this plan; null = no limit. */
export const wardrobeRoom = () => call<{ pieces: number; limit: number | null; left: number | null }>('/v1/wardrobe/room', '', undefined, 15000);

export interface CutoutResult {
  cutout: string | null;
  cutout_failed: boolean;
  already_clear?: boolean;
  remaining: number;
}

/** Background removal alone (retry or an older piece); own monthly limit, tagging quota untouched. */
export const cutoutGarment = (image_b64: string, installId: string, signal?: AbortSignal) =>
  call<CutoutResult>('/v1/wardrobe/cutout', installId, { image_b64 }, 90000, signal);

/** A saved product shot that may still have its white backdrop; one that is transparent already isn't counted. */
export const clearShot = (image_b64: string, color_hex: string, slot: Slot, installId: string) =>
  call<CutoutResult>('/v1/wardrobe/cutout', installId, { image_b64, color_hex, slot, shot: true }, 90000);

/** Tag a wardrobe photo. The app asks for the product shot in a second call (so it can show and cancel it);
 * product/removeBg true make the server do everything in one call (older app versions). */
export const tagGarment = (image_b64: string, locale: Locale, installId: string, removeBg = true, product = false, signal?: AbortSignal) =>
  callKept<TagResult>('/v1/wardrobe/tag', installId, { image_b64, locale, remove_bg: removeBg, product, all_types: true, types_version: TYPES_VERSION }, 120000, signal);

export interface SwapInput {
  outfit: Outfit;
  index: number;
  dominant: string;
  palette: { hex: string; name: string }[];
  style: Style;
  styles?: Style[];
  style_weights?: Partial<Record<Style, number>>;
  fit_pref?: FitPref;
  coverage?: Coverage;
  all_types?: boolean;
  types_version?: number;
  patterns?: boolean;
  fit: Fit;
  occasion: Occasion;
  locale: Locale;
  weather?: Weather;
  season?: Season;
  prefs?: Prefs;
  wardrobe?: WardrobePayload[];
  /** an outfit made without a feeling */
  plain?: boolean;
  own_only?: boolean;
  seed: number;
}

export const swapPiece = (input: SwapInput, installId: string) =>
  call<{ item: OutfitItem; why?: string | null; why_colors?: string | null; why_pieces?: string | null; tip?: string | null }>('/v1/swap', installId, input, 60000);

export const getMe = (installId: string) =>
  call<Me>('/v1/me', installId);

/** In the body, not the address: addresses end up in logs. */
export const weatherAt = (lat: number, lon: number, tz: string) =>
  call<{ now: Weather; days: Record<string, Weather> }>('/v1/weather', '', { lat, lon, tz }, 10_000);

// ---------------------------------------------------------------- accounts
export interface AuthReply {
  token: string;
  user: Account;
  created: boolean;
  /** an unconfirmed password on this address was turned off when its owner signed in with Google or Apple */
  password_removed?: boolean;
}

type AuthConfig = { google: boolean; apple: boolean; reset: boolean; billing: boolean; device?: boolean; apple_ends?: boolean };
let config: Promise<AuthConfig> | null = null; // the last answer, for `deviceWanted`
export const authConfig = () => {
  const asked = call<AuthConfig>('/v1/auth/config', '');
  config = asked;
  asked.catch(() => config === asked && (config = null));
  return asked;
};
/** Whether the server takes the phone's code at all (one switch there turns it off everywhere). */
export const deviceWanted = async () => {
  try {
    return (await (config ?? authConfig())).device === true;
  } catch {
    return false;
  }
};
const wantedDevice = async () => ((await deviceWanted()) ? await deviceId() : null);
export const sendsDevice = async () => !!(await wantedDevice());
const fromDevice = async (): Promise<Record<string, string>> => {
  const id = await wantedDevice();
  return id ? { 'X-Device-Id': id } : {};
};
const signIn = async (path: string, body: unknown) => call<AuthReply>(path, '', body, undefined, undefined, undefined, await fromDevice());
export const register = (email: string, password: string, name: string, invite: string | null, agreed: Agreed) =>
  signIn('/v1/auth/register', { email, password, name, invite: invite || undefined, ...agreed });
export const login = (email: string, password: string) => signIn('/v1/auth/login', { email, password });
/** `agreed` only from the sign-up form; signing in to an account that doesn't exist yet then says CONSENT_REQUIRED. */
export const loginGoogle = (id_token: string, name?: string, invite?: string | null, agreed?: Agreed) =>
  signIn('/v1/auth/google', { id_token, name, invite: invite || undefined, ...agreed });
export const loginApple = (id_token: string, nonce?: string, name?: string, invite?: string | null, agreed?: Agreed) =>
  signIn('/v1/auth/apple', { id_token, nonce, name, invite: invite || undefined, ...agreed });
export const forgotPassword = (email: string, locale: Locale) => call<void>('/v1/auth/forgot', '', { email, locale });
export const resetPassword = (email: string, code: string, password: string) =>
  signIn('/v1/auth/reset', { email, code, password });
export const logoutRemote = () => call<void>('/v1/auth/logout', '', {});
export const getAccount = () => call<Account>('/v1/account', '');
export const renameAccount = (name: string) => call<Account>('/v1/account', '', { name });
/** `proof`: the current password, or signing in once more when the account has none. */
export const changePassword = (password: string, proof: { current: string } | Exclude<Proof, { password: string }>) =>
  call<void>('/v1/account/password', '', { password, ...proof });
/** `apple`: a fresh sign-in with Apple, so that its link to Sensea ends too. */
export const deleteAccount = (apple?: { apple_token: string; apple_nonce?: string; apple_code: string }) =>
  call<{ apple_ended: boolean } | undefined>('/v1/account/delete', '', apple ?? {});

export interface SyncItem {
  k: string;
  v: unknown | null;
  mtime: number;
}
export const syncPull = (since: number) =>
  call<{ items: SyncItem[]; rev: number; more: boolean }>(`/v1/sync?since=${since}`, '', undefined, 60000);
export const syncPush = (items: SyncItem[]) => call<{ stored: number }>('/v1/sync', '', { items }, 60000);

// ---------------------------------------------------------------- outfit pictures in the account (lib/accountPhotos.ts)
export const listPhotos = () => call<{ on: boolean; photos: RemotePhoto[] }>('/v1/photos', '', undefined, 30000);
export const sendPhoto = (p: { entry: string; index: number; look: string; image: string; pieces: (string | null)[] }) =>
  call<{ id: string }>('/v1/photos', '', p, 60000);
export const removePhoto = (entry: string, index: number) => call<void>('/v1/photos/remove', '', { entry, index });
export const photoUrl = (id: string, name: string) => `${API_URL}/v1/photos/${id}/${name}.webp`;
/** The pictures are private: reading one needs the session. */
export const photoHeaders = (): Record<string, string> => ({
  Authorization: `Bearer ${getToken()}`,
  ...(APP_KEY ? { 'X-Sensea-Key': APP_KEY } : {}),
});

// ---------------------------------------------------------------- invites & web subscriptions
export interface InviteInfo {
  code: string;
  link: string;
  invited: number;
  qualified: number;
  goals: { need: number; tier: 'premium' | 'plus'; days: number | null }[];
  /** extra images each side gets, and for how many of the first invites */
  images: number;
  image_invites: number;
  next: { tier: 'premium' | 'plus'; need: number } | null;
  /** new rewards are paused; invites still count */
  paused: boolean;
  /** something may be promised for the next friend */
  offer: boolean;
  /** points instead of images, for each side; 0 = still images */
  points?: number;
  extra: number;
  /** earned months that start when the plan of today ends */
  waiting: { tier: 'premium' | 'plus'; for: 'subscription' | 'plan' }[];
  /** newest first; nothing says who they are */
  friends: InvitedFriend[];
  /** days left to add a code that was forgotten at sign-up; 0 = no more */
  code_days: number;
}
export interface InvitedFriend {
  n: number;
  at: number | null;
  counted: boolean;
  why: 'none' | 'one' | 'email' | 'network' | 'no' | null;
  images: number;
  points?: number;
}
/** `screen`: the invite screen itself, the only place here that sends the phone's code (one's own phone never counts as a friend's). */
export const getInvite = async (screen = false) =>
  call<InviteInfo>('/v1/invite', '', undefined, undefined, undefined, undefined, screen ? await fromDevice() : undefined);
/** Does this code work, and how many images may be promised with it? */
export interface CodeAnswer {
  valid: boolean;
  images: number;
  invites: number;
  points?: number;
}
export const checkInvite = (code: string) => call<CodeAnswer>('/v1/invite/check', '', { code });
/** A code forgotten at sign-up. */
export const addInvite = async (code: string) =>
  call<{ account: Account }>('/v1/invite/code', '', { code }, undefined, undefined, undefined, await fromDevice());
/** Sends a 6-digit code to the account's address, or (with `code`) confirms the address. */
export const confirmEmail = (locale: Locale, code?: string) => call<{ account: Account }>('/v1/account/email', '', { locale, code });
export const billingCheckout = (plan: 'premium' | 'plus') => call<{ url: string }>('/v1/billing/checkout', '', { plan });
export const billingPortal = () => call<{ url: string }>('/v1/billing/portal', '', {});

// ---------------------------------------------------------------- consent and personal data
/** The texts accepted by an existing account (`version`), and / or its answer about AI. */
export const saveConsent = (c: { ai: boolean; ai_version?: string }) => call<{ account: Account }>('/v1/account/consent', '', c);
export type Proof = { password: string } | { provider: 'google' | 'apple'; id_token: string; nonce?: string };
/** Proves who is asking: the pass opens one download within five minutes. */
export const exportPass = (proof: Proof) => call<{ pass: string }>('/v1/account/export/pass', '', proof);
/** Everything in the account as a ZIP; read with `photoHeaders` and the pass. */
export const exportUrl = `${API_URL}/v1/account/export`;
/** The public texts, Turkish and English on one page. */
export const legalUrl = (page: 'terms' | 'kvkk' | 'consent', locale: Locale) => `${API_URL}/${page}${locale === 'en' ? '#en' : ''}`;

// ---------------------------------------------------------------- ask friends
export interface SharePayload {
  title: string;
  emotion: string;
  color: string;
  items: { name: string; color_hex: string }[];
  name: string;
  named: boolean; // false: the page shows no name
  locale: Locale;
  image?: string; // model photo as a JPEG data URI
}
export const createShare = (p: SharePayload) => call<{ id: string; url: string }>('/v1/share', '', p);
// ---------------------------------------------------------------- reporting AI content
export type ReportTarget = 'image' | 'text';
export type ReportReason = 'inappropriate' | 'broken' | 'other';
export interface ReportPayload {
  target: ReportTarget;
  reason: ReportReason;
  note: string;
  entry_id: string;
  outfit_index: number;
  title: string;
  emotion: string;
  items: string[];
  text: string;
  locale: Locale;
  /** the reported image, as the server named it */
  image_id?: string;
}
/** `redraw`: this image may be made once more for free */
export const reportContent = (p: ReportPayload) => call<{ id: string; redraw?: boolean }>('/v1/report', '', p);
export const shareVotes = (id: string) => call<{ up: number; down: number }>(`/v1/share/${encodeURIComponent(id)}`, '');

// ---------------------------------------------------------------- Discover
export type FeedInput = ReturnType<typeof feedQuery> & { style?: Style; styles?: Style[]; style_weights?: Partial<Record<Style, number>> };
export interface FeedPage {
  shares: Share[];
  more: boolean;
  /** nothing matched: which filter to drop, and how many outfits that would show */
  relax: { drop: Drop; n: number }[];
}
export type MyShare = Share & { status: ShareStatus };
export interface MyShares {
  shares: MyShare[];
  /** An anonymous one has no name; `created` tells them apart. */
  blocked: { n: number; name: string; created?: number }[];
  left: number; // shares left today
  banned: boolean;
}
export type ShareReportReason = 'inappropriate' | 'broken' | 'spam' | 'name';
const share = (id: string, action = '') => `/v1/discover/${encodeURIComponent(id)}${action}`;

export const discoverFeed = (q: FeedInput) => call<FeedPage>('/v1/discover/feed', '', q);
export const discoverShare = (id: string) => call<Share>(share(id), '');
export const discoverMine = () => call<MyShares>('/v1/discover/mine', '');
/** Every picture is checked before it is shared, so this can take a while. */
export const discoverPublish = (d: ShareDraft) => call<{ id: string; status: ShareStatus }>('/v1/discover/share', '', d, 120000);
export const discoverMark = (id: string, kind: Mark, on: boolean) => call<Counts>(share(id, `/${kind}`), '', { on });
export const discoverHide = (id: string, on: boolean) => call<void>(share(id, '/hide'), '', { on });
export const discoverReport = (id: string, reason: ShareReportReason) => call<unknown>(share(id, '/report'), '', { reason });
export const discoverBlock = (id: string) => call<void>(share(id, '/block'), '', {});
export const discoverUnblock = (n: number) => call<void>('/v1/discover/unblock', '', { n });
export const discoverRemove = (id: string) => call<void>(share(id, '/remove'), '', {});
