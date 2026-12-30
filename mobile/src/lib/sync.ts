// Keeps this device and the signed-in account in step: mood journal entries, wardrobe pieces (with a small
// photo), and the profile. Every item has a modification time; the newest write wins on the server and here.
//
// - Local changes are noticed by watching the store, marked "dirty" and pushed a few seconds later.
// - Remote changes are pulled on sign-in, when the app comes to the foreground and after each push.
// - Deletions are sent as tombstones (value null) so they reach the other devices too.
import AsyncStorage from '@react-native-async-storage/async-storage';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import { AppState, Platform } from 'react-native';

import { resetPhotos, syncPhotos } from './accountPhotos';
import { addsTo, mergeChallenges } from './challenges';
import { fitEntries, normalizeEntry } from './journal';
import { syncPull, syncPush, type SyncItem } from './api';
import { clearPictures, savePng, saveJpeg } from './media';
import { getToken, useSession } from './session';
import { madeRoom, ownStyles, useStore, type Profile } from './store';
import { keepLocal, localKeys, lostKeys } from './syncRepair';
import type { Plan } from './planner';
import type { Entry, WardrobeItem } from './types';

interface Meta {
  owner: string | null; // account id this device last synced with
  rev: number; // server revision pulled so far
  mtimes: Record<string, number>;
  dirty: string[];
  first?: boolean; // the account was not read to the end yet
  gone?: string[]; // known deletions; missing until the account was read once from the start
}

interface PiecePhotos {
  photo?: string | null;
  cutout?: string | null;
  clean?: string | null;
}

const META_KEY = 'sensea.sync';
let meta: Meta = { owner: null, rev: 0, mtimes: {}, dirty: [] };
let applying = false; // true while remote changes are written into the store (don't echo them back)
let timer: ReturnType<typeof setTimeout> | null = null;
let running: Promise<void> | null = null;
let again = false;
let started = false;
let epoch = 0; // goes up when the account on this device changes: a round begun before that must not go on

export const useSyncStatus = (() => {
  // tiny observable for the profile screen ("Senkronize edildi · 12:04")
  let state = { busy: false, last: 0, error: false, owner: null as string | null }; // owner: the account `last` is about
  const subs = new Set<() => void>();
  return {
    get: () => state,
    set(p: Partial<typeof state>) {
      state = { ...state, ...p };
      subs.forEach((f) => f());
    },
    subscribe(f: () => void) {
      subs.add(f);
      return () => subs.delete(f);
    },
  };
})();

async function saveMeta() {
  try {
    await AsyncStorage.setItem(META_KEY, JSON.stringify(meta));
  } catch {}
}

function mark(k: string, mtime = Date.now()) {
  meta.mtimes[k] = mtime;
  if (!meta.dirty.includes(k)) meta.dirty.push(k);
}

/** Not on this device any more, but still in the account: neither sent as a deletion nor looked for again. */
function forgetHere(k: string) {
  meta.dirty = meta.dirty.filter((x) => x !== k);
  if (meta.gone && !meta.gone.includes(k)) meta.gone.push(k);
}

function schedule(ms = 2500) {
  if (timer) clearTimeout(timer);
  timer = setTimeout(() => void syncNow(), ms);
}

// ---------------------------------------------------------------- what gets stored remotely
// Reminders and what was already asked are per phone. So is the theme: signing in must not change the look of the screen.
const LOCAL_ONLY_PROFILE: (keyof Profile)[] = ['appearance', 'reminderOn', 'reminderHour', 'reminderMinute', 'weeklyOn', 'eveningOn', 'locationAsked', 'trialDone', 'plannerOn', 'plannerHour', 'plannerMinute', 'trialOfferWeek', 'inTrial', 'guestAi'];

function profilePayload(p: Profile) {
  const out: Partial<Profile> = { ...p };
  for (const k of LOCAL_ONLY_PROFILE) delete out[k];
  return out;
}

function entryPayload(e: Entry) {
  const { renders: _renders, pieces: _pieces, ...rest } = e; // rendered photos are big files with their own way to the account (accountPhotos.ts)
  return rest;
}

function wardrobePayload(w: WardrobeItem) {
  const { photoUri: _p, cutoutUri: _c, cleanUri: _k, ...rest } = w;
  return rest;
}

const MAX_PHOTO_CHARS = 380_000; // the server drops items over 400 KB

