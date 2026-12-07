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
}

interface SessionState {
  ready: boolean; // finished reading the saved session
  token: string | null;
  account: Account | null;
  /** How the sign-in screen opens: after the welcome steps (sign up) or from "I already have an account". */
  authMode: 'signup' | 'login';
  skippedWelcome: boolean;
}

const KEY = 'sensea.session';
const web = Platform.OS === 'web';

export const useSession = create<SessionState>(() => ({
  ready: false,
  token: null,
  account: null,
  authMode: 'signup',
  skippedWelcome: false,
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

export async function clearSession() {
  useSession.setState({ token: null, account: null });
  await write(null);
}
