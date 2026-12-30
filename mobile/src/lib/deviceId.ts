// A code that stands for this phone, sent only when signing up, signing in, trying without an account or on the invite screen, so a
// closed account can't simply be opened again and an invite counts once per phone (blocks.py and invites.py on the server keep a
// hash of it, never the code). Not used for anything else.
// It has nothing to do with `installId`, which starts anew with every install.
import * as Application from 'expo-application';
import { randomUUID } from 'expo-crypto';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

const KEY = 'sensea.device';

/** iPhone: random, kept in the Keychain, which outlives the app. Android: the system's own code for this app on this phone. */
export async function deviceId(): Promise<string | null> {
  try {
    if (Platform.OS === 'android') return Application.getAndroidId() || null;
    const saved = await SecureStore.getItemAsync(KEY);
    if (saved) return saved;
    const made = randomUUID();
    // stays on this phone: a backup doesn't carry it to another one
    await SecureStore.setItemAsync(KEY, made, { keychainAccessible: SecureStore.WHEN_UNLOCKED_THIS_DEVICE_ONLY });
    return made;
  } catch {
    return null; // signing in works without it
  }
}