async function thumb(uri: string, png: boolean, width: number): Promise<string | null> {
  try {
    const ref = await ImageManipulator.manipulate(uri).resize({ width }).renderAsync();
    const out = await ref.saveAsync({ base64: true, compress: 0.72, format: png ? SaveFormat.PNG : SaveFormat.JPEG });
    return out.base64 ?? null;
  } catch {
    return null;
  }
}

async function payloadFor(k: string): Promise<unknown | null | undefined> {
  const s = useStore.getState();
  if (k === 'profile') return profilePayload(s.profile);
  const id = k.slice(2);
  if (k.startsWith('e:')) {
    const e = s.entries.find((x) => x.id === id);
    return e ? entryPayload(e) : null;
  }
  if (k.startsWith('w:')) {
    const w = s.wardrobe.find((x) => x.id === id);
    return w ? wardrobePayload(w) : null;
  }
  if (k.startsWith('t:')) return s.plans.find((x) => x.date === id) ?? null;
  if (k.startsWith('p:')) {
    const w = s.wardrobe.find((x) => x.id === id);
    if (!w) return null;
    for (const width of [360, 280, 200]) {
      const photo = w.photoUri ? await thumb(w.photoUri, false, width) : null;
      const cutout = w.cutoutUri ? await thumb(w.cutoutUri, true, width) : null;
      const clean = !w.cutoutUri && w.cleanUri ? await thumb(w.cleanUri, true, width) : null;
      if (!photo && !cutout) return undefined; // couldn't read the file now; try again later
      const size = (photo?.length ?? 0) + (cutout?.length ?? 0) + (clean?.length ?? 0);
      if (size < MAX_PHOTO_CHARS || width === 200) return { photo, cutout, clean };
    }
  }
  return undefined;
}

// ---------------------------------------------------------------- noticing local changes
function watch() {
  useStore.subscribe((next, prev) => {
    if (applying || !next.hydrated || !prev.hydrated) return;
    let changed = false;
    if (next.profile !== prev.profile) {
      mark('profile');
      changed = true;
    }
    if (next.entries !== prev.entries) {
      const before = new Map(prev.entries.map((e) => [e.id, e]));
      for (const e of next.entries) {
        if (before.get(e.id) !== e) {
          mark(`e:${e.id}`);
          changed = true;
        }
        before.delete(e.id);
      }
      for (const id of before.keys()) {
        if (madeRoom.delete(id)) forgetHere(`e:${id}`);
        else mark(`e:${id}`);
        changed = true;
      }
    }
    if (next.wardrobe !== prev.wardrobe) {
      const before = new Map(prev.wardrobe.map((w) => [w.id, w]));
      for (const w of next.wardrobe) {
        const old = before.get(w.id);
        if (old !== w) {
          mark(`w:${w.id}`);
          if (!old || old.photoUri !== w.photoUri || old.cutoutUri !== w.cutoutUri || old.cleanUri !== w.cleanUri) mark(`p:${w.id}`);
          changed = true;
        }
        before.delete(w.id);
      }
      for (const id of before.keys()) {
        mark(`w:${id}`);
        mark(`p:${id}`);
        changed = true;
      }
    }
    if (next.plans !== prev.plans) {
      const before = new Map(prev.plans.map((p) => [p.date, p]));
      for (const p of next.plans) {
        if (before.get(p.date) !== p) {
          mark(`t:${p.date}`);
          changed = true;
        }
        before.delete(p.date);
      }
      for (const date of before.keys()) {
        mark(`t:${date}`);
        changed = true;
      }
    }
    if (changed) {
      void saveMeta();
      if (getToken()) schedule();
    }
  });
}

// ---------------------------------------------------------------- applying remote changes
function haveKeys() {
  const { entries, wardrobe, plans, profile } = useStore.getState();
  return localKeys({ entries, wardrobe, plans, onboarded: profile.onboarded });
}

/** A store change that came from the account: not marked as this device's own. */
function quietly(change: () => void) {
  applying = true;
  try {
    change();
  } finally {
    applying = false;
  }
}

