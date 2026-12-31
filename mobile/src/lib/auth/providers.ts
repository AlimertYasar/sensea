// Google and Apple sign-in on iOS / Android. Each returns the provider's ID token (a signed JWT the
// server verifies), or null when the person cancels. The website versions are in providers.web.ts.
import * as Crypto from 'expo-crypto';
import { Platform } from 'react-native';

export const GOOGLE_WEB_CLIENT_ID = process.env.EXPO_PUBLIC_GOOGLE_WEB_CLIENT_ID ?? '';
const GOOGLE_IOS_CLIENT_ID = process.env.EXPO_PUBLIC_GOOGLE_IOS_CLIENT_ID ?? '';

export interface ProviderResult {
  idToken: string;
  nonce?: string;
  name?: string;
  /** Apple's one-time code: lets the server end the link when the account is deleted */
  code?: string;
}

export function googleAvailable(): boolean {
  if (!GOOGLE_WEB_CLIENT_ID) return false;
  return Platform.OS === 'android' || (Platform.OS === 'ios' && !!GOOGLE_IOS_CLIENT_ID);
}

export async function signInWithGoogle(): Promise<ProviderResult | null> {
  // Loaded only when used: the native module isn't in Expo Go.
  // eslint-disable-next-line @typescript-eslint/no-require-imports
  const g = require('@react-native-google-signin/google-signin') as typeof import('@react-native-google-signin/google-signin');
  g.GoogleSignin.configure({ webClientId: GOOGLE_WEB_CLIENT_ID, iosClientId: GOOGLE_IOS_CLIENT_ID || undefined });
  if (Platform.OS === 'android') await g.GoogleSignin.hasPlayServices({ showPlayServicesUpdateDialog: true });
  try {
    const res = await g.GoogleSignin.signIn();
    if (g.isCancelledResponse(res) || !res.data?.idToken) return null;
    return { idToken: res.data.idToken, name: res.data.user.givenName ?? undefined };
  } catch (e) {
    if (g.isErrorWithCode(e) && e.code === g.statusCodes.SIGN_IN_CANCELLED) return null;
    throw e;
  }
}

export async function googleSignOut() {
  if (!googleAvailable()) return;
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
  const g = require('@react-native-google-signin/google-signin') as typeof import('@react-native-google-signin/google-signin');
    await g.GoogleSignin.signOut();
  } catch {}
}

let appleOk: boolean | null = null;
export async function appleAvailable(): Promise<boolean> {
  if (Platform.OS !== 'ios') return false;
  if (appleOk === null) {
    try {
      const A = await import('expo-apple-authentication');
      appleOk = await A.isAvailableAsync();
    } catch {
      appleOk = false;
    }
  }
  return appleOk;
}

export async function signInWithApple(): Promise<ProviderResult | null> {
  const A = await import('expo-apple-authentication');
  const nonce = Crypto.randomUUID();
  const hashed = await Crypto.digestStringAsync(Crypto.CryptoDigestAlgorithm.SHA256, nonce);
  try {
    const cred = await A.signInAsync({
      requestedScopes: [A.AppleAuthenticationScope.FULL_NAME, A.AppleAuthenticationScope.EMAIL],
      nonce: hashed,
    });
    if (!cred.identityToken) return null;
    return { idToken: cred.identityToken, nonce, name: cred.fullName?.givenName ?? undefined, code: cred.authorizationCode ?? undefined };
  } catch (e: any) {
    if (e?.code === 'ERR_REQUEST_CANCELED') return null;
    throw e;
  }
}
