// Web: the saved state in IndexedDB. localStorage (~5 MB) overflows with a few dozen wardrobe photos, and once it
// is full nothing is saved any more. A state saved by an older version is read from localStorage once and moved.
const DB = 'sensea';
const STORE = 'kv';
const OPEN_TIMEOUT_MS = 4000;

const hasIdb = () => typeof indexedDB !== 'undefined';
let db: Promise<IDBDatabase> | null = null;
// IndexedDB is there but the saved state couldn't be read: don't write either, so it isn't replaced by an empty one
let unreadable = false;

function open(): Promise<IDBDatabase> {
  db ??= new Promise<IDBDatabase>((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('idb timeout')), OPEN_TIMEOUT_MS);
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore(STORE);
    req.onsuccess = () => {
      clearTimeout(timer);
      // the browser can close the connection (iOS does it for apps in the background): open it again next time
      req.result.onclose = () => (db = null);
      req.result.onversionchange = () => {
        req.result.close();
        db = null;
      };
      resolve(req.result);
    };
    req.onerror = () => {
      clearTimeout(timer);
      reject(req.error);
    };
  }).catch((e) => {
    db = null;
    throw e;
  });
  return db;
}

async function once<T>(mode: IDBTransactionMode, run: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  const conn = await open();
  return new Promise<T>((resolve, reject) => {
    const tx = conn.transaction(STORE, mode);
    const req = run(tx.objectStore(STORE));
    tx.oncomplete = () => resolve(req.result);
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
}

async function run<T>(mode: IDBTransactionMode, fn: (s: IDBObjectStore) => IDBRequest<T>): Promise<T> {
  try {
    return await once(mode, fn);
  } catch {
    db = null; // a stale connection: one more try with a new one
    return once(mode, fn);
  }
}

const local = {
  get: (key: string) => globalThis.localStorage?.getItem(key) ?? null,
  remove: (key: string) => globalThis.localStorage?.removeItem(key),
};

export const bigStorage = {
  async getItem(key: string): Promise<string | null> {
    if (!hasIdb()) return local.get(key);
    try {
      const saved = await run<string | undefined>('readonly', (s) => s.get(key));
      return saved ?? local.get(key);
    } catch (e) {
      const old = local.get(key);
      if (old !== null) return old;
      unreadable = true;
      throw e;
    }
  },
  async setItem(key: string, value: string): Promise<void> {
    if (!hasIdb()) return globalThis.localStorage?.setItem(key, value);
    if (unreadable) return;
    await run('readwrite', (s) => s.put(value, key));
    local.remove(key); // moved
  },
  async removeItem(key: string): Promise<void> {
    local.remove(key);
    if (hasIdb()) await run('readwrite', (s) => s.delete(key));
  },
};