/** `first`: this device has not been in step with the account yet, so the account's profile wins over anything set meanwhile. */
function applyRemote(items: SyncItem[], first: boolean) {
  const s = useStore.getState();
  let profile = s.profile;
  let entries = s.entries;
  let wardrobe = s.wardrobe;
  let plans = s.plans;
  const photos: Record<string, PiecePhotos> = {};

  const have = haveKeys();
  for (const it of items) {
    // challenges are put together, whichever profile is newer: neither device's badges are lost and both show one list
    const together = it.k === 'profile' && it.v ? mergeChallenges(profile, it.v as Partial<Profile>) : null;
    if (!(first && it.k === 'profile') && keepLocal(it, meta.mtimes[it.k], have, meta.dirty)) {
      if (together && addsTo(together, profile)) profile = { ...profile, ...together };
      continue;
    }
    meta.mtimes[it.k] = it.mtime;
    meta.dirty = meta.dirty.filter((k) => k !== it.k);
    const id = it.k.slice(2);
    if (it.k === 'profile' && it.v) {
      const keep: Partial<Profile> = {};
      for (const k of LOCAL_ONLY_PROFILE) (keep as any)[k] = profile[k];
      const { ageRange: oldAge, ...theirs } = it.v as Partial<Profile> & { ageRange?: unknown };
      // a profile saved before the welcome quiz existed belongs to an existing user: don't send them through it
      profile = ownStyles({ ...profile, ...theirs, ...keep, ...together, tasteDone: theirs.tasteDone ?? profile.tasteDone ?? true, onboarded: true });
      if (together && addsTo(together, theirs)) mark('profile'); // the account doesn't have all of it yet
      if (oldAge !== undefined) mark('profile'); // an age range kept by an earlier version: written over without it
    } else if (it.k.startsWith('e:')) {
      const rest = entries.filter((e) => e.id !== id);
      if (it.v) {
        const old = entries.find((e) => e.id === id);
        // older app versions still write a separate `favorite`: read it as the heart
        rest.push({ ...normalizeEntry(it.v as Entry), renders: old?.renders, pieces: old?.pieces });
      }
      entries = rest;
    } else if (it.k.startsWith('w:')) {
      const old = wardrobe.find((w) => w.id === id);
      const rest = wardrobe.filter((w) => w.id !== id);
      if (it.v) rest.push({ ...(it.v as WardrobeItem), photoUri: old?.photoUri ?? '', cutoutUri: old?.cutoutUri, cleanUri: old?.cleanUri });
      wardrobe = rest;
    } else if (it.k.startsWith('t:')) {
      plans = plans.filter((p) => p.date !== id);
      if (it.v) plans.push(it.v as Plan);
    } else if (it.k.startsWith('p:') && it.v) {
      photos[id] = it.v as PiecePhotos;
    }
  }

  // write photos to files on the phone (inline on the website)
  wardrobe = wardrobe.map((w) => {
    const p = photos[w.id];
    if (!p) return w;
    try {
      return {
        ...w,
        // a piece's original never changes, so a sharp one already here beats the account's small copy
        photoUri: w.photoUri || (p.photo ? saveJpeg('wardrobe', w.id, p.photo) : ''),
        // `clean`: the original is shown on the other device and the cleaned picture is put aside
        cutoutUri: p.cutout ? savePng('wardrobe', w.id, p.cutout) : p.clean ? undefined : w.cutoutUri,
        cleanUri: p.cutout ? undefined : p.clean ? savePng('wardrobe', w.id, p.clean) : w.cleanUri,
      };
    } catch {
      return w;
    }
  });

  // one that has changes to send stays, or it would be sent as deleted
  entries = fitEntries(entries.sort((a, b) => b.createdAt - a.createdAt), undefined, (e) => meta.dirty.includes(`e:${e.id}`)).kept;
  wardrobe = wardrobe.sort((a, b) => b.createdAt - a.createdAt);
  quietly(() => useStore.setState({ profile, entries, wardrobe, plans }));
}

