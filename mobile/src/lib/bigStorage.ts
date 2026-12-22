// Where the app's saved state lives. On phones AsyncStorage has room for it; the web version (bigStorage.web.ts)
// uses IndexedDB, because a browser's localStorage holds only ~5 MB and wardrobe photos are kept inline there.
import AsyncStorage from '@react-native-async-storage/async-storage';

export const bigStorage = {
  getItem: (key: string) => AsyncStorage.getItem(key),
  setItem: (key: string, value: string) => AsyncStorage.setItem(key, value),
  removeItem: (key: string) => AsyncStorage.removeItem(key),
};
