import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';
import { create } from 'zustand';

// The signed-in account. The session token lives in the Keychain / Keystore on phones
// (expo-secure-store) and in the browser's storage on the website.

export interface Account {
  id: string;
  email: string | null;
  name: string;
  providers: string[];
  has_password: boolean;
  /** a tier given to this account by hand (owner, testers, gifts); the higher of this and the store subscription applies */
  granted_tier?: 'premium' | 'plus' | null;
  /** pays on the website (Stripe) */
  web_billing?: boolean;
  /** AI allowed (true), refused or taken back (false), never answered (null) */
  ai?: boolean | null;
  /** when it was allowed, in seconds */
  ai_at?: number | null;
  /** an invited friend whose gift waits for a confirmed address */
  verify_email?: boolean;
}

interface SessionState {
  ready: boolean; // finished reading the saved session
  token: string | null;
  account: Account | null;
  /** Just signed in: the account's own profile (clothing section, styles) is still on its way. */
  arriving: boolean;
  /** How the sign-in screen opens: after the welcome steps (sign up) or from "I already have an account". */
  authMode: 'signup' | 'login';
  skippedWelcome: boolean;
  /** invite code from a shared link (?ref=CODE) or typed at sign-up */
  invite: string | null;
  /** Website: just opened from an invite link, so the page about it comes first. */
  invited: boolean;
}

const KEY = 'sensea.session';
const web = Platform.OS === 'web';

export const useSession = create<SessionState>(() => ({
  ready: false,
  token: null,
  account: null,
  arriving: false,
  authMode: 'signup',
  skippedWelcome: false,
  invite: null,
  invited: false,
}));

export const getToken = () => useSession.getState().token;

async function read(): Promise<string | null> {
  try {
    return web ? await AsyncStorage.getItem(KEY) : await SecureStore.getItemAsync(KEY);
  } catch {
    return null;
  }
}

async function write(value: string | null) {
  try {
    if (web) {
      if (value) await AsyncStorage.setItem(KEY, value);
      else await AsyncStorage.removeItem(KEY);
    } else if (value) await SecureStore.setItemAsync(KEY, value);
    else await SecureStore.deleteItemAsync(KEY);
  } catch {}
}

export async function loadSession() {
  const raw = await read();
  let token: string | null = null;
  let account: Account | null = null;
  try {
    const parsed = raw ? JSON.parse(raw) : null;
    token = parsed?.token ?? null;
    account = parsed?.account ?? null;
  } catch {}
  useSession.setState({ ready: true, token, account });
}

export async function saveSession(token: string, account: Account) {
  useSession.setState({ ready: true, token, account });
  await write(JSON.stringify({ token, account }));
}

export async function updateAccount(account: Account) {
  const { token } = useSession.getState();
  if (!token) return;
  useSession.setState({ account });
  await write(JSON.stringify({ token, account }));
}

/** The server says AI isn't allowed (any more). An answer that was never given stays open. */
export function aiRefused() {
  const { account } = useSession.getState();
  if (account?.ai) void updateAccount({ ...account, ai: false, ai_at: null });
}

export async function clearSession() {
  useSession.setState({ token: null, account: null, arriving: false, invited: false });
  await write(null);
}

/** Website: remember an invite code from the link (?ref=CODE) until sign-up. */
export async function captureInvite() {
  try {
    let code: string | null = null;
    let invited = false;
    if (web && typeof window !== 'undefined') {
      code = new URLSearchParams(window.location.search).get('ref');
      if (code) {
        invited = true;
        await AsyncStorage.setItem('sensea.invite', code);
        window.history.replaceState(null, '', window.location.pathname); // tidy the address bar
      }
    }
    code ??= await AsyncStorage.getItem('sensea.invite');
    if (code) useSession.setState({ invite: code.trim().toUpperCase().slice(0, 12), invited });
  } catch {}
}

/** The code has been used (or the account is older): it isn't offered again. */
export async function forgetInvite() {
  useSession.setState({ invite: null, invited: false });
  await AsyncStorage.removeItem('sensea.invite').catch(() => {});
}