// ---------------------------------------------------------------- the sync round
async function round() {
  const account = useSession.getState().account;
  const token = getToken();
  if (!token || !account) return;
  await leaveOtherAccount(account.id);
  const mine = epoch;
  const live = () => mine === epoch && getToken() === token;
  if (!live()) return;

  if (meta.owner !== account.id) {
    // First sync of this account on this device: what's already on the account wins; anything only this
    // device has (e.g. the answers from the welcome steps) is uploaded.
    const s = useStore.getState();
    meta = { owner: account.id, rev: 0, mtimes: {}, dirty: [], first: true };
    mark('profile', 1);
    s.entries.forEach((e) => mark(`e:${e.id}`, 1));
    s.plans.forEach((p) => mark(`t:${p.date}`, 1));
    s.wardrobe.forEach((w) => {
      mark(`w:${w.id}`, 1);
      mark(`p:${w.id}`, 1);
    });
  }

  // Something synced before is missing here (e.g. the browser's storage was full): read the account from the start.
  const repair = !meta.gone || lostKeys(Object.keys(meta.mtimes), haveKeys(), meta.dirty, meta.gone).length > 0;
  let rev = repair ? 0 : meta.rev;

  // pull; applied in one go, because a piece and its photo can arrive on different pages
  const pulled: SyncItem[] = [];
  let complete = false;
  for (let page = 0; page < 200; page++) {
    const res = await syncPull(rev);
    if (!live()) return; // signed out meanwhile: this belongs to nobody here
    pulled.push(...res.items);
    rev = Math.max(rev, res.rev);
    if (!res.more) {
      complete = true;
      break;
    }
  }
  if (pulled.length) applyRemote(pulled, !!meta.first);
  meta.rev = rev;
  // what is still not here was deleted: don't look for it again
  if (complete) {
    meta.first = false;
    const have = haveKeys();
    meta.gone = Object.keys(meta.mtimes).filter((k) => !have.has(k) && !meta.dirty.includes(k));
  }
  await saveMeta();
  if (!live()) return;

  // push, a few at a time (photos are bigger)
  const keys = [...meta.dirty];
  while (keys.length) {
    const batch: SyncItem[] = [];
    const sent: string[] = [];
    let photos = 0;
    while (keys.length && batch.length < 40 && photos < 3) {
      const k = keys.shift()!;
      const v = await payloadFor(k);
      if (!live()) return;
      if (v === undefined) continue;
      if (k.startsWith('p:') && v) photos++;
      batch.push({ k, v, mtime: meta.mtimes[k] ?? Date.now() });
      sent.push(k);
    }
    if (!batch.length) break;
    await syncPush(batch);
    if (!live()) return;
    meta.gone = [...new Set([...(meta.gone ?? []), ...batch.filter((b) => b.v === null).map((b) => b.k)])];
    meta.dirty = meta.dirty.filter((k) => !sent.includes(k) || (meta.mtimes[k] ?? 0) > (batch.find((b) => b.k === k)?.mtime ?? 0));
    await saveMeta();
  }
}

/** Run a sync now (or right after the one in progress). Safe to call often. */
export function syncNow(): Promise<void> {
  if (!getToken()) return Promise.resolve();
  if (running) {
    again = true;
    return running;
  }
  useSyncStatus.set({ busy: true });
  running = (async () => {
    try {
      do {
        again = false;
        await round();
      } while (again);
      useSyncStatus.set({ busy: false, last: Date.now(), error: false, owner: meta.owner });
      void syncPhotos(quietly); // on its own: many pictures must not hold up the next sync
    } catch {
      useSyncStatus.set({ busy: false, error: true });
      schedule(30000); // offline or server asleep: try again later
    } finally {
      running = null;
    }
  })();
  return running;
}

/** Call once at start-up, after the store and the session are loaded. */
export async function startSync() {
  if (started) return;
  started = true;
  try {
    const raw = await AsyncStorage.getItem(META_KEY);
    if (raw) meta = { ...meta, ...JSON.parse(raw) };
  } catch {}
  watch();
  AppState.addEventListener('change', (s) => {
    if (s === 'active') void syncNow();
  });
  if (Platform.OS === 'web' && typeof document !== 'undefined') {
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') void syncNow();
    });
  }
  void syncNow();
}

/** Outfit pictures that are still on their way to the account. */
export const syncPhotosNow = () => syncPhotos(quietly);

/** Changes the account has not received: only when the last try failed (offline, or a server that doesn't answer). */
export const unsentChanges = () => (useSyncStatus.get().error ? meta.dirty.length : 0);

/** Forget this device's sync state (on sign-out / account deletion). */
export async function resetSync() {
  epoch++;
  if (timer) clearTimeout(timer);
  meta = { owner: null, rev: 0, mtimes: {}, dirty: [] };
  await saveMeta();
  await resetPhotos();
}

/**
 * Someone else signs in where a session ended by itself (password changed, signed out from afar): what the earlier
 * account left on this device is taken away first, or it would be uploaded into the new account.
 */
export async function leaveOtherAccount(id: string) {
  if (!meta.owner || meta.owner === id) return;
  await resetSync();
  quietly(() => useStore.getState().wipeAccountData());
  clearPictures();
}
